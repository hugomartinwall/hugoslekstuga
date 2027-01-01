import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { createAround } from "../../lib/dyning/audio/around";
import { createAshore, makeNearby, type Walls } from "../../lib/dyning/audio/ashore";
import { createAudio, type AudioOptions, type Cue } from "../../lib/dyning/audio/audio";
import { createPhrase, phraseStep, TRICK_SIZE, type RideSound } from "../../lib/dyning/audio/cues";
import { CLICK, STRIPS } from "../../lib/dyning/audio/cuts";
import { CEILING, ceilingCurve, createGraph, LEVELS } from "../../lib/dyning/audio/graph";
import type { Speaker } from "../../lib/dyning/audio/ground";
import { createEar, lipBrightness, lipLoudness, makeHearing, nightOf, section, type Hearing } from "../../lib/dyning/audio/hear";
import { ASHORE, createLibrary, fileOf, lateness, mostFor, ORDER, ROOM, ROOM_LOW, SHAPE, sizeOf, type RecordName } from "../../lib/dyning/audio/library";
import { coinStep, type Luck } from "../../lib/dyning/audio/luck";
import { createComposer, STEP_S, type Mood, type Note } from "../../lib/dyning/audio/music";
import { createPeople, speech, voiceOf } from "../../lib/dyning/audio/people";
import { createPlaces, makeFarSurf, makeShore, SOUND } from "../../lib/dyning/audio/places";
import { createErrant } from "../../lib/dyning/audio/errant";
import { createRadio } from "../../lib/dyning/audio/radio";
import { CALLS, LOOPS } from "../../lib/dyning/audio/recordings";
import { ALLOWED, CHORDS, FIVE, five, HOME } from "../../lib/dyning/audio/scale";
import * as textures from "../../lib/dyning/audio/textures";
import { notesOf, programOf, STATIONS } from "../../lib/dyning/audio/tunes";
import { createSounds } from "../../lib/dyning/audio/sounds";
import { createVoices, MAX_VOICES, type Bus, type TapeName, type Voices } from "../../lib/dyning/audio/voices";
import { BREAKS } from "../../lib/dyning/content/breaks";
import { SOLIDS } from "../../lib/dyning/content/places";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import { createSea } from "../../lib/dyning/sea/sea";
import { createGameState } from "../../lib/dyning/sim/game-state";
import type { Frame, LifeEvent, LooseBoard, RideEvent, RideResult, TrickName, WalkEvent, WalkPose, V3 } from "../../lib/dyning/types";
import { FABRICS, noLand, type Spot, type SpotKind } from "../../lib/dyning/land/format";
import { aboard, makeWalkPose } from "../../lib/dyning/sim/afoot";

/**
 * The sound, against a stand-in AudioContext that is as strict as a real
 * one where a real one throws: a ramp to zero or below, a value that is
 * not a number, a source started twice, an echo handed in at the wrong
 * rate. It is stricter in one thing: once the sound runs, no standing
 * parameter may be set outright, only eased, because a jump is a click.
 *
 * What the player hears is decided before WebAudio is asked for anything
 * (hear.ts, cues.ts, music.ts, places.ts), so most of this reads numbers.
 * How it sounds was judged on renders, not here.
 */

// ── A stand-in for the browser's sound ───────────────────────────────

class FakeParam {
  /** Every call: what, to what, when. */
  readonly calls: [how: string, v: number, t: number][] = [];
  private v: number;
  /** Made before the sound ran: may be eased from then on, not set. */
  private readonly standing: boolean;
  constructor(
    private readonly ctx: FakeContext,
    v: number,
  ) {
    this.v = v;
    this.standing = !ctx.sealed;
  }
  get value() {
    return this.v;
  }
  set value(v: number) {
    if (!Number.isFinite(v)) throw new TypeError(`value: not a finite number (${v})`);
    if (this.standing && this.ctx.sealed) throw new Error("a standing parameter was set, not eased");
    this.v = v;
  }
  private note(how: string, v: number, t: number) {
    if (!Number.isFinite(v) || !Number.isFinite(t)) throw new TypeError(`${how}: not a finite number (${v}, ${t})`);
    if (t < 0) throw new RangeError(`${how}: a time before zero`);
    if (this.standing && this.ctx.sealed && how !== "target") throw new Error(`a standing parameter was ${how}, not eased`);
    this.v = v;
    this.calls.push([how, v, t]);
    return this;
  }
  setValueAtTime(v: number, t: number) {
    return this.note("set", v, t);
  }
  linearRampToValueAtTime(v: number, t: number) {
    return this.note("line", v, t);
  }
  exponentialRampToValueAtTime(v: number, t: number) {
    if (v <= 0) throw new RangeError("exponentialRamp: the value must be above zero");
    return this.note("curve", v, t);
  }
  setTargetAtTime(v: number, t: number, tau: number) {
    if (!(tau > 0)) throw new RangeError("setTargetAtTime: the time constant must be above zero");
    return this.note("target", v, t);
  }
}

class FakeNode {
  readonly to = new Set<FakeNode | FakeParam>();
  constructor(
    readonly ctx: FakeContext,
    readonly kind: string,
  ) {
    if (ctx.state === "closed") throw new Error("a node made on a closed context");
    ctx.nodes.push(this);
  }
  connect(n: FakeNode | FakeParam) {
    if (this.ctx.state === "closed") throw new Error("connect on a closed context");
    this.to.add(n);
    return n;
  }
  disconnect() {
    this.to.clear();
  }
}

class FakeSource extends FakeNode {
  type = "sine";
  buffer: FakeBuffer | null = null;
  loop = false;
  readonly frequency = new FakeParam(this.ctx, 440);
  readonly playbackRate = new FakeParam(this.ctx, 1);
  onended: (() => void) | null = null;
  from = -1;
  /** Where in its buffer it begins. */
  offset = 0;
  until = Infinity;
  setPeriodicWave() {}
  start(t = 0, offset = 0) {
    if (this.from >= 0) throw new Error("started twice");
    if (t < 0 || offset < 0 || !Number.isFinite(t) || !Number.isFinite(offset)) throw new RangeError("start: a bad time");
    this.from = Math.max(t, this.ctx.currentTime);
    this.offset = offset;
    this.ctx.sources.push(this);
  }
  stop(t = 0) {
    if (this.from < 0) throw new Error("stopped before it started");
    if (t < 0 || !Number.isFinite(t)) throw new RangeError("stop: a bad time");
    this.until = t;
  }
}

type FakeBuffer = { length: number; duration: number; sampleRate: number; numberOfChannels: number; getChannelData(i: number): Float32Array };

class FakeContext {
  state: "suspended" | "running" | "closed";
  currentTime = 1;
  readonly sampleRate = 48000;
  /** Set once the standing sound is up. */
  sealed = false;
  readonly nodes: FakeNode[] = [];
  readonly sources: FakeSource[] = [];
  readonly destination: FakeNode;
  resumes = 0;
  constructor(state: "suspended" | "running") {
    this.state = state;
    this.destination = new FakeNode(this, "destination");
  }
  private param(v = 0) {
    return new FakeParam(this, v);
  }
  createGain() {
    return Object.assign(new FakeNode(this, "gain"), { gain: this.param(1) });
  }
  createOscillator() {
    return new FakeSource(this, "oscillator");
  }
  createBufferSource() {
    return new FakeSource(this, "bufferSource");
  }
  createBiquadFilter() {
    return Object.assign(new FakeNode(this, "filter"), { type: "lowpass", frequency: this.param(350), Q: this.param(1), gain: this.param() });
  }
  createStereoPanner() {
    return Object.assign(new FakeNode(this, "panner"), { pan: this.param() });
  }
  createWaveShaper() {
    return Object.assign(new FakeNode(this, "shaper"), { curve: null as Float32Array | null });
  }
  createDynamicsCompressor() {
    return Object.assign(new FakeNode(this, "compressor"), {
      threshold: this.param(-24),
      knee: this.param(30),
      ratio: this.param(12),
      attack: this.param(0.003),
      release: this.param(0.25),
    });
  }
  createConvolver() {
    const { sampleRate } = this;
    let held: FakeBuffer | null = null;
    return Object.assign(new FakeNode(this, "convolver"), {
      normalize: true,
      get buffer() {
        return held;
      },
      set buffer(b: FakeBuffer | null) {
        if (b && b.sampleRate !== sampleRate) throw new Error("an echo at another rate than the context's");
        held = b;
      },
    });
  }
  createPeriodicWave(real: Float32Array, imag: Float32Array) {
    if (real.length !== imag.length || real.length < 2) throw new RangeError("a bad wave");
    return {};
  }
  createBuffer(channels: number, length: number, sampleRate: number): FakeBuffer {
    if (length < 1 || sampleRate < 8000 || sampleRate > 96000) throw new RangeError("a bad buffer");
    const data = Array.from({ length: channels }, () => new Float32Array(length));
    return { length, duration: length / sampleRate, sampleRate, numberOfChannels: channels, getChannelData: (i) => data[i] };
  }
  resume() {
    this.resumes++;
    if (this.state !== "closed") this.state = "running";
    return Promise.resolve();
  }
  suspend() {
    if (this.state !== "closed") this.state = "suspended";
    return Promise.resolve();
  }
  close() {
    this.state = "closed";
    return Promise.resolve();
  }
  /** Let time pass, and every voice that is over by then end. */
  pass(s: number) {
    this.currentTime += s;
    for (const v of this.sources) {
      if (v.until > this.currentTime || !v.onended) continue;
      const end = v.onended;
      v.onended = null;
      end();
    }
  }
  /** What a sound goes through on its way out. */
  reaches(from: FakeNode, to: FakeNode): boolean {
    const seen = new Set<FakeNode>([from]);
    const next = [from];
    while (next.length > 0) {
      for (const n of next.pop()!.to) {
        if (!(n instanceof FakeNode) || seen.has(n)) continue;
        if (n === to) return true;
        seen.add(n);
        next.push(n);
      }
    }
    return false;
  }
}

/** The struck things and the loops of one made sound are 200 ms of arithmetic: `full` rigs have them all, the rest only what a press needs. */
function rig(o: { state?: "suspended" | "running"; full?: boolean } & Partial<AudioOptions> = {}) {
  const { state = "running", full = false, ...opts } = o;
  const contexts: FakeContext[] = [];
  const timers = new Map<number, () => void>();
  const wrong: unknown[] = [];
  let nextId = 1;
  const audio = createAudio({
    make: () => {
      const c = new FakeContext(state);
      contexts.push(c);
      return c as unknown as AudioContext;
    },
    every: (fn) => {
      timers.set(nextId, fn);
      return nextId++;
    },
    stop: (id) => timers.delete(id),
    budget: full ? Infinity : 0,
    seed: 5,
    report: (e) => wrong.push(e),
    // The recordings are on their way for ever, unless a test brings them.
    load: () => new Promise(() => {}),
    ...opts,
  });
  const tick = () => timers.forEach((fn) => fn());
  if (full) tick();
  return {
    audio,
    contexts,
    timers,
    wrong,
    tick,
    /** In sound, and everything standing is standing. */
    begin() {
      audio.unlock();
      // An echo is handed over a tick at a time.
      if (full) for (let i = 0; i < 3; i++) tick();
      const c = contexts[0];
      c.sealed = true;
      return c;
    },
  };
}

// ── A frame of the game ──────────────────────────────────────────────

const RIDE: RideResult = { break: "mormor", score: 7, seconds: 12, height: 9, topSpeed: 18, barrel: 0, metres: 150, tricks: [], made: true, best: [] };

type Change = { rider?: Partial<Frame["rider"]>; pose?: Partial<Frame["rider"]["pose"]>; wave?: Partial<Frame["wave"]>; camera?: Partial<Frame["camera"]> } & Partial<Pick<Frame, "time" | "dt" | "day" | "events">>;
function frame(o: Change = {}): Frame {
  return {
    time: o.time ?? 100,
    dt: o.dt ?? 1 / 60,
    day: o.day ?? 0.5,
    rider: {
      pos: [0, 0, 0],
      vel: [0, 0, 0],
      forward: [0, 0, -1],
      up: [0, 1, 0],
      rest: [0, 0],
      jet: 0,
      spray: 0,
      spraySide: 1,
      ...o.rider,
      pose: { mode: "ride", modeTime: 5, crouch: 0, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 0, spin: 0, grab: 0, joy: 0, shock: 0, ...o.pose },
    },
    wave: { riding: false, H: 0.3, B: -1, K: 0, sigma: 3, nx: 0, nz: -1, c: 6, lipDistance: 600, lipSize: 0, barrel: 0, ...o.wave },
    camera: { pos: [0, 3, 6], forward: [0, 0, -1], up: [0, 1, 0], fov: 60, under: 0, ...o.camera },
    ...aboard({ pos: o.rider?.pos ?? [0, 0, 0], vel: o.rider?.vel ?? [0, 0, 0], forward: [0, 0, -1], up: [0, 1, 0] }),
    events: o.events ?? [],
  };
}

/** Listen to the same moment for a while. */
function settle(o: Change, seconds = 4, world: World | null = null): Hearing {
  const ear = createEar(() => world);
  const h = makeHearing();
  for (let i = 0; i < seconds * 60; i++) ear.hear(frame({ ...o, time: (o.time ?? 100) + i / 60 }), h);
  return h;
}

/** One number of it over some seconds of the same moment, once it has settled: nothing in the sea holds still. */
function over(o: Change, key: "roar" | "roarHz" | "rush" | "rushHz" | "rushRate" | "wind", seconds = 12) {
  const ear = createEar(() => null);
  const h = makeHearing();
  const all: number[] = [];
  for (let i = 0; i < (seconds + 2) * 60; i++) {
    ear.hear(frame({ ...o, time: 100 + i / 60 }), h);
    if (i >= 120) all.push(h[key]);
  }
  const mean = all.reduce((a, b) => a + b, 0) / all.length;
  all.sort((a, b) => a - b);
  return { mean, low: all[Math.floor(all.length * 0.05)], high: all[Math.floor(all.length * 0.95)] };
}
const dB = (ratio: number) => 20 * Math.log10(ratio);

const EVERY_CUE: Cue[] = [
  { k: "move" },
  { k: "press" },
  { k: "back" },
  { k: "open" },
  { k: "close" },
  { k: "switch", on: true },
  { k: "switch", on: false },
  { k: "deny" },
  { k: "start" },
  { k: "count", at: 0.4 },
  { k: "score", score: 9.2, best: true },
  { k: "score", score: 0 },
  { k: "whale" },
  { k: "whale", pan: -1, near: 1 },
  { k: "dolphin", pan: 1, near: 0.2 },
];

const EVERY_EVENT: RideEvent[] = [
  { k: "wave-on", break: "mormor", height: 12 },
  { k: "wave-on", break: null, height: 0 },
  ...(Object.keys(TRICK_SIZE) as TrickName[]).map((name): RideEvent => ({ k: "trick", name, points: 1, count: 1 })),
  { k: "barrel-in" },
  { k: "barrel-out", seconds: 4 },
  { k: "take-off", speed: 14 },
  { k: "land", clean: 1, airtime: 1.4 },
  { k: "land", clean: 0, airtime: 0.3 },
  { k: "splash", size: 1 },
  { k: "splash", size: 0 },
  { k: "lip-hit", size: 13 },
  { k: "fall", size: 13 },
  { k: "up" },
  ...[9.5, 6, 3, 0.4].map((score): RideEvent => ({ k: "ride-over", ride: { ...RIDE, score } })),
  { k: "ride-over", ride: { ...RIDE, made: false } },
  { k: "float", index: 4, found: 1, total: 24 },
  { k: "float", index: 4, found: 24, total: 24 },
  { k: "place", id: "grottan", name: "Grottan", first: true },
  { k: "place", id: "grottan", name: "Grottan", first: false },
];

const loops = (c: FakeContext) => c.sources.filter((s) => s.until === Infinity).length;
/** How many sound at once at the fullest moment from now on. The loops that always run are not counted, and what is laid ahead not before it begins. */
function together(c: FakeContext): number {
  const all = c.sources.filter((s) => s.until > c.currentTime && s.until < Infinity);
  const at = (t: number) => all.filter((s) => s.from <= t && s.until > t).length;
  return Math.max(at(c.currentTime), ...all.filter((s) => s.from > c.currentTime).map((s) => at(s.from)));
}

// ─────────────────────────────────────────────────────────────────────

describe("the sound starts with the first touch or key", () => {
  it("makes no context until unlock(), and nothing asked for before it is an error", () => {
    const { audio, contexts, tick } = rig();
    expect(audio.started).toBe(false);
    for (const c of EVERY_CUE) audio.play(c);
    audio.update(frame({ events: EVERY_EVENT }));
    audio.setMusic(false);
    audio.setMuted(true);
    audio.sleep();
    audio.wake();
    tick();
    expect(contexts).toHaveLength(0);
    audio.unlock();
    expect(contexts).toHaveLength(1);
    expect(audio.started).toBe(true);
  });

  it("makes one context however many touches follow, and wakes the one there is", () => {
    const { audio, contexts } = rig({ state: "suspended" });
    audio.unlock();
    audio.unlock();
    audio.unlock();
    expect(contexts).toHaveLength(1);
    expect(contexts[0].state).toBe("running");
    audio.sleep();
    expect(contexts[0].state).toBe("suspended");
    audio.wake();
    expect(contexts[0].state).toBe("running");
  });

  it("does not lose the sound of the press that started it", async () => {
    const { audio, contexts } = rig({ state: "suspended" });
    audio.unlock();
    const c = contexts[0];
    // Safari and Chrome both start a context asleep and wake it a moment later.
    c.state = "suspended";
    const before = c.sources.length;
    audio.unlock();
    c.state = "suspended";
    audio.play({ k: "press" });
    expect(c.sources).toHaveLength(before);
    c.state = "running";
    await Promise.resolve();
    await Promise.resolve();
    expect(c.sources.length).toBeGreaterThan(before);
  });

  it("plays on in silence where there is no sound to be had", () => {
    for (const make of [
      () => null,
      () => {
        throw new Error("no audio here");
      },
    ]) {
      const { audio } = rig({ make });
      expect(() => audio.unlock()).not.toThrow();
      expect(audio.started).toBe(false);
      expect(() => {
        audio.update(frame({ events: EVERY_EVENT }));
        EVERY_CUE.forEach((c) => audio.play(c));
        audio.dispose();
      }).not.toThrow();
    }
  });
});

describe("what happens once", () => {
  it("is heard, whatever it is, without anything a real context would refuse, and goes through the ceiling", () => {
    const r = rig({ full: true });
    r.audio.setMusic(false);
    const c = r.begin();
    const ceiling = c.nodes.find((n) => n.kind === "shaper")!;
    const each = (what: string, play: () => void) => {
      const before = c.sources.length;
      play();
      expect(r.wrong, what).toEqual([]);
      expect(c.sources.length, what).toBeGreaterThan(before);
      for (const s of c.sources.slice(before)) {
        expect(c.reaches(s, ceiling), what).toBe(true);
        expect(s.until, `${what} ends`).toBeLessThan(c.currentTime + 12);
      }
      c.pass(12);
    };
    let t = 100;
    for (const e of EVERY_EVENT) each(e.k, () => r.audio.update(frame({ time: (t += 0.1), events: [e] })));
    for (const q of EVERY_CUE) each(q.k, () => r.audio.play(q));
    // The only way out is through the ceiling.
    for (const n of c.nodes) if (n.to.has(c.destination)) expect(n).toBe(ceiling);
  });

  it("keeps to a cap of voices however much happens at once", () => {
    const r = rig({ full: true });
    const c = r.begin();
    const standing = c.sources.length;
    for (let i = 0; i < 40; i++) {
      r.audio.update(frame({ time: 100 + i / 60, events: EVERY_EVENT }));
      EVERY_CUE.forEach((q) => r.audio.play(q));
    }
    r.tick();
    expect(together(c)).toBeLessThanOrEqual(MAX_VOICES);
    // Those that wait for their turn are counted too, only not against the ones that sound.
    expect(c.sources.length - standing).toBeLessThanOrEqual(2 * MAX_VOICES);
    expect(r.wrong).toEqual([]);
    // They end, and there is room again.
    c.pass(30);
    const before = c.sources.length;
    r.audio.play({ k: "press" });
    expect(c.sources.length).toBe(before + 1);
  });

  it("counts a score up one note at a time, however often it is told", () => {
    const r = rig();
    const c = r.begin();
    const before = c.sources.length;
    for (let i = 0; i <= 120; i++) r.audio.play({ k: "count", at: i / 120 });
    expect(c.sources.length - before).toBe(10);
    r.audio.play({ k: "count", at: Number.NaN });
    expect(r.wrong).toEqual([]);
  });
});

describe("mute", () => {
  it("fades out, plays nothing, and lets the context sleep; back on, it wakes", () => {
    const r = rig({ full: true });
    const c = r.begin();
    const volume = c.nodes.find((n) => n.kind === "gain" && [...n.to].some((m) => m instanceof FakeNode && m.kind === "shaper")) as FakeNode & { gain: FakeParam };
    expect(volume.gain.value).toBeGreaterThan(0);
    r.audio.setMuted(true);
    expect(r.audio.muted).toBe(true);
    expect(volume.gain.value).toBe(0);
    const before = c.sources.length;
    r.audio.update(frame({ events: EVERY_EVENT }));
    EVERY_CUE.forEach((q) => r.audio.play(q));
    c.pass(0.1);
    r.tick();
    expect(c.state).toBe("running");
    c.pass(0.4);
    r.tick();
    expect(c.sources).toHaveLength(before);
    expect(c.state).toBe("suspended");
    r.audio.setMuted(false);
    expect(c.state).toBe("running");
    expect(volume.gain.value).toBeGreaterThan(0);
    r.audio.play({ k: "press" });
    expect(c.sources.length).toBeGreaterThan(before);
  });

  it("asked for before the first touch, it holds after it", () => {
    const r = rig({ state: "suspended" });
    r.audio.setMuted(true);
    r.audio.unlock();
    const c = r.contexts[0];
    expect(c.resumes).toBe(0);
    r.audio.play({ k: "press" });
    expect(loops(c)).toBe(c.sources.length);
  });
});

describe("the standing sound", () => {
  it("is a few dozen nodes, and playing on makes no more of them", () => {
    const r = rig({ full: true });
    r.audio.setMusic(false);
    const c = r.begin();
    expect(c.nodes.length).toBeLessThan(75);
    const before = c.nodes.length;
    for (let i = 0; i < 600; i++) {
      c.currentTime += 1 / 60;
      const speed = 12 + 8 * Math.sin(i / 40);
      r.audio.update(
        frame({
          time: 100 + i / 60,
          // By night, so no tern flies over.
          day: 0,
          rider: { vel: [speed, 0, 0], jet: 0.5, spray: Math.abs(Math.sin(i / 25)) },
          pose: { speed },
          wave: { riding: i > 200, H: 6, B: 0.5, sigma: 1, lipDistance: 20 + 15 * Math.sin(i / 30), lipSize: 6, barrel: i > 400 ? 1 : 0 },
        }),
      );
      if (i % 3 === 0) r.tick();
    }
    expect(r.wrong).toEqual([]);
    expect(c.nodes.length).toBe(before);
  });

  it("never lets a broken frame through to the sound", () => {
    const r = rig({ full: true });
    const c = r.begin();
    for (const bad of [Number.NaN, Infinity, -Infinity, 1e30]) {
      for (let i = 0; i < 4; i++) {
        c.currentTime += 0.05;
        r.audio.update(
          frame({
            time: bad,
            dt: bad,
            day: bad,
            rider: { vel: [bad, bad, bad], forward: [bad, 0, bad], jet: bad, spray: bad },
            pose: { speed: bad, shock: bad, modeTime: bad, barrel: bad },
            wave: { H: bad, B: bad, K: bad, sigma: bad, nx: bad, nz: bad, c: bad, lipDistance: bad, lipSize: bad, barrel: bad },
            camera: { pos: [bad, bad, bad], forward: [bad, bad, bad], under: bad },
            events: [
              { k: "fall", size: bad },
              { k: "splash", size: bad },
              { k: "land", clean: bad, airtime: bad },
              { k: "wave-on", break: null, height: bad },
              { k: "float", index: 0, found: bad, total: bad },
            ],
          }),
        );
        r.tick();
      }
    }
    expect(r.wrong).toEqual([]);
    // And the next good one is heard as if nothing had been.
    c.pass(30);
    const before = c.sources.length;
    r.audio.update(frame({ events: [{ k: "splash", size: 1 }] }));
    expect(c.sources.length).toBeGreaterThan(before);
  });

  it("lays the ride down when the frames stop coming, and picks it up when they come again", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    const fast = (i: number) => frame({ time: 100 + i / 60, rider: { vel: [18, 0, 0], jet: 0.4 }, pose: { speed: 18 }, wave: { riding: true, H: 12, lipDistance: 9, lipSize: 12, barrel: 1 } });
    const most = (from: number, to: number) => {
      let v = 0;
      for (let i = from; i < to; i++) v = Math.max(v, ear.hear(fast(i), h).rush);
      return v;
    };
    const loud = most(0, 240);
    expect(h.tube).toBeGreaterThan(0.95);
    for (let i = 0; i < 60; i++) ear.rest(0.05, h);
    for (const k of ["rush", "rail", "jet", "tube", "under", "whistle"] as const) expect(h[k], k).toBeLessThan(0.01);
    expect(h.riding).toBe(false);
    expect(h.roar).toBeLessThan(0.25);
    expect(most(240, 480)).toBeGreaterThan(loud * 0.9);
  });

  it("takes a sea that stands still for a pause, also when the frames go on coming", () => {
    const r = rig({ full: true });
    r.audio.setMusic(false);
    const c = r.begin();
    const params = c.nodes.flatMap((n) => Object.values(n).filter((p): p is FakeParam => p instanceof FakeParam));
    const run = (time: (i: number) => number, events: RideEvent[] = []) => {
      for (let i = 0; i < 120; i++) {
        c.currentTime += 1 / 60;
        r.audio.update(
          frame({ time: time(i), day: 0, events, rider: { vel: [18, 0, 0], jet: 0.4, spray: 0.6 }, pose: { speed: 18 }, wave: { riding: true, H: 8, lipDistance: 9, lipSize: 8 } }),
        );
        if (i % 3 === 0) r.tick();
      }
    };
    run((i) => 100 + i / 60);
    run(() => 102);
    const from = params.map((p) => p.calls.length);
    run(() => 102);
    // Once it has settled nothing is turned up by the frame and down again by the pause.
    params.forEach((p, i) => {
      const to = p.calls.slice(from[i]).map(([, v]) => v);
      let turns = 0;
      for (let j = 2; j < to.length; j++) if ((to[j] - to[j - 1]) * (to[j - 1] - to[j - 2]) < 0) turns++;
      expect(turns).toBeLessThan(3);
    });
    expect(r.wrong).toEqual([]);
    // What happens then is heard all the same.
    const before = c.sources.length;
    r.audio.update(frame({ time: 102, events: [{ k: "place", id: "grottan", name: "Grottan", first: true }] }));
    expect(c.sources.length).toBeGreaterThan(before);
  });
});

describe("the sea, by ear", () => {
  it("roars louder and brighter the nearer and the bigger the lip", () => {
    for (const size of [2, 6, 13]) {
      const by = [4, 15, 40, 120, 400].map((d) => ({ loud: lipLoudness(size, d), bright: lipBrightness(size, d) }));
      for (let i = 1; i < by.length; i++) {
        expect(by[i].loud).toBeLessThan(by[i - 1].loud);
        expect(by[i].bright).toBeLessThan(by[i - 1].bright);
      }
    }
    for (const d of [5, 30, 150]) expect(lipLoudness(13, d)).toBeGreaterThan(1.5 * lipLoudness(4, d));
    // A lip that is not there, or nowhere near, is silent.
    expect(lipLoudness(0, 1)).toBe(0);
    expect(lipLoudness(13, Infinity)).toBeLessThan(1e-5);
  });

  it("comes down in sections: the roar swells and clears as each one lands, and never the same twice", () => {
    const wave = { riding: true, H: 5, B: -0.2, sigma: 1, lipDistance: 25, lipSize: 5 };
    const loud = over({ wave }, "roar", 30);
    expect(dB(loud.high / loud.low)).toBeGreaterThan(4);
    expect(dB(loud.high / loud.low)).toBeLessThan(14);
    const bright = over({ wave }, "roarHz", 30);
    expect(bright.high / bright.low).toBeGreaterThan(1.4);
    // Far off they run together.
    const far = over({ wave: { ...wave, riding: false, lipDistance: 400, lipSize: 12 } }, "roar", 30);
    expect(dB(far.high / far.low)).toBeLessThan(3);
    // As sections: up at once, down slowly, and unlike one another.
    const tops: number[] = [];
    let rising = 0;
    let falling = 0;
    for (let n = 10; n < 60; n += 0.01) {
      const d = section(n + 0.01) - section(n);
      if (d > 0) rising++;
      else falling++;
      if (d <= 0 && section(n) > section(n - 0.01)) tops.push(section(n));
      expect(section(n)).toBeGreaterThanOrEqual(0);
      expect(section(n)).toBeLessThanOrEqual(1);
    }
    expect(falling).toBeGreaterThan(5 * rising);
    expect(tops.length).toBeGreaterThan(25);
    expect(new Set(tops.map((v) => v.toFixed(3))).size).toBeGreaterThan(20);
  });

  it("puts the lip where the camera has it", () => {
    // Running along the wave with the lip behind and to one side; then the camera looks the other way.
    const wave = { riding: true, H: 6, B: 0.5, sigma: 1, nx: 1, nz: 0, lipDistance: 30, lipSize: 6 };
    const rider = { vel: [0, 0, -3] as [number, number, number] };
    const there = settle({ rider, wave, camera: { forward: [0, 0, -1] } });
    const back = settle({ rider, wave, camera: { forward: [0, 0, 1] } });
    expect(Math.abs(there.roarPan)).toBeGreaterThan(0.2);
    expect(back.roarPan).toBeCloseTo(-there.roarPan, 1);
  });

  it("leaves foam hissing long after the wave that made it", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    for (let i = 0; i < 60; i++) ear.hear(frame({ time: 100 + i / 60, wave: { H: 8, B: 3, sigma: 0, lipDistance: 6, lipSize: 8 } }), h);
    const foam = h.foam;
    const roar = h.roar;
    let hiss = 0;
    let crackle = 0;
    for (let i = 60; i < 300; i++) {
      ear.hear(frame({ time: 100 + i / 60 }), h);
      if (i === 150) expect(h.foam / foam).toBeGreaterThan(1.5 * (h.roar / roar));
      hiss += h.foam / 240;
      crackle += h.fizz / 240;
    }
    // The hiss goes first, single bubbles last.
    expect(crackle).toBeGreaterThan(hiss);
    expect(h.fizz).toBeGreaterThan(h.foam);
  });

  it("lets the crackle of old foam come and go", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    const all: number[] = [];
    for (let i = 0; i < 1800; i++) {
      ear.hear(frame({ time: 100 + i / 60, pose: { speed: 12 }, wave: { H: 3, B: 3, sigma: 0, lipDistance: 30, lipSize: 3 } }), h);
      if (i > 120) all.push(h.fizz);
    }
    all.sort((a, b) => a - b);
    expect(all[Math.floor(all.length * 0.9)] / all[Math.floor(all.length * 0.1)]).toBeGreaterThan(1.6);
  });
});

describe("the ride, by ear", () => {
  const at = (speed: number, o: Change = {}) => settle({ ...o, rider: { vel: [0, 0, -speed], ...o.rider }, pose: { speed, ...o.pose } });

  it("rushes louder, higher and quicker with every bit of speed", () => {
    for (const k of ["rush", "rushHz", "rushRate", "wind"] as const) {
      const by = [0, 3, 7, 12, 17, 23].map((v) => over({ rider: { vel: [0, 0, -v] }, pose: { speed: v } }, k).mean);
      for (let i = 1; i < by.length; i++) expect(by[i], k).toBeGreaterThan(by[i - 1]);
    }
    expect(at(0).rush).toBe(0);
  });

  it("growls when he leans on it and whispers when he is light", () => {
    const with_ = (pose: Change["pose"], k: "rush" | "rushHz") => over({ rider: { vel: [0, 0, -12] }, pose: { speed: 12, ...pose } }, k).mean;
    expect(dB(with_({ shock: 0.7, turn: 0.8 }, "rush") / with_({}, "rush"))).toBeGreaterThan(3);
    expect(dB(with_({}, "rush") / with_({ shock: -0.3 }, "rush"))).toBeGreaterThan(1.5);
    expect(with_({ shock: 0.7, turn: 0.8 }, "rushHz")).toBeGreaterThan(1.1 * with_({ shock: -0.3 }, "rushHz"));
  });

  it("never runs like a tap: the water comes in patches, on a wave as on a cruise", () => {
    const rush = over({ rider: { vel: [0, 0, -12] }, pose: { speed: 12 } }, "rush");
    expect(dB(rush.high / rush.low)).toBeGreaterThan(3);
  });

  it("steps back on a long cruise, and not on a long wave", () => {
    const go: Change = { rider: { vel: [0, 0, -12] }, pose: { speed: 12 } };
    const mean = (o: Change, seconds: number) => over(o, "rush", seconds).mean;
    expect(mean(go, 60)).toBeLessThan(0.8 * mean(go, 3));
    const wave: Change = { ...go, wave: { riding: true, H: 5 } };
    expect(mean(wave, 60)).toBeGreaterThan(0.9 * mean(wave, 3));
  });

  it("throws the rail's spray to the side it goes to", () => {
    const left = at(14, { rider: { spray: 1, spraySide: -1 } });
    const right = at(14, { rider: { spray: 1, spraySide: 1 } });
    expect(right.rail).toBeGreaterThan(0.3);
    expect(right.railPan).toBeGreaterThan(0.3);
    expect(left.railPan).toBeCloseTo(-right.railPan, 5);
    expect(at(14).rail).toBe(0);
  });

  it("lets the jet hum on the water, on a note of the key, and bow out for a wave", () => {
    for (const jet of [0.15, 0.4, 0.56, 1]) {
      const h = at(8, { rider: { jet } });
      expect(h.jet).toBeGreaterThan(0);
      // D, A or D: within the few hundredths of a step a motor wavers.
      const step = 12 * Math.log2(h.jetHz / 146.83);
      expect(Math.min(...[0, 7, 12].map((n) => Math.abs(step - n)))).toBeLessThan(0.06);
    }
    const wave = at(14, { rider: { jet: 0.5 }, wave: { riding: true, H: 5 } });
    expect(wave.jet).toBeLessThan(0.1 * at(14, { rider: { jet: 0.5 } }).jet);
  });

  it("slaps on a bump, and not in a long hard turn", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    let slaps = 0;
    const run = (n: number, shock: (i: number) => number) => {
      slaps = 0;
      for (let i = 0; i < n; i++) if (ear.hear(frame({ pose: { speed: 16, shock: shock(i) } }), h).slap > 0) slaps++;
      return slaps;
    };
    run(60, () => 0);
    expect(run(240, (i) => Math.min(1.2, i / 60))).toBe(0);
    run(60, () => 0);
    expect(run(120, (i) => (i % 40 < 3 ? 1.5 : 0))).toBe(3);
  });

  it("goes quiet under the board in the air, and lets the wind in", () => {
    const water = at(15);
    const air = at(15, { pose: { mode: "air" } });
    expect(air.rush).toBeLessThan(0.01);
    expect(air.wind).toBeGreaterThan(1.3 * water.wind);
  });
});

describe("the rooms", () => {
  it("shuts him in the barrel in a breath, and lets him out quicker still", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    const inside = (b: number) => ear.hear(frame({ wave: { riding: true, barrel: b }, pose: { barrel: b } }), h);
    const until = (b: number, ok: () => boolean) => {
      let n = 0;
      while (!ok() && n < 300) {
        inside(b);
        n++;
      }
      return n / 60;
    };
    const shut = until(1, () => h.tube > 0.9);
    const open = until(0, () => h.tube < 0.1);
    expect(shut).toBeGreaterThan(0.1);
    expect(shut).toBeLessThan(0.6);
    expect(open).toBeLessThan(shut);
  });

  it("lets him settle in a long one, and forgets it as soon as he is out", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    const inside = (b: number, seconds: number) => {
      for (let i = 0; i < seconds * 60; i++) ear.hear(frame({ wave: { riding: true, barrel: b }, pose: { barrel: b } }), h);
      return h.stay;
    };
    expect(inside(1, 0.5)).toBeLessThan(0.15);
    expect(inside(1, 14)).toBeGreaterThan(0.9);
    expect(inside(0, 2)).toBeLessThan(0.05);
  });

  it("puts a fallen rider under water with his head ringing, and brings him up", () => {
    const ear = createEar(() => null);
    const h = makeHearing();
    for (let i = 0; i < 40; i++) ear.hear(frame({ pose: { mode: "fall", modeTime: i / 60 } }), h);
    expect(h.under).toBeGreaterThan(0.75);
    expect(h.hush).toBeGreaterThan(0.9);
    expect(h.wind).toBeLessThan(0.05);
    for (let i = 0; i < 180; i++) ear.hear(frame(), h);
    expect(h.under).toBeLessThan(0.01);
    expect(h.hush).toBeLessThan(0.05);
  });

  it("knows a camera under water, whoever is riding", () => {
    expect(settle({ camera: { under: 1 } }).under).toBeGreaterThan(0.95);
  });
});

describe("the island, from the real map", () => {
  let world: World;
  beforeAll(async () => {
    const file = readFileSync(join(__dirname, "..", "..", "public", "dyning", "world.v1.bin"));
    world = await unpackWorld(Uint8Array.from(file).buffer);
  });

  /** The far surf at a place, ten times a second through three waves. */
  function surf(x: number, z: number, look: [number, number] = [0, -1]) {
    const places = createPlaces(world);
    const out = makeFarSurf();
    const loud: number[] = [];
    const booms: { t: number; away: number; size: number }[] = [];
    let pan = 0;
    for (let t = 500; t < 500 + 3 * world.period; t += 0.1) {
      places.surf(t, x, z, -look[1], look[0], out);
      loud.push(out.loud);
      pan += out.pan;
      if (out.boom > 0) booms.push({ t, away: out.boomAway, size: out.boom });
    }
    const by = [...loud].sort((a, b) => a - b);
    const at = (u: number) => by[Math.floor(u * (by.length - 1))];
    return { middle: at(0.5), swing: 20 * Math.log10(at(0.95) / at(0.05)), pan: pan / loud.length, booms };
  }

  it("is read a few rows at a time while he stands at the door, and is the same map", () => {
    const ear = createEar(() => world);
    let n = 0;
    while (!ear.places && n < 1000) {
      ear.prepare(0);
      n++;
    }
    expect(n).toBeGreaterThan(20);
    const whole = createPlaces(world);
    expect(ear.places?.lips).toBe(whole.lips);
    expect(ear.places?.rims).toBe(whole.rims);
    // Nobody waited for it: then the first frame reads what is left.
    const late = createEar(() => world);
    late.prepare(0);
    late.hear(frame(), makeHearing());
    expect(late.places?.lips).toBe(whole.lips);
    // And with no map there is nothing to read.
    const none = createEar(() => null);
    none.prepare(5);
    expect(none.places).toBeNull();
  });

  it("finds the lips of all four breaks by itself", () => {
    const places = createPlaces(world);
    const lips = Array.from({ length: places.lips }, (_, i) => places.lip(i));
    for (const b of BREAKS) expect(lips.some((l) => Math.hypot(l.x - b.x, l.z - b.z) < b.r), b.id).toBe(true);
    // Nothing is heard breaking on dry land, or knee high.
    for (const l of lips) expect(l.H).toBeGreaterThan(0.8);
  });

  it("breathes with every wave: loud and soft are far apart, in the lagoon as by the giant", () => {
    expect(surf(180, 60).swing).toBeGreaterThan(5);
    expect(surf(905, 800).swing).toBeGreaterThan(5);
  });

  it("is loudest where the biggest waves are, and lies where they lie", () => {
    const giant = BREAKS.find((b) => b.id === "mormor")!;
    const beside = surf(giant.x + 130, giant.z);
    const behind = surf(0, -1200);
    expect(beside.middle).toBeGreaterThan(8 * behind.middle);
    // The reef is west of here: on the left for one who looks north, on the right for one who looks south.
    expect(beside.pan).toBeLessThan(-0.4);
    expect(surf(giant.x + 130, giant.z, [0, 1]).pan).toBeCloseTo(-beside.pan, 5);
  });

  it("lets a lip be heard when its sound has had time to get there", () => {
    // One spot on the giant's reef, listened to from near by and from far off: the same blow, later.
    const first = surf(780, 700).booms.filter((b) => b.size > 9);
    const later = surf(780, 200).booms.filter((b) => b.size > 9);
    expect(first.length).toBeGreaterThan(3);
    expect(later.length).toBeGreaterThan(3);
    for (const b of later) expect(b.away / SOUND).toBeGreaterThan(1);
  });

  it("does not land thirty lips at once when the clock jumps", () => {
    const places = createPlaces(world);
    const out = makeFarSurf();
    places.surf(500, 780, 700, 1, 0, out);
    places.surf(900, 780, 700, 1, 0, out);
    expect(out.boom).toBe(0);
  });

  it("knows the crater from the open sea, and washes the beach once a wave", () => {
    const places = createPlaces(world);
    const out = makeShore();
    places.shore(0, 330, -800, out);
    expect(out.walled).toBeGreaterThan(0.5);
    places.shore(0, 900, 1200, out);
    expect(out.walled).toBe(0);
    expect(out.away).toBeGreaterThan(200);
    expect(out.wash).toBe(0);
    let ups = 0;
    let was = 0;
    let most = 0;
    for (let t = 0; t < 4 * world.period; t += 0.05) {
      places.shore(t, 0, -12, out);
      if (was < 0.15 && out.wash >= 0.15) ups++;
      was = out.wash;
      most = Math.max(most, was);
    }
    expect(most).toBeGreaterThan(0.2);
    expect(ups).toBeGreaterThanOrEqual(4);
    expect(ups).toBeLessThanOrEqual(8);
  });

  it("has birds by day and frogs and crickets by night, near the trees and not out at sea", () => {
    const beach: Change = { camera: { pos: [60, 3, 10] } };
    const day = settle({ ...beach, day: 0.5 }, 3, world);
    const night = settle({ ...beach, day: 0.98 }, 3, world);
    expect(day.birds).toBeGreaterThan(0.4);
    expect(day.frogs + day.insects).toBe(0);
    expect(night.birds).toBe(0);
    expect(night.frogs).toBeGreaterThan(0.5);
    expect(night.insects).toBeGreaterThan(0.5);
    const out = settle({ day: 0.98, camera: { pos: [900, 3, 1100] } }, 3, world);
    expect(out.frogs).toBeLessThan(0.05);
    // They sing most at sunrise.
    expect(settle({ ...beach, day: 0.3 }, 3, world).birds).toBeGreaterThan(1.2 * day.birds);
    expect([0, 0.15, 0.5, 0.7, 0.9, 1].map(nightOf)).toEqual([1, 1, 0, 0, 1, 1]);
  });

  it("follows the game itself: half a minute off the west shore, swaying", () => {
    const state = createGameState(createSea(world), SOLIDS, createStore(null), { at: "langdans" });
    const r = rig({ full: true, world });
    const c = r.begin();
    const standing = c.sources.length;
    const ear = createEar(() => world);
    const h = makeHearing();
    const roar: number[] = [];
    let playing = 0;
    for (let i = 0; i < 30 * 60; i++) {
      state.step({ steer: 0.5 * Math.sin(i / 50), lean: 0.4, crouch: i % 240 > 200 }, 1 / 60);
      const look = state.look();
      const now: Frame = {
        ...frame({ time: state.time, day: 0.7, events: state.events }),
        rider: look,
        wave: state.frameWave(),
        camera: { pos: [look.pos[0] - 6 * look.forward[0], look.pos[1] + 3, look.pos[2] - 6 * look.forward[2]], forward: look.forward, up: [0, 1, 0], fov: 60, under: look.pose.mode === "fall" ? 1 : 0 },
      };
      c.pass(1 / 60);
      r.audio.update(now);
      if (i % 3 === 0) r.tick();
      roar.push(ear.hear(now, h).roar);
      for (const [k, v] of Object.entries(h)) expect(Number.isFinite(Number(v)), k).toBe(true);
      playing = Math.max(playing, together(c));
    }
    expect(r.wrong).toEqual([]);
    expect(c.sources.length).toBeGreaterThan(standing + 20);
    expect(playing).toBeLessThanOrEqual(MAX_VOICES);
    // There is a wave there, and it is heard.
    expect(Math.max(...roar)).toBeGreaterThan(0.08);
  });

  it("is left out, and nothing else with it, while the map has not loaded", () => {
    const h = settle({ wave: { lipDistance: 10, lipSize: 6 } });
    expect(h.far).toBe(0);
    expect(h.birds).toBe(0);
    expect(h.roar).toBeGreaterThan(0.2);
  });
});

describe("the ride's phrase", () => {
  const trick = (name: TrickName, count = 1): RideEvent => ({ k: "trick", name, points: 3, count });
  const steps = (sounds: readonly RideSound[]) => sounds.flatMap((s) => (s.k === "trick" ? [s.step] : []));

  it("climbs a step with every trick, whichever they are, and starts again with every wave", () => {
    const phrase = createPhrase();
    const out: RideSound[] = [];
    const names: TrickName[] = ["drop", "snap", "cutback", "snap", "air 360"];
    expect(steps(phrase.sing([{ k: "wave-on", break: null, height: 4 }, ...names.map(trick)], out))).toEqual([0, 1, 2, 3, 4]);
    expect(steps(phrase.sing([trick("snap")], out))).toEqual([5]);
    for (const end of [
      { k: "wave-on", break: null, height: 4 },
      { k: "fall", size: 3 },
      { k: "ride-over", ride: RIDE },
    ] satisfies RideEvent[]) {
      phrase.sing([trick("snap"), trick("snap"), end], out);
      expect(steps(phrase.sing([trick("snap")], out)), end.k).toEqual([0]);
    }
  });

  it("follows him down the wave and up it in the plain turns between, softly, and more softly each time", () => {
    const phrase = createPhrase();
    const out: RideSound[] = [];
    const line: number[] = [];
    let last = 1;
    for (let i = 1; i <= 8; i++) {
      const [down, up] = phrase.sing([trick("bottom turn", i), trick("top turn", i)], out).flatMap((s) => (s.k === "trick" ? [s] : []));
      expect(up.step).toBeGreaterThan(down.step);
      expect(up.size).toBeLessThan(0.5 * TRICK_SIZE.snap);
      expect(up.size).toBeLessThan(last);
      last = up.size;
      line.push(up.step);
    }
    // It rises, but it takes its time: sixteen turns are four steps, not sixteen.
    expect(line[7] - line[0]).toBeGreaterThanOrEqual(3);
    expect(line[7] - line[0]).toBeLessThanOrEqual(4);
    // And a trick after them stands a whole step over the last one.
    const [first] = steps(phrase.sing([trick("snap")], out));
    phrase.sing([trick("bottom turn")], out);
    expect(steps(phrase.sing([trick("snap", 2)], out))).toEqual([first + 1]);
  });

  it("is made of the five notes, and never runs off the end of the piano", () => {
    const five5 = new Set<number>(FIVE);
    let last = -1;
    for (let n = 0; n < 60; n++) {
      const note = five(phraseStep(n), 74);
      expect(five5.has((((note - HOME) % 12) + 12) % 12)).toBe(true);
      expect(note).toBeLessThanOrEqual(74 + 24);
      if (n < 10) expect(note).toBeGreaterThan(last);
      last = note;
    }
  });

  it("turns metres and seconds into sizes between nothing and everything", () => {
    const out = createPhrase().sing(
      [
        { k: "wave-on", break: null, height: 13 },
        { k: "wave-on", break: null, height: 2 },
        { k: "lip-hit", size: 40 },
        { k: "fall", size: Number.NaN },
        { k: "splash", size: -3 },
        { k: "barrel-out", seconds: 99 },
      ],
      [],
    );
    const sizes = out.map((s) => ("size" in s ? s.size : -1));
    expect(sizes[0]).toBe(1);
    expect(sizes[1]).toBeLessThan(0.2);
    for (const s of sizes) {
      expect(s).toBeGreaterThanOrEqual(0);
      expect(s).toBeLessThanOrEqual(1);
    }
    expect(TRICK_SIZE["deep barrel"]).toBeGreaterThan(TRICK_SIZE.barrel);
    expect(TRICK_SIZE["air 540"]).toBeGreaterThan(TRICK_SIZE["air 180"]);
  });
});

describe("the music", () => {
  const calm: Mood = { riding: false, flow: 0, tube: 0, hush: 0, night: 0 };
  const play = (mood: Mood, steps: number, seed = 3, before?: (c: ReturnType<typeof createComposer>, i: number) => void) => {
    const c = createComposer(textures.seeded(seed));
    const all: { step: number; note: Note }[] = [];
    for (let i = 0; i < steps; i++) {
      before?.(c, i);
      for (const note of c.step(mood, [])) all.push({ step: i, note });
    }
    return all;
  };
  const pitches = (n: Note): number[] => (n.v === "hold" ? [...n.notes] : n.v === "brush" ? [] : [n.midi]);
  const struck = <T extends { note: Note }>(all: T[]): T[] => all.filter(({ note }) => note.v !== "hold" && note.v !== "brush");

  it("keeps the swell's own time", async () => {
    const file = readFileSync(join(__dirname, "..", "..", "public", "dyning", "world.v1.bin"));
    const { period } = await unpackWorld(Uint8Array.from(file).buffer);
    expect(STEP_S * 64).toBeCloseTo(period, 9);
  });

  it("is in key whatever is going on, so nothing the ride plays can clash with it", () => {
    const allowed = new Set(ALLOWED);
    const moods: Mood[] = [calm, { ...calm, night: 1 }, { ...calm, riding: true, flow: 1 }, { ...calm, riding: true, flow: 0.5, night: 1 }, { ...calm, tube: 1 }];
    for (const mood of moods) {
      for (let seed = 1; seed < 6; seed++) {
        for (const { note } of play(mood, 640, seed)) {
          for (const p of pitches(note)) {
            expect(allowed.has((((p - HOME) % 12) + 12) % 12), `${note.v} ${p}`).toBe(true);
            expect(p).toBeGreaterThan(38);
            expect(p).toBeLessThan(100);
          }
          expect(note.at).toBeGreaterThanOrEqual(0);
        }
      }
    }
    for (const c of Object.values(CHORDS)) for (const p of [c.bass, ...c.pad, ...c.roll]) expect(allowed.has((((p - HOME) % 12) + 12) % 12)).toBe(true);
  });

  it("has more rests than notes while he roams, but never forgets to say something", () => {
    for (let seed = 1; seed < 8; seed++) {
      // Two minutes.
      const all = play(calm, 590, seed);
      const perMinute = struck(all).length / 2;
      expect(perMinute).toBeGreaterThan(5);
      expect(perMinute).toBeLessThan(45);
      expect(all.some(({ note }) => note.v === "brush")).toBe(false);
    }
  });

  it("finds a pulse on a wave, and brushes only when it goes well", () => {
    const bars = (all: { step: number; note: Note }[]) => new Set(struck(all).map(({ step }) => Math.floor(step / 16))).size;
    const poor = play({ ...calm, riding: true, flow: 0.1 }, 320);
    const good = play({ ...calm, riding: true, flow: 0.9 }, 320);
    expect(bars(poor)).toBe(20);
    expect(poor.some(({ note }) => note.v === "brush")).toBe(false);
    expect(good.filter(({ note }) => note.v === "brush").length).toBeGreaterThan(60);
    expect(struck(good).length).toBeGreaterThan(struck(poor).length);
  });

  it("drops to one held chord in the barrel, and comes home out of it", () => {
    const c = createComposer(textures.seeded(9));
    const riding = { ...calm, riding: true, flow: 0.8 };
    for (let i = 0; i < 37; i++) c.step(riding, []);
    const inside = Array.from({ length: 40 }, () => c.step({ ...riding, tube: 1 }, [])).flat();
    expect(inside).toHaveLength(1);
    expect(inside[0].v).toBe("hold");
    expect(c.chord).toBe("held");
    const out = c.step({ ...riding, tube: 0 }, []);
    expect(c.chord).toBe("D");
    expect(out.some((n) => n.v === "hold")).toBe(true);
    expect(out.length).toBeGreaterThan(1);
  });

  it("begins nothing under water, and leaves room after a ride for what is being said", () => {
    expect(play({ ...calm, hush: 1 }, 100)).toHaveLength(0);
    const c = createComposer(textures.seeded(2));
    for (let i = 0; i < 50; i++) c.step({ ...calm, riding: true, flow: 1 }, []);
    c.resolve();
    const after = Array.from({ length: 30 }, () => c.step(calm, [])).flat();
    expect(c.chord).toBe("D");
    expect(after.filter((n) => n.v === "kalimba")).toHaveLength(0);
  });

  it("leans on other chords by night", () => {
    const names = (night: number) => {
      const c = createComposer(textures.seeded(4));
      const seen = new Set<string>();
      for (let i = 0; i < 2000; i++) {
        c.step({ ...calm, night }, []);
        seen.add(c.chord);
      }
      return seen;
    };
    const day = names(0);
    for (const n of names(1)) expect(day.has(n)).toBe(false);
  });

  it("is laid a quarter of a second ahead at most, and not at all when it is off", () => {
    const r = rig({ full: true });
    const c = r.begin();
    const standing = c.sources.length;
    const day = frame({ day: 0 });
    let laid = 0;
    for (let i = 0; i < 400; i++) {
      c.pass(0.05);
      // The frames go on, or it would be a pause.
      r.audio.update({ ...day, time: 100 + i * 0.05 });
      const before = c.sources.length;
      r.tick();
      for (const s of c.sources.slice(before)) {
        laid++;
        expect(s.from).toBeGreaterThanOrEqual(c.currentTime);
        // A note's own echo comes three steps after it.
        expect(s.from).toBeLessThan(c.currentTime + 0.25 + 4 * STEP_S);
      }
    }
    expect(c.sources.length).toBeGreaterThan(standing);
    expect(laid).toBeGreaterThan(8);
    r.audio.setMusic(false);
    c.pass(1);
    const off = c.sources.length;
    for (let i = 0; i < 100; i++) {
      c.pass(0.05);
      r.audio.update({ ...day, time: 200 + i * 0.05 });
      r.tick();
    }
    expect(c.sources).toHaveLength(off);
    expect(r.wrong).toEqual([]);
  });
});

describe("the level it leaves at", () => {
  it("never passes three decibels under full scale, and leaves everything quieter alone", () => {
    const curve = ceilingCurve();
    const mid = (curve.length - 1) / 2;
    let most = 0;
    for (let i = 0; i < curve.length; i++) {
      const x = i / mid - 1;
      most = Math.max(most, Math.abs(curve[i]));
      if (i > 0) expect(curve[i]).toBeGreaterThanOrEqual(curve[i - 1]);
      if (Math.abs(x) <= 0.5) expect(curve[i]).toBeCloseTo(x, 6);
    }
    expect(most).toBeLessThanOrEqual(CEILING);
    expect(20 * Math.log10(CEILING)).toBeLessThan(-3);
  });
});

describe("the raw material", () => {
  const finish = (g: Generator<void, textures.Tape>): textures.Tape => {
    for (;;) {
      const s = g.next();
      if (s.done) return s.value;
    }
  };
  const seed = () => textures.seeded(11);
  const loopsMade: Record<string, () => textures.Tape> = {
    churn: () => finish(textures.makeChurn(seed())),
    fizz: () => finish(textures.makeFizz(seed())),
    glugs: () => finish(textures.makeGlugs(seed())),
    laps: () => finish(textures.makeLaps(seed())),
    hiss: () => finish(textures.makeHiss(seed())),
    insects: () => finish(textures.makeInsects(seed())),
    pad: () => finish(textures.makePad(seed())),
  };

  it.each(Object.keys(loopsMade))("%s goes round without a click or a lean, and is not one sound twice", (name) => {
    const { ch } = loopsMade[name]();
    expect(ch).toHaveLength(2);
    for (const d of ch) {
      let sum = 0;
      let steps = 0;
      let most = 0;
      for (let i = 0; i < d.length; i++) {
        sum += d[i];
        most = Math.max(most, Math.abs(d[i]));
        if (i > 0) steps += (d[i] - d[i - 1]) ** 2;
      }
      expect(Number.isFinite(sum)).toBe(true);
      expect(Math.abs(sum / d.length)).toBeLessThan(1e-4);
      expect(most).toBeLessThan(2);
      // Across the seam it steps no further than it does anywhere else.
      expect(Math.abs(d[0] - d[d.length - 1])).toBeLessThan(5 * Math.sqrt(steps / d.length) + 1e-6);
    }
    // Two ears, two sides of the same water.
    let same = 0;
    let l = 0;
    let r = 0;
    for (let i = 0; i < ch[0].length; i++) {
      same += ch[0][i] * ch[1][i];
      l += ch[0][i] ** 2;
      r += ch[1][i] ** 2;
    }
    expect(Math.abs(same / Math.sqrt(l * r))).toBeLessThan(0.75);
  });

  it("strikes begin and end at nothing", () => {
    for (const make of [textures.makeKalimba, textures.makeTongue, textures.makeMarimba, textures.makeGlass, textures.makeBrush, textures.makeCreak]) {
      const [d] = make(seed()).ch;
      expect(Math.abs(d[0]), make.name).toBeLessThan(0.02);
      expect(Math.abs(d[d.length - 1]), make.name).toBeLessThan(0.002);
      expect(Math.max(...d.map(Math.abs)), make.name).toBeLessThanOrEqual(0.81);
    }
  });

  it("is the same every time for the same seed", () => {
    expect(loopsMade.churn().ch[0].slice(0, 2000)).toEqual(loopsMade.churn().ch[0].slice(0, 2000));
  });

  it("stops for breath often enough that no frame is dropped for it", () => {
    let stops = 0;
    for (const step = textures.makeChurn(seed()); !step.next().done; ) stops++;
    expect(stops).toBeGreaterThan(40);
  });

  it("an echo is as strong at one rate as at another", () => {
    const air = finish(textures.makeAir(seed(), 1));
    const strength = (t: textures.Tape) => {
      // What a low steady tone comes back as: sampled finely or coarsely, the same.
      let re = 0;
      let im = 0;
      t.ch[0].forEach((v, i) => {
        re += v * Math.cos((2 * Math.PI * 300 * i) / t.rate);
        im += v * Math.sin((2 * Math.PI * 300 * i) / t.rate);
      });
      return Math.hypot(re, im);
    };
    for (const rate of [44100, 48000]) {
      const kept = strength(textures.echoAt(air, rate)) / strength(air);
      expect(kept).toBeGreaterThan(0.85);
      expect(kept).toBeLessThan(1.15);
    }
  });
});

describe("the recordings", () => {
  const PUBLIC = join(__dirname, "..", "..", "public");
  const nameIn = (url: string) => url.replace(/^.*\/|\.v1\.mp3$/g, "") as RecordName;
  const flush = async () => {
    for (let i = 0; i < 12; i++) await Promise.resolve();
  };

  /** Files that come when the test says so, and what a browser would make of them. */
  function post() {
    const asked: { url: string; signal: AbortSignal; send: () => void; lose: (e: Error) => void }[] = [];
    const opts: Partial<AudioOptions> = {
      load: (url, signal) => new Promise((ok, no) => asked.push({ url, signal, send: () => ok(new ArrayBuffer(8)), lose: no })),
      unpack: (ctx, name) => {
        // As long as the real one, and thin: nobody listens.
        return Promise.resolve(ctx.createBuffer(SHAPE[name].ears, Math.ceil(fileOf(name).seconds * 8000), 8000));
      },
    };
    return { asked, opts };
  }
  /** Everything that is wanted, brought: the game runs, somebody listens, and each file comes as soon as it is asked for. */
  async function stocked(o: Parameters<typeof rig>[0] = {}, change: Change = {}) {
    const p = post();
    const r = rig({ full: true, ...p.opts, ...o });
    const c = r.begin();
    let t = 100;
    const go = async (s: number) => {
      for (let i = 0; i < s * 20; i++) {
        c.pass(0.05);
        r.audio.update(frame({ ...change, time: (t += 0.05), dt: 0.05 }));
        r.tick();
        p.asked[p.asked.length - 1]?.send();
        await flush();
      }
    };
    await go(1);
    return { ...r, c, go, asked: p.asked, at: () => (t += 0.05) };
  }

  // Unpacked small, as the browsers that can do it do.
  const smallRooms = () => vi.stubGlobal("OfflineAudioContext", class { constructor(_ears: number, _length: number, readonly sampleRate: number) {} });
  afterEach(() => vi.unstubAllGlobals());

  it("are all there, and are what the code takes them for", () => {
    for (const name of ORDER) {
      const { url, seconds } = name === "calls" ? CALLS : LOOPS[name];
      expect(url).toMatch(/^\/dyning\/sound\/[a-z]+\.v\d+\.mp3$/);
      const file = join(PUBLIC, url);
      expect(existsSync(file), url).toBe(true);
      // The first frame of an MP3, after its tag: how fast it is, and for how many ears.
      const b = readFileSync(file);
      let i = b.toString("latin1", 0, 3) === "ID3" ? 10 + ((b[6] << 21) | (b[7] << 14) | (b[8] << 7) | b[9]) : 0;
      while (b[i] !== 0xff || (b[i + 1] & 0xe0) !== 0xe0) i++;
      const half = ((b[i + 1] >> 3) & 3) === 2 ? 2 : 1;
      expect([44100, 48000, 32000][(b[i + 2] >> 2) & 3] / half, name).toBe(SHAPE[name].rate);
      expect(b[i + 3] >> 6 === 3 ? 1 : 2, name).toBe(SHAPE[name].ears);
      if (name !== "calls") {
        const { loopStart, loopEnd } = LOOPS[name];
        expect(loopStart).toBeGreaterThan(0);
        expect(loopEnd).toBeLessThan(seconds);
      }
    }
    expect([...ORDER].sort()).toEqual([...Object.keys(LOOPS), "calls"].sort());
    // Whoever made them is named beside them.
    expect(readFileSync(join(PUBLIC, "dyning/sound/credits.txt"), "utf8")).toContain("Creative Commons Attribution 4.0");
  });

  it("have room for all of them unpacked, and on a small phone for what is always heard", () => {
    const all = ORDER.reduce((n, k) => n + sizeOf(k), 0);
    expect(all).toBeLessThan(ROOM);
    expect(ROOM).toBeLessThan(55e6);
    const onPhone = (...names: RecordName[]) => names.reduce((n, k) => n + sizeOf(k, Math.min(SHAPE[k].rate, mostFor(k, true))), 0);
    const always: RecordName[] = ["shore", "roar", "calls", "wind"];
    expect(onPhone(...always, "hiss", "night")).toBeLessThan(ROOM_LOW);
    // In town: his feet, the people, a dog, and two radios, for he walks from the one to the other. Or a moped instead of the people.
    expect(onPhone(...always, "feet", "near", "voices", "town", "far", "surf", "kvall")).toBeLessThan(ROOM_LOW);
    expect(onPhone(...always, "feet", "near", "voices", "moped", "surf", "kvall")).toBeLessThan(ROOM_LOW);
    // In the forest at night.
    expect(onPhone(...always, "feet", "near", "voices", "far", "night")).toBeLessThan(ROOM_LOW);
  });

  it("wait for the first picture, for somebody to listen, and then for each other", async () => {
    smallRooms();
    const { asked, opts } = post();
    const r = rig({ full: true, ...opts });
    const wait = async () => {
      for (let i = 0; i < 5; i++) r.tick();
      await flush();
    };
    await wait();
    // The game is made, and even listened to, but not drawn yet.
    const c = r.begin();
    await wait();
    expect(asked).toHaveLength(0);
    r.audio.setMuted(true);
    r.audio.update(frame());
    await wait();
    expect(asked).toHaveLength(0);
    r.audio.setMuted(false);
    const order: string[] = [];
    for (let i = 0; i < 9; i++) {
      c.pass(0.05);
      r.audio.update(frame({ time: 101 + i }));
      await wait();
      // Never two at a time.
      expect(asked.length).toBeLessThanOrEqual(i + 1);
      if (asked.length > order.length) order.push(nameIn(asked[i].url));
      asked[i]?.send();
      await flush();
    }
    // At noon on the open sea nobody needs crickets, a brook or a wood full of birds. The clink of what he earns comes last.
    expect(order).toEqual(["shore", "roar", "hiss", "calls", "wind", "near"]);
    expect(r.wrong).toEqual([]);
  });

  it("are fetched when there is something to hear, and not where there is no room", () => {
    const took = (needed: (n: RecordName) => boolean, room: number, rate = (n: RecordName) => SHAPE[n].rate) => {
      const urls: string[] = [];
      // Whatever is asked for stays on its way, so the next is asked of a new one.
      const lib = createLibrary({ load: (url) => (urls.push(nameIn(url)), Promise.reject(new Error("gone"))), rate, unpack: () => Promise.reject(new Error()), arrive: () => {}, report: () => {}, room });
      return { urls, lib, needed };
    };
    const night = took((n) => n === "night", ROOM);
    night.lib.next(night.needed);
    expect(night.urls).toEqual(["night"]);
    const none = took(() => false, ROOM);
    none.lib.next(none.needed);
    expect(none.urls).toEqual([]);
    // It would not fit, so it is not even fetched.
    const full = took(() => true, sizeOf("shore") - 1);
    full.lib.next(full.needed);
    expect(full.urls).toEqual([]);
    // Where they can only be unpacked at the speaker's rate they are twice as big: then there is room for the sea alone.
    const big = ORDER.reduce((n, k) => n + sizeOf(k, 48000), 0);
    expect(big).toBeGreaterThan(ROOM);
  });

  it("are asked for again after the line has broken, and not when there is no such file", async () => {
    const clock = vi.spyOn(performance, "now");
    let ms = 1000;
    clock.mockImplementation(() => ms);
    try {
      const asked: string[] = [];
      let line: "broken" | "gone" | "whole" = "broken";
      const wrong: unknown[] = [];
      const here: RecordName[] = [];
      const lib = createLibrary({
        load: (url) => (asked.push(nameIn(url)), line === "whole" ? Promise.resolve(new ArrayBuffer(8)) : Promise.reject(line === "broken" ? new TypeError("Failed to fetch") : new Error("404"))),
        rate: (n) => SHAPE[n].rate,
        unpack: () => Promise.resolve({} as AudioBuffer),
        arrive: (n) => here.push(n),
        report: (e) => wrong.push(e),
        room: ROOM,
      });
      const feet = (n: RecordName) => n === "feet";
      const go = async () => {
        lib.next(feet);
        await flush();
      };
      await go();
      expect(asked).toEqual(["feet"]);
      // Left alone for a moment, then asked again; and it takes a little longer each time.
      await go();
      expect(asked).toHaveLength(1);
      ms += 2100;
      await go();
      expect(asked).toHaveLength(2);
      ms += 2100;
      await go();
      expect(asked).toHaveLength(2);
      line = "whole";
      ms += 2100;
      await go();
      expect(asked).toHaveLength(3);
      expect(here).toEqual(["feet"]);
      expect(wrong).toEqual([]);
      expect(lib.used).toBe(sizeOf("feet"));
      line = "gone";
      lib.next((n) => n === "near");
      await flush();
      ms += 60_000;
      lib.next((n) => n === "near");
      await flush();
      expect(asked).toEqual(["feet", "feet", "feet", "near"]);
      expect(wrong).toHaveLength(1);
    } finally {
      clock.mockRestore();
    }
  });

  it("bring birds by day and crickets by night where there is land to hear them from, and the brook by the waterfall", async () => {
    smallRooms();
    const world = await unpackWorld(Uint8Array.from(readFileSync(join(PUBLIC, "dyning/world.v1.bin"))).buffer);
    const always = ["shore", "roar", "hiss", "calls", "wind"];
    const at = async (pos: [number, number, number], day: number, quality: "high" | "low" = "high") => {
      const { asked, wrong } = await stocked({ world, quality, full: false }, { day, camera: { pos } });
      expect(wrong).toEqual([]);
      return asked.map((a) => nameIn(a.url));
    };
    // Close in, what he will hear when he steps ashore comes after it: his feet. The clink of what he earns comes everywhere.
    const steps = ["feet", "near"];
    expect(await at([150, 3, 10], 0.5)).toEqual([...always, "day", ...steps]);
    expect(await at([150, 3, 10], 0)).toEqual([...always, "night", ...steps]);
    expect(await at([340, 3, -730], 0.5)).toEqual([...always, "day", "brook", ...steps]);
    expect(await at([1100, 3, 1100], 0.5)).toEqual([...always, "near"]);
    // A phone with enough to do keeps the sea, and the crickets, for they are the smaller of the two.
    expect(await at([150, 3, 10], 0.5, "low")).toEqual([...always, "near"]);
    expect(await at([150, 3, 10], 0, "low")).toEqual([...always, "night", "near"]);
  });

  it("come up as what stood in for them goes down, and there is as much water all the way", () => {
    const c = new FakeContext("running");
    const g = createGraph(c as unknown as BaseAudioContext, LEVELS, textures.seeded(3));
    const made = c.createBuffer(2, 8000, 8000) as unknown as AudioBuffer;
    g.begin("churn", made);
    const [near] = c.sources.slice(-3).map((s) => [...s.to][0] as FakeNode & { gain: FakeParam });
    c.sealed = true;
    const before = c.sources.length;
    g.record("roar", c.createBuffer(2, 8000 * 35, 8000) as unknown as AudioBuffer);
    const reels = c.sources.slice(before);
    expect(reels).toHaveLength(3);
    const real = [...reels[0].to][0] as FakeNode & { gain: FakeParam };
    expect(real.gain.value).toBe(0);
    const h = makeHearing();
    const seen: [number, number][] = [];
    for (let i = 0; i < 120; i++) {
      c.currentTime += 0.03;
      g.set(h, c.currentTime);
      seen.push([near.gain.value, real.gain.value]);
    }
    const most = seen[seen.length - 1][1];
    const kept = seen[seen.length - 1][0];
    expect(kept).toBeLessThan(0.6);
    expect(most).toBeGreaterThan(1);
    for (const [i, [down, up]] of seen.entries()) {
      expect(down * down + (1 - kept * kept) * (up / most) ** 2).toBeCloseTo(1, 1);
      if (i > 0) expect(up).toBeGreaterThanOrEqual(seen[i - 1][1]);
    }
    // Over seconds, not at once.
    expect(seen[20][1]).toBeLessThan(0.5 * most);
  });

  it("go round in their window, from somewhere else every time", async () => {
    smallRooms();
    const starts = new Set<number>();
    for (const seed of [1, 2, 3]) {
      const { c, wrong } = await stocked({ seed });
      const reels = c.sources.filter((s) => s.until === Infinity && (s as unknown as { loopEnd?: number }).loopEnd) as unknown as { loopStart: number; loopEnd: number; playbackRate: FakeParam }[];
      expect(reels.length).toBeGreaterThan(5);
      for (const s of reels) expect(s.loopEnd - s.loopStart).toBeGreaterThan(10);
      starts.add(Math.round(reels[0].playbackRate.value * 1e6));
      expect(wrong).toEqual([]);
    }
    expect(starts.size).toBe(3);
  });

  it("are what everything is made of once they are there, and nothing about it breaks", async () => {
    smallRooms();
    const { c, audio, wrong, at, go } = await stocked();
    await go(4);
    const ceiling = c.nodes.find((n) => n.kind === "shaper")!;
    audio.setMusic(false);
    // What stands on land comes with the first thing that is heard of it: have it there before anything is counted.
    audio.radio("surf");
    audio.radio(null);
    c.pass(12);
    for (const e of EVERY_EVENT) {
      const before = c.sources.length;
      audio.update(frame({ time: at(), events: [e] }));
      expect(c.sources.length, e.k).toBeGreaterThan(before);
      for (const s of c.sources.slice(before)) {
        expect(c.reaches(s, ceiling), e.k).toBe(true);
        expect(s.until, `${e.k} ends`).toBeLessThan(c.currentTime + 12);
      }
      c.pass(12);
    }
    // All of it in one frame, over and over, still keeps to the cap.
    for (let i = 0; i < 30; i++) audio.update(frame({ time: at(), events: EVERY_EVENT }));
    expect(together(c)).toBeLessThanOrEqual(MAX_VOICES);
    expect(c.nodes.filter((n) => n.to.size > 0).length).toBeLessThan(100 + 8 * MAX_VOICES);
    expect(wrong).toEqual([]);
  });

  it("that do not come are not missed, and are not asked for twice", async () => {
    smallRooms();
    const { asked, opts } = post();
    const r = rig({ full: true, ...opts });
    const c = r.begin();
    const standing = loops(c);
    for (let i = 0; i < 40; i++) {
      c.pass(0.05);
      r.audio.update(frame({ time: 100 + i * 0.05 }));
      r.tick();
      asked[asked.length - 1]?.lose(new Error("404"));
      await flush();
    }
    expect(new Set(asked.map((a) => a.url)).size).toBe(asked.length);
    expect(asked).toHaveLength(6);
    expect(r.wrong).toHaveLength(6);
    expect(loops(c)).toBe(standing);
    // The sea is still the one that was worked out, and still follows the wave.
    const before = c.sources.length;
    r.audio.update(frame({ time: 200, events: [{ k: "splash", size: 1 }] }));
    expect(c.sources.length).toBeGreaterThan(before);
  });

  it("are called off when he leaves, and what comes too late is let go", async () => {
    smallRooms();
    const { asked, opts } = post();
    const r = rig({ full: true, ...opts });
    const c = r.begin();
    r.audio.update(frame());
    r.tick();
    expect(asked).toHaveLength(1);
    expect(asked[0].signal.aborted).toBe(false);
    r.audio.dispose();
    expect(asked[0].signal.aborted).toBe(true);
    const nodes = c.nodes.length;
    asked[0].send();
    await flush();
    expect(c.nodes).toHaveLength(nodes);
    expect(r.wrong).toEqual([]);
  });
});

// ── On land ──────────────────────────────────────────────────────────

const FABRICS_AND_WATER = [...FABRICS, "water"] as const;
type Afoot = Omit<Change, "pose"> & { pos?: [number, number, number]; vel?: [number, number, number]; yaw?: number; pose?: Partial<WalkPose>; board?: Partial<LooseBoard> };
/** A frame of him on his feet. */
function walk(o: Afoot = {}): Frame {
  const pos = o.pos ?? [38, 3, -60];
  const { pose, board, vel = [0, 0, 0], yaw = 0, ...rest } = o;
  const f = frame({ ...rest, rider: { pos, vel }, camera: { pos: [pos[0], pos[1] + 2, pos[2] + 4], ...o.camera } });
  f.rider.pose.mode = "off";
  return { ...f, mode: "foot", man: { pos, vel, yaw, pose: { ...makeWalkPose(), ...pose } }, board: { ...f.board, at: "arm", ...board } };
}

const EVERY_STEP: WalkEvent[] = [
  ...FABRICS_AND_WATER.flatMap((on): WalkEvent[] => [
    { k: "step", on, foot: -1, hard: 0.2 },
    { k: "step", on, foot: 1, hard: 1 },
    { k: "leap", on, wall: false },
    { k: "touch-down", on, hard: 2, rolled: false },
    { k: "touch-down", on, hard: 16, rolled: true },
  ]),
  ...FABRICS.flatMap((on): WalkEvent[] => [
    { k: "hand", on, hard: 4 },
    { k: "slide", on },
  ]),
  { k: "leap", on: "plaster", wall: true },
  { k: "bounce", hard: 9 },
  ...(["zip", "rope", "bar", "swing", "pole", "ladder"] as const).map((line): WalkEvent => ({ k: "line-on", line })),
  { k: "line-off", speed: 1 },
  { k: "line-off", speed: 14 },
  { k: "tumble", hard: 12 },
  { k: "plunge", height: 1, score: 0, flips: 0 },
  { k: "plunge", height: 14, score: 9.4, flips: 2 },
  { k: "plunge", height: 14, score: 2, flips: 1 },
  { k: "stroke", under: false },
  { k: "stroke", under: true },
  { k: "flow", count: 5 },
];
const EVERY_LUCK: LifeEvent[] = [
  { k: "board", did: "put" },
  { k: "board", did: "pick" },
  { k: "board", did: "whistle" },
  { k: "board", did: "come", pos: [40, 3, -56] },
  { k: "board", did: "here", pos: [37, 3, -62] },
  { k: "board", did: "on" },
  { k: "board", did: "off" },
  { k: "coin", pos: [38, 4, -60], worth: 1, run: 1 },
  { k: "coin", pos: [38, 4, -60], worth: 5, run: 7 },
  { k: "money", sum: 250, for: "ride", have: 400 },
  ...[0, 1, 2, 3, 4, 5].map((level): LifeEvent => ({ k: "stoke", level, up: true })),
  { k: "stoke", level: 2, up: false },
  { k: "route", id: "taken", did: "start", seconds: 0, medal: null, best: false, gate: 0 },
  { k: "route", id: "taken", did: "gate", seconds: 9, medal: null, best: false, gate: 3 },
  { k: "route", id: "taken", did: "lost", seconds: 9, medal: null, best: false, gate: 3 },
  ...(["bronze", "silver", "gold", null] as const).map((medal): LifeEvent => ({ k: "route", id: "taken", did: "end", seconds: 40, medal, best: true, gate: 9 })),
  { k: "bought", what: "sneakers", price: 650 },
  { k: "wore", what: "sneakers" },
  { k: "say", who: "Lena", text: "Lycka till. Och akta tvätten!", seconds: 3 },
  ...(["bell", "photo", "sign", "hammock", "door", "radio"] as const).map((what): LifeEvent => ({ k: "use", what, id: what, pos: [39, 3, -62], note: null })),
];
/** These make no sound of their own, and that is as it should be. */
const SILENT: LifeEvent[] = [
  { k: "mode", mode: "foot" },
  // Over the water he has heard it come, by its motor.
  { k: "board", did: "come" },
  // Once more: the clock says so itself when it starts.
  { k: "route", id: "taken", did: "again", seconds: 9, medal: null, best: false, gate: 3 },
  { k: "say", who: "", text: "Ring gärna. Klockan gillar det.", seconds: 3 },
  { k: "party", on: false },
];

describe("ashore", () => {
  const PUBLIC = join(__dirname, "..", "..", "public");
  const flush = async () => {
    for (let i = 0; i < 12; i++) await Promise.resolve();
  };
  beforeAll(() => vi.stubGlobal("OfflineAudioContext", class { constructor(_ears: number, _length: number, readonly sampleRate: number) {} }));
  afterAll(() => vi.unstubAllGlobals());

  /** On his feet, somebody listening, and every file comes as soon as it is asked for (or never, if `files` says so). */
  async function ashore(o: Parameters<typeof rig>[0] = {}, files = true) {
    const asked: string[] = [];
    const r = rig({
      full: true,
      load: (url) => (asked.push(url.replace(/^.*\/|\.v1\.mp3$/g, "")), files ? Promise.resolve(new ArrayBuffer(8)) : Promise.reject(new Error("404"))),
      unpack: (ctx, name) => Promise.resolve(ctx.createBuffer(SHAPE[name].ears, Math.ceil(fileOf(name).seconds * 8000), 8000)),
      ...o,
    });
    const c = r.begin();
    // The rooms ashore are made when he comes: they are standing from then on.
    c.sealed = false;
    let t = 100;
    const now = () => (t += 0.05);
    const go = async (s: number, change: Afoot = {}) => {
      for (let i = 0; i < s * 20; i++) {
        c.pass(0.05);
        r.audio.update(walk({ dt: 0.05, ...change, time: now() }));
        r.tick();
        await flush();
      }
    };
    await go(2);
    c.sealed = true;
    return { ...r, c, go, asked, now };
  }

  it.each([true, false])("every step, every coin and every bell is heard, with the recordings (%s) and without, and ends", async (files) => {
    const { c, audio, wrong, now, go } = await ashore({}, files);
    audio.setMusic(false);
    await go(1);
    wrong.length = 0;
    const ceiling = c.nodes.find((n) => n.kind === "shaper" && [...n.to].includes(c.destination))!;
    for (const e of [...EVERY_STEP, ...EVERY_LUCK]) {
      c.pass(6);
      const before = c.sources.length;
      audio.update(walk({ time: now(), events: [e] }));
      const made = c.sources.slice(before);
      // Without its recordings a step is not heard, but what comes of it is, and nothing breaks.
      if (files || (e.k !== "step" && EVERY_LUCK.includes(e as LifeEvent) && !["wore", "say", "board"].includes(e.k) && !(e.k === "use" && e.what !== "bell"))) {
        if (e.k !== "say") expect(made.length, JSON.stringify(e)).toBeGreaterThan(0);
      }
      for (const s of made) {
        expect(c.reaches(s, ceiling), JSON.stringify(e)).toBe(true);
        expect(s.until, `${e.k} ends`).toBeLessThan(c.currentTime + 12);
      }
    }
    for (const e of SILENT) {
      c.pass(6);
      const before = c.sources.length;
      audio.update(walk({ time: now(), events: [e] }));
      expect(c.sources.length, JSON.stringify(e)).toBe(before);
    }
    expect(wrong).toEqual([]);
  });

  it("a board that has come over land is heard where it stands: on its side of him, and softer the further off it is", async () => {
    const { c, audio, wrong, now } = await ashore();
    // He stands at [38, 3, -60] and the picture looks north.
    const put = (pos: V3): { pan: number; vol: number } => {
      c.pass(6);
      const before = c.sources.length;
      audio.update(walk({ time: now(), events: [{ k: "board", did: "come", pos }] }));
      const made = c.sources.slice(before).filter((s) => s.kind === "bufferSource");
      expect(made.length).toBeGreaterThan(0);
      const through: FakeNode[] = [...made[0].to].filter((n): n is FakeNode => n instanceof FakeNode);
      for (const n of through) if (n.kind !== "panner") through.push(...[...n.to].filter((m): m is FakeNode => m instanceof FakeNode && !through.includes(m)));
      const pan = through.find((n) => n.kind === "panner") as (FakeNode & { pan: FakeParam }) | undefined;
      const gain = through.find((n) => n.kind === "gain") as FakeNode & { gain: FakeParam };
      return { pan: pan?.pan.value ?? 0, vol: gain.gain.value };
    };
    const [west, east, far] = [put([30, 3, -60]), put([46, 3, -60]), put([98, 3, -60])];
    expect(west.pan).toBeLessThan(-0.3);
    expect(east.pan).toBeGreaterThan(0.3);
    expect(far.vol).toBeLessThan(east.vol / 4);
    expect(wrong).toEqual([]);
  });

  it("no two steps are the same, on any ground, however long he walks", async () => {
    const { c, audio, wrong, now } = await ashore();
    for (const on of FABRICS_AND_WATER) {
      const steps: string[] = [];
      for (let i = 0; i < 60; i++) {
        c.pass(0.4);
        const before = c.sources.length;
        audio.update(walk({ time: now(), dt: 0.4, events: [{ k: "step", on, foot: i % 2 ? 1 : -1, hard: 0.45 }] }));
        const heel = c.sources[before];
        steps.push(`${heel.offset.toFixed(3)} ${heel.playbackRate.value}`);
      }
      expect(new Set(steps).size, on).toBe(steps.length);
      // Eight of each, and never one that was used among the last three.
      const cuts = steps.map((s) => s.split(" ")[0]);
      expect(new Set(cuts).size, on).toBeGreaterThanOrEqual(8);
      cuts.forEach((q, i) => expect(cuts.slice(Math.max(0, i - 3), i), on).not.toContain(q));
    }
    expect(wrong).toEqual([]);
  });

  it("coins in a run climb, in the key of the music", async () => {
    const { c, audio, now } = await ashore({}, false);
    let last = 0;
    for (let run = 1; run <= 9; run++) {
      c.pass(0.3);
      const before = c.sources.length;
      audio.update(walk({ time: now(), events: [{ k: "coin", pos: [38, 4, -60], worth: 1, run }] }));
      const rate = c.sources[before].playbackRate.value;
      expect(rate, String(run)).toBeGreaterThan(last);
      last = rate;
    }
    // A chain of fifty goes on as a tune: never off the end, never the same note twice running, and not three notes for ever.
    const chain = Array.from({ length: 60 }, (_, i) => coinStep(i + 1));
    chain.forEach((s, i) => {
      expect(s).toBeGreaterThanOrEqual(0);
      expect(s).toBeLessThanOrEqual(9);
      if (i > 0) expect(s, String(i)).not.toBe(chain[i - 1]);
    });
    expect(new Set(chain.slice(10, 42)).size).toBeGreaterThan(6);
  });

  it("keeps to the same cap of voices with a band, a town and a hundred steps at once", async () => {
    const { c, audio, wrong, now, go } = await ashore();
    await go(8);
    let most = 0;
    for (let i = 0; i < 40; i++) {
      audio.update(walk({ time: now(), events: [...EVERY_STEP, ...EVERY_LUCK] }));
      most = Math.max(most, together(c));
      await go(0.1);
    }
    expect(most).toBeLessThanOrEqual(MAX_VOICES);
    expect(wrong).toEqual([]);
  });

  it("brings his feet first, and then what is near him", async () => {
    const { asked, go, wrong } = await ashore();
    await go(3);
    // Then the shore, a neighbour's voice and a cock up the hill: that is a morning. The far surf can wait for them.
    expect(asked.slice(0, 8)).toEqual(["feet", "near", "shore", "voices", "far", "roar", "calls", "wind"]);
    const land = asked.filter((n) => (ASHORE as readonly string[]).includes(n));
    // Before the bar: people, plates and the station that is on. Not the harbour, not the two other stations. And last, for the first kick, the moped.
    expect(new Set(land)).toEqual(new Set(["feet", "near", "voices", "town", "far", "surf", "moped"]));
    expect(asked.at(-1)).toBe("moped");
    expect(wrong).toEqual([]);
  });

  it("stays within its room by letting go of what is far away, and never fetches anything twice", async () => {
    const held = new Map<RecordName, number>();
    const rates = (name: RecordName) => Math.min(SHAPE[name].rate, mostFor(name, true));
    const urls: string[] = [];
    let most = 0;
    const lib = createLibrary({
      load: (url) => (urls.push(url), Promise.resolve(new ArrayBuffer(8))),
      rate: rates,
      unpack: (name) => Promise.resolve({ name } as unknown as AudioBuffer),
      arrive: (name) => {
        held.set(name, sizeOf(name, rates(name)));
        most = Math.max(most, [...held.values()].reduce((a, b) => a + b, 0));
      },
      leave: (name) => void held.delete(name),
      report: (e) => {
        throw e;
      },
      room: ROOM_LOW,
    });
    const sea: RecordName[] = ["shore", "roar", "calls", "wind"];
    const day = async (want: RecordName[]) => {
      for (let i = 0; i < 40; i++) {
        lib.next((n) => sea.includes(n) || want.includes(n));
        await flush();
      }
      for (const n of [...sea, ...want]) expect(held.has(n), n).toBe(true);
      expect(lib.used).toBeLessThanOrEqual(ROOM_LOW);
    };
    await day(["hiss"]);
    await day(["feet", "near", "voices", "surf", "town", "far"]);
    await day(["feet", "near", "voices", "surf", "kvall", "town", "far"]);
    await day(["feet", "near", "voices", "surf", "moped"]);
    await day(["hiss"]);
    await day(["feet", "near", "voices", "natt"]);
    expect(most).toBeLessThanOrEqual(ROOM_LOW);
    expect(new Set(urls).size).toBe(urls.length);
  });

  it("lets the houses keep the sea from him, and the mountain give him wind", async () => {
    const world = await unpackWorld(Uint8Array.from(readFileSync(join(PUBLIC, "dyning/world.v1.bin"))).buffer);
    const from = (pos: [number, number, number], walls: Walls | null = null) => {
      const ear = createEar(() => world);
      const land = createAshore(() => ear.places, () => walls, () => null);
      const raw = makeHearing();
      const h = makeHearing();
      const n = makeNearby();
      for (let i = 0; i < 400; i++) {
        const f = walk({ pos, time: 100 + i / 60 });
        ear.hear(f, raw);
        Object.assign(h, raw);
        land.hear(f, h, n);
      }
      return { h, n };
    };
    const box: Walls = {
      ray(from2, dir, far, out) {
        // Plaster two metres off, all round, with the sky open.
        if (Math.abs(dir[1]) > 0.5 || far < 2) return false;
        out.d = 2;
        out.fabric = "plaster";
        return true;
      },
    };
    const open: Walls = { ray: () => false };
    const beach = from([38, 3, -60], open);
    const lane = from([38, 3, -60], box);
    expect(lane.n.lane).toBeGreaterThan(0.6);
    expect(beach.n.lane).toBeLessThan(0.05);
    expect(lane.h.far).toBeLessThan(0.65 * beach.h.far);
    expect(lane.h.bedHz).toBeLessThan(0.5 * beach.h.bedHz);
    expect(lane.h.far).toBeGreaterThan(0);
    const top = from([-160, 250, -620], open);
    expect(top.h.wind).toBeGreaterThan(3 * beach.h.wind);
    expect(top.n.mast).toBeGreaterThan(0.6);
    // And the board is not under him.
    expect(beach.h.rush).toBe(0);
    expect(beach.h.jet).toBe(0);
  });

  it("a pause ashore keeps the ride lying down and the town going", async () => {
    const { c, audio, wrong, tick } = await ashore();
    audio.update(walk({ time: 500 }));
    for (let i = 0; i < 200; i++) {
      c.pass(0.05);
      tick();
    }
    expect(wrong).toEqual([]);
    expect(c.sources.filter((s) => s.until > c.currentTime).length).toBeLessThan(MAX_VOICES + 40);
  });

  /** Everything that is played by name, and nothing of how. */
  function listener() {
    const laid: { name: string; at: number; hz: number; vol: number }[] = [];
    const v = {
      piece: (_s: string, name: string, o: { at?: number; hz?: number; vol?: number } = {}) => (laid.push({ name, at: o.at ?? 0, hz: o.hz ?? 20000, vol: o.vol ?? 1 }), true),
      cut: () => true,
      call: () => {},
      tape: () => {},
      tone: () => {},
      strike: () => {},
      hush: () => {},
    } as unknown as Voices;
    return { v, laid };
  }

  it("his own porch in the morning: a cock, a cup, washing and a dog within ten seconds, once, and they wait for their file", () => {
    const morning = (hour: number, x: number, comes: number) => {
      const { laid, v } = listener();
      const n = makeNearby();
      n.foot = true;
      n.land = 1;
      n.hour = hour;
      n.town = 0.5;
      n.ear[0] = n.man[0] = x;
      n.ear[1] = n.man[1] = 4;
      n.ear[2] = n.man[2] = -42;
      let now = 0;
      const heard: { name: string; at: number; vol: number }[] = [];
      const lay = v.piece.bind(v);
      v.piece = ((s: string, name: string, o: { vol?: number }) => {
        if (now < comes) return false;
        heard.push({ name, at: now, vol: o.vol ?? 1 });
        return lay(s as never, name as never, o as never);
      }) as typeof v.piece;
      const people = createPeople(v, textures.seeded(6));
      const around = createAround(v, {} as unknown as Luck, people, textures.seeded(7), () => false, () => null);
      around.know(noLand());
      for (; now < 30; now += 0.05) {
        people.step(now);
        around.step(now, n);
      }
      expect(laid.length).toBe(heard.length);
      return heard;
    };
    const first = (of: { name: string; at: number }[], name: string) => of.find((h) => h.name === name)?.at ?? Infinity;
    const home = morning(8.64, -70, 0);
    for (const name of ["rooster-1", "dish-2", "flap-1", "dog-1", "bike-1"]) expect(first(home, name), name).toBeLessThan(10);
    expect(first(home, "rooster-1")).toBeLessThan(1.2);
    for (const h of home) expect(h.vol, h.name).toBeLessThan(0.6);
    // The two cocks of that morning, and no third for a while.
    expect(home.filter((h) => h.name === "rooster-1" && h.at < 20)).toHaveLength(2);
    // The strip comes after six seconds: nothing is lost, and nothing falls over the other.
    const late = morning(8.64, -70, 6);
    expect(first(late, "rooster-1")).toBeGreaterThan(5.9);
    expect(first(late, "rooster-1")).toBeLessThan(6.5);
    expect(first(late, "dish-2") - first(late, "rooster-1")).toBeGreaterThan(1.5);
    // Not in the evening, and not down the street.
    expect(first(morning(19, -70, 0), "dish-2")).toBeGreaterThan(3.3);
    expect(first(morning(8.64, 40, 0), "rooster-1")).toBeGreaterThan(1.2);
  });

  it("nobody laughs and nobody plays ball beside him where nobody is", () => {
    const spot = (id: string, k: SpotKind, x: number, note?: string): Spot => ({ id, k, p: [x, 3, -60], yaw: 0, ...(note ? { note } : {}) });
    const land = { ...noLand(), spots: [spot("a", "eat", 0), spot("b", "eat", 1), spot("c", "eat", 2), spot("d", "talk", 1), spot("e", "talk", 2), spot("v1", "play", 0, "volleyboll"), spot("v2", "play", 3, "volleyboll")] };
    const heard = (many: number | null, x: number) => {
      const { v, laid } = listener();
      const n = makeNearby();
      n.foot = true;
      n.land = 1;
      n.hour = 15;
      n.town = 0.6;
      n.ear[0] = n.man[0] = x;
      n.ear[1] = n.man[1] = 3;
      n.ear[2] = n.man[2] = -60;
      const people = createPeople(v, textures.seeded(6));
      const around = createAround(v, {} as unknown as Luck, people, textures.seeded(7), () => false, () => many);
      around.know(land);
      for (let t = 10; t < 130; t += 0.05) {
        people.step(t);
        around.step(t, n);
      }
      return new Set(laid.map((l) => l.name.replace(/-\d$/, "").replace(/^(low|high)-.*/, "a voice")));
    };
    const company = heard(6, 4);
    for (const what of ["laugh", "a voice", "hand-stone", "spoon"]) expect([...company], what).toContain(what);
    const alone = heard(null, 4);
    for (const what of ["laugh", "a voice", "hand-stone"]) expect([...alone], what).not.toContain(what);
    // From down the street there may well be somebody.
    expect([...heard(null, 36)]).toContain("hand-stone");
    expect([...heard(0, 36)]).not.toContain("hand-stone");
  });

  it("everybody sounds like who they are, and a sentence takes the time it takes", () => {
    expect(voiceOf("Pelle, 9").base).toBeGreaterThan(1.25);
    expect(voiceOf("Farmor Gun")).toEqual({ light: true, base: 0.84, pace: 0.86 });
    expect(voiceOf("Kapten Blom").light).toBe(false);
    expect(voiceOf("Barbro")).toEqual(voiceOf("Barbro, Brädgården"));
    expect(voiceOf("somebody")).toEqual(voiceOf("somebody"));
    for (const who of ["Pelle, 9", "Kapten Blom", "a stranger"]) {
      const said = speech(who, "Det blir nog fint väder. Eller vad tror du?", 3, textures.seeded(2));
      expect(said.length).toBeGreaterThan(8);
      expect(said[said.length - 1].at).toBeLessThan(3);
      for (const s of said) expect(s.rate).toBeGreaterThan(0.6);
    }
  });

  it("what is said to him breaks off what is said over the fence, and not the other way round", () => {
    const { v, laid } = listener();
    const people = createPeople(v, textures.seeded(3));
    const from = (hz: number) => () => ({ pan: 0, vol: 1, hz });
    const go = (a: number, b: number) => {
      for (let t = a; t < b; t += 0.05) people.step(t);
    };
    go(0, 0.1);
    people.say("a", "Det blir nog fint väder, det blir det ju alltid.", 4, from(1000), { aside: true });
    people.say("b", "Jaså, tror du det, ja det kan man ju tro.", 4, from(1001), { aside: true, after: 0.5 });
    go(0.1, 1.5);
    expect(new Set(laid.map((l) => l.hz))).toEqual(new Set([1000, 1001]));
    people.say("Barbro", "Den där är inte till salu. Allt annat är det.", 3, from(3000));
    laid.length = 0;
    go(1.8, 6);
    expect(new Set(laid.map((l) => l.hz))).toEqual(new Set([3000]));
    people.say("Barbro", "Jo, förresten, den är också till salu.", 3, from(3000));
    people.say("a", "Nej men hej, är du här?", 2, from(1000), { aside: true });
    laid.length = 0;
    go(6, 10);
    expect(new Set(laid.map((l) => l.hz))).toEqual(new Set([1000, 3000]));
  });

  it("the moped is kicked, pulls, rolls and stops, and leaves nothing standing behind it", async () => {
    const { c, audio, wrong, now, go } = await ashore();
    // It has come with the rest, so it is there for the first kick.
    await go(6);
    const p: [number, number, number] = [39, 3, -60];
    const ride = async (s: number, how: (k: number) => { revs: number; gas: number; speed: number } | null) => {
      for (let i = 0; i < s * 20; i++) {
        const m = how(i / (s * 20));
        c.pass(0.05);
        audio.moped(m && { p, on: "stone", ...m });
        audio.update(walk({ dt: 0.05, time: now() }));
        await flush();
      }
    };
    const before = c.sources.length;
    await ride(0.1, () => ({ revs: 0, gas: 0, speed: 0 }));
    const mine = c.sources.slice(before).filter((s) => s.loop);
    // Four ways of firing and what is loose: and one kick.
    expect(mine).toHaveLength(5);
    expect(c.sources.slice(before).some((s) => !s.loop && Math.abs(s.offset - STRIPS.moped.cuts.kick[0]) < 1e-6)).toBe(true);
    const turns = [25, 52, 104, 78];
    const rates = () => mine.slice(0, 4).map((s, i) => s.playbackRate.value * turns[i]);
    await ride(2, () => ({ revs: 0, gas: 0, speed: 0 }));
    const idle = rates()[0];
    expect(idle).toBeGreaterThan(20);
    expect(idle).toBeLessThan(28);
    await ride(4, (k) => ({ revs: k, gas: 1, speed: 12 * k }));
    // All of them agree on how fast it turns, or are not heard: it never sounds like two mopeds.
    expect(rates()[2]).toBeGreaterThan(105);
    expect(rates()[2]).toBeLessThan(125);
    await ride(2, () => ({ revs: 0.5, gas: 0, speed: 6 }));
    expect(rates()[3]).toBeGreaterThan(60);
    expect(rates()[3]).toBeLessThan(80);
    audio.bump(p, 0.8);
    audio.moped(null);
    c.pass(2);
    await go(1);
    expect(mine.every((s) => s.until < c.currentTime)).toBe(true);
    // What it does besides is in its own events. That it started or flew is heard already.
    for (const did of ["touch", "bump", "hop", "scrape", "skid", "crash", "cough", "start", "stop", "jump", "gone"] as const) {
      c.pass(3);
      const from = c.sources.length;
      audio.update(walk({ time: now(), events: [{ k: "moped", did, pos: p, v: [0, 0, 0], on: "stone", hard: 6, length: 0, height: 0, seconds: 0 }] }));
      const some = ["touch", "bump", "hop", "scrape", "skid", "crash", "cough"].includes(did);
      expect(c.sources.length > from, did).toBe(some);
    }
    audio.moped({ p, revs: Number.NaN, gas: Number.NaN, speed: Number.NaN });
    await ride(0.2, () => ({ revs: 1, gas: 1, speed: 12 }));
    audio.moped(null);
    expect(wrong).toEqual([]);
  });

  it("the new files are all there, small, and what the table says", () => {
    let bytes = 0;
    for (const name of ASHORE) {
      const { url, seconds } = fileOf(name);
      const file = join(PUBLIC, url);
      expect(existsSync(file), url).toBe(true);
      const b = readFileSync(file);
      bytes += b.length;
      let i = b.toString("latin1", 0, 3) === "ID3" ? 10 + ((b[6] << 21) | (b[7] << 14) | (b[8] << 7) | b[9]) : 0;
      while (b[i] !== 0xff || (b[i + 1] & 0xe0) !== 0xe0) i++;
      const half = ((b[i + 1] >> 3) & 3) === 2 ? 2 : ((b[i + 1] >> 3) & 3) === 0 ? 4 : 1;
      expect([44100, 48000, 32000][(b[i + 2] >> 2) & 3] / half, name).toBe(SHAPE[name].rate);
      expect(b[i + 3] >> 6, `${name} is for one ear`).toBe(3);
      expect(seconds).toBeGreaterThan(5);
    }
    expect(bytes).toBeLessThan(2.5e6);
    for (const [name, strip] of Object.entries(STRIPS)) {
      const cuts = Object.entries(strip.cuts).sort((a, b) => a[1][0] - b[1][0]);
      cuts.forEach(([cut, [at, long]], i) => {
        expect(at, `${name} ${cut}`).toBeGreaterThan(CLICK);
        expect(long, `${name} ${cut}`).toBeGreaterThan(0.02);
        expect(at + long, `${name} ${cut}`).toBeLessThanOrEqual(i + 1 < cuts.length ? cuts[i + 1][1][0] : strip.seconds);
      });
    }
    const credits = readFileSync(join(PUBLIC, "dyning/sound/credits.txt"), "utf8");
    expect(credits).toContain("AGFX");
    expect(credits).toContain("Creative Commons Attribution 3.0");
    expect(credits).toContain("The above copyright notice and this permission notice shall be\nincluded in all copies");
  });

  it("finds the click at the head of a strip, wherever the browser put it", () => {
    const strip = (at: number) => {
      const x = new Float32Array(16000);
      x[Math.round(at * 16000)] = 0.8;
      return { sampleRate: 16000, getChannelData: () => x } as unknown as AudioBuffer;
    };
    expect(lateness(strip(CLICK))).toBeCloseTo(0, 3);
    expect(lateness(strip(CLICK + 0.047))).toBeCloseTo(0.047, 3);
    expect(lateness(strip(CLICK - 0.026))).toBeCloseTo(-0.026, 3);
    expect(lateness(strip(0.9))).toBe(0);
  });
});

describe("the errands", () => {
  it("are heard and no more than that: the record when it has got there, one mew, some of the oranges, two bare feet to a stride", () => {
    const played: { strip: string; name: string; at: number }[] = [];
    let now = 10;
    const v = { piece: (strip: string, name: string) => (played.push({ strip, name, at: now }), true) } as unknown as Voices;
    const asked: string[] = [];
    const ear = createErrant(v, { request: (name) => void asked.push(name) }, () => ({ away: 3, pan: 0, vol: 0.7, hz: 9000 }), textures.seeded(3));
    const list = Array.from({ length: 14 }, (_, i) => ({ p: [i, 0, 0] as V3, v: [0, 0, 0] as V3, state: "rolls" }));
    const cat = { p: [1, 0, 0] as V3, huff: false };
    const racer = { p: [2, 0, 0] as V3, runs: true, pose: { stride: 0 } };
    // Two had got there before he was looked at: those are no news.
    const e = { aired: 2, cat, fruit: { list }, racer };
    for (let i = 0; i < 240; i++) {
      now += 1 / 60;
      // Each falls for a third of a second and comes down on a step, each in its own time.
      list.forEach((o, k) => (o.v[1] = 0.7 - (((i + k * 3) % 20) * 9.81) / 60));
      cat.huff = i > 60 && i < 200;
      racer.pose.stride += 2.6 / 60;
      if (i === 100) e.aired = 3;
      ear.step(e, now);
    }
    expect(asked).toEqual(["Fyren blinkar"]);
    expect(played.filter((n) => n.name === "cat-1").length).toBe(1);
    const of = (strip: string) => played.filter((n) => n.strip === strip);
    expect(of("near").length).toBeGreaterThan(12);
    expect(of("near").length).toBeLessThanOrEqual(40);
    expect(Math.abs(of("feet").length - 2 * 2.6 * 4)).toBeLessThan(2);
    for (const strip of ["near", "feet"]) of(strip).forEach((n, i, all) => i > 0 && expect(n.name, strip).not.toBe(all[i - 1].name));
  });
});

describe("the radio", () => {
  const KEY = new Set([1, 2, 4, 6, 7, 9, 11]);

  it.each(STATIONS.map((s) => s.id))("%s plays more than eight minutes before it comes round, two tunes or more, each with a form", (id) => {
    const p = programOf(id);
    expect(p.seconds).toBeGreaterThan(480);
    expect(p.names.length).toBeGreaterThanOrEqual(2);
    p.names.forEach((_, k) => {
      const parts = p.slots.filter((s) => s.tune === k && s.bar).map((s) => s.bar!.part);
      for (const part of ["I", "A", "B", "S", "E"]) expect(parts, `${id} ${k}`).toContain(part);
      expect(parts[0]).toBe("I");
      expect(parts[parts.length - 1]).toBe("E");
    });
    // Somebody speaks between them, for some seconds.
    const said = p.slots.filter((s) => s.said);
    expect(said.length).toBe(p.names.length);
    for (const s of said) expect(s.seconds).toBeGreaterThan(5);
    let t = 0;
    for (const s of p.slots) {
      expect(s.start).toBeCloseTo(t, 6);
      expect(p.at(t + 0.001)).toBe(p.slots.indexOf(s));
      t += s.seconds;
    }
  });

  it.each(STATIONS.map((s) => s.id))("%s never leaves the key of the island, and no string is stretched far from where it was recorded", (id) => {
    const p = programOf(id);
    for (let round = 0; round < 2; round++)
      p.slots.forEach((s, i) => {
        const notes = notesOf(id, i, round);
        // Only the last chord of a tune is left alone to ring.
        if (!(s.bar?.part === "E" && s.bar.n === s.bar.of - 1)) expect(notes.length, `${i}`).toBeGreaterThan(0);
        for (const n of notes) {
          expect(n.at).toBeGreaterThanOrEqual(0);
          expect(n.at).toBeLessThan(s.seconds + 1.6);
          expect(n.vol).toBeGreaterThan(0);
          expect(n.vol).toBeLessThan(1.3);
          if ("midi" in n) expect(KEY.has(((n.midi % 12) + 12) % 12), `${p.names[s.tune]} ${s.bar?.part} ${n.inst} ${n.midi}`).toBe(true);
        }
      });
  });

  it("is not the same evening twice: the solos and the hands are new the second time round, the tunes are not", () => {
    const p = programOf("kvall");
    const lead = (i: number, round: number) => JSON.stringify(notesOf("kvall", i, round).filter((n) => "midi" in n && n.inst === "marimba").map((n) => ("midi" in n ? n.midi : 0)));
    const theme = p.slots.findIndex((s) => s.bar?.part === "A" && s.bar.n === 0);
    const solo = p.slots.findIndex((s) => s.bar?.part === "S" && s.bar.n === 0);
    expect(lead(theme, 0)).toBe(lead(theme, 1));
    expect(JSON.stringify(notesOf("kvall", solo, 0))).not.toBe(JSON.stringify(notesOf("kvall", solo, 1)));
    expect(JSON.stringify(notesOf("kvall", solo, 1))).toBe(JSON.stringify(notesOf("kvall", solo, 1)));
  });

  /** A radio with nobody behind it: what is laid, and when. */
  function set() {
    const laid: { name: string; at: number; bus?: string }[] = [];
    /** How often everything on the air was stopped. */
    const hushed = { n: 0 };
    let now = 10;
    const v = {
      piece: (_s: string, name: string, o: { at?: number; bus?: string } = {}) => (laid.push({ name, at: now + (o.at ?? 0), bus: o.bus }), true),
      tape: () => {},
      tone: () => {},
      hush: () => hushed.n++,
      get now() {
        return now;
      },
    } as unknown as Voices;
    const radio = createRadio(v, textures.seeded(4), () => false);
    const n = makeNearby();
    const out: Speaker = { vol: 0, pan: 0, low: 0, high: 0, air: 0 };
    n.foot = true;
    const stand = (x: number, y: number, z: number, hour = 12) => {
      n.ear[0] = n.man[0] = x;
      n.ear[1] = n.man[1] = y;
      n.ear[2] = n.man[2] = z;
      n.hour = hour;
    };
    const go = (s: number) => {
      for (let i = 0; i < s * 20; i++) {
        now += 0.05;
        radio.step(now, n, out);
      }
    };
    return { radio, laid, hushed, out, stand, go, now: () => now };
  }

  it("puts a record on when somebody has brought one: the needle first, then the tune from its first bar, whoever has been at the dial", () => {
    const r = set();
    r.radio.know({ ...noLand(), spots: [{ id: "radio", k: "radio", p: [0, 3, -600], yaw: 0 }] });
    r.stand(4, 3, -600);
    r.go(6);
    expect(r.radio.station).toBe("surf");
    expect(r.radio.tune("radio", null)).toBe("kvall");
    r.go(2);
    const p = programOf("surf");
    const first = notesOf(
      "surf",
      p.slots.findIndex((s) => p.names[s.tune] === "Fyren blinkar"),
      0,
    );
    // Once from the other station, and once while it is on already.
    for (let time = 0; time < 2; time++) {
      const from = r.laid.length;
      const at = r.now();
      const hushed = r.hushed.n;
      r.radio.request("Fyren blinkar");
      r.go(6);
      expect(r.radio.station).toBe("surf");
      expect(r.radio.tuneName).toBe("Fyren blinkar");
      expect(r.hushed.n).toBe(hushed + 1);
      const played = r.laid.slice(from, from + first.length);
      expect(played[0].at - at).toBeGreaterThan(1.1);
      expect(played[0].at - at).toBeLessThan(1.4 + first[0].at);
      first.forEach((n, i) => expect(played[i].at - played[0].at).toBeCloseTo(n.at - first[0].at, 3));
    }
    // What nobody has is not looked for.
    const hushed = r.hushed.n;
    r.radio.request("Den som ingen har");
    r.go(1);
    expect(r.hushed.n).toBe(hushed);
    expect(r.radio.tuneName).toBe("Fyren blinkar");
  });

  it("stands where the island says it does: who has one, who plays himself, and where the party is", () => {
    const r = set();
    const spot = (id: string, k: SpotKind, x: number, z: number, note?: string): Spot => ({ id, k, p: [x, 3, z], yaw: 0, ...(note ? { note } : {}) });
    const floor = Array.from({ length: 8 }, (_, i) => spot(`dans-${i}`, "dance", 86 + i, -66));
    r.radio.know({
      ...noLand(),
      spots: [spot("baren-radion", "radio", 122, -69), spot("bradgarden-radion", "radio", 15, -80), spot("skalen-radio", "radio", -20, -189), ...floor, spot("dans-skivor", "work", 78, -67, "skivor"), spot("tree-dance", "dance", -209, -162), spot("torget-musik", "play", 0, -400, "gitarr")],
    });
    // The shop keeps to its own, whatever the hour; the bar goes with it.
    r.stand(15, 4, -78, 21);
    r.go(2);
    expect(r.radio.station).toBe("surf");
    r.stand(122, 4, -67, 21);
    r.go(2);
    expect(r.radio.station).toBe("kvall");
    // A guitar on somebody's knee: only strings, and nobody turns his dial.
    r.stand(0, 4, -398, 21);
    r.go(2);
    r.laid.length = 0;
    r.go(60);
    expect(r.laid.length).toBeGreaterThan(20);
    expect(r.laid.every((l) => l.name.startsWith("steel-"))).toBe(true);
    r.stand(0, 4, -398, 7);
    r.go(2);
    expect(r.radio.station).toBeNull();
    // The party is where most of them dance, and comes from the stage.
    r.radio.party(true);
    r.stand(78, 4.4, -66, 22);
    r.go(2);
    expect(r.radio.station).toBe("surf");
    const there = r.out.vol;
    expect(there).toBeGreaterThan(1.8);
    r.stand(98, 4, -66, 22);
    r.go(2);
    expect(r.out.vol).toBeGreaterThan(0.5);
    expect(r.out.vol).toBeLessThan(there);
    r.stand(-209, 4, -162, 22);
    r.go(2);
    expect(r.out.vol).toBeLessThan(0.1);
  });

  it("is heard by the bar and not up the mountain, one station at a time, and gives way to a louder one", () => {
    const r = set();
    r.stand(-160, 250, -620);
    r.go(3);
    expect(r.radio.station).toBeNull();
    expect(r.laid).toHaveLength(0);
    r.stand(120, 4, -65);
    r.go(3);
    expect(r.radio.station).toBe("surf");
    expect(r.out.vol).toBeGreaterThan(0.3);
    expect(r.radio.heard).toBe(1);
    const beside = r.out.vol;
    r.stand(104, 4, -64);
    r.go(1);
    expect(r.out.vol).toBeLessThan(0.6 * beside);
    // The hour turns the bar's dial, until somebody else does.
    r.stand(120, 4, -65, 20);
    r.go(2);
    expect(r.radio.station).toBe("kvall");
    expect(r.radio.tune("bar", null)).toBe("natt");
    r.go(2);
    expect(r.radio.station).toBe("natt");
    // His own phone, on the mountain; and the party drowns it.
    r.stand(-160, 250, -620);
    r.radio.phone("kvall");
    r.go(2);
    expect(r.radio.station).toBe("kvall");
    r.radio.party(true, [-160, 250, -615]);
    r.go(2);
    expect(r.radio.station).toBe("surf");
    r.radio.party(false);
    r.radio.phone(null);
    r.go(2);
    expect(r.radio.station).toBeNull();
  });

  it("leaves the ear to the game's own music until it really is heard", () => {
    const r = set();
    // On his porch, sixteen metres from the hammock: one knows it is there, no more.
    r.stand(-69, 5, -56);
    r.go(2);
    expect(r.radio.heard).toBeLessThan(0.3);
    r.stand(-74, 3, -43);
    r.go(2);
    expect(r.radio.heard).toBe(1);
  });

  it("goes on without a break when the next set has the same station on", () => {
    const r = set();
    const spot = (id: string, x: number): Spot => ({ id, k: "radio", p: [x, 3, -600], yaw: 0 });
    r.radio.know({ ...noLand(), spots: [spot("bradgarden-a", 0), spot("bradgarden-b", 24)] });
    r.stand(0, 4, -600);
    r.go(3);
    expect(r.radio.station).toBe("surf");
    r.hushed.n = 0;
    const from = r.laid.length;
    const pan = r.out.pan;
    for (let x = 0; x <= 24; x += 0.5) {
      r.stand(x, 4, -600);
      r.go(0.25);
      expect(r.out.vol).toBeGreaterThan(0.1);
    }
    expect(r.hushed.n).toBe(0);
    expect(r.laid.length - from).toBeGreaterThan(40);
    expect(r.radio.station).toBe("surf");
    expect(Math.abs(r.out.pan - pan)).toBeLessThan(0.5);
  });

  it("goes on with nobody there: he comes back to a later bar of the same tune", () => {
    const stays = set();
    const goes = set();
    for (const r of [stays, goes]) {
      r.stand(36, 4, -64);
      r.go(6);
    }
    const before = goes.laid.length;
    goes.stand(-160, 250, -620);
    stays.go(30);
    goes.go(30);
    // Nothing is laid while nobody hears it.
    expect(goes.laid.length - before).toBeLessThan(40);
    goes.stand(36, 4, -64);
    stays.go(20);
    goes.go(20);
    const late = (r: ReturnType<typeof set>) => r.laid.filter((n) => n.at > 49 && n.at < 65).map((n) => `${n.name} ${n.at.toFixed(3)}`);
    expect(late(goes).length).toBeGreaterThan(40);
    expect(late(goes)).toEqual(late(stays));
  });

  it("lays every note a moment ahead and none in the past, for ten minutes", () => {
    const r = set();
    r.stand(36, 4, -64);
    let last = 0;
    for (let i = 0; i < 600; i++) {
      const from = r.laid.length;
      const now = r.now();
      r.go(1);
      for (const n of r.laid.slice(from)) {
        expect(n.at).toBeGreaterThanOrEqual(now);
        expect(n.at).toBeLessThan(now + 1 + 3);
        expect(n.bus).toBe("radio");
      }
      last = r.laid.length;
    }
    expect(last).toBeGreaterThan(4000);
  });
});

describe("when there is more to play than there are voices", () => {
  const BUSES: readonly Bus[] = ["music", "fx", "wet", "nature", "outside", "deep", "ui", "land", "radio"];
  /** Voices alone, with one thing to strike that rings for two seconds. */
  function choir() {
    const c = new FakeContext("running");
    const each = <T>(of: () => T) => Object.fromEntries(BUSES.map((b) => [b, of()])) as Record<Bus, T>;
    const bar = c.createBuffer(1, 2 * c.sampleRate, c.sampleRate);
    const v = createVoices(c as unknown as BaseAudioContext, each(() => c.createGain() as unknown as AudioNode), each(() => 1), new Map((["marimba", "kalimba", "tongue", "pad", "brush"] as const).map((k) => [k, bar as unknown as AudioBuffer])) as ReadonlyMap<TapeName, AudioBuffer>, () => 0.5);
    const sounding = () => c.sources.filter((s) => s.from <= c.currentTime && s.until > c.currentTime).length;
    return { c, v, sounding };
  }

  it("the oldest string is stopped for the next note, and no drum is left out", () => {
    const { c, v, sounding } = choir();
    for (let i = 0; i < 80; i++) {
      // Laid a moment ahead, as the stations do it.
      v.strike("marimba", 62, 0.5, { bus: "radio", at: 0.12 });
      c.pass(0.05);
      expect(sounding()).toBeLessThanOrEqual(18);
    }
    expect(c.sources).toHaveLength(80);
    // Nobody is cut short before he has been heard, and whoever is stopped is turned down first.
    for (const s of c.sources) expect(s.until - s.from).toBeGreaterThan(0.2);
    const early = c.sources.filter((s) => s.until - s.from < 1.5);
    expect(early.length).toBeGreaterThan(40);
    const downs = c.nodes.flatMap((n) => ("gain" in n ? (n as unknown as { gain: FakeParam }).gain.calls.filter(([how, to]) => how === "target" && to === 0) : []));
    expect(downs).toHaveLength(early.length);
  });

  it("a wave takes its voices from the music, and there are never more than there may be", () => {
    const { c, v, sounding } = choir();
    for (let i = 0; i < 16; i++) v.strike("marimba", 62, 0.5, { bus: "music" });
    c.pass(0.2);
    // Sixteen notes ring. Now everything happens at once.
    for (let i = 0; i < 40; i++) v.strike("marimba", 50, 0.5, { bus: "fx" });
    c.pass(0.001);
    expect(sounding()).toBeLessThanOrEqual(MAX_VOICES);
    expect(c.sources.length - 16).toBeGreaterThanOrEqual(20);
    c.pass(0.1);
    // Some of the notes have gone, and what happens then is heard.
    expect(c.sources.slice(0, 16).filter((s) => s.until <= c.currentTime).length).toBeGreaterThanOrEqual(6);
    const before = c.sources.length;
    v.strike("marimba", 50, 0.5, { bus: "fx" });
    expect(c.sources.length).toBe(before + 1);
  });

  it("the tune of a ride is heard whole: the chords that die away give up their places", () => {
    const { c, v, sounding } = choir();
    const composer = createComposer(textures.seeded(3));
    const ride: Mood = { riding: true, flow: 1, tube: 0, hush: 0, night: 0 };
    const out: Note[] = [];
    let asked = 0;
    for (let i = 0; i < 600; i++) {
      for (const n of composer.step(ride, out)) {
        const at = 0.2 + n.at;
        asked += n.v === "hold" ? n.notes.length : 1;
        if (n.v === "hold") {
          v.release(n.let, at);
          v.hold(n.notes, { vol: n.vol, rise: n.rise, at });
        } else if (n.v === "brush") v.tape("brush", { vol: n.vel, dur: n.dur, rate: n.rate, at, bus: "music" });
        else v.strike(n.v, n.midi, n.vel, { at, bus: "music", short: n.short });
      }
      c.pass(STEP_S);
      expect(sounding()).toBeLessThanOrEqual(20);
    }
    expect(asked).toBeGreaterThan(800);
    expect(c.sources).toHaveLength(asked);
  });

  it("what is laid ahead takes nobody's place before it begins: a tune is heard to its end", () => {
    const { c, v } = choir();
    // All but six voices sound, for two seconds. Somebody wins something: his tune comes after them.
    const many = MAX_VOICES - 6;
    for (let i = 0; i < many; i++) v.strike("marimba", 62, 0.5, { bus: "fx" });
    for (let i = 0; i < 20; i++) v.strike("marimba", 62, 0.5, { bus: "land", at: 2.1 + 0.1 * i });
    expect(c.sources).toHaveLength(many + 20);
    expect(together(c)).toBe(many);
    // Ten more at once would be four too many now, and they are.
    for (let i = 0; i < 10; i++) v.strike("marimba", 62, 0.5, { bus: "fx" });
    expect(c.sources).toHaveLength(MAX_VOICES + 20);
    // And beside the tune there is room later, though now there is none.
    for (let i = 0; i < 30; i++) v.strike("marimba", 62, 0.1, { bus: "fx", at: 3.05 });
    expect(together(c)).toBe(MAX_VOICES);
    expect(c.sources.length).toBeLessThanOrEqual(2 * MAX_VOICES);
  });

  it("a new place has a tune of its own, and two close together are one arrival", () => {
    let now = 100;
    const struck: { what: string; midi: number; vel: number }[] = [];
    const v = { get now() { return now; }, strike: (what: string, midi: number, vel: number) => struck.push({ what, midi, vel }) } as unknown as Voices;
    const s = createSounds(v, textures.seeded(1));
    const come = () => {
      struck.length = 0;
      s.play({ k: "place", first: true });
      return struck.map((n) => n.midi);
    };
    const one = come();
    now += 60;
    const two = come();
    expect(two).not.toEqual(one);
    now += 4;
    const three = come();
    expect(three.length).toBeLessThan(two.length / 2);
    expect(struck.every((n) => n.vel < 0.3)).toBe(true);
    // Whatever way it goes, it stays on the five notes.
    for (let i = 0; i < 6; i++) {
      now += 60;
      for (const n of come()) expect(FIVE).toContain((n - HOME + 60) % 12);
    }
  });

  it("no lip lands twice running at the same pace", () => {
    const cuts: { what: string; rate: number }[] = [];
    const v = { now: 100, strike: () => {}, tape: () => {}, tone: () => {}, cut: (what: string, o: { rate: number }) => cuts.push({ what, rate: o.rate }) > 0 } as unknown as Voices;
    const s = createSounds(v, textures.seeded(1));
    for (let i = 0; i < 60; i++) s.play({ k: "boom", size: 0.3, away: 20, pan: 0, crack: 0.4 });
    expect(new Set(cuts.map((q) => q.what)).size).toBe(2);
    cuts.forEach((q, i) => {
      if (i > 0 && q.what === cuts[i - 1].what) expect(Math.abs(Math.log2(q.rate / cuts[i - 1].rate)), String(i)).toBeGreaterThan(0.03);
    });
  });

  it("the light comes on once when the lip opens and shuts on him", () => {
    let now = 100;
    let struck = 0;
    let air = 0;
    const v = { get now() { return now; }, strike: () => struck++, tape: () => air++, cut: () => true, tone: () => {} } as unknown as Voices;
    const s = createSounds(v, textures.seeded(1));
    const out = (seconds: number, later: number) => {
      now += later;
      struck = air = 0;
      createPhrase()
        .sing([{ k: "barrel-out", seconds }], [])
        .forEach((q) => s.play(q));
      expect(air).toBeGreaterThan(0);
      return struck;
    };
    const tune = out(2.8, 0);
    expect(tune).toBeGreaterThan(6);
    // A quarter of a second behind the lip, half a second later: air. A real one so soon is another matter, and so is a glance a minute later.
    expect(out(0.26, 0.5)).toBe(0);
    expect(out(2.9, 2.9)).toBeGreaterThan(6);
    expect(out(0.26, 60)).toBeGreaterThan(3);
  });
});

describe("leaving", () => {
  it("closes the context, stops the timer, and nothing plays after it", () => {
    const r = rig({ full: true });
    const c = r.begin();
    r.audio.play({ k: "start" });
    r.audio.dispose();
    r.audio.dispose();
    expect(c.state).toBe("closed");
    expect(r.timers.size).toBe(0);
    const before = c.sources.length;
    for (const s of c.sources) expect(s.until).toBeLessThan(Infinity);
    EVERY_CUE.forEach((q) => r.audio.play(q));
    r.audio.update(frame({ events: EVERY_EVENT }));
    r.audio.setMuted(true);
    r.audio.setMuted(false);
    r.audio.setMusic(false);
    r.audio.wake();
    r.audio.unlock();
    expect(c.sources).toHaveLength(before);
    expect(r.contexts).toHaveLength(1);
    expect(r.wrong).toEqual([]);
  });

  it("costs nothing if there was never a sound", () => {
    const r = rig();
    r.audio.dispose();
    r.audio.unlock();
    expect(r.contexts).toHaveLength(0);
    expect(r.timers.size).toBe(0);
  });
});
