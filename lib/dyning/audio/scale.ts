/**
 * The one key everything in Dyning is tuned to: D.
 *
 * A trick, a glass float, a cricket and the pad under them are started by
 * different hands at any moment, so none of them may be able to clash.
 * What the ride and the interface play comes from five notes (D E F# A B),
 * and every chord below is built from those five and G. Any of the five
 * is at home over any of the chords, by day and by night.
 */

/** The five notes, as steps above D. */
export const FIVE = [0, 2, 4, 7, 9] as const;

/** D above middle C (MIDI). */
export const HOME = 62;

/** The n-th of the five notes counting up from `from` (a D); negative counts down. */
export function five(n: number, from = HOME): number {
  const oct = Math.floor(n / FIVE.length);
  return from + oct * 12 + FIVE[n - oct * FIVE.length];
}

export const hz = (midi: number): number => 440 * Math.pow(2, (midi - 69) / 12);

export type Chord = {
  /** The low note, for the tongue drum. */
  bass: number;
  /** The pad: four notes, close to where they were in the last chord, so the change is a sigh and not a jump. */
  pad: readonly number[];
  /** What a rolling figure walks through. */
  roll: readonly number[];
  /** Where it may go next. A chord named twice is twice as likely. */
  next: readonly ChordName[];
};

export type ChordName = "D" | "G" | "Bm" | "A" | "F#" | "nBm" | "nG" | "nEm" | "nA" | "held";

/** By day they lean on D and G. By night the same notes lean on B minor and E minor: same water, no sun. */
export const CHORDS: Record<ChordName, Chord> = {
  D: { bass: 50, pad: [50, 57, 64, 66], roll: [62, 69, 74, 66, 69, 78], next: ["G", "G", "Bm", "F#", "A"] },
  G: { bass: 43, pad: [50, 59, 62, 66], roll: [62, 66, 74, 71, 66, 74], next: ["D", "D", "A", "Bm"] },
  Bm: { bass: 47, pad: [54, 57, 62, 66], roll: [59, 66, 74, 69, 66, 74], next: ["G", "G", "A", "D"] },
  A: { bass: 45, pad: [52, 57, 62, 64], roll: [57, 64, 74, 69, 64, 71], next: ["D", "D", "Bm", "G"] },
  "F#": { bass: 42, pad: [50, 57, 62, 66], roll: [57, 62, 69, 74, 66, 69], next: ["G", "G", "Bm"] },
  nBm: { bass: 47, pad: [54, 57, 62, 66], roll: [59, 66, 69, 74, 66, 69], next: ["nG", "nG", "nEm", "nA"] },
  nG: { bass: 43, pad: [50, 59, 62, 66], roll: [55, 62, 66, 71, 62, 69], next: ["nEm", "nBm", "nA"] },
  nEm: { bass: 40, pad: [50, 55, 59, 66], roll: [52, 59, 66, 71, 62, 66], next: ["nBm", "nA", "nG"] },
  nA: { bass: 45, pad: [52, 57, 59, 62], roll: [57, 64, 69, 71, 64, 69], next: ["nBm", "nBm", "nG"] },
  // Inside the wave: a chord with nothing at the bottom of it, that does not say where it is going.
  held: { bass: 43, pad: [57, 59, 62, 66], roll: [], next: ["D"] },
};

/** Every pitch the music may play, as steps above D: the five, and G. */
export const ALLOWED: readonly number[] = [0, 2, 4, 5, 7, 9];
