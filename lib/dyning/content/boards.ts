/**
 * The nine boards: what they are called, what they cost, what the card in
 * the shop says about them, how big they are, and how they ride.
 *
 * How a board rides is a row of factors on the numbers in tune.ts, and the
 * rider (sim/rider.ts) multiplies them in. The old one, Gamla, is all ones:
 * whatever it does today it did before there were any others, to the last
 * bit. The rest were set by sending the robots out on them and by measuring
 * one thing at a time (scripts/dyning-balance.ts --boards): each is the best
 * of all at something, and none of them is a mistake.
 *
 * What they look like is made by scripts/dyning/blender/boards.py. The
 * sizes here are that script's; test/dyning/boards.test.ts holds the two
 * together.
 */
import type { BoardId } from "../types";

export type Feel = {
  /** How quickly it comes round: at a crawl, and at full speed. In between it is in between. */
  slow: number;
  fast: number;
  /** How fast the rail goes over. */
  rail: number;
  /** How fast sideways slip dies, and how much of it is left to do so with the weight on the tail: little, and the tail slides. */
  grip: number;
  tail: number;
  /** How much of a turn's skid comes out of it as speed. */
  keep: number;
  /** Off the water, along it, and round in the air: for the same spring. */
  pop: number;
  pump: number;
  spin: number;
  /** How long it is for a wave to carry. Below 1 a small wave carries it as if it were a bigger one. */
  small: number;
  /** Drag at speed, the same with the weight on the front foot, and how soon it stops by itself. (On the tail, and in a tube or under its lip until he leans forward, they are all as slow as the old one: whoever is fast has to be able to wait.) */
  drag: number;
  trim: number;
  glide: number;
  /** Drag in white water. */
  foam: number;
  /** The jet's push, and how fast it goes. */
  jet: number;
  /** How well he stands on it: what white water and a bad landing take is divided by it, and he finds his feet again that much sooner. */
  steady: number;
  /** Over this speed, m/s, it lets go of the water when it is turned: it skates. */
  holds: number;
  /** The lip of a wave no higher than this, m, may come down on it, and he is still standing on the other side. On most boards no lip may. */
  lip: number;
  /** How far into the tube it goes: all the way (1), or it is so long and so wide that half of it stays out in the light. */
  deep: number;
};

export type Board = {
  id: BoardId;
  name: string;
  /** Kronor. Nothing for the one he has had all along. */
  price: number;
  /** One dry line, for the card. */
  line: string;
  /** For the card, 0..10: how easily it catches and glides, how it turns, how steep and fast it holds, how it leaves the water. */
  paddles: number;
  turns: number;
  holds: number;
  flies: number;
  /** Metres. All of them lie with the middle of his stance over z = 0, so a long one is long in front. */
  size: {
    long: number;
    wide: number;
    thick: number;
    /** Where it ends: behind him (negative) and in front. */
    tail: number;
    nose: number;
    /** The deck over the lowest point of the bottom, between his feet. */
    deck: number;
    /** Where the leash is tied, along it. */
    plug: number;
    /** Where the jet's water leaves it: how high, and how far behind. */
    jet: readonly [y: number, z: number];
    /** On a floor it rests on its fins and its belly: how high its middle is then, and how far its nose goes down for every metre of it. */
    lies: readonly [up: number, dips: number];
    /** Leaning on a wall (`DOWN.wall` in sim/life/setdown.ts says how much): how far from that its tail stands, and how much it comes up for what sticks out at that end. */
    leans: readonly [out: number, up: number];
  };
  feel: Feel;
};

/** Today's board. Every factor on it is one. */
export const PLAIN: Feel = {
  slow: 1, fast: 1, rail: 1, grip: 1, tail: 1, keep: 1, pop: 1, pump: 1, spin: 1, small: 1, drag: 1, trim: 1, glide: 1, foam: 1, jet: 1, steady: 1, holds: Infinity, lip: 0, deep: 1,
};

const like = (over: Partial<Feel>): Feel => ({ ...PLAIN, ...over });

/** In the order of their price: the shop shows them so. */
export const BOARDS: readonly Board[] = [
  {
    id: "gamla", name: "Gamla", price: 0,
    line: "Yours since always. Mended more often than the road.",
    paddles: 5, turns: 5, holds: 6, flies: 4,
    size: { long: 2, wide: 0.518, thick: 0.064, tail: -1, nose: 1, deck: 0.064, plug: -0.88, jet: [0.072, -1.04], lies: [0.026, 0.097], leans: [0.299, 0.029] },
    feel: PLAIN,
  },
  {
    id: "bordet", name: "Bordet", price: 900,
    line: "Everybody learned on it. Nobody brings it up.",
    paddles: 8, turns: 1, holds: 3, flies: 1,
    size: { long: 2.36, wide: 0.581, thick: 0.084, tail: -1.05, nose: 1.31, deck: 0.084, plug: -0.92, jet: [0.057, -1.09], lies: [0.032, 0.087], leans: [0.354, 0.032] },
    feel: like({ slow: 0.8, fast: 0.72, rail: 0.62, small: 0.65, drag: 1.04, trim: 0.98, glide: 0.65, foam: 0.3, steady: 3.2, lip: 3.8, pop: 0.7, pump: 0.8, spin: 0.7, holds: 15, deep: 0.45 }),
  },
  {
    id: "sillen", name: "Sillen", price: 1900,
    line: "Short, slippery, and at its best where there is hardly any wave.",
    paddles: 5, turns: 8, holds: 2, flies: 6,
    size: { long: 1.7, wide: 0.542, thick: 0.064, tail: -0.92, nose: 0.78, deck: 0.064, plug: -0.7, jet: [0.043, -0.86], lies: [0.035, 0.124], leans: [0.275, -0.008] },
    feel: like({ slow: 1.5, fast: 1.1, rail: 1.5, grip: 0.8, keep: 1.1, small: 0.5, drag: 0.96, trim: 0.96, pop: 1.15, pump: 1.3, spin: 1.2, lip: 1.9, holds: 14 }),
  },
  {
    id: "potatisen", name: "Potatisen", price: 2400,
    line: "Round at both ends. Goes over most things without taking it personally.",
    paddles: 9, turns: 4, holds: 4, flies: 3,
    size: { long: 2.02, wide: 0.56, thick: 0.07, tail: -0.99, nose: 1.03, deck: 0.07, plug: -0.88, jet: [0.054, -1.03], lies: [0.058, 0.137], leans: [0.321, 0.033] },
    feel: like({ slow: 0.95, fast: 0.9, rail: 0.85, keep: 1.02, small: 0.75, drag: 0.96, trim: 0.86, glide: 0.55, foam: 0.15, steady: 1.9, lip: 2.8, pop: 0.85, holds: 18, deep: 0.7 }),
  },
  {
    id: "lagom", name: "Lagom", price: 3800,
    line: "Not too much, not too little. It took eleven years to get right.",
    paddles: 6, turns: 6, holds: 7, flies: 6,
    size: { long: 1.88, wide: 0.5, thick: 0.061, tail: -0.96, nose: 0.92, deck: 0.061, plug: -0.855, jet: [0.068, -1], lies: [0.026, 0.103], leans: [0.283, 0.03] },
    feel: like({ slow: 1.14, fast: 1.12, rail: 1.15, grip: 1.4, keep: 1.2, pop: 1.12, pump: 1.15, spin: 1.12, small: 0.92, drag: 0.92, trim: 0.92, glide: 0.88, foam: 0.8, jet: 1.06, steady: 1.4, lip: 2.2 }),
  },
  {
    id: "tvillingarna", name: "Tvillingarna", price: 5200,
    line: "Two fins from 1979. They have yet to agree on which way is straight.",
    paddles: 6, turns: 7, holds: 5, flies: 8,
    size: { long: 1.8, wide: 0.526, thick: 0.063, tail: -0.94, nose: 0.86, deck: 0.063, plug: -0.735, jet: [0.049, -0.89], lies: [0.038, 0.127], leans: [0.281, -0.009] },
    feel: like({ slow: 1.18, fast: 1.1, rail: 1.25, grip: 0.7, tail: 0.5, keep: 1.1, pop: 1.1, pump: 1.25, spin: 1.8, small: 0.85, drag: 0.86, trim: 0.84, glide: 0.85, holds: 21 }),
  },
  {
    id: "blixten", name: "Blixten", price: 6500,
    line: "Weighs as much as a good lunch, and leaves about as quickly.",
    paddles: 3, turns: 9, holds: 3, flies: 10,
    size: { long: 1.74, wide: 0.472, thick: 0.054, tail: -0.92, nose: 0.82, deck: 0.054, plug: -0.825, jet: [0.072, -0.96], lies: [0.024, 0.109], leans: [0.261, 0.029] },
    feel: like({ slow: 1.34, fast: 1.55, rail: 1.7, keep: 1.08, pop: 1.45, pump: 1.2, spin: 1.2, small: 1.05, drag: 0.91, trim: 0.94, glide: 1.2, steady: 0.5, holds: 15 }),
  },
  {
    id: "mormors", name: "Mormors", price: 9800,
    line: "A present from a grandmother who meant it. Does not turn for small talk.",
    paddles: 10, turns: 2, holds: 10, flies: 2,
    size: { long: 2.88, wide: 0.5, thick: 0.078, tail: -1.1, nose: 1.78, deck: 0.078, plug: -0.95, jet: [0.074, -1.1], lies: [0.08, 0.126], leans: [0.412, -0.011] },
    feel: like({ slow: 0.2, fast: 1.8, rail: 1.1, keep: 1.12, pop: 0.85, spin: 0.75, small: 1.25, drag: 0.68, trim: 0.66, glide: 0.6, foam: 0.5, jet: 1.12, steady: 2, grip: 1.1 }),
  },
  {
    id: "guldfisken", name: "Guldfisken", price: 25000,
    line: "Gold leaf under glass. The best of them all, and it has been told.",
    paddles: 8, turns: 10, holds: 9, flies: 9,
    size: { long: 1.8, wide: 0.521, thick: 0.062, tail: -0.95, nose: 0.85, deck: 0.062, plug: -0.7, jet: [0.047, -0.86], lies: [0.037, 0.126], leans: [0.282, -0.01] },
    feel: like({ slow: 1.42, fast: 1.4, rail: 1.5, grip: 1.2, keep: 1.15, pop: 1.32, pump: 1.2, spin: 1.35, small: 0.75, drag: 0.84, trim: 0.82, glide: 0.65, foam: 0.3, jet: 1.1, steady: 2, lip: 3.4 }),
  },
];

const byId = Object.fromEntries(BOARDS.map((b) => [b.id, b])) as Record<BoardId, Board>;

export const boardOf = (id: BoardId): Board => byId[id] ?? byId.gamla;

/** The four bars on the card in the shop, in the order they stand there. */
export const MEASURES = [
  { key: "paddles", name: "Paddles" },
  { key: "turns", name: "Turns" },
  { key: "holds", name: "Holds" },
  { key: "flies", name: "Flies" },
] as const satisfies readonly { key: keyof Board; name: string }[];
