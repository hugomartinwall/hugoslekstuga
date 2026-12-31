/**
 * The sound of the house. Off until somebody switches it on.
 *
 * There are no recordings: wind, sea, fire, the radio and the hum of the old
 * machines are made here, once, when the sound is switched on, and then
 * played as loops. The mix follows the camera. A room heard through its wall
 * is dull and quiet; the one you stand in is close and clear.
 *
 * `hear()` is called often and only turns knobs. `knock()` is what a hand
 * does: the letters are a wooden chime, the lamps ring a little.
 */

import { clamp, mix } from "./motion";
import { CHIME, hertz, tune } from "./tune";

export type Ears = {
  /** How close each place is, 0 (behind a wall) to 1 (standing in it). */
  surf: number;
  workshop: number;
  attic: number;
  cellar: number;
  /** The wind right now, about -0.3..1, the same gust that moves the lamps. */
  gust: number;
  /** How high the wave stands, 0..1. */
  sea: number;
  /** Where the middle of the house is, -1 left .. 1 right. */
  side: number;
  /** Flying into the wave, 0..1. */
  into: number;
};

export type Knock =
  | "letter" | "lamp" | "wood" | "bird" | "cat" | "metal" | "drip"
  | "bell" | "whistle" | "squeak" | "creak" | "crack" | "soft" | "cloth" | "paper" | "brush" | "gull" | "blip" | "click" | "glass" | "splash";

type Ctx = BaseAudioContext;

// ------------------------------------------------------------ raw material

/** Noise that falls 3 dB an octave, the way wind and water do. Repeatable. */
function pink(n: number, seed: number): Float32Array<ArrayBuffer> {
  const out = new Float32Array(n);
  let s = seed | 0 || 1;
  const white = () => {
    s ^= s << 13;
    s ^= s >>> 17;
    s ^= s << 5;
    return (s >>> 0) / 2147483648 - 1;
  };
  let a = 0, b = 0, c = 0, d = 0, e = 0, f = 0, g = 0;
  for (let i = 0; i < n; i++) {
    const w = white();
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

/** A burning log: thousands of tiny cracks, a few real ones. */
export function crackle(n: number, rate: number, seed: number): Float32Array<ArrayBuffer> {
  const out = new Float32Array(n);
  let s = seed;
  const rnd = () => {
    s = (s * 16807) % 2147483647;
    return s / 2147483647;
  };
  const strike = (at: number, force: number, decay: number, tone: number) => {
    const len = Math.min(n, Math.floor(decay * rate * 7));
    const k = Math.exp(-1 / (decay * rate));
    const w = (2 * Math.PI * tone) / rate;
    let env = force;
    for (let i = 0; i < len; i++) {
      const q = (at + i) % n; // over the end: the loop has no seam
      out[q] += env * (rnd() * 2 - 1) * (0.35 + 0.65 * Math.cos(w * i));
      env *= k;
    }
  };
  const seconds = n / rate;
  for (let i = 0; i < seconds * 16; i++) strike(Math.floor(rnd() * n), 0.035 / (0.25 + rnd() * 1.6), 0.0004 + rnd() * 0.0014, 3000 + rnd() * 4000);
  for (let i = 0; i < seconds * 1.5; i++) {
    // cracks come in little runs
    let at = rnd() * n;
    const run = 1 + Math.floor(rnd() * 5);
    for (let k = 0; k < run; k++) {
      strike(Math.floor(at) % n, 0.12 + 0.3 * rnd() * rnd(), 0.0016 + rnd() * 0.004, 900 + rnd() * 2600);
      at += rate * (0.012 + rnd() * 0.09);
    }
  }
  return out;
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
    let env = level;
    for (let i = 0; i < n; i++) {
      out[i] += env * Math.sin(w * i);
      env *= k;
    }
  }
  // the mallet itself
  let s = 7;
  const m = Math.floor(rate * 0.006);
  for (let i = 0; i < m; i++) {
    s = (s * 16807) % 2147483647;
    out[i] += tick * (s / 1073741823.5 - 1) * Math.pow(1 - i / m, 3);
  }
  const rise = Math.floor(rate * 0.0012);
  for (let i = 0; i < rise; i++) out[i] *= i / rise;
  const fall = Math.floor(rate * 0.02);
  for (let i = 0; i < fall; i++) out[n - 1 - i] *= i / fall;
  return out;
}

const WOOD = [[1, 0.8, 0.5], [3.93, 0.26, 0.16], [9.2, 0.09, 0.06]] as const;
const BLOCK = [[1, 0.8, 0.16], [2.41, 0.4, 0.09], [4.7, 0.16, 0.05]] as const;
const ENAMEL = [[1, 0.34, 1.1], [2.76, 0.22, 0.8], [5.4, 0.13, 0.45], [8.93, 0.05, 0.25]] as const;
const TINE = [[1, 0.8, 1.7], [2.0, 0.2, 1.0], [3.01, 0.07, 0.6], [5.42, 0.07, 0.22], [8.6, 0.03, 0.09]] as const;

/** Draw a sound one moment at a time, and let it begin and end at nothing. */
function drawn(rate: number, seconds: number, at: (t: number, i: number) => number): Float32Array<ArrayBuffer> {
  const n = Math.floor(rate * seconds);
  const out = new Float32Array(n);
  const edge = Math.max(1, Math.floor(rate * 0.002));
  for (let i = 0; i < n; i++) out[i] = at(i / rate, i) * Math.min(1, i / edge, (n - 1 - i) / edge);
  return out;
}

/** A tone whose height is told moment by moment. */
function sung(rate: number, seconds: number, f: (t: number) => number, loud: (t: number) => number, wave: (phase: number) => number = Math.sin): Float32Array<ArrayBuffer> {
  let phase = 0;
  return drawn(rate, seconds, (t) => {
    phase += (2 * Math.PI * f(t)) / rate;
    return wave(phase) * loud(t);
  });
}

/** Noise through a filter that moves: cloth, paper, snow, a brush. */
function breath(rate: number, seconds: number, seed: number, dull: (t: number) => number, loud: (t: number) => number): Float32Array<ArrayBuffer> {
  const src = pink(Math.floor(rate * seconds) + 1, seed);
  let low = 0;
  return drawn(rate, seconds, (t, i) => {
    low += (src[i] - low) * clamp((2 * Math.PI * dull(t)) / rate, 0.001, 1);
    return low * loud(t);
  });
}

const hump = (t: number, a: number, b: number) => (t <= a || t >= b ? 0 : Math.sin(((t - a) / (b - a)) * Math.PI));

/**
 * What the small things sound like when they are touched: how it is made, and
 * how loud it is in the room. `pitch` chooses among a few of the same family.
 */
export const TOUCHES: Partial<Record<Knock, { level: number; make: (rate: number, pitch: number) => Float32Array<ArrayBuffer> }>> = {
  bell: { level: 0.22, make: (rate) => struck(rate, 2093, [[1, 0.5, 1.5], [2.01, 0.24, 0.9], [3.02, 0.12, 0.5], [5.35, 0.08, 0.2]], 0.04) },
  glass: { level: 0.2, make: (rate, p) => struck(rate, 1660 + 420 * p, [[1, 0.5, 0.42], [2.32, 0.3, 0.26], [4.25, 0.14, 0.12]], 0.05) },
  /** Two notes a third apart, and a little steam. */
  whistle: {
    level: 0.12,
    make: (rate) => {
      const steam = pink(Math.floor(rate * 0.75), 71);
      let a = 0;
      let b = 0;
      return drawn(rate, 0.72, (t, i) => {
        const k = Math.min(1, hump(t, 0, 0.24) * 2.2) + Math.min(1, hump(t, 0.3, 0.72) * 2.2);
        const bend = 1 - 0.05 * Math.exp(-(t % 0.3) * 40);
        a += (2 * Math.PI * 784 * bend) / rate;
        b += (2 * Math.PI * 988 * bend) / rate;
        return k * (0.32 * Math.sin(a) + 0.28 * Math.sin(b) + 0.06 * Math.sin(2 * a) + 0.5 * steam[i]);
      });
    },
  },
  /** The smaller the animal, the higher. */
  squeak: {
    level: 0.12,
    make: (rate, p) => {
      const f = [3300, 3900, 3000, 1150, 2300][p] ?? 3300;
      return sung(rate, 0.26, (t) => f * (1 + 0.22 * hump(t, 0, 0.1) + 0.14 * hump(t, 0.13, 0.26)), (t) => 0.5 * (hump(t, 0, 0.1) + 0.8 * hump(t, 0.13, 0.26)));
    },
  },
  /** Wood on wood: it sticks and lets go, some eighty times a second. */
  creak: {
    level: 0.32,
    make: (rate, p) => {
      const slow = p ? 0.78 : 1;
      let phase = 0;
      let ring = 0;
      let was = 0;
      return drawn(rate, 0.62, (t) => {
        const f = slow * (64 + 46 * hump(t, 0, 0.62) + 9 * Math.sin(t * 61));
        const before = Math.floor(phase);
        phase += f / rate;
        const slip = Math.floor(phase) !== before ? 1 : 0;
        // each slip rings a board: two poles, about 720 Hz
        const w = (2 * Math.PI * 720 * slow) / rate;
        const r = Math.exp(-1 / (rate * 0.0034));
        const y = slip + 2 * r * Math.cos(w) * ring - r * r * was;
        was = ring;
        ring = y;
        return y * 0.17 * hump(t, 0, 0.62);
      });
    },
  },
  crack: { level: 0.55, make: (rate) => crackle(Math.floor(rate * 0.5), rate, 77).map((x, i, a) => x * Math.min(1, i / 60, (a.length - 1 - i) / 400)) },
  /** Snow, wool: a thud with no edge to it. */
  soft: { level: 0.7, make: (rate, p) => breath(rate, 0.2, 41 + p, (t) => (p ? 900 : 420) * Math.exp(-t * 14) + 90, (t) => 2.4 * Math.exp(-t * 20)) },
  /** Somebody jumps in: a slap, a hollow, and what falls back. The second is somebody leaving. */
  splash: {
    level: 0.8,
    make: (rate, p) => {
      const slap = breath(rate, 0.9, 53 + p, (t) => 700 + 2600 * Math.exp(-t * 9) + 900 * hump(t, 0.16, 0.7), (t) => 1.5 * Math.exp(-t * 16) * (p ? 0.5 : 1) + 0.75 * hump(t, 0.08, 0.86) * Math.exp(-t * 2.4));
      let a = 0;
      return drawn(rate, 0.9, (t, i) => {
        a += (2 * Math.PI * (p ? 210 + 420 * Math.min(1, t / 0.12) : 150 + 190 * hump(t, 0.02, 0.2))) / rate;
        return slap[i] + 0.55 * Math.sin(a) * hump(t, 0.015, p ? 0.14 : 0.2);
      });
    },
  },
  cloth: { level: 0.7, make: (rate) => breath(rate, 0.5, 17, (t) => 500 + 900 * hump(t, 0, 0.18) + 600 * hump(t, 0.2, 0.42), (t) => 1.4 * (hump(t, 0, 0.17) + 0.7 * hump(t, 0.19, 0.4))) },
  paper: { level: 0.5, make: (rate) => breath(rate, 0.7, 23, (t) => 2600 + 3400 * hump(t, 0, 0.5), (t) => 1.1 * hump(t, 0, 0.7) * (0.8 + 0.2 * Math.sin(t * 90))) },
  brush: { level: 0.5, make: (rate) => breath(rate, 0.8, 29, () => 5200, (t) => 0.8 * Math.pow(Math.abs(Math.sin(t * Math.PI * 5)), 2) * hump(t, -0.2, 0.8)) },
  gull: {
    level: 0.13,
    make: (rate) => {
      const cry = (t: number, a: number, b: number) => hump(t, a, b);
      const k = (t: number) => cry(t, 0, 0.34) + 0.9 * cry(t, 0.4, 0.62) + 0.8 * cry(t, 0.67, 0.86);
      return sung(rate, 0.88, (t) => 900 + 820 * k(t), (t) => 0.34 * Math.sqrt(k(t)), (x) => Math.sin(x) + 0.55 * Math.sin(2 * x) + 0.3 * Math.sin(3 * x));
    },
  },
  /** One of the old ones: square, and proud of it. */
  blip: { level: 0.07, make: (rate, p) => sung(rate, 0.17, (t) => (t < 0.06 ? 523 : 784) * (p ? 0.5 : 1), (t) => 0.6 * (1 - t / 0.17), (x) => (Math.sin(x) >= 0 ? 1 : -1)) },
  /** Off, on, and the big one. */
  click: { level: 0.46, make: (rate, p) => struck(rate, [840, 1080, 300][p] ?? 840, p === 2 ? [[1, 0.8, 0.14], [2.7, 0.3, 0.05], [0.42, 0.5, 0.2]] : [[1, 0.5, 0.035], [2.9, 0.35, 0.02]], 0.3) },
};

/** A room's echo: noise that dies away, duller as it goes. */
function echo(ctx: Ctx, seconds: number, bright: number): AudioBuffer {
  const rate = ctx.sampleRate;
  const n = Math.floor(rate * seconds);
  const buf = ctx.createBuffer(2, n, rate);
  for (let c = 0; c < 2; c++) {
    const src = pink(n, 991 + c * 77);
    const out = buf.getChannelData(c);
    let low = 0;
    for (let i = 0; i < n; i++) {
      const t = i / n;
      const k = clamp(bright * (1 - t) + 0.02, 0.01, 1);
      low += (src[i] - low) * k;
      out[i] = low * Math.pow(1 - t, 2.2) * Math.exp(-4.2 * t) * Math.min(1, i / (rate * 0.002));
    }
  }
  return buf;
}

/** Play something once into a buffer, away from the speakers. */
async function bake(rate: number, seconds: number, channels: number, build: (ctx: OfflineAudioContext) => void): Promise<AudioBuffer> {
  const ctx = new OfflineAudioContext(channels, Math.ceil(seconds * rate), rate);
  build(ctx);
  return ctx.startRendering();
}

/** Lay the end over the beginning, so the loop has no seam. */
function seamless(ctx: Ctx, buf: AudioBuffer, overlap: number): AudioBuffer {
  const o = Math.floor(overlap * buf.sampleRate);
  const n = buf.length - o;
  const out = ctx.createBuffer(buf.numberOfChannels, n, buf.sampleRate);
  for (let c = 0; c < buf.numberOfChannels; c++) {
    const src = buf.getChannelData(c);
    const dst = out.getChannelData(c);
    dst.set(src.subarray(0, n));
    for (let i = 0; i < o; i++) {
      const t = (i / o) * (Math.PI / 2);
      dst[i] = src[i] * Math.sin(t) + src[n + i] * Math.cos(t);
    }
  }
  return out;
}

/** Two ears hear nearly, not quite, the same weather. */
function stereoNoise(ctx: Ctx, seconds: number, seed: number): AudioBuffer {
  const n = Math.floor(seconds * ctx.sampleRate);
  const buf = ctx.createBuffer(2, n, ctx.sampleRate);
  const l = pink(n, seed);
  const r = pink(n, seed * 31 + 7);
  for (let i = 0; i < n; i++) r[i] = l[i] * 0.42 + r[i] * 0.91;
  buf.copyToChannel(l, 0);
  buf.copyToChannel(r, 1);
  return buf;
}

const filter = (ctx: Ctx, type: BiquadFilterType, f: number, q = 0.7, gain = 0): BiquadFilterNode => {
  const n = ctx.createBiquadFilter();
  n.type = type;
  n.frequency.value = f;
  n.Q.value = q;
  n.gain.value = gain;
  return n;
};
const level = (ctx: Ctx, g: number): GainNode => {
  const n = ctx.createGain();
  n.gain.value = g;
  return n;
};
/** a, b, c, d in a row; returns the last. */
function chain(...nodes: AudioNode[]): AudioNode {
  for (let i = 1; i < nodes.length; i++) nodes[i - 1].connect(nodes[i]);
  return nodes[nodes.length - 1];
}
/** Something that wanders slowly around a value. */
function wander(ctx: Ctx, param: AudioParam, around: number, by: number, seconds: number, hz: number, phase: number): void {
  const n = Math.ceil(seconds * 16);
  const curve = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const t = (i / 16) * hz * Math.PI * 2 + phase;
    curve[i] = around + by * ((Math.sin(t) + 0.6 * Math.sin(t * 1.618 + phase * 3) + 0.4 * Math.sin(t * 2.71 + phase * 5)) / 2);
  }
  param.setValueCurveAtTime(curve, 0, seconds);
}

// ------------------------------------------------------------- the loops

/*
 * Every layer has a noise of its own. Two filters on the same noise cancel
 * each other where they meet, and as they wander that sounds like a jet
 * engine, not like water.
 */
function layer(ctx: OfflineAudioContext, seconds: number, seed: number, ...rest: AudioNode[]): void {
  const src = ctx.createBufferSource();
  src.buffer = stereoNoise(ctx, seconds, seed);
  chain(src, ...rest, ctx.destination);
  src.start();
}

/** Wind in a winter forest: a low push, a moan that rises and falls, a thin whistle. */
export const makeWind = (rate: number): Promise<AudioBuffer> =>
  bake(rate, 21, 2, (ctx) => {
    const T = 21;
    const low = filter(ctx, "bandpass", 240, 0.8);
    const lowGain = level(ctx, 0);
    layer(ctx, T, 20231, low, filter(ctx, "highpass", 60), lowGain);
    wander(ctx, low.frequency, 230, 90, T, 0.19, 0.3);
    wander(ctx, lowGain.gain, 0.8, 0.45, T, 0.36, 1.1);
    const moan = filter(ctx, "bandpass", 540, 6);
    const moanGain = level(ctx, 0);
    layer(ctx, T, 881, moan, filter(ctx, "lowpass", 1500), moanGain);
    wander(ctx, moan.frequency, 520, 210, T, 0.15, 2.4);
    wander(ctx, moanGain.gain, 0.85, 0.75, T, 0.27, 4.0);
    const thin = filter(ctx, "bandpass", 1180, 19);
    const thinGain = level(ctx, 0);
    layer(ctx, T, 5519, thin, thinGain);
    wander(ctx, thin.frequency, 1180, 260, T, 0.12, 0.9);
    wander(ctx, thinGain.gain, 0.34, 0.34, T, 0.21, 5.1);
  });

/** The wave: a deep body, the face running up, the lip hissing down. */
export const makeSea = (rate: number): Promise<AudioBuffer> =>
  bake(rate, 19, 2, (ctx) => {
    const T = 19;
    const body = level(ctx, 0);
    layer(ctx, T, 4711, filter(ctx, "lowpass", 240, 0.5), filter(ctx, "highpass", 55, 0.6), body);
    wander(ctx, body.gain, 0.62, 0.34, T, 0.31, 0.4);
    const face = level(ctx, 0);
    const tone = filter(ctx, "bandpass", 700, 0.5);
    layer(ctx, T, 1213, tone, face);
    wander(ctx, face.gain, 0.66, 0.4, T, 0.47, 1.9);
    wander(ctx, tone.frequency, 780, 330, T, 0.29, 3.1);
    const lip = level(ctx, 0);
    layer(ctx, T, 90210, filter(ctx, "highpass", 1900, 0.5), filter(ctx, "lowpass", 7800, 0.5), lip);
    wander(ctx, lip.gain, 0.72, 0.52, T, 0.61, 2.2);
    // the hollow of the tube sings a little
    const tube = level(ctx, 0);
    const hum = filter(ctx, "bandpass", 340, 6);
    layer(ctx, T, 337, hum, tube);
    wander(ctx, tube.gain, 0.6, 0.42, T, 0.37, 0.9);
    wander(ctx, hum.frequency, 330, 90, T, 0.23, 5.2);
  });

/** The stove: breath and crackle. */
export const makeFire = (rate: number): Promise<AudioBuffer> =>
  bake(rate, 13, 2, (ctx) => {
    const T = 13;
    const n = Math.floor(T * rate);
    const cracks = ctx.createBuffer(2, n, rate);
    const a = crackle(n, rate, 1234);
    const b = crackle(n, rate, 9871);
    const l = cracks.getChannelData(0);
    const r = cracks.getChannelData(1);
    for (let i = 0; i < n; i++) {
      l[i] = a[i] * 0.8 + b[i] * 0.34;
      r[i] = a[i] * 0.34 + b[i] * 0.8;
    }
    const src = ctx.createBufferSource();
    src.buffer = cracks;
    chain(src, filter(ctx, "highpass", 520), filter(ctx, "lowpass", 7600), level(ctx, 1.25), ctx.destination);
    src.start();
    const breath = level(ctx, 0);
    layer(ctx, T, 515, filter(ctx, "lowpass", 280, 0.6), filter(ctx, "highpass", 80), breath);
    wander(ctx, breath.gain, 0.17, 0.13, T, 1.9, 0.2);
  });

/** A music box on a small old radio. It never needed the high notes. */
export const makeRadio = (): Promise<AudioBuffer> => {
  const rate = 22050;
  const { strokes, length } = tune();
  const T = length + 7; // a breath before it starts over
  return bake(rate, T, 1, (ctx) => {
    // struck by hand into one long strip: a node for every note is slow
    const strip = ctx.createBuffer(1, Math.ceil(T * rate), rate);
    const out = strip.getChannelData(0);
    const notes = new Map<number, Float32Array>();
    for (const s of strokes) {
      let note = notes.get(s.pitch);
      if (!note) {
        const f = hertz(s.pitch);
        const long = clamp(1.25 * Math.sqrt(330 / f), 0.5, 1.7);
        note = struck(rate, f, TINE.map(([r, g, d]) => [r, g, d * long] as const), 0.05);
        notes.set(s.pitch, note);
      }
      const from = Math.round(s.at * rate);
      const g = s.force * 0.21;
      for (let i = 0; i < note.length && from + i < out.length; i++) out[from + i] += note[i] * g;
    }
    const src = ctx.createBufferSource();
    src.buffer = strip;
    const wow = ctx.createDelay(0.1);
    wow.delayTime.value = 0.02;
    wander(ctx, wow.delayTime, 0.02, 0.0009, T, 0.55, 1.3);
    const warm = ctx.createWaveShaper();
    warm.curve = Float32Array.from({ length: 257 }, (_, i) => Math.tanh(((i - 128) / 128) * 1.7) / Math.tanh(1.7));
    chain(src, wow, filter(ctx, "highpass", 240, 0.8), filter(ctx, "peaking", 1100, 0.9, 5), filter(ctx, "lowpass", 3100, 0.8), warm, ctx.destination);
    src.start();
    layer(ctx, T, 88, filter(ctx, "bandpass", 1900, 0.5), level(ctx, 0.01));
  });
};

/** The cellar: a hum, and old games talking to themselves behind glass. */
export const makeCellar = (rate: number): Promise<AudioBuffer> =>
  bake(rate, 16, 2, (ctx) => {
    for (const [f, g] of [[50, 0.012], [100, 0.013], [150, 0.006], [300, 0.002]] as const) {
      const o = ctx.createOscillator();
      o.frequency.value = f;
      chain(o, level(ctx, g), ctx.destination);
      o.start();
    }
    const songs: readonly (readonly [at: number, step: number, pan: number, notes: readonly number[]])[] = [
      [0.8, 0.11, 0.1, [62, 65, 69, 74, 69, 65, 62, 65, 69, 74, 77, 74]],
      [5.1, 0.16, 0.5, [57, 57, 60, 57, 62, 60, 57, 55]],
      [8.7, 0.09, 0.75, [74, 77, 81, 86, 81, 86]],
      [11.9, 0.2, -0.15, [50, 53, 57, 60, 58, 57]],
    ];
    const box = filter(ctx, "lowpass", 1250, 0.9);
    chain(box, filter(ctx, "highpass", 260), ctx.destination);
    for (const [at, step, pan, notes] of songs)
      notes.forEach((m, i) => {
        const o = ctx.createOscillator();
        o.type = "square";
        o.frequency.value = hertz(m);
        const g = ctx.createGain();
        const t = at + i * step;
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(0.05, t + 0.004);
        g.gain.exponentialRampToValueAtTime(0.0006, t + step * 1.5);
        g.gain.setValueAtTime(0, t + step * 1.5 + 0.01);
        const p = ctx.createStereoPanner();
        p.pan.value = pan;
        chain(o, g, p, box);
        o.start(t);
        o.stop(t + step * 1.6);
      });
  });

// -------------------------------------------------------------- the mixer

type Room = { gain: GainNode; wall: BiquadFilterNode; pan: StereoPannerNode; loud: number; dull: number };

/**
 * Put the whole mix together in any audio context. The live one plays it;
 * the tests run it in an offline one and measure.
 */
export async function buildMix(ctx: Ctx, to: AudioNode) {
  const rate = ctx.sampleRate;
  // one after the other: each keeps a processor busy, and the house is being drawn meanwhile
  const wind = await makeWind(rate);
  const sea = await makeSea(rate);
  const fire = await makeFire(rate);
  const radio = await makeRadio();
  const cellar = await makeCellar(rate);
  const loops: AudioBufferSourceNode[] = [];
  const play = (buf: AudioBuffer, at = 0): AudioBufferSourceNode => {
    const s = ctx.createBufferSource();
    s.buffer = buf;
    s.loop = true;
    s.start(0, at);
    loops.push(s);
    return s;
  };
  const room = (loud: number, dull: number): Room => {
    const r: Room = { gain: level(ctx, 0), wall: filter(ctx, "lowpass", dull, 0.4), pan: ctx.createStereoPanner(), loud, dull };
    chain(r.wall, r.gain, r.pan, to);
    return r;
  };

  // outside: the wind, and what whistles in it
  const windSrc = play(seamless(ctx, wind, 2));
  const windTone = filter(ctx, "lowpass", 700, 0.5);
  const windGain = level(ctx, 0);
  chain(windSrc, windTone, windGain, to);

  const surf = room(0.36, 330);
  play(seamless(ctx, sea, 1.5)).connect(surf.wall);

  const workshop = room(0.62, 520);
  const roomEcho = ctx.createConvolver();
  roomEcho.buffer = echo(ctx, 0.42, 0.55);
  chain(roomEcho, level(ctx, 0.5), workshop.wall);
  const fireSrc = play(seamless(ctx, fire, 0.8));
  chain(fireSrc, level(ctx, 0.85), workshop.wall);
  chain(fireSrc, level(ctx, 0.5), roomEcho);
  const radioSrc = play(radio, 0);
  chain(radioSrc, level(ctx, 0.42), workshop.wall);
  chain(radioSrc, level(ctx, 0.55), roomEcho);

  const attic = room(0.5, 700);
  const tarp = level(ctx, 0);
  chain(windSrc, filter(ctx, "bandpass", 210, 1.1), tarp, attic.wall);

  const down = room(1.1, 260);
  const vault = ctx.createConvolver();
  vault.buffer = echo(ctx, 1.9, 0.34);
  chain(vault, level(ctx, 0.9), down.wall);
  const cellarSrc = play(seamless(ctx, cellar, 0.2));
  chain(cellarSrc, down.wall);
  chain(cellarSrc, level(ctx, 0.5), vault);

  // what a hand does is heard where the hand is
  const hand = level(ctx, 0.5);
  hand.connect(to);
  const handEcho = ctx.createConvolver();
  handEcho.buffer = echo(ctx, 0.9, 0.4);
  chain(hand, handEcho, level(ctx, 0.4), to);

  const kept = new Map<string, AudioBuffer>();
  const sample = (key: string, make: () => Float32Array<ArrayBuffer>): AudioBuffer => {
    let b = kept.get(key);
    if (!b) {
      const data = make();
      b = ctx.createBuffer(1, data.length, rate);
      b.copyToChannel(data, 0);
      kept.set(key, b);
    }
    return b;
  };
  let flutter = 0;

  return {
    hear(e: Ears, now: number, quick = 0.18): void {
      const knob = (p: AudioParam, v: number, slow = quick) => p.setTargetAtTime(v, now, slow);
      const near = Math.max(e.surf, e.workshop, e.cellar, e.attic * 0.35);
      const g = clamp(e.gust, 0, 1);
      const open = 1 - near * 0.8;
      knob(windGain.gain, (0.28 + 0.5 * g) * open, 0.35);
      knob(windTone.frequency, 620 + 1500 * g, 0.5);
      const set = (r: Room, k: number, more = 1) => {
        const c = clamp(k, 0, 1);
        knob(r.gain.gain, r.loud * mix(0.13, 1, c * c * 0.4 + c * 0.6) * more);
        // the wall opens by octaves, not by hertz
        knob(r.wall.frequency, r.dull * Math.pow(15000 / r.dull, c));
        knob(r.pan.pan, clamp(e.side, -1, 1) * 0.5);
      };
      set(surf, Math.max(e.surf, e.into), clamp(e.sea, 0, 1) * (1 + e.into * 0.9));
      set(workshop, e.workshop);
      set(down, e.cellar);
      set(attic, e.attic);
      flutter += 1;
      const flap = g > 0.12 ? 0.55 + 0.45 * Math.sin(flutter * 2.3) * Math.sin(flutter * 0.71) : 0.2;
      knob(tarp.gain, (0.12 + 1.5 * g) * flap, 0.05);
    },

    /** `pitch` chooses among a few; `force` 0..1; `side` -1..1. */
    knock(what: Knock, pitch: number, force: number, side: number, now: number): void {
      const p = ctx.createStereoPanner();
      p.pan.value = clamp(side, -1, 1) * 0.7;
      const g = level(ctx, clamp(force, 0.03, 1));
      const src = ctx.createBufferSource();
      const small = TOUCHES[what];
      if (small) {
        src.buffer = sample(what + pitch, () => small.make(rate, pitch));
        g.gain.value *= small.level;
        chain(src, g, p, hand);
      } else if (what === "letter") {
        const f = hertz(CHIME[Math.abs(Math.round(pitch)) % CHIME.length]);
        src.buffer = sample(`letter${pitch}`, () => struck(rate, f, WOOD.map(([r, l, d]) => [r, l, d * clamp(Math.sqrt(400 / f), 0.6, 1.6)] as const), 0.1));
        g.gain.value *= 0.62;
        chain(src, g, p, hand);
      } else if (what === "lamp" || what === "metal") {
        const f = what === "lamp" ? 1480 + 170 * pitch : 760;
        src.buffer = sample(`${what}${pitch}`, () => struck(rate, f, ENAMEL, 0.03));
        g.gain.value *= 0.16;
        chain(src, g, p, hand);
      } else if (what === "wood") {
        src.buffer = sample(`wood${pitch}`, () => struck(rate, 190 + 60 * pitch, BLOCK, 0.16));
        g.gain.value *= 0.5;
        chain(src, g, p, hand);
      } else if (what === "drip") {
        src.buffer = sample(`drip${pitch}`, () => {
          const n = Math.floor(rate * 0.09);
          const out = new Float32Array(n);
          let ph = 0;
          for (let i = 0; i < n; i++) {
            const t = i / rate;
            ph += (2 * Math.PI * (1 - 0.18 * pitch) * (880 + 900 * Math.min(1, t / 0.035))) / rate;
            out[i] = Math.sin(ph) * Math.exp(-t / 0.016) * Math.min(1, t / 0.0012) * 0.7;
          }
          return out;
        });
        g.gain.value *= 0.3;
        // down in the cellar it is heard through the floor, and from the vault
        chain(src, g, p, pitch ? hand : down.wall);
        if (!pitch) g.connect(vault);
      } else if (what === "bird") {
        src.buffer = sample("bird", () => {
          const n = Math.floor(rate * 0.36);
          const out = new Float32Array(n);
          let ph = 0;
          for (let i = 0; i < n; i++) {
            const t = i / rate;
            const k = t < 0.13 ? t / 0.13 : (t - 0.17) / 0.17;
            if (k < 0 || k > 1) continue;
            const f = t < 0.13 ? 3100 + 1500 * Math.sin(k * Math.PI * 0.8) : 4200 - 1300 * k + 160 * Math.sin(t * 2 * Math.PI * 38);
            ph += (2 * Math.PI * f) / rate;
            out[i] = Math.sin(ph) * Math.pow(Math.sin(k * Math.PI), 1.4) * 0.5;
          }
          return out;
        });
        g.gain.value *= 0.24;
        chain(src, g, p, hand);
      } else {
        // the cat: a purr is breath, cut up 25 times a second
        src.buffer = sample("cat", () => {
          const n = Math.floor(rate * 2.1);
          const out = pink(n, 303);
          for (let i = 0; i < n; i++) {
            const t = i / rate;
            const beat = Math.pow(0.5 + 0.5 * Math.sin(t * 2 * Math.PI * (24 + 1.5 * Math.sin(t * 3))), 3);
            const breath = Math.pow(Math.sin(clamp(t / 2.1, 0, 1) * Math.PI), 0.7) * (0.65 + 0.35 * Math.sin(t * 5.2));
            out[i] *= beat * breath * 2.2;
          }
          return out;
        });
        chain(src, filter(ctx, "lowpass", 420, 0.6), g, p, hand);
      }
      src.start(now);
    },

    stop(): void {
      for (const s of loops) s.stop();
    },
  };
}

/**
 * The live one, for the page. `ctx` was made and started inside the press that
 * asked for it. It can still be asleep: the visitor came back from a game with
 * the sound on, or a phone call cut it off. Then the next press wakes it.
 */
export function createSound(ctx: AudioContext) {
  const wake = () => {
    if (on && !dead && !document.hidden && ctx.state !== "running") ctx.resume().catch(() => {});
  };
  // whoever presses the key wants to hear it, also with the phone's ringer off
  const session = (navigator as { audioSession?: { type: string } }).audioSession;
  const ringer = () => {
    if (session) session.type = on && !dead ? "playback" : "auto";
  };
  const master = ctx.createGain();
  master.gain.value = 0;
  const limit = ctx.createDynamicsCompressor();
  limit.threshold.value = -16;
  limit.knee.value = 12;
  limit.ratio.value = 4;
  limit.attack.value = 0.006;
  limit.release.value = 0.22;
  chain(master, limit, ctx.destination);
  let mixer: Awaited<ReturnType<typeof buildMix>> | null = null;
  let on = true;
  let dead = false;
  const loudness = () => {
    const v = on && !document.hidden && mixer ? 0.6 : 0;
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(v, ctx.currentTime, v ? 0.5 : 0.12);
  };
  buildMix(ctx, master).then((m) => {
    if (dead) return;
    mixer = m;
    loudness();
  }, console.error);
  const seen = () => {
    loudness();
    if (document.hidden) window.setTimeout(() => document.hidden && ctx.state === "running" && void ctx.suspend(), 600);
    else wake();
  };
  const presses = ["pointerdown", "touchend", "keydown"] as const;
  document.addEventListener("visibilitychange", seen);
  for (const p of presses) document.addEventListener(p, wake, { passive: true, capture: true });
  ringer();
  wake();
  const lastKnock = new Map<string, number>();

  return {
    set(next: boolean): void {
      on = next;
      ringer();
      wake();
      loudness();
      if (!on) window.setTimeout(() => !on && !dead && void ctx.suspend(), 900);
    },
    hear(e: Ears): void {
      if (on) mixer?.hear(e, ctx.currentTime);
    },
    knock(what: Knock, pitch: number, force: number, side: number): void {
      if (!on || !mixer) return;
      const key = what + pitch;
      const now = ctx.currentTime;
      if (now - (lastKnock.get(key) ?? -1) < 0.09) return;
      lastKnock.set(key, now);
      mixer.knock(what, pitch, force, side, now);
    },
    destroy(): void {
      if (dead) return;
      dead = true;
      ringer();
      document.removeEventListener("visibilitychange", seen);
      for (const p of presses) document.removeEventListener(p, wake, { capture: true });
      master.gain.setTargetAtTime(0, ctx.currentTime, 0.08);
      window.setTimeout(() => {
        mixer?.stop();
        void ctx.close();
      }, 350);
    },
  };
}

export type Sound = ReturnType<typeof createSound>;
