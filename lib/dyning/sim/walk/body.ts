/**
 * Everything the walker is at one moment, and the few things all his moves
 * do with it: go over into another one, tell the world about it, push out
 * of a wall. The moves themselves are in the files beside this one, one
 * for each thing he can be busy with; sim/walker.ts calls them.
 */
import { LEGS } from "../../content/legs";
import { FACE, type Fabric } from "../../land/format";
import type { Move, RideEvent, V3 } from "../../types";
import type { WalkHands, WalkWorld } from "../walker";
import { BODY, makePush, type Edge, type Near, type Under, type Wall } from "./near";
import type { Lines } from "./lines";

/** What is only about how it feels; what the island is built by is in content/legs.ts. */
export const FEEL = {
  /** So long after an edge a jump is still a jump, and so long before the ground it is remembered, s. */
  grace: 0.12,
  patience: 0.12,
  /** From standing to a jog in a fifth of a second, on to a run in half of one; then it is work. m/s2 */
  push: 22,
  pushRun: 7.6,
  pushSprint: 4.4,
  brake: 16.5,
  /** Turning, rad/s: on the spot, jogging, running, sprinting. */
  spin: 15,
  bendJog: 10,
  bendRun: 6.2,
  bendSprint: 4.4,
  /** In the air: along and across, m/s2. */
  air: 8.5,
  /** Straight for so long, and it is a sprint, s. */
  windUp: 1.5,
  /** The stick has to insist this long before he strolls off a roof, s; and how deep it has to be for that, m. */
  insist: 0.25,
  brink: 1.1,
  /** A move, and another one within this, s: that is flow. */
  flow: 1.6,
} as const;

/**
 * How long the legs go on pushing in a jump that is held, s, and how fast
 * he slows down on the way up meanwhile, m/s2: so much that a jump held to
 * the end is as high as LEGS.jumpHeld says. A thumb is never quicker than a
 * twentieth of a second, so what it can choose between has to be spread
 * over more than that.
 */
export const LIFT = 0.25;
export const FLOAT = ((): number => {
  const g = LEGS.gravity;
  const v = LEGS.jumpTap;
  const h = (LEGS.jumpHeld * LEGS.jumpHeld) / (2 * g);
  // v T - f T2/2 + (v - f T)2 / 2g = h, for f.
  const a = (LIFT * LIFT) / (2 * g);
  const b = -(LIFT * LIFT) / 2 - (v * LIFT) / g;
  const c = v * LIFT + (v * v) / (2 * g) - h;
  return (-b - Math.sqrt(b * b - 4 * a * c)) / (2 * a);
})();
/** How high he will get, going up as he does now with the button held. */
export const topOf = (b: Body): number => {
  const v = b.v[1] - FLOAT * b.lift;
  return b.p[1] + b.v[1] * b.lift - (FLOAT * b.lift * b.lift) / 2 + (v > 0 ? (v * v) / (2 * LEGS.gravity) : 0);
};
/**
 * Banks too steep to walk up, and what he does about them: on all fours, as
 * long as his breath lasts. That is enough for the edge of a terrace or the
 * bank of a road, and not for a mountain.
 */
export const BANK = { most: 3.4, breath: 1.7, pace: 3 } as const;
/** What his body bumps into begins this high over his feet: all that is lower is a step. In the air his knees are up. */
export const BODY_LOW = BODY.low;
export const AIR_LOW = 0.34;
/** Hanging, his feet are this far under his hands. */
export const HANG = 2.08;
/** Swimming, his hips are this far over `p`, and `p` is this far under the water. */
export const HIPS = 1.1;
export const FLOATS = 1.25;

export type Body = {
  readonly world: WalkWorld;
  readonly near: Near;
  /** A second list of faces, for a look at where a jump or a vault would end. */
  readonly ahead: Near;
  readonly lines: Lines;

  p: V3;
  v: V3;
  yaw: number;
  /** `yaw` as one sees it: a body takes a moment to come round, however suddenly the way he goes is another one. */
  shown: number;
  move: Move;
  /** It began in this very step. */
  begun: boolean;
  time: number;
  k: number;
  carry: boolean;
  /** He lies there until somebody puts him elsewhere. */
  out: boolean;

  // this step
  hands: WalkHands;
  dt: number;
  tell: RideEvent[];
  /** The stick: how far (0..1), and which way. */
  len: number;
  dx: number;
  dz: number;
  /** Seconds a jump is still wanted, and since `down` went down. */
  asked: number;
  downFor: number;
  wasJump: boolean;
  wasDown: boolean;

  /** How tall he makes himself now, m. */
  tall: number;
  under: Under;
  /** The ground along the way he goes, rise over run, and how fast it lifts him, both eased. */
  slope: number;
  lifts: number;
  grace: number;
  /** Where his feet left something, the highest since, and how fast he was going then. */
  from: number;
  top: number;
  pace: number;
  /** He came off the ground with his own legs (then content/legs.ts says how high his hands get). */
  jumped: boolean;
  /** The place he left it at. */
  off: V3;
  lift: number;
  straight: number;
  plant: number;
  /** How much longer he can go up something too steep to walk on, on all fours, s. */
  wind: number;
  insist: number;
  /** Something has knocked his legs away, and how badly: he tumbles as soon as he is on them. 0: nothing has. */
  trips: number;
  /** Hanging: it went no further that way a moment ago. The sign says which way, the size how long he lets it be, s. */
  halt: number;
  turn: number;

  /** What he last ran into, how long ago, and how he was going when he did. */
  wall: Wall;
  wallFor: number;
  /** How long ago he touched anything at his sides, upright or not, s. */
  rubFor: number;
  before: V3;
  /** Walls he has used since he last stood: run along, and kicked off. */
  ran: { x: number; z: number; on: boolean };
  kicked: { x: number; z: number; on: boolean };
  /** No steering back to the wall he has just left, s. */
  loose: number;

  /** Hands take nothing for so long, s; and one line not for a little longer. */
  lock: number;
  lockLine: number;
  lockLineFor: number;

  // what he is in the middle of
  edge: Edge;
  a: V3;
  c: V3;
  span: number;
  arc: number;
  exit: number;
  hop: boolean;
  /** What is left of the way from where he was to where the move has him, and of the speed he came with: both die away. */
  slip: V3;
  slipV: V3;
  /** How he was going when a move with a drawn line began. */
  came: V3;
  side: -1 | 0 | 1;
  line: number;
  s: number;
  way: number;
  pace2: number;
  angle: number;
  omega: number;
  hang: "edge" | "line";
  climbs: "ladder" | "pole" | "trunk" | "holds";
  tree: number;
  lean: number;
  q: V3;
  /** Small clocks: how long he has been where he does not fit, and on what he cannot stand on. */
  stuck: number;
  steepFor: number;

  stride: number;
  foot: number;
  flip: number;
  spin: number;
  /** He tucks, or has tucked, in this fall. */
  dive: boolean;
  over: number;
  wet: number;
  puff: number;
  shock: number;
  flow: number;
  flowFor: number;
  /** The sea here, m, and how deep it is where he is. */
  sea: number;
  seaWas: number;
  depth: number;
  breath: number;
  sunk: boolean;
  safe: V3;
  safeFor: number;
  still: number;
};

export const TAU = Math.PI * 2;
export const wrap = (a: number): number => a - TAU * Math.round(a / TAU);
export const clamp = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
export const ramp = (a: number, b: number, x: number): number => clamp((x - a) / (b - a), 0, 1);
export const smooth = (k: number): number => k * k * (3 - 2 * k);
export const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
export const toward = (from: number, to: number, by: number): number => (from < to ? Math.min(to, from + by) : Math.max(to, from - by));
/** Eased, `rate` a second. */
export const near1 = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));

export const speedOf = (b: Body): number => Math.hypot(b.v[0], b.v[2]);

/** Into another move. */
export function go(b: Body, move: Move): void {
  b.move = move;
  b.begun = true;
  b.time = 0;
  b.k = 0;
  b.side = 0;
}

/** One move flowed into the next. */
export function flowed(b: Body): void {
  b.flow++;
  b.flowFor = 0;
  if (b.flow > 1) b.tell.push({ k: "flow", count: b.flow });
}

/** Which way the stick goes, seen from a direction: 1 along it, -1 against it, 0 when it is let go. */
export const along = (b: Body, x: number, z: number): number => (b.len > 0 ? (b.dx * x + b.dz * z) * Math.min(1, b.len * 1.4) : 0);

export function face(b: Body, x: number, z: number, rate = 0): void {
  if (Math.hypot(x, z) < 1e-6) return;
  const to = Math.atan2(x, z);
  if (!rate) b.yaw = to;
  else b.yaw = wrap(b.yaw + clamp(wrap(to - b.yaw), -rate * b.dt, rate * b.dt));
}

const hit = makePush();
/** How fast he gets his head out from under a rim, and himself out of something that he should not be in, m/s. */
const LEAN = 4.5;
const SQUEEZE = 3.5;
/**
 * Moves him level, out of everything he got into. On the ground every push
 * is level; in the air a ceiling pushes down. What he ran into is in b.wall
 * (and wallFor is nought) when it stood upright enough to be one.
 */
export function shove(b: Body, dx: number, dz: number, y: number, low: number, tall: number, air: boolean): boolean {
  const { near, p, v } = b;
  const ox = p[0];
  const oz = p[2];
  let x = ox + dx;
  let z = oz + dz;
  let any = false;
  b.before[0] = v[0];
  b.before[1] = v[1];
  b.before[2] = v[2];
  let was = 0;
  if (near.push(ox, y, oz, low, tall, BODY.r, hit)) {
    was = hit.depth;
    // It is lower here than he can make himself. Not any lower further on, then, and he can get out again.
    if (!air && hit.n[1] < -0.6) tall = Math.max(low + 0.25, tall - hit.depth - 0.002);
  }
  for (let i = 0; i < 6; i++) {
    if (!near.push(x, y, z, low, tall, BODY.r, hit)) break;
    const flat = Math.hypot(hit.n[0], hit.n[2]);
    any = true;
    b.rubFor = 0;
    if (air && hit.n[1] < -0.6) {
      y += hit.n[1] * (hit.depth + 1e-4);
      p[1] = Math.max(p[1] - (Math.max(0, v[1]) + SQUEEZE) * b.dt, Math.min(p[1], y));
      // Only the rim of something: he leans out and goes past it.
      const out = flat > 0.2 && v[1] > 1 ? BODY.r + 0.02 - flat * BODY.r : 9;
      if (out < 0.26 && near.fits(x + (hit.n[0] / flat) * out, y + 0.12, z + (hit.n[2] / flat) * out, tall, low)) {
        const by = Math.min(out, LEAN * b.dt);
        x += (hit.n[0] / flat) * by;
        z += (hit.n[2] / flat) * by;
        continue;
      }
      if (v[1] > 0) v[1] = 0;
      b.lift = 0;
      continue;
    }
    if (flat < 0.2 && !air && hit.n[1] < 0 && hit.depth < 0.03 && tall - hit.depth > low + 0.3) {
      // By a finger's breadth: he draws his head in.
      tall -= hit.depth + 1e-3;
      continue;
    }
    if (flat < 0.2) {
      // A ceiling that comes down, or the rim of something just too high to step on: he does not get any further that way.
      x = ox;
      z = oz;
      v[0] *= 0.5;
      v[2] *= 0.5;
      break;
    }
    const nx = hit.n[0] / flat;
    const nz = hit.n[2] / flat;
    const by = Math.min(0.3, (hit.depth + 1e-4) / Math.max(0.35, flat));
    x += nx * by;
    z += nz * by;
    const into = v[0] * nx + v[2] * nz;
    if (into < 0) {
      v[0] -= nx * into;
      v[2] -= nz * into;
    }
    if (Math.abs(hit.n[1]) < 0.35) {
      b.wall.n[0] = nx;
      b.wall.n[1] = 0;
      b.wall.n[2] = nz;
      b.wall.fabric = hit.fabric;
      b.wall.hold = hit.hold;
      b.wall.t = hit.t;
      b.wallFor = 0;
    }
  }
  // In a corner too tight for him: he stays where he was. Unless that was worse.
  if (any && near.push(x, y, z, low, tall, BODY.r, hit) && hit.depth > 0.03 && hit.depth >= was - 1e-4) {
    x = ox;
    z = oz;
    v[0] = 0;
    v[2] = 0;
  }
  const far = Math.hypot(x - ox, z - oz);
  const most = Math.hypot(dx, dz) + SQUEEZE * b.dt;
  if (far > most) {
    x = ox + ((x - ox) * most) / far;
    z = oz + ((z - oz) * most) / far;
  }
  p[0] = x;
  p[2] = z;
  return any;
}

/** Can one hold on to it, or run along it? */
export const grippy = (hold: number): boolean => (hold & FACE.smooth) === 0;

/** What he stands on, for the ear. */
export const sole = (b: Body): Fabric | "water" => (b.depth > 0.06 ? "water" : b.under.fabric);

/** Feet that go with the ground: how far he got on it, in strides, and a step whenever one comes down. */
export function striding(b: Body, metres: number, perStride: number, hard: number, on: Fabric | "water" | null): void {
  b.stride += metres / perStride;
  const half = Math.floor(b.stride * 2);
  if (half === b.foot) return;
  b.foot = half;
  if (on) b.tell.push({ k: "step", on, foot: half % 2 === 0 ? -1 : 1, hard });
}
