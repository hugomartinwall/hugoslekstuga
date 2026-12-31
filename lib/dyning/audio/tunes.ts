/**
 * Three stations and what they play: ten tunes, written here, for a band
 * that only exists as single notes in three small files.
 *
 *   Radio Saltvik   a guitar through a wet spring, a bass, brushes
 *   Kvällsvågen     steel strings, a marimba, a double bass, a shaker
 *   Småtimmarna     a soft electric piano, a drum machine, the sea
 *
 * Every tune has a form: an intro, a theme, a turn, somebody taking a solo,
 * an end. The themes are written out, note by note. The band round them,
 * and the solos, are worked out bar by bar from the chords with dice that
 * fall the same way for the same bar of the same round, and another way in
 * the next: a station goes on for more than eight minutes before it comes
 * round, and then it is not quite the same evening.
 *
 * All of it is in D and its relations, like the rest of the game
 * (scale.ts): a coin picked up beside a radio is in tune with it.
 *
 * Pure: this file only says which notes, when. radio.ts plays them.
 */
import type { StationId } from "../types";
import { speech } from "./people";
import { seeded } from "./textures";

export type { StationId };

/** One note, `at` seconds into its bar. `cut` is a drum or a syllable; `inst` with a pitch is a string, a bar, a key. */
export type RadioNote = { at: number; vol: number; pan: number; dur?: number } & ({ inst: Inst; midi: number } | { drum: string } | { word: string; rate: number } | { sea: number });
export type Inst = "guitar" | "bass" | "steel" | "marimba" | "upright" | "piano" | "round";

type Part = {
  /** One word a bar, or two with a comma between. */
  chords: string;
  /** The theme: bars parted by "|", notes as name and octave, "/" and how many eighths. "-" is a rest, "~" plucks it all the way through. */
  lead?: string;
};
type Tune = {
  name: string;
  bpm: number;
  /** Eighths in a bar. */
  eighths: 8 | 6;
  /** How late the eighths between the beats come: 0 straight, a third is a triplet. */
  swing: number;
  /** I intro, A theme, B turn, S solo, E end. */
  form: string;
  A: Part;
  B: Part;
  /** The band's way with it: which of its patterns. */
  feel: number;
  /** The chord it ends on. */
  home: string;
};

/** Names of the notes, as steps above C. */
const STEPS: Readonly<Record<string, number>> = { c: 0, d: 2, e: 4, f: 5, g: 7, a: 9, b: 11 };
/** What is in each chord, root first, as steps above C. */
const CHORD: Readonly<Record<string, readonly number[]>> = {
  D: [2, 6, 9],
  Dmaj9: [2, 6, 1, 4, 9],
  Em7: [4, 7, 11, 2],
  Em9: [4, 7, 2, 6, 11],
  "F#m7": [6, 9, 1, 4],
  G: [7, 11, 2],
  Gmaj7: [7, 11, 2, 6],
  Gmaj9: [7, 11, 6, 9, 2],
  A: [9, 1, 4],
  A13: [9, 1, 7, 6, 4],
  Asus: [9, 2, 4, 7],
  Bm: [11, 2, 6],
  Bm7: [11, 2, 6, 9],
  Bm9: [11, 2, 9, 1, 6],
};
/** The five of B minor: what a solo is made of. */
const PENTA = [11, 2, 4, 6, 9];

const TUNES: Readonly<Record<StationId, readonly Tune[]>> = {
  surf: [
    {
      name: "Torrfisk",
      home: "Bm",
      bpm: 152,
      eighths: 8,
      swing: 0,
      form: "IAABASSBAAE",
      feel: 0,
      A: {
        chords: "Bm Bm A A G G F#m7 F#m7",
        lead: "b3/2 d4/1 f#4/1 e4/2 d4/2 | b3/1 a3/1 b3/4 -/2 | a3/2 c#4/1 e4/1 d4/2 c#4/2 | a3/1 g3/1 a3/4 -/2 | g3/2 b3/1 d4/1 g4/2 f#4/2 | e4/1 d4/1 e4/2 d4/2 b3/2 | ~f#4/4 ~e4/2 ~d4/2 | ~c#4/4 a3/1 c#4/1 -/2",
      },
      B: {
        chords: "G D A Bm G D A A",
        lead: "~d5/3 b4/1 d5/2 g5/2 | ~f#5/3 d5/1 a4/4 | ~e5/3 c#5/1 e5/2 a5/2 | ~f#5/6 -/2 | g5/2 f#5/1 e5/1 d5/2 b4/2 | a4/2 d5/2 f#5/2 a5/2 | ~e5/8 | ~e5/4 c#5/1 b4/1 a4/1 c#5/1",
      },
    },
    {
      name: "Fyren blinkar",
      home: "D",
      bpm: 104,
      eighths: 8,
      swing: 0.32,
      form: "IAABASBAE",
      feel: 1,
      A: {
        chords: "D Bm7 G A D Bm7 G,A D",
        lead: "f#4/3 a4/1 d5/4 | c#5/2 b4/1 a4/1 f#4/4 | g4/3 b4/1 d5/3 e5/1 | c#5/4 -/1 a4/1 b4/1 c#5/1 | d5/3 e5/1 f#5/4 | e5/2 d5/1 c#5/1 b4/4 | b4/2 d5/2 c#5/2 e5/2 | d5/6 -/2",
      },
      B: {
        chords: "Em7 A D Bm7 Em7 A D A",
        lead: "g5/3 f#5/1 e5/2 b4/2 | e5/3 d5/1 c#5/2 a4/2 | d5/2 e5/2 f#5/2 a5/2 | f#5/6 d5/2 | ~e5/4 g5/2 f#5/2 | ~e5/4 c#5/2 a4/2 | ~d5/8 | ~c#5/4 a4/1 b4/1 c#5/1 e5/1",
      },
    },
    {
      name: "Moped till Byn",
      home: "Em7",
      bpm: 138,
      eighths: 8,
      swing: 0.16,
      form: "IAABASSBAE",
      feel: 2,
      A: {
        chords: "Em7 Em7 A A Em7 Em7 G A",
        lead: "e3/1 e3/1 g3/1 a3/1 b3/2 a3/1 g3/1 | e3/2 -/1 d3/1 e3/2 -/2 | a3/1 a3/1 c#4/1 d4/1 e4/2 d4/1 c#4/1 | a3/2 -/1 g3/1 a3/2 -/2 | e4/1 e4/1 g4/1 a4/1 b4/2 a4/1 g4/1 | e4/3 d4/1 e4/2 g4/2 | b4/2 a4/1 g4/1 d4/2 g4/2 | ~a4/4 c#4/1 d4/1 e4/1 c#4/1",
      },
      B: {
        chords: "G D Em7 Bm G D A A",
        lead: "b4/3 d5/1 g5/4 | f#5/3 d5/1 a4/4 | g4/3 b4/1 e5/4 | d5/3 b4/1 f#4/4 | ~b4/4 ~d5/4 | ~a4/4 ~f#5/4 | ~e5/8 | c#5/1 b4/1 a4/1 g4/1 e4/1 d4/1 c#4/1 a3/1",
      },
    },
    {
      name: "Vågbrytaren",
      home: "D",
      bpm: 126,
      eighths: 8,
      swing: 0.06,
      form: "IAABASBAE",
      feel: 2,
      A: {
        chords: "D G D A D G Em7,A D",
        lead: "d4/1 f#4/1 a4/2 d5/2 a4/2 | b4/3 a4/1 g4/2 b4/2 | a4/1 f#4/1 d4/2 f#4/2 a4/2 | e4/5 -/1 c#4/1 e4/1 | d4/1 f#4/1 a4/2 d5/2 f#5/2 | g5/3 f#5/1 d5/2 b4/2 | e5/2 d5/1 b4/1 c#5/2 e5/2 | d5/5 -/3",
      },
      B: {
        chords: "Bm G A D Bm G A A",
        lead: "~f#5/4 d5/2 b4/2 | ~g5/4 d5/2 b4/2 | ~a5/4 e5/2 c#5/2 | f#5/3 e5/1 d5/4 | b4/1 d5/1 f#5/2 b5/2 a5/2 | g5/2 f#5/1 e5/1 d5/2 g5/2 | ~e5/8 | ~c#5/4 a4/1 b4/1 c#5/1 e5/1",
      },
    },
  ],
  kvall: [
    {
      name: "Hängmattan",
      home: "D",
      bpm: 84,
      eighths: 8,
      swing: 0.12,
      form: "IAABASABE",
      feel: 0,
      A: {
        chords: "D Gmaj7 D A Bm7 Gmaj7 Em7,A D",
        lead: "f#5/2 a5/1 f#5/1 e5/2 d5/2 | b4/3 d5/1 -/4 | f#5/2 a5/1 b5/1 a5/2 f#5/2 | e5/5 -/3 | d5/2 f#5/1 d5/1 b4/2 a4/2 | b4/3 d5/1 g5/2 f#5/2 | e5/2 g5/2 e5/2 c#5/2 | d5/5 -/3",
      },
      B: {
        chords: "Gmaj7 A F#m7 Bm7 Gmaj7 A D D",
        lead: "b5/3 a5/1 g5/2 d5/2 | c#6/3 b5/1 a5/2 e5/2 | a5/2 f#5/1 e5/1 c#5/4 | d5/2 f#5/2 b5/4 | g5/3 a5/1 b5/2 g5/2 | a5/3 b5/1 a5/2 e5/2 | f#5/2 e5/1 d5/1 a4/4 | -/8",
      },
    },
    {
      name: "Lyktor",
      home: "Bm",
      bpm: 96,
      eighths: 6,
      swing: 0,
      form: "IABASBAE",
      feel: 1,
      A: {
        chords: "Bm Bm G G D D A A Bm Bm G G Em7 A Bm Bm",
        lead: "f#5/4 d5/2 | b4/4 -/2 | d5/2 e5/2 d5/2 | b4/6 | a4/4 d5/2 | f#5/4 a5/2 | e5/6 | -/2 c#5/2 e5/2 | f#5/4 d5/2 | b4/2 d5/2 f#5/2 | g5/4 f#5/2 | d5/6 | e5/2 g5/2 b5/2 | a5/2 g5/2 e5/2 | f#5/2 d5/2 c#5/2 | b4/6",
      },
      B: {
        chords: "G A D Bm G A D D G A F#m7 Bm7 Em7 A D A",
        lead: "b5/4 g5/2 | a5/4 e5/2 | f#5/2 a5/2 d6/2 | b5/6 | g5/2 b5/2 g5/2 | e5/2 a5/2 e5/2 | f#5/6 | -/6 | b5/2 a5/2 g5/2 | c#6/2 b5/2 a5/2 | a5/4 f#5/2 | d5/6 | g5/2 e5/2 b4/2 | c#5/2 e5/2 a5/2 | f#5/4 d5/2 | e5/6",
      },
    },
    {
      name: "Sista båten",
      home: "D",
      bpm: 100,
      eighths: 8,
      swing: 0.05,
      form: "IAABASBAE",
      feel: 2,
      A: {
        chords: "Gmaj7 Gmaj7 F#m7 F#m7 Em7 A D D",
        lead: "-/1 b4/1 d5/1 f#5/1 -/1 f#5/1 e5/1 d5/1 | f#5/3 e5/1 d5/2 b4/2 | -/1 a4/1 c#5/1 e5/1 -/1 e5/1 d5/1 c#5/1 | e5/3 d5/1 c#5/2 a4/2 | -/1 g4/1 b4/1 d5/1 g5/2 f#5/1 e5/1 | c#5/3 e5/1 a5/2 g5/2 | f#5/3 d5/1 a4/4 | -/8",
      },
      B: {
        chords: "Bm7 Em7 Bm7 Em7 Gmaj7 A D A",
        lead: "d5/3 b4/1 f#5/4 | e5/3 b4/1 g5/4 | f#5/3 d5/1 b5/4 | a5/2 g5/2 e5/2 b4/2 | d5/1 e5/1 g5/1 b5/1 a5/2 g5/2 | e5/1 g5/1 a5/1 c#6/1 b5/2 a5/2 | f#5/6 -/2 | e5/4 c#5/2 a4/2",
      },
    },
  ],
  natt: [
    {
      name: "Öppet fönster",
      home: "Bm9",
      bpm: 68,
      eighths: 8,
      swing: 0.1,
      form: "IAABSAE",
      feel: 0,
      A: {
        chords: "Bm9 Gmaj9 Em9 Asus Bm9 Gmaj9 Em9 F#m7",
        lead: "f#5/3 e5/1 d5/4 | -/2 b4/1 d5/1 a5/4 | g5/2 f#5/1 e5/1 b4/4 | -/4 e5/2 d5/2 | f#5/3 a5/1 b5/4 | a5/2 f#5/1 d5/1 b4/4 | g4/1 b4/1 d5/1 f#5/1 e5/4 | -/4 c#5/2 a4/2",
      },
      B: {
        chords: "Gmaj9 A13 F#m7 Bm7 Gmaj9 A13 Bm9 Bm9",
        lead: "b5/4 a5/2 f#5/2 | e5/6 -/2 | a5/4 e5/2 c#5/2 | d5/6 -/2 | b4/2 d5/2 f#5/2 a5/2 | g5/2 e5/2 c#5/4 | d5/3 c#5/1 b4/4 | -/8",
      },
    },
    {
      name: "Neonsill",
      home: "Dmaj9",
      bpm: 76,
      eighths: 8,
      swing: 0.14,
      form: "IAABASBAE",
      feel: 1,
      A: {
        chords: "Dmaj9 Bm7 Gmaj7 A13 Dmaj9 Bm7 Gmaj7 A13",
        lead: "a5/2 f#5/2 e5/1 f#5/3 | d5/4 -/4 | b4/2 d5/1 f#5/1 g5/2 f#5/2 | e5/4 -/4 | a5/2 f#5/2 e5/1 f#5/3 | b5/3 a5/1 f#5/2 d5/2 | g5/2 f#5/2 d5/2 b4/2 | c#5/2 e5/2 a4/4",
      },
      B: {
        chords: "Em9 A13 Dmaj9 Dmaj9 Em9 F#m7 Gmaj7 A13",
        lead: "-/2 g5/2 f#5/1 e5/1 b4/2 | c#5/4 e5/4 | f#5/1 e5/1 f#5/2 a5/4 | -/8 | -/2 g5/2 b5/1 a5/1 g5/2 | a5/2 e5/2 c#5/4 | d5/2 b4/2 d5/2 g5/2 | f#5/2 e5/6",
      },
    },
    {
      name: "Inga bilar",
      home: "Em9",
      bpm: 72,
      eighths: 8,
      swing: 0.18,
      form: "IAABASAE",
      feel: 2,
      A: {
        chords: "Em9 A13 Em9 A13 Gmaj7 F#m7 Em9 Em9",
        lead: "b4/1 d5/1 e5/2 g5/2 f#5/2 | e5/3 c#5/1 -/4 | b4/1 d5/1 e5/2 b5/2 a5/2 | g5/3 e5/1 -/4 | d5/2 g5/2 f#5/2 d5/2 | c#5/2 e5/2 a5/4 | g5/2 f#5/1 e5/1 d5/2 b4/2 | e5/6 -/2",
      },
      B: {
        chords: "Bm7 Bm7 Em9 Em9 Bm7 Gmaj7 A13 A13",
        lead: "d5/3 f#5/1 b5/4 | a5/3 f#5/1 d5/4 | e5/3 g5/1 b5/4 | a5/2 g5/2 e5/4 | f#5/2 d5/2 b4/4 | b4/2 d5/2 g5/4 | e5/8 | c#5/4 a4/4",
      },
    },
  ],
};

/** What is said between them. Nobody will ever make out a word of it: it only lends its length and its tune. */
const SAID: Readonly<Record<StationId, readonly string[]>> = {
  surf: [
    "Så där ja. Det var det. Och nu, lite väder: det blåser från öster, som i går, och som i morgon med, tror jag.",
    "Hallå hallå. En blå cykel har hittats i hamnen. Den som saknar en blå cykel, vi vet inte mer än så. Då kör vi igen!",
    "Det är Radio Saltvik, vi är de enda här. Vågen vid Mormor är fyra meter, sa hon. Eller om hon var fyra meter. Vi spelar en till.",
  ],
  kvall: [
    "God kväll. Nu tänder de lyktorna nere på kajen, ser jag. Vi tar det lugnt här.",
    "Mm. Den där skrev min farbror, efter middagen. Och den här, den skrev ingen.",
    "Sista båten har gått. Så då är ni kvar. Det gör ingenting, vi är också kvar.",
  ],
  natt: ["Är någon vaken? Nej. Bra.", "Klockan är någonting. Havet låter som i går.", "Vi pratar tyst nu, för grannen sover. Här kommer en långsam."],
};
export const PRESENTER: Readonly<Record<StationId, string>> = { surf: "Birger", kvall: "Fru Alm", natt: "Tyra" };

export const STATIONS: readonly { readonly id: StationId; readonly name: string }[] = [
  { id: "surf", name: "Radio Saltvik" },
  { id: "kvall", name: "Kvällsvågen" },
  { id: "natt", name: "Småtimmarna" },
];

// ---------------------------------------------------------------- reading what is written

type LeadNote = { at: number; len: number; midi: number; pluck: boolean };
type Bar = {
  tune: Tune;
  /** Which part of the form, how far into it, and how long it is, in bars. */
  part: string;
  n: number;
  of: number;
  /** How many times that part has come before in this tune. */
  time: number;
  chords: readonly (readonly number[])[];
  lead: readonly LeadNote[];
};
/** One stretch of the program: a bar, or somebody talking. */
type Slot = { start: number; seconds: number; tune: number; bar: Bar | null; said: string | null };

export function noteOf(name: string): number {
  const m = /^([a-g])(#?)(\d)$/.exec(name);
  if (!m) throw new Error(`dyning: no such note: ${name}`);
  return 12 * (Number(m[3]) + 1) + STEPS[m[1]] + (m[2] ? 1 : 0);
}

function readLead(text: string | undefined, bars: number, eighths: number): LeadNote[][] {
  const out: LeadNote[][] = Array.from({ length: bars }, () => []);
  if (!text) return out;
  text.split("|").forEach((bar, i) => {
    let at = 0;
    for (const word of bar.trim().split(/\s+/)) {
      const [name, len] = word.split("/");
      const n = Number(len);
      if (name !== "-") out[i].push({ at, len: n, midi: noteOf(name.replace("~", "")), pluck: name.startsWith("~") });
      at += n;
    }
    if (at !== eighths) throw new Error(`dyning: a bar of ${at} eighths: ${bar}`);
  });
  return out;
}
const readChords = (text: string): (readonly number[])[][] => text.split(" ").map((bar) => bar.split(",").map((c) => CHORD[c]));

export type Program = {
  readonly seconds: number;
  readonly slots: readonly Slot[];
  readonly names: readonly string[];
  /** Which stretch is on at `t` seconds into the program. */
  at(t: number): number;
};

const programs = new Map<StationId, Program>();

/** A whole round of a station: what is on when. Worked out once. */
export function programOf(id: StationId): Program {
  const had = programs.get(id);
  if (had) return had;
  const slots: Slot[] = [];
  let t = 0;
  TUNES[id].forEach((tune, k) => {
    const sec = (tune.eighths * 30) / tune.bpm;
    const count: Record<string, number> = {};
    for (const part of tune.form) {
      const from = part === "B" ? tune.B : tune.A;
      const chords = readChords(from.chords);
      const whole = chords.length;
      const lead = readLead(from.lead, whole, tune.eighths);
      const of = part === "I" || part === "E" ? 4 : whole;
      const time = count[part] ?? 0;
      count[part] = time + 1;
      for (let n = 0; n < of; n++) {
        // It goes in over the first bars of the theme, and out over the last.
        const i = part === "E" ? whole - of + n : n;
        slots.push({ start: t, seconds: sec, tune: k, bar: { tune, part, n, of, time, chords: chords[i], lead: part === "I" || part === "S" ? [] : lead[i] }, said: null });
        t += sec;
      }
    }
    // The last chord rings out, somebody says something, and then there is the next.
    const said = SAID[id][k % SAID[id].length];
    const long = 4.5 + said.length * 0.062;
    slots.push({ start: t, seconds: long, tune: k, bar: null, said });
    t += long;
  });
  const program: Program = {
    seconds: t,
    slots,
    names: TUNES[id].map((q) => q.name),
    at(when) {
      let a = 0;
      let b = slots.length - 1;
      while (a < b) {
        const m = (a + b + 1) >> 1;
        if (slots[m].start <= when) a = m;
        else b = m - 1;
      }
      return a;
    },
  };
  programs.set(id, program);
  return program;
}

// ---------------------------------------------------------------- the band

type Dice = () => number;
type Say = (n: RadioNote) => void;

/** The next step of D major above it or under it. */
const SCALE = new Set([1, 2, 4, 6, 7, 9, 11]);
const beside = (midi: number, way: 1 | -1): number => midi + (SCALE.has((midi + way + 12) % 12) ? way : 2 * way);

/** The chord's own notes, laid close together from `low` up: the next chord's lie next to them, so the hand hardly moves. */
function voicing(chord: readonly number[], low: number, many: number): number[] {
  const all = chord.map((c) => low + ((((c - low) % 12) + 12) % 12)).sort((a, b) => a - b);
  const out = all.slice(0, many);
  while (out.length < many) out.push(out[out.length - all.length] + 12);
  return out;
}
const rootIn = (chord: readonly number[], low: number): number => low + ((((chord[0] - low) % 12) + 12) % 12);
const fifthIn = (chord: readonly number[], low: number): number => {
  const five = (chord[0] + 7) % 12;
  return low + ((((five - low) % 12) + 12) % 12);
};

/** A solo: a small idea of two bars, said, said again a little higher or lower, opened up, and brought home. */
function solo(id: string, bar: Bar, low: number, high: number): LeadNote[] {
  // The idea belongs to the whole solo, so its dice are thrown with the name of that and not of the bar.
  const idea = seeded(id.length * 7919 + hash(id));
  const { eighths } = bar.tune;
  const rhythm: { at: number; len: number }[][] = [0, 1].map(() => {
    const out: { at: number; len: number }[] = [];
    let at = idea() < 0.35 ? 1 : 0;
    while (at < eighths) {
      const len = [1, 1, 2, 2, 3, 4][Math.floor(idea() * 6)];
      if (idea() < 0.8 || out.length === 0) out.push({ at, len: Math.min(len, eighths - at) });
      at += len;
    }
    return out;
  });
  const shape = Array.from({ length: 32 }, () => Math.floor(idea() * 5) - 2);
  const scale: number[] = [];
  for (let m = low; m <= high; m++) if (PENTA.includes(m % 12)) scale.push(m);
  const mid = Math.floor(scale.length * 0.45);
  const u = bar.n / bar.of;
  const lift = u < 0.25 ? 0 : u < 0.5 ? 1 : u < 0.75 ? 3 : 1;
  const own = seeded(hash(id) + bar.n * 101);
  const last = bar.n === bar.of - 1;
  const chord = bar.chords[0];
  if (last) {
    // Home, or at least to the door.
    const m = nearest(scale, chord, scale[mid]);
    return [{ at: 0, len: Math.min(5, eighths), midi: m, pluck: false }];
  }
  let k = (bar.n % 2) * 9;
  let i = mid + lift;
  const out: LeadNote[] = [];
  for (const r of rhythm[bar.n % 2]) {
    i = Math.max(0, Math.min(scale.length - 1, i + shape[k++ % shape.length]));
    // On the beat, a note of the chord; between, whatever lies on the way.
    const m = r.at % 4 === 0 ? nearest(scale, chord, scale[i]) : scale[i];
    if (u >= 0.5 && r.len >= 2 && own() < 0.5) {
      out.push({ at: r.at, len: 1, midi: m, pluck: false }, { at: r.at + 1, len: r.len - 1, midi: scale[Math.min(scale.length - 1, i + 1)], pluck: false });
    } else out.push({ at: r.at, len: r.len, midi: m, pluck: r.len >= 4 && own() < 0.6 });
  }
  return out;
}
const nearest = (scale: readonly number[], chord: readonly number[], to: number): number => {
  let best = to;
  let off = 99;
  for (const m of scale) {
    if (!chord.includes(m % 12)) continue;
    const d = Math.abs(m - to);
    if (d < off) {
      off = d;
      best = m;
    }
  }
  return best;
};
function hash(s: string): number {
  let h = 2166136261;
  for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619);
  return h >>> 0;
}

/** When the n-th eighth of a bar is, s: the ones between the beats come late in a tune that swings. */
const timer = (tune: Tune) => {
  const e = 30 / tune.bpm;
  return (n: number): number => {
    const whole = Math.floor(n);
    const part = n - whole;
    const late = (k: number) => (k % 2 === 1 ? tune.swing * 2 : 0);
    // Between two eighths, in between.
    return (whole + late(whole) * (1 - part) + late(whole + 1) * part + part) * e;
  };
};

/** Radio Saltvik. */
function surfBand(bar: Bar, id: string, dice: Dice, say: Say): void {
  const { tune, part, n, of, time } = bar;
  const t = timer(tune);
  const e = 30 / tune.bpm;
  const slow = tune.feel === 1;
  const last = n === of - 1;
  const ends = part === "E";
  const drum = (name: string, at: number, vol: number, pan = 0) => say({ drum: name, at: t(at) + 0.006 * dice(), vol: vol * (0.88 + 0.24 * dice()), pan });
  const guitar = (midi: number, at: number, len: number, vol: number, pan = 0.12) => say({ inst: "guitar", midi, at, vol: vol * (0.92 + 0.16 * dice()), pan, dur: len });

  if (ends && n >= 2) {
    if (n === 2) {
      // The last chord, let go.
      drum("kick", 0, 0.9);
      drum("ride", 0, 0.8);
      drum("snare", 0, 0.5);
      const home = CHORD[tune.home];
      voicing(home, 52, 4).forEach((m, i) => guitar(m, i * 0.035, 3, 0.5, 0.1));
      say({ inst: "bass", midi: rootIn(home, 28), at: 0, vol: 0.9, pan: -0.05, dur: 1.6 });
    }
    return;
  }

  // ── Brushes ──
  const quiet = part === "I" && n < 2;
  if (!quiet) {
    for (let i = 0; i < 8; i++) {
      if (slow) {
        if (i % 2 === 0 || dice() < 0.8) drum(part === "B" ? "ride" : "hat", i, i % 2 ? 0.28 : 0.42, 0.25);
      } else drum(part === "B" ? "ride" : "hat", i, i % 2 ? 0.34 : 0.5, 0.25);
    }
    drum("swirl", 0, slow ? 0.7 : 0.3, -0.2);
    if (slow) drum("swirl", 4, 0.6, -0.2);
  }
  const hits = tune.feel === 0 ? [2, 3, 6] : tune.feel === 1 ? [2, 6] : [2, 6, 7];
  if (last && part !== "I") {
    // Round the drums and over the edge into what comes.
    drum("kick", 0, 0.9);
    drum("snare", 2, 0.75);
    [4, 4.5, 5, 5.5, 6, 6.5, 7, 7.5].forEach((s, i) => {
      if (slow && i % 2) return;
      drum(i < 4 ? "snare" : "tom", s, 0.45 + 0.05 * i, i < 4 ? -0.1 : 0.2);
    });
  } else if (!quiet) {
    for (const s of hits) drum("snare", s, s === 3 || s === 7 ? 0.5 : 0.8);
    drum("kick", 0, 0.95);
    drum("kick", 4, 0.85);
    if (tune.feel !== 1 && dice() < 0.4) drum("kick", 5, 0.6);
  }
  if (part === "B" && !slow) for (const s of [2, 6]) drum("tamb", s, 0.5, -0.3);
  if (part === "A" && time >= 2) for (const s of [2, 6]) drum("clap", s, 0.35, -0.15);
  if (n === 0 && (part === "B" || part === "S")) drum("ride", 0, 1);

  // ── Bass ──
  const half = bar.chords.length > 1;
  for (let i = 0; i < 8; i++) {
    const chord = bar.chords[half && i >= 4 ? 1 : 0];
    const r = rootIn(chord, 28);
    const f = fifthIn(chord, 30);
    const line = tune.feel === 0 ? [r, r, r, r, f, f, r, r] : tune.feel === 1 ? [r, 0, 0, r, f, 0, 0, f] : [r, 0, r + 12 > 45 ? r : r + 12, r, f, 0, r, f];
    if (line[i]) say({ inst: "bass", midi: line[i], at: t(i), vol: (i % 4 === 0 ? 0.95 : 0.72) * (0.94 + 0.12 * dice()), pan: -0.06, dur: e * (tune.feel === 0 ? 0.95 : 1.7) });
  }

  // ── The other guitar: dry chops on two and four, or a slow roll under a slow tune ──
  if (part !== "I" || n >= 2) {
    if (slow) {
      const v = voicing(bar.chords[0], 54, 4);
      [0, 1, 2, 3, 4, 5, 6, 7].forEach((i) => guitar((half && i >= 4 ? voicing(bar.chords[1], 54, 4) : v)[[0, 1, 2, 3, 2, 1, 2, 1][i]], t(i), e * 2.2, 0.17, -0.35));
    } else for (const s of [2, 6]) voicing(bar.chords[half && s >= 4 ? 1 : 0], 57, 3).forEach((m, i) => guitar(m, t(s) + i * 0.006, 0.11, 0.24, -0.4));
  }
  if (part === "I") {
    // Low, on the thick strings, twice: this is what it is called.
    const r = rootIn(bar.chords[0], 47);
    // Three steps up and back in a minor key, and what lies in their place in a bright one.
    const bright = bar.chords[0].includes((bar.chords[0][0] + 4) % 12);
    const riff = bright ? [r, r, r + 4, r, r + 7, r + 4, r, r - 3] : [r, r, r + 3, r, r + 5, r + 3, r, r - 2];
    if (!slow) riff.forEach((m, i) => guitar(m, t(i), e * 1.1, 0.62));
    else if (n >= 2) guitar(rootIn(bar.chords[0], 59), 0, e * 6, 0.5);
    return;
  }

  // ── The tune ──
  const lead = part === "S" ? solo(`${id}${time}`, bar, 57, 81) : bar.lead;
  const lift = part === "A" && time >= 2 && tune.feel === 0 ? 12 : 0;
  for (const l of lead) {
    const midi = l.midi + lift;
    if (l.pluck) {
      const each = e / 2;
      const many = Math.round(l.len * 2);
      for (let i = 0; i < many; i++) guitar(midi, t(l.at) + i * each, i === many - 1 ? 0.5 : each * 1.5, (0.4 + 0.22 * (i / many)) * (i % 2 ? 0.8 : 1));
    } else guitar(midi, t(l.at), l.len * e + 0.22, l.at % 4 === 0 ? 0.72 : 0.62);
  }
}

/** Kvällsvågen. */
function kvallBand(bar: Bar, id: string, dice: Dice, say: Say): void {
  const { tune, part, n, of, time } = bar;
  const t = timer(tune);
  const e = 30 / tune.bpm;
  const drum = (name: string, at: number, vol: number, pan = 0) => say({ drum: name, at: t(at) + 0.008 * dice(), vol: vol * (0.8 + 0.4 * dice()), pan });
  const steel = (midi: number, at: number, len: number, vol: number, pan = -0.25) => say({ inst: "steel", midi, at: at + 0.007 * dice(), vol: vol * (0.88 + 0.24 * dice()), pan, dur: len });
  const wood = (midi: number, at: number, vol: number) => say({ inst: "marimba", midi, at, vol: vol * (0.9 + 0.2 * dice()), pan: 0.22 });
  const waltz = tune.eighths === 6;
  const { chords } = bar;
  const at = (i: number) => chords[chords.length > 1 && i >= tune.eighths / 2 ? 1 : 0];

  if (part === "E" && n >= 2) {
    if (n === 2) {
      const home = CHORD[tune.home];
      [rootIn(home, 45), ...voicing(home, 57, 4)].forEach((m, i) => steel(m, i * 0.055, 3, 0.55));
      say({ inst: "upright", midi: rootIn(home, 28), at: 0, vol: 0.8, pan: 0, dur: 2 });
      wood(rootIn(home, 74), 0.3, 0.4);
    }
    return;
  }

  // ── Steel strings: the thumb walks, the fingers roll over the top ──
  const roll = waltz ? [0, 1, 2, 3, 2, 1] : tune.feel === 2 ? [0, 2, 1, 3, 0, 2, 3, 1] : [0, 2, 1, 3, 1, 2, 3, 2];
  roll.forEach((k, i) => {
    if (i > 0 && dice() < 0.08) return;
    const v = voicing(at(i), 54, 4);
    steel(v[k], t(i), e * 3.2, i === 0 ? 0.4 : 0.27 + 0.07 * dice());
  });
  steel(rootIn(at(0), 45), 0, e * 4, 0.44);
  if (!waltz) steel(fifthIn(at(4), 45), t(4), e * 3.5, 0.32);

  // ── A double bass that is in no hurry ──
  if (part !== "I" || n >= 2) {
    const r = rootIn(at(0), 28);
    say({ inst: "upright", midi: r, at: 0.004, vol: 0.85, pan: 0.02, dur: e * (waltz ? 4.5 : 3.4) });
    if (waltz) {
      if (n % 2 && dice() < 0.6) say({ inst: "upright", midi: fifthIn(at(4), 31), at: t(4), vol: 0.55, pan: 0.02, dur: e * 1.8 });
    } else {
      say({ inst: "upright", midi: chords.length > 1 ? rootIn(at(4), 28) : fifthIn(at(4), 31), at: t(4), vol: 0.7, pan: 0.02, dur: e * 3 });
      if (tune.feel === 2) say({ inst: "upright", midi: r, at: t(3), vol: 0.5, pan: 0.02, dur: e * 0.9 });
      else if (dice() < 0.3) say({ inst: "upright", midi: beside(r, dice() < 0.5 ? 1 : -1), at: t(7), vol: 0.4, pan: 0.02, dur: e * 0.9 });
    }
  }

  // ── Hands ──
  if (part !== "I") {
    for (let i = 0; i < tune.eighths; i++) drum(i % 2 ? "shake" : "shaker", i, i % 2 ? 0.5 : 0.75, 0.35);
    if (waltz) {
      drum("hand", 0, 0.4, -0.1);
      if (n % 2) drum("slap", 4, 0.3, -0.1);
    } else {
      if (tune.feel === 2) {
        // Three and two, softly, on a block.
        for (const s of n % 2 ? [2, 4] : [0, 3, 6]) drum("block", s, 0.42, 0.3);
        drum("hand", 3, 0.42, -0.12);
        drum("hand", 7, 0.36, -0.12);
      } else {
        drum("hand", 3, 0.4, -0.12);
        drum("hand", 6, 0.5, -0.12);
        if (dice() < 0.5) drum("slap", 7, 0.32, -0.12);
      }
      if (n === of - 1) for (const s of [5, 6, 6.5, 7]) drum("hand", s, 0.45, -0.12);
    }
  }
  if (part === "I") return;

  // ── The tune: the marimba has it, a long note is rolled; in the turn it is in two octaves; the strings answer where it is silent ──
  const lead = part === "S" ? solo(`${id}${time}`, bar, 57, 80) : bar.lead;
  const strings = part === "S";
  for (const l of lead) {
    const vol = l.at % 4 === 0 ? 0.62 : 0.54;
    if (strings) {
      steel(l.midi, t(l.at), l.len * e + 0.5, vol * 0.95, 0.15);
      continue;
    }
    if (l.len >= 5) {
      const each = 0.115;
      const many = Math.floor((l.len * e) / each);
      for (let i = 0; i < many; i++) wood(l.midi, t(l.at) + i * each, vol * (i === 0 ? 1 : 0.34 + 0.22 * Math.sin((Math.PI * i) / many)));
    } else wood(l.midi, t(l.at), vol);
    if (part === "B" || time >= 2) wood(l.midi - 12, t(l.at) + 0.012, vol * 0.42);
  }
  const end = lead.reduce((m, l) => Math.max(m, l.at + l.len), 0);
  if (!strings && tune.eighths - end >= 3 && dice() < 0.8) {
    const v = voicing(at(6), 66, 3);
    for (let i = 0; i < 3; i++) steel(v[i], t(end + 0.5 + i * 0.5), e * 3, 0.42, 0.1);
  }
}

/** Småtimmarna. */
function nattBand(bar: Bar, id: string, dice: Dice, say: Say): void {
  const { tune, part, n, of, time } = bar;
  const t = timer(tune);
  const e = 30 / tune.bpm;
  const drum = (name: string, at: number, vol: number, pan = 0) => say({ drum: name, at: t(at), vol: vol * (0.86 + 0.28 * dice()), pan });
  const key = (midi: number, at: number, len: number, vol: number, pan = -0.12) => say({ inst: "piano", midi, at: at + 0.01 * dice(), vol: vol * (0.9 + 0.2 * dice()), pan, dur: len });
  const chord = bar.chords[0];
  // The sea is in the room with them: a slow one comes in every other bar.
  if (n % 2 === 0) say({ sea: 7.5 + 2 * dice(), at: 0.4 * dice(), vol: 0.5 + 0.3 * dice(), pan: 0 });

  if (part === "E" && n >= 2) {
    if (n === 2) {
      const home = CHORD[tune.home];
      voicing(home, 52, 5).forEach((m, i) => key(m, i * 0.07, 3.5, 0.42));
      say({ inst: "round", midi: rootIn(home, 28), at: 0, vol: 0.7, pan: 0, dur: 2.5 });
    }
    return;
  }

  // ── Chords: once and let be, and a push before the next, not every time ──
  const v = voicing(chord, 52, 4);
  v.forEach((m, i) => key(m, i * 0.018, e * 5.5, 0.34));
  if (tune.feel === 2 || dice() < 0.55) voicing(chord, 57, 3).forEach((m, i) => key(m, t(tune.feel === 1 ? 5 : 3) + i * 0.012, e * 2.4, 0.22));

  const beat = part !== "I" || n >= 2;
  if (beat) {
    const r = rootIn(chord, 28);
    say({ inst: "round", midi: r, at: 0, vol: 0.8, pan: 0, dur: e * 3 });
    say({ inst: "round", midi: r, at: t(tune.feel === 0 ? 5 : 3), vol: 0.55, pan: 0, dur: e * 1.4 });
    if (dice() < 0.45) say({ inst: "round", midi: fifthIn(chord, 31), at: t(7), vol: 0.45, pan: 0, dur: e * 0.9 });
    drum("kick", 0, 0.85);
    drum("kick", tune.feel === 0 ? 5 : 3, 0.6);
    if (tune.feel === 2) drum("kick", 6.5, 0.4);
    drum(part === "A" && time === 0 ? "rim" : tune.feel === 1 ? "clap" : "snare", 4, 0.6, 0.05);
    for (let i = 0; i < 8; i++) drum("hat", i, i % 2 ? 0.62 : 0.42, 0.3);
    if (dice() < 0.4) drum("hat", 7.5, 0.35, 0.3);
    if (n % 4 === 3) drum("open", 7, 0.5, 0.3);
    if (n === of - 1) for (const s of [6, 6.5, 7]) drum("tom", s, 0.45, -0.2);
  }
  if (part === "I") return;

  // ── The tune, alone, high up, with its own echo a little later ──
  const lead = part === "S" ? solo(`${id}${time}`, bar, 62, 84) : bar.lead;
  for (const l of lead) {
    const vol = l.at % 4 === 0 ? 0.52 : 0.44;
    key(l.midi, t(l.at), l.len * e + 0.4, vol, 0.15);
    key(l.midi, t(l.at) + e * 3, 0.9, vol * 0.24, -0.35);
  }
}

const BANDS: Readonly<Record<StationId, (bar: Bar, id: string, dice: Dice, say: Say) => void>> = { surf: surfBand, kvall: kvallBand, natt: nattBand };

/** Everything that sounds in one stretch of the program, in order. `round`: how many times the station has been all the way through. */
export function notesOf(id: StationId, slot: number, round: number): RadioNote[] {
  const s = programOf(id).slots[slot];
  const out: RadioNote[] = [];
  const dice = seeded(hash(`${id} ${slot} ${round}`));
  if (s.bar) BANDS[id](s.bar, `${id} ${s.tune} ${round} `, dice, (n) => out.push(n));
  else if (s.said) {
    for (const w of speech(PRESENTER[id], s.said, s.seconds - 3.2, dice)) out.push({ word: w.cut, rate: w.rate, at: 1.6 + w.at, vol: 0.85 * w.vol, pan: 0 });
    // Three notes before he opens his mouth: which station it is.
    const inst: Inst = id === "surf" ? "guitar" : id === "kvall" ? "marimba" : "piano";
    [69, 74, 78].forEach((midi, i) => out.push({ inst, midi: midi - (id === "kvall" ? 0 : 12), at: 0.5 + i * 0.17, vol: 0.4, pan: 0, dur: 1.2 }));
    if (id === "natt") out.push({ sea: 9, at: 0, vol: 0.8, pan: 0 });
  }
  return out.sort((a, b) => a.at - b.at);
}
