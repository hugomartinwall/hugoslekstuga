/**
 * What every sound in the house is made of: noise, struck bars, things that rub,
 * throats, and lines drawn one moment at a time. Nothing here knows what it is
 * for (touches.ts, evening.ts and sound.ts do), and there are no recordings.
 *
 * A machine may play 44100 numbers a second, or 48000, or twice that. What is
 * made here is as high and as loud on all of them.
 */

import { clamp } from "./motion";

/** Noise, one number after the other, -1..1. The same seed says the same. */
export function white(seed: number): () => number {
  let s = seed | 0 || 1;
  return () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return (s >>> 0) / 2147483648 - 1;
  };
}

/** The same dice every time, for what is made once. 0..1 */
export function dice(seed: number): () => number {
  let s = seed;
  return () => {
    s = (s * 16807) % 2147483647;
    return s / 2147483647;
  };
}

/** What a follower goes of the way at each step, if it is to let through what lies below so many hertz. */
export const follow = (hz: number, rate: number): number => 1 - Math.exp((-2 * Math.PI * hz) / rate);

/** Noise that falls 3 dB an octave, the way wind and water do. Repeatable. */
export function pink(n: number, seed: number): Float32Array<ArrayBuffer> {
  const out = new Float32Array(n);
  const noise = white(seed);
  let a = 0, b = 0, c = 0, d = 0, e = 0, f = 0, g = 0;
  for (let i = 0; i < n; i++) {
    const w = noise();
    a = 0.99886 * a + w * 0.0555179;
    b = 0.99332 * b + w * 0.0750759;
    c = 0.969 * c + w * 0.153852;
    d = 0.8665 * d + w * 0.3104856;
    e = 0.55 * e + w * 0.5329522;
    f = -0.7616 * f - w * 0.016898;
    out[i] = (a + b + c + d + e + f + g + w * 0.5362) * 0.11;
    g = w * 0.115926;
  }
  return out;
}

/** Noise in crumbs: dry leaves, paper, seeds. So many a second, each gone in so many seconds, and `between` is what never stops. */
export function crumbs(n: number, rate: number, seed: number, often: number, long: number, between = 0): Float32Array<ArrayBuffer> {
  const out = new Float32Array(n);
  const noise = white(seed);
  const rnd = dice(seed);
  const k = Math.exp(-1 / (rate * long));
  const windy = Math.sqrt(rate / 48000); // as loud, however finely it is cut
  let next = 0;
  let e = 0;
  for (let i = 0; i < n; i++) {
    if (i >= next) {
      e += 0.1 + 0.9 * rnd() ** 2; // most are small
      next -= (Math.log(1 - rnd()) / often) * rate;
    }
    e *= k;
    out[i] = noise() * windy * (between + e);
  }
  return out;
}

/** A burning log: thousands of tiny cracks, a few real ones. */
export function crackle(n: number, rate: number, seed: number): Float32Array<ArrayBuffer> {
  const out = new Float32Array(n);
  const rnd = dice(seed);
  const seconds = n / rate;
  for (let i = 0; i < seconds * 16; i++) snap(out, rate, rnd, Math.floor(rnd() * n), 0.035 / (0.25 + rnd() * 1.6), 0.0004 + rnd() * 0.0014, 3000 + rnd() * 4000);
  for (let i = 0; i < seconds * 1.5; i++) {
    // cracks come in little runs
    let at = rnd() * n;
    const run = 1 + Math.floor(rnd() * 5);
    for (let k = 0; k < run; k++) {
      snap(out, rate, rnd, Math.floor(at) % n, 0.12 + 0.3 * rnd() * rnd(), 0.0016 + rnd() * 0.004, 900 + rnd() * 2600);
      at += rate * (0.012 + rnd() * 0.09);
    }
  }
  return out;
}

/** One crack, somewhere in a strip that goes round: what is over the end is at the beginning. */
export function snap(out: Float32Array, rate: number, rnd: () => number, at: number, force: number, decay: number, tone: number): void {
  const n = out.length;
  const len = Math.min(n, Math.floor(decay * rate * 7));
  const k = Math.exp(-1 / (decay * rate));
  const w = (2 * Math.PI * tone) / rate;
  let env = force;
  for (let i = 0; i < len; i++) {
    out[(at + i) % n] += env * (rnd() * 2 - 1) * (0.35 + 0.65 * Math.cos(w * i));
    env *= k;
  }
}

/** A struck bar of wood or metal: `modes` are [ratio, level, seconds]. */
export function struck(rate: number, freq: number, modes: readonly (readonly [number, number, number])[], tick: number): Float32Array<ArrayBuffer> {
  const longest = Math.max(...modes.map((m) => m[2]));
  const n = Math.floor(rate * longest);
  const out = new Float32Array(n);
  for (const [ratio, level, seconds] of modes) {
    const f = freq * ratio;
    if (f > rate * 0.45) continue;
    const w = (2 * Math.PI * f) / rate;
    const k = Math.exp(-6.9 / (seconds * rate));
    // where a wave goes next is in where it was the last two times
    const turn = 2 * k * Math.cos(w);
    const fade = k * k;
    let was = (-level * Math.sin(w)) / k;
    let is = 0;
    const end = Math.min(n, Math.ceil(seconds * rate * 2));
    for (let i = 0; i < end; i++) {
      out[i] += is;
      const next = turn * is - fade * was;
      was = is;
      is = next;
    }
  }
  // the mallet itself
  const rnd = dice(7);
  const m = Math.floor(rate * 0.006);
  for (let i = 0; i < m; i++) out[i] += tick * (rnd() * 2 - 1) * Math.pow(1 - i / m, 3);
  const rise = Math.floor(rate * 0.0012);
  for (let i = 0; i < rise; i++) out[i] *= i / rise;
  const fall = Math.floor(rate * 0.02);
  for (let i = 0; i < fall; i++) out[n - 1 - i] *= i / fall;
  return out;
}

export const WOOD = [[1, 0.8, 0.5], [3.93, 0.26, 0.16], [9.2, 0.09, 0.06]] as const;
export const BLOCK = [[1, 0.8, 0.16], [2.41, 0.4, 0.09], [4.7, 0.16, 0.05]] as const;
export const ENAMEL = [[1, 0.34, 1.1], [2.76, 0.22, 0.8], [5.4, 0.13, 0.45], [8.93, 0.05, 0.25]] as const;
export const TINE = [[1, 0.8, 1.7], [2.0, 0.2, 1.0], [3.01, 0.07, 0.6], [5.42, 0.07, 0.22], [8.6, 0.03, 0.09]] as const;

/** Draw a sound one moment at a time, and let it begin and end at nothing. */
export function drawn(rate: number, seconds: number, at: (t: number, i: number) => number): Float32Array<ArrayBuffer> {
  const n = Math.floor(rate * seconds);
  const out = new Float32Array(n);
  const edge = Math.max(1, Math.floor(rate * 0.002));
  for (let i = 0; i < n; i++) out[i] = at(i / rate, i) * Math.min(1, i / edge, (n - 1 - i) / edge);
  return out;
}

/** A tone whose height is told moment by moment. */
export function sung(rate: number, seconds: number, f: (t: number) => number, loud: (t: number) => number, wave: (phase: number) => number = Math.sin): Float32Array<ArrayBuffer> {
  let phase = 0;
  return drawn(rate, seconds, (t) => {
    phase += (2 * Math.PI * f(t)) / rate;
    return wave(phase) * loud(t);
  });
}

/** Noise through a filter that moves: cloth, a brush, somebody who blows. `thin` takes away what is below it, in hertz. `of` is what it is made of, when it is not plain noise. */
export function breath(rate: number, seconds: number, seed: number, dull: (t: number) => number, loud: (t: number) => number, thin = 0, of?: Float32Array): Float32Array<ArrayBuffer> {
  const src = of ?? pink(Math.floor(rate * seconds) + 1, seed);
  const k = clamp((2 * Math.PI * thin) / rate, 0, 1);
  let low = 0;
  let body = 0;
  return drawn(rate, seconds, (t, i) => {
    low += (src[i] - low) * clamp((2 * Math.PI * dull(t)) / rate, 0.001, 1);
    body += (low - body) * k;
    return (low - body) * loud(t);
  });
}

/** What is in one beat of a bumblebee's wings: the note, and what rings above it. */
const BEAT = [1, 0.8, 0.5, 0.34, 0.27, 0.17, 0.13, 0.09, 0.07, 0.05, 0.035, 0.025];

/** Wings that beat so fast that they are a note, `often` a second. No two beats are alike, the air rushes in each, and the last one ends where the first begins. */
export function wings(rate: number, seconds: number, seed: number, often: (t: number) => number, loud: (t: number) => number = () => 1): Float32Array<ArrayBuffer> {
  const n = Math.floor(rate * seconds);
  const out = new Float32Array(n);
  const noise = white(seed);
  const STEPS = 256;
  const beat = Float32Array.from({ length: STEPS + 1 }, (_, i) => 0.155 * BEAT.reduce((y, level, k) => y + level * Math.sin(((k + 1) * i * 2 * Math.PI) / STEPS + k * k * 0.7), 0));
  const beats: number[] = [];
  let sum = 0;
  while (sum < seconds) {
    beats.push((1 + 0.014 * noise()) / often(sum));
    sum += beats[beats.length - 1];
  }
  const force = beats.map(() => 1 + 0.16 * noise());
  const fit = n / sum;
  const [fast, slow, windy] = [follow(2600, rate), follow(450, rate), 0.06 * Math.sqrt(rate / 22050)];
  let at = 0;
  let rush = 0;
  let body = 0;
  beats.forEach((long, b) => {
    const end = at + long * fit;
    const [f0, f1] = [force[b], force[(b + 1) % beats.length]];
    const l = loud(at / rate);
    for (let i = Math.ceil(at); i < end && i < n; i++) {
      const u = (i - at) / (end - at);
      const x = u * STEPS;
      const j = Math.floor(x);
      // the air: loudest when the wings are fastest, twice in every beat
      rush += (noise() - rush) * fast;
      body += (rush - body) * slow;
      out[i] = l * ((beat[j] + (beat[j + 1] - beat[j]) * (x - j)) * (f0 + (f1 - f0) * u) + windy * (rush - body) * (1 - Math.cos(4 * Math.PI * u)));
    }
    at = end;
  });
  return out;
}

/** A hollow that rings: at how many hertz, how wide about them, and how loud. */
type Hollow = readonly [f: number, wide: number, level: number];

/** How a few hollows answer: to a knock each time there is one, or to a voice that goes on. */
function hollows(rate: number, many: number, knocked: boolean) {
  // for each: the two numbers that keep it ringing, how much of what comes it takes, and where it was the last two times
  const s = new Float64Array(many * 5);
  return {
    shape(all: readonly Hollow[]): void {
      for (let j = 0; j < many; j++) {
        const [f, wide, level] = all[j];
        const w = 2 * Math.PI * Math.min(f / rate, 0.45);
        const k = Math.exp((-Math.PI * wide) / rate);
        s[j * 5] = 2 * k * Math.cos(w);
        s[j * 5 + 1] = k * k;
        s[j * 5 + 2] = level * Math.sin(w) * (knocked ? 1 : 2 * (1 - k));
      }
    },
    ring(x: number): number {
      let y = 0;
      for (let j = 0; j < many * 5; j += 5) {
        const z = s[j + 2] * x + s[j] * s[j + 3] - s[j + 1] * s[j + 4];
        s[j + 4] = s[j + 3];
        s[j + 3] = z;
        y += z;
      }
      return y;
    },
  };
}

/** Two things that rub: they stick, let go and stick again, `often` a second, and each time something rings. */
export function rubbed(rate: number, seconds: number, seed: number, often: (t: number) => number, loud: (t: number) => number, rings: readonly Hollow[], uneven = 0): Float32Array<ArrayBuffer> {
  const noise = white(seed);
  const rung = hollows(rate, rings.length, true);
  rung.shape(rings);
  let left = 0; // until it lets go again
  return drawn(rate, seconds, (t) => {
    left -= often(t) / rate;
    let x = 0;
    if (left <= 0) {
      left = Math.max(0.2, left + 1 + uneven * noise());
      x = 1 + uneven * noise();
    }
    return rung.ring(x) * loud(t);
  });
}

/** What a throat does, moment by moment. */
type Says = {
  seconds: number;
  /** How high, in hertz. */
  pitch: (t: number) => number;
  loud: (t: number) => number;
  /** How much breath is in it: 0 none, 1 as much as there is voice. */
  air: (t: number) => number;
  /** How much voice, if it is not all the time. */
  voice?: (t: number) => number;
  /** How the mouth is held. Always as many hollows. */
  mouth: (t: number) => readonly Hollow[];
  /** A voice that is not quite even: every second beat is weaker by so much. */
  rough?: (t: number) => number;
};

/** Somebody who says something: a buzz and some breath, through a mouth that moves. */
export function throat(rate: number, seed: number, { seconds, pitch, loud, air, voice = () => 1, mouth, rough = () => 0 }: Says): Float32Array<ArrayBuffer> {
  const noise = white(seed);
  const windy = Math.sqrt(rate / 48000); // as much breath, however finely it is cut
  const said = hollows(rate, mouth(0).length, false);
  const step = Math.floor(rate / 400);
  let phase = 0;
  let odd = false;
  let own = 1;
  // asked four hundred times a second, and straight on in between
  let f = 0, l = 0, a = 0, v = 0, r = 0;
  let df = 0, dl = 0, da = 0, dv = 0;
  return drawn(rate, seconds, (t, i) => {
    if (i % step === 0) {
      const u = t + step / rate;
      said.shape(mouth(t));
      r = rough(t);
      f = pitch(t);
      l = loud(t);
      a = air(t);
      v = voice(t);
      df = (pitch(u) - f) / step;
      dl = (loud(u) - l) / step;
      da = (air(u) - a) / step;
      dv = (voice(u) - v) / step;
    }
    f += df;
    l += dl;
    a += da;
    v += dv;
    phase += (f * own) / rate;
    if (phase >= 1) {
      phase -= 1;
      odd = !odd;
      own = 1 + 0.008 * noise(); // no two beats of a throat are as long
    }
    return said.ring((1 - 2 * phase) * v * (odd ? 1 - r : 1) + noise() * windy * a) * l;
  });
}

export const hump = (t: number, a: number, b: number): number => (t <= a || t >= b ? 0 : Math.sin(((t - a) / (b - a)) * Math.PI));
