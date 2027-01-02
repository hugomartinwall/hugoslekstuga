"""
The meadow: everything that grows round the house, in life size.

    python scripts/house/modules/meadow.py --plants /tmp/look.png     # one of each, side by side
    python scripts/house/modules/meadow.py --keep                     # all of it, planted, into build/
    python scripts/house/modules/meadow.py                            # for the browser
    python scripts/house/modules/meadow.py --draft                    # the same, with a coarse block

The browser plants the same few plants many times over, sways them in the wind
and lights them live, so there is nothing to bake on them. What is worked out
here is where each one stands, and how the evening gets to them: a block of
small boxes over the whole garden that says for each how much of the sun and of
the sky is left there, with the house and everything else in the way (as they
lie in build/: --keep them first). What flies through the garden asks the same
block, and so does the dust in the attic. Both lie in meadow.bin.gz, and
meadow.json says how to read it.

Nothing grows through anything: what is planted here is held against the walls
and against what stands in the garden, also as they lie in build/.
"""

import gzip
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from kit import *  # noqa: E402,F403
import garden as G  # noqa: E402
import plants as P  # noqa: E402

A = sys.argv[1:]
opt = lambda n, d=None: A[A.index(n) + 1] if n in A else d
M = Module("meadow", seed=9)
R = random.Random(12)

# ---------------------------------------------------------------- the plants

LAWN = (("#3a6a20", "#8cb33c"), ("#3f7023", "#a2bd48"), ("#31601f", "#77a336"), ("#4a7026", "#b5bd58"))
TALL = (("#2f5d1c", "#86ad3a"), ("#37661f", "#9cb848"), ("#42702a", "#b4b75c"))


def white_clover(rng):
    """Three heads and a carpet of leaves, as high as the lawn lets them."""
    o = P.Plant()
    for i in range(3):
        q, r = i * 2.1 + rng.random(), rng.uniform(0.15, 0.45)
        stalk, d = P.stem(rng, rng.uniform(0.8, 1.35), 0.15, 4)
        at = np.array([math.cos(q) * r, 0, math.sin(q) * r])
        o.put(P.tube(stalk, 0.018, 3, "#6a8f45", "#9ab56a"), at)
        o.put(P.clover_head(rng, 0.19, False, 34, 2, True), at + stalk[-1] + d * 0.06, P.toward(d))
    for i in range(5):
        q, r = i * 1.257, rng.uniform(0.25, 0.75)
        e = np.array([math.cos(q) * r, rng.uniform(0.3, 0.6), math.sin(q) * r])
        o.put(P.tube([(e[0] * 0.7, 0, e[2] * 0.7), e], 0.012, 3, "#6a8f45"))
        o.put(P.clover_leaf(0.26, seg=3), e, P.turn("y", -q))
    return o


def clock_stem(rng, h, leaves):
    """A dandelion clock without its seeds: those fly, so the browser has them."""
    o = P.Plant()
    stalk, d = P.stem(rng, h, 0.08)
    o.put(P.tube(stalk, np.linspace(0.045, 0.034, len(stalk)), 6, "#8aa35c", "#b9ab78"))
    o.put(P.dome(0.085, 0.085, "#e9e2cc", "#b9a878", 3, 8, 0.08, rng), stalk[-1])
    for i in range(8):
        o.put(P.leaf(0.28, 0.06, "#7c9a52", "#9ab06a", 0.0, 0.6, 2), stalk[-1] - d * 0.02, P.turn("y", i * 0.785) @ P.turn("z", -0.9))
    return o.put(P.rosette(rng, 6, leaves, 0.4)), stalk[-1]


HEADS = {}


def clock(name, h, leaves):
    def make(rng):
        plant, head = clock_stem(rng, h, leaves)
        HEADS[name] = [round(float(c), 4) for c in head]
        return plant
    return make


# name: (how it is made, seed). The ones that end in _far are for the back rows.
KINDS = {}
for i, c in enumerate(LAWN):
    KINDS[f"lawn_{i}"] = lambda r, c=c: P.tuft(r, 14, (0.28, 0.75), 0.052, 0.20, 0.35, 1.0, *c, seg=3)
    KINDS[f"lawn_mid_{i}"] = lambda r, c=c: P.tuft(r, 14, (0.28, 0.78), 0.056, 0.22, 0.35, 1.0, *c, seg=3, fold=0)
    KINDS[f"lawn_far_{i}"] = lambda r, c=c: P.tuft(r, 14, (0.30, 0.80), 0.060, 0.24, 0.35, 0.9, *c, seg=2, fold=0)
for i, c in enumerate(TALL[:2]):
    KINDS[f"mid_{i}"] = lambda r, c=c: P.tuft(r, 12, (0.9, 2.4), 0.075, 0.24, 0.25, 1.0, *c, seg=4)
for i, c in enumerate(TALL):
    KINDS[f"tall_{i}"] = lambda r, c=c: P.tuft(r, 11, (2.2, 6.2), 0.095, 0.30, 0.16, 0.95, *c, seg=5)
    KINDS[f"tall_far_{i}"] = lambda r, c=c: P.tuft(r, 11, (2.4, 6.4), 0.105, 0.34, 0.16, 0.95, *c, seg=4, fold=0)
KINDS |= {
    "timothy_0": lambda r: P.timothy(r, 10.0),
    "timothy_1": lambda r: P.timothy(r, 8.6),
    "daisy_0": lambda r: P.daisy(r, 9.5, 0.46),
    "daisy_1": lambda r: P.daisy(r, 7.6, 0.43),
    "daisy_2": lambda r: P.daisy(r, 5.4, 0.40),
    "daisy_far_0": lambda r: P.daisy(r, 10.2, 0.47, fine=False),
    "daisy_far_1": lambda r: P.daisy(r, 8.0, 0.44, fine=False),
    "buttercup_0": lambda r: P.buttercup(r, 7.2, False),
    "buttercup_1": lambda r: P.buttercup(r, 5.6, False),
    "clover_0": lambda r: P.clover(r, 4.6, fine=False),
    "clover_1": lambda r: P.clover(r, 3.5, fine=False),
    "harebell_0": lambda r: P.harebell(r, 6.0, 0.21),
    "harebell_1": lambda r: P.harebell(r, 4.8, 0.20),
    "cornflower_0": lambda r: P.cornflower(r, 8.4),
    "cornflower_1": lambda r: P.cornflower(r, 7.0),
    "poppy_0": lambda r: P.poppy(r, 7.4),
    "poppy_1": lambda r: P.poppy(r, 6.0),
    "parsley_0": lambda r: P.parsley(r, 14.5, False),
    "parsley_1": lambda r: P.parsley(r, 12.0, False),
    "dandelion_0": lambda r: P.dandelion(r, 3.2),
    "strawberry_0": lambda r: P.strawberry(r, 2.5),
    "white_clover_0": white_clover,
    "white_clover_1": white_clover,
    "clock_0": clock("clock_0", 5.0, (1.2, 2.0)),
    "clock_1": clock("clock_1", 3.9, (0.5, 0.9)),  # this one stands in between things
}
COST, TOP, HIGH, SHAPE = {}, {}, {}, {}


def grow_all():
    for i, (name, make) in enumerate(KINDS.items()):
        plant = make(random.Random(100 + i))
        COST[name] = plant.triangles()
        SHAPE[name] = np.array(plant.verts, float), [tuple(f) for f in plant.faces]
        HIGH[name] = SHAPE[name][0][:, 1].max()
        flower = np.array([v for mat, verts, _, _ in plant.pieces() if mat == "petal" for v in verts] or [(0, 0, 0)])
        mid = flower.mean(axis=0)
        # (a clover is a ball: one sits on top of it. The others are dishes, and their rim is higher than the seat)
        TOP[name] = (mid[0], float(np.percentile(flower[:, 1], 97 if name.startswith("clover") else 70)), mid[2], float(np.hypot(*(flower - mid)[:, ::2].T).max()))
        at = (i * 2.4, 0, 0)
        with M.part(name, origin=at, baked=False):
            M.grow(plant, at=at)


# ---------------------------------------------------------------- where they stand

SPOTS = []  # kind, x, y, z, turn, scale, lean x, lean z, and by chance a number: a phone leaves out the high ones


def plant(kind, x, z, turn=None, scale=1.0, lean=0.05, sink=0.03, always=False):
    SPOTS.append([kind, x, float(G.height(x, z)) - sink, z, R.uniform(-3.14, 3.14) if turn is None else turn, scale, R.gauss(0, lean), R.gauss(0, lean), 0.0 if always else R.random()])


def stands(spot):
    """How a plant is put down: the browser's shader does the same."""
    _, x, y, z, t, s, lx, lz, _ = spot
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(t, 4, "Y") @ Matrix.Rotation(lx, 4, "X") @ Matrix.Rotation(lz, 4, "Z") @ Matrix.Scale(s, 4)


def sow(n, kinds, chance, x=(-16.5, 15.5), z=(-14.0, 2.16), deep=1.0, apart=0.0, scale=(0.8, 1.2), past=None, **k):
    """n of them, where chance(x, z) lets them: more in front than behind when
    deep is over 1, never closer to each other than `apart`, and clear of
    what there is to grow `past`."""
    done, tries, mine = 0, 0, []
    while done < n and tries < n * 60:
        tries += 1
        px, pz = R.uniform(*x), z[1] - (z[1] - z[0]) * R.random() ** deep
        if R.random() > chance(px, pz) or not G.on_land(px, pz):
            continue
        if apart and any((px - a) ** 2 + (pz - b) ** 2 < apart * apart for a, b in mine[-400:]):
            continue
        plant(R.choice(kinds), px, pz, scale=R.uniform(*scale), **k)
        if past and not finds_room(SPOTS[-1], past):
            SPOTS.pop()
            continue
        mine.append((px, pz))
        done += 1
    if done < n:
        print(f"  only {done} of {n} {kinds[0]} found a place")


some = lambda stem: [k for k in KINDS if k.rsplit("_", 1)[0] == stem]
taken = lambda x, z: float(G.in_plot(x, z))
GREEN = [n for n, p in G.PLOTS.items() if p[4] in ("lawn", "grazed")]
lawn = lambda x, z: float((1 - G.trodden(x, z)) * (1 - 0.75 * G.wild(x, z)) * (1 - 0.97 * taken(x, z) * (G.in_plot(x, z, GREEN) < 0.5)))
wild = lambda x, z: float(G.wild(x, z)) * (1 - taken(x, z))
edge = lambda x, z: float(np.clip(1 - abs(G.wild(x, z) - 0.25) * 3.2, 0, 1)) * (1 - taken(x, z))


# the name hangs to the left of the house: behind it the meadow is green, with a dot of colour here and there
calm = lambda x, z: 1 - 0.85 * float(G.smooth(-5.2, -7.0, x)) * float(G.smooth(-2.5, -4.5, z))
# What is there to be seen has nothing high in front of it: the name, down to its
# plank, the three who pull at the carrot, and the snail, which is not very tall.
# From x to x, in front of z, no higher than.
LOW = (((G.LEFT, -6.2), -1.0, 4.85), ((-7.25, -5.15), 1.12, 0.42), ((G.SNAIL[-1][0] - 0.5, G.SNAIL[0][0] + 0.4), 1.60, 0.16))


def keep_low():
    for s in SPOTS:
        for (a, b), z, under in LOW:
            if a < s[1] < b and s[3] > z:
                s[5] = min(s[5], (under - s[2]) / HIGH[s[0]])


GRASS = ("lawn", "mid", "tall")
HOUSE, YARD = ("shell", "leaves", "attic", "surf", "workshop"), ("yard", "land")


def hard_things():
    """What a plant has to grow past: the house, and what stands in the garden,
    but not the ground, and not what is a leaf itself."""
    M.company(HOUSE + YARD)
    bpy.context.view_layer.update()
    V, T, thin = triangles(M.others)
    for o in M.others:
        bpy.data.objects.remove(o, do_unlink=True)
    M.others = []
    V = np.stack([V[:, 0], V[:, 2], -V[:, 1]], 1)  # as the house counts
    above = V[:, 1] - G.height(V[:, 0], V[:, 2])
    T = T[(above[T].max(axis=1) > 0.14) & ~np.isin(thin, (0.55, 0.6))]
    return BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)


def goes_through(spot, things):
    """Does any of it? Also when the breeze has it as far over as it goes (sway() in motion.ts)."""
    corners, faces = SHAPE[spot[0]]
    m = np.array(stands(spot))
    p = corners @ m[:3, :3].T + m[:3, 3]
    h = np.maximum(p[:, 1] - spot[2], 0)
    k = h * h / (h + 2.5)
    for dx, dz in ((0, 0), (0.033, 0.010), (-0.033, 0.010), (0.033, -0.010), (-0.033, -0.010)):
        if BVHTree.FromPolygons((p + np.stack([k * dx, 0 * k, k * dz], 1)).tolist(), faces).overlap(things):
            return True
    return False


def finds_room(spot, things):
    """Turns a plant until it goes clear of everything. False: there is no room for it here."""
    for _ in range(16):
        if not goes_through(spot, things):
            return True
        spot[4] = (spot[4] + 2.39996 + math.pi) % (2 * math.pi) - math.pi
    return False


free = lambda x, z: float(1 - G.in_plot(x, z, grow=0.45))  # where a flower is in nobody's way


def weed(things):
    """Takes away what should not have come up: flowers on a spot that is taken
    or close beside it, grass under something, and what has no room. Returns how
    many of what."""
    stay, gone = [], {}
    for s in SPOTS:
        kind = s[0].rsplit("_", 1)[0]
        if kind.startswith("lawn"):  # (it may lean on a thing, but not grow up inside it)
            ok = things.ray_cast(Vector((s[1], s[2] + 0.05, s[3])), Vector((0, 1, 0)), 0.6)[0] is None
        else:
            ok = (kind.startswith(GRASS) or free(s[1], s[3]) > 0.5) and finds_room(s, things)
        if ok:
            stay.append(s)
        else:
            gone[kind] = gone.get(kind, 0) + 1
            if s[8] == 0.0:
                print(f"  {s[0]} at ({s[1]}, {s[3]}) was put there by hand, and there is no room for it")
    SPOTS[:] = stay
    print("  weeded: " + (", ".join(f"{n} {k}" for k, n in gone.items()) or "nothing"))
    return gone


def sow_all(things):
    # the lawn: dense where it is cut off, thinner where one row hides the next
    sow(420, some("lawn"), lawn, z=(1.45, 2.17), apart=0.07, scale=(0.75, 1.15))
    sow(520, some("lawn_mid"), lawn, z=(-1.6, 1.5), deep=1.3, apart=0.11, scale=(0.8, 1.3))
    sow(1000, some("lawn_far"), lawn, z=(-5.5, 0.6), deep=1.15, apart=0.10, scale=(0.85, 1.35))
    sow(280, some("lawn_far"), lambda x, z: wild(x, z), z=(-3, 2.17), apart=0.1, scale=(1.0, 1.7))
    # the meadow
    sow(220, some("mid"), lambda x, z: max(edge(x, z), 0.35 * wild(x, z)), z=(-7, 2.1), deep=1.2, scale=(0.7, 1.25))
    sow(300, some("tall"), lambda x, z: wild(x, z) ** 1.5, z=(-6.5, 2.05), deep=1.1, apart=0.22, scale=(0.75, 1.2))
    sow(430, some("tall_far"), lambda x, z: wild(x, z), z=(-14, -5.0), apart=0.25, scale=(0.8, 1.35))
    # and what flowers in it
    meadow = lambda x, z: wild(x, z) ** 2
    quiet = lambda x, z: meadow(x, z) * calm(x, z)
    sow(56, some("timothy"), meadow, z=(-12, 1.7), apart=0.5, scale=(0.85, 1.15))
    sow(12, some("daisy"), quiet, z=(-5.5, 1.5), apart=0.8, scale=(0.85, 1.1))
    sow(34, some("daisy_far"), quiet, z=(-13, -4), apart=0.7, scale=(0.85, 1.15))
    sow(46, some("buttercup"), meadow, z=(-11, 1.8), apart=0.5, scale=(0.85, 1.15))
    sow(34, some("clover"), lambda x, z: max(edge(x, z), 0.3 * wild(x, z)), z=(-6, 1.9), apart=0.45, scale=(0.8, 1.15))
    sow(34, some("harebell"), lambda x, z: max(edge(x, z), 0.5 * wild(x, z)), z=(-8, 1.9), apart=0.45, scale=(0.85, 1.15))
    sow(26, some("cornflower"), meadow, z=(-10, 1.2), apart=0.7, scale=(0.85, 1.15))
    sow(15, some("poppy"), meadow, z=(-10, 0.8), apart=1.2, scale=(0.85, 1.1))
    sow(11, some("parsley"), quiet, z=(-14, -5.5), apart=1.8, scale=(0.85, 1.1), lean=0.03)
    # what likes it where people walk
    sow(9, ["dandelion_0"], lambda x, z: lawn(x, z) * (1 - float(G.wild(x, z))), z=(-3.2, 1.6), apart=1.4, scale=(0.7, 1.0))
    sow(30, some("white_clover"), lambda x, z: lawn(x, z) * (1 - float(G.wild(x, z))), z=(-3.0, 2.0), apart=0.7, scale=(0.75, 1.1))
    sow(9, ["strawberry_0"], edge, z=(-3.6, 1.9), apart=0.7, scale=(0.85, 1.15))
    # the ones that make the picture, put where they belong by hand
    for kind, x, z, s in (
        ("daisy_0", -14.3, 0.9, 1.0), ("daisy_1", -15.4, 1.4, 1.0), ("daisy_2", -13.9, 1.7, 1.0), ("poppy_1", -14.9, 0.2, 1.0), ("cornflower_1", -15.9, 0.9, 1.0),
        ("harebell_0", -14.5, 1.8, 1.05), ("harebell_1", -14.2, 1.3, 1.1), ("clover_0", -15.1, 1.9, 1.1), ("buttercup_0", -16.1, 1.6, 1.0),
        ("daisy_0", 9.2, -2.9, 1.0), ("daisy_1", 10.4, -2.3, 1.0), ("poppy_0", 11.2, -2.0, 1.0), ("poppy_1", 8.5, -4.6, 1.1), ("cornflower_0", 12.3, -1.6, 1.0),
        ("daisy_2", 13.4, -0.6, 1.1), ("harebell_0", 9.8, -2.5, 1.0), ("clover_0", 14.25, 0.9, 1.1), ("buttercup_0", 12.9, -1.1, 1.0), ("cornflower_0", -9.9, -2.9, 1.0), ("poppy_0", -10.9, -3.3, 1.0),
        ("strawberry_0", -7.9, -0.9, 0.9), ("strawberry_0", 8.05, -1.15, 1.0), ("strawberry_0", -8.8, -0.75, 0.9),
    ):
        plant(kind, x, z, scale=s, always=True)
    keep_low()
    # Further out, where only a wide window looks: the same again, thinner and
    # thinner. A phone leaves out most of it.
    n = len(SPOTS)
    thin = lambda x: 1 - 0.8 * float(max(G.smooth(-18.5, G.LEFT - 1, x), G.smooth(16.0, G.RIGHT + 1, x)))
    for x, k in (((G.LEFT + 0.25, -16.5), 1.0), ((15.5, G.RIGHT - 0.25), 0.4)):
        out = lambda n, kinds, z, chance=lambda x, z: 1.0, x=x, k=k, **o: sow(round(n * k), kinds, lambda x, z: wild(x, z) * thin(x) * chance(x, z), x=x, z=z, **o)
        out(170, some("lawn_far"), (-3.0, 2.17), apart=0.1, scale=(1.0, 1.7))
        out(34, some("mid"), (-2.0, 2.1), scale=(0.7, 1.25))
        out(46, some("tall"), (-2.5, 2.05), apart=0.22, scale=(0.75, 1.1))
        out(190, some("tall_far"), (-14, -2.0), apart=0.25, scale=(0.8, 1.3))
        far = lambda x, z: calm(x, z)
        out(14, some("timothy"), (-12, 1.0), apart=0.5, scale=(0.85, 1.1))
        out(9, some("daisy_far"), (-12, 0.5), far, apart=0.7, scale=(0.85, 1.1))
        out(7, some("buttercup"), (-9, 1.6), apart=0.5, scale=(0.85, 1.15))
        out(8, some("harebell"), (-6, 1.9), apart=0.45, scale=(0.85, 1.15))
        out(5, some("cornflower"), (-8, 1.2), apart=0.7, scale=(0.85, 1.1))
        out(5, some("poppy"), (-8, 0.8), apart=1.2, scale=(0.85, 1.05))
    for s in SPOTS[n:]:
        s[8] = 0.45 + 0.55 * s[8]
    gone = weed(things)
    # the small ones on the lawn come up again beside what was in their way
    yard = lambda x, z: lawn(x, z) * (1 - float(G.wild(x, z))) * free(x, z)
    sow(gone.get("dandelion", 0), ["dandelion_0"], yard, z=(-3.4, 1.9), apart=0.8, scale=(0.6, 0.95), past=things)
    sow(gone.get("white_clover", 0), some("white_clover"), yard, z=(-3.2, 2.05), apart=0.4, scale=(0.7, 1.1), past=things)
    sow(gone.get("strawberry", 0), ["strawberry_0"], lambda x, z: max(edge(x, z), 0.5 * yard(x, z)), z=(-3.6, 2.0), apart=0.7, scale=(0.8, 1.1), past=things)
    # the clocks stand where a hand can reach them: none behind an open wall of the house
    for i, (kind, x, z, s) in enumerate((("clock_0", -9.7, -1.0, 1.0), ("clock_1", -6.2, -0.3, 1.0), ("clock_1", 8.95, -0.6, 1.05), ("clock_1", 10.75, 1.8, 1.0), ("clock_0", -14.65, -1.65, 1.1))):
        plant(kind, x, z, scale=s, lean=0.02, always=True)
        if not finds_room(SPOTS[-1], things):
            print(f"  clock:{i} at ({x}, {z}) stands in something")
        M.anchor(f"clock:{i}", tuple(stands(SPOTS[-1]) @ Vector(HEADS[kind])), r=round(0.42 * s, 3), foot=[round(c, 3) for c in SPOTS[-1][1:4]])
    # and a butterfly sits down on what it can see from above, one here and one there
    n, last = 0, -99
    for s in sorted((s for s in SPOTS if s[0].startswith(("daisy", "cornflower", "clover")) and s[3] > -3.6), key=lambda s: s[1]):
        if s[1] - last < 0.9 or abs(s[1]) < 3.4 or not -17 < s[1] < 16:
            continue
        x, y, z, r = TOP[s[0]]
        M.anchor(f"perch:{n}", tuple(stands(s) @ Vector((x, y, z))), r=round(r * s[5], 3), foot=[round(c, 3) for c in s[1:4]])
        s[8], n, last = 0.0, n + 1, s[1]
    print(f"  {n} flowers to sit on")


# ---------------------------------------------------------------- the light in the air

AIR = dict(at=(-17.5, -0.3, -14.5), span=(34.0, 13.0, 19.0), size=(136, 32, 52))  # from, how far, boxes: closer together near the ground


def rays(n, up):
    """n directions over the whole ball, and how bright the sky is there: as in Module.leaf_light."""
    d = []
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r, a = math.sqrt(1 - y * y), i * 2.39996
        v = Vector((r * math.cos(a), r * math.sin(a), y))
        d.append((v, 0.16 + 0.99 * max(0.0, min(1.0, (v.dot(up) + 0.55) / 1.4))))
    return d


def air(draft=False):
    """Two numbers for every box of air: the share of the sun that gets there,
    and the share of the sky. A wall stops a ray; a leaf lets half of it through."""
    t = time.time()
    M.company(HOUSE + YARD)
    bpy.context.view_layer.update()
    V, T, thin = triangles(list(M.others) + list(M.objects))
    thin = thin.tolist()
    tree = BVHTree.FromPolygons(V.tolist(), T.tolist(), all_triangles=True)
    print(f"  {len(T) / 1000:.0f} thousand triangles in the way, {time.time() - t:.0f}s")

    def left(at, d, far):
        k = 1.0
        for _ in range(12):
            hit, _, i, dist = tree.ray_cast(at, d, far)
            if hit is None:
                return k
            k *= thin[i]
            if k < 0.04:
                return 0.0
            at, far = hit + d * 0.004, far - dist - 0.004
        return k

    sun = -to_blender(SUN).normalized()
    a, b = sun.orthogonal().normalized(), None
    b = sun.cross(a)
    suns = [(sun + (a * math.cos(q) + b * math.sin(q)) * 0.022 * k).normalized() for q, k in ((0.3, 1), (2.4, 1), (4.5, 1))]
    sky = rays(8 if draft else 14, to_blender(WINDOW).normalized())
    whole = sum(w for _, w in sky)
    nx, ny, nz = (c // 2 if draft else c for c in AIR["size"])
    (x0, y0, z0), (sx, sy, sz) = AIR["at"], AIR["span"]
    X, Y, Z = x0 + sx * (np.arange(nx) + 0.5) / nx, y0 + sy * ((np.arange(ny) + 0.5) / ny) ** 2, z0 + sz * (np.arange(nz) + 0.5) / nz
    ground = G.height(*np.meshgrid(X, Z))
    out = np.zeros((nz, ny, nx, 2))
    q = random.Random(5)
    for k, z in enumerate(Z):
        for i, x in enumerate(X):
            low = ground[k, i] + 0.02 if z < G.FRONT else -9
            first = None
            for j, y in enumerate(Y):
                if y < low:
                    continue                    # in the ground: what is just above it holds there too
                s = l = 0.0
                for d in suns:
                    at = to_blender((x + q.uniform(-0.5, 0.5) * sx / nx, max(low, y + q.uniform(-0.4, 0.4) * 2 * (j + 0.5) / ny**2 * sy), z + q.uniform(-0.5, 0.5) * sz / nz))
                    s += left(at, d, 60)
                at = to_blender((x, y, z))
                for d, w in sky:
                    l += w * left(at, d, 14)
                out[k, j, i] = s / len(suns), l / whole
                if first is None:
                    first = out[k, j, i]
                    out[k, :j, i] = first
    print(f"  the light in {nx} x {ny} x {nz} boxes of air, {time.time() - t:.0f}s")
    for o in M.others:
        bpy.data.objects.remove(o, do_unlink=True)
    return np.clip(out * 255 + 0.5, 0, 255).astype(np.uint8)


def write(block):
    """meadow.bin.gz: eight small whole numbers for every plant, kind after kind,
    and then the block, two bytes a box: x runs fastest, then y, then z."""
    kinds = list(KINDS)
    spots = sorted(SPOTS, key=lambda s: kinds.index(s[0]))
    rows = np.array([(s[1] * 1000, s[2] * 1000, s[3] * 1000, s[5] * 10000, s[4] * 10000, s[6] * 10000, s[7] * 10000, s[8] * 32767) for s in spots])
    assert np.abs(rows).max() < 32768, "too far out, or too large"
    data = np.round(rows).astype("<i2").tobytes() + block.tobytes()
    with open(os.path.join(PUBLIC, "meadow.bin.gz"), "wb") as f:
        f.write(gzip.compress(data, 9, mtime=0))
    M.anchor("plants", (0, 0, 0), kinds=[[k, sum(s[0] == k for s in spots)] for k in kinds])
    M.anchor("air", AIR["at"], span=AIR["span"], size=[block.shape[2], block.shape[1], block.shape[0]])
    print(f"  meadow.bin.gz: {os.path.getsize(os.path.join(PUBLIC, 'meadow.bin.gz')) / 1024:.0f} KB")


def one_material():
    """For the browser a plant is one piece, drawn in one go. The fourth number
    of its colour says what it is, half for what is green and one for a petal;
    the other three are kept as their root, as in Module.leaf_light."""
    leaf = next((m for m in bpy.data.materials if m.name.split(".")[0] == "leaf"), None)
    for o in M.objects:
        me = o.data
        petal = [m.name.split(".")[0] == "petal" for m in me.materials]
        col = me.color_attributes["Tint"].data
        for p in me.polygons:
            a = 1.0 if petal[p.material_index] else 0.5
            for li in p.loop_indices:
                c = col[li].color
                col[li].color = (math.sqrt(c[0]), math.sqrt(c[1]), math.sqrt(c[2]), a)
            p.material_index = 0
        me.materials.clear()
        me.materials.append(leaf)
    M.used = {"leaf"}


# ---------------------------------------------------------------- putting them out


def put_out():
    """In Blender: every plant in its place, instead of the patterns, and all of
    it in one piece. (As thousands of pieces it makes every single ray slow.)"""
    sc = bpy.context.scene
    patterns = {o.name: o for o in M.objects}
    bpy.ops.object.select_all(action="DESELECT")
    for s in SPOTS:
        q = bpy.data.objects.new(s[0], patterns[s[0]].data.copy())
        q.matrix_world = SWAP @ stands(s) @ SWAP.inverted()
        sc.collection.objects.link(q)
        q.select_set(True)
        bpy.context.view_layer.objects.active = q
    for o in M.objects:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.object.join()
    M.objects = [bpy.context.view_layer.objects.active]


if __name__ == "__main__":
    grow_all()
    sow_all(hard_things())
    used = {}
    for s in SPOTS:
        used[s[0]] = used.get(s[0], 0) + 1
    print(f"  {len(SPOTS)} plants, {sum(COST[k] * n for k, n in used.items()) / 1000:.0f} thousand triangles")
    for stem in dict.fromkeys(k.rsplit("_", 1)[0] for k in KINDS):
        ks = some(stem)
        print(f"    {stem:14s} {sum(used.get(k, 0) for k in ks):5d} x {sum(COST[k] for k in ks) / len(ks):5.0f} = {sum(COST[k] * used.get(k, 0) for k in ks) / 1000:6.1f}k")
    if "--plants" in A:
        M.build()
        n = len(KINDS)
        M.preview(opt("--plants"), cam=(n * 1.2, 7, 90), look=(n * 1.2 - 1.2, 6.5, 0), fov=float(opt("--fov", "13")), size=tuple(int(c) for c in opt("--size", "1800x420").split("x")), spp=int(opt("--spp", "16")))
    elif "--keep" in A:
        M.build()
        put_out()
        M.keep()
    else:
        M.build()
        patterns = [(o.name, o.data, o.location.copy()) for o in M.objects]
        put_out()
        write(air("--draft" in A))
        for o in M.objects:
            bpy.data.objects.remove(o, do_unlink=True)
        M.objects = []
        for name, me, at in patterns:
            o = bpy.data.objects.new(name, me)
            o.location = at
            bpy.context.scene.collection.objects.link(o)
            M.objects.append(o)
        one_material()
        M.export()
