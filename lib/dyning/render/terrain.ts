/**
 * The ground: one square of world, drawn finer the nearer it is.
 *
 * There is one small grid of quads and it is drawn many times in a single
 * call, each copy laid over a square of the height map. Near squares are
 * small, far ones big, and a vertex slides onto its coarser neighbour's
 * line before the switch, so there is no crack to hide and nothing pops.
 *
 * What the ground is made of is decided once (survey) from the height map
 * and read by everybody: this shader paints by it and planting.ts plants
 * by it, so palms stand on the beach that is drawn. Near the eye the
 * jungle floor is dark litter for real trees to stand on; far away it is
 * painted as treetops, and there the ground itself bulges up like them.
 */
import * as THREE from "three";
import { BUILDINGS, FALL } from "../content/places";
import { readPlane, type World } from "../sea/field";
import type { Light, QualityTier } from "../types";
import { dress } from "./light";
import { SEABED_GLSL, SEABED_UNIFORMS, atOnce, dice, fbm, noise, ramp, seabedWork, shoreWork, type Work } from "./seabed";

// ---------------------------------------------------------------- the survey

/** What the ground is, cell by cell, over the whole world: bytes, 0..255. */
export type Survey = {
  n: number;
  cell: number;
  size: number;
  /** The drawn land, m. Above eight metres it is not world.height: see rained(). */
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
  const tower = BUILDINGS.find((b) => b.node === "lighthouse");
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
      const grazed = tower ? ramp(1.1, 0.88, Math.hypot((x - tower.x + 4) / 102, (z - tower.z - 27) / 74) + 0.34 * m) : 0;
      rock[o] = 255 * b;
      sand[o] = 255 * d * (1 - b);
      scrub[o] = 255 * ramp(islet ? 0.5 : 1.2, islet ? 1.1 : 2.3, y + 0.5 * m) * Math.max(grazed, ramp(7.5, 4.2, y + 1.6 * m)) * (1 - b);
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

// ---------------------------------------------------------------- textures

function mipped(px: Uint8Array<ArrayBuffer>, n: number, wrap: THREE.Wrapping, aniso = 1): THREE.DataTexture {
  const t = new THREE.DataTexture(px, n, n);
  t.wrapS = t.wrapT = wrap;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = aniso;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}

/** The height map in two halves that add up: one half float has a quarter of a metre of steps up on the peak. */
function* landTexture(s: Survey): Work<THREE.DataTexture> {
  const { n, height: data } = s;
  const { toHalfFloat, fromHalfFloat } = THREE.DataUtils;
  const px = new Uint16Array(n * n * 2);
  const row = (j: number) => {
    for (let i = j * n; i < j * n + n; i++) {
      const hi = toHalfFloat(data[i]);
      px[i * 2] = hi;
      px[i * 2 + 1] = toHalfFloat(data[i] - fromHalfFloat(hi));
    }
  };
  for (let j = 0; j < n; j++) {
    row(j);
    if (j % 128 === 127) yield;
  }
  const t = new THREE.DataTexture(px, n, n, THREE.RGFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
}

/** Normals, how much sky each spot sees, and whether it is a back or a hollow. */
function* groundTexture(s: Survey): Work<THREE.DataTexture> {
  const { n, cell, height: h } = s;
  // The same land, blurred by halving: a spot lower than its surroundings sees less sky.
  const levels: { n: number; d: Float32Array }[] = [];
  let from: Float32Array = h;
  let m = n;
  for (let l = 0; l < 6; l++) {
    const k = m >> 1;
    const d = new Float32Array(k * k);
    for (let y = 0; y < k; y++)
      for (let x = 0; x < k; x++) {
        const o = y * 2 * m + x * 2;
        d[y * k + x] = (Math.max(0, from[o]) + Math.max(0, from[o + 1]) + Math.max(0, from[o + m]) + Math.max(0, from[o + m + 1])) / 4;
      }
    levels.push({ n: k, d });
    from = d;
    m = k;
  }
  const blurred = (l: number, i: number, j: number): number => {
    const { n: k, d } = levels[l];
    const u = Math.min(k - 1.001, Math.max(0, ((i + 0.5) * k) / n - 0.5));
    const v = Math.min(k - 1.001, Math.max(0, ((j + 0.5) * k) / n - 0.5));
    const a = u | 0;
    const b = v | 0;
    const o = b * k + a;
    const fu = u - a;
    const fv = v - b;
    return (d[o] * (1 - fu) + d[o + 1] * fu) * (1 - fv) + (d[o + k] * (1 - fu) + d[o + k + 1] * fu) * fv;
  };
  yield;
  const px = new Uint8Array(n * n * 4);
  const row = (j: number) => {
    for (let i = 0; i < n; i++) {
      const o = j * n + i;
      const w = o - (i > 0 ? 1 : 0);
      const e = o + (i < n - 1 ? 1 : 0);
      const u = o - (j > 0 ? n : 0);
      const d = o + (j < n - 1 ? n : 0);
      const gx = (h[e] - h[w]) / (2 * cell);
      const gz = (h[d] - h[u]) / (2 * cell);
      const l = 1 / Math.sqrt(gx * gx + gz * gz + 1);
      const k = o * 4;
      px[k] = 127.5 - 127 * gx * l;
      px[k + 1] = 127.5 - 127 * gz * l;
      if (h[o] < -2) {
        px[k + 2] = 255;
        px[k + 3] = 128;
        continue;
      }
      const y = Math.max(0, h[o]);
      let shut = 0;
      for (let q = 1; q < 5; q++) shut += Math.max(0, (blurred(q, i, j) - y) / (cell * (2 << q))) * (q < 3 ? 1.1 : 0.9);
      px[k + 2] = 255 / (1 + 1.7 * shut);
      px[k + 3] = 128 + 127 * Math.max(-1, Math.min(1, (y - blurred(2, i, j)) / 7));
    }
  };
  for (let j = 0; j < n; j++) {
    row(j);
    if (j % 32 === 31) yield;
  }
  return mipped(px, n, THREE.ClampToEdgeWrapping, 4);
}

function zoneTexture(s: Survey): THREE.DataTexture {
  const px = new Uint8Array(s.n * s.n * 4);
  for (let i = 0, k = 0; i < s.n * s.n; i++, k += 4) {
    px[k] = s.sand[i];
    px[k + 1] = s.scrub[i];
    px[k + 2] = s.rock[i];
    px[k + 3] = s.cover[i];
  }
  return mipped(px, s.n, THREE.ClampToEdgeWrapping, 2);
}

/** From a height that repeats: its slopes in rg, itself in b, and one more number in a. */
export function* reliefTexture(n: number, height: Float32Array, more: Float32Array, k: number): Work<THREE.DataTexture> {
  const px = new Uint8Array(n * n * 4);
  const byte = (v: number) => Math.min(255, Math.max(0, v * 255));
  const row = (y: number) => {
    for (let x = 0; x < n; x++) {
      const o = y * n + x;
      const gx = height[y * n + ((x + 1) % n)] - height[y * n + ((x + n - 1) % n)];
      const gy = height[((y + 1) % n) * n + x] - height[((y + n - 1) % n) * n + x];
      const l = 1 / Math.sqrt(gx * gx * k * k + gy * gy * k * k + 1);
      px[o * 4] = byte(0.5 - 0.5 * gx * k * l);
      px[o * 4 + 1] = byte(0.5 - 0.5 * gy * k * l);
      px[o * 4 + 2] = byte(height[o]);
      px[o * 4 + 3] = byte(more[o]);
    }
  };
  for (let y = 0; y < n; y++) {
    row(y);
    if (y % 128 === 127) yield;
  }
  return mipped(px, n, THREE.RepeatWrapping, 4);
}

/**
 * Basalt: flows lying on each other, each cracked into columns as it cooled.
 * v is up. A column runs the height of its flow; its top has crumbled, and
 * under the next flow's foot there is a dark undercut.
 */
function* rockTexture(): Work<THREE.DataTexture> {
  const n = 512;
  const FLOWS = 4;
  const ACROSS = 15;
  /** Where each flow ends, as a share of the tile: thick ones and thin ones. */
  const ends = [0.36, 0.52, 0.83, 1];
  const r = dice(99);
  const cols = Array.from({ length: FLOWS * ACROSS }, () => [r(), r(), r(), r()] as const);
  const height = new Float32Array(n * n);
  const stain = new Float32Array(n * n);
  const line = (y: number) => {
    for (let x = 0; x < n; x++) {
      const u = x / n;
      const v = y / n;
      const slow = fbm(u * 4 + 3, v * 4 + 8, 3, 4);
      // The flows are no shelves: they sag and pinch.
      let level = v + 0.13 * fbm(u * 4 + 9, v * 2 + 1, 3, 4) + 0.02 * noise(u * 16, 4.5, 16);
      level -= Math.floor(level);
      let row = 0;
      while (level > ends[row]) row++;
      const from = row ? ends[row - 1] : 0;
      const f = (level - from) / (ends[row] - from);
      // Metres above the foot of the flow, whatever its height.
      const rise = (level - from) * 21;
      const px = u * ACROSS + 0.55 * slow + 0.16 * noise(u * 8 + 3, v * 16, 16) + row * 0.37;
      const cx = Math.floor(px);
      let f1 = 9;
      let f2 = 9;
      let mine = cols[0];
      for (let a = -1; a <= 1; a++) {
        const c = cols[row * ACROSS + ((((cx + a) % ACROSS) + ACROSS) % ACROSS)];
        const d = Math.abs(cx + a + 0.18 + 0.64 * c[0] - px) * (0.8 + 0.5 * c[3]);
        if (d < f1) {
          f2 = f1;
          f1 = d;
          mine = c;
        } else if (d < f2) f2 = d;
      }
      // Some joints are open, most are a line, some have grown shut.
      const joint = 1 - ramp(0.02 + 0.16 * mine[1], 0, f2 - f1) * ramp(-0.35, 0.3, noise(u * 16 + 60, v * 8 + 7, 16));
      const crumbled = ramp(0.99, 0.66 + 0.28 * mine[2], f);
      // The undercut comes and goes along the ledge: a line that never breaks is a drawing of a cliff.
      const under = Math.max(ramp(0, 0.7, rise), 0.5 + 0.5 * ramp(-0.42, -0.02, noise(u * 11 + 33, row * 3.7, 11)));
      const rough = fbm(u * 32, v * 16, 4, 32);
      const cross = 1 - 0.5 * ramp(0.05, 0, Math.abs(((v * 7 + mine[3] * 5) % 1) - 0.5)) * ramp(0.55, 0.8, mine[1]);
      height[y * n + x] = Math.min(1, Math.max(0, 0.08 + (0.20 + 0.24 * mine[2] + 0.18 * crumbled) * under * (0.42 + 0.58 * joint) * (0.8 + 0.2 * cross) + 0.17 * rough + 0.22 * slow + 0.16 * under));
      // Water runs down and leaves its colour.
      stain[y * n + x] = 0.5 + 0.5 * fbm(u * 16 + 40, v * 2 + 2, 4, 16);
    }
  };
  for (let y = 0; y < n; y++) {
    line(y);
    if (y % 16 === 15) yield;
  }
  return yield* reliefTexture(n, height, stain, 5.5);
}

/** Treetops from above, for hills too far away to plant: crowns of leaf, each with a number of its own for its colour. */
function* crownTexture(): Work<THREE.DataTexture> {
  const n = 512;
  const r = dice(41);
  const height = new Float32Array(n * n);
  const id = new Float32Array(n * n);
  const lump = new Float32Array(n * n);
  for (let y = 0; y < n; y++) {
    for (let x = 0; x < n; x++) lump[y * n + x] = fbm((x / n) * 32, (y / n) * 32, 3, 32);
    if (y % 32 === 31) yield;
  }
  // How far and which way every spot is from the middle of a crown: asked a million times over.
  const M = 56;
  const S = M * 2 + 1;
  const dist = new Float32Array(S * S);
  const turnAt = new Float32Array(S * S);
  for (let y = -M; y <= M; y++)
    for (let x = -M; x <= M; x++) {
      dist[(y + M) * S + x + M] = Math.sqrt(x * x + y * y);
      turnAt[(y + M) * S + x + M] = Math.atan2(y, x);
    }
  const crown = () => {
    const cx = Math.round(r() * n);
    const cy = Math.round(r() * n);
    const rad = 15 + 22 * r() * r() + 6 * r();
    const top = 0.42 + 0.5 * (rad / 43) + 0.14 * r();
    const mine = r();
    const lobes = 3 + Math.floor(r() * 4);
    const turn = r() * 7;
    const R = Math.min(M, Math.ceil(rad * 1.2));
    for (let y = -R; y <= R; y++)
      for (let x = -R; x <= R; x++) {
        const k = (y + M) * S + x + M;
        if (dist[k] > rad * 1.29) continue;
        const o = ((cy + y + n) % n) * n + ((cx + x + n) % n);
        const q = dist[k] / (rad * (1 + 0.13 * Math.sin(turnAt[k] * lobes + turn) + 0.16 * lump[o]));
        if (q >= 1) continue;
        const v = top * (Math.pow(1 - q * q, 0.6) * 0.86 + 0.14 + 0.2 * lump[o]) - 0.1;
        if (v > height[o]) {
          height[o] = v;
          id[o] = mine;
        }
      }
  };
  for (let k = 0; k < 330; k++) {
    crown();
    if (k % 24 === 23) yield;
  }
  return yield* reliefTexture(n, height, id, 13);
}

// ---------------------------------------------------------------- the shader

/** Where the painted treetops take over from the planted ones, m. Shared: planting.ts fades the other way. */
export const FOREST = { uForest: { value: new THREE.Vector2(620, 860) } };

/** How much of the sun reaches each spot past the mountains, over the whole world: r. Read with SHADE_GLSL. */
export const SHADE = {
  uShade: { value: null as THREE.Texture | null },
  uShadeSize: { value: 3072 },
};
/**
 *   float dyShade(vec2 xz)
 * 1 in the sun, 0 behind a mountain, a little less than 1 under a passing cloud. Comes after AIR_GLSL (it reads uTime).
 *   vec3 dyMoon(vec3 albedo)
 * By moonlight an eye hardly sees colour: what is left of it, and that cooler.
 */
export const SHADE_GLSL = /* glsl */ `
uniform sampler2D uShade; uniform float uShadeSize;
vec3 dyMoon(vec3 c) { return mix(c, dot(c, vec3(0.30, 0.58, 0.12)) * vec3(0.80, 0.98, 1.28), uNight * 0.5); }
float dyShade(vec2 xz) {
  // Fair-weather clouds, sailing with the trades: big soft patches, so that a hillside is never all one light.
  vec2 p = xz - vec2(-3.4, 3.4) * uTime;
  float c = sin(p.x * 0.0061 + 1.7 * sin(p.y * 0.0043 + 0.7)) + sin(p.y * 0.0071 + 1.4 * sin(p.x * 0.0052 + 2.0)) + 0.4 * sin((p.x + p.y) * 0.017);
  return textureLod(uShade, xz / uShadeSize + 0.5, 0.0).r * mix(0.62, 1.0, smoothstep(-1.9, -0.8, c));
}
`;

/** The ground's own map: its slope in rg, how much sky it sees in b, back or hollow in a. The trees read it too. */
export const LAND = { uGround: { value: null as THREE.Texture | null }, uLandSize: { value: 3072 } };

/**
 *   vec3 dyWood(float l, float hue)
 * The colour of a treetop, painted or planted. l: 0 down in it, 1 at its lit tips. hue: 0 old and cool, 1 young and warm.
 */
export const WOOD_GLSL = /* glsl */ `
vec3 dyWood(float l, float hue) {
  vec3 a = mix(vec3(0.0100, 0.0400, 0.0150), vec3(0.0240, 0.0520, 0.0090), hue);
  vec3 b = mix(vec3(0.0400, 0.1420, 0.0330), vec3(0.1060, 0.2000, 0.0240), hue);
  vec3 c = mix(vec3(0.1450, 0.3150, 0.0540), vec3(0.3250, 0.4100, 0.0520), hue);
  return l < 0.5 ? mix(a, b, l * 2.0) : mix(b, c, l * 2.0 - 1.0);
}
`;

/** The island's own rock, for the ground, the loose stones and the arch alike. */
export const STONE = { uRock: { value: null as THREE.Texture | null } };
/**
 *   Stone dyStone(vec3 P, vec3 N, vec3 dx, vec3 dy, float S, float slow, float close)
 * What rock looks like at world spot P that faces N. dx, dy: how P changes from pixel to pixel. S: 1 / metres to a
 * tile. slow: some slow noise, -0.5..0.5. close: 1 near by, 0 where the fine grain can no longer be seen.
 */
export const STONE_GLSL = /* glsl */ `
uniform sampler2D uRock;
struct Stone { vec3 col; vec3 n; float wet; float moss; };
Stone dyStone(vec3 P, vec3 N, vec3 dx, vec3 dy, float S, float slow, float close) {
  Stone o;
  vec3 w = pow(abs(N), vec3(4.0)); w.y *= 0.8; w /= w.x + w.y + w.z;
  vec4 a = textureGrad(uRock, P.zy * S, dx.zy * S, dy.zy * S);
  vec4 b = textureGrad(uRock, P.xy * S + 0.37, dx.xy * S, dy.xy * S);
  vec4 c = textureGrad(uRock, P.xz * S * 1.7, dx.xz * S * 1.7, dy.xz * S * 1.7);
  float h = a.b * w.x + b.b * w.z + (c.b * 0.6 + 0.2) * w.y; float stain = a.a * w.x + b.a * w.z + c.a * w.y;
  vec3 bump = vec3(0.0, a.y - 0.5, a.x - 0.5) * w.x + vec3(b.x - 0.5, b.y - 0.5, 0.0) * w.z + vec3(c.x - 0.5, 0.0, c.y - 0.5) * w.y * 0.6;
  // Flutes one sees from across the bay, ledges one does not.
  bump.y *= mix(0.4, 1.0, close);
  o.n = normalize(N + bump * mix(1.6, 2.5, close));
  // Warm grey-brown, never blue: old lava with iron in it. Whole stretches are lighter or darker than the next.
  o.col = mix(vec3(0.060, 0.055, 0.050), vec3(0.229, 0.206, 0.174), smoothstep(0.12, 0.80, h + slow * 0.45));
  o.col = mix(o.col, vec3(0.225, 0.150, 0.092), smoothstep(0.56, 0.80, stain + slow * 0.25) * 0.42);
  o.col = mix(o.col, vec3(0.245, 0.236, 0.210), smoothstep(0.42, 0.24, stain) * 0.35);
  // Joints and undercuts hold the shade. From across the bay they would be a drawing of a rock, so there they are only a tone.
  o.col *= mix(0.66, 0.34, close) + mix(0.44, 0.86, close) * smoothstep(0.10, 0.52, h);
  // Where rain runs down, a dark stripe.
  o.col *= 1.0 - 0.42 * smoothstep(0.50, 0.30, stain - slow * 0.3) * (1.0 - w.y);
  // Green wherever there is a ledge to sit on, more of it higher up and out of the salt, and most of it on the north side, which the sun never dries.
  float damp = smoothstep(-0.05, -0.65, N.z);
  o.moss = smoothstep(0.40, 0.66, o.n.y * 0.72 + (stain - 0.5) * 0.55 + slow * 0.5 + (h - 0.4) * 0.35 + damp * 0.36 * smoothstep(0.36, 0.68, stain)) * smoothstep(2.5, 9.0, P.y);
  o.col = mix(o.col, mix(vec3(0.070, 0.120, 0.020), vec3(0.200, 0.245, 0.044), smoothstep(0.2, 0.8, h + slow)), o.moss * 0.88);
  // Black where the sea keeps it wet, a pale line of salt above.
  float sea = P.y - 1.35 - slow * 1.7;
  o.col = mix(o.col, o.col * 1.3 + 0.035, exp(-sea * sea * 1.3) * 0.5);
  o.wet = 1.0 - smoothstep(-0.95, 0.10, sea);
  o.col *= mix(1.0, 0.34, o.wet);
  return o;
}
`;

const LAND_GLSL = /* glsl */ `
uniform highp sampler2D uLand; uniform float uLandSize; uniform float uLandN;
float dyLandPlain(vec2 xz) { vec2 t = textureLod(uLand, xz / uLandSize + 0.5, 0.0).rg; return t.x + t.y; }
// A cubic spline in four reads: the same curve as surveyOf().groundAt.
float dyLand(vec2 xz) {
  vec2 u = (xz / uLandSize + 0.5) * uLandN - 0.5; vec2 i = floor(u); vec2 f = u - i; vec2 g = 1.0 - f;
  vec2 w0 = g * g * g / 6.0; vec2 w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
  vec2 w3 = f * f * f / 6.0; vec2 w2 = 1.0 - w0 - w1 - w3;
  vec2 a = w0 + w1; vec2 b = w2 + w3;
  vec2 p = (i - 0.5 + w1 / a) / uLandN; vec2 q = (i + 1.5 + w3 / b) / uLandN;
  vec2 s = a.y * (a.x * textureLod(uLand, p, 0.0).rg + b.x * textureLod(uLand, vec2(q.x, p.y), 0.0).rg)
         + b.y * (a.x * textureLod(uLand, vec2(p.x, q.y), 0.0).rg + b.x * textureLod(uLand, q, 0.0).rg);
  return s.x + s.y;
}
`;

const VERTEX_HEAD = /* glsl */ `
attribute vec4 aNode;
uniform vec3 uEye; uniform vec2 uForest; uniform float uQuads;
uniform sampler2D uZone; uniform sampler2D uCrown;
varying vec3 vP;
${LAND_GLSL}
`;

const VERTEX_BODY = /* glsl */ `
  vec2 at = aNode.xy + position.xz * (aNode.z / uQuads);
  float seen = distance(uEye, vec3(at.x, dyLandPlain(at), at.y));
  // Odd vertices slide onto the even ones before the coarser square takes over.
  at -= mod(position.xz, 2.0) * (aNode.z / uQuads) * clamp((seen / aNode.w - 0.74) * 4.2, 0.0, 1.0);
  transformed = vec3(at.x, dyLand(at), at.y);
  // Far hills stand up as high as their trees. Asked again from where the vertex ended up, or two squares would disagree.
  float wood = smoothstep(uForest.x, uForest.y, distance(uEye, transformed));
  if (wood > 0.0) {
    vec4 z = textureLod(uZone, at / uLandSize + 0.5, 0.0);
    float trees = smoothstep(0.62, 0.2, max(max(z.r, z.b), z.g)) * smoothstep(2.4, 5.0, transformed.y);
    transformed.y += wood * trees * (2.5 + 7.0 * textureLod(uCrown, at * ${(1 / 88).toFixed(6)}, 1.0).b);
  }
  vP = transformed;
  transformed.y -= position.y * aNode.z * 0.09;
`;

const FRAGMENT_HEAD = /* glsl */ `
varying vec3 vP;
uniform vec3 uEye; uniform vec2 uForest; uniform float uSwash;
uniform sampler2D uGround; uniform sampler2D uZone; uniform sampler2D uCrown; uniform float uLandSize;
${SHADE_GLSL}
${WOOD_GLSL}
${STONE_GLSL}
${SEABED_GLSL}
`;

const FRAGMENT_BODY = /* glsl */ `
  vec3 P = vP; float away = distance(uEye, P);
  vec2 landUv = P.xz / uLandSize + 0.5;
  vec4 G = texture(uGround, landUv); vec4 Z = texture(uZone, landUv);
  vec3 N = vec3(G.x * 2.0 - 1.0, 0.0, G.y * 2.0 - 1.0); N.y = sqrt(max(0.03, 1.0 - dot(N.xz, N.xz)));
  vec3 flatN = N;
  float open = G.z; float back = G.a * 2.0 - 1.0; float gloss = 0.0; float leaf = 0.0;
  vec3 dPx = dFdx(P); vec3 dPy = dFdy(P);
  float n1 = texture(uBedTile, P.xz * 0.0163).b - 0.5;
  vec4 t2 = texture(uBedTile, P.zx * 0.131 + 0.3);
  // The small tile shows its seams from a hill away: by then it has done its work.
  float close = 1.0 - smoothstep(40.0, 170.0, away);
  float n2 = (t2.b - 0.5) * close;
  float rough = n1 * 0.5 + n2 * 0.5;

  float rock = smoothstep(0.40, 0.60, Z.b + rough * 0.8);
  float sand = smoothstep(0.38, 0.62, Z.r + rough) * (1.0 - rock);
  float scrub = smoothstep(0.30, 0.70, Z.g + rough * 1.3) * (1.0 - rock) * (1.0 - sand);
  float wood = (1.0 - rock) * (1.0 - sand) * (1.0 - scrub);

  // Sand: gold where it is dry, dark and shining where the last wave reached.
  float grain = texture(uBedTile, P.xz * 0.53).a;
  vec3 dry = mix(vec3(0.70, 0.50, 0.275), vec3(0.83, 0.655, 0.425), clamp(0.5 + n1 * 1.7 + n2 * 0.5, 0.0, 1.0)) * (0.87 + 0.26 * grain);
  // The tide's mark: a broken line of weed and bits.
  float tide = P.y - 1.02 - n1 * 0.55 - n2 * 0.22;
  dry = mix(dry, vec3(0.13, 0.085, 0.045), exp(-tide * tide * 85.0) * smoothstep(0.50, 0.66, t2.r * 0.6 + grain * 0.4) * 0.75);
  float wet = 1.0 - smoothstep(0.10, 0.52, P.y - uSwash + n1 * 0.32 + n2 * 0.1);
  vec3 ground = dry * mix(vec3(1.0), vec3(0.47, 0.405, 0.345), wet);
  gloss = wet * sand;

  vec3 turf = mix(vec3(0.185, 0.235, 0.050), vec3(0.42, 0.365, 0.135), smoothstep(0.42, 0.66, 0.5 + n2 + n1 * 0.9)) * (0.62 + 0.7 * grain);
  vec3 litter = mix(vec3(0.060, 0.058, 0.024), vec3(0.075, 0.105, 0.026), smoothstep(0.38, 0.62, 0.5 + n2 + n1 * 0.6)) * (0.6 + 0.7 * grain);
  vec3 col = ground * sand + turf * scrub + litter * wood;

  // Leaves, painted: undergrowth under the nearest trees, treetops from a hill away. Real trees stand in front of it: planting.ts.
  float far = smoothstep(uForest.x, uForest.y, away) * smoothstep(1.6, 4.2, P.y);
  // Low scrub runs together into bushes; the grass on the headland stays grass, but it stands in tufts.
  float tops = max(far, 0.92 * smoothstep(16.0, 62.0, away)) * max(wood, scrub * mix(0.42, 0.8, smoothstep(8.6, 6.0, P.y)) * smoothstep(60.0, 200.0, away));
  if (tops > 0.004) {
    // On a steep hill they would be drawn out: read them from the side they face instead.
    bool ew = abs(N.x) > abs(N.z); float upright = smoothstep(0.78, 0.60, N.y);
    float hill = smoothstep(130.0, 260.0, away) * (1.0 - step(wood, scrub)); // out in the open it is always bushes
    vec4 c = vec4(0.0);
    for (int i = 0; i < 2; i++) {
      float share = i == 0 ? hill : 1.0 - hill;
      if (share < 0.004) continue;
      float k = i == 0 ? ${(1 / 88).toFixed(6)} : ${(1 / 23).toFixed(6)};
      vec4 a = textureGrad(uCrown, P.xz * k, dPx.xz * k, dPy.xz * k);
      vec4 b = textureGrad(uCrown, (ew ? P.zy : P.xy) * k * 1.2, (ew ? dPx.zy : dPx.xy) * k * 1.2, (ew ? dPy.zy : dPy.xy) * k * 1.2);
      c += share * mix(a, b, upright);
    }
    // Whole hillsides are one kind of green, and in each no two trees are quite alike.
    // As the planted ones are (hueAt in planting.ts): it changes over a hillside, not every few steps, or the hill wears camouflage.
    float slow = texture(uBedTile, P.xz * 0.0043 + 0.21).b - 0.5;
    float hue = clamp(0.36 + slow * 0.9 + n1 * 0.45 + back * 0.20 + (c.a - 0.5) * 0.44, 0.0, 1.0);
    // Between two crowns it is dark, and from across the bay that is what says forest.
    float up = smoothstep(0.12, 0.74, c.b);
    vec3 crown = dyWood(0.03 + 0.75 * up + (c.a - 0.5) * 0.16, hue) * mix(vec3(1.0), vec3(0.86, 0.91, 1.04), hill);
    col = mix(col, crown, tops);
    N = normalize(N + vec3(c.x - 0.5, 0.0, c.y - 0.5) * mix(1.5, 2.3, hill) * tops);
    leaf = tops * smoothstep(0.1, 0.6, c.b);
    open *= mix(1.0, 0.42 + 0.58 * smoothstep(0.05, 0.55, c.b), tops);
  }

  if (rock > 0.004) {
    // From across the bay the joints of a flow are too small to see, and would show as a grid: there it is whole buttresses.
    float big = smoothstep(150.0, 380.0, away);
    Stone st;
    if (big < 1.0) st = dyStone(P, flatN, dPx, dPy, 0.038, n1, 1.0 - smoothstep(60.0, 320.0, away));
    if (big > 0.0) {
      Stone far_ = dyStone(P, flatN, dPx, dPy, 0.0105, n1, 0.0);
      if (big < 1.0) {
        st.col = mix(st.col, far_.col, big); st.n = normalize(mix(st.n, far_.n, big)); st.wet = mix(st.wet, far_.wet, big);
      } else st = far_;
    }
    col = mix(col, st.col, rock);
    N = normalize(mix(N, st.n, rock));
    gloss = max(gloss, st.wet * rock * 0.45);
  }

  // Shade under what stands here, more of it on the side away from the sun.
  float cover = Z.a * 0.55 + texture(uZone, landUv + uSunDir.xz / max(uSunDir.y, 0.22) * 5.0 / uLandSize).a * 0.75;
  float shadeHere = 1.0 - clamp(cover, 0.0, 0.94) * (1.0 - far) * (1.0 - rock * 0.6);

  if (P.y < 0.5) {
    vec3 bed = dySeabed(P.xz, P.y);
    float under = 1.0 - smoothstep(-0.25, 0.32, P.y + rough * 0.3);
    col = mix(col, bed, under * (1.0 - rock * smoothstep(-2.5, 0.0, P.y)));
    N = normalize(mix(N, flatN, under));
    gloss *= smoothstep(-0.4, 0.05, P.y);
    shadeHere = mix(shadeHere, 1.0, under);
  }
  diffuseColor.rgb = dyMoon(col);
`;

/** After three has added up its lights: what stands in the way of them, and what shines. */
const FRAGMENT_LIGHT = /* glsl */ `
  float sunHere = dyShade(P.xz);
  reflectedLight.directDiffuse *= sunHere * shadeHere;
  reflectedLight.indirectDiffuse *= open * mix(0.45, 1.0, shadeHere);
  vec3 toEye = (uEye - P) / max(away, 1e-3);
  #if NUM_DIR_LIGHTS > 0
  if (leaf > 0.0) {
    // Leaves against the light glow.
    vec3 sunV = directionalLights[0].direction;
    float through = pow(max(dot(-normalize(vViewPosition), sunV), 0.0), 4.0) * 0.9 + 0.10;
    reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.25, 1.15, 0.5) * directionalLights[0].color * RECIPROCAL_PI * through * leaf * sunHere * 0.6;
  }
  #endif
  if (gloss > 0.01) {
    // Water lies over the cracks: it shines the way the ground lies, not the way each crack does.
    vec3 film = normalize(mix(flatN, N, 0.35)); float c = max(dot(film, toEye), 0.0);
    vec3 r = reflect(-toEye, film); r.y = abs(r.y);
    totalEmissiveRadiance += dySky(r, 0.4) * (0.02 + 0.7 * pow(1.0 - c, 5.0)) * gloss * open
      + uSun * pow(max(dot(r, uSunDir), 0.0), 60.0) * 0.5 * gloss * sunHere;
  }
`;

// ---------------------------------------------------------------- shade

/**
 * Who stands in the mountain's shadow. The sun moves slowly and shadows
 * this long are soft, so a coarse map is enough, worked out a few rows a
 * frame and eased towards the new answer.
 */
function makeShade(s: Survey) {
  const n = 256;
  const cell = s.size / n;
  const k = s.n / n;
  const h = new Float32Array(n * n);
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      let top = -64;
      for (let b = 0; b < k; b++) for (let a = 0; a < k; a++) top = Math.max(top, s.height[(j * k + b) * s.n + i * k + a]);
      h[j * n + i] = Math.max(0, top);
    }
  const px = new Uint8Array(n * n).fill(255);
  const tex = new THREE.DataTexture(px, n, n, THREE.RedFormat, THREE.UnsignedByteType);
  tex.minFilter = tex.magFilter = THREE.LinearFilter;
  tex.unpackAlignment = 1;
  tex.needsUpdate = true;
  let row = 0;
  /** 2: nothing has been worked out yet. 1: the light stands somewhere else now, and `left` rows still have the old answer. */
  let rough = 2;
  let left = 0;
  const at = new THREE.Vector3(0, -9, 0);
  const sun = new THREE.Vector3();
  return {
    tex,
    /** Do some of it: all of it the first time. */
    update(dir: readonly [number, number, number]) {
      sun.set(dir[0], dir[1], dir[2]).normalize();
      const turned = sun.distanceTo(at);
      // The hour has jumped, or the moon has taken over from the sun: a sixteenth of the map each frame, or that one frame would be a stumble.
      // And if it jumps again before that is done (somebody drags the hour), from the start: half a map of each would be stripes.
      if (rough < 2 && turned > 0.35) {
        rough = 1;
        left = n;
        at.copy(sun);
      }
      const rows = rough === 2 ? n : rough === 1 ? 16 : 6;
      const flat = Math.hypot(sun.x, sun.z);
      const dx = sun.x / (flat || 1);
      const dz = sun.z / (flat || 1);
      const rise = Math.max(0.03, sun.y) / Math.max(flat, 0.05);
      for (let q = 0; q < rows; q++) {
        const j = row;
        row = (row + 1) % n;
        for (let i = 0; i < n; i++) {
          const o = j * n + i;
          const y = h[o] + 3;
          let shut = -9;
          let d = 1.3;
          for (let m = 0; m < 26; m++) {
            const a = i + dx * d;
            const b = j + dz * d;
            if (a < 0 || b < 0 || a >= n - 1 || b >= n - 1) break;
            const top = y + rise * d * cell;
            if (top > 372) break;
            const ia = a | 0;
            const ib = b | 0;
            const fa = a - ia;
            const fb = b - ib;
            const c = ib * n + ia;
            const g = (h[c] * (1 - fa) + h[c + 1] * fa) * (1 - fb) + (h[c + n] * (1 - fa) + h[c + n + 1] * fa) * fb;
            // The further off the edge, the softer its shadow.
            shut = Math.max(shut, (g - top) / (6 + d * cell * 0.045));
            d *= 1.17;
          }
          const want = 255 * (1 - ramp(-0.5, 0.9, shut)) * ramp(-0.02, 0.05, sun.y);
          px[o] = rough > 0 ? want : px[o] + (want - px[o]) * 0.6;
        }
      }
      if (rough === 1) left -= rows;
      if (rough === 2 || (rough === 1 && left <= 0)) rough = 0;
      else if (rough === 1 || row >= rows) return;
      at.copy(sun);
      tex.needsUpdate = true;
    },
  };
}

// ---------------------------------------------------------------- the mesh

type Tier = { quads: number; near: number };
const TIERS: Record<QualityTier, Tier> = {
  // Quads to a square's side, and how far the finest squares (48 m) reach.
  high: { quads: 32, near: 150 },
  medium: { quads: 24, near: 146 },
  low: { quads: 16, near: 142 },
};
const LEAF = 48;
const MAX_NODES = 420;

/** A grid of quads with a hem hanging from its rim: where two squares of different detail meet, the hem fills the gap. y is 1 on the hem. */
function gridOf(quads: number): { position: THREE.BufferAttribute; index: THREE.BufferAttribute } {
  const k = quads + 1;
  const p = new Float32Array((k * k + quads * 4) * 3);
  for (let j = 0; j < k; j++)
    for (let i = 0; i < k; i++) {
      p[(j * k + i) * 3] = i;
      p[(j * k + i) * 3 + 2] = j;
    }
  const ix = new Uint16Array(quads * quads * 6 + quads * 4 * 6);
  let o = 0;
  for (let j = 0; j < quads; j++)
    for (let i = 0; i < quads; i++) {
      const a = j * k + i;
      // Diagonals that cross: straight ones comb the hills all one way.
      const t = (i + j) & 1 ? [a, a + k, a + 1, a + 1, a + k, a + k + 1] : [a, a + k, a + k + 1, a, a + k + 1, a + 1];
      for (const v of t) ix[o++] = v;
    }
  // Once round the rim, so that every piece of hem faces out.
  const rim: number[] = [];
  for (let i = 0; i < quads; i++) rim.push(i);
  for (let j = 0; j < quads; j++) rim.push(j * k + quads);
  for (let i = quads; i > 0; i--) rim.push(quads * k + i);
  for (let j = quads; j > 0; j--) rim.push(j * k);
  rim.forEach((v, i) => {
    const w = k * k + i;
    p[w * 3] = p[v * 3];
    p[w * 3 + 1] = 1;
    p[w * 3 + 2] = p[v * 3 + 2];
    const next = (i + 1) % rim.length;
    for (const q of [v, rim[next], w, w, rim[next], k * k + next]) ix[o++] = q;
  });
  return { position: new THREE.BufferAttribute(p, 3), index: new THREE.BufferAttribute(ix, 1) };
}

export type Terrain = {
  mesh: THREE.Mesh;
  survey: Survey;
  /** What was handed to the renderer this frame. */
  readonly stats: { triangles: number };
  update(camera: THREE.PerspectiveCamera, light: Light, time: number): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

/** Call planting first, so that the shade of the trees is in the map. */
export const createTerrain = (world: World, quality: QualityTier): Terrain => atOnce(terrainWork(world, quality));

export function* terrainWork(world: World, quality: QualityTier): Work<Terrain> {
  const survey = yield* surveyWork(world);
  const bed = yield* seabedWork(world);
  const shade = makeShade(survey);
  SHADE.uShade.value = shade.tex;
  SHADE.uShadeSize.value = world.size;

  // Lowest and highest of every square, for culling: from the finest up.
  const levels: { n: number; lo: Float32Array; hi: Float32Array }[] = [];
  {
    const n = world.size / LEAF;
    const k = survey.n / n;
    const lo = new Float32Array(n * n);
    const hi = new Float32Array(n * n);
    for (let j = 0; j < n; j++)
      for (let i = 0; i < n; i++) {
        let a = 1e9;
        let b = -1e9;
        for (let y = -1; y <= k; y++)
          for (let x = -1; x <= k; x++) {
            const q = Math.min(survey.n - 1, Math.max(0, j * k + y)) * survey.n + Math.min(survey.n - 1, Math.max(0, i * k + x));
            const v = survey.height[q];
            if (v < a) a = v;
            if (v > b) b = v;
          }
        lo[j * n + i] = a;
        hi[j * n + i] = b;
      }
    levels.push({ n, lo, hi });
    for (let m = n; m > 1; m >>= 1) {
      const p = levels[levels.length - 1];
      const q = m >> 1;
      const l2 = new Float32Array(q * q);
      const h2 = new Float32Array(q * q);
      for (let j = 0; j < q; j++)
        for (let i = 0; i < q; i++) {
          const o = j * 2 * m + i * 2;
          l2[j * q + i] = Math.min(p.lo[o], p.lo[o + 1], p.lo[o + m], p.lo[o + m + 1]);
          h2[j * q + i] = Math.max(p.hi[o], p.hi[o + 1], p.hi[o + m], p.hi[o + m + 1]);
        }
      levels.push({ n: q, lo: l2, hi: h2 });
    }
  }

  yield;
  const land = yield* landTexture(survey);
  const ground = yield* groundTexture(survey);
  const zone = zoneTexture(survey);
  yield;
  const rock = yield* rockTexture();
  const crown = yield* crownTexture();
  STONE.uRock.value = rock;
  LAND.uGround.value = ground;
  LAND.uLandSize.value = world.size;
  const uniforms = {
    ...FOREST,
    ...SHADE,
    ...STONE,
    ...LAND,
    ...SEABED_UNIFORMS,
    uEye: { value: new THREE.Vector3() },
    uQuads: { value: TIERS[quality].quads },
    uLand: { value: land },
    uLandN: { value: survey.n },
    uZone: { value: zone },
    uCrown: { value: crown },
    uSwash: { value: 0 },
  };

  const material = new THREE.MeshLambertMaterial();
  material.name = "ground";
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${VERTEX_HEAD}`)
      .replace("#include <begin_vertex>", `vec3 transformed;\n{${VERTEX_BODY}}`);
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\n${FRAGMENT_HEAD}`)
      .replace("#include <map_fragment>", FRAGMENT_BODY)
      .replace("#include <normal_fragment_begin>", "vec3 normal = normalize((viewMatrix * vec4(N, 0.0)).xyz);\nvec3 nonPerturbedNormal = normal;")
      .replace("#include <aomap_fragment>", FRAGMENT_LIGHT);
  };
  material.customProgramCacheKey = () => "dyning-ground";
  dress(material);

  const nodes = new Float32Array(MAX_NODES * 4);
  const nodeAttr = new THREE.InstancedBufferAttribute(nodes, 4);
  nodeAttr.setUsage(THREE.DynamicDrawUsage);
  const makeGeometry = (q: QualityTier) => {
    const g = new THREE.InstancedBufferGeometry();
    const { position, index } = gridOf(TIERS[q].quads);
    g.setAttribute("position", position);
    g.setIndex(index);
    g.setAttribute("aNode", nodeAttr);
    g.instanceCount = 0;
    return g;
  };
  let tier = quality;
  const mesh = new THREE.Mesh(makeGeometry(quality), material);
  mesh.name = "ground";
  mesh.frustumCulled = false;

  const eye = new THREE.Vector3();
  const frustum = new THREE.Frustum();
  const m4 = new THREE.Matrix4();
  const box = new THREE.Box3();
  const stats = { triangles: 0 };
  let count = 0;
  let floor = -4;

  /** `reach` is how far squares one size smaller go. */
  const visit = (l: number, i: number, j: number): void => {
    const L = levels[l];
    const o = j * L.n + i;
    const hi = L.hi[o];
    if (hi < floor) return;
    const side = LEAF * (1 << l);
    const x = i * side - world.size / 2;
    const z = j * side - world.size / 2;
    box.min.set(x, L.lo[o], z);
    // Room for the treetops far hills are drawn with.
    box.max.set(x + side, hi + 10, z + side);
    if (!frustum.intersectsBox(box)) return;
    const reach = TIERS[tier].near * (1 << (l - 1));
    if (l > 0 && box.distanceToPoint(eye) < reach) {
      visit(l - 1, i * 2, j * 2);
      visit(l - 1, i * 2 + 1, j * 2);
      visit(l - 1, i * 2, j * 2 + 1);
      visit(l - 1, i * 2 + 1, j * 2 + 1);
      return;
    }
    if (count >= MAX_NODES) return;
    nodes[count * 4] = x;
    nodes[count * 4 + 1] = z;
    nodes[count * 4 + 2] = side;
    nodes[count * 4 + 3] = TIERS[tier].near * (1 << l);
    count++;
  };

  return {
    mesh,
    survey,
    stats,
    update(camera, light, time) {
      camera.getWorldPosition(eye);
      uniforms.uEye.value.copy(eye);
      m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(m4);
      // From above, the water paints its own bottom; only a diver sees the deep part of this mesh.
      floor = eye.y < 1.2 ? -64 : -4;
      count = 0;
      visit(levels.length - 1, 0, 0);
      (mesh.geometry as THREE.InstancedBufferGeometry).instanceCount = count;
      stats.triangles = count * (TIERS[tier].quads * TIERS[tier].quads + TIERS[tier].quads * 4) * 2;
      nodeAttr.clearUpdateRanges();
      nodeAttr.addUpdateRange(0, count * 4);
      nodeAttr.needsUpdate = true;
      shade.update(light.keyDir);
      // The last wave's reach up the beach: quick up, slow to drain.
      const ph = (time / world.period) % 1;
      uniforms.uSwash.value = 0.13 * (ph < 0.2 ? ramp(0, 0.2, ph) : 1 - ramp(0.2, 1, ph));
    },
    setQuality(q) {
      if (q === tier) return;
      tier = q;
      const old = mesh.geometry;
      mesh.geometry = makeGeometry(q);
      uniforms.uQuads.value = TIERS[q].quads;
      // The node list is shared with the new one: only the grid goes.
      old.dispose();
    },
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
      for (const t of [land, ground, zone, rock, crown, shade.tex]) t.dispose();
      if (SHADE.uShade.value === shade.tex) SHADE.uShade.value = null;
      if (STONE.uRock.value === rock) STONE.uRock.value = null;
      if (LAND.uGround.value === ground) LAND.uGround.value = null;
      bed.dispose();
    },
  };
}
