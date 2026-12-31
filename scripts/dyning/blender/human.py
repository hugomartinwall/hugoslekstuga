"""
People for Surferdude: bodies, hair and clothes on the rig the game moves.

    from human import *
    p = Person(sex=1, age=25, muscle=0.7, weight=0.45, height=1.795, face={...})
    p.body(...)       the body, posed into the rig's rest pose, with its weights
    glb = Glb("rig")  ... glb.mesh(...) ... glb.save("man.v1.glb")

The bodies grow out of MakeHuman's base mesh, its shapes and its photographed
skins (CC0: see lib/dyning/README.md). Only the data is read, never the
program: DYNING_HUMAN points at its `data` folder, DYNING_ARA at the assets
of the ara3d-data package (the same family: bare skins, more hair).

Everything is in the game's own axes: metres, x the person's left, y up,
z ahead, the soles on y = 0. The rig is the surfer's (surfer.py): the same
38 bones, each turned in its rest exactly as there, so that a movement made
for one body fits all of them; only lengths and places differ. What is new is
said in RIG.

Runs in Blender's Python (bpy) with numpy, scipy, PIL and numba. Meshes are
thinned by meshoptimizer through node (it is in node_modules). Everything is
seeded: the same script gives the same file.
"""
import json
import math
import os
import struct
import subprocess
import tempfile

import numpy as np
from numba import njit

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
DATA = os.environ.get("DYNING_HUMAN", "")
ARA = os.environ.get("DYNING_ARA", "")

SIDES = ("L", "R")

# ------------------------------------------------------------------ numbers --


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def S(x, a, b):
    """0 before a, 1 past b, smooth between."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    t = np.asarray(t, float)
    if t.ndim and np.ndim(a) + np.ndim(b) > 0 and t.ndim < max(np.ndim(a), np.ndim(b)):
        t = t[..., None]
    return a + (b - a) * t


def srgb(h):
    """'#rrggbb' as linear light."""
    h = h.lstrip("#")
    c = np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    return to_linear(c)


def to_linear(c):
    c = np.asarray(c, float)
    return np.where(c <= 0.04045, c / 12.92, ((np.maximum(c, 0) + 0.055) / 1.055) ** 2.4)


def to_srgb(c):
    c = np.clip(np.asarray(c, float), 0, None)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - 0.055)


def axis_angle(axis, a):
    """The matrix that turns by a round an axis."""
    x, y, z = unit(axis)
    c, s = math.cos(a), math.sin(a)
    k = 1 - c
    return np.array([[c + x * x * k, x * y * k - z * s, x * z * k + y * s], [y * x * k + z * s, c + y * y * k, y * z * k - x * s], [z * x * k - y * s, z * y * k + x * s, c + z * z * k]])


def least_turn(a, b):
    """The shortest turn that takes direction a to direction b."""
    a, b = unit(a), unit(b)
    v = np.cross(a, b)
    s = np.linalg.norm(v)
    if s < 1e-9:
        return np.eye(3)
    return axis_angle(v / s, math.atan2(s, float(np.dot(a, b))))


def frame_of(x, y):
    """Columns x, y, z: an orthonormal frame with x kept and y made square to it."""
    x = unit(x)
    y = np.asarray(y, float)
    y = unit(y - x * np.dot(x, y))
    return np.stack([x, y, np.cross(x, y)], 1)


def rings(F, n):
    """Every edge both ways round: who is next to whom."""
    e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    k = np.unique(e[:, 0].astype(np.int64) * n + e[:, 1])
    return k // n, k % n


def spread(X, F, rounds, k=0.5, keep=None):
    """Let a value bleed along the surface. keep 0..1: how much each point holds on to its own."""
    n = len(X)
    a, b = rings(F, n)
    deg = np.maximum(1, np.bincount(a, minlength=n)).astype(float)
    X = np.asarray(X, float)
    flat = X.reshape(n, -1)
    own = flat
    for _ in range(rounds):
        m = np.stack([np.bincount(a, flat[b, i], minlength=n) for i in range(flat.shape[1])], 1) / deg[:, None]
        flat = flat + (m - flat) * k
        if keep is not None:
            flat = flat + (own - flat) * keep[:, None]
    return flat.reshape(X.shape)


def fair(V, F, rounds):
    """Smooths a surface without shrinking it: in, and a little more than back out again."""
    for _ in range(rounds):
        V = spread(spread(V, F, 1, 0.5), F, 1, -0.53)
    return V


def normals(V, F):
    """Smooth normals, weighted by the angle each face has at the point."""
    N = np.zeros_like(V)
    P = V[F]
    f = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
    f = unit(f)
    for i in range(3):
        a, b = unit(P[:, (i + 1) % 3] - P[:, i]), unit(P[:, (i + 2) % 3] - P[:, i])
        w = np.arccos(np.clip((a * b).sum(1), -1, 1))
        for k in range(3):
            N[:, k] += np.bincount(F[:, i], f[:, k] * w, minlength=len(V))
    return unit(N)


def compact(F, *arrays):
    """Throw away the points no face uses."""
    used = np.unique(F)
    new = np.full(int(F.max()) + 1, -1)
    new[used] = np.arange(len(used))
    return (new[F],) + tuple(None if a is None else a[used] for a in arrays)


@njit(cache=True)
def _hash(ix, iy, iz, seed):
    h = (ix * 374761393 + iy * 668265263 + iz * 1274126177 + seed * 362437) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFF) / 16777215.0


@njit(cache=True)
def value_noise(P, seed):
    """Smooth noise at points, 0..1."""
    out = np.empty(len(P))
    for i in range(len(P)):
        x, y, z = P[i]
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        fx, fy, fz = x - ix, y - iy, z - iz
        ux, uy, uz = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy), fz * fz * (3 - 2 * fz)
        r = 0.0
        for a in range(2):
            for b in range(2):
                for c in range(2):
                    w = (ux if a else 1 - ux) * (uy if b else 1 - uy) * (uz if c else 1 - uz)
                    r += w * _hash(ix + a, iy + b, iz + c, seed)
        out[i] = r
    return out


def fbm(P, seed, octaves=4, gain=0.5):
    s, a, n = 0.0, 1.0, 0.0
    for o in range(octaves):
        s = s + a * value_noise(np.asarray(P, float) * 2.0**o, seed + o * 17)
        n += a
        a *= gain
    return s / n


# --------------------------------------------------------------------- rig --
#
# Where today's surfer has his joints. The way each bone points in its rest is
# kept to the last bit: only where it starts, and how long it is, is the person's own.

OLD = {
    "hips": (0.0, 0.945, 0.000),
    "spine": (0.0, 1.055, -0.004),
    "chest": (0.0, 1.205, -0.016),
    "neck": (0.0, 1.462, -0.026),
    "head": (0.0, 1.548, -0.006),
    "head_end": (0.0, 1.775, 0.0),
    "clavicle": (0.022, 1.418, 0.018),
    "upperarm": (0.188, 1.400, -0.018),
    "forearm": (0.3970, 1.1910, -0.0300),
    "hand": (0.5710, 1.0140, 0.0230),
    "hand_end": (0.7020, 0.8810, 0.0420),
    "thigh": (0.092, 0.918, 0.000),
    "shin": (0.116, 0.500, 0.014),
    "foot": (0.130, 0.083, -0.012),
    "toe": (0.142, 0.022, 0.118),
    "toe_end": (0.150, 0.014, 0.205),
}
OLD = {k: np.array(v, float) for k, v in OLD.items()}
HAND_X = unit(OLD["hand_end"] - OLD["hand"])
HAND_Z = unit(np.array([0.10, 0.10, 1.0]) - HAND_X * np.dot(HAND_X, [0.10, 0.10, 1.0]))
HAND_Y = np.cross(HAND_Z, HAND_X)
ARM = unit(OLD["forearm"] - OLD["upperarm"])
FORE = unit(OLD["hand"] - OLD["forearm"])
THIGH = unit(OLD["shin"] - OLD["thigh"])
SHIN = unit(OLD["foot"] - OLD["shin"])

# name: who it hangs from. One row a bone; `_S` stands for both sides.
RIG = {
    "hips": None, "spine": "hips", "chest": "spine", "neck": "chest", "head": "neck",
    "hair_1": "head", "hair_2": "hair_1", "hair_3": "hair_2",
    "clavicle_S": "chest", "shoulder_S": "clavicle_S", "upperarm_S": "clavicle_S", "elbow_S": "upperarm_S", "forearm_S": "upperarm_S",
    "twist_S": "forearm_S", "hand_S": "forearm_S", "fingers_S": "hand_S",
    "seat_S": "hips", "thigh_S": "hips", "cuff_S": "thigh_S", "knee_S": "thigh_S", "shin_S": "thigh_S", "foot_S": "shin_S", "toe_S": "foot_S",
    # New since part 2.
    "armtwist_S": "upperarm_S", "fingertips_S": "fingers_S", "thumb_S": "hand_S", "pinky_S": "hand_S",
    "jaw": "head", "eye_S": "head", "lid_S": "head", "brow_S": "head", "mouth_S": "head",
    "hem_F": "chest", "hem_B": "chest",
}
BONES = [b for b in RIG if not b.endswith("_S")] + [b[:-1] + s for s in SIDES for b in RIG if b.endswith("_S")]
# A bone after the one it hangs from.
BONES.sort(key=lambda b: [("hips",), ("spine",), ("chest",)].index((b,)) if b in ("hips", "spine", "chest") else 3)
BI = {b: i for i, b in enumerate(BONES)}


def parent_of(b):
    side = b[-1] if b[-2:] in ("_L", "_R") else ""
    p = RIG.get(b) if b in RIG else RIG[b[:-1] + "S"]
    return p[:-1] + side if p and p.endswith("_S") else p


def mirror(v):
    return np.asarray(v, float) * [-1, 1, 1]


def bone_frames():
    """How each of the old bones is turned in its rest, as Blender rolls a bone that is told nothing: columns x, y, z."""
    def hand_at(x, y, z):
        return OLD["hand"] + 1.07 * (HAND_X * x + HAND_Y * y + HAND_Z * z)

    arm, fore, leg = OLD["forearm"] - OLD["upperarm"], OLD["hand"] - OLD["forearm"], OLD["shin"] - OLD["thigh"]
    d = {
        "hips": OLD["spine"] - OLD["hips"], "spine": OLD["chest"] - OLD["spine"], "chest": OLD["neck"] - OLD["chest"],
        "neck": OLD["head"] - OLD["neck"], "head": OLD["head_end"] - OLD["head"],
        "hair_1": np.array([0, -0.067, -0.016]), "hair_2": np.array([0, -0.066, 0.0]), "hair_3": np.array([0, -0.076, -0.006]),
        "clavicle_S": OLD["upperarm"] - OLD["clavicle"], "shoulder_S": arm, "upperarm_S": arm, "elbow_S": arm + fore, "forearm_S": fore,
        "twist_S": OLD["hand"] - (OLD["forearm"] + fore * 0.5), "hand_S": hand_at(0.084, -0.004, 0) - OLD["hand"],
        "fingers_S": hand_at(0.165, -0.026, 0) - hand_at(0.084, -0.004, 0),
        "seat_S": leg, "thigh_S": leg, "cuff_S": np.array([0.014, -0.170, 0.002]), "knee_S": leg, "shin_S": OLD["foot"] - OLD["shin"],
        "foot_S": OLD["toe"] - OLD["foot"], "toe_S": OLD["toe_end"] - OLD["toe"],
        "armtwist_S": arm, "fingertips_S": hand_at(0.165, -0.026, 0) - hand_at(0.084, -0.004, 0),
        "thumb_S": hand_at(0.10, -0.02, 0.07) - hand_at(0.03, -0.01, 0.03), "pinky_S": hand_at(0.165, -0.026, 0) - hand_at(0.084, -0.004, 0),
        "hem_F": np.array([0, -1.0, 0]), "hem_B": np.array([0, -1.0, 0]),
    }
    # The face turns about the world's own axes: x is x.
    for b in ("jaw", "eye_S", "lid_S", "brow_S", "mouth_S"):
        d[b] = np.array([0, 1.0, 0])
    out = {}
    for b in BONES:
        k = b if b in RIG else b[:-1] + "S"
        v = np.asarray(d[k], float)
        out[b] = blender_roll(mirror(v) if b.endswith("_R") else v)
    return out


def blender_roll(v):
    """
    Blender's vec_roll_to_mat3 with no roll, said in our axes. Blender has z up
    and y back: (x, y, z) here is (x, -z, y) there. A bone's own y runs along it.
    """
    n = unit([v[0], -v[2], v[1]])
    x, y, z = n
    t = 1.0 + y
    s = x * x + z * z
    if t > 6.1e-3 or s > 1e-10 * 1.0:
        if t <= 6.1e-3:
            t = 0.5 * s + 0.125 * s * s
        m = np.array([[1 - x * x / t, x, -x * z / t], [-x, y, -z], [-x * z / t, z, 1 - z * z / t]])
    else:
        m = np.diag([-1.0, -1.0, 1.0])
    # Rows back into our axes.
    return np.stack([m[0], m[2], -m[1]])


# ---------------------------------------------------------------- the base --


class Base:
    """MakeHuman's base mesh: read once."""

    one = None

    def __init__(self):
        if not os.path.isdir(DATA):
            raise SystemExit("human.py: set DYNING_HUMAN to MakeHuman's data folder (…/usr/share/makehuman/data)")
        z = np.load(os.path.join(DATA, "3dobjs", "base.npz"))
        self.co = z["coord"].astype(float)
        self.uv = z["texco"].astype(float)
        self.fv, self.fu, self.grp = z["fvert"].astype(int), z["fuvs"].astype(int), z["group"].astype(int)
        s = z["fgstr"].tobytes().decode("latin1")
        idx = list(z["fgidx"]) + [len(s)]
        self.names = [s[a:b] for a, b in zip(idx, idx[1:])]
        self.targets = np.load(os.path.join(DATA, "targets.npz"))
        self.has = {k[8:-6] for k in self.targets.files if k.endswith(".index")}
        self.skel = json.load(open(os.path.join(DATA, "rigs", "default.mhskel")))
        w = json.load(open(os.path.join(DATA, "rigs", "default_weights.mhw")))["weights"]
        self.wbones = list(w)
        self.W = np.zeros((len(self.co), len(w)))
        for i, b in enumerate(self.wbones):
            if w[b]:
                a = np.array(w[b], float)
                self.W[a[:, 0].astype(int), i] = a[:, 1]
        t = self.W.sum(1, keepdims=True)
        self.W = np.where(t > 0, self.W / np.maximum(t, 1e-9), 0)

    @classmethod
    def get(cls):
        if cls.one is None:
            cls.one = cls()
        return cls.one

    def faces(self, name):
        """Quads of a group: points, and places on the picture."""
        m = self.grp == self.names.index(name)
        return self.fv[m], self.fu[m]


def ramps(age):
    """How much of each age somebody is: baby 1, child 10, young 25, old 90."""
    a = (age - 1) / 48 if age <= 25 else 0.5 + (age - 25) / 130
    if a < 0.5:
        young = max(0.0, (a - 0.1875) * 3.2)
        return {"baby": max(0.0, 1 - a * 5.333), "child": max(0.0, min(1.0, 5.333 * a) - young), "young": young, "old": 0.0}
    return {"baby": 0.0, "child": 0.0, "young": 2 - 2 * a, "old": max(0.0, 2 * a - 1)}


def three(v, lo, mid, hi):
    """0..1 as least, middle and most of something."""
    a, b = max(0.0, 1 - 2 * v), max(0.0, 2 * v - 1)
    return {lo: a, mid: 1 - a - b, hi: b}


def grown(sex=1.0, age=25.0, muscle=0.5, weight=0.5, tall=0.5, ideal=0.5, race=(0, 0, 1), cup=0.5, firm=0.5, face=None):
    """
    The base mesh as somebody: decimetres, still in the pose it was made in.
    sex 1 man, 0 woman; muscle, weight, tall, ideal (the proportions) 0..1;
    race: how much African, Asian and Caucasian; face: any of the fine
    shapes under targets/, by name, with how much of it. "l-/r-" ones can be
    asked for once with "*-".
    """
    b = Base.get()
    co = b.co.copy()
    done = []

    def add(name, w):
        if w <= 1e-4 or name not in b.has:
            if w > 1e-4:
                done.append(name)
            return
        co[b.targets[f"targets/{name}.index"]] += b.targets[f"targets/{name}.vector"].astype(float) * 1e-3 * w

    gender = {"male": sex, "female": 1 - sex}
    ages = ramps(age)
    r = np.array(race, float) / sum(race)
    ms, ws = three(muscle, "minmuscle", "averagemuscle", "maxmuscle"), three(weight, "minweight", "averageweight", "maxweight")
    hs, ps = three(tall, "minheight", "", "maxheight"), three(ideal, "uncommonproportions", "", "idealproportions")
    cups, firms = three(cup, "mincup", "averagecup", "maxcup"), three(firm, "minfirmness", "averagefirmness", "maxfirmness")
    for g, wg in gender.items():
        for a, wa in ages.items():
            if wg * wa <= 0:
                continue
            for n, wr in zip(("african", "asian", "caucasian"), r):
                add(f"macrodetails/{n}-{g}-{a}", wg * wa * wr)
            for m, wm in ms.items():
                for w, ww in ws.items():
                    k = wg * wa * wm * ww
                    if k <= 0:
                        continue
                    add(f"macrodetails/universal-{g}-{a}-{m}-{w}", k)
                    for h, wh in hs.items():
                        if h:
                            add(f"macrodetails/height/{g}-{a}-{m}-{w}-{h}", k * wh)
                    for p, wp in ps.items():
                        if p:
                            add(f"macrodetails/proportions/{g}-{a}-{m}-{w}-{p}", k * wp)
                    if g == "female":
                        for c, wc in cups.items():
                            for f, wf in firms.items():
                                if (c, f) != ("averagecup", "averagefirmness"):
                                    add(f"breast/{g}-{a}-{m}-{w}-{c}-{f}", k * wc * wf)
    for k, w in (face or {}).items():
        for name in (k.replace("*-", "l-"), k.replace("*-", "r-")) if "*-" in k else (k,):
            if name not in b.has:
                raise KeyError(f"no such shape: {name}")
            add(name, w)
    return co


# ---------------------------------------------------------- the rest pose --


class Person:
    """
    Somebody standing as the rig stands. V: the base mesh's points in metres
    (all of them, the helpers too); J: the joints; W: weights on BONES.
    """

    def __init__(self, height=1.795, posture=0.0, drop=9.0, **shape):
        self.shape = shape
        self.height = height
        b = Base.get()
        co = grown(**shape)
        body = np.unique(b.faces("body")[0])
        self.used = body
        # To metres. Scaled for good once he stands straight.
        co = co * 0.1
        co[:, 1] -= co[body, 1].min()
        self.V, self.J = self._stand(co, body, posture, drop)
        k = height / np.ptp(self.V[body, 1])
        lo = self.V[body, 1].min()
        put = lambda v: (np.asarray(v) - [0, lo, 0]) * k
        self.V, self.J = put(self.V), {n: put(v) for n, v in self.J.items()}
        self.k = k
        self._shut_mouth()
        self.points = self._points()
        self.W = self._weigh()

    # -- standing straight

    def _stand(self, co, body, posture, drop):
        b = Base.get()
        sk = b.skel
        at = lambda bone, end="head": co[sk["joints"][sk["bones"][bone][end]]].mean(0)
        # Every bone of theirs gets a turn R and where it takes its own joint: x -> R (x - from) + to.
        T = {n: (np.eye(3), np.zeros(3), np.zeros(3)) for n in b.wbones}
        J = {}
        lean = axis_angle([1, 0, 0], -posture)

        def give(names, R, a, to):
            for n in names:
                if n in T:
                    T[n] = (R, a, to)

        # The trunk: the spine is bent back a little at a time, from the lowest bone up.
        spine = ["spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "neck02", "neck03", "head"]
        share = [0.16, 0.2, 0.24, 0.22, 0.10, -0.10, -0.20, -0.30, -0.32]
        R, here, to = np.eye(3), at("spine05"), at("spine05")
        done = {}
        for n, s in zip(spine, share):
            h = at(n)
            to = R @ (h - here) + to
            here = h
            R = axis_angle([1, 0, 0], -posture * s) @ R
            give([n], R, here, to)
            done[n] = (R, here, to)
        follow = lambda n, x: done[n][0] @ (np.asarray(x) - done[n][1]) + done[n][2]
        for n in b.wbones:
            # Everything in the face goes with the head, breasts with the ribs.
            p = n
            while p is not None and p not in done and p not in ("root",) and not p.startswith(("clavicle", "pelvis", "upperleg")):
                p = sk["bones"][p]["parent"]
            if p in done:
                T[n] = done[p]
        for side in SIDES:
            m = np.array([1, 1, 1]) if side == "L" else np.array([-1, 1, 1])
            M = np.diag(m).astype(float)
            flip = lambda R: M @ R @ M
            g = lambda n, end="head": at(f"{n}.{side}", end) * m
            tr = done["spine01"]
            Rt = flip(tr[0])
            fol = lambda x: (tr[0] @ (np.asarray(x) * m - tr[1]) + tr[2]) * m
            put = lambda names, R, a, to: give([f"{n}.{side}" for n in names], flip(R), a * m, to * m)
            # Shoulders down and a little back.
            c0, sh = g("clavicle"), g("upperarm01")
            c1 = fol(c0)
            Rc = axis_angle([0, 1, 0], math.radians(drop * 0.35)) @ axis_angle([0, 0, 1], -math.radians(drop)) @ Rt
            put(["clavicle"], axis_angle([0, 1, 0], math.radians(drop * 0.25)) @ axis_angle([0, 0, 1], -math.radians(drop * 0.8)) @ Rt, c0, c1)
            put(["shoulder01"], Rc, c0, c1)
            s1 = Rc @ (sh - c0) + c1
            # The arm as the rig has it: down at 45 degrees, elbow all but straight.
            el, wr = g("lowerarm01"), g("wrist")
            Ra = least_turn(Rc @ (el - sh), ARM) @ Rc
            e1 = Ra @ (el - sh) + s1
            Rf = least_turn(Ra @ (wr - el), FORE) @ Ra
            w1 = Rf @ (wr - el) + e1
            # The hand: along the rig's hand, thumb where the rig has it.
            k2, k3, k5 = g("finger2-1"), g("finger3-1"), g("finger5-1")
            long, wide = Rf @ (0.5 * (k3 + g("finger4-1")) - wr), Rf @ (k2 - k5)
            Rh = frame_of(HAND_X, HAND_Z) @ frame_of(long, wide).T @ Rf
            # The palm's turn is shared out over the forearm.
            twist = least_turn(Rh @ Rf.T @ FORE, FORE) @ Rh @ Rf.T
            ang = math.atan2(np.dot(np.cross(HAND_Z, twist.T @ HAND_Z), -FORE), np.dot(HAND_Z, twist.T @ HAND_Z))
            put(["upperarm01", "upperarm02"], Ra, sh, s1)
            put(["lowerarm01"], axis_angle(FORE, ang * 0.25) @ Rf, el, e1)
            put(["lowerarm02"], axis_angle(FORE, ang * 0.7) @ Rf, el, e1)
            put(["wrist"], Rh, wr, w1)
            hand = lambda x: Rh @ (np.asarray(x) - wr) + w1
            put([f"metacarpal{i}" for i in range(1, 5)], Rh, wr, w1)
            J[f"hand_{side}"] = w1
            # The fingers: nearly straight, falling into a loose curl.
            knuckles = []
            for f in (2, 3, 4, 5):
                R, a, t = Rh, wr, w1
                go = 0.0
                for j, curl in zip((1, 2, 3), (13, 12, 10)):
                    p, q = g(f"finger{f}-{j}"), g(f"finger{f}-{j}", "tail")
                    t = R @ (p - a) + t
                    a = p
                    go += curl
                    d = Rh @ (q - p)
                    # Its own way sideways, the wanted way down.
                    flat = unit(HAND_X * np.dot(d, HAND_X) + HAND_Z * np.dot(d, HAND_Z)) if j == 1 else flat  # noqa: F821
                    want = flat * math.cos(math.radians(go)) - HAND_Y * math.sin(math.radians(go))
                    R = least_turn(d, want) @ Rh
                    put([f"finger{f}-{j}"], R, a, t)
                    if j < 3:
                        knuckles.append(t)
                    J[f"f{f}{j}_{side}"] = t
                J[f"f{f}4_{side}"] = R @ (q - a) + t
            for j in (1, 2, 3):
                put([f"finger1-{j}"], Rh, wr, w1)
                J[f"f1{j}_{side}"] = hand(g(f"finger1-{j}"))
            J[f"f14_{side}"] = hand(g("finger1-3", "tail"))
            J[f"clavicle_{side}"], J[f"upperarm_{side}"], J[f"forearm_{side}"] = c1, s1, e1
            # The legs, under the hips.
            hp, kn, an = g("upperleg01"), g("lowerleg01"), g("foot")
            Rl = least_turn(kn - hp, THIGH)
            k1 = Rl @ (kn - hp) + hp
            Rs = least_turn(Rl @ (an - kn), SHIN) @ Rl
            a1 = Rs @ (an - kn) + k1
            put(["pelvis"], np.eye(3), hp, hp)
            put(["upperleg01", "upperleg02"], Rl, hp, hp)
            put(["lowerleg01", "lowerleg02"], Rs, kn, k1)
            ball = 0.5 * (g("toe2-1") + g("toe3-1"))
            want = unit((OLD["toe"] - OLD["foot"]) * [1, 0, 1])
            now = unit((ball - an) * [1, 0, 1])
            Ry = axis_angle([0, 1, 0], math.atan2(want[0], want[2]) - math.atan2(now[0], now[2]))
            put(["foot"] + [f"toe{i}-{j}" for i in range(1, 6) for j in range(1, 4)], Ry, an, a1)
            J[f"thigh_{side}"], J[f"shin_{side}"], J[f"foot_{side}"], J[f"toe_{side}"] = hp, k1, a1, Ry @ (ball - an) + a1
            for n in ("clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"):
                J[f"{n}_{side}"] = J[f"{n}_{side}"] * m
            for f in (1, 2, 3, 4, 5):
                for j in (1, 2, 3, 4):
                    J[f"f{f}{j}_{side}"] = J[f"f{f}{j}_{side}"] * m
        # Everybody's points, each pulled by its bones.
        W = b.W
        lost = W.sum(1) <= 0
        out = np.zeros_like(co)
        for i, n in enumerate(b.wbones):
            w = W[:, i]
            if not w.any():
                continue
            R, a, t = T[n]
            out += w[:, None] * ((co - a) @ R.T + t)
        out[lost] = co[lost]
        self._lost = lost
        for n in ("spine05", "spine03", "spine02", "neck01", "neck02", "head", "jaw"):
            J[n] = follow(n if n in done else "head", at(n))
        J["head_end"] = follow("head", at("head", "tail"))
        for side in SIDES:
            J[f"eye_{side}"] = follow("head", at(f"eye.{side}"))
        return out, J

    def _shut_mouth(self):
        """The base's lips stand a hair apart: the edge of the lower one is brought up to the upper one's."""
        q, inner = mouth_faces()
        lip = np.intersect1d(np.unique(q[inner]), np.unique(q[~inner]))
        V, k = self.V, self.height / 1.795
        out = q[~inner]
        rest = out[np.isin(out, lip).any(1)]
        top = np.zeros(len(V), bool)
        for v in lip:
            f = rest[(rest == v).any(1)]
            o = np.setdiff1d(np.unique(f), lip)
            top[v] = len(o) > 0 and V[o, 1].mean() > V[v, 1]
        U, L = lip[top[lip]], lip[~top[lip]]
        U, L = U[np.argsort(V[U, 0])], L[np.argsort(V[L, 0])]
        yu, yl = np.interp(V[:, 0], V[U, 0], V[U, 1]), np.interp(V[:, 0], V[L, 0], V[L, 1])
        gap = np.maximum(yu - yl, 0) + 0.0003 * k
        zf = np.interp(V[:, 0], V[L, 0], V[L, 2])
        wide = 1 - S(np.abs(V[:, 0]), 0.80 * np.abs(V[lip, 0]).max(), 1.02 * np.abs(V[lip, 0]).max())
        near = wide * (1 - S(np.abs(V[:, 2] - zf), 0.006 * k, 0.018 * k))
        mid = 0.45 * yu + 0.55 * yl
        low = V[:, 1] < mid
        up = near * ~low * np.exp(-(((V[:, 1] - yu) / (0.0045 * k)) ** 2))
        dn = near * low * np.exp(-(((V[:, 1] - yl) / (0.0065 * k)) ** 2))
        V[:, 1] += (gap + 0.0006 * k) * (0.80 * dn - 0.46 * up)

    # -- the rig's joints

    def _points(self):
        """Where each bone starts, in this body."""
        J = self.J
        P = {}
        hip = 0.5 * (J["thigh_L"] + J["thigh_R"]) - np.array([0, 0.022, 0]) * (self.height / 1.795)
        k = self.height / 1.795
        for s in SIDES:
            m = np.array([1, 1, 1]) if s == "L" else np.array([-1, 1, 1])
            for n in ("clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"):
                P[f"{n}_{s}"] = J[f"{n}_{s}"]
            # Theirs sits at the top of the hip bone's ball; ours is where a folded thigh turns.
            P[f"thigh_{s}"] = J[f"thigh_{s}"] + THIGH * m * 0.022 * k
            P[f"shoulder_{s}"], P[f"elbow_{s}"], P[f"seat_{s}"], P[f"knee_{s}"] = P[f"upperarm_{s}"], P[f"forearm_{s}"], P[f"thigh_{s}"], P[f"shin_{s}"]
            P[f"twist_{s}"] = 0.5 * (J[f"forearm_{s}"] + J[f"hand_{s}"])
            P[f"armtwist_{s}"] = 0.5 * (J[f"upperarm_{s}"] + J[f"forearm_{s}"])
            P[f"fingers_{s}"] = 0.4 * J[f"f31_{s}"] + 0.35 * J[f"f41_{s}"] + 0.25 * J[f"f21_{s}"]
            P[f"fingertips_{s}"] = 0.4 * J[f"f32_{s}"] + 0.35 * J[f"f42_{s}"] + 0.25 * J[f"f22_{s}"]
            P[f"thumb_{s}"] = J[f"f11_{s}"]
            P[f"pinky_{s}"] = J[f"f51_{s}"]
            P[f"cuff_{s}"] = P[f"thigh_{s}"] + (P[f"shin_{s}"] - P[f"thigh_{s}"]) * 0.366
            P[f"eye_{s}"] = P[f"lid_{s}"] = J[f"eye_{s}"]
            P[f"brow_{s}"] = J[f"eye_{s}"] + np.array([0.004, 0.022, 0.01]) * k * m
            P[f"mouth_{s}"] = J["head"] + np.array([0.026, -0.052, 0.07]) * k * m
        zero = lambda v: np.array([0.0, v[1], v[2]])
        P["hips"] = zero(hip + [0, 0.027 * k, 0])
        P["spine"] = zero(0.45 * J["spine05"] + 0.55 * J["spine03"])
        P["chest"] = zero(J["spine02"])
        P["neck"] = zero(J["neck01"] + np.array([0, -0.045, -0.02]) * k)
        P["head"] = zero(J["head"] + np.array([0, -0.035, -0.02]) * k)
        P["jaw"] = zero(J["jaw"])
        h = J["head_end"]
        P["hair_1"] = np.array([0, h[1] - 0.120 * k, h[2] - 0.112 * k])
        P["hair_2"] = P["hair_1"] + np.array([0, -0.067, -0.016]) * k
        P["hair_3"] = P["hair_2"] + np.array([0, -0.066, 0.0]) * k
        P["hem_F"] = np.array([0, P["spine"][1] + 0.06 * k, 0.11 * k])
        P["hem_B"] = np.array([0, P["spine"][1] + 0.06 * k, -0.12 * k])
        return P

    # -- the weights

    def _weigh(self):
        """
        Theirs, brought together on our bones. At a shoulder, an elbow, a hip
        and a knee the middle share goes to the half-way bone: a joint is then
        two small bends and keeps its roundness.
        """
        b = Base.get()
        W = b.W
        n = len(W)
        out = np.zeros((n, len(BONES)))
        col = {k: W[:, i] for i, k in enumerate(b.wbones)}
        take = lambda *names: sum((col[k] for k in names if k in col), np.zeros(n))
        V, P = self.V, self.points
        put = lambda bone, w: out.__setitem__((slice(None), BI[bone]), out[:, BI[bone]] + w)
        k = self.height / 1.795
        y = V[:, 1]
        # The trunk: theirs has five bones, ours three. By height, so that it bends evenly.
        trunk = take("root", "pelvis.L", "pelvis.R", "spine05", "spine04", "spine03", "spine02", "breast.L", "breast.R", "spine01")
        a = S(y, P["spine"][1] - 0.075 * k, P["spine"][1] + 0.075 * k)
        c = S(y, P["chest"][1] - 0.085 * k, P["chest"][1] + 0.085 * k)
        put("hips", trunk * (1 - a))
        put("spine", trunk * a * (1 - c))
        put("chest", trunk * a * c)
        put("neck", take("neck01", "neck02") + 0.5 * take("neck03"))
        face = 0.5 * take("neck03")
        for i, nme in enumerate(b.wbones):
            w = W[:, i]
            line = [nme]
            while line[-1] is not None:
                line.append(b.skel["bones"][line[-1]]["parent"])
            if "head" not in line:
                continue
            side = nme[-1]
            if "jaw" in line:
                put("jaw", w)
            elif nme.startswith("orbicularis03"):
                put(f"lid_{side}", w)
            elif nme.startswith("oculi01"):
                put(f"brow_{side}", w * 0.85)
                face = face + w * 0.15
            elif nme.startswith("levator05"):
                # The corner of the mouth hangs between the jaws.
                put(f"mouth_{side}", w * 0.6)
                put("jaw", w * 0.3)
                face = face + w * 0.1
            elif nme.startswith(("risorius03", "oris03")):
                put(f"mouth_{side}", w * 0.4)
                face = face + w * 0.6
            else:
                face = face + w
        put("head", face)
        for s in SIDES:
            t = lambda *names: take(*[f"{q}.{s}" for q in names])
            clav, arm, fore, hand = t("clavicle", "shoulder01"), t("upperarm01", "upperarm02"), t("lowerarm01", "lowerarm02"), t("wrist", "metacarpal1", "metacarpal2", "metacarpal3", "metacarpal4")
            fing = [t(*[f"finger{f}-{j}" for j in (1, 2, 3)]) for f in range(1, 6)]
            put(f"clavicle_{s}", clav)
            # How far down each limb a point lies, 0..1.
            L = lambda p0, p1: ((V - P[p0]) @ (P[p1] - P[p0])) / np.dot(P[p1] - P[p0], P[p1] - P[p0])
            la, lf = L(f"upperarm_{s}", f"forearm_{s}"), L(f"forearm_{s}", f"hand_{s}")
            put(f"upperarm_{s}", arm)
            tw = S(lf, 0.18, 0.92)
            put(f"forearm_{s}", fore * (1 - tw))
            put(f"twist_{s}", fore * tw)
            put(f"hand_{s}", hand)
            put(f"thumb_{s}", fing[0])
            for f in (2, 3, 4, 5):
                w1, w2 = t(f"finger{f}-1"), t(f"finger{f}-2", f"finger{f}-3")
                root = "pinky" if f == 5 else "fingers"
                put(f"{root}_{s}", w1 + (w2 if f == 5 else 0))
                if f != 5:
                    put(f"fingertips_{s}", w2)
            thigh, shin = t("upperleg01", "upperleg02"), t("lowerleg01", "lowerleg02")
            foot = t("foot")
            toes = t(*[f"toe{i}-{j}" for i in range(1, 6) for j in (1, 2, 3)])
            put(f"thigh_{s}", thigh)
            put(f"shin_{s}", shin)
            put(f"foot_{s}", foot)
            put(f"toe_{s}", toes)
        for s in SIDES:
            halve(out, "clavicle_" + s, "upperarm_" + s, "shoulder_" + s)
            halve(out, "upperarm_" + s, "forearm_" + s, "elbow_" + s)
            halve(out, "hips", "thigh_" + s, "seat_" + s)
            halve(out, "thigh_" + s, "shin_" + s, "knee_" + s)
        t = out.sum(1, keepdims=True)
        lost = t[:, 0] <= 1e-6
        out = out / np.maximum(t, 1e-9)
        out[lost] = 0
        out[lost, BI["hips"]] = 1
        return out


def halve(W, a, b, h):
    """Where a gives way to b, let the middle belong to h, which turns half as far."""
    wa, wb = W[:, BI[a]].copy(), W[:, BI[b]].copy()
    s = wa + wb
    t = np.where(s > 1e-9, wb / np.maximum(s, 1e-9), 0)
    m = (wb > 1e-6) & (wa > 1e-6)
    W[m, BI[a]] = (s * np.maximum(0, 1 - 2 * t))[m]
    W[m, BI[b]] = (s * np.maximum(0, 2 * t - 1))[m]
    W[m, BI[h]] += (s * (1 - np.abs(2 * t - 1)))[m]


def four(W):
    """The four bones that matter to each point: which, and how much (they sum to one)."""
    k = np.argsort(-W, 1)[:, :4]
    w = np.take_along_axis(W, k, 1)
    w = np.where(w < 0.004, 0, w)
    w = w / np.maximum(w.sum(1, keepdims=True), 1e-9)
    k = np.where(w > 0, k, 0)
    return k, w


# ---------------------------------------------------------------- thinning --

THIN = """
import { readFileSync, writeFileSync } from "node:fs";
const { MeshoptSimplifier: M } = await import(process.argv[4]);
await M.ready;
const h = JSON.parse(readFileSync(process.argv[2] + ".json", "utf8"));
const b = readFileSync(process.argv[2]);
const take = (T, at, n) => new T(b.buffer.slice(b.byteOffset + at, b.byteOffset + at + n * T.BYTES_PER_ELEMENT));
let at = 0;
const ix = take(Uint32Array, at, h.nf * 3); at += h.nf * 12;
const pos = take(Float32Array, at, h.nv * 3); at += h.nv * 12;
const att = take(Float32Array, at, h.nv * h.na); at += h.nv * h.na * 4;
const lock = take(Uint8Array, at, h.nv);
const [out] = M.simplifyWithAttributes(ix, pos, 3, att, h.na, h.weights, lock, h.target * 3, h.error, h.flags);
writeFileSync(process.argv[3], Buffer.from(out.buffer, out.byteOffset, out.byteLength));
"""


def thin(V, F, target, attrs=None, weights=(), lock=None, error=1.0, flags=()):
    """
    Fewer triangles over a choice of the same points, so weights, colours and
    places on the picture stay what they were. V may be stretched where more
    should be kept: only F comes back.
    """
    if len(F) <= target:
        return F
    n = len(V)
    A = np.zeros((n, 1), np.float32) if attrs is None else np.asarray(attrs, np.float32).reshape(n, -1)
    w = list(weights) if len(weights) else [0.0] * A.shape[1]
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, js = (os.path.join(tmp, x) for x in ("in", "out", "thin.mjs"))
        with open(src, "wb") as f:
            f.write(np.asarray(F, np.uint32).tobytes())
            f.write(np.asarray(V, np.float32).tobytes())
            f.write(A.tobytes())
            f.write((np.zeros(n, np.uint8) if lock is None else np.asarray(lock, np.uint8)).tobytes())
        json.dump(dict(nf=len(F), nv=n, na=A.shape[1], weights=w, target=int(target), error=error, flags=list(flags)), open(src + ".json", "w"))
        open(js, "w").write(THIN)
        lib = os.path.join(REPO, "node_modules", "meshoptimizer", "meshopt_simplifier.js")
        subprocess.run(["node", js, src, dst, "file://" + lib], check=True)
        return np.fromfile(dst, np.uint32).reshape(-1, 3).astype(int)


def tris(q, *others):
    """Quads as triangles, and whatever goes with their corners."""
    cut = lambda a: np.concatenate([a[:, [0, 1, 2]], a[:, [0, 2, 3]]])
    return (cut(q),) + tuple(cut(a) for a in others) if others else cut(q)


def weld(F, FU):
    """Corners that share both the point and its place on the picture become one. Gives the faces and, for each new point, which point and which place."""
    n = int(FU.max()) + 1
    u, inv = np.unique(F.ravel().astype(np.int64) * n + FU.ravel(), return_inverse=True)
    return inv.reshape(-1, 3), u // n, u % n


# -------------------------------------------------------------------- light --


class Rays:
    """A mesh to shoot at."""

    def __init__(self, *meshes):
        from embreex import rtcore_scene
        from embreex.mesh_construction import TriangleMesh

        P, F, n = [], [], 0
        for V, T in meshes:
            P.append(np.asarray(V, np.float32))
            F.append(np.asarray(T, np.int32) + n)
            n += len(V)
        self.p, self.t = np.ascontiguousarray(np.concatenate(P), np.float32), np.ascontiguousarray(np.concatenate(F), np.int32)
        self.s = rtcore_scene.EmbreeScene()
        TriangleMesh(self.s, self.p, self.t)

    def far(self, o, d):
        """How far to the first thing that way; 1e37 when there is none."""
        return self.s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), query="DISTANCE")

    def what(self, o, d):
        """Which triangle is hit first; -1 none."""
        return self.s.run(np.ascontiguousarray(o, np.float32), np.ascontiguousarray(d, np.float32), query="INTERSECT")


def dome(n):
    """Directions over the hemisphere round +z, more of them near the top: each stands for as much light as any other."""
    i = np.arange(n) + 0.5
    r = np.sqrt(i / n)
    a = i * math.pi * (3 - math.sqrt(5))
    return np.stack([r * np.cos(a), r * np.sin(a), np.sqrt(np.maximum(0, 1 - r * r))], 1)


def openness(P, N, rays, n=64, reach=0.35, off=0.0008):
    """0 shut in, 1 under open sky: near things count more than far ones."""
    N = unit(N)
    a = np.where(np.abs(N[:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]])
    X = unit(np.cross(a, N))
    Y = np.cross(N, X)
    D = dome(n)
    out = np.zeros(len(P))
    o = np.asarray(P) + N * off
    for d in D:
        w = X * d[0] + Y * d[1] + N * d[2]
        t = rays.far(o, w)
        out += (np.minimum(t, reach) / reach) ** 0.6
    return out / n


# ------------------------------------------------------------------ pictures --


@njit(cache=True)
def raster(T, size, pad):
    """Which triangle covers each texel, and where in it. T: corners in texels. A texel up to `pad` outside still counts."""
    own = np.full((size, size), -1, np.int32)
    bar = np.zeros((size, size, 3), np.float32)
    best = np.full((size, size), 1e9, np.float32)
    for t in range(len(T)):
        ax, ay, bx, by, cx, cy = T[t, 0, 0], T[t, 0, 1], T[t, 1, 0], T[t, 1, 1], T[t, 2, 0], T[t, 2, 1]
        area = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(area) < 1e-12:
            continue
        x0, x1 = max(0, int(math.floor(min(ax, bx, cx) - pad))), min(size - 1, int(math.ceil(max(ax, bx, cx) + pad)))
        y0, y1 = max(0, int(math.floor(min(ay, by, cy) - pad))), min(size - 1, int(math.ceil(max(ay, by, cy) + pad)))
        la = math.hypot(bx - cx, by - cy) / abs(area)
        lb = math.hypot(cx - ax, cy - ay) / abs(area)
        lc = math.hypot(ax - bx, ay - by) / abs(area)
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                px, py = x + 0.5, y + 0.5
                u = ((bx - px) * (cy - py) - (cx - px) * (by - py)) / area
                v = ((cx - px) * (ay - py) - (ax - px) * (cy - py)) / area
                w = 1 - u - v
                # How far outside, in texels.
                out = max(-u / la, -v / lb, -w / lc)
                if out > pad or out >= best[y, x]:
                    continue
                best[y, x] = max(out, 0.0) if out > 0 else -1.0
                u, v, w = max(u, 0.0), max(v, 0.0), max(w, 0.0)
                s = u + v + w
                own[y, x] = t
                bar[y, x, 0], bar[y, x, 1], bar[y, x, 2] = u / s, v / s, w / s
    return own, bar


@njit(cache=True)
def spots(P, cell, r0, r1, seed, D):
    """
    Dots strewn through space: a point somewhere in each cell, there with the
    chance D says, as big as it happens to be. Gives how much of a dot each
    place is, 0..1.
    """
    out = np.zeros(len(P), np.float32)
    for i in range(len(P)):
        if D[i] <= 0:
            continue
        x, y, z = P[i, 0] / cell, P[i, 1] / cell, P[i, 2] / cell
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        m = 0.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    jx, jy, jz = ix + a, iy + b, iz + c
                    if _hash(jx, jy, jz, seed) > D[i]:
                        continue
                    dx = (jx + _hash(jx, jy, jz, seed + 1) - x) * cell
                    dy = (jy + _hash(jx, jy, jz, seed + 2) - y) * cell
                    dz = (jz + _hash(jx, jy, jz, seed + 3) - z) * cell
                    r = r0 + (r1 - r0) * _hash(jx, jy, jz, seed + 4) ** 2
                    d = math.sqrt(dx * dx + dy * dy + dz * dz) / r
                    if d < 1:
                        k = (1 - d * d) * (0.55 + 0.45 * _hash(jx, jy, jz, seed + 5))
                        if k > m:
                            m = k
        out[i] = m
    return out


@njit(cache=True)
def cells(P, cell, seed):
    """Distance to the nearest and the next of a scatter of points, in cells: skin is a net between such points."""
    out = np.zeros((len(P), 2), np.float32)
    for i in range(len(P)):
        x, y, z = P[i, 0] / cell, P[i, 1] / cell, P[i, 2] / cell
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        f1, f2 = 9.0, 9.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    jx, jy, jz = ix + a, iy + b, iz + c
                    dx = jx + _hash(jx, jy, jz, seed + 1) - x
                    dy = jy + _hash(jx, jy, jz, seed + 2) - y
                    dz = jz + _hash(jx, jy, jz, seed + 3) - z
                    d = dx * dx + dy * dy + dz * dz
                    if d < f1:
                        f1, f2 = d, f1
                    elif d < f2:
                        f2 = d
        out[i, 0], out[i, 1] = math.sqrt(f1), math.sqrt(f2)
    return out


def fill(img, ok):
    """Outside the islands: the nearest paint, so that no small picture ever bleeds dark."""
    from scipy.ndimage import distance_transform_edt

    idx = tuple(distance_transform_edt(~ok, return_distances=False, return_indices=True))
    return img[idx]


def read(path, size=None):
    """A picture as sRGB 0..1."""
    from PIL import Image

    im = Image.open(path)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") and "A" in im.convert("RGBA").getbands() and path.endswith(".png") else "RGB")
    if size and im.size[0] != size:
        im = im.resize((size, size), Image.LANCZOS)
    return np.asarray(im, np.float32) / 255


def sample(img, uv):
    """A picture read at places (0..1, v down), smoothly."""
    h, w = img.shape[:2]
    x, y = np.clip(uv[:, 0], 0, 1) * w - 0.5, np.clip(uv[:, 1], 0, 1) * h - 0.5
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - x0)[:, None], (y - y0)[:, None]
    g = lambda i, j: img[np.clip(j, 0, h - 1), np.clip(i, 0, w - 1)]
    return (g(x0, y0) * (1 - fx) + g(x0 + 1, y0) * fx) * (1 - fy) + (g(x0, y0 + 1) * (1 - fx) + g(x0 + 1, y0 + 1) * fx) * fy


def tangents(V, N, F, UV, tri, bar):
    """
    Across and down the picture on each texel, and the smooth normal there:
    the frame three.js builds for itself when a mesh brings no tangents.
    """
    P, Q = V[F], UV[F]
    e1, e2 = P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]
    d1, d2 = Q[:, 1] - Q[:, 0], Q[:, 2] - Q[:, 0]
    n = unit((N[F[tri]] * bar[..., None]).sum(1)).astype(np.float32)
    a, b = np.cross(e2[tri], n), np.cross(n, e1[tri])
    D = np.maximum(np.linalg.norm(np.cross(e1, e2), axis=1), 1e-12)[tri][:, None]
    T = (a * d1[tri, 0:1] + b * d2[tri, 0:1]) / D
    B = (a * d1[tri, 1:2] + b * d2[tri, 1:2]) / D
    return T.astype(np.float32), B.astype(np.float32), n


def normal_picture(T, B, n, want):
    """The wanted normals said in that frame, 0..1 as glTF writes them."""
    s = 1 / np.sqrt(np.maximum(np.maximum((T * T).sum(1), (B * B).sum(1)), 1e-20))[:, None]
    T, B = T * s, B * s
    tt, bb, tb = (T * T).sum(1), (B * B).sum(1), (T * B).sum(1)
    x, y, z = (want * T).sum(1), (want * B).sum(1), (want * n).sum(1)
    det = np.maximum(tt * bb - tb * tb, 1e-6)
    m = np.stack([(x * bb - y * tb) / det, (y * tt - x * tb) / det, np.maximum(z, 0.15)], 1)
    m = m / np.linalg.norm(m, axis=1, keepdims=True)
    # Down the picture is up in the file.
    return np.stack([m[:, 0], -m[:, 1], m[:, 2]], 1) * 0.5 + 0.5


# --------------------------------------------------------------------- skin --

EYE_AT = (0.7600, 0.8655, 0.1225)  # where the eye lies on the skin's picture: left, top, and how big
MOUTH_AT = (0.0125, 0.368, 0.39)  # where the inside of the mouth is moved to, and how small it gets
TEETH_AT = (0.8860, 0.8655, 0.0370, 0.1200)


def skin_uv():
    """The base's own unwrapping, tidied: the eye sockets are left out, the inside of the mouth is made small, and the room goes to the eyes and teeth."""
    b = Base.get()
    q, fu = b.faces("body")
    uv = np.stack([b.uv[:, 0], 1 - b.uv[:, 1]], 1)
    c = uv[fu].mean(1)
    # A piece of the back and the tip of a finger lie there too.
    head = b.co[q].mean(1)[:, 1] > 6.0
    socket = head & (c[:, 0] < 0.156) & (c[:, 1] > 0.36) & (c[:, 1] < 0.46)
    mouth = head & (c[:, 0] > 0.756) & (c[:, 1] > 0.862)
    at = np.unique(fu[mouth])
    uv = uv.copy()
    uv[at] = (uv[at] - [0.758, 0.864]) * MOUTH_AT[2] + MOUTH_AT[:2]
    return uv, ~socket, mouth[~socket]


def mouth_faces():
    """The body's quads, and which of them lie inside the mouth."""
    b = Base.get()
    q, fu = b.faces("body")
    c = np.stack([b.uv[:, 0], 1 - b.uv[:, 1]], 1)[fu].mean(1)
    return q, (b.co[q].mean(1)[:, 1] > 6.0) & (c[:, 0] > 0.756) & (c[:, 1] > 0.862)


def trunks(p, X, arms, waist=0.062, leg=0.052):
    """
    How far inside a pair of plain swimming trunks each place X (at rest) is,
    in metres, below nothing outside. They are painted on the skin itself, so
    that whatever is not put on, or has not come yet, there is always
    something. arms: how much of each place belongs to an arm.
    """
    k = p.height / 1.795
    P = p.points
    V = p.V[p.used]
    m = (np.abs(V[:, 0]) < 0.006 * k) & (V[:, 1] > P["shin_L"][1] + 0.1 * k) & (V[:, 1] < P["hips"][1])
    low = V[m][V[m][:, 1].argmin()]
    out = P["hips"][1] + waist * k + 0.22 * (X[:, 2] - 0.02 * k) - X[:, 1]
    for s, x in (("L", 1), ("R", -1)):
        a = P[f"thigh_{s}"]
        d = unit(P[f"shin_{s}"] - a)
        end = (low - a) @ d + leg * k
        own = X[:, 0] * x >= 0
        # A little higher at the outside and in front, as they are cut.
        edge = end - (X - a) @ d - 0.10 * np.maximum(X[:, 0] * x - 0.10 * k, 0)
        out = np.where(own, np.minimum(out, edge), out)
    return np.where(arms > 0.25, -1.0, out)


def stretched(p, F, d, rounds=14):
    """The body as it is under them: cloth goes straight over a hollow, it does not follow it down."""
    w = S(d, -0.002, 0.022)
    V = p.V.copy()
    for _ in range(rounds):
        n = normals(V, F)
        up = ((spread(V, F, 8) - V) * n).sum(1)
        V += n * (np.clip(up, 0, 0.004) * w)[:, None]
    used = np.zeros(len(V), bool)
    used[np.unique(F)] = True
    return np.where(used[:, None], V + normals(V, F) * (0.0008 * S(d, 0.0, 0.004))[:, None], p.V)


class Skin:
    """
    One body's surface: the full mesh, the light one the game draws, and
    everything that is painted on it.
    """

    def __init__(self, p, target=10200, size=2048, head=1.0, hands=0.55, **look):
        self.p, self.size, self.look = p, size, look
        b = Base.get()
        q, fu = b.faces("body")
        uv, keep, mouth = skin_uv()
        F0, FU = tris(q[keep], fu[keep])
        inner = np.concatenate([mouth, mouth])
        self.F0 = F0
        if look.get("trunks"):
            p.V = stretched(p, F0, trunks(p, p.V, self.arms()))
        self.N0 = normals(p.V, F0)
        F, vi, ti = weld(F0, FU)
        self.full = dict(V=p.V[vi], N=self.N0[vi], UV=uv[ti], F=F, vi=vi)
        # Stretched where more should be kept: the face, the hands. The inside of the mouth is hardly ever seen.
        V, N, W, UV = p.V[vi], self.N0[vi], p.W[vi], uv[ti]
        k = p.height / 1.795
        top = p.J["head_end"][1]
        X = V.copy()
        eye = 0.5 * (p.J["eye_L"] + p.J["eye_R"])
        at = np.array([0, eye[1] - 0.03 * k, eye[2] - 0.05 * k])
        w = S(V[:, 1], p.points["neck"][1], p.points["head"][1]) * head
        front = S(V[:, 2], at[2] - 0.02 * k, at[2] + 0.03 * k)
        X += (w * (0.55 + 0.75 * front))[:, None] * (V - at)
        for s in SIDES:
            h = W[:, [BI[f"{n}_{s}"] for n in ("hand", "fingers", "fingertips", "thumb", "pinky")]].sum(1)
            X += (h * hands)[:, None] * (V - p.points[f"hand_{s}"])
        lips = np.zeros(len(V), bool)
        lips[F[inner].ravel()] = True
        X[lips & ~np.isin(np.arange(len(V)), F[~inner].ravel())] *= 0.4
        # The line where the lips meet is kept point for point.
        edge = np.isin(vi, np.intersect1d(np.unique(F0[inner]), np.unique(F0[~inner])))
        T = thin(X, F, target, attrs=N, weights=[0.35] * 3, lock=edge)
        self.F, self.V, self.N, self.UV, self.W, self.src = compact(T, V, N, UV, W, vi)
        self.top = top
        names = [b.wbones.index(n) for n in ("oris01", "oris05", "oris03.L", "oris03.R", "oris07.L", "oris07.R")]
        lipv = b.W[:, names].sum(1) > 0.6
        lipf = p.V[lipv & (p.V[:, 2] > np.percentile(p.V[lipv, 2], 60))]
        self.mouth = np.array([0, np.median(lipf[:, 1]), lipf[:, 2].max()])

    def arms(self):
        """How much of each of the base's points hangs on an arm."""
        return self.p.W[:, [BI[f"{n}_{s}"] for n in ("upperarm", "armtwist", "elbow", "forearm", "twist", "hand", "fingers", "fingertips", "thumb", "pinky") if f"{n}_L" in BI for s in SIDES]].sum(1)

    # -- what each texel is

    def _texels(self):
        size, f = self.size, self.full
        tri, bar = raster((f["UV"] * size)[f["F"]].astype(np.float64), size, 1.6)
        ok = tri >= 0
        self.ok = ok
        self.tri, self.bar = tri[ok], bar[ok]
        self.X = self.of(self.p.V).astype(np.float32)

    def of(self, a):
        """Something known at the base's points, at each texel."""
        i = self.full["vi"][self.full["F"][self.tri]]
        a = np.asarray(a)
        return (a[i] * (self.bar if a.ndim == 1 else self.bar[..., None])).sum(1)

    def paint(self):
        """Colour (sRGB), normals, and what-rough-thin: three pictures."""
        p, look, size = self.p, self.look, self.size
        self._texels()
        b = Base.get()
        X, J, P = self.X, p.J, p.points
        k = p.height / 1.795
        W = {n: p.W[:, i] for n, i in BI.items()}
        both = lambda n: W[n + "_L"] + W[n + "_R"]
        mh = lambda *n: sum(b.W[:, b.wbones.index(q)] for q in n)
        lr = lambda *n: sum(mh(q + ".L") + mh(q + ".R") for q in n)
        N = unit(self.of(self.N0)).astype(np.float32)
        ax = np.abs(X[:, 0])
        y, z = X[:, 1], X[:, 2]
        eye = 0.5 * (J["eye_L"] + J["eye_R"])
        ex = abs(J["eye_L"][0])
        mouth = self.mouth
        face = eye[1] - mouth[1]
        headm = self.of(W["head"] + W["jaw"] + both("lid") + both("brow") + both("mouth"))
        # From the mouth (0) up to the eyes (1), and how far round towards the ear.
        up = (y - mouth[1]) / face
        side = np.degrees(np.arctan2(ax, z - (eye[2] - 0.085 * k)))

        # ---- colour
        pic = read(look["picture"], size)[..., :3]
        # What was written into its corner by those who gave it away is not skin.
        C = to_linear(pic[self.ok]).astype(np.float32)
        lum = np.zeros((size, size), np.float32)
        lum[self.ok] = C.mean(1)
        lum = fill(lum, self.ok)
        mean = np.median(C[headm < 0.1], 0)
        tone = np.asarray(look.get("tone", mean))
        C *= tone / mean
        n1, n2, n3 = fbm(X * 14, 3, 3), fbm(X * 60, 5, 3), fbm(X * 320, 7, 2)
        red = C[:, 0] / np.maximum(C[:, 1], 1e-4)
        near = np.linalg.norm((X - mouth) * [1, 1, 0.7], axis=1)
        base_red = np.median(red[(headm > 0.9) & (near < 0.06 * k) & (near > 0.035 * k)]) if (headm > 0.9).any() else 1.8
        lips = S(red / base_red, 1.10, 1.30) * (1 - S(near, 0.030 * k, 0.036 * k)) * (headm > 0.9)
        # The photograph's scalp is patched where hair was taken away: one even skin instead.
        hair = headm * S(up + 0.010 * (side - 60) * (side > 60) * (side < 95) + 0.9 * S(side, 84, 100), 1.75, 2.0) * (1 - S(np.abs(up - 0.6), 0.9, 0.7) * S(side, 70, 80) * (1 - S(side, 100, 112)))
        ref = np.median(C[(headm > 0.9) & (np.abs(up - 1.5) < 0.15) & (side < 25)], 0) if ((headm > 0.9) & (np.abs(up - 1.5) < 0.15) & (side < 25)).any() else tone
        C = mix(C, ref * (0.94 + 0.12 * n1)[:, None], hair * 0.9)
        temple = headm * S(side, 48, 62) * S(up, 0.80, 1.05) * (1 - S(side, 118, 128)) * (1 - S(ax, 0.074 * k, 0.082 * k))
        dim = S(C.mean(1) / ref.mean(), 1.0, 0.86)
        C = mix(C, ref * (0.92 + 0.12 * n1)[:, None], np.clip(temple * dim * 1.4, 0, 1) * 0.92)
        # What is redder than the face as a whole is brought half way back: the sun and the blood are added below.
        r = C[:, 0] / np.maximum(C[:, 1:].mean(1), 1e-4)
        rr = np.median(r[(headm > 0.9) & (np.abs(up - 0.9) < 0.5) & (side > 20) & (side < 45)]) if (headm > 0.9).any() else 2.0
        calm = headm * (1 - lips) * np.clip(r / rr - 1, 0, 1) * look.get("calm", 0.65)
        C[:, 1:] *= (1 + calm)[:, None]
        # Sun: what looks up gets most, what is worn over gets none.
        tan = look.get("tan", 0.0)
        if tan:
            shade = 0.45 + 0.40 * S(N[:, 1], -0.5, 0.75) + 0.18 * (n1 - 0.5)
            shade += 0.22 * self.of(both("forearm") + both("twist") + both("hand") + both("elbow")) * S(N[:, 1] * 0.6 - N[:, 2] * 0.2 + 0.4, 0, 0.8)
            # Nose, cheekbones, brow.
            shade += headm * (0.20 * np.exp(-(((up - 0.62) / 0.26) ** 2)) * S(z, eye[2] - 0.02 * k, eye[2] + 0.012 * k) + 0.08)
            palm = self.of(both("hand") + both("fingers") + both("fingertips") + both("thumb") + both("pinky")) * S(-(N * np.where(X[:, :1] > 0, HAND_Y, mirror(HAND_Y))).sum(1), 0.1, 0.6)
            sole = self.of(both("foot") + both("toe")) * S(-N[:, 1], 0.25, 0.75)
            legs = self.of(both("thigh") + both("seat") + both("knee") + both("shin") + W["hips"])
            waist, hem = P["hips"][1] + 0.085 * k + 0.25 * (z - 0.02), P["shin_L"][1] + 0.115 * k
            inside = S(waist - y, -0.006 * k, 0.010 * k) * S(y - hem - 0.012 * k * (n1 - 0.5), -0.012 * k, 0.016 * k) * S(legs + S(waist - y, 0, 0.02) * (ax < 0.24 * k), 0.2, 0.5)
            pit = self.of(both("clavicle") + both("shoulder") + both("upperarm") + W["chest"]) * S(-N[:, 1], 0.0, 0.7)
            shade = np.clip(shade - 0.15 * pit, 0.1, 1.05)
            shade = shade * (1 - 0.80 * palm) * (1 - 0.85 * sole) * (1 - look.get("line", 0.80) * inside)
            deep = np.array(look.get("sun", (0.60, 0.44, 0.33)), np.float32)
            C *= 1 + (deep - 1) * (tan * shade)[:, None]
        # Blood close under the skin: joints, ears, nose, knuckles, heels.
        joints = np.zeros(len(X), np.float32)
        for s in SIDES:
            for n, r, back in (("shin", 0.055, 1), ("forearm", 0.045, -1), ("foot", 0.04, -1)):
                d = np.linalg.norm(X - P[f"{n}_{s}"] - np.array([0, 0, back * 0.045 * k]), axis=1)
                joints = np.maximum(joints, 0.8 * (1 - S(d, 0.0, r * k)))
            for f in "12345":
                for j in "12":
                    d = np.linalg.norm(X - J[f"f{f}{j}_{s}"] - (HAND_Y if s == "L" else mirror(HAND_Y)) * 0.009 * k, axis=1)
                    joints = np.maximum(joints, 0.75 * (1 - S(d, 0.002 * k, 0.012 * k)))
        ears = headm * S(ax, 0.070 * k, 0.082 * k) * (np.abs(up - 0.75) < 0.75)
        nose = headm * np.exp(-(((up - 0.36) / 0.20) ** 2)) * S(z, eye[2] + 0.012 * k, eye[2] + 0.034 * k)
        cheek = headm * np.exp(-(((up - 0.42) / 0.24) ** 2) - ((side - 33) / 15) ** 2)
        flush = np.clip(0.8 * joints + 0.6 * ears + 0.10 * nose + 0.34 * cheek, 0, 1) * (0.7 + 0.6 * n2) * look.get("flush", 1.0)
        C *= 1 + (np.array([1.04, 0.80, 0.76], np.float32) - 1) * flush[:, None]
        C *= (1 + 0.16 * (n1 - 0.5) + 0.12 * (n2 - 0.5) + 0.10 * (n3 - 0.5))[:, None]
        # Lips: his own, not painted ones.
        lc = np.array(look.get("lips", (0.90, 0.60, 0.56)), np.float32)
        lipcol = np.median(C[(near < 0.05 * k) & (near > 0.036 * k)], 0) * lc
        C = mix(C, lipcol * (0.92 + 0.3 * (n3 - 0.5))[:, None], lips * 0.75)
        # Freckles and moles.
        if look.get("freckles"):
            where = 0.55 * S(N[:, 1], 0.05, 0.8) * self.of(both("clavicle") + both("shoulder") + W["chest"] + 0.4 * both("upperarm") + 0.4 * W["neck"])
            where += 0.50 * headm * np.exp(-(((up - 0.52) / 0.24) ** 2)) * S(z, eye[2] - 0.03 * k, eye[2] + 0.01 * k) * (1 - lips)
            where += 0.22 * self.of(both("forearm") + both("twist")) * S(N[:, 1], -0.2, 0.6)
            where += 0.10 * S(y, P["chest"][1], P["neck"][1]) * (headm < 0.5)
            fr = np.maximum(spots(X, 0.0052, 0.0007, 0.0021, 11, (where * look["freckles"]).astype(np.float32)), 0.8 * spots(X, 0.0031, 0.0005, 0.0012, 23, (where * look["freckles"] * 0.8).astype(np.float32)))
            C *= 1 + (np.array([0.66, 0.50, 0.40], np.float32) - 1) * (S(fr, 0.02, 0.75) * 0.72)[:, None]
        body = np.ones(len(X), np.float32) * (1 - 0.6 * headm)
        mole = spots(X, 0.085, 0.0010, 0.0026, 37, body * look.get("moles", 0.5))
        C *= 1 + (np.array([0.34, 0.22, 0.17], np.float32) - 1) * (S(mole, 0.05, 0.4) * 0.8)[:, None]
        # Hair too fine to be drawn one by one: shins, forearms.
        fuzz = np.zeros(len(X), np.float32)
        if look.get("fuzz"):
            for s in SIDES:
                for a, c, m, turn in (("forearm", "hand", self.of(W[f"forearm_{s}"] + W[f"twist_{s}"]), 1), ("shin", "foot", self.of(W[f"shin_{s}"] + 0.5 * W[f"knee_{s}"]), 1), ("thigh", "shin", 0.6 * self.of(W[f"thigh_{s}"]) * S(P["shin_L"][1] + 0.20 * k - y, 0, 0.12 * k), 1)):
                    d = unit(P[f"{c}_{s}"] - P[f"{a}_{s}"])
                    r = X - P[f"{a}_{s}"]
                    t = r @ d
                    f = r - t[:, None] * d
                    e1 = unit(np.cross(d, [0.3, 0.1, 1.0]))
                    e2 = np.cross(d, e1)
                    an = np.arctan2(f @ e2, f @ e1) * 0.045 * k
                    wave = 0.004 * np.sin(t * 60 + an * 90)
                    q = np.stack([t / 0.010, (an + wave) / 0.00105, np.full(len(t), 7.0 * (s == "L"))], 1)
                    h = S(value_noise(q, 71), 0.70, 0.93) * S(value_noise(q * [0.31, 0.7, 1] + 40, 73), 0.35, 0.6)
                    fuzz = np.maximum(fuzz, h * m)
            fc = np.array(look.get("fuzz_colour", (0.42, 0.27, 0.14)), np.float32)
            C = mix(C, C * 0.45 + fc * 0.18, fuzz * look["fuzz"])
        # Beard: where it grows, and what of it one sees.
        jaw = mouth[1] - y
        grow = headm * S(0.30 + 0.62 * S(side, 50, 84) - up, -0.10, 0.10) * S(0.060 * k + 0.02 * k * S(side, 20, 70) - jaw, -0.02 * k, 0.015 * k) * (1 - S(side, 88, 98))
        grow = np.maximum(grow, self.of(W["neck"]) * S(0.075 * k - jaw, 0, 0.03 * k) * S(z, eye[2] - 0.09 * k, eye[2] - 0.03 * k) * 0.8)
        grow *= 1 - 0.55 * np.exp(-(((side - 24) / 9) ** 2)) * np.exp(-(((up - 0.02) / 0.22) ** 2))
        grow *= (1 - lips) * S(near, 0.012 * k, 0.020 * k)
        self.grow = grow
        stub = np.zeros(len(X), np.float32)
        if look.get("stubble"):
            stub = spots(X, 0.00125, 0.00040, 0.00072, 53, (0.85 * grow).astype(np.float32))
            sc = np.array(look.get("stubble_colour", (0.16, 0.10, 0.065)), np.float32)
            soft = S(grow, 0.05, 0.9) * (0.55 + 0.7 * (n2 - 0.2))
            C = mix(C, C * 0.62 + sc * 0.22, soft * 0.55 * look["stubble"])
            C = mix(C, sc, S(stub, 0.05, 0.6) * 0.62 * look["stubble"])
        # Brows, from the photographed ones.
        brow = np.zeros(len(X), np.float32)
        if look.get("brow"):
            brow = self._brow(look["brow"], headm, eye)
            bc = np.array(look.get("brow_colour", (0.12, 0.075, 0.042)), np.float32)
            C = mix(C, bc * (0.75 + 0.8 * n3[:, None]), np.clip(brow * look.get("brow_weight", 1.0), 0, 0.97))
        # The rim of the lids: pink and wet below, dark above where the lashes stand.
        up_rim, low_rim = self._rims(eye, headm)
        C *= 1 + (np.array([0.80, 0.52, 0.48], np.float32) - 1) * (low_rim * 0.75)[:, None]
        C *= 1 + (np.array([0.16, 0.10, 0.08], np.float32) - 1) * (up_rim * look.get("lash", 0.80))[:, None]
        # What he has on when he has nothing on.
        on = np.zeros(len(X), np.float32)
        if look.get("trunks"):
            d = trunks(p, X, self.of(self.arms())).astype(np.float32)
            on = S(d, -0.0008, 0.0008)
            knit = np.sin(X[:, 0] / 0.0016 * 6.283) * np.sin(y / 0.0016 * 6.283)
            stitch = np.exp(-(((d - 0.015) / 0.0011) ** 2)) + np.exp(-(((d - 0.0185) / 0.0011) ** 2))
            cc = np.array(look["trunks"], np.float32) * (1 + 0.22 * (n2 - 0.5) + 0.18 * (n1 - 0.5) + 0.05 * knit + 0.9 * np.clip(stitch, 0, 1) * (0.5 + 0.5 * np.sin((X[:, 0] + z) / 0.0032 * 6.283)))[:, None]
            C = mix(C, cc, on)
            on_h = 0.0009 * on - 0.00035 * on * np.clip(stitch, 0, 1) + 0.00006 * on * knit
        # Folds and holes: the photograph has a little of it, the sun shows the rest.
        rays = Rays((p.V, self.F0))
        ao = openness(p.V[np.unique(self.F0)], self.N0[np.unique(self.F0)], rays, 72, 0.055 * k, 0.0006)
        full = np.ones(len(p.V))
        full[np.unique(self.F0)] = ao
        self.near_ao = full
        shut = self.of(full)
        dark = np.stack([shut**0.55, shut**0.95, shut**1.05], 1)
        C *= 0.12 + 0.88 * np.clip(dark * 1.12, 0, 1)
        if look.get("after"):
            C = look["after"](self, C, dict(up=up, side=side, headm=headm, lips=lips, near=near, eye=eye, mouth=mouth, k=k, N=N, n1=n1, n2=n2, n3=n3))

        # ---- how rough, how thin
        R = np.full(len(X), 0.56, np.float32) + 0.10 * (n2 - 0.5)
        R -= 0.10 * headm * np.exp(-(((up - 0.85) / 0.75) ** 2)) * S(-side, -40, -8)
        R -= 0.05 * nose
        R += 0.10 * joints
        R = mix(R, 0.40, lips)
        R += 0.10 * S(grow, 0.1, 0.9) * (look.get("stubble", 0) > 0)
        if tan:
            R += 0.10 * palm + 0.14 * sole
        used = np.unique(self.F0)
        o = p.V[used] - self.N0[used] * 0.0006
        t = np.zeros(len(used))
        for d in dome(24):
            a = np.where(np.abs(self.N0[used][:, 1:2]) < 0.9, [[0.0, 1, 0]], [[1.0, 0, 0]])
            U = unit(np.cross(a, self.N0[used]))
            w = -(U * d[0] * 0.6 + np.cross(self.N0[used], U) * d[1] * 0.6 + self.N0[used] * d[2])
            t += np.exp(-np.clip(rays.far(o, unit(w)), 0, 1) / (0.009 * k)) / 24
        th = np.zeros(len(p.V))
        th[used] = np.clip(t * 1.6, 0, 1)
        thinness = self.of(th) * (1 - on)
        R = mix(R, 0.74 + 0.1 * (n2 - 0.5), on)

        # ---- the small of the skin, m: pores, creases, the net between them
        net = cells(X, 0.0019 * k, 91)
        lattice = S(net[:, 1] - net[:, 0], 0.0, 0.32) - 1
        pore = cells(X, 0.00145 * k, 97)[:, 0]
        oily = headm * S(z, eye[2] - 0.03 * k, eye[2]) * np.exp(-(((up - 0.55) / 0.5) ** 2))
        h = 0.000045 * lattice * (0.5 + 0.8 * joints + 0.5 * (1 - headm))
        h = h - 0.000085 * oily * (1 - S(pore, 0.10, 0.42)) * (1 - lips)
        h += 0.00010 * (n3 - 0.5) + 0.00012 * (n2 - 0.5)
        h += 0.00018 * S(brow, 0.1, 0.8) * (0.5 + n3) + 0.00006 * stub + 0.00005 * fuzz
        # Lips are creased upright.
        h -= 0.00016 * lips * S(value_noise(np.stack([X[:, 0] / 0.0011, y / 0.009, z / 0.02], 1), 61), 0.55, 0.85)
        h += 0.0004 * S(mole, 0.05, 0.5)
        # What the photograph knows: its small lights and darks are bumps and wrinkles.
        from scipy.ndimage import gaussian_filter

        fine = gaussian_filter(lum, 0.8) - gaussian_filter(lum, 5.0)
        h += np.clip(fine[self.ok] / np.maximum(gaussian_filter(lum, 12)[self.ok], 0.05), -0.25, 0.25) * look.get("photo", 0.0010) * (1 - lips)
        if look.get("lines"):
            h += self._lines(X, up, side, headm, eye, k) * look["lines"]
        if look.get("trunks"):
            h = h * (1 - 0.9 * on) + on_h
        H = np.zeros((size, size), np.float32)
        H[self.ok] = h
        H = fill(H, self.ok)
        gu = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * size
        gv = (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 * size

        # ---- normals: the full body, its muscles drawn a little harder, seen from the light one
        soft = spread(p.V, self.F0, 14)
        hard = 0.75 - 0.55 * np.clip(W["head"] + W["jaw"] + both("lid") + both("brow") + both("mouth"), 0, 1) - 0.35 * np.clip(both("hand") + both("foot") + both("toe") + both("fingers") + both("fingertips") + both("thumb") + both("pinky"), 0, 1)
        sharp = p.V + (p.V - soft) * (hard * look.get("cut", 1.0))[:, None]
        Nh = unit(self.of(normals(sharp, self.F0)))
        lt, lb = raster((self.UV * size)[self.F].astype(np.float64), size, 3.0)
        ok2 = self.ok & (lt >= 0)
        T, B, n = tangents(self.V, self.N, self.F, self.UV, lt[ok2], lb[ok2])
        pick = ok2[self.ok]
        want = unit(Nh[pick] - (T * gu[ok2][:, None] + B * gv[ok2][:, None]))
        flat = np.zeros((size, size, 3), np.float32) + np.array([0.5, 0.5, 1.0], np.float32)
        flat[ok2] = normal_picture(T, B, n, want)

        col = np.zeros((size, size, 3), np.float32)
        col[self.ok] = to_srgb(np.clip(C, 0, 1))
        orm = np.zeros((size, size, 3), np.float32)
        orm[self.ok] = np.stack([np.zeros(len(R)), np.clip(R, 0.2, 1), thinness], 1)
        col, orm, flat = fill(col, self.ok), fill(orm, self.ok), fill(flat, ok2)
        self._mouthful(col, orm, flat)
        self._eye(col, orm, flat)
        return col, flat, orm

    def _rims(self, eye, headm):
        """How near each texel is to the edge of the upper and of the lower lid, 0..1."""
        from scipy.spatial import cKDTree

        p, k = self.p, self.p.height / 1.795
        F = self.F0
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
        u, n = np.unique(e, axis=0, return_counts=True)
        rim = u[n == 1]
        mid = p.V[rim].mean(1)
        rim = rim[(np.abs(mid[:, 1] - eye[1]) < 0.02 * k) & (mid[:, 2] > eye[2] - 0.02 * k)]
        out = [np.zeros(len(self.X), np.float32), np.zeros(len(self.X), np.float32)]
        if not len(rim):
            return out
        at = np.linspace(0, 1, 6)[None, :, None]
        P = (p.V[rim[:, 0]][:, None] * (1 - at) + p.V[rim[:, 1]][:, None] * at).reshape(-1, 3)
        near = np.nonzero((headm > 0.4) & (np.abs(self.X[:, 1] - eye[1]) < 0.025 * k) & (self.X[:, 2] > eye[2] - 0.03 * k))[0]
        d, i = cKDTree(P).query(self.X[near])
        # The corners of an eye lie at one height: above the line between them is the upper lid.
        for s in SIDES:
            m = P[:, 0] * (1 if s == "L" else -1) > 0
            Q = P[m]
            a, b = Q[Q[:, 0].argmin()], Q[Q[:, 0].argmax()]
            on = self.X[near][:, 0] * (1 if s == "L" else -1) > 0
            line = a[1] + (P[i][:, 0] - a[0]) / (b[0] - a[0]) * (b[1] - a[1])
            high = S(P[i][:, 1] - line, 0.0004 * k, 0.0022 * k)
            out[0][near[on]] = ((1 - S(d, 0.0012 * k, 0.0034 * k)) * high)[on]
            out[1][near[on]] = ((1 - S(d, 0.0008 * k, 0.0030 * k)) * (1 - high))[on]
        return out

    def _lines(self, X, up, side, headm, eye, k):
        """Lines the years draw: over the brow, beside the eyes, round the mouth. Metres deep, for a full measure of them."""
        h = np.zeros(len(X), np.float32)
        wob = 0.02 * (fbm(X * 40, 81, 2) - 0.5)
        fore = headm * S(up, 1.35, 1.5) * (1 - S(up, 2.0, 2.2)) * (1 - S(side, 30, 48))
        h -= 0.0004 * fore * S(np.sin((up + wob * 3 + 0.03 * np.cos(X[:, 0] * 60)) * 34), 0.72, 1.0)
        crow = headm * np.exp(-(((side - 47) / 9) ** 2)) * np.exp(-(((up - 0.98) / 0.22) ** 2))
        h -= 0.0004 * crow * S(np.sin((up - 0.98) / (0.35 + 0.02 * (side - 34)) * 22 + wob * 60), 0.6, 1.0)
        return h

    def _brow(self, name, headm, eye):
        """How much brow hair lies over each texel of the forehead."""
        path = os.path.join(DATA, "eyebrows", name, name)
        prox = Proxy(path + ".mhclo")
        V, F, uv = prox.on(self.p), prox.F, prox.uv
        pic = read(path + ".png")
        m = (headm > 0.8) & (np.linalg.norm((self.X - eye) * [0.6, 1, 0.6], axis=1) < 0.06)
        i = np.nonzero(m)[0]
        o = self.X[i]
        n = unit(self.of(self.N0)[i])
        rays = Rays((V, F))
        out = np.zeros(len(self.X), np.float32)
        t = np.minimum(rays.far(o - n * 0.004, n), rays.far(o + n * 0.02, -n))
        hit = rays.what(o - n * 0.004, n)
        good = (hit >= 0) & (t < 0.03)
        a = o[good] - n[good] * 0.004
        tri = V[F[hit[good]]]
        nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
        q = a + n[good] * (((tri[:, 0] - a) * nn).sum(1) / np.where(np.abs((n[good] * nn).sum(1)) < 1e-12, 1e-12, (n[good] * nn).sum(1)))[:, None]
        e0, e1, e2 = tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0], q - tri[:, 0]
        d00, d01, d11, d20, d21 = (e0 * e0).sum(1), (e0 * e1).sum(1), (e1 * e1).sum(1), (e2 * e0).sum(1), (e2 * e1).sum(1)
        den = np.maximum(d00 * d11 - d01 * d01, 1e-18)
        v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        at = uv[F[hit[good]]]
        out[i[good]] = sample(pic, at[:, 0] * (1 - v - w)[:, None] + at[:, 1] * v[:, None] + at[:, 2] * w[:, None])[:, 3]
        return out

    def _mouthful(self, col, orm, flat):
        """The inside of the mouth: dark and wet. And teeth, seen from in front, upper row over lower row."""
        n = self.size
        x0, y0 = int(MOUTH_AT[0] * n) - 4, int(MOUTH_AT[1] * n) - 4
        x1, y1 = x0 + int(0.166 * MOUTH_AT[2] * n) + 8, y0 + int(0.124 * MOUTH_AT[2] * n) + 8
        col[y0:y1, x0:x1] = to_srgb(np.array([0.10, 0.018, 0.016]))
        orm[y0:y1, x0:x1] = [0.5, 0.35, 0.3]
        flat[y0:y1, x0:x1] = [0.5, 0.5, 1]
        x0, y0, w, h = (int(round(v * n)) for v in TEETH_AT)
        v, u = np.mgrid[0:h, 0:w]
        u, v = (u + 0.5) / w, (v + 0.5) / h
        # Seven teeth from the middle to the back on each side; the picture holds one half of each row.
        edge = np.array([0.0, 0.20, 0.36, 0.51, 0.64, 0.76, 0.89, 1.0])
        i = np.clip(np.searchsorted(edge, u, "right") - 1, 0, 6)
        c, half = (edge[i] + edge[i + 1]) / 2, (edge[i + 1] - edge[i]) / 2
        t = (u - c) / half
        low = v > 0.5
        r = np.where(low, 1 - v, v) * 2  # 0 at the gum, 1 where the rows meet
        body = (1 - S(np.abs(t), 0.80, 1.0)) * S(r + 0.10 * (1 - t * t), 0.36, 0.44)
        tooth = np.array([0.70, 0.62, 0.50]) * (0.86 + 0.14 * r)[..., None]
        gum = np.array([0.36, 0.10, 0.09])
        gap = np.where((r > 0.40)[..., None], np.array([0.07, 0.025, 0.02]), gum)
        img = gap + (tooth - gap) * body[..., None]
        col[y0:y0 + h, x0:x0 + w] = to_srgb(img)
        orm[y0:y0 + h, x0:x0 + w] = [0.5, 0.22, 0.25]
        flat[y0:y0 + h, x0:x0 + w] = [0.5, 0.5, 1]

    def _eye(self, col, orm, flat):
        """An eye from straight ahead, out of the photographed ones: white, veins, iris; the ring round it darker, the white not quite white."""
        n = self.size
        x0, y0, s = int(EYE_AT[0] * n), int(EYE_AT[1] * n), int(EYE_AT[2] * n)
        pic = read(os.path.join(DATA, "eyes", "materials", self.look.get("eyes", "bluegreen") + "_eye.png"))[..., :3]
        v, u = np.mgrid[-3:s + 3, -3:s + 3]
        u, v = ((u + 0.5) / s - 0.5) * 2, ((v + 0.5) / s - 0.5) * 2
        r = np.sqrt(u * u + v * v)
        c = to_linear(sample(pic, np.stack([0.293 + u.ravel() * 0.285, 0.700 + v.ravel() * 0.285], 1)).reshape(*u.shape, 3))
        iris = 1 - S(r, 0.385, 0.415)
        grey = c.mean(2, keepdims=True)
        ic = np.array(self.look.get("iris", (1.0, 1.0, 1.0)))
        c = np.where(iris[..., None] > 0.5, mix(c, grey, self.look.get("iris_grey", 0.45)) * ic, c)
        # The dark ring, the pupil, and a white that is wet flesh and not chalk.
        c = c * (1 - 0.72 * np.exp(-(((r - 0.392) / 0.030) ** 2)))[..., None]
        c = c * (0.03 + 0.97 * S(r, 0.105, 0.135))[..., None]
        white = 1 - iris
        c = mix(c, c * np.array([0.93, 0.80, 0.74]) * 1.05, white * (0.25 + 0.75 * S(np.abs(u), 0.45, 0.95)))
        y1, x1 = y0 - 3 + c.shape[0], x0 - 3 + c.shape[1]
        col[y0 - 3:y1, x0 - 3:x1] = to_srgb(np.clip(c, 0, 1))
        orm[y0 - 3:y1, x0 - 3:x1] = np.stack([np.ones_like(r), 0.10 + 0.10 * white, 0.1 + 0 * r], 2)
        flat[y0 - 3:y1, x0 - 3:x1] = [0.5, 0.5, 1]

    # -- the parts that are not the base's own skin

    def eyes(self, around=12):
        """The front of each eyeball, clear bulge and all: V, N, UV, F, W, and how much light gets in under the lids."""
        p = self.p
        b = Base.get()
        out = []
        body = Rays((p.V, self.F0))
        for s, name in zip(SIDES, ("helper-l-eye", "helper-r-eye")):
            E = p.V[np.unique(b.faces(name)[0])]
            c, r = 0.5 * (E.min(0) + E.max(0)), 0.25 * (np.ptp(E[:, 0]) + np.ptp(E[:, 1]))
            at = np.radians([0, 6, 13, 19, 24, 31, 42, 58, 78])
            V, N, UV = [], [], []
            for i, a in enumerate(at):
                m = 1 if i == 0 else around
                for j in range(m):
                    t = 2 * math.pi * (j + 0.5 * (i % 2)) / m
                    d = np.array([math.sin(a) * math.cos(t), math.sin(a) * math.sin(t), math.cos(a)])
                    # The cornea stands out from the ball.
                    bulge = 0.055 * float(1 - S(a, 0.0, math.radians(25)))
                    V.append(c + d * r * (1 + bulge))
                    N.append(d)
                    q = d[:2] * [1 if s == "L" else -1, 1]
                    UV.append([EYE_AT[0] + EYE_AT[2] * (0.5 + 0.5 * q[0]), EYE_AT[1] + EYE_AT[2] * (0.5 - 0.5 * q[1])])
            F = [[0, 1 + j, 1 + (j + 1) % around] for j in range(around)]
            for i in range(1, len(at) - 1):
                a0, b0 = 1 + (i - 1) * around, 1 + i * around
                for j in range(around):
                    j1 = (j + 1) % around
                    if i % 2:
                        F += [[a0 + j, b0 + (j - 1) % around, b0 + j], [a0 + j, b0 + j, a0 + j1]]
                    else:
                        F += [[a0 + j, b0 + j, a0 + j1], [b0 + j, b0 + j1, a0 + j1]]
            V, N, UV, F = np.array(V), np.array(N), np.array(UV), np.array(F)
            f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            F[(f * N[F[:, 0]]).sum(1) < 0] = F[(f * N[F[:, 0]]).sum(1) < 0][:, ::-1]
            ao = openness(V, N, body, 64, 0.02 * p.height / 1.795, 0.0004)
            W = np.zeros((len(V), len(BONES)))
            W[:, BI[f"eye_{s}"]] = 1
            out.append((V, N, UV, F, W, ao))
        return out

    def teeth(self):
        """Two bows of teeth, upper and lower, simply the front of them."""
        p = self.p
        b = Base.get()
        out = []
        for low, name in enumerate(("helper-upper-teeth", "helper-lower-teeth")):
            E = p.V[np.unique(b.faces(name)[0])]
            lo, hi = E.min(0), E.max(0)
            zf, w = hi[2] - 0.0095 * p.height / 1.795, (hi[0] - lo[0]) / 2 * 0.86
            zb = lo[2]
            # They meet a little under the line of the lips, so that the upper row shows when he talks.
            meet = (lo[1] if not low else hi[1]) - (0.0030 if not low else 0.0022) * p.height / 1.795
            tall = 0.0125 * p.height / 1.795
            V, N, UV, F = [], [], [], []
            m = 7
            for i in range(-m, m + 1):
                a = i / m * math.radians(84)
                d = np.array([math.sin(a), 0, math.cos(a)])
                q = np.array([w * math.sin(a), 0, zb + (zf - zb) * math.cos(a)])
                u = abs(i) / m
                for j in (0, 1):
                    y = meet + (0.0004 if not low else -0.0004) + (tall if not low else -tall) * (1 - j)
                    V.append(q + [0, y, 0] - d * (0.0012 * (1 - j)))
                    N.append(d)
                    UV.append([TEETH_AT[0] + TEETH_AT[2] * u, TEETH_AT[1] + TEETH_AT[3] * (0.5 * j if not low else 1 - 0.5 * j)])
            for i in range(2 * m):
                a = 2 * i
                F += [[a, a + 1, a + 2], [a + 1, a + 3, a + 2]]
            V, N, UV, F = np.array(V), np.array(N), np.array(UV), np.array(F)
            f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
            bad = (f * N[F[:, 0]]).sum(1) < 0
            F[bad] = F[bad][:, ::-1]
            W = np.zeros((len(V), len(BONES)))
            W[:, BI["jaw" if low else "head"]] = 1
            out.append((V, N, UV, F, W, np.full(len(V), 0.22)))
        return out

    def whole(self):
        """Body, eyes and teeth as one mesh, with the light that reaches each point as its colour."""
        p = self.p
        rays = Rays((p.V, self.F0))
        ao = openness(self.V, self.N, rays, 96, 0.40 * p.height / 1.795, 0.001)
        parts = [(self.V, self.N, self.UV, self.F, self.W, ao)] + self.eyes() + self.teeth()
        n = np.cumsum([0] + [len(q[0]) for q in parts])
        V, N, UV, W, A = (np.concatenate([q[i] for q in parts]) for i in (0, 1, 2, 4, 5))
        F = np.concatenate([q[3] + k for q, k in zip(parts, n)])
        a = np.clip(0.18 + 0.82 * A, 0, 1)
        C = np.stack([a**0.80, a**1.04, a**1.14], 1)
        return dict(V=V, N=N, UV=UV, F=F, W=W, C=C, A=A)


class Proxy:
    """Something of theirs that is fitted to the base mesh point by point (a brow, a wig, a shoe)."""

    def __init__(self, path):
        lines = open(path, encoding="utf8", errors="replace").read().splitlines()
        self.scale = {}
        self.ref = []
        on = None
        for ln in lines:
            w = ln.split()
            if not w or w[0].startswith("#"):
                continue
            if w[0] in ("x_scale", "y_scale", "z_scale"):
                self.scale["xyz".index(w[0][0])] = (int(w[1]), int(w[2]), float(w[3]))
            elif w[0] == "obj_file":
                self.obj = w[1]
            elif w[0] == "verts":
                on = "verts"
            elif w[0] in ("weights", "delete_verts", "material", "z_depth", "shapekey", "tag"):
                on = None
            elif on == "verts" and (w[0].lstrip("-").isdigit()):
                self.ref.append([int(w[0]), 0, 1, 1.0, 0, 0, 0, 0, 0] if len(w) == 1 else [int(w[0]), int(w[1]), int(w[2])] + [float(v) for v in w[3:9]])
        self.ref = np.array(self.ref, float)
        z = np.load(path[:-6] + ".npz") if os.path.exists(path[:-6] + ".npz") else np.load(os.path.join(os.path.dirname(path), os.path.splitext(self.obj)[0] + ".npz"))
        q, fu = z["fvert"].astype(int), z["fuvs"].astype(int)
        T, U = [], []
        for a, c in zip(q, fu):
            T += [[a[0], a[1], a[2]]] + ([[a[0], a[2], a[3]]] if a[3] != a[0] and a[3] != a[2] else [])
            U += [[c[0], c[1], c[2]]] + ([[c[0], c[2], c[3]]] if a[3] != a[0] and a[3] != a[2] else [])
        self.F, self.vi, ti = weld(np.array(T), np.array(U))
        self.uv = np.stack([z["texco"][ti][:, 0], 1 - z["texco"][ti][:, 1]], 1).astype(float)

    def on(self, p):
        """Its points, worn by p."""
        r = self.ref
        i = r[:, :3].astype(int)
        d = r[:, 6:9].copy() * 0.1
        for a, (v0, v1, den) in self.scale.items():
            d[:, a] *= abs(p.V[v0, a] - p.V[v1, a]) / (den * 0.1)
        V = (p.V[i] * r[:, 3:6, None]).sum(1) + d
        self.base = i
        self.share = r[:, 3:6]
        return V[self.vi]

    def weights(self, p):
        """The body's own, where it lies on it."""
        W = (p.W[self.base] * self.share[..., None]).sum(1)
        W = np.maximum(W, 0)
        return (W / np.maximum(W.sum(1, keepdims=True), 1e-9))[self.vi]


# --------------------------------------------------------------------- hair --
#
# Hair is ribbons laid along curves that grow out of the scalp, are combed one
# way, fall, and lie on whatever is under them. All of it is cut from one grey
# picture of strands; the game gives it its colour.

LOCKS = [(0.004 + 0.128 * i, 0.122) for i in range(6)]  # full locks: left edge and width on the picture
WISPS = [(0.774, 0.064), (0.842, 0.064)]  # a few strands with air between them
LOCK_V = 0.84  # how far down the picture they go
LASHES = (0.914, 0.004, 0.082, 0.10)
CAP_V = (0.875, 0.996)  # the strip that goes all the way round: what covers the scalp under the locks


@njit(cache=True)
def _strand(img, x0, x1, y0, y1, w, l, amp, freq, ph, wrap):
    """One strand painted over what is there. img: light times cover, cover."""
    n = img.shape[1]
    for y in range(max(0, int(y0)), min(img.shape[0], int(y1))):
        t = (y - y0) / (y1 - y0)
        e = t * t * (3 - 2 * t)
        x = x0 + (x1 - x0) * e + amp * math.sin(freq * t + ph) * t
        hw = 0.5 * w * (1 - 0.75 * t * t) * min(1.0, (1 - t) * 7) + 0.12
        for px in range(int(math.floor(x - hw - 1)), int(math.ceil(x + hw + 1)) + 1):
            c = min(px + 1.0, x + hw) - max(float(px), x - hw)
            if c <= 0:
                continue
            c = min(c, 1.0)
            q = px % n if wrap else px
            if q < 0 or q >= n:
                continue
            u = (px + 0.5 - x) / max(hw, 0.5)
            s = l * (1 - 0.30 * min(1.0, u * u))
            img[y, q, 0] = img[y, q, 0] * (1 - c) + s * c
            img[y, q, 1] = img[y, q, 1] * (1 - c) + c


def strands(size=1024, seed=5):
    """The picture all hair is cut from: grey light and how much hair there is, RGBA."""
    n = size * 2
    rng = np.random.default_rng(seed)
    img = np.zeros((n, n, 2), np.float32)
    end = LOCK_V * n

    def lock(x, w, under, fine, close, ragged):
        a, b = x * n + 4, (x + w) * n - 4
        c, half = (a + b) / 2, (b - a) / 2
        for i in range(under + fine):
            low = i < under
            u = rng.uniform(-0.90, 0.90)
            tip = u * close + rng.normal(0, 0.10)
            tip = np.clip(tip, -0.9, 0.9)
            w0 = rng.uniform(7, 12) if low else rng.uniform(1.8, 4.2)
            l = rng.uniform(0.30, 0.46) if low else rng.uniform(0.50, 1.0) ** 0.9
            stop = end * (1 - ragged * rng.uniform(0, 1) ** 2.2)
            # Not all of them begin at the edge: a lock has no straight upper end.
            _strand(img, c + u * half, c + tip * half, end * 0.075 * rng.uniform(0, 1) * abs(rng.normal(0, 1)), stop, w0, l, rng.uniform(0, 0.05) * half * 2, rng.uniform(3, 9), rng.uniform(0, 6.28), False)

    for i, (x, w) in enumerate(LOCKS):
        lock(x, w, 26, 74 + 6 * (i % 3), 0.42 + 0.10 * (i % 3), 0.34 if i < 4 else 0.62)
    for x, w in WISPS:
        lock(x, w, 0, 15, 0.7, 0.5)
    # Lashes: thick where they grow, all leaning outwards.
    x, y, w, h = (v * n for v in LASHES)
    for i in range(22):
        u = (i + rng.uniform(0.2, 0.8)) / 22
        lean = 0.02 + 0.13 * (u - 0.25)
        _strand(img, x + u * w * 0.86 + 6, x + (u * 0.86 + lean) * w + 6, y, y + h * rng.uniform(0.55, 0.98), 3.6, 0.5, 0, 1, 0, False)
    a, b = CAP_V[0] * n, CAP_V[1] * n
    for i in range(1500):
        low = i < 700
        u = rng.uniform(0, n)
        stop = b if low and rng.random() < 0.15 else a + (b - a) * rng.uniform(0.55, 1.0)
        _strand(img, u, u + rng.normal(0, 9), a, stop, rng.uniform(4, 8) if low else rng.uniform(1.8, 3.6), rng.uniform(0.34, 0.5) if low else rng.uniform(0.5, 0.9), 2, 5, rng.uniform(0, 6), True)
    img = img.reshape(size, 2, size, 2, 2).mean((1, 3))
    cover = img[..., 1]
    light = np.where(cover > 0.02, img[..., 0] / np.maximum(cover, 0.02), 0)
    light = fill(light[..., None], cover > 0.05)[..., 0]
    return np.stack([light, light, light, cover], 2)


class Head:
    """Somebody's head as a hairdresser sees it."""

    # Where hair begins, by how far round one looks (0 the nose, 180 the nape): 0 the mouth, 1 the eyes.
    LINE = ([0, 14, 30, 42, 52, 62, 71, 79, 86, 106, 114, 128, 150, 180], [1.93, 1.96, 2.04, 2.00, 1.74, 1.42, 1.10, 0.86, 1.44, 1.44, 0.95, 0.35, -0.05, -0.12])

    def __init__(self, p, sk):
        from scipy.spatial import cKDTree

        self.p, self.sk, self.k = p, sk, p.height / 1.795
        self.F, self.N = sk.F0, sk.N0
        self.used = np.unique(self.F)
        self.tree = cKDTree(p.V[self.used])
        self.eye = 0.5 * (p.J["eye_L"] + p.J["eye_R"])
        self.mouth = sk.mouth
        self.face = self.eye[1] - self.mouth[1]
        self.zc = self.eye[2] - 0.085 * self.k
        self.smooth = normals(spread(p.V, self.F, 6), self.F)

    def up(self, P):
        return (P[:, 1] - self.mouth[1]) / self.face

    def side(self, P):
        return np.degrees(np.arctan2(np.abs(P[:, 0]), P[:, 2] - self.zc))

    def above(self, P):
        """How far over the hairline, in the same measure as `up`."""
        return self.up(P) - np.interp(self.side(P), *self.LINE)

    def near(self, P):
        """The skin nearest to each point: how far out one is from it, and which way is out."""
        _, i = self.tree.query(P)
        i = self.used[i]
        n = self.N[i]
        return ((P - self.p.V[i]) * n).sum(1), n, i

    def out(self, P):
        """Away from the middle of the head: the way hair as a whole faces."""
        c = np.stack([np.zeros(len(P)), np.minimum(P[:, 1], self.eye[1] + 0.02 * self.k), np.full(len(P), self.zc)], 1)
        return unit(P - c)

    def roots(self, n, seed, low=0.0, where=None):
        """n places on the scalp, evenly strewn."""
        rng = np.random.default_rng(seed)
        P = self.p.V[self.F]
        c = P.mean(1)
        head = self.p.W[self.F, BI["head"]].min(1) > 0.6
        ears = np.abs(c[:, 0]) > 0.078 * self.k
        ok = head & (self.above(c) > low - 0.1) & ~(ears & (self.up(c) < 1.42) & (self.side(c) > 78) & (self.side(c) < 118))
        P = P[ok]
        area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1)
        m = n * 30
        t = rng.choice(len(P), m, p=area / area.sum())
        a, b = rng.random((2, m))
        s = np.sqrt(a)
        Q = P[t, 0] * (1 - s)[:, None] + P[t, 1] * (s * (1 - b))[:, None] + P[t, 2] * (s * b)[:, None]
        Q = Q[self.above(Q) > low]
        if where is not None:
            Q = Q[rng.random(len(Q)) < where(Q)]
        # Furthest first: each new one where there is most room.
        take = [0]
        d = np.linalg.norm(Q - Q[0], axis=1)
        for _ in range(n - 1):
            i = int(d.argmax())
            take.append(i)
            d = np.minimum(d, np.linalg.norm(Q - Q[i], axis=1))
        return Q[take]


def comb(head, Q, long, way, lift=0.35, off=0.006, stiff=0.5, fall=0.5, steps=10, keep_face=True, part=0.0):
    """
    Lets a hair grow from each root: `long` metres of it, combed `way`(P) as
    long as it lies on the head, falling when it does not. Never nearer to the
    skin than `off`. Gives the curves, root first.
    """
    k = head.k
    long, off = np.broadcast_to(long, len(Q)).astype(float), np.broadcast_to(off, len(Q)).astype(float)
    ds = (long / steps)[:, None]
    n = head.smooth[head.near(Q)[2]]
    along = lambda P, n: unit(way(P) - n * (way(P) * n).sum(1, keepdims=True) * 0.9)
    d = unit(along(Q, n) + n * lift)
    out = [Q + n * 0.001]
    q = out[0]
    for i in range(steps):
        dist, nn, _ = head.near(q)
        free = S(dist, 0.012 * k, 0.05 * k)[:, None]
        go = along(q, nn) * (1 - free) + np.array([0, -1.0, 0]) * (free + 0.15)
        d = unit(d * (1 - stiff) + unit(go) * stiff + np.array([0, -fall, 0]) * 0.25)
        q = q + d * ds
        for _ in range(3):
            dist, nn, _ = head.near(q)
            far = np.minimum(off, 0.001 + 0.006 * (i + 1) * k)
            q = q + nn * np.clip(far - dist, 0, 0.02)[:, None]
            if keep_face:
                # Nothing hangs into the face.
                c = np.array([0, head.eye[1] - 0.018 * k, head.eye[2] - 0.030 * k])
                e = (q - c) / (np.array([0.072, 0.105, 0.072]) * k)
                l = np.linalg.norm(e, axis=1)
                push = np.where((l < 1) & (q[:, 2] > head.zc + 0.02 * k), 1 - l, 0)
                q = q + np.stack([np.sign(q[:, 0] + 1e-9) * push * 0.05 * k, 0 * push, -0.6 * push * 0.05 * k], 1)
                u = head.up(q)
                free = S(u, 1.95, 1.60) * S(q[:, 2], head.zc + 0.02 * k, head.zc + 0.05 * k)
                own = np.where(Q[:, 0] > part, 1.0, -1.0)
                q[:, 0] += free * np.where(q[:, 0] * own < 0.064 * k, own * 0.064 * k - q[:, 0], 0)
        d = unit(q - out[-1])
        out.append(q)
    return np.stack(out, 1)


def wavy(head, G, tall, long, seed, start=0.25):
    """Waves in the curves: neighbours swing together."""
    n, m, _ = G.shape
    s = np.concatenate([np.zeros((n, 1)), np.cumsum(np.linalg.norm(np.diff(G, axis=1), axis=2), 1)], 1)
    t = s / s[:, -1:]
    ph = 9 * value_noise(G[:, 0] * 16, seed) + 1.2 * value_noise(G[:, 0] * 90, seed + 3)
    o = head.out(G.reshape(-1, 3)).reshape(n, m, 3)
    d = unit(np.gradient(G, axis=1))
    b = unit(np.cross(d, o))
    a = np.broadcast_to(tall, n)[:, None] * S(t, start * 0.4, start + 0.45)
    w = 2 * math.pi * s / long + ph[:, None]
    return G + b * (a * np.sin(w))[..., None] + o * (a * 0.6 * np.cos(w * 0.93 + 1))[..., None]


def ribbons(head, G, width, tiles, seed, roll=14, across=3, v=(0.0, 1.0), tip=0.45, face=0.30, bulge=0.10, slim=0.75):
    """
    Ribbons along curves, cut from the strands. tip, slim: how wide they are
    at the end and at the root. Gives V, N, UV, F, and for each point how far
    along it is and which ribbon.
    """
    rng = np.random.default_rng(seed)
    n, m, _ = G.shape
    t = np.linspace(0, 1, m)
    d = unit(np.gradient(G, axis=1))
    o = head.out(G.reshape(-1, 3)).reshape(n, m, 3)
    b = unit(np.cross(d, o))
    c = np.cross(b, d)
    a = np.radians(rng.normal(0, roll, (n, 1)) + rng.normal(0, roll * 0.5, (n, 1)) * t)[..., None]
    b, c = b * np.cos(a) + c * np.sin(a), c * np.cos(a) - b * np.sin(a)
    w = np.broadcast_to(width, n)[:, None] * (slim + (1 - slim) * S(t, 0, 0.25)) * (1 - (1 - tip) * S(t, 0.45, 1.0))
    e = np.linspace(-1, 1, across)
    V = G[:, :, None] + b[:, :, None] * (w[..., None] * e * 0.5)[..., None] + c[:, :, None] * (w[..., None] * (1 - e * e) * bulge)[..., None]
    N = unit(o[:, :, None] * (1 - face) + (c[:, :, None] + b[:, :, None] * e[None, None, :, None] * 0.7) * face)
    N = np.broadcast_to(N, V.shape)
    tile = np.array([tiles[i] for i in rng.integers(0, len(tiles), n)])
    flip = rng.integers(0, 2, n) * 2 - 1
    u = tile[:, 0, None] + tile[:, 1, None] * (0.5 + 0.485 * e * flip[:, None])
    vv = LOCK_V * (v[0] + (v[1] - v[0]) * t)
    UV = np.stack([np.broadcast_to(u[:, None], (n, m, across)), np.broadcast_to(vv[None, :, None], (n, m, across))], 3)
    i = np.arange(n * m * across).reshape(n, m, across)
    q = np.stack([i[:, :-1, :-1], i[:, :-1, 1:], i[:, 1:, 1:], i[:, 1:, :-1]], -1).reshape(-1, 4)
    along = np.broadcast_to(t[None, :, None], (n, m, across)).ravel()
    which = np.broadcast_to(np.arange(n)[:, None, None], (n, m, across)).ravel()
    return dict(V=V.reshape(-1, 3), N=N.reshape(-1, 3), UV=UV.reshape(-1, 2), F=tris(q), along=along, which=which, shade=np.ones(len(along)), root=np.repeat(G[:, 0], m * across, 0))


def scalp(head, off=0.0016, turns=7.0, low=-0.09, reach=0.50, shade=0.62, thin=0.0, once=False):
    """What shows between the locks: the scalp itself with short hair on it, thinning out at the hairline. once: the strip goes round him once, for a picture that has others beside it."""
    p, k = head.p, head.k
    V, F = p.V, head.F
    head_w = p.W[:, BI["head"]] > 0.55
    ear = (np.abs(V[:, 0]) > 0.079 * k) & (head.up(V) < 1.40) & (head.side(V) > 76) & (head.side(V) < 120)
    a = head.above(V)
    F = F[(head_w[F].all(1)) & (a[F] > low - 0.12).all(1) & ~ear[F].any(1)]
    F, i = compact(F, np.arange(len(V)))
    P, a = V[i], a[i]
    az = np.arctan2(P[:, 0], P[:, 2] - head.zc) / (2 * math.pi)
    # The seam lies at the nape: give the faces across it points of their own.
    q = az[F]
    wide = np.ptp(q, 1) > 0.5
    az2 = np.concatenate([az, az + 1])
    F = F.copy()
    F[wide] = np.where(q[wide] < 0, F[wide] + len(P), F[wide])
    F, j = compact(F, np.arange(2 * len(P)))
    i2 = np.concatenate([i, i])[j]
    a, az = np.concatenate([a, a])[j], az2[j]
    P, N = V[i2], head.N[i2]
    t = 1 - np.clip((a - low) / reach, 0, 1)
    # thin: how far down the strip it starts, where there is more and more air between the strands.
    v = CAP_V[0] + 0.004 + (CAP_V[1] - CAP_V[0] - 0.006) * (thin + (1 - thin) * t**1.4)
    return dict(V=P + N * off * k, N=N, UV=np.stack([np.clip(az + 0.5, 0, 1) if once else az * turns, v], 1), F=F, along=np.zeros(len(P)), which=np.full(len(P), -1), shade=np.full(len(P), shade), root=P)


def lashes(head, sk):
    """A fringe on each upper lid and a thinner one below."""
    p, k = head.p, head.k
    F = sk.F0
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    u, n = np.unique(e, axis=0, return_counts=True)
    rim = u[n == 1]
    mid = p.V[rim].mean(1)
    rim = np.unique(rim[(np.abs(mid[:, 1] - head.eye[1]) < 0.02 * k) & (mid[:, 2] > head.eye[2] - 0.02 * k)])
    out = []
    for s in SIDES:
        m = 1 if s == "L" else -1
        P = p.V[rim]
        P = P[P[:, 0] * m > 0]
        c = p.J[f"eye_{s}"]
        a, b = P[(P[:, 0] * m).argmin()], P[(P[:, 0] * m).argmax()]
        x = P[:, 0] * m
        line = a[1] + (x - a[0] * m) / (b[0] * m - a[0] * m) * (b[1] - a[1])
        for upper in (True, False):
            Q = P[(P[:, 1] >= line - 1e-6) if upper else (P[:, 1] <= line + 1e-6)]
            Q = Q[np.argsort(Q[:, 0] * m)]
            t = np.linspace(0.05 if upper else 0.25, 1.0, 9)
            arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))])
            R = np.stack([np.interp(t * arc[-1], arc, Q[:, j]) for j in range(3)], 1)
            o = unit(R - c)
            root = R + o * 0.0006 * k + np.array([0, 0.0004 if upper else -0.0003, 0.0004]) * k
            long = (0.0085 if upper else 0.0048) * k * (0.55 + 0.45 * S(t, 0.0, 0.6))
            go = unit(np.stack([o[:, 0] * 0.9 + 0.25 * m * t, np.full(9, 0.42 if upper else -0.55), np.full(9, 0.85)], 1))
            tip = root + go * long[:, None] + np.array([0, 0.0016 if upper else 0, 0]) * k
            V = np.concatenate([root, tip])
            uu = LASHES[0] + 0.003 + LASHES[2] * 0.95 * t
            UV = np.concatenate([np.stack([uu, np.full(9, LASHES[1] + 0.002)], 1), np.stack([uu, np.full(9, LASHES[1] + LASHES[3] * 0.97)], 1)])
            i = np.arange(8)
            Fq = np.stack([i, i + 1, i + 10, i + 9], 1)
            N = np.concatenate([o, o])
            out.append(dict(V=V, N=N, UV=UV, F=tris(Fq), along=np.zeros(18), which=np.full(18, -2), shade=np.full(18, 0.24), root=np.repeat(c[None], 18, 0), bone=f"lid_{s}" if upper else "head"))
    return out


def grow(head, parts, sk, swing=1.0, roots_dark=0.42, bleach=0.30, seed=9, reach=0.055):
    """Puts the parts of a haircut together: light and dark on each point, and what it hangs on."""
    rng = np.random.default_rng(seed)
    p, k = head.p, head.k
    parts = [q for q in parts if len(q["F"])]
    n = np.cumsum([0] + [len(q["V"]) for q in parts])
    V, N, UV, along, shade = (np.concatenate([q[a] for q in parts]) for a in ("V", "N", "UV", "along", "shade"))
    F = np.concatenate([q["F"] + i for q, i in zip(parts, n)])
    lock = np.concatenate([np.where(q["which"] >= 0, q["which"] + 1000 * i, q["which"]) for i, q in enumerate(parts)])
    lash = lock == -2
    # Deep in the hair it is dark: it is opaque to its own light.
    ao = np.ones(len(V))
    rays = Rays((p.V, head.F), (V, F[~lash[F].any(1)]))
    ao[~lash] = openness(V[~lash], N[~lash], rays, 40, reach * k, 0.0025)
    tone = np.array([0.90 + 0.22 * rng.random() for _ in range(int(lock.max()) + 3)])
    val = shade * np.where(lock >= 0, tone[np.maximum(lock, 0)], 1)
    val = val * np.where(lash, 1, 0.30 + 0.85 * np.clip(ao, 0, 1) ** 0.75)
    val = val * np.where(lock >= 0, roots_dark + (1 - roots_dark) * S(along, 0.0, 0.42), 1)
    val = val * (1 + bleach * S(along, 0.45, 1.0) * (lock >= 0))
    warm = np.where(lock >= 0, S(along, 0.3, 1.0), 0)[:, None]
    C = np.clip(val[:, None] * mix(np.array([1.0, 0.97, 0.94]), np.array([1.02, 1.0, 0.97]), warm) / 1.5, 0, 1)
    # Weights: on the head as long as it lies on it, then link by link down the three bones behind.
    W = np.zeros((len(V), len(BONES)))
    d, _, i = head.near(V)
    y1, y2, y3 = (p.points[f"hair_{j}"][1] for j in (1, 2, 3))
    y = V[:, 1]
    free = S(d, 0.010 * k, 0.034 * k) * S(y1 + 0.045 * k - y, 0, 0.07 * k)
    below = S(head.eye[1] - 0.045 * k - y, 0, 0.06 * k)
    loose = np.clip(np.maximum(free, below) * swing * mix(0.55, 1.0, S(head.side(V), 70, 130)), 0, 1) * (along > 0)
    a, b = S(y1 - y, 0.0, y1 - y2), S(y2 - y, 0.0, (y2 - y3) * 1.3)
    W[:, BI["hair_1"]] = loose * (1 - a)
    W[:, BI["hair_2"]] = loose * a * (1 - b)
    W[:, BI["hair_3"]] = loose * a * b
    W[:, BI["head"]] = 1 - loose
    for q, i0 in zip(parts, n):
        if "bone" in q:
            W[i0:i0 + len(q["V"])] = 0
            W[i0:i0 + len(q["V"]), BI[q["bone"]]] = 1
    return dict(V=V, N=N, UV=UV, F=F, C=C, W=W, lash=lash, along=along, lock=lock)


def haircut(head, sk, style, seed=3, many=1.0, across=3, steps=10, once=False, loose=1.0):
    """
    One of the styles: "surf" to the shoulders and thrown about by the sea,
    "langt" down the back, "kort", "knut" (a knot at the back of the crown),
    "buzz". `many` thins it out for somebody far away; once: see `scalp`; loose:
    how much of it stands off by itself.
    """
    k = head.k
    p = head.p
    rng = np.random.default_rng(seed)
    n_ = lambda n: max(6, int(n * many))
    one = lambda P: np.ones(len(P))
    parts = [*lashes(head, sk)]
    neck = p.points["neck"][1]
    top = lambda P: S(head.up(P), 1.72, 2.40)
    # Combed in small steps whatever is asked for, and then drawn in fewer: long steps stand off like twigs.
    fine = max(9, steps)
    few = lambda G: G[:, np.round(np.linspace(0, fine, steps + 1)).astype(int)]

    if style in ("surf", "langt"):
        long = style == "langt"
        part = (0.002 if long else 0.016) * k
        end = neck - (0.155 if long else 0.012) * k

        def way(P):
            t = top(P)[:, None]
            s = np.tanh((P[:, 0] - part) / (0.012 * k))
            sd = head.side(P)
            over = np.stack([s * 1.0, -0.10 * one(P), -0.62 * one(P)], 1)
            down = np.stack([s * 0.05, -1.0 * one(P), -0.75 * S(sd, 100, 50) - 0.10], 1)
            return unit(over * t + down * (1 - t))

        def reach(P, ragged):
            return np.maximum(0.05 * k, (P[:, 1] - end) * 1.08 + 0.085 * k * top(P) + rng.uniform(-ragged, 0.35 * ragged, len(P)) * k)

        wave = (0.0045, 0.19) if long else (0.0085, 0.150)
        layers = [
            # how many, lowest hairline, how far off the skin, how much it stands up, how ragged the ends, width, which locks
            (135, 0.02, 0.0040, 0.08, 0.030, 0.0215, LOCKS[:3]),
            (135, 0.06, 0.0075, 0.18, 0.050, 0.0180, LOCKS[:5]),
            (105, 0.40, 0.0120, 0.34, 0.070, 0.0140, [*LOCKS[2:], *WISPS] if loose > 0.5 else LOCKS[1:]),
        ]
        for i, (n, low, off, lift, ragged, wide, tiles) in enumerate(layers):
            Q = head.roots(n_(n), seed + i, low)
            jit = rng.uniform(0.75, 1.25, len(Q))
            G = comb(head, Q, reach(Q, ragged), way, lift=lift * (loose if i else 1), off=off * (0.4 + 0.6 * loose) * jit * k, stiff=0.45, fall=0.5, steps=fine, part=part)
            G = few(wavy(head, G, wave[0] * k * (0.5 + 0.35 * i) * rng.uniform(0.6, 1.4, len(Q)), wave[1] * k, seed + 20 + (i > 1) * 3))
            q = ribbons(head, G, wide * k * rng.uniform(0.85, 1.2, len(Q)) / math.sqrt(min(1.0, many) if many < 1 else 1), tiles, seed + 40 + i, roll=10 + 6 * i, across=2, tip=0.42, slim=0.50)
            q["shade"] *= (0.80, 0.94, 1.06)[i]
            parts.append(q)
        if once:
            # With so few of them the parting would be bare: a row of its own along it.
            Q = head.roots(max(12, int(56 * many)), seed + 12, 0.02, where=lambda P: np.exp(-(((np.abs(P[:, 0] - part) - 0.006 * k) / (0.007 * k)) ** 2)) * S(head.up(P), 1.5, 1.8))
            G = few(comb(head, Q, reach(Q, 0.03), way, lift=0.06, off=0.0055 * k, stiff=0.55, fall=0.5, steps=fine, part=part))
            parts.append(ribbons(head, G, 0.021 * k / math.sqrt(min(1, 2 * many)), LOCKS[:3], seed + 48, roll=5, across=2, tip=0.42, slim=0.50))
        Q = head.roots(n_(56 * loose), seed + 9, 0.02)
        G = comb(head, Q, reach(Q, 0.07) * rng.uniform(0.7, 1.06, len(Q)), way, lift=0.6 * loose, off=rng.uniform(0.012, 0.024, len(Q)) * (0.3 + 0.7 * loose) * k, stiff=0.38, fall=0.4, steps=fine, part=part)
        G = few(wavy(head, G, (0.006 if long else 0.012) * k * rng.uniform(0.5, 1.6, len(Q)), 0.13 * k, seed + 31))
        q = ribbons(head, G, 0.012 * k, WISPS, seed + 50, roll=30, across=2, tip=0.6)
        q["shade"] *= 1.12
        parts.append(q)
        parts.append(scalp(head, 0.0016, once=once))
        return grow(head, parts, sk, seed=seed)

    if style == "kort":
        def way(P):
            t = top(P)[:, None]
            swirl = 0.5 * np.sin(P[:, 2] * 60 / k + 1) + 0.35
            front = np.stack([0.55 * one(P) + 0.3 * swirl, 0.25 * one(P), 0.75 * one(P)], 1)
            sd = S(head.side(P), 60, 150)
            down = np.stack([0.05 * np.sign(P[:, 0]), -1.0 * one(P), -0.45 * (1 - sd)], 1)
            return unit(front * t + down * (1 - t))

        for i, (n, off, lift, a, b) in enumerate([(270, 0.0035, 0.30, 0.026, 0.044), (400, 0.0075, 0.60, 0.030, 0.058)]):
            Q = head.roots(n_(n), seed + i, 0.03 + 0.05 * i)
            t = top(Q)
            L = (a * (1 - t) * 0.72 + b * t) * k * rng.uniform(0.8, 1.2, len(Q))
            G = comb(head, Q, L, way, lift=lift * (0.5 + 0.7 * t[:, None]), off=off * (0.45 + 0.75 * t) * k, stiff=0.42, fall=0.12, steps=4, keep_face=False)
            tiles = LOCKS[:4] if i == 0 else [*LOCKS[4:], *WISPS, *WISPS]
            q = ribbons(head, G, (0.018, 0.0105)[i] * k * rng.uniform(0.8, 1.25, len(Q)), tiles, seed + 40 + i, roll=(14, 34)[i], across=2, v=((0.30, 0.97), (0.16, 0.98))[i], tip=0.85)
            q["shade"] *= (0.84, 1.03)[i]
            parts.append(q)
        parts.append(scalp(head, 0.0016, turns=9, once=once))
        return grow(head, parts, sk, swing=0.0, roots_dark=0.62, bleach=0.16, seed=seed, reach=0.035)

    if style == "knut":
        knot = np.array([0, head.eye[1] + 0.062 * k, 0.0])
        back = p.V[head.used]
        m = np.abs(back[:, 1] - knot[1]) < 0.01 * k
        knot[2] = back[m, 2].min() - 0.018 * k

        def way(P):
            return unit(knot + np.array([0, 0, 0.012 * k]) - P)

        for i, (n, off) in enumerate([(120, 0.0035), (95, 0.0070)]):
            Q = head.roots(n_(n), seed + i, 0.02)
            L = np.linalg.norm(Q - knot, axis=1) * 1.26 + 0.012 * k
            G = few(comb(head, Q, L, way, lift=0.12, off=off * k * rng.uniform(0.8, 1.25, len(Q)), stiff=0.62, fall=0.0, steps=fine, keep_face=False))
            # All of them end inside the knot.
            d = np.linalg.norm(G - knot, axis=2)
            pull = S(d, 0.042 * k, 0.020 * k)[..., None]
            G = G * (1 - pull * 0.75) + knot * pull * 0.75
            q = ribbons(head, G, 0.022 * k, LOCKS[:4], seed + 40 + i, roll=8, across=across, v=(0.0, 0.62), tip=0.7, bulge=0.06)
            q["shade"] *= (0.82, 1.0)[i]
            q["fixed"] = True
            parts.append(q)
        # The knot: strands wound round and round, loosely.
        G = []
        for i in range(n_(26)):
            ax = unit(rng.normal(0, 0.45, 3) + [0, 0.25, -1.0])
            e1 = unit(np.cross(ax, [0.3, 1, 0.1]))
            e2 = np.cross(ax, e1)
            r = (0.030 - 0.010 * (i % 3) / 2) * k * rng.uniform(0.9, 1.1)
            a = rng.uniform(0, 6.28) + np.linspace(0, rng.uniform(3.4, 5.2), max(6, steps) + 1)
            h = (rng.uniform(-0.016, 0.016) + 0.006 * np.sin(a * 1.5)) * k
            G.append(knot + (e1 * np.cos(a)[:, None] + e2 * np.sin(a)[:, None]) * r + ax * np.asarray(h)[:, None])
        q = ribbons(_Ball(head, knot), np.array(G), 0.019 * k, LOCKS[:5], seed + 60, roll=14, across=across, v=(0.05, 0.9), tip=0.5, bulge=0.18)
        q["shade"] *= 1.02
        parts.append(q)
        # What got away.
        Q = head.roots(n_(34), seed + 8, 0.015, where=lambda P: 0.05 + 1.0 * (head.above(P) < 0.16))
        L = rng.uniform(0.035, 0.095, len(Q)) * k
        G = comb(head, Q, L, lambda P: unit(np.stack([np.sign(P[:, 0]) * 0.25, -1.0 * one(P), 0.12 * one(P)], 1)), lift=0.5 * loose, off=0.006 * k, stiff=0.3, fall=0.5, steps=max(4, steps // 2))
        G = wavy(head, G, 0.006 * k, 0.06 * k, seed + 31)
        parts.append(ribbons(head, G, 0.010 * k, WISPS, seed + 51, roll=30, across=2, tip=0.5))
        parts.append(scalp(head, 0.0016, shade=0.7, once=once))
        return grow(head, parts, sk, swing=0.35, roots_dark=0.60, bleach=0.18, seed=seed, reach=0.03)

    # Clipped: fur, three shells of it.
    for i in range(3 if many >= 1 else 2):
        parts.append(scalp(head, 0.0010 + 0.0013 * i, turns=34 + i * 5, low=-0.05 + 0.03 * i, reach=0.30, shade=0.60 + 0.12 * i, thin=(0.30, 0.52, 0.66)[i], once=once))
    return grow(head, parts, sk, swing=0.0, seed=seed, reach=0.02)


class _Ball:
    """A stand-in for the head whose middle is a knot of hair."""

    def __init__(self, head, c):
        self.c = c

    def out(self, P):
        return unit(P - self.c)


# ------------------------------------------------------------------ clothes --
#
# A garment is cut out of the air round a body: the skin it covers is taken,
# made smooth, finely divided, cut along its edges, blown up to its size and
# let fall. What falls is fine; what the game draws is a choice of the same
# points, and the folds it lost are in its normal picture.

ARMS = ("shoulder", "upperarm", "armtwist", "elbow", "forearm", "twist", "hand", "fingers", "fingertips", "thumb", "pinky")
LEGS = ("thigh", "cuff", "knee", "shin", "foot", "toe")


def share(W, names):
    """How much of each point hangs on these bones, both sides together."""
    return sum(W[:, BI[f"{n}_{s}"]] for n in names for s in SIDES)


@njit(cache=True)
def _fall(x, xp, E, L, soft, D, LD, kd, pin, goal, bp, bn, thick, side, pull, damp, rounds, grip):
    n = len(x)
    for i in range(n):
        for c in range(3):
            v = (x[i, c] - xp[i, c]) * damp
            xp[i, c] = x[i, c]
            x[i, c] += v
        x[i, 1] -= pull
    for _ in range(rounds):
        for e in range(len(E)):
            i, j = E[e, 0], E[e, 1]
            dx, dy, dz = x[j, 0] - x[i, 0], x[j, 1] - x[i, 1], x[j, 2] - x[i, 2]
            l = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12
            k = (l - L[e]) / l * 0.5
            if k < 0:
                k *= soft
            x[i, 0] += dx * k
            x[i, 1] += dy * k
            x[i, 2] += dz * k
            x[j, 0] -= dx * k
            x[j, 1] -= dy * k
            x[j, 2] -= dz * k
        for e in range(len(D)):
            i, j = D[e, 0], D[e, 1]
            dx, dy, dz = x[j, 0] - x[i, 0], x[j, 1] - x[i, 1], x[j, 2] - x[i, 2]
            l = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-12
            k = (l - LD[e]) / l * 0.5 * kd
            x[i, 0] += dx * k
            x[i, 1] += dy * k
            x[i, 2] += dz * k
            x[j, 0] -= dx * k
            x[j, 1] -= dy * k
            x[j, 2] -= dz * k
        for i in range(n):
            d = (x[i, 0] - bp[i, 0]) * bn[i, 0] + (x[i, 1] - bp[i, 1]) * bn[i, 1] + (x[i, 2] - bp[i, 2]) * bn[i, 2]
            if d < thick[i]:
                k = thick[i] - d
                for c in range(3):
                    x[i, c] += bn[i, c] * k
                # What lies on the skin does not slide on it.
                for c in range(3):
                    xp[i, c] += (x[i, c] - xp[i, c]) * grip
            # Two legs of a pair of trousers stay on their own side.
            if side[i] > 0 and x[i, 0] < 0.004:
                x[i, 0] = 0.004
            elif side[i] < 0 and x[i, 0] > -0.004:
                x[i, 0] = -0.004
            if pin[i] > 0:
                for c in range(3):
                    x[i, c] += (goal[i, c] - x[i, c]) * pin[i]


# What a point that is made beside another takes from it.
LIKE = {"UV", "W", "free", "out"}


def octant(N):
    """A way as two numbers from -1 to 1: the sphere folded flat on to a square."""
    a = N / np.maximum(1e-9, np.abs(N).sum(1, keepdims=True))
    b = (1 - np.abs(a[:, [1, 0]])) * np.where(a[:, :2] < 0, -1.0, 1.0)
    return np.where(a[:, 2:] < 0, b, a[:, :2])


class Cloth:
    """One garment on its way from skin to file."""

    def __init__(self, sk, soft=14):
        p = sk.p
        self.sk, self.p, self.k = sk, p, p.height / 1.795
        f = sk.full
        vi = f["vi"]
        # Cloth does not follow every muscle, and goes straight over what is small: there the base's points lie close together.
        F0 = sk.F0
        e = np.linalg.norm(p.V[F0] - p.V[np.roll(F0, 1, 1)], axis=2).ravel()
        n = np.maximum(1, np.bincount(F0.ravel(), minlength=len(p.V)))
        far = np.bincount(F0.ravel(), e, minlength=len(p.V)) / n
        trunk = p.W[:, [BI[n] for n in ("chest", "spine", "hips")]].sum(1) + share(p.W, ("clavicle", "seat", "shoulder"))
        small = ((far < 0.0085 * self.k) & (trunk > 0.7)).astype(float)
        small = np.maximum(small, 1.0 * (spread(small, F0, 1) > 0.12)) * (trunk > 0.7)
        body = spread(fair(p.V, F0, soft), F0, 90, 0.5, keep=1 - small)
        self.under = (body, normals(body, F0))
        self.A = dict(B=p.V[vi], S=body[vi], N=normals(body, F0)[vi], UV=f["UV"].copy(), W=p.W[vi])
        # There the cloth itself is made as coarse as it is elsewhere, or it crumples when it falls.
        F, s = f["F"], small[vi] > 0.5
        near = s[F].any(1)
        size = lambda F: 0.5 * np.linalg.norm(np.cross(body[vi][F[:, 1]] - body[vi][F[:, 0]], body[vi][F[:, 2]] - body[vi][F[:, 0]]), axis=1)
        chest = (p.W[vi][:, BI["chest"]] > 0.8)[F].all(1) & ~near
        want = len(F) - near.sum() + int(size(F[near]).sum() / max(1e-6, float(np.median(size(F[chest])))))
        self.F = thin(body[vi], F, want, attrs=f["UV"], weights=[0.2] * 2, lock=~s)
        self.g = {}
        self.over = []

    # -- what lies where on the body

    @property
    def B(self):
        return self.A["B"]

    def along(self, bone, way, B=None):
        """How far down a limb each point lies, m, on its own side."""
        B = self.B if B is None else B
        m = np.where(B[:, 0:1] >= 0, 1.0, -1.0)
        Q = B * np.concatenate([m, np.ones((len(B), 2))], 1)
        return (Q - self.p.points[bone + "_L"]) @ way

    def arms(self, W=None):
        return share(self.A["W"] if W is None else W, ARMS)

    def legs(self, W=None):
        return share(self.A["W"] if W is None else W, LEGS)

    # -- cutting

    def _keep(self, F):
        self.F, *rest = compact(F, *self.A.values())
        self.A = dict(zip(self.A, rest))

    def only(self, ok):
        """Keeps the faces all of whose points are ok."""
        self._keep(self.F[ok[self.F].all(1)])
        return self

    def fine(self, times=1):
        for _ in range(times):
            F, n = self.F, len(self.B)
            e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
            k = np.sort(e, 1)
            u, inv = np.unique(k[:, 0].astype(np.int64) * n + k[:, 1], return_inverse=True)
            a, b = u // n, u % n
            m = inv.reshape(3, -1).T + n
            self.A = {q: np.concatenate([v, 0.5 * (v[a] + v[b])]) for q, v in self.A.items()}
            self.F = np.concatenate([np.stack([F[:, 0], m[:, 0], m[:, 2]], 1), np.stack([m[:, 0], F[:, 1], m[:, 1]], 1), np.stack([m[:, 2], m[:, 1], F[:, 2]], 1), m])
        # The new points lie on flat faces: round them.
        first, inv = self._weld()
        G = inv[self.F]
        for q in ("S", "N"):
            self.A[q] = spread(self.A[q][first], G, 3 * times)[inv]
        self.A["N"] = unit(self.A["N"])
        return self

    def _weld(self):
        """Points that are one in space, whatever the picture says."""
        q = np.round(self.B * 2e5).astype(np.int64)
        _, first, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
        return first, inv.ravel()

    def cut(self, name, g):
        """Cuts the cloth where g falls below zero, m from the edge. The distance is kept for the seams."""
        g = np.where(np.abs(g) < 0.0010, 0.0, g)
        F = self.F
        on = g >= 0
        c = on[F].sum(1)
        self.A[name] = g
        keep = [F[c == 3]]
        n = len(g)
        pairs = []
        for want, odd in ((1, True), (2, False)):
            f = F[c == want]
            if not len(f):
                continue
            # Turn each so that the odd one out comes first.
            i = np.argmax(on[f] == odd, 1)
            f = np.stack([f[np.arange(len(f)), (i + j) % 3] for j in range(3)], 1)
            pairs.append((want, f))
        if pairs:
            e = np.concatenate([np.concatenate([f[:, [0, 1]], f[:, [0, 2]]]) for _, f in pairs])
            k = np.sort(e, 1)
            u, inv = np.unique(k[:, 0].astype(np.int64) * n + k[:, 1], return_inverse=True)
            a, b = u // n, u % n
            t = g[a] / np.where(np.abs(g[a] - g[b]) < 1e-12, 1e-12, g[a] - g[b])
            self.A = {q: np.concatenate([v, v[a] + (v[b] - v[a]) * (t if v.ndim == 1 else t[:, None])]) for q, v in self.A.items()}
            self.A[name][n:] = 0
            at = 0
            for want, f in pairs:
                m = len(f)
                ab, ac = inv[at:at + m] + n, inv[at + m:at + 2 * m] + n
                at += 2 * m
                keep += [np.stack([f[:, 0], ab, ac], 1)] if want == 1 else [np.stack([ab, f[:, 1], f[:, 2]], 1), np.stack([ab, f[:, 2], ac], 1)]
        F = np.concatenate(keep)
        P = self.A["B"][F]
        big = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) > 1e-9
        self._keep(F[big])
        self.g[name] = True
        return self

    def whole(self):
        """In one piece: the scraps a long hem leaves over between the legs hang on nothing, and would fall to the ground."""
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components

        G = self._weld()[1][self.F]
        n = G.max() + 1
        piece = connected_components(coo_matrix((np.ones(2 * len(G)), (G[:, [0, 1]].ravel(), G[:, [1, 2]].ravel())), (n, n)), directed=False)[1][G[:, 0]]
        self._keep(self.F[np.bincount(piece)[piece] > 0.1 * len(G)])
        return self

    # -- its size, and how it falls

    def blow(self, off):
        self.X = self.A["S"] + self.A["N"] * np.asarray(off, float).reshape(-1, 1)
        return self

    def drape(self, thick=0.004, steps=90, rounds=9, wide=1.0, tall=1.0, soft=0.25, bend=0.12, pin=None, grip=0.5, sides=False, pull=0.0006, settle=2, over=None, seed=1):
        """Lets it fall over the body. wide, tall: how much more cloth there is than room for it, round him and down him."""
        from scipy.spatial import cKDTree

        p = self.p
        first, inv = self._weld()
        G = inv[self.F]
        x = self.X[first].copy()
        n = len(x)
        bodyV, bodyN = self.under
        used = np.unique(self.sk.F0)
        BV, BN = bodyV[used], bodyN[used]
        if over is not None:
            # Something is worn under it.
            BV, BN = np.concatenate([BV] + [o.X for o in over]), np.concatenate([BN] + [o.Nf for o in over])
        tree = cKDTree(BV)
        T = np.broadcast_to(np.asarray(thick, float), len(self.X))[first].astype(float)
        e = np.sort(np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]), 1)
        opp = np.concatenate([G[:, 2], G[:, 0], G[:, 1]])
        key = e[:, 0].astype(np.int64) * n + e[:, 1]
        o = np.argsort(key, kind="stable")
        key, opp = key[o], opp[o]
        same = np.nonzero(key[1:] == key[:-1])[0]
        D = np.stack([opp[same], opp[same + 1]], 1)
        D = D[D[:, 0] != D[:, 1]]
        u = np.unique(key)
        E = np.stack([u // n, u % n], 1)
        # One after the other in an order that favours no direction.
        rng = np.random.default_rng(seed)
        E = E[rng.permutation(len(E))]
        d = x[E[:, 1]] - x[E[:, 0]]
        L = np.linalg.norm(d, axis=1)
        up = (d[:, 1] / np.maximum(L, 1e-9)) ** 2
        w = np.broadcast_to(np.asarray(wide, float), len(self.X))[first]
        L = L * ((1 - up) * 0.5 * (w[E[:, 0]] + w[E[:, 1]]) + up * tall)
        LD = np.linalg.norm(x[D[:, 1]] - x[D[:, 0]], axis=1) * 1.0
        # Something for the folds to begin from.
        x += 0.0035 * np.stack([value_noise(x * 24 + 7 * i, seed + i) * 2 - 1 for i in range(3)], 1) * np.array([1, 0.3, 1])
        P = np.zeros(n) if pin is None else np.asarray(pin, float)[first]
        goal = x.copy()
        B0 = self.B[first]
        s = np.zeros(n)
        if sides:
            lw = self.legs()[first]
            s = np.where((lw > 0.45) & (B0[:, 1] < p.points["thigh_L"][1] - 0.075 * self.k), np.sign(B0[:, 0]), 0.0)
        xp = x.copy()
        for i in range(steps):
            if i % 3 == 0:
                _, j = tree.query(x)
                bp, bn = BV[j], BN[j]
            _fall(x, xp, E.astype(np.int64), L, soft, D.astype(np.int64), LD, bend, P, goal, bp, bn, T, s, pull, 0.965 if i < steps * 0.75 else 0.86, rounds, grip)
        x = spread(x, G, settle, 0.35)
        _, j = tree.query(x)
        dist = ((x - BV[j]) * BN[j]).sum(1)
        x += BN[j] * np.maximum(0, T * 0.8 - dist)[:, None]
        self.X = x[inv]
        return self

    def hang(self, rounds=14):
        """What it hangs on: the skin's own weights, evened out over the cloth."""
        first, inv = self._weld()
        G = inv[self.F]
        self.A["W"] = np.maximum(0, spread(self.A["W"][first], G, rounds))[inv]
        return self

    def swing(self, bone, share_, of=None):
        """Gives a part of each point to a bone that swings, taken from all the others alike."""
        W = self.A["W"]
        s = np.clip(share_, 0, 1)
        W *= (1 - s)[:, None]
        W[:, BI[bone]] += s
        return self

    def loose(self, share_, ahead):
        """
        How much of each point hangs free from the chest, and how much of that
        in front. It is not taken from what fastens it: a knee that comes up
        still carries the shirt, and nothing ever swings in through what is
        under it (_HEM in the file; render/skin.ts puts the two together).
        """
        s = np.clip(share_, 0, 1)
        self.A["free"] = np.stack([s * ahead, s * (1 - ahead)], 1)
        return self

    def even(self, rounds=36):
        """An edge that has been sewn runs evenly. What it moves by, the cloth beside it follows."""
        first, inv = self._weld()
        G = inv[self.F]
        x = self.X[first]
        n = len(x)
        e = np.sort(np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]]), 1)
        u, c = np.unique(e, axis=0, return_counts=True)
        a, b = u[c == 1].T
        a, b = np.concatenate([a, b]), np.concatenate([b, a])
        deg = np.bincount(a, minlength=n)
        rim = deg == 2
        y = x.copy()
        # There and back again, so that an opening does not shrink.
        for i in range(2 * rounds):
            m = np.stack([np.bincount(a, y[b, j], minlength=n) for j in range(3)], 1) / np.maximum(1, deg)[:, None]
            y[rim] += (m - y)[rim] * (0.55 if i % 2 == 0 else -0.57)
        move = np.where(rim[:, None], y - x, 0.0)
        move = spread(move, G, 8, 0.5, keep=(deg > 0).astype(float))
        self.X = (x + move)[inv]
        return self

    # -- pictures

    def bake(self, paint, size=1024, target=2600, hem=0.0028, deep=0.012, reach=0.13, keep=0.35, roll=None, lean=False):
        """
        Paint and folds, and the light mesh. paint(t) gives linear colour and,
        if it likes, height (m), roughness and what it is made of. lean: hems
        of one strip instead of two.
        """
        self.even()
        first, inv = self._weld()
        G = inv[self.F]
        Xg = self.X[first]
        Ng = normals(Xg, G)
        self.Nf = Ng[inv]
        lo, hi = self.A["UV"].min(0), self.A["UV"].max(0)
        m = 5 / size
        UV = (self.A["UV"] - lo) / (hi - lo) * (1 - 2 * m) + m
        rays = Rays((self.p.V, self.sk.F0), (Xg, G))
        ao = openness(Xg + Ng * 0.001, Ng, rays, 48, reach * self.k, 0.002)
        # Lying on the skin is not being shut in by it.
        ao = np.clip(ao / max(0.5, np.percentile(ao, 90)), 0, 1)
        # Of the points along an edge at least every other one stays: a hem is a line.
        e = np.concatenate([G[:, [0, 1]], G[:, [1, 2]], G[:, [2, 0]]])
        ek, n = np.unique(np.sort(e, 1), axis=0, return_counts=True)
        rim = np.zeros(len(first), bool)
        rim[ek[n == 1].ravel()] = True
        rim &= np.random.default_rng(3).random(len(first)) < 0.6
        # The picture must not slide over the cloth: its places count as much as those in space.
        T = thin(self.X, self.F, target, attrs=np.hstack([self.Nf, UV]), weights=[keep] * 3 + [0.7] * 2, lock=rim[inv])
        used = np.unique(T)
        lf = np.searchsorted(used, T)
        low = dict(V=self.X[used], N=self.Nf[used], UV=UV[used], W=self.A["W"][used], F=lf, a=ao[inv][used])
        if "free" in self.A:
            # Which way is out goes evenly round him, not in and out with every fold: or the hem that lies on something is torn into teeth.
            low["free"], low["out"] = self.A["free"][used], unit(spread(Ng, G, 110))[inv][used]
        if roll:
            low["roll"] = np.abs(self.A[roll[0]][used]) < 1e-6
        self.roll = roll
        tri, bar = raster((UV * size)[self.F].astype(np.float64), size, 2.5)
        ok = tri >= 0
        tr, br = tri[ok], bar[ok]
        at = lambda a: (np.asarray(a)[self.F[tr]] * (br if np.ndim(a) == 1 else br[..., None])).sum(1)
        # Where each texel comes to lie on the light mesh, the one that is drawn: a stripe is laid out there, and is straight.
        lt, lb = raster((low["UV"] * size)[lf].astype(np.float64), size, 2.5)
        Xl = at(self.X).astype(np.float32)
        m = lt[ok] >= 0
        Xl[m] = (low["V"][lf[lt[ok][m]]] * lb[ok][m][..., None]).sum(1)
        from types import SimpleNamespace

        t = SimpleNamespace(cloth=self, p=self.p, k=self.k, size=size, B=at(self.B).astype(np.float32), X=Xl, N=at(self.Nf).astype(np.float32), W=lambda *n: at(share(self.A["W"], n)), ao=at(ao[inv]), g={n: at(self.A[n]) for n in self.g}, at=at)
        self.again = (t, ok, tr, br, G, low, lf, size)
        self.pictures = self._painted(paint)
        self.low = low
        self._hems(hem, deep, lean)
        return self

    def repaint(self, paint):
        """Another print on the same cloth."""
        self.pictures = self._painted(paint)
        return self

    def _painted(self, paint):
        t, ok, tr, br, G, low, lf, size = self.again
        got = paint(t)
        col, h, rough, what = (list(got) + [None] * 4)[:4] if isinstance(got, tuple) else (got, None, None, None)
        h = np.zeros(len(tr)) if h is None else h
        rough = np.full(len(tr), 0.85) if rough is None else np.broadcast_to(rough, len(tr))
        what = np.zeros(len(tr)) if what is None else np.broadcast_to(what, len(tr))
        col = np.asarray(col) * (0.55 + 0.45 * np.clip(t.ao, 0, 1) ** 0.8)[:, None]
        H = np.zeros((size, size), np.float32)
        H[ok] = h
        H = fill(H, ok)
        gu, gv = (np.roll(H, -1, 1) - np.roll(H, 1, 1)) * 0.5 * size, (np.roll(H, -1, 0) - np.roll(H, 1, 0)) * 0.5 * size
        lt, lb = raster((low["UV"] * size)[lf].astype(np.float64), size, 4.0)
        ok2 = ok & (lt >= 0)
        TT, BB, n = tangents(low["V"], low["N"], lf, low["UV"], lt[ok2], lb[ok2])
        pick = ok2[ok]
        want = unit(unit(t.N[pick]) - (TT * gu[ok2][:, None] + BB * gv[ok2][:, None]))
        flat = np.zeros((size, size, 3), np.float32) + np.array([0.5, 0.5, 1.0], np.float32)
        # A sliver of a triangle has no direction on the picture: what lies round it is taken instead.
        bumps = normal_picture(TT, BB, n, want)
        good = np.isfinite(bumps).all(1) & (bumps[:, 2] > 0.55)
        ok2[ok2] = good
        flat[ok2] = bumps[good]
        C = np.zeros((size, size, 3), np.float32)
        C[ok] = to_srgb(np.clip(col, 0, 1))
        O = np.zeros((size, size, 3), np.float32)
        O[ok] = np.stack([what, np.clip(rough, 0.05, 1), np.zeros(len(tr))], 1)
        return dict(col=fill(C, ok), nor=fill(flat, ok2), orm=fill(O, ok))

    def _hems(self, thick, deep, lean=False):
        """Cloth has an edge: at every opening it is turned in, a few millimetres thick."""
        L = self.low
        V, F, N = L["V"], L["F"], L["N"]
        q = np.round(V * 1e5).astype(np.int64)
        _, inv = np.unique(q, axis=0, return_inverse=True)
        inv = inv.ravel()
        e = np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
        c = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
        k = np.sort(inv[e], 1)
        key = k[:, 0].astype(np.int64) * len(V) + k[:, 1]
        _, back, n = np.unique(key, return_inverse=True, return_counts=True)
        rim = n[back.ravel()] == 1
        e, c = e[rim], c[rim]
        if not len(e) or thick <= 0:
            return
        # Into the cloth, square to the edge.
        d = V[c] - V[e[:, 0]]
        t = unit(V[e[:, 1]] - V[e[:, 0]])
        d = unit(d - t * (d * t).sum(1, keepdims=True))
        into = np.zeros_like(V)
        for i in (0, 1):
            np.add.at(into, inv[e[:, i]], d)
        into = unit(into[inv])
        pts = np.unique(e)
        new = np.full(len(V), -1)
        new[pts] = np.arange(len(pts))
        a = len(V)
        m = len(pts)
        n_, i_ = N[pts], into[pts]
        if self.roll:
            _, tall, out = self.roll
            on = L["roll"][pts]
            a = self._strip(e, new, on, [(0, -0.001, 0.2, -1), (out, 0.0, 0.8, -0.6), (out * 1.15, tall, 1, 0.1), (0.4 * out, tall + 0.001, 0.3, 1)], pts, n_, i_)
        rows = [(V[pts], unit(n_ * 0.5 - i_)), (V[pts] - n_ * thick * self.k, unit(-n_ * 0.6 - i_)), (V[pts] - n_ * thick * 1.15 * self.k + i_ * deep * self.k, -n_)][:: 2 if lean else 1]
        for j, (P, Q) in enumerate(rows):
            L["V"], L["N"] = np.concatenate([L["V"], P]), np.concatenate([L["N"], Q])
            for x in LIKE & L.keys():
                L[x] = np.concatenate([L[x], L[x][pts]])
            L["a"] = np.concatenate([L["a"], L["a"][pts] * (0.95, 0.75, 0.5)[2 * j if lean else j]])
        A, B = new[e[:, 0]], new[e[:, 1]]
        f = []
        for j in range(len(rows) - 1):
            r0, r1 = a + j * m, a + (j + 1) * m
            f += [np.stack([r0 + B, r0 + A, r1 + A], 1), np.stack([r0 + B, r1 + A, r1 + B], 1)]
        L["F"] = np.concatenate([L["F"]] + f)

    def _strip(self, e, new, on, rows, pts, n_, i_):
        """A band laid round an edge on the outside: rows of (out, up, how it faces out, up)."""
        L = self.low
        a, m, k = len(L["V"]), len(pts), self.k
        base = L["V"][pts].copy()
        for out, up, fo, fu in rows:
            L["V"] = np.concatenate([L["V"], base + n_ * out * k + i_ * up * k])
            L["N"] = np.concatenate([L["N"], unit(n_ * fo + i_ * fu)])
            for x in LIKE & L.keys():
                L[x] = np.concatenate([L[x], L[x][pts]])
            L["a"] = np.concatenate([L["a"], L["a"][pts]])
        ok = on[new[e[:, 0]]] & on[new[e[:, 1]]]
        A, B = new[e[ok, 0]], new[e[ok, 1]]
        f = []
        for j in range(len(rows) - 1):
            r0, r1 = a + j * m, a + (j + 1) * m
            f += [np.stack([r0 + A, r0 + B, r1 + B], 1), np.stack([r0 + A, r1 + B, r1 + A], 1)]
        L["F"] = np.concatenate([L["F"]] + f)
        return len(L["V"])

    def where(self, rgb):
        """A place on the picture that has this colour, for what is sewn on."""
        from scipy.ndimage import uniform_filter

        C = self.pictures["col"]
        d = ((C - to_srgb(srgb(rgb))) ** 2).sum(2)
        i = int(np.argmin(uniform_filter(d, 15) + uniform_filter(d, 5)))
        n = C.shape[0]
        return np.array([(i % n + 0.5) / n, (i // n + 0.5) / n])

    def line(self, name, n, axis=None):
        """The edge called `name` as n points from one end to the other, going round behind: an open shirt's neck, say."""
        on = np.abs(self.A[name]) < 1e-6
        P = self.X[on]
        c = np.array([0, 0, self.p.points["neck"][2]]) if axis is None else np.asarray(axis)
        a = np.arctan2(P[:, 0] - c[0], P[:, 2] - c[2]) % (2 * math.pi)
        o = np.argsort(a)
        a, P = a[o], P[o]
        t = np.linspace(a[0], a[-1], n)
        # The mean of what lies there: an edge of cloth may fold back on itself.
        Q = np.stack([np.interp(t, a, P[:, i]) for i in range(3)], 1)
        Q[1:-1] = 0.25 * Q[:-2] + 0.5 * Q[1:-1] + 0.25 * Q[2:]
        return Q, t

    def off(self, V, far):
        """Lifts points so that they lie at least `far` over the cloth."""
        from scipy.spatial import cKDTree

        _, i = cKDTree(self.X).query(V)
        d = ((V - self.X[i]) * self.Nf[i]).sum(1)
        return V + self.Nf[i] * np.maximum(0, far - d)[:, None]

    def below(self, tops, margin=0.040):
        """
        What may be worn over it, {name: region(V, W)}: more than `margin` in
        under one of those it is left out of the picture when that one is on.
        """
        L = self.low
        self.over = list(tops)
        L["under"] = np.zeros(len(L["V"]), int)
        for i, region in enumerate(tops.values()):
            L["under"] |= (region(L["V"], L["W"]) > margin * self.k) * (1 << i)
        return self

    def add(self, V, N, F, UV=None, W=None, a=0.95, under=()):
        """
        Sews something on: a collar, a cord. Without places on the picture it
        takes those of the cloth it lies nearest to. under: the garments that
        go over it, and hide it when they are worn.
        """
        from scipy.spatial import cKDTree

        L = self.low
        _, i = cKDTree(L["V"]).query(V)
        n = len(L["V"])
        if "under" in L:
            L["under"] = np.concatenate([L["under"], np.full(len(V), sum(1 << self.over.index(q) for q in under if q in self.over))])
        L["F"] = np.concatenate([L["F"], np.asarray(F) + n])
        L["V"], L["N"] = np.concatenate([L["V"], V]), np.concatenate([L["N"], N])
        L["UV"] = np.concatenate([L["UV"], L["UV"][i] if UV is None else UV])
        L["W"] = np.concatenate([L["W"], L["W"][i] if W is None else W])
        for x in {"free", "out"} & L.keys():
            L[x] = np.concatenate([L[x], L[x][i]])
        L["a"] = np.concatenate([L["a"], np.broadcast_to(a, len(V))])
        return self

    # -- what it hides

    def covers(self, V, W, region, margin=0.012):
        """Which points of the light body lie under it, more than `margin` from its edges."""
        g = region(V, W)
        return g > margin * self.k

    def put(self, g, s, name, q=(82, 78), weave=(1400, 1400, 0.35), extras=None, cut=None):
        """Into the file. cut: the name its folds are kept under, when several prints are on one and the same cloth."""
        L, P = self.low, self.pictures
        a = np.clip(0.30 + 0.70 * L["a"], 0, 1)
        C = np.stack([a**0.95, a, a**1.05], 1)
        half = P["orm"].reshape(P["orm"].shape[0] // 4, 4, P["orm"].shape[1] // 4, 4, 3).mean((1, 3))
        same = cut or name
        mat = g.material(name, rough=1.0, map=g.picture(P["col"], name, q[0]), normal=g.picture(P["nor"], same + "_n", q[1]), orm=g.picture(half, same + "_o", 75), both=True, extras={"kind": "cloth", "weave": list(weave)})
        more = None
        if "under" in L:
            hid = L["under"].astype(np.uint16)
            more, extras = {"_COVER": np.stack([hid, hid * 0], 1)}, {**(extras or {}), "cover": self.over}
        if "free" in L:
            more = {**(more or {}), "_HEM": np.round(np.hstack([L["free"], octant(L["out"])]) * 127).astype(np.int8)}
        g.mesh(name, L["V"], L["N"], L["F"], mat, UV=np.clip(L["UV"], 0, 1), C=C, W=four(L["W"]), skin=s, extras=extras, more=more)
        return len(L["F"])


def seam(g, at, wide=0.0011):
    """A groove along a line `at` metres from an edge."""
    return np.exp(-(((g - at) / wide) ** 2))


def tube(P, r, around=5, ends=True):
    """A cord along points."""
    P = np.asarray(P, float)
    d = unit(np.gradient(P, axis=0))
    a = np.cross(d, [0.31, 0.2, 0.93])
    a = unit(a)
    b = np.cross(d, a)
    t = 2 * math.pi * np.arange(around) / around
    r = np.broadcast_to(r, len(P))
    N = a[:, None] * np.cos(t)[None, :, None] + b[:, None] * np.sin(t)[None, :, None]
    V = P[:, None] + N * r[:, None, None]
    n = len(P)
    i = np.arange(n * around).reshape(n, around)
    q = np.stack([i[:-1], i[1:], np.roll(i, -1, 1)[1:], np.roll(i, -1, 1)[:-1]], -1).reshape(-1, 4)
    F = tris(q)
    V, N = V.reshape(-1, 3), N.reshape(-1, 3)
    # Whichever way round it came out: facing out.
    f = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    if (f * N[F[:, 0]]).sum() < 0:
        F = F[:, ::-1]
    return V, N, F


def waistline(p, B):
    """Where trousers sit: the same line as the edge of the tan."""
    k = p.height / 1.795
    return p.points["hips"][1] + 0.085 * k + 0.25 * (B[:, 2] - 0.02)


def collar_line(p, B, front=0.0, back=0.0):
    """
    The height of a round neck for each place, lower in front. By the angle
    round the neck: each way from its middle the skin is met once, so the line
    runs clean over collarbones and hollows.
    """
    k = p.height / 1.795
    c = p.points["neck"]
    a = np.arctan2(np.abs(B[:, 0]), B[:, 2] - (c[2] + 0.012 * k))
    y = 0.014 - 0.031 * np.cos(a) - 0.008 * np.cos(2 * a)
    return c[1] + k * (y - front * S(np.cos(a), -0.1, 0.9) - back * S(-np.cos(a), -0.1, 0.9))


def top_edges(p, sleeve=0.20, hem=-0.045, neck=(0.0, 0.0), armhole=None, scoop=None, front=None, **_):
    """
    Where a top ends, by itself: edges(B, W) says how far inside each edge a
    point lies, m, and region(V, W) how far in under it. For what goes below it.
    """
    k = p.height / 1.795
    P = p.points
    y0 = P["hips"][1] + hem * k

    def edges(B, W):
        m = np.where(B[:, 0:1] >= 0, 1.0, -1.0)
        la = (B * np.concatenate([m, np.ones((len(B), 2))], 1) - P["upperarm_L"]) @ ARM
        aw = share(W, ARMS)
        g = {"hem": B[:, 1] - y0 - 0.012 * k * np.cos(np.arctan2(B[:, 0], B[:, 2]) * 2)}
        g["neck"] = collar_line(p, B, *neck) - B[:, 1]
        if scoop:
            x, yf, yb = scoop
            deep = np.where(B[:, 2] > 0, yf, yb) * k
            r = np.sqrt((B[:, 0] / (x * k)) ** 2 + (np.minimum(0, B[:, 1] - (P["neck"][1] + 0.022 * k)) / deep) ** 2)
            g["neck"] = np.minimum(g["neck"] + 0.02 * k, (r - 1) * x * k)
        if armhole:
            e = np.interp((B[:, 1] - P["upperarm_L"][1]) / k, *armhole) * k
            # And none of it goes out along the inside of the arm: it stood there as a flap.
            g["sleeve"] = np.minimum(e - np.abs(B[:, 0]), (0.62 - aw) * 0.10 * k)
        else:
            g["sleeve"] = np.where(aw > 0.5, sleeve * k - la, 0.2)
        if front:
            t = S(P["neck"][1] - B[:, 1], 0, P["neck"][1] - y0)
            gap = (front[0] + (front[1] - front[0]) * t) * k
            g["front"] = np.where(B[:, 2] > 0.0, np.abs(B[:, 0]) - gap, 0.2)
        return g

    # What it does not reach: the hands, and of a top without sleeves the arms.
    bare = ARMS if armhole else ("hand", "fingers", "fingertips", "thumb", "pinky")

    def region(V, W):
        g = edges(V, W)
        # The shoulders are hardly lower than the neck: there it is how far out from it they are that counts.
        out = np.hypot(V[:, 0], V[:, 2] - P["neck"][2]) - (scoop[0] if scoop else 0.078) * k
        g["neck"] = np.where(g["neck"] > 0, np.maximum(g["neck"], out), g["neck"])
        return np.minimum.reduce(list(g.values()) + [np.where(share(W, bare) > 0.4, -1.0, 1.0)])

    return edges, region


def top(sk, sleeve=0.20, hem=-0.045, neck=(0.0, 0.0), room=0.020, arm=0.012, wide=1.035, tall=1.0, armhole=None, scoop=None, front=None, over=None, thick=0.004, fine=1, steps=90, soft=14, tight=False, bend=0.12, cuffs=0.0, band=0.0):
    """
    Something for the upper body. sleeve: how far down the arm, m; hem: how
    far over the hip joint it ends; room: how far it stands off at the waist;
    armhole: cut like a tank top; scoop: (wide, deep in front, deep behind);
    front: open down the front, (gap at the neck, gap at the hem).
    """
    p = sk.p
    k = p.height / 1.795
    P = p.points
    c = Cloth(sk, soft=soft)
    y0 = P["hips"][1] + hem * k
    la, aw, B = c.along("upperarm", ARM), c.arms(), c.B
    hand = share(c.A["W"], ("hand", "fingers", "fingertips", "thumb", "pinky"))
    head = c.A["W"][:, [BI["head"], BI["jaw"]]].sum(1)
    legs_in = B[:, 1] > y0 - 0.05 * k
    c.only(legs_in & ((aw < 0.5) | (la < (sleeve + 0.05) * k)) & (hand < 0.5) & (head < 0.8) & (B[:, 1] < collar_line(p, B, *neck) + 0.06 * k))
    c.fine(fine)

    edges, region = top_edges(p, sleeve, hem, neck, armhole, scoop, front)
    for name in edges(c.B, c.A["W"]):
        c.cut(name, edges(c.B, c.A["W"])[name])
    c.whole()
    B = c.B
    la, aw = c.along("upperarm", ARM), c.arms()
    y = B[:, 1]
    off = thick + 0.001 + room * k * S(P["chest"][1] + 0.12 * k - y, 0, 0.24 * k) * (1 - aw)
    off = off + aw * arm * k * S(la, 0.0, 0.12 * k)
    if cuffs:
        off = off - aw * arm * 0.8 * k * S(la, (sleeve - cuffs) * k, (sleeve - cuffs * 0.5) * k)
    if band:
        off = off * (1 - 0.75 * S(y0 + band * k - y, -0.01 * k, 0.015 * k))
    c.blow(off)
    if not tight:
        T = thick + (0 if over else 0.0065) * S(waistline(p, B) + 0.02 * k - y, -0.01, 0.01)
        w = 1 + (wide - 1) * (0.35 + 0.65 * S(P["chest"][1] + 0.16 * k - y, 0, 0.2 * k))
        if band:
            w = w - (wide - 1 + 0.06) * S(y0 + band * k - y, -0.01 * k, 0.015 * k)
        if cuffs:
            w = w - (wide - 1 + 0.10) * aw * S(la, (sleeve - cuffs) * k, (sleeve - cuffs * 0.5) * k)
        # It hangs from the shoulders.
        up = c.A["N"][:, 1]
        pin = 0.75 * S(y, P["upperarm_L"][1] - 0.045 * k, P["upperarm_L"][1] + 0.020 * k) * S(up, -0.1, 0.45) * (1 - S(la, 0.01 * k, 0.07 * k))
        c.drape(thick=T, wide=w, tall=tall, steps=steps, bend=bend, over=over, pin=pin)
    c.hang(14 if not tight else 6)
    if over:
        # Over the trousers it is fastened to him as they are, or they come through when he bends.
        from scipy.spatial import cKDTree

        # The end of a long sleeve is lower than the waist too when he stands with his arms down, and stays with the arm.
        t = (S(waistline(p, B) - y, -0.02 * k, 0.02 * k) * (1 - S(c.arms(), 0.2, 0.6)))[:, None]
        c.A["W"] = c.A["W"] * (1 - t) + over[0].A["W"][cKDTree(over[0].X).query(c.X)[1]] * t
        c.hang(4)
    if not tight and not band:
        # A loose shirt swings from the ribs down.
        s = 0.72 * S(P["spine"][1] + 0.07 * k - c.X[:, 1], 0, 0.17 * k) * (1 - c.arms())
        f = S(c.B[:, 2], -0.03 * k, 0.03 * k)
        c.loose(s, f)
    c.edges, c.region = edges, region
    return c


def bottoms(sk, down=None, below=None, room=0.012, flare=0.010, wide=1.04, tall=1.0, rise=0.0, thick=0.004, steps=90, fine=1, tight=False, soft=14, bend=0.12, swing=0.8, over=None):
    """Something for the legs. down: how far down the thigh it ends, m from the hip joint; below: or how far below the knee."""
    p = sk.p
    k = p.height / 1.795
    P = p.points
    c = Cloth(sk, soft=soft)
    long = np.linalg.norm(P["shin_L"] - P["thigh_L"])

    def edges(B, W):
        m = np.where(B[:, 0:1] >= 0, 1.0, -1.0)
        Q = B * np.concatenate([m, np.ones((len(B), 2))], 1)
        g = {"waist": waistline(p, B) + rise * k - B[:, 1]}
        if below is None:
            g["hem"] = down * k - (Q - P["thigh_L"]) @ THIGH
        else:
            g["hem"] = below * k - (Q - P["shin_L"]) @ SHIN
        return g

    B, W = c.B, c.A["W"]
    e = edges(B, W)
    c.only((c.arms() < 0.4) & (e["waist"] > -0.04 * k) & (e["hem"] > -0.05 * k) & (B[:, 1] < P["chest"][1]))
    c.fine(fine)
    for name in ("waist", "hem"):
        c.cut(name, edges(c.B, c.A["W"])[name])
    B = c.B
    g = {n: c.A[n] for n in c.g}
    ld = c.along("thigh", THIGH)
    end = (down if below is None else long / k + below) * k
    t = np.clip(ld / end, 0, 1)
    off = thick * 0.8 + 0.001 + room * k * S(g["waist"], 0.02 * k, 0.12 * k) + flare * k * S(t, 0.1, 1.0)
    crotch = S(P["thigh_L"][1] - 0.02 * k - B[:, 1], 0, 0.05 * k)
    off = np.where(crotch > 0, np.minimum(off, thick * 0.8 + np.abs(B[:, 0]) * 0.55), off)
    c.blow(off)
    if not tight:
        w = 1 + (wide - 1) * S(g["waist"], 0.02 * k, 0.07 * k)
        pin = 0.9 * S(0.034 * k - g["waist"], 0, 0.006 * k)
        c.drape(thick=thick, wide=w, tall=tall, steps=steps, pin=pin, sides=True, bend=bend, over=over, grip=0.35)
    c.hang(12 if not tight else 6)
    if swing and below is None:
        for s in SIDES:
            m = c.B[:, 0] * (1 if s == "L" else -1) > 0
            pivot = np.linalg.norm(P[f"cuff_{s}"] - P[f"thigh_{s}"])
            c.swing(f"cuff_{s}", swing * m * S(ld, pivot * 0.85, end) * np.clip(c.legs() * 1.4, 0, 1))
    c.edges = edges
    c.region = lambda V, W: np.minimum.reduce(list(edges(V, W).values()) + [np.where(share(W, ARMS) > 0.4, -1.0, 1.0)])
    return c


# ------------------------------------------------------------------ the file --


PACK = """
import { readFileSync, writeFileSync } from "node:fs";
const [src, dst, lib] = process.argv.slice(2);
const { MeshoptEncoder: E } = await import(lib);
await E.ready;
const views = JSON.parse(readFileSync(src + ".json", "utf8"));
const all = readFileSync(src);
const read = (v) => new Uint8Array(all.subarray(v.at, v.at + v.n * v.stride));
// Places: as whole numbers of one and the same small step.
const places = (v) => new Uint8Array(E.encodeFilterExp(new Float32Array(read(v).buffer), v.n, v.stride, v.bits, "SharedComponent").buffer);
// Ways: as two numbers, the third follows from them.
const ways = (v) => new Uint8Array(E.encodeFilterOct(Float32Array.from(new Int8Array(read(v).buffer), (x) => x / 127), v.n, v.stride, 8).buffer);
const as = { EXPONENTIAL: places, OCTAHEDRAL: ways };
const out = views.map((v) => Buffer.from(E.encodeGltfBuffer((as[v.filter] ?? read)(v), v.n, v.stride, v.mode)));
writeFileSync(dst, Buffer.concat(out));
writeFileSync(dst + ".json", JSON.stringify(out.map((b) => b.length)));
"""


ORDER = """
import { readFileSync, writeFileSync } from "node:fs";
const [src, dst, lib] = process.argv.slice(2);
const { MeshoptEncoder: E } = await import(lib);
await E.ready;
const b = readFileSync(src);
const F = new Uint32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
const [to] = E.reorderMesh(F, true, true);
const from = new Uint32Array(to.length);
to.forEach((n, i) => { if (n < from.length) from[n] = i; });
writeFileSync(dst, Buffer.from(F.map((i) => from[i]).buffer));
"""


def neighbourly(F):
    """The same triangles in an order in which each comes after one it touches: a third of the size when packed, and drawn sooner."""
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, js = (os.path.join(tmp, x) for x in ("in", "out", "order.mjs"))
        open(src, "wb").write(np.asarray(F, np.uint32).tobytes())
        open(js, "w").write(ORDER)
        lib = os.path.join(REPO, "node_modules", "meshoptimizer", "meshopt_encoder.js")
        subprocess.run(["node", js, src, dst, "file://" + lib], check=True)
        return np.fromfile(dst, np.uint32).reshape(-1, 3).astype(int)


def packed(blob, views):
    """The points and corners of a file as EXT_meshopt_compression has them. views: [{at, n, stride, mode, filter, bits}]; gives a list of bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        src, dst, js = (os.path.join(tmp, x) for x in ("in", "out", "pack.mjs"))
        open(src, "wb").write(bytes(blob))
        json.dump(views, open(src + ".json", "w"))
        open(js, "w").write(PACK)
        lib = os.path.join(REPO, "node_modules", "meshoptimizer", "meshopt_encoder.js")
        subprocess.run(["node", js, src, dst, "file://" + lib], check=True)
        all_, out, at = open(dst, "rb").read(), [], 0
        for n in json.load(open(dst + ".json")):
            out.append(all_[at:at + n])
            at += n
        return out


class Glb:
    """One rig, many meshes on it, and their pictures: written by hand, so nothing is in it that the game does not use."""

    def __init__(self, widest=4096):
        """widest: no picture in it is larger, unless it is asked for whole."""
        self.widest = widest
        self.j = {
            "asset": {"version": "2.0", "generator": "hugoslekstuga human.py"},
            "scene": 0, "scenes": [{"nodes": []}], "nodes": [], "meshes": [], "accessors": [], "bufferViews": [], "materials": [], "skins": [],
            "textures": [], "images": [], "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}],
        }
        self.bin = bytearray()
        self.pictures = {}
        self.exts = set()

    def view(self, data, target=None, stride=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        v = {"buffer": 0, "byteOffset": len(self.bin), "byteLength": len(data)}
        if stride:
            v["byteStride"] = stride
        if target:
            v["target"] = target
        self.bin += data
        self.j["bufferViews"].append(v)
        return len(self.j["bufferViews"]) - 1

    def accessor(self, a, kind, norm=False, target=34962, bounds=False):
        a = np.ascontiguousarray(a)
        ct = {"int8": 5120, "uint8": 5121, "int16": 5122, "uint16": 5123, "uint32": 5125, "float32": 5126}[str(a.dtype)]
        stride = a.strides[0] if a.ndim > 1 and target == 34962 and kind == "VEC3" and a.shape[1] == 4 else None
        acc = {"bufferView": self.view(a.tobytes(), target, stride), "componentType": ct, "count": len(a), "type": kind}
        if norm:
            acc["normalized"] = True
        if bounds:
            acc["min"], acc["max"] = [float(x) for x in a.min(0)], [float(x) for x in a.max(0)]
        self.j["accessors"].append(acc)
        return len(self.j["accessors"]) - 1

    def node(self, name, parent=None, **more):
        self.j["nodes"].append({"name": name, **more})
        i = len(self.j["nodes"]) - 1
        if parent is None:
            self.j["scenes"][0]["nodes"].append(i)
        else:
            self.j["nodes"][parent].setdefault("children", []).append(i)
        return i

    def rig(self, points, name="rig", extras=None):
        """The armature. extras: {bone: {...}}. Gives the skin's number."""
        turn = bone_frames()
        root = self.node(name)
        ids, inv = {}, []
        for b in BONES:
            p = parent_of(b)
            R, t = turn[b], points[b]
            if p:
                Rp, tp = turn[p], points[p]
                local, at = Rp.T @ R, Rp.T @ (t - tp)
            else:
                local, at = R, t
            # A hundredth of a millimetre at the end of an arm; and no "0.0", there are hundreds of them.
            short = lambda x: int(x) if x == int(x) else x
            more = {"translation": [short(round(float(x), 5)) for x in at], "rotation": [short(round(float(x), 6)) for x in quat(local)]}
            if extras and b in extras:
                more["extras"] = extras[b]
            ids[b] = self.node(b, ids[p] if p else root, **more)
            m = np.eye(4)
            m[:3, :3] = R.T
            m[:3, 3] = -R.T @ t
            inv.append(m.T.ravel())
        inv = self.accessor((np.round(np.array(inv) * 65536) / 65536).astype(np.float32), "MAT4", target=None)
        self.j["accessors"][inv]["_as"] = {}
        self.j["skins"].append({"name": name, "inverseBindMatrices": inv, "joints": [ids[b] for b in BONES], "skeleton": ids["hips"]})
        self.root = root
        return len(self.j["skins"]) - 1

    def picture(self, img, name, quality=88, kind="webp", lossless=False, whole=False):
        """
        A picture from an array (sRGB or data, 0..1, row 0 at the top), kept once
        under its name. Gives the texture's number.
        """
        from io import BytesIO

        from PIL import Image

        if name in self.pictures:
            return self.pictures[name]
        a = np.clip(np.round(np.asarray(img) * 255), 0, 255).astype(np.uint8)
        im = Image.fromarray(a)
        if max(im.size) > self.widest and not whole:
            im = im.resize([round(x * self.widest / max(im.size)) for x in im.size], Image.LANCZOS)
        f = BytesIO()
        if kind == "webp":
            im.save(f, "WEBP", quality=quality, method=6, lossless=lossless, exact=True)
        elif kind == "jpg":
            im.save(f, "JPEG", quality=quality, subsampling=0, optimize=True)
        else:
            im.save(f, "PNG", optimize=True)
        self.j["images"].append({"name": name, "mimeType": {"webp": "image/webp", "jpg": "image/jpeg", "png": "image/png"}[kind], "bufferView": self.view(f.getvalue())})
        i = len(self.j["images"]) - 1
        if kind == "webp":
            self.exts.add("EXT_texture_webp")
            self.j["textures"].append({"sampler": 0, "extensions": {"EXT_texture_webp": {"source": i}}})
        else:
            self.j["textures"].append({"sampler": 0, "source": i})
        self.pictures[name] = len(self.j["textures"]) - 1
        self.sizes = getattr(self, "sizes", {}) | {name: len(f.getvalue())}
        return self.pictures[name]

    def material(self, name, color=(1, 1, 1), rough=0.6, metal=0.0, map=None, normal=None, orm=None, cut=None, both=False, extras=None):
        """color is linear; map, normal and orm are textures' numbers. orm: green rough, blue metal, red ours."""
        for i, m in enumerate(self.j["materials"]):
            if m["name"] == name:
                return i
        pbr = {"baseColorFactor": [*(float(c) for c in color), 1.0], "roughnessFactor": rough, "metallicFactor": metal}
        m = {"name": name, "pbrMetallicRoughness": pbr}
        if map is not None:
            pbr["baseColorTexture"] = {"index": map}
        if orm is not None:
            pbr["metallicRoughnessTexture"] = {"index": orm}
        if normal is not None:
            m["normalTexture"] = {"index": normal}
        if cut is not None:
            m["alphaMode"], m["alphaCutoff"] = "MASK", cut
        if both:
            m["doubleSided"] = True
        if extras:
            m["extras"] = extras
        self.j["materials"].append(m)
        return len(self.j["materials"]) - 1

    def mesh(self, name, V, N, F, material, UV=None, C=None, W=None, skin=None, extras=None, parent=None, more=None):
        """One mesh, one material. C: linear colour, W: (which, how much) from `four`, more: attributes of our own, {"_NAME": floats, uint16, or int8 as parts of 1}."""
        # One list that is longer than the others would be taken without a word, and everything after the gap be somewhere else on the picture.
        assert all(a is None or len(a) == len(V) for a in (N, UV, C, *(W or ()), *(more or {}).values())), f"{name}: not as many of everything as there are points"
        # A way needs no twelve bytes: half a degree is near enough under a picture of the bumps.
        self.exts.add("KHR_mesh_quantization")
        # The points in the order the corners meet them: read sooner, packed smaller. What no corner meets is left out.
        F = neighbourly(F)
        used, first, F = np.unique(F, return_index=True, return_inverse=True)
        order = np.argsort(first)
        F, used = np.argsort(order)[F.ravel()].reshape(-1, 3), used[order]
        V, N, UV, C = (None if a is None else np.asarray(a)[used] for a in (V, N, UV, C))
        W = None if W is None else (W[0][used], W[1][used])
        more = {k: np.asarray(a)[used] for k, a in (more or {}).items()}
        n = np.zeros((len(V), 4), np.int8)
        n[:, :3] = np.round(unit(N) * 127)
        at = {"POSITION": self.accessor(np.round(np.asarray(V, float) * 16384).astype(np.float32) / 16384, "VEC3", bounds=True), "NORMAL": self.accessor(n, "VEC3", norm=True)}
        # How many bits it takes to say how far out anything is, in the steps they have been rounded to.
        q = np.round(np.asarray(V, float) * 16384)
        step = 16384 // 2 ** next(i for i in (3, 2, 1, 0) if i == 0 or not (q % 2**i).any())
        bits = 1 + int(np.ceil(np.log2(max(1e-3, float(np.abs(V).max())) * step)))
        self.j["accessors"][at["POSITION"]]["_as"] = dict(filter="EXPONENTIAL", bits=bits)
        self.j["accessors"][at["NORMAL"]]["_as"] = dict(filter="OCTAHEDRAL")
        if UV is not None:
            UV = np.asarray(UV, float)
            if UV.min() >= 0 and UV.max() <= 1:
                at["TEXCOORD_0"] = self.accessor(np.round(UV * 65535).astype(np.uint16), "VEC2", norm=True)
            else:
                at["TEXCOORD_0"] = self.accessor(UV.astype(np.float32), "VEC2")
        if C is not None:
            C = np.clip(np.asarray(C, float), 0, 1)
            C = np.hstack([C, np.ones((len(C), 4 - C.shape[1]))]) if C.shape[1] < 4 else C
            at["COLOR_0"] = self.accessor(np.round(C * 255).astype(np.uint8), "VEC4", norm=True)
        if W is not None:
            k, w = W
            q = np.round(w * 255).astype(int)
            q[:, 0] += 255 - q.sum(1)
            at["JOINTS_0"] = self.accessor(k.astype(np.uint8), "VEC4")
            at["WEIGHTS_0"] = self.accessor(q.astype(np.uint8), "VEC4", norm=True)
        for k, a in more.items():
            small = a.dtype == np.int8
            at[k] = self.accessor(a if small else a.astype(np.uint16 if a.dtype.kind in "ui" else np.float32), f"VEC{a.shape[1]}", norm=small)
        ix = self.accessor(F.ravel().astype(np.uint16 if len(V) < 65535 else np.uint32), "SCALAR", target=34963)
        self.j["meshes"].append({"name": name, "primitives": [{"attributes": at, "indices": ix, "material": material}]})
        more = {"mesh": len(self.j["meshes"]) - 1}
        if skin is not None:
            more["skin"] = skin
        if extras:
            more["extras"] = extras
        return self.node(name, parent, **more)

    def _packed(self):
        """The same file with its points and corners packed: a third of their size, and the loader needs its decoder."""
        j = json.loads(json.dumps(self.j))
        old, name = j["bufferViews"], "EXT_meshopt_compression"
        size = {5120: 1, 5121: 1, 5122: 2, 5123: 2, 5125: 4, 5126: 4}
        wide = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
        jobs = []
        for a in j["accessors"]:
            v = old[a["bufferView"]]
            if "target" in v or "_as" in a:
                corners, how = v.get("target") == 34963, a.pop("_as", {})
                jobs.append((a["bufferView"], dict(at=v["byteOffset"], n=a["count"], stride=v.get("byteStride") or size[a["componentType"]] * wide[a["type"]], mode="TRIANGLES" if corners else "ATTRIBUTES", **how)))
        small = dict(zip([i for i, _ in jobs], zip([w for _, w in jobs], packed(self.bin, [w for _, w in jobs]))))
        out, views, plain = bytearray(), [], 0
        for i, v in enumerate(old):
            while len(out) % 4:
                out.append(0)
            if i in small:
                w, data = small[i]
                n = w["n"] * w["stride"]
                new = {**v, "buffer": 1, "byteOffset": plain, "byteLength": n, "extensions": {name: {"buffer": 0, "byteOffset": len(out), "byteLength": len(data), "byteStride": w["stride"], "count": w["n"], "mode": w["mode"], **({"filter": w["filter"]} if "filter" in w else {})}}}
                plain += n + -n % 4
            else:
                data = self.bin[v["byteOffset"]:v["byteOffset"] + v["byteLength"]]
                new = {**v, "byteOffset": len(out)}
            out += data
            views.append(new)
        while len(out) % 4:
            out.append(0)
        j["bufferViews"] = views
        j["buffers"] = [{"byteLength": len(out)}, {"byteLength": plain, "extensions": {name: {"fallback": True}}}]
        return j, out, self.exts | {name}

    def save(self, path, pack=False):
        """Writes the file, whole at every moment. pack: smaller, for a loader that has been given the meshopt decoder."""
        while len(self.bin) % 4:
            self.bin.append(0)
        if pack:
            j, blob, exts = self._packed()
        else:
            j, blob, exts = json.loads(json.dumps(self.j)), self.bin, self.exts
            for a in j["accessors"]:
                a.pop("_as", None)
            j["buffers"] = [{"byteLength": len(blob)}]
        j = {k: v for k, v in j.items() if v not in ([], {})}
        if exts:
            j["extensionsUsed"] = sorted(exts)
            j["extensionsRequired"] = sorted(exts)
        t = json.dumps(j, separators=(",", ":")).encode()
        t += b" " * (-len(t) % 4)
        tmp = path + ".part"
        with open(tmp, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(t) + 8 + len(blob)))
            f.write(struct.pack("<II", len(t), 0x4E4F534A) + t)
            f.write(struct.pack("<II", len(blob), 0x004E4942) + bytes(blob))
        os.replace(tmp, path)
        return os.path.getsize(path)


def quat(R):
    """A turn as x, y, z, w."""
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2
        q = [(R[2, 1] - R[1, 2]) / s, (R[0, 2] - R[2, 0]) / s, (R[1, 0] - R[0, 1]) / s, 0.25 * s]
    else:
        i = int(np.argmax(np.diag(R)))
        a, b = (i + 1) % 3, (i + 2) % 3
        s = math.sqrt(max(1e-12, R[i, i] - R[a, a] - R[b, b] + 1)) * 2
        q = [0.0] * 4
        q[i] = 0.25 * s
        q[a] = (R[a, i] + R[i, a]) / s
        q[b] = (R[b, i] + R[i, b]) / s
        q[3] = (R[b, a] - R[a, b]) / s
    q = np.array(q)
    return q / np.linalg.norm(q)
