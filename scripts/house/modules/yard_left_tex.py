"""
The left yard's own surfaces, made from numbers: the skin of a carrot, and the
seed bags that stand in the vegetable patch.

    python scripts/house/modules/yard_left_tex.py           # both
    python scripts/house/modules/yard_left_tex.py bags      # just these

yard_skin.webp is neutral, so that a tint makes it orange; yard_skin_n.webp has
its creases (normal xy + roughness, as textures.py). yard_bags.webp is three
bags side by side and a strip of their plain paper.
"""

import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from land_tex import put, stamp  # noqa: E402
from textures import N, OUT, blur, fbm, smooth  # noqa: E402

FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts", "GasoekOne-Regular.ttf")


def skin():
    """A carrot's skin: creases that go part of the way round, each with a small
    swelling under it, pores where the hair roots came out, soil in the folds."""
    rng = np.random.default_rng(5)
    cloud, fibre, fine = fbm(N, 3, 2, 4, 510), fbm(N, 90, 3, 3, 511), fbm(N, 60, 60, 3, 512)
    tone = 0.95 + cloud * 0.04 + fibre * 0.030 + fine * 0.020
    h = cloud * 2.0 + fibre * 0.5
    fold, lip = np.zeros((N, N)), np.zeros((N, N))

    def crease(r):
        w, k, m, bow = 26 + 210 * r.random() ** 1.6, r.uniform(3.0, 7.5), r.uniform(0.45, 1.0), r.normal(0, 9)

        def fn(dx, dy):
            u = dx / w
            y = dy - bow * u * u - 1.6 * np.sin(u * 7 + bow)
            ends = smooth(1.0, 0.45, np.abs(u)) * m
            return [(np.clip(np.exp(-((y / k) ** 2)) * ends, 0, 1), 1.0), (np.clip(np.exp(-(((y - 2.1 * k) / (1.5 * k)) ** 2)) * ends, 0, 1), 1.0)]

        return w, fn

    stamp(crease, 190, rng, fold, lip)

    def pore(r):
        k, m = r.uniform(2.5, 6.0), r.uniform(0.5, 1.0)
        return 3 * k, lambda dx, dy: [(np.exp(-((dx / (1.7 * k)) ** 2 + (dy / k) ** 2)) * m, 1.0), (np.exp(-((dx / (3 * k)) ** 2 + ((dy - 2 * k) / k) ** 2)) * m * 0.7, 1.0)]

    stamp(pore, 130, rng, fold, lip)
    fold, lip = np.clip(fold, 0, 1), np.clip(lip, 0, 1) * (1 - np.clip(fold, 0, 1))
    tone = tone * (1 - 0.22 * fold) * (1 + 0.05 * lip)
    h = h - fold * 7.0 + lip * 3.2
    rgb = np.stack([tone, tone, tone], -1)
    # what is left of the earth, in the folds and in a few smears
    earth = np.clip(blur(fold, 5) * 0.7 * smooth(0.05, 0.6, fbm(N, 6, 7, 3, 513)) + 0.58 * smooth(0.55, 0.85, fbm(N, 7, 9, 5, 514) + 0.3 * fine), 0, 1)[..., None]
    rgb = rgb * (1 - earth) + rgb * np.array([0.42, 0.58, 1.0]) * (0.86 + 0.5 * fine[..., None]) * earth
    put("yard_skin", rgb, h + earth[..., 0] * 1.5 * fine, 0.52 + 0.10 * cloud + 0.28 * fold + 0.35 * earth[..., 0], 0.9, 768, 512, 82)


# ---------------------------------------------------------------- the bags

W, H, K = 256, 360, 4  # a bag, in points, and how much larger it is drawn


def leafy(d, x, y, turn, size, a, b, teeth=0):
    """A leaf with its foot at x, y."""
    c, s = math.cos(turn), math.sin(turn)
    left, right = [], []
    for i in range(25):
        t = i / 24
        w = size * 0.20 * math.sin(min(1, t * 0.9 + 0.12) * math.pi) ** 0.8 * (1 + 0.28 * teeth * math.sin(t * 34))
        for side, out in ((-1, left), (1, right)):
            px, py = side * w, -t * size
            out.append((x + px * c - py * s, y + px * s + py * c))
    d.polygon(left + right[::-1], fill=a)
    d.line([(x, y), (x + size * 0.9 * s, y - size * 0.9 * c)], fill=b, width=max(1, round(size * 0.035)))


def bag(name, band, ink, paper, draw):
    im = Image.new("RGB", (W * K, H * K), paper)
    d = ImageDraw.Draw(im)
    R = lambda *q: [v * K for v in q]
    d.rectangle(R(0, 0, W, 26), fill=tuple(round(c * 0.93) for c in im.getpixel((9, 9))))  # the flap
    d.line(R(0, 26, W, 26), fill="#b9a98a", width=K)
    draw(d, lambda v: v * K)
    if name:
        d.rectangle(R(12, 44, W - 12, 108), fill=band)
        size = 64
        while True:
            f = ImageFont.truetype(FONT, size * K)
            x0, y0, x1, y1 = d.textbbox((0, 0), name, font=f)
            if x1 - x0 < (W - 40) * K and y1 - y0 < 50 * K:
                break
            size -= 1
        d.text(((W * K - x1 - x0) / 2, 76 * K - (y0 + y1) / 2), name, font=f, fill=ink)
    d.rectangle(R(7, 33, W - 7, H - 7), outline=band, width=2 * K)
    return im


def radish(d, k):
    for a, s in ((-0.75, 100), (0.72, 104), (-0.34, 122), (0.30, 126), (0.0, 112)):
        leafy(d, k(128), k(226), a, k(s), "#5f9440" if s > 110 else "#4b7d34", "#a9c56c", 0.5)
    d.polygon([(k(x), k(y)) for x, y in ((112, 300), (144, 300), (131, 332), (136, 350), (128, 338), (123, 322))], fill="#fbf1ea")
    d.ellipse([k(84), k(216), k(172), k(310)], fill="#e0527f")
    d.ellipse([k(88), k(219), k(160), k(292)], fill="#e96a92")
    d.ellipse([k(101), k(232), k(119), k(256)], fill="#fbd3dd")


def carrot(d, k):
    for a, s in ((-0.62, 88), (0.60, 86), (-0.24, 104), (0.22, 108)):
        leafy(d, k(128), k(214), a, k(s), "#5f9440" if s > 100 else "#4b7d34", "#a9c56c", 1.0)
    pts = [(96, 214), (108, 202), (148, 202), (160, 214), (156, 250), (144, 296), (132, 334), (127, 348), (121, 332), (110, 292), (99, 248)]
    d.polygon([(k(x), k(y)) for x, y in pts], fill="#e8801f")
    d.polygon([(k(x), k(y)) for x, y in ((102, 214), (112, 206), (126, 206), (123, 300), (112, 286), (102, 244))], fill="#f49a3c")
    for y, a, b in ((232, 99, 126), (250, 134, 157), (268, 106, 128), (290, 126, 146), (310, 115, 127)):
        d.line([k(a), k(y), k(b), k(y + 2)], fill="#c0610f", width=k(3))


def nobody_knows(d, k):
    f = ImageFont.truetype(FONT, 300 * K)
    x0, y0, x1, y1 = d.textbbox((0, 0), "?", font=f)
    at = ((W * K - x0 - x1) / 2, k(200) - (y0 + y1) / 2)
    d.text((at[0] + k(5), at[1] + k(6)), "?", font=f, fill="#b04a6c")
    d.text(at, "?", font=f, fill="#fff6e2")


def bags():
    sheet = Image.new("RGB", (W * 4, H), "#eee2c6")
    for i, q in enumerate((("RADISH", "#4b8cc0", "#fff6e2", "#f7edd4", radish), ("CARROT", "#f0b429", "#3a2f2a", "#f4ead2", carrot), ("", "#fff6e2", "", "#e88aa6", nobody_knows))):
        sheet.paste(bag(*q).resize((W, H), Image.LANCZOS), (i * W, 0))
    a = np.asarray(sheet, float) / 255
    # they have stood out in the rain: a little faded, a little stained
    n = fbm(N, 7, 7, 5, 520)[:H, : W * 4]
    wet = smooth(0.25, 0.34, fbm(N, 4, 4, 4, 521)[:H, : W * 4])[..., None] * 0.07
    a = a * (1 + 0.05 * n[..., None]) * (1 - wet * np.array([0.6, 0.9, 1.6]))
    im = Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").filter(ImageFilter.UnsharpMask(1, 60, 2))
    im.save(os.path.join(OUT, "yard_bags.webp"), quality=88, method=6)
    print("yard_bags:", os.path.getsize(os.path.join(OUT, "yard_bags.webp")) // 1024, "KB")


ALL = dict(skin=skin, bags=bags)

if __name__ == "__main__":
    for what in sys.argv[1:] or ALL:
        ALL[what]()
