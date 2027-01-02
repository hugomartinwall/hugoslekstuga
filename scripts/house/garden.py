"""
The garden: what lies where, for everybody who builds something in it.

One function says how high the ground is, one how wild it is there, one how
trodden, and one list says which spots are taken. The land models the ground
from this, the yard puts its things on it, and the meadow plants round them, so
they agree without having met. House metres: x right, z toward the viewer, the
garden is cut off at z = 2.2. All of it takes numbers or arrays.

    python scripts/house/garden.py /tmp/plan.png      # the garden from above
"""

import numpy as np

FRONT = 2.2  # where the garden is cut off
LEFT, RIGHT = -28.5, 19.5  # as far as the widest window sees: the house stands to the right in it
HOLE = (-2.70, 2.70, -2.30)  # the house stands here: no ground from left to right, and back to

# the way from the gate to the door, and the children's way round the other side
PATH = [(-13.6, -13.4), (-12.1, -9.6), (-10.2, -6.5), (-8.35, -4.3), (-6.5, -2.3), (-5.0, -0.4), (-4.12, 1.0), (-3.5, 2.0), (-2.5, 2.9)]
TRACK = [(2.6, 1.55), (3.7, 1.62), (4.9, 1.95), (6.3, 1.75), (7.9, 1.55), (9.4, 1.75), (10.8, 1.35), (11.4, 0.6)]

# and the snail's, along the edge of theirs: it is on its way to the door
SNAIL = [(8.35, 1.86), (7.80, 1.90), (7.20, 1.92), (6.60, 1.95), (6.00, 1.93), (5.45, 1.96), (4.95, 1.94)]

# What is taken, and by whom: name = (x, z, half width, half depth, floor).
# The ground there is level, and made of what the floor says: on "lawn" and
# "grazed" the grass grows on, and nowhere does a flower.
PLOTS = {
    # left of the house
    "cows": (-11.9, 0.55, 1.55, 1.35, "grazed"),
    "patch": (-8.35, 0.95, 1.65, 1.10, "soil"),  # vegetables, and the one who minds them
    "pullers": (-6.45, 1.40, 0.75, 0.40, "trodden"),
    "letterbox": (-5.36, 0.98, 0.22, 0.22, "lawn"),
    "lantern": (-4.86, 1.18, 0.28, 0.28, "lawn"),
    "birdtable": (-6.55, -1.35, 0.35, 0.35, "lawn"),
    # right of it
    "tub": (4.90, 0.95, 0.80, 0.62, "wet"),  # under the spout (4.4, 2.945, 0.6 .. 1.0)
    "tent": (7.25, 0.35, 1.05, 0.95, "trodden"),
    "hare": (8.72, 1.62, 0.25, 0.22, "lawn"),
    "car": (9.95, 0.55, 0.85, 0.60, "trodden"),
    "swing": (11.45, 0.35, 0.45, 0.60, "trodden"),
    "apple": (12.75, 1.15, 0.75, 0.70, "lawn"),
    # behind
    "gate": (-7.62, -3.52, 0.85, 0.45, "trodden"),
    "woodpile": (5.9, -2.9, 0.95, 0.40, "lawn"),
}

# What hangs in the cut below the patch, in life size: name = (x, half width,
# from y, down to y). The land keeps its stones and its finds away from them.
ROOTS = {
    "radish_a": (-9.62, 0.30, 0.15, -1.55),
    "radish_b": (-9.02, 0.27, 0.15, -1.45),
    "carrot_a": (-8.40, 0.27, 0.15, -3.25),
    "carrot": (-7.55, 0.36, 0.25, -3.75),  # the big one, that they are pulling at
    "dandelion": (-12.6, 0.20, 0.05, -3.10),
}


def smooth(a, b, x):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def far_from(line, x, z):
    """How far from a line of points."""
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    best = np.full(x.shape, 1e9)
    for (ax, az), (bx, bz) in zip(line[:-1], line[1:]):
        dx, dz = bx - ax, bz - az
        t = np.clip(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0, 1)
        best = np.minimum(best, np.hypot(x - ax - t * dx, z - az - t * dz))
    return best


def from_house(x, z):
    return np.hypot(np.maximum(np.abs(x) - 2.76, 0), np.maximum(-2.4 - np.asarray(z, float), 0))


def in_plot(x, z, names=None, grow=0.0):
    """0 outside every plot, 1 well inside one."""
    k = np.zeros(np.broadcast(np.asarray(x, float), np.asarray(z, float)).shape)
    for n, (px, pz, a, b, _) in PLOTS.items():
        if names is None or n in names:
            q = np.hypot((x - px) / (a + grow), (z - pz) / (b + grow))
            k = np.maximum(k, smooth(1.12, 0.88, q))
    return k


def height(x, z):
    """The ground. 0 by the house; a hand's breadth up and down further out; it
    climbs a little toward the hedge."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    roll = 0.10 * np.sin(0.55 * x + 1.1) * np.cos(0.5 * z + 0.4) + 0.045 * np.sin(1.7 * x + 1.3 * z)
    roll = roll * (1 - 0.8 * in_plot(x, z, grow=0.15))
    roll = roll - 0.055 * smooth(0.55, 0.15, far_from(PATH, x, z)) * smooth(-9, -4, z) - 0.035 * smooth(0.45, 0.10, far_from(TRACK, x, z))
    return roll * smooth(0.15, 1.6, from_house(x, z)) + 0.07 * np.maximum(-z - 4.5, 0) + 0.05 * np.maximum(np.abs(x - 0.5) - 12.0, 0)


def wild(x, z):
    """0 on the lawn round the house, 1 out where nobody mows."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    back = smooth(0.4, -3.2, z)  # the yard is narrower further in
    left = -x - (13.7 - 3.9 * back + 0.35 * np.sin(1.9 * z + 0.6))
    right = x - (13.4 - 3.9 * back + 0.35 * np.sin(1.6 * z + 2.0))
    behind = -z - 3.75 + 0.45 * np.sin(0.9 * x)
    d = np.maximum(np.maximum(left, right), behind)
    w = np.clip(d / 1.5, 0, 1)
    gate = smooth(0.75, 0.25, far_from(PATH, x, z)) * smooth(-9.0, -5.0, z)
    return w * (1 - 0.9 * gate)


def trodden(x, z):
    """1 where the grass is worn off, 0 where it is left alone."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    path = smooth(0.50, 0.22, far_from(PATH, x, z)) * smooth(-11, -6, z)
    track = 0.75 * smooth(0.38, 0.12, far_from(TRACK, x, z))
    yard = smooth(0.95, 0.10, from_house(x, z))
    worn = [n for n, p in PLOTS.items() if p[4] in ("soil", "trodden", "wet")]
    return np.maximum(np.maximum(np.maximum(path, track), yard), in_plot(x, z, worn))


def on_land(x, z):
    """Inside the garden and outside the house."""
    x, z = np.asarray(x, float), np.asarray(z, float)
    return (z < FRONT) & ~((x > HOLE[0]) & (x < HOLE[1]) & (z > HOLE[2]))


if __name__ == "__main__":
    import sys

    from PIL import Image, ImageDraw

    k = 40
    X, Z = np.meshgrid(np.arange(-18, 16, 1 / k), np.arange(-15, 2.2, 1 / k))
    w, t, h = wild(X, Z), trodden(X, Z), height(X, Z)
    im = np.stack([90 + 120 * t - 50 * w, 150 - 40 * t - 70 * w, 60 + 50 * t - 30 * w], -1) * (1 + 1.5 * h)[..., None]
    im[~on_land(X, Z)] = (230, 220, 200)
    im = Image.fromarray(np.clip(im, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for n, (x, z, a, b, _) in PLOTS.items():
        d.ellipse([(x - a + 18) * k, (z - b + 15) * k, (x + a + 18) * k, (z + b + 15) * k], outline="white")
        d.text(((x + 18) * k - 3 * len(n), (z + 15) * k - 5), n, fill="white")
    for x in range(-16, 16, 2):
        d.text(((x + 18) * k - 6, 4), str(x), fill="white")
    im.save(sys.argv[1])
