/**
 * Everything that grows on the island, and its loose stones.
 *
 * Who stands where is decided once, by the same rules every visit: palms
 * on the beach leaning out over it, a hedge where the sand ends, trees
 * behind the hedge, and from there up the hills knots of treetops with a
 * palm or a giant sticking up here and there. Beyond a certain distance
 * the ground is painted as treetops instead (terrain.ts) and the planted
 * ones thin out to nothing in front of it.
 *
 * All plants of one kind and one level of detail are one draw call. Where
 * each stands is in a texture; what is sent each frame is only the list of
 * numbers of those in view. A plant near the edge between two levels is in
 * both lists, and each draws the pixels the other leaves out.
 */
import * as THREE from "three";
import { BUILDINGS, FALL, PLACES, SOLIDS } from "../content/places";
import type { World } from "../sea/field";
import type { QualityTier } from "../types";
import { dress } from "./light";
import { SEABED_UNIFORMS, atOnce, dice, fbm, ramp, type Work } from "./seabed";
import { FOREST, LAND, SHADE, SHADE_GLSL, STONE, STONE_GLSL, WOOD_GLSL, reliefTexture, surveyWork, type Survey } from "./terrain";

// ---------------------------------------------------------------- the kinds

type Kind = {
  /** What the scatter calls it, and the model it uses. */
  id: string;
  node: string;
  stuff: "leaf" | "rock" | "coral";
  /** How far lod0, lod1.. reach, m, on the best setting. The last one there is goes on to the end. */
  reach: readonly number[];
  /** Gone from here, m. "wood": where the painted treetops take over. */
  end: number | "wood";
  /** Nearer than this something better stands in the same spot, m. "wood": it stands on the painted treetops, and only there. */
  from?: number | "wood";
  /** `end` moves with the level of detail, as `from` does: the two meet. */
  meets?: boolean;
  /** How far a tip swings in a gust, m. */
  sway: number;
  /** m */
  tall: number;
  /** The shade it throws: radius in m, and how dark. */
  shade: readonly [number, number];
  /** How much of the ground's slope it follows. */
  lean: number;
  /** A crown that is a lump with leaves painted on: how much, and metres to a tile of leaves. */
  leaves?: readonly [number, number];
  /** Takes the forest's colours (WOOD_GLSL) instead of quite its own. */
  wood?: number;
};

/** Trees and what grows under them. */
const T = { stuff: "leaf", leaves: [1, 7.5], wood: 0.8, lean: 0.25 } as const;
/** Knots of treetops. Close by, single trees stand in the same places. */
const C = { stuff: "leaf", leaves: [1, 8.5], wood: 0.85, lean: 0.86, reach: [], end: "wood", from: 175, sway: 0.24, shade: [8.5, 0.9] } as const;
const R = { stuff: "rock", lean: 0.4, sway: 0 } as const;

const KINDS = [
  { id: "palm_a", node: "palm_a", stuff: "leaf", reach: [48, 210, 480], end: 1700, sway: 0.62, tall: 16, shade: [3.8, 0.55], lean: 0 },
  { id: "palm_b", node: "palm_b", stuff: "leaf", reach: [46, 200, 460], end: 1700, sway: 0.56, tall: 11, shade: [3.8, 0.6], lean: 0 },
  // The same two up in the hills. A mile off they would stand alone on the skyline like pins, so they go when the trees go.
  { id: "hill_a", node: "palm_a", stuff: "leaf", reach: [48, 210, 480], end: "wood", sway: 0.62, tall: 16, shade: [3.8, 0.55], lean: 0 },
  { id: "hill_b", node: "palm_b", stuff: "leaf", reach: [46, 200, 460], end: "wood", sway: 0.56, tall: 11, shade: [3.8, 0.6], lean: 0 },
  { id: "palm_c", node: "palm_c", stuff: "leaf", reach: [36, 130], end: 620, sway: 0.42, tall: 5, shade: [3, 0.6], lean: 0 },
  { id: "tree_a", node: "tree_a", reach: [34, 150], end: "wood", sway: 0.34, tall: 11, shade: [7, 0.8], ...T },
  { id: "tree_b", node: "tree_b", reach: [36, 170], end: "wood", sway: 0.36, tall: 18, shade: [6, 0.75], ...T },
  { id: "tree_c", node: "tree_c", reach: [32, 140], end: "wood", sway: 0.32, tall: 9.5, shade: [5.5, 0.8], ...T },
  { id: "near_a", node: "tree_a", reach: [28, 125], end: 175, meets: true, sway: 0.34, tall: 11, shade: [0, 0], ...T },
  { id: "near_b", node: "tree_b", reach: [28, 125], end: 175, meets: true, sway: 0.36, tall: 18, shade: [0, 0], ...T },
  { id: "near_c", node: "tree_c", reach: [28, 125], end: 175, meets: true, sway: 0.32, tall: 9.5, shade: [0, 0], ...T },
  { id: "flamboyant", node: "flamboyant", stuff: "leaf", reach: [42, 190], end: 1500, sway: 0.3, tall: 7.8, shade: [7, 0.7], lean: 0.3, leaves: [1, 7] },
  { id: "pandanus", node: "pandanus", stuff: "leaf", reach: [30], end: 370, sway: 0.26, tall: 5, shade: [2.4, 0.5], lean: 0 },
  { id: "bush", node: "bush", stuff: "leaf", reach: [22], end: 330, sway: 0.13, tall: 1.5, shade: [1.8, 0.6], lean: 0.7, leaves: [0.9, 3.1], wood: 0.45 },
  { id: "hibiscus", node: "hibiscus", stuff: "leaf", reach: [22], end: 330, sway: 0.13, tall: 2, shade: [1.6, 0.6], lean: 0.7, leaves: [0.7, 2.9] },
  { id: "fern", node: "fern", stuff: "leaf", reach: [], end: 72, sway: 0.1, tall: 0.8, shade: [1.3, 0.35], lean: 0.8 },
  { id: "grass", node: "grass", stuff: "leaf", reach: [], end: 78, sway: 0.13, tall: 0.6, shade: [0, 0], lean: 0.9 },
  { id: "canopy_a", node: "canopy_a", tall: 8.6, ...C },
  { id: "canopy_b", node: "canopy_b", tall: 10.9, ...C },
  { id: "canopy_c", node: "canopy_c", tall: 6.8, ...C },
  // Along the ridges, where the hill meets the sky: paint has no outline, and a mountain without trees on its edge is a paper cone.
  { id: "crest_a", node: "canopy_a", tall: 8.6, ...C, from: "wood", end: 3600, shade: [0, 0] },
  { id: "crest_b", node: "canopy_b", tall: 10.9, ...C, from: "wood", end: 3600, shade: [0, 0] },
  { id: "rock_a", node: "rock_a", reach: [28], end: 560, tall: 2.2, shade: [2.2, 0.5], ...R },
  { id: "rock_b", node: "rock_b", reach: [28], end: 560, tall: 1.6, shade: [2.4, 0.4], ...R },
  { id: "rock_c", node: "rock_c", reach: [30], end: 620, tall: 4, shade: [2.2, 0.55], ...R },
  { id: "rock_d", node: "rock_d", reach: [28], end: 560, tall: 1.3, shade: [2.4, 0.4], ...R },
  { id: "cliff_a", node: "cliff_a", reach: [150], end: 2600, tall: 30, shade: [0, 0], ...R, lean: 0 },
  { id: "cliff_b", node: "cliff_b", reach: [150], end: 2600, tall: 22, shade: [0, 0], ...R, lean: 0 },
  // The same, smaller, along the coast. Those are part of a hill, so nobody misses them from afar; the stacks are nothing else.
  { id: "bank_a", node: "cliff_a", reach: [110], end: 900, tall: 30, shade: [0, 0], ...R, lean: 0 },
  { id: "bank_b", node: "cliff_b", reach: [110], end: 900, tall: 22, shade: [0, 0], ...R, lean: 0 },
  { id: "coral_a", node: "coral_a", stuff: "coral", reach: [12], end: 64, sway: 0, tall: 1.7, shade: [0, 0], lean: 0.8 },
  { id: "coral_b", node: "coral_b", stuff: "coral", reach: [12], end: 64, sway: 0, tall: 1.1, shade: [0, 0], lean: 0.8 },
] as const satisfies readonly Kind[];

type Id = (typeof KINDS)[number]["id"];
const indexOf = new Map<string, number>(KINDS.map((k, i) => [k.id, i]));

type Tier = {
  /** Triangles in view at most, the ground and the houses with them. */
  most: number;
  /** Shares of the distances in KINDS: where the detail changes, and where things end. */
  reach: number;
  end: number;
  /** The first level of detail that is used at all. */
  first: number;
  /** Where the painted treetops begin, and where they are all there is. */
  wood: readonly [number, number];
  /** Share of the small things (grass, ferns, hedge) that is drawn. */
  small: number;
  /** Two levels cross with a fine screen of pixels, or simply change over. */
  screen: boolean;
};
const TIERS: Record<QualityTier, Tier> = {
  high: { most: 880_000, reach: 1, end: 1, first: 0, wood: [980, 1360], small: 1, screen: true },
  medium: { most: 385_000, reach: 0.66, end: 0.8, first: 0, wood: [540, 780], small: 0.7, screen: true },
  low: { most: 142_000, reach: 0.5, end: 0.62, first: 1, wood: [300, 450], small: 0.4, screen: false },
};

/** One wind for everything that moves: which way (x, z), how hard 0..1.6. The trades, out of the north-east, as in spray.ts. */
export const WIND = { uWind: { value: new THREE.Vector4(-Math.SQRT1_2, Math.SQRT1_2, 1, 0) } };

// ---------------------------------------------------------------- where they stand

/** Numbers per plant: kind, x, y, z, scale, yaw, slope east, slope south, luck, how young and warm its green is, thicket, rank. */
const STRIDE = 12;

/** Remembers what stands where, so nothing stands in it. */
class Plot {
  private readonly head: Int32Array;
  private readonly next: number[] = [];
  private readonly at: number[] = [];
  private readonly n: number;
  constructor(
    private readonly size: number,
    private readonly cell: number,
  ) {
    this.n = Math.ceil(size / cell);
    this.head = new Int32Array(this.n * this.n).fill(-1);
  }
  /** Is there room for something with this much elbow room? If so it is taken. */
  take(x: number, z: number, r: number): boolean {
    const { cell, n, size } = this;
    const i = Math.floor((x + size / 2) / cell);
    const j = Math.floor((z + size / 2) / cell);
    if (i < 0 || j < 0 || i >= n || j >= n) return false;
    const k = Math.ceil((r * 1.5) / cell);
    for (let b = Math.max(0, j - k); b <= Math.min(n - 1, j + k); b++)
      for (let a = Math.max(0, i - k); a <= Math.min(n - 1, i + k); a++)
        for (let q = this.head[b * n + a]; q >= 0; q = this.next[q]) {
          const d = (r + this.at[q * 3 + 2]) / 2;
          if ((this.at[q * 3] - x) ** 2 + (this.at[q * 3 + 1] - z) ** 2 < d * d) return false;
        }
    this.next.push(this.head[j * n + i]);
    this.head[j * n + i] = this.next.length - 1;
    this.at.push(x, z, r);
    return true;
  }
}

/** Metres into the jungle from the nearest open ground or water: two sweeps over the map. */
function inward(s: Survey): Float32Array {
  const { n, cell } = s;
  const d = new Float32Array(n * n);
  for (let o = 0; o < n * n; o++) d[o] = s.height[o] < 0.7 || s.sand[o] + s.scrub[o] > 120 ? 0 : 900;
  const a = cell;
  const b = cell * Math.SQRT2;
  for (let j = 1; j < n - 1; j++)
    for (let o = j * n + 1; o < j * n + n - 1; o++) if (d[o] > 0) d[o] = Math.min(d[o], d[o - 1] + a, d[o - n] + a, d[o - n - 1] + b, d[o - n + 1] + b);
  for (let j = n - 2; j > 0; j--)
    for (let o = j * n + n - 2; o > j * n; o--) if (d[o] > 0) d[o] = Math.min(d[o], d[o + 1] + a, d[o + n] + a, d[o + n + 1] + b, d[o + n - 1] + b);
  return d;
}

/** Where the trees of a knot stand, m from its middle. */
const KNOT = [[0.3, 0.6], [-5.0, 3.1], [4.8, -3.2], [-3.4, -5.2]] as const;

const TRE = PLACES.find((p) => p.id === "tre-palmer");

function* scatter(s: Survey): Work<number[]> {
  const out: number[] = [];
  const half = s.size / 2;
  const deepMap = inward(s);
  yield;
  const deepAt = (x: number, z: number) => {
    const i = Math.min(s.n - 1, Math.max(0, Math.floor((x + half) / s.cell)));
    const j = Math.min(s.n - 1, Math.max(0, Math.floor((z + half) / s.cell)));
    return deepMap[j * s.n + i];
  };
  const tall = new Plot(s.size, 6);
  const low = new Plot(s.size, 3);
  const sea = { x: 0, z: 0 };
  const TAU = Math.PI * 2;
  let r = dice(7);

  /** Which green: whole hillsides together, and in each no two trees quite alike. */
  const hueAt = (x: number, z: number) => 0.40 + 0.85 * fbm(x / 150 + 9, z / 150 + 2, 3) + 0.34 * (r() - 0.5);
  /** Set one down on the ground, or at `y`. */
  const put = (id: Id, x: number, z: number, o: { s?: number; yaw?: number; sink?: number; shut?: number; y?: number; rank?: number; hue?: number } = {}) => {
    const k = indexOf.get(id);
    if (k === undefined) return;
    const e = 5;
    const gx = (s.groundAt(x + e, z) - s.groundAt(x - e, z)) / (2 * e);
    const gz = (s.groundAt(x, z + e) - s.groundAt(x, z - e)) / (2 * e);
    out.push(k, x, (o.y ?? s.groundAt(x, z)) - (o.sink ?? 0), z, o.s ?? 1, o.yaw ?? r() * TAU, gx, gz, r(), Math.min(1, Math.max(0, o.hue ?? hueAt(x, z))), o.shut ?? 0, o.rank ?? r());
  };
  const pick = <T>(from: readonly (readonly [T, number])[]): T => {
    let q = r() * from.reduce((a, b) => a + b[1], 0);
    for (const [v, w] of from) if ((q -= w) <= 0) return v;
    return from[0][0];
  };
  /** From where to where each row of the map is higher than `lo`: most of the world is water, and nothing grows there. */
  const spans = (lo: number): readonly [from: Int32Array, to: Int32Array] => {
    const from = new Int32Array(s.n).fill(s.n);
    const to = new Int32Array(s.n).fill(-1);
    for (let j = 0; j < s.n; j++) {
      let i = 0;
      while (i < s.n && s.height[j * s.n + i] < lo) i++;
      if (i === s.n) continue;
      from[j] = i;
      i = s.n - 1;
      while (s.height[j * s.n + i] < lo) i--;
      to[j] = i;
    }
    return [from, to];
  };
  // The land and its first stones; only coral stands deeper.
  const LAND_FROM = -2.4;
  const land = spans(LAND_FROM);
  /** Every knot of a loose grid whose ground lies between two heights. Always in the same order. */
  const each = function* (step: number, lo: number, hi: number, seed: number, fn: (x: number, z: number, y: number) => void): Work<void> {
    r = dice(seed);
    const n = Math.floor(s.size / step) - 2;
    const [from, to] = lo - 1.5 >= LAND_FROM ? land : spans(lo - 1.5);
    const line = (j: number) => {
      const z = (j + 0.5) * step - half;
      const row = Math.floor((z + half) / s.cell);
      const first = Math.max(1, Math.floor((from[row] * s.cell) / step - 0.5));
      const last = Math.min(n - 1, Math.ceil(((to[row] + 1) * s.cell) / step));
      for (let i = first; i <= last; i++) {
        const x = (i + 0.5) * step - half;
        const h = s.height[row * s.n + Math.floor((x + half) / s.cell)];
        if (h < lo - 1.5 || h > hi + 1.5) continue;
        const px = x + (r() - 0.5) * step * 0.92;
        const pz = z + (r() - 0.5) * step * 0.92;
        const y = s.groundAt(px, pz);
        if (y >= lo && y <= hi) fn(px, pz, y);
      }
    };
    for (let j = 1; j < n; j++) {
      line(j);
      if (j % 16 === 0) yield;
    }
  };
  const seawardYaw = (x: number, z: number, loose: number) => {
    s.seaward(x, z, sea);
    return Math.atan2(sea.x, sea.z) + (r() - 0.5) * 2 * loose;
  };
  const islet = (x: number, z: number) => x > 60 && z > 60;
  const nearTre = (x: number, z: number) => TRE !== undefined && Math.hypot(x - TRE.x, z - TRE.z) < TRE.r;
  const lit = BUILDINGS.filter((b) => b.on === "ground" && b.node !== "canoe");
  /** Room for the houses: nothing on them, and nothing tall right in front of a door. */
  const clear = (x: number, z: number, room: number) => lit.every((b) => Math.hypot(x - b.x, z - b.z) > (b.node === "lighthouse" ? 9 : 5.5) + room) && dry(x, z, room);
  /** Nothing stands in the stream, nor in front of the shower. */
  const dry = (x: number, z: number, room: number): boolean => {
    if (Math.abs(x - FALL.x) > 60 || z > FALL.top.z + 12 || z < FALL.z - 20) return true;
    if (Math.abs(x - FALL.x) < 4.5 + room * 0.6 && z < FALL.z + 14) return false;
    for (let k = 0; k < s.stream.length; k += 6) if (Math.hypot(x - s.stream[k], z - s.stream[k + 2]) < 4.5 + room * 0.5) return false;
    return true;
  };

  // Three palms. Not two, not four.
  if (TRE) {
    r = dice(3);
    for (const [dx, dz, node, size, off] of [
      [-5.2, 1.6, "palm_a", 0.98, -0.3],
      [4.4, -3.4, "palm_b", 1.14, 0.35],
      [2.2, 5.4, "palm_a", 0.80, -0.2],
    ] as const) {
      tall.take(TRE.x + dx, TRE.z + dz, 3);
      put(node, TRE.x + dx, TRE.z + dz, { s: size, yaw: Math.atan2(dx, dz) + off, sink: 0.1 });
    }
    for (let i = 0; i < 9; i++) {
      const a = r() * TAU;
      const d = 2 + 7 * Math.sqrt(r());
      put(i < 6 ? "bush" : "grass", TRE.x + Math.cos(a) * d, TRE.z + Math.sin(a) * d, { s: 0.6 + 0.6 * r(), sink: 0.1 });
    }
  }

  // By the shack: somebody has a garden.
  for (const b of BUILDINGS) {
    if (b.node !== "shack") continue;
    r = dice(17);
    const c = Math.cos(b.yaw);
    const n = Math.sin(b.yaw);
    const by = (dx: number, dz: number) => [b.x + c * dx + n * dz, b.z - n * dx + c * dz] as const;
    for (const [dx, dz, node, size, yaw] of [
      [-7.4, 1.5, "palm_b", 1.02, 0.5],
      [8.6, -1.2, "palm_a", 0.94, -0.25],
      [11.2, 3.4, "palm_b", 0.86, 0.2],
      [-11.5, -3.5, "palm_a", 1.05, 0.9],
      [-6.8, -8.2, "flamboyant", 0.92, 0],
    ] as const) {
      const [x, z] = by(dx, dz);
      tall.take(x, z, 4);
      put(node, x, z, { s: size, yaw: b.yaw + yaw, sink: 0.12 });
    }
    for (const [dx, dz, size] of [[-5.2, 2.9, 0.8], [-5.9, 0.4, 1.05], [5.5, 2.4, 0.75], [5.9, -0.6, 1], [6.3, -3.1, 1.15], [-6.2, -2.8, 1.1]] as const) {
      const [x, z] = by(dx, dz);
      low.take(x, z, 1.4);
      put("hibiscus", x, z, { s: size, sink: 0.05 });
    }
  }

  // By the light: two palms that have given in to the wind, and one that stands on the other side of the door.
  for (const b of BUILDINGS) {
    if (b.node !== "lighthouse") continue;
    r = dice(19);
    for (const [dx, dz, node, size, yaw] of [
      [12.5, 5.5, "palm_a", 0.86, -0.7],
      [16.8, 1.8, "palm_b", 0.92, -1.0],
      [-17, 8.5, "palm_b", 0.78, -0.6],
      [-33, 21, "palm_a", 0.72, -0.8],
      [38, 20, "palm_b", 0.84, -0.7],
      [43, 24.5, "palm_a", 0.74, -0.9],
    ] as const) {
      tall.take(b.x + dx, b.z + dz, 4);
      put(node, b.x + dx, b.z + dz, { s: size, yaw, sink: 0.2 });
    }
    for (const [dx, dz, node, size] of [
      [-8.6, 4.2, "hibiscus", 0.9], [-7.2, 7.4, "bush", 0.8], [9.4, 3.2, "hibiscus", 1.1], [8.2, 7.6, "bush", 0.7], [21, 12, "pandanus", 0.9], [-24, 15, "pandanus", 0.8],
      [-13, 17, "rock_b", 1.1], [-10.6, 18.6, "rock_d", 0.7], [27, 18, "rock_a", 1.2], [4, 26, "rock_d", 1.3], [6.6, 27.4, "rock_b", 0.8], [-29, 30, "rock_c", 0.7],
    ] as const) {
      low.take(b.x + dx, b.z + dz, 2.4);
      put(node, b.x + dx, b.z + dz, { s: size, sink: node.startsWith("rock") ? 0.4 * size : 0.08 });
    }
  }

  // The shower: columns for it to come over, with higher ones to both sides, and green that leans out to look.
  for (const [dx, dz, node, size, yaw] of [
    [1.3, -1.9, "cliff_b", 0.87, 0], [-11, -0.9, "cliff_a", 0.76, -0.22], [11.8, -0.7, "cliff_a", 0.71, 0.28],
    [-24, 4.5, "cliff_b", 0.62, -0.6], [25.5, 5, "cliff_b", 0.6, 0.6], [-35, 9.5, "cliff_a", 0.4, -0.8], [36, 10, "cliff_a", 0.42, 0.8],
  ] as const) put(node, FALL.x + dx, FALL.z + dz, { s: size, yaw: Math.PI + yaw, y: -1.7 });
  r = dice(29);
  for (const [dx, dz, node, size, yaw] of [
    [-7.4, 9.6, "palm_b", 0.86, 0.5], [9.4, 10.2, "palm_a", 0.78, -0.45], [-19, 12, "palm_a", 0.9, 0.3], [21, 12.5, "palm_b", 0.95, -0.2],
    [-5.0, 8.0, "bush", 1.7, 0], [5.4, 8.2, "bush", 1.9, 0], [-10.5, 7.6, "pandanus", 0.9, 0], [12.5, 8.0, "bush", 1.9, 0], [-15, 8.5, "bush", 1.8, 0],
    [-4.2, 11.4, "bush", 2.1, 0], [4.6, 11.8, "bush", 2.2, 0], [18, 9, "pandanus", 1.0, 0], [0.4, 15.5, "bush", 2.4, 0],
  ] as const) {
    tall.take(FALL.x + dx, FALL.z + dz, 3);
    put(node, FALL.x + dx, FALL.z + dz, { s: size, yaw: Math.PI + yaw, sink: 0.15 });
  }
  for (const [dx, dz, node, size] of [[-6.4, -2.6, "rock_c", 0.8], [-8.6, -0.4, "rock_a", 1.3], [7.2, -1.8, "rock_b", 1.5], [9.6, 0.4, "rock_c", 1.0], [4.9, -0.2, "rock_d", 1.1]] as const)
    put(node, FALL.x + dx, FALL.z + dz, { s: size, y: -0.5 });

  /** How high a sheaf of columns can stand here with its whole foot in the hill. Where a column stops in the air it shows a black sole. */
  const footing = (b: boolean, x: number, z: number, size: number, yaw: number): number => {
    const c = Math.cos(yaw);
    const n = Math.sin(yaw);
    const w = b ? 15 : 11.5;
    let ground = Infinity;
    for (const [ux, uz] of [[-w, 4.4], [-w / 2, 4.6], [0, 4.6], [w / 2, 4.6], [w, 4.4], [-w, -3], [w, -3]])
      ground = Math.min(ground, s.groundAt(x + (c * ux + n * uz) * size, z + (c * uz - n * ux) * size));
    return Math.max(-1.8, ground + 1.7 * size);
  };

  // The stacks wear a coat of basalt columns, and what the birds have planted.
  r = dice(23);
  const stacks = SOLIDS.filter((k) => k.r >= 12 && k.top >= 15);
  for (const k of stacks) {
    const top = s.groundAt(k.x, k.z);
    if (top < 6) continue;
    const guests = Math.max(7, Math.round(k.r * 0.6));
    for (let i = 0; i < guests; i++) {
      const a = r() * TAU;
      const d = k.r * 0.5 * Math.sqrt(r());
      const x = k.x + Math.cos(a) * d;
      const z = k.z + Math.sin(a) * d;
      const y = s.groundAt(x, z);
      if (y < top * 0.72) continue;
      if (i < 2) put(i ? "hill_b" : "palm_c", x, z, { s: 0.6 + 0.3 * r(), yaw: a, sink: 0.3 });
      else if (i < 2 + guests * 0.25) put("pandanus", x, z, { s: 0.7 + 0.5 * r(), yaw: a, sink: 0.2 });
      else put("bush", x, z, { s: 1.2 + 1.1 * r(), sink: 0.3 });
    }
    // Columns all round it in three steps, each lot standing further in than the one below, like a castle.
    const reach = (a: number, y: number) => {
      let d = k.r * 0.2;
      while (d < k.r + 8 && s.groundAt(k.x + Math.sin(a) * d, k.z + Math.cos(a) * d) > y) d += 0.7;
      return d;
    };
    for (const [step, least, more] of [[0, 0.4, 0.22], [0.3, 0.34, 0.18], [0.6, 0.24, 0.13]] as const) {
      const from = step * top;
      const usual = top * (least + more / 2);
      let round = 0;
      for (let i = 0; i < 8; i++) round += reach((i / 8) * TAU, from + 0.4 * usual) / 8;
      const count = Math.max(5, Math.round((round * TAU) / (0.55 * usual + 1.5)));
      for (let i = 0; i < count; i++) {
        const a = ((i + 0.5 * (r() - 0.5) + step) / count) * TAU;
        const high = top * (least + more * r());
        // The wide ones only where the rock is wide enough to carry them.
        const b = r() < 0.45 && (high + 2.6) * (15.5 / 22) < 0.62 * round;
        const size = (high + 2.6) / (b ? 22 : 30);
        const d = reach(a, from + 0.42 * high) - 1.4 * size;
        const yaw = a + 0.35 * (r() - 0.5);
        const want = from * (0.8 + 0.4 * r()) - 1.8;
        if (r() < 0.07) continue;
        // As far out as it will go. Some have to stand further in, and some to start further down.
        let best = 11;
        let at = d;
        let foot = want;
        for (let back = 0; back < 6; back += 0.75) {
          const y = Math.min(want, footing(b, k.x + Math.sin(a) * (d - back), k.z + Math.cos(a) * (d - back), size, yaw));
          if (want - y + 1.1 * back >= best) continue;
          best = want - y + 1.1 * back;
          at = d - back;
          foot = y;
        }
        if (best === 11) continue;
        const x = k.x + Math.sin(a) * at;
        const z = k.z + Math.cos(a) * at;
        const grown = size + (want - foot) / (b ? 26 : 34);
        put(b ? "cliff_b" : "cliff_a", x, z, { s: grown, yaw, y: Math.min(foot, footing(b, x, z, grown, yaw)) });
      }
    }
  }

  // Palms: on the beach and at the top of it, in families with gaps between, bowing to the sea.
  yield* each(4.6, 1.35, 7.5, 101, (x, z, y) => {
    if (nearTre(x, z) || !clear(x, z, 2)) return;
    const off = s.shoreAt(x, z);
    const small = islet(x, z);
    if (off < (small ? 7 : 11) || off > 62 || s.read(s.rock, x, z) > 0.4) return;
    if (s.slopeAt(x, z) > 0.62) return;
    // Families stand close, and between them there is open beach.
    const family = 1.5 * fbm(x / 41 + 7, z / 41 + 3, 2) + (small ? 0.55 : 0) + 0.16 * ramp(30, 8, Math.abs(off - 26));
    if (family < 0.20 + 0.34 * r()) return;
    if (!tall.take(x, z, 2.6 + 3.4 * r() * r())) return;
    const node = pick<Id>([["palm_a", 0.42], ["palm_b", 0.42], ["palm_c", y > 2.6 ? 0.2 : 0.07]]);
    // The outermost lean the most: they have grown towards the light over the water.
    // Old ones and young ones side by side, never a row of the same height.
    put(node, x, z, { s: 0.62 + 0.62 * r(), yaw: seawardYaw(x, z, off < 24 ? 0.7 : 1.3), sink: 0.15, shut: 0.1 });
  });

  // Flame trees: few, and where they can be seen from the water.
  yield* each(38, 3.2, 46, 131, (x, z, y) => {
    const deep = deepAt(x, z);
    if (deep < 2 || deep > (y > 12 ? 160 : 26) || s.read(s.rock, x, z) > 0.4 || nearTre(x, z) || !clear(x, z, 8)) return;
    if (r() > 0.13 || s.slopeAt(x, z) > 0.8) return;
    if (tall.take(x, z, 11)) put("flamboyant", x, z, { s: 0.85 + 0.35 * r(), sink: deep > 24 ? -1.2 : 0.3 });
  });

  // Trees behind the hedge. Further in nobody sees a trunk, and knots of treetops do.
  yield* each(6.4, 2, 300, 151, (x, z, y) => {
    const deep = deepAt(x, z);
    const front = 34 + 34 * fbm(x / 60, z / 60, 2);
    if (deep < 3.5 || deep > front || nearTre(x, z) || !clear(x, z, 6)) return;
    if (s.read(s.rock, x, z) > 0.45 + 0.2 * r()) return;
    const small = islet(x, z);
    if (small && r() < 0.62) return;
    if (!tall.take(x, z, (small ? 5.4 : 7.4) + 1.8 * r())) return;
    const node = pick<Id>([["tree_a", 0.38], ["tree_c", 0.36], ["tree_b", small ? 0 : 0.16 + 0.2 * ramp(8, 22, deep)]]);
    // Low at the edge, taller behind: the forest comes down to the beach like a wave.
    const size = (0.62 + 0.42 * ramp(2, 20, deep)) * (0.86 + 0.34 * r()) * (small ? 0.72 : 1);
    put(node, x, z, { s: size, sink: 0.3, shut: 0.15 + 0.75 * ramp(5, 22, deep), rank: 0.4 * r() });
    void y;
  });

  // Knots of treetops, all the way up.
  yield* each(9.4, 3, 380, 171, (x, z, y) => {
    const deep = deepAt(x, z);
    if (deep < 17 || nearTre(x, z) || !clear(x, z, 14)) return;
    // A steep hill has more hill to a square of the map.
    const steep = s.slopeAt(x, z);
    if (r() > 0.6 * Math.sqrt(1 + steep * steep)) return;
    const bare = s.read(s.rock, x, z);
    if (bare > 0.42 + 0.3 * r()) return;
    const small = islet(x, z);
    if (small) return;
    const node = pick<Id>([["canopy_a", 0.4], ["canopy_b", 0.3], ["canopy_c", 0.3]]);
    const size = (0.68 + 0.36 * r() + 0.42 * r() * r() * r()) * (1 - 0.28 * ramp(150, 300, y)) * (1 - 0.2 * bare) * (1 - 0.3 * ramp(0.9, 1.6, steep));
    const yaw = r() * TAU;
    const hue = hueAt(x, z);
    put(node, x, z, { s: size, yaw, sink: 1.4 * size, shut: 0.3 + 0.3 * r(), rank: 0.3 * r(), hue });
    // Where a board can come near, three trees stand ready in the same spot.
    if (s.shoreAt(x, z) > 205) return;
    for (const [dx, dz] of KNOT) {
      const a = Math.cos(yaw) * dx + Math.sin(yaw) * dz + 1.6 * (r() - 0.5);
      const b = Math.cos(yaw) * dz - Math.sin(yaw) * dx + 1.6 * (r() - 0.5);
      put(pick<Id>([["near_a", 0.44], ["near_c", 0.42], ["near_b", 0.14]]), x + a * size, z + b * size, { s: size * (0.62 + 0.26 * r()), sink: 0.5, shut: 0.55 + 0.35 * r(), rank: 0.3 * r(), hue: hue + 0.2 * (r() - 0.5) });
    }
  });

  // What stands head and shoulders over the rest: giants, and palms along the ridges.
  yield* each(21, 7, 210, 191, (x, z, y) => {
    const deep = deepAt(x, z);
    if (deep < 24 || s.read(s.rock, x, z) > 0.5 || !clear(x, z, 12)) return;
    const e = 16;
    const ridge = y - (s.groundAt(x + e, z) + s.groundAt(x - e, z) + s.groundAt(x, z + e) + s.groundAt(x, z - e)) / 4;
    const palms = fbm(x / 90 + 31, z / 90 + 12, 3) + 0.16 * ramp(0, 3, ridge) - 0.4 * ramp(110, 200, y);
    if (r() < 0.06 + 0.6 * ramp(0.05, 0.35, palms)) put(r() < 0.7 ? "hill_a" : "hill_b", x, z, { s: 0.92 + 0.3 * r(), sink: -2.2, shut: 0.5, rank: 0.5 * r() });
    else if (r() < 0.3) put("tree_b", x, z, { s: 0.95 + 0.35 * r(), sink: 1, shut: 0.6, rank: 0.5 * r() });
  });

  // And what is left of them from far off: the ones that stand against the sky. Higher than life, for the painted hill has risen round their feet.
  yield* each(12.5, 22, 380, 199, (x, z, y) => {
    const bare = s.read(s.rock, x, z);
    if (bare > 0.3 + 0.16 * r() || islet(x, z)) return;
    const e = 18;
    const ridge = y - (s.groundAt(x + e, z) + s.groundAt(x - e, z) + s.groundAt(x, z + e) + s.groundAt(x, z - e)) / 4;
    if (ridge < 2.6 + 2.4 * r()) return;
    // Bare rock has not risen, and a knife edge is narrower than a tree: there they sit low and small, or one sees the sky under them.
    const edge = Math.max(ramp(0.10, 0.34, bare), ramp(0.85, 1.35, s.slopeAt(x, z)), ramp(8, 14, ridge));
    const size = (0.95 + 0.6 * r() * r() + 0.2 * r()) * (1 - 0.42 * edge);
    put(r() < 0.6 ? "crest_a" : "crest_b", x, z, { s: size, sink: -1.6 + edge * (1.6 + 2.6 * size), shut: 0.35, rank: 0.5 * r() });
  });

  // The hedge where the open ground ends.
  yield* each(2.5, 1.7, 60, 211, (x, z, y) => {
    const deep = deepAt(x, z);
    const scrub = s.read(s.scrub, x, z);
    const edge = deep > 0 && deep < 9;
    // Out on the grass a bush here and there, in patches.
    const patch = deep === 0 && scrub > 0.35 && fbm(x / 13 + 5, z / 13, 2) > 0.16;
    if (!edge && !patch) return;
    if (nearTre(x, z) || !clear(x, z, 0.6)) return;
    if (s.read(s.rock, x, z) > 0.55 || s.slopeAt(x, z) > 1.3) return;
    if (r() > (edge ? 0.8 - 0.05 * deep : 0.5)) return;
    const node = pick<Id>([["bush", 0.56], ["fern", edge ? 0.14 : 0.03], ["pandanus", y < 16 ? 0.11 : 0.03], ["hibiscus", y < 9 ? 0.1 : 0.02], ["palm_c", edge ? 0.035 : 0.01]]);
    const wide = node === "pandanus" ? 3.4 : node === "palm_c" ? 4 : 1.9;
    if (!low.take(x, z, wide)) return;
    const size = node === "bush" ? 0.85 + 0.95 * r() + 0.06 * deep : node === "pandanus" ? 0.75 + 0.5 * r() : node === "fern" ? 0.9 + 0.7 * r() : 0.8 + 0.5 * r();
    put(node, x, z, { s: size, sink: 0.12, shut: 0.05 * deep });
  });

  // Ferns in the shade behind it.
  yield* each(5.2, 2, 60, 223, (x, z) => {
    const deep = deepAt(x, z);
    if (deep < 7 || deep > 26 || s.read(s.rock, x, z) > 0.5 || r() > 0.5 || !dry(x, z, 0)) return;
    if (low.take(x, z, 2)) put("fern", x, z, { s: 1 + 0.9 * r(), sink: 0.05, shut: 0.8 });
  });

  // Grass on the back of the beach, and on the headland where the wind keeps everything short.
  yield* each(1.9, 1.75, 34, 241, (x, z, y) => {
    const scrub = s.read(s.scrub, x, z) + 0.35 * s.read(s.sand, x, z) * ramp(1.75, 2.4, y);
    if (scrub < 0.3 || s.slopeAt(x, z) > 0.9 || !clear(x, z, -1.5)) return;
    if (r() > (0.25 + 1.6 * Math.max(0, fbm(x / 9, z / 9 + 4, 2) + 0.12)) * scrub * 1.2) return;
    put("grass", x, z, { s: 0.75 + 0.75 * r(), sink: 0.03 });
  });

  // Stones: thick where the coast is rock, a few families on the beach.
  yield* each(4.2, -0.75, 5.2, 263, (x, z, y) => {
    const bare = s.read(s.rock, x, z);
    const off = s.shoreAt(x, z);
    const family = fbm(x / 41 + 19, z / 41 + 2, 3);
    // In heaps, with bare shelf between them.
    const want = bare > 0.4 ? 0.62 * ramp(-0.22, 0.2, fbm(x / 23 + 7, z / 23 + 31, 2)) : family > 0.34 && Math.abs(off) < 15 ? 0.5 * ramp(0.34, 0.5, family) : 0;
    if (r() > want || nearTre(x, z) || !dry(x, z, 4)) return;
    const size = 0.45 + 1.5 * r() * r() + (bare > 0.4 ? 0.4 * r() + 1.3 * ramp(0.93, 1, r()) : 0);
    if (!low.take(x, z, 2.6 * size)) return;
    const node = pick<Id>([["rock_a", 0.32], ["rock_b", 0.27], ["rock_c", bare > 0.4 ? 0.16 : 0.03], ["rock_d", 0.27]]);
    put(node, x, z, { s: size, sink: 0.35 * size });
    void y;
  });

  // A bank of bare rock near the water: by itself it has only the height map's round shoulders, so columns stand in front of it.
  // They make room for each other only: the trees at its brow look out over them.
  const banks = new Plot(s.size, 6);
  yield* each(7.5, 1.2, 24, 311, (x, z, y) => {
    if (s.read(s.rock, x, z) < 0.3 || s.shoreAt(x, z) > 70 || s.slopeAt(x, z) < 0.95 || !clear(x, z, 4)) return;
    if (stacks.some((k) => Math.hypot(x - k.x, z - k.z) < k.r + 14)) return;
    const gx = s.groundAt(x - 3, z) - s.groundAt(x + 3, z);
    const gz = s.groundAt(x, z - 3) - s.groundAt(x, z + 3);
    const l = Math.hypot(gx, gz) || 1;
    // How far down and up from here the bank goes, and how high its foot and its brow are.
    const follow = (way: number): [number, number] => {
      let d = 0;
      let h = y;
      while (d < 12) {
        const q = s.groundAt(x + (gx / l) * way * (d + 1.5), z + (gz / l) * way * (d + 1.5));
        if ((h - q) * way < 0.6) break;
        h = q;
        d += 1.5;
      }
      return [d, h];
    };
    const [down, foot] = follow(1);
    const [up, brow] = follow(-1);
    const base = Math.max(foot, -0.6);
    const high = brow - base;
    if (high < 3) return;
    const b = r() < 0.5;
    const size = (high + 0.8 + 1.8 * r()) / (b ? 21 : 29);
    const m = (down - up) / 2 + 0.6;
    const px = x + (gx / l) * m;
    const pz = z + (gz / l) * m;
    if (!banks.take(px, pz, 16 * size)) return;
    const yaw = Math.atan2(gx, gz) + 0.5 * (r() - 0.5);
    put(b ? "bank_b" : "bank_a", px, pz, { s: size, yaw, y: Math.min(base - 0.4, footing(b, px, pz, size, yaw)) });
  });

  // Where the coast is rock, here and there a piece of the old lava stands out of it.
  yield* each(11, 0.4, 8, 307, (x, z) => {
    if (s.read(s.rock, x, z) < 0.55 || s.shoreAt(x, z) > 27 || r() > 0.7 || !clear(x, z, 14)) return;
    if (!tall.take(x, z, 11)) return;
    const size = 0.16 + 0.24 * r() * r() + 0.06 * r();
    put(r() < 0.5 ? "bank_a" : "bank_b", x, z, { s: size, yaw: seawardYaw(x, z, 0.5), sink: (4 + 9 * r()) * size });
  });

  // Coral heads for whoever falls in: on the reefs, and only where a board does not scrape them.
  yield* each(3.4, -7, -1.1, 283, (x, z, y) => {
    const patch = fbm(x / 17 + 3, z / 17 + 9, 3);
    if (patch < 0.18 || z < -40 || r() > 0.55) return;
    if (low.take(x, z, 2.6)) put(r() < 0.5 ? "coral_a" : "coral_b", x, z, { s: Math.min(1.3, -y * 0.45) * (0.5 + 0.7 * r()), sink: 0.15 });
  });
  return out;
}

// ---------------------------------------------------------------- the models

/** A crown with nothing under it, for when the file has none: better a plain tree than a bald hill. */
function plainCrown(): THREE.BufferGeometry {
  const g = new THREE.IcosahedronGeometry(1, 1);
  const p = g.getAttribute("position");
  const c = new Float32Array(p.count * 3);
  const v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const l = 0.35 + 0.65 * Math.max(0, v.y * 0.5 + 0.5);
    c.set([0.07 * l, 0.15 * l, 0.03 * l], i * 3);
    p.setXYZ(i, v.x * 8, 4 + v.y * 4.5, v.z * 8);
  }
  g.setAttribute("color", new THREE.BufferAttribute(c, 3));
  g.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(p.count * 2), 2));
  return g;
}

/**
 * A palm from far off. A modelled frond is thinner than a pixel there, and
 * a crown of them comes out as dots, black ones where its shade is deep.
 * So beyond the second level its greens run together, and beyond the third
 * it is a star of broad leaves on a stick: the same outline, nothing in it
 * to glitter, and a quarter of the triangles.
 */
function palmFarOff(g: THREE.BufferGeometry): [soft: THREE.BufferGeometry, star: THREE.BufferGeometry | null] {
  const pos = g.getAttribute("position");
  const col = g.getAttribute("color");
  const wind = g.getAttribute("uv");
  if (!col || !wind) return [g, null];
  const bark = (i: number) => wind.getY(i) < 0.0005;
  const green = [0, 0, 0];
  const brown = [0, 0, 0];
  const heart = new THREE.Vector3(0, -1, 0);
  let swing = 0;
  let furthest = 0;
  for (let i = 0; i < pos.count; i++) {
    if (!bark(i)) furthest = Math.max(furthest, wind.getX(i));
    else if (pos.getY(i) > heart.y) {
      heart.fromBufferAttribute(pos, i);
      swing = wind.getX(i);
    }
  }
  // Its mean green by area: there are more corners out at the yellow tips than there is yellow to see.
  let leaves = 0;
  let logs = 0;
  const [e0, e1, e2] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  const corners = g.index ? g.index.count : pos.count;
  for (let t = 0; t + 2 < corners; t += 3) {
    const face = [t, t + 1, t + 2].map((q) => (g.index ? g.index.getX(q) : q));
    e0.fromBufferAttribute(pos, face[0]);
    e1.fromBufferAttribute(pos, face[1]).sub(e0);
    e2.fromBufferAttribute(pos, face[2]).sub(e0);
    const area = e1.cross(e2).length() / 6;
    for (const i of face) {
      const log = bark(i);
      if (log) logs += area;
      else leaves += area;
      const sum = log ? brown : green;
      sum[0] += col.getX(i) * area;
      sum[1] += col.getY(i) * area;
      sum[2] += col.getZ(i) * area;
    }
  }
  if (!leaves || !logs || heart.y <= 0) return [g, null];
  for (let c = 0; c < 3; c++) {
    green[c] /= leaves;
    brown[c] /= logs;
  }
  // A star has no leaf in the shade of another: that is taken off its colour instead.
  const flat = [green[0] * 0.94, green[1] * 1.0, green[2] * 0.96];

  const wide = col.itemSize;
  const tint = new Float32Array(pos.count * wide).fill(1);
  const reaches: number[] = [];
  const waist = new THREE.Vector3();
  let mid = 0;
  for (let i = 0; i < pos.count; i++) {
    const own = [col.getX(i), col.getY(i), col.getZ(i)];
    for (let c = 0; c < 3; c++) tint[i * wide + c] = bark(i) ? own[c] : own[c] + (green[c] * 1.12 - own[c]) * 0.62;
    if (!bark(i)) reaches.push(Math.hypot(pos.getX(i) - heart.x, pos.getZ(i) - heart.z));
    else if (Math.abs(pos.getY(i) / heart.y - 0.5) < 0.2) {
      waist.x += pos.getX(i);
      waist.z += pos.getZ(i);
      waist.y += pos.getY(i);
      mid++;
    }
  }
  if (mid) waist.divideScalar(mid);
  else waist.copy(heart).multiplyScalar(0.5);
  const soft = new THREE.BufferGeometry();
  soft.index = g.index;
  for (const name of ["position", "normal", "uv"]) if (g.hasAttribute(name)) soft.setAttribute(name, g.getAttribute(name));
  soft.setAttribute("color", new THREE.BufferAttribute(tint, wide));

  // ---------------- the star
  reaches.sort((a, b) => a - b);
  const reach = reaches[Math.floor(reaches.length * 0.9)];
  const p: number[] = [];
  const n: number[] = [];
  const c: number[] = [];
  const w: number[] = [];
  const ix: number[] = [];
  const corner = (x: number, y: number, z: number, nx: number, ny: number, nz: number, of: readonly number[], light: number, sway: number, phase: number) => {
    const l = Math.hypot(nx, ny, nz) || 1;
    p.push(x, y, z);
    n.push(nx / l, ny / l, nz / l);
    c.push(of[0] * light, of[1] * light, of[2] * light);
    if (wide > 3) c.push(1);
    w.push(sway, phase);
    return p.length / 3 - 1;
  };
  const r = dice(37);
  const FRONDS = 11;
  for (let i = 0; i < FRONDS; i++) {
    const a = ((i + 0.6 * (r() - 0.5)) / FRONDS) * Math.PI * 2;
    const [dx, dz] = [Math.sin(a), Math.cos(a)];
    // By turns one that stands up and one that hangs.
    const up = (i & 1 ? 0.10 : 0.30) + 0.10 * r();
    const long = reach * (0.86 + 0.24 * r());
    const half = long * 0.17;
    const tip = up - (i & 1 ? 0.52 : 0.38) - 0.14 * r();
    const phase = 0.05 + 0.9 * r();
    const m = 0.52 * long;
    const light = i & 1 ? 0.85 : 1.15;
    const q0 = corner(heart.x, heart.y, heart.z, dx * 0.2, 1, dz * 0.2, flat, 0.8, swing, phase);
    const q1 = corner(heart.x + dx * m + dz * half, heart.y + up * reach - half * 0.35, heart.z + dz * m - dx * half, dx * 0.4 + dz * 0.5, 0.9, dz * 0.4 - dx * 0.5, flat, light, (swing + furthest) / 2, phase);
    const q2 = corner(heart.x + dx * m - dz * half, heart.y + up * reach - half * 0.35, heart.z + dz * m + dx * half, dx * 0.4 - dz * 0.5, 0.9, dz * 0.4 + dx * 0.5, flat, light, (swing + furthest) / 2, phase);
    const q3 = corner(heart.x + dx * long, heart.y + tip * reach, heart.z + dz * long, dx * 0.8, 0.7, dz * 0.8, flat, light * 1.05, furthest, phase);
    ix.push(q0, q1, q2, q1, q3, q2);
  }
  // The stick, as thick as it takes to be seen at all.
  for (const [ax, az] of [[1, 0], [0, 1]] as const) {
    const foot = [[0, -0.4, 0], [waist.x, waist.y, waist.z], [heart.x, heart.y, heart.z]].map(([x, y, z], i) => {
      const t = 0.3 - 0.05 * i;
      const s = (swing * i) / 2;
      return [corner(x - ax * t, y, z - az * t, -ax, 0.3, -az, brown, 1, s, 0), corner(x + ax * t, y, z + az * t, ax, 0.3, az, brown, 1, s, 0)];
    });
    for (let i = 0; i < 2; i++) ix.push(foot[i][0], foot[i][1], foot[i + 1][0], foot[i][1], foot[i + 1][1], foot[i + 1][0]);
  }
  const star = new THREE.BufferGeometry();
  star.setIndex(ix);
  star.setAttribute("position", new THREE.BufferAttribute(new Float32Array(p), 3));
  star.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(n), 3));
  star.setAttribute("color", new THREE.BufferAttribute(new Float32Array(c), wide));
  star.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(w), 2));
  return [soft, star];
}

/** Every level of detail of every kind that is in the file. */
function modelsIn(scene: THREE.Object3D): Map<string, THREE.BufferGeometry[]> {
  const found = new Map<string, THREE.BufferGeometry[]>();
  scene.updateMatrixWorld(true);
  const still = new THREE.Matrix4();
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const m = /^(.+)_lod(\d)$/.exec(o.name);
    if (!m) return;
    let g = o.geometry as THREE.BufferGeometry;
    if (!o.matrixWorld.equals(still)) {
      g = g.clone();
      g.applyMatrix4(o.matrixWorld);
    }
    const all = found.get(m[1]) ?? [];
    all[Number(m[2])] = g;
    found.set(m[1], all);
  });
  for (const name of ["palm_a", "palm_b", "palm_c"]) {
    const all = found.get(name);
    if (!all || all.length !== 3) continue;
    const [soft, star] = palmFarOff(all[2]);
    all[2] = soft;
    // The little one is gone before it would be a star.
    if (star && name !== "palm_c") all.push(star);
  }
  if (!["canopy_a", "canopy_b", "canopy_c"].some((k) => found.has(k))) found.set("canopy_a", [plainCrown()]);
  // A kind that is missing lends the place of its nearest relation.
  for (const [a, ...others] of [
    ["canopy_a", "canopy_b", "canopy_c"], ["canopy_b", "canopy_a", "canopy_c"], ["canopy_c", "canopy_a", "canopy_b"],
    ["palm_a", "palm_b", "palm_c"], ["palm_b", "palm_a", "palm_c"], ["palm_c", "palm_b", "palm_a"],
    ["tree_a", "tree_c", "tree_b"], ["tree_b", "tree_a", "tree_c"], ["tree_c", "tree_a", "tree_b"], ["flamboyant", "tree_a", "tree_c"],
    ["rock_a", "rock_b", "rock_d"], ["rock_b", "rock_a", "rock_d"], ["rock_c", "rock_a", "rock_b"], ["rock_d", "rock_b", "rock_a"],
    ["hibiscus", "bush"], ["bush", "hibiscus"],
  ]) {
    if (found.has(a)) continue;
    const other = others.find((k) => found.has(k));
    if (other) found.set(a, found.get(other) as THREE.BufferGeometry[]);
  }
  return found;
}

// ---------------------------------------------------------------- the shaders

const WIDE = 512;

/**
 * Leaves in rosettes, for crowns whose mesh is only a lump: slopes in rg,
 * height in b (0 a hole between them), and in a a number for each leaf.
 */
function* leafTexture(): Work<THREE.DataTexture> {
  const n = 512;
  const r = dice(77);
  const height = new Float32Array(n * n);
  const id = new Float32Array(n * n);
  // How wide a leaf is along its length, and how it lies: it swells, droops at its tip, and folds along its rib.
  const STEPS = 256;
  const breadth = Float32Array.from({ length: STEPS + 1 }, (_, i) => Math.sin(Math.PI * Math.pow(i / STEPS, 0.75)));
  const lie = Float32Array.from({ length: STEPS + 1 }, (_, i) => 0.07 * Math.sin((Math.PI * i) / STEPS) - 0.16 * (i / STEPS) ** 2);
  const rosette = () => {
    const cx = r() * n;
    const cy = r() * n;
    const rad = 36 + 30 * r();
    const lift = 0.10 + 0.34 * r();
    const spin = r() * 7;
    const count = Math.round(rad * 0.62);
    for (let k = 0; k < count; k++) {
      const q = Math.sqrt((k + 0.5) / count);
      const a = spin + k * 2.39996 + (r() - 0.5) * 0.7;
      const ax = Math.cos(a);
      const ay = Math.sin(a);
      const x0 = cx + ax * rad * q * 0.62;
      const y0 = cy + ay * rad * q * 0.62;
      const long = 21 + 15 * r();
      const wide = long * (0.30 + 0.09 * r());
      const top = lift + 0.46 * (1 - q * q) + 0.10 * r();
      const mine = r();
      const R = Math.ceil(long * 1.05);
      // Two tiles over, so that no sum below is negative.
      const x1 = Math.round(x0) + 2 * n;
      const y1 = Math.round(y0) + 2 * n;
      for (let y = -R; y <= R; y++) {
        // Only what lies under the leaf: it is long and narrow, and the square round it is mostly empty.
        let from = -R;
        let to = R;
        if (Math.abs(ax) > 1e-3) {
          const [a0, a1] = [(-y * ay) / ax, (long - y * ay) / ax];
          from = Math.max(from, Math.min(a0, a1));
          to = Math.min(to, Math.max(a0, a1));
        }
        if (Math.abs(ay) > 1e-3) {
          const [a0, a1] = [(y * ax - wide - 0.01) / ay, (y * ax + wide + 0.01) / ay];
          from = Math.max(from, Math.min(a0, a1));
          to = Math.min(to, Math.max(a0, a1));
        }
        for (let x = Math.ceil(from); x <= to; x++) {
          const along = (x * ax + y * ay) / long;
          if (along < 0 || along > 1) continue;
          const k = (along * STEPS + 0.5) | 0;
          const aside = Math.abs(-x * ay + y * ax) / (wide * breadth[k] + 1e-3);
          if (aside > 1) continue;
          const v = top + lie[k] - 0.07 * aside;
          const o = ((y1 + y) % n) * n + ((x1 + x) % n);
          if (v > height[o]) {
            height[o] = v;
            id[o] = mine;
          }
        }
      }
    }
  };
  for (let c = 0; c < 74; c++) {
    rosette();
    if (c % 8 === 7) yield;
  }
  return yield* reliefTexture(n, height, id, 6.5);
}

/** Where a plant stands, how it moves, and whether it is there at all at this distance. Shared by every stuff. */
const plantRead = (slots: number) => ({
  head: /* glsl */ `
attribute uint aId;
uniform highp sampler2D uPlants; uniform highp sampler2D uKinds; uniform sampler2D uGround; uniform float uLandSize;
uniform vec4 uBand[${slots}];
uniform vec3 uEye; uniform vec4 uWind; uniform float uTime;
varying vec2 vFade; varying vec4 vKin; varying vec3 vP; varying vec3 vL; varying vec3 vNo; varying vec4 vHill; flat varying vec4 vLook;
`,
  normal: /* glsl */ `
  int who = int(aId & 1048575u) * 2; int what = int(aId >> 20u);
  vec4 pa = texelFetch(uPlants, ivec2(who & ${WIDE - 1}, who / ${WIDE}), 0);
  vec4 pb = texelFetch(uPlants, ivec2((who + 1) & ${WIDE - 1}, who / ${WIDE}), 0);
  int bits = int(pb.w);
  vec3 luck = vec3(float(bits & 63), float((bits >> 6) & 63), float((bits >> 12) & 63)) / 63.0;
  vec4 band = uBand[what]; vec4 way = texelFetch(uKinds, ivec2(what, 0), 0); vec4 look = texelFetch(uKinds, ivec2(what, 1), 0);
  float cy = cos(pb.x), sy = sin(pb.x);
  // On a cliff a crown would be drawn out into a slab: it follows the hill only so far.
  vec2 slope = pb.yz * way.z; slope *= min(1.0, 0.72 / max(length(slope), 1e-3));
  vec3 objectNormal = vec3(cy * normal.x + sy * normal.z, normal.y, cy * normal.z - sy * normal.x);
  objectNormal.xz -= slope * objectNormal.y;
  objectNormal = normalize(objectNormal);
  vNo = objectNormal;
`,
  place: /* glsl */ `
  float seen = distance(uEye, pa.xyz) * (0.96 + 0.08 * luck.x);
  vFade = vec2(band.y > 0.0 ? clamp((seen - band.x) / (band.y - band.x), 0.0, 1.0) : 1.0, clamp((seen - band.z) / (band.w - band.z), 0.0, 1.0));
  float size = pa.w;
  // Where nothing takes its place it shrinks into what it stands on; a screen of dots would show against the hill.
  if (way.w >= 0.0) { size *= mix(1.0, way.w, vFade.y); if (vFade.y < 1.0) vFade.y = 0.0; }
  // And what stands against the sky grows out of the ridge, for the same reason.
  if (look.w > 0.5) { size *= smoothstep(0.0, 1.0, vFade.x); vFade.x = step(0.001, vFade.x); look.w = 0.0; }
  #ifndef SCREEN
    vFade = step(0.5, vFade);
  #endif
  vec3 transformed = position * size;
  transformed = vec3(cy * transformed.x + sy * transformed.z, transformed.y, cy * transformed.z - sy * transformed.x);
  vLook = look;
  #ifdef SWAYS
  {
    // Bark has no leaves painted on it, and keeps its own colour.
    // Below nought in y says bark to the light: no sun comes through a trunk.
    if (uv.y < 0.0005) vLook = vec4(0.0, -1.0, 0.0, vLook.z);
    // No two crowns the same, though they come from three moulds.
    if (vLook.x > 0.0) transformed += objectNormal * way.y * 0.055 * sin(transformed.x * 1.1 + luck.x * 40.0) * sin(transformed.z * 1.3 + transformed.y + luck.y * 30.0) * size;
    vL = transformed + luck.xyx * 19.0;
    // Gusts walk over the forest the way the wind goes.
    float walk = dot(pa.xz, uWind.xy) * 0.045 - uTime * 1.05 + 1.7 * sin(dot(pa.xz, vec2(0.017, 0.023)));
    float gust = 0.5 + 0.5 * sin(walk) * (0.7 + 0.3 * sin(walk * 0.31 + 1.3));
    float ph = uv.y * 6.2832 + pb.x * 3.0;
    float s = uv.x * way.x * uWind.z * size;
    transformed.xz += uWind.xy * s * (0.2 + 0.8 * gust) + vec2(-uWind.y, uWind.x) * s * 0.3 * sin(uTime * 2.1 + ph * 1.7);
    transformed.y += s * 0.55 * sin(uTime * 1.6 + ph) * (0.3 + 0.7 * gust) + uv.x * uWind.z * 0.018 * sin(uTime * 8.0 + ph * 5.0 + position.x * 3.0);
  }
  #else
    vL = transformed;
  #endif
  transformed.y += dot(transformed.xz, slope);
  transformed += pa.xyz;
  // The hill it stands on: a forest is lit as the hillside is, before it is lit tree by tree.
  vec4 G = textureLod(uGround, pa.xz / uLandSize + 0.5, 1.5);
  vHill.xz = (G.xy * 2.0 - 1.0); vHill.y = sqrt(max(0.05, 1.0 - dot(vHill.xz, vHill.xz))); vHill.w = pow(G.z, 1.4) * mix(0.76, 1.26, G.a);
  // Wrong level of detail for this distance: fold it up to nothing.
  if (vFade.x <= 0.0 || vFade.y >= 1.0) transformed = pa.xyz;
  vP = transformed;
  vKin = vec4(luck, position.y / way.y);
`,
});

const PLANT_PARS = /* glsl */ `
varying vec2 vFade; varying vec4 vKin; varying vec3 vP; varying vec3 vL; varying vec3 vNo; varying vec4 vHill; flat varying vec4 vLook;
uniform vec3 uEye; uniform sampler2D uLeaves;
${SHADE_GLSL}
`;

const SCREEN_DOOR = /* glsl */ `
  #ifdef SCREEN
  if (vFade.x < 1.0 || vFade.y > 0.0) {
    float grid = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    if (grid >= vFade.x || grid < vFade.y) discard;
  }
  #endif
`;

const LEAF_COLOUR = /* glsl */ `
  float away = length(vViewPosition);
  vec3 N = normalize(vNo);
  vec3 dx = dFdx(vL) * vLook.y, dy = dFdy(vL) * vLook.y;
  float hollow = 1.0;
  if (vLook.x > 0.0) {
    vec3 an = abs(N); bool ew = an.x > an.z;
    vec4 side = textureGrad(uLeaves, (ew ? vL.zy : vL.xy) * vLook.y, ew ? dx.zy : dx.xy, ew ? dy.zy : dy.xy);
    vec4 top = textureGrad(uLeaves, vL.xz * vLook.y + 0.5, dx.xz, dy.xz);
    float up = smoothstep(0.5, 0.8, an.y);
    vec4 lf = mix(side, top, up);
    // Seen edge-on a crown is a fringe of leaves, not the rim of a balloon.
    float rim = 1.0 - abs(dot(normalize(vNormal), normalize(vViewPosition)));
    // Far away the leaves have run together into one grey: ask for less there, or a flat crown is thinned to nothing.
    if (lf.b < smoothstep(0.36, 0.92, rim) * mix(0.72, 0.33, smoothstep(35.0, 150.0, away)) * vLook.x) discard;
    vec3 bump = mix(ew ? vec3(0.0, side.y - 0.5, side.x - 0.5) : vec3(side.x - 0.5, side.y - 0.5, 0.0), vec3(top.x - 0.5, 0.0, top.y - 0.5), up);
    N = normalize(N + bump * 1.9 * vLook.x);
    float l = sqrt(dot(diffuseColor.rgb, vec3(0.26, 0.64, 0.10))) * 1.42;
    float leafy = (lf.b - 0.44) * vLook.x;
    vec3 own = diffuseColor.rgb * clamp(1.0 + leafy * 1.9, 0.25, 2.0);
    // A tree in flower still has leaves.
    if (own.r > own.g * 1.7) own = mix(own, vec3(0.055, 0.125, 0.020) * (0.6 + 1.2 * lf.b), mix(smoothstep(0.38, 0.30, lf.a), 0.34, smoothstep(60.0, 180.0, away)) * vLook.x) * vec3(0.86, 0.9, 0.9);
    diffuseColor.rgb = mix(own, dyWood(clamp(l * 0.92 + leafy * 0.72 + (lf.a - 0.5) * 0.14 * vLook.x, 0.0, 1.0), vKin.y), vLook.z);
    // Looking in under a crown.
    if (!gl_FrontFacing) hollow = 0.42;
    // Far off, single crowns matter less than the shape of the hill under them.
    N = normalize(mix(N, vHill.xyz, vLook.z * 0.58 * smoothstep(60.0, 420.0, away)));
  } else {
    // The low sun is yellow enough: the leaf itself is green, or a row of palms is a row of straw.
    float green = smoothstep(0.98, 1.30, diffuseColor.g / max(diffuseColor.r, 1e-3));
    diffuseColor.rgb *= mix(vec3(0.90, 0.98, 1.08), vec3(1.10, 1.02, 0.86), vKin.y) * mix(vec3(1.0), vec3(0.76, 0.97, 1.05), green);
    // A trunk stands in the shade of its own crown.
    diffuseColor.rgb *= 1.0 - vLook.w * mix(0.35, 0.92, smoothstep(40.0, 170.0, away));
  }
  diffuseColor.rgb = dyMoon(diffuseColor.rgb * mix(0.86, 1.14, vKin.x) * hollow);
`;

const LEAF_LIGHT = /* glsl */ `
  float sunHere = dyShade(vP.xz);
  // Deep in a thicket the light comes from the top only.
  float dim = mix(1.0, 0.24 + 0.76 * smoothstep(0.05, 0.8, vKin.w), vKin.z);
  // What stands out on the beach is not in the hill's shade.
  float open = mix(min(1.0, 0.55 + 0.5 * vHill.w), vHill.w, min(1.0, vLook.z * 1.3));
  #if NUM_DIR_LIGHTS > 0
  {
    vec3 sun = directLight.color * RECIPROCAL_PI * sunHere * dim * mix(1.0, open, 0.45);
    float nl = dot(normal, directLight.direction);
    // A crown is no ball: light goes round it and into it.
    float wrap = clamp((nl + 0.30) / 1.30, 0.0, 1.0);
    reflectedLight.directDiffuse = diffuseColor.rgb * sun * wrap * wrap * 1.12;
    // And through it: a leaf against the sun is the brightest green there is.
    float against = max(dot(-geometryViewDir, directLight.direction), 0.0);
    float through = 0.15 * clamp(0.45 - nl, 0.0, 1.0) + 0.85 * pow(against, 5.0) * clamp(0.75 - nl * 0.6, 0.0, 1.0);
    if (vLook.y >= 0.0) reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.45, 1.3, 0.42) * sun * through;
  }
  #endif
  reflectedLight.indirectDiffuse *= dim * open;
`;

/** Coral is seen by whoever has just fallen off, from a metre away: knobs and pits, and algae where it pleased. */
const CORAL_COLOUR = /* glsl */ `
  vec3 N = normalize(vNo); vec3 an = abs(N);
  vec2 q = an.y > 0.55 ? vL.xz : an.x > an.z ? vL.zy : vL.xy;
  vec4 knobs = texture(uBedTile, q * 0.62 + vKin.xz); vec4 pits = texture(uBedTile, q * 2.3 + vKin.zy);
  float up = knobs.r * 0.62 + pits.r * 0.38;
  diffuseColor.rgb *= (0.36 + 0.98 * up) * (0.78 + 0.44 * pits.a);
  diffuseColor.rgb = mix(diffuseColor.rgb, dot(diffuseColor.rgb, vec3(0.4)) * vec3(0.95, 1.10, 0.62), smoothstep(0.50, 0.72, knobs.b) * 0.55);
`;

const STONE_COLOUR = /* glsl */ `
  float away = distance(uEye, vP);
  Stone st = dyStone(vP, normalize(vNo), dFdx(vP), dFdy(vP), 0.085, vKin.x * 0.5 - 0.25, 1.0 - smoothstep(60.0, 220.0, away));
  // The model's own light and dark, on the island's own rock.
  float own = clamp(dot(diffuseColor.rgb, vec3(0.34, 0.45, 0.21)) * 5.0, 0.25, 1.5);
  diffuseColor.rgb = dyMoon(mix(st.col, diffuseColor.rgb, 0.25) * mix(own, 1.0, 0.25) * mix(0.86, 1.14, vKin.x));
  vec3 N = st.n;
`;

const STONE_LIGHT = /* glsl */ `
  float sunHere = dyShade(vP.xz);
  reflectedLight.directDiffuse *= sunHere;
  if (st.wet > 0.01) {
    // The water lies over the cracks: it shines the way the stone lies, not the way each crack does.
    vec3 film = normalize(mix(normalize(vNo), st.n, 0.35));
    vec3 toEye = (uEye - vP) / max(away, 1e-3);
    vec3 r = reflect(-toEye, film); r.y = abs(r.y);
    totalEmissiveRadiance += (dySky(r, 0.4) * (0.02 + 0.6 * pow(1.0 - max(dot(film, toEye), 0.0), 5.0)) + uSun * pow(max(dot(r, uSunDir), 0.0), 50.0) * 0.4 * sunHere) * st.wet;
  }
`;

/**
 * A frond far off is thinner than a pixel. Where the middle of the pixel misses it, its colour would be worked out for
 * a spot beside the leaf and come out black, or twice as bright, and a palm in the wind would glitter. So ask for a spot that is on it.
 */
const ON_IT = {
  vertex: THREE.ShaderChunk.color_pars_vertex.replaceAll("varying", "centroid varying"),
  fragment: THREE.ShaderChunk.color_pars_fragment.replaceAll("varying", "centroid varying"),
};

const NORMAL = "vec3 normal = normalize((viewMatrix * vec4(N, 0.0)).xyz);\nvec3 nonPerturbedNormal = normal;";

// ---------------------------------------------------------------- the planting

/** One kind at one level of detail: one draw call. */
type Slot = {
  kind: number;
  lod: number;
  mesh: THREE.Mesh<THREE.InstancedBufferGeometry>;
  ids: Uint32Array;
  attr: THREE.InstancedBufferAttribute;
  n: number;
  tris: number;
};

type Run = { kind: number; from: number; n: number; small: boolean };
type Cell = { x: number; y: number; z: number; r: number; top: number; runs: Run[]; hidden: boolean; d: number };

export type Planting = {
  group: THREE.Group;
  /** What was handed to the renderer this frame. */
  readonly stats: { triangles: number; calls: number; plants: number; detail: number };
  /** `beside`: triangles in view this frame that are not plants. The plants take what the budget has left. */
  update(camera: THREE.PerspectiveCamera, beside?: number): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

const CELL = 64;
/** The share of its distance over which one level of detail gives way to the next. */
const SOFT = 0.05;

/** Call before createTerrain: the shade of the trees goes into the ground's map. */
export const createPlanting = (world: World, flora: THREE.Object3D, quality: QualityTier): Planting => atOnce(plantingWork(world, flora, quality));

export function* plantingWork(world: World, flora: THREE.Object3D, quality: QualityTier): Work<Planting> {
  const s = yield* surveyWork(world);
  const models = modelsIn(flora);
  yield;
  const list = yield* scatter(s);

  // ---------------- put them in order: by square, by kind, the ones that matter first
  const half = s.size / 2;
  const across = Math.ceil(s.size / CELL);
  const order: number[] = [];
  const keys = new Float64Array(list.length / STRIDE);
  for (let i = 0; i < keys.length; i++) {
    const o = i * STRIDE;
    if (!models.has(KINDS[list[o]].node)) continue;
    const cx = Math.min(across - 1, Math.max(0, Math.floor((list[o + 1] + half) / CELL)));
    const cz = Math.min(across - 1, Math.max(0, Math.floor((list[o + 3] + half) / CELL)));
    keys[i] = (cz * across + cx) * KINDS.length + list[o] + list[o + 11] * 0.999;
    order.push(i);
  }
  yield;
  order.sort((a, b) => keys[a] - keys[b]);
  yield;

  const count = order.length;
  const tall = Math.max(1, Math.ceil((count * 2) / WIDE));
  const data = new Float32Array(WIDE * tall * 4);
  const cells: Cell[] = [];
  const totals = new Int32Array(KINDS.length);
  {
    let was = -1;
    let cell: Cell | null = null;
    let run: Run | null = null;
    const lo = [0, 0, 0];
    const hi = [0, 0, 0];
    const shut = () => {
      if (!cell) return;
      cell.x = (lo[0] + hi[0]) / 2;
      cell.y = (lo[1] + hi[1]) / 2;
      cell.z = (lo[2] + hi[2]) / 2;
      cell.r = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2;
      cell.top = hi[1];
    };
    for (let q = 0; q < count; q++) {
      const o = order[q] * STRIDE;
      const k = list[o];
      const id = Math.floor(keys[order[q]] / KINDS.length);
      if (id !== was) {
        shut();
        was = id;
        cell = { x: 0, y: 0, z: 0, r: 0, top: 0, runs: [], hidden: false, d: 0 };
        cells.push(cell);
        lo.fill(1e9);
        hi.fill(-1e9);
        run = null;
      }
      if (!run || run.kind !== k) {
        const n: string = KINDS[k].node;
        run = { kind: k, from: q, n: 0, small: n === "grass" || n === "fern" || n === "bush" || n === "hibiscus" };
        cell?.runs.push(run);
      }
      run.n++;
      totals[k]++;
      const x = list[o + 1];
      const y = list[o + 2];
      const z = list[o + 3];
      const size = list[o + 4];
      for (let i = 1; i < 8; i++) data[q * 8 + i - 1] = list[o + i];
      data[q * 8 + 7] = Math.round(list[o + 8] * 63) + (Math.round(list[o + 9] * 63) << 6) + (Math.round(Math.min(1, list[o + 10]) * 63) << 12);
      const reach = KINDS[k].tall * size * 0.75 + 2;
      lo[0] = Math.min(lo[0], x - reach);
      lo[1] = Math.min(lo[1], y - 5);
      lo[2] = Math.min(lo[2], z - reach);
      hi[0] = Math.max(hi[0], x + reach);
      hi[1] = Math.max(hi[1], y + KINDS[k].tall * size);
      hi[2] = Math.max(hi[2], z + reach);
    }
    shut();
  }
  const plants = new THREE.DataTexture(data, WIDE, tall, THREE.RGBAFormat, THREE.FloatType);
  plants.minFilter = plants.magFilter = THREE.NearestFilter;
  plants.needsUpdate = true;

  // ---------------- their shade, on the ground
  yield;
  const shadow = (q: number) => {
    const o = order[q] * STRIDE;
    const [wide, dark] = KINDS[list[o]].shade;
    const rad = wide * list[o + 4];
    if (rad <= 0) return;
    const u = (list[o + 1] + half) / s.cell - 0.5;
    const v = (list[o + 3] + half) / s.cell - 0.5;
    const k = rad / s.cell;
    for (let j = Math.max(0, Math.ceil(v - k)); j <= Math.min(s.n - 1, v + k); j++)
      for (let i = Math.max(0, Math.ceil(u - k)); i <= Math.min(s.n - 1, u + k); i++) {
        const d = Math.sqrt((i - u) * (i - u) + (j - v) * (j - v)) / k;
        if (d >= 1) continue;
        const at = j * s.n + i;
        // Two crowns over the same spot leave less light than one, never less than none.
        s.cover[at] = 255 - (255 - s.cover[at]) * (1 - dark * (1 - d * d * d));
      }
  };
  // The survey outlives the island: a second one on the same world would stand in the shade of both.
  s.cover.fill(0);
  for (let q = 0; q < count; q++) {
    shadow(q);
    if (q % 4096 === 4095) yield;
  }

  // ---------------- one mesh for each kind and level of detail
  const group = new THREE.Group();
  group.name = "plants";
  const made: { kind: number; lod: number; g: THREE.BufferGeometry }[] = [];
  KINDS.forEach((k, i) => {
    if (!totals[i]) return;
    (models.get(k.node) ?? []).forEach((g, lod) => made.push({ kind: i, lod, g }));
  });
  const slotCount = Math.max(1, made.length);
  // All noughts: three's own w is 1.
  const four = () => Array.from({ length: slotCount }, () => new THREE.Vector4(0, 0, 0, 0));
  const bands = four();
  // How a kind moves, and what it looks like: two rows of a small texture. As lists of uniforms beside the bands they
  // took 239 of the 256 rows a phone has to have, and a shadow map in the scene takes nine more.
  const kinds = new Float32Array(slotCount * 2 * 4);
  made.forEach(({ kind, lod }, i) => {
    const k: Kind = KINDS[kind];
    const lastOne = !made.some((m) => m.kind === kind && m.lod > lod);
    // The painted hill rises to meet a treetop on its way out; anything else goes down to nothing.
    kinds.set([k.sway, k.tall, k.lean, lastOne && !k.meets ? (k.end === "wood" ? 0.4 : 0) : -1], i * 4);
    // The nearest model has leaves of its own; the painted ones only fill in.
    if (k.leaves) kinds.set([k.leaves[0] * (lod === 0 && k.reach.length > 0 ? 0.45 : 1), 1 / k.leaves[1], k.wood ?? 0, k.from === "wood" ? 1 : 0], (slotCount + i) * 4);
  });
  const kindMap = new THREE.DataTexture(kinds, slotCount, 2, THREE.RGBAFormat, THREE.FloatType);
  kindMap.minFilter = kindMap.magFilter = THREE.NearestFilter;
  kindMap.needsUpdate = true;
  const leaves = yield* leafTexture();
  const uniforms = {
    ...SHADE,
    ...WIND,
    ...LAND,
    uPlants: { value: plants },
    uLeaves: { value: leaves },
    uBand: { value: bands },
    uKinds: { value: kindMap },
    uEye: { value: new THREE.Vector3() },
  };
  const read = plantRead(slotCount);

  const cloth = (stuff: Kind["stuff"], screen: boolean): THREE.MeshLambertMaterial => {
    const m = new THREE.MeshLambertMaterial({ vertexColors: true, side: stuff === "leaf" ? THREE.DoubleSide : THREE.FrontSide });
    m.name = `plants:${stuff}`;
    m.defines = { ...(screen ? { SCREEN: "" } : {}), ...(stuff === "leaf" ? { SWAYS: "" } : {}) };
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms, stuff === "rock" ? STONE : stuff === "coral" ? { uBedTile: SEABED_UNIFORMS.uBedTile } : {});
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", `#include <common>\n${read.head}`)
        .replace("#include <color_pars_vertex>", ON_IT.vertex)
        .replace("#include <beginnormal_vertex>", read.normal)
        .replace("#include <begin_vertex>", read.place);
      const [more, colour, light] =
        stuff === "leaf" ? [WOOD_GLSL, LEAF_COLOUR, LEAF_LIGHT] : stuff === "rock" ? [STONE_GLSL, STONE_COLOUR, STONE_LIGHT] : ["uniform sampler2D uBedTile;", CORAL_COLOUR, ""];
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", `#include <common>\n${PLANT_PARS}${more}`)
        .replace("#include <color_pars_fragment>", ON_IT.fragment)
        .replace("#include <map_fragment>", SCREEN_DOOR)
        .replace("#include <color_fragment>", `#include <color_fragment>\n${colour}`)
        // The models' normals say which way a crown faces, so a leaf seen from behind is lit the same: no flipping.
        .replace("#include <normal_fragment_begin>", NORMAL)
        .replace("#include <aomap_fragment>", light);
    };
    m.customProgramCacheKey = () => `dyning-${stuff}-${screen}-${slotCount}`;
    return dress(m);
  };
  const cloths = new Map<string, THREE.MeshLambertMaterial>();
  const clothFor = (stuff: Kind["stuff"], screen: boolean) => {
    const key = `${stuff}${screen}`;
    const had = cloths.get(key);
    if (had) return had;
    const m = cloth(stuff, screen);
    cloths.set(key, m);
    return m;
  };

  const slots: Slot[] = made.map(({ kind, lod, g }) => {
    const ids = new Uint32Array(totals[kind]);
    const attr = new THREE.InstancedBufferAttribute(ids, 1);
    attr.setUsage(THREE.DynamicDrawUsage);
    const ig = new THREE.InstancedBufferGeometry();
    ig.index = g.index;
    for (const name of ["position", "normal", "color", "uv"]) if (g.hasAttribute(name)) ig.setAttribute(name, g.getAttribute(name));
    ig.setAttribute("aId", attr);
    ig.instanceCount = 0;
    const mesh = new THREE.Mesh(ig, clothFor(KINDS[kind].stuff, TIERS[quality].screen));
    mesh.name = `plants:${KINDS[kind].id}_lod${lod}`;
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    mesh.visible = false;
    group.add(mesh);
    return { kind, lod, mesh, ids, attr, n: 0, tris: (g.index ? g.index.count : g.getAttribute("position").count) / 3 };
  });
  const slotsOf = KINDS.map((_, k) => slots.map((q, i) => (q.kind === k ? i : -1)).filter((i) => i >= 0));

  // ---------------- each frame
  let tier = TIERS[quality];
  let detail = 1;
  const stats = { triangles: 0, calls: 0, plants: 0, detail: 1 };
  const frustum = new THREE.Frustum();
  const both = new THREE.Matrix4();
  const ball = new THREE.Sphere();
  const last = new THREE.Vector3(1e9, 0, 0);
  let next = 0;

  /** Set where each level of detail begins and ends. */
  const measure = (zoom: number) => {
    // First the far ends come nearer: painted treetops take over from planted ones, and nobody can tell. Only then does the detail give way.
    const close = 0.55 + 0.45 * ramp(0.7, 1, detail);
    const forest = FOREST.uForest.value.set(tier.wood[0] * close, tier.wood[1] * close);
    const f = tier.reach * Math.min(1, detail / 0.85) * zoom;
    for (let k = 0; k < KINDS.length; k++) {
      const mine = slotsOf[k];
      const kind: Kind = KINDS[k];
      const gone = kind.end === "wood" ? forest.y : kind.meets ? kind.end * f : kind.end * tier.end * Math.min(1.4, zoom) * (kind.end < 700 ? close : 1);
      const going = kind.end === "wood" ? forest.x : gone * (kind.meets ? 1 - SOFT : 0.84);
      let b1 = kind.from === "wood" ? forest.y : kind.from ? kind.from * f : 0;
      let b0 = kind.from === "wood" ? forest.x : b1 * (1 - SOFT);
      for (let at = 0; at < mine.length; at++) {
        const slot = slots[mine[at]];
        const lastOne = at === mine.length - 1;
        const reach = kind.reach[slot.lod];
        const far = lastOne || reach === undefined ? gone : Math.min(gone, reach * f);
        if ((!lastOne && slot.lod < tier.first) || far <= b1) {
          bands[mine[at]].set(-2, -1, -2, -1); // never
          continue;
        }
        const near = far === gone ? going : far * (1 - SOFT);
        bands[mine[at]].set(b0, b1, near, far);
        b0 = near;
        b1 = far;
      }
    }
  };

  /** Is there a hill between the eye and this whole square? */
  const behindHill = (eye: THREE.Vector3, c: Cell): boolean => {
    const dx = c.x - eye.x;
    const dz = c.z - eye.z;
    const d = Math.hypot(dx, dz);
    if (d < 190) return false;
    for (let side = -1; side <= 1; side++) {
      const ex = c.x - (dz / d) * side * 40;
      const ez = c.z + (dx / d) * side * 40;
      let open = true;
      let t = 0.06;
      const end = 1 - 62 / d;
      while (t < end) {
        const i = Math.floor((eye.x + (ex - eye.x) * t + half) / s.cell);
        const j = Math.floor((eye.z + (ez - eye.z) * t + half) / s.cell);
        if (i >= 0 && j >= 0 && i < s.n && j < s.n && s.height[j * s.n + i] > eye.y + (c.top + 3 - eye.y) * t + 1) {
          open = false;
          break;
        }
        t += Math.max(12, d * 0.018) / d;
      }
      if (open) return false;
    }
    return true;
  };

  const near: Cell[] = [];
  return {
    group,
    stats,
    update(camera, beside = 0) {
      const eye = camera.position;
      uniforms.uEye.value.copy(eye);
      both.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(both);
      // A narrow lens brings things nearer.
      measure(Math.min(2.2, Math.max(0.6, 0.62 / Math.tan((camera.fov * Math.PI) / 360))));

      // Hills in the way: all of them after a jump, else a few squares each frame.
      if (cells.length) {
        const look = last.distanceToSquared(eye) > 40 * 40 ? cells.length : Math.ceil(cells.length / 14);
        for (let i = 0; i < look; i++) {
          const c = cells[next];
          next = (next + 1) % cells.length;
          c.hidden = behindHill(eye, c);
        }
      }
      last.copy(eye);

      near.length = 0;
      for (const c of cells) {
        if (c.hidden) continue;
        ball.center.set(c.x, c.y, c.z);
        ball.radius = c.r;
        if (!frustum.intersectsSphere(ball)) continue;
        c.d = ball.center.distanceTo(eye);
        near.push(c);
      }
      // Near ones first, so that they hide the rest.
      near.sort((a, b) => a.d - b.d);

      for (const q of slots) q.n = 0;
      const diver = eye.y < 1.4;
      for (const c of near) {
        const d0 = Math.max(0, c.d - c.r) * 0.96;
        const d1 = (c.d + c.r) * 1.04;
        for (const run of c.runs) {
          if (KINDS[run.kind].stuff === "coral" && !diver) continue;
          const n = run.small ? Math.ceil(run.n * tier.small) : run.n;
          for (const i of slotsOf[run.kind]) {
            const b = bands[i];
            if (b.w <= 0 || d0 > b.w || d1 < b.x) continue;
            const slot = slots[i];
            const tag = i << 20;
            const whole = d0 >= b.x && d1 <= b.w;
            for (let q = run.from; q < run.from + n; q++) {
              if (!whole) {
                const o = q * 8;
                const d = Math.sqrt((data[o] - eye.x) ** 2 + (data[o + 1] - eye.y) ** 2 + (data[o + 2] - eye.z) ** 2);
                if (d * 1.04 < b.x || d * 0.96 > b.w) continue;
              }
              slot.ids[slot.n++] = tag | q;
            }
          }
        }
      }

      stats.triangles = stats.calls = stats.plants = 0;
      for (const q of slots) {
        q.mesh.visible = q.n > 0;
        q.mesh.geometry.instanceCount = q.n;
        if (!q.n) continue;
        q.attr.clearUpdateRanges();
        q.attr.addUpdateRange(0, q.n);
        q.attr.needsUpdate = true;
        stats.triangles += q.n * q.tris;
        stats.plants += q.n;
        stats.calls++;
      }
      stats.detail = detail;
      // Too much in view: draw things in a little, and let them out again when there is room.
      const all = stats.triangles + beside;
      if (all > tier.most) detail = Math.max(0.35, detail * (all > tier.most * 1.25 ? 0.96 : 0.99));
      else if (all < tier.most * 0.88) detail = Math.min(1, detail * 1.006);
    },
    // While somebody is riding: so only numbers change, and no shader is built anew. How two levels cross stays as it was at the start.
    setQuality(q) {
      tier = TIERS[q];
      detail = 1;
    },
    dispose() {
      for (const q of slots) q.mesh.geometry.dispose();
      for (const m of cloths.values()) m.dispose();
      plants.dispose();
      kindMap.dispose();
      leaves.dispose();
      group.clear();
    },
  };
}
