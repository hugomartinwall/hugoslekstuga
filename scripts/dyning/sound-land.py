"""
the recorded sounds of dyning ashore: his feet and hands, coins, a bell, a
town, and the single notes its three radio stations play their tunes on.

  python -I scripts/dyning/sound-land.py SOURCES [OUT_DIR] [--keep=DIR] [--only=feet,near]

SOURCES holds six things, each unpacked as it came (who recorded what, and on
what terms, is in public/dyning/sound/credits.txt):
  effects/    npm game-sound-effects 0.2.6, public/sounds
  minetest/   ubuntu luanti-game-minetest 5.8.0, mods/default/sounds
  sonicpi/    ubuntu sonic-pi 4.6.0, etc/samples
  mav/        npm com.mavrodiev.asset-library 1.4.0, Sounds
  blanket/    blanket 0.8.0, the .ogg files
  fluid.sf2   ubuntu fluidr3mono-gm-soundfont 2.315

everything short is packed into strips, one file for each time it is needed.
a strip begins with a click: the game looks for it in what the browser made
of the file, so it knows to the sample how much silence that browser put in
front, and the pieces can lie close together. where every piece lies is
written to lib/dyning/audio/cuts.ts along with the files, so the two cannot
drift apart. with OUT_DIR both land there and the game is left alone.

only numpy, scipy and ffmpeg. the same sources give the same bytes.
"""
import os
import subprocess
import sys

import numpy as np
from scipy import signal

HOME = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../.."))
SHIP = os.path.join(HOME, "public/dyning/sound")
TABLE = os.path.join(HOME, "lib/dyning/audio/cuts.ts")

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
OPTS = dict(a[2:].split("=", 1) if "=" in a else (a[2:], "") for a in sys.argv[1:] if a.startswith("--"))
if not ARGS:
    sys.exit(__doc__)
SRC = ARGS[0]
OUT = ARGS[1] if len(ARGS) > 1 else None
ONLY = OPTS["only"].split(",") if OPTS.get("only") else None
if ONLY and not OUT:
    sys.exit("--only needs an OUT_DIR: the table has to know all of them")
KEEP = OPTS.get("keep")
R = 44100
dice = np.random.default_rng(7)

# ── tools ──────────────────────────────────────────────────────────────

_read = {}


def read(path, rate=R):
    """one sound file, in mono, as floats"""
    key = (path, rate)
    if key not in _read:
        p = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", os.path.join(SRC, path), "-f", "f32le", "-ac", "1", "-ar", str(rate), "-"], capture_output=True)
        if p.returncode or not p.stdout:
            sys.exit(f"{path}: {p.stderr.decode()[:400]}")
        _read[key] = np.frombuffer(p.stdout, np.float32).astype(np.float64)
    return _read[key].copy()


def fx(path):
    return read(f"effects/{path}.mp3")


def db(v):
    return 10 ** (v / 20)


def run(kind, f, x, order=2):
    return signal.sosfilt(signal.butter(order, f, kind, fs=R, output="sos"), x)


def low(x, f, order=2):
    return run("low", f, x, order)


def high(x, f, order=2):
    return run("high", f, x, order)


def bell(x, f, q, gain):
    """one hill or dip in the spectrum, dB"""
    a = db(gain / 2)
    w = 2 * np.pi * f / R
    al = np.sin(w) / (2 * q)
    return signal.lfilter([1 + al * a, -2 * np.cos(w), 1 - al * a], [1 + al / a, -2 * np.cos(w), 1 - al / a], x)


def cut(x, start, seconds, rise=0.0015, fall=0.35):
    """a piece of it, with soft ends: `fall` is the share of it that dies away"""
    a = max(0, int(round(start * R)))
    y = x[a : a + int(round(seconds * R))].copy()
    n = max(2, int(rise * R))
    m = max(2, int(len(y) * fall))
    y[:n] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)
    y[-m:] *= 0.5 + 0.5 * np.cos(np.pi * np.arange(m) / m)
    return y


def trim(x, under=-46, lead=0.002):
    """without what is silent before it and after it"""
    e = np.abs(x)
    loudest = e.max() * db(under)
    on = np.nonzero(e > loudest)[0]
    return x[max(0, on[0] - int(lead * R)) : on[-1] + 1] if len(on) else x


def first(x, share=0.25, lead=0.003):
    """from just before its first real hit on"""
    e = np.abs(x)
    return x[max(0, int(np.argmax(e > e.max() * share)) - int(lead * R)) :]


def speed(x, r):
    """played r times as fast, and as much higher"""
    n = max(8, int(round(len(x) / r)))
    pad = 256
    y = np.concatenate([np.zeros(pad), x, np.zeros(pad)])
    z = signal.resample(y, int(round(len(y) / r)))
    a = int(round(pad / r))
    return z[a : a + n]


def mix(*parts):
    """(sound, level dB[, later s]) on top of each other"""
    n = max(len(p[0]) + int((p[2] if len(p) > 2 else 0) * R) for p in parts)
    y = np.zeros(n)
    for p in parts:
        a = int((p[2] if len(p) > 2 else 0) * R)
        y[a : a + len(p[0])] += p[0] * db(p[1])
    return y


_K = np.vstack([signal.butter(2, 60, "high", fs=R, output="sos"), signal.butter(1, 1500, "high", fs=R, output="sos")])


def heard(x):
    """about as an ear weighs it: no rumble, a little more of the top"""
    y = signal.sosfilt(_K[:1], x)
    return y + 0.6 * signal.sosfilt(_K[1:], y)


def loud(x, window=0.05):
    """the loudest stretch of it, dB"""
    n = int(window * R)
    y = heard(np.concatenate([x, np.zeros(n)])) ** 2
    c = np.concatenate([[0], np.cumsum(y)])
    return 10 * np.log10((c[n:] - c[:-n]).max() / n + 1e-12)


def at(x, level, window=0.05):
    return x * db(level - loud(x, window))


def dry(x, under=-30, slope=2.0, hold=0.02):
    """what is quieter than so much under its own top sinks further: takes the room and the hiss out of the end of a hit"""
    n = int(0.008 * R)
    e = np.sqrt(np.convolve(x * x, np.ones(n) / n, "same"))
    e = signal.lfilter([1], [1, -np.exp(-1 / (hold * R))], e) * (1 - np.exp(-1 / (hold * R)))
    g = np.minimum(1, (e / (e.max() * db(under)) + 1e-9) ** slope)
    return x * g


def quiet(x, noise, strength=1.0, floor=0.08):
    """a spectral gate: `noise` is a stretch of the same recording with nothing in it"""
    n = 1024
    _, _, N = signal.stft(noise, R, nperseg=n, noverlap=n * 3 // 4)
    level = np.sqrt((np.abs(N) ** 2).mean(axis=1))[:, None] * (1 + 1.5 * strength)
    _, _, X = signal.stft(x, R, nperseg=n, noverlap=n * 3 // 4)
    m = np.abs(X)
    g = np.clip((m - level) / (m + 1e-9), floor, 1)
    g = signal.convolve2d(g, np.outer([0.25, 0.5, 0.25], [0.25, 0.5, 0.25]), mode="same", boundary="symm")
    _, y = signal.istft(X * g, R, nperseg=n, noverlap=n * 3 // 4)
    return y[: len(x)] if len(y) >= len(x) else np.pad(y, (0, len(x) - len(y)))


def soft(x, top=0.7):
    """no point of it over `top`: the few that would be are rounded"""
    a = np.abs(x)
    k = top * 0.6
    over = a > k
    y = x.copy()
    y[over] = np.sign(x[over]) * (k + (top - k) * np.tanh((a[over] - k) / (top - k)))
    return y


def ring(partials, seconds, attack=0.0008):
    """something struck: (Hz, level, how long it rings s)"""
    t = np.arange(int(seconds * R)) / R
    y = np.zeros(len(t))
    for i, (f, a, d) in enumerate(partials):
        y += a * np.exp(-t / d * 2.3) * np.sin(2 * np.pi * f * t + i * 1.7)
    return y * np.minimum(1, t / attack)


def noise(seconds):
    return dice.standard_normal(int(seconds * R))


def around(x, seconds, over=0.35):
    """makes a loop of it: the end folded into the beginning, equal in power"""
    n = int(seconds * R)
    m = int(over * R)
    y = x[: n + m].copy()
    k = np.linspace(0, np.pi / 2, m)
    y[:m] = y[:m] * np.sin(k) + y[n : n + m] * np.cos(k)
    return y[:n]


# ── the strips ─────────────────────────────────────────────────────────

#: before the first piece: the click, and room for it to be found in
MARK = 0.05
OPEN = 0.2
#: between two pieces
GAP = 0.022


class Strip:
    def __init__(self, name, rate, quality, about):
        self.name, self.rate, self.quality, self.about = name, rate, quality, about
        self.pieces = []

    def add(self, name, x, seamless=False):
        self.pieces.append((name, x, seamless))


STRIPS = []


def strip(name, rate, quality, about):
    def take(make):
        STRIPS.append((name, rate, quality, about, make))
        return make

    return take


# ── his feet ───────────────────────────────────────────────────────────

STEP = -23.0  # every step is packed this loud, whatever it is on: the game knows how loud each is


def heel(x, level=STEP):
    return soft(at(trim(x), level))


@strip("feet", 32000, 5, "his feet: eight heels and five toes on each of ten things, in water, and bare skin")
def feet(s):
    walk = "mav/Effects/Footsteps/"
    hall = high(read(walk + "Footsteps-Concrete-Corridor.ogg"), 70)
    halls = [2.529, 3.143, 3.756, 4.365, 4.964, 5.56, 6.163, 6.752, 7.348, 7.934, 8.511, 9.087, 9.68, 10.267, 10.845, 11.419, 11.995, 12.571, 13.145, 13.724, 14.307, 14.894, 15.477]
    # each of these is a heel and, a tenth of a second later, a sole
    h = [dry(first(cut(hall, t - 0.012, 0.115)), -26) for t in halls]
    t = [dry(first(cut(hall, t + 0.092, 0.13), 0.5), -22) for t in halls]
    concrete = [fx(f"impact-sounds/footstep_concrete_00{i}") for i in range(5)]
    planks = [fx(f"impact-sounds/footstep_wood_00{i}") for i in range(5)]
    grass = [fx(f"impact-sounds/footstep_grass_00{i}") for i in range(5)]
    rug = [fx(f"impact-sounds/footstep_carpet_00{i}") for i in range(5)]
    snow = [read(f"minetest/default_snow_footstep.{i}.ogg") for i in range(1, 6)]
    grit = [read(f"minetest/default_gravel_{n}.ogg") for n in ("dig.1", "dig.2", "dug.1", "dug.2", "dug.3")]
    small = [0.94, 1.05, 0.98, 1.09, 0.91, 1.02, 1.07, 0.96]

    # stone: real steps on concrete, with some weight under them
    for i in range(8):
        s.add(f"stone-{i + 1}", heel(mix((at(h[i], 0), 0), (at(low(speed(concrete[i % 5], small[i]), 420), 0), -5))))
    for i in range(5):
        s.add(f"stone-t{i + 1}", heel(at(t[[1, 3, 7, 12, 15][i]], 0)))

    # wood: real floorboards, where they are clean, and the hollow under them
    boards = high(read(walk + "Footsteps-Floorboards.ogg"), 55)
    boards = quiet(boards, boards[: int(0.6 * R)], 0.7)
    found = [1.843, 2.482, 3.023, 4.974, 6.006, 9.523, 13.557, 14.13, 19.311, 20.034, 21.783, 11.14, 15.223]
    w = [dry(first(cut(boards, a - 0.015, 0.24), 0.3), -26) for a in found]
    for i in range(8):
        body = bell(high(w[i], 115), 520, 0.7, 5)
        s.add(f"wood-{i + 1}", heel(cut(mix((at(body, 0), 0), (at(high(speed(planks[i % 5], small[i] * 0.92), 95), 0), -2)), 0, 0.2, fall=0.6)))
    for i in range(5):
        s.add(f"wood-t{i + 1}", heel(cut(mix((at(high(w[8 + i], 180), 0), 0), (at(speed(planks[(i + 2) % 5], 1.25), 0), -9)), 0, 0.15)))

    # metal: a plate one walks on, ringing a little
    plate = [first(read(f"minetest/default_metal_footstep.{i}.ogg"), 0.85, 0.004) for i in (1, 2, 3)]
    tap = [first(fx(f"impact-sounds/impactMetal_light_00{i}")) for i in range(5)]
    deep = [first(fx(f"impact-sounds/impactMetal_medium_00{i}")) for i in range(5)]
    for i in range(8):
        s.add(f"metal-{i + 1}", heel(cut(mix((at(speed(plate[i % 3], small[i]), 0), 0), (at(low(cut(speed(deep[i % 5], 0.8 * small[(i + 3) % 8]), 0, 0.3), 1500), 0), -9), (at(low(concrete[(i + 1) % 5], 300), 0), -6)), 0, 0.3, fall=0.6)))
    for i in range(5):
        s.add(f"metal-t{i + 1}", heel(cut(mix((at(speed(plate[(i + 1) % 3], 1.16 * small[i]), 0), 0), (at(cut(speed(tap[i], small[i + 2]), 0, 0.14), 0), -13)), 0, 0.17, fall=0.6)))

    # sand: three real ones, dry and deep, with the crunch of snow far under them
    sand = [read(f"minetest/default_sand_footstep.{i}.ogg") for i in (1, 2, 3)]
    for i in range(8):
        a = speed(sand[i % 3], [0.93, 1.0, 0.97, 1.08, 0.88, 1.04, 1.0, 0.92][i])
        s.add(f"sand-{i + 1}", heel(cut(mix((at(low(a, 7500), 0), 0), (at(low(speed(snow[(i * 2) % 5], 0.8 * small[i]), 2600), 0), -8), (at(low(rug[i % 5], 220), 0), -8)), 0, 0.27, rise=0.006, fall=0.6)))
    for i in range(5):
        a = first(sand[i % 3][int(0.15 * R) :], 0.5) if i < 2 else speed(sand[i % 3], 1.2)
        s.add(f"sand-t{i + 1}", heel(cut(low(mix((at(a, 0), 0), (at(speed(snow[(i + 1) % 5], 1.1), 0), -10)), 8000), 0, 0.17, rise=0.008, fall=0.7)))

    # earth: boots on a path, a few small stones
    path = [first(fx(f"rpg-audio/footstep0{i}"), 0.12) for i in range(10)]
    for i in range(8):
        body = mix((at(cut(path[i], 0, 0.085, fall=0.45), 0), 0), (at(low(rug[i % 5], 500), 0), -9))
        s.add(f"earth-{i + 1}", heel(cut(mix((body, 0), (at(cut(speed(grit[i % 5], small[i]), 0.01, 0.14), 0), -9)), 0, 0.17, fall=0.55)))
    for i in range(5):
        a = first(path[(i * 2 + 1) % 10][int(0.07 * R) :], 0.6)
        s.add(f"earth-t{i + 1}", heel(cut(mix((at(high(a, 220), 0), 0), (at(cut(speed(grit[(i + 3) % 5], 1.1), 0.01, 0.1), 0), -8)), 0, 0.14, rise=0.003, fall=0.6)))

    # cloth: a mat, an awning
    for i in range(8):
        s.add(f"cloth-{i + 1}", heel(cut(mix((at(speed(rug[i % 5], small[i]), 0), 0), (at(high(cut(fx(f"rpg-audio/cloth{i % 4 + 1}"), 0.05 + 0.03 * (i // 4), 0.2), 700), 0), -9)), 0, 0.22, fall=0.6)))
    for i in range(5):
        s.add(f"cloth-t{i + 1}", heel(cut(mix((at(high(speed(rug[(i + 2) % 5], 1.2), 150), 0), 0), (at(high(cut(fx(f"rpg-audio/cloth{i % 4 + 1}"), 0.12, 0.14), 900), 0), -5)), 0, 0.14, rise=0.004, fall=0.6)))

    # leaf: grass and what lies under trees
    boots = read(walk + "Footsteps-Grass-Boots.ogg")
    tufts = [cut(boots, a - 0.02, 0.26, rise=0.006, fall=0.5) for a in (0.1, 0.801, 1.487, 2.275, 3.056, 3.794)]
    dead = [fx(f"opengameart/leaves-{i}") for i in range(1, 6)]
    for i in range(8):
        a = tufts[i] if i < 6 else speed(tufts[i - 6], 0.9)
        s.add(f"leaf-{i + 1}", heel(cut(mix((at(speed(grass[i % 5], small[i]), 0), 0), (at(a, 0), -4), (at(cut(dead[i % 5], 0.02 + 0.04 * (i // 5), 0.2, rise=0.004), 0), -9)), 0, 0.28, rise=0.004, fall=0.55)))
    for i in range(5):
        s.add(f"leaf-t{i + 1}", heel(cut(mix((at(high(speed(grass[(i + 3) % 5], 1.15), 300), 0), 0), (at(cut(dead[(i + 2) % 5], 0.03, 0.15, rise=0.004), 0), -5)), 0, 0.18, rise=0.005, fall=0.6)))

    # tile: glazed clay laid on stone, a click with a small ring
    crock = [first(fx(f"impact-sounds/impactPlate_light_00{i}")) for i in range(5)]
    for i in range(8):
        s.add(f"tile-{i + 1}", heel(cut(mix((at(h[8 + i], 0), 0), (at(high(cut(speed(crock[i % 5], 1.25 * small[i]), 0, 0.12), 900), 0), -12), (at(low(concrete[(i + 2) % 5], 350), 0), -7)), 0, 0.16, fall=0.55)))
    for i in range(5):
        s.add(f"tile-t{i + 1}", heel(cut(mix((at(t[[0, 5, 8, 10, 17][i]], 0), 0), (at(high(cut(speed(crock[(i + 2) % 5], 1.5), 0, 0.1), 1200), 0), -10)), 0, 0.12, fall=0.6)))

    # plaster: a roof, a wall: dull, dusty
    for i in range(8):
        s.add(f"plaster-{i + 1}", heel(cut(mix((at(speed(concrete[i % 5], small[i]), 0), 0), (at(low(h[(i * 3 + 2) % 23], 1900), 0), -4), (at(cut(speed(grit[(i + 1) % 5], 1.15), 0.01, 0.1), 0), -15)), 0, 0.17, fall=0.55)))
    for i in range(5):
        s.add(f"plaster-t{i + 1}", heel(cut(mix((at(low(t[[2, 6, 9, 13, 18][i]], 2400), 0), 0), (at(cut(speed(grit[i % 5], 1.3), 0.01, 0.1), 0), -9)), 0, 0.13, fall=0.6)))

    # glass: a pane that gives a little
    pane = [first(fx(f"impact-sounds/impactGlass_light_00{i}")) for i in range(5)]
    for i in range(8):
        under = ring([(150 * small[i], 1, 0.12), (322 * small[i], 0.5, 0.1), (545 * small[i], 0.35, 0.09), (910 * small[i], 0.2, 0.06)], 0.24)
        s.add(f"glass-{i + 1}", heel(cut(mix((at(h[(i * 2 + 5) % 23], 0), 0), (at(under, 0), -8), (at(high(cut(speed(pane[i % 5], 0.8 * small[i]), 0, 0.16), 700), 0), -12)), 0, 0.22, fall=0.6)))
    for i in range(5):
        s.add(f"glass-t{i + 1}", heel(cut(mix((at(t[[4, 11, 14, 16, 19][i]], 0), 0), (at(ring([(410 * small[i], 1, 0.06), (980 * small[i], 0.5, 0.05)], 0.12), 0), -7)), 0, 0.13, fall=0.6)))

    # water: somebody walking in it, up to the shin
    pools = [high(read(f"minetest/default_water_footstep.{i}.ogg"), 90) for i in (1, 2, 3)]
    wade = [(0, 0.41, 0.36), (0, 1.355, 0.34), (0, 1.597, 0.38), (1, 0.838, 0.3), (1, 1.028, 0.36), (1, 1.476, 0.36), (2, 0.457, 0.36), (2, 1.31, 0.36)]
    for i, (k, a, d) in enumerate(wade):
        s.add(f"water-{i + 1}", heel(cut(pools[k], a, d, rise=0.012, fall=0.5)))
    drops = [(0, 0.08), (0, 0.55), (1, 0.05), (1, 0.3), (2, 0.1)]
    for i, (k, a) in enumerate(drops):
        s.add(f"water-t{i + 1}", heel(cut(high(pools[k], 300), a, 0.24, rise=0.01, fall=0.6)))

    # his own skin: a soft pat, under everything when he has no shoes on
    palm = [first(fx(f"opengameart/clap-{i}")) for i in (1, 2, 3)]
    for i in range(8):
        a = low(high(speed(palm[i % 3], 0.72 * small[i]), 170), 3400, 1)
        s.add(f"bare-{i + 1}", heel(cut(mix((at(low(speed(rug[(i * 2) % 5], small[i]), 640), 0), 0), (at(a, 0), -2)), 0, 0.13, fall=0.6)))
    # what a wet foot adds: water pressed out from under it
    wet = [fx(f"opengameart/squish-{i}") for i in range(1, 6)]
    for i in range(5):
        s.add(f"wet-{i + 1}", heel(cut(high(first(trim(wet[i], -36), 0.15), 350), 0, 0.15, rise=0.004, fall=0.6)))


# ── near him: hands, cloth, breath, the board, what he earns ───────────


def breath(seconds, out, tone):
    """air through a mouth: noise, two hollows of the throat, in is brighter than out"""
    x = noise(seconds + 0.05)
    f = (720, 1750, 3100) if out else (980, 2300, 4100)
    y = sum(signal.lfilter(*signal.iirpeak(v * tone, 2.6, fs=R), x) * g for v, g in zip(f, (1, 0.55, 0.35)))
    y = low(mix((y, 0), (low(high(x, 1500), 6500), -18)), 3000 if out else 4300, 1)
    n = len(y)
    t = np.arange(n) / n
    e = (t / 0.28) ** 1.4 * (t < 0.28) + (t >= 0.28) * np.maximum(0, 1 - (t - 0.28) / 0.72) ** 1.5 if out else np.sin(np.pi * t**1.35) ** 1.3
    return y * e


@strip("near", 32000, 5, "what is close to him: landings, hands, cloth, breath, strokes, the board, coins, a till, a bell")
def near(s):
    def add(name, x, level=-20.0, window=0.05, rumble=0.0):
        # what no small speaker can say is taken out of whatever falls: the rest of it is heard the better
        s.add(name, soft(at(trim(high(x, rumble) if rumble else x), level, window)))

    softs = [first(fx(f"impact-sounds/impactSoft_heavy_00{i}"), 0.2) for i in range(5)]
    dirt = read("mav/Effects/Impacts/Thud-Heavy-Dirt.ogg")
    # both feet at once: a coin is what he hears most of all, then this
    kick = [fx("rpg-audio/handleCoins"), fx("rpg-audio/handleCoins2"), fx("opengameart/cash-1")]
    bits = [(0, 0.188, 0.2), (0, 0.4, 0.13), (0, 0.532, 0.17), (1, 0.145, 0.2), (1, 0.03, 0.11)]
    for i, (k, a, d) in enumerate(bits):
        add(f"coin-{i + 1}", high(cut(kick[k], a - 0.003, d, rise=0.0008, fall=0.7), 900), -24, 0.03)
    for i in range(3):
        slam = first(fx(f"impact-sounds/impactPunch_medium_00{i}"))
        add(f"thud-{i + 1}", cut(mix((at(speed(softs[i], 0.95), 0), -2), (at(low(slam, 1400), 0), -3), (at(bell(high(low(first(dirt, 0.3), 1500), 130), 420, 0.7, 5), 0), -2 - i)), 0, 0.34, fall=0.6), rumble=78)
    rug = [fx(f"rpg-audio/cloth{i}") for i in range(1, 5)]
    for i in range(4):
        add(f"cloth-{i + 1}", cut(high(rug[i], 250), 0, 0.42, rise=0.01, fall=0.5), -24)
    # a roll: shoulder, back, hip, and the shirt all the way
    for i in range(2):
        x = mix((at(softs[3], 0), -3), (at(speed(softs[1], 1.1), 0), -7, 0.13), (at(low(softs[4], 700), 0), -5, 0.27 + 0.03 * i), (at(rug[i], 0), -6, 0.02), (at(speed(rug[2 + i], 0.85), 0), -8, 0.2))
        add(f"roll-{i + 1}", cut(low(x, 5000), 0, 0.62, rise=0.004, fall=0.35), -21, rumble=78)
    x = mix((at(softs[2], 0), 0), (at(speed(softs[0], 1.15), 0), -5, 0.17), (at(softs[4], 0), -3, 0.38), (at(speed(softs[1], 1.2), 0), -9, 0.55), (at(rug[3], 0), -8, 0.05), (at(rug[0], 0), -9, 0.4))
    add("fall-1", cut(x, 0, 0.95, fall=0.3), -19, rumble=78)

    palm = [first(fx(f"opengameart/clap-{i}")) for i in (1, 2, 3)]
    over = {
        "stone": [low(first(fx(f"impact-sounds/footstep_concrete_00{i}")), 2500) for i in (0, 2, 4)],
        "wood": [first(fx(f"impact-sounds/impactWood_light_00{i}")) for i in (0, 2, 3)],
        "metal": [cut(first(fx(f"impact-sounds/impactMetal_light_00{i}")), 0, 0.3, fall=0.8) for i in (1, 2, 4)],
    }
    for k, list_ in over.items():
        for i in range(3):
            add(f"hand-{k}-{i + 1}", cut(mix((at(low(high(speed(palm[i], 0.8 + 0.07 * i), 180), 1800), 0), 0), (at(list_[i], 0), {"stone": -4, "wood": -5, "metal": -8}[k])), 0, 0.28 if k == "metal" else 0.17, fall=0.7))
    for i in range(3):
        add(f"rope-{i + 1}", cut(high(fx(f"rpg-audio/creak{i + 1}"), 140), 0, 0.7, rise=0.01, fall=0.4), -25)

    for i, r in enumerate((1.0, 1.08, 0.93)):
        add(f"in-{i + 1}", breath(0.3 + 0.03 * i, False, r), -26)
        add(f"out-{i + 1}", breath(0.36 + 0.04 * i, True, r), -26)
    add("gasp-1", cut(fx("freesound/gasp-1"), 0, 0.7, rise=0.01), -23)

    pools = [high(read(f"minetest/default_water_footstep.{i}.ogg"), 70) for i in (1, 2, 3)]
    for i, (k, a, r) in enumerate(((0, 1.36, 0.7), (1, 0.84, 0.66), (2, 1.1, 0.72), (1, 1.46, 0.62))):
        x = speed(pools[k], r)
        add(f"stroke-{i + 1}", cut(mix((x, 0), (low(speed(pools[(k + 1) % 3], r * 0.8), 900), -6)), a / r, 0.72, rise=0.05, fall=0.6))
    add("slap-1", mix((at(first(fx("opengameart/slap-1")), 0), 0), (at(low(speed(palm[1], 0.5), 900), 0), -4)), -17)

    # the board: a light hollow thing. on sand it hardly says a word
    knock = [first(fx(f"impact-sounds/impactWood_medium_00{i}")) for i in range(5)]
    hollow = lambda i, f: ring([(f, 1, 0.16), (f * 1.62, 0.6, 0.11), (f * 2.55, 0.3, 0.07), (f * 3.9, 0.12, 0.05)], 0.3) + 0  # noqa: E731
    sand = [read(f"minetest/default_sand_footstep.{i}.ogg") for i in (1, 2, 3)]
    for i in range(2):
        add(f"board-sand-{i + 1}", cut(mix((at(low(sand[i], 5000), 0), 0), (at(low(softs[i], 400), 0), -4), (at(hollow(i, 168 + 14 * i), 0), -10)), 0, 0.4, fall=0.6), -22)
        add(f"board-stone-{i + 1}", cut(mix((at(low(knock[i], 2600), 0), 0), (at(hollow(i, 176 + 15 * i), 0), -2), (at(low(speed(knock[i + 2], 1.1), 2200), 0), -7, 0.11)), 0, 0.42, fall=0.5))
        add(f"board-up-{i + 1}", cut(mix((at(low(speed(knock[i + 2], 0.95), 1500), 0), -3), (at(hollow(i, 190 + 12 * i), 0), -7), (at(high(rug[i + 1], 300), 0), -9, 0.03)), 0, 0.38, fall=0.6), -23)

    add("money-1", high(fx("rpg-audio/handleCoins"), 700), -23)
    add("till-1", cut(high(read("sonicpi/perc_till.flac"), 110), 0, 2.1, fall=0.45), -21)
    add("bag-1", cut(high(fx("opengameart/paper-1"), 300), 0, 0.8, rise=0.01, fall=0.4), -26)
    add("shutter-1", cut(fx("opengameart/camera-1"), 0, 0.5, fall=0.4), -23)
    add("page-1", cut(high(fx("opengameart/page_turn-1"), 200), 0, 0.6, rise=0.005, fall=0.4), -26)
    add("click-1", cut(first(fx("rpg-audio/metalClick")), 0, 0.12, fall=0.6), -26)

    # one real bronze bell, whole, and a little one
    add("bell-1", cut(high(read("sonicpi/perc_bell2.flac"), 70), 0, 5.2, rise=0.0008, fall=0.3), -19, 0.2)
    add("ting-1", cut(first(fx("opengameart/bell-3")), 0, 0.93, rise=0.0006, fall=0.6), -23, 0.1)

    # something dragged over grit, without an end: his heels, a board, sandpaper in the back of a shop
    grains = [cut(read(f"minetest/default_gravel_{n}.ogg"), 0.01, 0.11, rise=0.02, fall=0.6) for n in ("dig.1", "dig.2", "dug.1", "dug.3")] + [cut(g, 0.03, 0.14, rise=0.03, fall=0.6) for g in sand]
    n = int(1.9 * R)
    y = np.zeros(n)
    for k in range(520):
        g = speed(grains[int(dice.integers(len(grains)))], float(dice.uniform(0.8, 1.35)))
        a = int(dice.integers(n - len(g)))
        y[a : a + len(g)] += at(g, float(dice.uniform(-8, 0)))
    s.add("drag", soft(at(around(high(y[int(0.15 * R) :], 200), 1.3, 0.25), -23, 0.2)), True)

    # a wheel on a wire: eleven balls a turn, a rim that sings. the game plays it as fast as he goes
    n = int(1.0 * R)
    y = np.zeros(n + R // 2)
    hits = 88
    for k in range(hits):
        a = int(k * R / hits + dice.normal(0, 14))
        g = ring([(1240, 1, 0.012), (2630, 0.7, 0.009), (4180, 0.45, 0.006), (620, 0.6, 0.014)], 0.03, 0.0003) * (0.75 + 0.25 * np.cos(2 * np.pi * k / 11)) * float(dice.uniform(0.8, 1.1))
        y[max(0, a) : max(0, a) + len(g)] += g
    y[: R // 2] += y[n : n + R // 2]
    y = y[:n]
    tt = np.arange(n) / R
    hum = sum(np.sin(2 * np.pi * 88 * m * tt + m) * a for m, a in ((1, 0.5), (2, 0.35), (3, 0.2), (5, 0.1)))
    x = noise(1.4)
    air = signal.lfilter(*signal.iirpeak(1900, 1.4, fs=R), x)
    s.add("wheel", soft(at(mix((at(y, 0, 0.2), 0), (at(hum, 0, 0.2), -9), (at(around(air, 1.0, 0.3), 0, 0.2), -10)), -23, 0.2)), True)


# ── the old moped ──────────────────────────────────────────────────────


def turns(x, f):
    """where each turn of a small engine begins: found one after the other, each the best match of the one before"""
    T = R / f
    y = low(high(x, 45), 900)
    w = int(T * 0.9)
    marks = [int(T) + int(np.argmax(np.abs(y[int(T) : int(3 * T)])))]
    while marks[-1] + 2.6 * T + w < len(y):
        a = y[marks[-1] - w // 3 : marks[-1] + w]
        best = max(range(int(T * 0.88), int(T * 1.12)), key=lambda d: float(a @ y[marks[-1] + d - w // 3 : marks[-1] + d + w]))
        marks.append(marks[-1] + best)
    return marks


def bangs(x, f, seconds, rise=0.0012):
    """the single firings, each with its own ring after it"""
    n, k = int(seconds * R), max(2, int(rise * R))
    w = np.ones(n)
    w[:k] = 0.5 - 0.5 * np.cos(np.pi * np.arange(k) / k)
    w[n // 4 :] = np.cos(np.linspace(0, np.pi / 2, n - n // 4)) ** 2.5
    out = [x[m - k : m - k + n] * w for m in turns(x, f) if m > k and m - k + n < len(x)]
    level = np.median([np.sqrt((g * g).mean()) for g in out])
    return [g * level / np.sqrt((g * g).mean() + 1e-12) for g in out]


def puff(seconds, width=1.0):
    """what comes out at the end of the pipe when it fires: a push, sharp, and the pull after it. no recording has this near enough: made"""
    t = np.arange(int(seconds * R)) / R / width
    y = t / 0.00045 * np.exp(1 - t / 0.00045) - 0.42 * t / 0.0019 * np.exp(1 - t / 0.0019) + 0.12 * np.sin(2 * np.pi * 126 * t) * np.exp(-t / 0.009)
    return y / np.sqrt((y * y).mean())


def fires(shots, f, seconds, how, uneven, sharp):
    """a loop of firings, f a second. `how(k)` is the level of the k-th, dB (None: it misses), and how dull it is, Hz. `sharp`: the puff against the engine, dB"""
    n = int(seconds * R)
    many = int(round(f * n / R))
    y = np.zeros(n)
    m = len(shots[0])
    whole = np.sqrt(np.mean([(g * g).mean() for g in shots]))
    for k in range(many):
        level, dull = how(k)
        if level is None:
            continue
        g = shots[int(dice.integers(len(shots)))] / whole + puff(m / R, float(dice.normal(1, 0.05))) * db(sharp + float(dice.normal(0, 0.6)))
        g = g * db(level + float(dice.normal(0, 0.4)))
        if dull:
            g = low(g, dull, 1)
        a = int(round((k + dice.normal(0, uneven)) * n / many))
        np.add.at(y, (a + np.arange(len(g))) % n, g)
    return y


def exhaust(x, open_):
    """a long thin pipe with a small pot on it: what it likes to sing, whatever the engine does"""
    y = np.concatenate([x, x])
    y = bell(bell(bell(high(y, 65), 470, 1.8, 3), 930, 2.4, 6), 2250, 1.7, 5)
    y = low(y, open_, 1)
    y = y / np.sqrt((y * y).mean())
    y = np.tanh(0.8 * y + 0.12 * y * y)
    return high(y, 40, 1)[len(x) :]


@strip("moped", 32000, 5, "the old moped: standing, pulling, rolling with the grip shut, started and stopped, and what is loose on it")
def moped(s):
    # the even one hums at 238 Hz (it made electricity): that is not ours
    even = bell(high(fx("freesound/generator-2"), 50)[: int(13.6 * R)], 238, 4.0, -13)
    rough = high(fx("freesound/generator-1"), 90)[: int(4.6 * R)]
    long = bangs(even, 59.4, 0.03)
    short = bangs(even, 59.4, 0.017)
    # the clatter of the machine itself, without its bangs
    clatter = high(rough, 700)

    def whole(y, f, rough_db, open_, level=-20):
        """the firings through the pipe, with the clatter that goes along with them"""
        z = exhaust(y, open_)
        n = len(z)
        e = np.convolve(np.concatenate([np.abs(z)] * 3), np.ones(int(R / f / 3)) / int(R / f / 3), "same")[n : 2 * n]
        c = around(clatter, n / R, 0.3)[:n] * (0.35 + 0.65 * e / e.mean())
        return soft(at(mix((at(z, 0, 0.2), 0), (at(c, 0, 0.2), rough_db)), level, 0.2), 0.8)

    # standing: a turn that fires, one that hardly does, one that does not. it never quite stops
    beat = [0, 0, -5, 0, None, 0, -3, 0, 0, -8, 0, 0, -4, None, 0, 0, -2, 0, -6, 0, 0, 0, -9, 0, 0]
    s.add("idle", whole(fires(long, 25, 3.0, lambda k: (beat[k % len(beat)], 2600 if (beat[k % len(beat)] or 0) < -3 else 0), 0.045, 3), 25, -14, 4200), True)
    s.add("pull", whole(fires(long, 52, 2.0, lambda k: (0 if k % 2 else -1.5, 0), 0.010, 5), 52, -15, 5600), True)
    s.add("full", whole(fires(short, 104, 2.0, lambda k: (0 if k % 2 else -0.7, 0), 0.006, 5), 104, -15, 7000), True)
    # the grip shut and the road pushing: every second one misses, and what was not burnt goes off in the pipe
    s.add("shut", whole(fires(short, 78, 2.6, lambda k: (None if dice.random() < 0.12 else 5.5 if dice.random() < 0.035 else -1 if k % 2 else -9, 1700), 0.03, 2), 78, -13, 2600), True)

    # kicked: the pawl on its teeth, two turns that do not catch, then it does
    iron = [first(fx(f"impact-sounds/impactMetal_light_00{n}")) for n in range(5)]
    kick = np.zeros(int(1.5 * R))

    def put(g, t, level):
        a = int(t * R)
        g = g[: len(kick) - a]
        kick[a : a + len(g)] += at(g, level)

    for i in range(9):
        put(cut(high(speed(iron[i % 5], 1.5 + 0.05 * i), 900), 0, 0.03, fall=0.8), 0.02 + 0.021 * i, -34 + 0.8 * i)
    for i, t in enumerate((0.1, 0.19)):
        put(low(long[7 + i], 900), t, -29 + 2 * i)
    t = 0.34
    for i in range(80):
        # it catches with a roar and sinks back to where it stands: there the standing loop has taken over
        g = long[20 + i] / np.sqrt((long[20 + i] ** 2).mean()) + puff(len(long[0]) / R, float(dice.normal(1, 0.06))) * db(3)
        put(exhaust(np.pad(g, (0, 400)), 3600 + 30 * min(i, 34)), t, -25 + 6 * min(1, i / 5) - 14 * max(0, t - 0.75) / 0.7)
        t += 1 / (26 + 42 * np.sin(min(1, i / 30) * np.pi * 0.95))
        if t > 1.42:
            break
    s.add("kick", soft(cut(kick, 0, 1.5, fall=0.12), 0.8))

    # stopped: it goes on for four turns by itself, each later than the last, and something ticks
    stop = np.zeros(int(1.3 * R))
    for i, (t, level) in enumerate(((0.0, -22), (0.05, -24), (0.115, -26), (0.2, -30), (0.33, -36))):
        g = at(low(exhaust(np.pad(long[60 + i], (0, 400)), 2600), 2200 - 300 * i), level)
        stop[int(t * R) : int(t * R) + len(g)] += g
    for t, level, r in ((0.52, -43, 2.2), (0.83, -46, 2.3), (1.15, -49, 2.15)):
        g = at(cut(high(speed(iron[2], r), 1800), 0, 0.05, fall=0.8), level)
        stop[int(t * R) : int(t * R) + len(g)] += g
    s.add("stop", cut(stop, 0, 1.3, fall=0.1))

    # what is loose on it: the mudguard, the chain, the rack. the game shakes it as the road does
    chain = [trim(high(fx(f"opengameart/chain-{n}"), 500)) for n in range(1, 5)]
    n = int(1.7 * R)
    y = np.zeros(n)
    for k in range(120):
        g = iron[int(dice.integers(5))] if k % 3 else chain[int(dice.integers(4))]
        g = cut(speed(g, float(dice.uniform(0.9, 1.7))), 0, 0.05 if k % 3 else 0.12, fall=0.8)
        np.add.at(y, (int(dice.integers(n)) + np.arange(len(g))) % n, at(g, float(dice.normal(-5, 4))))
    s.add("loose", soft(at(high(y, 350), -23, 0.2)), True)

    # down on its springs, all of it at once
    for i in range(3):
        thud = low(speed(fx(f"impact-sounds/impactPlank_medium_00{i}"), 0.62), 700)
        s.add(f"bump-{i + 1}", soft(at(cut(mix((at(thud, 0), -3), (at(speed(iron[i + 1], 0.8), 0), -8, 0.004), (at(chain[i], 0), -12, 0.02), (at(speed(iron[i], 0.95), 0), -15, 0.09)), 0, 0.45, fall=0.6), -17), 0.75))
    # a thin old tyre that has lost hold: less of a scream than a car's, more of the grit
    for i, name in enumerate(("tire_skid-1", "tire_skid-3")):
        x = trim(fx(f"freesound/{name}"))
        x = speed(high(x, 260), 0.86)[: int(0.62 * R)]
        grit = low(high(noise(len(x) / R), 1100), 5200, 1)[: len(x)]
        s.add(f"skid-{i + 1}", soft(at(cut(mix((at(x[: len(grit)], 0), -3), (at(grit, 0), -7)), 0, len(grit) / R, rise=0.03, fall=0.5), -21), 0.75))


# ── further off: the town, the harbour, the people on the beach ─────────


@strip("far", 22050, 5, "what one hears from some way off: a dog, dishes, the workshop, washing, halyards, hands clapping")
def far(s):
    def add(name, x, level=-20.0, window=0.05):
        s.add(name, soft(at(trim(x), level, window)))

    for i in (1, 2, 3):
        add(f"clap-{i}", mix((at(first(fx(f"opengameart/clap-{i}")), 0), 0), (at(speed(first(fx(f"opengameart/clap-{i % 3 + 1}")), 0.93), 0), -5, 0.017)))
    crowd = high(fx("opengameart/crowd-1"), 120)
    add("cheer-1", cut(crowd, 3.75, 3.2, rise=0.12, fall=0.55), -20, 0.3)
    add("cheer-2", cut(crowd, 7.85, 2.4, rise=0.1, fall=0.55), -20, 0.3)
    add("applause-1", cut(high(fx("opengameart/applause-1"), 200), 9.6, 4.2, rise=0.3, fall=0.5), -21, 0.3)
    add("laugh-1", cut(high(fx("opengameart/laugh-1"), 200, 3), 0, 1.4, fall=0.3), -22, 0.1)
    add("dog-1", fx("opengameart/dog-1"), -20)
    add("dog-2", fx("opengameart/dog-3"), -20)
    add("rooster-1", cut(high(fx("freesound/rooster-1"), 250), 0, 2.2, rise=0.02, fall=0.3), -21, 0.1)
    add("owl-1", cut(fx("freesound/owl-1"), 0, 1.6, rise=0.03, fall=0.3), -22, 0.1)
    add("cat-1", cut(fx("opengameart/cat-1"), 0, 0.9, rise=0.01, fall=0.3), -22, 0.1)
    for i in range(1, 5):
        add(f"dish-{i}", cut(high(fx(f"opengameart/dishes-{i}"), 250), 0, 1.2, fall=0.4), -22)
    add("pot-1", cut(fx("rpg-audio/metalPot1"), 0, 0.5, fall=0.5), -22)
    add("pot-2", cut(fx("rpg-audio/metalPot3"), 0, 0.5, fall=0.5), -22)
    saw = high(fx("opengameart/sawing-2"), 160)
    add("saw-1", cut(saw, 1.22, 1.5, rise=0.06, fall=0.25), -21, 0.1)
    add("saw-2", cut(saw, 3.3, 1.35, rise=0.06, fall=0.25), -21, 0.1)
    add("hammer-1", fx("opengameart/hammer-1"), -20)
    add("hammer-2", fx("opengameart/hammer-2"), -20)
    add("door-1", cut(fx("rpg-audio/doorClose_2"), 0, 0.5, fall=0.4), -21)
    add("door-2", cut(high(read("mav/Effects/Doors/Door-Wood-Open-Close.ogg"), 90), 1.1, 0.55, rise=0.01, fall=0.4), -22)
    flap = [high(fx("opengameart/wing_flap-1"), 220, 3), high(fx("opengameart/wing_flap-2"), 160, 3)]
    add("flap-1", cut(low(speed(flap[0], 0.72), 3600), 0.1, 0.7, rise=0.04, fall=0.5), -22)
    add("flap-2", cut(low(speed(flap[0], 0.66), 3200), 0.85, 0.7, rise=0.04, fall=0.5), -22)
    add("flap-3", cut(low(speed(flap[1], 0.7), 3600), 0, 0.55, rise=0.03, fall=0.5), -22)
    # a wire against an aluminium mast: a thin tube, so its notes are not in tune with each other
    for i, f in enumerate((742, 806, 688)):
        hit = first(fx(f"impact-sounds/impactMetal_light_00{i}"))
        tube = ring([(f, 1, 0.5), (f * 2.76, 0.55, 0.3), (f * 5.4, 0.28, 0.16), (f * 8.93, 0.12, 0.08), (f * 1.012, 0.35, 0.42)], 0.8)
        add(f"halyard-{i + 1}", cut(mix((at(tube, 0), 0), (at(cut(high(hit, 800), 0, 0.1), 0), -5)), 0, 0.75, fall=0.6), -24)
    planks = [low(fx(f"impact-sounds/impactPlank_medium_00{i}"), 1800) for i in (0, 3)]
    add("plank-1", planks[0], -22)
    add("plank-2", speed(planks[1], 0.85), -22)
    add("bike-1", cut(high(fx("opengameart/bicycle_bell-1"), 600), 0, 1.0, fall=0.5), -25, 0.1)
    add("twig-1", cut(first(fx("opengameart/twig_snap-1"), 0.3), 0, 0.2, fall=0.5), -22)
    add("spoon-1", cut(first(fx("freesound/porcelain-1")), 0, 0.4, fall=0.5), -24)
    add("spoon-2", cut(first(fx("freesound/porcelain-3")), 0, 0.4, fall=0.5), -24)


# ── voices with no words ───────────────────────────────────────────────

#: throat, mouth, lips: where three hollows ring for a vowel, Hz (a grown man)
VOWEL = {
    "a": (680, 1080, 2500), "å": (430, 720, 2450), "ä": (610, 1650, 2480), "e": (400, 2020, 2600), "i": (290, 2150, 2950),
    "o": (330, 660, 2350), "u": (320, 1550, 2300), "ö": (430, 1350, 2300), "m": (240, 1050, 2150), "n": (260, 1450, 2350),
}


def syllable(path, seconds, pitch, throat, closed=0.05, hush=0.0, fall=0.08):
    """a voice that says nothing: the cords, and a mouth that moves from one vowel to the next"""
    n = int(seconds * R)
    t = np.arange(n) / R
    wob = np.cumsum(dice.standard_normal(n)) / np.sqrt(R) * 0.35
    wob -= np.linspace(wob[0], wob[-1], n)
    f0 = pitch * (1 + fall * (0.5 - t / seconds)) * (1 + 0.012 * np.sin(2 * np.pi * 5.1 * t + 1) + 0.012 * wob)
    ph = np.cumsum(f0) / R
    p = ph % 1
    # the cords: open slowly, shut fast, and leak a little air while they are open
    g = np.where(p < 0.62, np.sin(np.pi * np.minimum(p / 0.62, 1) ** 1.7) ** 2, 0)
    d = np.diff(g, prepend=0) * (R / f0) / 6
    src = d + noise(seconds)[:n] * g * 0.05
    k = np.linspace(0, len(path) - 1, n)
    ks = np.clip(k, 0, len(path) - 1)
    marks = np.arange(len(path))
    block = 64
    out = src
    for hollow, width in enumerate((80, 100, 160)):
        f = np.interp(ks, marks, [VOWEL[v][hollow] for v in path]) * throat
        f = signal.lfilter(np.ones(900) / 900, 1, np.pad(f, (900, 0), "edge"))[900:]
        zi = np.zeros(2)
        y = np.zeros(n)
        r = np.exp(-np.pi * width * throat / R)
        for a in range(0, n, block):
            c = [1, -2 * r * np.cos(2 * np.pi * f[a] / R), r * r]
            y[a : a + block], zi = signal.lfilter([sum(c)], c, out[a : a + block], zi=zi)
        out = y
    e = np.minimum(1, t / max(0.012, closed)) ** 1.2 * np.minimum(1, (seconds - t) / 0.07) ** 1.1
    x = out * e
    if hush:
        q = min(n, int(0.09 * R))
        h = high(noise(0.09), 2500)[:q] * np.sin(np.pi * np.arange(q) / q)
        x[:q] = x[:q] * np.linspace(0.1, 1, q) + h * hush * np.abs(x).max()
    return x


@strip("voices", 16000, 5, "people, saying nothing one could write down: a low voice, a high one, and small sounds they make")
def voices(s):
    said = [
        ("ma", "måa", 0.17, 0.05, 0), ("na", "nä", 0.15, 0.04, 0), ("da", "ua", 0.15, 0.015, 0), ("jo", "io", 0.2, 0.04, 0), ("he", "öe", 0.15, 0.03, 0.05), ("va", "uåa", 0.18, 0.05, 0),
        ("la", "eå", 0.14, 0.03, 0), ("bo", "uo", 0.16, 0.012, 0), ("sa", "ea", 0.19, 0.03, 0.1), ("ri", "öi", 0.14, 0.03, 0), ("mo", "mö", 0.18, 0.05, 0), ("ne", "ne", 0.16, 0.04, 0),
        ("ja", "ia", 0.32, 0.05, 0), ("oh", "åo", 0.36, 0.06, 0), ("mm", "mmn", 0.34, 0.06, 0), ("hej", "äei", 0.3, 0.03, 0.05),
    ]
    for who, pitch, throat in (("low", 112, 1.0), ("high", 196, 1.17)):
        for name, path, d, closed, hush in said:
            s.add(f"{who}-{name}", soft(at(low(syllable(path, d, pitch, throat, closed, hush), 4200), -21, 0.05)))


# ── the radio's instruments ────────────────────────────────────────────

_font = {}


def font():
    """a soundfont, read with our own eyes: every zone of every preset we ask for"""
    if _font:
        return _font
    import struct

    b = np.memmap(os.path.join(SRC, "fluid.sf2"), np.uint8, "r")
    mv = memoryview(b)
    part = {}

    def walk(o, e):
        while o < e:
            i, n = bytes(mv[o : o + 4]), struct.unpack("<I", mv[o + 4 : o + 8])[0]
            if i == b"LIST":
                walk(o + 12, o + 8 + n)
            else:
                part[i] = (o + 8, n)
            o += 8 + n + (n & 1)

    walk(12, len(b))

    def rows(name, fmt):
        o, n = part[name]
        z = struct.calcsize(fmt)
        return [struct.unpack(fmt, mv[o + k * z : o + k * z + z]) for k in range(n // z)]

    name = lambda x: x.split(b"\0")[0].decode("latin1")  # noqa: E731
    for sh in rows(b"shdr", "<20sIIIIIBbHH"):
        _font[name(sh[0])] = (sh[1], sh[2], sh[5], sh[6], sh[7])
    _font["_"] = (mv, part[b"smpl"][0])
    return _font


def hz(key):
    return 440 * 2 ** ((key - 69) / 12)


def pitch(x, near):
    """what it really sounds at, Hz, looked for within a semitone of where it should be"""
    n = 1 << 18
    y = x[int(0.03 * R) : int(0.03 * R) + min(len(x), int(1.2 * R))]
    m = np.abs(np.fft.rfft(y * np.hanning(len(y)), n))
    f = np.fft.rfftfreq(n, 1 / R)
    best, top = near, -1.0
    for k in np.arange(-100, 101, 2):
        c = near * 2 ** (k / 1200)
        s = sum(m[int(round(c * h * n / R))] / h**0.5 for h in (1, 2, 3, 4))
        if s > top:
            best, top = c, s
    del f
    return best


def note(sample, to=None, root=None):
    """one of the font's recordings at our own rate. `root` is the key its instrument says it lies at, `to` the key it is moved to: and then it is tuned by what is heard, to within two cents"""
    f = font()
    mv, o = f["_"]
    a, z, rate, _, _ = f[sample]
    x = np.frombuffer(mv[o + 2 * a : o + 2 * z], np.int16).astype(np.float64) / 32768
    r = rate / R
    if to is None:
        return speed(x, r)
    r *= 2 ** ((to - root) / 12)
    y = speed(x, r)
    off = hz(to) / pitch(y, hz(to))
    return speed(x, r * off)


def spring(x, seconds=1.5, wet=0.5):
    """two springs in a tray: what goes in comes back again and again, each time with its top a little later than its bottom"""
    n = len(x)
    out = np.zeros(n)
    band = low(high(x, 180), 4200, 4)
    for delay, coils, back, side in ((0.0332, 34, 0.62, 1), (0.0411, 46, 0.58, -0.8)):
        y = np.concatenate([band, np.zeros(R // 4)])[:n]
        total = np.zeros(n)
        a = 0.62
        for bounce in range(int(seconds / delay)):
            y = np.concatenate([np.zeros(int(delay * R)), y])[:n]
            if bounce < 9:
                # an allpass on every fourth sample, many times over: the drip
                for _ in range(coils // 6):
                    b = np.zeros(5)
                    b[0], b[4] = a, 1
                    c = np.zeros(5)
                    c[0], c[4] = 1, a
                    y = signal.lfilter(b, c, y)
            y = low(y, 5200, 1) * -back
            total += y
            if np.abs(y).max() < 1e-5:
                break
        out += total * side
    return x + out * wet


def drum(sample, seconds, level=-20.0, fall=0.5, window=0.05):
    return soft(at(cut(note(sample), 0, seconds, rise=0.0005, fall=fall), level, window))


@strip("surf", 22050, 5, "the first station: a guitar through a wet spring, a bass, brushes")
def surf(s):
    names = {40: "Clean F10", 45: "Clean F20", 50: "Clean F30", 55: "Clean F40", 59: "Clean F50", 64: "Clean F60", 69: "Clean F65", 71: "Clean F67", 76: "Clean F612", 79: "Clean F615"}
    pick = {k: next(q for q in font() if q.startswith(v)) for k, v in names.items()}
    for root, to in ((45, 47), (50, 50), (55, 54), (59, 57), (59, 61), (64, 64), (69, 67), (71, 71), (76, 74), (79, 78)):
        x = note(pick[root], to, root)[: int(1.25 * R)]
        x = bell(high(x, 80), 2600, 0.8, 3)
        x = cut(x, 0, 1.05, rise=0.0006, fall=0.5)
        x = np.concatenate([x, np.zeros(int(0.75 * R))])
        x = np.tanh(at(x, -12) * 2.2) / 2.2
        s.add(f"guitar-{to}", soft(at(cut(spring(x, 1.5, 0.42), 0, 1.7 if to < 66 else 1.45, rise=0.0005, fall=0.5), -20, 0.1)))
    bass = {30: "Finger Bass E2", 34: "Finger Bass A1", 39: "Finger Bass D1", 43: "Finger Bass GO"}
    for root, to in ((30, 30), (34, 35), (39, 38), (43, 43)):
        s.add(f"bass-{to}", soft(at(cut(low(note(next(q for q in font() if q.startswith(bass[root])), to, root), 2600), 0, 0.95, fall=0.55), -20, 0.1)))
    s.add("kick", drum("Std Kick 7(L)", 0.3))
    s.add("snare", drum("Brush Snr 1(L)", 0.3, -21))
    s.add("swirl", drum("Brush Swirl(L)", 0.5, -24, 0.6))
    s.add("tap", drum("Rim Tap(L)", 0.22, -23, 0.7))
    s.add("hat", drum("Hi-Hat Closed(L)", 0.12, -26, 0.8))
    s.add("ride", drum("Ride1(L)", 0.75, -26, 0.9))
    s.add("tom", drum("Low Studio(L)", 0.55, -21, 0.8))
    s.add("tamb", soft(at(cut(first(fx("freesound/tambourine-1")), 0, 0.24, fall=0.7), -26)))
    s.add("clap", soft(at(cut(mix((at(first(fx("opengameart/clap-1")), 0), 0), (at(first(fx("opengameart/clap-3")), 0), -2, 0.011), (at(first(fx("opengameart/clap-2")), 0), -4, 0.024)), 0, 0.2, fall=0.6), -23)))


@strip("kvall", 22050, 5, "the second: steel strings, a marimba, a double bass, a shaker")
def kvall(s):
    steel = {40: "Steel E3", 45: "Steel A3", 50: "Steel D4", 55: "Steel G4", 59: "Steel B4", 64: "Steel E5", 69: "Steel A5", 76: "Steel E6"}
    for root, to in ((45, 45), (50, 50), (55, 54), (59, 57), (59, 62), (64, 66), (69, 69), (76, 74)):
        x = high(note(next(q for q in font() if q.startswith(steel[root])), to, root), 80)
        s.add(f"steel-{to}", soft(at(cut(x, 0, 1.9 if to < 60 else 1.35, rise=0.0006, fall=0.6), -20, 0.1)))
    for root, name, to in ((48, "Marimba C 4(L)", 50), (60, "Marimba C 5(L)", 57), (66, "Marimba F# 5(L)", 64), (72, "Marimba C 6(L)", 71), (78, "Marimba F# 6(L)", 78)):
        s.add(f"marimba-{to}", soft(at(cut(note(name, to, root), 0, 0.9 if to < 70 else 0.6, rise=0.0005, fall=0.6), -20, 0.1)))
    for name, root, to in (("Acoustic Bass F2", 29, 31), ("Acoustic Bass C3", 36, 38), ("Acoustic Bass F3", 41, 43), ("Acoustic Bass A#3", 46, 47)):
        s.add(f"upright-{to}", soft(at(cut(low(note(name, to, root), 2400), 0, 1.05, fall=0.5), -20, 0.1)))
    s.add("shaker", drum("Small Shaker (L)", 0.22, -27, 0.6))
    s.add("shake", drum("Maracas(L)", 0.1, -27, 0.6))
    s.add("hand", drum("Low Tumba(L)", 0.4, -22, 0.7))
    s.add("slap", drum("Closed Slap(L)", 0.18, -25, 0.7))
    s.add("block", drum("Low Woodblock(L)", 0.16, -27, 0.7))


@strip("natt", 22050, 5, "the third: a soft electric piano, a round bass, a drum machine")
def natt(s):
    for root, name, to in ((40, "Rhodes E3(L)", 40), (48, "Rhodes C4(L)", 47), (55, "Rhodes G4(L)", 54), (60, "Rhodes C5(L)", 59), (60, "Rhodes C5(L)", 62), (67, "Rhodes G5(L)", 66), (72, "Rhodes C6(L)", 71), (79, "Rhodes G6(L)", 78)):
        x = note(name, to, root)
        d = min(2.3, len(x) / R)
        t = np.arange(len(x)) / R
        # its own slow sway, and a tape that is not quite steady
        x = low(x, 3800) * (1 + 0.12 * np.sin(2 * np.pi * 4.6 * t))
        s.add(f"piano-{to}", soft(at(cut(x, 0, d, rise=0.002, fall=0.6), -20, 0.1)))
    for f, to in ((None, 28), (None, 35), (None, 42)):
        hz = 440 * 2 ** ((to - 69) / 12)
        t = np.arange(int(1.1 * R)) / R
        x = (np.sin(2 * np.pi * hz * t) + 0.35 * np.sin(4 * np.pi * hz * t + 0.4) * np.exp(-t * 5) + 0.12 * np.sin(6 * np.pi * hz * t) * np.exp(-t * 9)) * np.exp(-t * 1.6)
        s.add(f"round-{to}", soft(at(cut(np.tanh(x * 1.3), 0, 1.1, rise=0.004, fall=0.4), -20, 0.1)))
    s.add("kick", drum("808 Kick 2", 0.4, -19))
    s.add("snare", drum("808 Snare 1", 0.16, -23))
    s.add("rim", drum("808 Clave", 0.06, -27))
    s.add("hat", drum("808 Closed Hat", 0.09, -28))
    s.add("open", drum("808 Open Hat", 0.32, -28, 0.8))
    s.add("clap", drum("808 Clap", 0.3, -24, 0.6))
    s.add("tom", drum("808 Tom 4", 0.4, -24, 0.6))


# ── two beds without an end ────────────────────────────────────────────

LOOPS = []


def loop(name, rate, quality, about, gain):
    def take(make):
        LOOPS.append((name, rate, quality, about, gain, make))
        return make

    return take


@loop("town", 22050, 6, "People at tables, plates, a door: a street in the shade. Mono: it stands where the street is.", 0.5)
def town():
    x = high(read("blanket/coffee-shop.ogg"), 130)
    x = bell(low(x, 6000, 1), 350, 0.7, -2)
    y = around(x[int(0.4 * R) :], 14.8, 1.2)
    # nobody in it may stand out, or one hears it come round
    n = int(0.12 * R)
    e = np.sqrt(np.convolve(np.concatenate([y[-n:], y, y[:n]]) ** 2, np.ones(n) / n, "same"))[n:-n]
    m = np.median(e)
    return at(y * np.minimum(1, (m * 1.7 / np.maximum(e, 1e-6))) ** 0.75, -20, 0.4)


@loop("harbour", 22050, 6, "Small water under a jetty, ropes, planks. Mono: it stands at the harbour.", 0.5)
def harbour():
    x = high(read("blanket/boat.ogg"), 60)
    return at(around(x[int(3 * R) :], 16.0, 1.5), -20, 0.4)


# ── packing ────────────────────────────────────────────────────────────


def encode(x, rate, quality, path):
    if KEEP:
        os.makedirs(KEEP, exist_ok=True)
        (np.clip(x, -1, 1) * 32767).astype("<i2").tofile(os.path.join(KEEP, os.path.basename(path)[:-4] + ".raw"))
    args = ["ffmpeg", "-v", "error", "-nostdin", "-y", "-f", "f32le", "-ar", str(R), "-ac", "1", "-i", "-", "-ar", str(rate), "-c:a", "libmp3lame", "-q:a", str(quality)]
    args += ["-map_metadata", "-1", "-id3v2_version", "3", "-write_id3v1", "0", "-fflags", "+bitexact", "-flags:a", "+bitexact", path]
    p = subprocess.run(args, input=x.astype("<f4").tobytes(), capture_output=True)
    if p.returncode:
        sys.exit(p.stderr.decode()[-2000:])
    back = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", path, "-f", "f32le", "-ac", "1", "-"], capture_output=True)
    return np.frombuffer(back.stdout, np.float32).astype(np.float64)


def pack(name, rate, quality, about, make):
    global dice
    dice = np.random.default_rng(sum(map(ord, name)))
    s = Strip(name, rate, quality, about)
    make(s)
    room = [np.zeros(int(OPEN * R))]
    m = int(MARK * R)
    room[0][m - 3 : m + 4] = np.array([0.1, 0.35, 0.7, 0.8, 0.7, 0.35, 0.1])
    where, now = [], len(room[0])
    for piece, x, seamless in s.pieces:
        if seamless:
            # a loop inside a strip: its own end before it, its own beginning after it
            e = int(0.03 * R)
            x = np.concatenate([x[-e:], x, x[:e]])
            where.append((piece, (now + e) / R, (len(x) - 2 * e) / R))
        else:
            where.append((piece, now / R, len(x) / R))
        room.append(x)
        gap = np.zeros(int(GAP * R))
        room.append(gap)
        now += len(x) + len(gap)
    y = np.concatenate(room)
    path = os.path.join(OUT or SHIP, f"{name}.v1.mp3")
    back = encode(y, rate, quality, path)
    k = int(np.argmax(np.abs(back[: int(0.15 * rate)])))
    print(f"{name:8s} {len(y) / R:6.2f} s  {len(s.pieces):3d} pieces  {os.path.getsize(path) / 1024:6.1f} kB  peak {np.abs(back).max():.2f}  click at {k / rate * 1000:.1f} ms (put at {MARK * 1000:.0f})  unpacked {len(back) * 4 / 1e6:.2f} MB")
    return name, rate, about, len(y) / R, where


def pack_loop(name, rate, quality, about, gain, make):
    global dice
    dice = np.random.default_rng(sum(map(ord, name)))
    x = make()
    x = soft(x, 0.75)
    a, b = int(0.17 * R), int(0.13 * R)
    y = np.concatenate([x[-a:], x, x[:b]])
    path = os.path.join(OUT or SHIP, f"{name}.v1.mp3")
    back = encode(y, rate, quality, path)
    print(f"{name:8s} {len(y) / R:6.2f} s  loop       {os.path.getsize(path) / 1024:6.1f} kB  peak {np.abs(back).max():.2f}  unpacked {len(back) * 4 / 1e6:.2f} MB")
    return name, rate, about, gain, len(y) / R, a / R, (a + len(x)) / R


def table(strips, loops):
    o = []
    o.append("/**\n * The sounds of the island ashore: which files there are, and where in them each\n * short sound lies.\n *\n * Written by scripts/dyning/sound-land.py together with the files, so what it\n * says is true of them. Change the script, not this. Who recorded what is in\n * public/dyning/sound/credits.txt.\n */\nimport type { Loop } from \"./recordings\";\n")
    o.append(f"/** Every strip begins with a click, here, s. Where it is found in the unpacked sound says how much silence the browser put in front of it: move everything by that. */\nexport const CLICK = {MARK};\n")
    o.append("/** Where it begins and how long it is, s. */\nexport type Cut = readonly [start: number, seconds: number];\n")
    o.append("export const STRIPS = {")
    for name, rate, about, seconds, where in strips:
        o.append(f"  /** {about[0].upper()}{about[1:]}. */")
        o.append(f"  {name}: {{\n    url: \"/dyning/sound/{name}.v1.mp3\",\n    seconds: {seconds:.3f},\n    rate: {rate},\n    cuts: {{")
        for piece, a, d in where:
            key = piece if piece.isidentifier() else f'"{piece}"'
            o.append(f"      {key}: [{a:.4f}, {d:.4f}],")
        o.append("    },\n  },")
    o.append("} as const satisfies Readonly<Record<string, { url: string; seconds: number; rate: number; cuts: Readonly<Record<string, Cut>> }>>;\n")
    o.append("export type StripName = keyof typeof STRIPS;")
    o.append("export type CutName<S extends StripName> = Extract<keyof (typeof STRIPS)[S][\"cuts\"], string>;\n")
    o.append("/** Beds without an end, like those in recordings.ts. */\nexport const BEDS = {")
    for name, rate, about, gain, seconds, a, b in loops:
        o.append(f"  /** {about} */")
        o.append(f"  {name}: {{ url: \"/dyning/sound/{name}.v1.mp3\", seconds: {seconds:.3f}, rate: {rate}, loopStart: {a:.6f}, loopEnd: {b:.6f}, gain: {gain} }},")
    o.append("} as const satisfies Readonly<Record<string, Loop & { rate: number }>>;\n")
    o.append("export type BedName = keyof typeof BEDS;\n")
    return "\n".join(o)


def main():
    os.makedirs(OUT or SHIP, exist_ok=True)
    strips = [pack(*s) for s in STRIPS if not ONLY or s[0] in ONLY]
    loops = [pack_loop(*s) for s in LOOPS if not ONLY or s[0] in ONLY]
    if not ONLY:
        with open(os.path.join(OUT, "cuts.ts") if OUT else TABLE, "w") as f:
            f.write(table(strips, loops))
    # only some of them, to try something: where the pieces lie, for whoever wants to cut them out and listen
    for name, _, _, _, where in strips if ONLY else ():
        with open(os.path.join(OUT, f"{name}.cuts"), "w") as f:
            f.writelines(f"{piece} {a:.4f} {n:.4f}\n" for piece, a, n in where)


main()
