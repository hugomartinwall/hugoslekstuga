/**
 * What things pay, what they cost, and what being talked about is worth:
 * every number about money is in this file. scripts/dyning/economy.ts
 * sends the robots out to earn a living by it and prints what they made.
 *
 * It was set for this: the first board after about ten minutes of ordinary
 * surfing, the big ones as something to live for. Nobody gets rich by doing
 * the same small thing over and over: it pays less each time, until the
 * next morning. And nobody sleeps himself rich either.
 */
import type { Look, Medal } from "../types";
import { itemById, type Item } from "./wardrobe";

export const PAY = {
  /** A ride: this much for a one, and how fast it grows with the score. A 5.0 is 157 kr, an 8.0 is 334, a 9.5 is 440. */
  ride: 12,
  rideGrows: 1.6,
  /** What the size of the wave makes of that: on a small one, on one of five metres, on the biggest. */
  sizes: [
    [1.5, 0.8],
    [5, 1],
    [12, 1.35],
  ],
  /** Under this score nobody pays for a ride. */
  rideFrom: 1,
  coin: 5,
  /** So long after a coin the next one still belongs to the same run, s. */
  coinRun: 2,
  float: 100,
  /** A dive: this for each point out of ten, from so many points on. */
  dive: 10,
  diveFrom: 3,
  /** A route, the first time a medal is won, and every time after that. Slower than bronze is still a walk with a bell at the end. */
  first: { bronze: 150, silver: 300, gold: 600 } satisfies Record<Medal, number>,
  after: { bronze: 40, silver: 80, gold: 150 } satisfies Record<Medal, number>,
  slow: 15,
  /** Coming to a place for the first time. */
  place: 10,
} as const;

/**
 * The same thing again on the same day: the share it still pays the first
 * time, the second, and so on. The last number goes on.
 */
export const AGAIN = {
  /** A ride that was worth less than a three, on the same wave: everybody has seen that one. Anything better is always news. */
  ride: [1, 1, 1, 1, 1, 0.9, 0.8, 0.7, 0.6, 0.5],
  dive: [1, 0.7, 0.5, 0.35, 0.25],
  route: [1, 0.7, 0.4, 0.2, 0.1, 0.05],
  /** A coin of a route that has been taken today and lies there again because he runs it once more: 5, 3, 2 kr, and one from then on. Whoever practises has to see where it goes. */
  coin: [1, 0.6, 0.4, 0.2],
  /** Over the same edge on a moped. */
  jump: [1, 0.7, 0.5, 0.35, 0.25],
} as const;
/** From this score a ride never pays less for being like the last. */
export const NEWS = 3;
/** What was done yesterday is news again in the morning, but not when yesterday was less than this ago, s: there are hammocks. */
export const RESTED = 480;
/** The share a thing still pays that has been done so many times today. */
export const shareOf = (kind: keyof typeof AGAIN, times: number): number => {
  const table: readonly number[] = AGAIN[kind];
  return table[Math.min(times, table.length - 1)];
};

/** How much the island talks about him: 0 to 5, a slow number inside with levels outside. */
export const STOKE = {
  /** What each level multiplies his pay by. */
  times: [1, 1.25, 1.5, 2, 2.5, 3],
  /** A level is forgotten in so long, s. */
  fades: 240,
  /** It has to fall this far under a level before that is gone: whoever has just come up to one has it for the next wave as well, and for the fall after that. */
  slack: 0.3,
  /** The party on the beach begins at the first of these and ends at the second. */
  party: 5,
  over: 3,

  /** A ride: this much for a ten, and it grows with the square of the score. For each second after the first fifteen, whatever it was worth: people like to see somebody go all the way in. */
  ride: 0.95,
  long: 0.0015,
  longFrom: 15,
  longMost: 75,
  /** For each point of a trick, and for each second in a barrel he came out of again, up to so many. */
  trick: 0.06,
  barrel: 0.03,
  barrelMost: 10,
  /** Moves that flow into each other on land: for each, from the third on. */
  flow: 0.02,
  dive: 0.35,
  /** The first time somewhere, a float found, and the first time on his feet. */
  first: 0.04,
  float: 0.15,
  ashore: 0.2,
  medal: { bronze: 0.15, silver: 0.3, gold: 0.6 } satisfies Record<Medal, number>,
  bought: 0.3,
  /** A fall on land, and in the water. */
  tumble: 0.12,
  wipe: 0.07,
  /** Being carried home. */
  carried: 0.3,
  /** A night. */
  slept: 0.8,
  /** People who see it: so many of them make it worth twice as much. */
  crowd: 8,
} as const;

/** Clothes, and how his hair can be cut. What there is, and what it costs, is content/wardrobe.ts. */
export type Garment = Item;
export const garmentOf = (id: string): Garment | null => itemById(id) ?? null;
/** He never goes without these: another one can be put on, but not nothing. */
export const needed = (part: keyof Look): boolean => part === "legs" || part === "hair" || part === "dye";

const lerpAt = (table: readonly (readonly [number, number])[], v: number): number => {
  for (let i = 1; i < table.length; i++) {
    const [a, x] = table[i - 1];
    const [b, y] = table[i];
    if (v <= b) return x + (y - x) * Math.max(0, Math.min(1, (v - a) / (b - a)));
  }
  return table[table.length - 1][1];
};

/** What a ride is worth before anybody has heard of him, kr. */
export function ridePay(score: number, height: number): number {
  if (!(score >= PAY.rideFrom)) return 0;
  return Math.round(PAY.ride * score ** PAY.rideGrows * lerpAt(PAY.sizes, height));
}

const RANK: Readonly<Record<Medal, number>> = { bronze: 1, silver: 2, gold: 3 };
export const medalRank = (m: Medal | null): number => (m ? RANK[m] : 0);

/**
 * What a run of a route pays. A better medal than the best so far pays the
 * difference: whoever takes three tries to get the gold has as much as he
 * who takes one.
 */
export function routePay(medal: Medal | null, had: Medal | null): { sum: number; first: boolean } {
  if (!medal) return { sum: PAY.slow, first: false };
  if (medalRank(medal) > medalRank(had)) return { sum: Math.max(PAY.after[medal], PAY.first[medal] - (had ? PAY.first[had] : 0)), first: true };
  return { sum: PAY.after[medal], first: false };
}

/** 1,900: the way it is painted on a price tag. */
export const kr = (n: number): string => `${Math.round(n)}`.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
/** In a sentence: a sum and its unit are never on two lines. */
export const whole = (words: string): string => words.replace(/(\d) kr\b/g, "$1\u00a0kr");
