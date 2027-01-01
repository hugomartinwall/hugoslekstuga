/**
 * How fast is fast, for each of the island's routes: s, for gold, silver
 * and bronze. They come out of scripts/dyning/run-routes.ts, which sends a
 * robot over every route and multiplies its time (gold 1.12, silver 1.45,
 * bronze 2.2). A route that is not in the list gets an honest guess from how
 * long it is and how much it climbs, so a new one can be run at once.
 */
import type { Route } from "../land/format";
import type { Medal } from "../types";

export type Medals = Readonly<Record<Medal, number>>;

export const MEDALS: Readonly<Partial<Record<string, Medals>>> = {
  bryggan: { gold: 43, silver: 55.5, bronze: 84 },
  stylta: { gold: 33, silver: 42.5, bronze: 64.5 },
  vraket: { gold: 23.5, silver: 30, bronze: 46 },
  tradtopparna: { gold: 59.5, silver: 76.5, bronze: 116 },
  akvedukten: { gold: 32, silver: 41, bronze: 62.5 },
  duschen: { gold: 21.5, silver: 28, bronze: 42.5 },
  fyren: { gold: 46.5, silver: 60, bronze: 91 },
  radiomasten: { gold: 42, silver: 54.5, bronze: 82 },
  genvagen: { gold: 39, silver: 50.5, bronze: 76.5 },
  klocktornet: { gold: 40, silver: 51.5, bronze: 78 },
  skalen: { gold: 28, silver: 36.5, bronze: 55 },
  trapporna: { gold: 21.5, silver: 27.5, bronze: 41.5 },
  taken: { gold: 33.5, silver: 43.5, bronze: 65.5 },
  // By moped, and set by hand: its robot needs about 96 s (moped.test.ts), and bronze is for whoever stays on the road.
  serpentinen: { gold: 108, silver: 122, bronze: 146 },
};

/** The robot's share of a guess: how fast somebody good gets along, m/s, and what a metre up costs him, s. */
const ALONG = 5.2;
const UP = 0.32;

const half = (s: number): number => Math.ceil(s * 2) / 2;

export function medalsOf(route: Route): Medals {
  const known = MEDALS[route.id];
  if (known) return known;
  const pts = route.line.length > 1 ? route.line.map((q) => q.p) : [route.start, ...route.gates];
  let along = 0;
  let up = 0;
  for (let i = 1; i < pts.length; i++) {
    along += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][2] - pts[i - 1][2]);
    up += Math.max(0, pts[i][1] - pts[i - 1][1]);
  }
  const robot = Math.max(8, along / ALONG + up * UP);
  return { gold: half(robot * 1.12), silver: half(robot * 1.45), bronze: half(robot * 2.2) };
}

/** What the clock shows, s: it leaves out the hundredths (clockText in content/copy.ts). */
export const clocked = (seconds: number): number => Math.floor(seconds * 10 + 1e-6) / 10;

/** That is what counts: on the medal's own tenth he has it. */
export function medalFor(route: Route, seconds: number): Medal | null {
  const m = medalsOf(route);
  const shown = clocked(seconds);
  return shown <= m.gold ? "gold" : shown <= m.silver ? "silver" : shown <= m.bronze ? "bronze" : null;
}
