"""
The attic's own surfaces and pictures (used by modules/attic.py).

    python scripts/house/modules/attic_art.py            # all of them
    python scripts/house/modules/attic_art.py wood       # just this one

    attic_wood.webp, attic_wood_n.webp   spruce, three weeks out of the sawmill
    attic_papers.webp                    one sheet with everything that is printed:
                                         five wallpapers, the plan, labels, end grain
    attic_sign.webp                      the painted planks of NEXT ROOM, and the crate's plate

The papers and the sign are drawn on a canvas, in attic_papers.html and
attic_sign.html beside this file, and photographed with Playwright, which is
not one of the site's dependencies (poster.mjs says how to get it). The
lettering is Inter and Caladea, from the machine. Where each picture sits on
the sheet is said in attic.py (WALLPAPERS and the lines below it).
"""

import os
import subprocess
import sys
import tempfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
from textures import blur, fbm, normal_from, smooth  # noqa: E402

ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
OUT = os.environ.get("ATTIC_ART_OUT") or os.path.join(ROOT, "public", "house", "tex")


def picture(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB")


def keep(img, name, q):
    path = os.path.join(OUT, name)
    img.save(path, quality=q, method=6)
    print(f"{name}  {os.path.getsize(path) // 1024} KB")


# ---------------------------------------------------------------- the timber


def wood(n=2048):
    """One tile is 0.55 x 1.1 m, the grain along v.

    A saw cuts the rings of a log with a plane that comes nearer the heart and
    leaves it again, which draws the long arches of a flat-sawn board. Between
    two arches the rings stand upright and close. Knots push the rings aside.
    """
    rng = np.random.default_rng(11)
    w, h = 0.55, 1.1
    x, y = np.meshgrid((np.arange(n) + 0.5) / n * w, (np.arange(n) + 0.5) / n * h)
    # the slow wander of the grain
    x = x + 0.0085 * fbm(n, 3, 2, 3, 5) + 0.0016 * fbm(n, 9, 5, 2, 6)

    # how far every point lies from the nearest heart
    hearts = [(0.055, 0.4, 0.0), (0.205, 2.7, 0.0021), (0.330, 4.4, 0.0043), (0.462, 1.6, 0.0009)]
    r, best = np.zeros((n, n)), np.full((n, n), 9.0)
    for at, ph, more in hearts:
        for k in (-1, 0, 1):
            d = np.abs(x - at - k * w)
            rng.uniform(0, 6.28), rng.uniform(0.6, 1)  # keeps the draw below in step
            depth = 0.021 + 0.019 * np.cos(2 * np.pi * y / h + ph) + 0.0045 * np.cos(4 * np.pi * y / h + 2.3 * ph)
            near = d < best
            best = np.where(near, d, best)
            r = np.where(near, np.sqrt(d**2 + np.maximum(depth, 0.0005) ** 2) + more, r)
    r = blur(r, 5) + 0.0007 * fbm(n, 14, 3, 3, 9)

    knots = [(0.120, 0.21, 0.0105), (0.283, 0.68, 0.0085), (0.405, 0.33, 0.0120), (0.510, 0.86, 0.0060), (0.022, 0.93, 0.0072), (0.350, 0.985, 0.0045)]
    dark, ringk, halo = np.zeros((n, n)), np.zeros((n, n)), np.zeros((n, n))
    for kx, ky, kr in knots:
        dx = (x - kx + w / 2) % w - w / 2
        dy = (y - ky + h / 2) % h - h / 2
        q = np.sqrt((dx / kr) ** 2 + (dy / (kr * 1.35)) ** 2)
        r += 0.85 * kr * np.exp(-((dx / (kr * 1.9)) ** 2) - (dy / (kr * 4.2)) ** 2)
        e = q + 0.10 * np.sin(np.arctan2(dy, dx) * 3 + ky * 40)
        inside = 1 - smooth(0.90, 1.02, e)
        dark = np.maximum(dark, inside)
        ringk = np.maximum(ringk, inside * (0.5 + 0.5 * np.sin(e * 17 + 1)) * 0.55 + inside * smooth(0.62, 0.98, e) * 0.9)
        halo = np.maximum(halo, np.exp(-np.maximum(q - 1, 0) * 1.6) * (1 - inside))

    # a ring is 3.6 mm on average, with good years and bad ones: it darkens
    # slowly through the summer and ends sharply
    wob = np.interp(r, np.linspace(-0.01, 0.12, 60), np.cumsum(rng.uniform(0.45, 1.55, 60)) * (0.13 / 60) - 0.01)
    ph = wob / 0.0036
    f, year = ph - np.floor(ph), np.floor(ph).astype(int)
    strength = rng.uniform(0.45, 1.0, 400)[np.clip(year + 50, 0, 399)]
    late = blur(smooth(0.35, 0.93, f) ** 1.7 * (1 - smooth(0.955, 1.0, f)) * strength, 0.8)
    fibre = fbm(n, 340, 7, 2, 21) * 0.5 + fbm(n, 130, 4, 2, 23) * 0.5
    pores = smooth(0.45, 0.9, fbm(n, 480, 26, 1, 31))
    warmth = smooth(-0.5, 0.7, fbm(n, 4, 2, 3, 41))[..., None]  # heartwood is a shade warmer

    pale, warm, line = np.array((0.972, 0.905, 0.775)), np.array((0.955, 0.858, 0.690)), np.array((0.815, 0.610, 0.385))
    c = pale * (1 - warmth) + warm * warmth
    c = c * (1 - (late * 0.78)[..., None]) + line * (late * 0.78)[..., None]
    c = c * (1 + 0.030 * fibre[..., None]) * (1 - 0.05 * pores[..., None])
    c = c * (1 - halo[..., None] * 0.30) + np.array((0.80, 0.56, 0.33)) * halo[..., None] * 0.30
    knot = np.array((0.60, 0.385, 0.215)) * (1 - ringk[..., None]) + np.array((0.33, 0.175, 0.090)) * ringk[..., None]
    c = c * (1 - dark[..., None]) + knot * dark[..., None]

    nx, ny = normal_from(late * 0.9 + fibre * 0.32 - pores * 0.25 + dark * 0.6 - ringk * 0.5, 0.16)
    rough = 0.70 - 0.10 * late - 0.22 * dark + 0.04 * fibre
    small = (1024, 1024)
    keep(picture(c).resize(small, Image.LANCZOS), "attic_wood.webp", 84)
    keep(picture(np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, rough], -1)).resize(small, Image.LANCZOS), "attic_wood_n.webp", 80)


# ---------------------------------------------------------------- what is printed and painted


def shoot(page, w, h, query=""):
    """Photograph one of the canvas pages, twice as large as it is needed."""
    js = """
      import { createRequire } from "node:module";
      const { chromium } = createRequire(process.cwd() + "/package.json")("playwright");
      const [url, out, w, h] = process.argv.slice(-4);
      const b = await chromium.launch({ args: ["--allow-file-access-from-files"] });
      const p = await b.newPage({ viewport: { width: +w, height: +h }, deviceScaleFactor: 2 });
      p.on("pageerror", (e) => { console.error(e.message); process.exit(1); });
      await p.goto(url);
      await p.waitForFunction(() => document.title === "ready", null, { timeout: 30000 });
      await p.screenshot({ path: out });
      await b.close();
    """
    with tempfile.TemporaryDirectory() as tmp:
        png = os.path.join(tmp, "page.png")
        url = f"file://{os.path.join(HERE, page)}{query}"
        subprocess.run(["node", "--input-type=module", "-e", js, url, png, str(w), str(h)], cwd=ROOT, check=True)
        img = Image.open(png).convert("RGB").resize((w, h), Image.LANCZOS)
        return np.asarray(img).astype(np.float32) / 255


def on_paper(a, amount, rng):
    """Nothing printed is quite flat: a fine tooth and a slow unevenness."""
    h, w, _ = a.shape
    n = rng.normal(0, 1, (h, w))
    f = np.fft.fftfreq(h)[:, None] ** 2 + np.fft.fftfreq(w)[None, :] ** 2

    def soft(r):
        s = np.real(np.fft.ifft2(np.fft.fft2(n) * np.exp(-2 * (np.pi * r) ** 2 * f)))
        return s / s.std()

    return a * (1 + amount * (soft(0.7) * 0.6 + soft(28) * 1.0))[..., None]


def wool(w, h, n=512):
    """Mineral wool: matted yellow fibre in flat layers, a few burnt grains."""
    x = np.arange(n)

    def swayed(a, k):
        return np.stack([np.roll(a[:, i], int(round(k * n / 3 * np.sin(2 * np.pi * i / n)))) for i in x], 1)

    layers = fbm(n, 5, 46, 3, 61) * 0.6 + fbm(n, 9, 90, 2, 67) * 0.5
    fibre = swayed(fbm(n, 22, 150, 1, 71), 0.10) + swayed(fbm(n, 30, 130, 1, 73), -0.12)
    v = 0.5 + 0.30 * layers + 0.16 * fibre + 0.26 * fbm(n, 7, 9, 3, 79)
    t = np.clip((v - 0.02) / 0.96, 0, 1)[..., None]
    dark, mid, light = np.array((0.66, 0.50, 0.20)), np.array((0.90, 0.78, 0.42)), np.array((0.995, 0.94, 0.68))
    c = np.where(t < 0.5, dark + (mid - dark) * t * 2, mid + (light - mid) * (t - 0.5) * 2)
    c = c * (1 - 0.45 * smooth(0.62, 0.80, fbm(n, 128, 128, 1, 83))[..., None])
    return np.asarray(picture(c).resize((w, h), Image.LANCZOS)).astype(np.float32) / 255


def papers():
    a = on_paper(shoot("attic_papers.html", 1024, 1024), 0.018, np.random.default_rng(3))
    a[910:1022, 840:1022] = wool(182, 112)  # the last free corner of the sheet
    keep(picture(a), "attic_papers.webp", 86)


def sign():
    """Painted on two planks of the kit's own pine, bleached to new wood."""
    a = np.asarray(Image.open(os.path.join(ROOT, "public", "house", "tex", "wood_c.webp")).convert("RGB")).astype(np.float64) / 255
    light, dark, knot = np.array((0.90, 0.74, 0.53)), np.array((0.71, 0.48, 0.28)), np.array((0.34, 0.19, 0.10))
    axis = dark - light
    t = ((a - light) @ axis) / (axis @ axis)
    k = np.clip((t - 1.05) / (((knot - light) @ axis) / (axis @ axis) - 1.05), 0, 1)[..., None]
    t = np.clip(t, -0.3, 1.0)[..., None]
    c = np.array((0.965, 0.885, 0.745)) * (1 - t) + np.array((0.835, 0.655, 0.445)) * t
    c = c * (1 - k) + np.array((0.46, 0.27, 0.155)) * k
    with tempfile.TemporaryDirectory() as tmp:
        plank = os.path.join(tmp, "plank.png")
        picture(c).save(plank)
        a = shoot("attic_sign.html", 1024, 512, f"?wood=file://{plank}")
    keep(picture(on_paper(a, 0.014, np.random.default_rng(3))), "attic_sign.webp", 88)


ALL = dict(wood=wood, papers=papers, sign=sign)

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        ALL[name]()
