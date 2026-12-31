"""
The shell's own small pictures: signs and engraved plates, and split birch.

    python scripts/house/modules/shell_tex.py

    shell_signs.webp   an atlas; SIGNS says where each sign sits (used by shell.py)
    shell_log.webp     left half bark, top right the end of a log (rings round
                       the middle), bottom right a split face
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from textures import OUT, fbm, hash_id, mix, perlin, smooth, worley  # noqa: E402

# name -> (left, top, width, height) in the 1024 atlas
SIGNS = {
    "workshop": (4, 4, 1016, 184),
    "surf": (4, 196, 1016, 184),
    "attic": (4, 388, 1016, 184),
    "thermometer": (4, 584, 112, 436),
    "step": (128, 584, 440, 220),
    "slide": (580, 584, 250, 220),
    "letter": (128, 816, 300, 190),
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

    # a thermometer that has seen better summers: the red stands at -7, as it
    # does on the one by the front door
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
    d.rectangle((cx - 3 * S, at(-7), cx + 3 * S, bot + 26 * S), fill=(204, 28, 22))
    d.ellipse((cx - 13 * S, bot + 16 * S, cx + 13 * S, bot + 42 * S), fill=(204, 28, 22), outline=(150, 156, 160), width=S)

    # for the door that leads nowhere
    x, y, w, h = area("step")
    d.rectangle((x - 5 * S, y - 5 * S, x + w + 5 * S, y + h + 5 * S), fill=(24, 58, 104))
    d.rounded_rectangle((x + 12 * S, y + 12 * S, x + w - 12 * S, y + h - 12 * S), radius=20 * S, outline=(244, 240, 228), width=6 * S)
    f = ImageFont.truetype(SERIF, 62 * S)
    spaced(d, (x + w / 2, y + h * 0.33), "MIND", f, (246, 242, 230), 8 * S)
    spaced(d, (x + w / 2, y + h * 0.68), "THE STEP", f, (246, 242, 230), 8 * S)

    # snow comes down here: a roof, three lumps, and one peg person
    x, y, w, h = area("slide")
    d.rectangle((x - 5 * S, y - 5 * S, x + w + 5 * S, y + h + 5 * S), fill=(24, 22, 20))
    p = lambda a, b: (x + a * w, y + b * h)
    d.polygon([p(0.5, 0.02), p(0.99, 0.97), p(0.01, 0.97)], fill=(24, 22, 20))
    d.polygon([p(0.5, 0.125), p(0.905, 0.91), p(0.095, 0.91)], fill=(247, 190, 32))
    ink = (24, 22, 20)
    d.line([p(0.30, 0.60), p(0.50, 0.30)], fill=ink, width=8 * S)
    for a, b, r in ((0.50, 0.46, 0.036), (0.58, 0.56, 0.028), (0.50, 0.62, 0.024)):
        d.ellipse((x + a * w - r * w, y + b * h - r * w, x + a * w + r * w, y + b * h + r * w), fill=ink)
    d.ellipse((x + 0.585 * w, y + 0.655 * h, x + 0.645 * w, y + 0.655 * h + 0.06 * w), fill=ink)
    d.polygon([p(0.59, 0.735), p(0.64, 0.735), p(0.665, 0.88), p(0.565, 0.88)], fill=ink)
    d.line([p(0.60, 0.76), p(0.535, 0.67)], fill=ink, width=5 * S)
    d.line([p(0.63, 0.76), p(0.695, 0.67)], fill=ink, width=5 * S)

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

    im = im.resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(im).astype(float) / 255
    a *= (1 + 0.05 * fbm(1024, 6, 6, 5, 400))[..., None]  # nothing outdoors stays even
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "shell_signs.webp"), quality=88, method=6)
    print("shell_signs", os.path.getsize(os.path.join(OUT, "shell_signs.webp")) // 1024, "KB")


def log():
    n = 512
    U, V = np.meshgrid(np.arange(n) / n, 1 - np.arange(n) / n)
    # bark: chalk white, thin dark lines across, a few black scars
    base = mix((0.95, 0.93, 0.88), (0.78, 0.73, 0.66), np.clip(0.45 + 0.8 * fbm(n, 6, 4, 5, 410), 0, 1))
    line = smooth(0.42, 0.60, perlin(n, 12, 90, 411) + 0.35 * perlin(n, 5, 20, 412))
    bark = mix(base, (0.30, 0.24, 0.20), line * 0.75)
    d, i = worley(n, 7, 413, stretch=(1, 2))
    scar = (hash_id(i, 414) > 0.62) * smooth(0.34, 0.18, d[0] + 0.10 * fbm(n, 30, 30, 2, 415))
    bark = mix(bark, (0.10, 0.085, 0.08), scar * 0.95)
    # end grain: rings round a pith at (.75, .75), cracks running out from it
    x, y = (U - 0.75) / 0.245, (V - 0.75) / 0.245
    r = np.sqrt(x * x + y * y) * (1 + 0.05 * fbm(n, 4, 4, 3, 416))
    a = np.arctan2(y, x)
    ring = 0.5 + 0.5 * np.sin(r * 62 + 2.2 * fbm(n, 5, 5, 3, 417))
    end = mix((0.93, 0.80, 0.60), (0.74, 0.55, 0.35), np.clip(ring * 0.55 * smooth(0.02, 0.25, r) + 0.22 * fbm(n, 60, 60, 2, 418) + 0.10, 0, 1))
    end = mix(end, (0.62, 0.40, 0.24), smooth(0.42, 0.05, r) * 0.45)
    for k, (at, long) in enumerate(((0.5, 0.75), (2.4, 0.5), (4.1, 0.62), (5.3, 0.4))):
        da = np.abs((a - at + np.pi + 0.10 * np.sin(r * 9 + k)) % (2 * np.pi) - np.pi) * r
        end = mix(end, (0.22, 0.14, 0.09), smooth(0.030, 0.008, da) * smooth(long, long - 0.3, r) * 0.9)
    end = mix(end, (0.34, 0.26, 0.21), smooth(0.915, 0.945, r))
    end = mix(end, (0.80, 0.76, 0.70), smooth(0.965, 0.99, r))
    # split face: long pale fibres
    fib = perlin(n, 120, 5, 419) * 0.5 + perlin(n, 40, 3, 420) * 0.6
    split = mix((0.95, 0.83, 0.64), (0.76, 0.57, 0.37), np.clip(0.38 + fib * 0.7 + 0.25 * fbm(n, 4, 4, 3, 421), 0, 1))
    left, up = (U < 0.5)[..., None], (V > 0.5)[..., None]
    rgb = np.where(left, bark, np.where(up, end, split))
    Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8), "RGB").save(os.path.join(OUT, "shell_log.webp"), quality=86, method=6)
    print("shell_log", os.path.getsize(os.path.join(OUT, "shell_log.webp")) // 1024, "KB")


if __name__ == "__main__":
    signs()
    log()
