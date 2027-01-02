"""
The right half of the yard: two surfaces of its own, made from numbers.

    python scripts/house/modules/yard_right_tex.py

    yard_check.webp   the napkin that became a tent: blue and cream, thread by
                      thread. One tile is two checks, as many threads as the
                      kit's weave has, so that its relief fits.
    yard_apple.webp   two skins, each once round an apple (u) and from the eye
                      up to the stalk (v): above the ripe one that fell, below
                      the green ones that still hang, whose red cheek is half
                      way round.
"""

import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from textures import OUT, mix, smooth  # noqa: E402


def srgb(h):
    return np.array([int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)])


def put(name, rgb, q=86):
    f = os.path.join(OUT, name + ".webp")
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(f, quality=q, method=6)
    print(f"{name}: {os.path.getsize(f) // 1024} KB, mean {np.clip(rgb, 0, 1).mean(axis=(0, 1)).round(2)}")


def noise(w, h, fx, fy, octaves, seed, gain=0.5):
    """Soft noise that closes on itself both ways, about -1 .. 1."""
    out, amp = np.zeros((h, w)), 1.0
    for o in range(octaves):
        r = np.random.default_rng(seed + o)
        a = r.standard_normal((fy, fx))
        x, y = np.arange(w) / w * fx, np.arange(h) / h * fy
        i, j, u, v = x.astype(int), y.astype(int), x % 1, y % 1
        u, v = (u * u * (3 - 2 * u))[None], (v * v * (3 - 2 * v))[:, None]
        g = lambda jj, ii: a[np.ix_(jj % fy, ii % fx)]
        out += amp * ((g(j, i) * (1 - u) + g(j, i + 1) * u) * (1 - v) + (g(j + 1, i) * (1 - u) + g(j + 1, i + 1) * u) * v)
        fx, fy, amp = fx * 2, fy * 2, amp * gain
    return out * 0.55


# ---------------------------------------------------------------- the napkin

THREADS = 96  # to the tile, each way


def check(n=768):
    r = np.random.default_rng(3)
    t = (np.arange(n) + 0.5) / n * THREADS
    k, q = t.astype(int), t % 1
    dyed = lambda: np.where(np.arange(THREADS) < THREADS // 2, 1.0, 0.0)
    warp, weft = dyed(), dyed()
    blue, cream = srgb("#3a73bd"), srgb("#fbf2dd")
    # no two threads took the dye alike
    fade = lambda: (r.uniform(-0.10, 0.10, THREADS), r.uniform(0.93, 1.03, THREADS))
    (ha, la), (hb, lb) = fade(), fade()
    lift = srgb("#8fb4e0") - blue
    of = lambda d, h, l: ((cream + (blue - cream) * d[:, None]) + lift * (h * d)[:, None]) * l[:, None]
    A, B = of(warp, ha, la), of(weft, hb, lb)
    round_ = np.sqrt(np.clip(1 - (2 * q - 1) ** 2 * 0.92, 0, 1))  # a thread is round: dark toward its sides
    over = (k[:, None] + k[None, :]) % 2 == 0  # plain weave: over one, under one
    along = 0.86 + 0.14 * np.sin(np.pi * q)  # and dips where it goes under
    a = A[k][None, :, :] * (round_[None, :] * along[:, None])[..., None]
    b = B[k][:, None, :] * (round_[:, None] * along[None, :])[..., None]
    rgb = np.where(over[..., None], a, b)
    rgb = 0.80 * rgb + 0.20 * 0.5 * (A[k][None] + B[k][:, None])
    rgb = rgb * (1.07 + 0.03 * noise(n, n, 5, 5, 4, 20))[..., None]
    put("yard_check", rgb, 82)


# ---------------------------------------------------------------- the skins


def dots(w, h, n, size, seed, more_below=0.0):
    """Small pale pores: how much of one is at every place."""
    r = np.random.default_rng(seed)
    out = np.zeros((h, w))
    for _ in range(n):
        v = r.random() ** (1 + more_below)  # 0 is the eye
        wide = max(0.25, np.sin(np.pi * np.clip(v, 0.03, 0.97)))  # toward the ends a round skin is narrow
        x, y, a = r.random() * w, (1 - v) * (h - 1), size * r.uniform(0.6, 1.3)
        rx, ry = a / wide, a
        i, j = np.arange(int(x - 3 * rx), int(x + 3 * rx) + 1), np.arange(max(0, int(y - 3 * ry)), min(h, int(y + 3 * ry) + 1))
        k = np.exp(-(((i - x) / rx) ** 2)[None] - (((j - y) / ry) ** 2)[:, None]) * r.uniform(0.5, 1)
        out[np.ix_(j, i % w)] = np.maximum(out[np.ix_(j, i % w)], k)
    return out


def apple(w=1024, h=512):
    u, v = np.meshgrid((np.arange(w) + 0.5) / w, 1 - (np.arange(h) + 0.5) / h)  # v: 0 the eye, 1 the stalk
    # ripe: yellow, green round the stalk, and red flames from one end to the other
    base = mix(srgb("#d9c04a"), srgb("#b9bd4c"), smooth(-0.3, 0.9, noise(w, h, 4, 3, 4, 30)))
    base = mix(base, srgb("#a6a94a"), (0.7 * smooth(0.80, 0.98, v)))
    flame = 0.42 * noise(w, h, 52, 2, 3, 40) + 0.62 * noise(w, h, 128, 3, 3, 50) + 0.30 * noise(w, h, 9, 2, 3, 60)
    sunny = 0.5 + 0.5 * np.cos(2 * np.pi * (u - 0.30)) + 0.25 * noise(w, h, 5, 3, 3, 70)
    where = smooth(0.02, 0.22, v) * (1 - smooth(0.84, 0.99, v) * 0.75)
    wash = smooth(0.15, 1.15, sunny) * where
    red = smooth(0.18, 0.62, flame + 0.55 * sunny - 0.22) * where
    rgb = mix(base, srgb("#dd7a3c"), (0.72 * wash))
    rgb = mix(rgb, srgb("#c8402a"), (0.62 * wash * smooth(0.5, 1.2, sunny)))
    rgb = mix(rgb, srgb("#a81d1b"), (0.88 * red))
    rust = smooth(0.90, 0.995, v + 0.05 * noise(w, h, 40, 6, 3, 80))
    rgb = mix(rgb, srgb("#9a7a45"), (0.85 * rust))
    rgb = mix(rgb, srgb("#f0dc9a"), (0.62 * dots(w, h, 620, 1.9, 5, 0.5)))
    rgb = rgb * (1 + 0.05 * noise(w, h, 24, 14, 3, 90))[..., None]
    # green: everything still to come
    raw = mix(srgb("#a9bb4f"), srgb("#8eab42"), smooth(-0.6, 0.8, noise(w, h, 5, 3, 4, 130)))
    raw = mix(raw, srgb("#c3c866"), (0.45 * smooth(0.1, 0.9, noise(w, h, 38, 2, 3, 140))))
    raw = mix(raw, srgb("#7f9a3d"), (0.6 * smooth(0.86, 1.0, v)))
    # and a blush where the sun has been, half way round: yellow first, then red, and redder in streaks
    blush = np.exp(-(((u - 0.5) / 0.20) ** 2) - ((v - 0.63) / 0.30) ** 2) * (1 + 0.45 * noise(w, h, 9, 3, 3, 150))
    streak = (0.60 * noise(w, h, 46, 2, 3, 160) + 0.45 * noise(w, h, 120, 3, 2, 170)) * smooth(0.0, 0.20, blush)
    raw = mix(raw, srgb("#d6bd55"), 0.75 * smooth(0.02, 0.60, blush))
    raw = mix(raw, srgb("#dc7350"), 0.80 * smooth(0.20, 1.05, blush + 0.10 * streak))
    raw = mix(raw, srgb("#c23a2f"), 0.70 * smooth(0.25, 1.15, 1.1 * blush + 0.55 * streak))
    raw = mix(raw, srgb("#e9ecc0"), (0.60 * dots(w, h, 420, 2.3, 6, 0.3)))
    put("yard_apple", np.vstack([rgb, raw]), 84)


if __name__ == "__main__":
    for f in sys.argv[1:] or ("check", "apple"):
        globals()[f]()
