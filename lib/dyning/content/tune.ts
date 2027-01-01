/**
 * How it feels. Every number a hand would want to turn is here; the rules
 * that use them are in sim/rider.ts. Metres, seconds, radians.
 *
 * These are the old board's. What the others do to them is in boards.ts.
 */
export const TUNE = {
  /** Sim steps a second. The sea is a pure function of time, so this only sets how finely the board follows it. */
  hz: 120,

  /** Gravity along the face. A little more than the world's: a wave this steep should pull. */
  pull: 11.4,
  /** Water drag along the board, per m: top speed on a face is where this meets the pull. */
  drag: 0.0118,
  /** The same with the weight on the front foot. */
  dragTrim: 0.0092,
  /** Slow water drags too, so a board left alone stops. */
  dragSlow: 0.16,
  /** How fast sideways slip dies, per s, and the share of it the rail turns into speed. */
  grip: 7.5,
  gripKeep: 0.82,

  /** Turn rate, rad/s, slow and at full speed. */
  turnSlow: 2.7,
  turnFast: 1.75,
  turnFastAt: 22,
  /** The tail bites when the weight is on it. */
  turnTail: 1.4,
  /** How fast the rail goes over, per s. */
  railRate: 9,
  /**
   * A board that is turned faster than it holds (content/boards.ts, `holds`) skates. It is all of that when it goes this much
   * faster still, m/s, and then it loses so much of its turn, of its grip and of what the skid gives back, and of his balance, per s.
   */
  skateOver: 7,
  skateTurn: 0.4,
  skateGrip: 0.7,
  skateKeep: 0.35,
  skateFalls: 0.62,

  /** With no hands on the stick the board looks for the line that keeps its place on the wave. */
  trimRate: 1.9,
  /** And when it has run ahead of the wave, out where the face lies down, it waits: from here (the wave's clock, B) to here, this hard, m/s2. */
  waitFrom: -0.16,
  waitTo: -0.36,
  waitBrake: 6,

  /** How long a board is for a wave to carry, m: a small wave does not pull all of it. */
  boardLength: 1.5,

  jetSpeed: 14.5,
  jetPush: 8.5,
  /** On a wave the jet helps up to this many times the wave's own speed; on a small one, that is soon run away from, to less. */
  jetOnWave: 1.5,
  jetOnSmall: 1.2,
  /** Hands off, the jet keeps the board moving at this. */
  idleSpeed: 5.5,

  stallDrag: 0.03,
  stallBrake: 3.2,

  /** Spring: metres a second off the water, for a tap and for a full crouch. */
  popMin: 2.1,
  popMax: 5.4,
  /** And along it. */
  pumpMin: 0.7,
  pumpMax: 3.4,
  /** Nobody pumps past this. */
  pumpTop: 25,
  crouchRate: 5.5,

  /** Water holds the board down this hard before it lets go, m/s2. */
  stick: 5,
  airGravity: 9.2,
  spinRate: 5.6,

  /** Under a roof lower than this the rider is hit, m. */
  headroom: 0.62,
  /**
   * And on a board that forgives it (content/boards.ts, `lip`): what that takes of his balance, per s; how it shoves him towards the
   * beach, m/s2; and how long after it he is in white water and in no tube, s.
   */
  lipShakes: 1.4,
  lipShoves: 14,
  lipFor: 1.6,

  /** Seconds under water: the least, and per metre of wave. */
  fallMin: 1.7,
  fallPerMetre: 0.11,
  /** In water too shallow to go under in he rolls about on the bottom: his middle so high over it, m. */
  fallLies: 0.35,

  /** Flown up on the beach: what dry sand leaves him of his speed, and the most of it, m/s. */
  sandKeeps: 0.3,
  sandMost: 2.4,
} as const;

/** A whole day on the island, s of play. By the sun some of its hours are longer than others (`linger` in game.ts). */
export const DAY = 1320;
