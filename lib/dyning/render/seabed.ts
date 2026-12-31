/**
 * What the bottom looks like, as GLSL, for the two things that draw it:
 * the ground mesh, and the water, which looks down through itself.
 *
 *   vec3 dySeabed(vec2 xz, float h)   linear albedo of the ground at xz, h its height (negative under water)
 *
 * It costs three texture reads and no loops, because the water asks for
 * it at every pixel. What grows where (coral, rock, grass, bare sand) is
 * worked out once, here, from the height map: a reef likes the open side,
 * grass likes the calm, and sand keeps what is left. The crisp part, the
 * outline of every coral head, lives in one small tile read at two sizes.
 *
 * Call makeSeabedTextures(world) before the first frame and give the
 * material SEABED_UNIFORMS. Without them it draws plain sand, so nothing
 * breaks while the world is still loading.
 *
 * The noise and the shore distance the rest of the island is planted by
 * are in this file too: it is the one everybody else already imports.
 */
import * as THREE from "three";
import type { World } from "../sea/field";

export const SEABED_UNIFORMS = {
  /** Over the whole world: r coral, g sea grass, b the sand's tone, a dark rock. */
  uBedMap: { value: null as THREE.Texture | null },
  /** Repeats: r coral heads as a height, g ripples, b slow noise, a fine grain. */
  uBedTile: { value: null as THREE.Texture | null },
  uBedSize: { value: 3072 },
} satisfies Record<string, THREE.IUniform>;

export const SEABED_GLSL = /* glsl */ `
#ifndef DY_SEABED
#define DY_SEABED
uniform sampler2D uBedMap; uniform sampler2D uBedTile; uniform float uBedSize;
vec3 dySeabed(vec2 p, float h) {
  vec4 m = texture(uBedMap, p / uBedSize + 0.5);
  vec4 a = texture(uBedTile, p * 0.0113);
  vec4 b = texture(uBedTile, vec2(p.x * 0.8 - p.y * 0.6, p.x * 0.6 + p.y * 0.8) * 0.061 + 0.37);
  // Metres to a pixel: an edge finer than that has to be a tone instead.
  float foot = min(length(fwidth(p)), 40.0);

  // Pale coral sand: long bars, and the ripples on them.
  float bars = (a.g - 0.5) * 0.10 + (b.g - 0.5) * 0.13 * (0.35 + 1.1 * a.b) / (1.0 + foot * 1.5);
  vec3 sand = vec3(0.80, 0.715, 0.545) * (0.94 + bars + (a.b - 0.5) * 0.09 + (m.b - 0.5) * 0.62);

  // Coral heads: the tile's heads are evened out, so this share of the ground is coral.
  float rough = a.r * 0.62 + b.r * 0.38;
  float grown = max(m.r, m.a);
  float bar = 1.0 - grown * (0.90 + (a.b - 0.5) * 0.3);
  float soft = 0.022 + foot * 0.045;
  float some = smoothstep(0.03, 0.14, grown);
  float head = smoothstep(bar - soft, bar + soft, rough) * some;
  // The dark ring where a head stands on the sand.
  float skirt = smoothstep(bar - 0.13 - soft, bar + 0.02, rough) * some;
  vec3 coral = mix(vec3(0.118, 0.082, 0.040), vec3(0.300, 0.212, 0.082), smoothstep(0.34, 0.68, b.b));
  float hue = a.b * 0.7 + b.b * 0.3 + (m.b - 0.5) * 0.7;
  coral = mix(coral, vec3(0.180, 0.105, 0.112), smoothstep(0.58, 0.76, hue) * 0.6);
  coral = mix(coral, vec3(0.125, 0.165, 0.078), smoothstep(0.44, 0.28, hue) * 0.7);
  coral = mix(coral, vec3(0.085, 0.075, 0.066), smoothstep(0.25, 0.7, m.a));
  coral *= 0.38 + 0.85 * b.a + 0.9 * clamp(rough - bar, 0.0, 0.6);

  // Sea grass: ragged at the rim, blown out here and there, combed inside.
  float turf = smoothstep(0.47 - soft, 0.57 + soft, m.g + (a.b - 0.5) * 0.75 + (b.b - 0.5) * 0.5);
  vec3 grass = mix(vec3(0.036, 0.058, 0.020), vec3(0.135, 0.158, 0.055), b.a * 0.45 + b.g * 0.25 + a.g * 0.3);

  vec3 c = mix(sand, grass, turf * 0.88);
  c = mix(c * (1.0 - 0.5 * skirt), coral, head);
  // Below the reach of the waves everything has the same grey-blue dust on it.
  return mix(c, vec3(0.150, 0.190, 0.205), smoothstep(-15.0, -44.0, h) * 0.85);
}
#endif
`;

// ---------------------------------------------------------------- long sums

/**
 * Work that can be put down and picked up again: it yields every few
 * milliseconds. There is two or three seconds of it before the island
 * stands (more on a phone), and a loading picture that freezes for that
 * long looks broken.
 */
export type Work<T> = Generator<void, T, void>;

/** All of it now. */
export function atOnce<T>(w: Work<T>): T {
  for (;;) {
    const step = w.next();
    if (step.done) return step.value;
  }
}

/** A few milliseconds of it at a time, and a breath between: whatever lets the page draw. */
export async function inPieces<T>(w: Work<T>, breath: () => Promise<unknown>, ms = 8): Promise<T> {
  let from = performance.now();
  for (;;) {
    const step = w.next();
    if (step.done) return step.value;
    if (performance.now() - from < ms) continue;
    await breath();
    from = performance.now();
  }
}

// ---------------------------------------------------------------- noise

/** A small seeded generator (mulberry32): the island is the same island every time. */
export function dice(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const LATTICE = (() => {
  const r = dice(20261);
  const t = new Float32Array(65536);
  for (let i = 0; i < t.length; i++) t[i] = r() * 2 - 1;
  return t;
})();

/** Value noise, -1..1, smooth, one bump to the unit. `wrap` (a power of two) makes it repeat after that many. */
export function noise(x: number, y: number, wrap = 256): number {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  let u = x - xi;
  let v = y - yi;
  u = u * u * u * (u * (u * 6 - 15) + 10);
  v = v * v * v * (v * (v * 6 - 15) + 10);
  const m = wrap - 1;
  const x0 = xi & m;
  const x1 = (xi + 1) & m;
  const y0 = (yi & m) << 8;
  const y1 = ((yi + 1) & m) << 8;
  const a = LATTICE[y0 | x0];
  const b = LATTICE[y0 | x1];
  const c = LATTICE[y1 | x0];
  const d = LATTICE[y1 | x1];
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

/** Octaves of it, each half as big and half as strong. About -1..1, mostly within a half. */
export function fbm(x: number, y: number, octaves: number, wrap = 256): number {
  let s = 0;
  let amp = 0.5;
  let w = wrap;
  for (let o = 0; o < octaves; o++) {
    s += amp * noise(x, y, w);
    // Moved between octaves, or every one of them has a corner at the origin.
    x = x * 2 + 17;
    y = y * 2 + 43;
    w = Math.min(256, w * 2);
    amp *= 0.5;
  }
  return s / (1 - amp * 2) / 0.86;
}

export const ramp = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

// ---------------------------------------------------------------- the shore

/** Metres to the waterline over the whole world, positive on land: `n` cells a side. */
export type Shore = { n: number; data: Float32Array };

const shores = new WeakMap<World, Shore>();

/** Squared distances along one line, by the lower envelope of parabolas (Felzenszwalb and Huttenlocher). */
function envelope(f: Float32Array, n: number, d: Float32Array, v: Int32Array, z: Float32Array): void {
  let k = 0;
  v[0] = 0;
  z[0] = -1e20;
  z[1] = 1e20;
  for (let q = 1; q < n; q++) {
    let s = 0;
    for (;;) {
      const p = v[k];
      s = (f[q] + q * q - f[p] - p * p) / (2 * q - 2 * p);
      if (s > z[k] || k === 0) break;
      k--;
    }
    if (s <= z[k]) s = z[k];
    k++;
    v[k] = q;
    z[k] = s;
    z[k + 1] = 1e20;
  }
  k = 0;
  for (let q = 0; q < n; q++) {
    while (z[k + 1] < q) k++;
    const p = v[k];
    d[q] = (q - p) * (q - p) + f[p];
  }
}

function* distance(n: number, inside: (i: number) => boolean): Work<Float32Array> {
  const g = new Float32Array(n * n);
  for (let i = 0; i < g.length; i++) g[i] = inside(i) ? 0 : 1e9;
  const f = new Float32Array(n);
  const d = new Float32Array(n);
  const v = new Int32Array(n + 1);
  const z = new Float32Array(n + 2);
  const column = (x: number) => {
    for (let y = 0; y < n; y++) f[y] = g[y * n + x];
    envelope(f, n, d, v, z);
    for (let y = 0; y < n; y++) g[y * n + x] = d[y];
  };
  const row = (y: number) => {
    for (let x = 0; x < n; x++) f[x] = g[y * n + x];
    envelope(f, n, d, v, z);
    for (let x = 0; x < n; x++) g[y * n + x] = Math.sqrt(d[x]);
  };
  for (const line of [column, row])
    for (let i = 0; i < n; i++) {
      line(i);
      if (i % 64 === 63) yield;
    }
  return g;
}

export const shoreOf = (world: World): Shore => shores.get(world) ?? atOnce(shoreWork(world));

export function* shoreWork(world: World): Work<Shore> {
  const had = shores.get(world);
  if (had) return had;
  const n = 512;
  const cell = world.size / n;
  const h = new Float32Array(n * n);
  const N = world.height.n;
  const src = world.height.data;
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const o = j * 2 * N + i * 2;
      h[j * n + i] = (src[o] + src[o + 1] + src[o + N] + src[o + N + 1]) / 4;
    }
  yield;
  const toLand = yield* distance(n, (i) => h[i] > 0);
  const toSea = yield* distance(n, (i) => h[i] <= 0);
  const data = new Float32Array(n * n);
  // Half a cell off each: the line runs between the two kinds, not through either.
  for (let i = 0; i < data.length; i++) data[i] = (h[i] > 0 ? toSea[i] - 0.5 : 0.5 - toLand[i]) * cell;
  const out = { n, data };
  shores.set(world, out);
  return out;
}

// ---------------------------------------------------------------- what grows where

type Blob = readonly [x: number, z: number, rx: number, rz: number];
/** 1 well inside an ellipse, 0 outside, soft between. */
const within = (b: Blob, x: number, z: number): number => {
  const u = (x - b[0]) / b[2];
  const v = (z - b[1]) / b[3];
  const q = u * u + v * v;
  return q > 1.21 ? 0 : 1 - ramp(0.7, 1.1, Math.sqrt(q));
};

/** Behind the barrier reef: calm, sandy. Outlines as in scripts/dyning/terrain.py, roughly. */
const LAGOON: readonly Blob[] = [
  [-170, 95, 190, 165],
  [90, 110, 260, 185],
  [380, 60, 235, 190],
  [500, -20, 130, 150],
];
/** Plask's bar: swept clean by the wave. */
const BAR: Blob = [250, 85, 230, 118];
/** Where the grass is: round the village, and in the west by the pier. */
const MEADOWS: readonly Blob[] = [
  [505, 55, 95, 105],
  [-60, 120, 150, 62],
  [-235, 120, 70, 60],
];

function* layout(world: World): Work<THREE.DataTexture> {
  const n = 512;
  const cell = world.size / n;
  const half = world.size / 2;
  const N = world.height.n;
  const src = world.height.data;
  const shore = yield* shoreWork(world);
  const h = new Float32Array(n * n);
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) h[j * n + i] = (src[j * 2 * N + i * 2] + src[(j * 2 + 1) * N + i * 2 + 1]) / 2;
  yield;

  // Which way is down and how steep, a few cells wide so a groove does not turn round every stone.
  const R = 2;
  const downX = new Float32Array(n * n);
  const downZ = new Float32Array(n * n);
  const steep = new Float32Array(n * n);
  for (let j = 0; j < n; j++) {
    const y0 = Math.max(0, j - R);
    const y1 = Math.min(n - 1, j + R);
    for (let i = 0; i < n; i++) {
      const o = j * n + i;
      if (h[o] < -50 || h[o] > 8) continue;
      const x0 = Math.max(0, i - R);
      const x1 = Math.min(n - 1, i + R);
      const gx = (h[j * n + x1] - h[j * n + x0]) / ((x1 - x0) * cell);
      const gz = (h[y1 * n + i] - h[y0 * n + i]) / ((y1 - y0) * cell);
      const s = Math.sqrt(gx * gx + gz * gz);
      steep[o] = s;
      downX[o] = -gx / (s + 1e-6);
      downZ[o] = -gz / (s + 1e-6);
    }
  }
  yield;

  // Under a cliff the bottom is what fell off it: every steep bit of shore throws its stones a little way out.
  const fallen = new Float32Array(n * n);
  for (let j = 8; j < n - 8; j++)
    for (let i = 8; i < n - 8; i++) {
      const o = j * n + i;
      if (shore.data[o] < 0 || shore.data[o] > 22 || h[o] < 7) continue;
      const big = ramp(6, 18, h[o]);
      for (let y = -7; y <= 7; y++)
        for (let x = -7; x <= 7; x++) {
          const v = big * (1 - Math.hypot(x, y) / 7.5);
          const q = o + y * n + x;
          if (v > fallen[q]) fallen[q] = v;
        }
    }
  yield;

  const px = new Uint8Array(n * n * 4);
  const row = (j: number) => {
    for (let i = 0; i < n; i++) {
      const o = j * n + i;
      const y = h[o];
      const k = o * 4;
      px[k + 2] = 128;
      if (y < -46 || y > 6) continue;
      const x = (i + 0.5) * cell - half;
      const z = (j + 0.5) * cell - half;
      let calm = 0;
      for (const b of LAGOON) calm = Math.max(calm, within(b, x, z));
      const bar = within(BAR, x, z);
      const off = -shore.data[o];
      const broad = fbm(x / 74 + 3.1, z / 74 + 9.7, 3);
      const fine = fbm(x / 26 + 31, z / 26 + 7, 2);

      // The open side: a flat of coral under the surf, spurs running down from it, then dust.
      let reef = 0.72 + 0.42 * broad + 0.25 * fine;
      reef *= ramp(-42, -20, y);
      const slope = steep[o];
      if (calm < 0.95 && y < -2.2 && y > -30 && slope > 0.02) {
        // Follow the fall of the slope and add up noise on the way: streaks that run downhill, spurs and grooves.
        let sum = 0;
        let w = 0;
        for (const way of [1, -1]) {
          let a = i;
          let b = j;
          for (let s = 0; s < 9; s++) {
            const q = Math.min(n - 1, Math.max(0, Math.round(b))) * n + Math.min(n - 1, Math.max(0, Math.round(a)));
            sum += noise(a * 0.36 + 5, b * 0.36 + 71);
            w++;
            a += downX[q] * way * 1.5;
            b += downZ[q] * way * 1.5;
          }
        }
        const groove = ramp(-0.02, 0.2, sum / w);
        const strength = ramp(-2.2, -5, y) * ramp(-30, -17, y) * ramp(0.02, 0.07, slope) * (1 - calm);
        reef *= 1 - 0.9 * groove * strength;
      }
      // The calm side: single heads and small gardens with sand between.
      const garden = 0.07 + 0.7 * ramp(0.06, 0.5, broad) + 0.24 * ramp(0.1, 0.5, fine);
      reef += (garden * ramp(-1.4, -2.6, y) - reef) * calm;
      // No coral on a beach, nor on the bar the soft wave runs over.
      reef *= ramp(16, 62, off) * (1 - bar);

      const rock = fallen[o] * (1.25 + 0.7 * fine + 0.4 * broad) * ramp(-14, -7, y);

      let meadow = 0;
      for (const b of MEADOWS) meadow = Math.max(meadow, within(b, x, z));
      if (meadow > 0) meadow *= ramp(-1.7, -2.6, y) * ramp(-7, -5.6, y) * (1 - bar) * (0.6 + 0.85 * fbm(x / 58 + 90, z / 58 + 12, 3));

      // Dips collect what is dark and fine, crests are swept white.
      const around = (h[Math.max(0, o - 6)] + h[Math.min(h.length - 1, o + 6)] + h[Math.max(0, o - 6 * n)] + h[Math.min(h.length - 1, o + 6 * n)]) / 4;
      const tone = 0.5 + Math.max(-0.22, Math.min(0.16, (y - around) * 0.1)) + 0.13 * broad + 0.05 * fine;

      px[k] = 255 * Math.min(1, Math.max(0, reef));
      px[k + 1] = 255 * Math.min(1, Math.max(0, meadow));
      px[k + 2] = 255 * Math.min(1, Math.max(0, tone));
      px[k + 3] = 255 * Math.min(1, Math.max(0, rock));
    }
  };
  for (let j = 0; j < n; j++) {
    row(j);
    if (j % 8 === 7) yield;
  }
  const t = new THREE.DataTexture(px, n, n);
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}

/** Coral heads, ripples, two noises: one square that repeats. */
function* tile(): Work<THREE.DataTexture> {
  const n = 512;
  const head = new Float32Array(n * n);
  const r = dice(7);
  // Heads come in families: a few big ones, many small ones leaning on them.
  const put = (cx: number, cy: number, rad: number, top: number) => {
    const R = Math.ceil(rad);
    for (let y = -R; y <= R; y++)
      for (let x = -R; x <= R; x++) {
        // Lobed, not round.
        const a = Math.atan2(y, x);
        const q = Math.hypot(x, y) / (rad * (0.8 + 0.2 * Math.sin(a * 3 + cx) + 0.08 * Math.sin(a * 7 + cy)));
        if (q >= 1) continue;
        const o = (((Math.round(cy) + y) % n) + n) % n;
        const p = (((Math.round(cx) + x) % n) + n) % n;
        const v = top * Math.sqrt(1 - q * q);
        if (v > head[o * n + p]) head[o * n + p] = v;
      }
  };
  for (let f = 0; f < 34; f++) {
    const cx = r() * n;
    const cy = r() * n;
    const size = 0.45 + 0.75 * r() * r() + 0.2 * r();
    const many = 5 + Math.floor(r() * 16);
    for (let i = 0; i < many; i++) {
      const a = r() * Math.PI * 2;
      const d = Math.sqrt(r()) * 44 * size * (i ? 1 : 0);
      put(cx + Math.cos(a) * d, cy + Math.sin(a) * d * 0.8, (7 + 17 * r()) * size * (i ? 1 : 1.35), (0.55 + 0.45 * r()) * (1 - (0.25 * d) / 44));
    }
  }
  yield;
  for (let i = 0; i < 260; i++) put(r() * n, r() * n, 2.5 + 6 * r() * r(), 0.3 + 0.35 * r());
  yield;

  const px = new Uint8Array(n * n * 4);
  const count = new Uint32Array(1024);
  const row = (y: number) => {
    for (let x = 0; x < n; x++) {
      const o = y * n + x;
      const u = x / n;
      const v = y / n;
      const slow = fbm(u * 4, v * 4, 5, 4);
      const warp = fbm(u * 4 + 20, v * 4 + 50, 3, 4);
      // Whole waves across the tile, or the seam shows. A ripple's lee side is steeper than its back.
      const ph = Math.PI * 2 * (u * 5 + v * 17) + warp * 13;
      const ripple = 0.5 + 0.5 * Math.sin(ph + 0.55 * Math.sin(ph)) * (0.6 + 0.9 * slow);
      const grain = 0.5 + 0.5 * (0.6 * noise(u * 64, v * 64, 64) + 0.55 * noise(u * 128 + 9, v * 128 + 5, 128));
      head[o] = Math.min(0.999, Math.max(0, head[o] * 0.78 + 0.1 * grain + 0.1 + 0.12 * slow));
      count[(head[o] * 1024) | 0]++;
      px[o * 4 + 1] = 255 * Math.min(1, Math.max(0, ripple));
      px[o * 4 + 2] = 255 * Math.min(1, Math.max(0, 0.5 + 0.62 * slow));
      px[o * 4 + 3] = 255 * Math.min(1, Math.max(0, grain));
    }
  };
  for (let y = 0; y < n; y++) {
    row(y);
    if (y % 16 === 15) yield;
  }
  // Evened out, so that "this much of the ground is coral" is a plain threshold and the outlines stay.
  const rank = new Float32Array(1025);
  for (let i = 0; i < 1024; i++) rank[i + 1] = rank[i] + count[i] / head.length;
  for (let o = 0; o < head.length; o++) {
    const f = head[o] * 1024;
    const i = f | 0;
    px[o * 4] = 255 * (rank[i] + (rank[i + 1] - rank[i]) * (f - i));
  }
  const t = new THREE.DataTexture(px, n, n);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = 4;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}

let held: { world: World; users: number } | null = null;

/**
 * Fill SEABED_UNIFORMS for this world. Everybody who needs them may call
 * it: the work is done once, and the last dispose() lets go of it.
 */
export const makeSeabedTextures = (world: World): { dispose(): void } => atOnce(seabedWork(world));

export function* seabedWork(world: World): Work<{ dispose(): void }> {
  if (held?.world !== world) {
    const map = yield* layout(world);
    const small = yield* tile();
    if (held?.world === world) {
      // Somebody else asked for them while this was put down, and has them already.
      map.dispose();
      small.dispose();
    } else {
      SEABED_UNIFORMS.uBedMap.value?.dispose();
      SEABED_UNIFORMS.uBedTile.value?.dispose();
      SEABED_UNIFORMS.uBedMap.value = map;
      SEABED_UNIFORMS.uBedTile.value = small;
      SEABED_UNIFORMS.uBedSize.value = world.size;
      held = { world, users: 0 };
    }
  }
  const mine = held;
  mine.users++;
  let done = false;
  return {
    dispose() {
      if (done) return;
      done = true;
      mine.users--;
      if (mine.users > 0 || held !== mine) return;
      SEABED_UNIFORMS.uBedMap.value?.dispose();
      SEABED_UNIFORMS.uBedTile.value?.dispose();
      SEABED_UNIFORMS.uBedMap.value = null;
      SEABED_UNIFORMS.uBedTile.value = null;
      held = null;
    },
  };
}
