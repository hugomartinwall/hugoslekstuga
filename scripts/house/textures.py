"""
The house's surfaces, made from numbers.

Every tileable texture on the site's 3D house is generated here with numpy:
no downloads, no photographs, nothing to credit. Run once:

    python scripts/house/textures.py            # all of them
    python scripts/house/textures.py wood snow  # just these

Each surface writes two files to public/house/tex/:

    <name>_c.webp   albedo multiplier (sRGB). Neutral ones average ~0.8 so a
                    tint can push them either way.
    <name>_n.webp   R,G = tangent-space normal xy, B = roughness

One tile covers TILE metres (see SURFACES at the bottom, mirrored in kit.py).
"""

import os
import sys

import numpy as np
from PIL import Image

OUT = os.path.join(os.path.dirname(__file__), "..", "..", "public", "house", "tex")
N = 1024


# ---------------------------------------------------------------- noise


def _fade(t):
    return t * t * t * (t * (t * 6 - 15) + 10)


def perlin(n, fx, fy, seed):
    """Tileable gradient noise, fx by fy cells over the tile, roughly -1..1."""
    rng = np.random.default_rng(seed)
    ang = rng.random((fy, fx)) * 2 * np.pi
    gx, gy = np.cos(ang), np.sin(ang)
    x = np.arange(n) / n * fx
    y = np.arange(n) / n * fy
    xi, yi = x.astype(int), y.astype(int)
    xf, yf = x - xi, y - yi
    u, v = _fade(xf)[None, :], _fade(yf)[:, None]
    x0, x1 = xi % fx, (xi + 1) % fx
    y0, y1 = yi % fy, (yi + 1) % fy

    def g(iy, ix, dx, dy):
        return gx[np.ix_(iy, ix)] * dx[None, :] + gy[np.ix_(iy, ix)] * dy[:, None]

    a = g(y0, x0, xf, yf)
    b = g(y0, x1, xf - 1, yf)
    c = g(y1, x0, xf, yf - 1)
    d = g(y1, x1, xf - 1, yf - 1)
    return (a * (1 - u) + b * u) * (1 - v) + (c * (1 - u) + d * u) * v * 1.0


def fbm(n, fx, fy, octaves, seed, gain=0.5):
    out = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        f = 2**o
        if fx * f > n // 2 or fy * f > n // 2:
            break
        out += amp * perlin(n, fx * f, fy * f, seed + o * 17)
        tot += amp
        amp *= gain
    return out / tot * 1.6


def worley(n, cells, seed, k=2, stretch=(1, 1)):
    """Tileable cellular noise: the k nearest distances, in cell units."""
    rng = np.random.default_rng(seed)
    cx, cy = cells * stretch[0], cells * stretch[1]
    px = rng.random((cy, cx))
    py = rng.random((cy, cx))
    x = np.arange(n) / n * cx
    y = np.arange(n) / n * cy
    X, Y = np.meshgrid(x, y)
    xi, yi = X.astype(int), Y.astype(int)
    ds = []
    ids = []
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            jx, jy = (xi + ox) % cx, (yi + oy) % cy
            dx = xi + ox + px[jy, jx] - X
            dy = yi + oy + py[jy, jx] - Y
            ds.append(np.sqrt(dx * dx + dy * dy))
            ids.append(jy * cx + jx)
    ds = np.stack(ds)
    ids = np.stack(ids)
    order = np.argsort(ds, axis=0)
    d = np.take_along_axis(ds, order[:k], axis=0)
    i = np.take_along_axis(ids, order[:1], axis=0)[0]
    return d, i


def hash_id(i, seed):
    rng = np.random.default_rng(seed)
    table = rng.random(i.max() + 1)
    return table[i]


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, r):
    """Wrapping gaussian blur by FFT."""
    n = a.shape[0]
    f = np.fft.fftfreq(n)
    g = np.exp(-2 * (np.pi * r) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


# ---------------------------------------------------------------- output


def normal_from(h, strength):
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    # v runs up in the engine, rows run down here
    nx, ny, nz = -dx, dy, np.ones_like(h)
    l = np.sqrt(nx**2 + ny**2 + nz**2)
    return nx / l, ny / l


def save(name, rgb, h, rough, strength, size=N, q=84):
    os.makedirs(OUT, exist_ok=True)
    rgb = np.clip(rgb, 0, 1)
    c = Image.fromarray((rgb * 255 + 0.5).astype(np.uint8), "RGB")
    nx, ny = normal_from(h, strength)
    nr = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, np.clip(rough, 0, 1)], -1)
    m = Image.fromarray((nr * 255 + 0.5).astype(np.uint8), "RGB")
    if size != N:
        c = c.resize((size, size), Image.LANCZOS)
        m = m.resize((size, size), Image.LANCZOS)
    c.save(os.path.join(OUT, f"{name}_c.webp"), quality=q, method=6)
    m.save(os.path.join(OUT, f"{name}_n.webp"), quality=q + 4, method=6)
    a = os.path.getsize(os.path.join(OUT, f"{name}_c.webp")) // 1024
    b = os.path.getsize(os.path.join(OUT, f"{name}_n.webp")) // 1024
    print(f"{name}: {a} + {b} KB, mean {rgb.mean(axis=(0, 1)).round(2)}")


def mix(a, b, t):
    t = t[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


# ---------------------------------------------------------------- surfaces


def _grain(seed, knots=5, rings=13):
    """Wood grain running along v. Returns ring pattern, fibres, knot mask."""
    U = np.arange(N)[None, :] / N
    V = np.arange(N)[:, None] / N
    warp = fbm(N, 2, 1, 3, seed) * 0.10 + fbm(N, 6, 2, 2, seed + 5) * 0.018
    rng = np.random.default_rng(seed + 99)
    kmask = np.zeros((N, N))
    for _ in range(knots):
        ku, kv, kr = rng.random(), rng.random(), rng.uniform(0.007, 0.015)
        du = (U - ku + 0.5) % 1 - 0.5
        dv = (V - kv + 0.5) % 1 - 0.5
        d = np.sqrt((du / kr) ** 2 + (dv / (kr * 2.0)) ** 2)
        warp = warp + np.sign(du + 1e-9) * 0.03 * np.exp(-((du / 0.05) ** 2) - (dv / 0.12) ** 2)
        kmask = np.maximum(kmask, smooth(1.25, 0.75, d))
    phase = (U + warp) * rings
    f = phase - np.floor(phase)
    ring = smooth(0.0, 0.72, f) * (1 - smooth(0.90, 1.0, f))
    fibre = perlin(N, 256, 5, seed + 3) * 0.6 + perlin(N, 400, 9, seed + 4) * 0.5
    return ring, fibre, kmask


def wood():
    """Pale pine: floors, studs, furniture. Grain along v."""
    ring, fibre, k = _grain(11)
    tone = fbm(N, 3, 1, 3, 40)
    light, dark = (0.90, 0.74, 0.53), (0.71, 0.48, 0.28)
    rgb = mix(light, dark, np.clip(0.16 + ring * 0.40 + fibre * 0.14 + tone * 0.16, 0, 1))
    rgb = mix(rgb, (0.34, 0.19, 0.10), k * 0.85)
    h = -ring * 0.35 + fibre * 0.45 - k * 0.2
    save("wood", rgb, h, 0.52 + ring * 0.12 + fibre * 0.06, 1.3)


def boards():
    """Grey-white painted or weathered wood, to be tinted. Grain along v."""
    ring, fibre, k = _grain(23, knots=3, rings=10)
    streak = fbm(N, 24, 1, 3, 60)
    blot = fbm(N, 3, 3, 4, 61)
    v = 0.80 - ring * 0.07 + fibre * 0.055 + streak * 0.06 + blot * 0.07 - k * 0.16
    crack = smooth(0.42, 0.62, perlin(N, 90, 3, 62) + 0.25 * perlin(N, 9, 9, 63))
    v = v - crack * 0.20
    rgb = np.stack([v, v * 0.992, v * 0.975], -1)
    h = -ring * 0.30 + fibre * 0.55 - crack * 0.9 - k * 0.3
    save("boards", rgb, h, 0.80 + blot * 0.06 - crack * 0.05, 1.6)


def gloss():
    """Brushed oil paint: trims, doors, toys. Nearly smooth."""
    brush = perlin(N, 140, 4, 70) * 0.5 + perlin(N, 60, 3, 71) * 0.5
    blot = fbm(N, 4, 4, 4, 72)
    v = 0.86 + blot * 0.035 + brush * 0.018
    rgb = np.stack([v, v, v * 0.99], -1)
    save("gloss", rgb, brush * 0.5 + blot * 0.4, 0.36 + blot * 0.08 + brush * 0.05, 0.7, 512)


def plaster():
    """Hand-trowelled lime wall."""
    big = fbm(N, 3, 3, 5, 80)
    fine = fbm(N, 40, 40, 3, 81)
    v = 0.84 + big * 0.07 + fine * 0.02
    rgb = np.stack([v, v * 0.99, v * 0.965], -1)
    save("plaster", rgb, big * 2.2 + fine * 0.35, 0.86 + fine * 0.05, 1.6)


def snow():
    """Fine-grained snow: almost white, soft lumps, a sparkle in roughness."""
    lump = fbm(N, 6, 6, 5, 90)
    grain = fbm(N, 180, 180, 2, 91)
    v = 0.93 + lump * 0.03 + grain * 0.025
    rgb = np.stack([v * 0.985, v * 0.995, np.clip(v * 1.02, 0, 1)], -1)
    d, i = worley(N, 120, 92)
    glint = (hash_id(i, 93) > 0.93) * smooth(0.35, 0.05, d[0])
    save("snow", rgb, lump * 1.6 + grain * 0.5, 0.86 - glint * 0.7, 1.3)


def earth():
    """Packed soil with small stones pressed into it."""
    big = fbm(N, 3, 5, 5, 100)
    fine = fbm(N, 60, 60, 3, 101)
    d, i = worley(N, 22, 102)
    keep = hash_id(i, 103) > 0.62
    size = 0.26 + 0.2 * hash_id(i, 104)
    stone = np.where(keep, smooth(size, size - 0.10, d[0] + fine * 0.05), 0)
    tone = hash_id(i, 105)
    soil = mix((0.42, 0.29, 0.20), (0.24, 0.155, 0.105), np.clip(0.5 + big * 0.7 + fine * 0.35, 0, 1))
    rock = mix((0.52, 0.49, 0.45), (0.36, 0.34, 0.33), np.clip(tone + fine * 0.3, 0, 1))
    rgb = soil * (1 - stone[..., None]) + rock * stone[..., None]
    h = big * 1.4 + fine * 0.7 + stone * 1.1 * np.sqrt(np.clip(1 - (d[0] / 0.5) ** 2, 0, 1))
    save("earth", rgb, h, 0.93 - stone * 0.15, 2.4)


def stone():
    """Granite: foundation blocks and steps."""
    big = fbm(N, 4, 4, 5, 110)
    d, i = worley(N, 90, 111)
    fleck = hash_id(i, 112)
    v = 0.72 + big * 0.10 + (fleck - 0.5) * 0.24
    rgb = np.stack([v * 1.0, v * 0.985, v * 0.97], -1)
    rgb = mix(rgb, (0.30, 0.30, 0.32), (fleck > 0.90) * 0.7)
    rgb = mix(rgb, (0.86, 0.72, 0.66), ((fleck > 0.70) & (fleck < 0.78)) * 0.45)
    save("stone", rgb, big * 1.6 + fleck * 0.25, 0.74 + big * 0.1, 1.9)


def brick():
    """Running-bond brick, 8 courses by 4 to the tile (0.96 m)."""
    U = np.arange(N)[None, :] / N
    V = np.arange(N)[:, None] / N
    wob = fbm(N, 8, 8, 3, 120) * 0.004
    rows, cols = 12, 4
    r = (V + wob) * rows
    ri = np.floor(r).astype(int)
    rf = r - ri
    c = (U + wob) * cols + (ri % 2) * 0.5
    ci = np.floor(c).astype(int)
    cf = c - ci
    jx, jy = 0.030, 0.085
    edge = np.minimum(np.minimum(cf, 1 - cf) / jx, np.minimum(rf, 1 - rf) / jy)
    chip = fbm(N, 40, 40, 3, 121)
    face = smooth(0.65, 1.25, edge + chip * 0.30)
    rng = np.random.default_rng(122)
    tab = rng.random((rows, cols, 3))
    t = tab[ri % rows, ci % cols]
    fine = fbm(N, 70, 70, 2, 123)
    big = fbm(N, 3, 3, 4, 124)
    base = mix((0.62, 0.30, 0.21), (0.40, 0.19, 0.15), np.clip(t[..., 0] + fine * 0.35, 0, 1))
    base = mix(base, (0.74, 0.47, 0.33), (t[..., 1] > 0.80) * 0.55)
    base = base * (0.96 + big * 0.12)[..., None]
    mortar = mix((0.66, 0.61, 0.55), (0.50, 0.46, 0.42), np.clip(0.5 + chip, 0, 1))
    rgb = mortar * (1 - face[..., None]) + base * face[..., None]
    h = face * (2.6 + t[..., 2] * 0.8) + chip * 0.6 + fine * 0.3
    save("brick", rgb, h, 0.88 - face * 0.04, 2.2)


def weave():
    """Plain cloth: curtains, rugs, the armchair, canvas."""
    U = np.arange(N)[None, :] / N
    V = np.arange(N)[:, None] / N
    k = 96
    a = np.sin(U * k * 2 * np.pi)
    b = np.sin(V * k * 2 * np.pi)
    over = np.sign(np.sin(U * k * np.pi + 0.5 * np.pi) * np.sin(V * k * np.pi + 0.5 * np.pi))
    warp = np.where(over > 0, np.abs(np.cos(U * k * np.pi)), np.abs(np.cos(V * k * np.pi)))
    slub = perlin(N, 6, 128, 130) * 0.5 + perlin(N, 128, 6, 131) * 0.5
    blot = fbm(N, 4, 4, 4, 132)
    v = 0.72 + warp * 0.16 + slub * 0.09 + blot * 0.05 + (a * b) * 0.02
    rgb = np.stack([v, v, v], -1)
    save("weave", rgb, warp * 1.1 + slub * 0.8, 0.92 - warp * 0.05, 1.8)


def metal():
    """Used iron and brass: scratches, faint blotches."""
    s = perlin(N, 6, 300, 140) * 0.4 + perlin(N, 260, 8, 141) * 0.4
    blot = fbm(N, 5, 5, 5, 142)
    v = 0.80 + s * 0.06 + blot * 0.09
    rgb = np.stack([v, v, v], -1)
    save("metal", rgb, s * 0.5 + blot * 0.5, 0.34 + blot * 0.16 + s * 0.08, 0.8, 512)


def foam():
    """Sea foam, used by the wave shader rather than by a material.
    R = lace, G = streaks, B = fine bubbles, stored in foam_c."""
    warp1 = fbm(N, 5, 5, 4, 150)
    lace = np.zeros((N, N))
    for c, amp, seed in ((9, 1.0, 151), (18, 0.75, 152), (36, 0.5, 153)):
        d, _ = worley(N, c, seed)
        ridge = 1 - smooth(0.02, 0.24, d[1] - d[0])
        lace = np.maximum(lace, ridge * amp * np.clip(0.75 + warp1 * 0.8, 0, 1))
    d, _ = worley(N, 80, 154)
    bub = 1 - smooth(0.10, 0.42, d[1] - d[0])
    streak = fbm(N, 48, 3, 4, 155) * 0.5 + 0.5
    rgb = np.stack([np.clip(lace, 0, 1), np.clip(streak, 0, 1), bub], -1)
    Image.fromarray((np.clip(rgb, 0, 1) * 255).astype(np.uint8), "RGB").resize(
        (512, 512), Image.LANCZOS
    ).save(os.path.join(OUT, "foam.webp"), quality=88, method=6)
    print("foam")


def ripple():
    """Small waves on water: R,G = normal, B = height."""
    n = 512
    f = np.fft.fftfreq(n) * n
    kx, ky = np.meshgrid(f, f)
    k = np.hypot(kx, ky)
    rng = np.random.default_rng(160)
    ang = np.arctan2(ky, kx)
    # a wind sea: mostly long crests across the flow, thinning with frequency
    amp = np.where((k > 1.5) & (k < 90), np.exp(-((k - 5) / 26) ** 2) / np.maximum(k, 1) ** 1.25, 0)
    amp = amp * (0.25 + np.abs(np.sin(ang)) ** 1.5)
    h = np.real(np.fft.ifft2(amp * np.exp(2j * np.pi * rng.random((n, n)))))
    h = h / h.std()
    h = h - 0.25 * np.abs(h)  # flat troughs, sharper crests
    nx, ny = normal_from(h, 1.5)
    img = np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, np.clip(h * 0.16 + 0.5, 0, 1)], -1)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "ripple.webp"), quality=90, method=6)
    print("ripple", img.std(axis=(0, 1)).round(3))


# Metres one tile covers. kit.py and the engine read the same numbers.
SURFACES = {
    "wood": wood,
    "boards": boards,
    "gloss": gloss,
    "plaster": plaster,
    "snow": snow,
    "earth": earth,
    "stone": stone,
    "brick": brick,
    "weave": weave,
    "metal": metal,
    "foam": foam,
    "ripple": ripple,
}

if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    for n in sys.argv[1:] or SURFACES:
        SURFACES[n]()
