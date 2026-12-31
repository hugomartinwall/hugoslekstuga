"""
The ground, for scripts that build on it: the same heights the game walks
on and draws (lib/dyning/land/survey.ts, groundAt), to the millimetre.

    from ground import ground, slope
    y = ground(x, z)            metres; numbers or numpy arrays

The heights come from scripts/dyning/land-dump.ts. They are kept in
$DYNING_LAND (default: a folder beside the system's temporary files) and
written again whenever content/grading.ts is newer than they are, so after
moving earth one only has to run one's own script again.
"""
import os
import subprocess
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
KEPT = os.environ.get("DYNING_LAND") or os.path.join(tempfile.gettempdir(), "dyning-land")
N = 1024
SIZE = 3072.0
CELL = SIZE / N

_h = None


def _load():
    global _h
    if _h is not None:
        return _h
    path = os.path.join(KEPT, "land.f32")
    made_of = [os.path.join(REPO, "lib/dyning", p) for p in ("content/grading.ts", "land/grading.ts", "land/survey.ts")]
    if not os.path.exists(path) or any(os.path.getmtime(p) > os.path.getmtime(path) for p in made_of):
        subprocess.run(["npx", "tsx", "scripts/dyning/land-dump.ts", KEPT], cwd=REPO, check=True, stdout=subprocess.DEVNULL)
    _h = np.fromfile(path, dtype=np.float32).reshape(N, N).astype(np.float64)
    return _h


def _spline(f):
    g = 1.0 - f
    return np.stack([g * g * g / 6, (4 - 6 * f * f + 3 * f * f * f) / 6, (4 - 6 * g * g + 3 * g * g * g) / 6, f * f * f / 6])


def ground(x, z):
    """How high the ground is at (x, z), m."""
    h = _load()
    one = np.isscalar(x) and np.isscalar(z)
    x, z = np.broadcast_arrays(np.asarray(x, float), np.asarray(z, float))
    u = np.clip((x + SIZE / 2) / CELL - 0.5, 1, N - 3)
    v = np.clip((z + SIZE / 2) / CELL - 0.5, 1, N - 3)
    i = np.floor(u).astype(int)
    j = np.floor(v).astype(int)
    wx = _spline(u - i)
    wz = _spline(v - j)
    y = np.zeros(x.shape)
    for b in range(4):
        for a in range(4):
            y += wz[b] * wx[a] * h[j - 1 + b, i - 1 + a]
    return float(y) if one else y


def slope(x, z, e=1.5):
    """Rise over run at (x, z), along x and along z."""
    return (ground(np.add(x, e), z) - ground(np.subtract(x, e), z)) / (2 * e), (ground(x, np.add(z, e)) - ground(x, np.subtract(z, e))) / (2 * e)


if __name__ == "__main__":
    for q in ((0, -60), (100, -140), (85, -212), (121, -339), (-494, -4)):
        print(q, round(ground(*q), 3))
