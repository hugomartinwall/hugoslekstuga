/**
 * The four places where the sea floor makes a wave worth riding. Where and
 * how they break is not decided here: scripts/dyning/terrain.py shapes the
 * bottom and scripts/dyning/swell.py works out the rest. This is only what
 * they are called and where to wait.
 */
import type { BreakId } from "../types";

export type BreakSpot = {
  id: BreakId;
  name: string;
  /** What it means, for the map. */
  gloss: string;
  line: string;
  /** The middle of it and how far its name reaches, m. */
  x: number;
  z: number;
  r: number;
  /** Where the first bit of the wave stands up: the take-off. */
  peak: [number, number];
  /** Which way the ride goes, facing the shore. */
  hand: "left" | "right";
};

export const BREAKS: readonly BreakSpot[] = [
  { id: "plask", name: "Plask", gloss: "splash", line: "Soft and slow, over sand.", x: 250, z: 90, r: 230, peak: [350, 178], hand: "left" },
  { id: "langdans", name: "Långdans", gloss: "long dance", line: "Down the west shore, as long as you last.", x: -640, z: -180, r: 520, peak: [-556, 200], hand: "left" },
  { id: "strupen", name: "Strupen", gloss: "the throat", line: "Short, square, hollow.", x: -150, z: 440, r: 240, peak: [-114, 645], hand: "left" },
  { id: "mormor", name: "Mormor", gloss: "grandmother", line: "She stands up out of nowhere.", x: 760, z: 820, r: 460, peak: [620, 1122], hand: "right" },
];

export const breakById = (id: BreakId): BreakSpot => BREAKS.find((b) => b.id === id)!;

/** The break whose water this is, or null for the open sea: the nearest middle, counted in reaches, so a small one inside a big one is still found. */
export function breakAt(x: number, z: number): BreakId | null {
  let best: BreakId | null = null;
  let near = 1;
  for (const b of BREAKS) {
    const d = Math.hypot(x - b.x, z - b.z) / b.r;
    if (d < near) {
      near = d;
      best = b.id;
    }
  }
  return best;
}
