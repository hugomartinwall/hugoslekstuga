/**
 * What grows and lies right round him: grass he wades through, ferns under
 * the trees, dead leaves, shells, what the sea has left.
 *
 * It is there only within a ring (45 m on a desk, 22 on a phone), in squares
 * of six metres. What stands in a square follows from its place and from
 * what the ground is there, with dice of its own, so the same tuft is there
 * whenever he comes by. Squares are filled a few each frame, the nearest
 * first, and what is new grows up in half a second. Nothing is drawn per
 * square: each frame everything in view goes into one list for each model,
 * smaller towards its own end, so that nothing pops.
 *
 * It reads the ground's own noise (seabed.ts) and thresholds (terrain.ts):
 * the grass stands where the ground is painted as grass, and weed lies on
 * the line the last high water has drawn.
 */
import * as THREE from "three";
import { dice, fbm, ramp } from "../land/noise";
import { surveyOf, type Survey } from "../land/survey";
import type { World } from "../sea/field";
import type { QualityTier, V3 } from "../types";
import { LAMPLIGHT, LAMPLIGHT_GLSL, LAMPS_ON, NEAREST } from "./lamps";
import { dress } from "./light";
import { TURN } from "./order";
import { SIGHT, SIGHT_GLSL, WIND, closeModels, type Close } from "./planting";
import { SEABED_UNIFORMS } from "./seabed";
import { CAST, CAST_GLSL, LAND, PATHS, SHADE, SHADE_GLSL, TRUNKS, UNDER_GLSL, ZONE, bareAt, grassAt, meadowAt, readWays, roadAt, type Ways } from "./terrain";

// ---------------------------------------------------------------- the kinds

type Kind = {
  /** The model in near.v1.glb; NAME_far, if there is one, from `far` metres on. */
  id: string;
  far?: number;
  /** Gone from here, m, or with the ring. */
  end?: number;
  /** How far its tips swing in a gust, m. */
  sway: number;
  /** How much of the ground's slope it follows. */
  lean: number;
  /** Takes the colour of the grass on the ground: 0 its own. */
  dry?: number;
};

const KINDS = [
  { id: "grass", far: 13, sway: 0.13, lean: 0.8, dry: 1 },
  { id: "meadow", far: 15, sway: 0.24, lean: 0.4, dry: 0.6 },
  { id: "dune", far: 15, sway: 0.20, lean: 0.3, dry: 0.3 },
  { id: "sun", sway: 0.10, lean: 0.5, end: 34 },
  { id: "bells", sway: 0.10, lean: 0.5, end: 34 },
  { id: "cover", sway: 0, lean: 1, end: 22 },
  { id: "fern", far: 12, sway: 0.12, lean: 0.6 },
  { id: "seedling", sway: 0.07, lean: 0.3, end: 30 },
  { id: "monstera", sway: 0.10, lean: 0.3 },
  { id: "taro", sway: 0.12, lean: 0.3 },
  { id: "banana", sway: 0.22, lean: 0.1 },
  { id: "heliconia", sway: 0.14, lean: 0.2 },
  { id: "croton", sway: 0.09, lean: 0.4 },
  { id: "litter", sway: 0, lean: 1, end: 20 },
  { id: "curl", sway: 0, lean: 1, end: 15 },
  { id: "sticks", sway: 0, lean: 1, end: 18 },
  { id: "bits", sway: 0, lean: 1, end: 17 },
  { id: "wrack", sway: 0, lean: 1 },
  { id: "crab", sway: 0, lean: 1, end: 17 },
  { id: "vine", sway: 0, lean: 1 },
  { id: "pebbles", sway: 0, lean: 1, end: 19 },
  { id: "stone", sway: 0, lean: 1 },
  { id: "shells", sway: 0, lean: 1, end: 13 },
  { id: "coconut", sway: 0, lean: 1, end: 38 },
  { id: "driftwood", sway: 0, lean: 1 },
  { id: "fallen", sway: 0, lean: 1 },
] as const satisfies readonly Kind[];
type Id = (typeof KINDS)[number]["id"];
const indexOf = new Map<string, number>(KINDS.map((k, i) => [k.id, i]));
/** The models it wants from near.v1.glb, by the number a thing carries. */
export const NEAR_MODELS: readonly string[] = KINDS.map((k) => k.id);

type Tier = {
  /** How far out, m. */
  ring: number;
  /** Share of what would grow. */
  dense: number;
  /** For filling squares, ms a frame. */
  work: number;
};
const TIERS: Record<QualityTier, Tier> = {
  high: { ring: 45, dense: 1, work: 2 },
  medium: { ring: 36, dense: 0.8, work: 1.6 },
  low: { ring: 22, dense: 0.5, work: 1.2 },
};
/** How far out it goes: planting.ts begins its own grass and ferns there. */
export const ringOf = (q: QualityTier): number => TIERS[q].ring;

// ---------------------------------------------------------------- what stands in a square

const SQUARE = 6;
/** Numbers for each thing: x, y, z, size, yaw, slope east, slope south, luck and hue in one, rank (the last ones go first), kind. */
const STRIDE = 10;

const step = (a: number, b: number, v: number): number => {
  const t = Math.min(1, Math.max(0, (v - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** One reading of the ground's repeating noise, as the shader has it. b: 2 is the slow one, 3 the grain. */
function tileReader(): (u: number, v: number, channel: number) => number {
  const { data, width: n } = SEABED_UNIFORMS.uBedTile.value?.image as unknown as { data: Uint8Array | null; width: number };
  if (!data) return () => 0.5;
  return (u, v, channel) => {
    const i = Math.floor((u - Math.floor(u)) * n) % n;
    const j = Math.floor((v - Math.floor(v)) * n) % n;
    return data[(j * n + i) * 4 + channel] / 255;
  };
}

export type Spot = {
  y: number;
  sand: number;
  rock: number;
  grass: number;
  /** Forest floor. */
  wood: number;
  /** Trodden: a path, the shoulder of the road. */
  earth: number;
  /** Something is in the way: a floor, a wall, the asphalt. */
  shut: boolean;
  /** The two noises the ground is painted by, about -0.5..0.5. */
  slow: number;
  quick: number;
};

/** What the ground is at a place: the shader's own arithmetic (FRAGMENT_BODY in terrain.ts). Change both together. */
export function makeReader(s: Survey): (x: number, z: number, out: Spot, ways: Ways | null) => Spot {
  const tile = tileReader();
  return (x, z, out, ways) => {
    out.y = s.groundAt(x, z);
    out.slow = tile(x * 0.0163, z * 0.0163, 2) - 0.5;
    out.quick = tile(z * 0.131 + 0.3, x * 0.131 + 0.3, 2) - 0.5;
    const rough = (out.slow + out.quick) * 0.5;
    out.rock = step(0.4, 0.6, s.read(s.rock, x, z) + rough * 0.8);
    let rest = 1 - out.rock;
    out.sand = step(0.38, 0.62, s.read(s.sand, x, z) + rough) * rest;
    rest -= out.sand;
    out.grass = step(0.3, 0.7, grassAt(s, x, z) + rough * 1.3) * rest;
    // Neither the one nor the other, and no tree over it: a hillside up in the wind. That is painted green, so it is grass.
    out.grass += (rest - out.grass) * 0.85 * (1 - step(0.06, 0.3, s.read(s.cover, x, z)));
    out.wood = rest - out.grass;
    out.earth = 0;
    out.shut = false;
    if (bareAt(s, x, z) && out.sand < 0.8) out.shut = true;
    if (ways) {
      if (readWays(ways, x, z, 2) > 0) out.shut = true;
      const road = roadAt(ways, x, z) + out.quick * 1.1;
      if (road < 3.1) out.shut = true;
      out.earth = Math.max(road < 9 ? 1 - step(3.6, 4.9, road) : 0, step(0.5, 0.68, readWays(ways, x, z, 0) / 255 + rough * 0.7) * (1 - out.sand));
      const left = 1 - out.earth * (1 - out.rock * 0.8);
      out.sand *= left;
      out.grass *= left;
      out.wood *= left;
    }
    return out;
  };
}

/** Everything in one square, by tens. Pure: the same square is the same whenever he comes by. */
export function makeSower(s: Survey) {
  const read = makeReader(s);
  const spot: Spot = { y: 0, sand: 0, rock: 0, grass: 0, wood: 0, earth: 0, shut: false, slow: 0, quick: 0 };
  return (i: number, j: number, ways: Ways | null): Float32Array => {
    const out: number[] = [];
    const x0 = i * SQUARE;
    const z0 = j * SQUARE;
    const mid = s.groundAt(x0 + SQUARE / 2, z0 + SQUARE / 2);
    if (mid < -1.5) return new Float32Array(0);
    const r = dice((Math.imul(i + 9973, 73856093) ^ Math.imul(j + 7919, 19349663)) >>> 0);
    const e = 1.2;
    const put = (id: Id, x: number, z: number, size: number, o: { yaw?: number; sink?: number; hue?: number; rank?: number } = {}) => {
      const k = indexOf.get(id) as number;
      const gx = (s.groundAt(x + e, z) - s.groundAt(x - e, z)) / (2 * e);
      const gz = (s.groundAt(x, z + e) - s.groundAt(x, z - e)) / (2 * e);
      const lean = KINDS[k].lean;
      // Dry where the ground is painted dry: straw stands on straw.
      const hue = Math.min(1, Math.max(0, o.hue ?? step(0.42, 0.66, 0.5 + spot.quick + spot.slow * 0.9)));
      out.push(x, spot.y - (o.sink ?? 0), z, size, o.yaw ?? r() * 6.2832, gx * lean, gz * lean, Math.floor(r() * 63.99) + 64 * Math.floor(hue * 63.99), o.rank ?? r(), k);
    };
    const pick = (from: readonly (readonly [Id, number])[]): Id => {
      let q = r() * from.reduce((a, b) => a + b[1], 0);
      for (const [v, w] of from) if ((q -= w) <= 0) return v;
      return from[0][0];
    };
    /** Every knot of a net over the square, each a little out of its place. */
    const each = (n: number, fn: (x: number, z: number) => void) => {
      const w = SQUARE / n;
      for (let b = 0; b < n; b++)
        for (let a = 0; a < n; a++) {
          const x = x0 + (a + r()) * w;
          const z = z0 + (b + r()) * w;
          read(x, z, spot, ways);
          fn(x, z);
        }
    };

    // ---------------- grass, and what flowers in it
    each(15, (x, z) => {
      const { y, sand, grass, wood, earth } = spot;
      const luck = r();
      if (spot.shut || y < 1.15) return;
      if (grass + 0.3 * wood + 0.6 * sand < 0.05) return;
      const steep = s.slopeAt(x, z);
      if (steep > 1.0 || (steep > 0.75 && luck > 0.4)) return;
      const dark = s.read(s.cover, x, z);
      const open = meadowAt(x, z);
      // Clumps with gaps between them; in a meadow it closes.
      const clump = fbm(x / 2.7 + 11, z / 2.7 + 5, 2);
      if (luck < grass * (0.44 + 0.48 * open + 0.55 * clump) * (1 - 0.55 * dark) * (1 - 0.8 * earth)) {
        const bed = fbm(x / 7 + 40, z / 7 + 9, 2);
        if (open > 0.3 && bed > 0.12 && r() < 0.34) put(fbm(x / 31 + 3, z / 31 + 1, 2) > 0 ? "sun" : "bells", x, z, 0.8 + 0.7 * r());
        else if (open > 0.3 && r() < 0.62 + 0.5 * clump) put("meadow", x, z, (0.62 + 0.42 * r()) * (0.75 + 0.3 * open), { sink: 0.02 });
        else if (dark < 0.4 && y < 9 && sand > 0.02 && r() < 0.5) put("dune", x, z, 0.6 + 0.5 * r());
        else put("grass", x, z, (0.62 + 0.6 * r()) * (1 - 0.25 * ramp(40, 160, y)), { sink: 0.02 });
        return;
      }
      // What holds the sand together at the top of the beach.
      if (sand > 0.35 && y > 1.7 && y < 6) {
        const hold = fbm(x / 6 + 3, z / 6 + 20, 2) + 0.4 * ramp(1.9, 3.2, y) - 0.12;
        if (luck < 0.42 * Math.max(0, hold)) put("dune", x, z, 0.62 + 0.55 * r(), { sink: 0.03 });
        return;
      }
      // Under the trees a blade here and there.
      if (wood > 0.4 && luck < 0.05 + 0.10 * (1 - dark)) put(r() < 0.6 ? "grass" : "seedling", x, z, 0.55 + 0.4 * r(), { hue: 0 });
      else if (earth > 0.4 && luck < 0.035) put("grass", x, z, 0.45 + 0.3 * r());
    });

    // ---------------- the undergrowth: in families, as each kind likes it
    each(6, (x, z) => {
      const { y, wood, grass, earth } = spot;
      if (spot.shut || y < 1.8 || earth > 0.25) return;
      const dark = s.read(s.cover, x, z);
      const likes = wood * (0.35 + 0.65 * dark) + 0.10 * grass * dark;
      const family = fbm(x / 9 + 71, z / 9 + 17, 2);
      if (r() > likes * (0.62 + 0.8 * family)) return;
      const steep = s.slopeAt(x, z);
      // On bare stone only what holds on by a crack.
      if (steep > 0.95 && r() > 0.3) return;
      const kind = fbm(x / 23 + 5, z / 23 + 51, 2);
      const id = steep > 0.9 ? "fern"
        : pick([
            ["fern", 0.42 + Math.max(0, kind)], ["seedling", 0.20], ["cover", 0.16], ["monstera", 0.10 + 0.7 * Math.max(0, kind - 0.12)], ["taro", 0.09 + 0.7 * Math.max(0, -kind - 0.10)],
            ["banana", y < 90 ? 0.05 + 0.25 * Math.max(0, -kind - 0.22) : 0], ["heliconia", y < 120 ? 0.035 + 0.3 * Math.max(0, family - 0.3) : 0], ["croton", y < 60 ? 0.025 : 0],
          ]);
      const size = id === "fern" ? 0.7 + 0.75 * r() * r() + 0.2 * dark : id === "banana" ? 0.8 + 0.6 * r() : id === "seedling" ? 0.6 + 0.8 * r() : 0.75 + 0.5 * r();
      put(id, x, z, size, { sink: id === "cover" ? 0 : 0.03, hue: r() * 0.4 });
    });

    // ---------------- the floor of the wood: what has come down
    each(5, (x, z) => {
      const { wood, grass, earth } = spot;
      if (spot.shut || spot.y < 1.6) return;
      const dark = s.read(s.cover, x, z);
      if (r() > (wood + 0.35 * earth + 0.25 * grass) * (0.25 + 0.75 * dark)) return;
      put(pick([["litter", 0.55], ["curl", 0.27], ["sticks", 0.18]]), x, z, 0.75 + 0.5 * r());
    });

    // ---------------- the beach
    if (mid < 5.5) {
      each(5, (x, z) => {
        const { y, sand, slow, quick, rock } = spot;
        if (spot.shut || sand < 0.4 || y < 0.42) return;
        const luck = r();
        // The line of the last high water: terrain.ts paints the same.
        const tide = y - 1.02 - slow * 0.55 - quick * 0.22;
        const along = fbm(x / 13 + 9, z / 13 + 33, 2);
        if (Math.abs(tide) < 0.13 && luck < 0.55 + 0.6 * along) {
          const g = [s.groundAt(x + 2, z) - s.groundAt(x - 2, z), s.groundAt(x, z + 2) - s.groundAt(x, z - 2)];
          put("wrack", x, z, 0.55 + 0.5 * r(), { yaw: Math.atan2(g[0], g[1]) + (r() - 0.5) * 0.7 + (r() < 0.5 ? Math.PI : 0) });
        } else if (Math.abs(tide + 0.1) < 0.35 && luck < 0.34) put(pick([["bits", 0.62], ["shells", 0.26], ["pebbles", 0.12]]), x, z, 0.7 + 0.5 * r());
        else if (y > 1.0 && y < 2.3 && luck < 0.045 + 0.06 * Math.max(0, along)) put("crab", x, z, 0.6 + 0.6 * r());
        else if (y > 1.9 && y < 3.6 && luck < 0.5 * Math.max(0, fbm(x / 11 + 60, z / 11 + 2, 2) - 0.10)) put("vine", x, z, 0.8 + 0.5 * r());
        else if (luck > 0.985 || (rock > 0.05 && luck > 0.8)) put("pebbles", x, z, 0.8 + 0.8 * r());
      });
      read(x0 + r() * SQUARE, z0 + r() * SQUARE, spot, ways);
      const [x, z] = [x0 + r() * SQUARE, z0 + r() * SQUARE];
      read(x, z, spot, ways);
      if (r() < 0.05 && !spot.shut && spot.sand > 0.5 && spot.y > 0.9 && spot.y < 2.4) put("driftwood", x, z, 0.6 + 0.7 * r(), { sink: 0.05 });
    }

    // ---------------- stones that stand in the ground, not on it
    each(2, (x, z) => {
      const { rock, earth, sand, y } = spot;
      if (spot.shut || y < 0.6) return;
      if (r() > 0.05 + 0.35 * rock * (1 - rock) * 4 * 0.5 + 0.10 * earth - 0.03 * sand) return;
      if (r() < 0.5) put("stone", x, z, 0.5 + 1.0 * r() * r(), { sink: 0.03 });
      else put("pebbles", x, z, 0.8 + 0.9 * r());
    });

    // ---------------- under the palms
    const list = TRUNKS.list;
    for (let t = 0; t + 4 < list.length; t += 5) {
      const [x, z] = [list[t], list[t + 2]];
      if (list[t + 3] >= 0 || x < x0 - 4 || z < z0 - 4 || x > x0 + SQUARE + 4 || z > z0 + SQUARE + 4) continue;
      const own = dice(Math.abs(Math.round(x * 7) * 131 + Math.round(z * 7)));
      for (let q = 0; q < 4; q++) {
        const [a, d] = [own() * 6.2832, 0.8 + 3.0 * own()];
        const luck = own();
        const [px, pz] = [x + Math.sin(a) * d, z + Math.cos(a) * d];
        if (px < x0 || pz < z0 || px >= x0 + SQUARE || pz >= z0 + SQUARE || luck > 0.55) continue;
        read(px, pz, spot, ways);
        if (spot.shut || spot.y < 0.8) continue;
        if (luck < 0.24) put("fallen", px, pz, 0.8 + 0.35 * own(), { yaw: own() * 6.28, rank: 0 });
        else put("coconut", px, pz, 0.9 + 0.3 * own(), { yaw: own() * 6.28, sink: 0.02, rank: 0 });
      }
    }
    return Float32Array.from(out);
  };
}

// ---------------------------------------------------------------- the cloth

const VERTEX_HEAD = /* glsl */ `
attribute vec4 aAt; attribute vec4 aHow; attribute vec2 uv1;
uniform vec4 uWind; uniform vec4 uSteps[6]; uniform vec3 uEye; uniform float uTime; uniform float uNight; uniform vec3 uSunDir;
uniform sampler2D uZone; uniform sampler2D uBedTile; uniform sampler2D uGround; uniform float uLandSize;
${SHADE_GLSL}
${UNDER_GLSL}
${CAST_GLSL}
varying vec2 vCut; varying vec3 vP; varying vec3 vNo; varying vec4 vLit; varying vec3 vTint; varying vec3 vLamps;
${LAMPLIGHT_GLSL}
`;

const VERTEX_NORMAL = /* glsl */ `
  float cy = cos(aHow.x), sy = sin(aHow.x); vec2 slope = aHow.yz;
  vec3 objectNormal = vec3(cy * normal.x + sy * normal.z, normal.y, cy * normal.z - sy * normal.x);
  objectNormal.xz -= slope * objectNormal.y; objectNormal = normalize(objectNormal); vNo = objectNormal;
`;

const VERTEX_PLACE = /* glsl */ `
  float luck = mod(aHow.w, 64.0) / 63.0; float hue = floor(aHow.w / 64.0) / 63.0;
  vec3 transformed = position * aAt.w; float high = transformed.y;
  transformed = vec3(cy * transformed.x + sy * transformed.z, transformed.y, cy * transformed.z - sy * transformed.x);
  float s = uv.x * aAt.w;
  if (s > 0.0) {
    // The same gusts as in the trees (planting.ts), and a shiver of its own.
    float walk = dot(aAt.xz, uWind.xy) * 0.045 - uTime * 1.05 + 1.7 * sin(dot(aAt.xz, vec2(0.017, 0.023)));
    float gust = 0.5 + 0.5 * sin(walk) * (0.7 + 0.3 * sin(walk * 0.31 + 1.3));
    float ph = uv.y * 6.2832 + aHow.x * 3.0;
    float near_ = sin(dot(aAt.xz, uWind.xy) * 1.3 - uTime * 3.4);
    transformed.xz += uWind.xy * s * uWind.z * (0.25 + 1.0 * gust + 0.35 * near_ * gust) + vec2(-uWind.y, uWind.x) * s * uWind.z * 0.35 * sin(uTime * 2.6 + ph * 1.7);
    // Away from his legs, and it takes a moment to get up again.
    vec2 off = vec2(0.0);
    for (int i = 0; i < 6; i++) {
      vec2 d = aAt.xz + transformed.xz * 0.6 - uSteps[i].xy; float l = length(d);
      float w = (1.0 - smoothstep(0.12, uSteps[i].w, l)) * uSteps[i].z;
      vec2 o = d / max(l, 0.05) * w; if (dot(o, o) > dot(off, off)) off = o;
    }
    float bent = length(off); float up = smoothstep(0.02, 0.45, high);
    transformed.xz += off * up * min(0.55, 0.2 + high * 0.5);
    transformed.y *= 1.0 - 0.55 * bent * up;
  }
  transformed.y += dot(transformed.xz, slope);
  transformed += aAt.xyz; vP = transformed; vCut = uv1;
  float away = distance(uEye, aAt.xyz);
  vec2 roof = dyUnder(vP, vec2(0.0), vec2(0.0), high, away);
  vec4 G = textureLod(uGround, aAt.xz / uLandSize + 0.5, 0.0);
  // A blade is small: one look at the shadows for each of its corners.
  float lit = dyShade(vP.xz) * mix(roof.x, 1.0, dyReal(vP));
  if (lit > 0.01) lit *= dyCast(vP + vec3(0.0, 0.05, 0.0), vec3(0.0, 1.0, 0.0));
  vLit = vec4(lit, G.z * (1.0 - 0.5 * roof.y), roof.y, luck);
  vLamps = dyLampsLow(vP, aAt.xyz);
  // The colour of the ground it stands on: green, or straw.
  vTint = mix(vec3(1.0), mix(vec3(0.80, 1.0, 0.76), vec3(1.34, 1.10, 0.78), hue), color.a * 2.0 - 1.0) * color.rgb * 2.0 * (0.84 + 0.32 * luck);
`;

const FRAGMENT_HEAD = /* glsl */ `
varying vec2 vCut; varying vec3 vP; varying vec3 vNo; varying vec4 vLit; varying vec3 vTint; varying vec3 vLamps;
uniform sampler2D uLeafMap; uniform sampler2D uLeafRelief; uniform float uLeafWide; uniform sampler2D uShade; uniform float uShadeSize; uniform vec3 uEye;
${SIGHT_GLSL}
vec3 dyMoon(vec3 c) { return mix(c, dot(c, vec3(0.30, 0.58, 0.12)) * vec3(0.80, 0.98, 1.28), uNight * 0.5); }
`;

const FRAGMENT_COLOUR = /* glsl */ `
  vec2 cx_ = dFdx(vCut), cy_ = dFdy(vCut);
  vec4 px = texture(uLeafMap, vCut);
  float level = 0.5 * log2(max(max(dot(cx_, cx_), dot(cy_, cy_)) * uLeafWide * uLeafWide, 1.0));
  px.a *= 1.0 + 0.25 * level;
  diffuseColor.a = smoothstep(0.40, 0.40 + max(fwidth(px.a), 0.02), px.a);
  if (diffuseColor.a <= 0.01) discard;
  float aside = dySight(vP);
  if (aside > 0.0 && fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) < aside) discard;
  vec3 rel = texture(uLeafRelief, vCut).rgb;
  vec3 px_ = dFdx(vP), py_ = dFdy(vP); float turn_ = sign(cx_.x * cy_.y - cy_.x * cx_.y);
  vec3 T = (px_ * cy_.y - py_ * cx_.y) * turn_; vec3 B = (py_ * cx_.x - px_ * cy_.x) * turn_;
  vec3 N = normalize(normalize(vNo) + (T / max(length(T), 1e-9) * (rel.r - 0.5) + B / max(length(B), 1e-9) * (rel.g - 0.5)) * 1.4);
  diffuseColor.rgb = dyMoon(px.rgb * vTint);
  float thin = rel.b * smoothstep(0.95, 1.25, diffuseColor.g / max(diffuseColor.r, 1e-3) + 0.12);
`;

const FRAGMENT_LIGHT = /* glsl */ `
  #if NUM_DIR_LIGHTS > 0
  {
    vec3 sun = directLight.color * RECIPROCAL_PI * vLit.x;
    float nl = dot(normal, directLight.direction);
    float wrap = clamp((nl + 0.30) / 1.30, 0.0, 1.0);
    reflectedLight.directDiffuse = diffuseColor.rgb * sun * mix(max(nl, 0.0), wrap * wrap * 1.1, thin);
    float against = max(dot(-geometryViewDir, directLight.direction), 0.0);
    reflectedLight.directDiffuse += diffuseColor.rgb * vec3(1.45, 1.3, 0.42) * sun * thin * (0.22 * clamp(0.5 - nl, 0.0, 1.0) + 0.85 * pow(against, 5.0) * clamp(0.75 - nl * 0.6, 0.0, 1.0));
  }
  #endif
  // Under leaves the light from above is greener, as on the ground.
  reflectedLight.indirectDiffuse *= vLit.y * mix(vec3(1.0), vec3(0.78, 0.92, 0.66), vLit.z);
  #if NUM_DIR_LIGHTS > 0
  reflectedLight.indirectDiffuse += diffuseColor.rgb * directLight.color * RECIPROCAL_PI * vec3(0.165, 0.205, 0.075) * vLit.z;
  #endif
  // By the light of a lamp it has its colour again (dyMoon).
  reflectedLight.indirectDiffuse += px.rgb * vTint * vLamps;
`;

const NORMAL = "vec3 normal = normalize((viewMatrix * vec4(N, 0.0)).xyz);\nvec3 nonPerturbedNormal = normal;";

// ---------------------------------------------------------------- the ring

type Batch = { kind: number; far: boolean; mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; list: THREE.InstancedInterleavedBuffer; room: number; n: number; tris: number };
type Square = { i: number; j: number; list: Float32Array; born: number; of: Ways | null; low: number; high: number };

export type Near = {
  group: THREE.Group;
  /** What was handed to the renderer this frame, and how many squares are still empty. */
  readonly stats: { triangles: number; calls: number; things: number; empty: number };
  /** `man`: where he stands, null while he is on the water: then the ring goes with the eye. */
  update(camera: THREE.PerspectiveCamera, man: V3 | null, dt: number): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

/** `scene`: public/dyning/near.v1.glb. Call it when the island stands. */
export function createNear(world: World, scene: THREE.Object3D, quality: QualityTier, close: Close = closeModels(scene)): Near {
  const s = surveyOf(world);
  const sow = makeSower(s);
  const group = new THREE.Group();
  group.name = "near";
  let tier = TIERS[quality];

  const steps = Array.from({ length: 6 }, () => new THREE.Vector4(0, -9999, 0, 1));
  const uniforms = {
    ...WIND, ...LAND, ...SHADE, ...ZONE, ...CAST, ...SIGHT, ...NEAREST, ...LAMPS_ON, ...LAMPLIGHT,
    uBedTile: SEABED_UNIFORMS.uBedTile,
    uSteps: { value: steps },
    uEye: { value: new THREE.Vector3() },
    uLeafMap: { value: close.colour },
    uLeafRelief: { value: close.relief },
    uLeafWide: { value: (close.colour?.image as { width?: number } | undefined)?.width ?? 2048 },
  };
  const material = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide, alphaToCoverage: true });
  material.name = "near";
  material.polygonOffset = true;
  material.polygonOffsetFactor = -1;
  material.polygonOffsetUnits = -2;
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\nattribute vec4 color;\n${VERTEX_HEAD}`)
      .replace("#include <beginnormal_vertex>", VERTEX_NORMAL)
      .replace("#include <begin_vertex>", VERTEX_PLACE);
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\n${FRAGMENT_HEAD}`)
      .replace("#include <map_fragment>", FRAGMENT_COLOUR)
      .replace("#include <normal_fragment_begin>", NORMAL)
      .replace("#include <lights_fragment_begin>", "#undef USE_SHADOWMAP\n#include <lights_fragment_begin>")
      .replace("#include <aomap_fragment>", FRAGMENT_LIGHT);
  };
  material.customProgramCacheKey = () => "dyning-near";
  dress(material);

  /** How far a tip swings and whether it takes the ground's colour go into the corners themselves: one cloth for all. */
  const own: THREE.BufferGeometry[] = [];
  const batch = (kind: number, name: string, far: boolean): Batch | null => {
    const g = close.models.get(name);
    if (!g) return null;
    const k: Kind = KINDS[kind];
    const n = g.getAttribute("position").count;
    const wind = new Float32Array(n * 2);
    const tint = new Uint8Array(n * 4);
    const [u, c] = [g.getAttribute("uv"), g.getAttribute("color")];
    for (let i = 0; i < n; i++) {
      wind[i * 2] = u.getX(i) * k.sway;
      wind[i * 2 + 1] = u.getY(i);
      tint.set([c.getX(i) * 255, c.getY(i) * 255, c.getZ(i) * 255, 127.5 + 127.5 * (k.dry ?? 0)], i * 4);
    }
    const ig = new THREE.InstancedBufferGeometry();
    ig.index = g.index;
    ig.setAttribute("position", g.getAttribute("position"));
    ig.setAttribute("normal", g.getAttribute("normal"));
    ig.setAttribute("uv1", g.getAttribute("uv1"));
    ig.setAttribute("uv", new THREE.BufferAttribute(wind, 2));
    ig.setAttribute("color", new THREE.BufferAttribute(tint, 4, true));
    ig.instanceCount = 0;
    own.push(ig);
    const mesh = new THREE.Mesh(ig, material);
    mesh.name = `near:${name}`;
    mesh.frustumCulled = false;
    mesh.renderOrder = TURN.plants;
    mesh.matrixAutoUpdate = false;
    mesh.visible = false;
    group.add(mesh);
    const b: Batch = { kind, far, mesh, list: new THREE.InstancedInterleavedBuffer(new Float32Array(0), 8), room: 0, n: 0, tris: (g.index?.count ?? n) / 3 };
    grow(b, 64);
    return b;
  };
  function grow(b: Batch, room: number): void {
    const had = b.list.array as Float32Array;
    const more = new Float32Array(room * 8);
    more.set(had);
    b.list = new THREE.InstancedInterleavedBuffer(more, 8);
    b.list.setUsage(THREE.DynamicDrawUsage);
    b.room = room;
    b.mesh.geometry.setAttribute("aAt", new THREE.InterleavedBufferAttribute(b.list, 4, 0));
    b.mesh.geometry.setAttribute("aHow", new THREE.InterleavedBufferAttribute(b.list, 4, 4));
  }
  const near = KINDS.map((k, i) => batch(i, k.id, false));
  const far = KINDS.map((k, i) => ("far" in k ? batch(i, `${k.id}_far`, true) : null));
  const batches = [...near, ...far].filter((b): b is Batch => b !== null);
  const ends = KINDS.map((k: Kind) => k.end ?? 999);
  const turns = KINDS.map((k: Kind) => k.far ?? 999);

  const squares = new Map<number, Square>();
  const key = (i: number, j: number) => (j + 4096) * 8192 + i + 4096;
  const stats = { triangles: 0, calls: 0, things: 0, empty: 0 };
  const frustum = new THREE.Frustum();
  const both = new THREE.Matrix4();
  const ball = new THREE.Sphere(new THREE.Vector3(), 5.5);
  const eye = new THREE.Vector3();
  const last: V3 = [1e9, 0, 0];
  const trail: { x: number; z: number; age: number }[] = [];
  let clock = 0;

  /** Fill what is missing, the nearest first, until the time is up. */
  const fill = (cx: number, cz: number): void => {
    const { ring, work } = tier;
    const from = performance.now();
    const ci = Math.floor(cx / SQUARE);
    const cj = Math.floor(cz / SQUARE);
    const reach = Math.ceil(ring / SQUARE);
    for (const [k, q] of squares) if (Math.hypot((q.i + 0.5) * SQUARE - cx, (q.j + 0.5) * SQUARE - cz) > ring + SQUARE * 2) squares.delete(k);
    stats.empty = 0;
    for (let r = 0; r <= reach; r++)
      for (let b = -r; b <= r; b++)
        for (let a = -r; a <= r; a += Math.abs(b) === r ? 1 : Math.max(1, 2 * r)) {
          const [i, j] = [ci + a, cj + b];
          if (Math.hypot((i + 0.5) * SQUARE - cx, (j + 0.5) * SQUARE - cz) > ring + SQUARE * 0.7) continue;
          const had = squares.get(key(i, j));
          if (had && had.of === PATHS.ways) continue;
          if (performance.now() - from > work) {
            stats.empty++;
            continue;
          }
          const list = sow(i, j, PATHS.ways);
          let low = 1e9;
          let high = -1e9;
          for (let q = 1; q < list.length; q += STRIDE) {
            low = Math.min(low, list[q]);
            high = Math.max(high, list[q]);
          }
          squares.set(key(i, j), { i, j, list, born: had ? had.born : clock, of: PATHS.ways, low, high });
        }
  };

  return {
    group,
    stats,
    update(camera, man, dt) {
      clock += dt;
      camera.getWorldPosition(eye);
      uniforms.uEye.value.copy(eye);
      const [cx, cz] = man ? [man[0], man[2]] : [eye.x, eye.z];
      SIGHT.uMan.value.set(cx, man ? man[1] + 1.05 : 0, cz, man ? 1 : 0);
      const ground = s.groundAt(cx, cz);
      const { ring, dense } = tier;
      stats.triangles = stats.calls = stats.things = 0;
      for (const b of batches) b.n = 0;

      // High up, or far out: nothing of it can be seen.
      const gone = eye.y - ground > ring * 0.8 || s.shoreAt(cx, cz) < -ring;
      if (gone) {
        for (const b of batches) b.mesh.visible = false;
        return;
      }
      // Somebody who flies over it does not look at the flowers.
      if (Math.hypot(cx - last[0], cz - last[2]) < Math.max(1.5, 40 * dt) || squares.size === 0) fill(cx, cz);
      last[0] = cx;
      last[2] = cz;

      // ---------------- where he has just been
      if (man && man[1] - ground < 1.2) {
        const t = trail[0];
        if (!t || Math.hypot(t.x - cx, t.z - cz) > 0.45) {
          trail.unshift({ x: cx, z: cz, age: 0 });
          if (trail.length > 5) trail.pop();
        }
      }
      steps[0].set(cx, man && man[1] - ground < 1.2 ? cz : -9999, 1, 0.85);
      for (let i = 0; i < 5; i++) {
        const t = trail[i];
        if (t) t.age += dt;
        steps[i + 1].set(t ? t.x : 0, t ? t.z : -9999, t ? Math.max(0, 1 - t.age / 1.8) ** 1.5 * 0.9 : 0, 0.7);
      }

      // ---------------- everything in view, into the lists
      both.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(both);
      for (const q of squares.values()) {
        if (!q.list.length) continue;
        ball.center.set((q.i + 0.5) * SQUARE, (q.low + q.high) / 2 + 0.6, (q.j + 0.5) * SQUARE);
        ball.radius = 5 + (q.high - q.low) / 2;
        if (!frustum.intersectsSphere(ball)) continue;
        const age = Math.min(1, (clock - q.born) / 0.5);
        const rise = age * age * (3 - 2 * age);
        const { list } = q;
        for (let o = 0; o < list.length; o += STRIDE) {
          const d = Math.sqrt((list[o] - eye.x) ** 2 + (list[o + 1] - eye.y) ** 2 + (list[o + 2] - eye.z) ** 2);
          const k = list[o + 9];
          const end = Math.min(ring, ends[k]);
          // Further off fewer of them do, and each is a little wider for it.
          const share = dense * (1 - 0.62 * Math.min(1, Math.max(0, (d - 7) / (end - 7))));
          const few = Math.min(1, (share - list[o + 8]) * 9);
          const far_ = Math.min(1, (end - d) / (end * 0.16));
          if (few <= 0.02 || far_ <= 0.02) continue;
          const there = few * far_;
          const b = d > turns[k] * (0.85 + 0.3 * list[o + 8]) ? (far[k] ?? near[k]) : near[k];
          if (!b) continue;
          if (b.n === b.room) grow(b, b.room * 2);
          const a = b.list.array as Float32Array;
          const at = b.n++ * 8;
          for (let c = 0; c < 8; c++) a[at + c] = list[o + c];
          a[at + 3] *= there * rise * (b.far ? 1 + 0.25 * (1 - share) : 1);
        }
      }
      for (const b of batches) {
        b.mesh.visible = b.n > 0;
        b.mesh.geometry.instanceCount = b.n;
        if (!b.n) continue;
        b.list.clearUpdateRanges();
        b.list.addUpdateRange(0, b.n * 8);
        b.list.needsUpdate = true;
        stats.triangles += b.n * b.tris;
        stats.things += b.n;
        stats.calls++;
      }
    },
    setQuality(q) {
      if (TIERS[q] === tier) return;
      tier = TIERS[q];
    },
    dispose() {
      SIGHT.uMan.value.w = 0;
      for (const g of own) g.dispose();
      material.dispose();
      squares.clear();
      group.clear();
    },
  };
}
