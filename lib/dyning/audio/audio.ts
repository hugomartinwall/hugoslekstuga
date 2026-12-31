/**
 * The sound of Dyning: a real sea, real birds and a real wind, on a body
 * that is worked out as it goes.
 *
 * Nothing is heard until the first touch or key of the visit: `unlock()`
 * makes the AudioContext inside that gesture (a phone refuses sound made
 * any other way) and wakes it after a hidden tab.
 *
 * It is made twice. The synthesis needs no file: its loops are worked out
 * in script (textures.ts), a few milliseconds at a time from the moment
 * the game is made, and by the first press there is a whole sea. The
 * recordings (recordings.ts, public/dyning/sound/) are fetched from this
 * site once the game is running and somebody is listening, one at a time
 * (library.ts), and each takes over from what was standing in for it
 * within a few seconds. One that never comes is not missed: the synthesis
 * goes on. What stays worked out for good is what has to follow the ride
 * to the hair, or never was a recording: the weight of the lip, the pipe
 * of the barrel, the jet, everything struck, the music.
 *
 * Once a frame `update()` listens (hear.ts), turns the standing sounds
 * towards what it heard (graph.ts) and plays what just happened
 * (cues.ts, sounds.ts). The music and the birds are laid a quarter of a
 * second ahead on the context's own clock; a timer only wakes the
 * scheduler. If the frames stop coming, or the time in them stands still,
 * it is a pause: the ride lies down by itself and the sea goes on.
 *
 * The mute is held here; its key is read and written by the app layer.
 * Muted, the context is put to sleep, so silence costs nothing.
 * `dispose()` stops the timer, calls off what is being fetched and closes
 * the context: browsers cap live contexts, and a route that mounts twice
 * under StrictMode must not keep one per mount.
 */
import type { World } from "../sea/field";
import type { Frame, QualityTier } from "../types";
import { createPhrase, type Cue, type RideSound } from "./cues";
import { createGraph, LEVELS, toBuffer, type Graph, type Levels } from "./graph";
import { createEar, makeHearing } from "./hear";
import { createLibrary, loadFile, rateIn, ROOM, ROOM_LOW, unpackIn, type RecordName } from "./library";
import { createComposer, STEP_S, type Note } from "./music";
import { createNature } from "./nature";
import { createSounds, type Sounds } from "./sounds";
import {
  echoAt,
  makeAir,
  makeBrush,
  makeChurn,
  makeCreak,
  makeFizz,
  makeGlass,
  makeGlugs,
  makeHiss,
  makeInsects,
  makeKalimba,
  makeLaps,
  makeMarimba,
  makePad,
  makeTongue,
  makeTube,
  seeded,
  type Tape,
} from "./textures";
import { createVoices, type TapeName, type Voices } from "./voices";

export { createPhrase } from "./cues";
export type { Cue, RideSound, Sound } from "./cues";

export type DyningAudio = {
  /** The first touch or key, and every one after: make the context once, and wake it if the browser put it to sleep. */
  unlock(): void;
  /** Has a context been made? */
  readonly started: boolean;
  readonly muted: boolean;
  setMuted(m: boolean): void;
  setMusic(on: boolean): void;
  /** Once a drawn frame: everything that sounds follows this. The frame's events are played here; do not play them again. */
  update(frame: Frame): void;
  /** One interface sound, now. */
  play(cue: Cue): void;
  /** A hidden tab: let the context sleep. `unlock` or `wake` brings it back. */
  sleep(): void;
  wake(): void;
  /** Stop everything and close the context. Nothing plays after this. Safe to call twice. */
  dispose(): void;
};

export type AudioOptions = {
  /**
   * The unpacked world file, or how to get it once it has loaded. With it
   * the whole coast is heard, each reef when its own wave lands, and the
   * birds know where the shore is. Without it there is only what the
   * frame says.
   */
  world?: World | null | (() => World | null);
  /** "low" keeps the echo of the bay short, and the recordings to the ones that are always heard. */
  quality?: QualityTier;
  /** The faders, for a bench that wants to hear one thing alone. */
  levels?: Partial<Levels>;
  /** Makes the context: the browser's AudioContext unless a test hands in its own. Null where there is none. */
  make?: () => AudioContext | null;
  /** The timer, and how to stop it: the window's unless a test hands in its own. */
  every?: (fn: () => void, ms: number) => number;
  stop?: (id: number) => void;
  /** Fetches a recording: from this site unless a test hands in its own. */
  load?: (url: string, signal: AbortSignal) => Promise<ArrayBuffer>;
  /** Unpacks it: the browser does unless a test does. */
  unpack?: (ctx: BaseAudioContext, name: RecordName, bytes: ArrayBuffer) => Promise<AudioBuffer>;
  /** Milliseconds one tick may spend on making loops. */
  budget?: number;
  /** For a run that is the same every time. */
  seed?: number;
  /** Told of anything that went wrong. The game never is: it plays on in silence. */
  report?: (e: unknown) => void;
};

/** The level everything leaves at, after the squeeze has lifted it. */
const VOLUME = 0.82;
/** How far ahead notes are laid, s, and how often the timer looks, ms. */
const AHEAD_S = 0.25;
const TICK_MS = 50;
/** The standing sounds are turned this often at most, s: they are eased over longer than that. */
const TURN_S = 0.024;
/** No news of the sea for this long, s, and it is a pause. */
const STILL_S = 0.35;
/** An echo is worked over by the browser when it is handed in, for longer than a press should take: these wait for a tick each. */
const ECHOES: ReadonlySet<TapeName> = new Set<TapeName>(["air", "tube"]);

/** The browser's context (its type is inferred: nothing at a module's top level names a page global). */
function browserContext() {
  const scope = window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext };
  const Make = scope.AudioContext ?? scope.webkitAudioContext;
  // A game that draws a sea has better uses for the main thread than feeding tiny buffers: a little slack, no crackle.
  return Make ? new Make({ latencyHint: "balanced" }) : null;
}

export function createAudio(opts: AudioOptions = {}): DyningAudio {
  const make = opts.make ?? browserContext;
  const every = opts.every ?? ((fn: () => void, ms: number) => window.setInterval(fn, ms));
  const stop = opts.stop ?? ((id: number) => window.clearInterval(id));
  const budget = opts.budget ?? 4;
  const levels: Levels = { ...LEVELS, ...opts.levels };
  const world = () => (typeof opts.world === "function" ? opts.world() : (opts.world ?? null));
  const rand = seeded(opts.seed ?? Math.floor(Math.random() * 0xffffffff));
  /** A sound that fails is a sound not heard; the game goes on. */
  const shrug = (e: unknown) => opts.report?.(e);

  let ctx: AudioContext | null = null;
  let graph: Graph | null = null;
  let voices: Voices | null = null;
  let sounds: Sounds | null = null;
  let muted = false;
  let musicOn = true;
  let asleep = false;
  let disposed = false;
  let timer = -1;

  // ── The raw material ───────────────────────────────────────────────
  // What the first press may ask for comes first.
  const recipes: [TapeName, () => Tape | Generator<void, Tape>][] = [
    ["marimba", () => makeMarimba(rand)],
    ["kalimba", () => makeKalimba(rand)],
    ["tongue", () => makeTongue(rand)],
    ["churn", () => makeChurn(rand)],
    ["hiss", () => makeHiss(rand)],
    ["air", () => makeAir(rand, opts.quality === "low" ? 0.9 : 1.5)],
    ["pad", () => makePad(rand)],
    ["laps", () => makeLaps(rand)],
    ["fizz", () => makeFizz(rand)],
    ["glugs", () => makeGlugs(rand)],
    ["tube", () => makeTube(rand)],
    ["glass", () => makeGlass(rand)],
    ["brush", () => makeBrush(rand)],
    ["creak", () => makeCreak(rand)],
    ["insects", () => makeInsects(rand)],
  ];
  /** Made, but no context to play it in yet. */
  const waiting: [TapeName, Tape][] = [];
  const buffers = new Map<TapeName, AudioBuffer>();
  let making: Generator<void, Tape> | null = null;

  function done(name: TapeName, tape: Tape): void {
    if (!ctx || !graph) {
      waiting.push([name, tape]);
      return;
    }
    const b = toBuffer(ctx, ECHOES.has(name) ? echoAt(tape, ctx.sampleRate) : tape);
    buffers.set(name, b);
    graph.begin(name, b);
  }

  /** Make a little more, for at most `ms`. */
  function work(ms: number): void {
    const from = performance.now();
    while (recipes.length > 0) {
      const [name, recipe] = recipes[0];
      if (!making) {
        const made = recipe();
        if ("next" in made) making = made;
        else {
          recipes.shift();
          done(name, made);
        }
      } else {
        const step = making.next();
        if (step.done) {
          making = null;
          recipes.shift();
          done(name, step.value);
        }
      }
      if (performance.now() - from >= ms) return;
    }
  }

  // ── The recordings ─────────────────────────────────────────────────
  const recorded = new Map<RecordName, AudioBuffer>();
  const library = createLibrary({
    load: opts.load ?? loadFile,
    rate: (name) => (ctx ? rateIn(ctx, name) : 0),
    unpack: (name, bytes) => (ctx ? (opts.unpack ?? unpackIn)(ctx, name, bytes) : Promise.reject(new Error("dyning: no context"))),
    arrive(name, buffer) {
      if (!graph) return;
      recorded.set(name, buffer);
      graph.record(name, buffer);
    },
    report: shrug,
    room: opts.quality === "low" ? ROOM_LOW : ROOM,
  });
  /** Has the sea been drawn? Until then every byte belongs to the picture. */
  let drawn = false;
  /** Most of them are heard everywhere. The others are fetched the first time there is something to hear. */
  function needed(name: RecordName): boolean {
    if (name === "day") return hearing.birds > 0.04;
    if (name === "night") return hearing.insects > 0.02;
    if (name === "brook") return hearing.falls > 0.02;
    return true;
  }

  // ── What is heard ──────────────────────────────────────────────────
  const ear = createEar(world);
  const hearing = makeHearing();
  const phrase = createPhrase();
  const heard: RideSound[] = [];
  const composer = createComposer(rand);
  const nature = createNature(rand);
  const notes: Note[] = [];
  /** A press can be asked for its sound before the context it started is running: the last one waits for it. */
  let late: Cue | null = null;
  let seaTime = Number.NaN;
  let fedAt = 0;
  let turnedAt = -1;
  let tickedAt = 0;
  let nextStep = 0;
  /** Muted, and faded out by then: the context may sleep. */
  let quietAt = 0;

  const running = () => ctx !== null && ctx.state === "running";

  function sound(s: Cue | RideSound): void {
    try {
      sounds?.play(s);
    } catch (e) {
      shrug(e);
    }
  }

  function wakeUp(): void {
    if (!ctx || disposed || asleep || muted || ctx.state === "running" || ctx.state === "closed") return;
    void ctx
      .resume()
      .then(() => {
        const cue = late;
        late = null;
        if (cue && !muted && !disposed) sound(cue);
      })
      .catch(() => {});
  }

  function layMusic(now: number): void {
    if (!musicOn || !voices || !buffers.has("pad")) return;
    if (nextStep < now) {
      // The first note, or the first after a sleep: begin again rather than catch up.
      nextStep = now + 0.08;
      composer.reset();
    }
    while (nextStep < now + AHEAD_S) {
      const at = nextStep - now;
      for (const n of composer.step(moodNow(), notes)) {
        if (n.v === "hold") {
          voices.release(n.let, at + n.at);
          voices.hold(n.notes, { vol: n.vol, rise: n.rise, at: at + n.at });
        } else if (n.v === "brush") voices.tape("brush", { vol: n.vel, dur: n.dur, rate: n.rate, at: at + n.at, pan: n.pan, from: 0, bus: "music" });
        else voices.strike(n.v, n.midi, n.vel, { at: at + n.at, pan: n.pan, bus: "music", short: n.short });
      }
      nextStep += STEP_S;
    }
  }
  const mood = { riding: false, flow: 0, tube: 0, hush: 0, night: 0 };
  function moodNow() {
    mood.riding = hearing.riding;
    mood.flow = hearing.flow;
    mood.tube = hearing.tube;
    mood.hush = Math.max(hearing.hush, hearing.under);
    mood.night = hearing.night;
    return mood;
  }

  function tick(): void {
    if (disposed) return;
    const next = ctx && graph ? waiting.shift() : undefined;
    if (next) done(next[0], next[1]);
    // Somebody has pressed and the sea is not there yet: hurry.
    else if (recipes.length > 0) work(ctx && !buffers.has("hiss") ? budget * 3 : budget);
    if (!ctx || !graph || !voices || !running()) return;
    const now = ctx.currentTime;
    const dt = Math.min(0.25, Math.max(0, now - tickedAt));
    tickedAt = now;
    if (muted) {
      if (now > quietAt) void ctx.suspend().catch(() => {});
      return;
    }
    if (drawn) library.next(needed);
    try {
      if (now - fedAt > STILL_S) {
        ear.rest(dt, hearing);
        graph.set(hearing, now);
      }
      nature.step(now, hearing, voices);
      layMusic(now);
    } catch (e) {
      shrug(e);
    }
  }

  timer = every(tick, TICK_MS);

  return {
    unlock() {
      if (disposed) return;
      asleep = false;
      try {
        if (!ctx) {
          const made = make();
          if (!made) return;
          ctx = made;
          graph = createGraph(ctx, levels, rand);
          const { fx, island, ui } = levels;
          voices = createVoices(ctx, graph.buses, { music: 1, fx, wet: fx, outside: fx, deep: fx, nature: island, ui }, buffers, rand, recorded);
          sounds = createSounds(voices, rand);
          // The struck things take a few milliseconds and the press may want one: make sure of them.
          while (recipes.length > 0 && (recipes[0][0] === "marimba" || recipes[0][0] === "kalimba" || recipes[0][0] === "tongue")) work(0);
          for (const [name, tape] of waiting.splice(0)) {
            if (ECHOES.has(name)) waiting.push([name, tape]);
            else done(name, tape);
          }
          // The sea comes up over a second or two, not all at once in somebody's ear.
          graph.volume(muted ? 0 : VOLUME, ctx.currentTime, 0.5);
          graph.music(musicOn ? 1 : 0, ctx.currentTime, 0.5);
        }
        wakeUp();
      } catch (e) {
        // No sound on this device, or none that works.
        shrug(e);
      }
    },
    get started() {
      return ctx !== null;
    },
    get muted() {
      return muted;
    },
    setMuted(m) {
      if (m === muted) return;
      muted = m;
      if (!ctx || !graph) return;
      graph.volume(m ? 0 : VOLUME, ctx.currentTime, m ? 0.02 : 0.12);
      quietAt = ctx.currentTime + 0.3;
      if (!m) wakeUp();
    },
    setMusic(on) {
      if (on === musicOn) return;
      musicOn = on;
      if (!ctx || !graph) return;
      graph.music(on ? 1 : 0, ctx.currentTime, on ? 0.6 : 0.25);
      if (!on) voices?.release(0.3);
      nextStep = 0;
    },
    update(frame) {
      drawn = true;
      if (!ctx || !graph || disposed || muted || !running()) return;
      const now = ctx.currentTime;
      try {
        // A sea that stands still is a pause, however often it is drawn: the timer is laying the ride down, and
        // listening to the same moment again would only pick it up.
        if (frame.time !== seaTime) {
          seaTime = frame.time;
          fedAt = now;
          ear.hear(frame, hearing);
          if (now - turnedAt >= TURN_S) {
            turnedAt = now;
            graph.set(hearing, now);
          }
          if (hearing.boom > 0) sound({ k: "boom", size: hearing.boom, away: hearing.boomAway, pan: hearing.boomPan, crack: hearing.boomCrack });
          if (hearing.slap > 0) sound({ k: "slap", size: hearing.slap });
        }
        if (frame.events.length > 0) {
          for (const s of phrase.sing(frame.events, heard)) {
            sound(s);
            if (s.k === "ride-over") composer.resolve();
          }
        }
      } catch (e) {
        shrug(e);
      }
    },
    play(cue) {
      if (!ctx || disposed || muted) return;
      if (running()) sound(cue);
      else if (!asleep) late = cue;
    },
    sleep() {
      asleep = true;
      late = null;
      if (ctx && ctx.state === "running") void ctx.suspend().catch(() => {});
    },
    wake() {
      asleep = false;
      wakeUp();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      if (timer !== -1) stop(timer);
      timer = -1;
      recipes.length = 0;
      making = null;
      waiting.length = 0;
      library.close();
      try {
        voices?.silence();
        graph?.end();
      } catch (e) {
        shrug(e);
      }
      if (ctx) void ctx.close().catch(() => {});
      ctx = null;
      graph = null;
      voices = null;
      sounds = null;
      buffers.clear();
      recorded.clear();
    },
  };
}
