/**
 * What is under a wheel.
 *
 * A wheel is round, and that is all of the trick: it rolls up on a kerb
 * instead of running into it, and it does not notice a crack between two
 * boards. So it is not asked how high the ground is under the axle, but how
 * high the axle has to be for the whole wheel to be over everything, and
 * that is worked out exactly, face by face: no feeler in front that would
 * see an edge all at once. It is reckoned as a bigger wheel than it is, which
 * is what a soft tyre does to a sharp edge.
 */
import { GOING, type Ground } from "../../content/moped";
import { ROAD } from "../../content/grading";
import { FABRICS } from "../../land/format";
import type { Near } from "../walk/near";

/** What a wheel stands on. */
export type Rut = {
  /** Something is there. */
  on: boolean;
  /** How high the lowest point of the wheel has to be, m. */
  h: number;
  /** How that changes with every metre it rolls on: the way it is pushed back, or on. */
  slope: number;
  on2: Ground;
  /** FACE flags of it. */
  hold: number;
};
export const makeRut = (): Rut => ({ on: false, h: 0, slope: 0, on2: "earth", hold: 0 });

/** The wheel as it is reckoned: how big, and how wide, m. */
const R = 0.42;
const R2 = R * R;
const WIDE = 0.07;
const LINES = [0, WIDE, -WIDE] as const;
/** Steeper than this (the normal's y) is no ground for a wheel: that is a wall. */
const FLAT = 0.62;

/** Half the asphalt, m. */
const HALF = 3.3;
const REACH = 24;
const cells = new Map<number, number[]>();
const cell = (i: number, j: number): number => (i + 512) * 1024 + j + 512;
for (let k = 1; k < ROAD.length; k++) {
  const [ax, az] = ROAD[k - 1];
  const [bx, bz] = ROAD[k];
  for (let i = Math.floor((Math.min(ax, bx) - 16) / REACH); i <= Math.floor((Math.max(ax, bx) + 16) / REACH); i++)
    for (let j = Math.floor((Math.min(az, bz) - 16) / REACH); j <= Math.floor((Math.max(az, bz) + 16) / REACH); j++) {
      const at = cells.get(cell(i, j));
      if (at) at.push(k);
      else cells.set(cell(i, j), [k]);
    }
}
/** How far it is to the middle of the mountain road, m: 99 where that is nowhere near. */
function fromRoad(x: number, z: number): number {
  const list = cells.get(cell(Math.floor(x / REACH), Math.floor(z / REACH)));
  let best = 99;
  if (!list) return best;
  for (const k of list) {
    const [ax, az] = ROAD[k - 1];
    const lx = ROAD[k][0] - ax;
    const lz = ROAD[k][1] - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * lx + (z - az) * lz) / (lx * lx + lz * lz)));
    best = Math.min(best, Math.hypot(x - ax - lx * t, z - az - lz * t));
  }
  return best;
}

export function createWheels(near: Near) {
  const { mesh } = near;
  const { v, n, kind } = mesh;
  let seen = -1;
  let many = 0;
  let ids = new Int32Array(256);
  let box = new Float32Array(256 * 6);

  /** The faces round here that one can roll on, whenever the list of all faces is another one. */
  function refresh(): void {
    if (near.round === seen) return;
    seen = near.round;
    many = 0;
    const all = near.ids;
    if (ids.length < all.n) {
      ids = new Int32Array(all.a.length);
      box = new Float32Array(all.a.length * 6);
    }
    for (let i = 0; i < all.n; i++) {
      const t = all.a[i];
      if (Math.abs(n[t * 4 + 1]) < FLAT) continue;
      const q = t * 9;
      const b = many * 6;
      for (let k = 0; k < 3; k++) {
        const l = v[q + k];
        const m = v[q + 3 + k];
        const r = v[q + 6 + k];
        box[b + k] = Math.min(l, m, r);
        box[b + 3 + k] = Math.max(l, m, r);
      }
      ids[many++] = t;
    }
  }

  /**
   * The wheel over x, z, rolling along (fx, fz), its lowest point at y now.
   * Something more than `up` over that is not under it, and more than `down`
   * below it is out of its reach. The ground itself counts from however high up.
   */
  function touch(x: number, y: number, z: number, fx: number, fz: number, up: number, down: number, out: Rut): boolean {
    let best = y - down;
    let hit = -1;
    let at = 0;
    const ex = R * Math.abs(fx) + WIDE * Math.abs(fz);
    const ez = R * Math.abs(fz) + WIDE * Math.abs(fx);
    const hi = y + up;
    for (let i = 0; i < many; i++) {
      const b = i * 6;
      if (box[b] > x + ex || box[b + 3] < x - ex || box[b + 2] > z + ez || box[b + 5] < z - ez || box[b + 4] < best || box[b + 1] > hi) continue;
      const t = ids[i];
      const o = t * 9;
      const e = t * 4;
      const ny = n[e + 1];
      const m = -(n[e] * fx + n[e + 2] * fz) / ny;
      // Along the wheel, and across it.
      const sa = (v[o] - x) * fx + (v[o + 2] - z) * fz;
      const sb = (v[o + 3] - x) * fx + (v[o + 5] - z) * fz;
      const sc = (v[o + 6] - x) * fx + (v[o + 8] - z) * fz;
      const qa = (v[o] - x) * fz - (v[o + 2] - z) * fx;
      const qb = (v[o + 3] - x) * fz - (v[o + 5] - z) * fx;
      const qc = (v[o + 6] - x) * fz - (v[o + 8] - z) * fx;
      for (const q of LINES) {
        let s0 = Infinity;
        let s1 = -Infinity;
        for (let k = 0; k < 3; k++) {
          const p0 = k === 0 ? qa : k === 1 ? qb : qc;
          const p1 = k === 0 ? qb : k === 1 ? qc : qa;
          if (p0 > q === p1 > q) continue;
          const a = k === 0 ? sa : k === 1 ? sb : sc;
          const c = k === 0 ? sb : k === 1 ? sc : sa;
          const s = a + ((c - a) * (q - p0)) / (p1 - p0);
          if (s < s0) s0 = s;
          if (s > s1) s1 = s;
        }
        if (s0 > R || s1 < -R || s0 > s1) continue;
        const h0 = (n[e + 3] - n[e] * (x + q * fz) - n[e + 2] * (z - q * fx)) / ny;
        // Where a wheel touches a slope, or as near to that as the face goes.
        let s = (R * m) / Math.sqrt(1 + m * m);
        s = Math.min(Math.max(s, s0, -0.97 * R), s1, 0.97 * R);
        const h = h0 + m * s;
        if (h > hi) continue;
        const low = h - R + Math.sqrt(R2 - s * s);
        if (low <= best) continue;
        best = low;
        hit = t;
        at = s;
      }
    }
    const g = mesh.ground(x, z);
    if (g >= best - 0.002) {
      out.on = true;
      out.h = g;
      out.slope = (mesh.ground(x + fx * 0.25, z + fz * 0.25) - mesh.ground(x - fx * 0.25, z - fz * 0.25)) * 2;
      out.on2 = fromRoad(x, z) < HALF ? "road" : (mesh.under(x, z) as Ground);
      out.hold = 0;
      return true;
    }
    out.on = hit >= 0;
    if (hit < 0) return false;
    out.h = best;
    out.slope = at / Math.sqrt(R2 - at * at);
    const f = FABRICS[kind[hit] & 15] ?? "stone";
    out.on2 = f in GOING ? f : "stone";
    out.hold = kind[hit] & 0xf0;
    return true;
  }

  return { refresh, touch };
}
