"""The foam the page arrives under: a sheet of white with lace along its edge.

    python wash.py [OUT.ts]

Foam that is being drawn off a beach goes in a certain order: small round
holes, then bigger ones, then a net, then threads. Here that is one drawing.
Every hole is a cell between points strewn at random, close together by the
sheet and far apart away from it, and what is left between two cells gets
thinner with the distance.
Needs numpy, scipy and contourpy; nothing in the site's own build runs it.
"""
import sys
from pathlib import Path

import numpy as np
from contourpy import contour_generator
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

W, H = 1600, 760  # the lace; the sheet below it is a plain rectangle
OVER = 80  # drawn past the edges by this much, so that what is cut off is cut straight
STEP = 4


def noise(rng, shape, size):
    return (lambda a: (a - a.mean()) / a.std())(gaussian_filter(rng.standard_normal(shape), size, mode="wrap"))


def lace(seed, far, thick):
    """far: how high the last threads reach, 0..1 of H. thick: how much foam there is."""
    rng = np.random.default_rng(seed)
    xs, ys = np.meshgrid(np.arange(-OVER, W + OVER + 1, STEP, float), np.arange(0, H + OVER + 1, STEP, float))
    # The edge goes in and out like a tide line.
    lobes = noise(rng, xs.shape, 46) * 0.10 + noise(rng, xs.shape, 17) * 0.035
    up = (H - ys) / (H * far)
    k = np.clip(up - 0.2 + lobes, 0, 1.4)  # 0 at the sheet, 1 where the last thread ends

    # Points, thinner and thinner upwards.
    pts = []
    for _ in range(9000):
        x, u = rng.uniform(-OVER, W + OVER), rng.uniform(0, 1.5)
        gap = 15 + 74 * min(u, 1.1) ** 1.2
        y = H - u * H * far
        if all((x - a) ** 2 + (y - b) ** 2 > gap**2 for a, b in pts):
            pts.append((x, y))
    tree = cKDTree(np.array(pts))
    warp = np.stack([noise(rng, xs.shape, 9), noise(rng, xs.shape, 9)], -1) * 5
    d, _ = tree.query(np.stack([xs, ys], -1) + warp, k=3)
    wall = d[..., 1] - d[..., 0]  # 0 on the line between two cells
    knot = d[..., 2] - d[..., 0]  # 0 where three meet: foam gathers there
    size = 15 + 74 * np.minimum(k, 1.1) ** 1.2
    # How wide the foam between two holes is, against the size of the holes.
    width = thick * np.clip(1.25 - 1.18 * k, 0, 2) ** 1.5 * (1 + 0.35 * noise(rng, xs.shape, 12))
    f = width - (0.72 * wall + 0.28 * knot) / size
    f += np.clip((0.045 - k) * 30, 0, 9) + np.clip((0.05 - up) * 90, 0, 9)
    f = gaussian_filter(f, 1.0)
    f[-1, :] = 9
    return f


def path(f):
    """The outline as one even-odd path of soft curves, in whole units."""
    f = np.pad(f, 1, constant_values=-9.0)
    out = []
    for line in contour_generator(z=f, line_type="Separate").lines(0.0):
        q = (np.asarray(line) - 1) * STEP - [OVER, 0]
        n = len(q)
        area = abs(np.sum(q[:-1, 0] * q[1:, 1] - q[1:, 0] * q[:-1, 1])) / 2
        if area < 90:
            continue
        # Fewer points where it hardly bends, and curves through the middles of what is left.
        keep = simplify(q[:-1], 2.2 if n > 30 else 1.4)
        if len(keep) < 3:
            continue
        mid = (keep + np.roll(keep, -1, 0)) / 2
        i = np.rint
        s = "M%d %d" % tuple(i(mid[-1]))
        at = i(mid[-1])
        for a, b in zip(keep, mid):
            ca, cb = i(a) - at, i(b) - at
            s += "q%d %d %d %d" % (*ca, *cb)
            at = i(b)
        out.append(s.replace(" -", "-") + "z")
    return "".join(out)


def simplify(q, tol):
    """Douglas and Peucker, on a ring cut at its two farthest points."""
    far = int(np.argmax(np.hypot(*(q - q[0]).T)))
    a, b = q[: far + 1], np.concatenate([q[far:], q[:1]])

    def cut(s):
        if len(s) < 3:
            return s[:1]
        d = s[-1] - s[0]
        length = np.hypot(*d) or 1
        off = np.abs(d[0] * (s - s[0])[:, 1] - d[1] * (s - s[0])[:, 0]) / length if length > 1e-9 else np.hypot(*(s - s[0]).T)
        m = int(np.argmax(off))
        return s[:1] if off[m] < tol else np.concatenate([cut(s[: m + 1]), cut(s[m:])])

    return np.concatenate([cut(a), cut(b)])


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "lib/dyning/ui/wash-shape.ts"
    drawn = path(lace(11, 0.92, 0.46))
    out.write_text(
        "/** Drawn by scripts/dyning/wash.py: the lace along the edge of a sheet of foam, %d by %d, the sheet itself below. */\n" % (W, H)
        + 'export const LACE = { w: %d, h: %d, d: "%s" } as const;\n' % (W, H, drawn)
    )
    print(out, len(drawn))


main()
