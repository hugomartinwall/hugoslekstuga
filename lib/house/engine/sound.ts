/**
 * The sound of the house. Off until somebody switches it on.
 *
 * There are no recordings: leaves, sea, fire, the radio and the hum of the old
 * machines are made once, when the sound is switched on, and then played as
 * loops. The garden is heard first, and the rooms join in as they are ready.
 * The evening outside is in evening.ts, and a blackbird sings in it as it comes
 * to its mind. The mix follows the camera. A room heard through its wall is dull
 * and quiet; the one you stand in is close and clear.
 *
 * `hear()` is called often: it turns the knobs, and it lets the blackbird sing.
 * `knock()` is what a hand does: the letters are a wooden chime, the lamps ring
 * a little.
 */

import { blackbird, bumble, crickets, HALF_RATE, trickle, type Line } from "./evening";
import { clamp, mix } from "./motion";
import { BLOCK, crackle, crumbs, ENAMEL, follow, pink, struck, TINE, WOOD } from "./raw";
import { TOUCHES, type Knock } from "./touches";
import { CHIME, hertz, tune } from "./tune";

export type { Knock } from "./touches";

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
  /** A bumblebee on the wing: how near, 0..1, and on which side. */
  bee: number;
  beeSide: number;
};

type Ctx = BaseAudioContext;

// -------------------------------------------------------------- the workbench

/**
 * Noise for everybody: one stretch of it, round and round, for two ears that hear
 * nearly, not quite, the same. Each layer begins somewhere else in it. Two filters
 * on the same noise cancel each other where they meet, and as they wander that
 * sounds like a jet engine, not like water.
 */
const WEATHER = 11;
function weather(rate: number): AudioBuffer {
  const n = Math.floor(rate * WEATHER);
  const soft = Math.floor(rate / 4);
  const l = pink(n + soft, 20231);
  const r = pink(n + soft, 627168);
  for (let i = 0; i < r.length; i++) r[i] = l[i] * 0.42 + r[i] * 0.91;
  const buf = new OfflineAudioContext(2, 1, rate).createBuffer(2, n, rate);
  [l, r].forEach((a, c) => {
    layOver(a, n, soft);
    buf.copyToChannel(a.subarray(0, n), c);
  });
  return buf;
}

/** Lay what comes after n over the beginning, so that a loop of n has no seam. */
function layOver(a: Float32Array, n: number, soft: number): void {
  for (let i = 0; i < soft; i++) {
    const t = (i / soft) * (Math.PI / 2);
    a[i] = a[i] * Math.sin(t) + a[n + i] * Math.cos(t);
  }
}

/**
 * A room's echo: noise that dies away, duller as it goes. `bright` is where it
 * begins, in hertz. To answer like a room is the one thing here that costs a phone
 * something for as long as it goes on, so a loop has its room worked into it, and
 * only what nobody knows beforehand is answered while it is heard.
 */
function echo(ctx: Ctx, air: AudioBuffer, seconds: number, bright: number): AudioBuffer {
  const rate = ctx.sampleRate;
  const n = Math.floor(rate * seconds);
  const buf = ctx.createBuffer(2, n, rate);
  for (let c = 0; c < 2; c++) {
    const src = air.getChannelData(c);
    const out = buf.getChannelData(c);
    let low = 0;
    let k = 0;
    let loud = 0;
    for (let i = 0; i < n; i++) {
      if (i % 32 === 0) {
        const t = i / n;
        k = follow(bright * (1 - t) + 150, rate);
        loud = Math.pow(1 - t, 2.2) * Math.exp(-4.2 * t) * Math.min(1, i / (rate * 0.002));
      }
      low += (src[i] - low) * k;
      out[i] = low * loud;
    }
  }
  return buf;
}

/** Somewhere that answers, and how loud. It can be told later with what echo. */
function answer(ctx: Ctx, loud: number, to: AudioNode, as: AudioBuffer | null = null): ConvolverNode {
  const n = ctx.createConvolver();
  n.buffer = as;
  chain(n, level(ctx, loud), to);
  return n;
}

/** Play something once into a buffer, away from the speakers. */
async function bake(rate: number, seconds: number, channels: number, build: (ctx: OfflineAudioContext) => void): Promise<AudioBuffer> {
  const ctx = new OfflineAudioContext(channels, Math.ceil(seconds * rate), rate);
  build(ctx);
  return ctx.startRendering();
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
/** Something that wanders slowly around a value. Whoever is `late` does the same, so many seconds after. */
function wander(ctx: Ctx, param: AudioParam, around: number, by: number, seconds: number, hz: number, phase: number, late = 0): void {
  const n = Math.ceil(seconds * 16);
  const curve = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const t = (i / 16 - late) * hz * Math.PI * 2 + phase;
    curve[i] = around + by * ((Math.sin(t) + 0.6 * Math.sin(t * 1.618 + phase * 3) + 0.4 * Math.sin(t * 2.71 + phase * 5)) / 2);
  }
  param.setValueCurveAtTime(curve, 0, seconds);
}

// ------------------------------------------------------------- the loops

/** Noise, from its own place in the weather, through whatever it is given. */
function layer(ctx: OfflineAudioContext, air: AudioBuffer, from: number, to: AudioNode, ...through: AudioNode[]): void {
  const src = ctx.createBufferSource();
  src.buffer = air;
  src.loop = true;
  chain(src, ...through, to);
  src.start(0, from);
}

/** How a small room of boards answers, and a cellar of stone. */
const WORKSHOP = [0.42, 6100] as const;
const VAULT = [1.9, 3200] as const;

/** Leaves in a light wind: it comes, goes through all of them, and has gone. */
const makeLeaves = (rate: number, air: AudioBuffer): Promise<AudioBuffer> =>
  bake(rate, 21, 2, (ctx) => {
    const T = 21;
    // a low push that one hardly hears
    const low = filter(ctx, "bandpass", 240, 0.8);
    const lowGain = level(ctx, 0);
    layer(ctx, air, 0.4, ctx.destination, low, filter(ctx, "highpass", 60), lowGain);
    wander(ctx, low.frequency, 230, 90, T, 0.19, 0.3);
    wander(ctx, lowGain.gain, 0.24, 0.17, T, 0.36, 1.1);
    // the grass
    const grass = level(ctx, 0);
    layer(ctx, air, 9.3, ctx.destination, filter(ctx, "highpass", 4800, 0.4), filter(ctx, "lowpass", 11000, 0.4), grass);
    wander(ctx, grass.gain, 0.22, 0.19, T, 0.43, 5.1);
    // two trees: it is in the left one first, and in the other when it has come so far
    const dry = ctx.createBuffer(1, HALF_RATE * 7, HALF_RATE);
    dry.copyToChannel(crumbs(dry.length, HALF_RATE, 8117, 190, 0.005), 0);
    for (const [side, late, from] of [[-0.7, 0, 3.1], [0.7, 1.3, 6.7]] as const) {
      const pan = ctx.createStereoPanner();
      pan.pan.value = side;
      pan.connect(ctx.destination);
      const crown = filter(ctx, "bandpass", 2400, 0.55);
      const crownGain = level(ctx, 0);
      layer(ctx, air, from, pan, crown, filter(ctx, "highpass", 700), crownGain);
      wander(ctx, crown.frequency, 2400, 800, T, 0.17, 2.4, late);
      wander(ctx, crownGain.gain, 0.5, 0.42, T, 0.25, 4.0, late);
      // and the single leaves in it, which touch each other
      const leafGain = level(ctx, 0);
      layer(ctx, dry, from / 2, pan, filter(ctx, "bandpass", 3900, 0.6), filter(ctx, "highpass", 1400), leafGain);
      wander(ctx, leafGain.gain, 0.13, 0.12, T, 0.25, 4.0, late);
    }
  });

/** The wave: a deep body, the face running up, the lip hissing down. */
const makeSea = (rate: number, air: AudioBuffer): Promise<AudioBuffer> =>
  bake(rate, 19, 2, (ctx) => {
    const T = 19;
    const body = level(ctx, 0);
    layer(ctx, air, 1.9, ctx.destination, filter(ctx, "lowpass", 240, 0.5), filter(ctx, "highpass", 55, 0.6), body);
    wander(ctx, body.gain, 0.62, 0.34, T, 0.31, 0.4);
    const face = level(ctx, 0);
    const tone = filter(ctx, "bandpass", 700, 0.5);
    layer(ctx, air, 4.6, ctx.destination, tone, face);
    wander(ctx, face.gain, 0.66, 0.4, T, 0.47, 1.9);
    wander(ctx, tone.frequency, 780, 330, T, 0.29, 3.1);
    const lip = level(ctx, 0);
    layer(ctx, air, 7.2, ctx.destination, filter(ctx, "highpass", 1900, 0.5), filter(ctx, "lowpass", 7800, 0.5), lip);
    wander(ctx, lip.gain, 0.72, 0.52, T, 0.61, 2.2);
    // the hollow of the tube sings a little
    const tube = level(ctx, 0);
    const hum = filter(ctx, "bandpass", 340, 6);
    layer(ctx, air, 9.9, ctx.destination, hum, tube);
    wander(ctx, tube.gain, 0.6, 0.42, T, 0.37, 0.9);
    wander(ctx, hum.frequency, 330, 90, T, 0.23, 5.2);
  });

/** The stove: breath and crackle, and the workshop about it. */
const makeFire = (air: AudioBuffer): Promise<AudioBuffer> =>
  bake(HALF_RATE, 13, 2, (ctx) => {
    const T = 13;
    const n = T * HALF_RATE;
    const cracks = ctx.createBuffer(2, n, HALF_RATE);
    const a = crackle(n, HALF_RATE, 1234);
    const b = crackle(n, HALF_RATE, 9871);
    const l = cracks.getChannelData(0);
    const r = cracks.getChannelData(1);
    for (let i = 0; i < n; i++) {
      l[i] = a[i] * 0.8 + b[i] * 0.34;
      r[i] = a[i] * 0.34 + b[i] * 0.8;
    }
    const src = ctx.createBufferSource();
    src.buffer = cracks;
    const fire = level(ctx, 0.85);
    fire.connect(ctx.destination);
    fire.connect(answer(ctx, 0.3, ctx.destination, echo(ctx, air, ...WORKSHOP)));
    chain(src, filter(ctx, "highpass", 520), filter(ctx, "lowpass", 7600), level(ctx, 1.25), fire);
    src.start();
    const breath = level(ctx, 0);
    layer(ctx, air, 5.5, fire, filter(ctx, "lowpass", 280, 0.6), filter(ctx, "highpass", 80), breath);
    wander(ctx, breath.gain, 0.17, 0.13, T, 1.9, 0.2);
  });

/** A music box on a small old radio, in the same room. It never needed the high notes. */
const makeRadio = (air: AudioBuffer): Promise<AudioBuffer> => {
  const rate = HALF_RATE;
  const { strokes, length } = tune();
  const T = length + 7; // a breath before it starts over
  return bake(rate, T, 2, (ctx) => {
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
    const radio = level(ctx, 0.42);
    radio.connect(ctx.destination);
    radio.connect(answer(ctx, 0.65, ctx.destination, echo(ctx, air, ...WORKSHOP)));
    chain(src, wow, filter(ctx, "highpass", 240, 0.8), filter(ctx, "peaking", 1100, 0.9, 5), filter(ctx, "lowpass", 3100, 0.8), warm, radio);
    src.start();
    layer(ctx, air, 2.7, radio, filter(ctx, "bandpass", 1900, 0.5), level(ctx, 0.01));
  });
};

/** The cellar: a hum, fans that blow, and old games talking to themselves behind glass. */
const makeCellar = (air: AudioBuffer): Promise<AudioBuffer> =>
  bake(HALF_RATE, 16, 2, (ctx) => {
    for (const [f, g] of [[50, 0.012], [100, 0.013], [150, 0.006], [300, 0.002]] as const) {
      const o = ctx.createOscillator();
      o.frequency.value = f;
      chain(o, level(ctx, g), ctx.destination);
      o.start();
    }
    // a phone cannot play the hum, and this it can
    layer(ctx, air, 8.3, ctx.destination, filter(ctx, "bandpass", 640, 0.7), level(ctx, 0.07));
    const songs: readonly (readonly [at: number, step: number, pan: number, notes: readonly number[]])[] = [
      [0.8, 0.11, 0.1, [62, 65, 69, 74, 69, 65, 62, 65, 69, 74, 77, 74]],
      [5.1, 0.16, 0.5, [57, 57, 60, 57, 62, 60, 57, 55]],
      [8.7, 0.09, 0.75, [74, 77, 81, 86, 81, 86]],
      [11.9, 0.2, -0.15, [50, 53, 57, 60, 58, 57]],
    ];
    // the games are in the vault. The hum is not: an echo makes a steady tone louder in one ear than in the other
    const box = filter(ctx, "lowpass", 1250, 0.9);
    const glass = filter(ctx, "highpass", 260);
    chain(box, glass, ctx.destination);
    glass.connect(answer(ctx, 0.45, ctx.destination, echo(ctx, air, ...VAULT)));
    for (const [at, step, pan, notes] of songs)
      notes.forEach((m, i) => {
        const o = ctx.createOscillator();
        o.type = "square";
        o.frequency.value = hertz(m);
        const g = ctx.createGain();
        const t = at + i * step;
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(0.085, t + 0.004);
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

/** What is of metal here, in hertz and how long it rings: a sheet, a lantern, a key in the grass, a weight on a string. */
const METAL: readonly (readonly [number, number])[] = [[760, 1], [1130, 0.7], [2480, 0.3], [1690, 0.9]];

type Room = { gain: GainNode; wall: BiquadFilterNode; pan: StereoPannerNode; loud: number; dull: number };
export type Mix = {
  hear(e: Ears, now: number, quick?: number): void;
  /** `pitch` chooses among a few; `force` 0..1; `side` -1..1. */
  knock(what: Knock, pitch: number, force: number, side: number, now: number): void;
  stop(): void;
};

/**
 * Put the whole mix together in any audio context. The live one plays it;
 * an offline one can be measured. `begin` is told as soon as there is something
 * to hear, which is long before the last of it is made.
 */
export async function buildMix(ctx: Ctx, to: AudioNode, begin?: (m: Mix) => void): Promise<Mix> {
  const rate = ctx.sampleRate;
  const loops: AudioBufferSourceNode[] = [];
  let over = false;
  /** Round and round from now on. It comes up slowly, because others are playing already. The last seconds of it can be laid over the first. */
  const play = (buf: AudioBuffer, soft = 0): { src: AudioBufferSourceNode; out: GainNode } => {
    const o = Math.floor(soft * buf.sampleRate);
    const n = buf.length - o;
    for (let c = 0; c < buf.numberOfChannels && o; c++) layOver(buf.getChannelData(c), n, o);
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.loop = true;
    src.loopEnd = n / buf.sampleRate;
    const out = level(ctx, 0);
    out.gain.setTargetAtTime(1, ctx.currentTime, 0.4);
    src.connect(out);
    src.start();
    loops.push(src);
    return { src, out };
  };
  /** What was worked out number by number. */
  const buffer = (at: number, ...sides: Float32Array<ArrayBuffer>[]): AudioBuffer => {
    const b = ctx.createBuffer(sides.length, sides[0].length, at);
    sides.forEach((a, i) => b.copyToChannel(a, i));
    return b;
  };
  const room = (loud: number, dull: number): Room => {
    const r: Room = { gain: level(ctx, 0), wall: filter(ctx, "lowpass", dull, 0.4), pan: ctx.createStereoPanner(), loud, dull };
    chain(r.wall, r.gain, r.pan, to);
    return r;
  };

  // outside: everything the evening has, heard through whatever is open
  const open = filter(ctx, "lowpass", 16000, 0.4);
  const outside = level(ctx, 0);
  chain(open, outside, to);
  const distance = answer(ctx, 0.8, open);
  /** A place in the garden: on which side, how far away, and what the air leaves of the high notes. */
  const somewhere = (side: number, away: number, dull = 20000): AudioNode => {
    const p = ctx.createStereoPanner();
    p.pan.value = side;
    const far = filter(ctx, "lowpass", dull, 0.5);
    far.connect(p);
    chain(p, level(ctx, 1 - away), open);
    chain(p, level(ctx, away), distance);
    return far;
  };
  const leavesTone = filter(ctx, "lowpass", 5000, 0.5);
  const leavesGain = level(ctx, 0);
  chain(leavesTone, leavesGain, open);
  const saws = level(ctx, 0.17);
  saws.connect(open);
  const stream = level(ctx, 0);
  const streamSide = ctx.createStereoPanner();
  streamSide.pan.value = 0.45;
  chain(stream, streamSide, open);
  const bee = level(ctx, 0);
  const beeSide = ctx.createStereoPanner();
  const beeTone = filter(ctx, "lowpass", 2400, 0.5);
  chain(beeTone, bee, beeSide, open);
  let beeSrc: AudioBufferSourceNode | null = null;

  const surf = room(0.36, 330);
  const workshop = room(0.62, 520);
  const attic = room(0.5, 700);
  const tarpaulin = filter(ctx, "bandpass", 210, 1.1);
  const tarp = level(ctx, 0);
  chain(tarpaulin, tarp, attic.wall);
  const down = room(1.1, 260);
  const vault = answer(ctx, 0.9, down.wall);

  // what a hand does is heard where the hand is
  const hand = level(ctx, 0.5);
  hand.connect(to);
  const walls = level(ctx, 0);
  walls.connect(to);
  const handEcho = answer(ctx, 1, walls);
  hand.connect(handEcho);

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

  // who sings, and when: one in the apple tree, and one further off who has heard it
  const flute = ctx.createPeriodicWave(new Float32Array(3), new Float32Array([0, 1, 0.06]), { disableNormalization: true });
  const [one, other] = [blackbird(Math.random), blackbird(Math.random)];
  const [appleTree, farTree, farm, neighbour] = [somewhere(-0.5, 0.5, 7000), somewhere(0.75, 0.9, 3200), somewhere(-0.8, 0.85), somewhere(0.6, 0.87)];
  const tree = { next: 2.5, answer: Infinity, far: 30 };
  const whistle = (line: Line, loud: number, cents: number, where: AudioNode, now: number): number => {
    const o = ctx.createOscillator();
    o.setPeriodicWave(flute);
    o.detune.value = cents;
    o.frequency.setValueCurveAtTime(line.hertz, now, line.seconds);
    const breath = ctx.createGain();
    breath.gain.setValueCurveAtTime(line.loud, now, line.seconds);
    chain(o, breath, level(ctx, loud), where);
    o.start(now);
    o.stop(now + line.seconds);
    return now + line.seconds;
  };
  const once = (buf: AudioBuffer, loud: number, speed: number, where: AudioNode, now: number): void => {
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.playbackRate.value = speed;
    chain(src, level(ctx, loud), where);
    src.start(now);
  };
  const sing = (now: number): void => {
    if (now > tree.next) {
      const end = whistle(one(), 0.17, 0, appleTree, now + 0.05);
      tree.next = end + 2.6 + 5.5 * Math.random();
      tree.answer = Math.random() < 0.5 ? end + 0.5 + Math.random() : Infinity;
    }
    if (now > tree.answer) {
      whistle(other(), 0.11, 100, farTree, now + 0.05);
      tree.answer = Infinity;
    }
    if (now > tree.far) {
      // far away somebody lets the screen door slam, or a cow shakes her head
      tree.far = now + 40 + 50 * Math.random();
      if (Math.random() < 0.5) {
        const clonk = sample("clonk1", () => TOUCHES.clonk!.make(rate, 1));
        for (const at of [0, 0.44, 1.02]) once(clonk, 0.12, 0.92 + 0.05 * Math.random(), farm, now + at);
      } else {
        once(sample("creak1", () => TOUCHES.creak!.make(rate, 1)), 0.07, 1.5, neighbour, now);
        const slam = sample("slam", () => struck(rate, 128, BLOCK, 0.2));
        once(slam, 0.22, 1, neighbour, now + 0.7);
        once(slam, 0.1, 1.03, neighbour, now + 0.86);
      }
    }
  };

  const desk: Mix = {
    hear(e: Ears, now: number, quick = 0.18): void {
      const knob = (p: AudioParam, v: number, slow = quick) => p.setTargetAtTime(v, now, slow);
      // every room is a little there when one looks at the house from the garden. That is not indoors yet
      const inside = (k: number) => clamp((k - 0.25) / 0.75, 0, 1);
      const near = inside(Math.max(e.surf, e.workshop, e.cellar, e.attic * 0.4));
      const deep = inside(e.cellar);
      const g = clamp(e.gust, 0, 1);
      // indoors the evening is what comes in through an open window, and in the cellar hardly that
      knob(outside.gain, (1 - 0.72 * near) * (1 - 0.7 * deep), 0.35);
      knob(open.frequency, 16000 * Math.pow(2200 / 16000, near) * Math.pow(600 / 2200, deep), 0.35);
      // and a knock in the garden has no walls to come back from
      knob(walls.gain, 0.1 + 0.3 * near, 0.35);
      knob(leavesGain.gain, 0.08 + 0.3 * g, 0.5);
      knob(leavesTone.frequency, 4200 + 7000 * g, 0.6);
      knob(stream.gain, 0.65 * clamp(e.sea, 0, 1), 0.6);
      knob(bee.gain, 0.32 * e.bee * e.bee, 0.09);
      knob(beeSide.pan, clamp(e.beeSide, -1, 1) * 0.85, 0.09);
      if (beeSrc) knob(beeSrc.playbackRate, 0.95 + 0.08 * e.bee, 0.12);
      if (deep < 0.9) sing(now);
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
      knob(tarp.gain, (0.3 + 3.2 * g) * flap, 0.05);
    },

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
        const [f, long] = what === "lamp" ? [1480 + 170 * pitch, 1] : (METAL[pitch] ?? METAL[0]);
        src.buffer = sample(`${what}${pitch}`, () => struck(rate, f, ENAMEL.map(([r, l, d]) => [r, l, d * long] as const), 0.03));
        g.gain.value *= what === "lamp" ? 0.16 : 0.22;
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
        chain(src, filter(ctx, "lowpass", 650, 0.6), g, p, hand);
      }
      src.start(now);
    },

    stop(): void {
      over = true;
      for (const s of loops) s.stop();
    },
  };

  // What there is to hear, one thing after the other: each keeps a processor busy
  // for a while, the house is being drawn meanwhile, and the picture moves in between.
  const air = weather(rate);
  const makers: readonly (readonly [make: () => AudioBuffer | Promise<AudioBuffer>, plug: (b: AudioBuffer) => void])[] = [
    [() => echo(ctx, air, 1.5, 4200), (b) => (distance.buffer = b)],
    [() => buffer(HALF_RATE, ...crickets()), (b) => {
      play(b).out.connect(saws);
      begin?.(desk);
    }],
    [() => makeLeaves(rate, air), (b) => play(b, 2).out.connect(leavesTone)],
    [() => echo(ctx, air, 0.9, 3900), (b) => {
      handEcho.buffer = b;
      play(air).out.connect(tarpaulin);
    }],
    [() => buffer(HALF_RATE, trickle()), (b) => play(b).out.connect(stream)],
    [() => buffer(HALF_RATE, bumble()), (b) => {
      const wings = play(b);
      wings.out.connect(beeTone);
      beeSrc = wings.src;
    }],
    [() => makeSea(rate, air), (b) => play(b, 1.5).out.connect(surf.wall)],
    [() => makeFire(air), (b) => play(b, 0.8).out.connect(workshop.wall)],
    [() => makeRadio(air), (b) => play(b).out.connect(workshop.wall)],
    [() => echo(ctx, air, ...VAULT), (b) => (vault.buffer = b)],
    [() => makeCellar(air), (b) => play(b, 0.2).out.connect(down.wall)],
  ];
  for (const [make, plug] of makers) {
    await new Promise((done) => setTimeout(done));
    if (over) break;
    const made = await make();
    if (over) break; // somebody left in the meantime
    plug(made);
  }
  return desk;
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
  let mixer: Mix | null = null;
  let on = true;
  let dead = false;
  const loudness = () => {
    const v = on && !document.hidden && mixer ? 0.6 : 0;
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(v, ctx.currentTime, v ? 0.5 : 0.12);
  };
  buildMix(ctx, master, (m) => {
    if (dead) return m.stop();
    mixer = m;
    loudness();
  }).catch(console.error);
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
