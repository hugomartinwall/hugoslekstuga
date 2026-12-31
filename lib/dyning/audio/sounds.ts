/**
 * Every sound that happens once, as voices.
 *
 * A splash is a recorded splash (recordings.ts), as big as what happened;
 * under it lies a burst cut out of the sea to the shape of the moment.
 * Until the recordings are there the burst does it alone, and more of it.
 * Everything with a pitch is one of the five notes (scale.ts). Levels are written so that a full-size event stands
 * just above the sea it happens in, and the smallest is still there on a
 * phone's own speaker: that is why every thump has a little of itself an
 * octave or two up, where such a speaker can play it.
 */
import { five, hz } from "./scale";
import type { Sound } from "./cues";
import type { Bus, Voices } from "./voices";

/** D above the kalimba's middle: where the ride's phrase begins. */
const HIGH = 74;

/** How the tune for a new place goes on, the next one each time: four ways up the same five notes, and one of them comes down again. */
const ARRIVALS: readonly (readonly number[])[] = [
  [74, 76, 81, 86],
  [76, 81, 78, 83],
  [74, 81, 78, 86],
  [83, 81, 78, 74],
];
/** Two places closer together than this, s, are one arrival: only the end of it is played for the second. */
const AGAIN_S = 14;
/** The lip opens and shuts on him: a glance behind it so soon after a barrel, s, is air and no second tune. */
const GLANCE_S = 3;

export type Sounds = { play(s: Sound): void };

export function createSounds(v: Voices, rand: () => number): Sounds {
  /** The step the counting score last ticked at. */
  let counted = -1;
  /** Notes sit a little to either side in turn, so a run of them has room. */
  let side = 1;
  /** How many new places there have been, and when the last one was, s. */
  let arrivals = 0;
  let arrived = -AGAIN_S;
  /** When he last came out of a barrel, s. */
  let opened = -GLANCE_S;
  /** A lip lands quicker and slower in turn. */
  let quick = 0;
  const swing = (wide: number): number => (side = -side) * wide;

  /** A run of struck notes: `gap` s apart, each a little softer or louder than the last. */
  function run(what: "kalimba" | "glass" | "tongue" | "marimba", notes: readonly number[], from: number, to: number, gap: number, at = 0, wide = 0.25): void {
    notes.forEach((n, i) => {
      const u = notes.length > 1 ? i / (notes.length - 1) : 0;
      v.strike(what, n, from + (to - from) * u, { at: at + i * gap, pan: swing(wide), bus: "wet" });
    });
  }

  /** Water thrown, from a drop (0) to a sheet of it (1). False while there is no recording to do it with. */
  function thrown(size: number, o: { vol?: number; rate?: number; at?: number; pan?: number; bus?: Bus } = {}): boolean {
    const what = size < 0.15 ? "splash-2" : size < 0.4 ? "splash-3" : size < 0.75 ? "splash-4" : "splash-5";
    return v.cut(what, { ...o, vol: (o.vol ?? 1) * (0.6 + 0.5 * size), rate: (o.rate ?? 1) * (0.93 + 0.14 * rand()) });
  }

  function boom(size: number, away: number, pan: number, crack: number): void {
    // What distance does to a blow: the edge goes first, then the punch, and the floor of it is left.
    const near = Math.exp(-away / 60);
    // The bigger, the longer it takes to come down. It is one recording, and on a wave it comes down every other second: so
    // never twice running at the same pace, and a small one is as often as not a smaller splash, slowed.
    quick = 1 - quick;
    const pace = 0.86 + 0.15 * quick + 0.12 * rand();
    const small = size < 0.4 && rand() < 0.5;
    const how = { hz: 700 + 9000 * near * near, pan: pan * 0.8, bus: "outside" as const };
    const vol = Math.min(1.1, 1.5 * size * (0.35 + 0.65 * near));
    const real = size > 0.12 && (small ? v.cut("splash-5", { ...how, vol: 1.6 * vol, rate: 0.8 * pace }) : v.cut("splash-6", { ...how, vol, rate: (1.2 - 0.38 * size) * pace }));
    const body = real ? 0.55 : 1;
    // The slap of the lip on flat water, over before you have heard it.
    if (crack * size > 0.06) {
      v.tape("hiss", { vol: 3.2 * size * crack, dur: 0.05 + 0.05 * size, rise: 0.002, hz: [3400, 1100], q: 0.5, pan, bus: "outside" });
      v.tape("churn", { vol: 3 * size * crack, dur: 0.16 + 0.08 * size, rise: 0.003, hz: [1500, 420], q: 0.5, pan, rate: 1.3, bus: "outside" });
    }
    // Then the weight of it: tonnes of water stopping.
    v.tone({ hz: [86 - 24 * size, 34], slide: 0.35 + 0.3 * size, vol: 1.15 * size * (0.5 + 0.5 * near), dur: 0.8 + 0.9 * size, rise: 0.014 + 0.08 * (1 - near), bus: "outside" });
    v.tape("churn", {
      vol: 4 * body * size * (0.4 + 0.6 * near),
      dur: 0.6 + 0.8 * size,
      rise: 0.012 + 0.11 * (1 - near),
      hz: [240 + 560 * near, 120],
      q: 0.45,
      pan: pan * 0.8,
      bus: "outside",
    });
    // The long part: it goes on falling after it has fallen. From far off the surf itself is that (places.ts).
    if (size < 0.16) return;
    v.tape("churn", { vol: 1.8 * body * size, dur: 1.6 + 1.6 * size, rise: 0.22, rate: [0.9, 0.52], type: "lowpass", hz: [420 + 1500 * near, 150], q: 0.4, pan: pan * 0.6, bus: "outside" });
  }

  function play(s: Sound): void {
    switch (s.k) {
      // ── The ride ──────────────────────────────────────────────────────
      case "swell-on":
        // It has him: the floor lifts. A giant lifts it from an octave further down.
        v.tone({ hz: [s.size > 0.6 ? 55 : 73.4, s.size > 0.6 ? 73.4 : 98], slide: 0.7, vol: 0.12 + 0.26 * s.size, dur: 1.5 + s.size, rise: 0.4 });
        v.cut("whoosh-2", { vol: 0.4 + 0.6 * s.size, rate: 1 - 0.3 * s.size });
        v.tape("churn", { vol: 0.35 + 0.8 * s.size, dur: 1.3 + 0.7 * s.size, rise: 0.65, type: "lowpass", hz: [180, 1300], q: 0.5 });
        v.strike("tongue", 50, 0.34 + 0.2 * s.size, { bus: "wet" });
        v.strike("tongue", 57, 0.22 + 0.16 * s.size, { at: 0.16, bus: "wet", pan: 0.2 });
        return;
      case "trick": {
        const n = five(s.step, HIGH);
        v.strike("kalimba", n, 0.2 + 0.44 * s.size, { pan: swing(0.22), bus: "wet" });
        v.strike("marimba", n - 12, 0.12 + 0.36 * s.size);
        // A big one throws off the next notes of the scale, as spray does.
        if (s.size >= 0.5) v.strike("kalimba", five(s.step + 2, HIGH), 0.12 + 0.2 * s.size, { at: 0.085, pan: swing(0.4), bus: "wet" });
        if (s.size >= 0.75) v.strike("kalimba", five(s.step + 4, HIGH), 0.12 + 0.18 * s.size, { at: 0.17, pan: swing(0.5), bus: "wet" });
        if (s.size >= 0.95) v.strike("glass", five(s.step + 5, HIGH), 0.2, { at: 0.26, pan: swing(0.5), bus: "wet" });
        return;
      }
      case "barrel-in":
        // He breathes in, and does not breathe out until he is through.
        v.tape("hiss", { vol: 0.5, dur: 0.46, rise: 0.38, hz: [560, 1650], q: 1.2, bus: "deep" });
        v.tone({ hz: [110, 73.4], vol: 0.2, dur: 1.1, rise: 0.1 });
        return;
      case "barrel-out": {
        // A door thrown open: the air first, then the light.
        const glance = s.size < 0.45 && v.now - opened < GLANCE_S;
        const door = glance ? 0.5 : 1;
        opened = v.now;
        v.cut("whoosh-2", { vol: door * (0.8 + 0.4 * s.size), rate: glance ? 1.35 : 1.1 });
        v.tape("hiss", { vol: door * (0.55 + 0.35 * s.size), dur: 0.7, rise: 0.11, hz: [480, 6200], q: 0.6 });
        v.tape("churn", { vol: door * (1 + 0.6 * s.size), dur: 0.9, rise: 0.05, hz: [300, 1900], q: 0.5 });
        if (glance) return;
        const steps = [5, 7, 9, 10, 12, 14].slice(0, 3 + Math.round(3 * s.size));
        run(
          "glass",
          steps.map((i) => five(i, HIGH)),
          0.2,
          0.1,
          0.062,
          0.07,
          0.55,
        );
        run(
          "kalimba",
          [0, 2, 3].map((i) => five(i, HIGH)),
          0.26,
          0.32,
          0.075,
          0.03,
        );
        v.strike("tongue", 50, 0.42, { at: 0.02, bus: "wet" });
        return;
      }
      case "lift":
        // The board tears loose of the water: a rip that goes up, and drips after it.
        v.cut("whoosh-1", { vol: 0.6 + 0.6 * s.size, rate: 0.95 + 0.2 * s.size });
        v.tape("hiss", { vol: 0.55 + 0.5 * s.size, dur: 0.34, rise: 0.05, hz: [900, 4200], q: 0.8 });
        v.tape("churn", { vol: 0.7 + 0.6 * s.size, dur: 0.3, rise: 0.03, hz: [500, 1700], q: 0.7 });
        v.tape("fizz", { vol: 0.35 * s.size, dur: 0.7, rise: 0.1, at: 0.12 });
        return;
      case "touch":
        thrown(0.2 + 0.75 * s.size);
        v.tone({ hz: [128, 50], slide: 0.12, vol: 0.28 + 0.35 * s.size, dur: 0.26 + 0.1 * s.size });
        v.tape("churn", { vol: 1 + 1.3 * s.size, dur: 0.26 + 0.3 * s.size, hz: [1100, 380], q: 0.5 });
        v.tape("hiss", { vol: 0.16 + 0.2 * s.size, dur: 0.3 + 0.4 * s.size, rise: 0.01, type: "highpass", hz: [2200, 3400] });
        if (s.clean > 0.7) v.strike("tongue", 57, 0.16 + 0.2 * s.size, { at: 0.015, bus: "wet" });
        else if (s.clean < 0.4)
          // A bad one lands twice.
          v.tape("churn", { vol: 1.3, dur: 0.14, at: 0.09, hz: [820, 520], q: 0.8 });
        return;
      case "splash":
        v.tape("churn", { vol: (0.5 + 2.1 * s.size) * (thrown(s.size) ? 0.5 : 1), dur: 0.24 + 0.5 * s.size, hz: [1600 - 600 * s.size, 420], q: 0.45 });
        v.tape("fizz", { vol: 0.35 + 0.65 * s.size, dur: 0.5 + 1.1 * s.size, rise: 0.03, at: 0.03 });
        if (s.size > 0.3) v.tone({ hz: [104, 46], slide: 0.14, vol: 0.4 * s.size, dur: 0.24 });
        return;
      case "boom":
        boom(s.size, s.away, s.pan, s.crack);
        return;
      case "slap":
        if (s.size > 0.4) thrown(0.2, { vol: s.size, rate: 1.3 });
        v.tone({ hz: [165, 84], vol: 0.18 * s.size, dur: 0.075, rise: 0.003 });
        v.tape("churn", { vol: 1.1 * s.size, dur: 0.075, rise: 0.003, hz: [1350, 700], q: 0.6 });
        return;
      case "tumble": {
        const real = v.cut("splash-5", { vol: 0.8 + 0.5 * s.size, rate: 1.05 - 0.3 * s.size });
        if (real) {
          v.cut("bubbles-2", { vol: 1.1, at: 0.3, pan: -0.45, rate: 0.9, bus: "deep" });
          v.cut("bubbles-3", { vol: 1, at: 1.2, pan: 0.45, rate: 0.95, bus: "deep" });
        }
        v.tape("churn", { vol: 1.6 + 1.4 * s.size, dur: 0.6 + 0.5 * s.size, rise: 0.012, hz: [1300, 220], q: 0.45 });
        v.tape("fizz", { vol: 0.6, dur: 0.5, rise: 0.02 });
        v.tone({ hz: [78, 36], vol: 0.3 + 0.25 * s.size, dur: 1.1, rise: 0.03, bus: "deep" });
        // Over and over: water in one ear, then in the other.
        const rolls = 4 + Math.round(3 * s.size);
        for (let i = 0; i < rolls; i++) {
          v.tape("glugs", {
            vol: (real ? 0.9 : 1.7) * (1 - (0.5 * i) / rolls),
            dur: 0.42 + 0.2 * rand(),
            rise: 0.07,
            at: 0.16 + i * (0.2 + 0.07 * rand()),
            rate: 0.42 + 0.22 * rand(),
            pan: swing(0.65),
            bus: "deep",
          });
        }
        // What is left when a head has been rung: a high A, hardly there, and its beat. He falls often, and only a big one rings.
        const rung = 0.012 * Math.max(0, s.size - 0.35);
        if (rung > 0) {
          v.tone({ hz: 3520, vol: 1.2 * rung, dur: 2.9, rise: 0.35, at: 0.18, bus: "deep", pan: -0.3 });
          v.tone({ hz: 3523.1, vol: rung, dur: 2.7, rise: 0.4, at: 0.2, bus: "deep", pan: 0.3 });
        }
        return;
      }
      case "up":
        // Water runs off, he gets his breath, and there are two notes to say it is all right.
        thrown(0.6, { vol: 0.8 });
        v.tape("fizz", { vol: 0.8, dur: 1.2, rise: 0.04 });
        v.tape("churn", { vol: 0.8, dur: 0.4, rise: 0.03, hz: [600, 1500], q: 0.6 });
        v.tape("hiss", { vol: 0.42, dur: 0.44, rise: 0.31, at: 0.1, hz: [800, 2100], q: 1.1 });
        run("kalimba", [69, 74], 0.18, 0.24, 0.16, 0.42);
        return;
      case "ride-over":
        if (!s.made) {
          // He went down. If it was good until then, the line still turns up at the end.
          run("kalimba", s.score >= 5 ? [78, 76, 74, 81] : [78, 76, 74], 0.24, 0.2, 0.19, 0.3);
          return;
        }
        v.tape("hiss", { vol: 0.3, dur: 0.45, rise: 0.06, hz: [2300, 800], q: 0.6 });
        v.strike("tongue", 50, 0.4 + 0.02 * s.score, { bus: "wet" });
        if (s.score >= 8) {
          // The big one: up through two octaves, and the light comes on at the top.
          run("tongue", [57, 62, 66], 0.3, 0.36, 0.09, 0.05);
          run("kalimba", [74, 78, 81, 83, 86, 90, 93, 98], 0.32, 0.46, 0.082, 0.12, 0.4);
          run("glass", [86, 90, 93, 98], 0.16, 0.1, 0.09, 0.86, 0.6);
          run("marimba", [62, 66, 69, 74], 0.4, 0.4, 0, 0.86);
        } else if (s.score >= 5) {
          run("tongue", [57, 62], 0.28, 0.32, 0.1, 0.06);
          run("kalimba", [74, 78, 81, 86], 0.3, 0.4, 0.1, 0.12);
        } else if (s.score >= 2) run("kalimba", [69, 74, 78], 0.24, 0.3, 0.12, 0.08);
        else run("kalimba", [69, 74], 0.2, 0.22, 0.14, 0.08);
        return;

      // ── The world ─────────────────────────────────────────────────────
      case "float": {
        v.tape("creak", { vol: 0.42, dur: 0.92, from: 0, rate: 0.92 + 0.16 * rand(), pan: -0.2 });
        if (s.found >= s.total) {
          // The last one: every note there is, all the way up.
          run("tongue", [50, 57, 62, 66], 0.42, 0.42, 0.12, 0.2);
          run(
            "glass",
            Array.from({ length: 11 }, (_, i) => five(i, HIGH)),
            0.22,
            0.32,
            0.1,
            0.3,
            0.5,
          );
          return;
        }
        // Each one is the next note, so the net fills with a tune.
        const n = (s.found - 1) % 5;
        v.strike("glass", five(n + 2, HIGH), 0.6, { at: 0.14, bus: "wet", pan: 0.15 });
        v.strike("glass", five(n + 5, HIGH), 0.3, { at: 0.36, bus: "wet", pan: -0.35 });
        v.strike("glass", five(n + 7, HIGH), 0.17, { at: 0.62, bus: "wet", pan: 0.45 });
        v.strike("tongue", five(n - 3, HIGH - 12), 0.4, { at: 0.14, bus: "wet" });
        return;
      }
      case "place":
        if (!s.first) {
          run("kalimba", [69, 74], 0.16, 0.2, 0.15);
          return;
        }
        // The first time he runs along the quay there is a new name every four seconds: a tune for each would be all he heard.
        {
          const soon = v.now - arrived < AGAIN_S;
          const way = ARRIVALS[arrivals++ % ARRIVALS.length];
          arrived = v.now;
          if (soon) run("kalimba", way.slice(1), 0.2, 0.24, 0.15);
          else {
            run("tongue", [50, 57, 62], 0.32, 0.36, 0.15);
            run("kalimba", way, 0.27, 0.32, 0.17, 0.42);
          }
        }
        return;
      case "whale": {
        const near = s.near ?? 0.6;
        const pan = s.pan ?? 0;
        // Low, slow, and it slides between the notes everything else stands on.
        const song = [
          { t: 0, hz: hz(50), vol: 0 },
          { t: 0.5, hz: hz(50), vol: 0.8 },
          { t: 1.3, hz: hz(57), vol: 1 },
          { t: 1.9, hz: hz(54), vol: 0.7 },
          { t: 2.6, hz: hz(54), vol: 0.5 },
          { t: 3.5, hz: hz(45), vol: 0 },
        ];
        v.call({ steps: song, vol: 0.3 * near, pan, bus: "outside", type: "triangle" });
        v.call({ steps: song.map((q) => ({ ...q, hz: q.hz * 2.005 })), vol: 0.07 * near, pan, bus: "outside" });
        return;
      }
      case "dolphin": {
        const near = s.near ?? 0.6;
        const pan = s.pan ?? 0;
        v.call({
          steps: [
            { t: 0, hz: 4699, vol: 0 },
            { t: 0.05, hz: 5274, vol: 1 },
            { t: 0.16, hz: 7040, vol: 0.8 },
            { t: 0.2, hz: 6272, vol: 0 },
            { t: 0.3, hz: 5274, vol: 0 },
            { t: 0.34, hz: 5588, vol: 0.9 },
            { t: 0.47, hz: 7902, vol: 0.7 },
            { t: 0.52, hz: 7458, vol: 0 },
          ],
          vol: 0.09 * near,
          pan,
          bus: "wet",
        });
        // The blow: a wet puff of air.
        v.tape("hiss", { vol: 0.8 * near, dur: 0.3, rise: 0.03, hz: [1500, 2600], q: 0.8, pan, at: 0.1 });
        return;
      }

      // ── The interface ─────────────────────────────────────────────────
      case "move":
        v.strike("marimba", 81, 0.22, { bus: "ui", short: 0.09 });
        return;
      case "press":
        v.strike("marimba", 74, 0.45, { bus: "ui", short: 0.2 });
        return;
      case "back":
        v.strike("marimba", 69, 0.42, { bus: "ui", short: 0.2 });
        return;
      case "open":
        v.strike("kalimba", 74, 0.32, { bus: "ui" });
        v.strike("kalimba", 81, 0.28, { bus: "ui", at: 0.07 });
        return;
      case "close":
        v.strike("kalimba", 81, 0.26, { bus: "ui" });
        v.strike("kalimba", 74, 0.28, { bus: "ui", at: 0.07 });
        return;
      case "switch":
        v.strike("marimba", s.on ? 74 : 78, 0.4, { bus: "ui", short: 0.12 });
        v.strike("marimba", s.on ? 78 : 74, 0.4, { bus: "ui", short: 0.18, at: 0.07 });
        return;
      case "deny":
        v.strike("marimba", 57, 0.42, { bus: "ui", short: 0.08 });
        v.strike("marimba", 57, 0.34, { bus: "ui", short: 0.1, at: 0.1 });
        return;
      case "start":
        v.tape("churn", { vol: 1.1, dur: 2.2, rise: 0.8, type: "lowpass", hz: [260, 1900], q: 0.5 });
        run("tongue", [50, 57], 0.44, 0.4, 0.13);
        run("kalimba", [74, 78, 81], 0.3, 0.34, 0.13, 0.26);
        return;
      case "count": {
        // One tick for each step of the scale it passes, however often it is called.
        const at = Math.min(1, Math.max(0, Number.isFinite(s.at) ? s.at : 0));
        const step = Math.floor(at * 9.99);
        if (step === counted) return;
        counted = step;
        v.strike("kalimba", five(step), 0.2 + 0.14 * at, { bus: "ui", short: 0.07 });
        return;
      }
      case "score": {
        counted = -1;
        const good = Math.min(1, Math.max(0, (Number.isFinite(s.score) ? s.score : 0) / 10));
        // The number lands: a chord with more in it the better it was.
        const chord = good >= 0.8 ? [62, 69, 74, 78, 81] : good >= 0.5 ? [62, 69, 74, 78] : good >= 0.2 ? [62, 69, 74] : [62, 69];
        chord.forEach((n, i) => v.strike("marimba", n, 0.36 + 0.14 * good, { bus: "ui", at: i * 0.012 }));
        v.strike("kalimba", chord[chord.length - 1] + 12, 0.22 + 0.24 * good, { bus: "ui", at: 0.03 });
        if (s.best) {
          v.strike("glass", 90, 0.24, { bus: "wet", at: 0.2, pan: -0.4 });
          v.strike("glass", 93, 0.2, { bus: "wet", at: 0.29, pan: 0.4 });
          v.strike("glass", 98, 0.18, { bus: "wet", at: 0.38 });
        }
        return;
      }
    }
  }

  return { play };
}
