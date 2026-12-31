/**
 * Somebody who can drive. He is given a way to go and has the same hands as
 * everybody: he looks some metres ahead, turns towards that, and slows down
 * before a bend for as much as it needs. By him it is known that the
 * mountain road can be driven, and how quickly.
 */
import { RIDE } from "../../content/moped";
import { ROAD } from "../../content/grading";
import type { Moped, MopedHands } from "./moped";

export type Way = readonly (readonly [x: number, z: number])[];

export type Driver = {
  /** How far along he has got, m, and how long the way is. */
  readonly at: number;
  readonly long: number;
  readonly done: boolean;
  /** How far he is beside the way he meant to go, m. */
  readonly off: number;
  hands(m: Moped, dt: number): MopedHands;
};

export type DriverHow = {
  /** How much of what the tyres hold he uses in a bend, 0..1, and how hard he brakes for it, m/s2. */
  bold?: number;
  brake?: number;
  /** Never faster than this, m/s. */
  top?: number;
  /** How far to the side of the way he may go to make a bend wider, m. */
  wide?: number;
  /** And how far to the right of it he keeps, m. */
  right?: number;
};

const STEP = 1.5;

/** The way as a row of points at even distances, its corners rounded, and within `wide` as straight as it goes. */
export function lay(way: Way, wide: number, right = 0): { x: Float64Array; z: Float64Array; n: number } {
  const xs: number[] = [];
  const zs: number[] = [];
  let left = 0;
  for (let i = 1; i < way.length; i++) {
    const p0 = way[Math.max(0, i - 2)];
    const p1 = way[i - 1];
    const p2 = way[i];
    const p3 = way[Math.min(way.length - 1, i + 1)];
    const l = Math.hypot(p2[0] - p1[0], p2[1] - p1[1]);
    let s = left;
    for (; s < l; s += STEP) {
      const t = s / l;
      const f = (a: number, b: number, c: number, d: number): number => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
      xs.push(f(p0[0], p1[0], p2[0], p3[0]));
      zs.push(f(p0[1], p1[1], p2[1], p3[1]));
    }
    left = s - l;
  }
  const end = way[way.length - 1];
  xs.push(end[0]);
  zs.push(end[1]);
  const n = xs.length;
  const x = Float64Array.from(xs);
  const z = Float64Array.from(zs);
  if (right !== 0)
    for (let i = 0; i < n; i++) {
      const a = Math.max(0, i - 1);
      const b = Math.min(n - 1, i + 1);
      const dx = xs[b] - xs[a];
      const dz = zs[b] - zs[a];
      const l = Math.hypot(dx, dz) || 1;
      x[i] -= (dz / l) * right;
      z[i] += (dx / l) * right;
    }
  if (wide > 0) {
    const cx = Float64Array.from(x);
    const cz = Float64Array.from(z);
    // A string that is pulled tight between two kerbs, near enough: every point goes to where the way through it bends least.
    for (let round = 0; round < 400; round++)
      for (let i = 2; i < n - 2; i++) {
        const mx = (-x[i - 2] + 4 * x[i - 1] + 4 * x[i + 1] - x[i + 2]) / 6;
        const mz = (-z[i - 2] + 4 * z[i - 1] + 4 * z[i + 1] - z[i + 2]) / 6;
        let nx = x[i] + (mx - x[i]) * 0.7;
        let nz = z[i] + (mz - z[i]) * 0.7;
        const d = Math.hypot(nx - cx[i], nz - cz[i]);
        if (d > wide) {
          nx = cx[i] + ((nx - cx[i]) * wide) / d;
          nz = cz[i] + ((nz - cz[i]) * wide) / d;
        }
        x[i] = nx;
        z[i] = nz;
      }
  }
  return { x, z, n };
}

export function createDriver(way: Way, how: DriverHow = {}): Driver {
  const { bold = 0.82, brake = 5.2, top = 99, wide = 0, right = 0 } = how;
  const { x, z, n } = lay(way, wide, right);
  /** How fast he may be at each point. */
  const pace = new Float64Array(n).fill(top);
  for (let i = 3; i < n - 3; i++) {
    const ax = x[i] - x[i - 3];
    const az = z[i] - z[i - 3];
    const bx = x[i + 3] - x[i];
    const bz = z[i + 3] - z[i];
    const la = Math.hypot(ax, az) || 1;
    const lb = Math.hypot(bx, bz) || 1;
    const turn = Math.abs(Math.atan2(ax * bz - az * bx, ax * bx + az * bz)) / ((la + lb) / 2);
    pace[i] = Math.min(top, Math.max(2, Math.sqrt((RIDE.bend * bold) / Math.max(1e-4, turn))));
  }
  for (let i = n - 2; i >= 0; i--) pace[i] = Math.min(pace[i], Math.sqrt(pace[i + 1] ** 2 + 2 * brake * STEP));
  const hands: MopedHands = { steer: 0, gas: 0, brake: 0, hard: false };
  let at = 0;
  let off = 0;
  let stuck = 0;
  let backs = 0;
  /** Something stands there: so far beside his way he tries it, m, each time to the other side and further. */
  let dodge = 0;
  let tries = 0;
  return {
    get at() {
      return at * STEP;
    },
    long: (n - 1) * STEP,
    get done() {
      return at >= n - 3;
    },
    get off() {
      return off;
    },
    hands(m, dt) {
      const [px, , pz] = m.p;
      let best = Infinity;
      for (let i = at; i < Math.min(n, at + 14); i++) {
        const d = Math.hypot(x[i] - px, z[i] - pz);
        if (d < best) {
          best = d;
          at = i;
        }
      }
      off = best;
      const u = m.speed;
      const far = 1.9 + 0.42 * u + best * 0.5;
      const to = Math.min(n - 1, at + Math.max(1, Math.round(far / STEP)));
      let dx = x[to] - px;
      let dz = z[to] - pz;
      if (dodge !== 0) {
        const l = Math.hypot(dx, dz) || 1;
        [dx, dz] = [dx - (dz / l) * dodge, dz + (dx / l) * dodge];
        if (u > 2) dodge -= Math.sign(dodge) * Math.min(Math.abs(dodge), 0.35 * u * dt);
        if (dodge === 0) tries = 0;
      }
      const d = Math.max(0.5, Math.hypot(dx, dz));
      const s = Math.sin(m.yaw);
      const c = Math.cos(m.yaw);
      // To his right is more.
      const side = (-dx * c + dz * s) / d;
      const ahead = (dx * s + dz * c) / d;
      const bend = (2 * side) / d;
      const most = Math.min(RIDE.tight, RIDE.bend / Math.max(0.1, u * u));
      hands.steer = ahead < -0.2 ? Math.sign(side || 1) : Math.max(-1, Math.min(1, bend / most));
      // Where he will be when the brake has begun to bite.
      const want = Math.min(pace[Math.min(n - 1, at + 1 + Math.round((u * 0.12) / STEP))], ahead < 0.3 ? 3 : 99);
      hands.gas = u < want ? Math.min(1, 0.35 + (want - u) * 0.8) : 0;
      hands.brake = u > want + 0.3 ? Math.min(1, (u - want) * 0.7) : 0;
      hands.hard = false;
      // Against something: back a little, and round it.
      stuck = u < 0.25 && m.state === "ride" ? stuck + dt : 0;
      if (stuck > 1) {
        backs = 1.3;
        stuck = 0;
        tries++;
        dodge = (tries % 2 ? 1 : -1) * Math.min(4.5, 1.1 + 0.6 * tries);
      }
      if (backs > 0) {
        backs -= dt;
        hands.gas = 0;
        hands.brake = 1;
        hands.steer = -Math.sign(side || 1);
      }
      return hands;
    },
  };
}

/** The mountain road, from the town up; or, the other way, from the radio station down. */
export const UP_THE_ROAD: Way = ROAD.map(([x, z]) => [x, z] as const);
export const DOWN_THE_ROAD: Way = [...UP_THE_ROAD].reverse();
