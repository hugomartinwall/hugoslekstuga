"""
Everything he can do on his feet, as movement of real people.

Reads the motion capture database of Carnegie Mellon University (mocap.cs.cmu.edu,
free to use; here as one HDF5 file with 836 of its takes, 33 pictures a second),
lays it on the bones of our own rig, cleans it, and writes
public/dyning/moves.v1.bin. What no camera ever saw there (swimming, hanging
from an edge, a zip) is posed by hand further down, joint by joint.

    export DYNING_MOCAP=.../cmu.h5
    python scripts/dyning/moves.py [OUT.bin]          # needs numpy and h5py, nothing else

How it is told. A pose is a turn for each of nineteen bones, away from the rest
pose of the rig and in the axes of the model (x his left, y up, z ahead), told
against the bone it hangs from; and where the hips are over the ground between
his feet. So it does not matter how a bone was rolled in Blender, nor how tall
somebody is. The bones in between (spine, neck, knees, elbows, seat) are half
turns, and the game makes those itself: see lib/dyning/render/gait/rig.ts.

A LOOP is one whole stride (or stroke) in 32 pictures: 0 is the left foot
coming down and 0.5 the right one. It is the mean of every good stride in the
takes it is made of, and of their mirror images, so nobody limps. While a foot
is down it goes back under him at exactly the speed the loop is for (STRIDE in
content/legs.ts), at height 0. A SHOT is a move with an end, 30 a second.

The file: "DYM1", the length of the head (uint32), the head (JSON), and then
for each picture 19 turns (three int16 each: the smallest three of a
quaternion, the place of the fourth in the two lowest bits of the first two),
the hips (three int16, tenths of a millimetre) and one int16 more that says
which foot is down (1 the left, 2 the right).
"""
import json
import os
import struct
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(ROOT, "public/dyning/surfer.v1.glb")
OUT = os.path.join(ROOT, "public/dyning/moves.v1.bin")

# ------------------------------------------------------------------- the rig --

KEPT = ["hips", "chest", "head"] + [f"{b}_{s}" for s in "LR" for b in ("clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe")]
KI = {b: i for i, b in enumerate(KEPT)}
HANGS = {"hips": None, "chest": "hips", "head": "chest"}
for _s in "LR":
    HANGS.update({
        f"clavicle_{_s}": "chest", f"upperarm_{_s}": f"clavicle_{_s}", f"forearm_{_s}": f"upperarm_{_s}", f"hand_{_s}": f"forearm_{_s}",
        f"thigh_{_s}": "hips", f"shin_{_s}": f"thigh_{_s}", f"foot_{_s}": f"shin_{_s}", f"toe_{_s}": f"foot_{_s}",
    })
PARENT = [KI[HANGS[b]] if HANGS[b] else -1 for b in KEPT]
TWIN = [KI[b[:-1] + {"L": "R", "R": "L"}[b[-1]]] if b[-2:] in ("_L", "_R") else KI[b] for b in KEPT]


def quat_m(q):
    """xyzw to matrices, any shape in front."""
    q = np.asarray(q, float)
    q = q / np.linalg.norm(q, axis=-1, keepdims=True)
    x, y, z, w = np.moveaxis(q, -1, 0)
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1),
    ], -2)


def m_quat(m):
    m = np.asarray(m)
    shape = m.shape[:-2]
    m = m.reshape(-1, 3, 3)
    a, b, c = m[:, 0, 0], m[:, 1, 1], m[:, 2, 2]
    t = np.stack([1 + a - b - c, 1 - a + b - c, 1 - a - b + c, 1 + a + b + c], 1)
    k = t.argmax(1)
    s = 2 * np.sqrt(np.maximum(t[np.arange(len(m)), k], 1e-12))
    d = [m[:, 2, 1] - m[:, 1, 2], m[:, 0, 2] - m[:, 2, 0], m[:, 1, 0] - m[:, 0, 1]]
    e = [m[:, 0, 1] + m[:, 1, 0], m[:, 0, 2] + m[:, 2, 0], m[:, 1, 2] + m[:, 2, 1]]
    rows = {0: [s / 4, e[0] / s, e[1] / s, d[0] / s], 1: [e[0] / s, s / 4, e[2] / s, d[1] / s], 2: [e[1] / s, e[2] / s, s / 4, d[2] / s], 3: [d[0] / s, d[1] / s, d[2] / s, s / 4]}
    q = np.zeros((len(m), 4))
    for kk, row in rows.items():
        g = k == kk
        for j in range(4):
            q[g, j] = row[j][g]
    return (q / np.linalg.norm(q, axis=1, keepdims=True)).reshape(shape + (4,))


def unit(v):
    v = np.asarray(v, float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


def basis(d, h):
    x = unit(d)
    y = np.asarray(h, float)
    y = unit(y - (y * x).sum(-1, keepdims=True) * x)
    return np.stack([x, y, np.cross(x, y)], -1)


def about(axis, deg):
    """A turn about an axis, degrees; either may be a list."""
    a = np.radians(np.asarray(deg, float))[..., None] / 2
    return quat_m(np.concatenate([unit(axis) * np.sin(a), np.cos(a)], -1))


def soft(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def rest_pose(path):
    """Where every bone of the model stands at rest."""
    raw = open(path, "rb").read()
    nodes = json.loads(raw[20 : 20 + struct.unpack("<I", raw[12:16])[0]])["nodes"]
    up = {c: i for i, n in enumerate(nodes) for c in n.get("children", [])}
    done = {}

    def world(i):
        if i not in done:
            m = np.eye(4)
            m[:3, :3] = quat_m(nodes[i].get("rotation", [0, 0, 0, 1]))
            m[:3, 3] = nodes[i].get("translation", [0, 0, 0])
            done[i] = world(up[i]) @ m if i in up else m
        return done[i]

    return {n["name"]: world(i)[:3, 3] for i, n in enumerate(nodes) if "name" in n}


J = rest_pose(MODEL)
THIGH = np.linalg.norm(J["shin_L"] - J["thigh_L"])
SHIN = np.linalg.norm(J["foot_L"] - J["shin_L"])
LEG = THIGH + SHIN
UPPER = np.linalg.norm(J["forearm_L"] - J["upperarm_L"])
LOWER = np.linalg.norm(J["hand_L"] - J["forearm_L"])
# Under the foot: the heel, and the ball just under the toe joint.
HEEL = {s: np.array([J[f"foot_{s}"][0], 0, J[f"foot_{s}"][2] - 0.045]) - J[f"foot_{s}"] for s in "LR"}
BALL = {s: np.array([J[f"toe_{s}"][0], 0, J[f"toe_{s}"][2]]) - J[f"foot_{s}"] for s in "LR"}


def our_axes():
    """Each bone at rest: the way it points, and a second way that says how it is turned about itself."""
    a = {b: ((0, 1, 0), (0, 0, 1)) for b in ("hips", "chest", "head", "clavicle_L", "clavicle_R")}
    for s in "LR":
        whole = unit(J[f"hand_{s}"] - J[f"upperarm_{s}"])
        back = np.array([0, 0, -1.0])
        fold = np.cross(unit(back - back @ whole * whole), whole)
        a[f"upperarm_{s}"] = (J[f"forearm_{s}"] - J[f"upperarm_{s}"], fold)
        a[f"forearm_{s}"] = (J[f"hand_{s}"] - J[f"forearm_{s}"], fold)
        a[f"hand_{s}"] = (J[f"fingers_{s}"] - J[f"hand_{s}"], (0, 0, 1))
        a[f"thigh_{s}"] = (J[f"shin_{s}"] - J[f"thigh_{s}"], (1, 0, 0))
        a[f"shin_{s}"] = (J[f"foot_{s}"] - J[f"shin_{s}"], (1, 0, 0))
        f = (J[f"toe_{s}"] - J[f"foot_{s}"]) * [1, 0, 1]
        a[f"foot_{s}"] = a[f"toe_{s}"] = (f, (0, 1, 0))
    return a


OURS = our_axes()

# ----------------------------------------------------------------- the takes --

# The bodies in the file, as they lie there, and which of them moves which bone of ours: with the same two ways, in its own axes.
BODIES = (
    "root lfemur ltibia lfoot ltoes rhipjoint rfemur rtibia rfoot rtoes lowerback upperback thorax lowerneck upperneck head eyes "
    "lclavicle lhumerus lradius lwrist lhand lfingers lthumb rclavicle rhumerus rradius rwrist rhand rfingers rthumb"
).split()
BI = {b: i for i, b in enumerate(BODIES)}
THEIRS = {"hips": ("root", (0, 1, 0), (0, 0, 1)), "chest": ("thorax", (0, 1, 0), (0, 0, 1)), "head": ("head", (0, 1, 0), (0, 0, 1))}
for _s, _p, _o in (("L", "l", 1), ("R", "r", -1)):
    THEIRS.update({
        f"clavicle_{_s}": ("thorax", (0, 1, 0), (0, 0, 1)),
        f"upperarm_{_s}": (_p + "humerus", (0, -1, 0), (1, 0, 0)),
        f"forearm_{_s}": (_p + "radius", (0, -1, 0), (1, 0, 0)),
        f"hand_{_s}": (_p + "hand", (0, -1, 0), (-_o, 0, 0)),
        f"thigh_{_s}": (_p + "femur", (0, -1, 0), (1, 0, 0)),
        f"shin_{_s}": (_p + "tibia", (0, -1, 0), (1, 0, 0)),
        f"foot_{_s}": (_p + "foot", (0, -1, 0), (0, 0, 1)),
        f"toe_{_s}": (_p + "toes", (0, -1, 0), (0, 0, 1)),
    })
# Theirs is z up.
Y_UP = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0]], float)
DT = 0.03
_takes = None
_seen = {}


class Pose:
    """Pictures in a row: `Q[t, bone]` turns in the model's axes against the world, `H[t]` the hips' joint."""

    def __init__(self, Q, H, down=None):
        self.Q = Q
        self.H = H
        self.down = down if down is not None else np.zeros((len(H), 2), bool)

    def __len__(self):
        return len(self.H)

    def copy(self):
        return Pose(self.Q.copy(), self.H.copy(), self.down.copy())

    def cut(self, a, b):
        return Pose(self.Q[a:b].copy(), self.H[a:b].copy(), self.down[a:b].copy())

    def spun(self, yaw):
        """Turned about the vertical so that `yaw` becomes straight ahead."""
        m = about((0, 1, 0), -np.degrees(yaw))
        return Pose(m @ self.Q, self.H @ m.T, self.down.copy())

    def mirrored(self):
        m = np.diag([-1.0, 1, 1])
        return Pose(m @ self.Q[:, TWIN] @ m, self.H @ m, self.down[:, ::-1].copy())


def take(name):
    """One of theirs, on our bones, in our size, standing on y = 0."""
    global _takes
    if name in _seen:
        return _seen[name].copy()
    if _takes is None:
        import h5py

        _takes = h5py.File(os.environ["DYNING_MOCAP"], "r")
    w = _takes["CMU_" + name]["walkers/walker_0"]
    p = np.array(w["body_positions"], float).T.reshape(-1, 31, 3) @ Y_UP.T
    R = Y_UP @ quat_m(np.array(w["body_quaternions"], float).T.reshape(-1, 31, 4)[..., [1, 2, 3, 0]])
    far = lambda a, b: np.linalg.norm(p[:, BI[a]] - p[:, BI[b]], axis=1).mean()
    size = LEG / (far("lfemur", "ltibia") + far("ltibia", "lfoot"))
    Q = np.zeros((len(p), len(KEPT), 3, 3))
    for i, b in enumerate(KEPT):
        body, d, h = THEIRS[b]
        m = R[:, BI[body]]
        Q[:, i] = basis(m @ np.array(d, float), m @ np.array(h, float)) @ basis(*OURS[b]).T
    middle = size * (p[:, BI["lfemur"]] + p[:, BI["rfemur"]]) / 2
    H = middle - Q[:, 0] @ ((J["thigh_L"] + J["thigh_R"]) / 2 - J["hips"])
    out = Pose(Q, H)
    shoulders(out)
    f = feet(out)
    low = np.minimum(f["heel"][..., 1], f["ball"][..., 1])
    H[:, 1] -= np.percentile(low, 4)
    _seen[name] = out
    return out.copy()


def shoulders(p):
    """Their collarbones are stiff. A raised arm lifts the shoulder and an arm that reaches brings it forward: a third of it."""
    chest = p.Q[:, KI["chest"]]
    for s, o in (("L", 1), ("R", -1)):
        d = unit(p.Q[:, KI[f"upperarm_{s}"]] @ (J[f"forearm_{s}"] - J[f"upperarm_{s}"]))
        v = np.einsum("tji,tj->ti", chest, d)
        lift = np.clip((v[:, 1] + 0.35) * 21, -6, 26) * o
        fore = np.clip(v[:, 2] * 17, -14, 20) * -o
        p.Q[:, KI[f"clavicle_{s}"]] = chest @ about((0, 1, 0), fore) @ about((0, 0, 1), lift)


def half(a, b, t=0.5):
    qa, qb = m_quat(a), m_quat(b)
    qb = np.where((qa * qb).sum(-1, keepdims=True) < 0, -qb, qb)
    return quat_m(qa * (1 - t) + qb * t)


def joints(p):
    """Where every joint is, by the same half turns as the game's."""
    q = lambda b: p.Q[:, KI[b]]
    o = lambda b, a: J[b] - J[a]
    P = {"hips": p.H}
    P["spine"] = p.H + q("hips") @ o("spine", "hips")
    P["chest"] = P["spine"] + half(q("hips"), q("chest"), 0.52) @ o("chest", "spine")
    P["neck"] = P["chest"] + q("chest") @ o("neck", "chest")
    P["head"] = P["neck"] + half(q("chest"), q("head"), 0.46) @ o("head", "neck")
    P["top"] = P["head"] + q("head") @ np.array([0, 0.24, 0.02])
    P["nose"] = P["head"] + q("head") @ np.array([0, 0.10, 0.13])
    for s in "LR":
        P[f"clavicle_{s}"] = P["chest"] + q("chest") @ o(f"clavicle_{s}", "chest")
        P[f"thigh_{s}"] = p.H + q("hips") @ o(f"thigh_{s}", "hips")
        for a, b in (("clavicle", "upperarm"), ("upperarm", "forearm"), ("forearm", "hand"), ("hand", "fingers"), ("thigh", "shin"), ("shin", "foot"), ("foot", "toe")):
            P[f"{b}_{s}"] = P[f"{a}_{s}"] + q(f"{a}_{s}") @ o(f"{b}_{s}", f"{a}_{s}")
        P[f"tips_{s}"] = P[f"fingers_{s}"] + q(f"hand_{s}") @ (unit(o(f"fingers_{s}", f"hand_{s}")) * 0.09)
        P[f"heel_{s}"] = P[f"foot_{s}"] + q(f"foot_{s}") @ HEEL[s]
        P[f"ball_{s}"] = P[f"foot_{s}"] + q(f"foot_{s}") @ BALL[s]
        P[f"tip_{s}"] = P[f"toe_{s}"] + q(f"toe_{s}") @ (unit(OURS[f"toe_{s}"][0]) * 0.075 + np.array([0, -0.022, 0]))
    return P


def feet(p):
    """[t, foot, xyz] of ankles, heels and balls, and how far each foot is tipped: heel up is positive, radians."""
    P = joints(p)
    out = {k: np.stack([P[f"{n}_{s}"] for s in "LR"], 1) for k, n in (("ankle", "foot"), ("heel", "heel"), ("ball", "ball"))}
    d = out["ball"] - out["heel"]
    out["tip"] = np.arctan2(-d[..., 1], np.hypot(d[..., 0], d[..., 2]))
    return out


# ---------------------------------------------------------------- legs, arms --


def bend(p, limb, side, end, pole=None):
    """Bend a leg or an arm so that it ends at `end` [t, 3], the middle joint where it was (or towards `pole`). What hangs on it keeps its turn."""
    a, b, c = (f"thigh_{side}", f"shin_{side}", f"foot_{side}") if limb == "leg" else (f"upperarm_{side}", f"forearm_{side}", f"hand_{side}")
    P = joints(p)
    l1, l2 = (THIGH, SHIN) if limb == "leg" else (UPPER, LOWER)
    v = end - P[a]
    d = np.clip(np.linalg.norm(v, axis=1), abs(l1 - l2) + 0.02, (l1 + l2) * 0.9995)
    v = unit(v)
    # A straight leg has no knee to go by: the axis it folds about says where the knee would be.
    k = np.cross(v, p.Q[:, KI[a]] @ unit(np.array(OURS[a][1], float))) if pole is None else np.broadcast_to(np.asarray(pole, float), v.shape)
    k = unit(k - (k * v).sum(1, keepdims=True) * v)
    x = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = np.sqrt(np.maximum(0, l1 * l1 - x * x))
    mid = v * x[:, None] + k * h[:, None]
    fold = np.cross(k, v)
    p.Q[:, KI[a]] = basis(mid, fold) @ basis(*OURS[a]).T
    p.Q[:, KI[b]] = basis(v * d[:, None] - mid, fold) @ basis(*OURS[b]).T


def smooth_q(p, sigma, loop=False):
    """A little calm: every turn averaged with its neighbours, as quaternions."""
    n = len(p)
    r = int(np.ceil(3 * sigma))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    q = m_quat(p.Q)
    for t in range(1, n):
        s = np.sign((q[t] * q[t - 1]).sum(-1, keepdims=True))
        q[t] *= np.where(s == 0, 1, s)
    ix = np.arange(n)[:, None] + np.arange(-r, r + 1)[None]
    ix = ix % n if loop else np.clip(ix, 0, n - 1)
    if loop:
        # Round the join the sign may turn over.
        near = q[ix] * np.sign((q[ix] * q[:, None]).sum(-1, keepdims=True) + 1e-9)
    else:
        near = q[ix]
    p.Q = quat_m((near * k[None, :, None, None]).sum(1))
    p.H = (p.H[ix] * k[None, :, None]).sum(1)
    return p


# -------------------------------------------------------------- whole strides --

N = 32
STRIDE = [(0, 0.9), (1.7, 1.42), (4.2, 2.45), (6.4, 3.3), (8.2, 3.9)]  # content/legs.ts says the same
stride_at = lambda v: float(np.interp(v, *zip(*STRIDE)))


def strikes(p):
    """For each foot: the moments it comes down, to a part of a picture, and which pictures it is down."""
    f = feet(p)
    low = np.minimum(f["heel"][..., 1], f["ball"][..., 1])
    v = np.linalg.norm(np.gradient(p.H[:, [0, 2]], axis=0), axis=1) / DT
    slip = np.minimum(*[np.linalg.norm(np.gradient(f[k][..., [0, 2]], axis=0), axis=2) for k in ("heel", "ball")]) / DT
    down = (low < 0.045) & (slip < 0.3 * v[:, None] + 0.35)
    # One picture alone is a mistake, whichever way.
    for _ in range(2):
        for i in range(2):
            d = down[:, i]
            for t in range(1, len(d) - 1):
                if d[t - 1] == d[t + 1] != d[t]:
                    d[t] = d[t - 1]
    when = []
    for i in range(2):
        up = np.nonzero(down[1:, i] & ~down[:-1, i])[0] + 1
        # Between the last picture in the air and the first on the ground, by how fast it was coming down.
        t = [k - np.clip((0.02 - low[k, i]) / max(1e-6, low[k - 1, i] - low[k, i]), 0, 1) for k in up]
        when.append(np.array(t))
    return when, down


def at_times(p, t):
    """The take at any moments between its pictures."""
    i = np.clip(np.floor(t).astype(int), 0, len(p) - 2)
    k = np.clip(t - i, 0, 1)
    q = m_quat(p.Q)
    a, b = q[i], q[i + 1]
    b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
    H = p.H[i] * (1 - k[:, None]) + p.H[i + 1] * k[:, None]
    return Pose(quat_m(a * (1 - k)[:, None, None] + b * k[:, None, None]), H, p.down[np.round(t).astype(int).clip(0, len(p) - 1)])


def strides(names):
    """Every whole stride in some takes, left foot to left foot, straightened and seen going ahead; right to right as its mirror image."""
    found = []
    for n in names:
        whole = take(n)
        for p in (whole, whole.mirrored()):
            (left, right), down = strikes(p)
            p.down = down
            for a, b in zip(left[:-1], left[1:]):
                mid = right[(right > a + 0.2 * (b - a)) & (right < b - 0.2 * (b - a))]
                if len(mid) != 1 or a < 0 or b > len(p) - 1:
                    continue
                m = mid[0]
                f = np.arange(N) / N
                t = np.where(f < 0.5, a + (m - a) * f * 2, m + (b - m) * (f - 0.5) * 2)
                ends = at_times(p, np.array([a, b]))
                go = ends.H[1] - ends.H[0]
                s = at_times(p, t).spun(np.arctan2(go[0], go[2]))
                s.metres = float(np.hypot(go[0], go[2]))
                s.seconds = (b - a) * DT
                go = s.H[0].copy()
                # What is left when he stays where he is: the sway and the bob.
                s.H[:, 2] -= go[2] + s.metres * f
                s.H[:, 0] -= s.H[:, 0].mean()
                found.append(s)
    return found


def mean_pose(list_):
    q = np.stack([m_quat(s.Q) for s in list_])
    q = np.where((q * q[:1]).sum(-1, keepdims=True) < 0, -q, q)
    return Pose(quat_m(q.sum(0)), np.mean([s.H for s in list_], 0), np.mean([s.down for s in list_], 0) > 0.5)


def loop(names, least=2):
    s = strides(names)
    if len(s) < least:
        raise SystemExit(f"moves: only {len(s)} strides in {names}")
    mid = np.median([x.seconds for x in s])
    good = [x for x in s if abs(x.seconds / mid - 1) < 0.16]
    out = mean_pose(good)
    # A take with an odd number of strides leans to one side: once more with its own mirror image, half a stride on.
    m = out.mirrored()
    m = Pose(np.roll(m.Q, N // 2, 0), np.roll(m.H, N // 2, 0), np.roll(m.down, N // 2, 0))
    out = mean_pose([out, m])
    out.metres = float(np.mean([x.metres for x in good]))
    out.seconds = float(np.mean([x.seconds for x in good]))
    out.count = len(good)
    out.duty = float(out.down[:, 0].mean())
    return smooth_q(out, 0.6, loop=True)


def local(p):
    """Every turn told against the bone it hangs from."""
    L = p.Q.copy()
    for i, up in enumerate(PARENT):
        if up >= 0:
            L[:, i] = np.swapaxes(p.Q[:, up], -1, -2) @ p.Q[:, i]
    return L


def from_local(L, H, down=None):
    Q = L.copy()
    for i, up in enumerate(PARENT):
        if up >= 0:
            Q[:, i] = Q[:, up] @ L[:, i]
    return Pose(Q, H, down)


def log_q(q):
    """Quaternion to a turning vector, radians."""
    q = np.where(q[..., 3:] < 0, -q, q)
    n = np.linalg.norm(q[..., :3], axis=-1, keepdims=True)
    return q[..., :3] / np.maximum(n, 1e-9) * 2 * np.arctan2(n, q[..., 3:])


def exp_q(v):
    a = np.linalg.norm(v, axis=-1, keepdims=True)
    return np.concatenate([v / np.maximum(a, 1e-9) * np.sin(a / 2), np.cos(a / 2)], -1)


def turned(p, bones, axis, deg):
    """These bones and all that hangs on them, turned about an axis of the world; `deg` one number or one a picture."""
    m = about(np.broadcast_to(np.asarray(axis, float), (len(p), 3)), np.broadcast_to(np.asarray(deg, float), (len(p),)))
    for b in bones:
        p.Q[:, KI[b]] = m @ p.Q[:, KI[b]]
    return p


ARMS = [f"{b}_{s}" for s in "LR" for b in ("clavicle", "upperarm", "forearm", "hand")]
UPPER_BODY = ["chest", "head"] + ARMS


def drive(p, duty, thigh=1.0, knee=1.0, arm=1.0, lean=0.0, twist=1.0):
    """
    A run made faster than anybody ran in that hall: less of the stride on the ground,
    more swing in every joint about its own middle, and further forward.
    """
    old = p.duty
    f = np.arange(N) / N
    e = np.array([0, duty, 0.5, 0.5 + duty, 1.0])
    g = np.array([0, old, 0.5, 0.5 + old, 1.0])
    # Smoothly from one clock to the other, or his joints would jerk at every change of pace.
    x = np.arange(-N, 2 * N) / N
    w = np.interp(x % 1, e, g) + np.floor(x)
    k = np.exp(-0.5 * (np.arange(-4, 5) / 1.3) ** 2)
    w = np.convolve(np.pad(w, 4, mode="edge"), k / k.sum(), "valid")[N : 2 * N]
    long = Pose(np.concatenate([p.Q] * 3), np.concatenate([p.H] * 3), np.concatenate([p.down] * 3))
    q = at_times(long, N + w * N)
    L = local(q)
    for b, gain in [(f"thigh_{s}", thigh) for s in "LR"] + [(f"shin_{s}", knee) for s in "LR"] + [(f"{b}_{s}", arm) for s in "LR" for b in ("upperarm", "forearm")] + [("chest", twist)]:
        a = m_quat(L[:, KI[b]])
        a = np.where((a * a[:1]).sum(-1, keepdims=True) < 0, -a, a)
        m = quat_m(a.sum(0))
        v = log_q(m_quat(m.T @ L[:, KI[b]]))
        L[:, KI[b]] = m @ quat_m(exp_q(v * gain))
    out = from_local(L, q.H, q.down)
    turned(out, ["hips"], (1, 0, 0), lean * 0.45)
    turned(out, ["chest"] + ARMS, (1, 0, 0), lean)
    turned(out, ["head"], (1, 0, 0), lean * 0.2)
    out.duty = duty
    out.metres, out.seconds, out.count = p.metres, p.seconds, p.count
    return out


FOOT = BALL["L"][2] - HEEL["L"][2]


def tread(p, speed, duty=None, wide=None, sink=0.0):
    """
    Makes a stride true. For the part of it that a foot is down it stands still on
    a ground that goes back at `speed`: first on the heel, then flat, then on the
    ball with the toes left behind on the floor. In the air the foot does what it did,
    and is only led from where it left to where it comes down.
    """
    duty = duty or p.duty
    metres = stride_at(speed)
    p = p.copy()
    p.H[:, 1] -= sink
    f = feet(p)
    phase = np.arange(N) / N
    want = np.zeros((N, 2, 3))
    turn = np.zeros((N, 2, 3, 3))
    tips = np.zeros((N, 2))
    weight = np.zeros((N, 2))
    for i, s in enumerate("LR"):
        r = (phase - 0.5 * i) % 1
        on = r <= duty
        weight[:, i] = on
        q = p.Q[:, KI[f"foot_{s}"]]
        ahead = q @ unit(OURS[f"foot_{s}"][0])
        yaw = np.arctan2(ahead[on, 0].mean(), ahead[on, 2].mean())
        tip = f["tip"][:, i]
        # The heel comes down no steeper than a heel does, lies flat, and rises.
        flat = np.sign(tip) * np.maximum(0, np.abs(tip) - np.radians(5))
        tips[:, i] = flat
        side = np.array([np.cos(yaw), 0, -np.sin(yaw)])
        own = basis(*OURS[f"foot_{s}"]).T
        level = basis(np.array([np.sin(yaw), 0, np.cos(yaw)]), (0, 1, 0)) @ own
        turn[:, i] = about(np.broadcast_to(side, (N, 3)), np.degrees(flat)) @ level
        # Where the ball stands on that moving ground: as it was in the middle of the step.
        z = f["ball"][:, i, 2] + metres * r
        mid = on & (r > 0.25 * duty) & (r < 0.75 * duty)
        base = z[mid].mean()
        x = f["ball"][mid, i, 0].mean() if wide is None else wide * (1 if s == "L" else -1)
        at = np.stack([np.full(N, x), np.zeros(N), base - metres * r], 1)
        heel = at - np.array([np.sin(yaw), 0, np.cos(yaw)]) * FOOT
        on_heel = flat < 0
        want[:, i] = np.where(on_heel[:, None], heel - turn[:, i] @ HEEL[s], at - turn[:, i] @ BALL[s])
    ankle = f["ankle"]
    # The hips come down where a leg would have to be longer than it is.
    hip = lambda: np.stack([p.H + p.Q[:, 0] @ (J[f"thigh_{s}"] - J["hips"]) for s in "LR"], 1)
    for _ in range(6):
        d = want - hip()
        flatd = np.hypot(d[..., 0], d[..., 2])
        most = np.sqrt(np.maximum(0.05, (LEG * 0.992) ** 2 - flatd**2))
        need = np.where(weight > 0, np.maximum(0, -d[..., 1] - most), 0).max(1)
        if need.max() < 1e-4:
            break
        k = np.exp(-0.5 * (np.arange(-6, 7) / 2.4) ** 2)
        k /= k.max()
        need = np.max([np.roll(need, j) * k[j + 6] for j in range(-6, 7)], 0)
        p.H[:, 1] -= need
        ankle[..., 1] -= need[:, None] * (weight == 0)
    for i, s in enumerate("LR"):
        r = (phase - 0.5 * i) % 1
        order = np.argsort(r)
        rr = r[order]
        on = rr <= duty
        last, first = np.nonzero(on)[0][-1], 0
        off = want[order, i] - ankle[order, i]
        fix = off.copy()
        old = p.Q[order, KI[f"foot_{s}"]]
        v = log_q(m_quat(turn[order, i] @ np.swapaxes(old, -1, -2)))
        vv = v.copy()
        t = soft(rr[last], 1.0, rr)
        for j in range(last + 1, N):
            fix[j] = off[last] * (1 - t[j]) + off[first] * t[j]
            vv[j] = v[last] * (1 - t[j]) + v[first] * t[j]
        end = ankle[order, i] + fix
        new = quat_m(exp_q(vv)) @ old
        # Toes stay on the floor while the heel is up, and come after it.
        toe = np.where(on, np.maximum(0, tips[order, i]), 0)
        for j in range(last + 1, N):
            toe[j] = toe[last] * (1 - soft(rr[last], rr[last] + 0.22, rr[j]))
        lateral = new @ np.array([1.0, 0, 0])
        p.Q[order, KI[f"foot_{s}"]] = new
        p.Q[order, KI[f"toe_{s}"]] = about(lateral, -np.degrees(np.minimum(toe, 1.0))) @ new
        # Never through the floor on the way.
        low = np.minimum((end + new @ HEEL[s])[:, 1], (end + new @ BALL[s])[:, 1])
        end[:, 1] += np.maximum(0, 0.006 - low) * ~on
        back = np.empty(N, int)
        back[order] = np.arange(N)
        bend(p, "leg", s, end[back])
        p.down[:, i] = (phase - 0.5 * i) % 1 <= duty
    p.metres, p.seconds, p.duty, p.speed = metres, metres / speed, duty, speed
    return p


def sprinting():
    """
    Flat out. Nobody in that hall had the room for it, so this one is from what is
    known of sprinters: angles of thigh, knee and ankle round the whole stride, the
    arms from the shoulder with square elbows, hips and shoulders against each other.
    Told for the left side; the right one is half a stride later.
    """
    f = np.arange(N) / N

    def wave(keys, late=0.0):
        at, v = zip(*keys)
        return curve(at, [(x,) for x in v], (f - late) % 1, True)[:, 0]

    # Against the vertical, forward positive; how far the knee is folded; how far the foot is stretched.
    thigh = [(0.0, 27), (0.10, 9), (0.20, -14), (0.27, -21), (0.36, -13), (0.48, 16), (0.60, 48), (0.70, 62), (0.79, 58), (0.90, 40)]
    knee = [(0.0, 22), (0.08, 34), (0.20, 24), (0.27, 32), (0.36, 76), (0.47, 116), (0.56, 118), (0.68, 92), (0.80, 54), (0.92, 22)]
    foot = [(0.0, 4), (0.09, -10), (0.21, 24), (0.28, 30), (0.45, 12), (0.65, -4), (0.85, 0)]
    swing = [(0.0, 4), (0.12, 26), (0.24, 40), (0.36, 30), (0.50, -8), (0.62, -40), (0.74, -56), (0.86, -36)]
    elbow = [(0.0, 84), (0.24, 108), (0.42, 92), (0.60, 72), (0.74, 88), (0.88, 74)]
    p = Pose(np.zeros((N, len(KEPT), 3, 3)), np.zeros((N, 3)))
    c = lambda at: np.cos(2 * np.pi * (f - at))
    p.H[:, 1] = 0.882 + 0.022 * np.cos(4 * np.pi * (f - 0.355))
    p.H[:, 0] = 0.008 * c(0.11)
    trunk = lambda lean, roll, yaw: about((1, 0, 0), lean) @ about((0, 0, 1), roll) @ about((0, 1, 0), yaw)
    p.Q[:, 0] = trunk(np.full(N, 13.0), 4 * c(0.12), 9 * c(0.24))
    chest = trunk(np.full(N, 11.0), -3 * c(0.12), -15 * c(0.25))
    p.Q[:, KI["chest"]] = chest
    p.Q[:, KI["head"]] = trunk(4 + 1.5 * np.cos(4 * np.pi * (f - 0.1)), 0 * f, -2 * c(0.25))
    for s, o, late in (("L", 1, 0.0), ("R", -1, 0.5)):
        for b in ("clavicle", "upperarm", "forearm", "hand"):
            p.Q[:, KI[f"{b}_{s}"]] = chest
        for b in ("thigh", "shin", "foot", "toe"):
            p.Q[:, KI[f"{b}_{s}"]] = p.Q[:, 0]
        a, k = np.radians(wave(thigh, late)), np.radians(wave(knee, late))
        out = np.full(N, 0.035 * o)
        way = lambda x: unit(np.stack([out, -np.cos(x), np.sin(x)], 1))
        end = joints(p)[f"thigh_{s}"] + way(a) * THIGH + way(a - k) * SHIN
        bend(p, "leg", s, end, np.stack([0 * f, np.sin(a), np.cos(a)], 1))
        q = p.Q[:, KI[f"shin_{s}"]] @ about((1, 0, 0), wave(foot, late))
        p.Q[:, KI[f"foot_{s}"]] = q
        p.Q[:, KI[f"toe_{s}"]] = q @ about((1, 0, 0), -18 * soft(0.2, 0.0, (f - late) % 1))
        # The arm goes with the other leg, in a plane that turns in a little ahead of him.
        a, k = np.radians(wave(swing, late)), np.radians(wave(elbow, late))
        turn = lambda v: np.einsum("tij,tj->ti", chest, v)
        up = unit(np.stack([o * (0.20 - 0.10 * np.sin(a)), -np.cos(a), np.sin(a)], 1))
        fore = unit(np.stack([o * (0.02 - 0.28 * np.maximum(0, np.sin(a + 0.5))), -np.cos(a + k), np.sin(a + k)], 1))
        q = basis(turn(up), np.cross(turn(up), turn(fore))) @ basis(*OURS[f"upperarm_{s}"]).T
        p.Q[:, KI[f"upperarm_{s}"]] = q
    shoulders(p)
    for s, o, late in (("L", 1, 0.0), ("R", -1, 0.5)):
        a, k = np.radians(wave(swing, late)), np.radians(wave(elbow, late))
        turn = lambda v: np.einsum("tij,tj->ti", chest, v)
        up = unit(np.stack([o * (0.20 - 0.10 * np.sin(a)), -np.cos(a), np.sin(a)], 1))
        fore = unit(np.stack([o * (0.02 - 0.28 * np.maximum(0, np.sin(a + 0.5))), -np.cos(a + k), np.sin(a + k)], 1))
        end = joints(p)[f"upperarm_{s}"] + turn(up) * UPPER + turn(fore) * LOWER
        bend(p, "arm", s, end, turn(up) - turn(fore))
        p.Q[:, KI[f"hand_{s}"]] = p.Q[:, KI[f"forearm_{s}"]]
        p.down[:, 0 if s == "L" else 1] = (f - late) % 1 <= 0.205
    p.duty, p.metres, p.seconds, p.count = 0.205, 3.9, 3.9 / 8.2, 1
    return p


def flowing(q):
    """[t, bone, 4]: the same turns, with no change of sign from one picture to the next."""
    q = q.copy()
    for t in range(1, len(q)):
        q[t] *= np.where((q[t] * q[t - 1]).sum(-1, keepdims=True) < 0, -1, 1)
    return q


def between(a, b, k, arms=None):
    """A pose between two strides that are told by the same clock; `arms`: how much of the second one's arms, when that is another number."""
    # Bone against bone, and the same way round all the time: two arms may be half a turn apart in the world.
    qa, qb = flowing(m_quat(local(a))), flowing(m_quat(local(b)))
    qb = qb * np.where((qa * qb).sum(-1, keepdims=True).sum(0, keepdims=True) < 0, -1, 1)
    w = np.array([k if arms is None or n not in ARMS else arms for n in KEPT])[None, :, None]
    out = from_local(quat_m(qa * (1 - w) + qb * w), a.H * (1 - k) + b.H * k, a.down.copy())
    out.duty, out.metres, out.seconds, out.count = a.duty * (1 - k) + b.duty * k, a.metres, a.seconds, 1
    return out


# --------------------------------------------------------------- single moves --

FPS = 30


def pin(p, least=3):
    """Feet that are down stay where they came down, on the floor; the way to there and from there is spread over the pictures beside."""
    f = feet(p)
    n = len(p)
    for i, s in enumerate("LR"):
        d = p.down[:, i]
        edge = np.flatnonzero(np.diff(np.concatenate([[0], d.astype(int), [0]])))
        fix = np.zeros((n, 3))
        sure = np.zeros(n)
        for a, b in zip(edge[::2], edge[1::2]):
            if b - a < least:
                continue
            heel = f["tip"][a:b, i] < 0
            c = np.where(heel[:, None], f["heel"][a:b, i], f["ball"][a:b, i])
            flat = np.cos(f["tip"][a:b, i])[:, None] * FOOT
            ahead = unit((f["ball"][a:b, i] - f["heel"][a:b, i]) * [1, 0, 1])
            ball = np.where(heel[:, None], c + ahead * flat, c)
            m = np.median(ball, 0)
            m[1] = 0
            fix[a:b] = m - ball
            sure[a:b] = 1
        if not sure.any():
            continue
        # Between two steps the correction goes from one to the other; before the first and after the last it stays.
        on = np.flatnonzero(sure)
        for k in range(3):
            fix[:, k] = np.interp(np.arange(n), on, fix[on, k])
        air = sure == 0
        fix[air, 1] = np.maximum(fix[air, 1], -np.minimum(f["heel"][air, i, 1], f["ball"][air, i, 1]))
        k = np.exp(-0.5 * (np.arange(-3, 4) / 1.2) ** 2)
        soft_ = np.stack([np.convolve(np.pad(fix[:, c], 3, mode="edge"), k / k.sum(), "valid") for c in range(3)], 1)
        fix = np.where(sure[:, None] > 0, fix, soft_)
        bend(p, "leg", s, f["ankle"][:, i] + fix)
    return p


def shot(name, a, b, face="start", root="line", calm=0.7, pinned=True, hips=None, seconds=None):
    """
    Pictures a..b of a take as a move of its own. `face`: which way becomes ahead (how he
    stands when it starts or ends, or where he goes). `root`: what becomes of his way over
    the ground: taken out as a straight line, or altogether, or kept. `hips`: a height for
    them at the start and the end instead of their own (a jump: what the world does to him is the walker's).
    """
    p = take(name)
    p.down = strikes(p)[1]
    p = p.cut(a, b)
    go = p.H[-1] - p.H[0]
    way = (p.Q[0] if face == "start" else p.Q[-1])[0] @ np.array([0, 0, 1.0]) if face != "go" else go
    p = p.spun(np.arctan2(way[0], way[2]))
    smooth_q(p, calm)
    if pinned:
        pin(p)
    n = len(p)
    if root == "line":
        p.H[:, [0, 2]] -= p.H[0, [0, 2]] + (p.H[-1] - p.H[0])[[0, 2]] * np.linspace(0, 1, n)[:, None]
    elif root == "none":
        p.H[:, [0, 2]] = 0
    else:
        p.H[:, [0, 2]] -= p.H[0, [0, 2]]
    if hips is not None:
        p.H[:, 1] = np.linspace(hips[0], hips[1], n)
    m = int(round((seconds or (n - 1) * DT) * FPS)) + 1
    return at_times(p, np.linspace(0, n - 1, m))


def ring(p, over=8):
    """Closes a stretch of somebody standing about into a loop: its end is laid over its beginning."""
    n = len(p) - over
    q = m_quat(p.Q)
    w = soft(0, 1, (np.arange(over) + 0.5) / over)
    a, b = q[:over], q[n : n + over]
    b = np.where((a * b).sum(-1, keepdims=True) < 0, -b, b)
    Q = p.Q[:n].copy()
    H = p.H[:n].copy()
    Q[:over] = quat_m(a * w[:, None, None] + b * (1 - w)[:, None, None])
    H[:over] = p.H[:over] * w[:, None] + p.H[n : n + over] * (1 - w)[:, None]
    return Pose(Q, H, p.down[:n])



# ------------------------------------------------------------- posed by hand --

"""
A key is one moment, told as a teacher would: how far the hips are off the
ground, how the pelvis, the chest and the head lean, where the hands and the
feet are. Leans are degrees: (forward, to his left, twisted to his left about
his own spine), each against the world. Hands are told from the shoulder and
feet from the hip joint, in lengths of the whole arm and the whole leg, as
(out to that side, up, ahead) along the chest and the pelvis; an elbow or a knee
points somewhere in the same way. With `ground` a foot is told in metres over
the ground between his feet instead, and with `space` a hand is told along the
world. (left, right) or one for both.
"""
REST_KEY = dict(
    hip=(0, 0.92, 0), pel=(0, 0, 0), che=(2, 0, 0), hea=(0, 0, 0),
    arm=(0.16, -0.95, 0.06), elb=(0.35, 0, -1), wri=0, pal=0,
    leg=(0.02, -0.97, 0.02), kne=(0.08, 0, 1), foo=0, toe=0,
)
FIELDS = [("hip", 3), ("pel", 3), ("che", 3), ("hea", 3), ("arm", 6), ("elb", 6), ("wri", 2), ("pal", 2), ("leg", 6), ("kne", 6), ("foo", 2), ("toe", 2)]


def both(v, n):
    """One for each side, however it was told."""
    if n == 2:
        return tuple(v) if isinstance(v, (tuple, list)) else (v, v)
    if n == 6:
        return tuple(v[0]) + tuple(v[1]) if isinstance(v[0], (tuple, list)) else tuple(v) * 2
    return tuple(v)


def flip_key(k):
    """The same moment in the mirror."""
    o = dict(k)
    o["hip"] = (-k["hip"][0], k["hip"][1], k["hip"][2])
    for b in ("pel", "che", "hea"):
        o[b] = (k[b][0], -k[b][1], -k[b][2])
    for b, n in FIELDS[4:]:
        v = both(k[b], n)
        o[b] = (v[3:], v[:3]) if n == 6 else (v[1], v[0])
    return o


def lay(p, space=False, ground=False, feet_free=False):
    """Numbers [t, field] into turns."""
    n = len(p["hip"])
    P = Pose(np.zeros((n, len(KEPT), 3, 3)), p["hip"].astype(float))
    for f, b in (("pel", "hips"), ("che", "chest"), ("hea", "head")):
        v = p[f]
        P.Q[:, KI[b]] = about((1, 0, 0), v[:, 0]) @ about((0, 0, 1), -v[:, 1]) @ about((0, 1, 0), v[:, 2])
    chest, hips = P.Q[:, KI["chest"]], P.Q[:, 0]
    for j, (s, o) in enumerate((("L", 1), ("R", -1))):
        side = np.array([o, 1, 1.0])
        a = p["arm"][:, 3 * j : 3 * j + 3] * side
        e = p["elb"][:, 3 * j : 3 * j + 3] * side
        if not space:
            a = np.einsum("tij,tj->ti", chest, a)
            e = np.einsum("tij,tj->ti", chest, e)
        # The shoulder goes with the arm, as in shoulders().
        P.Q[:, KI[f"upperarm_{s}"]] = basis(a, e) @ basis(*OURS[f"upperarm_{s}"]).T
        for b in ("clavicle", "forearm", "hand"):
            P.Q[:, KI[f"{b}_{s}"]] = chest
    # First with the arms straight, so that the collarbones know where they go.
    for s, o in (("L", 1), ("R", -1)):
        P.Q[:, KI[f"clavicle_{s}"]] = chest
    shoulders(P)
    for j, (s, o) in enumerate((("L", 1), ("R", -1))):
        side = np.array([o, 1, 1.0])
        a = p["arm"][:, 3 * j : 3 * j + 3] * side
        e = p["elb"][:, 3 * j : 3 * j + 3] * side
        if not space:
            a = np.einsum("tij,tj->ti", chest, a)
            e = np.einsum("tij,tj->ti", chest, e)
        at = joints(P)[f"upperarm_{s}"]
        bend(P, "arm", s, at + a * (UPPER + LOWER), e)
        fore = P.Q[:, KI[f"forearm_{s}"]]
        d = unit(J[f"hand_{s}"] - J[f"forearm_{s}"])
        x = unit(J[f"fingers_{s}"] - J[f"hand_{s}"])
        thumb = unit(np.array([0, 0, 1.0]) - x[2] * x)
        back = np.cross(thumb, x)
        back = back if back[1] > 0 else -back
        P.Q[:, KI[f"hand_{s}"]] = fore @ about(d, o * p["pal"][:, j]) @ about(np.cross(x, back), p["wri"][:, j])
        l = p["leg"][:, 3 * j : 3 * j + 3] * side
        k = np.einsum("tij,tj->ti", hips, p["kne"][:, 3 * j : 3 * j + 3] * side)
        if ground:
            end = l.copy()
        else:
            end = P.H + hips @ (J[f"thigh_{s}"] - J["hips"]) + np.einsum("tij,tj->ti", hips, l) * LEG
        for b in ("thigh", "shin", "foot", "toe"):
            P.Q[:, KI[f"{b}_{s}"]] = hips
        bend(P, "leg", s, end, k)
        if ground:
            yaw = np.radians(p["toe"][:, j]) * o
            ahead = np.stack([np.sin(yaw), np.zeros(n), np.cos(yaw)], -1)
            level = basis(ahead, np.broadcast_to([0, 1.0, 0], (n, 3))) @ basis(*OURS[f"foot_{s}"]).T
            lateral = np.stack([np.cos(yaw), np.zeros(n), -np.sin(yaw)], -1)
            q = about(lateral, p["foo"][:, j]) @ level
            P.Q[:, KI[f"foot_{s}"]] = q
            # On the ball of the foot the toes stay flat.
            P.Q[:, KI[f"toe_{s}"]] = about(lateral, -np.clip(p["foo"][:, j], 0, 50)) @ q
        else:
            q = P.Q[:, KI[f"shin_{s}"]] @ about((1, 0, 0), p["foo"][:, j]) @ about((0, 1, 0), o * p["toe"][:, j])
            P.Q[:, KI[f"foot_{s}"]] = q
            P.Q[:, KI[f"toe_{s}"]] = q @ about((1, 0, 0), np.clip(p["foo"][:, j] * 0.25, 0, 14))
    return P


def curve(at, v, t, loop):
    """Smooth through every key, and no further than the keys where they turn round."""
    at, v = np.asarray(at, float), np.asarray(v, float)
    if loop:
        at = np.concatenate([[at[-1] - 1], at, [at[0] + 1, at[1] + 1 if len(at) > 1 else at[0] + 2]])
        v = np.concatenate([v[-1:], v, v[:1], v[1:2] if len(v) > 1 else v[:1]])
    if len(at) == 1:
        return np.repeat(v, len(t), 0)
    h = np.diff(at)[:, None]
    s = np.diff(v, axis=0) / h
    m = np.zeros_like(v)
    # Fritsch and Carlson: never past a key.
    a, b = s[:-1], s[1:]
    w1, w2 = 2 * h[1:] + h[:-1], h[1:] + 2 * h[:-1]
    same = a * b > 0
    with np.errstate(divide="ignore", invalid="ignore"):
        m[1:-1] = np.where(same, (w1 + w2) / (w1 / a + w2 / b), 0)
    # But not a full stop at every small turn either: half of the plain slope through it.
    plain = (v[2:] - v[:-2]) / (h[1:] + h[:-1])
    m[1:-1] = np.where(same, m[1:-1], 0.35 * plain)
    i = np.clip(np.searchsorted(at, t, "right") - 1, 0, len(at) - 2)
    k = ((t - at[i]) / (at[i + 1] - at[i]))[:, None]
    H = (at[i + 1] - at[i])[:, None]
    return v[i] * (1 + 2 * k) * (1 - k) ** 2 + m[i] * H * k * (1 - k) ** 2 + v[i + 1] * k * k * (3 - 2 * k) + m[i + 1] * H * k * k * (k - 1)


def keyed(keys, n, loop=False, mirror=False, calm=0.8, base=None, **how):
    """
    keys: [(when 0..1, {what is different from the key before})]. `mirror`: the
    keys are half of it, and the other half is the same in the mirror.
    """
    now = dict(REST_KEY, **(base or {}))
    full = []
    for t, k in keys:
        now = dict(now, **k)
        full.append((t, now))
    if mirror:
        # A key of the first half says both arms and both legs; half a turn on each does what the other did.
        full = [(t, k) for t, k in full if t < 0.5]
        full += [(t + 0.5, flip_key(k)) for t, k in full]
    at = [t for t, _ in full]
    t = np.arange(n) / n if loop else np.linspace(0, 1, n)
    p = {f: curve(at, [both(k[f], m) for _, k in full], t, loop) for f, m in FIELDS}
    out = lay(p, **how)
    if calm:
        smooth_q(out, calm, loop=loop)
    return out



# How much of him there is round each joint: for whoever goes over the ground with more than his feet.
FLESH = dict(top=0.0, head=0.10, neck=0.07, chest=0.12, spine=0.12, hips=0.115, clavicle=0.06, upperarm=0.065, forearm=0.045, hand=0.03, tips=0.012, thigh=0.09, shin=0.06, foot=0.03, heel=0.0, ball=0.0, tip=0.0)


def on_floor(p, share, calm=0.9):
    """As high as whatever of him is lowest needs, by `share` (one for each picture) of that and the rest of what he had."""
    P = joints(p)
    low = np.min([P[k][:, 1] - FLESH[k.split("_")[0]] for k in P if k.split("_")[0] in FLESH], 0)
    e = np.exp(-0.5 * (np.arange(-4, 5) / calm) ** 2)
    e /= e.sum()
    low = np.convolve(np.pad(low, 4, mode="edge"), e, mode="valid")
    p.H[:, 1] -= low * share
    return p


# ------------------------------------------------------------ what was filmed --


def nearer(p, deg):
    """Both arms in towards the body, about the way his chest looks."""
    chest = p.Q[:, KI["chest"]]
    for s, o in (("L", 1), ("R", -1)):
        turned(p, [f"{b}_{s}" for b in ("upperarm", "forearm", "hand")], chest @ np.array([0, 0, 1.0]), -deg * o)
    return p


def ease_hands(p, k=0.3):
    """Nobody filmed their hands: what is left of the wrist's turns is mostly tape. Less of it, and the fingers a little in."""
    L = local(p)
    for s, o in (("L", 1), ("R", -1)):
        j = KI[f"hand_{s}"]
        L[:, j] = quat_m(exp_q(log_q(m_quat(L[:, j])) * k))
    q = from_local(L, p.H, p.down)
    p.Q[:] = q.Q
    return p


def stand(name, a, b, over=12, calm=1.4, pinned=True):
    """Somebody standing about, closed into a loop, his feet nailed down."""
    p = take(name)
    p.down[:] = True
    p = p.cut(a, b)
    f = feet(p)
    # Between his feet, facing as his feet face on the whole.
    q = np.stack([p.Q[:, KI[f"foot_{s}"]] @ unit(OURS[f"foot_{s}"][0]) for s in "LR"], 1).mean((0, 1))
    c = f["ball"].mean((0, 1)) * [1, 0, 1]
    p.H = p.H - c
    p = p.spun(np.arctan2(q[0], q[2]))
    p.H[:, 2] += 0.09
    smooth_q(p, calm)
    p = ring(p, over)
    if pinned:
        still(p)
    return in_time(p, len(p) * DT)


def in_time(p, seconds):
    """A loop at 30 a second."""
    n = len(p)
    m = int(round(seconds * FPS))
    twice = Pose(np.concatenate([p.Q, p.Q[:1]]), np.concatenate([p.H, p.H[:1]]), np.concatenate([p.down, p.down[:1]]))
    out = at_times(twice, np.arange(m) * n / m)
    out.seconds = seconds
    return out


def still(p):
    """Both feet flat where they were on the whole, all the time."""
    f = feet(p)
    for i, s in enumerate("LR"):
        ahead = (p.Q[:, KI[f"foot_{s}"]] @ unit(OURS[f"foot_{s}"][0])).mean(0)
        yaw = np.arctan2(ahead[0], ahead[2])
        q = basis([np.sin(yaw), 0, np.cos(yaw)], (0, 1, 0)) @ basis(*OURS[f"foot_{s}"]).T
        ball = np.median(f["ball"][:, i], 0) * [1, 0, 1]
        p.Q[:, KI[f"foot_{s}"]] = p.Q[:, KI[f"toe_{s}"]] = q
        bend(p, "leg", s, np.broadcast_to(ball - q @ BALL[s], (len(p), 3)).copy())
    p.down[:] = True


def filmed():
    c = {}
    # ---- standing
    for name, src in {"idle": ("041_10", 0, 104), "idle_b": ("040_10", 10, 130), "idle_look": ("077_02", 20, 250)}.items():
        p = stand(*src)
        c[name] = (p, dict(loop=1, seconds=round(p.seconds, 3)))
    # ---- walking to sprinting: one whole stride each, all told by the same clock
    raw = {k: loop(v) for k, v in {
        "stroll": ["008_04", "007_04", "007_05"], "walk": ["016_21", "016_22", "035_33", "035_34"], "brisk": ["007_12", "008_09", "008_08", "008_06"],
        "jog": [f"035_{i}" for i in range(17, 27)], "run": ["127_06", "127_07", "127_08", "127_10"],
    }.items()}
    raw["jog"].duty, raw["run"].duty = 0.35, 0.33
    full = sprinting()
    # They had balls taped to their hips and kept their arms clear of them.
    for name in ("stroll", "walk", "brisk"):
        nearer(ease_hands(raw[name]), 8)
    for name in ("jog", "run"):
        ease_hands(raw[name], 0.4)
    for name in ("idle", "idle_b", "idle_look"):
        nearer(ease_hands(c[name][0]), 9)
    for name, p in {
        "stroll": tread(raw["stroll"], 0.8, 0.64),
        "walk": tread(raw["walk"], 1.4, 0.62),
        "brisk": tread(raw["brisk"], 2.0, 0.58),
        "jog": tread(between(raw["jog"], full, 0.06, 0.55), 3.1, 0.36),
        "run": tread(between(drive(raw["run"], 0.30, 1.06, 1.05, 1.05, -3), full, 0.3, 0.65), 4.4, 0.30),
        "fast": tread(between(drive(raw["run"], 0.24, 1.2, 1.12, 1.16, -1), full, 0.68, 0.85), 6.4, 0.24),
        "sprint": tread(full, 8.2, 0.205),
    }.items():
        c[name] = (p, dict(loop=1, speed=p.speed, metres=round(p.metres, 3), duty=p.duty))
    # ---- off the ground and back: the left foot pushes; from standing both do
    c["leap"] = (shot("127_21", 18, 35, "go", hips=(0.92, 0.90)), {})
    c["spring"] = (shot("127_25", 17, 36, "go", hips=(0.92, 0.90)), {})
    c["stop"] = (shot("128_07", 0, 26, "end"), {})
    return c


# ---------------------------------------------------------- what he does by hand --

two = lambda left, right: (left, right)
STAND = dict(hip=(0, 0.915, 0), arm=(0.17, -0.95, 0.08), leg=two((0.105, 0.088, -0.03), (0.105, 0.088, 0.02)), kne=(0.12, 0, 1), foo=0, toe=9)
# On a board of nails: hanging by his hands from something 2.08 m over his feet, a wall 0.32 m in front.
HANG = dict(hip=(0, 0.97, 0.02), pel=(-3, 0, 0), che=(-5, 0, 0), hea=(-16, 0, 0), arm=(0.14, 0.975, 0.14), elb=(1, 0, 0.5), pal=0, leg=two((0.06, -0.93, 0.12), (0.05, -0.965, 0.03)), kne=(0.25, 0, 1), foo=two(16, 28), toe=4)


def by_hand():
    """name -> (Pose, what is said about it)."""
    c = {}

    def loop_(name, keys, n=32, about_=None, **how):
        c[name] = (keyed(keys, n, loop=True, **how), dict(loop=1, **(about_ or {})))

    def once(name, keys, seconds, about_=None, **how):
        c[name] = (keyed(keys, int(round(seconds * FPS)) + 1, **how), dict(about_ or {}))

    # ---- water: the hips are told from the surface
    loop_("crawl", [
        (0.00, dict(hip=(0, -0.12, 0), pel=(85, 0, -12), che=(82, 0, -18), hea=(64, 0, -4), arm=two((0.10, 0.94, 0.16), (0.10, -0.55, 0.62)), elb=two((0.9, 0.1, -0.5), (1, 0.35, -0.25)), wri=0, pal=two(50, 60), leg=two((0.03, -0.975, 0.10), (0.03, -0.98, -0.10)), kne=(0.1, 0, 1), foo=42, toe=-6)),
        (0.12, dict(pel=(85, 0, -22), che=(82, 0, -34), hea=(64, 0, -4), arm=two((0.14, 0.95, 0.20), (0.10, -0.84, 0.24)))),
        (0.22, dict(pel=(85, 0, -21), che=(82, 0, -32), hea=(64, 0, -4), arm=two((0.18, 0.88, 0.34), (0.22, -0.80, -0.22)), elb=two((0.9, 0.2, -0.4), (0.45, 0.1, -1)))),
        (0.34, dict(pel=(85, 0, -8), che=(82, 0, -12), hea=(64, 0, -2), arm=two((0.20, 0.62, 0.58), (0.42, -0.10, -0.40)), elb=two((1, 0.35, -0.3), (0.35, 0.2, -1)))),
        (0.44, dict(pel=(85, 0, 6), che=(82, 0, 8), hea=(64, 0, 0), arm=two((0.14, 0.12, 0.68), (0.34, 0.60, -0.16)), elb=two((1, 0.35, -0.25), (0.8, 0.1, -0.8)))),
    ], mirror=True)
    # Three kicks to a stroke, and a breath to the right on every one.
    p = c["crawl"][0]
    f = np.arange(N) / N
    for j, s in enumerate("LR"):
        z = 0.11 * np.sin(2 * np.pi * (3 * f + 0.5 * j))
        hip = joints(p)[f"thigh_{s}"]
        end = hip + np.einsum("tij,tj->ti", p.Q[:, 0], np.stack([np.full(N, 0.03 * (1 - 2 * j)), np.full(N, -0.985), z], 1)) * LEG
        bend(p, "leg", s, end, np.einsum("tij,j->ti", p.Q[:, 0], [0.1 * (1 - 2 * j), 0, 1.0]))
        for b in ("foot", "toe"):
            p.Q[:, KI[f"{b}_{s}"]] = p.Q[:, KI[f"shin_{s}"]] @ about((1, 0, 0), np.full(N, 44.0))
    breath = 0.5 - 0.5 * np.cos(2 * np.pi * np.clip((f - 0.02) / 0.42, 0, 1))
    p.Q[:, KI["head"]] = p.Q[:, KI["head"]] @ about((0, 1, 0), -58 * breath)
    c["crawl"][1].update(speed=2.9)
    loop_("breast", [
        (0.00, dict(hip=(0, -0.17, 0), pel=(82, 0, 0), che=(80, 0, 0), hea=(64, 0, 0), arm=(0.10, 0.96, 0.12), elb=(1, -0.1, -0.3), pal=70, leg=(0.03, -0.985, 0.0), kne=(0.5, 0, 1), foo=48, toe=0)),
        (0.12, dict(arm=(0.12, 0.965, 0.12))),
        (0.26, dict(che=(75, 0, 0), hea=(54, 0, 0), arm=(0.62, 0.62, 0.26), elb=(0.9, -0.2, -0.3), pal=80)),
        (0.38, dict(pel=(77, 0, 0), che=(60, 0, 0), hea=(26, 0, 0), arm=(0.38, 0.10, 0.52), elb=(1, 0.1, -0.2), pal=60, leg=(0.05, -0.94, 0.10), foo=36)),
        (0.48, dict(pel=(75, 0, 0), che=(56, 0, 0), hea=(18, 0, 0), arm=(0.02, 0.10, 0.50), elb=(1, -0.4, 0.1), pal=20, leg=(0.14, -0.72, 0.10), kne=(0.8, 0, 0.7), foo=10)),
        (0.60, dict(pel=(78, 0, 0), che=(66, 0, 0), hea=(36, 0, 0), arm=(0.02, 0.62, 0.40), elb=(1, -0.3, 0.2), pal=50, leg=(0.20, -0.52, 0.06), kne=(1, 0, 0.6), foo=-14, toe=38)),
        (0.70, dict(pel=(81, 0, 0), che=(75, 0, 0), hea=(54, 0, 0), arm=(0.06, 0.90, 0.20), leg=(0.46, -0.70, 0.0), kne=(1, 0, 0.5), foo=-10, toe=42)),
        (0.80, dict(che=(79, 0, 0), hea=(62, 0, 0), arm=(0.09, 0.955, 0.13), pal=70, leg=(0.22, -0.94, -0.02), kne=(0.7, 0, 0.8), foo=24, toe=16)),
        (0.90, dict(leg=(0.05, -0.985, -0.02), kne=(0.5, 0, 1), foo=46, toe=0)),
    ], about_=dict(speed=1.6))
    loop_("tread", [
        (0.00, dict(hip=(0, -0.72, -0.02), pel=(6, 0, 0), che=(12, 0, 0), hea=(-4, 0, 0), arm=two((0.52, -0.42, 0.42), (0.30, -0.44, 0.52)), elb=(0.9, -0.5, -0.6), pal=70, wri=8, leg=two((0.16, -0.66, 0.34), (0.24, -0.84, 0.10)), kne=(0.75, 0, 1), foo=two(4, 26), toe=two(20, 0))),
        (0.25, dict(leg=two((0.36, -0.72, 0.16), (0.10, -0.78, 0.26)), arm=two((0.64, -0.40, 0.30), (0.18, -0.42, 0.54)), foo=two(-6, 18), toe=two(34, 10))),
    ], mirror=True, about_=dict(seconds=1.5))
    loop_("under", [
        (0.00, dict(hip=(0, 0, 0), pel=(88, 0, 0), che=(88, 0, 0), hea=(70, 0, 0), arm=(0.08, 0.97, 0.06), elb=(1, -0.1, -0.2), pal=60, leg=(0.03, -0.985, -0.02), kne=(0.5, 0, 1), foo=48, toe=0)),
        (0.16, dict(arm=(0.5, 0.74, 0.22), pal=80)),
        (0.30, dict(che=(84, 0, 0), arm=(0.44, -0.02, 0.52), elb=(1, 0.2, -0.3), pal=60)),
        (0.42, dict(arm=(0.10, -0.90, 0.20), elb=(0.8, 0.1, -0.8), pal=30, hea=(76, 0, 0))),
        (0.58, dict(che=(86, 0, 0), arm=(0.08, -0.93, 0.12), leg=(0.05, -0.97, 0.04))),
        (0.72, dict(arm=(0.05, -0.14, 0.42), elb=(1, -0.3, -0.3), leg=(0.18, -0.56, 0.12), kne=(1, 0, 0.6), foo=-12, toe=36, che=(86, 0, 0), hea=(68, 0, 0))),
        (0.82, dict(arm=(0.05, 0.62, 0.34), leg=(0.44, -0.72, 0.02), kne=(1, 0, 0.5), foo=-8, toe=40)),
        (0.92, dict(arm=(0.07, 0.95, 0.12), leg=(0.12, -0.96, -0.02), kne=(0.6, 0, 0.9), foo=36, toe=8, che=(88, 0, 0))),
    ], about_=dict(speed=1.8))

    # ---- in the air
    once("jump", [
        # From both feet: everything goes up, the knees come after it, and then the legs are put out for the ground.
        (0.00, dict(hip=(0, 0.90, 0), pel=(8, 0, 0), che=(14, 0, 0), hea=(-4, 0, 0), arm=(0.22, -0.72, 0.52), elb=(0.6, -0.3, -1), pal=10, leg=(0.03, -0.975, -0.06), kne=(0.15, 0, 1), foo=30, toe=5)),
        (0.12, dict(hip=(0, 0.93, 0), pel=(0, 0, 0), che=(-2, 0, 0), hea=(-10, 0, 0), arm=two((0.26, 0.36, 0.80), (0.28, 0.46, 0.74)), elb=(0.8, -0.8, -0.3), leg=(0.03, -0.985, -0.08), foo=52)),
        (0.30, dict(hip=(0, 0.93, 0), pel=(-4, 0, 0), che=(0, 0, 2), hea=(-2, 0, 0), arm=two((0.42, 0.52, 0.52), (0.46, 0.60, 0.42)), leg=two((0.07, -0.88, 0.16), (0.07, -0.93, 0.02)), kne=(0.25, 0, 1), foo=two(34, 40))),
        (0.50, dict(hip=(0, 0.93, 0), pel=(-6, 0, 0), che=(9, 0, 0), hea=(8, 0, 0), arm=two((0.64, 0.24, 0.36), (0.68, 0.20, 0.28)), elb=(0.5, -0.8, -0.8), pal=30, leg=two((0.09, -0.74, 0.32), (0.09, -0.80, 0.18)), foo=two(16, 24))),
        (0.72, dict(hip=(0, 0.93, 0), pel=(-2, 0, 0), che=(12, 0, 0), hea=(14, 0, 0), arm=two((0.70, -0.10, 0.26), (0.72, -0.16, 0.20)), elb=(0.3, -0.5, -1), leg=two((0.10, -0.89, 0.18), (0.10, -0.92, 0.10)), foo=two(14, 20))),
        (0.90, dict(hip=(0, 0.92, 0), pel=(4, 0, 0), che=(14, 0, 0), hea=(14, 0, 0), arm=(0.56, -0.50, 0.24), pal=10, leg=two((0.11, -0.95, 0.10), (0.11, -0.955, 0.07)), foo=14)),
        (1.00, dict(hip=(0, 0.90, -0.02), pel=(8, 0, 0), che=(18, 0, 0), hea=(10, 0, 0), arm=(0.46, -0.66, 0.24), leg=two((0.11, -0.93, 0.13), (0.11, -0.935, 0.10)), foo=4)),
    ], 0.8, calm=0.5)
    loop_("fall", [
        (0.0, dict(hip=(0, 0.92, 0), pel=(4, 0, 0), che=(9, 0, 3), hea=(16, 0, 0), arm=two((0.74, 0.10, 0.10), (0.70, -0.10, 0.20)), elb=(0.2, -0.5, -1), pal=50, wri=10, leg=two((0.12, -0.84, 0.26), (0.10, -0.92, -0.06)), kne=(0.2, 0, 1), foo=two(14, 28), toe=6)),
        (0.25, dict(che=(9, 0, 0), arm=two((0.70, 0.26, 0.02), (0.72, -0.16, 0.08)), leg=two((0.12, -0.88, 0.16), (0.10, -0.90, 0.06)))),
    ], mirror=True, about_=dict(seconds=0.9))
    loop_("tuck", [
        (0.0, dict(hip=(0, 0.92, 0), pel=(24, 0, 0), che=(62, 0, 0), hea=(84, 0, 0), arm=(0.10, -0.62, 0.52), elb=(1, -0.2, -0.3), pal=10, leg=(0.10, -0.12, 0.52), kne=(0.16, 1, 0.5), foo=30, toe=0)),
        (0.5, dict(che=(64, 0, 0), arm=(0.10, -0.60, 0.53))),
    ], n=8, about_=dict(seconds=1))
    loop_("dive", [
        (0.0, dict(hip=(0, 0.95, 0), pel=(0, 0, 0), che=(2, 0, 0), hea=(8, 0, 0), arm=(-0.09, 0.985, 0.06), elb=(1, 0, -0.4), pal=60, wri=0, leg=(-0.045, -0.993, 0.0), kne=(0.1, 0, 1), foo=52, toe=-4)),
        (0.5, dict(che=(3, 0, 0))),
    ], n=8, about_=dict(seconds=1))

    # ---- hands
    loop_("hang", [
        (0.0, dict(HANG)),
        (0.25, dict(hip=(0.012, 0.975, 0.03), pel=(-2, 1.5, 3), leg=two((0.07, -0.90, 0.17), (0.05, -0.965, 0.01)))),
    ], n=32, mirror=True, about_=dict(seconds=4.4))
    loop_("shimmy", [
        (0.0, dict(HANG, hip=(-0.05, 0.96, 0.02), pel=(-3, 6, 0), che=(-5, 3, 0), leg=two((0.02, -0.95, 0.08), (0.18, -0.93, 0.05)))),
        (0.25, dict(hip=(0.0, 0.985, 0.02), pel=(-3, 0, 5), che=(-5, 0, 3), leg=two((0.04, -0.93, 0.10), (0.06, -0.95, 0.05)))),
        (0.5, dict(hip=(0.05, 0.96, 0.02), pel=(-3, -5, 0), che=(-5, -3, 0), leg=two((0.14, -0.95, 0.06), (0.02, -0.95, 0.06)))),
        (0.75, dict(hip=(0.0, 0.985, 0.02), pel=(-3, 0, -5), che=(-5, 0, -3), leg=two((0.06, -0.95, 0.08), (0.05, -0.94, 0.06)))),
    ])
    LADDER = dict(hip=(0, 0.93, -0.03), pel=(7, 0, 0), che=(4, 0, 0), hea=(-14, 0, 0), elb=(0.75, -0.8, -0.2), kne=(0.45, 0.2, 1), pal=60)
    loop_("climb", [
        # Left hand up and right foot up, then the other two: at 0 the left hand takes hold.
        (0.0, dict(LADDER, hip=(0.02, 0.93, -0.03), pel=(7, -2, -4), che=(4, 3, 6), arm=two((0.10, 0.66, 0.58), (0.14, 0.10, 0.74)), leg=two((0.11, 0.10, 0.20), (0.11, 0.42, 0.20)), foo=6, toe=8)),
        (0.25, dict(hip=(0.0, 0.93, -0.05), pel=(7, 2, 0), che=(4, 0, 0), arm=two((0.12, 0.40, 0.70), (0.12, 0.42, 0.62)), leg=two((0.12, 0.10, 0.16), (0.11, 0.26, 0.20)), foo=two(24, 4))),
    ], mirror=True, ground=True)
    loop_("zip", [
        (0.0, dict(hip=(0, 0.95, -0.02), pel=(10, 0, 0), che=(4, 0, 0), hea=(-8, 0, 0), arm=(0.06, 0.985, 0.08), elb=(1, 0, 0.35), pal=10, leg=two((0.05, -0.80, 0.40), (0.05, -0.90, 0.22)), kne=(0.2, 0.3, 1), foo=24, toe=0)),
        (0.5, dict(pel=(13, 1, 1), leg=two((0.05, -0.82, 0.37), (0.05, -0.87, 0.28)))),
    ], about_=dict(seconds=1.6))
    loop_("swing", [
        # By where he is on his way: 0 the end behind, 0.5 the end in front.
        (0.0, dict(hip=(0, 0.95, 0), pel=(-14, 0, 0), che=(-6, 0, 0), hea=(-2, 0, 0), arm=(0.09, 0.985, 0.05), elb=(1, 0, 0.4), pal=10, leg=(0.05, -0.90, -0.30), kne=(0.2, 0, 1), foo=36, toe=0)),
        (0.25, dict(pel=(2, 0, 0), che=(0, 0, 0), leg=(0.05, -0.96, 0.10))),
        (0.42, dict(pel=(24, 0, 0), che=(10, 0, 0), hea=(-4, 0, 0), leg=(0.05, -0.72, 0.52), kne=(0.2, 0.4, 1))),
        (0.55, dict(pel=(20, 0, 0), che=(8, 0, 0), leg=(0.05, -0.80, 0.46))),
        (0.78, dict(pel=(0, 0, 0), che=(-2, 0, 0), leg=(0.05, -0.97, -0.02), kne=(0.2, 0, 1))),
    ])
    loop_("rope", [
        # A rope that goes up before his chest: the left hand on it, the right one over that, his feet crossed round it. The same clock.
        (0.0, dict(hip=(0, 0.88, -0.25), pel=(-6, 0, 0), che=(4, 0, 4), hea=(-6, 0, 0), arm=two((0.0, 0.36, 0.60), (-0.06, 0.80, 0.42)), elb=two((0.75, -0.8, -0.1), (0.9, -0.5, 0.1)), pal=70, wri=0, leg=two((0.0, -0.84, 0.18), (0.02, -0.80, 0.28)), kne=(0.35, 0.1, 1), foo=two(34, 26), toe=-6)),
        (0.25, dict(pel=(4, 0, 0), che=(6, 0, 4), leg=two((0.0, -0.80, 0.34), (0.02, -0.76, 0.42)))),
        (0.45, dict(hip=(0, 0.86, -0.27), pel=(18, 0, 0), che=(12, 0, 4), hea=(-10, 0, 0), leg=two((0.0, -0.66, 0.56), (0.02, -0.60, 0.62)), kne=(0.35, 0.4, 1))),
        (0.60, dict(pel=(14, 0, 0), che=(8, 0, 4), leg=two((0.0, -0.72, 0.50), (0.02, -0.66, 0.56)))),
        (0.80, dict(hip=(0, 0.88, -0.25), pel=(0, 0, 0), che=(2, 0, 4), hea=(-6, 0, 0), leg=two((0.0, -0.84, 0.24), (0.02, -0.80, 0.34)), kne=(0.35, 0.1, 1))),
    ])
    once("up_low", [
        # Waist-high: a hand and a foot on it, and he stands there.
        (0.00, dict(hip=(0, 0.88, 0.02), pel=(12, 0, 0), che=(20, 0, 6), hea=(4, 0, 0), arm=two((0.20, -0.50, 0.60), (0.20, -0.60, 0.40)), elb=(0.6, 0.3, -1), pal=70, wri=30, leg=two((0.10, 0.09, -0.16), (0.10, 0.20, 0.02)), kne=(0.2, 0.2, 1), foo=two(24, 20), toe=6)),
        (0.24, dict(hip=(0, 0.90, 0.06), pel=(22, 4, 6), che=(38, 0, 8), hea=(6, 0, 0), arm=two((0.20, -0.62, 0.52), (0.24, -0.66, 0.40)), leg=two((0.10, 0.09, -0.34), (0.13, 0.62, 0.20)), foo=two(48, -4))),
        (0.50, dict(hip=(0.02, 0.78, 0.18), pel=(26, 4, 4), che=(44, 0, 4), hea=(14, 0, 0), arm=two((0.24, -0.86, 0.30), (0.30, -0.86, 0.16)), leg=two((0.10, 0.16, -0.34), (0.12, 0.26, 0.28)), foo=two(58, 0))),
        (0.76, dict(hip=(0.01, 0.80, 0.08), pel=(18, 0, 0), che=(26, 0, -4), hea=(8, 0, 0), arm=two((0.26, -0.84, 0.30), (0.26, -0.84, -0.18)), pal=20, wri=0, leg=two((0.10, 0.30, 0.02), (0.11, 0.095, 0.16)), foo=two(26, 0))),
        (1.00, dict(hip=(0, 0.90, 0.02), pel=(6, 0, 0), che=(10, 0, 0), hea=(2, 0, 0), arm=two((0.2, -0.92, -0.06), (0.2, -0.90, 0.22)), leg=two((0.10, 0.09, 0.20), (0.10, 0.10, -0.14)), foo=two(-4, 14))),
    ], 0.6, ground=True)
    once("up_high", [
        # From hanging: pull, over the elbows, press, a knee, stand.
        (0.00, dict(HANG, leg=two((0.09, 0.10, 0.12), (0.09, 0.05, 0.05)), foo=two(20, 30))),
        (0.18, dict(hip=(0, 0.93, 0.00), pel=(-4, 0, 0), che=(4, 0, 0), hea=(-10, 0, 0), arm=(0.30, 0.64, 0.50), elb=(1, -0.7, 0.1), pal=40, leg=two((0.10, 0.30, 0.20), (0.09, 0.06, -0.02)), foo=two(-10, 36))),
        (0.36, dict(hip=(0, 0.93, -0.02), pel=(16, 0, 0), che=(40, 0, 0), hea=(8, 0, 0), arm=(0.40, -0.12, 0.60), elb=(0.8, 0.8, -0.6), pal=80, wri=40, leg=two((0.10, 0.20, 0.10), (0.09, 0.10, -0.06)), foo=two(20, 42))),
        (0.50, dict(hip=(0.02, 0.92, 0.08), pel=(30, 6, 0), che=(46, 0, 0), hea=(10, 0, 0), arm=(0.26, -0.84, 0.34), elb=(0.6, 0.2, -1), leg=two((0.10, 0.18, -0.06), (0.14, 0.52, 0.18)), kne=(0.4, 0.2, 1), foo=two(44, 10))),
        (0.68, dict(hip=(0.03, 0.70, 0.12), pel=(30, 4, 0), che=(50, 0, 0), hea=(18, 0, 0), arm=(0.26, -0.80, 0.36), leg=two((0.10, 0.28, -0.24), (0.12, 0.24, 0.24)), kne=(0.2, 0, 1), foo=two(58, 0))),
        (0.84, dict(hip=(0.01, 0.76, 0.08), pel=(20, 0, 0), che=(30, 0, 0), hea=(10, 0, 0), arm=two((0.24, -0.86, 0.22), (0.24, -0.86, 0.04)), pal=20, wri=0, leg=two((0.10, 0.24, 0.02), (0.11, 0.092, 0.12)), foo=two(24, 0))),
        (1.00, dict(hip=(0, 0.90, 0.0), pel=(4, 0, 0), che=(8, 0, 0), hea=(2, 0, 0), arm=(0.18, -0.94, 0.06), leg=two((0.10, 0.09, 0.08), (0.10, 0.09, -0.08)), foo=0)),
    ], 0.9, ground=True)
    once("vault", [
        # The left hand down on it, the legs through on the right.
        (0.00, dict(hip=(0, 0.90, 0), pel=(12, 0, 0), che=(16, 0, 0), hea=(4, 0, 0), arm=two((0.22, -0.60, 0.50), (0.26, -0.70, -0.30)), elb=(0.5, 0.2, -1), pal=two(70, 10), wri=two(36, 0), leg=two((0.10, 0.12, -0.26), (0.12, 0.40, 0.22)), kne=(0.15, 0.1, 1), foo=two(46, 10), toe=4)),
        (0.24, dict(hip=(-0.05, 0.92, 0.02), pel=(18, 14, -6), che=(34, 16, 0), hea=(10, 4, 0), arm=two((0.12, -0.84, 0.34), (0.60, -0.40, 0.10)), leg=two((-0.10, 0.36, -0.44), (0.42, 0.62, 0.16)), kne=(0.3, 0.3, 1), foo=two(50, 20))),
        (0.48, dict(hip=(-0.10, 0.94, 0.04), pel=(10, 32, -8), che=(34, 26, 0), hea=(14, 8, 0), arm=two((0.14, -0.94, 0.16), (0.78, 0.0, 0.16)), leg=two((-0.38, 0.62, 0.04), (0.60, 0.66, 0.24)), kne=(0.2, 0.7, 1), foo=two(36, 24))),
        (0.72, dict(hip=(-0.06, 0.92, 0.0), pel=(2, 16, 0), che=(22, 12, 0), hea=(12, 2, 0), arm=two((0.24, -0.86, -0.28), (0.62, -0.30, 0.30)), pal=20, wri=0, leg=two((-0.06, 0.42, 0.10), (0.18, 0.34, 0.42)), kne=(0.15, 0.3, 1), foo=two(30, 14))),
        (1.00, dict(hip=(0, 0.86, -0.04), pel=(12, 0, 0), che=(18, 0, 0), hea=(6, 0, 0), arm=two((0.24, -0.72, 0.38), (0.24, -0.78, -0.26)), leg=two((0.10, 0.30, -0.10), (0.10, 0.095, 0.16)), foo=two(40, -2))),
    ], 0.55, ground=True)
    once("wall_up", [
        # Two steps up a wall 0.34 m in front of him, eyes on the edge.
        (0.00, dict(hip=(0, 0.88, -0.06), pel=(0, 0, 0), che=(6, 0, 0), hea=(-24, 0, 0), arm=two((0.22, -0.40, 0.66), (0.24, -0.80, -0.20)), elb=(0.5, -0.6, -1), pal=30, leg=two((0.10, 0.52, 0.17), (0.10, 0.10, -0.24)), kne=(0.15, 0.4, 1), foo=two(-46, 40), toe=4)),
        (0.30, dict(hip=(0, 0.92, -0.10), pel=(-4, 0, 0), che=(2, 0, 0), hea=(-26, 0, 0), arm=two((0.22, 0.20, 0.74), (0.22, -0.20, 0.72)), leg=two((0.10, 0.16, 0.14), (0.10, 0.48, 0.10)), foo=two(-30, 0))),
        (0.58, dict(hip=(0, 0.93, -0.10), pel=(-4, 0, 0), che=(0, 0, 0), hea=(-26, 0, 0), arm=two((0.20, 0.80, 0.34), (0.20, 0.64, 0.48)), leg=two((0.10, 0.12, -0.16), (0.10, 0.50, 0.17)), foo=two(30, -46))),
        (1.00, dict(hip=(0, 0.95, -0.04), pel=(-2, 0, 0), che=(-3, 0, 0), hea=(-22, 0, 0), arm=(0.16, 0.96, 0.16), elb=(1, 0, 0.3), pal=0, leg=two((0.10, 0.12, 0.02), (0.10, 0.12, 0.12)), foo=two(26, -10))),
    ], 0.44, ground=True)

    # ---- down
    once("land", [
        # Down on both feet from as high as he can stand: the knees take it, a hand touches the ground, and up.
        (0.00, dict(hip=(0, 0.84, -0.04), pel=(10, 0, 0), che=(16, 0, 0), hea=(10, 0, 0), arm=(0.52, -0.34, 0.30), elb=(0.5, -0.4, -1), pal=20, wri=-10, leg=two((0.13, 0.12, 0.06), (0.13, 0.11, -0.08)), kne=(0.25, 0, 1), foo=two(8, 16), toe=10)),
        (0.20, dict(hip=(0, 0.50, -0.14), pel=(36, 0, 0), che=(58, 0, 0), hea=(34, 0, 0), arm=two((0.26, -0.72, 0.44), (0.30, -0.80, 0.30)), pal=50, wri=34, leg=two((0.14, 0.088, 0.09), (0.14, 0.12, -0.08)), kne=(0.34, 0, 1), foo=two(0, 26))),
        (0.34, dict(hip=(0, 0.45, -0.15), pel=(38, 0, 0), che=(64, 0, 2), hea=(30, 0, 0), arm=two((0.24, -0.70, 0.52), (0.34, -0.84, 0.10)))),
        (0.62, dict(hip=(0, 0.62, -0.13), pel=(32, 0, 0), che=(48, 0, 0), hea=(16, 0, 0), arm=two((0.20, -0.84, 0.34), (0.24, -0.88, 0.16)), pal=30, wri=10, foo=two(0, 18))),
        (1.00, dict(hip=(0, 0.89, -0.03), pel=(6, 0, 0), che=(12, 0, 0), hea=(4, 0, 0), arm=(0.18, -0.94, 0.10), elb=(0.35, 0, -1), pal=0, wri=0, leg=two((0.12, 0.088, 0.07), (0.12, 0.088, -0.05)), kne=(0.14, 0, 1), foo=two(0, 3), toe=9)),
    ], 0.45, ground=True)
    once("roll", [
        # Over the right shoulder and across his back to the left hip, chin on his chest, and out of it running.
        (0.00, dict(hip=(0, 0.66, 0), pel=(34, 0, 4), che=(58, -4, 10), hea=(44, 0, 6), arm=two((0.24, -0.44, 0.74), (0.20, -0.30, 0.76)), elb=(0.8, 0.1, -0.7), pal=50, wri=30, leg=two((0.08, -0.62, 0.30), (0.09, -0.72, 0.10)), kne=(0.25, 0, 1), foo=two(-6, 20), toe=8)),
        (0.13, dict(hip=(0, 0.60, 0), pel=(76, -4, 14), che=(104, -14, 28), hea=(122, 8, 22), arm=two((0.22, 0.34, 0.70), (0.02, 0.06, 0.70)), elb=two((0.9, 0.2, -0.5), (1, 0.1, 0.2)), pal=two(40, 80), wri=two(44, 20), leg=two((0.08, -0.80, 0.42), (0.10, -0.90, 0.12)), foo=two(24, 40))),
        (0.27, dict(hip=(0, 0.60, 0), pel=(134, -8, 18), che=(168, -16, 26), hea=(204, 10, 16), arm=two((0.34, 0.30, 0.62), (-0.22, -0.26, 0.54)), leg=two((0.08, -0.70, 0.62), (0.10, -0.82, 0.44)), foo=36)),
        (0.41, dict(hip=(0, 0.46, 0), pel=(202, -6, 14), che=(226, -8, 16), hea=(262, 4, 8), arm=two((0.36, -0.20, 0.62), (0.00, -0.50, 0.52)), elb=(1, 0, -0.4), pal=40, wri=10, leg=two((0.09, -0.46, 0.66), (0.10, -0.58, 0.62)), kne=(0.35, 0.2, 1), foo=24)),
        (0.55, dict(hip=(0, 0.20, 0), pel=(258, 0, 8), che=(272, 0, 10), hea=(304, 0, 4), arm=two((0.28, -0.52, 0.54), (0.20, -0.52, 0.56)), leg=two((0.10, -0.36, 0.58), (0.10, -0.44, 0.60)), foo=two(16, 6))),
        (0.68, dict(hip=(0, 0.18, 0), pel=(306, 4, 6), che=(330, 4, 8), hea=(346, 0, 2), arm=two((0.26, -0.50, 0.58), (0.24, -0.42, 0.66)), leg=two((0.14, -0.34, 0.36), (0.10, -0.48, 0.54)), kne=two((0.7, 0, 0.8), (0.25, 0.3, 1)), foo=two(20, -14))),
        (0.82, dict(hip=(0, 0.44, 0), pel=(374, 2, 2), che=(398, 0, 0), hea=(384, 0, 0), arm=two((0.28, -0.62, 0.42), (0.26, -0.70, 0.10)), elb=(0.6, 0.1, -1), pal=20, wri=0, leg=two((0.10, -0.48, -0.16), (0.10, -0.46, 0.24)), kne=two((0.3, -0.3, 1), (0.15, 0.3, 1)), foo=two(44, 0))),
        (1.00, dict(hip=(0, 0.80, 0), pel=(374, 0, 0), che=(380, 0, -4), hea=(366, 0, 0), arm=two((0.24, -0.62, 0.40), (0.26, -0.66, -0.34)), leg=two((0.09, -0.80, -0.44), (0.09, -0.72, 0.34)), kne=(0.12, 0.1, 1), foo=two(46, 4))),
    ], 0.58, calm=0.8)
    p = c["roll"][0]
    t = np.linspace(0, 1, len(p))
    on_floor(p, soft(0.0, 0.12, t) * (1 - soft(0.86, 1.0, t)))
    once("slide", [
        # On his left hip, the right leg ahead, a hand behind him.
        (0.0, dict(hip=(0.02, 0.24, 0.0), pel=(-26, 16, 6), che=(-6, 10, -6), hea=(6, 0, 0), arm=two((0.46, -0.76, -0.38), (0.62, -0.30, 0.46)), elb=two((0.3, 0.2, -1), (0.5, -0.5, -0.8)), pal=two(20, 40), wri=two(40, 0), leg=two((-0.02, 0.11, 0.40), (0.14, 0.15, 0.84)), kne=two((1, 0.35, 0.5), (0.3, 1, 0.5)), foo=two(62, -34), toe=two(-30, 6))),
        (0.4, dict(hip=(0.02, 0.21, 0.0), pel=(-32, 18, 6), che=(-12, 12, -8), arm=two((0.44, -0.78, -0.38), (0.70, -0.16, 0.40)))),
        (1.0, dict(hip=(0.02, 0.25, 0.0), pel=(-20, 12, 4), che=(2, 8, -4), hea=(4, 0, 0), arm=two((0.42, -0.80, -0.34), (0.54, -0.38, 0.52)))),
    ], 0.9, ground=True, about_=dict(hold=1))
    on_floor(c["slide"][0], np.ones(len(c["slide"][0])))
    loop_("skid", [
        # Down a bank too steep to run on, on his feet: side on and low, the left one ahead, as he stands on a board. The animator tips it with the bank.
        (0.0, dict(hip=(-0.01, 0.60, -0.05), pel=(-9, 0, -42), che=(-3, 2, -22), hea=(8, 0, -4), arm=two((0.80, -0.02, 0.40), (0.90, 0.12, -0.10)), elb=two((0.1, -0.8, -0.6), (0.1, -0.8, -0.8)), pal=60, wri=-10, leg=two((0.05, 0.088, 0.34), (0.06, 0.088, -0.27)), kne=(0.36, 0, 0.93), foo=0, toe=two(-22, 60))),
        (0.28, dict(hip=(0.005, 0.585, -0.045), che=(0, -3, -24), arm=two((0.84, 0.12, 0.34), (0.90, -0.08, -0.04)))),
        (0.52, dict(hip=(-0.005, 0.605, -0.055), che=(-5, 3, -20), arm=two((0.80, -0.10, 0.44), (0.86, 0.26, -0.12)))),
        (0.77, dict(hip=(0.0, 0.59, -0.05), che=(-1, 0, -23), arm=two((0.86, 0.05, 0.36), (0.92, 0.04, -0.06)))),
    ], n=40, ground=True, about_=dict(seconds=1.5))
    LIES = dict(hip=(0, 0.125, -0.06), pel=(272, 0, 0), che=(268, 0, 4), hea=(262, 0, 10), arm=two((0.74, -0.30, 0.02), (0.60, 0.56, 0.06)), elb=(0.5, -0.4, -0.8), pal=0, wri=0, leg=two((0.18, -0.97, 0.05), (0.16, -0.66, 0.34)), kne=two((0.5, 0, 1), (0.1, 0, 1)), foo=two(20, 34), toe=12)
    once("tumble", [
        # Down, over, on his back; a look at the sky; and up again.
        (0.00, dict(hip=(0, 0.60, -0.02), pel=(26, 0, 0), che=(48, 0, 0), hea=(20, 0, 0), arm=(0.30, -0.30, 0.72), elb=(0.7, 0.1, -0.8), pal=60, wri=40, leg=two((0.10, -0.60, 0.22), (0.12, -0.54, 0.12)), kne=(0.3, 0, 1), foo=6, toe=8)),
        (0.09, dict(hip=(0, 0.46, 0.05), pel=(84, 0, 0), che=(112, 6, 8), hea=(120, 10, 0), arm=(0.30, 0.10, 0.62), leg=two((0.10, -0.70, 0.44), (0.12, -0.78, 0.20)), foo=30)),
        (0.17, dict(hip=(0.02, 0.44, 0.02), pel=(170, 10, 12), che=(196, 6, 10), hea=(228, 0, 0), arm=two((0.52, -0.10, 0.52), (0.40, -0.30, 0.52)), leg=two((0.10, -0.62, 0.62), (0.16, -0.76, 0.40)), foo=34)),
        (0.26, dict(hip=(0.02, 0.16, -0.02), pel=(252, 4, 6), che=(252, 0, 6), hea=(248, 0, 0), arm=two((0.70, -0.30, 0.20), (0.62, 0.10, 0.24)), leg=two((0.14, -0.86, 0.36), (0.18, -0.70, 0.44)))),
        (0.34, dict(LIES)),
        (0.48, dict(che=(268.5, 0, 2), hea=(260, 0, -8))),
        (0.62, dict(che=(268, 0, 0), hea=(266, 0, 0))),
        (0.72, dict(hip=(0.0, 0.14, -0.05), pel=(300, 8, 10), che=(322, 6, 16), hea=(344, 0, 10), arm=two((0.44, -0.80, -0.30), (0.36, -0.30, 0.66)), elb=(0.5, 0.2, -1), pal=20, wri=two(40, 0), leg=two((0.20, -0.62, 0.52), (0.14, -0.50, 0.46)), kne=(0.4, 0.4, 1), foo=6)),
        (0.84, dict(hip=(0.04, 0.42, 0.04), pel=(376, 0, 8), che=(394, 0, 8), hea=(376, 0, 0), arm=two((0.24, -0.92, 0.14), (0.30, -0.70, 0.46)), leg=two((0.14, -0.38, -0.34), (0.12, -0.38, 0.30)), kne=two((0.2, -0.6, 1), (0.15, 0.6, 1)), foo=two(30, -8))),
        (0.93, dict(hip=(0.01, 0.74, 0.02), pel=(376, 0, 0), che=(386, 0, 0), hea=(368, 0, 0), arm=(0.22, -0.90, 0.20), pal=0, wri=0, leg=two((0.12, -0.80, -0.08), (0.12, -0.72, 0.26)), kne=(0.2, 0, 1), foo=two(14, -6))),
        (1.00, dict(hip=(0, 0.90, 0), pel=(362, 0, 0), che=(366, 0, 0), hea=(360, 0, 0), arm=(0.17, -0.95, 0.08), leg=(0.05, -0.97, 0.02), foo=0)),
    ], 1.75, calm=1.0)

    # ---- on to the board and off it. The end of the one and the beginning of the other are how he stands on it (ride.ts)
    ABOARD = dict(hip=(0.02, 0.60, -0.10), pel=(12, 0, -57), che=(24, 0, -44), hea=(6, 0, -4), arm=two((0.62, -0.36, 0.34), (0.66, -0.30, 0.10)), elb=(0.4, -0.6, -1), pal=20, wri=-8, leg=two((0.07, 0.088, 0.29), (-0.07, 0.088, -0.46)), kne=two((0.35, 0.1, 1), (0.35, 0.1, 1)), foo=0, toe=two(-71, 83))
    once("hop_on", [
        # The board is thrown down ahead of him with both hands, and he goes after it.
        (0.00, dict(hip=(0, 0.84, 0.02), pel=(18, 0, 6), che=(36, 0, 12), hea=(20, 0, 0), arm=two((0.20, -0.50, 0.70), (0.24, -0.66, 0.44)), elb=(0.6, -0.2, -1), pal=50, wri=10, leg=two((0.09, 0.14, -0.34), (0.10, 0.46, 0.22)), kne=(0.15, 0.2, 1), foo=two(50, 14), toe=4)),
        (0.24, dict(hip=(0, 0.90, 0.04), pel=(14, 0, -12), che=(28, 0, -4), hea=(18, 0, 0), arm=two((0.40, -0.46, 0.58), (0.44, -0.60, 0.20)), leg=two((0.10, 0.30, -0.36), (0.12, 0.50, 0.12)), foo=two(44, 20))),
        (0.52, dict(hip=(0, 0.86, 0), pel=(12, 0, -40), che=(22, 0, -30), hea=(16, 0, -4), arm=two((0.66, -0.02, 0.36), (0.72, -0.06, 0.12)), elb=(0.4, -0.8, -0.8), leg=two((0.08, 0.36, 0.20), (-0.04, 0.38, -0.36)), foo=two(4, 16), toe=two(-46, 56))),
        (0.80, dict(ABOARD, hip=(0.02, 0.74, -0.08), leg=two((0.07, 0.13, 0.29), (-0.07, 0.14, -0.46)))),
        (1.00, dict(ABOARD, hip=(0.02, 0.56, -0.10))),
    ], 0.42, ground=True)
    once("climb_on", [
        # Out of the water: hands on it, up on straight arms, a leg over, on his front; and then up, both feet at once. Hips from the board's own floor.
        (0.00, dict(hip=(0, -0.18, 0), pel=(34, 0, 0), che=(26, 0, 0), hea=(2, 0, 0), arm=(0.16, -0.10, 0.78), elb=(0.9, -0.7, -0.4), pal=70, wri=20, leg=two((0.10, -0.90, 0.10), (0.10, -0.84, 0.20)), kne=(0.35, 0, 1), foo=26, toe=2)),
        (0.12, dict(hip=(0, -0.30, 0), pel=(30, 0, 0), che=(24, 0, 0), arm=(0.18, 0.10, 0.74), leg=two((0.12, -0.70, 0.40), (0.12, -0.66, 0.42)), foo=10)),
        (0.34, dict(hip=(0, 0.02, 0), pel=(52, 0, 0), che=(40, 0, 0), hea=(6, 0, 0), arm=(0.18, -0.74, 0.44), elb=(0.7, 0, -1), pal=80, wri=50, leg=two((0.12, -0.96, -0.02), (0.14, -0.92, -0.06)), kne=(0.5, 0, 1), foo=44)),
        (0.52, dict(hip=(0, 0.20, 0), pel=(80, 0, 0), che=(62, 0, 0), hea=(18, 0, 0), arm=(0.26, -0.62, 0.42), leg=two((0.10, -0.92, 0.06), (0.24, -0.80, 0.16)), kne=two((0.5, 0, 1), (1, 0.2, 0.6)), foo=40)),
        (0.64, dict(hip=(0, 0.21, 0), pel=(82, 0, 0), che=(66, 0, 0), hea=(20, 0, 0), arm=(0.24, -0.56, 0.42), leg=(0.08, -0.95, 0.04), kne=(0.4, 0, 1), foo=36)),
        (0.76, dict(hip=(0, 0.42, -0.10), pel=(74, 0, -14), che=(62, 0, -8), hea=(20, 0, 0), arm=(0.20, -0.86, 0.42), elb=(0.5, 0.2, -1), leg=two((0.06, -0.52, 0.52), (0.10, -0.78, 0.34)), kne=(0.4, 0.1, 1), foo=10)),
        (0.88, dict(hip=(0.02, 0.50, -0.12), pel=(40, 0, -44), che=(50, 0, -30), hea=(22, 0, -4), arm=two((0.26, -0.72, 0.50), (0.44, -0.62, 0.30)), pal=50, wri=10, leg=two((0.05, -0.46, 0.32), (0.12, -0.56, 0.06)), kne=(0.3, 0.1, 1), foo=-8, toe=8)),
        (1.00, dict(hip=(0.02, 0.58, -0.10), pel=(16, 0, -57), che=(28, 0, -44), hea=(8, 0, -4), arm=two((0.60, -0.38, 0.36), (0.64, -0.34, 0.12)), elb=(0.4, -0.6, -1), pal=20, wri=-8, leg=two((0.30, -0.56, 0.12), (0.30, -0.56, 0.04)), kne=(0.35, 0.1, 1), foo=-14)),
    ], 0.95, about_=dict(over="board"))
    once("hop_off", [
        # He lets himself go in feet first, one arm up. Hips from his feet.
        (0.00, dict(ABOARD)),
        (0.18, dict(hip=(0, 0.52, -0.08), pel=(20, 0, -30), che=(30, 0, -22), hea=(14, 0, 0), arm=two((0.44, -0.62, -0.10), (0.50, -0.56, -0.16)))),
        (0.42, dict(hip=(0, 0.92, 0), pel=(4, 0, -6), che=(6, 0, 0), hea=(8, 0, 0), arm=two((0.66, 0.04, 0.30), (0.70, 0.10, 0.20)), elb=(0.3, -0.9, -0.6), pal=30, leg=two((0.10, 0.12, 0.10), (0.10, 0.09, -0.10)), kne=(0.2, 0.1, 1), foo=two(14, 26), toe=6)),
        (0.74, dict(hip=(0, 0.95, 0), pel=(-2, 0, 0), che=(0, 0, 0), hea=(6, 0, 0), arm=two((0.62, 0.34, 0.30), (0.66, 0.30, 0.24)), leg=two((0.09, 0.10, 0.06), (0.09, 0.08, -0.06)), foo=two(34, 40))),
        (1.00, dict(hip=(0, 1.02, 0), pel=(8, 0, 0), che=(6, 0, 0), hea=(-2, 0, 0), arm=(0.62, -0.04, 0.40), pal=60, leg=two((0.14, 0.26, 0.14), (0.14, 0.18, -0.10)), kne=(0.4, 0.1, 1), foo=24)),
    ], 0.55, ground=True)

    # ---- sitting about
    loop_("sit", [
        (0.0, dict(hip=(0, 0.53, 0), pel=(-10, 0, 0), che=(6, 0, 0), hea=(0, 0, 0), arm=(0.16, -0.70, 0.44), elb=(0.8, 0, -0.7), pal=80, wri=0, leg=two((0.13, 0.088, 0.42), (0.15, 0.088, 0.36)), kne=(0.25, 1, 0.6), foo=0, toe=12)),
        (0.5, dict(che=(8, 0, 1), hea=(1, 0, 0), arm=(0.16, -0.695, 0.45))),
    ], ground=True, about_=dict(seconds=4.2, seat=0.45))
    # Astride a moped, told from the ground under its middle: seat, handlebars and pegs where lib/dyning/content/moped.ts has them.
    RIDES = dict(hip=(0, 0.862, -0.17), pel=(-6, 0, 0), che=(14, 0, 0), hea=(2, 0, 0), arm=(0.17, -0.52, 0.66), elb=(0.8, -0.5, -0.5), pal=70, wri=-10, leg=two((0.19, 0.372, -0.02), (0.19, 0.372, -0.02)), kne=(0.34, 0.5, 1), foo=2, toe=14)
    loop_("moped", [
        (0.0, dict(RIDES)),
        (0.5, dict(che=(15.5, 0, 0.6), hea=(1, 0, 0), hip=(0, 0.859, -0.17))),
    ], ground=True, about_=dict(seconds=3.4))
    loop_("moped_still", [
        # It stands: his right foot is on the ground, and he sits up.
        (0.0, dict(RIDES, hip=(-0.035, 0.858, -0.15), pel=(-4, 3, -3), che=(8, -2, 0), leg=two((0.19, 0.372, -0.02), (0.31, 0.088, 0.05)), kne=two((0.34, 0.5, 1), (0.42, 0, 1)), foo=two(2, 0), toe=two(14, 24))),
        (0.5, dict(che=(9.5, -2, 1), hea=(0, 2, 2))),
    ], ground=True, about_=dict(seconds=3.8))
    once("moped_on", [
        # From its right side: the left leg through in front of the seat, down on the other side, and he sits.
        (0.0, dict(STAND)),
        (0.28, dict(hip=(-0.05, 0.93, -0.02), pel=(-6, 7, -4), che=(16, 0, 4), hea=(20, 0, 0), arm=(0.22, -0.62, 0.52), elb=(0.8, -0.3, -0.8), pal=50, leg=two((0.24, 0.66, 0.16), (0.10, 0.088, 0.0)), kne=two((0.5, 0.6, 1), (0.12, 0, 1)), foo=two(24, 0), toe=two(6, 12))),
        (0.58, dict(hip=(0.0, 0.94, -0.10), pel=(-2, -2, 0), che=(18, 0, 0), hea=(12, 0, 0), leg=two((0.26, 0.42, 0.04), (0.24, 0.10, 0.02)), kne=two((0.4, 0.3, 1), (0.3, 0, 1)), foo=two(10, 4))),
        (1.0, dict(RIDES, hip=(-0.035, 0.858, -0.15), leg=two((0.19, 0.372, -0.02), (0.31, 0.088, 0.05)), kne=two((0.34, 0.5, 1), (0.42, 0, 1)), foo=two(2, 0), toe=two(14, 24))),
    ], 0.5, ground=True)
    loop_("sit_edge", [
        (0.0, dict(hip=(0, 0.09, 0), pel=(-8, 0, 0), che=(10, 0, 0), hea=(2, 0, 0), arm=(0.32, -0.90, 0.02), elb=(0.6, 0.1, -1), pal=60, wri=56, leg=two((0.12, -0.46, 0.55), (0.10, -0.50, 0.50)), kne=(0.2, 1, 0.6), foo=20, toe=4)),
        (0.25, dict(leg=two((0.12, -0.44, 0.60), (0.10, -0.52, 0.45)), che=(11, 1, 2))),
    ], n=32, mirror=True, about_=dict(seconds=3.6, seat=0.0))
    loop_("lean", [
        (0.0, dict(hip=(0, 0.88, -0.13), pel=(-10, 0, 0), che=(-4, 0, 0), hea=(4, 0, 0), arm=two((0.10, -0.52, 0.42), (0.06, -0.50, 0.44)), elb=(1, -0.5, -0.5), pal=70, wri=0, leg=two((0.11, 0.088, 0.16), (0.09, 0.40, -0.16)), kne=(0.2, 0.3, 1), foo=two(0, 34), toe=8)),
        (0.5, dict(che=(-3, 0, 1), hea=(5, 0, 0))),
    ], ground=True, about_=dict(seconds=4.4))
    loop_("hammock", [
        (0.0, dict(hip=(0, 0.0, 0), pel=(-72, 0, 0), che=(-58, 0, 0), hea=(-40, 0, 0), arm=two((0.62, 0.42, -0.10), (0.30, -0.66, 0.28)), elb=two((0.6, 1, -0.3), (1, -0.2, -0.5)), pal=two(0, 80), wri=0, leg=two((0.02, -0.96, 0.18), (0.0, -0.95, 0.24)), kne=(0.2, 0, 1), foo=24, toe=two(-4, 10))),
        (0.5, dict(che=(-57, 0, 0), arm=two((0.62, 0.42, -0.10), (0.30, -0.65, 0.30)))),
    ], about_=dict(seconds=5))
    loop_("idle_tired", [
        # Hands on his knees.
        (0.0, dict(hip=(0, 0.80, -0.16), pel=(38, 0, 0), che=(56, 0, 0), hea=(34, 0, 0), arm=(0.14, -0.62, 0.62), elb=(0.8, 0.2, -0.8), pal=80, wri=20, leg=two((0.17, 0.088, 0.0), (0.17, 0.088, 0.03)), kne=(0.25, 0, 1), foo=0, toe=12)),
        (0.45, dict(hip=(0, 0.815, -0.155), che=(49, 0, 0), hea=(28, 0, 0), arm=(0.14, -0.66, 0.62))),
    ], ground=True, about_=dict(seconds=1.7))

    # ---- things he does with his hands, standing: which arms are his own business is in `arms`
    S_ = dict(base=STAND, ground=True)
    once("pick", [
        (0.0, {}),
        (0.45, dict(hip=(-0.02, 0.56, -0.12), pel=(34, 6, -8), che=(62, 12, -14), hea=(40, 4, -10), arm=two((0.30, -0.80, 0.30), (0.22, -0.90, 0.30)), leg=two((0.12, 0.10, 0.12), (0.12, 0.12, -0.18)), kne=(0.25, 0, 1), foo=two(0, 26))),
        (0.62, dict(hip=(-0.02, 0.62, -0.10))),
        (1.0, dict(STAND, pel=(0, 0, 0), che=(2, 0, 0), hea=(0, 0, 0))),
    ], 0.6, about_=dict(arms="LR", whole=1), **S_)
    once("whistle", [
        (0.0, {}),
        (0.28, dict(che=(-6, 0, 0), hea=(-10, 0, 4), arm=two((0.17, -0.95, 0.08), (-0.02, 0.16, 0.44)), elb=two((0.35, 0, -1), (1, -0.6, 0.1)), pal=two(0, 40), wri=0)),
        (0.70, dict(che=(2, 0, 0), hea=(-4, 0, 4))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0)),
    ], 0.9, about_=dict(arms="R"), **S_)
    WAVE = dict(arm=two((0.17, -0.95, 0.08), (0.42, 0.62, 0.24)), elb=two((0.35, 0, -1), (0.7, -1, -0.1)), pal=two(0, 0))
    once("wave", [
        (0.0, {}),
        (0.18, dict(WAVE, che=(0, 4, 0), hea=(-3, 4, 0))),
        (0.32, dict(arm=two((0.17, -0.95, 0.08), (0.66, 0.50, 0.22)))),
        (0.46, dict(arm=two((0.17, -0.95, 0.08), (0.28, 0.66, 0.24)))),
        (0.60, dict(arm=two((0.17, -0.95, 0.08), (0.66, 0.50, 0.22)))),
        (0.74, dict(arm=two((0.17, -0.95, 0.08), (0.30, 0.64, 0.24)))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1))),
    ], 1.5, about_=dict(arms="R"), **S_)
    once("cheer", [
        (0.0, {}),
        (0.12, dict(hip=(0, 0.84, 0), che=(12, 0, 0), arm=(0.30, -0.40, 0.40), elb=(0.8, -0.6, -0.8))),
        (0.30, dict(hip=(0, 0.93, 0), che=(-10, 0, 0), hea=(-18, 0, 0), arm=(0.42, 0.88, 0.10), elb=(1, -0.4, -0.2))),
        (0.46, dict(hip=(0, 0.89, 0), che=(-4, 0, 0), arm=(0.52, 0.52, 0.16))),
        (0.62, dict(hip=(0, 0.93, 0), che=(-10, 0, 0), arm=(0.42, 0.88, 0.10))),
        (0.78, dict(hip=(0, 0.91, 0), che=(-4, 0, 0), hea=(-8, 0, 0), arm=(0.50, 0.50, 0.18))),
        (1.0, dict(STAND, che=(2, 0, 0), hea=(0, 0, 0), elb=(0.35, 0, -1))),
    ], 1.5, about_=dict(arms="LR", whole=1), **S_)
    once("shaka", [
        (0.0, {}),
        (0.22, dict(che=(0, 3, 0), hea=(-2, 6, 0), arm=two((0.17, -0.95, 0.08), (0.34, 0.24, 0.52)), elb=two((0.35, 0, -1), (0.6, -1, 0)), pal=two(0, -50))),
        (0.36, dict(pal=two(0, -10))), (0.50, dict(pal=two(0, -60))), (0.64, dict(pal=two(0, -10))), (0.76, dict(pal=two(0, -50))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0)),
    ], 1.4, about_=dict(arms="R", fist="shaka"), **S_)
    once("point", [
        (0.0, {}),
        (0.24, dict(che=(4, 0, 10), hea=(-2, 0, 0), arm=two((0.17, -0.95, 0.08), (0.10, 0.06, 0.985)), elb=two((0.35, 0, -1), (0.5, -1, 0)), pal=two(0, 60))),
        (0.76, dict(arm=two((0.17, -0.95, 0.08), (0.11, 0.09, 0.98)))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0)),
    ], 1.2, about_=dict(arms="R", fist="point"), **S_)
    once("ring", [
        (0.0, {}),
        (0.30, dict(che=(-4, 0, 6), hea=(-20, 0, 0), arm=two((0.17, -0.95, 0.08), (0.12, 0.80, 0.50)), elb=two((0.35, 0, -1), (0.8, -0.7, 0)), pal=two(0, 20))),
        (0.48, dict(che=(6, 0, 2), arm=two((0.17, -0.95, 0.08), (0.14, 0.28, 0.60)))),
        (0.62, dict(che=(-3, 0, 5), arm=two((0.17, -0.95, 0.08), (0.12, 0.78, 0.50)))),
        (0.76, dict(che=(5, 0, 2), arm=two((0.17, -0.95, 0.08), (0.14, 0.30, 0.58)))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0)),
    ], 1.1, about_=dict(arms="R", fist="grip"), **S_)
    once("pay", [
        (0.0, {}),
        (0.22, dict(che=(4, -3, -4), hea=(14, 0, -8), arm=two((0.17, -0.95, 0.08), (0.22, -0.80, -0.10)), elb=two((0.35, 0, -1), (0.7, 0.2, -1)))),
        (0.52, dict(che=(8, 0, 8), hea=(6, 0, 0), arm=two((0.17, -0.95, 0.08), (0.08, -0.22, 0.86)), elb=two((0.35, 0, -1), (0.5, -1, -0.2)), pal=two(0, -70))),
        (0.70, dict(arm=two((0.17, -0.95, 0.08), (0.08, -0.20, 0.87)))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0)),
    ], 1.2, about_=dict(arms="R"), **S_)
    loop_("phone", [
        (0.0, dict(che=(6, 0, 0), hea=(30, 0, -2), arm=two((0.17, -0.95, 0.08), (-0.06, -0.20, 0.62)), elb=two((0.35, 0, -1), (0.8, -1, -0.2)), pal=two(0, -80), wri=two(0, 10))),
        (0.5, dict(che=(7, 0, 1), hea=(31, 0, 0), arm=two((0.17, -0.95, 0.08), (-0.06, -0.21, 0.61)))),
    ], about_=dict(arms="R", seconds=3.8, fist="phone"), **S_)
    once("shake", [
        (0.0, {}),
        (0.25, dict(che=(-2, 0, 0), hea=(4, 6, 16), arm=(0.34, -0.42, 0.50), elb=(0.9, -0.5, -0.8), pal=-80, wri=20)),
        (0.42, dict(hea=(4, 6, -16))), (0.58, dict(hea=(4, 6, 14))), (0.74, dict(hea=(4, 3, -8))),
        (1.0, dict(che=(2, 0, 0), hea=(0, 0, 0), arm=(0.17, -0.95, 0.08), elb=(0.35, 0, -1), pal=0, wri=0)),
    ], 1.2, about_=dict(arms="LR"), **S_)
    loop_("balance", [
        # Arms out like a rod, and never quite still. Only the upper half of it is used: his feet have the rope.
        (0.0, dict(hip=(0.01, 0.89, 0), pel=(2, 2, 0), che=(5, 4, 3), hea=(14, 0, 0), arm=two((0.93, 0.10, 0.18), (0.95, -0.12, 0.14)), elb=(0.1, -0.7, -1), pal=70, wri=-14, leg=(0.02, -0.96, 0.02))),
        (0.22, dict(hip=(-0.01, 0.89, 0), che=(6, -3, 0), arm=two((0.95, -0.08, 0.16), (0.93, 0.14, 0.20)))),
        (0.50, dict(hip=(0.0, 0.88, 0), che=(5, 6, -3), arm=two((0.88, 0.30, 0.10), (0.92, -0.30, 0.12)))),
        (0.74, dict(hip=(-0.01, 0.89, 0), che=(6, -2, -1), arm=two((0.94, -0.02, 0.22), (0.95, 0.02, 0.16)))),
    ], n=40, about_=dict(seconds=2.9))

    # ---- in company
    TALKS = dict(base=dict(STAND, hip=(0.035, 0.905, 0), pel=(0, 3, 4), che=(2, -2, 2)), ground=True)
    loop_("talk", [
        # One hand does the telling, the weight on the left leg.
        (0.00, dict(hea=(2, 0, 0), arm=two((0.20, -0.93, 0.06), (0.20, -0.60, 0.46)), elb=two((0.4, 0, -1), (0.6, -0.5, -0.8)), pal=two(0, -60), wri=two(0, 0), leg=two((0.10, 0.088, -0.02), (0.15, 0.088, 0.07)), toe=two(6, 18))),
        (0.12, dict(hea=(7, 0, 2), arm=two((0.20, -0.93, 0.06), (0.26, -0.50, 0.58)), wri=two(0, -16))),
        (0.22, dict(hea=(1, 2, 0), arm=two((0.20, -0.93, 0.06), (0.20, -0.62, 0.52)), wri=two(0, 10))),
        (0.34, dict(hea=(6, 0, -3), arm=two((0.20, -0.93, 0.06), (0.36, -0.46, 0.50)), pal=two(0, -84), wri=two(0, -12))),
        (0.50, dict(hea=(-2, -3, 0), che=(0, -2, 6), arm=two((0.20, -0.93, 0.08), (0.30, -0.56, 0.44)), wri=two(0, 6))),
        (0.66, dict(hea=(3, 3, 4), che=(3, -2, 0), arm=two((0.20, -0.92, 0.12), (0.16, -0.70, 0.40)), pal=two(0, -50))),
        (0.84, dict(hea=(6, 0, 0), che=(2, -2, 2), arm=two((0.20, -0.93, 0.06), (0.22, -0.56, 0.50)), wri=two(0, -8))),
    ], n=60, about_=dict(arms="R", whole=1, seconds=3.6), **TALKS)
    loop_("talk_b", [
        # With both hands: it was this big.
        (0.00, dict(hea=(0, 0, 0), arm=(0.20, -0.62, 0.42), elb=(0.7, -0.4, -0.8), pal=-40, wri=0)),
        (0.14, dict(hea=(-4, 0, 5), che=(-1, 0, 4), arm=(0.42, -0.42, 0.52), pal=-70, wri=-10)),
        (0.30, dict(hea=(4, 0, -3), che=(4, 0, -2), arm=two((0.46, -0.38, 0.50), (0.38, -0.46, 0.50)), wri=6)),
        (0.44, dict(hea=(0, 4, -6), arm=two((0.24, -0.62, 0.46), (0.30, -0.44, 0.56)), pal=-50)),
        (0.60, dict(hea=(6, 0, 4), hip=(-0.02, 0.905, 0), pel=(0, -3, -3), arm=two((0.32, -0.44, 0.54), (0.20, -0.66, 0.42)))),
        (0.80, dict(hea=(2, 0, 0), arm=(0.16, -0.72, 0.36), pal=-20)),
    ], n=60, about_=dict(arms="LR", whole=1, seconds=3.4), **TALKS)
    loop_("talk_c", [
        # Listens: arms crossed, and a nod now and then.
        (0.00, dict(hip=(-0.03, 0.905, 0), pel=(-3, -3, -4), che=(-2, 2, -2), hea=(3, 0, 4), arm=two((-0.12, -0.44, 0.46), (-0.16, -0.36, 0.44)), elb=(1, -0.6, -0.3), pal=70, wri=0, leg=two((0.14, 0.088, 0.09), (0.10, 0.088, -0.02)), toe=two(20, 6))),
        (0.30, dict(hea=(3, 3, 6))), (0.36, dict(hea=(11, 3, 6))), (0.42, dict(hea=(2, 3, 5))), (0.48, dict(hea=(9, 2, 5))), (0.56, dict(hea=(2, 0, 3))),
        (0.80, dict(hip=(-0.036, 0.903, 0), hea=(4, -2, 0), che=(-1, 2, -3))),
    ], n=60, about_=dict(arms="LR", whole=1, seconds=4.6), **TALKS)
    loop_("dance", [
        # From one leg to the other, the hips first and the rest after them.
        (0.00, dict(hip=(0.075, 0.885, 0), pel=(4, -7, 10), che=(6, 6, -8), hea=(0, 2, 4), arm=two((0.34, -0.50, 0.44), (0.32, -0.66, 0.24)), elb=(0.8, -0.3, -0.9), pal=30, wri=-6, leg=two((0.16, 0.088, 0.02), (0.15, 0.13, 0.0)), kne=(0.35, 0.2, 1), foo=two(0, 24), toe=14)),
        (0.13, dict(hip=(0.085, 0.905, 0), pel=(0, -9, 6), che=(3, 7, -4), hea=(3, 0, 0))),
        (0.25, dict(hip=(0.02, 0.865, 0.01), pel=(5, 0, 0), che=(8, 0, 0), hea=(-3, 0, 0), arm=two((0.34, -0.58, 0.32), (0.34, -0.58, 0.32)), leg=two((0.16, 0.088, 0.02), (0.15, 0.088, 0.02)), foo=0)),
    ], mirror=True, about_=dict(seconds=1.1, whole=1, arms="LR"), **S_)
    loop_("dance_b", [
        # Arms in the air, down in the knees on every beat, and round in the middle.
        (0.00, dict(hip=(0.0, 0.80, -0.02), pel=(8, 0, 20), che=(4, 0, -12), hea=(8, 0, 0), arm=two((0.36, 0.72, 0.26), (0.46, 0.50, 0.34)), elb=(1, -0.5, 0.1), pal=-10, wri=8, leg=two((0.17, 0.10, 0.03), (0.17, 0.10, -0.03)), kne=(0.5, 0.2, 1), foo=8, toe=two(-6, 26))),
        (0.12, dict(hip=(0.0, 0.89, 0), pel=(2, 0, 10), hea=(-6, 0, 0), arm=two((0.34, 0.84, 0.20), (0.40, 0.70, 0.26)))),
        (0.25, dict(hip=(0.0, 0.81, -0.02), pel=(8, 0, 0), che=(5, 0, 0), hea=(8, 0, 0), arm=(0.44, 0.60, 0.30), foo=4, toe=10)),
        (0.37, dict(hip=(0.0, 0.89, 0), pel=(2, 0, -10), hea=(-6, 0, 0), arm=(0.36, 0.80, 0.22))),
    ], mirror=True, about_=dict(seconds=1.1, whole=1, arms="LR"), **S_)
    loop_("dance_c", [
        # Slowly: hips in a ring, both hands telling of waves, first on this side and then on that.
        (0.00, dict(hip=(0.06, 0.865, 0.02), pel=(-2, -8, 8), che=(2, 5, 14), hea=(4, 0, 22), arm=two((0.70, -0.06, 0.40), (0.02, -0.10, 0.66)), elb=(0.6, -1, -0.3), pal=70, wri=-14, leg=two((0.14, 0.088, 0.03), (0.13, 0.088, -0.02)), kne=(0.4, 0.2, 1), foo=0, toe=10)),
        (0.12, dict(hip=(0.02, 0.86, 0.055), pel=(-8, -2, 2), arm=two((0.76, 0.10, 0.36), (0.10, 0.06, 0.70)), wri=16)),
        (0.25, dict(hip=(-0.06, 0.865, 0.0), pel=(0, 8, -4), che=(3, -3, 4), hea=(4, 0, 6), arm=two((0.56, -0.12, 0.52), (0.30, -0.10, 0.64)), wri=-14)),
        (0.37, dict(hip=(0.0, 0.87, -0.05), pel=(8, 0, 0), arm=two((0.40, 0.04, 0.62), (0.44, 0.06, 0.58)), wri=14)),
    ], n=48, mirror=True, about_=dict(seconds=2.2, whole=1, arms="LR"), **S_)
    once("stretch", [
        (0.0, {}),
        (0.14, dict(arm=(0.20, -0.30, 0.60), elb=(1, -0.6, 0), pal=40)),
        (0.34, dict(hip=(0, 0.945, 0), pel=(-4, 0, 0), che=(-12, 0, 0), hea=(-22, 0, 0), arm=(0.10, 0.97, 0.06), elb=(1, 0, 0.2), pal=20, foo=14)),
        (0.50, dict(hip=(0.02, 0.94, 0), pel=(-4, 6, 0), che=(-10, 16, 0), hea=(-16, 12, 0))),
        (0.66, dict(hip=(-0.02, 0.94, 0), pel=(-4, -6, 0), che=(-10, -16, 0), hea=(-16, -12, 0))),
        (0.80, dict(hip=(0, 0.90, 0), pel=(0, 0, 0), che=(4, 0, 0), hea=(6, 0, 0), arm=(0.66, 0.10, 0.10), elb=(0.4, -1, -0.6), foo=0)),
        (1.0, dict(STAND, che=(2, 0, 0), hea=(0, 0, 0), elb=(0.35, 0, -1), pal=0)),
    ], 3.2, about_=dict(arms="LR", whole=1), **S_)
    return c


# ------------------------------------------------------------------- the file --


def pack(clips, path):
    """clips: name -> (Pose, what is said about it)."""
    head = {"v": 1, "fps": FPS, "bones": KEPT, "leg": round(float(LEG), 4), "clips": []}
    body = []
    at = 0
    for name, (p, about_) in clips.items():
        L = m_quat(local(p))
        n = len(p)
        big = np.abs(L).argmax(-1)
        L = np.where(np.take_along_axis(L, big[..., None], -1) < 0, -L, L)
        three = np.stack([np.where(np.arange(3) < k, np.arange(3), np.arange(3) + 1) for k in range(4)])[big]
        v = np.round(np.take_along_axis(L, three, -1) / np.sqrt(0.5) * 16383).astype(int)
        # Fifteen bits a number, and which one is left out in the lowest bit of the first two.
        v = np.clip(v, -16383, 16383) * 2
        v[..., 0] += big & 1
        v[..., 1] += big >> 1
        h = np.clip(np.round(p.H * 1e4), -32767, 32767).astype("<i2")
        d = (p.down[:, 0] + 2 * p.down[:, 1]).astype("<i2")
        body.append(np.concatenate([v.astype("<i2").reshape(n, -1), h, d[:, None]], 1))
        head["clips"].append({"name": name, "at": at, "n": n, **about_})
        at += n
    raw = np.concatenate(body).astype("<i2").tobytes()
    text = json.dumps(head, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path + ".tmp", "wb") as f:
        f.write(b"DYM1" + struct.pack("<I", len(text)) + text + raw)
    os.replace(path + ".tmp", path)
    print(f"moves: {len(clips)} moves, {at} pictures, {os.path.getsize(path) / 1024:.0f} KB -> {path}")


def main():
    clips = {**filmed(), **by_hand()}
    for name, (p, said) in clips.items():
        said.setdefault("seconds", round(getattr(p, "seconds", (len(p) - 1) / FPS), 3))
    pack(clips, sys.argv[1] if len(sys.argv) > 1 else OUT)


if __name__ == "__main__":
    main()
