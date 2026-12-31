/**
 * Sounds that happen once: a struck bar, a burst of noise, a tone that
 * slides. Each is made, played and thrown away.
 *
 * There is a cap, and the music may not use all of it: whatever happens at
 * once, a phone never has more than this to do, and a boom never fails
 * for want of a voice that a kalimba is holding.
 */
import type { RecordName } from "./library";
import { CALLS, LOOPS, type ShotName } from "./recordings";
import { PAD_AT, STRUCK_AT, type StruckName } from "./textures";

/** Where a voice goes. */
export type Bus =
  /** The music. */
  | "music"
  /** What the ride does: heard with a little of the bay round it. */
  | "fx"
  /** The same, with a lot of it. */
  | "wet"
  /** Birds and frogs: the land answers them, and a wave shuts them out. */
  | "nature"
  /** What the sea does out there: the same way in. */
  | "outside"
  /** Not muffled by the water over his head. */
  | "deep"
  /** The interface: always the same, wherever he is. */
  | "ui";

export type LoopName = "churn" | "fizz" | "glugs" | "hiss" | "insects" | "laps" | "pad";
export type TapeName = LoopName | StruckName | "brush" | "creak" | "air" | "tube";

export const MAX_VOICES = 36;
const MAX_MUSIC = 16;

export type Slide = readonly [from: number, to: number];

/**
 * Once the real water is there, every burst made of the worked-out kind is
 * made of it instead: which recording stands in for which loop, how much
 * louder it has to be for that, and how much faster to play it.
 */
const STANDS_IN: Partial<Record<TapeName, readonly [by: "roar" | "hiss", louder: number, faster: number]>> = {
  churn: ["roar", 2.1, 1],
  hiss: ["roar", 4, 1.5],
  fizz: ["hiss", 4, 0.85],
};
/** The recorded calls against the rest of the mix: their own gains keep them in balance with each other. */
const CALL = 2;
/** How long after its end a call is still let play: some browsers keep the silence an MP3 begins with. */
const LATE = 0.08;

export type Voices = {
  readonly busy: number;
  /** One of the struck things, at a pitch (MIDI). `vel` 0..1. */
  strike(what: StruckName, midi: number, vel: number, o?: { at?: number; pan?: number; bus?: Bus; short?: number }): void;
  /** A made sound as it is, or part of a loop, through a filter that may move. */
  tape(
    what: TapeName,
    o: {
      vol: number;
      dur: number;
      at?: number;
      rise?: number;
      rate?: number | Slide;
      type?: BiquadFilterType;
      hz?: number | Slide;
      q?: number;
      pan?: number;
      bus?: Bus;
      from?: number;
    },
  ): void;
  /**
   * One of the recorded calls. False where they have not come (yet): then it is for whoever asked to make the sound another way.
   * `vol` 1 is as loud as the thing itself is.
   */
  cut(what: ShotName, o?: { vol?: number; rate?: number; at?: number; pan?: number; bus?: Bus; type?: BiquadFilterType; hz?: number; q?: number }): boolean;
  /** Has this recording come? */
  has(what: RecordName): boolean;
  /** A plain tone: `hz` may slide. */
  tone(o: { hz: number | Slide; vol: number; dur: number; at?: number; rise?: number; type?: OscillatorType; pan?: number; bus?: Bus; slide?: number }): void;
  /** A call: one tone taken through many pitches and swells, the way a bird does it. */
  call(o: { steps: readonly { t: number; hz: number; vol: number }[]; at?: number; pan?: number; bus?: Bus; vol: number; type?: OscillatorType }): void;
  /** Hold a chord until the next one, or `release`. */
  hold(notes: readonly number[], o: { vol: number; rise: number; at?: number }): void;
  release(tau: number, at?: number): void;
  /** Everything stops now. */
  silence(): void;
};

type Live = { src: AudioScheduledSourceNode; nodes: AudioNode[]; music: boolean };
type Held = { src: AudioBufferSourceNode; gain: GainNode; from: number };

const lo = (v: number | Slide): number => (typeof v === "number" ? v : v[0]);
const hi = (v: number | Slide): number => (typeof v === "number" ? v : v[1]);
const safe = (v: number, least: number, most: number): number => (Number.isFinite(v) ? Math.min(most, Math.max(least, v)) : least);
/** As good as silent, and a number an exponential curve may end on. */
const HUSH = 0.0001;

/**
 * A filter works out its shape again for every single sample while its
 * parameters move, unless told that once a block (3 ms) will do. It will:
 * everything here moves over fifty times that, and it costs a quarter.
 */
export function coarse(f: BiquadFilterNode): void {
  for (const p of [f.frequency, f.Q]) {
    try {
      p.automationRate = "k-rate";
    } catch {
      // An older browser knows only the one way.
    }
  }
}

/** `trims`: what every voice of a bus is multiplied by, so a fader costs no node. */
export function createVoices(
  ctx: BaseAudioContext,
  out: Record<Bus, AudioNode>,
  trims: Record<Bus, number>,
  tapes: ReadonlyMap<TapeName, AudioBuffer>,
  rand: () => number,
  recorded: ReadonlyMap<RecordName, AudioBuffer> = new Map(),
): Voices {
  const live = new Set<Live>();
  let music = 0;
  let held: Held[] = [];
  const top = ctx.sampleRate * 0.45;

  const room = (bus: Bus): boolean => live.size < MAX_VOICES && (bus !== "music" || music < MAX_MUSIC);

  function keep(src: AudioScheduledSourceNode, nodes: AudioNode[], bus: Bus): void {
    const v: Live = { src, nodes, music: bus === "music" };
    live.add(v);
    if (v.music) music++;
    src.onended = () => {
      src.onended = null;
      if (!live.delete(v)) return;
      if (v.music) music--;
      for (const n of nodes) n.disconnect();
    };
  }

  /** The last node of a voice, wired to where it goes; a browser without a panner hears it in the middle. */
  function seat(from: AudioNode, pan: number, bus: Bus, nodes: AudioNode[]): void {
    if (pan !== 0 && typeof ctx.createStereoPanner === "function") {
      const p = ctx.createStereoPanner();
      p.pan.value = safe(pan, -1, 1);
      from.connect(p);
      p.connect(out[bus]);
      nodes.push(p);
    } else from.connect(out[bus]);
  }

  const when = (at = 0): number => ctx.currentTime + Math.max(0, safe(at, 0, 60));

  return {
    get busy() {
      return live.size;
    },

    strike(what, midi, vel, o = {}) {
      const bus = o.bus ?? "fx";
      const buffer = tapes.get(what);
      if (!buffer || !room(bus)) return;
      const t = when(o.at);
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      const rate = Math.pow(2, (safe(midi, 20, 110) - STRUCK_AT[what]) / 12);
      src.playbackRate.value = rate;
      const g = ctx.createGain();
      const v = safe(vel, 0, 1) * trims[bus];
      g.gain.setValueAtTime(v, t);
      let end = t + buffer.duration / rate;
      if (o.short) {
        // A hand laid on it.
        end = Math.min(end, t + o.short * 1.6);
        g.gain.setValueAtTime(v, t + o.short * 0.5);
        g.gain.linearRampToValueAtTime(0, end);
      }
      src.connect(g);
      const nodes: AudioNode[] = [src, g];
      seat(g, o.pan ?? 0, bus, nodes);
      keep(src, nodes, bus);
      src.start(t);
      src.stop(end + 0.01);
    },

    tape(what, o) {
      const bus = o.bus ?? "fx";
      const real = STANDS_IN[what];
      const water = real && recorded.get(real[0]);
      const [louder, faster] = water ? [real[1], real[2]] : [1, 1];
      const buffer = water ?? tapes.get(what);
      if (!buffer || !room(bus)) return;
      const t = when(o.at);
      const dur = safe(o.dur, 0.02, 20);
      const rise = Math.min(safe(o.rise ?? 0.004, 0.002, 10), dur * 0.9);
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.loop = true;
      const rate = o.rate ?? 1;
      src.playbackRate.setValueAtTime(safe(lo(rate) * faster, 0.05, 4), t);
      if (hi(rate) !== lo(rate)) src.playbackRate.exponentialRampToValueAtTime(safe(hi(rate) * faster, 0.05, 4), t + dur);
      const g = ctx.createGain();
      g.gain.setValueAtTime(HUSH, t);
      g.gain.exponentialRampToValueAtTime(safe(o.vol * louder * trims[bus], HUSH * 2, 12), t + rise);
      g.gain.exponentialRampToValueAtTime(HUSH, t + dur);
      const nodes: AudioNode[] = [src, g];
      if (o.hz !== undefined) {
        const f = ctx.createBiquadFilter();
        coarse(f);
        f.type = o.type ?? "bandpass";
        f.Q.value = safe(o.q ?? 0.7, 0.1, 30);
        f.frequency.setValueAtTime(safe(lo(o.hz), 20, top), t);
        if (hi(o.hz) !== lo(o.hz)) f.frequency.exponentialRampToValueAtTime(safe(hi(o.hz), 20, top), t + dur);
        src.connect(f);
        f.connect(g);
        nodes.push(f);
      } else src.connect(g);
      seat(g, o.pan ?? 0, bus, nodes);
      keep(src, nodes, bus);
      if (water) {
        const { loopStart, loopEnd } = LOOPS[real[0]];
        src.loopStart = loopStart;
        src.loopEnd = loopEnd;
        src.start(t, loopStart + rand() * (loopEnd - loopStart));
      } else src.start(t, o.from ?? rand() * buffer.duration * 0.9);
      src.stop(t + dur + 0.02);
    },

    cut(what, o = {}) {
      const bus = o.bus ?? "fx";
      const strip = recorded.get("calls");
      if (!strip) return false;
      // It is there, but there is no room for it: then it is not heard, and nothing in its place either.
      if (!room(bus)) return true;
      const t = when(o.at);
      const { start, seconds, gain } = CALLS.shots[what];
      const rate = safe(o.rate ?? 1, 0.25, 3);
      const pan = o.pan ?? 0;
      const src = ctx.createBufferSource();
      src.buffer = strip;
      src.playbackRate.value = rate;
      const g = ctx.createGain();
      // Straight to both ears a sound is as much louder as a panner in the middle makes it softer.
      g.gain.value = safe((o.vol ?? 1) * gain * CALL * trims[bus] * (pan === 0 ? Math.SQRT1_2 : 1), 0, 4);
      const nodes: AudioNode[] = [src, g];
      if (o.hz !== undefined) {
        const f = ctx.createBiquadFilter();
        coarse(f);
        f.type = o.type ?? "lowpass";
        f.Q.value = safe(o.q ?? 0.5, 0.1, 30);
        f.frequency.value = safe(o.hz, 20, top);
        src.connect(f);
        f.connect(g);
        nodes.push(f);
      } else src.connect(g);
      seat(g, pan, bus, nodes);
      keep(src, nodes, bus);
      // It lies in silence on both sides, so it needs no edges of its own.
      src.start(t, start);
      src.stop(t + (seconds + LATE) / rate);
      return true;
    },

    has: (what) => recorded.has(what),

    tone(o) {
      const bus = o.bus ?? "fx";
      if (!room(bus)) return;
      const t = when(o.at);
      const dur = safe(o.dur, 0.02, 20);
      const rise = Math.min(safe(o.rise ?? 0.006, 0.002, 10), dur * 0.9);
      const src = ctx.createOscillator();
      src.type = o.type ?? "sine";
      src.frequency.setValueAtTime(safe(lo(o.hz), 20, top), t);
      if (hi(o.hz) !== lo(o.hz)) src.frequency.exponentialRampToValueAtTime(safe(hi(o.hz), 20, top), t + (o.slide ?? dur));
      const g = ctx.createGain();
      g.gain.setValueAtTime(HUSH, t);
      g.gain.exponentialRampToValueAtTime(safe(o.vol * trims[bus], HUSH * 2, 2), t + rise);
      g.gain.exponentialRampToValueAtTime(HUSH, t + dur);
      src.connect(g);
      const nodes: AudioNode[] = [src, g];
      seat(g, o.pan ?? 0, bus, nodes);
      keep(src, nodes, bus);
      src.start(t);
      src.stop(t + dur + 0.02);
    },

    call(o) {
      const bus = o.bus ?? "nature";
      if (o.steps.length < 2 || !room(bus)) return;
      const t = when(o.at);
      const src = ctx.createOscillator();
      src.type = o.type ?? "sine";
      const g = ctx.createGain();
      src.frequency.setValueAtTime(safe(o.steps[0].hz, 40, top), t);
      g.gain.setValueAtTime(0, t);
      let end = t;
      for (const s of o.steps) {
        end = t + Math.max(0.001, s.t);
        src.frequency.linearRampToValueAtTime(safe(s.hz, 40, top), end);
        g.gain.linearRampToValueAtTime(safe(s.vol * o.vol * trims[bus], 0, 1), end);
      }
      g.gain.linearRampToValueAtTime(0, end + 0.02);
      src.connect(g);
      const nodes: AudioNode[] = [src, g];
      seat(g, o.pan ?? 0, bus, nodes);
      keep(src, nodes, bus);
      src.start(t);
      src.stop(end + 0.03);
    },

    hold(notes, o) {
      const buffer = tapes.get("pad");
      if (!buffer) return;
      const t = when(o.at);
      for (const [i, n] of notes.entries()) {
        if (!room("music")) return;
        const src = ctx.createBufferSource();
        src.buffer = buffer;
        src.loop = true;
        // A few cents either way: a row of players, not an organ.
        src.playbackRate.value = Math.pow(2, (n - PAD_AT + (rand() - 0.5) * 0.06) / 12);
        const g = ctx.createGain();
        // The low notes carry; the high ones only colour.
        const v = safe(o.vol * (1 - 0.12 * i), 0, 1);
        // Eased in as it is eased out: a release then takes over from wherever the swell had got to, in every browser.
        g.gain.setValueAtTime(0, t);
        g.gain.setTargetAtTime(v, t, safe(o.rise, 0.02, 20) / 2.5);
        src.connect(g);
        g.connect(out.music);
        keep(src, [src, g], "music");
        src.start(t, rand() * buffer.duration);
        held.push({ src, gain: g, from: t });
      }
    },

    release(tau, at) {
      const slow = safe(tau, 0.01, 10);
      for (const h of held) {
        const t = Math.max(when(at), h.from + 0.01);
        h.gain.gain.setTargetAtTime(0, t, slow);
        h.src.stop(t + slow * 7);
      }
      held = [];
    },

    silence() {
      for (const v of live) {
        v.src.onended = null;
        try {
          v.src.stop();
        } catch {
          // It had not begun, or was already over.
        }
        for (const n of v.nodes) n.disconnect();
      }
      live.clear();
      music = 0;
      held = [];
    },
  };
}
