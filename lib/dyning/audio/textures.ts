/**
 * The raw material that is worked out in script: every struck bar, every
 * echo, and a loop for each kind of water. The recordings take over from
 * most of those loops once they have come (library.ts); until then, and
 * wherever one does not come, this is the sea.
 *
 * A plain loop of white noise is a hose, not a sea: every bit of it is
 * like every other bit. What makes water sound like water is that it is
 * thousands of small separate events, so the loops here are built out of
 * those: slaps and boils for the churn, bursting bubbles for the foam,
 * rising glugs for the lagoon. They are long enough, and played at
 * unrelated speeds, that nobody hears one come round again.
 *
 * Playing a made loop costs one node. Making the same thing live would
 * cost hundreds.
 *
 * Everything here is arithmetic on arrays: no context, no page. The heavy
 * ones are generators that stop for breath every millisecond or so, so
 * audio.ts can spread the work over the first frames instead of dropping
 * one.
 */

export type Rand = () => number;

/** Samples, before a context has made a buffer of them. One array per ear. */
export type Tape = { rate: number; ch: Float32Array<ArrayBuffer>[] };

/** A small seeded random: the same seed, the same sea. */
export function seeded(seed: number): Rand {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const TAU = Math.PI * 2;
/** Low rates where there is nothing high to keep: half the memory, half the work. */
const LOW_RATE = 24000;
const MID_RATE = 32000;

/** Samples between two breaths: half a millisecond here, a couple on a phone. */
const BREATH = 40000;

const floats = (n: number): Float32Array<ArrayBuffer> => new Float32Array(n);

/** A table of white noise, read from random places: far cheaper than a random number per sample. */
const NOISE_MASK = 0xffff;
function noiseTable(rand: Rand): Float32Array<ArrayBuffer> {
  const t = floats(NOISE_MASK + 1);
  for (let i = 0; i < t.length; i++) t[i] = rand() * 2 - 1;
  return t;
}

/** Take out the offset and bring the loudness to `rms`. All ears together, so the picture between them holds. */
function* level(ch: Float32Array<ArrayBuffer>[], rms: number): Generator<void, void> {
  let sum = 0;
  let n = 0;
  const means: number[] = [];
  for (const d of ch) {
    let mean = 0;
    let power = 0;
    for (let i = 0; i < d.length; i++) {
      mean += d[i];
      power += d[i] * d[i];
    }
    mean /= d.length;
    means.push(mean);
    sum += power - mean * mean * d.length;
    n += d.length;
    yield;
  }
  const k = rms / (Math.sqrt(sum / n) || 1);
  for (const [c, d] of ch.entries()) {
    for (let i = 0; i < d.length; i++) d[i] = (d[i] - means[c]) * k;
    yield;
  }
}

/** Take out what is under `hz`, going round the loop so the seam stays whole. */
function* lowCut(d: Float32Array<ArrayBuffer>, rate: number, hz: number): Generator<void, void> {
  const a = Math.exp((-TAU * hz) / rate);
  const n = d.length;
  for (let pass = 0; pass < 2; pass++) {
    // A run-up over the end of the loop first, so the filter is already settled where the loop begins.
    const from = Math.max(1, n - 6000);
    let y = 0;
    for (let i = from; i < n; i++) y = a * (y + d[i] - d[i - 1]);
    let x1 = d[n - 1];
    for (let i = 0; i < n; i++) {
      const x = d[i];
      y = a * (y + x - x1);
      x1 = x;
      d[i] = y;
    }
    yield;
  }
}

/** An echo's strength: the share of a steady sound's power it gives back, both ears alike. */
function echoTo(ch: Float32Array<ArrayBuffer>[], power: number): void {
  for (const d of ch) {
    let sum = 0;
    for (let i = 0; i < d.length; i++) sum += d[i] * d[i];
    const k = Math.sqrt(power / (sum || 1));
    for (let i = 0; i < d.length; i++) d[i] *= k;
  }
}

/** Bring the highest sample to `peak`: for what is struck once, not looped. */
function peakTo(d: Float32Array<ArrayBuffer>, peak: number): void {
  let m = 0;
  for (let i = 0; i < d.length; i++) m = Math.max(m, Math.abs(d[i]));
  const k = peak / (m || 1);
  for (let i = 0; i < d.length; i++) d[i] *= k;
}

/** Pink noise (Paul Kellet's three poles), added to a loop. Its two ends are blended so the seam is not heard. */
function* addPink(d: Float32Array<ArrayBuffer>, amp: number, rand: Rand): Generator<void, void> {
  const n = d.length;
  const lap = Math.min(4096, n >> 2);
  let b0 = 0;
  let b1 = 0;
  let b2 = 0;
  for (let i = -2000; i < n + lap; i++) {
    const w = rand() * 2 - 1;
    b0 = 0.99765 * b0 + w * 0.099046;
    b1 = 0.963 * b1 + w * 0.2965164;
    b2 = 0.57 * b2 + w * 1.0526913;
    if (i < 0) continue;
    const v = (b0 + b1 + b2 + w * 0.1848) * amp;
    // The run past the end is faded into the start, where the start is still coming up.
    if (i < lap) d[i] += v * Math.sqrt(i / lap);
    else if (i < n) d[i] += v;
    else d[i - n] += v * Math.sqrt(1 - (i - n) / lap);
    if (i % BREATH === BREATH - 1) yield;
  }
}

/** What one splash is: a puff of band-limited noise that comes up fast and dies away, somewhere between the ears. */
type Puff = { at: number; len: number; f: number; q: number; amp: number; rise: number; pan: number };

function addPuff(l: Float32Array<ArrayBuffer>, r: Float32Array<ArrayBuffer>, rate: number, p: Puff, table: Float32Array, from: number): void {
  const n = l.length;
  const w = (TAU * Math.min(p.f, rate * 0.45)) / rate;
  const alpha = Math.sin(w) / (2 * p.q);
  const a0 = 1 + alpha;
  const b0 = alpha / a0;
  const a1 = (-2 * Math.cos(w)) / a0;
  const a2 = (1 - alpha) / a0;
  let s1 = 0;
  let s2 = 0;
  const rise = Math.max(8, Math.floor(p.len * p.rise));
  // Down to a thousandth by the end of its length.
  const fall = Math.pow(0.001, 1 / Math.max(1, p.len - rise));
  const gl = p.amp * Math.cos(((p.pan + 1) * Math.PI) / 4);
  const gr = p.amp * Math.sin(((p.pan + 1) * Math.PI) / 4);
  // The far ear hears it a moment later: a third of a millisecond is what makes a place out of a level.
  const late = Math.round(Math.abs(p.pan) * 0.0004 * rate);
  let li = (p.at + (p.pan > 0 ? late : 0)) % n;
  let ri = (p.at + (p.pan < 0 ? late : 0)) % n;
  let ni = from & NOISE_MASK;
  let e = 1;
  for (let i = 0; i < p.len; i++) {
    const x = table[ni];
    ni = (ni + 1) & NOISE_MASK;
    const y = b0 * x + s1;
    s1 = s2 - a1 * y;
    s2 = -b0 * x - a2 * y;
    let g;
    if (i < rise) {
      const u = i / rise;
      g = u * u * (3 - 2 * u);
    } else {
      g = e;
      e *= fall;
    }
    l[li] += y * g * gl;
    r[ri] += y * g * gr;
    if (++li >= n) li = 0;
    if (++ri >= n) ri = 0;
  }
}

/** A slow, uneven swell and sink that meets itself at the end of the loop: about nought, seldom past two either way. */
function surge(rand: Rand, seconds: number, slowest: number, fastest: number): (u: number) => number {
  const from = Math.max(1, Math.round(slowest * seconds));
  const to = Math.max(from + 1, Math.round(fastest * seconds));
  const parts: [number, number, number][] = [];
  let power = 0;
  for (let h = from; h <= to; h++) {
    const a = (0.6 + 0.8 * rand()) / Math.sqrt(h);
    parts.push([h * TAU, a, rand() * TAU]);
    power += (a * a) / 2;
  }
  const k = 1 / Math.sqrt(power);
  return (u) => {
    let v = 0;
    for (const [w, a, ph] of parts) v += a * Math.cos(w * u + ph);
    return v * k;
  };
}

/**
 * The churn: broken water falling over itself. This is the body of the
 * roar, the far surf, the rumble and the rush under the board.
 *
 * It is built of splashes. Each is a thump with a handful of slaps thrown
 * off it, low and high together, because that is what the ear takes for
 * one thing falling into water; the same noises scattered on their own
 * are only hiss. Under them roll slow boils, and all of it heaves.
 */
export function* makeChurn(rand: Rand, seconds = 6.4): Generator<void, Tape> {
  const rate = LOW_RATE;
  const n = Math.floor(seconds * rate);
  const l = floats(n);
  const r = floats(n);
  const table = noiseTable(rand);
  yield;
  yield* addPink(l, 0.05, rand);
  yield* addPink(r, 0.05, rand);
  const heave = surge(rand, seconds, 0.2, 2.6);
  let spent = 0;
  const puff = (u: number, long: number, f: number, amp: number, rise: number, pan: number) => {
    const len = Math.floor(long * rate);
    spent += len;
    addPuff(
      l,
      r,
      rate,
      { at: Math.floor((((u % 1) + 1) % 1) * n), len, f, q: 0.7 + rand() * 1.1, amp, rise, pan: Math.max(-1, Math.min(1, pan)) },
      table,
      Math.floor(rand() * NOISE_MASK),
    );
  };
  const boils = Math.round(4.5 * seconds);
  for (let i = 0; i < boils; i++) {
    const u = (i + rand()) / boils;
    const o = rand() * 2.1;
    puff(u, 0.35 + rand() * 0.6, 60 * Math.pow(2, o), 1.7 * Math.pow(0.8, o) * Math.exp(0.22 * heave(u)), 0.2 + rand() * 0.25, (rand() * 2 - 1) * 0.6);
    if (spent > BREATH) {
      spent = 0;
      yield;
    }
  }
  const splashes = Math.round(44 * seconds);
  for (let i = 0; i < splashes; i++) {
    // Spread evenly with a jitter: chance alone leaves holes you would hear come round.
    const u = (i + rand()) / splashes;
    const big = Math.pow(rand(), 2.6);
    const loud = Math.exp(0.34 * heave(u));
    const pan = (rand() * 2 - 1) * 0.9;
    puff(u, 0.07 + 0.3 * big, 820 * Math.pow(2, -2.3 * big + (rand() - 0.5)), (0.6 + 0.95 * big) * loud, 0.07 + rand() * 0.12, pan);
    const slaps = 2 + Math.floor(rand() * 2 + 4 * big);
    for (let q = 0; q < slaps; q++) {
      const o = rand() * 2.7;
      puff(
        u + (rand() * rand() * (0.06 + 0.16 * big)) / seconds,
        0.012 + 0.045 * rand() + 0.05 * big * rand(),
        850 * Math.pow(2, o),
        (0.5 + 0.5 * big) * Math.pow(0.68, o) * loud * (0.5 + rand()),
        0.1 + rand() * 0.2,
        pan + (rand() - 0.5) * 0.7,
      );
    }
    if (spent > BREATH) {
      spent = 0;
      yield;
    }
  }
  yield;
  // Nothing under what a good loudspeaker can play: it would only push everything else down.
  yield* lowCut(l, rate, 38);
  yield* lowCut(r, rate, 38);
  yield* level([l, r], 0.16);
  return { rate, ch: [l, r] };
}

/** A tone that dies away, added to a loop or a strike: the cheapest sound there is, two multiplications a sample. */
function addRing(d: Float32Array<ArrayBuffer>, at: number, len: number, w: number, tau: number, amp: number, phase = 0): void {
  const n = d.length;
  const r = Math.exp(-1 / tau);
  const a1 = 2 * r * Math.cos(w);
  const a2 = -r * r;
  let y1 = amp * Math.sin(phase);
  let y2 = (amp / r) * Math.sin(phase - w);
  let j = at % n;
  for (let i = 0; i < len; i++) {
    d[j] += y1;
    const y = a1 * y1 + a2 * y2;
    y2 = y1;
    y1 = y;
    if (++j >= n) j = 0;
  }
}

/** Foam dying: thousands of bubbles, each one a tick a thousandth of a second long. Turn it down and you hear them singly. */
export function* makeFizz(rand: Rand, seconds = 5.3): Generator<void, Tape> {
  const rate = MID_RATE;
  const n = Math.floor(seconds * rate);
  const l = floats(n);
  const r = floats(n);
  const count = Math.round(1500 * seconds);
  for (let i = 0; i < count; i++) {
    if (i % 300 === 299) yield;
    const f = 1700 * Math.pow(5, Math.sqrt(rand()));
    // The small ones are many and quiet, the big ones few and loud.
    const amp = 0.4 / Math.sqrt(rand() + 0.022);
    const tau = rate * (0.00025 + (0.0011 * 1700) / f) * (0.6 + rand());
    const pan = rand();
    const at = Math.floor(rand() * n);
    const w = (TAU * f) / rate;
    const len = Math.floor(tau * 6);
    addRing(l, at, len, w, tau, amp * Math.cos((pan * Math.PI) / 2), 0.4);
    addRing(r, at, len, w, tau, amp * Math.sin((pan * Math.PI) / 2), 0.4);
  }
  yield;
  // A tick that starts at once has a thud in it: a bubble has none.
  yield* lowCut(l, rate, 1100);
  yield* lowCut(r, rate, 1100);
  yield* level([l, r], 0.1);
  return { rate, ch: [l, r] };
}

/** A bubble closing sings a note that climbs as it shrinks. */
function addGlug(l: Float32Array<ArrayBuffer>, r: Float32Array<ArrayBuffer>, rate: number, at: number, f0: number, climb: number, tau: number, amp: number, pan: number): void {
  const n = l.length;
  const gl = amp * Math.cos((pan * Math.PI) / 2);
  const gr = amp * Math.sin((pan * Math.PI) / 2);
  const long = tau * rate;
  const len = Math.floor(long * 7);
  const rise = Math.max(20, long * 0.12);
  let ph = 0;
  let j = ((at % n) + n) % n;
  for (let q = 0; q < len; q++) {
    const e = (q < rise ? q / rise : 1) * Math.exp(-q / long);
    ph += (TAU * f0 * (1 + (climb * q) / len)) / rate;
    const v = Math.sin(ph) * e;
    l[j] += v * gl;
    r[j] += v * gr;
    if (++j >= n) j = 0;
  }
}

/** Bubbles, a lot of them, in runs: what is heard under water, and by whoever is being tumbled in it. */
export function* makeGlugs(rand: Rand, seconds = 4.3): Generator<void, Tape> {
  const rate = LOW_RATE;
  const n = Math.floor(seconds * rate);
  const l = floats(n);
  const r = floats(n);
  const count = Math.round(9 * seconds);
  for (let i = 0; i < count; i++) {
    if (i % 2) yield;
    const f0 = 170 * Math.pow(4.6, rand());
    const at = Math.floor((((Math.floor(i / 4) + rand() * 0.45) * 4) / count) * n);
    addGlug(l, r, rate, at, f0, 0.15 + rand() * rand() * 1.6, (0.018 + rand() * 0.06) * Math.pow(420 / f0, 0.35), (0.3 + rand() * rand()) * Math.pow(420 / f0, 0.4), rand());
  }
  yield* level([l, r], 0.07);
  return { rate, ch: [l, r] };
}

/**
 * Small water with nothing to do, against a hull or a rock. Each lap is a
 * soft push, a wetter lick on top of it, and a little that runs off after:
 * mostly noise. One bubble in it is charming; a row of them is a cartoon.
 */
export function* makeLaps(rand: Rand, seconds = 8.3): Generator<void, Tape> {
  const rate = LOW_RATE;
  const n = Math.floor(seconds * rate);
  const l = floats(n);
  const r = floats(n);
  const table = noiseTable(rand);
  yield;
  const puff = (t: number, long: number, f: number, q: number, amp: number, rise: number, pan: number) =>
    addPuff(l, r, rate, { at: ((Math.floor(t * rate) % n) + n) % n, len: Math.floor(long * rate), f, q, amp, rise, pan: Math.max(-1, Math.min(1, pan)) }, table, Math.floor(rand() * NOISE_MASK));
  const laps = Math.round(1.45 * seconds);
  for (let i = 0; i < laps; i++) {
    const t = ((i + 0.85 * rand()) / laps) * seconds;
    const size = 0.35 + 0.65 * rand() * rand() + 0.25 * rand();
    const pan = (rand() * 2 - 1) * 0.7;
    const f = 230 * Math.pow(2, 1.3 * rand());
    puff(t, 0.2 + 0.3 * rand(), f, 0.8, 1.5 * size, 0.28 + 0.2 * rand(), pan);
    puff(t + 0.04 + 0.06 * rand(), 0.09 + 0.12 * rand(), f * 3.4, 0.7, 0.55 * size, 0.3, pan);
    const after = 2 + Math.floor(5 * rand());
    for (let q = 0; q < after; q++) {
      const late = t + 0.1 + 0.5 * rand();
      const to = pan + (rand() - 0.5) * 0.6;
      if (rand() < 0.4) addGlug(l, r, rate, Math.floor(late * rate), 260 * Math.pow(2, 1.7 * rand()), 0.03 + 0.3 * rand() * rand(), 0.01 + 0.02 * rand(), (0.05 + 0.13 * rand()) * size, 0.5 + 0.5 * Math.max(-1, Math.min(1, to)));
      else puff(late, 0.012 + 0.03 * rand(), 1300 * Math.pow(2, 1.2 * rand()), 1.6, 0.42 * size, 0.2, to);
    }
    yield;
  }
  yield* level([l, r], 0.06);
  return { rate, ch: [l, r] };
}

/** Plain hiss, for spray, wind and the thin top of things. Only ever heard through a filter that moves. */
export function* makeHiss(rand: Rand, seconds = 3.7): Generator<void, Tape> {
  const rate = MID_RATE;
  const n = Math.floor(seconds * rate);
  const ch = [floats(n), floats(n)];
  for (const d of ch) {
    for (let i = 0; i < n; i++) {
      d[i] = rand() * 2 - 1;
      if (i % BREATH === BREATH - 1) yield;
    }
  }
  yield;
  yield* level(ch, 0.2);
  return { rate, ch };
}

/**
 * The insects of a warm night: two crickets that chirp, each in its own
 * time, and one that trills far off. Tuned to the game's key (scale.ts:
 * A, D and F sharp), so the night is in tune with the music.
 */
export function* makeInsects(rand: Rand, seconds = 5.2): Generator<void, Tape> {
  // Not the low rate: played from that, a tone this high has a mirror image a young ear still hears.
  const rate = MID_RATE;
  const n = Math.floor(seconds * rate);
  const l = floats(n);
  const r = floats(n);
  const pulse = (at: number, len: number, f: number, amp: number, pan: number) => {
    const gl = amp * Math.cos((pan * Math.PI) / 2);
    const gr = amp * Math.sin((pan * Math.PI) / 2);
    let ph = rand() * TAU;
    let j = ((Math.floor(at) % n) + n) % n;
    for (let i = 0; i < len; i++) {
      const u = i / len;
      const e = Math.sin(Math.PI * u) ** 2;
      // A wing slows as it closes: the pitch sags a little in every pulse.
      ph += (TAU * f * (1.006 - 0.014 * u)) / rate;
      const v = Math.sin(ph) * e;
      l[j] += v * gl;
      r[j] += v * gr;
      if (++j >= n) j = 0;
    }
  };
  const chirper = (f: number, chirps: number, pulses: number, gap: number, len: number, amp: number, pan: number) => {
    for (let c = 0; c < chirps; c++) {
      const at = ((c + 0.12 * (rand() - 0.5)) / chirps) * n;
      const loud = amp * (0.75 + 0.25 * rand());
      for (let p = 0; p < pulses; p++) pulse(at + p * gap * rate, len * rate, f, loud * (0.55 + (0.45 * p) / pulses), pan);
    }
  };
  chirper(4698.6, 8, 3, 0.031, 0.02, 1, 0.22);
  yield;
  chirper(3520, 6, 4, 0.038, 0.026, 0.62, 0.8);
  yield;
  // The far one: a purr that comes and goes once in the loop.
  const purr = Math.round(seconds * 41);
  for (let i = 0; i < purr; i++) {
    const u = i / purr;
    pulse(u * n, 0.017 * rate, 5919.9, 0.13 * (0.5 - 0.5 * Math.cos(TAU * u)), 0.5);
    if (i % 40 === 39) yield;
  }
  yield* level([l, r], 0.05);
  return { rate, ch: [l, r] };
}

/** One way a bar can shake: its pitch as a multiple of the note, how loud, and how long until it is a thousandth. */
type Mode = [ratio: number, amp: number, t60: number];

function struck(rate: number, base: number, seconds: number, modes: Mode[], touch: { amp: number; ms: number; hz: number }, rand: Rand, peak = 0.8): Tape {
  const n = Math.floor(seconds * rate);
  const d = floats(n);
  for (const [ratio, amp, t60] of modes) {
    const w = (TAU * base * ratio) / rate;
    if (w > Math.PI * 0.9) continue;
    addRing(d, 0, n, w, (t60 * rate) / 6.91, amp);
  }
  // What touched it: a thumb, a mallet. A breath of noise, no more.
  let lp = 0;
  const k = 1 - Math.exp((-TAU * touch.hz) / rate);
  const len = Math.floor((touch.ms / 1000) * rate * 5);
  for (let i = 0; i < len && i < n; i++) {
    lp += (rand() * 2 - 1 - lp) * k;
    d[i] += lp * touch.amp * Math.exp(-i / ((touch.ms / 1000) * rate));
  }
  // No edge at either end.
  const on = Math.floor(rate * 0.0012);
  for (let i = 0; i < on; i++) d[i] *= i / on;
  const off = Math.floor(rate * 0.03);
  for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
  peakTo(d, peak);
  return { rate, ch: [d] };
}

/** The note each struck thing is made at (MIDI). Played faster or slower for the others, as a real set of bars is cut. */
export const STRUCK_AT = { kalimba: 74, tongue: 62, marimba: 62, glass: 81 } as const;
export type StruckName = keyof typeof STRUCK_AT;

const hzOf = (m: number) => 440 * Math.pow(2, (m - 69) / 12);

/** A thumb piano: a plucked steel tine, its bright second mode gone in a tenth of a second. */
export function makeKalimba(rand: Rand): Tape {
  return struck(
    MID_RATE,
    hzOf(STRUCK_AT.kalimba),
    1.7,
    [
      [1, 1, 1.5],
      [2.002, 0.13, 0.8],
      [3.01, 0.05, 0.4],
      [5.43, 0.2, 0.17],
      [8.9, 0.07, 0.07],
    ],
    { amp: 0.5, ms: 3, hz: 2200 },
    rand,
  );
}

/** A steel tongue drum: round, long, its overtones tuned to the octave and the fifth above it. */
export function makeTongue(rand: Rand): Tape {
  return struck(
    LOW_RATE,
    hzOf(STRUCK_AT.tongue),
    2.8,
    [
      [1, 1, 2.9],
      [2.001, 0.36, 1.9],
      [2.996, 0.17, 1.2],
      [4.02, 0.05, 0.6],
      [5.4, 0.035, 0.25],
    ],
    { amp: 0.3, ms: 5, hz: 900 },
    rand,
    // It rings for three seconds where wood is gone in half of one: struck as hard, it would sit on everything.
    0.5,
  );
}

/** A soft marimba: wood, so it is over almost at once. */
export function makeMarimba(rand: Rand): Tape {
  return struck(
    LOW_RATE,
    hzOf(STRUCK_AT.marimba),
    0.9,
    [
      [1, 1, 0.75],
      [3.98, 0.22, 0.2],
      [9.9, 0.06, 0.06],
    ],
    { amp: 0.45, ms: 5, hz: 1300 },
    rand,
  );
}

/** A glass float touched with a knuckle: thin, clear, each overtone split in two so it shimmers as it fades. */
export function makeGlass(rand: Rand): Tape {
  const split = (ratio: number, amp: number, t60: number): Mode[] => [
    [ratio * 0.9995, amp * 0.74, t60],
    [ratio * 1.0008, amp * 0.26, t60 * 0.93],
  ];
  return struck(
    MID_RATE,
    hzOf(STRUCK_AT.glass),
    2.7,
    [...split(1, 1, 2.9), ...split(2.32, 0.42, 2.1), ...split(4.25, 0.26, 1.3), ...split(6.63, 0.12, 0.8), ...split(9.38, 0.05, 0.45)],
    { amp: 0.18, ms: 1.6, hz: 6000 },
    rand,
  );
}

/** A brush laid across a skin: it has no attack, that is the point of it. */
export function makeBrush(rand: Rand): Tape {
  const rate = MID_RATE;
  const n = Math.floor(rate * 0.3);
  const d = floats(n);
  let hp = 0;
  let last = 0;
  let lp = 0;
  for (let i = 0; i < n; i++) {
    const x = rand() * 2 - 1;
    hp = 0.72 * (hp + x - last);
    last = x;
    lp += (hp - lp) * 0.62;
    const t = i / rate;
    // The wires drag: the hiss is made of little catches.
    const grit = 0.72 + 0.28 * Math.sin(TAU * 61 * t + 2.2 * Math.sin(TAU * 17 * t));
    d[i] = lp * grit * Math.min(1, t / 0.022) * Math.exp(-t / 0.062);
  }
  peakTo(d, 0.7);
  return { rate, ch: [d] };
}

/** An old rope taking a strain: it sticks and slips, and every slip knocks on the wood of it. */
export function makeCreak(rand: Rand): Tape {
  const rate = LOW_RATE;
  const n = Math.floor(rate * 0.95);
  const d = floats(n);
  let t = 0.01;
  while (t < 0.78) {
    const u = t / 0.78;
    // It gives slowly, then faster, then holds.
    const gap = 1 / (26 + 62 * Math.sin(Math.PI * Math.pow(u, 0.7)) + 14 * rand());
    const amp = Math.sin(Math.PI * u) * (0.45 + 0.55 * rand());
    const at = Math.floor(t * rate);
    const lift = 1 + 0.35 * u;
    addRing(d, at, 900, (TAU * 385 * lift) / rate, 0.0085 * rate, amp, 0.6);
    addRing(d, at, 700, (TAU * 742 * lift) / rate, 0.006 * rate, amp * 0.6, 0.9);
    addRing(d, at, 400, (TAU * 1390 * lift) / rate, 0.0035 * rate, amp * 0.3, 1.2);
    t += gap;
  }
  // The knocks all push the same way to begin with: take the lean out of them.
  const a = Math.exp((-TAU * 70) / rate);
  let x1 = 0;
  let y = 0;
  for (let i = 0; i < n; i++) {
    y = a * (y + d[i] - x1);
    x1 = d[i];
    d[i] = y;
  }
  const off = Math.floor(rate * 0.05);
  for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
  peakTo(d, 0.7);
  return { rate, ch: [d] };
}

/** An echo at another rate, as strong as it was. A context takes a loop at any rate, but an echo only at its own. */
export function echoAt(tape: Tape, rate: number): Tape {
  if (tape.rate === rate) return tape;
  const k = tape.rate / rate;
  return {
    rate,
    ch: tape.ch.map((d) => {
      const n = Math.max(1, Math.floor((d.length - 1) / k));
      const o = floats(n);
      for (let i = 0; i < n; i++) {
        const u = i * k;
        const j = Math.floor(u);
        // More samples to the second, so each one is worth less.
        o[i] = (d[j] + (d[Math.min(d.length - 1, j + 1)] - d[j]) * (u - j)) * k;
      }
      return o;
    }),
  };
}

/** The two arrays of a transform, turned over in place (radix 2), a stage at a time. `n` is a power of two. */
export function* fft(re: Float32Array | Float64Array, im: Float32Array | Float64Array): Generator<void, void> {
  const n = re.length;
  for (let i = 1, j = 0; i < n; i++) {
    let bit = n >> 1;
    for (; j & bit; bit >>= 1) j ^= bit;
    j ^= bit;
    if (i < j) {
      const a = re[i];
      re[i] = re[j];
      re[j] = a;
      const b = im[i];
      im[i] = im[j];
      im[j] = b;
    }
  }
  const cos = new Float64Array(n >> 1);
  const sin = new Float64Array(n >> 1);
  for (let i = 0; i < n >> 1; i++) {
    cos[i] = Math.cos((TAU * i) / n);
    sin[i] = Math.sin((TAU * i) / n);
  }
  for (let size = 2; size <= n; size <<= 1) {
    yield;
    const half = size >> 1;
    const hop = n / size;
    for (let i = 0; i < n; i += size) {
      for (let j = i, k = 0; j < i + half; j++, k += hop) {
        const q = j + half;
        const tr = re[q] * cos[k] - im[q] * sin[k];
        const ti = re[q] * sin[k] + im[q] * cos[k];
        re[q] = re[j] - tr;
        im[q] = im[j] - ti;
        re[j] += tr;
        im[j] += ti;
      }
    }
  }
}

/** The note the pad's loop is made at (MIDI). */
export const PAD_AT = 57;

/**
 * The pad: one long breath of a chord. Every overtone is smeared over a
 * few cents and given a random phase, then turned into sound in one go
 * (Paul Nasca's "padsynth"). It loops without a seam, moves like a room
 * full of players, and one note of it costs one node.
 */
export function* makePad(rand: Rand): Generator<void, Tape> {
  const rate = LOW_RATE;
  const n = 1 << 16;
  const f0 = hzOf(PAD_AT);
  // Two real sounds in one transform: one for each ear, unlike each other, so the pad is wide.
  const re = new Float64Array(n);
  const im = new Float64Array(n);
  const amps = [0, 1, 0.55, 0.34, 0.13, 0.12, 0.05, 0.045, 0.02, 0.018, 0.01, 0.006];
  const mag = new Float64Array(n >> 1);
  for (let h = 1; h < amps.length; h++) {
    const f = f0 * h;
    const wide = Math.max(1.2, ((Math.pow(2, 17 / 1200) - 1) * f0 * Math.pow(h, 1.15) * n) / rate);
    const mid = (f * n) / rate;
    const from = Math.max(1, Math.floor(mid - wide * 4));
    const to = Math.min((n >> 1) - 1, Math.ceil(mid + wide * 4));
    for (let k = from; k <= to; k++) {
      const u = (k - mid) / wide;
      mag[k] += (amps[h] * Math.exp(-u * u)) / Math.sqrt(wide);
    }
  }
  for (let k = 1; k < n >> 1; k++) {
    if (mag[k] < 1e-7) continue;
    const a = rand() * TAU;
    const b = rand() * TAU;
    const lr = mag[k] * Math.cos(a);
    const li = mag[k] * Math.sin(a);
    const rr = mag[k] * Math.cos(b);
    const ri = mag[k] * Math.sin(b);
    re[k] = lr - ri;
    im[k] = li + rr;
    re[n - k] = lr + ri;
    im[n - k] = -li + rr;
  }
  yield;
  yield* fft(re, im);
  yield;
  const ch = [Float32Array.from(re), Float32Array.from(im)];
  yield;
  yield* level(ch, 0.16);
  return { rate, ch };
}

/** The open air of the bay: a few early knocks off rock and palm, then a long soft tail that loses its top first. */
export function* makeAir(rand: Rand, seconds: number): Generator<void, Tape> {
  const rate = MID_RATE;
  const n = Math.floor(seconds * rate);
  const ch = [floats(n), floats(n)];
  for (let c = 0; c < 2; c++) {
    const d = ch[c];
    let lp = 0;
    const wait = Math.floor((0.018 + 0.004 * c) * rate);
    for (let i = wait; i < n; i++) {
      const u = (i - wait) / (n - wait);
      const k = 0.62 * Math.exp(-3.1 * u) + 0.035;
      lp += (rand() * 2 - 1 - lp) * k;
      // It builds for a moment before it falls: open country answers late.
      d[i] = (lp / Math.sqrt(k)) * Math.min(1, (i - wait) / (0.05 * rate)) * Math.exp(-6.2 * u);
      if (i % (BREATH / 4) === 0) yield;
    }
    for (let q = 0; q < 7; q++) {
      const at = wait + Math.floor(rand() * 0.09 * rate);
      d[at] += (rand() < 0.5 ? -1 : 1) * (0.9 - 0.09 * q);
    }
    const off = Math.floor(rate * 0.05);
    for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
  }
  yield;
  echoTo(ch, 0.08);
  return { rate, ch };
}

/** The note a tube of water answers with: D, like everything else here. */
const PIPE_HZ = 146.83;

/**
 * Inside the wave. What a hollow place does to a sound is three things,
 * and all three are in this one echo, so in the graph the barrel is a
 * single node: it goes round and round the pipe (a note), it is thick and
 * close, and the mouth of the tube only lets some of it by: "oo", as in
 * a shell held to the ear.
 */
export function* makeTube(rand: Rand): Generator<void, Tape> {
  const rate = MID_RATE;
  const n = Math.floor(0.5 * rate);
  const ch: Float32Array<ArrayBuffer>[] = [];
  for (let c = 0; c < 2; c++) {
    const raw = floats(n);
    let lp = 0;
    for (let i = 0; i < n; i++) {
      const u = i / n;
      lp += (rand() * 2 - 1 - lp) * (0.4 * Math.exp(-2.4 * u) + 0.05);
      raw[i] = 0.34 * lp * Math.min(1, i / (0.004 * rate)) * Math.exp(-6.5 * u);
    }
    const lap = Math.floor(rate / PIPE_HZ);
    let g = 1;
    for (let at = c * 7; at < n; at += lap + Math.floor((rand() - 0.5) * 6)) {
      raw[at] += g;
      g *= 0.7;
    }
    yield;
    const d = floats(n);
    for (const [f, q, amp] of [
      [294, 1.5, 1],
      [740, 2.4, 0.62],
      [1480, 2.2, 0.2],
    ]) {
      const w = (TAU * f) / rate;
      const alpha = Math.sin(w) / (2 * q);
      const b0 = alpha / (1 + alpha);
      const a1 = (-2 * Math.cos(w)) / (1 + alpha);
      const a2 = (1 - alpha) / (1 + alpha);
      let s1 = 0;
      let s2 = 0;
      for (let i = 0; i < n; i++) {
        const x = raw[i];
        const y = b0 * x + s1;
        s1 = s2 - a1 * y;
        s2 = -b0 * x - a2 * y;
        d[i] += y * amp;
      }
    }
    const off = Math.floor(rate * 0.02);
    for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
    ch.push(d);
    yield;
  }
  // It passes a narrow band only: this share of the whole is as loud there as what went in.
  echoTo(ch, 0.03);
  return { rate, ch };
}
