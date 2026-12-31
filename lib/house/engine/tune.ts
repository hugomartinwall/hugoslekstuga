/**
 * What the radio in the workshop plays: a short waltz in D minor, two parts,
 * each played twice. Written for this house; nobody else's music.
 *
 * Notes are MIDI numbers with their length in beats; 0 is a rest.
 */

type Note = readonly [pitch: number, beats: number];

export const BEAT = 60 / 112;

const PART_A: readonly Note[] = [
  [69, 1], [74, 0.5], [76, 0.5], [77, 1],
  [76, 1.5], [74, 0.5], [72, 1],
  [74, 1], [69, 1], [65, 1],
  [69, 3],
  [70, 1], [69, 0.5], [70, 0.5], [74, 1],
  [72, 1.5], [69, 0.5], [65, 1],
  [67, 1], [64, 1], [73, 1],
  [74, 3],
];
const PART_B: readonly Note[] = [
  [77, 1], [72, 0.5], [77, 0.5], [81, 1],
  [79, 1.5], [77, 0.5], [76, 1],
  [77, 1], [74, 1], [69, 1],
  [70, 2], [74, 1],
  [81, 1], [79, 0.5], [77, 0.5], [72, 1],
  [76, 1.5], [77, 0.5], [79, 1],
  [76, 1], [73, 1], [69, 1],
  [74, 3],
];

/** One chord a bar: the bass note, and the two that answer it. */
type Chord = readonly [bass: number, a: number, b: number];
const Dm: Chord = [50, 57, 65];
const C: Chord = [48, 55, 64];
const Am: Chord = [45, 57, 60];
const Gm: Chord = [43, 58, 62];
const F: Chord = [53, 57, 60];
const A7: Chord = [45, 55, 61];
const Bb: Chord = [46, 58, 62];
const UNDER_A: readonly Chord[] = [Dm, C, Dm, Am, Gm, F, A7, Dm];
const UNDER_B: readonly Chord[] = [F, C, Dm, Bb, F, C, A7, Dm];

export type Struck = { at: number; pitch: number; force: number };

/** The whole tune as a list of strokes: when, which note, how hard. */
export function tune(): { strokes: Struck[]; length: number } {
  const strokes: Struck[] = [];
  let n = 0;
  // a hand is never exactly on the beat, nor twice as hard
  const loose = () => {
    n++;
    return Math.sin(n * 12.9898) * 43758.5453 - Math.floor(Math.sin(n * 12.9898) * 43758.5453) - 0.5;
  };
  let bar = 0;
  const part = (notes: readonly Note[], under: readonly Chord[]) => {
    let beat = bar * 3;
    for (const [pitch, beats] of notes) {
      const strong = (beat - bar * 3) % 3 === 0;
      if (pitch) strokes.push({ at: Math.max(0, beat * BEAT + loose() * 0.018), pitch, force: (strong ? 0.86 : 0.7) + loose() * 0.14 });
      beat += beats;
    }
    under.forEach(([bass, a, b], i) => {
      const at = (bar + i) * 3 * BEAT;
      strokes.push({ at: at + 0.004, pitch: bass, force: 0.46 + loose() * 0.06 });
      for (const k of [1, 2]) {
        const t = at + k * BEAT + loose() * 0.014;
        strokes.push({ at: t, pitch: a, force: 0.22 + loose() * 0.05 }, { at: t + 0.012, pitch: b, force: 0.24 + loose() * 0.05 });
      }
    });
    bar += under.length;
  };
  part(PART_A, UNDER_A);
  part(PART_A, UNDER_A);
  part(PART_B, UNDER_B);
  part(PART_B, UNDER_B);
  strokes.sort((x, y) => x.at - y.at);
  return { strokes, length: bar * 3 * BEAT };
}

export const hertz = (midi: number): number => 440 * Math.pow(2, (midi - 69) / 12);

/** The hanging letters are a chime: one note each, in the key of the tune. */
export const CHIME: readonly number[] = [50, 53, 55, 57, 60, 62, 65, 67, 69, 72, 74, 77, 79];
