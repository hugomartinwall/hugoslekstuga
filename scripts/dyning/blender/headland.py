"""
Surferdude: the western headland. Fyren with its keeper's house and garden,
Hällen (the basalt shelf below it, with a stone table and seats that look at
Långdans), the broken arch, Nålen, and the landing under the rope.

    python scripts/dyning/blender/headland.py OUT_DIR [--only=tower,house] [--look=NAME,NAME] [--dry]

writes headland.raw and headland.json. Built with the tools of mountain.py.
"""
from mountain import *
from places import cells, columns, scatter

DEG = math.pi / 180
TOWER = (-494.0, 20.9, -4.0)                 # the middle of the plinth's top
LAMP = (-494.0, 37.85, -4.0)                 # the light itself: a beam starts here
GALLERY = 14.6                               # its walk, over the plinth
NEEDLE = (-502.0, 10.9, 102.2)               # the top of Nålen
SHELF = 1.25                                 # the landing
H_YAW = 0.37; H_AT = (-482.6, 21.38, -8.5)   # the keeper's house: its floor, its long side to the garden
OUT_H = 1.94                                 # which way the house lies from the tower
LAD = -94 * DEG                              # where the ladder to the walk stands
ZIP_A = (-494.0 - 0.20, 20.9 + 14.6 + 2.35, -4.0 + 2.62); ZIP_B = (-502.0, 10.9 + 2.42, 100.2)

rt = lambda y: 2.62 - 0.90 * np.clip(np.asarray(y, float) / 14.4, 0, 1) ** 0.82      # how thick the tower is at y over the plinth


def ring_at(a, r, y):
    return np.array([math.sin(a) * r, y, math.cos(a) * r])


def arc_floor(s, a0, a1, r0, r1, y, layer="planks", tint=OLDWOOD, thick=0.06, solid=True, n=7):
    """A floor that is a piece of a ring: from the angle a0 to a1."""
    a = np.linspace(a0, a1, n); o = [(math.sin(q) * r1, math.cos(q) * r1) for q in a] + [(math.sin(q) * r0, math.cos(q) * r0) for q in a[::-1]]; m = (a0 + a1) / 2; s.add(prism(o, y - thick, y), layer, tint, along=(math.cos(m), 0, -math.sin(m)))
    if solid:
        s.hard(prism(o, y - 0.14, y), LAYERS[layer][1])


# ----------------------------------------------------------------------
# the tower
# ----------------------------------------------------------------------
def tower(d):
    s = Site(d, TOWER); hand = Hand(301); front = -0.35
    # the plinth: a round terrace, high in the south, level with the grass in the north-east
    R = 5.5; s.add(lathe([(R + 0.45, -5.2), (R, 0.0)], 40, (1, 1, 1)), "stone_wall", "#f0eadc"); s.add(lathe([(R + 0.10, 0.0), (R + 0.10, -0.16), (R - 0.02, -0.16)], 40, (1, 1, 1), crease=20), "flag", "#efe8da"); s.add(prism([(math.sin(a) * (R + 0.1), math.cos(a) * (R + 0.1)) for a in np.arange(40) * TAU / 40], -0.1, 0.0), "flag", "#f2ece0"); s.hard(lathe([(R + 0.45, -5.2), (R + 0.1, -0.1), (R + 0.1, 0.0), (0, 0.0)], 20, (1, 1, 1)), "stone")
    # its low wall to the south, broad enough to sit on, open where the steps come
    for a0, a1 in ((-100, -36), (-14, 52)):
        a = np.arange(a0, a1 + 1, 8.0) * DEG; pts = [s.w(ring_at(q, R - 0.22, 0.0)) for q in a]; parapet(d, 0, 0, 1, pts=pts, h=0.5, thick=0.42, real=2, tint="#f0eadc")
    # the shaft: white, with a coral band that somebody has been painting since 1988, and is not done with
    white = "#f6f1e6"; y0, y1, y2, y3 = 1.25, 6.1, 9.9, 13.6
    s.add(lathe([(2.98, 0.0), (2.98, 0.35), (2.86, 0.42), (2.80, 1.16), (2.66, 1.25)], 28, (1, 1, 1), crease=30), "stone_wall", "#e9e2d2")
    L = lambda a, b, n: [(float(rt(y)), y) for y in np.linspace(a, b, n)]
    s.add(lathe(L(y0, y1, 5), 28, (1, 1, 1)), "plaster", white, longest=2.6); s.add(lathe(L(y2, y3, 4), 28, (1, 1, 1)), "plaster", white, longest=2.6)
    new = 118 * DEG   # this far he has come round it, from where the scaffold begins
    s.add(lathe(L(y1, y2, 4), 12, (1, 1, 1), a0=OUT_H - 1.45, a1=OUT_H - 1.45 + new), "plaster", "#d8553a", longest=2.6); s.add(lathe(L(y1, y2, 4), 18, (1, 1, 1), a0=OUT_H - 1.45 + new, a1=OUT_H - 1.45 + TAU), "plaster", "#d9917a", longest=2.6)
    for y in (y1, y2):
        s.add(lathe([(float(rt(y)) - 0.01, y - 0.09), (float(rt(y)) + 0.07, y - 0.07), (float(rt(y)) + 0.07, y + 0.07), (float(rt(y)) - 0.01, y + 0.09)], 28, (1, 1, 1), crease=30), "plaster", white, longest=3.0)
    s.hard(lathe([(2.98, 0.0), (2.98, 0.4), (2.66, 1.25), (float(rt(6)), 6.0), (float(rt(14)), 14.0)], 16, (1, 1, 1)), "plaster")
    # under the walk it grows wider, in two steps, on stone hands
    s.add(lathe([(float(rt(13.6)), 13.55), (float(rt(13.6)) + 0.10, 13.62), (float(rt(13.6)) + 0.10, 13.78), (2.02, 13.98), (2.02, 14.12), (2.36, 14.30), (2.36, 14.44)], 28, (1, 1, 1), crease=30), "plaster", white)
    for i in range(14):
        a = (i + 0.5) * TAU / 14; s.add(sweep([ring_at(a, rt(13.2) - 0.05, 13.0), ring_at(a, rt(13.2) + 0.22, 13.5), ring_at(a, 2.4, 14.05), ring_at(a, 2.84, 14.40)], box_profile(0.16, 0.26, 0.03), (1, 1, 1), up=(0, 1, 0)), "plaster", "#efe7d6", longest=3.0)
    G = GALLERY; s.add(lathe([(2.2, G - 0.16), (2.98, G - 0.16), (3.0, G - 0.12), (3.0, G), (1.2, G)], 36, (1, 1, 1), crease=30), "flag", "#efe8da"); s.hard(lathe([(2.0, G - 0.6), (3.0, G - 0.16), (3.0, G), (0, G)], 18, (1, 1, 1)), "stone")
    # its rail, open where the ladder comes up and where the wire begins
    lad = LAD; zi = -4.4 * DEG
    for a0, a1 in ((lad + 9 * DEG, zi - 14 * DEG), (zi + 14 * DEG, lad - 24 * DEG + TAU)):
        n = max(2, round((a1 - a0) / (17 * DEG))); rail(s, [ring_at(a, 2.84, G) for a in np.linspace(a0, a1, n + 1)], 1.0, "iron", 0.95, "#4a4542", mid=2)
    # the lantern: a drum, panes, the lens, a coral hat, the fish that knows where the wind is
    s.add(lathe([(1.34, G), (1.34, G + 0.62), (1.44, G + 0.66), (1.44, G + 0.76), (1.2, G + 0.76)], 24, (1, 1, 1), crease=30), "metal", white); yb, yt = G + 0.76, G + 2.78
    for i in range(10):
        a = i * TAU / 10; s.add(beam(ring_at(a, 1.27, yb), ring_at(a, 1.27, yt), 0.05, 0.07, (1, 1, 1), ch=0.008, up=ring_at(a, 1, 0)), "metal", white, longest=4.0)
    a = (np.arange(11)) * TAU / 10
    for y in (yb + 0.03, (yb + yt) / 2, yt - 0.03):
        s.add(sweep([ring_at(q, 1.27, y) for q in a], box_profile(0.05, 0.05, 0.006), (1, 1, 1), up=(0, 1, 0), cap=(False, False)), "metal", white, longest=4.0)
    s.add(lathe([(1.245, yb), (1.245, yt)], 10, (1, 1, 1), crease=10), "plaster", "#d7ebe6", mat="glass", both=True, cast=False, gloss=1.0, longest=9.0)
    rib = [(0.0, yb + 0.1)]
    for i in range(12):
        y = yb + 0.14 + 0.145 * i; r = 0.60 - 0.30 * abs((i - 5.5) / 6) ** 2.2; rib += [(r - 0.05, y), (r, y + 0.07), (r - 0.05, y + 0.14)]
    s.add(lathe(rib + [(0.0, yb + 1.95)], 16, (1, 1, 1), crease=24), "plaster", "#ffe9b8", glow=1.0, gloss=0.8, cast=False); s.add(lathe([(0.0, yb - 0.02), (0.42, yb - 0.02), (0.34, yb + 0.16), (0, yb + 0.16)], 12, (1, 1, 1)), "metal", "#b58c3a", small=True)
    s.lamp((0, LAMP[1] - TOWER[1], 0), "#ffe6b0", 1.0, 3.2)
    s.add(lathe([(1.18, yt + 0.02), (1.62, yt - 0.02), (1.62, yt + 0.06), (1.30, yt + 0.32), (0.86, yt + 0.72), (0.42, yt + 1.02), (0.17, yt + 1.14), (0.17, yt + 1.32), (0.0, yt + 1.36)], 24, (1, 1, 1), crease=26), "metal", "#c94b34"); s.hard(lathe([(1.34, G), (1.34, yt), (1.62, yt), (1.3, yt + 0.32), (0.42, yt + 1.02), (0, yt + 1.2)], 12, (1, 1, 1)), "metal", SMOOTH)
    s.add([beam(ring_at(q, 1.6, yt + 0.09), ring_at(q, 0.2, yt + 1.14), 0.05, 0.05, (1, 1, 1), ch=0.01) for q in np.arange(8) * TAU / 8] if False else [], "metal", "#b8412c"); s.add(ball(0.17, (1, 1, 1), sides=10, rings=6, at=(0, yt + 1.46, 0)), "metal", "#d9a53a"); s.add(pole((0, yt + 1.4, 0), (0, yt + 2.2, 0), 0.025, (1, 1, 1), sides=6, segs=1), "metal", IRON)
    f = np.array([(0.62, 0.0), (0.40, 0.16), (0.06, 0.2), (-0.3, 0.07), (-0.62, 0.23), (-0.5, 0.0), (-0.62, -0.23), (-0.3, -0.07), (0.06, -0.18), (0.40, -0.14)]); g = prism(f, -0.015, 0.015); g.xf(RX(-math.pi / 2)); g.xf(RY(0.5), (0, yt + 2.2, 0)); s.add(g, "metal", "#d9a53a", gloss=0.6)
    # a door, three windows on the way up, a lamp, a sign with the year
    r_ = float(rt(1.6)); m = s.sub(ring_at(front, 2.62, 0.0), front); m.box(-0.78, 0.78, 0.0, 2.75, -0.5, 0.18, "plaster", white, 0.05); m.put("door_panel_flat", (0, 0.18, 0.185), 0, 1.0, "#3f8f86"); m.box(-0.75, 0.75, -0.02, 0.18, 0.1, 0.75, "flag", "#efe8da", 0.03); m.add(words("1888", 0.2, 0.012).at(0, 2.56, 0.187), "metal", "#5b5349", small=True); m.put("lamp_wall", (0.62, 2.35, 0.18), 0, 0.8); m.lamp((0.62, 2.22, 0.52), power=1.0)
    for a, y, name in ((front + 0.05, 4.3, "window_small_flat"), (front - 1.9, 7.4, "window_small_flat"), (front + 0.15, 11.2, "window_round_flat"), (OUT_H + 1.9, 3.4, "window_small_flat_dark")):
        w = s.sub(ring_at(a, float(rt(y + 0.4)) - 0.03, y), a); w.put(name, (0, 0, 0.06)); w.add([cube(*q, 0.015) for q in ((-0.42, 0.42, -0.12, -0.02, -0.1, 0.14),)], "flag", "#efe8da")
    # what he left when he went for more paint
    s.spot("fyren", "photo", ring_at(-0.9, 2.2, G), -1.2, "Fyren. The light has been out twice: once for the war, once for the herring"); s.spot("fyren-racke", "lean", ring_at(0.9, 2.45, G), 0.9); s.spot("fyren-mur", "sit", ring_at(-1.05, R - 0.22, 0.5), -1.05); s.spot("fyren-mur-2", "sit", ring_at(0.62, R - 0.22, 0.5), 0.62)
    s.put("bench", ring_at(2.75, 3.55, 0), 2.75, 1, "#e0d3b0"); s.spot("fyren-bank", "sit", ring_at(2.75, 3.55, 0.45), 2.75); s.put("telescope", ring_at(-1.75, 4.7, 0), -1.75); s.put("lamp_post", ring_at(-2.6, 4.9, 0), 0.5); s.lamp(ring_at(-2.6, 4.9, 3.2), power=1.6); s.put("pot_agave", ring_at(front + 0.42, 3.5, 0), 0.4); s.put("pot_geranium", ring_at(front - 0.40, 3.35, 0), 1.0)
    tufts(d, [s.w(ring_at(a * DEG, R + 0.4, 0)) for a in range(178, -183, -12)], seed=5, skip=0.35, off=0.10, but=[(*s.w(ring_at(a * DEG, R + 0.5, 0))[[0, 2]], 1.5) for a in (-25, 75, 105, 135)])
    d.named("fyren", "Fyren", TOWER[0], TOWER[2], 24, "Nineteen metres, one lamp, and a keeper who says it is mostly the lamp.")
    return s


# (over the plinth, from, to: degrees from the way to the house, how far out)
LEVELS = [(2.30, -92, -40), (4.60, -34, 34), (6.90, 40, 98), (9.20, 104, 160)]


def scaffold(d):
    """Round the band: four floors of planks, each a climb over the last."""
    s = Site(d, TOWER); hand = Hand(311); ro = 3.95; W_ = lambda q: OUT_H + q * DEG
    ends = sorted({q for _, a, b in LEVELS for q in (a, b)}); top = {}
    for y, a, b in LEVELS:
        for q in (a, b, (a + b) / 2):
            top[q] = max(top.get(q, 0), y + 1.15)
    for q, y in top.items():
        for r, h in ((ro - 0.02, y), (float(rt(y - 1.2)) + 0.30, y - 0.9)):
            lo = ring_at(W_(q), max(r, 3.14), 0.0); hi = ring_at(W_(q), r, h); s.add(pole(lo, hi, 0.052, (1, 1, 1), sides=7, segs=2, wob=0.012, seed=int(q * 7 + r * 3) % 97, taper=(1.05, 0.9)), "timber", hand.tone(lin("#d9c39a"), 0.07), along=(0, 1, 0), longest=3.0)
            if r > 3:
                s.block(lo[0] - 0.05, lo[0] + 0.05, 0, h, lo[2] - 0.05, lo[2] + 0.05, "wood", SMOOTH)
    for k, (y, a, b) in enumerate(LEVELS):
        r0 = float(rt(y)) + 0.10; arc_floor(s, W_(a), W_(b), r0, ro - 0.06, y, "planks", hand.tone(lin("#d8c8a8"), 0.06), 0.05)
        for q in (a, (a + b) / 2, b):   # what carries it
            s.add(beam(ring_at(W_(q), r0 - 0.05, y - 0.10), ring_at(W_(q), ro + 0.14, y - 0.10), 0.09, 0.09, (1, 1, 1), ch=0.012), "timber", hand.tone(lin("#cdb58a"), 0.07), along=ring_at(W_(q), 1, 0), small=True)
        for u, v in ((a, (a + b) / 2), ((a + b) / 2, b)):
            p, q = ring_at(W_(u), ro - 0.02, y), ring_at(W_(v), ro - 0.02, y)
            if k != 1:   # towards the house there is no rail: that is where one comes in
                rail(s, [p, q], 0.95, "wood", 9.0, "#d9c39a", mid=1, solid=True, ends=(False, False))
            if k:   # a brace
                s.add(beam(ring_at(W_(u), ro + 0.06, y - 2.1), ring_at(W_(v), ro + 0.06, y - 0.2), 0.04, 0.10, (1, 1, 1), ch=0.01), "timber", hand.tone(lin("#cdb58a"), 0.07), along=q - p, small=True)
    # paint, what one paints with, and an answer to the question everybody asks
    y = LEVELS[2][0]; s.put("paint_tins", ring_at(W_(70), 3.5, y), W_(70)); s.put("bucket", ring_at(W_(84), 3.55, y), 0.4, 1, "#d8553a"); s.put("stool", ring_at(W_(56), 3.4, y), 1.0); s.spot("malaren", "work", ring_at(W_(64), 3.15, y), W_(64) + math.pi); s.put("paint_tins", ring_at(W_(10), 3.6, LEVELS[1][0]), W_(10) + 1.0)
    m = s.sub(ring_at(W_(-62), ro + 0.02, LEVELS[0][0] - 0.75), W_(-62)); m.add(cube(-0.85, 0.85, -0.3, 0.3, -0.02, 0.02, 0.012), "painted", "#f2e9d2", along=(1, 0, 0), both=False); m.add(words("NYMÅLAT", 0.24, 0.01).at(0, 0.09, 0.026), "metal", "#c8382a", small=True); m.add(words("(SEDAN 1988)", 0.13, 0.008).at(0, -0.15, 0.026), "metal", TAR, small=True)
    s.spot("malaren-skylt", "sign", ring_at(W_(-62), 5.0, 0.0), wrap(W_(-62) + math.pi), "Wet paint. Since 1988: he is thorough")
    lad = LAD; R_ = 3.44; ladder(s, math.sin(lad) * R_, LEVELS[3][0], GALLERY, math.cos(lad) * R_, wrap(lad + math.pi / 2), over=1.0, tint="#e9e2d4", layer="metal"); on_ = np.array([math.cos(lad), 0, -math.sin(lad)])
    for y in (11.0, 13.2):   # held off the wall by two arms
        for r in (R_ - 0.2, R_ + 0.2):
            s.add(beam(ring_at(lad, r, y), ring_at(lad, rt(y), y) + on_ * 0.5, 0.03, 0.03, (1, 1, 1), ch=0.004), "metal", IRON, small=True)
    # the wire to the needle, and what it hangs in
    a, b = np.array(ZIP_A), np.array(ZIP_B); w = Site(d); hook = np.array(TOWER) + ring_at(-4.4 * DEG, 1.5, GALLERY + 2.62); w.add(rope([hook, a, b, b + (b - a) / np.linalg.norm(b - a) * 3.0 + [0, 0.35, 0]], 0.018, (1, 1, 1), 5), "metal", "#5b5854", small=False, longest=6.0); d.line("zip", a, b); w.add(torus(0.09, 0.018, 10, 5).at(*hook), "metal", IRON, small=True)
    s.add([beam(ring_at(-4.4 * DEG + q, 1.45, GALLERY + 2.5), ring_at(-4.4 * DEG + q * 0.3, 2.3, GALLERY + 2.62), 0.05, 0.05, (1, 1, 1), ch=0.006) for q in (-0.35, 0.35)], "metal", IRON, small=True)
    return s


# ----------------------------------------------------------------------
# the keeper's house
# ----------------------------------------------------------------------
def gable_roof(s, x0, x1, z0, z1, y, rise, over=0.45, end=0.35, layer="rooftile", tint="#ffffff", thick=0.14, ridge=True, edge="#efe6d2", seed=0):
    """Two slopes of tiles over a house whose long way is x: y where its walls end, rise to the ridge. Solid, its ridge flat enough to run on."""
    hand = Hand(seed + 401); zm = (z0 + z1) / 2; k = rise / ((z1 - z0) / 2)
    for s_ in (1, -1):
        zo = (z1 if s_ > 0 else z0) + s_ * over; lo = np.array([(x0 - end, y + rise, zm), (x1 + end, y + rise, zm), (x1 + end, y - over * k, zo), (x0 - end, y - over * k, zo)]); up = np.array([0, thick * math.sqrt(1 + k * k), 0]); g = hexa(lo, lo + up); s.add(g, layer, tint, along=(0, -k, float(s_))); s.hard(g, "tile")
        for x in (x0 - end, x1 + end):
            s.add(beam((x, y + rise + 0.02, zm), (x, y - over * k + 0.02, zo), 0.07, 0.24, (1, 1, 1), ch=0.012), "painted", edge, along=(0, -k, float(s_)))
        s.add(beam((x0 - end, y - over * k + 0.0, zo), (x1 + end, y - over * k + 0.0, zo), 0.05, 0.16, (1, 1, 1), ch=0.01), "painted", edge, along=(1, 0, 0))
    if ridge:
        n = int((x1 - x0 + 2 * end) / 0.42); l = (x1 - x0 + 2 * end) / n; t = y + rise + thick
        for i in range(n):
            x = x0 - end + l * i; s.add(lathe([(0.17, 0.0), (0.15, l + 0.05)], 8, (1, 1, 1), a0=-math.pi / 2, a1=math.pi / 2).xf(np.array([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]]), (x, t - 0.03, zm)), layer, hand.tone(lin("#f4e6da"), 0.08), along=(0, 0, 1), small=True)
        s.block(x0 - end, x1 + end, t - 0.25, t + 0.12, zm - 0.24, zm + 0.24, "tile")


def house(d):
    s = Site(d, H_AT, H_YAW); hand = Hand(321); W, D, H = 4.4, 2.6, 2.55; lime = "#f3ead8"
    s.box(-W - 0.12, W + 0.12, -2.2, 0.0, -D - 0.12, D + 0.12, "stone_wall", "#ece5d6", 0.04)
    for q in ((-W, W, D - 0.3, D), (-W, W, -D, -D + 0.3), (-W, -W + 0.3, -D, D), (W - 0.3, W, -D, D)):
        s.box(q[0], q[1], -0.02, H, q[2], q[3], "plaster_worn" if q[3] == -D + 0.3 else "plaster", lime, 0.03); s.add(cube(q[0] - 0.015, q[1] + 0.015, 0.0, 0.52, q[2] - 0.015, q[3] + 0.015, 0.012), "plaster", "#7fb3a8")
    for x, s_ in ((-W, -1), (W, 1)):
        g = prism([(-D, 0), (D, 0), (0, 1.75)], -0.15, 0.15); g.xf(RX(-math.pi / 2)); g.xf(RY(math.pi / 2), (x - 0.15 * s_, H, 0)); s.add(g, "plaster", lime)
    gable_roof(s, -W, W, -D, D, H - 0.02, 1.78, seed=1)
    # the veranda: flags, four posts, a roof one can get on to
    s.box(-W - 0.12, W + 0.12, -2.6, -0.12, D, D + 2.15, "flag", "#efe8da", 0.04); s.box(-0.9, 1.1, -2.6, -0.30, D + 2.1, D + 2.6, "flag", "#e6decd", 0.04)
    for x in (-W + 0.15, -1.45, 1.55, W - 0.15):
        s.add(beam((x, -0.12, D + 1.9), (x, 2.08, D + 1.9), 0.13, 0.13, (1, 1, 1), ch=0.02), "painted", "#4f9a90", along=(0, 1, 0)); s.block(x - 0.07, x + 0.07, -0.12, 2.1, D + 1.83, D + 1.97, "wood", SMOOTH); s.add([beam((x, 1.72, D + 1.9), (x + 0.36 * q, 2.06, D + 1.9), 0.07, 0.08, (1, 1, 1), ch=0.012) for q in (-1, 1)], "painted", "#4f9a90", small=True)
    s.add(beam((-W - 0.1, 2.14, D + 1.9), (W + 0.1, 2.14, D + 1.9), 0.13, 0.15, (1, 1, 1), ch=0.02), "painted", "#4f9a90", along=(1, 0, 0)); lo = np.array([(-W - 0.35, 2.72, D - 0.02), (W + 0.35, 2.72, D - 0.02), (W + 0.35, 2.19, D + 2.2), (-W - 0.35, 2.19, D + 2.2)]); g = hexa(lo, lo + [0, 0.12, 0]); s.add(g, "rooftile", "#fff3ea", along=(0, -0.24, 1)); s.hard(g, "tile"); s.add(beam((-W - 0.35, 2.20, D + 2.2), (W + 0.35, 2.20, D + 2.2), 0.05, 0.14, (1, 1, 1), ch=0.01), "painted", "#efe6d2", along=(1, 0, 0)); s.add([beam((x, 2.68, D), (x, 2.18, D + 2.15), 0.07, 0.11, (1, 1, 1), ch=0.012) for x in np.linspace(-W + 0.2, W - 0.2, 8)], "timber", OLDWOOD, along=(0, -0.24, 1), small=True)
    # openings
    s.put("door_half_flat", (0.1, 0.0, D), 0, 1.0, "#3f8f86"); s.put("doorstep", (0.1, -0.12, D), 0); [(s.put("window_tall_flat", (x, 0.85, D)), s.put("shutters_tall_open", (x, 0.85, D + 0.01), 0, 1, "#4f9a90")) for x in (-2.6, 2.75)]; m = s.sub((W, 0, 0), math.pi / 2); m.put("window_tall_flat", (0.3, 0.85, 0)); m.put("shutters_tall_half", (0.3, 0.85, 0.01), 0, 1, "#4f9a90"); m.put("window_round_flat", (0, 2.75, 0.0), 0, 0.9); m.put("bicycle_lean", (-1.35, m.gy(-1.35, 0.25) - 0.02, 0.2), 0.03); n = s.sub((0, 0, -D), math.pi); n.put("window_small_flat", (-2.0, 1.1, 0)); n.put("window_small_flat_dark", (1.6, 1.1, 0)); n.put("door_plain_flat", (3.2, 0, 0), 0, 0.95, "#8a6a4c"); k = s.sub((-W, 0, 0), -math.pi / 2); k.put("window_small_flat", (-0.9, 1.1, 0)); k.put("shutters_small_open", (-0.9, 1.1, 0.01), 0, 1, "#4f9a90")
    s.put("chimney_a", (2.6, H + 1.0, -1.05), 0.0, 1.0); s.put("aerial_b", (-3.4, H + 1.4, -0.5), 0.6)
    # what stands on it: his chair, her chair, coffee, and what he is mending
    y = -0.12; s.put("chair_wicker", (-2.9, y, D + 0.8), 0.25); s.put("chair_wicker", (-1.75, y, D + 0.75), -0.2); s.put("table_cafe", (-2.3, y, D + 1.25), 0.2, 0.9); s.put("cups", (-2.3, y + 0.67, D + 1.25), 0.4); s.put("net_heap", (2.7, y, D + 1.0), 0.3, 0.7); s.put("stool", (1.9, y, D + 1.2), 0.3); s.put("radio", (2.75, 0.86, D + 0.22), 0.1); s.put("lamp_wall", (0.95, 2.2, D), 0, 0.85); s.lamp((0.95, 2.05, D + 0.4), power=1.2); s.put("lifebuoy", (-1.35, 1.5, D + 0.01)); s.put("hammock", (W - 1.75, 1.55, D + 1.86), 0.0, 0.9) if False else None; s.put("cat_bowl", (0.95, y, D + 0.3)); s.put("broom", (1.35, y, D + 0.02)); s.put("pot_geranium", (-0.75, y, D + 1.95), 0.3); s.put("pot_geranium", (1.0, y, D + 1.95), 1.2, 0.9); s.put("pot_herbs", (-2.6, 0.80, D + 0.10)); s.put("letter_box", (-0.2, s.gy(-0.2, D + 5.0), D + 5.0), 0.2, 1, "#d9684c")
    s.spot("fyrvaktaren", "talk", (0.35, y, D + 1.45), 0.25, "Fyrvaktaren"); s.spot("fyren-veranda", "sit", (-1.75, y + 0.42, D + 0.8), -0.2); s.add(words("FYRBORG", 0.2, 0.014).at(0.1, 2.42, D + 0.012) if False else words("FYRBORG", 0.17, 0.012).at(0.1, 2.33, D + 0.01), "metal", "#5b5349", small=True)
    d.cut("bougain_a", s.w((W - 0.1, 1.7, D + 1.98)), H_YAW, scale=1.0, bow=0.15); d.cut("bougain_a", s.w((W + 0.05, 1.0, D + 1.7)), H_YAW + 0.9, scale=0.85, bow=0.12, turn=0.7); d.cut("bougain_a", s.w((W - 0.7, 2.3, D + 2.02)), H_YAW + 0.1, scale=0.8, bow=0.12, turn=-0.5); d.cut("leaves_a", s.w((W, 0.5, D + 1.95)), H_YAW + 0.4, scale=0.8, bow=0.1, tint=lin("#7fae52")); d.cut("creeper", s.w((-W - 0.02, 1.3, 0.8)), H_YAW - math.pi / 2, scale=1.1, bow=0.05)
    tufts(d, [s.w((x, 0, z)) for x, z in ((-W, D + 2.0), (-W, -D), (W, -D), (W, D + 2.0))], seed=6, skip=0.35, names=("grass_a", "flowers_a", "flowers_b", "grass_b", "fern"), but=[(*s.w((-3.2, 0, -D))[[0, 2]], 0.9)])
    # beside the wall to the tower: a barrel under the pipe, wood, a ladder nobody took in
    s.put("barrel", (-W - 0.45, s.gy(-W - 0.45, D - 0.3), D - 0.3), 0.3); s.put("crate_stack", (-3.4, y, D + 0.4), 0.05, 1, "#e6d3ac"); s.put("anchor", (3.75, y, D + 0.01), 0.0, 0.9)
    return s


def garden(d):
    """Behind dry walls, out of the wind: what a man grows who has all day and all night."""
    w = Site(d); hand = Hand(331); G = [(-489.0, 5.0), (-489.6, 13.0), (-483.0, 16.6), (-474.5, 15.0), (-468.6, 9.0), (-467.6, 0.5), (-471.0, -4.6)]; k = dict(h=1.05, thick=0.52, real=0.3, piece=2.6, tint="#efe9db")
    drystone(w, G[:3], seed=31, **k); drystone(w, [G[2], (-480.4, 16.1)], seed=32, **k); drystone(w, [(-477.9, 15.6), G[3]] + G[4:], seed=33, **k); w.put("gate_field", (-479.15, ground(-479.15, 15.85) - 0.03, 15.85), 0.18, 0.86)
    s = Site(d, (-478.5, 0, 6.5), 0.15); y = lambda x, z: s.gy(x, z)
    for i, (x, z) in enumerate(((-4.6, -1.2), (-4.4, 1.3), (-4.8, 3.8), (3.2, 5.6))):
        s.put("tomato_bed", (x, y(x, z) - 0.03, z), 0.05 * i)
    for r in range(4):   # cabbages, and what likes cabbages
        for c in range(6):
            x, z = 0.4 + c * 0.62 + hand.g(0.05), -0.5 + r * 0.95 + hand.g(0.05); q = s.w((x, 0, z)); g = ground(q[0], q[2])
            a0 = hand.u(0, TAU); k = hand.u(0.8, 1.15)   # a cabbage: a tight heart, and leaves that lie open round it
            w.add(ball(0.095 * k, (1, 1, 1), sides=8, rings=6, at=(q[0], g + 0.09 * k, q[2])), "moss", hand.tone(lin("#cfe6b4"), 0.06), small=True)
            for t in range(5):
                a = a0 + t * TAU / 5; o = np.array([math.sin(a), 0, math.cos(a)]); v = np.array([-o[2], 0, o[0]]); c = np.array([q[0], g, q[2]]); P = np.array([[c + o * 0.05 * k + [0, 0.03, 0] + v * e * 0.05 * k, c + o * 0.17 * k + [0, 0.12 * k + 0.02 * abs(e), 0] + v * e * 0.13 * k, c + o * 0.27 * k + [0, 0.10 * k + 0.03 * abs(e), 0] + v * e * 0.10 * k] for e in (-1, 0, 1)]); w.add(sheet(P, (1, 1, 1)), "moss", hand.tone(lin(("#9cc184", "#b3d29a")[t % 2]), 0.07), both=True, small=True)
    s.put("pot_lemon", (6.8, y(6.8, 1.5), 1.5), 0.3); s.put("pot_lemon", (-7.6, y(-7.6, 0.2), 0.2), 1.0, 0.9); s.put("watering_can", (0.2, y(0.2, 3.6), 3.6), 0.6); s.put("washing_line_b", (4.8, y(4.8, -3.4) + 1.9, -3.4), -0.3); [s.add(pole((x, y(x, z) - 0.4, z), (x, y(4.8, -3.4) + 1.95, z), 0.05, (1, 1, 1), sides=7, segs=1), "timber", OLDWOOD, along=(0, 1, 0)) for x, z in ((4.8 - 2.5 * math.cos(0.3), -3.4 - 2.5 * math.sin(0.3)), (4.8 + 2.5 * math.cos(0.3), -3.4 + 2.5 * math.sin(0.3)))]
    s.put("water_tank_low", (-8.6, y(-8.6, 4.6), 4.6), 1.6); s.put("pigeon_loft", (7.6, y(7.6, -5.2), -5.2), -1.1, 1, "#e9f0e6"); s.put("bench_wood", (2.2, y(2.2, 4.3), 4.3), 3.2); s.spot("fyren-tradgard", "work", (-3.0, y(-3.0, 0.2), 0.2), -1.5); s.spot("fyren-tradgard-bank", "sit", (2.2, y(2.2, 4.3) + 0.45, 4.3), 3.2)
    for i, (x, col) in enumerate(((1.3, "#e8b54a"), (2.2, "#7fa8bf"), (3.1, "#d9684c"))):   # bees
        z = 7.6 - 0.1 * i; b = s.sub((x, y(x, z), z), 3.1 + 0.1 * i); b.add([cube(-0.27, 0.27, 0.16, 0.42, -0.24, 0.24, 0.012), cube(-0.27, 0.27, 0.43, 0.66, -0.24, 0.24, 0.012)], "painted", col, along=(1, 0, 0)); b.add(cube(-0.31, 0.31, 0.66, 0.71, -0.28, 0.28, 0.012), "tin", "#dfe3df"); b.add([beam((q * 0.2, -0.2, e * 0.17), (q * 0.2, 0.17, e * 0.17), 0.05, 0.05, (1, 1, 1), ch=0.008) for q in (-1, 1) for e in (-1, 1)], "timber", OLDWOOD, small=True); b.add(cube(-0.14, 0.14, 0.165, 0.2, 0.235, 0.30, 0.005), "timber", TAR, small=True); b.block(-0.3, 0.3, 0, 0.7, -0.27, 0.27, "wood")
    for i in range(34):   # flowers along the foot of the wall
        a = hand.u(0, len(G) - 1.001); j = int(a); p = np.array(G[j]) + (np.array(G[j + 1]) - np.array(G[j])) * (a - j); inn = unit(np.array([-478.5, 5.0]) - p); p = p + inn * hand.u(0.45, 1.0); d.cut(("flowers_a", "flowers_b", "grass_a", "fern")[i % 4], (p[0], ground(*p) - 0.04, p[1]), math.atan2(*inn) + hand.g(0.5), scale=hand.u(0.8, 1.25), pin="foot", cells=(2, 3), tint=hand.tone(lin("#f0f2da"), 0.06))
    d.named("tradgarden", "Trädgården", -478, 7, 11, "Tomatoes, bees, and no visitors before ten.")
    return w


# ----------------------------------------------------------------------
# Hällen: basalt, grown and not carved
# ----------------------------------------------------------------------
def rock_height(x, z):
    """How high the shelf is there, before it is broken into columns: level in the middle, a grandstand to the west (Långdans), big steps to the landing in the east."""
    y = 10.25 - 0.040 * (z - 52)
    west = np.clip((-511.5 - x) / 2.05, 0, None); y = y - 0.45 * np.floor(west)
    return y


class Rock:
    """The columns: who stands where, how high, on what."""

    def __init__(self):
        h = Hand(201); st = scatter(h, -540.0, -462.0, 46.0, 112.0, 2.12, 0.25); x, z = st.T; n = len(st); far = np.abs(st).max() + 5; self.all = cells(st - [-500, 78], np.ones(n, bool), 90.0)
        poly = {i: np.array([p for p, q, o in e]) + [-500, 78] for i, e in self.all.items()}; lo = np.array([poly[i].min(0) if i in poly and len(poly[i]) > 2 else (0, 0) for i in range(n)]); hi = np.array([poly[i].max(0) if i in poly and len(poly[i]) > 2 else (0, 0) for i in range(n)])
        g = np.array([max(ground(p[:, 0], p[:, 1])) if (p := poly.get(i)) is not None and len(p) > 2 else 99 for i in range(n)]); wob = lambda a, k: fbm(np.stack([x * k, 0 * x, z * k], 1), 2, a)
        head = rock_height(x, z) + np.array([0, 0, 0, 0.12, -0.12, 0.2, -0.2])[(h.u(0, 7, n)).astype(int)]; foot = np.full(n, -4.6); south = 83.6 + 1.6 * wob(5, 0.08) - 0.10 * np.clip(-512 - x, 0, 30)
        keep = (z < south) & (x > -533.5 + 2.0 * wob(8, 0.11)) & (x < -486.0) & (z > 48.5)
        # to the east it goes down in steps as high as a man can reach, to a shelf that lies just over the sea
        e = (x >= -486.0) & (x < -466.5) & (z > 80.4) & (z < 88.0 + 0.8 * wob(3, 0.2)); step = np.select([x < -483.6, x < -481.4], [6.1, 3.7], SHELF); step = np.where(z < 84.3, SHELF, step); head = np.where(e, step, head); keep |= e
        # the arch that fell: what is left of it stands out from the front, over nothing, with one foot in the sea
        a = (np.abs(x + 502.0) < 2.75) & (z >= south) & (hi[:, 1] < 95.3); head = np.where(a, 8.95 + 0.08 * np.sign(h.g(1, n)), head); foot = np.where(a, np.where(z < 91.6, 6.9 - 2.4 * np.clip((z - 88.3) / 3.6, -1, 1) ** 2, -4.6), foot); keep |= a
        # Nålen
        r = np.hypot(x - NEEDLE[0], z - NEEDLE[2]); q = (r < 4.9) & (lo[:, 1] > 98.35); keep |= q; core = r < 2.55; head = np.where(q, np.where(core, NEEDLE[1], np.where(z < NEEDLE[2] - 1.2, 8.75, np.select([x > NEEDLE[0] + 1.5, x < NEEDLE[0] - 1.5], [6.4, 4.6], 2.6))), head); foot = np.where(q, -5.0, foot)
        self.needle, self.arch_ = q, a
        keep &= (head > g + 0.10); self.st, self.keep, self.head, self.foot, self.ground, self.poly, self.hand = st, keep, head, foot, g, poly, h; foot = np.where(keep & (g > foot + 1.5) & ~a, g - 1.2, foot); self.foot = foot

        best = None
        for i in np.nonzero(keep & (head > 8) & (x > -491) & (x < -484) & (z > 79.5) & (z < 84.5))[0]:
            m = poly[i].mean(0)
            for p_, q_, o_ in self.all[i]:
                p_, q_ = p_ + [-500, 78], q_ + [-500, 78]; n_ = unit(np.array([q_[1] - p_[1], -(q_[0] - p_[0])])); c = (p_ + q_) / 2; n_ = n_ if n_ @ (c - m) > 0 else -n_; l = np.linalg.norm(p_ - q_)
                if (o_ >= 0 and keep[o_] and head[o_] > 3) or l < 0.7:
                    continue
                s = 2.0 * n_[0] + 0.25 * c[0] - 0.35 * abs(c[1] - 82.4)
                if best is None or s > best[0]:
                    best = (s, c, n_, head[i])
        self.rope_at, self.rope_out, self.rope_top = best[1], best[2], float(best[3])   # the middle of its side, the way out, its top

    def top(self, x, z):
        """The height of what one stands on there."""
        i = int(np.argmin(np.hypot(self.st[:, 0] - x, self.st[:, 1] - z))); return float(max(self.head[i], ground(x, z))) if self.keep[i] else ground(x, z)

    def mid(self, x, z):
        i = int(np.argmin(np.where(self.keep, np.hypot(self.st[:, 0] - x, self.st[:, 1] - z), 1e9))); p = self.poly[i].mean(0); return np.array([p[0], self.head[i], p[1]])


ROCK = Rock()


def hallen(d):
    R = ROCK; w = Site(d); h = Hand(205); n = len(R.st); kind = np.zeros(n, int); u = h.u(0, 1, n); green = fbm(np.stack([R.st[:, 0] * 0.12, 0 * u, R.st[:, 1] * 0.12], 1), 2, 6)
    kind = np.where(R.head < 3.5, 0, np.where(u + 0.55 * green + (R.st[:, 1] < 58) * 0.35 > 0.80, 2, np.where(u + 0.3 * green > 0.42, 1, 0)))   # rock, moss, turf
    off = np.array([-500, 78]); g = columns(h, R.st - off, R.keep, R.foot, R.head, lambda p: p + np.array([off[0], 0, off[1]]), 2.6, lambda i: kind[i] == 0, 7, 0.16, low=-4.4, sea=True, slip=0.022)
    # the colours the columns have by themselves are dark: here they only say how one differs from the next, and what the sea and the lichen do
    y = g.p[:, 1]; c = g.c / np.maximum(g.c.mean(1, keepdims=True), 1e-4); lum = g.c.mean(1); lum = lum / np.median(lum); q = fbm(g.p * 0.35, 3, 11); l2 = fbm(g.p * 0.9, 2, 13); up = g.n[:, 1]
    k = np.clip(1.04 * lum ** 0.6, 0.62, 1.0)[:, None] * (0.75 + 0.25 * c); dry = smooth(1.4, 3.4, y + 0.6 * q); k = mix(k, k * lin("#ffd9a0") * 1.08, np.clip(smooth(0.10, 0.55, q + 0.4 * l2), 0, 1) * 0.55 * dry); k = mix(k, k * lin("#cfe08f"), np.clip(smooth(0.0, 0.5, -q + 0.5 * l2), 0, 1) * 0.5 * smooth(4, 8, y)); wet = 1 - smooth(0.3, 1.5, y + 0.4 * q); k = k * mix(np.ones(3), np.array([0.40, 0.44, 0.40]), wet)
    g.c = np.clip(k, 0, 1); g.kin[:] = 0; w.add(g, "rock", None, longest=3.4)
    caps = {1: [], 2: []}
    for i in np.nonzero(R.keep)[0]:
        P = R.poly[i]; m = P.mean(0); t = R.head[i]; k = len(P)
        # what he stands on: flat tops, sides as they are seen
        T = [(0, a, a + 1) for a in range(1, k - 1)]; w.hard(raw(np.column_stack([P[:, 0], np.full(k, t + 0.05), P[:, 1]]), T, (0, 1, 0), (1, 1, 1)), "stone" if kind[i] < 2 else "earth")
        if kind[i]:
            # a cushion over it, hanging a hand down over the edge
            a = np.arange(k); b = (a + 1) % k; o = unit(P - m); rim = np.full(k, t) + h.u(0.045, 0.085, k); drop = np.full(k, t - 0.05) - h.u(0, 0.12, k); ring = lambda q, yy: np.column_stack([q[:, 0], yy, q[:, 1]]); v = np.concatenate([ring(P + o * 0.035, drop), ring(P - o * 0.015, rim), ring(m + (P - m) * 0.66, rim + 0.045), [[m[0], t + 0.125, m[1]]]]); quads = lambda i, j: np.concatenate([np.column_stack([a + i, b + i, b + j]), np.column_stack([a + i, b + j, a + j])]); f = np.concatenate([quads(0, k), quads(k, 2 * k), np.column_stack([a + 2 * k, b + 2 * k, np.full(k, 3 * k)])])
            nn = np.concatenate([unit(np.column_stack([o[:, 0], np.full(k, 0.15), o[:, 1]])), unit(np.column_stack([o[:, 0] * 0.5, np.ones(k), o[:, 1] * 0.5])), np.tile([0, 1.0, 0], (k + 1, 1))]); caps[int(kind[i])].append(raw(v, f, nn, h.tone(lin(GRASS if kind[i] == 2 else "#bccb9e"), 0.07)))
            if kind[i] == 2 and h.u() < 0.5:
                e = m + h.g(0.35, 2); d.cut(("grass_a", "grass_b", "flowers_a", "fern", "flowers_b")[int(h.u(0, 5))], (e[0], t + 0.03, e[1]), h.u(0, TAU), scale=h.u(0.6, 1.0), pin="foot", cells=(2, 3), tint=h.tone(lin("#dbe6b4"), 0.1))
    for k_, l in ((1, "moss"), (2, "grass")):
        for q_ in caps[k_]:
            w.add(q_, l)
    keep = R.keep
    for i, es in cells(R.st - off, keep, 90.0).items():
        t, b = R.head[i], R.foot[i]
        for p, q, o in es:
            for lo, hi in ([(b, t)] if o < 0 else [(b, min(t, R.foot[o])), (max(b, R.head[o]), t)]):
                if hi - lo < 0.06:
                    continue
                p_, q_ = p + off, q + off; nn = unit(np.array([q_[1] - p_[1], -(q_[0] - p_[0])])); m = R.poly[i].mean(0); nn = nn if nn @ ((p_ + q_) / 2 - m) > 0 else -nn; w.hard(raw([(p_[0], lo, p_[1]), (q_[0], lo, q_[1]), (q_[0], hi + 0.05, q_[1]), (p_[0], hi + 0.05, p_[1])], [(0, 1, 2), (0, 2, 3)], (nn[0], 0, nn[1]), (1, 1, 1)), "stone")
        if b > 0 and R.arch_[i]:
            P = R.poly[i]; w.hard(raw(np.column_stack([P[:, 0], np.full(len(P), b), P[:, 1]]), [(0, a, a + 1) for a in range(1, len(P) - 1)], (0, -1, 0), (1, 1, 1)), "stone")
    # the drums have slipped on each other: behind the joints it is dark, not the sky on the other side
    dark = []
    for i, es in R.all.items():
        if not keep[i]:
            continue
        c = R.st[i] - off; t, b = R.head[i] - 0.04, max(R.foot[i], -4.4)
        for p, q, o in es:
            lo = b if o < 0 or not keep[o] else max(b, min(t, R.head[o] - 0.4)); lo = b if o >= 0 and keep[o] and R.foot[o] > b + 0.5 else lo
            if t - lo > 0.8:
                P, Q = (c + (e - c) * 0.945 + off for e in (p, q)); nn = unit(np.array([Q[1] - P[1], -(Q[0] - P[0])])); nn = nn if nn @ ((P + Q) / 2 - c - off) > 0 else -nn; dark.append(raw([(P[0], lo, P[1]), (Q[0], lo, Q[1]), (Q[0], t, Q[1]), (P[0], t, P[1])], [(0, 1, 2), (0, 2, 3)], (nn[0], 0, nn[1]), (1, 1, 1)))
    w.add(dark, "rock", "#7d756a", longest=9.0)
    table(d); landing(d); needle(d)
    d.named("hallen", "Hällen", -506, 66, 26, "Basalt, six sides each. Nobody measured. It just is."); d.named("nalen", "Nålen", NEEDLE[0], NEEDLE[2], 9, "Eleven metres. The sea is under it all the way.")


def table(d):
    """The stone table: a slab on three stumps, and round it the seats the rock had already."""
    w = Site(d); hand = Hand(211); c = np.array([-510.5, 0, 66.5]); y = max(ROCK.top(c[0] + a, c[2] + b) for a in (-1, 0, 1) for b in (-0.5, 0, 0.5)) + 0.05; s = Site(d, (c[0], y, c[2]), 0.35)
    q = [(-1.75, -0.55), (-1.1, -0.86), (0.4, -0.92), (1.5, -0.70), (1.86, -0.05), (1.5, 0.62), (0.3, 0.86), (-1.2, 0.80), (-1.82, 0.25)]; s.add(prism(q, 0.62, 0.80), "flag", "#ddd5c6"); s.add(prism([(x * 0.95, z * 0.93) for x, z in q], 0.55, 0.63), "rock", "#efe8dc"); s.hard(prism(q, 0.0, 0.80), "stone")
    for x, z in ((-1.1, 0.1), (1.1, 0.0), (0.1, 0.1)):
        s.add(prism([(x + 0.34 * math.sin(a), z + 0.34 * math.cos(a)) for a in np.arange(6) * TAU / 6 + 0.2], -0.4, 0.56), "rock", hand.tone(lin("#efe8dc"), 0.08))
    s.put("lantern_stand", (0.9, 0.80, 0.1), 0.3); s.lamp((0.9, 1.15, 0.1), power=0.9); s.put("cups", (-0.5, 0.80, 0.3), 0.5); s.put("fruit_bowl", (0.1, 0.80, -0.2), 0.2); s.put("cool_box", (2.3, 0.02, 0.9), 0.5, 1, "#4f8f88")
    face = heading((-515, 0, 66), (-556, 0, 200)); seats = []
    # stumps to sit on round the table, one man high from the floor to the knee
    for i, a in enumerate((0.55, 1.6, 2.6, 3.75, 4.75, 5.7)):
        x, z = 2.45 * math.sin(a), 1.65 * math.cos(a); p = s.w((x, 0, z)); f = ROCK.top(p[0], p[2]); g = prism([(x + 0.30 * math.sin(b), z + 0.30 * math.cos(b)) for b in np.arange(6) * TAU / 6 + a], f - y - 0.3, f - y + 0.45); s.add(g, "rock", hand.tone(lin("#f3ece0"), 0.09)); s.hard(prism([(x + 0.30 * math.sin(b), z + 0.30 * math.cos(b)) for b in np.arange(6) * TAU / 6 + a], f - y - 0.3, f - y + 0.45), "stone"); s.spot(f"hallen-bord-{i}", "sit", (x, f - y + 0.45, z), heading((x, 0, z), (0, 0, 0)))
    n = 0
    for x in np.arange(-515.5, -531, -2.6):   # the grandstand
        for z in (57.0, 62.5, 68.0, 73.5):
            i = int(np.argmin(np.where(ROCK.keep, np.hypot(ROCK.st[:, 0] - x, ROCK.st[:, 1] - z), 1e9))); m = ROCK.mid(x + hand.g(0.5), z + hand.g(0.6)); lower = ROCK.top(m[0] - 1.7, m[2] + 1.0)
            if n < 15 and 0.25 < m[1] - lower < 0.95 and hand.u() < 0.8:
                w.spot(f"hallen-{n}", "sit", (m[0] - 0.55, m[1] + 0.05, m[2] + 0.35), face + hand.g(0.12)); n += 1
    m = ROCK.mid(-521.0, 64.0); w.put("towel_sea", (m[0], m[1] + 0.08, m[2]), 0.4); m = ROCK.mid(-518.5, 74.0); w.put("cool_box", (m[0], m[1] + 0.06, m[2]), 0.9, 1, "#e26c50"); m = ROCK.mid(-514.0, 78.0); w.put("telescope_tripod", (m[0], m[1] + 0.06, m[2]), face); w.spot("hallen-kikare", "stand", (m[0] + 0.5, m[1] + 0.05, m[2] - 0.6), face, "Långdans, all four hundred metres of it"); m = ROCK.mid(-508.0, 80.5); w.spot("hallen-foto", "photo", (m[0], m[1] + 0.05, m[2]), face, "Hällen. Mind the end of it"); m = ROCK.mid(-516.0, 59.5); w.put("fire_ring", (m[0], m[1] + 0.06, m[2]), 0.2); w.lamp((m[0], m[1] + 0.45, m[2]), power=1.0)


def landing(d):
    """The shelf at the sea: where boards are put down, a rope up the wall, the crane for what is too heavy to carry."""
    w = Site(d); hand = Hand(221); y = SHELF + 0.05; R = ROCK
    # the rope: down the face between the shelf and the top, past two steps for those who would rather climb
    e, o = R.rope_at, R.rope_out; O = np.array([o[0], 0, o[1]]); P = np.array([e[0], R.rope_top + 0.05, e[1]])
    top_ = P + O * 0.42; side = np.array([O[2], 0, -O[0]]); foot = np.array([top_[0], max(y, ground(top_[0], top_[2])), top_[2]]); yaw_ = math.atan2(-o[0], -o[1])
    for q in (-1, 1):   # a ladder of rope: two of it, and rungs that somebody turned on a lathe
        w.add(rope([P - O * 0.45 + side * 0.24 * q + [0, 0.06, 0], P + O * 0.10 + side * 0.23 * q + [0, 0.07, 0], top_ + side * 0.22 * q - [0, 0.4, 0], (top_ + foot) / 2 + side * 0.22 * q + O * 0.03, foot + side * 0.22 * q + [0, 0.05, 0]], 0.019, (1, 1, 1), 5), "rope", None, small=False, longest=3.0)
    n = int((top_[1] - foot[1]) / 0.31); w.add([pole(foot + side * -0.26 + [0, 0.25 + 0.31 * i, 0], foot + side * 0.26 + [0, 0.25 + 0.31 * i, 0], 0.02, (1, 1, 1), sides=6, segs=1) for i in range(n)], "timber", "#cdb58a", along=side, small=True); d.line("ladder", foot, top_ + [0, 0.5, 0], yaw_)
    # and beside it a rope, for those who do not need rungs
    g_ = top_ + side * 1.15; arm = np.array([g_[0], P[1] + 1.72, g_[2]]); q = P - O * 0.75 + side * 1.15; f = Site(d, q, math.atan2(o[0], o[1])); f.add(pole((0, -0.4, 0), (0, 1.75, 0), 0.10, (1, 1, 1), sides=9, segs=2, wob=0.01), "timber", "#cdb58a", along=(0, 1, 0)); f.block(-0.1, 0.1, 0, 1.7, -0.1, 0.1, "wood", SMOOTH); f.add(beam((0, 1.68, -0.25), (0, 1.80, 1.35), 0.11, 0.13, (1, 1, 1), ch=0.015), "timber", "#cdb58a", along=(0, 0, 1)); f.add(pole((0, 0.95, 0.05), (0, 1.66, 0.75), 0.045, (1, 1, 1), sides=7, segs=1), "timber", "#cdb58a", small=True); f.put("rope_coil", (0.55, 0, -0.5), 0.3, 0.8)
    low = np.array([g_[0], max(y, ground(g_[0], g_[2])) + 0.12, g_[2]]); w.add(rope([arm, (arm + low) / 2 + [0.02, 0, 0.02], low], 0.024, (1, 1, 1), 6), "rope", None, small=False, longest=3.0); w.add([ball(0.062, (1, 1, 1), sides=7, rings=5, at=arm + (low - arm) * q_) for q_ in np.linspace(0.12, 0.98, 9)], "rope", None, small=True); w.add(torus(0.09, 0.02, 10, 5).at(*arm), "rope", None, small=True); d.line("pole", low - [0, 0.12, 0], g_ + [0, 1.4, 0])
    # the rack: three boards wide, and what else one needs
    q = R.mid(-474.8, 83.6); s = Site(d, (q[0], y, q[2]), 0.5); s.put("board_rack_6", (0, 0, 0)); s.spot("fyren-rack", "rack", (0, 0, 0.9), 0.0, "The landing under Fyren"); s.put("bench_stone", (2.6, 0, -0.4), 0.2); s.spot("landningen-bank", "sit", (2.6, 0.45, -0.4), 0.2); w.put("lamp_post", (-481.3, y, 84.35), 0.4); w.lamp((-481.3, y + 3.2, 84.35), power=1.8); w.put("lifebuoy_post", (-470.3, y, 84.9), 0.3); w.put("crab_pots", (-472.6, y, 82.0), 0.2); w.put("bollard", (-476.6, y, 87.0), 0.4); w.put("rope_coil", (-477.6, y, 86.6), 0.9)
    # a ladder out of the sea
    e = [i for i in np.nonzero(R.keep)[0] if abs(R.head[i] - SHELF) < 0.01 and R.st[i, 1] > 85]; i = min(e, key=lambda i: abs(R.st[i, 0] + 474.0)); Q = R.poly[i]; zs = Q[:, 1].max() + 0.12; xs = float(Q[np.argmax(Q[:, 1]), 0]); ladder(w, xs, -1.9, y, zs, math.pi, over=0.9, tint="#d8d2c4"); w.box(xs - 0.4, xs + 0.4, y - 0.12, y - 0.01, zs - 0.75, zs - 0.05, "planks", OLDWOOD, 0.012, along=(1, 0, 0))
    # the crane at the edge of the top, and the boat that hangs in it: he can sit in it, somebody does
    m = R.mid(-489.0, 78.5); c = Site(d, (m[0], m[1] + 0.05, m[2]), math.pi / 2 - 0.1); c.put("winch", (-0.9, ROCK.top(*c.w((-0.9, 0, -0.9))[[0, 2]]) - m[1] - 0.03, -0.9), 0.0); c.add(pole((0, -0.5, 0), (0.0, 4.6, 0.15), 0.15, (1, 1, 1), sides=11, segs=3, wob=0.01, taper=(1.15, 0.85)), "timber", "#cdb58a", along=(0, 1, 0)); c.block(-0.15, 0.15, -0.5, 4.6, -0.12, 0.2, "wood"); c.add(pole((0, 0.9, 0.1), (0, 5.2, 7.2), 0.12, (1, 1, 1), sides=9, segs=3, taper=(1.1, 0.8)), "timber", "#cdb58a", along=(0, 0.5, 1)); c.hard(beam((0, 0.9, 0.1), (0, 5.2, 7.2), 0.24, 0.24, (1, 1, 1), ch=0.01), "wood"); c.add([rope(sag(*q, 0.08, 6), 0.02, (1, 1, 1), 5) for q in (((0, 4.5, 0.15), (0, 5.15, 7.1)), ((0, 4.5, 0.12), (-0.9, 0.7, -0.9)), ((0, 4.5, 0.12), (1.9, 0.0, -2.2)))], "rope", None, small=False, longest=4.0)
    b = (0, -2.6, 7.15); c.add([rope([(0, 5.1, 7.15), (0, b[1] + 2.2, 7.15)], 0.02, (1, 1, 1), 5), rope([(0, b[1] + 2.2, 7.15), (0.55, b[1] + 0.6, 5.9)], 0.018, (1, 1, 1), 5), rope([(0, b[1] + 2.2, 7.15), (-0.55, b[1] + 0.6, 5.9)], 0.018, (1, 1, 1), 5), rope([(0, b[1] + 2.2, 7.15), (0.5, b[1] + 0.6, 8.3)], 0.018, (1, 1, 1), 5), rope([(0, b[1] + 2.2, 7.15), (-0.5, b[1] + 0.6, 8.3)], 0.018, (1, 1, 1), 5)], "rope", None, small=False, longest=5.0); c.put("boat_row", (0, b[1], b[2]), 0.0, 1, "#d9684c")
    d.named("landningen", "Båtlänningen", -476, 85, 9, "Boards on the left, crabs on the right.")


def needle(d):
    """What the wire ends in, and the bell he dives past."""
    x, y, z = NEEDLE; y += 0.05; w = Site(d); b = np.array(ZIP_B); s = Site(d, (x, y, z), 0.0)
    for q in (-1, 1):
        s.add(beam((q * 1.15, -0.4, -2.35), (q * 0.42, 3.0, -1.9), 0.11, 0.11, (1, 1, 1), ch=0.016), "timber", "#c8493a"); s.add(beam((q * 0.95, -0.4, 0.2) if False else (q * 1.35, -0.3, -0.7), (q * 0.45, 2.85, -1.9), 0.07, 0.09, (1, 1, 1), ch=0.012), "timber", "#c8493a")
    s.add(beam((-0.62, 2.95, -1.9), (0.62, 2.95, -1.9), 0.13, 0.15, (1, 1, 1), ch=0.018), "timber", "#c8493a", along=(1, 0, 0)); s.add(words("SEN HOPPAR DU", 0.115, 0.008).at(0, 2.95, -1.82), "metal", WHITE, small=True); s.add(words("SEN HOPPAR DU", 0.115, 0.008).xf(RY(math.pi)).at(0, 2.95, -1.98), "metal", WHITE, small=True)
    # the bell on its arm: out over the sea, lower than the top, so that it is passed and not reached
    a = np.array([1.5, -0.2, 1.2]); e = np.array([1.35, 0.9, 5.6]); s.add(beam(a, e, 0.13, 0.15, (1, 1, 1), ch=0.018), "timber", "#cdb58a", along=e - a); s.add(beam((1.5, -2.6, 1.9), a + (e - a) * 0.62, 0.09, 0.11, (1, 1, 1), ch=0.014), "timber", "#cdb58a"); s.add(beam((1.55, 0.86, 5.35), (0.2, 0.92, 5.35), 0.09, 0.10, (1, 1, 1), ch=0.014), "timber", "#cdb58a", along=(1, 0, 0)); s.put("route_bell_only", (0.35, 0.86, 5.35), 0.3); s.lamp((0.35, 0.5, 5.35), power=0.7); s.put("route_post", (-1.55, 0, -0.9), 0.4, 0.8) if False else None
    s.add(pole((-1.35, -0.4, 1.35), (-1.35, 1.5, 1.35), 0.04, (1, 1, 1), sides=7, segs=2, wob=0.01), "timber", OLDWOOD, along=(0, 1, 0), small=True); d.cut("sign_djup", s.w((-1.35, 1.27, 1.30)), math.pi + 0.12, scale=0.82, turn=0.04)
    s.spot("nalen", "stand", (-0.9, 0, 0.4), 0.2, "It looks higher from here. It is not")
    s.put("flag", (-1.5, 0.0, -1.5), -1.2, 0.7); s.add(pole((-1.5, -0.4, -1.5), (-1.5, 1.7, -1.5), 0.03, (1, 1, 1), sides=6, segs=1), "timber", OLDWOOD)


def paths(d):
    """From the road to the light, from the light round the head of the land and down."""
    w = Site(d); g = lambda x, z: ground(float(x), float(z)); hand = Hand(231)
    way = mountain_path(d, trail([(-395.5, -233.0), (-424.0, -186.0), (-440.0, -118.0), (-452.0, -58.0), (-468.0, -22.0), (-482.0, -16.5)] if False else [(-395.5, -233.0), (-424.0, -186.0), (-440.0, -118.0), (-452.0, -58.0), (-470.0, -21.0), (-486.4, -11.6)]), seed=11, cairns=34)
    # the cliff path: steps in the south, then along the west side with the wave under it
    south = mountain_path(d, [(-496.4, 2.6), (-499.0, 8.0), (-501.5, 15.0), (-503.5, 24.0), (-502.5, 34.0), (-503.5, 43.0), (-505.0, 51.5)], seed=12, wide=1.35, steps=0.24, chains=9, cairns=99); west = mountain_path(d, [(-503.2, 22.5), (-510.0, 24.5), (-518.0, 30.5), (-523.5, 39.0), (-525.0, 48.0), (-522.0, 55.5)], seed=13, wide=1.2, steps=0.22, chains=0.4, cairns=99); east = mountain_path(d, [(-479.4, 17.5), (-481.0, 28.0), (-484.0, 40.0), (-489.0, 50.0)], seed=14, wide=1.2, steps=0.3, cairns=99); mountain_path(d, [(-480.0, 27.0), (-473.0, 40.0), (-468.0, 54.0), (-469.5, 68.0), (-473.0, 79.5)], seed=15, wide=1.3, steps=0.26, cairns=99)
    d.walk([(-486.4, g(-486.4, -11.6), -11.6), (-489.5, 20.9, -7.6), (-491.5, 20.9, -0.4), (-495.6, 20.9, 0.3)]); d.walk([(-489.5, 20.9, -7.6), (-497.0, 20.9, -8.4), (-499.1, 20.9, -3.7)]); d.walk([(-486.4, g(-486.4, -11.6), -11.6), (-487.6, g(-487.6, -3.0), -3.0), (-482.6, 21.0, -2.9), (-480.0, g(-480.0, 6.0), 6.0), (-479.6, g(-479.6, 14.0), 14.0), (-479.2, g(-479.2, 16.0), 16.0), (-479.4, g(-479.4, 17.5), 17.5)])
    t = lambda x, z: (x, ROCK.top(x, z) + 0.05, z); d.walk([(-505.0, g(-505.0, 47.6), 47.6), t(-505.0, 57.0), t(-506.0, 62.5), t(-506.5, 70.0), t(-503.0, 77.0), t(-496.0, 78.0), t(-491.0, 74.0), t(-491.0, 64.0), t(-489.5, 55.0), (-489.0, g(-489, 47.6), 47.6)]); d.walk([(-505.0, g(-505.0, 47.6), 47.6), (-489.0, g(-489.0, 47.6), 47.6)]); d.walk([t(-519.0, 61.0), t(-514.0, 63.5), t(-506.0, 62.5)]); d.walk([(-473.0, g(-473.0, 79.5), 79.5), (-474.5, SHELF + 0.05, 82.8), (-479.5, SHELF + 0.05, 84.0)])
    for x, z, a in ((-505.0, 48.35, 0.1), (-489.2, 50.45, 0.05)):   # a step on to the rock
        s = Site(d, (x, 0, z), a); s.box(-0.8, 0.8, s.gy(0, 0) - 0.7, (max(s.gy(0, -0.6), s.gy(0, 0.6)) + ROCK.top(x, z + 1.0)) / 2 + 0.05, -0.5, 0.6, "flag", "#e9e2d2", 0.03)
    # the fog bell on its own floor, a flag, stones along the edge where one should not go on
    x, z = -507.6, 13.0; y = max(g(x + a, z + b) for a in (-1.4, 1.4) for b in (-1.4, 1.4)) + 0.05; s = Site(d, (x, y, z), -0.9); s.add(prism([(1.75 * math.sin(a), 1.75 * math.cos(a)) for a in np.arange(12) * TAU / 12], -1.6, 0.0), "flag", "#e9e2d2"); s.hard(prism([(1.75 * math.sin(a), 1.75 * math.cos(a)) for a in np.arange(12) * TAU / 12], -1.6, 0.0), "stone"); s.put("fog_bell", (0, 0, 0)); s.add(pole((1.0, -0.05, 0.1), (1.0, 1.42, 0.1), 0.035, (1, 1, 1), sides=7, segs=1), "metal", WHITE, small=True); d.cut("sign_ring", s.w((1.0, 1.22, 0.145)), s.yaw, turn=-0.04); s.spot("mistklockan", "bell", (0, 0, 1.15), math.pi, "The fog bell. One for boats, two for lunch"); d.walk([(-501.3, g(-501.3, 14.2), 14.2), tuple(s.w((0.6, 0.0, 1.4)))]); w.put("flag_pole", (-470.6, g(-470.6, -9.5), -9.5), 0.6); w.put("bench", (-515.6, g(-515.6, 26.2), 26.2), heading((-515, 0, 26), (-556, 0, 120)), 1, "#d9ecdf"); w.spot("klippstigen-bank", "sit", (-515.6, g(-515.6, 26.2) + 0.45, 26.2), heading((-515, 0, 26), (-556, 0, 120))); w.put("signpost", (-487.2, g(-487.2, -13.8), -13.8), 0.6); w.put("moped", (-489.3, g(-489.3, -14.6), -14.6), 2.3, 1, "#6f9fc0"); w.put("lamp_post", (-482.0, g(-482.0, -14.6), -14.6), 0.2); w.lamp((-482.0, g(-482.0, -14.6) + 3.2, -14.6), power=1.5); w.put("trail_sign", (-503.1, g(-503.1, 48.9), 48.9), 0.1)
    return way


def fyren_route(d):
    """Fyren: up the rope, over the table, through the garden, over the roof, round the paint, and off."""
    R = ROCK; s = Site(d, TOWER); h = Site(d, H_AT, H_YAW); t = lambda x, z, u=0.05: (x, R.top(x, z) + u, z); g = lambda x, z: ground(float(x), float(z)); W_ = lambda q: OUT_H + q * DEG; on = lambda q, r, y: tuple(s.w(ring_at(W_(q), r, y)))
    e, o = R.rope_at, R.rope_out; r = lambda k, y=None: (float(e[0] + o[0] * k), y or max(SHELF + 0.05, ground(e[0] + o[0] * k, e[1] + o[1] * k)), float(e[1] + o[1] * k)); ty = R.rope_top + 0.05
    start = (-479.2, SHELF + 0.05, 84.3); roof = lambda x, z: tuple(h.w((x, (2.55 - 0.02 + 1.78 - abs(z) * 1.78 / 2.6) + 0.17, z))); ridge = 2.55 + 1.78 + 0.26
    L = [(*start, None), (*r(4.0), None), (*r(0.95), "climb"), (*r(-1.6, ty), None), (*t(-492.0, 78.0), None), (*t(-499.0, 74.5), None), (*t(-506.0, 69.0), None), (*t(-508.6, 67.4), "vault"), (*t(-512.6, 65.0), None), (*t(-511.0, 58.0), None), (*t(-506.0, 53.0), None), (-499.0, g(-499, 44), 44.0, None), (-490.0, g(-490, 30), 30.0, None), (-485.6, g(-485.6, 19.0), 19.0, None), (-484.4, g(-484.4, 16.8), 16.8, "vault"), (-483.2, g(-483.2, 12.0), 12.0, None), (*h.w((-1.4, h.gy(-1.4, 6.6), 6.6)), None), (*h.w((-1.4, h.gy(-1.4, 5.6), 5.6)), "climb"), (*h.w((-1.5, 2.40, 4.3)), None), (*h.w((-1.6, 3.0, 2.0)), None), (*h.w((-2.2, ridge, 0.0)), None), (*h.w((-4.62, ridge, 0.0)), "jump"),
         (*on(8, 3.3, 4.60), None), (*on(33, 3.2, 4.60), "climb"), (*on(46, 3.2, 6.90), None), (*on(97, 3.2, 6.90), "climb"), (*on(110, 3.3, 9.20), None), (*on(138, 3.42, 9.20), None), (*s.w(ring_at(LAD - 9 * DEG, 3.44, 9.20)), "climb"), (*s.w(ring_at(LAD + 25 * DEG, 2.62, GALLERY)), None), (*s.w(ring_at(-55 * DEG, 2.2, GALLERY)), None), (*s.w(ring_at(-14 * DEG, 2.15, GALLERY)), None), (*s.w(ring_at(-4.4 * DEG, 2.45, GALLERY)), "zip"), (ZIP_B[0], NEEDLE[1] + 0.05, ZIP_B[2] + 0.6, None), (NEEDLE[0], NEEDLE[1] + 0.05, NEEDLE[2] + 1.7, "dive"), (NEEDLE[0] - 0.2, 0.0, 111.0, None)]
    coins = coins_along(L, {len(L) - 4: (ZIP_A, ZIP_B)}, 3.0)
    G = [(*r(-1.6, ty + 1.0), 2.2), (*(np.array(t(-507.8, 68.0)) + [0, 1.5, 0]), 2.4), (-485.0, g(-485, 18) + 1.4, 18.0, 2.8), (*h.w((-2.0, ridge + 1.0, 0.0)), 2.2), (*(np.array(on(8, 3.3, 4.60)) + [0, 1.0, 0]), 2.0), (*(np.array(on(103, 3.3, 9.2)) + [0, 1, 0]), 1.8), (*(s.w(ring_at(-55 * DEG, 2.2, GALLERY)) + [0, 1.0, 0]), 1.8), (*((np.array(ZIP_A) + ZIP_B) / 2 - [0, 1.2, 0]), 3.0), (NEEDLE[0], NEEDLE[1] - 1.2, NEEDLE[2] + 5.6, 3.0)]
    d.put("route_post", (-480.4, SHELF + 0.05, 85.6), -0.5); d.lamp((-480.4, SHELF + 2.47, 85.6), power=0.8); d.route("fyren", "Fyren", "Up the rope, through the keeper's tomatoes, round his paint and off the end of the island.", 2, (*start, heading(start, r(4.0))), G, coins, L)


# ----------------------------------------------------------------------
# all of it
# ----------------------------------------------------------------------
HEAD = {"tower": lambda d: (tower(d), scaffold(d)), "house": lambda d: (house(d), garden(d)), "hallen": lambda d: hallen(d), "paths": lambda d: paths(d), "route": lambda d: fyren_route(d), "road": lambda d: road(d), "fields": lambda d: fields(d)}
HEAD_VIEWS = {
    "fyren": ((-466.0, 21.0, 12.0), (-489, 27.0, -6), 75), "fyren2": ((-505.0, 17.6, 14.0), (-492, 28, -5), 75), "plinth": ((-489.4, 22.7, -8.6), (-496, 23.5, 0), 80), "gallery": ((-496.6, 37.2, -3.0), (-490, 36.6, 2.5), 80), "scaff": ((-489.0, 27.6, -9.4), (-494.5, 27.4, -4.6), 80), "house": ((-478.0, 21.6, 4.5), (-482.5, 22.4, -7), 70), "garden": ((-487.0, 20.4, 11.5), (-474, 19.0, 4), 70), "porch": ((-480.5, 22.7, -3.6), (-485.6, 22.0, -5.0), 80),
    "hallen": ((-498.0, 11.8, 58.0), (-514, 9.4, 70), 70), "hallen2": ((-490.0, 11.4, 80.5), (-502.5, 9.6, 98), 70), "sea": ((-486.0, 3.0, 122.0), (-503, 7, 88), 65), "sea2": ((-545.0, 4.0, 108.0), (-508, 8, 80), 60), "landing": ((-468.5, 3.2, 90.5), (-484, 4.4, 80), 75), "needle": ((-502.2, 12.9, 98.8), (-502, 10.4, 106), 80), "table": ((-514.6, 11.6, 71.5), (-508.5, 10.2, 64), 70), "from": ((-440.0, 14.0, -62.0), (-480, 24, -8), 60), "west": ((-526.0, 10.4, 44.0), (-506, 14, 60), 70),
}


if __name__ == "__main__":
    main("headland", HEAD, {**VIEWS, **HEAD_VIEWS})
