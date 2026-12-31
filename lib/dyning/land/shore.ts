/**
 * How far it is to the water, everywhere. Worked out once for each world.
 */
import type { World } from "../sea/field";
import type { Work } from "./noise";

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
