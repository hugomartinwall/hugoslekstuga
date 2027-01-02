"""
The shell's own small pictures: signs and engraved plates, and moss.

    python scripts/house/modules/shell_tex.py

    shell_signs.webp   an atlas; SIGNS says where each sign sits (used by shell.py)
    shell_moss_*.webp  a cushion of moss from above, half a metre of it, with
                       every shoot a small rosette
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from textures import N, OUT, blur, fbm, mix, save, smooth  # noqa: E402

# name -> (left, top, width, height) in the 1024 atlas
SIGNS = {
    "workshop": (4, 4, 1016, 184),
    "surf": (4, 196, 1016, 184),
    "attic": (4, 388, 1016, 184),
    "thermometer": (4, 584, 112, 436),
    "step": (128, 584, 440, 220),
    "letter": (128, 816, 300, 190),
    "seeds": (444, 816, 150, 204),
}

SERIF = "/usr/share/fonts/truetype/crosextra/Caladea-Bold.ttf"
SERIF_I = "/usr/share/fonts/truetype/crosextra/Caladea-Italic.ttf"
SANS = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
S = 3  # drawn three times too large, then shrunk


def spaced(d, xy, text, font, fill, track):
    """Letterspaced text, centred on xy."""
    w = sum(d.textlength(c, font=font) for c in text) + track * (len(text) - 1)
    x = xy[0] - w / 2
    for c in text:
        d.text((x, xy[1]), c, font=font, fill=fill, anchor="lm")
        x += d.textlength(c, font=font) + track
    return w


def signs():
    im = Image.new("RGB", (1024 * S, 1024 * S), (236, 232, 222))
    d = ImageDraw.Draw(im)

    def area(n):
        x, y, w, h = [v * S for v in SIGNS[n]]
        return x, y, w, h

    # brass plates: light metal, engraved lines filled with black wax
    wax = (34, 26, 18)
    for n, words in (("workshop", "THE WORKSHOP"), ("surf", "THE SURFING ROOM"), ("attic", "THE NEXT ROOM")):
        x, y, w, h = area(n)
        d.rectangle((x - 4 * S, y - 4 * S, x + w + 4 * S, y + h + 4 * S), fill=(238, 238, 238))
        m = 15 * S
        d.rounded_rectangle((x + m, y + m, x + w - m, y + h - m), radius=16 * S, outline=wax, width=4 * S)
        f = ImageFont.truetype(SERIF, (84 if len(words) < 15 else 73) * S)
        t = spaced(d, (x + w / 2, y + h / 2 + 2 * S), words, f, wax, 11 * S)
        for sx in (-1, 1):  # a small engraved leaf at either end of the words
            cx, cy = x + w / 2 + sx * (t / 2 + 38 * S), y + h / 2
            d.polygon([(cx - 22 * S, cy), (cx, cy - 9 * S), (cx + 22 * S, cy), (cx, cy + 9 * S)], fill=wax)

    # a thermometer: the red stands at 21, which is as warm as an evening has to be
    x, y, w, h = area("thermometer")
    d.rectangle((x - 4 * S, y - 4 * S, x + w + 4 * S, y + h + 4 * S), fill=(248, 246, 238))
    d.rounded_rectangle((x + 5 * S, y + 5 * S, x + w - 5 * S, y + h - 5 * S), radius=14 * S, outline=(28, 60, 110), width=4 * S)
    f = ImageFont.truetype(SANS, 17 * S)
    top, bot, cx = y + 52 * S, y + h - 74 * S, x + w / 2
    at = lambda c: bot - (c + 30) / 70 * (bot - top)
    d.text((cx, y + 28 * S), "\u00b0C", font=ImageFont.truetype(SANS, 20 * S), fill=(28, 60, 110), anchor="mm")
    for c in range(-30, 41, 2):
        long = c % 10 == 0
        for sx in (-1, 1):
            d.line((cx + sx * 12 * S, at(c), cx + sx * (26 if long else 19) * S, at(c)), fill=(40, 40, 44), width=(3 if long else 2) * S)
        if long:
            d.text((cx + 37 * S, at(c)), str(abs(c)), font=f, fill=(40, 40, 44), anchor="mm")
            d.text((cx - 37 * S, at(c)), str(abs(c)), font=f, fill=(40, 40, 44), anchor="mm")
    d.rounded_rectangle((cx - 6 * S, top - 8 * S, cx + 6 * S, bot + 24 * S), radius=6 * S, fill=(214, 220, 224), outline=(150, 156, 160), width=S)
    d.rectangle((cx - 3 * S, at(21), cx + 3 * S, bot + 26 * S), fill=(204, 28, 22))
    d.ellipse((cx - 13 * S, bot + 16 * S, cx + 13 * S, bot + 42 * S), fill=(204, 28, 22), outline=(150, 156, 160), width=S)

    # for the door that leads nowhere
    x, y, w, h = area("step")
    d.rectangle((x - 5 * S, y - 5 * S, x + w + 5 * S, y + h + 5 * S), fill=(24, 58, 104))
    d.rounded_rectangle((x + 12 * S, y + 12 * S, x + w - 12 * S, y + h - 12 * S), radius=20 * S, outline=(244, 240, 228), width=6 * S)
    f = ImageFont.truetype(SERIF, 62 * S)
    spaced(d, (x + w / 2, y + h * 0.33), "MIND", f, (246, 242, 230), 8 * S)
    spaced(d, (x + w / 2, y + h * 0.68), "THE STEP", f, (246, 242, 230), 8 * S)

    # a letter for a house with no reachable door
    x, y, w, h = area("letter")
    d.rectangle((x - 4 * S, y - 4 * S, x + w + 4 * S, y + h + 4 * S), fill=(240, 226, 198))
    f = ImageFont.truetype(SERIF_I, 27 * S)
    for i, s in enumerate(("Hugo", "The green door,", "second floor")):
        d.text((x + 60 * S, y + (88 + i * 32) * S), s, font=f, fill=(38, 44, 84), anchor="lm")
    d.rectangle((x + 232 * S, y + 14 * S, x + 286 * S, y + 78 * S), fill=(250, 246, 236))
    d.rectangle((x + 237 * S, y + 19 * S, x + 281 * S, y + 73 * S), fill=(188, 58, 44))
    d.arc((x + 170 * S, y + 6 * S, x + 246 * S, y + 82 * S), 0, 360, fill=(60, 60, 66), width=3 * S)
    for k in range(4):
        d.line((x + 180 * S, y + (30 + k * 12) * S, x + 286 * S, y + (26 + k * 12) * S), fill=(60, 60, 66), width=2 * S)

    # the packet the big plant came in. The picture on it is a good deal smaller
    x, y, w, h = area("seeds")
    d.rectangle((x - 4 * S, y - 4 * S, x + w + 4 * S, y + h + 4 * S), fill=(246, 237, 212))
    d.rectangle((x - 4 * S, y - 4 * S, x + w + 4 * S, y + 58 * S), fill=(104, 160, 176))
    f = ImageFont.truetype(SERIF, 24 * S)
    for i, s in enumerate(("SWEET", "PEAS")):
        spaced(d, (x + w / 2, y + (18 + 25 * i) * S), s, f, (250, 245, 228), 3 * S)
    for cx, cy, tone, lobe in ((42, 100, (236, 128, 158), (249, 205, 216)), (104, 92, (180, 152, 218), (216, 196, 240)), (74, 138, (250, 214, 130), (255, 242, 204))):
        d.line([(x + cx * S, y + cy * S), (x + (cx * 0.5 + 38) * S, y + 160 * S), (x + 75 * S, y + 200 * S)], fill=(96, 142, 66), width=4 * S)
        for dx, dy, rx, ry, c in ((-10, -6, 17, 18, tone), (10, -6, 17, 18, tone), (-7, 6, 9, 10, lobe), (7, 6, 9, 10, lobe)):
            d.ellipse([(x + (cx + dx - rx) * S), (y + (cy + dy - ry) * S), (x + (cx + dx + rx) * S), (y + (cy + dy + ry) * S)], fill=c)
    for dx in (-22, 24):
        d.ellipse((x + (75 + dx - 16) * S, y + 168 * S, x + (75 + dx + 16) * S, y + 182 * S), fill=(112, 160, 74))

    im = im.resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(im).astype(float) / 255
    a *= (1 + 0.05 * fbm(1024, 6, 6, 5, 400))[..., None]  # nothing outdoors stays even
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "shell_signs.webp"), quality=88, method=6)
    print("shell_signs", os.path.getsize(os.path.join(OUT, "shell_signs.webp")) // 1024, "KB")


def moss():
    # rosettes laid over each other by the hundred, the higher one in front
    rng = np.random.default_rng(430)
    h, own, at = np.zeros((N, N)), np.zeros((N, N)), np.zeros((N, N))
    R = 46  # how far a leaflet reaches, in dots
    Y, X = np.mgrid[-R : R + 1, -R : R + 1]
    r, a = np.hypot(X, Y) / R, np.arctan2(Y, X)
    side = 38  # and about as many again as would cover it
    for k in rng.permutation(side * side):
        n, turn, tall, size = rng.integers(7, 11), rng.random() * 7, rng.uniform(0.55, 1.0), rng.uniform(0.75, 1.0)
        q = r / size
        wave = 0.5 + 0.5 * np.cos(n * (a - turn) + 2.0 * q)
        ray = smooth(0.0, 0.5, wave - np.clip(1.15 * q - 0.22, 0, 1))
        s = tall * np.clip(1 - 0.75 * q, 0, 1) * ray * (q < 1) * (1 - 0.35 * np.exp(-((q / 0.10) ** 2)))
        x, y = (int((c + rng.uniform(-0.3, 1.3)) * N / side) for c in (k % side, k // side))
        rows, cols = (np.arange(-R, R + 1) + y) % N, (np.arange(-R, R + 1) + x) % N
        here = np.ix_(rows, cols)
        over = s > h[here]
        for field, v in ((h, s), (own, np.full_like(s, rng.random())), (at, q)):
            field[here] = np.where(over, v, field[here])
    fine = fbm(N, 110, 110, 2, 431)
    tone = np.clip(0.05 + 0.95 * h + 0.10 * fine + 0.25 * (own - 0.5) + 0.22 * fbm(N, 3, 3, 3, 433), 0, 1)
    rgb = mix((0.07, 0.09, 0.03), (0.62, 0.68, 0.24), tone)
    rgb = mix(rgb, (0.86, 0.82, 0.42), smooth(0.34, 0.0, at) * smooth(0.5, 0.9, h) * (0.35 + 0.5 * own))
    rgb = mix(rgb, (0.40, 0.31, 0.14), smooth(0.25, 0.75, fbm(N, 4, 4, 3, 434)) * 0.35)
    save("shell_moss", rgb, blur(h, 1.0), np.full((N, N), 0.96), 5.0, size=512, q=72)


if __name__ == "__main__":
    signs()
    moss()
