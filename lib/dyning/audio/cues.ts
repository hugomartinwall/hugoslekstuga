/**
 * What is heard once: the interface's own sounds (`Cue`), and what the
 * ride just did (`RideEvent`, types.ts) turned into sounds.
 *
 * The mapping is pure, with one thing to remember: how far up the phrase
 * the tricks of this ride have climbed. So a ride sings a line that rises
 * for as long as it lasts, and a test can read the line. The plain turns
 * between the tricks bend it the way he goes: down the wave, a note down,
 * up the wave, a note up.
 */
import type { RideEvent, TrickName } from "../types";

/** The interface asks for these by name. */
export type Cue =
  /** Focus moved to another thing. The quietest sound there is. */
  | { k: "move" }
  /** Something was pressed. */
  | { k: "press" }
  | { k: "back" }
  /** A panel came up, or went away. */
  | { k: "open" }
  | { k: "close" }
  | { k: "switch"; on: boolean }
  /** That cannot be done now. */
  | { k: "deny" }
  /** Into the water: the first press of the game. */
  | { k: "start" }
  /** A score is counting up on the screen: `at` is how far it has come, 0..1. Call it as often as the number changes. */
  | { k: "count"; at: number }
  /** The score stands there, out of ten. `best`: it is a record. */
  | { k: "score"; score: number; best?: boolean }
  /** A creature of the bay, near enough to hear. `pan` -1 left to 1 right, `near` 0..1. */
  | { k: "whale"; pan?: number; near?: number }
  | { k: "dolphin"; pan?: number; near?: number };

/** What the ride plays. Sizes are 0..1. */
export type RideSound =
  /** A wave has him: the bigger, the lower. */
  | { k: "swell-on"; size: number }
  /** A trick: the `step`-th note of the ride's phrase, and how big it was. */
  | { k: "trick"; step: number; size: number }
  | { k: "barrel-in" }
  | { k: "barrel-out"; size: number }
  | { k: "lift"; size: number }
  | { k: "touch"; clean: number; size: number }
  | { k: "splash"; size: number }
  /** A lip came down: `away` in metres, `crack` 0..1 how sharp. */
  | { k: "boom"; size: number; away: number; pan: number; crack: number }
  | { k: "slap"; size: number }
  | { k: "tumble"; size: number }
  | { k: "up" }
  /** The ride is over. `score` out of ten; `made`: he rode out of it. */
  | { k: "ride-over"; score: number; made: boolean }
  /** A glass float: which one of how many it was. */
  | { k: "float"; found: number; total: number }
  | { k: "place"; first: boolean };

export type Sound = Cue | RideSound;

/** How big each trick sounds. A Record, so a new trick does not compile until it has a sound. */
export const TRICK_SIZE: Record<TrickName, number> = {
  "bottom turn": 0.15,
  "top turn": 0.2,
  drop: 0.45,
  cutback: 0.5,
  snap: 0.55,
  floater: 0.6,
  barrel: 0.75,
  air: 0.7,
  "air 180": 0.8,
  "air 360": 0.9,
  "deep barrel": 1,
  "air 540": 1,
};

/** The turns that hold a ride together. They come every second or so: heard, but not made much of. */
const BEND: Partial<Record<TrickName, number>> = { "bottom turn": -1, "top turn": 1 };
/** What such a turn is worth, in steps up the phrase. */
const TURN_CLIMBS = 0.25;

const share = (v: number, full: number): number => (Number.isFinite(v) ? Math.min(1, Math.max(0, v / full)) : 0);

/** The tallest wave there is, m. What the ride sends in metres (a wave, a lip, a fall from one) is a share of this; a splash is sent as a share. */
export const HIGHEST = 13;

/** The phrase climbs two octaves of the five notes, then plays on the top steps: up and never off the end. */
export function phraseStep(n: number): number {
  const i = Math.max(0, Math.floor(n));
  return i < 10 ? i : 7 + ((i - 10) % 4 === 3 ? 1 : (i - 10) % 4);
}

export type Phrase = {
  /** The sounds of one frame's events, in order. `out` is emptied first and returned. */
  sing(events: readonly RideEvent[], out: RideSound[]): RideSound[];
  /** Forget the ride: a restart. */
  reset(): void;
};

export function createPhrase(): Phrase {
  let climbed = 0;
  return {
    sing(events, out) {
      out.length = 0;
      for (const e of events) {
        switch (e.k) {
          case "wave-on":
            climbed = 0;
            out.push({ k: "swell-on", size: share(e.height, HIGHEST) });
            break;
          case "trick": {
            // The points of a trick are the game's to tune; its sound is by what it was. The tenth of a kind is said more softly than the first.
            const size = (TRICK_SIZE[e.name] ?? 0.5) / (1 + 0.1 * Math.max(0, share(e.count, 20) * 20 - 1));
            const bend = BEND[e.name];
            out.push({ k: "trick", step: phraseStep(climbed) + (bend ?? 0), size });
            climbed = bend === undefined ? Math.floor(climbed) + 1 : climbed + TURN_CLIMBS;
            break;
          }
          case "barrel-in":
            out.push({ k: "barrel-in" });
            break;
          case "barrel-out":
            // Three seconds in there is a long time.
            out.push({ k: "barrel-out", size: 0.25 + 0.75 * share(e.seconds, 3.5) });
            break;
          case "take-off":
            out.push({ k: "lift", size: share(e.speed, 20) });
            break;
          case "land":
            out.push({ k: "touch", clean: share(e.clean, 1), size: share(e.airtime, 2) });
            break;
          case "splash":
            out.push({ k: "splash", size: share(e.size, 1) });
            break;
          case "lip-hit":
            out.push({ k: "boom", size: 0.3 + 0.7 * share(e.size, HIGHEST), away: 4, pan: 0, crack: 1 });
            break;
          case "fall":
            climbed = 0;
            out.push({ k: "tumble", size: 0.3 + 0.7 * share(e.size, HIGHEST) });
            break;
          case "up":
            out.push({ k: "up" });
            break;
          case "ride-over":
            climbed = 0;
            out.push({ k: "ride-over", score: 10 * share(e.ride.score, 10), made: e.ride.made });
            break;
          case "float":
            out.push({ k: "float", found: Math.max(1, e.found), total: Math.max(1, e.total) });
            break;
          case "place":
            out.push({ k: "place", first: e.first });
            break;
        }
      }
      return out;
    },
    reset() {
      climbed = 0;
    },
  };
}
