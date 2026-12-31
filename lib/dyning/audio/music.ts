/**
 * The music: written as it goes, a sixteenth note at a time.
 *
 * It is there the way a radio on a beach is there. Roaming, it is a slow
 * pad and now and then a line on a thumb piano, with more rests in it than
 * notes. On a wave a pulse joins (three, three and two: the islands' own
 * count), and brushes when the ride goes well. Shut in under a lip all of
 * it stops but one chord, that does not say where it is going. When a ride
 * ends the chord comes home.
 *
 * Sixteen beats take thirteen seconds, which is what the swell takes from
 * crest to crest: stand still and the waves come in on the beat.
 *
 * Pure: this file only says which notes, when. audio.ts plays them.
 */
import { CHORDS, five, type ChordName } from "./scale";
import type { StruckName } from "./textures";
import type { Slide } from "./voices";

/** Seconds a sixteenth note lasts: the swell's thirteen seconds in sixty-four parts. */
export const STEP_S = 13 / 64;
const BAR = 16;

export type Mood = {
  riding: boolean;
  /** 0..1 how well the ride is going. */
  flow: number;
  /** 0..1 inside the wave. */
  tube: number;
  /** 0..1 under water, or getting over it. */
  hush: number;
  night: number;
};

export type Note =
  | { v: StruckName; midi: number; vel: number; at: number; pan: number; short?: number }
  | { v: "brush"; vel: number; at: number; pan: number; rate: number | Slide; dur: number }
  /** Hold this chord from now on, in place of the last one. */
  | { v: "hold"; notes: readonly number[]; vol: number; rise: number; let: number; at: number };

export type Composer = {
  /** The notes of the next sixteenth. `out` is emptied first and returned. */
  step(m: Mood, out: Note[]): Note[];
  /** A ride is over: come home to the first chord, and leave room for what is being said. */
  resolve(): void;
  /** Begin again, as after a silence. */
  reset(): void;
  readonly chord: ChordName;
};

/** Where in two bars the notes of a line fall, in sixteenths. */
const LINES: readonly (readonly number[])[] = [
  [0, 6, 12, 16],
  [0, 4, 6, 14, 20],
  [2, 8, 10, 16, 22],
  [0, 10, 12, 18],
  [4, 6, 8, 16, 26],
  [0, 3, 6, 12, 19, 22],
  [8, 14, 16, 22],
];
/** The pulse of a ride: 3 3 2, 3 3 2. */
const PULSE = [0, 3, 6, 8, 11, 14];

export function createComposer(rand: () => number): Composer {
  let n = 0;
  let chord: ChordName = "D";
  /** Sixteenths until the chord changes. */
  let left = 0;
  let line: { at: number; step: number; vel: number }[] = [];
  let lineAt = 0;
  /** The figure the last line walked: kept, so the next can answer it. */
  let walk: number[] = [];
  let beats: readonly number[] = LINES[0];
  let sinceLine = 9;
  let held = false;
  let quiet = 0;
  let home = false;
  /** Sixteenths of room left after a ride, with nothing but the pad in it. */
  let room = 0;
  let wasNight = false;

  const pick = <T>(of: readonly T[]): T => of[Math.min(of.length - 1, Math.floor(rand() * of.length))];

  /** The step of the five-note scale nearest to a note of the chord: where a line may rest. */
  function rest(step: number, base: number): number {
    const tones = CHORDS[chord].pad.map((p) => ((p % 12) + 12) % 12);
    for (const d of [0, -1, 1, -2, 2]) if (tones.includes(((five(step + d, base) % 12) + 12) % 12)) return step + d;
    return step;
  }

  /** Write a line of two bars, or decide to say nothing. */
  function compose(m: Mood): void {
    line = [];
    lineAt = 0;
    sinceLine++;
    // Mostly rests. Having just spoken it seldom goes on; having said nothing for two chords it nearly always does.
    const due = sinceLine <= 1 ? 0.2 : sinceLine === 2 ? 0.45 : 0.95;
    if (rand() > due * (m.night > 0.5 ? 0.8 : 1)) return;
    const base = m.night > 0.5 ? 62 : 74;
    // Half the time the same figure comes back, a step or two away: that is what makes it a tune.
    if (walk.length === 0 || rand() < 0.5) {
      beats = pick(LINES);
      walk = [];
      let at = Math.floor(rand() * 4);
      for (let i = 0; i < beats.length; i++) {
        walk.push(at);
        at += pick([-2, -1, -1, 1, 1, 2, 3]);
        if (at > 7) at -= 3;
        if (at < -2) at += 3;
      }
    }
    const move = pick([0, 0, 1, -1, 2]);
    line = beats.map((b, i) => {
      const last = i === beats.length - 1;
      const s = Math.max(-3, Math.min(8, walk[i] + move));
      return { at: b, step: last ? rest(s, base) : s, vel: (i === 0 ? 0.36 : 0.26) + 0.1 * rand() };
    });
    sinceLine = 0;
  }

  return {
    get chord() {
      return chord;
    },

    resolve() {
      home = true;
    },

    reset() {
      n = 0;
      chord = "D";
      left = 0;
      line = [];
      held = false;
      quiet = 0;
      home = false;
      room = 0;
    },

    step(m, out) {
      out.length = 0;
      const night = m.night > 0.5;
      const human = () => rand() * 0.012;

      // ── Inside the wave: one chord, and time stops ──
      if (m.tube > 0.5 && !held) {
        held = true;
        chord = "held";
        line = [];
        out.push({ v: "hold", notes: CHORDS.held.pad, vol: 0.2, rise: 0.5, let: 0.25, at: 0 });
      }
      if (held) {
        if (m.tube > 0.25) return out;
        held = false;
        // Out of it on the one, wherever that was.
        home = true;
      }

      // ── Under water: nothing is begun ──
      if (m.hush > 0.35 || home) quiet = m.hush > 0.35 ? 6 : quiet;
      if (m.hush > 0.35) return out;
      if (quiet > 0) {
        quiet--;
        if (!home) return out;
      }

      // ── The chord ──
      if (home) {
        home = false;
        n = 0;
        left = 0;
        line = [];
        room = m.riding ? 0 : 2 * BAR;
      }
      const beat = n % BAR;
      if (left <= 0) {
        const fresh = n === 0;
        // Dusk and dawn change what the same notes lean on.
        if (fresh || night !== wasNight) chord = night ? "nBm" : "D";
        else chord = pick(CHORDS[chord].next);
        wasNight = night;
        left = m.riding ? BAR : 2 * BAR;
        out.push({ v: "hold", notes: CHORDS[chord].pad, vol: m.riding ? 0.17 : 0.2, rise: fresh ? 1.2 : 2.2, let: 1.3, at: 0 });
        if (!m.riding && room <= 0) compose(m);
        // The floor of the chord, half the time.
        if (!m.riding && rand() < 0.5) out.push({ v: "tongue", midi: CHORDS[chord].bass + (CHORDS[chord].bass < 45 ? 12 : 0), vel: 0.3, at: human(), pan: -0.15, short: 3 });
      }

      if (m.riding) {
        const c = CHORDS[chord];
        const p = PULSE.indexOf(beat);
        const strong = beat === 0 || beat === 8;
        // Nobody plays the same bar twenty times: now and then a note is left out, or another of the chord's put there.
        if (p >= 0 && (strong || rand() > 0.1)) {
          const note = !strong && rand() < 0.2 ? c.roll[(p + 2) % c.roll.length] : c.roll[p];
          const vel = (strong ? 0.42 : 0.27) + 0.12 * m.flow + 0.04 * rand();
          out.push({ v: night ? "tongue" : "marimba", midi: note, vel, at: human(), pan: p % 2 ? 0.28 : -0.28, short: night ? 0.9 : undefined });
          // Going well, the thumb piano rolls along with it, higher up.
          if (m.flow > 0.55 && (p === 1 || p === 4 || (m.flow > 0.8 && p === 5)))
            out.push({ v: "kalimba", midi: note + (note < 74 ? 12 : 0), vel: 0.13 + 0.17 * m.flow, at: human(), pan: p % 2 ? -0.35 : 0.35 });
        }
        if (beat === 0 || (beat === 10 && m.flow > 0.35)) out.push({ v: "tongue", midi: c.bass, vel: beat === 0 ? 0.8 : 0.55, at: human(), pan: 0, short: 1.3 });
        if (m.flow > 0.3) {
          const up = (m.flow - 0.3) / 0.7;
          if (beat === 4 || beat === 12) out.push({ v: "brush", vel: 0.15 + 0.2 * up, at: human(), pan: 0.12, rate: [0.9, 1.05], dur: 0.26 });
          else if (beat % 2 === 0) out.push({ v: "brush", vel: 0.04 + 0.08 * up * (beat % 4 === 2 ? 1 : 0.6), at: human(), pan: -0.25, rate: 1.7, dur: 0.075 });
          else if (m.flow > 0.75 && rand() < 0.4) out.push({ v: "brush", vel: 0.03 + 0.03 * up, at: human(), pan: 0.3, rate: 2, dur: 0.05 });
        }
      } else if (room > 0) room--;
      else {
        for (const q of line) {
          if (q.at !== lineAt) continue;
          const midi = five(q.step, night ? 62 : 74);
          const pan = (q.step - 3) * 0.06;
          out.push({ v: night ? "tongue" : "kalimba", midi, vel: q.vel, at: human(), pan });
          // Something across the water says it again.
          if (rand() < 0.42) out.push({ v: "kalimba", midi: night ? midi + 12 : midi, vel: q.vel * 0.26, at: STEP_S * 3 + human(), pan: -pan * 1.5 + 0.3 });
        }
        lineAt++;
      }

      n++;
      left--;
      return out;
    },
  };
}
