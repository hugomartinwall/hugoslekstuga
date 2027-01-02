/**
 * What a summer evening sounds like: crickets, a bumblebee, water that trickles,
 * and a blackbird that never sings the same thing twice. Worked out here number
 * by number; sound.ts plays it, with the leaves and the wind.
 */

import { clamp, smooth } from "./motion";
import { dice, white, wings } from "./raw";

type Random = () => number;

/** The rate of what has nothing to say above 11 kHz: a phone has half as much to work out. */
export const HALF_RATE = 22050;

// --------------------------------------------------------------- the blackbird

/**
 * One whistle: how long, the pause after it, where it comes from, the note it
 * holds, and where it leaves for (kHz). No pause: it is tied to the next one.
 * The last number is how far it rattles, for the few that do.
 */
type Whistle = readonly [seconds: number, rest: number, from: number, at: number, to: number, burr?: number];
/**
 * What a blackbird has in its head: flutes, slow and nearly in F major, which is
 * also where the radio and the letters are at home. It puts them together as it pleases.
 */
const FIGURES: readonly (readonly Whistle[])[] = [
  [[0.22, 0.03, 1.7, 1.77, 1.75], [0.1, 0, 2.28, 2.36, 2.3], [0.24, 0.05, 2.3, 2.09, 2.0]],
  [[0.075, 0, 2.3, 2.37, 2.2], [0.075, 0, 2.2, 2.07, 2.15], [0.075, 0, 2.15, 2.37, 2.2], [0.3, 0.06, 2.2, 1.77, 1.72]],
  [[0.38, 0.05, 1.5, 1.57, 2.1]],
  [[0.11, 0, 2.62, 2.8, 2.7], [0.3, 0.06, 2.7, 2.09, 2.03]],
  [[0.14, 0.025, 2.7, 2.79, 2.72], [0.14, 0.025, 2.3, 2.36, 2.3], [0.28, 0.06, 2.04, 2.09, 1.92]],
  [[0.12, 0.02, 1.7, 1.77, 1.79], [0.12, 0.02, 2.03, 2.1, 2.12], [0.24, 0.05, 2.25, 2.37, 2.1]],
  [[0.44, 0.08, 1.52, 1.58, 1.55]],
  [[0.26, 0.05, 2.0, 2.1, 2.05, 0.14]],
  [[0.19, 0.03, 2.05, 2.78, 1.8], [0.19, 0.06, 2.05, 2.8, 1.78]],
  [[0.08, 0.035, 1.72, 1.77, 1.75], [0.08, 0.035, 1.72, 1.77, 1.75], [0.26, 0.05, 2.2, 2.36, 2.62]],
  [[0.13, 0.03, 3.0, 3.14, 2.9], [0.1, 0, 2.68, 2.79, 2.5], [0.24, 0.05, 2.5, 2.36, 2.3]],
  [[0.2, 0, 1.74, 1.78, 1.7], [0.3, 0.07, 1.7, 1.57, 1.53]],
  [[0.055, 0.012, 2.76, 2.8, 2.74], [0.055, 0.012, 2.33, 2.36, 2.3], [0.055, 0.012, 2.07, 2.1, 2.05], [0.2, 0.05, 1.74, 1.77, 1.75]],
];

/** What is whistled, as two lines: how high (hertz) and how loud, POINTS times a second. Whoever plays it has nothing to work out. */
export type Line = { seconds: number; hertz: Float32Array<ArrayBuffer>; loud: Float32Array<ArrayBuffer> };
export const POINTS = 500;

/** Somebody who sings. Ask for the next phrase: a few figures, slowly, and often a chuckle at the end, as if it had not meant it. */
export function blackbird(rnd: Random): () => Line {
  const lately: number[] = []; // it does not begin twice in the same way
  return () => {
    const notes: { at: number; w: Whistle; level: number; tied: boolean; ties: boolean }[] = [];
    let t = 0.02;
    const own = 0.975 + 0.05 * rnd(); // it is never quite in tune with itself
    let used: number[] = [];
    for (let n = 2 + Math.floor(rnd() * 2.6); n > 0 && t < 1.9; n--) {
      const free = FIGURES.map((_, i) => i).filter((i) => !used.includes(i) && (used.length > 0 || !lately.includes(i)));
      const k = free[Math.floor(rnd() * free.length)];
      if (used.length === 0) lately.push(k);
      if (lately.length > 4) lately.shift();
      used = [...used, k];
      let tied = false;
      for (const [s, rest, a, b, c, burr] of FIGURES[k]) {
        const long = s * (0.9 + 0.22 * rnd());
        notes.push({ at: t, w: [long, rest, a * own, b * own, c * own, burr], level: 0.72 + 0.28 * rnd(), tied, ties: rest === 0 });
        t += long + rest * (0.8 + 0.5 * rnd());
        tied = rest === 0;
      }
      t += 0.03 + 0.1 * rnd();
    }
    if (rnd() < 0.72)
      // the same small sound a few times, then another one: high, quick and not very serious
      for (let g = 2 + Math.floor(rnd() * 3); g > 0; g--) {
        const s = 0.016 + 0.026 * rnd();
        const gap = 0.008 + 0.022 * rnd();
        const a = 3.7 + 3 * rnd();
        const b = clamp(a + 3.4 * (rnd() - 0.5), 3.2, 7.6);
        const level = 0.12 + 0.16 * rnd();
        for (let i = 2 + Math.floor(rnd() * 4); i > 0; i--) {
          notes.push({ at: t, w: [s, 0, a, (a + b) / 2 + 0.3 * rnd(), b], level: level * (0.8 + 0.2 * rnd()), tied: false, ties: false });
          t += s + gap;
        }
        t += 0.02 + 0.05 * rnd();
      }

    const n = Math.ceil((t + 0.02) * POINTS) + 1;
    const hertz = new Float32Array(n);
    const loud = new Float32Array(n);
    let next = 0;
    for (const { at, w: [s, , a, b, c, burr = 0], level, tied, ties } of notes) {
      // it finds its note, holds it and lets go of it; the farther the way, the longer that takes
      const into = clamp(Math.abs(b - a) / 7, 0.008, s * 0.45);
      const away = clamp(Math.abs(c - b) / 6, 0.01, s * 0.45);
      const soft = Math.min(s * 0.3, 0.016);
      const end = Math.min(s * 0.45, 0.045);
      // a breath is never quite even: it swells or dies away, leans, and trembles when it is long
      const lean = 0.7 * rnd() - 0.45;
      const swell = 0.3 * rnd() - 0.08;
      const bend = 0.05 * (rnd() - 0.5);
      const arch = 0.03 * (rnd() - 0.4);
      const shiver = s > 0.15 ? 0.3 + 0.7 * rnd() : 0;
      const quick = 2 * Math.PI * (17 + 11 * rnd());
      const last = Math.min(n - 1, Math.floor((at + s) * POINTS));
      for (let i = Math.max(next, Math.ceil(at * POINTS)); i <= last; i++) {
        const x = i / POINTS - at;
        const u = x / s;
        const shake = shiver * smooth(0.04, 0.12, x);
        const f = x < into ? a + (b - a) * smooth(0, into, x) : b + (c - b) * smooth(s - away, s, x);
        hertz[i] = 1000 * (f * (1 + bend * (u - 0.5) + arch * Math.sin(Math.PI * u) + 0.007 * shake * Math.sin(quick * x)) + burr * Math.sin(2 * Math.PI * 41 * x) * smooth(0, 0.05, x));
        const up = tied ? 0.5 + 0.5 * smooth(0, soft, x) : smooth(0, soft, x);
        const down = ties ? 0.5 + 0.5 * smooth(0, soft, s - x) : smooth(0, end, s - x);
        loud[i] = level * up * down * (0.9 + lean * (u - 0.5) + swell * Math.sin(Math.PI * u) + 0.13 * shake * Math.sin(quick * x + 1));
      }
      next = last + 1;
    }
    // where nothing is heard it is already on its way to the next note
    for (let i = n - 2; i >= 0; i--) if (hertz[i] === 0) hertz[i] = hertz[i + 1] || 2000;
    hertz[n - 1] ||= hertz[n - 2];
    return { seconds: (n - 1) / POINTS, hertz, loud };
  };
}

// ---------------------------------------------------------------- the crickets

/**
 * Whoever rubs its wings on an evening like this. To the right two field crickets,
 * each a clean small whistle in threes and fours; in the bushes on both sides
 * two dark bush crickets, who take turns and say one short thing; and a great
 * green one far to the left that saws as long as it is warm. Left ear, right ear.
 */
export const CRICKETS = 23;
export function crickets(): [Float32Array<ArrayBuffer>, Float32Array<ArrayBuffer>] {
  const rate = HALF_RATE;
  const n = Math.floor(rate * CRICKETS);
  const l = new Float32Array(n);
  const r = new Float32Array(n);
  const rnd = dice(417);
  const noise = white(417);
  /** Into both ears, and round the corner when the strip ends. */
  const put = (i: number, y: number, left: number, right: number) => {
    const k = i % n;
    l[k] += y * left;
    r[k] += y * right;
  };

  const field = (from: number, to: number, f: number, every: number, many: number, loud: number, left: number, right: number) => {
    for (let at = from; at < to; at += every * (0.95 + 0.1 * rnd())) {
      const force = loud * (0.8 + 0.2 * rnd());
      const strokes = many + (rnd() < 0.15 ? 1 : 0);
      for (let k = 0; k < strokes; k++) {
        const m = Math.floor(rate * (0.0165 + 0.002 * k));
        const start = Math.floor((at + k * 0.0365) * rate);
        const e = force * Math.min(1, 0.45 + 0.3 * k);
        let phase = 0;
        for (let i = 0; i < m; i++) {
          const u = i / m;
          // it sinks a little in every stroke, as the wing slows down
          phase += (2 * Math.PI * f * (1.02 - 0.05 * u)) / rate;
          put(start + i, e * (0.8 + 0.2 * u) * smooth(0, 0.2, u) * smooth(1, 0.72, u) * Math.sin(phase), left, right);
        }
      }
    }
  };
  for (const [a, b] of [[1.9, 8.3], [10.6, 15.4], [17.5, 22.7]]) field(a, b, 4690, 0.43, 3, 0.3, 0.3, 0.95);
  for (const [a, b] of [[0.3, 5.6], [7.0, 13.1], [14.3, 19.2]]) field(a, b, 4930, 0.49, 4, 0.1, 0.55, 0.8);

  // only what is high in the noise: each number less the last, three times over
  let p = 0, q = 0, w = 0;
  const thin = () => {
    const x = noise();
    const a = x - p;
    const b = a - q;
    const c = b - w;
    p = x;
    q = a;
    w = b;
    return c;
  };
  const zrit = (at: number, loud: number, left: number, right: number) => {
    for (let k = 0; k < 3; k++) {
      const m = Math.floor(rate * (0.017 + 0.004 * k));
      const start = Math.floor((at + k * 0.031) * rate);
      for (let i = 0; i < m; i++) put(start + i, loud * (0.5 + 0.25 * k) * smooth(0, 0.5, i / m) * smooth(1, 0.8, i / m) * thin(), left, right);
    }
  };
  for (let at = 1.2; at < CRICKETS - 1.5; at += 1.7 + 1.5 * rnd() * rnd() + (rnd() < 0.2 ? 2.6 : 0)) {
    zrit(at, 0.05 * (0.8 + 0.2 * rnd()), 0.95, 0.3);
    if (rnd() < 0.8) zrit(at + 0.55 + 0.2 * rnd(), 0.034 * (0.8 + 0.2 * rnd()), 0.35, 0.9);
  }

  // to and fro, twelve times a second: the way back is the loud one
  const stroke = Math.floor(rate / 12.2);
  const saw = Float32Array.from({ length: stroke }, (_, i) => {
    const u = i / stroke;
    return 0.55 * smooth(0, 0.16, u) * smooth(0.3, 0.26, u) + smooth(0.42, 0.72, u) * smooth(0.88, 0.82, u);
  });
  for (const [a, b] of [[0.8, 9.6], [12.6, 21.4]])
    for (let i = Math.floor(a * rate); i < b * rate; i++) {
      const t = i / rate;
      put(i, 0.0125 * saw[i % stroke] * smooth(a, a + 1.6, t) * smooth(b, b - 1.6, t) * (0.8 + 0.2 * Math.sin(t * 1.7)) * thin(), 0.9, 0.35);
    }

  // and what comes back from the house and from the trees, a little later and from another side
  const [l0, r0] = [l.slice(), r.slice()];
  const back = (a: Float32Array, i: number, ms: number) => a[(i + n - Math.round(ms * rate * 0.001)) % n];
  for (let i = 0; i < n; i++) {
    l[i] += 0.13 * back(r0, i, 23) + 0.1 * back(l0, i, 57) + 0.07 * back(r0, i, 91);
    r[i] += 0.13 * back(l0, i, 29) + 0.1 * back(r0, i, 66) + 0.07 * back(l0, i, 103);
  }
  return [l, r];
}

// ------------------------------------------------------- the bumblebee, the water

/** A bumblebee, round and round without a seam. */
export const BEE = 3;
export const bumble = (): Float32Array<ArrayBuffer> =>
  wings(HALF_RATE, BEE, 2718, (t) => 172 + 6 * Math.sin((2 * Math.PI * 2 * t) / BEE) + 3 * Math.sin((2 * Math.PI * 5 * t) / BEE));

/**
 * Water that has left the house and has not far to go. What one hears of a small
 * stream is its bubbles: each rings for a moment, the small ones high and the
 * large ones low, and rises as it comes to the surface.
 */
export const STREAM = 9;
export function trickle(): Float32Array<ArrayBuffer> {
  const rate = HALF_RATE;
  const n = Math.floor(rate * STREAM);
  const out = new Float32Array(n);
  const rnd = dice(90017);
  const noise = white(6007);
  let low = 0;
  let lower = 0;
  for (let i = 0; i < n; i++) {
    low += (noise() - low) * 0.6;
    lower += (low - lower) * 0.3;
    out[i] = 0.011 * (low - lower);
  }
  for (let at = 0; at < STREAM; ) {
    // it comes in gulps
    const u = at / STREAM;
    const many = 260 * (0.62 + 0.22 * Math.sin(2 * Math.PI * 7 * u) + 0.18 * Math.sin(2 * Math.PI * 17 * u + 1));
    at -= Math.log(1 - rnd()) / many;
    const size = 0.5 * Math.pow(9, rnd() ** 1.9); // its radius, millimetres
    const dies = 130 / size + 228 / size ** 1.5; // how fast, a second
    const climbs = rnd() < 0.6 ? dies * (0.06 + 0.16 * rnd()) : 0;
    const loud = 0.04 * size ** 0.45 * (0.2 + rnd() ** 2);
    const k = Math.exp(-dies / rate);
    const long = Math.floor((5 / dies) * rate);
    const start = Math.floor(at * rate);
    let phase = 0;
    let e = loud;
    for (let i = 0; i < long; i++) {
      phase += ((2 * Math.PI * 3000) / size) * (1 + (climbs * i) / rate) / rate;
      out[(start + i) % n] += e * Math.sin(phase);
      e *= k;
    }
  }
  return out;
}
