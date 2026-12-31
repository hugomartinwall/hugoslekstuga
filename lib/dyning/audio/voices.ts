/**
 * Sounds that happen once: a struck bar, a burst of noise, a tone that
 * slides. Each is made, played and thrown away.
 *
 * There is a cap, and the music may not use all of it: whatever happens at
 * once, a phone never has more than this to do, and a boom never fails
 * for want of a voice that a kalimba is holding. When the music has all it
 * may have, the string that has rung the longest is stopped for the next
 * note: the end of an old one is not missed, a drum that does not come is.
 * The same when everything is taken and a wave comes down on him: then it
 * is the music that lets go.
 *
 * What counts is how many sound at the same time. The tune of a medal and
 * the end of a ride are laid twenty notes in one go, and a note takes
 * nobody's place before it begins: or the last ones, the ones the tune is
 * going to, are the ones left out.
 */
import { STRIPS, type Cut, type CutName, type StripName } from "./cuts";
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
  | "ui"
  /** What he does on land: heard with the room he is in round it (ground.ts). */
  | "land"
  /** The notes of whatever station is on: out of a loudspeaker. They count as music. */
  | "radio";

export type LoopName = "churn" | "fizz" | "glugs" | "hiss" | "insects" | "laps" | "pad";
export type TapeName = LoopName | StruckName | "brush" | "creak" | "air" | "tube" | "lane" | "hall";

export const MAX_VOICES = 40;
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
  /** The clock everything here is laid on, s. */
  readonly now: number;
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
  /**
   * One piece of a strip (cuts.ts). False where the strip has not come. `vol` 1 is as loud as it was packed.
   * `dur`: no more of it than this, s, dying away over the last third. `rise`: it does not begin at once.
   */
  piece<S extends StripName>(strip: S, name: CutName<S>, o?: PieceHow): boolean;
  /** Has this recording come? */
  has(what: RecordName): boolean;
  /** A plain tone: `hz` may slide. */
  tone(o: { hz: number | Slide; vol: number; dur: number; at?: number; rise?: number; type?: OscillatorType; pan?: number; bus?: Bus; slide?: number }): void;
  /** A call: one tone taken through many pitches and swells, the way a bird does it. */
  call(o: { steps: readonly { t: number; hz: number; vol: number }[]; at?: number; pan?: number; bus?: Bus; vol: number; type?: OscillatorType }): void;
  /** Hold a chord until the next one, or `release`. */
  hold(notes: readonly number[], o: { vol: number; rise: number; at?: number }): void;
  release(tau: number, at?: number): void;
  /** Everything on this bus stops, also what has not begun: whoever asks has turned it down first. */
  hush(bus: Bus): void;
  /** Everything stops now. */
  silence(): void;
};

export type PieceHow = { vol?: number; rate?: number; at?: number; pan?: number; bus?: Bus; type?: BiquadFilterType; hz?: number; q?: number; dur?: number; rise?: number };

type Live = {
  src: AudioScheduledSourceNode;
  nodes: AudioNode[];
  music: boolean;
  bus: Bus;
  /** When it begins, and when it is over. */
  from: number;
  until: number;
  /** One that may be stopped early: what turns it down, from when on that is allowed, and until when nothing else turns it. */
  rings: Rings | null;
};
type Rings = { gain: AudioParam; ripe: number; until: number };
type Held = { voice: Live; gain: GainNode };

const lo = (v: number | Slide): number => (typeof v === "number" ? v : v[0]);
const hi = (v: number | Slide): number => (typeof v === "number" ? v : v[1]);
const safe = (v: number, least: number, most: number): number => (Number.isFinite(v) ? Math.min(most, Math.max(least, v)) : least);
/** As good as silent, and a number an exponential curve may end on. */
const HUSH = 0.0001;
/** A note has this long to be heard before it may be asked to stop, and this long to stop in, s. */
const HEARD_S = 0.15;
const STOPS_S = 0.06;
/** The last so many under the cap: a note that is asked to stop holds its voice for the moment that takes. */
const SPARE = 7;
/** And so many there may be with those that are laid for later: they cost next to nothing until they begin, but not nothing. */
const LAID = 2 * MAX_VOICES;
/** Whatever sounds is stopped this much after it has fallen silent, at the most, s. */
const TAIL_S = 0.02;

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
  /** By how much each strip lies later than its table says, in this browser, s. */
  late: ReadonlyMap<RecordName, number> = new Map(),
): Voices {
  const live = new Set<Live>();
  let music = 0;
  let held: Held[] = [];
  const top = ctx.sampleRate * 0.45;

  const sings = (bus: Bus): boolean => bus === "music" || bus === "radio";
  /** How many sound together at the fullest moment between the two. It is fullest at once, or where one more begins. */
  function most(from: number, until: number): number {
    const at = (t: number): number => {
      let n = 0;
      for (const v of live) if (v.from <= t && v.until > t) n++;
      return n;
    };
    let n = at(from);
    for (const v of live) if (v.from > from && v.from < until) n = Math.max(n, at(v.from));
    return n;
  }

  function room(bus: Bus, from: number, until: number): boolean {
    if (live.size >= LAID) return false;
    const there = live.size < MAX_VOICES - SPARE ? live.size : most(from, until + TAIL_S);
    if (there >= MAX_VOICES) return false;
    // The last few are for what happens to him: whoever takes one of those sends an old note on its way.
    const full = there >= MAX_VOICES - SPARE;
    if (sings(bus)) return (!full && music < MAX_MUSIC) || give(from);
    if (full) give(from);
    return true;
  }

  /** The note that has rung the longest makes room for something at `t`. */
  function give(t: number): boolean {
    let old: Live | null = null;
    for (const v of live) if (v.music && v.rings && v.rings.ripe < t && (!old?.rings || v.rings.ripe < old.rings.ripe)) old = v;
    if (!old?.rings) return false;
    const { gain, until } = old.rings;
    // One that is dying away already may do so in peace.
    if (until > t + STOPS_S) {
      gain.setTargetAtTime(0, t, STOPS_S / 5);
      old.src.stop(t + STOPS_S);
      old.until = t + STOPS_S;
    }
    old.rings = null;
    old.music = false;
    music--;
    return true;
  }

  function keep(src: AudioScheduledSourceNode, nodes: AudioNode[], bus: Bus, from: number, until: number, rings: Rings | null = null): Live {
    const v: Live = { src, nodes, music: sings(bus), bus, from, until: until + TAIL_S, rings };
    live.add(v);
    if (v.music) music++;
    src.onended = () => {
      src.onended = null;
      if (!live.delete(v)) return;
      if (v.music) music--;
      for (const n of nodes) n.disconnect();
    };
    return v;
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
    get now() {
      return ctx.currentTime;
    },

    strike(what, midi, vel, o = {}) {
      const bus = o.bus ?? "fx";
      const buffer = tapes.get(what);
      if (!buffer) return;
      const t = when(o.at);
      const rate = Math.pow(2, (safe(midi, 20, 110) - STRUCK_AT[what]) / 12);
      let end = t + buffer.duration / rate;
      let until = end;
      if (o.short) {
        // A hand laid on it.
        end = Math.min(end, t + o.short * 1.6);
        until = t + o.short * 0.5;
      }
      if (!room(bus, t, end)) return;
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.playbackRate.value = rate;
      const g = ctx.createGain();
      const v = safe(vel, 0, 1) * trims[bus];
      g.gain.setValueAtTime(v, t);
      if (until < end) {
        g.gain.setValueAtTime(v, until);
        g.gain.linearRampToValueAtTime(0, end);
      }
      src.connect(g);
      const nodes: AudioNode[] = [src, g];
      seat(g, o.pan ?? 0, bus, nodes);
      keep(src, nodes, bus, t, end, { gain: g.gain, ripe: t + HEARD_S, until });
      src.start(t);
      src.stop(end + 0.01);
    },

    tape(what, o) {
      const bus = o.bus ?? "fx";
      const real = STANDS_IN[what];
      const water = real && recorded.get(real[0]);
      const [louder, faster] = water ? [real[1], real[2]] : [1, 1];
      const buffer = water ?? tapes.get(what);
      if (!buffer) return;
      const t = when(o.at);
      const dur = safe(o.dur, 0.02, 20);
      if (!room(bus, t, t + dur)) return;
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
      keep(src, nodes, bus, t, t + dur);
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
      const t = when(o.at);
      const { start, seconds, gain } = CALLS.shots[what];
      const rate = safe(o.rate ?? 1, 0.25, 3);
      const end = t + (seconds + LATE) / rate;
      // It is there, but there is no room for it: then it is not heard, and nothing in its place either.
      if (!room(bus, t, end)) return true;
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
      keep(src, nodes, bus, t, end);
      // It lies in silence on both sides, so it needs no edges of its own.
      src.start(t, start);
      src.stop(end);
      return true;
    },

    piece(strip, name, o = {}) {
      const bus = o.bus ?? "land";
      const buffer = recorded.get(strip);
      if (!buffer) return false;
      const cuts: Readonly<Record<string, Cut>> = STRIPS[strip].cuts;
      const [start, seconds] = cuts[name];
      const t = when(o.at);
      const rate = safe(o.rate ?? 1, 0.2, 4);
      let end = t + seconds / rate;
      let until = end;
      if (o.dur && t + o.dur < end) {
        end = t + Math.max(o.dur, (o.rise ?? 0) + 0.02);
        until = t + Math.max((o.rise ?? 0) + 0.001, (end - t) * 0.66);
      }
      if (!room(bus, t, end)) return true;
      const pan = o.pan ?? 0;
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.playbackRate.value = rate;
      const g = ctx.createGain();
      const v = safe((o.vol ?? 1) * trims[bus] * (pan === 0 ? Math.SQRT1_2 : 1), 0, 6);
      if (o.rise) {
        g.gain.setValueAtTime(0, t);
        g.gain.linearRampToValueAtTime(v, t + Math.min(o.rise, (seconds / rate) * 0.8));
      } else g.gain.setValueAtTime(v, t);
      if (until < end) {
        g.gain.setValueAtTime(v, until);
        g.gain.linearRampToValueAtTime(0, end);
      }
      const nodes: AudioNode[] = [src, g];
      if (o.hz !== undefined && o.hz < top) {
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
      keep(src, nodes, bus, t, end, o.rise ? null : { gain: g.gain, ripe: t + HEARD_S, until });
      // The pieces lie close together: it stops where it ends, not a breath later.
      src.start(t, Math.max(0, start + (late.get(strip) ?? 0)));
      src.stop(end + 0.004);
      return true;
    },

    has: (what) => recorded.has(what),

    tone(o) {
      const bus = o.bus ?? "fx";
      const t = when(o.at);
      const dur = safe(o.dur, 0.02, 20);
      if (!room(bus, t, t + dur)) return;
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
      keep(src, nodes, bus, t, t + dur);
      src.start(t);
      src.stop(t + dur + 0.02);
    },

    call(o) {
      const bus = o.bus ?? "nature";
      if (o.steps.length < 2) return;
      const t = when(o.at);
      const over = t + Math.max(...o.steps.map((s) => s.t)) + 0.02;
      if (!room(bus, t, over)) return;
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
      keep(src, nodes, bus, t, over);
      src.start(t);
      src.stop(end + 0.03);
    },

    hold(notes, o) {
      const buffer = tapes.get("pad");
      if (!buffer) return;
      const t = when(o.at);
      for (const [i, n] of notes.entries()) {
        if (!room("music", t, Infinity)) return;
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
        held.push({ voice: keep(src, [src, g], "music", t, Infinity), gain: g });
        src.start(t, rand() * buffer.duration);
      }
    },

    release(tau, at) {
      const slow = safe(tau, 0.01, 10);
      for (const h of held) {
        const t = Math.max(when(at), h.voice.from + 0.01);
        h.gain.gain.setTargetAtTime(0, t, slow);
        h.voice.until = t + slow * 7;
        h.voice.src.stop(h.voice.until);
        // It dies away in peace, unless its place is wanted: on a wave the chord changes every three seconds, and three
        // old ones going out at their own pace took every voice the tune had.
        h.voice.rings = { gain: h.gain.gain, ripe: t + slow * 2, until: h.voice.until };
      }
      held = [];
    },

    hush(bus) {
      for (const v of [...live]) {
        if (v.bus !== bus) continue;
        v.src.onended = null;
        try {
          v.src.stop();
        } catch {
          // It had not begun, or was already over.
        }
        for (const n of v.nodes) n.disconnect();
        live.delete(v);
        if (v.music) music--;
      }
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
