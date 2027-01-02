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
 *
 * Now that somebody walks here: nothing with a trunk stands where the ground
 * was cleared (survey.clear), in a meadow, on a path or in a wall, there are
 * single trees everywhere under the knots of treetops, and when the close
 * models have come (near.v1.glb) they take the place of the finest level.
 */
import * as THREE from "three";
import { FALL, LIGHT, PLACES, SOLIDS } from "../content/places";
import type { Land } from "../land/format";
import type { World } from "../sea/field";
import type { QualityTier } from "../types";
import { LAMPLIGHT, LAMPLIGHT_GLSL, LAMPS_GLSL, LAMPS_ON, NEAREST } from "./lamps";
import { dress } from "./light";
import { TURN } from "./order";
import { SEABED_UNIFORMS, atOnce, dice, fbm, ramp, type Work } from "./seabed";
import { castOf } from "./shade";
import {
  CAST, CAST_GLSL, FOREST, LAND, SHADE, SHADE_GLSL, STONE, STONE_GLSL, SURF, SURF_GLSL, THROUGH_GLSL, TRUNKS, UNDER_GLSL, WOOD_GLSL, ZONE, barenessAt, meadowAt, onFoot, readWays, reliefTexture, surveyWork, waysOf, type Survey,
} from "./terrain";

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
  /** Close by near.ts has better ones: these begin where its ring ends. */
  yields?: boolean;
};

/** Its stem at breast height, m, by model, and whether he can climb it (palms). Whoever is not in here is low, or a stone. */
const STEMS: Partial<Record<string, readonly [radius: number, palm: boolean]>> = {
  palm_a: [0.20, true], palm_b: [0.20, true], palm_c: [0.19, true], tree_a: [0.46, false], tree_b: [0.50, false], tree_c: [0.38, false], flamboyant: [0.44, false], pandanus: [0.32, false],
};

/** The foot of what has a trunk, by model: how far out its roots reach, and how far down they go by themselves, m. */
const FEET: Partial<Record<string, readonly [wide: number, deep: number]>> = {
  palm_a: [0.5, 0.7], palm_b: [0.5, 0.7], palm_c: [0.5, 0.6], tree_a: [1.3, 0.55], tree_b: [1.4, 0.55], tree_c: [1.05, 0.55], flamboyant: [1.2, 0.55], pandanus: [0.6, 0.35],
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
  { id: "bush", node: "bush", stuff: "leaf", reach: [22, 74], end: 330, sway: 0.13, tall: 1.5, shade: [1.8, 0.6], lean: 0.7, leaves: [0.9, 3.1], wood: 0.45 },
  { id: "hibiscus", node: "hibiscus", stuff: "leaf", reach: [22, 80], end: 330, sway: 0.13, tall: 2, shade: [1.6, 0.6], lean: 0.7, leaves: [0.7, 2.9] },
  { id: "fern", node: "fern", stuff: "leaf", reach: [], end: 72, sway: 0.1, tall: 0.8, shade: [1.3, 0.35], lean: 0.8, yields: true },
  { id: "grass", node: "grass", stuff: "leaf", reach: [], end: 78, sway: 0.13, tall: 0.6, shade: [0, 0], lean: 0.9, yields: true },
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
  /** Triangles in view at most, the ground with them: from the water, and while he walks (there are houses then, and grass, and what is far off stands behind what is near). */
  most: number;
  foot: number;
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
  /** How far round him each leaf throws its own shadow, m; further off (as far as shade.ts looks) a crown does as a whole. 0: nobody does, and the ground paints them. */
  throws: number;
};
const TIERS: Record<QualityTier, Tier> = {
  high: { most: 880_000, foot: 460_000, reach: 1, end: 1, first: 0, wood: [980, 1360], small: 1, screen: true, throws: 25 },
  medium: { most: 385_000, foot: 300_000, reach: 0.66, end: 0.8, first: 0, wood: [540, 780], small: 0.7, screen: true, throws: 15 },
  low: { most: 142_000, foot: 112_000, reach: 0.5, end: 0.62, first: 1, wood: [300, 450], small: 0.4, screen: false, throws: 0 },
};


/** Where he is (x, y, z of his chest; w 1) while he is on land: leaves between him and the eye step aside. near.ts keeps it. */
export const SIGHT = { uMan: { value: new THREE.Vector4(0, 0, 0, 0) } };
/**
 *   float dySight(vec3 P)
 * 0 where a leaf may be seen, 1 where it would be in the way: right in front of the eye, or on the line from there to him.
 * Needs uEye declared before it.
 */
export const SIGHT_GLSL = /* glsl */ `
uniform vec4 uMan;
float dySight(vec3 P) {
  vec3 v = P - uEye; float gone = 1.0 - smoothstep(0.7, 2.1, length(v));
  if (uMan.w > 0.5) { vec3 to = uMan.xyz - uEye; float l = max(length(to), 0.01); to /= l; float t = dot(v, to); gone = max(gone, (1.0 - smoothstep(0.45, 1.05, length(v - to * t))) * step(0.0, t) * (1.0 - smoothstep(l - 1.2, l - 0.5, t))); }
  return gone;
}
`;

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
const KNOT = [[0.6, 4.6], [-4.7, -2.6], [4.9, -3.4]] as const;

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
    const size = o.s ?? 1;
    const here = o.y ?? s.groundAt(x, z);
    let y = here - (o.sink ?? 0);
    // On a hillside the ground falls away under the roots on one side, and there a tree stood on its toes with daylight
    // under it. It goes as deep as it takes, or as deep as it can without its lowest boughs lying on the ground.
    const { node, lean } = KINDS[k];
    const foot = o.y === undefined ? FEET[node] : undefined;
    if (foot) {
      for (let i = 0; i < 8; i++) {
        const dx = foot[0] * size * Math.cos((i * Math.PI) / 4);
        const dz = foot[0] * size * Math.sin((i * Math.PI) / 4);
        y = Math.min(y, s.groundAt(x + dx, z + dz) - lean * (gx * dx + gz * dz) + foot[1] * size - 0.03);
      }
      y = Math.max(y, here - 2.6 * size);
    }
    out.push(k, x, y, z, size, o.yaw ?? r() * TAU, gx, gz, r(), Math.min(1, Math.max(0, o.hue ?? hueAt(x, z))), o.shut ?? 0, o.rank ?? r());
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
  // His own house and the light have stood here longest: the forest grew round them.
  const HOME = { x: -68, z: -45, yaw: (6 * Math.PI) / 180 };
  const lit = [{ ...HOME, room: 5.5 }, { ...LIGHT, room: 9 }];
  /** Room for the houses: nothing on them, and nothing tall right in front of a door. */
  const clear = (x: number, z: number, room: number) => lit.every((b) => Math.hypot(x - b.x, z - b.z) > b.room + room) && dry(x, z, room);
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

  // By his house: somebody before him had a garden.
  {
    const b = HOME;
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
  {
    const b = LIGHT;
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

  // The shower: its face, with the cave behind the water, is a model of its own. Here only the columns on both sides of it, and green that leans out to look.
  for (const [dx, dz, node, size, yaw] of [
    [-35, 9.5, "cliff_a", 0.4, -0.8], [36, 10, "cliff_a", 0.42, 0.8],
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
    if (tall.take(x, z, 11)) put("flamboyant", x, z, { s: (0.85 + 0.35 * r()) * (deep > 24 ? 1.16 : 1), sink: 0.3 });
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
    const size = (0.66 + 0.42 * ramp(2, 16, deep)) * (0.86 + 0.34 * r()) * (small ? 0.72 : 1);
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
    // Close by, single trees stand ready in the same spot. Those far from the sea throw dice of their own: they came later,
    // and nothing else was to move for them.
    const usual = r;
    if (s.shoreAt(x, z) > 205) r = dice(Math.abs(Math.round(x * 13) * 31 + Math.round(z * 13)));
    for (const [dx, dz] of KNOT) {
      const a = Math.cos(yaw) * dx + Math.sin(yaw) * dz + 1.6 * (r() - 0.5);
      const b = Math.cos(yaw) * dz - Math.sin(yaw) * dx + 1.6 * (r() - 0.5);
      // He walks under them: the lowest boughs hang over his head, but for the ones the wind has kept small up on the ridge.
      const grown = size * (0.62 + 0.26 * r());
      const node_ = pick<Id>([["near_a", 0.44], ["near_c", 0.42], ["near_b", 0.14]]);
      const least = node_ === "near_b" ? 0.66 : 0.92;
      put(node_, x + a * size, z + b * size, { s: grown + Math.max(0, least + 0.34 * grown - grown) * ramp(230, 120, y), sink: 0.3, shut: 0.55 + 0.35 * r(), rank: 0.3 * r(), hue: hue + 0.2 * (r() - 0.5) });
    }
    r = usual;
  });

  // What stands head and shoulders over the rest: giants, and palms along the ridges.
  yield* each(21, 7, 210, 191, (x, z, y) => {
    const deep = deepAt(x, z);
    if (deep < 24 || s.read(s.rock, x, z) > 0.5 || !clear(x, z, 12)) return;
    const e = 16;
    const ridge = y - (s.groundAt(x + e, z) + s.groundAt(x - e, z) + s.groundAt(x, z + e) + s.groundAt(x, z - e)) / 4;
    const palms = fbm(x / 90 + 31, z / 90 + 12, 3) + 0.16 * ramp(0, 3, ridge) - 0.4 * ramp(110, 200, y);
    if (r() < 0.06 + 0.6 * ramp(0.05, 0.35, palms)) put(r() < 0.7 ? "hill_a" : "hill_b", x, z, { s: 1.06 + 0.32 * r(), sink: 0.15, shut: 0.5, rank: 0.5 * r() });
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

/**
 * Does it stay, where people have cleared the ground? What was planted before
 * they came is gone through again at the end, so the rest of the island is
 * the same as it was. luck: a number of its own, 0..1.
 */
function stays(s: Survey, k: Kind, x: number, z: number, size: number, luck: number): boolean {
  const stem = STEMS[k.node];
  const knot = k.node.startsWith("canopy");
  // The shower's face is a model of its own: a bank or a rock of ours in it comes up through the floor of its cave.
  if (/^(bank|rock)/.test(k.id) && Math.abs(x - FALL.x - 4) < 34 && z > FALL.z - 12 && z < FALL.z + 22) return false;
  if (k.stuff === "coral" || k.node.startsWith("cliff")) return true;
  const room = knot ? 3.6 * size : stem ? 2 : 1;
  let clear = s.read(s.clear, x, z);
  for (let a = 0; a < 6; a++) clear = Math.max(clear, s.read(s.clear, x + Math.sin(a * 1.0472) * room, z + Math.cos(a * 1.0472) * room));
  if (k.stuff === "rock") return clear < 0.6;
  const open = meadowAt(x, z);
  if (knot) return clear < 0.66 && open < 0.5;
  if (stem) {
    const [, palm] = stem;
    if (clear > 0.73) return false;
    if (clear > 0.52) return palm && luck < 0.4;
    return open < 0.35 || luck < (palm ? 0.12 : k.node === "flamboyant" ? 0.5 : 0.03);
  }
  if (clear > 0.96 || barenessAt(s, x, z) > 0.3) return false;
  if (k.node === "bush" || k.node === "hibiscus") return luck < (open > 0.4 ? 0.22 : clear > 0.6 ? 0.35 : 1);
  return true;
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

/** The same round thing with fewer corners: all that share a cube of `cell` metres become one. For what is far off. */
function coarser(g: THREE.BufferGeometry, cell: number): THREE.BufferGeometry {
  const names = ["position", "normal", "color", "uv"].filter((n) => g.hasAttribute(n));
  const from = names.map((n) => g.getAttribute(n));
  const pos = from[0];
  const at = new Map<string, number>();
  const sums: number[][] = [];
  const mine = Array.from({ length: pos.count }, (_, i) => {
    const key = [pos.getX(i), pos.getY(i), pos.getZ(i)].map((v) => Math.round(v / cell)).join();
    let k = at.get(key);
    if (k === undefined) {
      k = sums.length;
      at.set(key, k);
      sums.push([0, ...from.flatMap((a) => Array.from({ length: a.itemSize }, (_n, c) => (a === from[2] || a === from[3] ? a.getComponent(i, c) : 0)))]);
    }
    const s = sums[k];
    s[0]++;
    // Where they lie and how they face is shared; a colour is one of theirs, or a bush in flower would turn brown.
    for (let c = 0; c < 3; c++) s[1 + c] += pos.getComponent(i, c);
    for (let c = 0; c < 3; c++) s[4 + c] += from[1].getComponent(i, c);
    return k;
  });
  const index: number[] = [];
  const seen = new Set<string>();
  const corners = g.index ? g.index.count : pos.count;
  for (let t = 0; t + 2 < corners; t += 3) {
    const [a, b, c] = [t, t + 1, t + 2].map((q) => mine[g.index ? g.index.getX(q) : q]);
    if (a === b || b === c || c === a) continue;
    const key = [a, b, c].sort((x, y) => x - y).join();
    if (seen.has(key)) continue;
    seen.add(key);
    index.push(a, b, c);
  }
  const out = new THREE.BufferGeometry();
  out.setIndex(index);
  let o = 1;
  names.forEach((name, i) => {
    const wide = from[i].itemSize;
    const px = new Float32Array(sums.length * wide);
    sums.forEach((s, k) => {
      const l = name === "position" ? s[0] : name === "normal" ? Math.hypot(s[o], s[o + 1], s[o + 2]) || 1 : 1;
      for (let c = 0; c < wide; c++) px[k * wide + c] = s[o + c] / l;
    });
    out.setAttribute(name, new THREE.BufferAttribute(px, wide));
    o += wide;
  });
  return out;
}

/** A crown without the loose leaves that hang straight down from it: from the sea they fray its edge, from beside the tree they are black thorns. */
function thornless(g: THREE.BufferGeometry): THREE.BufferGeometry {
  const ix = g.index;
  const wind = g.getAttribute("uv");
  if (!ix || !wind) return g;
  const pos = g.getAttribute("position");
  const used = new Uint16Array(pos.count);
  for (let i = 0; i < ix.count; i++) used[ix.getX(i)]++;
  const keep: number[] = [];
  for (let t = 0; t + 2 < ix.count; t += 3) {
    const face = [ix.getX(t), ix.getX(t + 1), ix.getX(t + 2)];
    // Loose: it shares no corner with the rest. And bark is no leaf.
    if (face.every((i) => used[i] === 1 && wind.getY(i) >= 0.0005)) {
      const [low, mid, high] = face.map((i) => new THREE.Vector3().fromBufferAttribute(pos, i)).sort((a, b) => a.y - b.y);
      const tip = low.sub(mid.add(high).multiplyScalar(0.5));
      if (tip.y < -0.72 * tip.length()) continue;
    }
    keep.push(...face);
  }
  const out = new THREE.BufferGeometry();
  for (const name of Object.keys(g.attributes)) out.setAttribute(name, g.getAttribute(name));
  out.setIndex(keep);
  return out;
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
  for (const name of ["bush", "hibiscus"]) {
    const all = found.get(name);
    if (all?.length === 2 && all[1].hasAttribute("normal") && all[1].hasAttribute("color")) all.push(coarser(all[1], 0.62));
  }
  for (const name of ["tree_a", "tree_b", "tree_c", "flamboyant"]) {
    const all = found.get(name);
    if (all?.[2]) all[2] = thornless(all[2]);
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

/** The models of near.v1.glb by name, and the picture they are cut out of. */
export type Close = { models: Map<string, THREE.BufferGeometry>; colour: THREE.Texture | null; relief: THREE.Texture | null };
export function closeModels(scene: THREE.Object3D): Close {
  const out: Close = { models: new Map(), colour: null, relief: null };
  scene.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    out.models.set(o.name, o.geometry as THREE.BufferGeometry);
    const m = o.material as THREE.MeshStandardMaterial;
    out.colour ??= m.map;
    out.relief ??= m.normalMap;
  });
  for (const t of [out.colour, out.relief]) if (t) t.anisotropy = 4;
  return out;
}

/**
 * The middle of a stem at any height, from a model's own bark: how far it has
 * strayed from its foot halfway up and at its top, m. Palms lean, and whoever
 * climbs one has to go with it.
 */
function strayOf(g: THREE.BufferGeometry): readonly [high: number, x1: number, z1: number, x2: number, z2: number] {
  const p = g.getAttribute("position");
  const w = g.getAttribute("uv");
  let top = 0;
  for (let i = 0; i < p.count; i++) if (w.getY(i) < 0.0005) top = Math.max(top, p.getY(i));
  const at = (from: number, to: number): [number, number] => {
    let [x, z, n] = [0, 0, 0];
    for (let i = 0; i < p.count; i++) {
      const y = p.getY(i) / (top || 1);
      if (w.getY(i) >= 0.0005 || y < from || y > to) continue;
      x += p.getX(i);
      z += p.getZ(i);
      n++;
    }
    return n ? [x / n, z / n] : [0, 0];
  };
  const [x0, z0] = at(-0.02, 0.05);
  const [x1, z1] = at(0.38, 0.62);
  const [x2, z2] = at(0.9, 1);
  return [top, x1 - x0, z1 - z0, x2 - x0, z2 - z0];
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
#ifndef CASTS
varying vec3 vLamps;
${LAMPLIGHT_GLSL}
#endif
#ifdef SWAYS
uniform sampler2D uZone;
#endif
#ifdef CARD
attribute vec2 uv1; varying vec3 vCut; uniform sampler2D uBedTile;
#endif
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
  #ifdef CASTS
  band = vec4(-1.0, -1.0, 1e6, 2e6); way.w = -1.0;
  #endif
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
    // From beside them the stems of a wood stand in its shade: browner than they were painted for whoever looks from the sea.
    #if ( defined( USE_COLOR ) || defined( USE_COLOR_ALPHA ) ) && ! defined( CARD )
    if (uv.y < 0.0005 && vLook.x > 0.0) vColor.rgb *= mix(vec3(0.62, 0.55, 0.47), vec3(1.0), smoothstep(60.0, 150.0, seen));
    #endif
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
  #ifndef CASTS
  vLamps = dyLampsLow(vP, pa.xyz);
  #endif
  vKin = vec4(luck, position.y / way.y);
  #ifdef SWAYS
    // Low things under tall ones: there the sky is made of leaves.
    float roof = way.y < 2.6 ? textureLod(uZone, pa.xz / uLandSize + 0.5, 0.0).a : 0.0;
    vKin.z = max(vKin.z, roof * 0.9); vKin.w *= 1.0 - roof;
  #endif
  #ifdef CARD
    vCut = vec3(uv1, position.y * pa.w);
    // Grass wears what the ground under it wears, green or straw: the same sum as in near.ts, whose grass ends where this begins.
    if (way.y < 0.7) { vLook.x = 2.0; vKin.y = smoothstep(0.42, 0.66, textureLod(uBedTile, pa.zx * 0.131 + 0.3, 0.0).b + (textureLod(uBedTile, pa.xz * 0.0163, 0.0).b - 0.5) * 0.9); }
  #endif
`,
});

const PLANT_PARS = /* glsl */ `
#ifdef CARD
varying vec3 vCut; uniform sampler2D uLeafMap; uniform sampler2D uLeafRelief; uniform float uLeafWide; uniform sampler2D uZone; uniform sampler2D uBedTile; uniform float uLandSize;
#endif
varying vec2 vFade; varying vec4 vKin; varying vec3 vP; varying vec3 vL; varying vec3 vNo; varying vec4 vHill; flat varying vec4 vLook;
uniform vec3 uEye; uniform sampler2D uLeaves;
// What the lamps give it, and the colour they show: by the moon there is less of that (dyMoon).
varying vec3 vLamps; vec3 dyPlain;
${SIGHT_GLSL}
${SHADE_GLSL}
${CAST_GLSL}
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
  float thin = 1.0; float lit = 1.0; float away = length(vViewPosition);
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
    diffuseColor.rgb *= 1.0 - vLook.w * mix(0.12, 0.92, smoothstep(30.0, 170.0, away));
  }
  dyPlain = diffuseColor.rgb * mix(0.86, 1.14, vKin.x) * hollow; diffuseColor.rgb = dyMoon(dyPlain);
`;

/**
 * Close by: every leaf is cut out of the picture, veins, holes and all, and the
 * trunk wears photographed bark. The colours of the forest are the same as
 * further off, so nothing changes hue where the levels meet.
 */
const CARD_COLOUR = /* glsl */ `
  float thin = 0.0; float lit = 1.0; float away = length(vViewPosition);
  vec3 N = normalize(vNo); vec3 tint = diffuseColor.rgb * 2.0; diffuseColor.a = 1.0;
  float hollow = 1.0;
  // Which way the picture lies on the surface: from how its place in it changes from pixel to pixel.
  vec3 px_ = dFdx(vP), py_ = dFdy(vP); vec2 cut = vCut.xy, cx_ = dFdx(vCut.xy), cy_ = dFdy(vCut.xy);
  // The inside of a crown is a lump with leaves painted on: as big as those before it, whatever the size of the lump.
  bool inner = vLook.y >= 0.0 && vCut.x > ${(1728 / 2048).toFixed(5)} && vCut.y < ${(320 / 2048).toFixed(5)};
  if (inner) {
    vec3 an = abs(N), lx = dFdx(vL), ly = dFdy(vL); const float per = 0.52; const float wide = ${(320 / 2048).toFixed(5)};
    vec2 q = an.y > 0.62 ? vL.xz : an.x > an.z ? vL.zy : vL.xy;
    cx_ = (an.y > 0.62 ? lx.xz : an.x > an.z ? lx.zy : lx.xy) * per * wide; cy_ = (an.y > 0.62 ? ly.xz : an.x > an.z ? ly.zy : ly.xy) * per * wide;
    cut = vec2(${(1728 / 2048).toFixed(5)}, 0.0) + (fract(q * per) * 0.95 + 0.025) * wide;
  }
  float turn_ = cx_.x * cy_.y - cy_.x * cx_.y; vec3 T = (px_ * cy_.y - py_ * cx_.y) * sign(turn_); vec3 B = (py_ * cx_.x - px_ * cy_.x) * sign(turn_);
  T /= max(length(T), 1e-9); B /= max(length(B), 1e-9);
  if (vLook.y < 0.0) {
    diffuseColor.rgb = vec3(0.158, 0.105, 0.062) * tint;
    if (uSurfOn.x > 0.0) {
      vec4 mean = uSurfMean[S_BARK]; float s = 8.0 * mean.w;
      Lay bark = dyLayAt(L_BARK, mean, vCut.xy * s, cx_ * s, cy_ * s);
      diffuseColor.rgb *= bark.k * (0.42 + 1.15 * bark.h); N = normalize(N + (T * bark.n.x + B * bark.n.y) * 2.0);
    }
    // Moss on the side the sun never sees.
    diffuseColor.rgb = mix(diffuseColor.rgb, vec3(0.060, 0.092, 0.020) * (0.5 + 1.5 * dot(diffuseColor.rgb, vec3(3.0))), smoothstep(0.15, 0.95, -N.z * 0.6 + 0.3 * sin(vP.y * 2.3 + vP.x * 3.0) + 0.25) * smoothstep(5.0, 1.0, vCut.z) * 0.55 * vHill.w);
  } else {
    vec4 px = textureGrad(uLeafMap, cut, cx_, cy_);
    float aside = dySight(vP);
    if (aside > 0.0 && fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) < aside) discard;
    // It has holes, as leaves have, and no rim.
    if (inner) {
      float rim = 1.0 - abs(dot(normalize(vNormal), normalize(vViewPosition)));
      if (dot(px.rgb, vec3(5.0, 9.0, 3.0)) < smoothstep(0.30, 0.95, rim) * 1.5 || textureLod(uBedTile, (vP.xz + vP.y * 0.6) * 0.43, 0.0).b > 0.56) discard;
      px.a = 1.0;
    }
    // Smaller pictures of it are paler at the edges: ask for less there, or a crown thins out as one walks away.
    float level = 0.5 * log2(max(max(dot(cx_, cx_), dot(cy_, cy_)) * uLeafWide * uLeafWide, 1.0));
    px.a *= 1.0 + 0.22 * level;
    diffuseColor.a = smoothstep(0.42, 0.42 + max(fwidth(px.a), 0.02), px.a);
    if (diffuseColor.a <= 0.01) discard;
    vec3 rel = textureGrad(uLeafRelief, cut, cx_, cy_).rgb;
    N = normalize(N + (T * (rel.r - 0.5) + B * (rel.g - 0.5)) * 1.5);
    vec3 own = px.rgb * tint;
    float l = sqrt(dot(own, vec3(0.26, 0.64, 0.10))) * 1.42;
    // Only what is green takes the forest's greens: a flower and a twig keep their own.
    float green = smoothstep(0.98, 1.30, own.g / max(own.r, 1e-3));
    vec3 wood = dyWood(clamp(l * 0.96, 0.0, 1.0), vKin.y);
    own *= vLook.x > 1.5 ? mix(vec3(0.80, 1.0, 0.76), vec3(1.34, 1.10, 0.78), vKin.y) : mix(vec3(1.0), mix(vec3(0.90, 0.98, 1.08), vec3(1.10, 1.02, 0.86), vKin.y) * vec3(0.80, 0.98, 1.0), green);
    diffuseColor.rgb = mix(own, wood, vLook.z * 0.78 * green);
    thin = rel.b * 1.15 * (0.35 + 0.65 * green);
    if (!gl_FrontFacing) hollow = 0.92;
  }
  // In the shade of the others: patches of sun on trunks and bushes, less of it the closer the crowns stand.
  { vec2 roof = dyUnder(vP, px_.xz, py_.xz, vCut.z, away); lit = mix(roof.x, 1.0, max(smoothstep(2.2, 5.5, vCut.z), dyReal(vP))); }
  dyPlain = diffuseColor.rgb * mix(0.86, 1.14, vKin.x) * hollow; diffuseColor.rgb = dyMoon(dyPlain);
`;

const LEAF_LIGHT = /* glsl */ `
  float sunHere = dyShade(vP.xz) * lit;
  // What stands between it and the sun: the houses, and the trees with their own upper branches. A leaf lets some of it round and through.
  if (sunHere > 0.01) { float past = dyCastStill(vP + uSunDir * 0.12, uSunDir); sunHere *= vLook.y < 0.0 ? past : mix(0.34, 1.0, past); }
  // Deep in a thicket the light comes from the top only.
  float dim = mix(1.0, 0.24 + 0.76 * smoothstep(0.05, 0.8, vKin.w), vKin.z);
  // What stands out on the beach is not in the hill's shade.
  float open = mix(min(1.0, 0.55 + 0.5 * vHill.w), vHill.w, min(1.0, vLook.z * 1.3));
  // Whoever stands in there sees more of it than somebody who looks in from outside.
  float inside = 1.0 - smoothstep(45.0, 130.0, away);
  dim = mix(dim, 1.0, 0.40 * inside);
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
    if (vLook.y >= 0.0) reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.45, 1.3, 0.42) * sun * through * thin;
  }
  #endif
  reflectedLight.indirectDiffuse *= dim * open;
  #if NUM_DIR_LIGHTS > 0
  reflectedLight.indirectDiffuse += diffuseColor.rgb * directLight.color * RECIPROCAL_PI * dyThroughLeaves(vKin.z) * inside * (0.35 + 0.65 * dyShade(vP.xz)) * (0.75 + 0.35 * N.y);
  #endif
  reflectedLight.indirectDiffuse += dyPlain * vLamps * dim;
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
  dyPlain = mix(st.col, diffuseColor.rgb, 0.25) * mix(own, 1.0, 0.25) * mix(0.86, 1.14, vKin.x); diffuseColor.rgb = dyMoon(dyPlain);
  vec3 N = st.n;
`;

const STONE_LIGHT = /* glsl */ `
  float sunHere = dyShade(vP.xz);
  { vec3 flat_ = normalize(vNo); if (sunHere > 0.01 && dot(flat_, uSunDir) > 0.0) sunHere *= dyCast(vP, flat_); }
  reflectedLight.directDiffuse *= sunHere;
  reflectedLight.indirectDiffuse += dyPlain * dyLamps(vP, N);
  if (st.wet > 0.01) {
    // The water lies over the cracks: it shines the way the stone lies, not the way each crack does.
    vec3 film = normalize(mix(normalize(vNo), st.n, 0.35));
    vec3 toEye = (uEye - vP) / max(away, 1e-3);
    vec3 r = reflect(-toEye, film); r.y = abs(r.y);
    totalEmissiveRadiance += (dySky(r, 0.4) * (0.02 + 0.6 * pow(1.0 - clamp(dot(film, toEye), 0.0, 1.0), 5.0)) + uSun * pow(max(dot(r, uSunDir), 0.0), 50.0) * 0.4 * sunHere) * st.wet;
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
  /** What he could run into, by fives: x, foot y, z, radius (negative: a palm, he can climb it), height. A new list after setLand. */
  readonly trunks: Float32Array;
  /** The same trunks, by fours: how far the stem has strayed from over its foot halfway up (x, z) and at its height (x, z), m. A curve through the three. */
  readonly bends: Float32Array;
  /** What was built and where people run: takes away what stands in it. A little every frame. */
  setLand(land: Land, ready?: () => void): void;
  /** The close models (near.v1.glb), when they arrive. `ring`: how far near.ts draws grass and ferns; the ones here begin there. */
  setNear(close: Close, ring: number): void;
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
  const all_ = yield* scatter(s);
  const list: number[] = [];
  for (let i = 0; i < all_.length; i += STRIDE) {
    if (stays(s, KINDS[all_[i]], all_[i + 1], all_[i + 3], all_[i + 4], all_[i + 8])) for (let q = 0; q < STRIDE; q++) list.push(all_[i + q]);
    if (i % (STRIDE * 8192) === 0) yield;
  }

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
  /** What each is, in order: all that anybody asks for later. The list itself is six megabytes, and goes when its shade is laid. */
  const kindAt = Uint8Array.from(order, (i) => list[i * STRIDE]);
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
  list.length = order.length = 0;

  // ---------------- what one can run into
  const stray = new Map<string, ReturnType<typeof strayOf>>();
  for (const node of Object.keys(STEMS)) {
    const g = models.get(node)?.[1] ?? models.get(node)?.[0];
    if (g) stray.set(node, strayOf(g));
  }
  /** Which plant each trunk belongs to. */
  let trunks = new Float32Array(0);
  let bends = new Float32Array(0);
  const fell = () => {
    const t: number[] = [];
    const b: number[] = [];
    for (let q = 0; q < count; q++) {
      const node = KINDS[kindAt[q]].node;
      const stem = STEMS[node];
      const way = stray.get(node);
      const size = data[q * 8 + 3];
      if (!stem || !way || size <= 0) continue;
      const [cx, sx] = [Math.cos(data[q * 8 + 4]), Math.sin(data[q * 8 + 4])];
      const y = data[q * 8 + 1];
      const foot = s.groundAt(data[q * 8], data[q * 8 + 2]);
      // A tree is in the way as far up as its trunk goes: about where it forks.
      const high = stem[1] ? way[0] * size + y - foot : Math.min(way[0], node === "tree_b" ? 10 : node === "pandanus" ? 3 : 3.4) * size + y - foot;
      if (high < 0.8) continue;
      t.push(data[q * 8], foot, data[q * 8 + 2], stem[1] ? -stem[0] * size : stem[0] * size, high);
      b.push((cx * way[1] + sx * way[2]) * size, (cx * way[2] - sx * way[1]) * size, (cx * way[3] + sx * way[4]) * size, (cx * way[4] - sx * way[3]) * size);
    }
    trunks = Float32Array.from(t);
    bends = Float32Array.from(b);
    TRUNKS.list = trunks;
  };
  fell();
  yield;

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
    ...CAST,
    uPlants: { value: plants },
    uLeaves: { value: leaves },
    uBand: { value: bands },
    uKinds: { value: kindMap },
    uEye: { value: new THREE.Vector3() },
    uZone: ZONE.uZone,
    uBedTile: SEABED_UNIFORMS.uBedTile,
    uLeafMap: { value: null as THREE.Texture | null },
    uLeafRelief: { value: null as THREE.Texture | null },
    uLeafWide: { value: 2048 },
    ...SIGHT,
    ...NEAREST,
    ...LAMPS_ON,
    ...LAMPLIGHT,
  };
  const read = plantRead(slotCount);

  type Stuff = Kind["stuff"] | "card";
  const cloth = (stuff: Stuff, screen: boolean): THREE.MeshLambertMaterial => {
    const m = new THREE.MeshLambertMaterial({ vertexColors: true, side: stuff === "leaf" || stuff === "card" ? THREE.DoubleSide : THREE.FrontSide, alphaToCoverage: stuff === "card" });
    m.name = `plants:${stuff}`;
    m.defines = { ...(screen ? { SCREEN: "" } : {}), ...(stuff === "leaf" || stuff === "card" ? { SWAYS: "" } : {}), ...(stuff === "card" ? { CARD: "" } : {}) };
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms, stuff === "rock" ? STONE : stuff === "card" ? SURF : {});
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", `#include <common>\n${read.head}`)
        .replace("#include <color_pars_vertex>", ON_IT.vertex)
        .replace("#include <beginnormal_vertex>", read.normal)
        .replace("#include <begin_vertex>", read.place);
      const [more, colour, light] =
        stuff === "leaf" ? [WOOD_GLSL + THROUGH_GLSL, LEAF_COLOUR, LEAF_LIGHT] : stuff === "card" ? [WOOD_GLSL + SURF_GLSL + UNDER_GLSL + THROUGH_GLSL, CARD_COLOUR, LEAF_LIGHT] : stuff === "rock" ? [STONE_GLSL + LAMPS_GLSL, STONE_COLOUR, STONE_LIGHT] : ["uniform sampler2D uBedTile;", CORAL_COLOUR, ""];
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", `#include <common>\n${PLANT_PARS}${more}`)
        .replace("#include <color_pars_fragment>", ON_IT.fragment)
        .replace("#include <map_fragment>", SCREEN_DOOR)
        .replace("#include <color_fragment>", `#include <color_fragment>\n${colour}`)
        // The models' normals say which way a crown faces, so a leaf seen from behind is lit the same: no flipping.
        .replace("#include <normal_fragment_begin>", NORMAL)
        // Whose shadow falls on it is asked of shade.ts; three's own small map is his alone.
        .replace("#include <lights_fragment_begin>", "#undef USE_SHADOWMAP\n#include <lights_fragment_begin>")
        .replace("#include <aomap_fragment>", light);
    };
    m.customProgramCacheKey = () => `dyning-${stuff}-${screen}-${slotCount}`;
    return dress(m);
  };
  const cloths = new Map<string, THREE.MeshLambertMaterial>();
  const clothFor = (stuff: Stuff, screen: boolean) => {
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
    mesh.renderOrder = TURN.plants;
    mesh.matrixAutoUpdate = false;
    mesh.visible = false;
    group.add(mesh);
    return { kind, lod, mesh, ids, attr, n: 0, tris: (g.index ? g.index.count : g.getAttribute("position").count) / 3 };
  });
  const slotsOf = KINDS.map((_, k) => slots.map((q, i) => (q.kind === k ? i : -1)).filter((i) => i >= 0));
  // The leaves of close by come later: their program is made at the door with the others, not when he stands under them.
  const early = new THREE.Mesh(slots[0].mesh.geometry, clothFor("card", TIERS[quality].screen));
  early.name = "plants:early";
  early.visible = false;
  group.add(early);

  // ---------------- what they throw on the ground
  /*
   * The pictures of the shadows (shade.ts) are taken from where the sun stands, of everything round him: also of the trees
   * behind his back, which are in none of the lists above. So these have lists of their own, filled while the picture is
   * being taken. Close to him it is the leaves, further off the lumps they hang on. The wind does not blow in them: a
   * picture is taken only when he has walked on, and a shadow that has jumped is worse than one that stands still.
   */
  type Thrower = { mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; ids: Uint32Array; attr: THREE.InstancedBufferAttribute; n: number; tag: number };
  const throwers: Thrower[] = [];
  /** By kind: who throws for it close by, and further off. */
  const throwerOf = new Map<number, readonly [fine: Thrower | null, coarse: Thrower | null]>();
  const depth = (cut: boolean): THREE.MeshDepthMaterial => {
    const m = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, side: THREE.DoubleSide });
    m.name = `plants:shadow${cut ? ":leaves" : ""}`;
    m.defines = { ...m.defines, SCREEN: "", SWAYS: "", CASTS: "", ...(cut ? { CARD: "" } : {}) };
    m.onBeforeCompile = (shader) => {
      Object.assign(shader.uniforms, uniforms);
      shader.vertexShader = shader.vertexShader
        .replace("#include <common>", `#include <common>\n${read.head}`)
        .replace("#include <begin_vertex>", `${read.normal}\n${read.place.replaceAll("uTime", "0.0")}`);
      // The dark inside of a crown is a lump, and no lump is as shut as that: a third of the sun finds its way past.
      // And where one crown hangs over the next nothing at all would reach the ground. So there are shafts: the same holes in everything that one ray of the sun goes through.
      shader.fragmentShader = shader.fragmentShader
        .replace("#include <common>", `#include <common>
flat varying vec4 vLook; varying vec3 vP; uniform sampler2D uBedTile; uniform sampler2D uLeafMap;
#ifdef CARD
varying vec3 vCut;
#endif`)
        .replace("#include <map_fragment>", `
if (vLook.y >= 0.0) {
  vec2 ray = (mat3(viewMatrix) * vP).xy;
  if (textureLod(uBedTile, ray * 0.17, 0.0).b * 0.55 + textureLod(uBedTile, ray.yx * 0.47 + 0.3, 0.0).b * 0.45 > 0.552) discard;
}
#ifdef CARD
if (vLook.y >= 0.0) { if (texture(uLeafMap, vCut.xy).a < 0.45) discard; if (vCut.x > ${(1728 / 2048).toFixed(5)} && vCut.y < ${(320 / 2048).toFixed(5)} && textureLod(uBedTile, (vP.xz + vP.y * 0.6) * 0.43, 0.0).b > 0.46) discard; }
#else
if (vLook.y >= 0.0 && vLook.x > 0.0 && textureLod(uBedTile, (vP.xz + vP.y * 0.6) * 0.43, 0.0).b > 0.54) discard;
#endif`);
    };
    m.customProgramCacheKey = () => `dyning-shadow-${cut}-${slotCount}`;
    return m;
  };
  /** On a layer the eye does not see. shade.ts looks at all of them. */
  const HIDDEN = 5;
  const plain = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
  const depths = [depth(true), depth(false)] as const;
  // And so for what they throw their shadows in: shade.ts looks for it at the door.
  for (const d of depths) {
    const m = new THREE.Mesh(slots[0].mesh.geometry, plain);
    m.name = "plants:early shadow";
    m.customDepthMaterial = d;
    m.visible = false;
    group.add(m);
  }
  const thrower = (g: THREE.BufferGeometry, slot: number, cut: boolean, room: number): Thrower => {
    const ids = new Uint32Array(room);
    const attr = new THREE.InstancedBufferAttribute(ids, 1);
    attr.setUsage(THREE.DynamicDrawUsage);
    const ig = new THREE.InstancedBufferGeometry();
    ig.index = g.index;
    for (const name of ["position", "normal", "uv", "uv1"]) if (g.hasAttribute(name)) ig.setAttribute(name, g.getAttribute(name));
    ig.setAttribute("aId", attr);
    ig.instanceCount = 0;
    const mesh = new THREE.Mesh(ig, plain);
    mesh.name = `plants:shadow:${KINDS[slots[slot].kind].node}${cut ? "" : "_far"}`;
    mesh.customDepthMaterial = depths[cut ? 0 : 1];
    mesh.castShadow = true;
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    mesh.layers.set(HIDDEN);
    group.add(mesh);
    const it = { mesh, ids, attr, n: 0, tag: slot << 20 };
    throwers.push(it);
    return it;
  };
  const lightward = new THREE.Vector3();
  /** The picture is about to be taken with this camera: who is in it? */
  const pose = (c: THREE.Camera): void => {
    for (const q of throwers) q.n = 0;
    const o = c as THREE.OrthographicCamera;
    const wide = castOf(c) === "wide" && tier.throws > 0;
    if (wide) {
      const half_ = o.right;
      const m = c.matrixWorldInverse.elements;
      lightward.setFromMatrixColumn(c.matrixWorld, 2);
      const rise = Math.max(0, lightward.y);
      for (const cell of cells) {
        if (Math.abs(m[0] * cell.x + m[4] * cell.y + m[8] * cell.z + m[12]) > half_ + cell.r || Math.abs(m[1] * cell.x + m[5] * cell.y + m[9] * cell.z + m[13]) > half_ + cell.r) continue;
        for (const run of cell.runs) {
          const pair = throwerOf.get(run.kind);
          if (!pair) continue;
          const { tall } = KINDS[run.kind];
          for (let q = run.from; q < run.from + run.n; q++) {
            const at = q * 8;
            const size = data[at + 3];
            if (size <= 0) continue;
            const y = data[at + 1] + tall * size * 0.6;
            const [px, pz] = [data[at], data[at + 2]];
            const u = Math.abs(m[0] * px + m[4] * y + m[8] * pz + m[12]);
            const v = Math.abs(m[1] * px + m[5] * y + m[9] * pz + m[13]);
            const wide_ = tall * size * 0.55 + 1;
            if (u > half_ + wide_ || v > half_ + wide_) continue;
            // So far up the light's way that its shadow goes over all our heads.
            const off = (px - last.x) * lightward.x + (y - last.y) * lightward.y + (pz - last.z) * lightward.z;
            if (y + tall * size * 0.4 - Math.max(0, off - 8) * rise < last.y - 16) continue;
            const by = pair[Math.hypot(u, v) < tier.throws + wide_ * 0.5 ? 0 : 1] ?? pair[1] ?? pair[0];
            if (!by || by.n >= by.ids.length) continue;
            by.ids[by.n++] = by.tag | q;
          }
        }
      }
      CAST.uLeafy.value = 1;
    } else if (castOf(c) === "wide") CAST.uLeafy.value = 0;
    for (const q of throwers) {
      q.mesh.geometry.instanceCount = q.n;
      if (!q.n) continue;
      q.attr.clearUpdateRanges();
      q.attr.addUpdateRange(0, q.n);
      q.attr.needsUpdate = true;
    }
  };
  /** Called when the close models are here. */
  const raise = (close: Close): void => {
    const lead = new THREE.Mesh(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(9), 3)), plain);
    lead.name = "plants:shadow";
    lead.castShadow = true;
    lead.frustumCulled = false;
    lead.layers.set(HIDDEN);
    // The first of them in line: it fills the lists of the others, who come after it.
    lead.onBeforeShadow = (_r, _o, _c, c) => pose(c);
    group.add(lead);
    const byNode = new Map<string, readonly [Thrower | null, Thrower | null]>();
    KINDS.forEach((k: Kind, i) => {
      if (k.stuff === "coral" || k.yields || k.node.startsWith("canopy") || !slotsOf[i].length) return;
      let pair = byNode.get(k.node);
      if (!pair) {
        const mine = slotsOf[i];
        // A shadow has no veins: the leaves of the second level are enough, and a picture of the wood costs a third.
        const fine = close.models.get(`${k.node}_far`) ?? close.models.get(k.node);
        const rough = models.get(k.node)?.[Math.min(1, mine.length - 1)];
        pair = [fine ? thrower(fine, mine[0], true, 256) : null, rough ? thrower(rough, mine[Math.min(1, mine.length - 1)], false, 1024) : null];
        byNode.set(k.node, pair);
      }
      throwerOf.set(i, pair);
    });
    group.userData.casts = ((group.userData.casts as number | undefined) ?? 0) + 1;
  };

  // ---------------- each frame
  let tier = TIERS[quality];
  /** How far near.ts has things on the ground, m; and whether the close models are here. */
  let ring = 0;
  let close_ = false;
  let digging: { work: Work<void>; ready?: () => void } | null = null;
  let before = performance.now();
  let detail = 1;
  /** onFoot in terrain.ts; and how much of what he sees is trees close by: 1 deep in the wood. */
  let walks = 0;
  let within = 0;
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
    // Deep in the wood nobody sees the next hill, or only a hand's breadth of it.
    const shut = close * (1 - 0.62 * within);
    const forest = FOREST.uForest.value.set(tier.wood[0] * shut, tier.wood[1] * shut);
    const f = tier.reach * Math.min(1, detail / 0.85) * zoom;
    // How far the middle levels go while he walks among them: from out there one sees all of a wood, from in here its first three rows.
    const lower = f * (1 - 0.42 * walks);
    for (let k = 0; k < KINDS.length; k++) {
      const mine = slotsOf[k];
      const kind: Kind = KINDS[k];
      const gone = kind.end === "wood" ? forest.y : kind.meets ? kind.end * f : kind.end * tier.end * Math.min(1.4, zoom) * (kind.end < 700 ? close * (1 - 0.35 * walks) : 1);
      const going = kind.end === "wood" ? forest.x : gone * (kind.meets ? 1 - SOFT : 0.84);
      let b1 = kind.from === "wood" ? forest.y : kind.from ? kind.from * f : kind.yields ? ring : 0;
      let b0 = kind.from === "wood" ? forest.x : b1 * (kind.yields ? 0.8 : 1 - SOFT);
      for (let at = 0; at < mine.length; at++) {
        const slot = slots[mine[at]];
        const lastOne = at === mine.length - 1;
        const reach = kind.reach[slot.lod];
        const far = lastOne || reach === undefined ? gone : Math.min(gone, reach * (slot.lod === 0 ? f * (1 - 0.18 * walks) : lower));
        if ((!lastOne && slot.lod < (close_ ? 0 : tier.first)) || far <= b1) {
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
    get trunks() {
      return trunks;
    },
    get bends() {
      return bends;
    },
    setNear(close, far) {
      uniforms.uLeafMap.value = close.colour;
      uniforms.uLeafRelief.value = close.relief;
      uniforms.uLeafWide.value = (close.colour?.image as { width?: number } | undefined)?.width ?? 2048;
      ring = far;
      close_ = close.colour !== null;
      if (!close_) return;
      for (const slot of slots) {
        const k: Kind = KINDS[slot.kind];
        // Grass and ferns begin where near.ts ends, and look like its own do there. The second level of a tree is cut out of the same leaves.
        const g = close.models.get(k.yields || slot.lod === 1 ? `${k.node}_far` : k.node);
        // Only where the finest level is for close by: a kind with one level alone goes on to the horizon.
        if (!g || slot.lod > 1 || (!k.reach.length && !k.yields)) continue;
        const old = slot.mesh.geometry;
        const ig = new THREE.InstancedBufferGeometry();
        ig.index = g.index;
        for (const name of ["position", "normal", "color", "uv", "uv1"]) if (g.hasAttribute(name)) ig.setAttribute(name, g.getAttribute(name));
        ig.setAttribute("aId", slot.attr);
        ig.instanceCount = 0;
        slot.mesh.geometry = ig;
        slot.mesh.material = clothFor("card", TIERS[quality].screen);
        slot.tris = (g.index ? g.index.count : g.getAttribute("position").count) / 3;
        old.dispose();
      }
      raise(close);
    },
    setLand(land, ready) {
      TRUNKS.busy = true;
      digging = {
        ready,
        work: (function* (): Work<void> {
          const ways = yield* waysOf(s, land);
          // Where somebody runs: every line of every route, foot by foot, a metre and a half to each side.
          const lines: number[] = [];
          for (const line of [...land.routes.map((q) => q.line.map((k) => k.p)), ...land.walks])
            for (let i = 1; i < line.length; i++) lines.push(...line[i - 1], ...line[i]);
          const across_ = Math.ceil(s.size / 16);
          const plots = new Map<number, number[]>();
          const plot = (x: number, z: number) => Math.floor((z + half) / 16) * across_ + Math.floor((x + half) / 16);
          for (let q = 0; q < count; q++) {
            const k: Kind = KINDS[kindAt[q]];
            if (k.stuff === "coral" || k.node.startsWith("cliff")) continue;
            const at = plot(data[q * 8], data[q * 8 + 2]);
            const has = plots.get(at);
            if (has) has.push(q);
            else plots.set(at, [q]);
            // In a wall, or through a floor.
            if (readWays(ways, data[q * 8], data[q * 8 + 2], 2) > 0) data[q * 8 + 3] = 0;
            if (q % 4096 === 4095) yield;
          }
          for (let i = 0; i < lines.length; i += 6) {
            const [ax, ay, az, bx, by, bz] = lines.slice(i, i + 6);
            const [lx, lz] = [bx - ax, bz - az];
            const ll = lx * lx + lz * lz || 1;
            const seen = new Set<number>();
            for (let t = 0; t <= 1; t += Math.min(1, 6 / Math.sqrt(ll)))
              for (const ox of [-6, 6]) for (const oz of [-6, 6]) seen.add(plot(ax + lx * t + ox, az + lz * t + oz));
            for (const at of seen)
              for (const q of plots.get(at) ?? []) {
                const node = KINDS[kindAt[q]].node;
                const size = data[q * 8 + 3];
                if (size <= 0) continue;
                const [px, pz] = [data[q * 8] - ax, data[q * 8 + 2] - az];
                const t = Math.max(0, Math.min(1, (px * lx + pz * lz) / ll));
                // A stem beside the way is part of it; a crown at his height is not.
                const wide = STEMS[node] ? (STEMS[node]?.[0] ?? 0.4) * size : node.startsWith("rock") ? 1.2 * size : node === "grass" ? 0 : node.startsWith("canopy") ? -9 : 1.0 * size;
                const y = ay + (by - ay) * t;
                // Over it, on a roof or a rope, nothing low is in anybody's way.
                const foot = data[q * 8 + 1];
                if (y > foot + (STEMS[node] ? 9 : 1.6) * Math.max(size, 0.6) || y < foot - 3) continue;
                if (Math.hypot(px - lx * t, pz - lz * t) < 1.6 + wide) data[q * 8 + 3] = 0;
              }
            if (i % 240 === 0) yield;
          }
          plants.needsUpdate = true;
          fell();
          // Who is gone throws no shadow either.
          group.userData.casts = ((group.userData.casts as number | undefined) ?? 0) + 1;
          TRUNKS.busy = false;
        })(),
      };
    },
    update(camera, beside = 0) {
      const now = performance.now();
      const slice = Math.min(50, Math.max(2.5, (now - before) * 0.12));
      before = now;
      if (digging) {
        const from = now;
        while (digging && performance.now() - from < slice) {
          if (!digging.work.next().done) continue;
          digging.ready?.();
          digging = null;
        }
      }
      const eye = camera.position;
      uniforms.uEye.value.copy(eye);
      both.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(both);
      walks = onFoot(s, eye);
      let roof = 0;
      for (let a = 0; a < 8; a++) roof += s.read(s.cover, eye.x + Math.sin(a * 0.7854) * (a & 1 ? 9 : 20), eye.z + Math.cos(a * 0.7854) * (a & 1 ? 9 : 20)) / 8;
      // Slowly: the far trees come and go as he walks in and out, and nobody is to see them do it.
      within += (walks * ramp(0.45, 0.8, roof) - within) * 0.02;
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
      const most = tier.most + (tier.foot - tier.most) * walks;
      if (all > most) detail = Math.max(0.35, detail * (all > most * 1.25 ? 0.96 : 0.99));
      else if (all < most * 0.88) detail = Math.min(1, detail * 1.006);
    },
    // While somebody is riding: so only numbers change, and no shader is built anew. How two levels cross stays as it was at the start.
    setQuality(q) {
      tier = TIERS[q];
      detail = 1;
    },
    dispose() {
      for (const q of slots) q.mesh.geometry.dispose();
      for (const m of cloths.values()) m.dispose();
      for (const q of throwers) q.mesh.geometry.dispose();
      for (const m of [...depths, plain]) m.dispose();
      CAST.uLeafy.value = 0;
      plants.dispose();
      kindMap.dispose();
      leaves.dispose();
      group.clear();
    },
  };
}
