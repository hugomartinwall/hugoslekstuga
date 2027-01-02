"""
What is painted, printed and seen on the front walls (used by modules/leaves.py).

    python scripts/house/modules/leaves_art.py            # all of them
    python scripts/house/modules/leaves_art.py view       # just this one

    leaves_out.webp     the outside's sheet: the name, numbers, the slate, the boards
    leaves_in.webp      the inside's sheet: photographs, cards, the sampler, pressed flowers
    leaves_check.webp   checked cotton, blue and cream; one tile is four checks
    leaves_view.webp    the garden as it is seen through a pane, out of focus

The two sheets are drawn on a canvas in leaves_papers.html beside this file and
photographed with Playwright, which is not one of the site's dependencies
(README.md says how to get it). The old photographs of waves are made from
numbers here and laid in afterwards. The lettering is Bitstream Charter and
Liberation Sans, from the machine, and two alphabets of the page's own. Where
each picture lies on its sheet is said in the page and in leaves.py.
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from attic_art import keep, on_paper, picture, shoot  # noqa: E402

# ------------------------------------------------- old photographs of waves
# Grey first, then sepia, dust and burnt corners. x runs 0 to w/h, y 0 to 1 upward.


def noise(x, y, seed):
    p = np.random.default_rng(seed).random((64, 64)) * 2 * np.pi
    xi, yi = np.floor(x).astype(int), np.floor(y).astype(int)
    xf, yf = x - xi, y - yi

    def corner(i, j):
        a = p[(yi + j) % 64, (xi + i) % 64]
        return np.cos(a) * (xf - i) + np.sin(a) * (yf - j)

    u, v = (t * t * t * (t * (t * 6 - 15) + 10) for t in (xf, yf))
    return (corner(0, 0) * (1 - u) + corner(1, 0) * u) * (1 - v) + (corner(0, 1) * (1 - u) + corner(1, 1) * u) * v


def cloud(x, y, seed, octaves=5, gain=0.55):
    s, a, t = 0, 1, 0
    for k in range(octaves):
        s, t = s + a * noise(x * 2**k, y * 2**k, seed + k), t + a
        a *= gain
    return s / t * 1.7


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def grid(w, h):
    y, x = np.mgrid[0:h, 0:w]
    return x / h, 1 - y / h


def over(im, new, k):
    return im * (1 - k) + new * k


def foam(x, y, seed):
    """White water: heaped, and lit from the upper left."""
    heap = lambda a, b: 1 - np.abs(cloud(a, b, seed, 5, 0.6))
    return np.clip(0.80 + heap(x, y) * 0.16 - (heap(x - 0.018, y + 0.018) - heap(x, y)) * 1.9, 0.30, 1.0)


def sky(x, y, seed):
    return 0.66 + 0.14 * y + 0.13 * step(-0.1, 0.55, cloud(x * 1.2 + 3, y * 3.2, seed))


def barrel(w, h):
    """The great wave, seen into the pipe."""
    x, y = grid(w, h)
    zero = x * 0
    im = np.where(y < 0.40, 0.34 + 0.13 * cloud(x * 3, (0.40 - y) * 42 + 1, 5, 4), sky(x, y, 3))
    crest = 0.30 + 0.52 * step(0.05, 0.62, x) - 0.10 * step(0.98, 1.5, x) + 0.012 * cloud(x * 6, zero, 7)
    base = 0.115 + 0.05 * np.sin(x * 2.2 + 0.6) + 0.012 * cloud(x * 5, zero + 4, 8)
    # water drawn up the face, bending over toward the lip
    t = np.clip((crest - y) / (crest - base), 0, 1)
    lean = x - 0.55 * t**1.6
    face = 0.20 + 0.30 * t**1.7 + 0.13 * cloud(lean * 26, t * 3.2, 11, 4) * (1 - 0.5 * t) + 0.05 * cloud(lean * 70, t * 5, 12, 3) + 0.22 * step(0.16, 0.0, t)
    im = np.where((y < crest) & (y > base), face, im)
    # the pipe: a dark almond with a bright rim
    a, px, py = np.radians(-20), x - 0.74, y - 0.47
    u, v = px * np.cos(a) - py * np.sin(a), px * np.sin(a) + py * np.cos(a)
    r, ang = np.sqrt((u / 0.27) ** 2 + (v / 0.185) ** 2), np.arctan2(v, u)
    rib = cloud(ang * 5 + r * 2.5, r * 3.2, 21, 4)
    im = np.where((r < 1) & (y < crest + 0.05), 0.10 + 0.24 * step(0.25, 1.0, r) + 0.10 * rib * r, im)
    lip = step(-0.75, 0.55, np.sin(ang) + 0.25 * np.cos(ang))
    wide = 0.016 + 0.075 * lip**2
    im = over(im, 0.95, step(wide, wide * 0.35, np.abs(r - 1.02 + 0.05 * rib)) * (0.35 + 0.65 * lip) * np.clip(0.75 + 0.7 * cloud(x * 24, y * 24, 23, 4), 0, 1))
    # the curtain falling to the right of it, and what it throws up
    edge = 0.98 + 0.07 * np.sin(y * 7) + 0.05 * cloud(y * 6, zero, 31)
    k = step(edge - 0.06, edge + 0.05, x) * step(crest + 0.03 + 0.05 * cloud(x * 7, zero, 33), crest - 0.03, y) * step(base - 0.05, base + 0.05, y + 0.03 * cloud(x * 8, y * 8, 36))
    im = over(im, foam(x * 4.2, y * 4.2, 35), k)
    im = over(im, 0.70 + 0.25 * cloud(x * 34, y * 7, 37, 4), step(0.60, 0.92, x) * step(1.16, 0.98, x) * step(crest - 0.16, crest - 0.02, y) * (y < crest + 0.02))
    im = over(im, foam(x * 6, y * 7, 43), step(0.17, 0.05, np.abs(y - base - 0.035 - 0.05 * cloud(x * 4, zero, 41)) / (0.55 + 0.75 * step(0.5, 1.2, x))) * step(0.30, 0.75, x))
    # spray torn back off the lip, and lace in the trough
    d = y - crest
    im = over(im, 0.97, 0.85 * np.exp(-np.clip(d, 0, 9) / 0.055) * (d > -0.01) * step(0.35, 0.75, x) * np.clip(0.55 + 1.1 * cloud(x * 9 + d * 9, y * 14, 47, 4), 0, 1))
    lace = 1 - np.abs(cloud(x * 7 + y * 3, y * 24, 53, 4))
    return np.where(y < base + 0.02, im * 0.72 + 0.42 * step(0.86, 0.99, lace) + 0.05, im)


def swell(w, h):
    """Lines of it to the horizon, for one small rider."""
    x, y = grid(w, h)
    zero = x * 0
    im = np.where(y < 0.60, 0.42 + 0.10 * cloud(x * 3, 5 / (0.65 - np.minimum(y, 0.6)), 65, 4), sky(x, y, 63))
    for i, (yy, hh) in enumerate(((0.565, 0.022), (0.525, 0.038), (0.46, 0.060), (0.35, 0.115))):
        c = yy + hh * (0.5 + 0.5 * np.sin(x * (3.1 - i * 0.5) + i * 2.1)) * 0.6 + 0.004 * cloud(x * 12, zero + i, 67 + i)
        b = yy - hh * 0.7
        t = np.clip((c - y) / (c - b), 0, 1)
        im = np.where((y < c) & (y > b), 0.20 + 0.34 * t**1.3 + 0.10 * cloud(x * 30, t * 3 + i, 71 + i, 3), im)
        im = over(im, 0.96, np.exp(-np.abs(y - c) / (0.005 + 0.006 * i)) * np.clip(0.35 + 1.3 * cloud(x * 5 + i * 3, zero, 81 + i, 3), 0, 1))
    return over(im, foam(x * 6, y * 13, 93), 0.6 * step(0.30, 0.27, y + 0.03 * cloud(x * 6, y * 6, 91)) * step(0.02, 0.10, y))


def lighthouse(w, h):
    x, y = grid(w, h)
    im = np.where(y < 0.36, 0.30 + 0.12 * cloud(x * 4, (0.36 - y) * 34, 105, 4), sky(x, y, 103) * 0.80)
    rock = 0.30 + 0.12 * np.exp(-(((x - 0.98) / 0.22) ** 2)) + 0.03 * cloud(x * 9, x * 0, 107)
    im = np.where((y < rock) & (x > 0.64), 0.16 + 0.10 * cloud(x * 14, y * 14, 109, 4), im)
    off, ty = np.abs(x - 0.98), (y - 0.40) / 0.44
    tower = (off < 0.060 - 0.020 * np.clip(ty, 0, 1)) & (ty > 0) & (ty < 1)
    im = np.where(tower, np.where(np.floor(ty * 5) % 2 == 0, 0.30, 0.86) * (1.12 - 0.65 * step(-0.05, 0.055, x - 0.98)), im)
    for where, tone in (((off < 0.055) & (y > 0.84) & (y < 0.855), 0.15), ((off < 0.032) & (y >= 0.855) & (y < 0.905), 0.95), ((off < (0.955 - y) * 0.85) & (y >= 0.905), 0.16)):
        im = np.where(where, tone, im)
    # the sea going up the rock
    r = np.sqrt(((x - 0.60) / 0.40) ** 2 + ((y - 0.22) / 0.50) ** 2)
    im = over(im, foam(x * 4.4, y * 4.4, 115), step(1.02, 0.72, r + 0.26 * cloud(x * 5, y * 5, 113)) * (1 - 0.75 * tower * step(0.55, 0.75, y)))
    im = over(im, 0.98, step(0.52, 0.85, cloud(x * 20, y * 20, 117, 3) + 0.35 * (1.2 - r)) * step(1.4, 0.9, r) * 0.8)
    return over(im, foam(x * 5, y * 9, 121) * 0.92, step(0.18, 0.10, y + 0.05 * cloud(x * 4, y * 4, 119)))


def shore(w, h):
    x, y = grid(w, h)
    im = np.where(y < 0.66, 0.40 + 0.10 * cloud(x * 3, 4 / (0.72 - np.minimum(y, 0.66)), 135, 4), sky(x, y, 133))
    e = 0.40 + 0.05 * np.sin(x * 3 + 0.4) + 0.02 * cloud(x * 8, x * 0, 137)
    crest = 0.56 + 0.03 * np.sin(x * 2.4)
    t = np.clip((crest - y) / (crest - e), 0, 1)
    im = np.where((y < crest) & (y > e), 0.16 + 0.45 * t + 0.10 * cloud(x * 28, t * 3, 139, 3), im)
    im = over(im, 0.95, step(0.05, 0.0, np.abs(y - crest)) * 0.6)
    im = over(im, foam(x * 6, y * 9, 143), step(e + 0.05, e, y + 0.05 * cloud(x * 9, y * 9, 141)) * step(0.22, 0.30, y + 0.03 * np.sin(x * 5)))
    return over(im, 0.60 + 0.06 * cloud(x * 30, y * 60, 147, 3) - 0.18 * step(0.24, 0.18, y), step(0.27, 0.22, y + 0.03 * np.sin(x * 5) + 0.01 * cloud(x * 9, y * 4, 145)))


def rider(d, k, x, y, lean=0, board=True):
    """A peg man, on a plank or beside one."""
    dark = (38,) * 3
    if board:
        d.ellipse((x - 46 * k, y - 5 * k, x + 46 * k, y + 5 * k), fill=(232,) * 3, outline=(40,) * 3)
    d.polygon([(x - 7 * k, y - 3 * k), (x + 7 * k, y - 3 * k), (x + (6 + lean) * k, y - 34 * k), (x - (6 - lean) * k, y - 34 * k)], fill=dark)
    d.ellipse((x + (lean * 1.3 - 7) * k, y - 48 * k, x + (lean * 1.3 + 7) * k, y - 34 * k), fill=(205,) * 3, outline=(40,) * 3)
    d.line((x + (lean - 24) * k, y - 32 * k, x + lean * k, y - 27 * k, x + (lean + 24) * k, y - 33 * k), fill=dark, width=max(1, int(3.4 * k)))


def photograph(im, seed, man=None, contrast=1.15):
    """Printed on paper that has hung in the light for a good while."""
    h, w = im.shape
    p = Image.fromarray((np.clip((np.clip(im, 0, 1) - 0.5) * contrast + 0.5, 0, 1) * 255).astype("uint8")).convert("RGB")
    if man:
        rider(ImageDraw.Draw(p), **man)
    rng = np.random.default_rng(seed)
    a = np.asarray(p.filter(ImageFilter.GaussianBlur(0.7))).astype(float)[..., 0] / 255
    a = a + rng.normal(0, 0.022, a.shape)
    y, x = np.mgrid[0:h, 0:w]
    q = np.hypot((x / w - 0.5) * 1.25, (y / h - 0.5) * 1.25)
    a = 0.07 + 0.86 * np.clip(a * (1 - 0.42 * step(0.42, 0.92, q)) + 0.10 * step(0.62, 0.95, q), 0, 1)
    dark, mid, light = np.array([44, 27, 17]), np.array([154, 116, 76]), np.array([247, 231, 199])
    t = a[..., None]
    out = Image.fromarray(np.clip(np.where(t < 0.5, dark + (mid - dark) * t * 2, mid + (light - mid) * (t - 0.5) * 2), 0, 255).astype("uint8"))
    d = ImageDraw.Draw(out)
    for _ in range(26):
        u, v = rng.integers(0, w), rng.integers(0, h)
        d.line((u, v, u + int(rng.normal(0, 3)), v + rng.integers(1, 16)), fill=(240, 226, 200) if rng.random() < 0.7 else (70, 46, 30), width=1)
    return out


# -------------------------------------------------------------- the surfaces


def outside():
    keep(picture(on_paper(shoot("leaves_papers.html", 1024, 1024, "?out"), 0.014, np.random.default_rng(3))), "leaves_out.webp", 86)


def inside():
    sheet = picture(on_paper(shoot("leaves_papers.html", 1024, 1024, "?in"), 0.014, np.random.default_rng(4)))
    for im, box in (
        (photograph(barrel(1000, 640), 2, dict(k=1.15, x=395, y=408, lean=9), 1.22), (132, 4, 408, 261)),
        (photograph(swell(620, 450), 3, dict(k=1.0, x=340, y=268, lean=4)), (548, 4, 232, 168)),
        (photograph(lighthouse(640, 460), 4), (788, 4, 232, 167)),
        (photograph(shore(460, 460), 5, dict(k=1.0, x=150, y=385, board=False)), (548, 180, 150, 150)),
    ):
        sheet.paste(im.resize(box[2:], Image.LANCZOS), box[:2])
    keep(sheet, "leaves_in.webp", 86)


def check(n=256):
    """Woven, so that where two stripes cross every other thread is blue."""
    y, x = np.mgrid[0:n, 0:n]
    t = ((x * 4 // n) % 2 + (y * 4 // n) % 2) / 2
    k = np.where(t == 0.5, 0.41 + ((x + y) % 8 < 4) * 0.10, t)[..., None]
    c = np.array([0.965, 0.93, 0.845]) * (1 - k) + np.array([0.225, 0.47, 0.70]) * k
    c = c * (0.96 + 0.04 * np.sin(x * np.pi / 2) * np.sin(y * np.pi / 2) + np.random.default_rng(3).normal(0, 0.012, (n, n)))[..., None]
    keep(picture(c), "leaves_check.webp", 88)


def view(w=768, h=512):
    """Grass and flowers with the low sun behind them, too near the window to be
    sharp. Painted in layers, each one sharper than the one behind it."""
    rng = np.random.default_rng(8)
    k = 2
    W, H = w * k, h * k
    col = lambda s: np.array([int(s[i : i + 2], 16) for i in (1, 3, 5)], float)
    y, x = np.mgrid[0:H, 0:W]
    v, u = 1 - y / H, x / W
    stops = [(0.0, "#1c3a12"), (0.22, "#36601c"), (0.48, "#6f942c"), (0.74, "#b3c155"), (1.0, "#dfdc92")]
    back = np.stack([np.interp(v, [s[0] for s in stops], [col(s[1])[i] for s in stops]) for i in range(3)], axis=-1)
    for cx, cy, r, c, a in ((0.74, 0.80, 0.30, "#ffe9a2", 0.75), (0.22, 0.70, 0.22, "#f3e08c", 0.40), (0.48, 0.30, 0.25, "#8db23c", 0.35)):
        g = (a * np.exp(-(((u - cx) * W / H) ** 2 + (v - cy) ** 2) / (2 * (r * 0.62) ** 2)))[..., None]
        back = back * (1 - g) + col(c) * g
    im = Image.fromarray(np.clip(back, 0, 255).astype("uint8")).convert("RGBA")

    def layer(draw, blur):
        nonlocal im
        top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw(ImageDraw.Draw(top, "RGBA"))
        # colour without the black that hides in what is clear
        a = np.asarray(top).astype(float)
        m = a[..., 3:] / 255
        soft = lambda q: np.asarray(Image.fromarray(np.clip(q, 0, 255).astype("uint8")).filter(ImageFilter.GaussianBlur(blur))).astype(float)
        alpha = soft(m[..., 0] * 255)[..., None] / 255
        rgb = soft(a[..., :3] * m) / np.maximum(alpha, 1e-3)
        out = np.asarray(im).astype(float)
        out[..., :3] = out[..., :3] * (1 - alpha) + np.clip(rgb, 0, 255) * alpha
        im = Image.fromarray(out.astype("uint8"))

    def discs(n, size, tones, alpha, low, high):
        def draw(d):
            for _ in range(n):
                r, cx, cy = rng.uniform(*size) * k, rng.uniform(0, W), (1 - rng.uniform(low, high)) * H
                c = col(tones[rng.integers(len(tones))]).astype(int)
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*c, int(255 * rng.uniform(*alpha))))
        return draw

    def grass(n, wide, tones, tall, alpha):
        def draw(d):
            for _ in range(n):
                x0, top, bend, ww = rng.uniform(-0.1, 1.1) * W, rng.uniform(*tall) * H, rng.normal(0, 0.10) * W, rng.uniform(*wide) * k
                left, right = [], []
                for i in range(15):
                    t = i / 14
                    px, py, half = x0 + bend * t**2, H - top * t, ww * (1 - t**1.8) / 2
                    left.append((px - half, py))
                    right.append((px + half, py))
                d.polygon(left + right[::-1], fill=(*col(tones[rng.integers(len(tones))]).astype(int), int(255 * alpha)))
        return draw

    def heads(list_):
        def draw(d):
            for cx, cy, r, c, eye in list_:
                px, py = cx * W, (1 - cy) * H
                d.line((px, py, px + 12 * k, H), fill=(74, 110, 36, 210), width=5 * k)
                for i in range(9):
                    a = i * 0.698
                    d.ellipse((px + math.cos(a) * r * k * 0.62 - r * k * 0.42, py + math.sin(a) * r * k * 0.5 - r * k * 0.36, px + math.cos(a) * r * k * 0.62 + r * k * 0.42, py + math.sin(a) * r * k * 0.5 + r * k * 0.36), fill=(*col(c).astype(int), 235))
                d.ellipse((px - r * k * 0.30, py - r * k * 0.26, px + r * k * 0.30, py + r * k * 0.26), fill=(*col(eye).astype(int), 255))
        return draw

    layer(discs(70, (9, 26), ("#fff3bd", "#f4e69a", "#d8e07a"), (0.10, 0.34), 0.42, 1.0), 2.2 * k)
    layer(grass(34, (10, 26), ("#5f8a2a", "#86a83a", "#3f6a20", "#c2c75a"), (0.5, 1.15), 0.55), 9 * k)
    layer(heads(((0.13, 0.62, 26, "#f5efd9", "#e5a92c"), (0.33, 0.44, 20, "#6b83cf", "#4b5fae"), (0.56, 0.70, 24, "#e0523a", "#4a2a2a"), (0.70, 0.40, 19, "#f0c22e", "#d79a1e"), (0.90, 0.58, 27, "#f5efd9", "#e5a92c"), (0.46, 0.20, 18, "#d9719a", "#c25a86"))), 6.5 * k)
    layer(grass(46, (5, 13), ("#3c661d", "#5d8c2a", "#a3b94a", "#d6d270", "#2e5418"), (0.35, 1.0), 0.72), 3.6 * k)
    keep(im.convert("RGB").resize((w, h), Image.LANCZOS), "leaves_view.webp", 84)


ALL = dict(outside=outside, inside=inside, check=check, view=view)

if __name__ == "__main__":
    for name in sys.argv[1:] or ALL:
        ALL[name]()
