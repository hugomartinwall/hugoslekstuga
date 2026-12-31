/**
 * The radios of the island, and the band at the party.
 *
 * A station goes on whether anybody listens or not: which bar of which tune
 * it has got to is read off the clock, so he walks up to the bar in the
 * middle of a song and hears the end of it from the pier. What is on is
 * written in tunes.ts; here the notes are laid a moment ahead, one by one,
 * from recordings of single notes (public/dyning/sound/), and go out
 * through one loudspeaker (ground.ts).
 *
 * One, because one hears one: the loudest from where he stands. Walks he
 * from the bar to the shop, the one sinks away before the other comes up;
 * and if both have the same station on, it is the same tune that comes
 * from over there now, and nothing stops.
 *
 * Here and there somebody sits with a guitar. They play what the evening
 * station plays, only the strings of it, and at their own time.
 */
import { heardFrom, type Nearby } from "./ashore";
import type { CutName, StripName } from "./cuts";
import type { Speaker } from "./ground";
import { notesOf, programOf, STATIONS, type Inst, type RadioNote, type StationId } from "./tunes";
import type { Voices } from "./voices";
import type { Land } from "../land/format";
import { smooth01 } from "../sea/sea";
import type { V3 } from "../types";

/**
 * Kinds of loudspeaker: how far off it is half as loud, m, how loud beside it, and what it leaves of the bottom and the top, Hz.
 * `vol` is how he hears one against another; `gain` makes up for what the small ones cannot play: most of a tune is under 300 Hz.
 */
const MAKES = {
  /** On a shelf behind the bar. */
  shelf: { reach: 8, vol: 1, gain: 6.6, low: 210, high: 5200 },
  /** A small one somebody hung up by its strap. */
  small: { reach: 7, vol: 0.72, gain: 5.8, low: 300, high: 4300 },
  /** In his pocket. */
  phone: { reach: 1, vol: 0.4, gain: 8, low: 480, high: 6000 },
  /** Two big black boxes on a stage. */
  party: { reach: 24, vol: 2.1, gain: 3, low: 48, high: 11000 },
  /** No loudspeaker at all: a guitar on somebody's knee. */
  hands: { reach: 6.5, vol: 0.62, gain: 4.4, low: 70, high: 12000 },
} as const;
type Make = keyof typeof MAKES;
/** The two slow stations play lower and softer than the guitars. Whoever has a dial has a knob for that beside it. */
const KNOB: Record<StationId, number> = { surf: 1, kvall: 1.9, natt: 1.15 };

type Set = {
  id: string;
  make: Make;
  p: V3;
  station: StationId;
  on: boolean;
  /** Whoever minds it turns the dial by the hour, until he does. */
  hourly?: boolean;
  /** Somebody with one instrument: only that is heard of what the station plays, and so many seconds later. */
  only?: { inst: Inst; late: number };
};

/** Where they stand until the island says so itself: the last bar on the quay, the board shop, and the one he has by his own hammock. */
const SETS: readonly Set[] = [
  { id: "bar", make: "shelf", p: [122, 3.8, -69.3], station: "surf", on: true, hourly: true },
  { id: "shop", make: "small", p: [15.3, 5.6, -79.5], station: "surf", on: true },
  { id: "hammock", make: "small", p: [-75, 2.2, -41.2], station: "kvall", on: true, hourly: true },
];
/** What a set is called says who listens to it. The first that fits; a small one that follows the hours if none does. */
const HOUSES: readonly (readonly [name: RegExp, make: Make, station: StationId | null])[] = [
  [/bradg|shop|shap/i, "small", "surf"],
  // The studio on the mountain hears itself.
  [/saltvik|^radio$/i, "shelf", "surf"],
  [/\bbar|skalen|pool|dans|stage/i, "shelf", null],
  [/tak|roof|hamm|hem/i, "small", null],
];
/** The dance floor on the quay, and the stage with the loudspeakers. */
const FLOOR: V3 = [78, 4.8, -66];

/** What each strip has to play a note on: the keys that were recorded. */
const KEYS: Readonly<Record<Inst, { readonly strip: StripName; readonly keys: readonly number[]; readonly loud: number }>> = {
  guitar: { strip: "surf", keys: [47, 50, 54, 57, 61, 64, 67, 71, 74, 78], loud: 0.85 },
  bass: { strip: "surf", keys: [30, 35, 38, 43], loud: 0.85 },
  steel: { strip: "kvall", keys: [45, 50, 54, 57, 62, 66, 69, 74], loud: 1 },
  marimba: { strip: "kvall", keys: [50, 57, 64, 71, 78], loud: 0.85 },
  upright: { strip: "kvall", keys: [31, 38, 43, 47], loud: 1.05 },
  piano: { strip: "natt", keys: [40, 47, 54, 59, 62, 66, 71, 78], loud: 1 },
  round: { strip: "natt", keys: [28, 35, 42], loud: 1 },
};
export const stripOf = (id: StationId): StripName => id;

/** How strong it has to be here before it is played at all: under that the quietest back yard covers it. */
const FAINT = 0.04;
/** Between these two it takes the ear over from the game's own music. Under the first it is only something one knows is there. */
const TAKES = [0.09, 0.27] as const;

/** How far ahead the notes are laid, s: less than the music at sea, for there are many of them and each holds a voice from the moment it is laid. */
const AHEAD_S = 0.16;
/** From the needle on an old record to its first note, s. */
const NEEDLE_S = 1.2;
/** A set no farther from him than this stands in the same room, m. */
const BESIDE = 9;

export type Radio = {
  /** Lay what is due, and say how the loudspeaker is heard. `out` is filled in and returned. */
  step(now: number, n: Nearby, out: Speaker): Speaker;
  /** Where the radios stand, once somebody knows. */
  know(land: Land): void;
  /** The next station on the set with this id, or on the one nearest to `at`. Answers what is on now. */
  tune(id: string | null, at: V3 | null): StationId;
  /** His own phone: a station, or null and it is off. */
  phone(station: StationId | null): void;
  readonly onPhone: StationId | null;
  party(on: boolean, at?: V3): void;
  /** Somebody has brought them a record: the station that has this tune puts it on now, from the first bar, wherever that station is heard. */
  request(name: string): void;
  /** What is heard, if anything is, and 0..1 how much of the ear it takes: the music of the sea steps aside for it. */
  readonly station: StationId | null;
  readonly heard: number;
  /** The recordings that station needs, and the one that will soon be needed. */
  wants(name: StripName): boolean;
  /** Silence: the music is turned off. */
  readonly tuneName: string | null;
  allow(on: boolean): void;
};

export function createRadio(v: Voices, rand: () => number, hidden: (n: Nearby, p: V3) => boolean): Radio {
  let sets: Set[] = SETS.map((s) => ({ ...s, p: [...s.p] as V3 }));
  const own: Set = { id: "phone", make: "phone", p: [0, 0, 0], station: "surf", on: false };
  const band: Set = { id: "party", make: "party", p: [...FLOOR] as V3, station: "surf", on: false };
  /** Has anybody turned the dial himself? Then the hour does not. */
  const dialled = new Set<string>();
  /** How long each station had been on when he came to the island. */
  const began: Record<StationId, number> = { surf: 0, kvall: 0, natt: 0 };
  for (const { id } of STATIONS) began[id] = rand() * programOf(id).seconds;
  let allowed = true;
  /** The record that was asked for: who plays it, and when its first note comes. */
  const asked: { by: StationId | null; from: number } = { by: null, from: 0 };

  let on: Set | null = null;
  let station: StationId | null = null;
  /** Since when it is being turned down for another, or null. */
  let leaving: number | null = null;
  let level = 0;
  let laid = 0;
  let wall = 1;
  let wallAt = 0;
  let notes: RadioNote[] = [];
  let slot = -1;
  let round = -1;
  let slotAt = 0;
  let nextNote = 0;
  let near: StationId | null = null;

  /** What the bar puts on when nobody touches it. */
  const usual = (hour: number): StationId => (hour >= 7.5 && hour < 17.5 ? "surf" : hour >= 17.5 && hour < 23.2 ? "kvall" : "natt");

  /** How loud a set is from here, before walls. */
  function loud(s: Set, n: Nearby): number {
    if (!s.on || !allowed) return 0;
    const m = MAKES[s.make];
    if (s === own) return m.vol;
    // A set stands in the open air: some way off it is gone.
    const seat = heardFrom(n, s.p, m.reach);
    // On the water he has the sea, and music of his own. Only the party reaches him there as it is.
    const kept = n.foot || s === band ? 1 : 0.35;
    return seat.away > m.reach * 14 ? 0 : m.vol * seat.vol * kept;
  }

  function play(note: RadioNote, at: number): void {
    if (on?.only && !("inst" in note && note.inst === on.only.inst)) return;
    if ("sea" in note) {
      // A slow one, a long way out: up the sand, and back.
      v.tape("hiss", { vol: 0.012 * note.vol, dur: note.sea, rise: note.sea * 0.42, rate: [0.7, 1], type: "lowpass", hz: [700, 2600], q: 0.3, at, bus: "radio" });
      return;
    }
    if ("word" in note) {
      v.piece("voices", note.word as CutName<"voices">, { vol: note.vol * 0.9, rate: note.rate, at, hz: 850, bus: "radio" });
      return;
    }
    if ("drum" in note) {
      // Each drum was recorded once. A drummer never hits twice alike; a drum machine does nothing else.
      if (station) v.piece(stripOf(station), note.drum as never, { vol: note.vol * 0.8, rate: station === "natt" ? 1 : 0.98 + 0.04 * rand(), at, pan: 0, bus: "radio" });
      return;
    }
    const { strip, keys, loud: l } = KEYS[note.inst];
    let key = keys[0];
    for (const k of keys) if (Math.abs(k - note.midi) < Math.abs(key - note.midi)) key = k;
    // A string is stopped by a finger, and that takes a moment.
    const rate = Math.pow(2, (note.midi - key) / 12);
    v.piece(strip, `${note.inst}-${key}` as never, { vol: note.vol * l, rate, at, dur: note.dur ? Math.max(0.09, note.dur) : undefined, bus: "radio" });
  }

  /** A needle comes down, and there is what lies in an old groove before the band. */
  function dust(seconds: number): void {
    v.tone({ hz: [460, 210], slide: 0.05, vol: 0.14, dur: 0.14, bus: "radio" });
    v.tape("hiss", { vol: 0.03, dur: seconds + 0.6, rise: 0.05, hz: 3000, q: 0.4, bus: "radio" });
    for (let at = 0.12; at < seconds; at += 0.06 + 0.2 * rand()) v.tape("fizz", { vol: 0.12 + 0.2 * rand(), dur: 0.03, at, bus: "radio" });
  }

  /** Lay the notes that fall before `until`. */
  function lay(now: number, until: number): void {
    if (!station) return;
    const program = programOf(station);
    if (laid < now) {
      // It begins, or the tab was asleep: go on from where the clock is.
      laid = now + 0.02;
      if (station === asked.by && asked.from > laid) {
        dust(asked.from - now);
        laid = asked.from;
      }
      slot = -1;
    }
    while (laid < until) {
      const t = began[station] + laid + (on?.only?.late ?? 0);
      const r = Math.floor(t / program.seconds);
      const inRound = t - r * program.seconds;
      if (slot < 0) {
        slot = program.at(inRound);
        round = r;
        slotAt = laid - (inRound - program.slots[slot].start);
        notes = notesOf(station, slot, round);
        nextNote = 0;
        while (nextNote < notes.length && slotAt + notes[nextNote].at < laid) nextNote++;
      }
      const end = slotAt + program.slots[slot].seconds;
      const to = Math.min(end, until);
      // At the end of a bar also what rings over into the next: an echo of the last note.
      while (nextNote < notes.length && (to >= end || slotAt + notes[nextNote].at < to)) {
        const note = notes[nextNote++];
        play(note, Math.max(0, slotAt + note.at - now));
      }
      laid = to;
      if (to >= end) {
        slot++;
        if (slot >= program.slots.length) {
          slot = 0;
          round++;
        }
        slotAt = end;
        notes = notesOf(station, slot, round);
        nextNote = 0;
        // Never stand still, whatever the numbers do.
        laid = Math.max(laid, end) + 1e-6;
      }
    }
  }

  function turn(to: Set | null): void {
    v.hush("radio");
    on = to;
    station = to ? to.station : null;
    laid = 0;
    leaving = null;
  }

  return {
    step(now, n, out) {
      own.p[0] = n.man[0];
      own.p[1] = n.man[1] + 1;
      own.p[2] = n.man[2];
      for (const s of sets) {
        if (s.hourly && !dialled.has(s.id)) s.station = usual(n.hour);
        // Nobody plays the guitar at breakfast.
        if (s.only) s.on = !band.on && (n.hour >= 10.5 || n.hour < 0.6);
      }

      // ── Which one is the loudest? The one that is on already has to be beaten by a margin ──
      let best: Set | null = null;
      let most = FAINT;
      let second: StationId | null = null;
      for (const s of [...sets, own, band]) {
        const l = loud(s, n) * (s === on ? 1.35 : 1);
        if (l > most) {
          most = l;
          best = s;
        }
        if (l > 0.012) second = s.station;
      }
      near = best ? best.station : second;
      if (best && on && best !== on && best.station === station && !best.only && !on.only) {
        // The same tune, on the same clock, out of another one: only the loudspeaker is somewhere else.
        on = best;
        wallAt = 0;
        leaving = null;
      } else if (best !== on || (best && best.station !== station)) {
        if (on === null) turn(best);
        else {
          leaving ??= now;
          if (now - leaving > 0.42) turn(best);
        }
      } else leaving = null;

      // ── The loudspeaker ──
      if (on && leaving === null) {
        const m = MAKES[on.make];
        const seat = heardFrom(n, on.p, m.reach);
        const mine = on === own;
        level = loud(on, n);
        out.pan = mine ? 0 : seat.pan;
        out.air = mine ? 12000 : seat.hz;
        if (now > wallAt) {
          wallAt = now + 0.4;
          wall = !mine && hidden(n, on.p) ? 0.5 : 1;
        }
        level *= wall;
        if (wall < 1) out.air = Math.min(out.air, 900);
        out.low = m.low;
        out.high = m.high;
        out.vol = level * m.gain * KNOB[on.station];
        lay(now, now + AHEAD_S);
      } else {
        level = 0;
        out.vol = 0;
      }
      return out;
    },

    know(land) {
      const found = land.spots.filter((s) => s.k === "radio");
      const there: Set[] = found.map((s) => {
        const [, make, station] = HOUSES.find(([name]) => name.test(s.id) || name.test(s.note ?? "")) ?? [null, "small" as const, null];
        const old = sets.find((q) => q.id === s.id);
        return { id: s.id, make, p: [s.p[0], s.p[1] + 0.9, s.p[2]], station: old?.station ?? station ?? "kvall", on: true, hourly: station === null };
      });
      // The bar, the shop and his own hammock have one, whatever the list says.
      for (const s of SETS) if (!there.some((q) => Math.hypot(q.p[0] - s.p[0], q.p[2] - s.p[2]) < 25)) there.push({ ...s, p: [...s.p] as V3 });
      for (const s of land.spots) {
        if (!/guitar|gitarr/i.test(`${s.id} ${s.note ?? ""}`)) continue;
        there.push({ id: s.id, make: "hands", p: [s.p[0], s.p[1] + 0.8, s.p[2]], station: "kvall", on: true, only: { inst: "steel", late: 40 + 397 * rand() } });
      }
      sets = there;
      on = null;
      // People dance in more than one place. The party is where most of them do, and its loudspeakers stand where the records are.
      const floor = land.spots.filter((s) => s.k === "dance");
      const by = (p: V3, q: V3): number => Math.hypot(p[0] - q[0], (p[1] - q[1]) * 3, p[2] - q[2]);
      let most: V3 | null = null;
      let many = 2;
      for (const s of floor) {
        const n = floor.filter((q) => by(q.p, s.p) < 12).length;
        if (n > many) {
          many = n;
          most = s.p;
        }
      }
      if (most) {
        const at = most;
        const stage = land.spots.find((s) => /skiv|record|stage|scen/i.test(`${s.id} ${s.note ?? ""}`) && by(s.p, at) < 24);
        band.p = stage ? [stage.p[0], stage.p[1] + 1.4, stage.p[2]] : [at[0], at[1] + 1.4, at[2]];
      }
    },

    tune(id, at) {
      let s: Set | undefined = sets.find((q) => q.id === id);
      // Whoever plays himself has no dial.
      const dials = sets.filter((q) => !q.only);
      if (!s && at) s = [...dials].sort((a, b) => Math.hypot(a.p[0] - at[0], a.p[1] - at[1], a.p[2] - at[2]) - Math.hypot(b.p[0] - at[0], b.p[1] - at[1], b.p[2] - at[2]))[0];
      s ??= dials[0] ?? sets[0];
      const i = STATIONS.findIndex((q) => q.id === s.station);
      s.station = STATIONS[(i + 1) % STATIONS.length].id;
      dialled.add(s.id);
      // Between two stations there is a third one, that nobody runs.
      if (s === on) {
        v.hush("radio");
        v.tape("hiss", { vol: 0.12, dur: 0.42, rise: 0.02, hz: [900, 3200], q: 1.2, bus: "radio" });
        v.tone({ hz: [2400, 700], vol: 0.02, dur: 0.3, rise: 0.05, bus: "radio" });
        station = s.station;
        laid = 0;
        // The clock goes on; the first notes come through the noise.
      }
      return s.station;
    },
    phone(to) {
      own.on = to !== null;
      if (to) own.station = to;
    },
    get onPhone() {
      return own.on ? own.station : null;
    },
    party(yes, at) {
      band.on = yes;
      if (at) band.p = [at[0], at[1] + 1.4, at[2]];
    },
    request(name) {
      for (const { id } of STATIONS) {
        const program = programOf(id);
        const first = program.slots.findIndex((s) => program.names[s.tune] === name);
        if (first < 0) continue;
        asked.by = id;
        asked.from = v.now + NEEDLE_S;
        began[id] = program.slots[first].start - asked.from;
        // They have a loudspeaker of their own in there, and it plays what they send, whoever has been at its dial.
        for (const s of sets) if (!s.only && !s.hourly && Math.hypot(s.p[0] - own.p[0], s.p[1] - own.p[1], s.p[2] - own.p[2]) < BESIDE) s.station = id;
        if (station === id) {
          v.hush("radio");
          laid = 0;
        }
        return;
      }
    },
    get station() {
      return on && level > 0.01 ? station : null;
    },
    get heard() {
      return smooth01(TAKES[0], TAKES[1], level);
    },
    get tuneName() {
      if (!station || slot < 0) return null;
      const p = programOf(station);
      const s = p.slots[slot];
      return s && s.bar ? p.names[s.tune] : null;
    },
    wants(name) {
      return near !== null && (stripOf(near) === name || name === "voices");
    },
    allow(yes) {
      allowed = yes;
    },
  };
}
