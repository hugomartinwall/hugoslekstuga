/**
 * What is hard on the island: what he stands on, bumps into and holds on
 * to, and what the camera must not look through.
 *
 * Two things in one. The ground is a height for every place, smooth,
 * asked as it is. Everything that was built is triangles, kept in a flat
 * tree of boxes (typed arrays, no objects), so that a question about the
 * three metres round him never looks at the rest of the town. Nothing here
 * allocates while the game runs: answers are written into what is handed
 * in. Pure: no three, no DOM, no clock.
 */
import type { V3 } from "../types";
import { FABRICS, FACE, type Fabric, type Land } from "./format";
import { atOnce, type Work } from "./noise";

/** Where something was touched. */
export type Touch = {
  /** How far along the ray, or how far down, m. */
  d: number;
  p: V3;
  /** Which way it faces there: always towards whoever asked. */
  n: V3;
  fabric: Fabric;
  /** FACE flags. */
  hold: number;
};

export const makeTouch = (): Touch => ({ d: 0, p: [0, 0, 0], n: [0, 1, 0], fabric: "earth", hold: 0 });

export type Solid = {
  readonly land: Land;
  /** The ground alone, m: without anything that stands on it. */
  ground(x: number, z: number): number;
  /**
   * The first thing a ray meets within `far` metres: something built, a
   * trunk, or the ground. `dir` has length one. `eye`: for the camera,
   * which looks through cloth, posts and small things.
   */
  ray(from: V3, dir: V3, far: number, out: Touch, eye?: boolean): boolean;
  /** The highest thing one can stand on at x, z, from y down to y - drop. Cracks between boards are no holes. */
  floor(x: number, y: number, z: number, drop: number, out: Touch): boolean;
  /** Trees: x, foot y, z, r, height by fives, from the planting. A negative r is a palm: that one can be climbed. */
  trunks(list: Float32Array): void;
};

/** A list of numbers that grows and is used again. */
export type Ids = { n: number; a: Int32Array };
export const makeIds = (room = 256): Ids => ({ n: 0, a: new Int32Array(room) });
function put(ids: Ids, i: number): void {
  if (ids.n === ids.a.length) {
    const more = new Int32Array(ids.a.length * 2);
    more.set(ids.a);
    ids.a = more;
  }
  ids.a[ids.n++] = i;
}

/** The insides, for the walker (sim/walk/near.ts), who has more questions than the others. */
export type Mesh = {
  readonly count: number;
  /** Three corners a face, nine numbers, in the tree's own order. */
  readonly v: Float32Array;
  /** The way it was wound to face, and how far its plane is from the origin: four numbers. */
  readonly n: Float32Array;
  /** Its fabric's number and its flags, as in the file. */
  readonly kind: Uint8Array;
  /** x, foot y, z, r, height by fives. */
  readonly trunk: Float32Array;
  /** Changes when the trees do. */
  readonly turn: number;
  /** The ground at a place, and what it is made of there. */
  ground(x: number, z: number): number;
  under(x: number, z: number): Fabric;
  /** Every face whose box touches this one. */
  gather(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, out: Ids): void;
  /** Every trunk with something of it within r of this place. */
  trunksNear(x: number, z: number, r: number, out: Ids): void;
};

const insides = new WeakMap<Solid, Mesh>();
/** The walker needs the real thing: a stand-in for a test is made with createSolid as well, of a few faces. */
export function meshOf(solid: Solid): Mesh {
  const m = insides.get(solid);
  if (!m) throw new Error("dyning: this solid was not made by createSolid");
  return m;
}

/** Steeper than this (its normal's y) nobody stands. A little under LEGS.steep, for what is in between: he slides there. */
const STANDS = 0.4;
/** Faces in one box at the bottom of the tree. */
const LEAF = 4;
const BINS = 12;
/** How many faces are looked at before the page gets a breath: a millisecond or two, five on a phone. */
const SLICE = 12000;
/** Trees are kept in squares of this side, m. */
const PLOT = 8;

/** What the ground is, by its height, when nobody says: sand down by the water. */
const byHeight =
  (ground: (x: number, z: number) => number) =>
  (x: number, z: number): Fabric =>
    ground(x, z) < 2.6 ? "sand" : "earth";

/** The same from the survey's own maps: what is painted there is what is heard. */
export function groundFabric(survey: { sand: Uint8Array; rock: Uint8Array; read(map: Uint8Array, x: number, z: number): number }): (x: number, z: number) => Fabric {
  return (x, z) => (survey.read(survey.rock, x, z) > 0.5 ? "stone" : survey.read(survey.sand, x, z) > 0.4 ? "sand" : "earth");
}

/**
 * `under` says what the ground is made of at a place, for the sound of a
 * step and the look of a scrape. What was built is copied: `land.corners`
 * and `land.fabric` are not looked at again.
 */
export const createSolid = (land: Land, ground: (x: number, z: number) => number, under: (x: number, z: number) => Fabric = byHeight(ground)): Solid => atOnce(solidWork(land, ground, under));

/** The same a little at a time, with breaths between, for the loading picture. */
export function* solidWork(land: Land, ground: (x: number, z: number) => number, under: (x: number, z: number) => Fabric = byHeight(ground)): Work<Solid> {
  // ---------------------------------------------------------------- the faces, and the tree over them
  const all = land.fabric.length;
  const pick = new Int32Array(all);
  let count = 0;
  for (let a = 0; a < all; a += SLICE) {
    count = sift(land, a, Math.min(all, a + SLICE), pick, count);
    yield;
  }
  const box = new Float32Array(count * 6);
  for (let a = 0; a < count; a += SLICE) {
    boxes(land.corners, pick, a, Math.min(count, a + SLICE), box);
    yield;
  }
  const { used, order, nodes, skip, first, many } = yield* plant(count, box);
  const v = new Float32Array(count * 9);
  const n = new Float32Array(count * 4);
  const kind = new Uint8Array(count);
  for (let a = 0; a < count; a += SLICE) {
    settle(land, pick, order, a, Math.min(count, a + SLICE), v, n, kind);
    yield;
  }
  const soft = yield* smallThings(count, v, kind);

  function gather(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, out: Ids): void {
    out.n = 0;
    for (let i = 0; i < used; ) {
      const o = i * 6;
      if (nodes[o] > x1 || nodes[o + 3] < x0 || nodes[o + 2] > z1 || nodes[o + 5] < z0 || nodes[o + 1] > y1 || nodes[o + 4] < y0) {
        i = skip[i];
        continue;
      }
      for (let t = first[i], e = t + many[i]; t < e; t++) {
        const q = t * 9;
        if ((v[q] > x1 && v[q + 3] > x1 && v[q + 6] > x1) || (v[q] < x0 && v[q + 3] < x0 && v[q + 6] < x0)) continue;
        if ((v[q + 2] > z1 && v[q + 5] > z1 && v[q + 8] > z1) || (v[q + 2] < z0 && v[q + 5] < z0 && v[q + 8] < z0)) continue;
        if ((v[q + 1] > y1 && v[q + 4] > y1 && v[q + 7] > y1) || (v[q + 1] < y0 && v[q + 4] < y0 && v[q + 7] < y0)) continue;
        put(out, t);
      }
      i++;
    }
  }

  // ---------------------------------------------------------------- trees
  let trunk = new Float32Array(0);
  let turn = 0;
  const plots = new Map<number, number[]>();
  const plot = (i: number, j: number) => (i + 4096) * 8192 + j + 4096;
  function trunksNear(x: number, z: number, r: number, out: Ids): void {
    out.n = 0;
    if (!trunk.length) return;
    // A trunk is kept where its middle is: none is thicker than this.
    const e = r + 1.2;
    for (let j = Math.floor((z - e) / PLOT); j <= Math.floor((z + e) / PLOT); j++)
      for (let i = Math.floor((x - e) / PLOT); i <= Math.floor((x + e) / PLOT); i++) {
        const list = plots.get(plot(i, j));
        if (!list) continue;
        for (const t of list) if (Math.hypot(trunk[t * 5] - x, trunk[t * 5 + 2] - z) < r + Math.abs(trunk[t * 5 + 3])) put(out, t);
      }
  }

  // ---------------------------------------------------------------- the questions everybody may ask
  const found = makeIds(64);
  function hitGround(p: V3, d: V3, far: number): number {
    const flat = Math.hypot(d[0], d[2]);
    // No ground is steeper than about three to one, so as long as the ray is this high over it, it cannot have met it.
    const fall = 3.2 * flat + Math.abs(d[1]);
    let t = 0;
    let was = 0;
    for (let i = 0; i < 96; i++) {
      const over = p[1] + d[1] * t - ground(p[0] + d[0] * t, p[2] + d[2] * t);
      if (over <= 0) {
        // Began under it: then it is behind him, and not in the way.
        if (i === 0) return Infinity;
        let lo = was;
        let hi = t;
        for (let k = 0; k < 12; k++) {
          const m = (lo + hi) / 2;
          if (p[1] + d[1] * m > ground(p[0] + d[0] * m, p[2] + d[2] * m)) lo = m;
          else hi = m;
        }
        return hi;
      }
      if (t >= far) return Infinity;
      was = t;
      t = Math.min(far, t + Math.max(0.04 + t * 0.002, over / fall));
    }
    return Infinity;
  }

  const solid: Solid = {
    land,
    ground,
    ray(p, d, far, out, eye = false) {
      let best = far;
      let hit = -1;
      const dx = Math.abs(d[0]) < 1e-9 ? 1e-9 : d[0];
      const dy = Math.abs(d[1]) < 1e-9 ? 1e-9 : d[1];
      const dz = Math.abs(d[2]) < 1e-9 ? 1e-9 : d[2];
      const ix = 1 / dx;
      const iy = 1 / dy;
      const iz = 1 / dz;
      for (let i = 0; i < used; ) {
        const o = i * 6;
        const ax = (nodes[o] - p[0]) * ix;
        const bx = (nodes[o + 3] - p[0]) * ix;
        const ay = (nodes[o + 1] - p[1]) * iy;
        const by = (nodes[o + 4] - p[1]) * iy;
        const az = (nodes[o + 2] - p[2]) * iz;
        const bz = (nodes[o + 5] - p[2]) * iz;
        const near = Math.max(Math.min(ax, bx), Math.min(ay, by), Math.min(az, bz), 0);
        const end = Math.min(Math.max(ax, bx), Math.max(ay, by), Math.max(az, bz), best);
        if (near > end) {
          i = skip[i];
          continue;
        }
        for (let t = first[i], e = t + many[i]; t < e; t++) {
          if (eye && soft[t]) continue;
          const q = t * 9;
          const e1x = v[q + 3] - v[q];
          const e1y = v[q + 4] - v[q + 1];
          const e1z = v[q + 5] - v[q + 2];
          const e2x = v[q + 6] - v[q];
          const e2y = v[q + 7] - v[q + 1];
          const e2z = v[q + 8] - v[q + 2];
          const px = dy * e2z - dz * e2y;
          const py = dz * e2x - dx * e2z;
          const pz = dx * e2y - dy * e2x;
          const det = e1x * px + e1y * py + e1z * pz;
          if (Math.abs(det) < 1e-12) continue;
          const tx = p[0] - v[q];
          const ty = p[1] - v[q + 1];
          const tz = p[2] - v[q + 2];
          const a = (tx * px + ty * py + tz * pz) / det;
          // A hair over the edge still counts: two faces that share one must not let a ray through between them.
          if (a < -1e-5 || a > 1 + 1e-5) continue;
          const qx = ty * e1z - tz * e1y;
          const qy = tz * e1x - tx * e1z;
          const qz = tx * e1y - ty * e1x;
          const b = (dx * qx + dy * qy + dz * qz) / det;
          if (b < -1e-5 || a + b > 1 + 1e-5) continue;
          const k = (e2x * qx + e2y * qy + e2z * qz) / det;
          if (k >= 0 && k < best) {
            best = k;
            hit = t;
          }
        }
        i++;
      }
      let tree = -1;
      if (trunk.length) {
        const flat = Math.hypot(d[0], d[2]);
        const steps = Math.min(64, Math.ceil((flat * best) / PLOT) + 1);
        for (let s = 0; s < steps && flat > 1e-6; s++) {
          const at = Math.min(best, (s * PLOT) / flat);
          trunksNear(p[0] + d[0] * at, p[2] + d[2] * at, PLOT * 0.75, found);
          for (let i = 0; i < found.n; i++) {
            const o = found.a[i] * 5;
            const r = Math.abs(trunk[o + 3]);
            if (eye && r < 0.45) continue;
            const cx = p[0] - trunk[o];
            const cz = p[2] - trunk[o + 2];
            const b = cx * d[0] + cz * d[2];
            const c = cx * cx + cz * cz - r * r;
            const q = b * b - flat * flat * c;
            if (q < 0 || c < 0) continue;
            const k = (-b - Math.sqrt(q)) / (flat * flat);
            const y = p[1] + d[1] * k;
            if (k < 0 || k >= best || y < trunk[o + 1] - 0.5 || y > trunk[o + 1] + trunk[o + 4]) continue;
            best = k;
            tree = found.a[i];
          }
        }
      }
      const g = hitGround(p, d, best);
      out.d = Math.min(best, g);
      for (let k = 0; k < 3; k++) out.p[k] = p[k] + d[k] * out.d;
      if (g < best) {
        normalOf(ground, out.p[0], out.p[2], out.n);
        out.fabric = under(out.p[0], out.p[2]);
        out.hold = 0;
        return true;
      }
      if (tree >= 0) {
        const o = tree * 5;
        const r = Math.abs(trunk[o + 3]);
        out.n[0] = (out.p[0] - trunk[o]) / r;
        out.n[1] = 0;
        out.n[2] = (out.p[2] - trunk[o + 2]) / r;
        out.fabric = "wood";
        out.hold = trunk[o + 3] < 0 ? FACE.holds : 0;
        return true;
      }
      if (hit < 0) return false;
      const side = n[hit * 4] * d[0] + n[hit * 4 + 1] * d[1] + n[hit * 4 + 2] * d[2] > 0 ? -1 : 1;
      for (let k = 0; k < 3; k++) out.n[k] = side * n[hit * 4 + k];
      out.fabric = FABRICS[kind[hit] & 15] ?? "stone";
      out.hold = kind[hit] & 0xf0;
      return true;
    },
    floor(x, y, z, drop, out) {
      const r = 0.05;
      gather(x - r, y - drop, z - r, x + r, y, z + r, found);
      let best = y - drop;
      let hit = -1;
      for (let i = 0; i < found.n; i++) {
        const t = found.a[i];
        if (Math.abs(n[t * 4 + 1]) < STANDS) continue;
        const h = heightOn(v, n, t, x, z, r);
        if (h > best && h <= y) {
          best = h;
          hit = t;
        }
      }
      const g = ground(x, z);
      out.p[0] = x;
      out.p[2] = z;
      if (g >= best && g <= y) {
        out.p[1] = g;
        out.d = y - g;
        normalOf(ground, x, z, out.n);
        out.fabric = under(x, z);
        out.hold = 0;
        return true;
      }
      if (hit < 0) return false;
      out.p[1] = best;
      out.d = y - best;
      const side = n[hit * 4 + 1] < 0 ? -1 : 1;
      for (let k = 0; k < 3; k++) out.n[k] = side * n[hit * 4 + k];
      out.fabric = FABRICS[kind[hit] & 15] ?? "stone";
      out.hold = kind[hit] & 0xf0;
      return true;
    },
    trunks(list) {
      trunk = Float32Array.from(list);
      turn++;
      plots.clear();
      for (let t = 0; t < trunk.length / 5; t++) {
        const key = plot(Math.floor(trunk[t * 5] / PLOT), Math.floor(trunk[t * 5 + 2] / PLOT));
        const has = plots.get(key);
        if (has) has.push(t);
        else plots.set(key, [t]);
      }
    },
  };
  insides.set(solid, {
    count, v, n, kind, ground, under, gather, trunksNear,
    get trunk() {
      return trunk;
    },
    get turn() {
      return turn;
    },
  });
  return solid;
}

/** The way the ground faces. */
export function normalOf(ground: (x: number, z: number) => number, x: number, z: number, out: V3): V3 {
  const e = 0.35;
  const gx = (ground(x - e, z) - ground(x + e, z)) / (2 * e);
  const gz = (ground(x, z - e) - ground(x, z + e)) / (2 * e);
  const l = Math.hypot(gx, 1, gz);
  out[0] = gx / l;
  out[1] = 1 / l;
  out[2] = gz / l;
  return out;
}

const near2 = { x: 0, z: 0, d: 0, e: 0 };
/** The place on face t, seen from above, that is nearest to x, z: in near2, with how far it is and on which edge (0, 1, 2; -1 inside). */
export function nearestAbove(v: Float32Array, t: number, x: number, z: number): typeof near2 {
  const o = t * 9;
  const ax = v[o];
  const az = v[o + 2];
  const bx = v[o + 3];
  const bz = v[o + 5];
  const cx = v[o + 6];
  const cz = v[o + 8];
  const s0 = (bx - ax) * (z - az) - (bz - az) * (x - ax);
  const s1 = (cx - bx) * (z - bz) - (cz - bz) * (x - bx);
  const s2 = (ax - cx) * (z - cz) - (az - cz) * (x - cx);
  if ((s0 >= 0 && s1 >= 0 && s2 >= 0) || (s0 <= 0 && s1 <= 0 && s2 <= 0)) {
    near2.x = x;
    near2.z = z;
    near2.d = 0;
    near2.e = -1;
    return near2;
  }
  near2.d = Infinity;
  for (let e = 0; e < 3; e++) {
    const px = e === 0 ? ax : e === 1 ? bx : cx;
    const pz = e === 0 ? az : e === 1 ? bz : cz;
    const qx = e === 0 ? bx : e === 1 ? cx : ax;
    const qz = e === 0 ? bz : e === 1 ? cz : az;
    const lx = qx - px;
    const lz = qz - pz;
    const l2 = lx * lx + lz * lz;
    const k = l2 > 1e-12 ? Math.max(0, Math.min(1, ((x - px) * lx + (z - pz) * lz) / l2)) : 0;
    const nx = px + lx * k;
    const nz = pz + lz * k;
    const d = Math.hypot(x - nx, z - nz);
    if (d < near2.d) {
      near2.d = d;
      near2.x = nx;
      near2.z = nz;
      near2.e = e;
    }
  }
  return near2;
}

/** How high face t stands at x, z, or at the place on it nearest to that within r. -Infinity when it is further away. */
export function heightOn(v: Float32Array, n: Float32Array, t: number, x: number, z: number, r: number): number {
  const q = nearestAbove(v, t, x, z);
  if (q.d > r) return -Infinity;
  const o = t * 4;
  return (n[o + 3] - n[o] * q.x - n[o + 2] * q.z) / n[o + 1];
}

// ---------------------------------------------------------------- the work, in pieces

/** Which faces count: not cloth he runs through, no needles, no specks. */
function sift(land: Land, a: number, b: number, pick: Int32Array, count: number): number {
  const from = land.corners;
  for (let f = a; f < b; f++) {
    if (land.fabric[f] & FACE.through) continue;
    const o = f * 9;
    const ux = from[o + 3] - from[o];
    const uy = from[o + 4] - from[o + 1];
    const uz = from[o + 5] - from[o + 2];
    const wx = from[o + 6] - from[o];
    const wy = from[o + 7] - from[o + 1];
    const wz = from[o + 8] - from[o + 2];
    const x = uy * wz - uz * wy;
    const y = uz * wx - ux * wz;
    const z = ux * wy - uy * wx;
    // No number at all is not more than this either.
    if (x * x + y * y + z * z > 1e-14) pick[count++] = f;
  }
  return count;
}

function boxes(from: Float32Array, pick: Int32Array, a: number, b: number, box: Float32Array): void {
  for (let i = a; i < b; i++) {
    const o = pick[i] * 9;
    const q = i * 6;
    for (let k = 0; k < 3; k++) {
      const l = from[o + k];
      const m = from[o + 3 + k];
      const r = from[o + 6 + k];
      box[q + k] = l < m ? (l < r ? l : r) : m < r ? m : r;
      box[q + 3 + k] = l > m ? (l > r ? l : r) : m > r ? m : r;
    }
  }
}

/** The faces in the tree's order, with the way each looks. */
function settle(land: Land, pick: Int32Array, order: Uint32Array, a: number, b: number, v: Float32Array, n: Float32Array, kind: Uint8Array): void {
  const from = land.corners;
  for (let i = a; i < b; i++) {
    const f = pick[order[i]];
    const o = f * 9;
    const p = i * 9;
    for (let k = 0; k < 9; k++) v[p + k] = from[o + k];
    kind[i] = land.fabric[f];
    const ux = v[p + 3] - v[p];
    const uy = v[p + 4] - v[p + 1];
    const uz = v[p + 5] - v[p + 2];
    const wx = v[p + 6] - v[p];
    const wy = v[p + 7] - v[p + 1];
    const wz = v[p + 8] - v[p + 2];
    const x = uy * wz - uz * wy;
    const y = uz * wx - ux * wz;
    const z = ux * wy - uy * wx;
    const l = Math.sqrt(x * x + y * y + z * z);
    n[i * 4] = x / l;
    n[i * 4 + 1] = y / l;
    n[i * 4 + 2] = z / l;
    n[i * 4 + 3] = (x * v[p] + y * v[p + 1] + z * v[p + 2]) / l;
  }
}

type Tree = {
  used: number;
  /** The faces, as they stand under the boxes. */
  order: Uint32Array;
  nodes: Float32Array;
  skip: Int32Array;
  first: Int32Array;
  many: Uint8Array;
};

/**
 * Builds the tree: halves that are cheap to miss (the surface area rule,
 * over a dozen bins along the longest side). Nodes stand in the order they
 * are walked in: the first child follows its parent, and `skip` is where to
 * go when a box is missed. The loops over many faces are functions of their
 * own: small ones are quick from the first time on.
 */
function* plant(count: number, box: Float32Array): Work<Tree> {
  const order = new Uint32Array(count);
  for (let i = 0; i < count; i++) order[i] = i;
  let room = Math.max(16, Math.ceil(count * 0.9));
  let nodes = new Float32Array(room * 6);
  let skip = new Int32Array(room);
  let first = new Int32Array(room);
  let many = new Uint8Array(room);
  let used = 0;
  const stack: number[] = count ? [0, count] : [];
  /** Nodes whose `skip` is not known yet, by how deep they are, and where their last face ends. */
  const open: number[] = [];
  const ends: number[] = [];
  const bins = new Float64Array(BINS * 6);
  const inBin = new Int32Array(BINS);
  const m = new Float64Array(12);
  let seen = 0;
  while (stack.length) {
    const to = stack.pop()!;
    const from = stack.pop()!;
    const id = used++;
    if (used > room) {
      room *= 2;
      const wide = new Float32Array(room * 6);
      wide.set(nodes);
      nodes = wide;
      const jump = new Int32Array(room);
      jump.set(skip);
      skip = jump;
      const at = new Int32Array(room);
      at.set(first);
      first = at;
      const n = new Uint8Array(room);
      n.set(many);
      many = n;
    }
    while (ends.length && ends[ends.length - 1] <= from) {
      skip[open.pop()!] = id;
      ends.pop();
    }
    open.push(id);
    ends.push(to);
    const size = to - from;
    seen += size;
    if (seen > SLICE) {
      seen = 0;
      yield;
    }
    clear(m, 0);
    clear(m, 6);
    for (let a = from; a < to; a += SLICE) {
      measure(box, order, a, Math.min(to, a + SLICE), m);
      if (size > SLICE) yield;
    }
    for (let k = 0; k < 6; k++) nodes[id * 6 + k] = m[k];
    if (size <= LEAF) {
      first[id] = from;
      many[id] = size;
      continue;
    }
    const sx = m[9] - m[6];
    const sy = m[10] - m[7];
    const sz = m[11] - m[8];
    const axis = sx >= sy && sx >= sz ? 0 : sy >= sz ? 1 : 2;
    const span = m[9 + axis] - m[6 + axis];
    const low = m[6 + axis];
    let cut = from + (size >> 1);
    if (span > 1e-6) {
      const f = (BINS * 0.99999) / span;
      let where = BINS / 2 - 1;
      // A handful: in the middle. The rule is for the big ones, where it pays.
      if (size > 10) {
        inBin.fill(0);
        for (let b = 0; b < BINS; b++) clear(bins, b * 6);
        for (let a = from; a < to; a += SLICE) {
          sortIn(box, order, a, Math.min(to, a + SLICE), axis, low, f, bins, inBin);
          if (size > SLICE) yield;
        }
        where = cheapest(bins, inBin, size);
      }
      const i = divide(box, order, from, to, axis, low, f, where);
      if (i > from && i < to) cut = i;
      if (size > SLICE) yield;
    }
    // The left half is taken off the stack first, so it stands right behind its parent.
    stack.push(cut, to, from, cut);
  }
  while (open.length) skip[open.pop()!] = used;
  return { used, order, nodes: nodes.slice(0, used * 6), skip: skip.slice(0, used), first: first.slice(0, used), many: many.slice(0, used) };
}

function clear(b: Float64Array, o: number): void {
  b[o] = b[o + 1] = b[o + 2] = Infinity;
  b[o + 3] = b[o + 4] = b[o + 5] = -Infinity;
}

/** Makes the box in m[0..5] hold these faces, and that in m[6..11] their middles (twice, so nothing need be halved). */
function measure(box: Float32Array, order: Uint32Array, a: number, b: number, m: Float64Array): void {
  let x0 = m[0];
  let y0 = m[1];
  let z0 = m[2];
  let x1 = m[3];
  let y1 = m[4];
  let z1 = m[5];
  let ax = m[6];
  let ay = m[7];
  let az = m[8];
  let bx = m[9];
  let by = m[10];
  let bz = m[11];
  for (let i = a; i < b; i++) {
    const o = order[i] * 6;
    const lx = box[o];
    const ly = box[o + 1];
    const lz = box[o + 2];
    const hx = box[o + 3];
    const hy = box[o + 4];
    const hz = box[o + 5];
    if (lx < x0) x0 = lx;
    if (ly < y0) y0 = ly;
    if (lz < z0) z0 = lz;
    if (hx > x1) x1 = hx;
    if (hy > y1) y1 = hy;
    if (hz > z1) z1 = hz;
    const mx = lx + hx;
    const my = ly + hy;
    const mz = lz + hz;
    if (mx < ax) ax = mx;
    if (my < ay) ay = my;
    if (mz < az) az = mz;
    if (mx > bx) bx = mx;
    if (my > by) by = my;
    if (mz > bz) bz = mz;
  }
  m[0] = x0;
  m[1] = y0;
  m[2] = z0;
  m[3] = x1;
  m[4] = y1;
  m[5] = z1;
  m[6] = ax;
  m[7] = ay;
  m[8] = az;
  m[9] = bx;
  m[10] = by;
  m[11] = bz;
}

/** Which bin each of these lies in, and what each bin's box is. */
function sortIn(box: Float32Array, order: Uint32Array, a: number, b: number, axis: number, low: number, f: number, bins: Float64Array, inBin: Int32Array): void {
  for (let i = a; i < b; i++) {
    const o = order[i] * 6;
    const k = ((box[o + axis] + box[o + axis + 3] - low) * f) | 0;
    inBin[k]++;
    const g = k * 6;
    if (box[o] < bins[g]) bins[g] = box[o];
    if (box[o + 1] < bins[g + 1]) bins[g + 1] = box[o + 1];
    if (box[o + 2] < bins[g + 2]) bins[g + 2] = box[o + 2];
    if (box[o + 3] > bins[g + 3]) bins[g + 3] = box[o + 3];
    if (box[o + 4] > bins[g + 4]) bins[g + 4] = box[o + 4];
    if (box[o + 5] > bins[g + 5]) bins[g + 5] = box[o + 5];
  }
}

const sum6 = new Float64Array(6);
const after = new Float64Array(BINS);
/** After which bin to cut: where the surfaces of both halves, times what is in them, come to least. */
function cheapest(bins: Float64Array, inBin: Int32Array, size: number): number {
  const s = sum6;
  // Bin b as well: half the surface of all so far.
  const add = (b: number): number => {
    const o = b * 6;
    for (let k = 0; k < 3; k++) {
      if (bins[o + k] < s[k]) s[k] = bins[o + k];
      if (bins[o + 3 + k] > s[3 + k]) s[3 + k] = bins[o + 3 + k];
    }
    const x = s[3] - s[0];
    const y = s[4] - s[1];
    const z = s[5] - s[2];
    return x < 0 ? 0 : x * y + y * z + z * x;
  };
  clear(s, 0);
  let c = 0;
  for (let b = BINS - 1; b > 0; b--) {
    const half = add(b);
    c += inBin[b];
    after[b] = c ? half * c : Infinity;
  }
  clear(s, 0);
  c = 0;
  let best = Infinity;
  let where = BINS / 2 - 1;
  for (let b = 0; b < BINS - 1; b++) {
    const half = add(b);
    c += inBin[b];
    if (!c || c === size) continue;
    const cost = half * c + after[b + 1];
    if (cost < best) {
      best = cost;
      where = b;
    }
  }
  return where;
}

/** Those of the first bins first. Where the others begin. */
function divide(box: Float32Array, order: Uint32Array, from: number, to: number, axis: number, low: number, f: number, where: number): number {
  let i = from;
  let j = to - 1;
  while (i <= j) {
    const o = order[i] * 6;
    if ((((box[o + axis] + box[o + axis + 3] - low) * f) | 0) <= where) i++;
    else {
      const s = order[i];
      order[i] = order[j];
      order[j] = s;
      j--;
    }
  }
  return i;
}

/**
 * What the camera looks through: cloth, and whole things that are small, or
 * are a post or a stick. Faces that share corners are one thing.
 */
function* smallThings(count: number, v: Float32Array, kind: Uint8Array): Work<Uint8Array> {
  const soft = new Uint8Array(count);
  if (!count) return soft;
  const { of, things } = yield* thingsOf(count, v);
  // For each thing: its surface, its middle, how it is spread (xx, xy, xz, yy, yz, zz), and its box.
  const sum = new Float64Array(things * 10);
  const lo = new Float32Array(things * 3).fill(Infinity);
  const hi = new Float32Array(things * 3).fill(-Infinity);
  for (let a = 0; a < count; a += SLICE) {
    weigh(v, of, a, Math.min(count, a + SLICE), sum, lo, hi);
    yield;
  }
  const way = longest(things, sum);
  yield;
  // How far any corner of it lies from the line through its middle.
  const far = new Float32Array(things);
  for (let a = 0; a < count; a += SLICE) {
    widest(v, of, a, Math.min(count, a + SLICE), sum, way, far);
    yield;
  }
  const through = new Uint8Array(things);
  for (let r = 0; r < things; r++) {
    const area = sum[r * 10];
    const x = hi[r * 3] - lo[r * 3];
    const y = hi[r * 3 + 1] - lo[r * 3 + 1];
    const z = hi[r * 3 + 2] - lo[r * 3 + 2];
    // A strut, a rail, a guy, a mast's leg, lying, leaning or upright, however long: less than half a metre through both ways across.
    const stick = far[r] < 0.31;
    const post = y > x && y > z && x < 0.5 && z < 0.5 && area < 6;
    through[r] = stick || post || (area < 2.4 && x < 0.8 && y < 1.2 && z < 0.8) ? 1 : 0;
  }
  const cloth = FABRICS.indexOf("cloth");
  for (let t = 0; t < count; t++) soft[t] = (kind[t] & 15) === cloth ? 1 : through[of[t]];
  return soft;
}

/** Which thing each face is of: two with a corner at the same place (to the centimetre) are of one. */
function* thingsOf(count: number, v: Float32Array): Work<{ of: Int32Array; things: number }> {
  let bits = 4;
  while (1 << bits < count * 4) bits++;
  // The first corner at each place, plus one, by a hash of the place; and another hash of it to tell two places apart.
  const table = new Int32Array(1 << bits);
  const mark = new Int32Array(count * 3);
  const boss = new Int32Array(count);
  for (let t = 0; t < count; t++) boss[t] = t;
  for (let a = 0; a < count; a += SLICE) {
    weld(v, a, Math.min(count, a + SLICE), table, mark, boss);
    yield;
  }
  const name = table.length >= count ? table.fill(0) : new Int32Array(count);
  let things = 0;
  for (let a = 0; a < count; a += SLICE) {
    things = baptise(boss, a, Math.min(count, a + SLICE), name, mark, things);
    yield;
  }
  return { of: mark, things };
}

/** Numbers the things, from nought on, and says each face's. */
function baptise(boss: Int32Array, a: number, b: number, name: Int32Array, of: Int32Array, things: number): number {
  for (let t = a; t < b; t++) {
    const r = top(boss, t);
    if (!name[r]) name[r] = ++things;
    of[t] = name[r] - 1;
  }
  return things;
}

function top(boss: Int32Array, i: number): number {
  while (boss[i] !== i) {
    boss[i] = boss[boss[i]];
    i = boss[i];
  }
  return i;
}

function weld(v: Float32Array, a: number, b: number, table: Int32Array, mark: Int32Array, boss: Int32Array): void {
  const mask = table.length - 1;
  for (let t = a; t < b; t++)
    for (let c = t * 3; c < t * 3 + 3; c++) {
      const x = Math.round(v[c * 3] * 100);
      const y = Math.round(v[c * 3 + 1] * 100);
      const z = Math.round(v[c * 3 + 2] * 100);
      const m = Math.imul(x, 0x2c1b3c6d) ^ Math.imul(y + 7, 0x297a2d39) ^ Math.imul(z + 13, 0x1b56c4e9);
      let h = Math.imul(x, 73856093) ^ Math.imul(y, 19349663) ^ Math.imul(z, 83492791);
      h = (h ^ (h >>> 15)) & mask;
      mark[c] = m;
      for (;;) {
        const s = table[h];
        if (!s) {
          table[h] = c + 1;
          break;
        }
        if (mark[s - 1] === m) {
          boss[top(boss, t)] = top(boss, ((s - 1) / 3) | 0);
          break;
        }
        h = (h + 1) & mask;
      }
    }
}

function weigh(v: Float32Array, of: Int32Array, a: number, b: number, sum: Float64Array, lo: Float32Array, hi: Float32Array): void {
  for (let t = a; t < b; t++) {
    const g = of[t] * 3;
    const r = of[t] * 10;
    const o = t * 9;
    const ux = v[o + 3] - v[o];
    const uy = v[o + 4] - v[o + 1];
    const uz = v[o + 5] - v[o + 2];
    const wx = v[o + 6] - v[o];
    const wy = v[o + 7] - v[o + 1];
    const wz = v[o + 8] - v[o + 2];
    const cx = uy * wz - uz * wy;
    const cy = uz * wx - ux * wz;
    const cz = ux * wy - uy * wx;
    const w = Math.sqrt(cx * cx + cy * cy + cz * cz) / 6;
    for (let c = 0; c < 9; c += 3) {
      const x = v[o + c];
      const y = v[o + c + 1];
      const z = v[o + c + 2];
      if (x < lo[g]) lo[g] = x;
      if (y < lo[g + 1]) lo[g + 1] = y;
      if (z < lo[g + 2]) lo[g + 2] = z;
      if (x > hi[g]) hi[g] = x;
      if (y > hi[g + 1]) hi[g + 1] = y;
      if (z > hi[g + 2]) hi[g + 2] = z;
      sum[r] += w;
      sum[r + 1] += w * x;
      sum[r + 2] += w * y;
      sum[r + 3] += w * z;
      sum[r + 4] += w * x * x;
      sum[r + 5] += w * x * y;
      sum[r + 6] += w * x * z;
      sum[r + 7] += w * y * y;
      sum[r + 8] += w * y * z;
      sum[r + 9] += w * z * z;
    }
  }
}

/** The way each thing is longest, along its own axes (a leg that leans is as wide as it leans, seen from ours). The sums become middles. */
function longest(things: number, sum: Float64Array): Float64Array {
  const way = new Float64Array(things * 3);
  for (let r = 0; r < things; r++) {
    const o = r * 10;
    const a = sum[o];
    if (!(a > 0)) continue;
    const mx = (sum[o + 1] /= a);
    const my = (sum[o + 2] /= a);
    const mz = (sum[o + 3] /= a);
    const xx = sum[o + 4] / a - mx * mx;
    const xy = sum[o + 5] / a - mx * my;
    const xz = sum[o + 6] / a - mx * mz;
    const yy = sum[o + 7] / a - my * my;
    const yz = sum[o + 8] / a - my * mz;
    const zz = sum[o + 9] / a - mz * mz;
    // Whatever is multiplied by this often enough turns that way.
    let x = xx + 1e-3;
    let y = yy + 2e-3;
    let z = zz + 3e-3;
    for (let k = 0; k < 24; k++) {
      const x1 = xx * x + xy * y + xz * z;
      const y1 = xy * x + yy * y + yz * z;
      const z1 = xz * x + yz * y + zz * z;
      const l = Math.sqrt(x1 * x1 + y1 * y1 + z1 * z1) || 1;
      x = x1 / l;
      y = y1 / l;
      z = z1 / l;
    }
    way[r * 3] = x;
    way[r * 3 + 1] = y;
    way[r * 3 + 2] = z;
  }
  return way;
}

function widest(v: Float32Array, of: Int32Array, a: number, b: number, sum: Float64Array, way: Float64Array, far: Float32Array): void {
  for (let t = a; t < b; t++) {
    const r = of[t];
    const o = r * 10;
    const wx = way[r * 3];
    const wy = way[r * 3 + 1];
    const wz = way[r * 3 + 2];
    for (let c = t * 9; c < t * 9 + 9; c += 3) {
      const x = v[c] - sum[o + 1];
      const y = v[c + 1] - sum[o + 2];
      const z = v[c + 2] - sum[o + 3];
      const l = x * wx + y * wy + z * wz;
      const d = Math.sqrt((x - l * wx) ** 2 + (y - l * wy) ** 2 + (z - l * wz) ** 2);
      if (d > far[r]) far[r] = d;
    }
  }
}
