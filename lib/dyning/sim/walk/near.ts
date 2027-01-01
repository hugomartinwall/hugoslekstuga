/**
 * The few metres round him, and what he asks about them: what is under his
 * feet, what his body is in, which edge his hands could take, whether there
 * is room for him up there.
 *
 * The faces round him are looked up once and kept until he has left the
 * middle of them, so a step costs a walk through a short list. His body is
 * an upright capsule that begins a step's height over his feet: whatever is
 * lower than that is for the feet, which ask for the highest thing under a
 * small round of ground. So no seam between two boards and no kerb is ever
 * something to bump into.
 */
import { FABRICS, FACE, type Fabric } from "../../land/format";
import { makeIds, meshOf, nearestAbove, normalOf, type Solid } from "../../land/solid";
import type { V3 } from "../../types";

/** What he stands on. */
export type Under = {
  h: number;
  n: V3;
  /** Rise over run. */
  steep: number;
  fabric: Fabric;
  hold: number;
  /** The face: -1 the ground. */
  t: number;
};
export const makeUnder = (): Under => ({ h: 0, n: [0, 1, 0], steep: 0, fabric: "earth", hold: 0, t: -1 });

/** What his body is in: how deep, and the way out. */
export type Push = { depth: number; n: V3; fabric: Fabric; hold: number; t: number };
export const makePush = (): Push => ({ depth: 0, n: [0, 0, 0], fabric: "stone", hold: 0, t: -1 });

/** Something in front of him. */
export type Wall = { d: number; n: V3; fabric: Fabric; hold: number; t: number; y: number };
export const makeWall = (): Wall => ({ d: 0, n: [0, 0, 1], fabric: "stone", hold: 0, t: -1, y: 0 });

/** The rim of something one could get up on. */
export type Edge = {
  /** The nearest place of the rim. */
  p: V3;
  /** Which way is out from it, level, unit. */
  nx: number;
  nz: number;
  /** How far away it is along the ground. */
  d: number;
  fabric: Fabric;
  /** 2: he can stand up there, 1: only on his knees, 0: no room at all. And where. */
  room: 0 | 1 | 2;
  at: V3;
};
export const makeEdge = (): Edge => ({ p: [0, 0, 0], nx: 0, nz: 1, d: 0, fabric: "stone", room: 0, at: [0, 0, 0] });

/** The body: how thick, and where it begins over his feet. */
export const BODY = { r: 0.3, low: 0.45, foot: 0.2 } as const;

/** How far the list reaches from its middle, and how far he may be from the middle of it. */
const WIDE = 2;
const DEEP = 1.9;
const HIGH = 5.9;
const SLACK = 0.45;

/** Slopes one can still slide on, and slopes one stands on, by the normal's y. */
const SLIDES = 0.4;

export type Near = ReturnType<typeof createNear>;

export function createNear(solid: Solid) {
  const mesh = meshOf(solid);
  const { v, n, kind } = mesh;
  const ids = makeIds(512);
  /** The box round each face of the list, x0 y0 z0 x1 y1 z1: most questions are answered by these alone. */
  let box = new Float32Array(512 * 6);
  const trees = makeIds(32);
  let cx = 1e9;
  let cy = 1e9;
  let cz = 1e9;
  let turn = -1;
  /** Counts up whenever the list is another one. */
  let round = 0;
  /** The trunk he has his arms round is not in the way of them. */
  const self = { tree: -1 };

  function gather(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): void {
    mesh.gather(x0, y0, z0, x1, y1, z1, ids);
    if (box.length < ids.n * 6) box = new Float32Array(ids.a.length * 6);
    for (let i = 0; i < ids.n; i++) {
      const q = ids.a[i] * 9;
      const b = i * 6;
      for (let k = 0; k < 3; k++) {
        const l = v[q + k];
        const m = v[q + 3 + k];
        const r = v[q + 6 + k];
        box[b + k] = l < m ? (l < r ? l : r) : m < r ? m : r;
        box[b + 3 + k] = l > m ? (l > r ? l : r) : m > r ? m : r;
      }
    }
    round++;
  }

  /** Make sure the list is about this place. */
  function refresh(p: V3): boolean {
    if (Math.abs(p[0] - cx) < SLACK && Math.abs(p[2] - cz) < SLACK && Math.abs(p[1] - cy) < SLACK && turn === mesh.turn) return false;
    cx = p[0];
    cy = p[1];
    cz = p[2];
    turn = mesh.turn;
    gather(cx - WIDE, cy - DEEP, cz - WIDE, cx + WIDE, cy + HIGH, cz + WIDE);
    mesh.trunksNear(cx, cz, WIDE, trees);
    return true;
  }

  /** Make the list about this box instead, once. */
  function look(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): void {
    cx = 1e9;
    gather(x0, y0, z0, x1, y1, z1);
    mesh.trunksNear((x0 + x1) / 2, (z0 + z1) / 2, Math.hypot(x1 - x0, z1 - z0) / 2, trees);
  }

  /**
   * The highest thing within `r` of x, z that stands between y - down and
   * y + up. The ground counts from however high up: one cannot be under it.
   */
  function under(x: number, y: number, z: number, r: number, up: number, down: number, out: Under): boolean {
    let best = -Infinity;
    let hit = -2;
    let flat = 0;
    const lo = y - down;
    const hi = y + up;
    for (let i = 0; i < ids.n; i++) {
      const b = i * 6;
      if (box[b + 1] > hi || box[b + 4] < lo || box[b] > x + r || box[b + 3] < x - r || box[b + 2] > z + r || box[b + 5] < z - r) continue;
      const t = ids.a[i];
      const ny = Math.abs(n[t * 4 + 1]);
      if (ny < SLIDES) continue;
      const q = nearestAbove(v, t, x, z);
      if (q.d > r) continue;
      const o = t * 4;
      const h = (n[o + 3] - n[o] * q.x - n[o + 2] * q.z) / n[o + 1];
      if (h < lo || h > hi) continue;
      // Of two that are as high, the one that is flatter: at the foot of a roof he stands on the floor.
      if (h > best + 0.004 || (h > best - 0.004 && ny > flat)) {
        best = Math.max(best, h);
        hit = t;
        flat = ny;
      }
    }
    const g = mesh.ground(x, z);
    if (g >= lo && g >= best - 0.002) {
      out.h = g;
      normalOf(mesh.ground, x, z, out.n);
      out.steep = Math.hypot(out.n[0], out.n[2]) / out.n[1];
      out.fabric = mesh.under(x, z);
      out.hold = 0;
      out.t = -1;
      return true;
    }
    if (hit < 0) return false;
    out.h = best;
    const side = n[hit * 4 + 1] < 0 ? -1 : 1;
    out.n[0] = side * n[hit * 4];
    out.n[1] = side * n[hit * 4 + 1];
    out.n[2] = side * n[hit * 4 + 2];
    out.steep = Math.hypot(out.n[0], out.n[2]) / out.n[1];
    out.fabric = FABRICS[kind[hit] & 15] ?? "stone";
    out.hold = kind[hit] & 0xf0;
    out.t = hit;
    return true;
  }

  /** Only how high: -Infinity when there is nothing. A third of the price. */
  function height(x: number, y: number, z: number, r: number, up: number, down: number): number {
    let best = mesh.ground(x, z);
    const lo = y - down;
    const hi = y + up;
    if (best < lo) best = -Infinity;
    for (let i = 0; i < ids.n; i++) {
      const b = i * 6;
      if (box[b + 1] > hi || box[b + 4] < lo || box[b + 4] <= best || box[b] > x + r || box[b + 3] < x - r || box[b + 2] > z + r || box[b + 5] < z - r) continue;
      const t = ids.a[i];
      if (Math.abs(n[t * 4 + 1]) < SLIDES) continue;
      const q = nearestAbove(v, t, x, z);
      if (q.d > r) continue;
      const o = t * 4;
      const h = (n[o + 3] - n[o] * q.x - n[o + 2] * q.z) / n[o + 1];
      if (h >= lo && h <= hi && h > best) best = h;
    }
    return best;
  }

  /** The lowest thing over his head, m over y; Infinity when there is nothing within `most`. What is lower than `least` is not a ceiling. */
  function roof(x: number, y: number, z: number, r: number, most: number, least = 0.7): number {
    let best = y + most;
    for (let i = 0; i < ids.n; i++) {
      const b = i * 6;
      if (box[b + 1] >= best || box[b + 4] < y + least || box[b] > x + r || box[b + 3] < x - r || box[b + 2] > z + r || box[b + 5] < z - r) continue;
      const t = ids.a[i];
      if (Math.abs(n[t * 4 + 1]) < 0.3) continue;
      const q = nearestAbove(v, t, x, z);
      if (q.d > r) continue;
      const o = t * 4;
      const h = (n[o + 3] - n[o] * q.x - n[o + 2] * q.z) / n[o + 1];
      if (h > y + least && h < best) best = h;
    }
    return best >= y + most ? Infinity : best - y;
  }

  /**
   * The deepest his body is in anything: a capsule from y + low to y + tall.
   * True when it is, and then `out.n` is the way out.
   */
  function push(x: number, y: number, z: number, low: number, tall: number, r: number, out: Push): boolean {
    let y0 = y + low + r;
    let y1 = y + tall - r;
    if (y1 < y0) {
      // Lower than he is wide: a ball, and not a bigger one than there is room for.
      y0 = y1 = (y0 + y1) / 2;
      r = Math.max(0.05, (tall - low) / 2);
    }
    const lo = y0 - r;
    const hi = y1 + r;
    let best = r - 1e-6;
    let bx = 0;
    let by = 0;
    let bz = 0;
    let hit = -1;
    for (let i = 0; i < ids.n; i++) {
      const b = i * 6;
      if (box[b + 1] >= hi || box[b + 4] <= lo || box[b] >= x + r || box[b + 3] <= x - r || box[b + 2] >= z + r || box[b + 5] <= z - r) continue;
      const t = ids.a[i];
      const o = t * 4;
      const flat = n[o] * x + n[o + 2] * z - n[o + 3];
      const s0 = flat + n[o + 1] * y0;
      const s1 = flat + n[o + 1] * y1;
      if ((s0 > best && s1 > best) || (s0 < -best && s1 < -best)) continue;
      // Through it: then out the way most of him is.
      const q = nearestAbove(v, t, x, z);
      if (q.d === 0) {
        if (Math.abs(n[o + 1]) > 1e-4) {
          const h = -flat / n[o + 1];
          if (h >= y0 && h <= y1) {
            const side = Math.abs(s1) > Math.abs(s0) ? Math.sign(s1) : Math.sign(s0) || 1;
            best = 0;
            hit = t;
            bx = side * n[o];
            by = side * n[o + 1];
            bz = side * n[o + 2];
            continue;
          }
        }
        // Over or under the face itself: the ends of the capsule. Looking down along it, inside means the foot of the plumb line may still be outside, but then an edge is nearer.
      }
      for (let end = 0; end < (y1 > y0 ? 2 : 1); end++) {
        const s = end ? s1 : s0;
        if (Math.abs(s) >= best) continue;
        const py = end ? y1 : y0;
        const fx = x - n[o] * s;
        const fy = py - n[o + 1] * s;
        const fz = z - n[o + 2] * s;
        if (!inside(t, fx, fy, fz)) continue;
        best = Math.abs(s);
        const side = s < 0 ? -1 : 1;
        hit = t;
        bx = side * n[o];
        by = side * n[o + 1];
        bz = side * n[o + 2];
      }
      const c = t * 9;
      for (let e = 0; e < 3; e++) {
        const a = c + e * 3;
        const d = c + ((e + 1) % 3) * 3;
        const ex = v[d] - v[a];
        const ey = v[d + 1] - v[a + 1];
        const ez = v[d + 2] - v[a + 2];
        const f2 = ex * ex + ez * ez;
        // Where the edge is nearest to the middle line, seen from above; for an upright one, that is everywhere: then level with him.
        let u = f2 > 1e-10 ? ((x - v[a]) * ex + (z - v[a + 2]) * ez) / f2 : 0;
        u = u < 0 ? 0 : u > 1 ? 1 : u;
        let qx = v[a] + ex * u;
        let qy = v[a + 1] + ey * u;
        let qz = v[a + 2] + ez * u;
        if (f2 <= 1e-10) qy = Math.max(Math.min(v[a + 1], v[d + 1]), Math.min(Math.max(v[a + 1], v[d + 1]), y0));
        let py = qy < y0 ? y0 : qy > y1 ? y1 : qy;
        if (qy < y0 || qy > y1) {
          // Past one end: the nearest place to the middle of that round end.
          const l2 = f2 + ey * ey;
          let k = l2 > 1e-10 ? ((x - v[a]) * ex + (py - v[a + 1]) * ey + (z - v[a + 2]) * ez) / l2 : 0;
          k = k < 0 ? 0 : k > 1 ? 1 : k;
          qx = v[a] + ex * k;
          qy = v[a + 1] + ey * k;
          qz = v[a + 2] + ez * k;
          py = qy < y0 ? y0 : qy > y1 ? y1 : qy;
        }
        const dx = x - qx;
        const dy = py - qy;
        const dz = z - qz;
        const dist = Math.sqrt(dx * dx + dy * dy + dz * dz);
        if (dist >= best) continue;
        best = dist;
        hit = t;
        if (dist > 1e-5) {
          bx = dx / dist;
          by = dy / dist;
          bz = dz / dist;
        } else {
          bx = n[o];
          by = n[o + 1];
          bz = n[o + 2];
        }
      }
    }
    out.t = hit;
    out.depth = r - best;
    if (hit >= 0) {
      out.fabric = FABRICS[kind[hit] & 15] ?? "stone";
      out.hold = kind[hit] & 0xf0;
    }
    for (let i = 0; i < trees.n; i++) {
      const o = trees.a[i] * 5;
      const tr = mesh.trunk;
      if (y + tall < tr[o + 1] - 0.5 || y + low > tr[o + 1] + tr[o + 4]) continue;
      const dx = x - tr[o];
      const dz = z - tr[o + 2];
      const d = Math.hypot(dx, dz);
      const depth = Math.abs(tr[o + 3]) + r - d;
      if (depth <= out.depth || depth <= 1e-6) continue;
      out.depth = depth;
      hit = 0;
      bx = d > 1e-5 ? dx / d : 1;
      by = 0;
      bz = d > 1e-5 ? dz / d : 0;
      out.fabric = "wood";
      out.hold = tr[o + 3] < 0 ? FACE.holds : 0;
      out.t = -2 - trees.a[i];
    }
    if (hit < 0) {
      out.depth = 0;
      return false;
    }
    out.n[0] = bx;
    out.n[1] = by;
    out.n[2] = bz;
    return out.depth > 1e-6;
  }

  /** Is this place, which lies in the face's plane, on the face? */
  function inside(t: number, x: number, y: number, z: number): boolean {
    const o = t * 9;
    const q = t * 4;
    for (let e = 0; e < 3; e++) {
      const a = o + e * 3;
      const b = o + ((e + 1) % 3) * 3;
      const ex = v[b] - v[a];
      const ey = v[b + 1] - v[a + 1];
      const ez = v[b + 2] - v[a + 2];
      const dx = x - v[a];
      const dy = y - v[a + 1];
      const dz = z - v[a + 2];
      const s = (ey * dz - ez * dy) * n[q] + (ez * dx - ex * dz) * n[q + 1] + (ex * dy - ey * dx) * n[q + 2];
      if (s < -1e-7) return false;
    }
    return true;
  }

  const probe = makePush();
  /** Nothing in the way of him standing there, `tall` high. */
  function fits(x: number, y: number, z: number, tall: number, low: number = BODY.low, r: number = BODY.r): boolean {
    if (mesh.ground(x, z) > y + 0.3) return false;
    return !push(x, y, z, low, tall, r, probe) || probe.depth < 0.02;
  }

  /** The first face or trunk a level or any other short ray meets. */
  function cast(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, far: number, out: Wall): boolean {
    let best = far;
    let hit = -1;
    for (let i = 0; i < ids.n; i++) {
      const t = ids.a[i];
      const o = t * 4;
      const slope = n[o] * dx + n[o + 1] * dy + n[o + 2] * dz;
      if (Math.abs(slope) < 1e-7) continue;
      const k = (n[o + 3] - n[o] * ox - n[o + 1] * oy - n[o + 2] * oz) / slope;
      if (k < 0 || k >= best) continue;
      if (!inside(t, ox + dx * k, oy + dy * k, oz + dz * k)) continue;
      best = k;
      hit = t;
    }
    let tree = -1;
    const flat = dx * dx + dz * dz;
    for (let i = 0; i < trees.n && flat > 1e-9; i++) {
      if (trees.a[i] === self.tree) continue;
      const o = trees.a[i] * 5;
      const tr = mesh.trunk;
      const ax = ox - tr[o];
      const az = oz - tr[o + 2];
      const b = ax * dx + az * dz;
      const q = b * b - flat * (ax * ax + az * az - tr[o + 3] * tr[o + 3]);
      if (q < 0) continue;
      const k = (-b - Math.sqrt(q)) / flat;
      const y = oy + dy * k;
      if (k < 0 || k >= best || y < tr[o + 1] - 0.5 || y > tr[o + 1] + tr[o + 4]) continue;
      best = k;
      tree = trees.a[i];
    }
    if (tree >= 0) {
      const o = tree * 5;
      const r = Math.abs(mesh.trunk[o + 3]);
      out.n[0] = (ox + dx * best - mesh.trunk[o]) / r;
      out.n[1] = 0;
      out.n[2] = (oz + dz * best - mesh.trunk[o + 2]) / r;
      out.fabric = "wood";
      out.hold = mesh.trunk[o + 3] < 0 ? FACE.holds : 0;
      out.t = -2 - tree;
    } else if (hit >= 0) {
      const o = hit * 4;
      const side = n[o] * dx + n[o + 1] * dy + n[o + 2] * dz > 0 ? -1 : 1;
      out.n[0] = side * n[o];
      out.n[1] = side * n[o + 1];
      out.n[2] = side * n[o + 2];
      out.fabric = FABRICS[kind[hit] & 15] ?? "stone";
      out.hold = kind[hit] & 0xf0;
      out.t = hit;
    } else return false;
    out.d = best;
    out.y = oy + dy * best;
    return true;
  }

  const block = makeWall();
  /** Nothing between two places. */
  function open(ax: number, ay: number, az: number, bx: number, by: number, bz: number): boolean {
    const l = Math.hypot(bx - ax, by - ay, bz - az);
    if (l < 1e-4) return true;
    return !cast(ax, ay, az, (bx - ax) / l, (by - ay) / l, (bz - az) / l, l - 0.01, block);
  }

  const cand = { d: new Float64Array(8), h: new Float64Array(8), x: new Float64Array(8), z: new Float64Array(8), nx: new Float64Array(8), nz: new Float64Array(8), t: new Int32Array(8), n: 0 };
  const step = makeUnder();
  /**
   * The rim his hands could take: something level enough to stand on that
   * ends within `reach` of x, z, in the direction dx, dz give or take, and
   * whose top is between y + lo and y + hi. Every face up there is asked for
   * its nearest place, and the nearest place of the nearest face is the rim.
   * `need`: only one with at least that much room on it.
   */
  function edge(x: number, y: number, z: number, dx: number, dz: number, lo: number, hi: number, reach: number, need: 0 | 1 | 2, out: Edge, wide = 0.55): boolean {
    cand.n = 0;
    const y0 = y + lo;
    const y1 = y + hi;
    for (let i = 0; i < ids.n; i++) {
      const b = i * 6;
      if (box[b + 1] > y1 || box[b + 4] < y0 || box[b] > x + reach || box[b + 3] < x - reach || box[b + 2] > z + reach || box[b + 5] < z - reach) continue;
      const t = ids.a[i];
      const o = t * 4;
      if (Math.abs(n[o + 1]) < 0.66 || kind[t] & FACE.smooth) continue;
      const q = nearestAbove(v, t, x, z);
      if (q.d > reach || q.d < 0.03) continue;
      const h = (n[o + 3] - n[o] * q.x - n[o + 2] * q.z) / n[o + 1];
      if (h < y0 || h > y1) continue;
      const ux = (q.x - x) / q.d;
      const uz = (q.z - z) / q.d;
      if (ux * dx + uz * dz < wide) continue;
      const qx = q.x;
      const qz = q.z;
      const qd = q.d;
      // Out from it: across the side of the face that is nearest, away from the face.
      let nx = -ux;
      let nz = -uz;
      let fit = -2;
      const c = t * 9;
      for (let e = 0; e < 3; e++) {
        const a = c + e * 3;
        const d = c + ((e + 1) % 3) * 3;
        const f = c + ((e + 2) % 3) * 3;
        const ex = v[d] - v[a];
        const ez = v[d + 2] - v[a + 2];
        const l = Math.hypot(ex, ez);
        if (l < 1e-5) continue;
        // Is the nearest place on this side?
        if (Math.abs(ex * (qz - v[a + 2]) - ez * (qx - v[a])) / l > 0.003) continue;
        let px = ez / l;
        let pz = -ex / l;
        if (px * (v[f] - v[a]) + pz * (v[f + 2] - v[a + 2]) > 0) {
          px = -px;
          pz = -pz;
        }
        const s = -(px * ux + pz * uz);
        if (s > fit) {
          fit = s;
          nx = px;
          nz = pz;
        }
      }
      // One of those we have, only nearer? Then in its place.
      let k = -1;
      for (let j = 0; j < cand.n; j++) if (Math.abs(cand.h[j] - h) < 0.12) k = j;
      if (k >= 0) {
        if (qd > cand.d[k] + 1e-4) continue;
        if (qd > cand.d[k] - 1e-4 && fit <= -(cand.nx[k] * ux + cand.nz[k] * uz)) continue;
      } else if (cand.n < 8) k = cand.n++;
      else continue;
      cand.d[k] = qd;
      cand.h[k] = h;
      cand.x[k] = qx;
      cand.z[k] = qz;
      cand.nx[k] = nx;
      cand.nz[k] = nz;
      cand.t[k] = t;
    }
    // The ground can have a rim too, where it was cut: that is a slope, and for his feet.
    let left = cand.n;
    while (left-- > 0) {
      let k = -1;
      for (let j = 0; j < cand.n; j++) if (cand.d[j] < Infinity && (k < 0 || cand.d[j] + cand.h[j] * 0.02 < cand.d[k] + cand.h[k] * 0.02)) k = j;
      if (k < 0) break;
      const d = cand.d[k];
      cand.d[k] = Infinity;
      const h = cand.h[k];
      const px = cand.x[k];
      const pz = cand.z[k];
      const nx = cand.nx[k];
      const nz = cand.nz[k];
      // Seen from behind (he is over it, or it faces the other way), or grown over: no rim.
      if (nx * (x - px) + nz * (z - pz) < 0.02) continue;
      if (mesh.ground(px - nx * 0.05, pz - nz * 0.05) > h - 0.05) continue;
      if (!open(px + nx * 0.06, h + 0.12, pz + nz * 0.06, px - nx * 0.07, h + 0.14, pz - nz * 0.07)) continue;
      if (!open(x, h + 0.12, z, px + nx * 0.06, h + 0.12, pz + nz * 0.06)) continue;
      // What he stands under he does not get through: from his chest up to it the way is free, where he is or close to the wall.
      const [hx, hz] = [px + nx * 0.33, pz + nz * 0.33];
      if (h > y + 0.9 && !open(x, y + 0.9, z, x, h + 0.12, z) && !open(hx, y + 0.9, hz, hx, h + 0.12, hz)) continue;
      let room: 0 | 1 | 2 = 0;
      let ax = px;
      let az = pz;
      let ay = h;
      for (let s = 0; s < 3 && room < 2; s++) {
        const off = s === 0 ? 0.34 : s === 1 ? 0.2 : 0.06;
        const sx = px - nx * off;
        const sz = pz - nz * off;
        if (!under(sx, h, sz, 0.08, 0.36, 0.36, step) || step.steep > 1.15) continue;
        // Higher than the rim: a step one can take, or the top of a roof that lies on the wall, with him still inside.
        const over = step.h + 0.16;
        if (step.h > h + 0.05 && !(open(px + nx * 0.06, h + 0.12, pz + nz * 0.06, px + nx * 0.06, over, pz + nz * 0.06) && open(px + nx * 0.06, over, pz + nz * 0.06, sx, over, sz))) continue;
        const can = fits(sx, step.h, sz, 1.78) ? 2 : fits(sx, step.h, sz, 1.05) ? 1 : 0;
        if (can <= room) continue;
        room = can;
        ax = sx;
        ay = step.h;
        az = sz;
      }
      if (room < need) continue;
      out.p[0] = px;
      out.p[1] = h;
      out.p[2] = pz;
      out.nx = nx;
      out.nz = nz;
      out.d = d;
      out.room = room;
      out.at[0] = ax;
      out.at[1] = ay;
      out.at[2] = az;
      out.fabric = FABRICS[kind[cand.t[k]] & 15] ?? "stone";
      return true;
    }
    return false;
  }

  return {
    solid,
    mesh,
    ids,
    trees,
    self,
    get round() {
      return round;
    },
    refresh,
    look,
    under,
    height,
    roof,
    push,
    fits,
    cast,
    open,
    edge,
  };
}
