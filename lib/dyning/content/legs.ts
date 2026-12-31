/**
 * What his legs and arms can do: the measures the walker (sim/walker.ts)
 * keeps and the routes (scripts/dyning/blender/) are built by. A gap that
 * is called easy here is easy in the game, so these change together or
 * not at all. Metres, seconds, radians.
 */
export const LEGS = {
  tall: 1.82,
  /** Of the capsule he bumps into things with. */
  radius: 0.3,
  /** How tall he is on his knees, and lying in a slide. */
  crouched: 1.05,

  walk: 1.7,
  jog: 4.2,
  run: 6.4,
  sprint: 8.2,
  /** With the board under his arm he is this much slower, and cannot climb, hang, swing or run on walls. */
  carrying: 0.86,

  /** Falls a little faster than the world would have it: that is what makes a jump feel like his own. */
  gravity: 18,
  /** m/s up: for a tap, and for a jump that is held. Level, that is 0.95 m and 1.6 m high. */
  jumpTap: 5.85,
  jumpHeld: 7.6,

  /** Steps he takes without noticing. */
  step: 0.45,
  /** Low things he goes over with a hand on them: from here to here, and no deeper than this. */
  vaultFrom: 0.5,
  vaultTo: 1.3,
  vaultDeep: 1.3,
  /** An edge this high over his feet he takes with his hands and pulls himself up on, from standing (with the little hop), in a run (up the wall first). */
  reach: 2.6,
  reachRunning: 3.5,
  /** How near he has to be to it, along the ground. */
  grabNear: 0.75,

  /** Along a wall: it has to be met at more than this speed, and carries him this long. */
  wallSpeed: 4.5,
  wallTime: 1.25,
  /** Between two walls no further apart than this he can jump from one to the other. */
  wallToWall: 3.6,

  climb: 1.7,
  shimmy: 1.3,
  balance: 3.4,
  zipTop: 15,

  /** Steeper than this he slides, rise over run. */
  steep: 1.05,

  /** Falls: from here he rolls (if he is going anywhere), from here he lies there for a moment, from here he wakes up where he last stood. Height, m. */
  roll: 4,
  hurt: 8.5,
  far: 15,
  /** Water this deep takes any fall. */
  deep: 1.9,
  swim: 1.7,
  crawl: 2.9,
  /** Where it reaches to here he swims. */
  swimFrom: 1.25,
} as const;

/**
 * For whoever builds a route. Level gaps between two edges, for a jump that
 * is held: `easy` with a jog, `good` in a run, `hard` in a sprint and well
 * timed. For each metre further down the other side lies, 0.8 m more.
 */
export const GAPS = { easy: 2.6, good: 4, hard: 5.4 } as const;

/**
 * How far two steps take him at a speed: m/s, m. The walker counts his
 * strides by it and the animator moves his legs by that count, so his feet
 * stay where they come down.
 */
export const STRIDE: readonly (readonly [speed: number, metres: number])[] = [
  [0, 0.9],
  [1.7, 1.42],
  [4.2, 2.45],
  [6.4, 3.3],
  [8.2, 3.9],
];

export function strideAt(speed: number): number {
  const v = Math.abs(speed);
  for (let i = 1; i < STRIDE.length; i++) {
    const [a, x] = STRIDE[i - 1];
    const [b, y] = STRIDE[i];
    if (v <= b) return x + ((y - x) * (v - a)) / (b - a);
  }
  return STRIDE[STRIDE.length - 1][1];
}
