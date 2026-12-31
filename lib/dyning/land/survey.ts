/**
 * What the land is, cell by cell: how high it stands, where it is sand,
 * scrub or bare rock, and where the water runs down. The rules walk on it,
 * the ground is painted by it and the trees are planted by it, so it is
 * worked out once, here, and knows nothing of pictures.
 */
import { GRADING } from "../content/grading";
import { FALL, LIGHT } from "../content/places";
import { readPlane, type World } from "../sea/field";
import { grade } from "./grading";
import { atOnce, fbm, noise, ramp, type Work } from "./noise";
import { shoreWork } from "./shore";

/** What the ground is, cell by cell, over the whole world: bytes, 0..255. */
export type Survey = {
  n: number;
  cell: number;
  size: number;
  /** The drawn land, m. Above eight metres it is not world.height (see rained), and not where people have dug (content/grading.ts). */
  height: Float32Array;
  /** Metres to the waterline, positive on land. */
  shoreAt(x: number, z: number): number;
  /** The way to the nearest water, unit, and how steep the ground is (rise over run). */
  seaward(x: number, z: number, out: { x: number; z: number }): void;
  slopeAt(x: number, z: number): number;
  /** The drawn surface, m: a little smoother than the height map. */
  groundAt(x: number, z: number): number;
  /** The nearest height there is, m: rougher and quicker. */
  heightAt(x: number, z: number): number;
  sand: Uint8Array;
  scrub: Uint8Array;
  rock: Uint8Array;
  /** Built on or driven on: what grows by itself keeps out, the more the higher. */
  clear: Uint8Array;
  read(map: Uint8Array, x: number, z: number): number;
  /** Shade on the ground from what stands on it. planting.ts fills it in before the first frame. */
  cover: Uint8Array;
  /** Where the water runs down the mountain to the shower: x, y, z by threes, from the top. */
  stream: Float32Array;
};

const surveys = new WeakMap<World, Survey>();

/** Cubic B-spline weights: passes near the samples, with no kink anywhere. */
function spline(f: number, w: Float64Array): void {
  const g = 1 - f;
  w[0] = (g * g * g) / 6;
  w[1] = (4 - 6 * f * f + 3 * f * f * f) / 6;
  w[2] = (4 - 6 * g * g + 3 * g * g * g) / 6;
  w[3] = (f * f * f) / 6;
}

/**
 * What rain has done to the mountain. The height map gives its bulk; a few
 * million wet seasons gave it sharp ridges with deep valleys between, and
 * that is what one sees from the sea. Each round every spot drains to its
 * lowest neighbour, a spot that many others drain through is cut down, and
 * no valley side stands steeper than rock can. The top is harder than the
 * rest. Below eight metres nothing changes: the shore is what the waves
 * were worked out on, and what the rules use.
 */
function* rained(world: World): Work<Float32Array> {
  const { n, data: h } = world.height;
  const cell = world.size / n;
  const out = new Float32Array(h);
  // The part of the map with a mountain on it, at half the detail.
  let i0 = n;
  let i1 = 0;
  let j0 = n;
  let j1 = 0;
  let peak = 0;
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const y = h[j * n + i];
      if (y > h[peak]) peak = j * n + i;
      if (y < 12) continue;
      i0 = Math.min(i0, i);
      i1 = Math.max(i1, i);
      j0 = Math.min(j0, j);
      j1 = Math.max(j1, j);
    }
  if (h[peak] < 60) return out;
  yield;
  const oi = Math.max(0, i0 - 6);
  const oj = Math.max(0, j0 - 6);
  const w = ((Math.min(n, i1 + 6) - oi) >> 1) - 1;
  const d = ((Math.min(n, j1 + 6) - oj) >> 1) - 1;
  const dx = cell * 2;
  const was = new Float32Array(w * d);
  const now = new Float32Array(w * d);
  const hard = new Float32Array(w * d);
  const begin = (j: number) => {
    for (let i = 0; i < w; i++) {
      const q = (oj + j * 2) * n + oi + i * 2;
      const o = j * w + i;
      const y = (h[q] + h[q + 1] + h[q + n] + h[q + n + 1]) / 4;
      was[o] = y;
      hard[o] = ramp(150, 330, y);
      // Where the first drops went was chance.
      now[o] = y > 2 ? y + 26 * fbm((i * dx) / 150 + 11, (j * dx) / 150 + 5, 4) * ramp(8, 60, y) : y;
    }
  };
  for (let j = 0; j < d; j++) {
    begin(j);
    if (j % 48 === 47) yield;
  }

  const to = new Int32Array(w * d);
  const far = new Float32Array(w * d);
  const area = new Float32Array(w * d);
  const first = new Int32Array(w * d);
  const next = new Int32Array(w * d);
  const order = new Int32Array(w * d);
  const wait = new Int32Array(w * d);
  const way = [1, -1, w, -w, w + 1, w - 1, 1 - w, -1 - w];
  const rain = () => {
    first.fill(-1);
    let waiting = 0;
    for (let j = 1; j < d - 1; j++)
      for (let i = 1; i < w - 1; i++) {
        const o = j * w + i;
        const y = now[o];
        let down = 0;
        to[o] = o;
        if (y > 3)
          for (let e = 0; e < 8; e++) {
            const long = e < 4 ? dx : dx * Math.SQRT2;
            const fall = (y - now[o + way[e]]) / long;
            if (fall > down) {
              down = fall;
              to[o] = o + way[e];
              far[o] = long;
            }
          }
        if (to[o] === o) wait[waiting++] = o;
        else {
          next[o] = first[to[o]];
          first[to[o]] = o;
        }
      }
    // From the sea upwards, so that whatever a spot drains to has been seen to before it.
    let count = 0;
    while (waiting) {
      const o = wait[--waiting];
      order[count++] = o;
      for (let e = first[o]; e >= 0; e = next[e]) wait[waiting++] = e;
    }
    area.fill(dx * dx);
    for (let e = count - 1; e >= 0; e--) if (to[order[e]] !== order[e]) area[to[order[e]]] += area[order[e]];
    for (let e = 0; e < count; e++) {
      const o = order[e];
      const b = to[o];
      if (b === o) continue;
      const cut = (0.06 * (1 - 0.75 * hard[o]) * Math.sqrt(area[o])) / far[o];
      now[o] = Math.min((now[o] + cut * now[b]) / (1 + cut), now[b] + (1.25 + 1.2 * hard[o]) * far[o]);
    }
  };
  for (let round = 0; round < 16; round++) {
    rain();
    yield;
  }

  // The stacks out at sea have weather of their own: only what is one with the peak is cut.
  const main = new Uint8Array(w * d);
  let waiting = 0;
  wait[waiting++] = (((peak / n) | 0) - oj >> 1) * w + ((peak % n) - oi >> 1);
  while (waiting) {
    const o = wait[--waiting];
    if (main[o] || was[o] < 1) continue;
    const i = o % w;
    main[o] = 1;
    if (i < 1 || i > w - 2 || o < w || o >= w * (d - 1)) continue;
    for (let e = 0; e < 4; e++) wait[waiting++] = o + way[e];
  }
  yield;
  const gone = (o: number) => (main[o] ? was[o] - now[o] : 0);
  const settle = (j: number) => {
    for (let i = 0; i < w * 2 - 2; i++) {
      const q = (oj + j) * n + oi + i;
      const y = h[q];
      if (y < 8) continue;
      const u = Math.max(0, i / 2 - 0.25);
      const v = Math.max(0, j / 2 - 0.25);
      const o = (v | 0) * w + (u | 0);
      const fu = u - (u | 0);
      const fv = v - (v | 0);
      const cut = (gone(o) * (1 - fu) + gone(o + 1) * fu) * (1 - fv) + (gone(o + w) * (1 - fu) + gone(o + w + 1) * fu) * fv;
      out[q] = y - cut * ramp(8, 40, y) * (1 - 0.8 * ramp(250, 350, y));
    }
  };
  for (let j = 0; j < d * 2 - 2; j++) {
    settle(j);
    if (j % 128 === 127) yield;
  }
  return out;
}

/**
 * A shelf of rock for the shower to fall from. The height map has a low
 * shore there with a valley behind it: land, but nowhere a board or a wave
 * will ever be, so nobody else has to know.
 */
function shelve(h: Float32Array, n: number, cell: number): void {
  const half = (n * cell) / 2;
  const z0 = FALL.z + 21;
  const at = (v: number) => Math.floor((v + half) / cell);
  for (let j = at(z0 - 26); j <= at(z0 + 26); j++)
    for (let i = at(FALL.x - 40); i <= at(FALL.x + 40); i++) {
      const x = (i + 0.5) * cell - half;
      const z = (j + 0.5) * cell - half;
      const o = j * n + i;
      if (h[o] < 0.6) continue;
      const d = Math.hypot((x - FALL.x) / 33, (z - z0) / 21) + 0.12 * fbm(x / 12 + 3, z / 12, 2);
      const level = FALL.lip - 0.9 + (Math.abs(x - FALL.x) < 4 ? 0 : 2.2 * fbm(x / 15, z / 15 + 8, 2) - 0.04 * Math.abs(x - FALL.x));
      h[o] = Math.max(h[o], level * ramp(1, 0.7, d));
    }
}

export const surveyOf = (world: World): Survey => surveys.get(world) ?? atOnce(surveyWork(world));

export function* surveyWork(world: World): Work<Survey> {
  const had = surveys.get(world);
  if (had) return had;
  const n = world.height.n;
  const size = world.size;
  const cell = size / n;
  const h = yield* rained(world);
  if (h.length) shelve(h, n, cell);
  const clear = new Uint8Array(n * n);
  const moved = new Uint8Array(n * n);
  grade(h, n, cell, GRADING, clear, moved);
  yield;
  const shore = yield* shoreWork(world);
  const half = size / 2;
  const plane = { n: shore.n, data: shore.data };
  const shoreAt = (x: number, z: number) => readPlane(plane, size, x, z);
  const wx = new Float64Array(4);
  const wz = new Float64Array(4);
  const groundAt = (x: number, z: number): number => {
    const u = Math.min(n - 3, Math.max(1, (x + half) / cell - 0.5));
    const v = Math.min(n - 3, Math.max(1, (z + half) / cell - 0.5));
    const i = Math.floor(u);
    const j = Math.floor(v);
    spline(u - i, wx);
    spline(v - j, wz);
    let s = 0;
    for (let b = 0; b < 4; b++) {
      const o = (j - 1 + b) * n + i - 1;
      s += wz[b] * (wx[0] * h[o] + wx[1] * h[o + 1] + wx[2] * h[o + 2] + wx[3] * h[o + 3]);
    }
    return s;
  };

  // Down the mountain the way water goes: where it is steepest, with some of the way it had.
  const run: number[] = [];
  {
    let { x, z } = FALL.top as { x: number; z: number };
    let gx = 0;
    let gz = 0;
    for (let k = 0; k < 90; k++) {
      const y = groundAt(x, z);
      if (y < 14) break;
      run.push(x, y, z);
      const e = 5;
      const ax = groundAt(x - e, z) - groundAt(x + e, z);
      const az = groundAt(x, z - e) - groundAt(x, z + e);
      const l = Math.hypot(ax, az) || 1;
      if (k > 3 && l / (2 * e) < 0.3) break;
      gx = 0.55 * gx + ax / l;
      gz = 0.55 * gz + az / l;
      const m = Math.hypot(gx, gz) || 1;
      gx /= m;
      gz /= m;
      x += gx * 2.4;
      z += gz * 2.4;
    }
  }
  const stream = new Float32Array(run);
  yield;

  const sand: Uint8Array<ArrayBuffer> = new Uint8Array(n * n);
  const scrub: Uint8Array<ArrayBuffer> = new Uint8Array(n * n);
  const rock: Uint8Array<ArrayBuffer> = new Uint8Array(n * n);
  // Round the light it is short grass down to the rocks. Goats, or the keeper's idea of a view.
  const row = (j: number) => {
    for (let i = 2; i < n - 2; i++) {
      const o = j * n + i;
      const y = h[o];
      if (y < -4) continue;
      const x = (i + 0.5) * cell - half;
      const z = (j + 0.5) * cell - half;
      const sx = (h[o + 1] - h[o - 1]) / (2 * cell);
      const sz = (h[o + n] - h[o - n]) / (2 * cell);
      const s = Math.hypot(sx, sz);
      const off = shoreAt(x, z);
      const m = fbm(x / 33, z / 33, 3);
      // Up on the mountain only whole faces too steep for a root are bare: asked over a dozen metres, or the hill gets spots.
      const l = 2 * cell * 4;
      const wide = j > 5 && i > 5 && j < n - 6 && i < n - 6 ? Math.hypot(h[o + 4 + n] + h[o + 4 - n] - h[o - 4 + n] - h[o - 4 - n], h[o + 4 * n + 1] + h[o + 4 * n - 1] - h[o - 4 * n + 1] - h[o - 4 * n - 1]) / (2 * l) : s;
      const washed = ramp(34, 14, off) * ramp(17, 9, y);
      const bare = Math.max(ramp(1.34, 1.62, wide + 0.34 * fbm(x / 88 + 5, z / 88, 3) + 0.10 * m) * ramp(1.0, 1.3, s + 0.2 * m), washed * ramp(0.5, 0.82, s + 0.12 * m));
      // A steep coast has no beach: look a few steps inland.
      let wall = 0;
      if (y < 7 && off < 26) {
        for (let a = 0; a < 8; a++) {
          const q = o + Math.round(Math.cos((a * Math.PI) / 4) * 6) + n * Math.round(Math.sin((a * Math.PI) / 4) * 6);
          if (q > 0 && q < h.length && h[q] > wall) wall = h[q];
        }
        wall = ramp(4.4, 7.6, wall);
      }
      const b = Math.max(bare, wall * ramp(24, 10, off));
      // The islets are green to within a few steps of the water.
      const islet = z > 60 && x > 60;
      const d = ramp(3.3, 1.9, y + 0.9 * m) * ramp(0.5, 0.28, s) * (1 - wall) * (islet ? ramp(23, 13, off + 7 * m) : ramp(64, 44, off));
      const grazed = ramp(1.1, 0.88, Math.hypot((x - LIGHT.x + 4) / 102, (z - LIGHT.z - 27) / 74) + 0.34 * m);
      // Earth that has been moved is neither cliff nor beach yet: short grass.
      const dug = moved[o] / 255;
      rock[o] = 255 * b * (1 - 0.75 * dug);
      sand[o] = 255 * d * (1 - b);
      scrub[o] = 255 * ramp(islet ? 0.5 : 1.2, islet ? 1.1 : 2.3, y + 0.5 * m) * Math.max(grazed, ramp(7.5, 4.2, y + 1.6 * m)) * (1 - b);
      if (dug > 0 && y > 1) scrub[o] = Math.max(scrub[o], 255 * dug * (1 - d));
    }
  };
  for (let j = 2; j < n - 2; j++) {
    row(j);
    if (j % 16 === 15) yield;
  }

  // Where the stream runs nothing grows, and the rock is bare to both sides of it. The same at the lip.
  const bed = (x: number, z: number, wide: number) => {
    const k = Math.ceil((wide + 5) / cell);
    const ci = Math.floor((x + half) / cell);
    const cj = Math.floor((z + half) / cell);
    for (let j = Math.max(0, cj - k); j <= Math.min(n - 1, cj + k); j++)
      for (let i = Math.max(0, ci - k); i <= Math.min(n - 1, ci + k); i++) {
        const o = j * n + i;
        const px = (i + 0.5) * cell - half;
        const pz = (j + 0.5) * cell - half;
        const b = ramp(wide + 4, wide, Math.hypot(px - x, pz - z) + 3 * noise(px / 7, pz / 7));
        rock[o] = Math.max(rock[o], 255 * b);
        sand[o] *= 1 - b;
        scrub[o] *= 1 - b;
      }
  };
  for (let k = 0; k < stream.length; k += 3) bed(stream[k], stream[k + 2], 5.5);
  for (const dx of [-24, -16, -8, 0, 8, 16, 24]) bed(FALL.x + dx, FALL.z + 5, 6);

  const out: Survey = {
    n,
    cell,
    size,
    height: h,
    shoreAt,
    groundAt,
    heightAt(x, z) {
      const i = Math.floor((x + half) / cell);
      const j = Math.floor((z + half) / cell);
      return i < 0 || j < 0 || i >= n || j >= n ? -60 : h[j * n + i];
    },
    slopeAt(x, z) {
      const e = 3;
      return Math.hypot(groundAt(x + e, z) - groundAt(x - e, z), groundAt(x, z + e) - groundAt(x, z - e)) / (2 * e);
    },
    seaward(x, z, o) {
      const e = 14;
      const gx = shoreAt(x - e, z) - shoreAt(x + e, z);
      const gz = shoreAt(x, z - e) - shoreAt(x, z + e);
      const l = Math.hypot(gx, gz) || 1;
      o.x = gx / l;
      o.z = gz / l;
    },
    sand,
    scrub,
    rock,
    clear,
    read(map, x, z) {
      const i = Math.min(n - 1, Math.max(0, Math.floor((x + half) / cell)));
      const j = Math.min(n - 1, Math.max(0, Math.floor((z + half) / cell)));
      return map[j * n + i] / 255;
    },
    cover: new Uint8Array(n * n),
    stream,
  };
  // Two may have been at it at once, by turns: everybody has to end up with the same one.
  const other = surveys.get(world);
  if (other) return other;
  surveys.set(world, out);
  return out;
}
