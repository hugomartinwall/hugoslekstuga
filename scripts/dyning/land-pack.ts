/**
 * Makes the game's files of what the district scripts built.
 *
 *   npx tsx scripts/dyning/land-pack.ts BUILT_DIR [OUT_DIR]     (default public/dyning)
 *
 * Reads every NAME.raw and NAME.json in BUILT_DIR (scripts/dyning/blender/
 * kit.py writes them; props.raw is the one of the loose things) and writes
 *
 *   land.v1.bin        what one can stand on, hold, run and do (land/format.ts)
 *   land-far.v1.bin    how everything looks from afar, in cells of 32 m
 *   land-NAME.v1.bin   how one district looks close up, and its loose things
 *   props.v1.bin       the loose things themselves
 *   land.v1.json       which files there are, and how big
 *
 * Close up: corners that say nothing new are taken out (the light was worked
 * out on a finer net than it needs), numbers are rounded, and what is left
 * is packed with meshoptimizer and deflated. What is smaller than a hand is
 * kept by itself, so that it need not be drawn from across the street; and
 * from across the square a plainer version does. The shadows are thrown by a
 * plainer one still, which only has the right shape. Both of these are told
 * as which corners of the full one they are made of.
 *
 * How much sky a wall sees is worked out once more here (openSky): kit.py
 * asks at its corners only, and there a shutter or a gutter is in the way,
 * which must not darken four metres of plaster.
 *
 * From afar it is another model: only what can be seen from sixty metres and
 * more, without what is too small for that, leaves by the armful instead of
 * one by one, and all of it brought down to a number of triangles that is
 * written here (FAR_MOST), because that file is waited for at the door and
 * drawn while somebody surfs.
 *
 * What a district became is kept in a folder of its own (DYNING_PACKED, or
 * one among the temporary files) under a name made of all that went into it,
 * so only what has changed is worked on again.
 */
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readdirSync, readFileSync, renameSync, statSync, unlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { deflateRawSync, constants } from "node:zlib";
import { mountainRace, RACE } from "../../lib/dyning/content/moped";
import { joinLand, packLand, type DistrictFile, type Lamp } from "../../lib/dyning/land/format";
import { CARD, CELL, LAMP_MOST, MESH_MAGIC, STREAMS, SURFACES, UV_STEP, ownOfPut, type Look, type MeshHead, type When } from "../../lib/dyning/land/mesh";
import { MEAN } from "../../lib/dyning/render/surfaces";
import type { V3 } from "../../lib/dyning/types";

/** Count this up when the same models are to become other files. */
const VERSION = 12;
/** Triangles a district may have from afar: a hundred thousand for the island. */
const FAR_MOST: Record<string, number> = { town_low: 18500, town_high: 19500, coast: 13500, forest: 19500, mountain: 7000, headland: 9300 };
/** Cards of leaves it may have from afar. Where there are more, some go and the others grow, so that a crown stays as full. */
const LEAVES_MOST: Record<string, number> = { forest: 7000 };
const FAR_ELSE = 9500;
/** What is smaller than this, m, is drawn from close by only. */
const FINE = 0.42;
/**
 * The post where a route begins and the bell where it ends carry lanterns: x, y, z in the thing itself, and how large the
 * glow is. A district says "a lamp at the bell", which lights the place; the glow in the air belongs in the lanterns, or it
 * hides the bell.
 */
const LANTERNS: Record<string, readonly (readonly [number, number, number, number])[]> = {
  route_post: [[-0.365, 2.38, 0, 0.2]],
  route_bell: [[-0.46, 2.04, 0, 0.17], [0.46, 2.04, 0, 0.17]],
};
/** What shines by itself. The lamp in front of it is its light on the floor, and must not burn its own colours away. */
const SHINES: ReadonlySet<string> = new Set(["jukebox", "vending_machine", "stove"]);

type Mesh = {
  p: Float32Array;
  n: Int8Array;
  uv: Float32Array;
  c: Uint8Array;
  l: Uint8Array;
  g: Uint8Array;
  t: Uint32Array;
  m: Uint8Array;
  /** For each corner a number, 0..127, that every corner of the same board, pane or leaf has. */
  own: Uint8Array;
};
type Raw = Mesh & { name: string; only: string[] | null; props: MeshHead["puts"]; s: Uint8Array; k: Uint16Array; bytes: Buffer };

function readRaw(path: string): Raw {
  const b = readFileSync(path);
  if (b.toString("latin1", 0, 4) !== "DYR1") throw new Error(`${path}: not from kit.py`);
  const len = b.readUInt32LE(4);
  const head = JSON.parse(b.toString("utf8", 8, 8 + len)) as { name: string; only: string[] | null; props: MeshHead["puts"]; arrays: [string, string, number[], number][] };
  const from = b.byteOffset + 8 + len;
  const kinds = { f4: Float32Array, i1: Int8Array, u1: Uint8Array, u2: Uint16Array, u4: Uint32Array } as const;
  // The mopeds can be driven away: they are no part of the houses, the game puts them there itself (content/moped.ts).
  const props = head.props.filter(([thing]) => thing !== "moped");
  // The race down the mountain is theirs: its post and its bell.
  for (const m of RACE.marks) if (m.in === head.name) props.push([m.thing, ...m.p, m.yaw, 1, null, 0.9, [0.9, 0.39, 0.1]]);
  const out: Record<string, unknown> = { name: head.name, only: head.only, props, bytes: b };
  for (const name of ["p", "n", "uv", "c", "l", "g", "t", "m", "s", "k"]) {
    const a = head.arrays.find((q) => q[0] === name);
    const Kind = kinds[(a?.[1] ?? "f4") as keyof typeof kinds];
    const n = a ? a[2].reduce((x, y) => x * y, 1) : 0;
    const buf = a ? b.buffer.slice(from + a[3], from + a[3] + n * Kind.BYTES_PER_ELEMENT) : new ArrayBuffer(0);
    out[name] = new Kind(buf as ArrayBuffer);
  }
  return out as Raw;
}

/** Rows of whole numbers: the same row gets the same number. For a million corners text would take minutes. */
function numbers(wide: number, most: number): { of(row: ArrayLike<number>): number; count(): number } {
  let size = 16;
  while (size < most * 2) size *= 2;
  const table = new Int32Array(size).fill(-1);
  const rows = new Int32Array(most * wide);
  let n = 0;
  return {
    count: () => n,
    of(row) {
      let h = 2166136261;
      for (let k = 0; k < wide; k++) {
        h = Math.imul(h ^ row[k], 16777619);
        h ^= h >>> 13;
      }
      h = Math.imul(h ^ (h >>> 15), 2246822519);
      let at = (h ^ (h >>> 13)) & (size - 1);
      for (;;) {
        const i = table[at];
        if (i < 0) {
          for (let k = 0; k < wide; k++) rows[n * wide + k] = row[k];
          table[at] = n;
          return n++;
        }
        let same = true;
        for (let k = 0; same && k < wide; k++) same = rows[i * wide + k] === row[k];
        if (same) return i;
        at = (at + 1) & (size - 1);
      }
    },
  };
}

type Pieces = { /** Which piece each face belongs to. */ of: Int32Array; count: number; lo: Float32Array; hi: Float32Array; /** Shortest, middle and longest side of each. */ sides: Float32Array; faces: Int32Array; area: Float32Array };

/**
 * Which corners belong together: those one can get to from face to face without leaving the surface. Each such piece gets a
 * number, so that no two windows go dark at the same minute and no two boards are quite the same brown.
 */
function piecesOf(r: Raw): Pieces {
  const n = r.p.length / 3;
  const same = numbers(4, n);
  const row = [0, 0, 0, 0];
  const at = new Int32Array(n);
  for (let i = 0; i < n; i++) {
    // Corners are split where a surface bends: what lies in the same place and is of the same stuff is one again.
    for (let a = 0; a < 3; a++) row[a] = Math.round(r.p[i * 3 + a] * 1000);
    row[3] = r.l[i * 4];
    at[i] = same.of(row);
  }
  const up = Int32Array.from({ length: same.count() }, (_, i) => i);
  const root = (i: number): number => {
    while (up[i] !== i) i = up[i] = up[up[i]];
    return i;
  };
  for (let f = 0; f < r.t.length; f += 3) {
    up[root(at[r.t[f + 1]])] = root(at[r.t[f]]);
    up[root(at[r.t[f + 2]])] = root(at[r.t[f]]);
  }
  const number = new Int32Array(same.count()).fill(-1);
  const F = r.t.length / 3;
  const of = new Int32Array(F);
  let count = 0;
  for (let f = 0; f < F; f++) {
    const q = root(at[r.t[f * 3]]);
    if (number[q] < 0) number[q] = count++;
    of[f] = number[q];
  }
  const lo = new Float32Array(count * 3).fill(Infinity);
  const hi = new Float32Array(count * 3).fill(-Infinity);
  const faces = new Int32Array(count);
  const area = new Float32Array(count);
  for (let f = 0; f < F; f++) {
    const k = of[f];
    faces[k]++;
    for (let c = 0; c < 3; c++)
      for (let a = 0; a < 3; a++) {
        const x = r.p[r.t[f * 3 + c] * 3 + a];
        if (x < lo[k * 3 + a]) lo[k * 3 + a] = x;
        if (x > hi[k * 3 + a]) hi[k * 3 + a] = x;
      }
    area[k] += areaOf(r, f);
  }
  const sides = new Float32Array(count * 3);
  for (let k = 0; k < count; k++) {
    const s = [0, 1, 2].map((a) => hi[k * 3 + a] - lo[k * 3 + a]).sort((a, b) => a - b);
    sides.set(s, k * 3);
  }
  r.own = new Uint8Array(n);
  // Told by where it is, not by when it was made: building a district again does not turn its lights off.
  for (let f = 0; f < F; f++) {
    const q = of[f] * 3;
    const h = Math.sin(Math.round(lo[q] * 20) * 12.9898 + Math.round(lo[q + 1] * 20) * 78.233 + Math.round(lo[q + 2] * 20) * 37.719) * 43758.5453;
    const own = Math.floor((h - Math.floor(h)) * 128);
    for (let c = 0; c < 3; c++) r.own[r.t[f * 3 + c]] = own;
  }
  return { of, count, lo, hi, sides, faces, area };
}

function crossOf(r: Mesh, f: number): V3 {
  const [a, b, c] = [r.t[f * 3] * 3, r.t[f * 3 + 1] * 3, r.t[f * 3 + 2] * 3];
  const [ux, uy, uz] = [r.p[b] - r.p[a], r.p[b + 1] - r.p[a + 1], r.p[b + 2] - r.p[a + 2]];
  const [vx, vy, vz] = [r.p[c] - r.p[a], r.p[c + 1] - r.p[a + 1], r.p[c + 2] - r.p[a + 2]];
  return [uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx];
}
const areaOf = (r: Mesh, f: number): number => Math.hypot(...crossOf(r, f)) / 2;

// ---------------------------------------------------------------- from afar

/** Pixels of the pictures that say what can be seen, m. */
const GRAIN = 0.25;

/** A picture of how far everything is, taken from very far away. `turn`: from which side, 0..1. `high`: how high up, degrees. */
function pictureFrom(r: Raw, turn: number, high: number) {
  const n = r.p.length / 3;
  const F = r.m.length;
  const a = turn * Math.PI * 2;
  const e = (high * Math.PI) / 180;
  // d: the way one looks. x: to the right of it, y: up in the picture.
  const d: V3 = [-Math.cos(e) * Math.sin(a), -Math.sin(e), -Math.cos(e) * Math.cos(a)];
  const x: V3 = [Math.cos(a), 0, -Math.sin(a)];
  const y: V3 = [-Math.sin(e) * Math.sin(a), Math.cos(e), -Math.sin(e) * Math.cos(a)];
  const u = new Float32Array(n);
  const v = new Float32Array(n);
  const w = new Float32Array(n);
  let [ulo, vlo, uhi, vhi] = [Infinity, Infinity, -Infinity, -Infinity];
  for (let i = 0; i < n; i++) {
    const [px, py, pz] = [r.p[i * 3], r.p[i * 3 + 1], r.p[i * 3 + 2]];
    u[i] = (px * x[0] + pz * x[2]) / GRAIN;
    v[i] = (px * y[0] + py * y[1] + pz * y[2]) / GRAIN;
    w[i] = px * d[0] + py * d[1] + pz * d[2];
    if (u[i] < ulo) ulo = u[i];
    if (u[i] > uhi) uhi = u[i];
    if (v[i] < vlo) vlo = v[i];
    if (v[i] > vhi) vhi = v[i];
  }
  ulo -= 1;
  vlo -= 1;
  const W = Math.ceil(uhi - ulo) + 2;
  const H = Math.ceil(vhi - vlo) + 2;
  const deep = new Float32Array(W * H).fill(Infinity);
  for (let f = 0; f < F; f++) {
    if (r.m[f] !== 0) continue;
    const [i, j, k] = [r.t[f * 3], r.t[f * 3 + 1], r.t[f * 3 + 2]];
    const [ax, ay, bx, by, cx, cy] = [u[i] - ulo, v[i] - vlo, u[j] - ulo, v[j] - vlo, u[k] - ulo, v[k] - vlo];
    const whole = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
    if (Math.abs(whole) < 1e-6) continue;
    const x0 = Math.ceil(Math.min(ax, bx, cx) - 0.5);
    const x1 = Math.floor(Math.max(ax, bx, cx) - 0.5);
    const y0 = Math.ceil(Math.min(ay, by, cy) - 0.5);
    const y1 = Math.floor(Math.max(ay, by, cy) - 0.5);
    for (let py = y0; py <= y1; py++)
      for (let px = x0; px <= x1; px++) {
        const s = px + 0.5;
        const t = py + 0.5;
        const g = ((bx - ax) * (t - ay) - (by - ay) * (s - ax)) / whole;
        const h = ((s - ax) * (cy - ay) - (t - ay) * (cx - ax)) / whole;
        if (g < 0 || h < 0 || g + h > 1) continue;
        const z = w[i] + h * (w[j] - w[i]) + g * (w[k] - w[i]);
        if (z < deep[py * W + px]) deep[py * W + px] = z;
      }
  }
  return { d, x, y, u, v, w, ulo, vlo, W, H, deep };
}

/** Twenty-nine sides to look from, most of them from low down. */
const SIDES: readonly (readonly [turn: number, high: number])[] = [...Array.from({ length: 16 }, (_, k) => [(k + 0.5) / 16, 4] as const), ...Array.from({ length: 8 }, (_, k) => [k / 8, 22] as const), ...Array.from({ length: 4 }, (_, k) => [(k + 0.25) / 4, 50] as const), [0.1, 88]];

/**
 * Which faces somebody can see who is sixty metres away or more: every face asks each of the pictures whether it is in
 * front. The rest is insides, undersides and backs.
 */
function seenFromAfar(r: Raw): Uint8Array {
  const F = r.m.length;
  const seen = new Uint8Array(F);
  for (const [turn, high] of SIDES) {
    const { d, u, v, w, ulo, vlo, W, deep } = pictureFrom(r, turn, high);
    for (let f = 0; f < F; f++) {
      if (seen[f]) continue;
      const [i, j, k] = [r.t[f * 3], r.t[f * 3 + 1], r.t[f * 3 + 2]];
      if (!r.l[i * 4 + 2]) {
        const facing = (r.n[i * 3] + r.n[j * 3] + r.n[k * 3]) * d[0] + (r.n[i * 3 + 1] + r.n[j * 3 + 1] + r.n[k * 3 + 1]) * d[1] + (r.n[i * 3 + 2] + r.n[j * 3 + 2] + r.n[k * 3 + 2]) * d[2];
        if (facing > 6) continue;
      }
      for (const [a0, b0, c0] of [[0.334, 0.333, 0.333], [0.8, 0.1, 0.1], [0.1, 0.8, 0.1], [0.1, 0.1, 0.8]]) {
        const px = Math.floor(u[i] * a0 + u[j] * b0 + u[k] * c0 - ulo);
        const py = Math.floor(v[i] * a0 + v[j] * b0 + v[k] * c0 - vlo);
        if (w[i] * a0 + w[j] * b0 + w[k] * c0 <= deep[py * W + px] + 0.3) {
          seen[f] = 1;
          break;
        }
      }
    }
  }
  return seen;
}

/**
 * How much sky a wall, a floor or a roof sees, when only what is big is in the way: from five places round each corner, a
 * third of a metre off the surface, and past everything that is nearer than half a metre. Where that is more than kit.py
 * found, it is what counts: small things throw shadows of their own in the game, and those end where they should.
 */
function openSky(r: Raw, q: Pieces): void {
  const n = r.p.length / 3;
  const large = new Uint8Array(n);
  for (let f = 0; f < r.m.length; f++) {
    if (r.m[f] !== 0 || q.sides[q.of[f] * 3 + 2] < 1.8 || q.sides[q.of[f] * 3 + 1] < 0.5) continue;
    for (let c = 0; c < 3; c++) large[r.t[f * 3 + c]] = 1;
  }
  const open = new Float32Array(n);
  const all = new Float32Array(n);
  // Rings of the sky, each side of a ring worth its share of the whole.
  const rings: [count: number, high: number, worth: number][] = [[12, 9, 0.31], [10, 29, 0.31], [6, 52, 0.26], [1, 86, 0.12]];
  for (const [count, high, worth] of rings)
    for (let k = 0; k < count; k++) {
      const { d, x, y, u, v, w, ulo, vlo, W, H, deep } = pictureFrom(r, (k + high * 0.013) / count, high);
      for (let i = 0; i < n; i++) {
        if (!large[i]) continue;
        const [nx, ny, nz] = [r.n[i * 3] / 127, r.n[i * 3 + 1] / 127, r.n[i * 3 + 2] / 127];
        const cos = -(nx * d[0] + ny * d[1] + nz * d[2]);
        if (cos <= 0.02) continue;
        const share = (cos * worth) / count;
        all[i] += share;
        // Along the surface: level, and up it.
        const l = Math.hypot(nx, nz);
        const [ax, az] = l > 0.2 ? [-nz / l, nx / l] : [1, 0];
        const [bx, by, bz] = [ny * az, nz * ax - nx * az, -ny * ax];
        const cu = u[i] - ulo + ((nx * x[0] + nz * x[2]) * 0.34) / GRAIN;
        const cv = v[i] - vlo + ((nx * y[0] + ny * y[1] + nz * y[2]) * 0.34) / GRAIN;
        const cw = w[i] - cos * 0.34;
        let free = 0;
        for (let o = 0; o < 5; o++) {
          const s = o === 1 ? 0.7 : o === 2 ? -0.7 : 0;
          const t = o === 3 ? 0.7 : o === 4 ? -0.7 : 0;
          const [ox, oy, oz] = [ax * s + bx * t, by * t, az * s + bz * t];
          const px = Math.floor(cu + (ox * x[0] + oz * x[2]) / GRAIN);
          const py = Math.floor(cv + (ox * y[0] + oy * y[1] + oz * y[2]) / GRAIN);
          if (px < 0 || py < 0 || px >= W || py >= H || deep[py * W + px] >= cw + ox * d[0] + oy * d[1] + oz * d[2] - 0.55) free++;
        }
        open[i] += (share * free) / 5;
      }
    }
  for (let i = 0; i < n; i++) {
    if (!large[i] || all[i] <= 0) continue;
    const up = r.n[i * 3 + 1] / 127;
    const most = up > 0 ? 0.68 + 0.32 * up : 0.68 + 0.28 * up;
    // A wall across the street sends some light back, so it is never as dark as what it hides of the sky.
    const sky = most * (0.4 + 0.6 * (open[i] / all[i])) * (up > 0.7 ? 0.9 : 1);
    r.c[i * 4 + 3] = Math.max(r.c[i * 4 + 3], Math.round(255 * sky));
  }
}

/** Surfaces that leaves, petals and tufts are made of. */
const LEAFY = new Set(["cloth", "moss", "grass", "forest", "thatch"].map((q) => SURFACES.findIndex((s) => s[0] === q)));
const METAL = SURFACES.findIndex((s) => s[0] === "metal");

/** The model for afar, before anything is taken out of what it keeps. */
function afar(r: Raw, q: Pieces): Mesh {
  const seen = seenFromAfar(r);
  const p: number[] = [];
  const n: number[] = [];
  const uv: number[] = [];
  const c: number[] = [];
  const l: number[] = [];
  const g: number[] = [];
  const own: number[] = [];
  const t: number[] = [];
  const m: number[] = [];
  const to = new Int32Array(r.p.length / 3).fill(-1);
  /** The cards of leaves, by piece: the middle of each, and how many corners that is made of. */
  const leaves = new Map<number, [x: number, y: number, z: number, n: number]>();
  for (let f = 0; f < r.m.length; f++) {
    const k = q.of[f];
    if (r.m[f] !== 1 || q.sides[k * 3 + 2] <= 0.85 || !r.l[r.t[f * 3] * 4 + 3]) continue;
    let h = leaves.get(k);
    if (!h) leaves.set(k, (h = [0, 0, 0, 0]));
    for (let c = 0; c < 3; c++, h[3]++) for (let a = 0; a < 3; a++) h[a] += r.p[r.t[f * 3 + c] * 3 + a];
  }
  const stay = Math.min(1, (LEAVES_MOST[r.name] ?? Infinity) / Math.max(1, leaves.size));
  const grown = 1 / Math.sqrt(stay);
  const copy = (f: number, look: Look, pane = false, about?: readonly number[]) => {
    for (let k = 0; k < 3; k++) {
      const i = r.t[f * 3 + k];
      if (to[i] < 0) {
        to[i] = p.length / 3;
        for (let a = 0; a < 3; a++) p.push(about ? about[a] / about[3] + (r.p[i * 3 + a] - about[a] / about[3]) * grown : r.p[i * 3 + a]);
        // Coarse numbers are the same more often, and pack to a third.
        n.push(...[0, 1, 2].map((a) => Math.max(-120, Math.min(120, Math.round(r.n[i * 3 + a] / 8) * 8))));
        uv.push(...(look === 1 ? [r.uv[i * 2], r.uv[i * 2 + 1]] : [0, 0]));
        const coarse = (x: number, by: number) => Math.min(255, Math.round(x / by) * by);
        c.push(...(pane ? [70, 76, 80] : [0, 1, 2].map((a) => coarse(r.c[i * 4 + a], 6))), coarse(r.c[i * 4 + 3], 12));
        l.push(pane ? METAL : r.l[i * 4], pane ? 200 : r.l[i * 4 + 1] & 0xc0, r.l[i * 4 + 2], 0);
        g.push(...[0, 1, 2].map((a) => coarse(r.g[i * 4 + a], 6)), r.g[i * 4 + 3] & 0xf0);
        own.push(r.own[i] & 0x78);
      }
      t.push(to[i]);
    }
    m.push(look);
  };
  // Leaves, by the armful: where they are, which way they face, how much there is of them.
  const arms = new Map<string, { p: V3; n: V3; c: number[]; g: number[]; w: number; l: number }>();
  for (let f = 0; f < r.m.length; f++) {
    const k = q.of[f];
    const [, middle, long] = q.sides.subarray(k * 3, k * 3 + 3);
    const glows = r.g[r.t[f * 3] * 4 + 3] > 25;
    if (r.m[f] === 1) {
      if (long <= 0.85) continue;
      const h = stay < 1 ? leaves.get(k) : undefined;
      // Which of them stay is told by where they hang.
      const luck = h ? Math.sin((h[0] * 12.9898 + h[1] * 37.719 + h[2] * 78.233) / h[3]) * 43758.5453 : 0;
      if (luck - Math.floor(luck) < stay) copy(f, 1, false, h);
      continue;
    }
    if (r.m[f] === 2) {
      if (long > 0.5 && middle > 0.35) copy(f, 0, true);
      continue;
    }
    if (long < 0.75 && q.faces[k] <= 8 && LEAFY.has(r.l[r.t[f * 3] * 4])) {
      const area = areaOf(r, f);
      const i = r.t[f * 3];
      const x = [0, 1, 2].map((a) => (r.p[r.t[f * 3] * 3 + a] + r.p[r.t[f * 3 + 1] * 3 + a] + r.p[r.t[f * 3 + 2] * 3 + a]) / 3);
      const id = x.map((v) => Math.floor(v / 0.9)).join() + "," + r.l[i * 4];
      let h = arms.get(id);
      if (!h) arms.set(id, (h = { p: [0, 0, 0], n: [0, 0, 0], c: [0, 0, 0, 0], g: [0, 0, 0], w: 0, l: r.l[i * 4] }));
      const side = r.n[i * 3 + 1] < 0 ? -1 : 1;
      for (let a = 0; a < 3; a++) {
        h.p[a] += x[a] * area;
        h.n[a] += (r.n[i * 3 + a] / 127) * area * side;
        h.g[a] += r.g[i * 4 + a] * area;
      }
      for (let a = 0; a < 4; a++) h.c[a] += r.c[i * 4 + a] * area;
      h.w += area;
      continue;
    }
    if (!seen[f]) continue;
    if (r.s[f] && !(glows && long > 0.45)) continue;
    // Too small to be seen, or too thin: what is long stays (a mast, an edge).
    if (!glows && !(long * middle > 0.16 || (long > 3 && middle > 0.05))) continue;
    copy(f, 0);
  }
  for (const [id, h] of arms) {
    if (h.w < 0.05) continue;
    const half = Math.min(1.1, Math.sqrt(h.w) * 1.05) / 2;
    const at = h.p.map((v) => v / h.w);
    let up = h.n.map((v) => v / h.w);
    const size = Math.hypot(...up);
    // Each a little askew, always the same way.
    let seed = 0;
    for (const ch of id) seed = (seed * 31 + ch.charCodeAt(0)) >>> 0;
    const tilt = (k: number) => (((Math.imul(seed, 2654435761) >>> k) & 255) / 255 - 0.5) * 1.1;
    up = size > 0.15 ? up.map((v, k) => v / size + tilt(k * 7) * 0.5) : [tilt(0) * 2, 0.6, tilt(9) * 2];
    const long = Math.hypot(...up);
    up = up.map((v) => v / long);
    const a = Math.abs(up[1]) < 0.9 ? [up[2], 0, -up[0]] : [1, 0, 0];
    const la = Math.hypot(...a);
    const x = a.map((v) => v / la);
    const y = [up[1] * x[2] - up[2] * x[1], up[2] * x[0] - up[0] * x[2], up[0] * x[1] - up[1] * x[0]];
    const from = p.length / 3;
    for (const [s, e] of [[-1, -0.55], [0.35, -1], [1, 0.45], [-0.3, 1]]) {
      p.push(...at.map((v, k) => v + (x[k] * s + y[k] * e) * half));
      n.push(...up.map((v) => Math.round(v * 15) * 8));
      uv.push(0, 0);
      c.push(...h.c.map((v) => Math.min(255, Math.round(v / h.w / 6) * 6)));
      l.push(h.l, 0, 1, 0);
      g.push(...h.g.map((v) => Math.min(255, Math.round(v / h.w / 6) * 6)), 0);
      own.push(seed & 0x78);
    }
    t.push(from, from + 1, from + 2, from, from + 2, from + 3);
    m.push(0, 0);
  }
  return { p: Float32Array.from(p), n: Int8Array.from(n), uv: Float32Array.from(uv), c: Uint8Array.from(c), l: Uint8Array.from(l), g: Uint8Array.from(g), t: Uint32Array.from(t), m: Uint8Array.from(m), own: Uint8Array.from(own) };
}

// ---------------------------------------------------------------- packing

type Simplifier = typeof import("meshoptimizer/simplifier").MeshoptSimplifier;
type Encoder = typeof import("meshoptimizer/encoder").MeshoptEncoder;
type Cells = MeshHead["cells"];
type Part = Cells[number]["parts"][number];
/** Cells, and the bytes their numbers point into. */
type Packed = { cells: Cells; body: Buffer };

/** The surfaces repeat, so a whole number of repeats may be taken off a place on them: this is one for every surface, m. */
const WRAP = 48;

/** Pulls the corners out that `faces` use, and joins those that are the same to the last bit we keep. */
function pull(r: Mesh, faces: readonly number[], look: Look) {
  const same = numbers(16, faces.length * 3);
  const row = new Int32Array(16);
  const from: number[] = [];
  const uv: number[] = [];
  const index = new Uint32Array(faces.length * 3);
  const wrap = look !== 1;
  const fine = wrap ? 256 : 16384;
  let at = 0;
  for (const f of faces) {
    const [a, b, c] = [r.t[f * 3], r.t[f * 3 + 1], r.t[f * 3 + 2]];
    const ou = wrap ? Math.floor(Math.min(r.uv[a * 2], r.uv[b * 2], r.uv[c * 2]) / WRAP) * WRAP : 0;
    const ov = wrap ? Math.floor(Math.min(r.uv[a * 2 + 1], r.uv[b * 2 + 1], r.uv[c * 2 + 1]) / WRAP) * WRAP : 0;
    for (const v of [a, b, c]) {
      const u = r.uv[v * 2] - ou;
      const w = r.uv[v * 2 + 1] - ov;
      for (let k = 0; k < 3; k++) {
        row[k] = Math.round(r.p[v * 3 + k] * 500);
        row[3 + k] = r.n[v * 3 + k] >> 2;
        row[6 + k] = r.c[v * 4 + k] >> 2;
        row[9 + k] = r.g[v * 4 + k] >> 2;
      }
      row[12] = Math.round(u * fine);
      row[13] = Math.round(w * fine);
      row[14] = r.l[v * 4];
      row[15] = r.own[v];
      const i = same.of(row);
      if (i === from.length) {
        from.push(v);
        uv.push(u, w);
      }
      index[at++] = i;
    }
  }
  return { from, uv, index };
}

/** How a part is brought down: how far a surface may stray, m, how much of it is left at the least, and what else being off by one is worth, m: the way it faces, where the surface's picture lies, its tint, its sky, its lamps, its gloss. */
type Ask = { error: number; keep: number; facing: number; laid: number; tint: number; sky: number; lamp: number; gloss: number; loose: boolean };

function packer(S: Simplifier, E: Encoder) {
  const body: Uint8Array[] = [];
  let size = 0;
  const put = (b: Uint8Array): number => {
    body.push(b);
    size += b.length;
    return size;
  };

  /** Fewer corners. */
  function less(r: Mesh, faces: readonly number[], look: Look, ask: Ask) {
    const { from, uv, index } = pull(r, faces, look);
    const { pos, idx } = fewer(r, from, uv, index, ask);
    return { from, uv, pos, idx };
  }
  function fewer(r: Mesh, from: readonly number[], uv: readonly number[], index: Uint32Array, ask: Ask) {
    const n = from.length;
    const pos = new Float32Array(n * 3);
    const attr = new Float32Array(n * 13);
    for (let i = 0; i < n; i++) {
      const v = from[i];
      for (let a = 0; a < 3; a++) {
        pos[i * 3 + a] = r.p[v * 3 + a];
        attr[i * 13 + a] = r.n[v * 3 + a] / 127;
        attr[i * 13 + 5 + a] = r.c[v * 4 + a] / 255;
        attr[i * 13 + 9 + a] = r.g[v * 4 + a] / 255;
      }
      attr[i * 13 + 3] = uv[i * 2];
      attr[i * 13 + 4] = uv[i * 2 + 1];
      attr[i * 13 + 8] = r.c[v * 4 + 3] / 255;
      attr[i * 13 + 12] = r.l[v * 4 + 3] / 255;
    }
    const w = [ask.facing, ask.facing, ask.facing, ask.laid, ask.laid, ask.tint, ask.tint, ask.tint, ask.sky, ask.lamp, ask.lamp, ask.lamp, ask.gloss];
    const [idx] = S.simplifyWithAttributes(index, pos, 3, attr, 13, w, null, Math.floor((index.length * ask.keep) / 3) * 3, ask.error, ask.loose ? ["ErrorAbsolute", "Prune", "Permissive"] : ["ErrorAbsolute", "LockBorder"]);
    return { pos, idx: idx.slice() };
  }

  /** The corners of the last part that was made, for one that is made of the same ones. */
  let last: { from: number[]; uv: number[]; idx: Uint32Array; head: Part } | null = null;

  /** One part, packed. `coarse`: places to two centimetres, for afar. */
  function part(r: Mesh, faces: readonly number[], look: Look, ask: Ask, when: When, coarse = false): Part | null {
    last = null;
    if (!faces.length) return null;
    const { from, uv: laid, pos, idx } = less(r, faces, look, ask);
    if (!idx.length) return null;
    const [remap, unique] = E.reorderMesh(idx, true, true);
    const order = new Int32Array(unique).fill(-1);
    remap.forEach((to, i) => {
      if (to !== 0xffffffff) order[to] = i;
    });
    const lo: V3 = [Infinity, Infinity, Infinity];
    const hi: V3 = [-Infinity, -Infinity, -Infinity];
    for (const i of order)
      for (let a = 0; a < 3; a++) {
        lo[a] = Math.min(lo[a], pos[i * 3 + a]);
        hi[a] = Math.max(hi[a], pos[i * 3 + a]);
      }
    const base = lo.map((q) => Math.floor(q * 10) / 10) as V3;
    const reach = Math.max(hi[0] - base[0], hi[1] - base[1], hi[2] - base[2]);
    const step = Math.max(coarse ? 0.02 : reach > 2 ? 0.002 : 0.0005, Math.ceil((reach / 65500) * 4000) / 4000);
    const place = new Uint16Array(unique * 4);
    const normal = new Int8Array(unique * 4);
    const uv = new Int16Array(unique * 2);
    const tint = new Uint8Array(unique * 4);
    const layer = new Uint8Array(unique * 4);
    const lamp = new Uint8Array(unique * 4);
    order.forEach((i, o) => {
      const v = from[i];
      for (let a = 0; a < 3; a++) {
        place[o * 4 + a] = Math.round((pos[i * 3 + a] - base[a]) / step);
        normal[o * 4 + a] = round(r.n[v * 3 + a], 2, 126);
      }
      // Places on a surface to four millimetres, colours and light to one step in sixty: nobody sees it, and it packs to two thirds.
      for (let a = 0; a < 2; a++) uv[o * 2 + a] = look === 1 || coarse ? Math.round(laid[i * 2 + a] * 32767) : round(laid[i * 2 + a] / UV_STEP, 2, 32766);
      for (let a = 0; a < 4; a++) {
        tint[o * 4 + a] = round(r.c[v * 4 + a], 4, 255);
        layer[o * 4 + a] = r.l[v * 4 + a];
        lamp[o * 4 + a] = round(r.g[v * 4 + a], 4, 255);
      }
      normal[o * 4 + 3] = r.own[v];
    });
    const at = [size];
    [place, normal, uv, tint, layer, lamp].forEach((s, k) => at.push(put(E.encodeVertexBufferLevel(new Uint8Array(s.buffer), unique, STREAMS[k], 2, 0))));
    const short = unique <= 65535;
    const ib = short ? new Uint16Array(idx) : idx;
    at.push(put(E.encodeIndexBuffer(new Uint8Array(ib.buffer, ib.byteOffset, ib.byteLength), idx.length, short ? 2 : 4)));
    const head: Part = { look, when, base, step, n: unique, i: idx.length, ...boxOf(lo, hi), at };
    last = { from: Array.from(order, (i) => from[i]), uv: Array.from(order, (i) => [laid[i * 2], laid[i * 2 + 1]]).flat(), idx, head };
    return head;
  }
  const round = (v: number, by: number, most: number): number => Math.max(-most, Math.min(most, Math.round(v / by) * by));
  /** The box something lies in, rounded outwards. */
  const boxOf = (lo: V3, hi: V3) => ({ lo: lo.map((q) => Math.floor(q * 10) / 10) as V3, hi: hi.map((q) => Math.ceil(q * 10) / 10) as V3 });

  /**
   * A plainer version of the part that was made last, out of its own corners: only what `keep` says of them, by the corner's
   * number in r. Null if it would hardly be plainer. `of`: which part of the cell that one is.
   */
  function again(r: Mesh, keep: (corner: number) => boolean, ask: Ask, when: When, of: number): Part | null {
    if (!last) return null;
    const { from, uv, idx, head } = last;
    const some: number[] = [];
    for (let i = 0; i < idx.length; i += 3) if (keep(from[idx[i]])) some.push(idx[i], idx[i + 1], idx[i + 2]);
    if (!some.length) return null;
    const { pos, idx: left } = fewer(r, from, uv, Uint32Array.from(some), ask);
    if (!left.length || left.length > idx.length * 0.75) return null;
    const lo: V3 = [Infinity, Infinity, Infinity];
    const hi: V3 = [-Infinity, -Infinity, -Infinity];
    const used = new Set(left);
    for (const i of used)
      for (let a = 0; a < 3; a++) {
        lo[a] = Math.min(lo[a], pos[i * 3 + a]);
        hi[a] = Math.max(hi[a], pos[i * 3 + a]);
      }
    const ib = head.n > 65535 ? left : new Uint16Array(left);
    const at = [size, put(E.encodeIndexBuffer(new Uint8Array(ib.buffer, ib.byteOffset, ib.byteLength), left.length, head.n > 65535 ? 4 : 2))];
    return { look: head.look, when, base: head.base, step: head.step, n: used.size, i: left.length, ...boxOf(lo, hi), at, of };
  }
  return {
    less,
    part,
    again,
    take(): Buffer {
      const all = Buffer.concat(body);
      body.length = 0;
      size = 0;
      return all;
    },
  };
}

const NEAR: Ask = { error: 0.005, keep: 0, facing: 0.05, laid: 0.02, tint: 0.1, sky: 0.1, lamp: 0.07, gloss: 0.08, loose: false };
const MID: Ask = { error: 0.07, keep: 0, facing: 0.16, laid: 0.012, tint: 0.4, sky: 0.4, lamp: 0.3, gloss: 0.1, loose: true };
/** What throws the shadow of a cell: nothing counts but where it is. */
const CAST: Ask = { error: 0.05, keep: 0, facing: 0, laid: 0, tint: 0, sky: 0, lamp: 0, gloss: 0, loose: true };
const FAR: Ask = { error: 0.2, keep: 0, facing: 0.12, laid: 0, tint: 0.4, sky: 0.22, lamp: 0.16, gloss: 0, loose: true };

/** The faces of a mesh by cell: "x_z". */
function byCell(r: Mesh, wanted: (f: number) => boolean = () => true): Map<string, number[]> {
  const cells = new Map<string, number[]>();
  for (let f = 0; f < r.m.length; f++) {
    if (!wanted(f)) continue;
    const [a, b, c] = [r.t[f * 3] * 3, r.t[f * 3 + 1] * 3, r.t[f * 3 + 2] * 3];
    const id = `${Math.floor((r.p[a] + r.p[b] + r.p[c]) / 3 / CELL)}_${Math.floor((r.p[a + 2] + r.p[b + 2] + r.p[c + 2]) / 3 / CELL)}`;
    let l = cells.get(id);
    if (!l) cells.set(id, (l = []));
    l.push(f);
  }
  return new Map([...cells].sort());
}

type District = { near: Packed; far: Packed; tell: string };
function packDistrict(r: Raw, S: Simplifier, E: Encoder): District {
  const q = piecesOf(r);
  openSky(r, q);
  const P = packer(S, E);
  /** How long the piece is that a corner belongs to. */
  const long = new Float32Array(r.p.length / 3);
  for (let f = 0; f < r.m.length; f++) for (let c = 0; c < 3; c++) long[r.t[f * 3 + c]] = q.sides[q.of[f] * 3 + 2];
  const near: Cells = [];
  for (const [id, faces] of byCell(r)) {
    const parts: Part[] = [];
    const add = (made: Part | null) => made && parts.push(made);
    for (const look of [0, 1, 2] as const) {
      const big: number[] = [];
      const small: number[] = [];
      for (const f of faces) if (r.m[f] === look) (q.sides[q.of[f] * 3 + 2] < FINE ? small : big).push(f);
      const close = P.part(r, big, look, NEAR, 0);
      const at = parts.length;
      const mid = close && look === 0 ? P.again(r, (i) => long[i] > 0.7, MID, 2, at) : null;
      const cast = close && look === 0 ? P.again(r, (i) => long[i] > 0.55, CAST, 4, at) : null;
      add(close && !mid ? { ...close, when: 3 } : close);
      add(mid);
      add(cast);
      add(P.part(r, small, look, NEAR, 1));
    }
    if (parts.length) near.push({ id, far: false, parts });
  }
  const nearBody = P.take();

  const a = afar(r, q);
  const plain = byCell(a, (f) => a.m[f] === 0);
  const cards = byCell(a, (f) => a.m[f] === 1);
  // Cards are bent sheets of eight faces: from afar two will do.
  const flat: Ask = { ...FAR, error: 0.45, facing: 0, tint: 0.2, sky: 0.1, lamp: 0.1, laid: 0.1 };
  let cardFaces = 0;
  for (const faces of cards.values()) cardFaces += P.less(a, faces, 1, flat).idx.length / 3;
  const most = Math.max(2000, (FAR_MOST[r.name] ?? FAR_ELSE) - cardFaces);
  const total = (error: number): number => {
    let n = 0;
    for (const faces of plain.values()) n += P.less(a, faces, 0, { ...FAR, error }).idx.length / 3;
    return n;
  };
  let [low, high] = [0.06, 0.06];
  let n = total(low);
  while (n > most && high < 4) {
    low = high;
    high *= 1.8;
    n = total(high);
  }
  for (let k = 0; k < 4 && high > low; k++) {
    const mid = Math.sqrt(low * high);
    if (total(mid) > most) low = mid;
    else high = mid;
  }
  const far: Cells = [];
  for (const id of new Set([...plain.keys(), ...cards.keys()])) {
    const parts = [P.part(a, plain.get(id) ?? [], 0, { ...FAR, error: high }, 3, true), P.part(a, cards.get(id) ?? [], 1, flat, 3, true)].filter((x) => x !== null);
    if (parts.length) far.push({ id: `${r.name}/${id}`, far: true, parts });
  }
  return { near: { cells: near, body: nearBody }, far: { cells: far, body: P.take() }, tell: `${r.name}: ${r.m.length} faces built, ${a.m.length} of them for afar, brought down to an error of ${high.toFixed(2)} m` };
}

function packThings(r: Raw, S: Simplifier, E: Encoder, say: (line: string) => void): Packed {
  piecesOf(r);
  const P = packer(S, E);
  const things: Cells = [];
  const of: number[][] = (r.only ?? []).map(() => []);
  for (let f = 0; f < r.m.length; f++) of[r.k[f]]?.push(f);
  (r.only ?? []).forEach((name, k) => {
    const faces = of[k];
    const [lo, hi] = [[Infinity, Infinity, Infinity], [-Infinity, -Infinity, -Infinity]];
    for (const f of faces)
      for (let c = 0; c < 3; c++)
        for (let a = 0; a < 3; a++) {
          lo[a] = Math.min(lo[a], r.p[r.t[f * 3 + c] * 3 + a]);
          hi[a] = Math.max(hi[a], r.p[r.t[f * 3 + c] * 3 + a]);
        }
    const big = Math.max(...hi.map((v, a) => v - lo[a]));
    // One bends down to a cup, and walks round a boat.
    const close: Ask = { ...NEAR, error: Math.min(0.011, 0.0016 + 0.0032 * big), facing: 0.02, tint: 0.05, sky: 0.03, lamp: 0.03 };
    const parts = ([0, 1, 2] as const).flatMap((look) => P.part(r, faces.filter((f) => r.m[f] === look), look, close, 3) ?? []);
    if (!parts.length) return say(`${name}: nothing to see`);
    things.push({ id: name, far: false, parts });
    const rough: Ask = { ...FAR, error: Math.min(0.12, 0.022 + 0.022 * big), facing: 0.05, tint: 0.16, sky: 0.08, lamp: 0.08, laid: 0.02, keep: 0.01 };
    const cut = faces.some((f) => r.m[f] === 1);
    const far = [P.part(r, faces.filter((f) => r.m[f] !== 1 && (cut ? r.m[f] === 0 : true)), 0, rough, 3), cut ? P.part(r, faces.filter((f) => r.m[f] === 1), 1, rough, 3) : null].filter((x) => x !== null);
    if (far.length) things.push({ id: name, far: true, parts: far });
  });
  return { cells: things, body: P.take() };
}

// ---------------------------------------------------------------- windows and doors from afar

/** Pixels a metre of a card has. */
const CARD_FINE = 22;
const CARD_WIDE = 256;
type Card = { u: [number, number]; v: [number, number]; lo: V3; hi: V3; own: number; glow: number };

/**
 * A window is a hundred faces close up. From across the bay it is two, with a picture of it on them: seen from the front
 * (a thing looks towards +z), once by its own colours and once by what of it is lit after dark.
 */
function cardsOf(r: Raw): { cards: Map<string, Card>; wide: number; high: number; rgba: Uint8Array } {
  piecesOf(r);
  type Shot = { name: string; w: number; h: number; lo: V3; hi: V3; paint: Float32Array; glow: Float32Array; own: number; most: number };
  const shots: Shot[] = [];
  const of: number[][] = (r.only ?? []).map(() => []);
  for (let f = 0; f < r.m.length; f++) of[r.k[f]]?.push(f);
  (r.only ?? []).forEach((name, k) => {
    const faces = of[k];
    if (!faces.length) return;
    const lo: V3 = [Infinity, Infinity, Infinity];
    const hi: V3 = [-Infinity, -Infinity, -Infinity];
    for (const f of faces)
      for (let c = 0; c < 3; c++)
        for (let a = 0; a < 3; a++) {
          lo[a] = Math.min(lo[a], r.p[r.t[f * 3 + c] * 3 + a]);
          hi[a] = Math.max(hi[a], r.p[r.t[f * 3 + c] * 3 + a]);
        }
    const [x, y, z] = hi.map((v, a) => v - lo[a]);
    // What is flat, and what sits in a wall with a room behind it.
    if (x < 0.55 || y < 0.55 || x > 6 || y > 5 || !(/^(window|door)_/.test(name) || (z < 0.5 && z < 0.6 * Math.min(x, y)))) return;
    // Three by three rays a pixel.
    const [w, h] = [Math.max(4, Math.round(x * CARD_FINE)), Math.max(4, Math.round(y * CARD_FINE))];
    const [W, H] = [w * 3, h * 3];
    const deep = new Float32Array(W * H).fill(-Infinity);
    const paint = new Float32Array(W * H * 4);
    const glow = new Float32Array(W * H * 3);
    let own = 0;
    let most = 0;
    for (const f of faces) {
      const v = [0, 1, 2].map((c) => r.t[f * 3 + c]);
      const q = v.map((i) => [((r.p[i * 3] - lo[0]) / x) * W, ((hi[1] - r.p[i * 3 + 1]) / y) * H, r.p[i * 3 + 2]]);
      const whole = (q[1][0] - q[0][0]) * (q[2][1] - q[0][1]) - (q[1][1] - q[0][1]) * (q[2][0] - q[0][0]);
      if (Math.abs(whole) < 1e-9) continue;
      const i = v[0] * 4;
      const mean = MEAN[r.l[i]] ?? [0.5, 0.5, 0.5, 0.8];
      const pane = r.m[f] === 2;
      // What lies deeper sees less of the sky.
      const dim = 0.45 + 0.55 * Math.min(1, (r.c[v[0] * 4 + 3] + r.c[v[1] * 4 + 3] + r.c[v[2] * 4 + 3]) / 3 / 170);
      const col = [0, 1, 2].map((a) => (pane ? [0.045, 0.055, 0.062][a] : mean[a] * (r.c[i + a] / 255) ** 2 * dim));
      const lit = r.g[i + 3] / 255;
      if (lit > most) {
        most = lit;
        own = r.own[v[0]];
      }
      const x0 = Math.max(0, Math.ceil(Math.min(q[0][0], q[1][0], q[2][0]) - 0.5));
      const x1 = Math.min(W - 1, Math.floor(Math.max(q[0][0], q[1][0], q[2][0]) - 0.5));
      const y0 = Math.max(0, Math.ceil(Math.min(q[0][1], q[1][1], q[2][1]) - 0.5));
      const y1 = Math.min(H - 1, Math.floor(Math.max(q[0][1], q[1][1], q[2][1]) - 0.5));
      for (let py = y0; py <= y1; py++)
        for (let px = x0; px <= x1; px++) {
          const g = ((q[1][0] - q[0][0]) * (py + 0.5 - q[0][1]) - (q[1][1] - q[0][1]) * (px + 0.5 - q[0][0])) / whole;
          const e = ((px + 0.5 - q[0][0]) * (q[2][1] - q[0][1]) - (py + 0.5 - q[0][1]) * (q[2][0] - q[0][0])) / whole;
          if (g < 0 || e < 0 || g + e > 1) continue;
          const d = q[0][2] + e * (q[1][2] - q[0][2]) + g * (q[2][2] - q[0][2]);
          const at = py * W + px;
          if (d <= deep[at]) continue;
          deep[at] = d;
          paint.set([...col, 1], at * 4);
          glow.set(pane ? [0.65 * lit, 0.415 * lit, 0.18 * lit] : col.map((c) => c * lit), at * 3);
        }
    }
    const small = new Float32Array(w * h * 4);
    const light = new Float32Array(w * h * 3);
    let covered = 0;
    for (let py = 0; py < H; py++)
      for (let px = 0; px < W; px++) {
        const to = Math.floor(py / 3) * w + Math.floor(px / 3);
        const a = paint[(py * W + px) * 4 + 3];
        covered += a;
        for (let b = 0; b < 3; b++) {
          small[to * 4 + b] += paint[(py * W + px) * 4 + b];
          light[to * 3 + b] += glow[(py * W + px) * 3 + b] / 9;
        }
        small[to * 4 + 3] += a;
      }
    if (covered < W * H * 0.3) return;
    for (let i = 0; i < w * h; i++) {
      const a = small[i * 4 + 3];
      for (let b = 0; b < 3; b++) small[i * 4 + b] /= Math.max(a, 1);
      small[i * 4 + 3] = a / 9;
    }
    shots.push({ name, w, h, lo, hi, paint: small, glow: light, own, most });
  });
  shots.sort((a, b) => b.h - a.h || b.w - a.w);
  const at = new Map<Shot, [number, number]>();
  let [x, y, row] = [0, 0, 0];
  for (const s of shots) {
    if (x + s.w + 2 > CARD_WIDE) {
      y += row;
      [x, row] = [0, 0];
    }
    at.set(s, [x + 1, y + 1]);
    x += s.w + 2;
    row = Math.max(row, s.h + 2);
  }
  const half = Math.max(4, Math.ceil((y + row) / 4) * 4);
  const rgba = new Uint8Array(CARD_WIDE * half * 2 * 4);
  const code = (v: number) => Math.round(255 * (v <= 0.0031308 ? v * 12.92 : 1.055 * Math.max(v, 0) ** (1 / 2.4) - 0.055));
  const cards = new Map<string, Card>();
  for (const s of shots) {
    const [x0, y0] = at.get(s)!;
    for (let j = -1; j <= s.h; j++)
      for (let i = -1; i <= s.w; i++) {
        const from = Math.max(0, Math.min(s.h - 1, j)) * s.w + Math.max(0, Math.min(s.w - 1, i));
        const to = ((y0 + j) * CARD_WIDE + x0 + i) * 4;
        rgba.set([code(s.paint[from * 4]), code(s.paint[from * 4 + 1]), code(s.paint[from * 4 + 2]), Math.round(255 * s.paint[from * 4 + 3])], to);
        rgba.set([code(s.glow[from * 3]), code(s.glow[from * 3 + 1]), code(s.glow[from * 3 + 2]), 255], to + half * CARD_WIDE * 4);
      }
    cards.set(s.name, { u: [x0 / CARD_WIDE, (x0 + s.w) / CARD_WIDE], v: [y0 / half / 2, (y0 + s.h) / half / 2], lo: s.lo, hi: s.hi, own: s.own, glow: s.most });
  }
  return { cards, wide: CARD_WIDE, high: half * 2, rgba };
}

/** Every window and door of a district as two faces. */
function hang(name: string, puts: MeshHead["puts"], cards: Map<string, Card>, S: Simplifier, E: Encoder): Packed {
  const p: number[] = [];
  const n: number[] = [];
  const uv: number[] = [];
  const c: number[] = [];
  const l: number[] = [];
  const g: number[] = [];
  const own: number[] = [];
  const t: number[] = [];
  for (const [thing, x, y, z, yaw, scale, tint, sky, lamp] of puts) {
    const card = cards.get(thing);
    if (!card) continue;
    const [co, si] = [Math.cos(yaw), Math.sin(yaw)];
    const from = p.length / 3;
    // On the wall, not as far out as its sill (land.ts brings it a step nearer to whoever looks).
    const out = Math.max(0, card.hi[2] - 0.06) * scale;
    for (const [a, b] of [[0, 0], [1, 0], [1, 1], [0, 1]]) {
      const lx = (a ? card.hi[0] : card.lo[0]) * scale;
      p.push(x + co * lx + si * out, y + (b ? card.hi[1] : card.lo[1]) * scale, z - si * lx + co * out);
      n.push(Math.round(si * 127), 0, Math.round(co * 127));
      uv.push(card.u[a], card.v[1 - b]);
      c.push(...(tint ?? [1, 1, 1]).map((q) => Math.min(255, Math.round(Math.sqrt(q) * 255))), Math.min(255, Math.round(sky * 255)));
      l.push(CARD, 0, 0, 0);
      g.push(...lamp.map((q) => Math.min(255, Math.round(Math.sqrt(q / LAMP_MOST) * 255))), card.glow > 0 ? 255 : 0);
      own.push(Math.floor((((card.own / 127) * 64 + ownOfPut(x, z)) % 64) * 1.98));
    }
    t.push(from, from + 1, from + 2, from, from + 2, from + 3);
  }
  const mesh: Mesh = { p: Float32Array.from(p), n: Int8Array.from(n), uv: Float32Array.from(uv), c: Uint8Array.from(c), l: Uint8Array.from(l), g: Uint8Array.from(g), t: Uint32Array.from(t), m: new Uint8Array(t.length / 3), own: Uint8Array.from(own) };
  const P = packer(S, E);
  const cells: Cells = [];
  for (const [id, faces] of byCell(mesh)) {
    const made = P.part(mesh, faces, 0, { ...NEAR, keep: 1 }, 3, true);
    if (made) cells.push({ id: `${name}/${id}`, far: true, parts: [made] });
  }
  return { cells, body: P.take() };
}

// ---------------------------------------------------------------- what has been worked out before

const keepIn = process.env.DYNING_PACKED ?? join(tmpdir(), "dyning-packed");
function kept<T extends Record<string, Packed | string>>(r: Raw, make: () => T): T {
  const id = createHash("sha1").update(`${VERSION} ${FINE} ${FAR_MOST[r.name] ?? FAR_ELSE}${LEAVES_MOST[r.name] ? ` of ${LEAVES_MOST[r.name]}` : ""} ${JSON.stringify([NEAR, MID, CAST, FAR])}`).update(r.bytes).digest("hex").slice(0, 16);
  const path = join(keepIn, `${r.name}-${id}.bin`);
  if (keepIn !== "off" && existsSync(path)) {
    const b = readFileSync(path);
    const len = b.readUInt32LE(0);
    const head = JSON.parse(b.toString("utf8", 4, 4 + len)) as Record<string, string | { cells: Cells; at: [number, number] }>;
    return Object.fromEntries(Object.entries(head).map(([k, v]) => [k, typeof v === "string" ? v : { cells: v.cells, body: b.subarray(4 + len + v.at[0], 4 + len + v.at[1]) }])) as T;
  }
  const made = make();
  if (keepIn === "off") return made;
  const bodies: Buffer[] = [];
  let at = 0;
  const head = Buffer.from(
    JSON.stringify(
      Object.fromEntries(
        Object.entries(made).map(([k, v]) => {
          if (typeof v === "string") return [k, v];
          bodies.push(v.body);
          at += v.body.length;
          return [k, { cells: v.cells, at: [at - v.body.length, at] }];
        }),
      ),
    ),
  );
  const start = Buffer.alloc(4);
  start.writeUInt32LE(head.length, 0);
  mkdirSync(keepIn, { recursive: true });
  writeFileSync(`${path}.${process.pid}`, Buffer.concat([start, head, ...bodies]));
  renameSync(`${path}.${process.pid}`, path);
  // The last eight of each name are enough.
  const mine = readdirSync(keepIn).filter((f) => f.startsWith(`${r.name}-`) && f.endsWith(".bin"));
  if (mine.length > 8)
    for (const f of mine.map((n) => [n, statSync(join(keepIn, n)).mtimeMs] as const).sort((x, y) => y[1] - x[1]).slice(8)) unlinkSync(join(keepIn, f[0]));
  return made;
}

/** Their lanterns light the posts and the bells themselves, also where one stands across a wall or the district has no lamp; and what shines keeps its colours. */
function litByOwn(puts: MeshHead["puts"]): void {
  for (const p of puts) {
    const most = Math.max(...p[8]);
    if (SHINES.has(p[0]) && most > 0.6) p[8] = p[8].map((q) => (q * 0.6) / most) as V3;
    if (!LANTERNS[p[0]]) continue;
    p[7] = Math.max(p[7], 0.6);
    if (p[8][0] < 0.9) p[8] = [0.9, 0.381, 0.092];
  }
}

/** The lamps of a district, those at its posts and bells put into the lanterns. */
function inLanterns(lamps: readonly Lamp[], puts: MeshHead["puts"]): Lamp[] {
  let all = [...lamps];
  for (const [thing, x, y, z, yaw, scale] of puts) {
    const own = LANTERNS[thing];
    if (!own) continue;
    const [c, s] = [Math.cos(yaw) * scale, Math.sin(yaw) * scale];
    const here = (l: Lamp): boolean => Math.hypot(l.p[0] - x, l.p[2] - z) < 0.7 * scale && l.p[1] > y + 1.2 * scale && l.p[1] < y + 3 * scale;
    const was = all.find(here);
    const colour = was?.colour ?? [1, 0.4233, 0.1022];
    // Between them the lanterns of a post give what its lamp gave. Where the builder had none, nothing was lit by it: a weak one.
    const power = Math.round(((was ? (was.power ?? 1) : 0.6) / Math.sqrt(own.length)) * 1e3) / 1e3;
    all = all.filter((l) => !here(l));
    for (const [a, b, d, size] of own) all.push({ p: [x + c * a + s * d, y + b * scale, z - s * a + c * d], colour: colour.map((q) => q / Math.sqrt(own.length)) as V3, size: size * scale, power });
  }
  return all;
}

/** Packs what lies in `built` into `out`, and tells about it through `say`. */
export async function packIsland(built: string, out: string, say: (line: string) => void = console.log): Promise<void> {
  const { MeshoptSimplifier: S } = (await import("meshoptimizer/simplifier")) as { MeshoptSimplifier: Simplifier };
  const { MeshoptEncoder: E } = (await import("meshoptimizer/encoder")) as { MeshoptEncoder: Encoder };
  await Promise.all([S.ready, E.ready]);

  const count = (cells: Cells): string => `${cells.reduce((q, c) => q + c.parts.reduce((x, p) => x + p.i / 3, 0), 0)} triangles, ${cells.reduce((q, c) => q + c.parts.reduce((x, p) => x + p.n, 0), 0)} corners`;
  const files: { file: string; bytes: number; name: string }[] = [];
  function write(file: string, name: string, packed: readonly Packed[], puts: MeshHead["puts"], cards?: { wide: number; high: number; rgba: Uint8Array; names: string[] }): void {
    let from = 0;
    const cells: Cells = [];
    for (const p of packed) {
      for (const c of p.cells) cells.push({ ...c, parts: c.parts.map((x) => ({ ...x, at: x.at.map((a) => a + from) })) });
      from += p.body.length;
    }
    const bodies: Uint8Array[] = packed.map((p) => p.body);
    const said: MeshHead = { v: 1, cells, puts };
    if (cards) {
      said.cards = { wide: cards.wide, high: cards.high, names: cards.names, at: [from, from + cards.rgba.length] };
      bodies.push(cards.rgba);
    }
    const head = Buffer.from(JSON.stringify(said));
    const start = Buffer.alloc(8);
    start.write(MESH_MAGIC, 0, "latin1");
    start.writeUInt32LE(head.length, 4);
    const all = Buffer.concat([start, head, deflateRawSync(Buffer.concat(bodies), { level: 9, strategy: constants.Z_DEFAULT_STRATEGY })]);
    writeFileSync(join(out, file), all);
    files.push({ file, bytes: all.length, name });
    say(`${file}: ${(all.length / 1e6).toFixed(2)} MB, ${cells.length} cells, ${count(cells)}, ${puts.length} loose things`);
  }

  const names = readdirSync(built)
    .filter((f) => f.endsWith(".raw"))
    .map((f) => f.slice(0, -4))
    .sort();
  const props = new Map<string, MeshHead["puts"]>();
  const known = new Set<string>();
  const far: Packed[] = [];
  let shown: ReturnType<typeof cardsOf> | null = null;
  for (const name of names) {
    const r = readRaw(join(built, `${name}.raw`));
    if (r.only) {
      shown = cardsOf(r);
      for (const n of r.only) known.add(n);
      write("props.v1.bin", "props", [kept(r, () => ({ all: packThings(r, S, E, say) })).all], []);
      continue;
    }
    const d = kept(r, () => packDistrict(r, S, E));
    say(d.tell);
    litByOwn(r.props);
    props.set(r.name, r.props);
    far.push(d.far);
    write(`land-${r.name}.v1.bin`, r.name, [d.near], r.props);
  }
  if (shown) for (const [name, list] of props) far.push(hang(name, list, shown.cards, S, E));
  write("land-far.v1.bin", "far", far, [], shown ? { ...shown, names: [...shown.cards.keys()] } : undefined);

  // What one can stand on. Loose things bring their own, set down where they stand.
  const docs = new Map(names.filter((n) => existsSync(join(built, `${n}.json`))).map((n) => [n, JSON.parse(readFileSync(join(built, `${n}.json`), "utf8")) as DistrictFile & { things?: Record<string, { points: number[]; faces: number[]; fabric: number[] }> }]));
  const hard = docs.get("props")?.things ?? {};
  docs.get("mountain")?.routes.push(mountainRace());
  const list: DistrictFile[] = [];
  for (const [name, put] of props) {
    const d = docs.get(name);
    if (!d) throw new Error(`${name}.json is missing`);
    const { points, faces, fabric } = d;
    for (const [thing, x, y, z, yaw, scale] of put) {
      const h = hard[thing];
      if (!h) continue;
      const c = Math.cos(yaw) * scale;
      const s = Math.sin(yaw) * scale;
      const from = points.length / 3;
      for (let i = 0; i < h.points.length; i += 3) points.push(x + c * h.points[i] + s * h.points[i + 2], y + scale * h.points[i + 1], z - s * h.points[i] + c * h.points[i + 2]);
      for (const f of h.faces) faces.push(f + from);
      fabric.push(...h.fabric);
    }
    d.lamps = inLanterns(d.lamps, put);
    list.push(d);
  }
  const land = joinLand(list);
  const { head, body: raw } = packLand(land);
  const packed = Buffer.concat([head, deflateRawSync(raw, { level: 9 })]);
  writeFileSync(join(out, "land.v1.bin"), packed);
  say(`land.v1.bin: ${(packed.length / 1e6).toFixed(2)} MB, ${land.fabric.length} faces, ${land.lines.length} lines, ${land.routes.length} routes, ${land.spots.length} spots, ${land.walks.length} walks, ${land.lamps.length} lamps`);
  const unknown = new Set([...props.values()].flatMap((r) => r.map((p) => p[0])).filter((n) => !known.has(n)));
  if (unknown.size) say(`put up, but not in props.py: ${[...unknown].join(", ")}`);
  writeFileSync(join(out, "land.v1.json"), JSON.stringify({ files, surfaces: SURFACES.length, lamp: LAMP_MOST }));
}

// Run as a script, not when a test asks for packIsland.
if (/land-pack\.[cm]?[jt]s$/.test(process.argv[1] ?? "")) {
  const [built, out = join(process.cwd(), "public", "dyning")] = process.argv.slice(2);
  if (!built) throw new Error("say where the districts are: npx tsx scripts/dyning/land-pack.ts BUILT_DIR [OUT_DIR]");
  void packIsland(built, out);
}
