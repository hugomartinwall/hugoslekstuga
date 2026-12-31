/**
 * The water's surface as a place to stand: its slope, its own speed, and
 * which sheets of it lie above and below a point.
 */
import { makeWater, type Sea, type Water } from "../sea/sea";
import type { V3 } from "../types";

export const dot = (a: V3, b: V3): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
export const len = (a: V3): number => Math.hypot(a[0], a[1], a[2]);
export function cross(a: V3, b: V3, out: V3): V3 {
  const x = a[1] * b[2] - a[2] * b[1];
  const y = a[2] * b[0] - a[0] * b[2];
  const z = a[0] * b[1] - a[1] * b[0];
  out[0] = x;
  out[1] = y;
  out[2] = z;
  return out;
}
export function norm(a: V3): V3 {
  const l = Math.hypot(a[0], a[1], a[2]);
  if (l > 1e-9) {
    a[0] /= l;
    a[1] /= l;
    a[2] /= l;
  } else {
    a[0] = 0;
    a[1] = 1;
    a[2] = 0;
  }
  return a;
}

/** The surface at one bit of water. */
export type Ground = {
  w: Water;
  p: V3;
  /** Out of the water. Down, on the inside of a falling lip. */
  n: V3;
  /** How the surface moves in the world per metre at rest, along the wave's way and along its crest. */
  tn: V3;
  te: V3;
  /** How fast this bit of water is going, m/s. */
  vel: V3;
};

export function makeGround(): Ground {
  return { w: makeWater(), p: [0, 0, 0], n: [0, 1, 0], tn: [0, 0, -1], te: [1, 0, 0], vel: [0, 0, 0] };
}

const q1 = makeWater();
const q2 = makeWater();
const q3 = makeWater();
const VEL_DT = 1 / 240;

export function groundAt(sea: Sea, a: number, b: number, t: number, out: Ground): Ground {
  const w = sea.at(a, b, t, out.w);
  const { nx, nz } = w;
  // Fine steps where the lip is, or its fold would be stepped over.
  const eps = Math.min(0.25, Math.max(0.012, w.W * 0.012));
  const s = sea.at(a + nx * eps, b + nz * eps, t, q1);
  const e = sea.at(a - nz * 0.5, b + nx * 0.5, t, q2);
  const v = sea.at(a, b, t + VEL_DT, q3);
  out.p[0] = w.x;
  out.p[1] = w.y;
  out.p[2] = w.z;
  // A neighbour can belong to the next wave of the train (its other side): the surface is flat there.
  if (s.k === w.k) {
    out.tn[0] = (s.x - w.x) / eps;
    out.tn[1] = (s.y - w.y) / eps;
    out.tn[2] = (s.z - w.z) / eps;
  } else {
    out.tn[0] = nx;
    out.tn[1] = 0;
    out.tn[2] = nz;
  }
  if (e.k === w.k) {
    out.te[0] = (e.x - w.x) * 2;
    out.te[1] = (e.y - w.y) * 2;
    out.te[2] = (e.z - w.z) * 2;
  } else {
    out.te[0] = -nz;
    out.te[1] = 0;
    out.te[2] = nx;
  }
  if (v.k === w.k) {
    out.vel[0] = (v.x - w.x) / VEL_DT;
    out.vel[1] = (v.y - w.y) / VEL_DT;
    out.vel[2] = (v.z - w.z) / VEL_DT;
  } else {
    out.vel[0] = out.vel[1] = out.vel[2] = 0;
  }
  norm(cross(out.te, out.tn, out.n));
  return out;
}

/** One sheet of water crossing the column over (x, z). */
export type Sheet = { a: number; b: number; y: number; sigma: number };

const c1 = makeWater();
const STEPS = 44;

/**
 * Every sheet of water over the point (x, z), from the lowest up. One in
 * open water; three where a lip hangs over a face.
 *
 * Water moves mostly along the wave's own way, so the search walks the
 * line of resting places through (x, z) that way and looks for the ones
 * that have been carried to it.
 */
export function sheetsAt(sea: Sea, x: number, z: number, t: number, out: Sheet[]): Sheet[] {
  out.length = 0;
  const w = sea.state(x, z, t, c1);
  const { nx, nz } = w;
  const reach = w.H * 1.7 + 1.2;
  let pr = -reach;
  let pg = 0;
  const probe = (r: number): number => {
    const q = sea.at(x - nx * r, z - nz * r, t, c1);
    return (q.x - x) * nx + (q.z - z) * nz;
  };
  for (let i = 0; i <= STEPS; i++) {
    const r = -reach * 0.55 + ((reach * 1.55) * i) / STEPS;
    const g = probe(r);
    if (i > 0 && g * pg <= 0 && g !== pg) {
      // Regula falsi, a few times: the board needs centimetres.
      let r0 = pr;
      let g0 = pg;
      let r1 = r;
      let g1 = g;
      let rm = r;
      for (let k = 0; k < 7; k++) {
        rm = k % 3 === 2 ? (r0 + r1) / 2 : r0 - (g0 * (r1 - r0)) / (g1 - g0);
        const gm = probe(rm);
        if (Math.abs(gm) < 0.004) break;
        if (gm * g0 <= 0) {
          r1 = rm;
          g1 = gm;
        } else {
          r0 = rm;
          g0 = gm;
        }
      }
      let a = x - nx * rm;
      let b = z - nz * rm;
      // What is left sideways (the cross seas) in one correction.
      let q = sea.at(a, b, t, c1);
      const sx = (q.x - x) * -nz + (q.z - z) * nx;
      a += nz * sx;
      b -= nx * sx;
      q = sea.at(a, b, t, c1);
      // A jump between two waves is not a crossing.
      if (Math.abs(q.x - x) + Math.abs(q.z - z) < 0.6) out.push({ a, b, y: q.y, sigma: q.sigma });
    }
    pr = r;
    pg = g;
  }
  if (out.length === 0) {
    const q = sea.at(x, z, t, c1);
    out.push({ a: x, b: z, y: q.y, sigma: q.sigma });
  }
  out.sort((m, n) => m.y - n.y);
  return out;
}

const topSheets: Sheet[] = [];
/** The highest water over (x, z): what a boat or a gull sees. */
export function topAt(sea: Sea, x: number, z: number, t: number): number {
  const s = sheetsAt(sea, x, z, t, topSheets);
  return s[s.length - 1].y;
}
