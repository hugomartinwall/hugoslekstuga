/**
 * The moped, and how it goes.
 *
 * Two ends, each with a wheel on a spring, and a frame between them: what
 * the ground does to the one the other learns a tenth of a second later, and
 * from that alone come the nod over a kerb, the rattle down a flight of
 * stairs and the way it leaves a ramp. Along the ground it is a speed and a
 * nose. The nose goes where the handlebars say, the speed follows the nose as
 * well as the tyres hold, and what is left over is a slide.
 *
 * It is stepped at 120 a second by whoever owns the clock. Pure: the same
 * hands in the same world give the same ride to the last bit. Nobody who
 * drives it is told about the help he gets: that he puts a foot down when it
 * stands, that it holds its nose along its way in the air, and that it turns
 * itself along a wall instead of standing against it.
 */
import { GOING, MACHINE, RIDE, type Going, type Ground } from "../../content/moped";
import { FACE } from "../../land/format";
import type { Solid } from "../../land/solid";
import type { Steps, V3 } from "../../types";
import { createNear, makePush } from "../walk/near";
import { createWheels, makeRut } from "./wheels";

export type MopedWorld = {
  solid: Solid;
  /** The height of the sea there, now, m. */
  water(x: number, z: number): number;
  /** All of its kind, itself as well: what stands about, and the island's own faces do not know of. */
  others?: readonly Pick<Moped, "p" | "yaw" | "state" | "knock">[];
};

/** What his hands and his thumb do to it. */
export type MopedHands = {
  /** -1 left to 1 right. */
  steer: number;
  /** 0..1 */
  gas: number;
  /** 0..1. When it stands, he walks it backwards. */
  brake: number;
  /** Both brakes at once; at walking pace, a hop. */
  hard: boolean;
};

/** The same hands that walk: ahead is gas, back is the brake, to the side it turns. */
export function handsOn(s: Pick<Steps, "x" | "y" | "jump">, out: MopedHands = { steer: 0, gas: 0, brake: 0, hard: false }): MopedHands {
  // Two keys at once are each seven tenths of a push, and mean all of both.
  const x = Math.min(1, Math.max(0, Math.abs(s.x) - 0.06) * 1.55);
  out.steer = Math.sign(s.x) * x ** 1.3 || 0;
  out.gas = s.y > 0.12 ? Math.min(1, 0.25 + (s.y - 0.12) * 1.3) : 0;
  out.brake = s.y < -0.2 ? Math.min(1, 0.3 + (-s.y - 0.2) * 1.45) : 0;
  out.hard = s.jump;
  return out;
}

/** On its stand, with somebody on it, or on its side. */
export type MopedState = "stand" | "ride" | "down";

/** What it just did: for the ear, for his purse, and for the island. */
export type MopedEvent = {
  k: "moped";
  did:
    /** The engine catches, and the engine is off. */
    | "start"
    | "stop"
    /** Off the ground by a hop; and down again after a flight worth the name: `length`, `height` it went down (up is less than nothing), `seconds`. */
    | "hop"
    | "jump"
    /** Down on its wheels, how hard, m/s. */
    | "touch"
    /** Against something, how hard, m/s: a knock, or along it. */
    | "bump"
    | "scrape"
    | "skid"
    /** He is off it, and it lies there. `v` is how he goes on. */
    | "crash"
    /** Water in the works. */
    | "cough"
    /** Too deep, or out of the world: it is not there any more. */
    | "gone";
  pos: V3;
  v: V3;
  on: Ground;
  hard: number;
  length: number;
  height: number;
  seconds: number;
};

export type MopedPose = {
  state: MopedState;
  /** On the ground, under its middle. */
  p: V3;
  v: V3;
  /** 0 looks south, grows towards the east. */
  yaw: number;
  /** Nose up; over to its right; the handlebars to the right: radians. */
  pitch: number;
  lean: number;
  steer: number;
  /** How far each wheel has rolled, radians, and how far its spring is pressed together, m, nought as it stands with somebody on it: front, back. */
  rolled: [number, number];
  dive: [number, number];
  /** m/s the way its nose points: under nought he walks it backwards. */
  speed: number;
  /** 0..1: the engine, his right hand, the brakes. */
  revs: number;
  gas: number;
  brake: number;
  /** How far its tail hangs out, radians. */
  slip: number;
  /** Seconds off the ground. */
  air: number;
  /** 0..1: the stand is down; and his foot is, when nobody has to go anywhere. */
  stand: number;
  foot: number;
  /** How hard it came down or ran into something last, m/s; it dies away. */
  shock: number;
  on: Ground;
  /** In the water, how deep, m. */
  wet: number;
  /** Where somebody who sits on it has his seat, his hands (left, right) and his feet, in the world. */
  hold: { seat: V3; hands: [V3, V3]; feet: [V3, V3] };
};

export type Moped = {
  readonly state: MopedState;
  readonly p: V3;
  readonly v: V3;
  readonly yaw: number;
  /** m/s over the ground. */
  readonly speed: number;
  /** Nothing about it moves. */
  readonly still: boolean;
  /** The last good place it stood at, on both wheels and level. */
  readonly safe: V3;
  /** As it is now. */
  readonly pose: MopedPose;
  /** Puts it somewhere, on its stand. */
  place(p: V3, yaw: number): void;
  /** Somebody sits on it and starts it; gets off it; picks it up. */
  mount(out: Tell): void;
  leave(out: Tell): void;
  lift(): void;
  /** Somebody drives into it where it stands, that way (x, z) and so hard, m/s: over it goes. */
  knock(x: number, z: number, hard: number): void;
  step(h: MopedHands, dt: number, out: Tell): void;
  /** Between the last step and this one, 0..1. The same object every time. */
  look(k: number): MopedPose;
};
/** Any list these can be put into. */
export type Tell = { push(e: MopedEvent): unknown };

/** What is only about how it feels. */
const FEEL = {
  /** The springs: per m, per m/s, and how far they go from where it stands, m. */
  spring: 210,
  damp: 15,
  travel: 0.105,
  /** Harder than this nothing pushes, m/s2; and nothing throws it up faster, m/s: under four metres. */
  most: 70,
  rise: 9.2,
  /** Turning about its middle against going sideways: m2. */
  turn: 0.2,
  /** A step on the engine: how soon it is there, 1/s. */
  gas: 9,
  /** How quickly it takes a bend, 1/s: at walking pace and at speed. */
  quick: 13,
  slow: 9.5,
  /** Air behind it: from 45 km/h on it is a wall. */
  air: 0.0056,
  /** Up to so fast it hops, m/s. */
  hop: 3.4,
  hopUp: 3.35,
  /** He holds its nose along the way it flies: how surely, 1/s2 and 1/s. */
  level: 26,
  calm: 7.5,
} as const;

const HALF = MACHINE.half;
const WHEEL = MACHINE.wheel;
const G = RIDE.gravity;
/** So far the springs give under it and him. */
const SAG = G / FEEL.spring;
/** What a wheel gets up on, and where its body begins, m over the lowest point of the wheel: no gap between the two. */
const UP = RIDE.step + 0.03;
const LOW = RIDE.step + 0.025;
const ENDS = [0, 1] as const;
/** What runs into things: along it, how thick, from, to; and with somebody on it. */
const BODIES = [
  { s: 0.63, r: 0.2, low: LOW, tall: 1, his: false },
  { s: -0.63, r: 0.2, low: LOW, tall: 0.95, his: false },
  { s: 0, r: 0.2, low: LOW + 0.03, tall: 0.65, his: false },
  { s: 0.08, r: 0.33, low: 0.66, tall: 1.52, his: true },
] as const;

/** Another one in its way is a rail from wheel to wheel: so long to each side, so thick, so high as it stands and as it lies. */
const RAIL = { half: 0.72, r: 0.16, tall: 0.92, flat: 0.45 } as const;
const ALONE: NonNullable<MopedWorld["others"]> = [];

const clamp = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));
const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const TAU = Math.PI * 2;
const wrap = (a: number): number => a - TAU * Math.round(a / TAU);

/** How fast it can go up something this steep, rise over run. */
export function topAt(grade: number): number {
  const list = RIDE.climbs;
  if (grade <= 0) return list[0][1];
  for (let i = 1; i < list.length; i++) {
    const [a, x] = list[i - 1];
    const [b, y] = list[i];
    if (grade <= b) return mix(x, y, (grade - a) / (b - a));
  }
  return 0;
}

/** A place on the machine (its own axes) in the world, as it stands, leans and nods. */
export function onIt(q: Pick<MopedPose, "p" | "yaw" | "pitch" | "lean">, at: readonly number[], out: V3): V3 {
  const cl = Math.cos(q.lean);
  const sl = Math.sin(q.lean);
  const x = at[0] * cl - at[1] * sl;
  const y1 = at[0] * sl + at[1] * cl;
  const cp = Math.cos(q.pitch);
  const sp = Math.sin(q.pitch);
  const y = at[2] * sp + y1 * cp;
  const z = at[2] * cp - y1 * sp;
  const c = Math.cos(q.yaw);
  const s = Math.sin(q.yaw);
  out[0] = q.p[0] + x * c + z * s;
  out[1] = q.p[1] + y;
  out[2] = q.p[2] - x * s + z * c;
  return out;
}

const AXIS = [0, Math.cos(MACHINE.rake), -Math.sin(MACHINE.rake)] as const;
/** The same for what turns with the handlebars. */
export function onFork(steer: number, at: readonly number[], out: V3): V3 {
  const a = -steer;
  const [hx, hy, hz] = MACHINE.head;
  const x = at[0] - hx;
  const y = at[1] - hy;
  const z = at[2] - hz;
  const c = Math.cos(a);
  const s = Math.sin(a);
  const d = (AXIS[1] * y + AXIS[2] * z) * (1 - c);
  out[0] = hx + x * c + (AXIS[1] * z - AXIS[2] * y) * s;
  out[1] = hy + y * c + AXIS[2] * x * s + AXIS[1] * d;
  out[2] = hz + z * c - AXIS[1] * x * s + AXIS[2] * d;
  return out;
}

const makeMopedPose = (): MopedPose => ({
  state: "stand", p: [0, 0, 0], v: [0, 0, 0], yaw: 0, pitch: 0, lean: 0, steer: 0, rolled: [0, 0], dive: [0, 0], speed: 0, revs: 0, gas: 0, brake: 0, slip: 0, air: 0, stand: 1, foot: 1, shock: 0, on: "stone", wet: 0,
  hold: { seat: [0, 0, 0], hands: [[0, 0, 0], [0, 0, 0]], feet: [[0, 0, 0], [0, 0, 0]] },
});

/** On its stand it leans to its left, with its nose turned that way. */
const PARKED = { lean: -0.13, steer: -0.42 } as const;
/** On its side. */
const FLAT = 1.36;

export function createMoped(world: MopedWorld): Moped {
  const near = createNear(world.solid);
  const wheels = createWheels(near);
  const hit = makePush();
  const { mesh } = near;

  let state: MopedState = "stand";
  const p: V3 = [0, 0, 0];
  const v: V3 = [0, 0, 0];
  let yaw = 0;
  let pitch = 0;
  /** The two ends: how high the frame is over each axle's place on the ground, and how fast that rises. */
  const y: [number, number] = [0, 0];
  const vy: [number, number] = [0, 0];
  const rut = [makeRut(), makeRut()] as const;
  /** How hard the ground pushes at each: 1 as it stands. */
  const load: [number, number] = [1, 1];
  /** 1/m, to the right; and how fast that changes. */
  let bend = 0;
  let bendV = 0;
  let lean: number = PARKED.lean;
  let leanV = 0;
  let steer: number = PARKED.steer;
  let gas = 0;
  let brake = 0;
  let revs = 0;
  let slip = 0;
  let grade = 0;
  /** How much of the last half second went up over edges, m: one kerb is nothing, a third one is a flight of stairs. */
  let edges = 0;
  let air = 0;
  let stand = 1;
  let foot = 1;
  let shock = 0;
  let wet = 0;
  let going: Ground = "stone";
  const rolled: [number, number] = [0, 0];
  const spin: [number, number] = [0, 0];
  /** Where it left the ground, and the highest since. */
  const off: V3 = [0, 0, 0];
  let hopped = false;
  let backs = 0;
  let wasHard = false;
  let hopWait = 0;
  /** Since it touched a wall, s, and since it last said so. */
  let wall = 9;
  let said = 9;
  /** Which way that wall looks. */
  let wallX = 0;
  let wallZ = 1;
  let skids = 0;
  /** Since it last slid, s. */
  let slid = 9;
  let drowned = false;
  let dries = 0;
  let quiet = 0;
  let falls: -1 | 1 = -1;
  let still = true;
  const safe: V3 = [0, 0, 0];
  let safeFor = 0;
  let tell: Tell = { push: () => 0 };

  const say = (did: MopedEvent["did"], o: Partial<Omit<MopedEvent, "k" | "did">> = {}): void => {
    tell.push({ k: "moped", did, pos: [p[0], p[1], p[2]], v: [v[0], v[1], v[2]], on: going, hard: 0, length: 0, height: 0, seconds: 0, ...o });
  };

  const now = makeMopedPose();
  const was = makeMopedPose();
  const seen = makeMopedPose();
  function note(q: MopedPose): void {
    q.state = state;
    for (let i = 0; i < 3; i++) {
      q.p[i] = p[i];
      q.v[i] = v[i];
    }
    q.yaw = yaw;
    q.pitch = pitch;
    q.lean = lean;
    q.steer = steer;
    for (const i of ENDS) {
      q.rolled[i] = rolled[i];
      q.dive[i] = rut[i].on ? clamp(rut[i].h - y[i], -SAG, FEEL.travel) : -SAG;
    }
    q.speed = v[0] * Math.sin(yaw) + v[2] * Math.cos(yaw);
    q.revs = revs;
    q.gas = gas;
    q.brake = brake;
    q.slip = slip;
    q.air = air;
    q.stand = stand;
    q.foot = foot;
    q.shock = shock;
    q.on = going;
    q.wet = wet;
  }

  // ---------------------------------------------------------------- the ground

  /** Asks what is under both wheels. */
  function feel(fx: number, fz: number, down: number): void {
    const k = HALF * Math.max(0.55, Math.cos(pitch));
    for (const i of ENDS) {
      const r = rut[i];
      const s = i === 0 ? k : -k;
      // From where its body begins there is always a wheel that sees what lifts the body: an edge its belly slides up on is one the wheel stands on next.
      const low = r.on ? Math.max(r.h, y[i]) : y[i];
      wheels.touch(p[0] + fx * s, low, p[2] + fz * s, fx, fz, UP, down + low - y[i], r);
    }
  }

  function settle(): void {
    for (const i of ENDS) {
      if (rut[i].on) y[i] = rut[i].h;
      vy[i] = 0;
      load[i] = 1;
    }
    level();
  }
  /** One end over the edge and nothing under it: the frame lies on the edge, and goes over it. It is stiff, so from there on both ends go together. */
  function rigid(): void {
    const most = 2 * HALF * 0.9;
    const tall = y[0] - y[1];
    if (Math.abs(tall) > most) {
      y[0] = y[1] + Math.sign(tall) * most;
      if ((vy[0] - vy[1]) * tall > 0) vy[0] = vy[1] = (vy[0] + vy[1]) / 2;
    }
    for (const i of ENDS) if (vy[i] > FEEL.rise) vy[i] = FEEL.rise;
  }
  /** The frame, from its two ends. */
  function level(): void {
    p[1] = (y[0] + y[1]) / 2;
    v[1] = (vy[0] + vy[1]) / 2;
    pitch = Math.asin(clamp((y[0] - y[1]) / (2 * HALF), -0.93, 0.93));
  }

  // ---------------------------------------------------------------- walls

  /** The other moped that was struck last, if it was one. */
  let other: (typeof ALONE)[number] | null = null;
  /** Is this part of it in something: the island, or another moped. What, stands in `hit`. */
  function struck(x: number, yb: number, z: number, { low, tall, r }: (typeof BODIES)[number]): boolean {
    other = null;
    if (near.push(x, yb, z, low, tall, r, hit)) return true;
    for (const q of world.others ?? ALONE) {
      if (q.p === p) continue;
      const dx = x - q.p[0];
      const dz = z - q.p[2];
      if (dx * dx + dz * dz > 2) continue;
      if (yb + low > q.p[1] + (q.state === "down" ? RAIL.flat : RAIL.tall) || yb + tall < q.p[1]) continue;
      const s = Math.sin(q.yaw);
      const c = Math.cos(q.yaw);
      const along = clamp(dx * s + dz * c, -RAIL.half, RAIL.half);
      const nx = dx - s * along;
      const nz = dz - c * along;
      const d = Math.hypot(nx, nz);
      if (d >= r + RAIL.r) continue;
      hit.depth = r + RAIL.r - d;
      hit.n[0] = d > 1e-4 ? nx / d : c;
      hit.n[1] = 0;
      hit.n[2] = d > 1e-4 ? nz / d : -s;
      other = q;
      return true;
    }
    return false;
  }

  /** Out of everything it got into. `n` in the end is how hard it hit the worst of it, m/s. */
  function shove(ox: number, oz: number, oyaw: number): number {
    let worst = 0;
    let any = false;
    const flight = air > 0;
    for (let i = 0; i < 6; i++) {
      let more = false;
      for (const b of BODIES) {
        if (b.his && state !== "ride") continue;
        const fx = Math.sin(yaw);
        const fz = Math.cos(yaw);
        const up = b.his ? 0.55 : 0;
        const s = b.s * Math.cos(pitch) - up * Math.sin(pitch);
        // He hangs into the bend, and so does what is up there with him.
        const side = b.his ? 0.4 * Math.sin(lean) : 0;
        const lift = clamp(b.s / HALF, -1, 1);
        const yb = mix(Math.max(y[0], rut[0].on ? rut[0].h : -1e9), Math.max(y[1], rut[1].on ? rut[1].h : -1e9), (1 - lift) / 2);
        if (!struck(p[0] + fx * s - fz * side, yb, p[2] + fz * s + fx * side, b)) continue;
        const flat = Math.hypot(hit.n[0], hit.n[2]);
        if (hit.n[1] > 0.75) {
          // Its belly on an edge: it slides over.
          const by = Math.min(0.06, hit.depth);
          for (const e of ENDS) {
            y[e] += by;
            if (vy[e] < 0) vy[e] *= 0.4;
          }
          more = any = true;
          continue;
        }
        if (hit.n[1] < -0.75 || flat < 0.2) {
          // A ceiling. In the air it is pushed down again; on the ground it is as good as a wall.
          if (flight) {
            const by = Math.min(0.08, hit.depth + 1e-4);
            for (const e of ENDS) {
              y[e] -= by;
              if (vy[e] > 0) vy[e] = 0;
            }
          } else {
            worst = Math.max(worst, Math.hypot(v[0], v[2]));
            p[0] = ox;
            p[2] = oz;
            yaw = oyaw;
            v[0] *= -0.1;
            v[2] *= -0.1;
          }
          more = any = true;
          continue;
        }
        const nx = hit.n[0] / flat;
        const nz = hit.n[2] / flat;
        const a = Math.min(0.25, (hit.depth + 1e-4) / Math.max(0.4, flat));
        // At its nose a push turns it, at its middle it only moves it.
        const g = s * (fz * nx - fx * nz);
        const l = a / (1 + (g * g) / FEEL.turn);
        p[0] += nx * l;
        p[2] += nz * l;
        yaw += (g / FEEL.turn) * l;
        const into = v[0] * nx + v[2] * nz;
        if (into < 0) {
          worst = Math.max(worst, -into * flat);
          other?.knock(-nx, -nz, -into);
          const tx = v[0] - nx * into;
          const tz = v[2] - nz * into;
          const t = Math.hypot(tx, tz);
          // Along it: a little is lost. Straight at it: a little comes back.
          const rub = t > 1e-6 ? Math.max(0, 1 - (0.22 * -into) / t) : 0;
          const back = -into > 1.2 ? -into * 0.14 : 0;
          v[0] = tx * rub + nx * back;
          v[2] = tz * rub + nz * back;
        }
        if (Math.abs(hit.n[1]) < 0.6) {
          wall = 0;
          wallX = nx;
          wallZ = nz;
        }
        more = any = true;
      }
      if (!more) return worst;
    }
    // Too tight for it here: back to where it was a moment ago, if that was better.
    if (any) {
      const deep = depth();
      const x = p[0];
      const z = p[2];
      const w = yaw;
      p[0] = ox;
      p[2] = oz;
      yaw = oyaw;
      if (deep > 0.02 && depth() <= deep) {
        worst = Math.max(worst, Math.hypot(v[0], v[2]) * 0.7);
        v[0] = v[2] = 0;
      } else {
        p[0] = x;
        p[2] = z;
        yaw = w;
      }
    }
    return worst;
  }
  function depth(): number {
    let deep = 0;
    const fx = Math.sin(yaw);
    const fz = Math.cos(yaw);
    for (const b of BODIES) {
      if (b.his && state !== "ride") continue;
      const s = b.s * Math.cos(pitch);
      const yb = mix(y[0], y[1], (1 - clamp(b.s / HALF, -1, 1)) / 2);
      if (struck(p[0] + fx * s, yb, p[2] + fz * s, b)) deep = Math.max(deep, hit.depth);
    }
    return deep;
  }

  /** Ground too steep to drive up is a wall as well. True when it is in the way. */
  const slope: V3 = [0, 1, 0];
  function bank(dt: number): void {
    const fx = Math.sin(yaw);
    const fz = Math.cos(yaw);
    for (const e of [0.75, -0.75]) {
      const x = p[0] + fx * e;
      const z = p[2] + fz * e;
      const h = mesh.ground(x, z);
      const at = e > 0 ? 0 : 1;
      if (h < y[at] - 0.35) continue;
      const q = 0.3;
      slope[0] = (mesh.ground(x + q, z) - mesh.ground(x - q, z)) / (2 * q);
      slope[2] = (mesh.ground(x, z + q) - mesh.ground(x, z - q)) / (2 * q);
      const steep = Math.hypot(slope[0], slope[2]);
      if (steep < 0.75) continue;
      const nx = -slope[0] / steep;
      const nz = -slope[2] / steep;
      const into = v[0] * nx + v[2] * nz;
      if (into >= 0) continue;
      const k = smooth(0.75, 1.25, steep);
      v[0] -= nx * into * k * Math.min(1, 22 * dt);
      v[2] -= nz * into * k * Math.min(1, 22 * dt);
      const g = e * (fz * nx - fx * nz);
      yaw += (g / FEEL.turn) * -into * k * dt * 0.5;
      if (k > 0.6) wall = 0;
    }
  }

  // ---------------------------------------------------------------- with somebody on it

  function ride(h: MopedHands, dt: number): void {
    const on: Going = GOING[going];
    gas = ease(gas, h.gas, h.gas > gas ? FEEL.gas : 16, dt);
    if (h.gas === 0 && gas < 0.02) gas = 0;
    const hard = h.hard;
    const pressed = hard && !wasHard;
    wasHard = hard;
    hopWait = Math.max(0, hopWait - dt);

    // ---------- under the wheels ----------
    let fx = Math.sin(yaw);
    let fz = Math.cos(yaw);
    let u = v[0] * fx + v[2] * fz;
    feel(fx, fz, SAG + 0.02);
    const push: [number, number] = [0, 0];
    let along = 0;
    let blow = 0;
    let hardest = 0;
    let bounce = 0;
    edges = Math.max(0, edges - 0.5 * dt);
    const steepness = Math.max(smooth(0.32, 0.46, grade), smooth(0.3, 0.42, edges));
    for (const i of ENDS) {
      const r = rut[i];
      const x = r.on ? r.h - y[i] + SAG : -1;
      if (x <= 0) {
        r.on = false;
        load[i] = 0;
        continue;
      }
      const rate = clamp(r.slope, -2, 2) * u;
      if (load[i] === 0) {
        const n = (rate - vy[i]) / Math.sqrt(1 + r.slope * r.slope);
        hardest = Math.max(hardest, n);
        if (r.hold & FACE.bounce && n > 1.5) bounce = Math.max(bounce, clamp(n * 0.72, 3.4, 6.2));
      }
      const f = clamp(FEEL.spring * x + FEEL.damp * clamp(rate - vy[i], -3, 3), 0, FEEL.most);
      push[i] = f;
      load[i] = Math.min(1.6, f / G);
      // What pushes up along a slope pushes back as well; one edge a good deal less, or every kerb would be a wall at walking pace.
      const s = r.slope > 0.4 ? 0.4 + (Math.min(r.slope, 2.5) - 0.4) * mix(0.1, 1.5, steepness) : Math.max(r.slope, -1.2);
      along -= 0.5 * f * s;
      if (i === 0 && r.slope > 0.5) {
        const up = smooth(0.3, 0.42, edges);
        edges += Math.max(0, Math.min(2.5, r.slope) * u * dt);
        // The third step in a row: stairs are for coming down.
        if (up > 0 && u > 0) blow = Math.max(blow, up);
      }
    }
    const both = rut[0].on && rut[1].on;
    const any = rut[0].on || rut[1].on;
    if (both) grade = ease(grade, (rut[0].h - rut[1].h) / (2 * HALF * Math.max(0.55, Math.cos(pitch))), 9, dt);
    else if (!any) grade = ease(grade, 0, 2, dt);
    if (rut[1].on) going = rut[1].on2;
    else if (rut[0].on) going = rut[0].on2;

    // ---------- the sea ----------
    let deep = 0;
    if (p[1] < 6) {
      const w = world.water(p[0] + fx * 0.4, p[2] + fz * 0.4);
      if (Number.isFinite(w)) deep = Math.max(0, w - Math.min(y[0], y[1]));
    }
    wet = deep;
    if (deep > RIDE.gone) {
      say("gone", { hard: deep });
      state = "down";
      still = true;
      return;
    }
    if (deep > RIDE.cough && !drowned && any) {
      drowned = true;
      dries = 0;
      say("cough");
    }
    if (drowned) {
      dries = deep < 0.12 ? dries + dt : 0;
      if (dries > 0.7) {
        drowned = false;
        say("start");
      }
    }

    // ---------- the engine, the brakes ----------
    const drag = FEEL.air * u * Math.abs(u) + (u > 16 ? 0.9 * (u - 16) : 0);
    let drive = 0;
    let rub = 0;
    if (h.brake > 0.25 && h.gas === 0 && !hard && Math.abs(u) < 0.4) backs += dt;
    else if (h.brake < 0.2 || hard) backs = 0;
    const reverses = backs > 0.12;
    const wants = hard ? 1 : reverses ? 0 : h.brake;
    brake = ease(brake, wants, wants > brake ? 16 : 22, dt);
    if (wants === 0 && brake < 0.02) brake = 0;
    const holds = rut[1].on ? 1 : 0;
    if (reverses) {
      drive = any ? clamp((-RIDE.back - u) * 7, -3.2, 3.2) + G * grade * (any ? 1 : 0) : 0;
      if (grade > 0.5) drive = 0;
    } else if (h.gas > 0 && drowned) {
      // His own legs: out of it he gets it anywhere, further in no deeper than his belt.
      const dares = grade < 0.01 ? 1 - smooth(0.42, 0.7, deep) : 1;
      drive = any ? dares * clamp((RIDE.back - u) * 5, -2, 2.6) + G * Math.max(0, Math.min(0.2, grade)) : 0;
    } else if (gas > 0) {
      const top = topAt(grade) * mix(on.top, 1, clamp(-grade * 3, 0, 1)) * mix(0.3, 1, gas);
      const pull = mix(RIDE.pull, RIDE.pullTop, clamp(u / RIDE.top, 0, 1)) * Math.min(1, on.grip + 0.15);
      drive = holds * gas * clamp(G * clamp(grade, 0, 0.5) + (top - u) * 2.6 + Math.max(0, drag), 0, pull + G * clamp(grade, 0, 0.4) * 0.6);
      // Ground that takes hold of it: faster than it can go there it does not stay.
      if (u > top + 0.3 && on.drag > 0) rub += on.drag * (u - top) * 0.8;
    }
    if (!reverses && h.gas < 0.02) {
      rub += RIDE.hold + on.drag;
      // When it only rolls, his feet are on the ground, and it stays where he stops.
      if (Math.abs(u) < 1.3 && !(drowned && h.gas > 0)) rub += 6.5;
    } else if (!reverses && u < -0.1) rub += 6;
    rub += brake * (hard ? RIDE.hard : RIDE.brake) * on.grip * (0.35 + 0.65 * Math.min(1, load[0])) + deep * (0.5 + 2.4 * Math.abs(u));
    if (!any) {
      rub = 0;
      drive = 0;
    }

    // ---------- the handlebars ----------
    const fast = Math.abs(u);
    // A little more than the tyres hold is not to be had, and a little less when they are busy braking.
    const held = RIDE.bend * on.side;
    const least = Math.min(RIDE.tight, held / Math.max(0.01, u * u));
    const want = h.steer * least;
    const k = mix(FEEL.quick, FEEL.slow, smooth(2, 11, fast)) * (bend * want < 0 || Math.abs(want) < Math.abs(bend) ? 1.25 : 1);
    {
      // There without a start and without a stop one could feel.
      const e = Math.exp(-k * dt);
      const d = bend - want;
      const c = bendV + k * d;
      bend = want + (d + c * dt) * e;
      bendV = (bendV - c * k * dt) * e;
    }
    const grips = clamp(load[0], 0, 1);
    let turn = -u * bend * (any ? 0.35 + 0.65 * grips : 0);
    if (!any) turn = -h.steer * 0.55;
    // Against a wall, or in a corner: he lifts it round.
    if (wall < 0.25 && fast < 1.2 && Math.abs(h.steer) > 0.1) turn -= h.steer * 1.5 * (reverses ? -1 : 1) * (h.gas > 0 || h.brake > 0 ? 1 : 0);
    // The tail comes round when the wheel is locked in a bend.
    const across = Math.abs(u * u * bend);
    // So far and no further: he can hold it, whoever he is.
    const locks = any ? smooth(0.45, 0.95, brake) * smooth(2.4, 5.5, across) * smooth(2, 4.5, fast) * (1 - smooth(0.32, 0.62, Math.abs(slip))) : 0;
    turn *= 1 + 0.35 * locks;
    turn = clamp(turn, -3.6, 3.6);

    // ---------- the way ----------
    // It turns about its back wheel: that one only ever goes where its nose points.
    if (any && !reverses) {
      p[0] -= fx * HALF;
      p[2] -= fz * HALF;
    }
    yaw += turn * dt;
    const x1 = Math.sin(yaw);
    const z1 = Math.cos(yaw);
    if (any && !reverses) {
      p[0] += x1 * HALF;
      p[2] += z1 * HALF;
    }
    fx = x1;
    fz = z1;
    u = v[0] * fx + v[2] * fz;
    // To its right.
    let w = -v[0] * fz + v[2] * fx;
    u += (drive + along - (any ? drag : drag * 0.5)) * dt;
    u -= Math.sign(u) * Math.min(Math.abs(u), rub * dt);
    if (blow > 0) {
      u *= Math.exp(-32 * blow * dt);
      if (fast > 2 && said > 0.16) {
        said = 0;
        shock = Math.max(shock, fast * 0.5);
        say("bump", { hard: fast * 0.5 });
      }
    }
    if (any) {
      const tyres = 12.6 * on.side * Math.min(1.25, (load[0] + load[1]) / 2) * (1 - 0.6 * locks);
      const by = Math.min(Math.abs(w), tyres * dt);
      w -= Math.sign(w) * by;
      // What is thrown away sideways is not lost for the way ahead, if there is any.
      if (u > 2) u += by * Math.abs(w) / Math.max(4, u) * 0.6;
    }
    if (any && fast < 0.05 && Math.abs(w) < 0.02 && drive === 0) w = 0;
    slip = ease(slip, any && fast > 1.5 ? Math.atan2(w, Math.max(1, Math.abs(u))) : 0, 18, dt);
    v[0] = u * fx - w * fz;
    v[2] = u * fz + w * fx;
    // It is said once for each time it slides, not for every stone on the way.
    const slides = any && (Math.abs(w) > (skids > 0 ? 0.5 : 1.1) || (brake > (skids > 0 ? 0.6 : 0.9) && fast > (skids > 0 ? 2.5 : 6)));
    if (slides) {
      if (skids <= 0 && slid > 0.6) say("skid", { hard: Math.max(Math.abs(w), fast * 0.15) });
      skids += dt;
      slid = 0;
    } else {
      skids = 0;
      slid += dt;
    }

    // ---------- up and down ----------
    const ahead = clamp(drive + (any ? -Math.sign(u) * rub : 0), -9, 6) * 0.3;
    const sags = [ahead, -ahead];
    for (const i of ENDS) vy[i] += (push[i] - G + (any ? sags[i] * Math.min(1, load[i]) : 0)) * dt;
    if (pressed && both && fast < FEEL.hop && hopWait <= 0 && !drowned) {
      vy[0] = Math.max(vy[0], 0) + FEEL.hopUp;
      vy[1] = Math.max(vy[1], 0) + FEEL.hopUp * 0.86;
      hopWait = 0.45;
      hopped = true;
      say("hop");
    }
    if (bounce > 0) {
      vy[0] = Math.max(vy[0], bounce);
      vy[1] = Math.max(vy[1], bounce);
    }
    if (!any) {
      // In the air he keeps its nose along its way; gas lifts it, the brake lets it down.
      const way = Math.atan2(v[1], Math.max(2.5, Math.abs(u)));
      const goal = clamp(way * 0.62, -0.55, 0.45) + 0.12 * gas - 0.34 * Math.max(brake, h.brake);
      const rate = (vy[0] - vy[1]) / (2 * HALF);
      const by = ((goal - pitch) * FEEL.level - rate * FEEL.calm) * HALF * dt;
      vy[0] += by;
      vy[1] -= by;
    }
    for (const i of ENDS) {
      y[i] += vy[i] * dt;
      const r = rut[i];
      if (!r.on || bounce > 0) continue;
      const over = r.h - FEEL.travel - y[i];
      if (over <= 0) continue;
      // The end of the spring.
      y[i] += over;
      const least1 = clamp(clamp(r.slope, -2, 2) * u, -12, 2.6);
      if (vy[i] < least1) {
        const j = least1 - vy[i];
        vy[i] = least1;
        const s = clamp(r.slope, -0.9, r.slope > 0.4 ? 0.4 : 0.9);
        v[0] -= fx * 0.5 * j * s;
        v[2] -= fz * 0.5 * j * s;
      }
    }
    rigid();
    level();
    if (both && u > -0.01 && u < 0.4 && pitch < -0.45 && !rut[0].on) v[0] += fx * 3 * dt;

    // ---------- on it goes ----------
    const ox = p[0];
    const oz = p[2];
    const oyaw = yaw;
    p[0] += v[0] * dt;
    p[2] += v[2] * dt;
    bank(dt);
    const before = Math.hypot(v[0], v[2]);
    wall += dt;
    said += dt;
    const struck = shove(ox, oz, oyaw);
    if (struck > 0.9) {
      shock = Math.max(shock, struck);
      if (struck > RIDE.crash && before > RIDE.crash) return crash(struck, -0.25);
      // The fork takes it: its nose goes down and its tail up.
      if (struck > 2.5 && any) {
        vy[0] -= struck * 0.12;
        vy[1] += struck * 0.26;
      }
      if (said > 0.18) {
        say(struck > 2.2 || before < struck * 1.6 ? "bump" : "scrape", { hard: struck });
        said = 0;
      }
    } else if (wall === 0 && before > 3 && said > 0.7) {
      say("scrape", { hard: Math.min(3, before * 0.16) });
      said = 0;
    }

    // Along a wall and not against it: whoever does not run straight into one is turned the way he would have turned himself.
    if (wall === 0 && any && !reverses && (h.gas > 0 || before > 1)) {
      const f0 = Math.sin(yaw);
      const f1 = Math.cos(yaw);
      const into = -(f0 * wallX + f1 * wallZ);
      if (into > 0.01 && into < 0.95) yaw += (f1 * wallX - f0 * wallZ >= 0 ? 1 : -1) * Math.min(Math.asin(into) + 0.03, (1.5 + 0.45 * before) * dt);
    }

    // ---------- off the ground, and back ----------
    if (!any) {
      if (air === 0) {
        off[0] = p[0];
        off[1] = p[1];
        off[2] = p[2];
      }
      air += dt;
    } else if (air > 0) {
      const seconds = air;
      air = 0;
      if (seconds > 0.1 || hardest > 2) {
        shock = Math.max(shock, hardest);
        if (hardest > RIDE.heavy && !(rut[0].hold & FACE.bounce) && !(rut[1].hold & FACE.bounce)) return crash(hardest, 0.12);
        if (Math.abs(pitch - Math.atan(grade)) > 1.05 && hardest > 3) return crash(hardest, 0.2);
        say("touch", { hard: hardest, seconds });
      }
      const length = Math.hypot(p[0] - off[0], p[2] - off[2]);
      if (seconds > 0.28 && length > 2.4 && !(hopped && length < 3)) say("jump", { length, height: off[1] - p[1], seconds, hard: hardest });
      hopped = false;
    }

    // ---------- how it looks ----------
    const lat = clamp(-turn * u, -14, 14);
    let tilt = Math.atan(-lat / 9.81) * -0.9;
    // To the right is a turn that takes yaw down.
    tilt = clamp(tilt + (fast < 3 ? bend * 0.12 : 0), -0.86, 0.86);
    foot = ease(foot, any && fast < 0.5 && gas < 0.05 ? 1 : 0, 9, dt);
    tilt -= 0.06 * foot;
    if (!any) tilt = lean * 0.985 + h.steer * 0.004;
    {
      const e = Math.exp(-11 * dt);
      const d = lean - tilt;
      const c = leanV + 11 * d;
      lean = tilt + (d + c * dt) * e;
      leanV = (leanV - c * 11 * dt) * e;
    }
    const bars = Math.atan(2 * HALF * bend) * (fast > 6 ? 1.6 : 1.15) + clamp(slip * 1.1, -0.45, 0.45) - 0.08 * foot;
    steer = ease(steer, clamp(any ? bars : h.steer * 0.3, -0.62, 0.62), 16, dt);
    stand = Math.max(0, stand - dt / 0.28);
    roll(u, dt, brake > 0.92 && fast > 1, any);
    const busy = h.gas > 0 && !drowned ? 1 : 0;
    const running = clamp(Math.abs(u) / 13.5, 0, 1);
    const wantRevs = drowned ? 0 : Math.max(0.13 + gas * (any ? 0.34 : 0.8), 0.13 + running * 0.87) * (any ? 1 : mix(1, 1.1, busy));
    revs = ease(revs, Math.min(1, wantRevs), wantRevs > revs ? 7 : 4.5, dt);
    shock = ease(shock, 0, 5, dt);
    if (any) shiver(u, dt, on);
    quiet = any && fast < 0.02 && gas === 0 && Math.abs(vy[0]) + Math.abs(vy[1]) < 0.02 ? quiet + dt : 0;
    if (quiet > 0.3) {
      // It stands: not almost, but quite.
      v[0] = v[2] = 0;
      if (both) {
        y[0] = ease(y[0], rut[0].h, 6, dt);
        y[1] = ease(y[1], rut[1].h, 6, dt);
        vy[0] = vy[1] = 0;
        level();
      }
    }
    still = quiet > 0.8;
    remember(both, dt);
    if (!Number.isFinite(p[0] + p[1] + p[2] + v[0] + v[1] + v[2] + yaw) || p[1] < mesh.ground(p[0], p[2]) - 4) {
      say("gone");
      state = "down";
    }
  }

  /** What stones and boards do to it: nothing when it stands. */
  function shiver(u: number, dt: number, on: Going): void {
    if (on.shiver === 0) return;
    const k = on.shiver * smooth(0.3, 5, Math.abs(u)) * 42;
    for (const i of ENDS) {
      if (!rut[i].on) continue;
      const s = (i === 0 ? HALF : -HALF);
      const x = p[0] + Math.sin(yaw) * s;
      const z = p[2] + Math.cos(yaw) * s;
      // A stone every hand's breadth, none like the last.
      const n = Math.sin(x * 31.7 + Math.sin(z * 11.3) * 2.1) + Math.sin(z * 29.1 - Math.sin(x * 13.9) * 1.7);
      vy[i] += n * k * dt * Math.min(9, Math.abs(u) + 2);
    }
  }

  function roll(u: number, dt: number, locked: boolean, any: boolean): void {
    for (const i of ENDS) {
      const want = u / WHEEL;
      if (i === 1 && locked) spin[i] = 0;
      else if (rut[i].on) spin[i] = want;
      else if (i === 1 && !any && gas > 0.1) spin[i] = ease(spin[i], (gas * RIDE.top * 1.15) / WHEEL, 3, dt);
      else spin[i] *= Math.exp(-0.5 * dt);
      rolled[i] = (rolled[i] + spin[i] * dt) % (TAU * 64);
    }
  }

  function remember(both: boolean, dt: number): void {
    if (!both || Math.abs(grade) > 0.25 || wet > 0.1 || wall < 0.5) {
      safeFor = 0;
      return;
    }
    safeFor += dt;
    if (safeFor < 0.5) return;
    safeFor = 0.2;
    for (let i = 0; i < 3; i++) safe[i] = p[i];
  }

  /** He goes over the handlebars, or is thrown off. */
  function crash(hardness: number, up: number): void {
    const s = Math.hypot(v[0], v[2]);
    falls = lean > 0.02 || (Math.abs(lean) <= 0.02 && (Math.floor(p[0] * 7 + p[2] * 3) & 1) === 0) ? 1 : -1;
    // The way his nose pointed is the way he goes.
    const go = Math.max(2.5, Math.min(7.5, hardness * 0.62));
    say("crash", { hard: hardness, v: [Math.sin(yaw) * go, 3 + 6 * Math.max(0, -up), Math.cos(yaw) * go] });
    state = "down";
    gas = brake = 0;
    air = 0;
    v[0] *= 0.35 + 0.3 * Math.min(1, 4 / Math.max(1, s));
    v[2] *= 0.35 + 0.3 * Math.min(1, 4 / Math.max(1, s));
    vy[0] = Math.min(vy[0], 0) * 0.2 + 0.6;
    vy[1] = Math.min(vy[1], 0) * 0.2 + 2.1;
    leanV = falls * 2.5;
    quiet = 0;
    still = false;
  }

  // ---------------------------------------------------------------- with nobody on it

  /** Over it goes, slides a little way, and lies there with a wheel turning. */
  function lie(dt: number): void {
    const fx = Math.sin(yaw);
    const fz = Math.cos(yaw);
    let u = v[0] * fx + v[2] * fz;
    feel(fx, fz, SAG + 0.02);
    let any = false;
    for (const i of ENDS) {
      const r = rut[i];
      const x = r.on ? r.h - y[i] + SAG : -1;
      let f = 0;
      if (x > 0) {
        any = true;
        f = clamp(FEEL.spring * x + FEEL.damp * clamp(clamp(r.slope, -1, 1) * u - vy[i], -3, 3), 0, FEEL.most);
      } else r.on = false;
      load[i] = f / G;
      vy[i] += (f - G) * dt;
      y[i] += vy[i] * dt;
      if (r.on && y[i] < r.h - FEEL.travel) {
        y[i] = r.h - FEEL.travel;
        vy[i] = Math.max(vy[i], 0);
      }
    }
    rigid();
    level();
    if (any) {
      const s = Math.hypot(v[0], v[2]);
      const l = s > 0 ? Math.max(0, s - 6.5 * dt) / s : 0;
      v[0] *= l;
      v[2] *= l;
      yaw += falls * s * 0.22 * dt;
    }
    const ox = p[0];
    const oz = p[2];
    const oy = yaw;
    p[0] += v[0] * dt;
    p[2] += v[2] * dt;
    shove(ox, oz, oy);
    leanV += (falls * 13 - leanV * 1.2) * dt;
    lean += leanV * dt;
    if (falls * lean > FLAT) {
      if (Math.abs(leanV) > 1.5) say("bump", { hard: Math.min(5, Math.abs(leanV)) });
      lean = falls * FLAT;
      leanV *= -0.22;
      if (Math.abs(leanV) < 0.35) leanV = 0;
    }
    steer = ease(steer, falls * 0.45, 5, dt);
    for (const i of ENDS) {
      spin[i] *= Math.exp(-(i === 0 ? 0.55 : 1.6) * dt);
      rolled[i] = (rolled[i] + spin[i] * dt) % (TAU * 64);
    }
    u = Math.hypot(v[0], v[2]);
    revs = ease(revs, 0, 2.6, dt);
    foot = 0;
    slip = 0;
    shock = ease(shock, 0, 5, dt);
    if (p[1] < 6) {
      const w = world.water(p[0], p[2]);
      wet = Number.isFinite(w) ? Math.max(0, w - p[1]) : 0;
      if (wet > RIDE.gone && !still) say("gone", { hard: wet });
      if (wet > RIDE.gone) still = true;
    }
    quiet = any && u < 0.02 && leanV === 0 ? quiet + dt : 0;
    if (quiet > 0.2 && Math.abs(spin[0]) < 0.05) still = true;
  }

  /** On its stand: the last of what it was doing dies away. */
  function wait(dt: number): void {
    stand = Math.min(1, stand + dt / 0.35);
    lean = ease(lean, PARKED.lean, 7, dt);
    leanV = 0;
    steer = ease(steer, PARKED.steer, 6, dt);
    revs = ease(revs, 0, 6, dt);
    gas = brake = slip = air = 0;
    foot = 1;
    shock = ease(shock, 0, 5, dt);
    v[0] = v[1] = v[2] = 0;
    for (const i of ENDS) {
      spin[i] *= Math.exp(-6 * dt);
      rolled[i] += spin[i] * dt;
      if (rut[i].on) y[i] = ease(y[i], rut[i].h, 8, dt);
      vy[i] = 0;
    }
    level();
    still = Math.abs(lean - PARKED.lean) < 1e-4 && revs < 1e-4;
  }

  function place(at: V3, facing: number): void {
    for (let i = 0; i < 3; i++) {
      p[i] = at[i];
      v[i] = 0;
    }
    yaw = facing;
    state = "stand";
    pitch = 0;
    bend = bendV = leanV = 0;
    lean = PARKED.lean;
    steer = PARKED.steer;
    gas = brake = revs = slip = grade = air = shock = wet = 0;
    stand = foot = 1;
    backs = hopWait = skids = quiet = edges = 0;
    wall = said = slid = 9;
    drowned = hopped = wasHard = false;
    rolled[0] = rolled[1] = spin[0] = spin[1] = 0;
    // The list of what is round it is made anew, so that the same ride begins the same way.
    near.look(p[0], p[1], p[2], p[0], p[1], p[2]);
    near.refresh(p);
    wheels.refresh();
    const fx = Math.sin(yaw);
    const fz = Math.cos(yaw);
    for (const i of ENDS) {
      const s = i === 0 ? HALF : -HALF;
      rut[i].on = false;
      y[i] = p[1];
      wheels.touch(p[0] + fx * s, p[1], p[2] + fz * s, fx, fz, 0.45, 0.9, rut[i]);
    }
    settle();
    if (rut[0].on && rut[1].on) grade = (rut[0].h - rut[1].h) / (2 * HALF);
    if (rut[1].on) going = rut[1].on2;
    for (let i = 0; i < 3; i++) safe[i] = p[i];
    still = true;
    note(now);
    note(was);
  }
  place([0, 0, 0], 0);

  return {
    get state() {
      return state;
    },
    p,
    v,
    get yaw() {
      return yaw;
    },
    get speed() {
      return Math.hypot(v[0], v[2]);
    },
    get still() {
      return still && state !== "ride";
    },
    safe,
    pose: now,
    place,
    mount(out) {
      tell = out;
      state = "ride";
      still = false;
      quiet = 0;
      drowned = false;
      revs = 0.5;
      say("start");
    },
    leave(out) {
      tell = out;
      if (state !== "ride") return;
      state = "stand";
      still = false;
      say("stop");
    },
    knock(nx, nz, hard) {
      if (state !== "stand" || hard < 1.4) return;
      state = "down";
      still = false;
      quiet = 0;
      // Away from what hit it: to its right, if that is where it was pushed.
      falls = nz * Math.sin(yaw) - nx * Math.cos(yaw) > 0 ? 1 : -1;
      const go = Math.min(2.5, hard * 0.4);
      v[0] = nx * go;
      v[2] = nz * go;
      leanV = falls * (1 + go);
    },
    lift() {
      if (state !== "down") return;
      state = "stand";
      still = false;
      v[0] = v[1] = v[2] = 0;
    },
    step(h, dt, out) {
      if (!(dt > 0)) return;
      tell = out;
      note(was);
      if (state === "stand") wait(dt);
      else {
        near.refresh(p);
        wheels.refresh();
        if (state === "ride") ride(h, dt);
        else lie(dt);
      }
      note(now);
    },
    look(k) {
      const q = seen;
      const a = was;
      const b = now;
      q.state = b.state;
      for (let i = 0; i < 3; i++) {
        q.p[i] = mix(a.p[i], b.p[i], k);
        q.v[i] = mix(a.v[i], b.v[i], k);
      }
      q.yaw = a.yaw + wrap(b.yaw - a.yaw) * k;
      q.pitch = mix(a.pitch, b.pitch, k);
      q.lean = mix(a.lean, b.lean, k);
      q.steer = mix(a.steer, b.steer, k);
      for (const i of ENDS) {
        q.rolled[i] = b.rolled[i] - (1 - k) * spin[i] * (1 / 120);
        q.dive[i] = mix(a.dive[i], b.dive[i], k);
      }
      q.speed = mix(a.speed, b.speed, k);
      q.revs = mix(a.revs, b.revs, k);
      q.gas = b.gas;
      q.brake = b.brake;
      q.slip = mix(a.slip, b.slip, k);
      q.air = b.air;
      q.stand = mix(a.stand, b.stand, k);
      q.foot = mix(a.foot, b.foot, k);
      q.shock = mix(a.shock, b.shock, k);
      q.on = b.on;
      q.wet = b.wet;
      // On its side it lies on its bars and its pedals, not on its middle.
      q.p[1] += 0.17 * smooth(0.8, FLAT, Math.abs(q.lean));
      points(q);
      return q;
    },
  };
}

const at: V3 = [0, 0, 0];
/** Where he sits and what he holds on to. */
function points(q: MopedPose): void {
  const { seat, grip, peg } = MACHINE;
  onIt(q, seat, q.hold.seat);
  for (const i of ENDS) {
    const s = i === 0 ? 1 : -1;
    onIt(q, onFork(q.steer, [s * grip[0], grip[1], grip[2]], at), q.hold.hands[i]);
    onIt(q, [s * peg[0], peg[1], peg[2]], q.hold.feet[i]);
  }
  if (q.foot > 0.001 && q.state === "ride") {
    // The left foot is down.
    const f = q.hold.feet[0];
    const k = smooth(0, 1, q.foot);
    const to = onIt({ ...q, lean: 0 }, [0.36, 0.0, -0.08], at);
    for (let i = 0; i < 3; i++) f[i] = mix(f[i], to[i], k);
  }
}
