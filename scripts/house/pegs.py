"""
The people: turned from one piece of wood, painted in bands, with a ball for a
head, two dots for eyes and a breath of pink on the cheeks. A grown-up is 1.04
metres, a child is scale 0.72. They have no mouths, and nobody misses them: what
they feel is in how they lean.

    import pegs
    pegs.peg(M, (7, 0, 1), turn=-30, body=("#f2b632", "#fff1d6", "#2f6cc0"))
    with M.at((7, 0, 1), (0, -30, 0)):
        pegs.head(M, (0, 0.885, 0), tilt=6, hair="plaits", tint="#c98a3c")
        pegs.arm(M, (0.135, 0.58, 0.02), (0.30, 0.42, 0.16), tint="#f2b632")
"""

import math

from mathutils import Vector


def peg(M, at=(0, 0, 0), turn=0, scale=1.0, body=("#c9883e", "#f2dfb8", "#b5472f"), lean=0, tilt=0, skin="#ffffff", bands=None):
    """A body, standing. body: the shirt, its stripe, the skirt or trousers.
    The head goes on at 0.885. lean is to the side, tilt forward."""
    a, b, c = body
    prof = [(0, 0), (0.160, 0), (0.172, 0.012), (0.174, 0.05), (0.168, 0.10), (0.166, 0.104), (0.150, 0.26), (0.1495, 0.264), (0.1475, 0.30), (0.147, 0.304), (0.137, 0.46), (0.139, 0.56), (0.128, 0.63), (0.092, 0.69), (0.062, 0.715), (0.058, 0.74), (0, 0.745)]
    tint = [c, c, c, c, c, a, a, b, b, a, a, a, a, a, a, skin, skin]
    with M.at(at, (tilt, turn, lean), scale):
        M.lathe(prof, (0, 0, 0), "white_gloss", seg=20, tint=bands or tint)


def sitting(M, at=(0, 0, 0), turn=0, scale=1.0, body=("#c9883e", "#f2dfb8", "#b5472f"), lean=0, tilt=0, knees=0.0, shoes="#7a4a30", skin="#ffffff", apart=0.065):
    """A body on a seat: `at` is where it sits, the legs hang over the edge
    toward its front. knees: 0 hanging straight down, 90 stretched out. The head
    goes on at 0.585."""
    a, b, c = body
    with M.at(at, (tilt, turn, lean), scale):
        M.lathe([(0, 0), (0.135, 0), (0.158, 0.015), (0.160, 0.05), (0.150, 0.085), (0.1485, 0.09), (0.143, 0.17), (0.137, 0.175), (0.137, 0.26), (0.128, 0.33), (0.092, 0.39), (0.062, 0.415), (0.058, 0.44), (0, 0.445)], (0, 0, 0), "white_gloss", seg=18, tint=[c, c, c, c, c, a, a, b, b, a, a, a, skin, skin])
        k = math.radians(90 - knees)
        for s in (-1, 1):
            hip, knee = Vector((s * apart, 0.045, 0.10)), Vector((s * apart * 1.15, 0.050, 0.27))
            foot = knee + Vector((0, -math.sin(k) * 0.23, math.cos(k) * 0.23))
            M.tube([hip, knee, foot], 0.036, "white_gloss", seg=8, tint=c, smooth_path=2)
            M.ball(0.050, foot + Vector((0, -0.012, 0.022)), "white_gloss", seg=10, rings=7, tint=shoes, squash=0.78)


def head(M, at=(0, 0.885, 0), turn=0, tilt=0, r=0.150, skin="#ffffff", asleep=False, hair=None, tint="#8a5a34", z=0):
    """hair: None, "crop", "bowl", "plaits", "bun", "tuft", "curls"."""
    with M.at(at, (tilt, turn, z)):
        M.ball(r, (0, 0, 0), "skin", seg=18, rings=12, squash=0.97, tint=skin)
        for s in (-1, 1):
            if asleep:
                M.tube([(s * 0.052 + q * 0.018, 0.010 - 0.007 * (1 - q * q), math.sqrt(r * r - (s * 0.052 + q * 0.018) ** 2) * 0.985) for q in (-1, -0.4, 0.4, 1)], 0.0042, "black_gloss", seg=5)
            else:
                M.ball(0.0165, (s * 0.052, 0.012, r * 0.93), "black_gloss", seg=8, rings=6)
            with M.at((0, 0, 0), (8, s * 40, 0)):
                M.lathe([(0.029, r * 0.968), (0.021, r * 0.991), (0.011, r * 0.999), (0, r * 1.002)], (0, 0, 0), "plaster", seg=10, rot=(90, 0, 0), tint=["#ecc49c", "#eeaa92", "#ea9288", "#e88a84"])
        if not hair:
            return
        # a painted cap of hair, lower behind than in front
        down = {"crop": 0.16, "tuft": 0.42, "curls": 0.10}.get(hair, 0.02)
        with M.at((0, 0, 0), (-24, 0, 0)):
            n = 7
            M.lathe([(r * 1.035 * math.cos(q), r * 1.035 * math.sin(q)) for q in [down + (math.pi / 2 - down) * i / n for i in range(n)]] + [(0, r * 1.035)], (0, 0, 0), "white_gloss", seg=18, tint=tint)
        if hair == "plaits":
            for s in (-1, 1):
                P = [Vector((s * (0.140 + 0.030 * math.sin(q * 2.2)), -0.02 - 0.15 * q, -0.045 + 0.05 * q)) for q in (0, 0.25, 0.5, 0.75, 1)]
                for i, p in enumerate(P):
                    M.ball(0.032 - 0.003 * i, p, "white_gloss", seg=8, rings=6, tint=tint, squash=1.25)
                M.ball(0.019, P[-1] + Vector((0, -0.030, 0)), "cloth", seg=7, rings=5, tint="#f2919f")
        elif hair == "bun":
            M.ball(0.062, (0, r * 1.12, -0.055), "white_gloss", seg=12, rings=8, tint=tint)
        elif hair == "tuft":
            for q in (-0.5, 0, 0.5):
                M.tube([(q * 0.03, r * 0.98, 0.02), (q * 0.07, r * 1.18, 0.03), (q * 0.14, r * 1.30, 0.055)], [0.022, 0.016, 0.005], "white_gloss", seg=6, tint=tint)
        elif hair == "curls":
            for i in range(26):
                y = 1 - 1.15 * (i + 0.5) / 26
                q, w = i * 2.39996, math.sqrt(max(0, 1 - y * y))
                d = Vector((w * math.cos(q), y, w * math.sin(q)))
                if d.z < 0.30 or d.y > 0.62:
                    M.ball(0.040, d * r * 0.98, "white_gloss", seg=7, rings=5, tint=tint)


def arm(M, a, b, r=0.021, tint="#c9883e", hand="#ffffff", bend=None):
    """A dowel from shoulder to hand. bend: the elbow."""
    M.tube([a, bend, b] if bend else [a, b], r, "white_gloss", seg=7, tint=tint, smooth_path=3 if bend else 0)
    M.ball(r * 1.7, b, "skin", seg=8, rings=6, tint=hand)


def straw_hat(M, at=(0, 0, 0), r=0.155, rot=(-7, 0, 5), band="#2f6cc0", straw=("#d8c79c", "#cbb88b", "#e6d6ad"), wide=1.75):
    """Put it on at the middle of the head."""
    a, b, c = straw
    M.lathe([(r * 0.98, 0.055), (r * wide, 0.030), (r * wide * 1.02, 0.038), (r * 1.02, 0.075), (r * 0.97, 0.120), (r * 0.72, 0.170), (r * 0.33, 0.188), (0, 0.190)], at, "cloth", seg=22, rot=rot, tint=[a, b, c, band, c, c, c, c])


def paper_hat(M, at=(0, 0, 0), r=0.150, rot=(0, 0, 0), tint="#efe9da", print_tint="#b9b2a2"):
    """Folded from yesterday's paper, as every captain's is."""
    w, h, y = r * 1.42, r * 1.25, r * 0.30
    with M.at(at, rot):
        for s in (-1, 1):  # the two sides meet in the ridge, and the brim is folded up outside
            M.mesh([(-w, y, 0), (w, y, 0), (w * 0.62, y, s * r * 1.05), (-w * 0.62, y, s * r * 1.05), (0, y + h, 0)], [f if s > 0 else f[::-1] for f in ((3, 2, 4), (2, 1, 4), (0, 3, 4))], "plaster", tint=tint)
            o = s * 0.012
            M.mesh([(-w * 1.03, y - 0.01, o), (w * 1.03, y - 0.01, o), (w * 0.64, y - 0.01, s * r * 1.10), (-w * 0.64, y - 0.01, s * r * 1.10), (-w * 0.98, y + 0.055, o), (w * 0.98, y + 0.055, o), (w * 0.60, y + 0.055, s * r * 1.07), (-w * 0.60, y + 0.055, s * r * 1.07)],
                   [f if s > 0 else f[::-1] for f in ((3, 2, 6, 7), (2, 1, 5, 6), (0, 3, 7, 4))], "plaster", tint=[tint] * 4 + [print_tint] * 4)
