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
 *
 * Within some sixty metres it is seen by somebody who walks on it: there
 * the photographed surfaces (render/surfaces.ts) lie on it. They only add
 * what is small to the colours it has from afar, so there is no line where
 * they begin. Where people have been (the road, the paths, the foot of a
 * wall) is worked out here too, as `Ways`, and read by whatever grows.
 */
import * as THREE from "three";
import { GRADING, ROAD, TOWN } from "../content/grading";
import type { Land } from "../land/format";
import { LAMP_MOST, SURFACES } from "../land/mesh";
import { atOnce, dice, fbm, noise, ramp, type Work } from "../land/noise";
import { grade } from "../land/grading";
import { surveyWork, type Survey } from "../land/survey";
import type { World } from "../sea/field";
import type { Light, QualityTier } from "../types";
import { LAMPLIGHT, LAMPLIGHT_GLSL, LAMPS_GLSL, LAMPS_ON, NEAREST } from "./lamps";
import { dress } from "./light";
import { BACK, TURN } from "./order";
import { handOver } from "./pictures";
import { SEABED_GLSL, SEABED_UNIFORMS, seabedWork } from "./seabed";
import { SHADOW, SHADOW_GLSL } from "./shade";
import { MEAN, RELIEF_GLSL } from "./surfaces";

export { surveyOf, surveyWork, type Survey } from "../land/survey";

// ---------------------------------------------------------------- where people have been

/**
 * What people have done to the ground, in small cells over the whole world.
 * Four bytes a cell: how worn it is (255 in the middle of a path), how dark
 * it is at the foot of a wall or a trunk, whether something is in the way of
 * whatever would grow (255: a floor or paving lies on it, 160: a wall stands
 * there), and which piece of the road is nearest (0: none within reach).
 */
export type Ways = { n: number; cell: number; size: number; data: Uint8Array<ArrayBuffer> };

/** A trunk he could run into, by fives: x, foot y, z, radius (negative: a palm, which he can climb), height. planting.ts writes it, before the ground is made. */
export const TRUNKS: { list: Float32Array; /** The list is being gone through again: wait with it. */ busy: boolean } = { list: new Float32Array(0), busy: false };

/** Half the asphalt, and as far out as anybody asks about the road, m. */
export const ROAD_HALF = 2.9;
const ROAD_REACH = 9;
/** How far from its middle a path can still be told, m. */
const PATH_REACH = 3;

/** The map as it is now, for whoever grows by it (near.ts looks whether it is still the same one). */
export const PATHS: { ways: Ways | null } = { ways: null };

export const readWays = (w: Ways, x: number, z: number, channel: 0 | 1 | 2 | 3): number => {
  const i = Math.floor((x + w.size / 2) / w.cell);
  const j = Math.floor((z + w.size / 2) / w.cell);
  return i < 0 || j < 0 || i >= w.n || j >= w.n ? 0 : w.data[(j * w.n + i) * 4 + channel];
};

/** 1 while the eye goes about on land like somebody who walks, 0 out on the water, on the beach and high above it all. In between it changes slowly. */
export const onFoot = (s: Survey, eye: THREE.Vector3): number => ramp(6, 40, s.shoreAt(eye.x, eye.z)) * ramp(26, 9, eye.y - s.groundAt(eye.x, eye.z));

/** Metres from the middle of the road, 99 where there is none. */
export function roadAt(w: Ways, x: number, z: number): number {
  const id = readWays(w, x, z, 3);
  if (!id) return 99;
  let near = 1e9;
  for (let k = Math.max(1, id - 1); k <= Math.min(ROAD.length - 1, id + 1); k++) {
    const [ax, az] = ROAD[k - 1];
    const lx = ROAD[k][0] - ax;
    const lz = ROAD[k][1] - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * lx + (z - az) * lz) / (lx * lx + lz * lz)));
    near = Math.min(near, Math.hypot(x - ax - t * lx, z - az - t * lz));
  }
  return near;
}

function* waysWork(s: Survey, land: Land | null, n: number): Work<Ways> {
  const { size } = s;
  const cell = size / n;
  const half = size / 2;
  const data = new Uint8Array(n * n * 4);
  const out: Ways = { n, cell, size, data };
  const index = (v: number) => Math.min(n - 1, Math.max(0, Math.floor((v + half) / cell)));
  const mid = (i: number) => (i + 0.5) * cell - half;

  // ---------------- the road: who is nearest, so that the shader has to ask three pieces of it and not a hundred and sixty
  {
    const xs = ROAD.map((p) => p[0]);
    const zs = ROAD.map((p) => p[1]);
    const i0 = index(Math.min(...xs) - ROAD_REACH);
    const j0 = index(Math.min(...zs) - ROAD_REACH);
    const w = index(Math.max(...xs) + ROAD_REACH) - i0 + 1;
    const d = new Float32Array(w * (index(Math.max(...zs) + ROAD_REACH) - j0 + 1)).fill(ROAD_REACH * ROAD_REACH);
    for (let k = 1; k < ROAD.length; k++) {
      const [ax, az] = ROAD[k - 1];
      const [bx, bz] = ROAD[k];
      const lx = bx - ax;
      const lz = bz - az;
      const ll = lx * lx + lz * lz;
      for (let j = index(Math.min(az, bz) - ROAD_REACH); j <= index(Math.max(az, bz) + ROAD_REACH); j++)
        for (let i = index(Math.min(ax, bx) - ROAD_REACH); i <= index(Math.max(ax, bx) + ROAD_REACH); i++) {
          const px = mid(i) - ax;
          const pz = mid(j) - az;
          const t = Math.max(0, Math.min(1, (px * lx + pz * lz) / ll));
          const q = (px - t * lx) ** 2 + (pz - t * lz) ** 2;
          const o = (j - j0) * w + i - i0;
          if (q >= d[o]) continue;
          d[o] = q;
          data[(j * n + i) * 4 + 3] = k;
        }
    }
  }
  yield;

  // ---------------- worn: the town's terraces a little everywhere, a path all along its middle
  for (const p of TOWN) {
    if (p.k !== "pad") continue;
    for (let j = index(p.z - p.d / 2 - 2); j <= index(p.z + p.d / 2 + 2); j++)
      for (let i = index(p.x - p.w / 2 - 2); i <= index(p.x + p.w / 2 + 2); i++) {
        const off = Math.max(Math.abs(mid(i) - p.x) - p.w / 2, Math.abs(mid(j) - p.z) - p.d / 2);
        const o = (j * n + i) * 4;
        data[o] = Math.max(data[o], 255 * 0.6 * p.clear * ramp(2, -1, off));
      }
  }
  // And whatever was cleared to the ground: yards, squares, the edge of the road.
  const bare = bareOf(s);
  for (let j = 0; j < s.n; j++) {
    for (let i = 0; i < s.n; i++) {
      if (!bare[j * s.n + i]) continue;
      const [x, z] = [(i + 0.5) * s.cell - half, (j + 0.5) * s.cell - half];
      for (let b = index(z - s.cell / 2 + cell / 2); b <= index(z + s.cell / 2 - cell / 2); b++)
        for (let a = index(x - s.cell / 2 + cell / 2); a <= index(x + s.cell / 2 - cell / 2); a++) {
          const o = (b * n + a) * 4;
          data[o] = Math.max(data[o], 255 * 0.72 * barenessAt(s, mid(a), mid(b)));
        }
    }
    if (j % 256 === 255) yield;
  }
  if (land) {
    let done = 0;
    // And where they race: a trodden line through the grass says which way it goes.
    for (const walk of [...land.walks, ...land.routes.map((q) => q.line.map((k) => k.p))])
      for (let k = 1; k < walk.length; k++) {
        const [ax, ay, az] = walk[k - 1];
        const [bx, by, bz] = walk[k];
        // Only where they walk on the ground: not on a pier, a bridge or a roof.
        if (Math.min(ay - s.groundAt(ax, az), by - s.groundAt(bx, bz)) > 1.2) continue;
        const lx = bx - ax;
        const lz = bz - az;
        const ll = lx * lx + lz * lz || 1;
        for (let j = index(Math.min(az, bz) - PATH_REACH); j <= index(Math.max(az, bz) + PATH_REACH); j++)
          for (let i = index(Math.min(ax, bx) - PATH_REACH); i <= index(Math.max(ax, bx) + PATH_REACH); i++) {
            const px = mid(i) - ax;
            const pz = mid(j) - az;
            const t = Math.max(0, Math.min(1, (px * lx + pz * lz) / ll));
            const o = (j * n + i) * 4;
            data[o] = Math.max(data[o], 255 * (1 - Math.hypot(px - t * lx, pz - t * lz) / PATH_REACH));
          }
        if (++done % 64 === 0) yield;
      }

    // ---------------- what stands on the ground, and what lies on it
    const stands = new Uint8Array(n * n);
    const { corners: c } = land;
    const faces = c.length / 9;
    for (let f = 0; f < faces; f++) {
      const o = f * 9;
      const lo = Math.min(c[o + 1], c[o + 4], c[o + 7]);
      const hi = Math.max(c[o + 1], c[o + 4], c[o + 7]);
      const mx = (c[o] + c[o + 3] + c[o + 6]) / 3;
      const mz = (c[o + 2] + c[o + 5] + c[o + 8]) / 3;
      const g = s.groundAt(mx, mz);
      if (lo > g + 4.5 || hi < g - 0.6) continue;
      const ux = c[o + 3] - c[o];
      const uy = c[o + 4] - c[o + 1];
      const uz = c[o + 5] - c[o + 2];
      const vx = c[o + 6] - c[o];
      const vy = c[o + 7] - c[o + 1];
      const vz = c[o + 8] - c[o + 2];
      const ny = uz * vx - ux * vz;
      const l = Math.hypot(uy * vz - uz * vy, ny, ux * vy - uy * vx) || 1;
      const up = ny / l;
      const lies = up > 0.6 && lo < g + 0.75;
      const wall = Math.abs(up) < 0.5 && lo < g + 0.6 && hi > g + 0.45;
      // A floor on posts, an awning: under it is less sky.
      const roof = !lies && !wall && lo > g + 0.75;
      if (!lies && !wall && !roof) continue;
      const x0 = Math.min(c[o], c[o + 3], c[o + 6]);
      const x1 = Math.max(c[o], c[o + 3], c[o + 6]);
      const z0 = Math.min(c[o + 2], c[o + 5], c[o + 8]);
      const z1 = Math.max(c[o + 2], c[o + 5], c[o + 8]);
      const grown = lies ? 0.35 : 0.15;
      for (let j = index(z0 - grown); j <= index(z1 + grown); j++)
        for (let i = index(x0 - grown); i <= index(x1 + grown); i++) {
          // How far outside of the triangle the middle of the cell is, seen from above.
          const px = mid(i);
          const pz = mid(j);
          let off = -1e9;
          for (let e = 0; e < 3; e++) {
            const a = o + e * 3;
            const b = o + ((e + 1) % 3) * 3;
            const ex = c[b] - c[a];
            const ez = c[b + 2] - c[a + 2];
            const el = Math.hypot(ex, ez);
            if (el < 1e-4) continue;
            off = Math.max(off, (((px - c[a]) * ez - (pz - c[a + 2]) * ex) / el) * (ny >= 0 ? -1 : 1));
          }
          if (off > cell * 0.5 + grown) continue;
          const q = j * n + i;
          if (lies) data[q * 4 + 2] = 255;
          else {
            stands[q] = Math.max(stands[q], wall ? 255 : 120);
            // No rain and no sun: nothing comes up under a roof or a floor on posts.
            if (roof && off < 0) data[q * 4 + 2] = Math.max(data[q * 4 + 2], 90);
            if (wall && off < cell * 0.4) data[q * 4 + 2] = Math.max(data[q * 4 + 2], 160);
          }
        }
      if (f % 1024 === 1023) yield;
    }
    yield;
    // Shade gathers where a wall meets the ground, and thins out within two steps.
    for (let j = 1; j < n - 1; j++) {
      const row = j * n;
      for (let i = 1; i < n - 1; i++) {
        const o = row + i;
        const near = stands[o] * 4 + (stands[o - 1] + stands[o + 1] + stands[o - n] + stands[o + n]) * 2 + stands[o - n - 1] + stands[o - n + 1] + stands[o + n - 1] + stands[o + n + 1];
        if (near) data[o * 4 + 1] = Math.min(255, near / 7);
      }
      if (j % 128 === 127) yield;
    }
  }
  return out;
}

/** A trunk is a small wall: its foot stands in its own shade. Written into the map. */
function* trunkShade(w: Ways, trunks: Float32Array): Work<void> {
  const { n, cell, data } = w;
  const half = w.size / 2;
  const index = (v: number) => Math.min(n - 1, Math.max(0, Math.floor((v + half) / cell)));
  const mid = (i: number) => (i + 0.5) * cell - half;
  for (let k = 0; k + 4 < trunks.length; k += 5) {
    const x = trunks[k];
    const z = trunks[k + 2];
    const r = Math.abs(trunks[k + 3]);
    const wide = r + 1.3;
    for (let j = index(z - wide); j <= index(z + wide); j++)
      for (let i = index(x - wide); i <= index(x + wide); i++) {
        const o = (j * n + i) * 4 + 1;
        const dark = 235 * ramp(wide, r * 0.6, Math.hypot(mid(i) - x, mid(j) - z)) * Math.min(1, r / 0.32);
        data[o] = 255 - ((255 - data[o]) * (255 - dark)) / 255;
      }
    if (k % 2560 === 0) yield;
  }
}

const mapped = new WeakMap<Land, { work: Work<Ways>; out: Ways | null }>();
/**
 * The same map for all who ask for it (the ground paints by it, the trees and the grass keep off by it). Whoever asks does
 * a piece of the work, and nobody does it twice. Without the shade of the trunks: the ground puts that in, into a copy of its own.
 */
export function* waysOf(s: Survey, land: Land, n = 2048): Work<Ways> {
  let it = mapped.get(land);
  if (!it) {
    it = { work: waysWork(s, land, n), out: null };
    mapped.set(land, it);
  }
  while (!it.out) {
    const step: IteratorResult<void, Ways> = it.work.next();
    if (step.done) it.out = step.value;
    else yield;
  }
  return it.out;
}

/** Metres from one point of the road to the next: grading.ts lays them out evenly. And two of them to a row. */
const ROAD_STEP = 9;
const ROAD_ROWS = Math.ceil(ROAD.length / 2);

/** The same for the graphics card. uRoad: where each point of the road lies, two to a row. */
export const WAYS = { uWays: { value: null as THREE.Texture | null }, uRoad: { value: roadPoints() }, uWaysN: { value: 2048 } };

function wayTexture(w: Ways): THREE.DataTexture {
  const t = mipped(w.data, w.n, THREE.ClampToEdgeWrapping, 2);
  return t;
}

/**
 * As uniforms and not as a picture: the ground has every one of the sixteen pictures a phone lets it look at in use.
 * And two points to a row: some phones have no more than 224 rows for everything.
 */
function roadPoints(): THREE.Vector4[] {
  return Array.from({ length: ROAD_ROWS }, (_, i) => {
    const [a, b] = [ROAD[i * 2], ROAD[i * 2 + 1] ?? ROAD[i * 2]];
    return new THREE.Vector4(a[0], a[1], b[0], b[1]);
  });
}

// ---------------------------------------------------------------- where it is open

/** Meadows: x, z and how far they reach each way, m. No tree but the odd palm, and grass up to his knees. */
export const MEADOWS: readonly (readonly [x: number, z: number, rx: number, rz: number])[] = [
  // Between the beach and the road, on the way west from his own door, and the old fields on its other side.
  [-168, -80, 66, 17],
  [-128, -122, 40, 21],
  [-318, -132, 34, 24],
  // In the bends of the road up the mountain.
  [-356, -282, 22, 30],
  [-238, -300, 20, 17],
  [-20, -342, 34, 11],
];

/** 0..1: how much of a meadow it is here. The edge wanders, as it does where nobody mows. */
export function meadowAt(x: number, z: number): number {
  let most = 0;
  for (const [mx, mz, rx, rz] of MEADOWS) {
    const u = (x - mx) / rx;
    const v = (z - mz) / rz;
    const q = u * u + v * v;
    if (q > 2) continue;
    most = Math.max(most, ramp(1.12, 0.82, Math.sqrt(q) + 0.22 * fbm(x / 19 + 7, z / 19 + 3, 2)));
  }
  return most;
}

/** 0..1: how much of the ground is grass, where it is neither sand nor rock: what the survey says, the meadows, and wherever the trees were told to keep off. */
export function grassAt(s: Survey, x: number, z: number): number {
  const c = s.read(s.clear, x, z);
  return Math.max(s.read(s.scrub, x, z), meadowAt(x, z), ramp(0.25, 0.65, c) * (c > 0.72 && c < 0.965 ? 0.5 : 0.95)) * (1 - barenessAt(s, x, z));
}

const bares = new WeakMap<Survey, Uint8Array>();
/**
 * 0..255 for each cell of the survey: a square, a terrace, a yard, where survey.clear is 1 because somebody made it bare.
 * Not along the road: that is cut into the hill four times as wide as it is, and the rest of it has grown green again.
 * But the whole of the promenade, which is only as clear as it is so that palms may stand in its paving.
 */
function bareOf(s: Survey): Uint8Array {
  let b = bares.get(s);
  if (b) return b;
  b = new Uint8Array(s.n * s.n);
  grade(new Float32Array(s.n * s.n).fill(9), s.n, s.cell, GRADING.filter((k) => k.k !== "road").map((k) => (k.k === "pad" && k.clear >= 0.7 && TOWN.includes(k) ? { ...k, clear: 1 } : k)), b, new Uint8Array(s.n * s.n));
  for (let i = 0; i < b.length; i++) if (b[i]) b[i] = 255 * ramp(243, 254, b[i]);
  bares.set(s, b);
  return b;
}
/** The same at any place, 0..1, without the steps between the cells. */
export function barenessAt(s: Survey, x: number, z: number): number {
  const b = bareOf(s);
  const u = Math.min(s.n - 1.001, Math.max(0, (x + s.size / 2) / s.cell - 0.5));
  const v = Math.min(s.n - 1.001, Math.max(0, (z + s.size / 2) / s.cell - 0.5));
  const i = Math.floor(u);
  const o = Math.floor(v) * s.n + i;
  const [fu, fv] = [u - i, v - Math.floor(v)];
  return ((b[o] * (1 - fu) + b[o + 1] * fu) * (1 - fv) + (b[o + s.n] * (1 - fu) + b[o + s.n + 1] * fu) * fv) / 255;
}
/** Nothing grows or lies about here, whether paving has been laid on it or not. */
export const bareAt = (s: Survey, x: number, z: number): boolean => barenessAt(s, x, z) > 0.45;

// ---------------------------------------------------------------- under the trees

/**
 *   vec2 dyUnder(vec3 P, vec2 dx, vec2 dy, float high, float away)
 * What the leaves overhead let through at P, `high` m over the ground: x of the sun (in patches, close by), y how much
 * of it is in the shade on the whole (0 out in the open). dx, dy: how P.xz changes from pixel to pixel; noughts in a
 * vertex shader. Needs uZone, uBedTile and uLandSize declared before it, and AIR_GLSL.
 */
export const UNDER_GLSL = /* glsl */ `
vec2 dyUnder(vec3 P, vec2 dx, vec2 dy, float high, float away) {
  vec2 uv = P.xz / uLandSize + 0.5; vec2 way = uSunDir.xz / max(uSunDir.y, 0.22);
  float under = clamp(textureGrad(uZone, uv, dx / uLandSize, dy / uLandSize).a * 0.55 + textureGrad(uZone, uv + way * 5.0 / uLandSize, dx / uLandSize, dy / uLandSize).a * 0.75, 0.0, 0.94);
  float sun = 1.0 - under;
  // A wood lets the sun through in patches, as much of it as there is on the whole. From further off it is one tone.
  float dappled = (1.0 - smoothstep(70.0, 150.0, away)) * smoothstep(0.04, 0.22, under);
  if (dappled > 0.0) {
    vec2 q = P.xz + way * (8.0 - high) + 0.16 * vec2(sin(uTime * 0.61 + P.z * 0.19), cos(uTime * 0.53 + P.x * 0.17));
    float holes = textureGrad(uBedTile, q * 0.19, dx * 0.19, dy * 0.19).b * 0.5 + textureGrad(uBedTile, q.yx * 0.53 + 0.2, dx.yx * 0.53, dy.yx * 0.53).b * 0.5;
    float t = 0.405 + 0.235 * under;
    sun = mix(sun, 0.04 + 0.96 * smoothstep(t - 0.05, t + 0.05, holes), dappled);
  }
  return vec2(sun, under);
}
`;
/**
 *   vec3 dyThroughLeaves(float much)
 * Under a roof of leaves it is never as dark as under one of planks: they glow, and what comes through them is green.
 * A share of the sun's own light; much: how much of the sky is leaves.
 */
export const THROUGH_GLSL = /* glsl */ `
vec3 dyThroughLeaves(float much) { return vec3(0.150, 0.185, 0.070) * much; }
`;
/** What the real shadows round him need (shade.ts). uLeafy: 1 while the trees throw theirs into that picture (planting.ts): then none are painted there. */
export const CAST = { ...SHADOW, uLeafy: { value: 0 } };
/**
 *   float dyReal(vec3 P)     1 where the trees' own shadows are in the picture, so that dyCast knows of them, 0 where they have to be painted (dyUnder)
 * And dyCast itself. After AIR_GLSL.
 */
export const CAST_GLSL = /* glsl */ `
${SHADOW_GLSL}
uniform float uLeafy;
float dyReal(vec3 P) { return uLeafy < 0.5 || uCastWideHow.x <= 0.0 ? 0.0 : dyCastEdge((uCastWideAt * vec4(P, 1.0)).xy); }
`;
/** The survey's zones as a picture, for whoever stands in the forest as the ground does: sand, grass, rock, and in a how much of the sky the trees take. */
export const ZONE = { uZone: { value: null as THREE.Texture | null } };

// ---------------------------------------------------------------- the photographed surfaces

/** What render/surfaces.ts gives: a picture of every surface in land/mesh.ts, and its relief (slope along u and v in rg, 0.5 is level; how rough; how high). */
export type GroundSurfaces = { colour: THREE.DataArrayTexture; relief: THREE.DataArrayTexture; repeats: ArrayLike<number> };

const USED = ["sand", "grass", "forest", "rock", "moss", "road", "bark"] as const;
const layerOf = (name: (typeof USED)[number]): number => Math.max(0, SURFACES.findIndex((s) => s[0] === name));

/** For the ground, the stones and the bark alike: nothing (x of uSurfOn is 0) until they have come. y: two cuts of each, so that nothing repeats; 0 on a phone. */
export const SURF = {
  uSurf: { value: null as THREE.Texture | null },
  uRelief: { value: null as THREE.Texture | null },
  uSurfOn: { value: new THREE.Vector2(0, 1) },
  /** The mean colour of each: the picture over this is what it adds to a colour. w: tiles to a metre. */
  uSurfMean: { value: USED.map(() => new THREE.Vector4(0.2, 0.2, 0.2, 0.33)) },
};

export const SURF_GLSL = /* glsl */ `
#ifndef DY_SURF
#define DY_SURF
${RELIEF_GLSL}
uniform highp sampler2DArray uSurf; uniform highp sampler2DArray uRelief; uniform vec2 uSurfOn; uniform vec4 uSurfMean[${USED.length}];
${USED.map((k, i) => `#define S_${k.toUpperCase()} ${i}\n#define L_${k.toUpperCase()} ${layerOf(k).toFixed(1)}`).join("\n")}
// What a surface adds to a colour (1: nothing), its slope along u and v, how rough it is and how high it stands.
struct Lay { vec3 k; vec2 n; float r; float h; };
Lay dyLayAt(float layer, vec4 mean, vec2 p, vec2 dx, vec2 dy) {
  Lay o; vec4 q = dyRelief(textureGrad(uRelief, vec3(p, layer), dx, dy));
  // Mostly how light or dark it is and only half of its hue: what is green or gold here was decided from further away.
  vec3 k = textureGrad(uSurf, vec3(p, layer), dx, dy).rgb / mean.rgb;
  o.k = min(mix(vec3(dot(k, vec3(0.3, 0.55, 0.15))), k, 0.55), 2.2); o.n = q.rg - 0.5; o.r = q.b; o.h = q.a;
  return o;
}
// p: metres. soft: slow noise 0..1. Two cuts of the same picture, lying otherwise, change places by it: no two square metres are alike.
Lay dyLay(float layer, vec4 mean, vec2 p, vec2 dx, vec2 dy, float soft) {
  float s = mean.w; p *= s; dx *= s; dy *= s;
  if (uSurfOn.y < 0.5) return dyLayAt(layer, mean, p, dx, dy);
  float k = soft * 7.0; float i = floor(k); float f = k - i;
  Lay a = dyLayAt(layer, mean, p + sin(vec2(3.1, 7.3) * i), dx, dy);
  Lay b = dyLayAt(layer, mean, p + sin(vec2(3.1, 7.3) * (i + 1.0)), dx, dy);
  float w = smoothstep(0.25, 0.75, f + (b.h - a.h) * 0.55);
  a.k = mix(a.k, b.k, w); a.n = mix(a.n, b.n, w); a.r = mix(a.r, b.r, w); a.h = mix(a.h, b.h, w);
  return a;
}
#endif
`;

function laySurfaces(s: GroundSurfaces | null): void {
  SURF.uSurf.value = s?.colour ?? null;
  SURF.uRelief.value = s?.relief ?? null;
  SURF.uSurfOn.value.x = s ? 1 : 0;
  if (!s) return;
  USED.forEach((name, i) => {
    const l = layerOf(name);
    const [r, g, b] = MEAN[l];
    SURF.uSurfMean.value[i].set(r, g, b, 1 / (s.repeats[l] || SURFACES[l][1]));
  });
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

/** The height map in two halves that add up (one half float has a quarter of a metre of steps up on the peak), and in b how keen the net is there (keenMap). */
function* landTexture(s: Survey, keen: Uint8Array): Work<THREE.DataTexture> {
  const { n, height: data } = s;
  const { toHalfFloat, fromHalfFloat } = THREE.DataUtils;
  const px = new Uint16Array(n * n * 4);
  const shares = Uint16Array.from({ length: 256 }, (_, v) => toHalfFloat(v / 255));
  const row = (j: number) => {
    for (let i = j * n; i < j * n + n; i++) {
      const hi = toHalfFloat(data[i]);
      px[i * 4] = hi;
      px[i * 4 + 1] = toHalfFloat(data[i] - fromHalfFloat(hi));
      px[i * 4 + 2] = shares[keen[i]];
    }
  };
  for (let j = 0; j < n; j++) {
    row(j);
    if (j % 128 === 127) yield;
  }
  const t = new THREE.DataTexture(px, n, n, THREE.RGBAFormat, THREE.HalfFloatType);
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

function* zoneTexture(s: Survey): Work<THREE.DataTexture> {
  const bare = bareOf(s);
  const px = new Uint8Array(s.n * s.n * 4);
  for (let i = 0, k = 0; i < s.n * s.n; i++, k += 4) {
    px[k] = s.sand[i];
    px[k + 1] = s.clear[i] > 40 ? Math.max(s.scrub[i], 255 * ramp(64, 165, s.clear[i]) * (s.clear[i] > 183 && s.clear[i] < 246 ? 0.5 : 0.95)) * (1 - bare[i] / 255) : s.scrub[i];
    px[k + 2] = s.rock[i];
    px[k + 3] = s.cover[i];
  }
  yield;
  for (const [mx, mz, rx, rz] of MEADOWS) {
    const at = (v: number) => Math.min(s.n - 1, Math.max(0, Math.round((v + s.size / 2) / s.cell - 0.5)));
    for (let j = at(mz - rz * 1.4); j <= at(mz + rz * 1.4); j++)
      for (let i = at(mx - rx * 1.4); i <= at(mx + rx * 1.4); i++) {
        const k = (j * s.n + i) * 4 + 1;
        px[k] = Math.max(px[k], 255 * meadowAt((i + 0.5) * s.cell - s.size / 2, (j + 0.5) * s.cell - s.size / 2));
      }
    yield;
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

/**
 * One picture with two sheets. A phone lets a shader look at sixteen pictures, and three.js complains of every one past
 * that, each frame: the ground needs all of them.
 */
function sheets(a: THREE.DataTexture, b: THREE.DataTexture): THREE.DataArrayTexture {
  const n = a.image.width;
  const px = new Uint8Array(n * n * 8);
  px.set(a.image.data as Uint8Array);
  px.set(b.image.data as Uint8Array, n * n * 4);
  const t = new THREE.DataArrayTexture(px, n, n, 2);
  t.wrapS = t.wrapT = a.wrapS;
  t.minFilter = a.minFilter;
  t.magFilter = a.magFilter;
  t.anisotropy = a.anisotropy;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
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
export const STONE = { uRock: { value: null as THREE.DataArrayTexture | null }, ...SURF };
/**
 *   Stone dyStone(vec3 P, vec3 N, vec3 dx, vec3 dy, float S, float slow, float close)
 * What rock looks like at world spot P that faces N. dx, dy: how P changes from pixel to pixel. S: 1 / metres to a
 * tile. slow: some slow noise, -0.5..0.5. close: 1 near by, 0 where the fine grain can no longer be seen.
 */
export const STONE_GLSL = /* glsl */ `
${SURF_GLSL}
uniform highp sampler2DArray uRock; // 0 the basalt, 1 treetops from above
struct Stone { vec3 col; vec3 n; float wet; float moss; };
Stone dyStone(vec3 P, vec3 N, vec3 dx, vec3 dy, float S, float slow, float close) {
  Stone o;
  vec3 w = pow(abs(N), vec3(4.0)); w.y *= 0.8; w /= w.x + w.y + w.z;
  vec4 a = textureGrad(uRock, vec3(P.zy * S, 0.0), dx.zy * S, dy.zy * S);
  vec4 b = textureGrad(uRock, vec3(P.xy * S + 0.37, 0.0), dx.xy * S, dy.xy * S);
  vec4 c = textureGrad(uRock, vec3(P.xz * S * 1.7, 0.0), dx.xz * S * 1.7, dy.xz * S * 1.7);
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
  // Within a stone's throw one sees what it is made of.
  float grit = uSurfOn.x * (1.0 - smoothstep(20.0, 56.0, distance(uCam, P)));
  if (grit > 0.004) {
    bool ew = w.x > w.z;
    Lay a = dyLay(L_ROCK, uSurfMean[S_ROCK], ew ? P.zy : P.xy, ew ? dx.zy : dx.xy, ew ? dy.zy : dy.xy, slow + 0.5);
    Lay b = dyLay(L_ROCK, uSurfMean[S_ROCK], P.xz + 1.7, dx.xz, dy.xz, slow + 0.5);
    float u = smoothstep(0.38, 0.62, w.y + (b.h - a.h) * 0.3);
    o.col *= mix(vec3(1.0), mix(a.k, b.k, u) * (0.55 + 0.9 * mix(a.h, b.h, u)), grit);
    o.n = normalize(o.n + mix(ew ? vec3(0.0, a.n.y, a.n.x) : vec3(a.n.xy, 0.0), vec3(b.n.x, 0.0, b.n.y), u) * 1.5 * grit);
  }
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

const WAYS_GLSL = /* glsl */ `
uniform sampler2D uWays; uniform vec4 uRoad[${ROAD_ROWS}]; uniform float uWaysN;
vec2 dyRoadPoint(int i) { vec4 row = uRoad[i >> 1]; return (i & 1) == 0 ? row.xy : row.zw; }
// How far it is from the middle of the road (99 where there is none; negative on its other side), and how far along it, m.
vec2 dyRoad(vec2 p) {
  int id = int(texelFetch(uWays, ivec2((p / uLandSize + 0.5) * uWaysN), 0).a * 255.0 + 0.5);
  vec2 o = vec2(99.0, 0.0);
  if (id == 0) return o;
  float best = 1e6; int from = max(id - 2, 0); int to = min(id + 1, ${ROAD.length - 1});
  vec2 a = dyRoadPoint(from);
  for (int i = from + 1; i <= to; i++) {
    vec2 b = dyRoadPoint(i);
    vec2 l = b - a; vec2 v = p - a; float t = clamp(dot(v, l) / dot(l, l), 0.0, 1.0); vec2 d = v - l * t; float q = dot(d, d);
    if (q < best) { best = q; o = vec2(sqrt(q) * (l.x * d.y > l.y * d.x ? 1.0 : -1.0), (float(i - 1) + t) * ${ROAD_STEP.toFixed(1)}); }
    a = b;
  }
  return o;
}
`;

const VERTEX_HEAD = /* glsl */ `
attribute vec4 aNode;
uniform vec3 uEye; uniform vec2 uForest; uniform float uQuads;
uniform sampler2D uZone; uniform highp sampler2DArray uRock; uniform sampler2D uWays; uniform sampler2D uBedTile; uniform vec2 uSurfOn;
varying vec3 vP; varying vec3 vLamplight;
${LAND_GLSL}
${LAMPLIGHT_GLSL}
`;

const VERTEX_BODY = /* glsl */ `
  vec2 at = aNode.xy + position.xz * (aNode.z / uQuads);
  float seen = distance(uEye, vec3(at.x, dyLandPlain(at), at.y)) * textureLod(uLand, at / uLandSize + 0.5, 0.0).b;
  // Odd vertices slide onto the even ones before the coarser square takes over.
  at -= mod(position.xz, 2.0) * (aNode.z / uQuads) * clamp((seen / aNode.w - 0.74) * 4.2, 0.0, 1.0);
  transformed = vec3(at.x, dyLand(at), at.y);
  // Far hills stand up as high as their trees. Asked again from where the vertex ended up, or two squares would disagree.
  float wood = smoothstep(uForest.x, uForest.y, distance(uEye, transformed));
  if (wood > 0.0) {
    vec4 z = textureLod(uZone, at / uLandSize + 0.5, 0.0);
    float trees = smoothstep(0.62, 0.2, max(max(z.r, z.b), z.g)) * smoothstep(2.4, 5.0, transformed.y);
    transformed.y += wood * trees * (2.5 + 7.0 * textureLod(uRock, vec3(at * ${(1 / 88).toFixed(6)}, 1.0), 1.0).b);
  }
  // Close by it is not smooth: a hand's breadth of dents, never more than a centimetre off what his feet are told, and none where something lies on it.
  float dents = uSurfOn.x * (1.0 - smoothstep(12.0, 34.0, distance(uEye, transformed)));
  if (dents > 0.0) transformed.y += clamp((textureLod(uBedTile, at * 0.21, 0.0).b - 0.5) * 0.06, -0.012, 0.012) * dents * clamp(1.0 - 1.6 * textureLod(uWays, at / uLandSize + 0.5, 0.0).b, 0.0, 1.0);
  vP = transformed;
  vLamplight = dyLamplight(at, aNode.z / uQuads);
  transformed.y -= position.y * aNode.z * 0.09;
`;

const FRAGMENT_HEAD = /* glsl */ `
varying vec3 vP; varying vec3 vLamplight;
uniform vec3 uEye; uniform vec2 uForest; uniform float uSwash;
uniform sampler2D uGround; uniform sampler2D uZone; uniform float uLandSize;
${WAYS_GLSL}
${SHADE_GLSL}
${WOOD_GLSL}
${STONE_GLSL}
${SEABED_GLSL}
${UNDER_GLSL}
${THROUGH_GLSL}
${CAST_GLSL}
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
  // Where the road was cut into the hill, and wherever nothing can lie: bare stone. Seen from the sea the woods hang over it.
  float fine = uSurfOn.x * (1.0 - smoothstep(34.0, 70.0, away));
  rock = max(rock, fine * smoothstep(0.77, 0.62, flatN.y + n2 * 0.35 + n1 * 0.15) * (1.0 - smoothstep(0.38, 0.62, Z.r + rough)));
  float sand = smoothstep(0.38, 0.62, Z.r + rough) * (1.0 - rock);
  float scrub = smoothstep(0.30, 0.70, Z.g + rough * 1.3) * (1.0 - rock) * (1.0 - sand);
  float wood = (1.0 - rock) * (1.0 - sand) * (1.0 - scrub);

  // People. The road: asphalt with an edge that crumbles, gravel beside it, and what the wind has blown on to it.
  vec4 Y = texture(uWays, landUv); vec2 rd = dyRoad(P.xz);
  float grain = texture(uBedTile, P.xz * 0.53).a;
  float ragged = abs(rd.x) + n2 * 1.1 + (grain - 0.5) * 0.35 * close; float spread = 0.12 + 0.5 * (length(dPx.xz) + length(dPy.xz));
  float road = 1.0 - smoothstep(${ROAD_HALF.toFixed(2)} - spread, ${ROAD_HALF.toFixed(2)} + spread, ragged);
  float earth = max((1.0 - smoothstep(3.6, 4.9 + spread, ragged)) * 0.95, smoothstep(0.50, 0.68, Y.r + rough * 0.7) * (1.0 - sand)) * (1.0 - road);
  rock *= 1.0 - road; { float left = (1.0 - road) * (1.0 - earth * (1.0 - rock * 0.8)); sand *= left; scrub *= left; wood *= left; }
  earth *= 1.0 - rock * 0.8;

  // Sand: gold where it is dry, dark and shining where the last wave reached.
  vec3 dry = mix(vec3(0.70, 0.50, 0.275), vec3(0.83, 0.655, 0.425), clamp(0.5 + n1 * 1.7 + n2 * 0.5, 0.0, 1.0)) * (0.87 + 0.26 * grain);
  // The tide's mark: a broken line of weed and bits.
  float tide = P.y - 1.02 - n1 * 0.55 - n2 * 0.22;
  dry = mix(dry, vec3(0.13, 0.085, 0.045), exp(-tide * tide * 85.0) * smoothstep(0.50, 0.66, t2.r * 0.6 + grain * 0.4) * mix(0.75, 0.30, uSurfOn.x * (1.0 - smoothstep(18.0, 44.0, away))));
  float wet = 1.0 - smoothstep(0.10, 0.52, P.y - uSwash + n1 * 0.32 + n2 * 0.1);
  // Dark enough to be seen: the film lifts what is bright, and at half as bright it was the same beach to the eye.
  vec3 ground = dry * mix(vec3(1.0), vec3(0.335, 0.285, 0.245), wet);
  // And where it turned: a thin broken line of foam that is still drying.
  float turned = (P.y - 0.19 - n1 * 0.12 - n2 * 0.03) / 0.010;
  ground = mix(ground, vec3(0.74, 0.75, 0.72), exp(-turned * turned) * smoothstep(0.48, 0.66, grain * 0.65 + t2.r * 0.35) * 0.42 * (1.0 - smoothstep(24.0, 60.0, away)));

  vec3 turf = mix(vec3(0.185, 0.235, 0.050), vec3(0.365, 0.330, 0.115), smoothstep(0.34, 0.84, 0.5 + n2 * 0.75 + n1 * 0.9)) * (0.62 + 0.7 * grain);
  vec3 litter = mix(vec3(0.060, 0.058, 0.024), vec3(0.075, 0.105, 0.026), smoothstep(0.38, 0.62, 0.5 + n2 + n1 * 0.6)) * (0.6 + 0.7 * grain);
  // Where no tree stands over it: low green and dry leaves in the sun, not the dark floor of a wood.
  float roofed = smoothstep(0.06, 0.40, Z.a);
  litter = mix(mix(vec3(0.165, 0.195, 0.052), vec3(0.240, 0.220, 0.092), smoothstep(0.32, 0.80, 0.5 + n2 * 0.7 + n1)) * (0.66 + 0.6 * grain), litter, roofed);
  // From afar it is a lawn; close by one sees between the blades.
  turf = mix(turf, turf * vec3(0.62, 0.82, 0.70), fine);
  // Up close it is last year's leaves, and moss where they have rotted.
  litter = mix(litter, mix(vec3(0.128, 0.092, 0.047), vec3(0.082, 0.108, 0.034), smoothstep(0.46, 0.66, 0.5 + n2 * 0.9 + n1 * 0.7)), fine * 0.85 * roofed);
  // Trodden: pale and hard in the middle of a path, darker where it is soft.
  vec3 trod = mix(vec3(0.235, 0.160, 0.094), vec3(0.430, 0.325, 0.205), clamp(0.5 + n1 * 1.2 + n2 * 0.9 + (Y.r - 0.7) * 0.5, 0.0, 1.0)) * (0.74 + 0.5 * grain);
  vec3 tar = vec3(0.150, 0.143, 0.130) * (0.86 + 0.28 * grain) * (1.0 + n2 * 0.7);
  if (road > 0.004) {
    // Mended in squares, twice and by different people. A broken line in the middle, or what a few rains have left of it.
    vec2 patchAt = vec2(rd.y / 13.0, sign(rd.x)); float mended = fract(sin(dot(vec2(floor(patchAt.x), patchAt.y), vec2(12.99, 78.23))) * 4375.85);
    vec2 inIt = vec2(abs(fract(patchAt.x) - 0.42), abs(abs(rd.x) - 1.35)); float sq = step(0.74, mended) * smoothstep(0.02, 0.0, inIt.x - 0.10 - 0.16 * fract(mended * 17.0)) * smoothstep(0.06, 0.0, inIt.y - 0.75);
    tar *= mix(1.0, 0.62, sq * close * (1.0 - uSurfOn.x));
    float dash = smoothstep(0.42 + spread * 0.12, 0.40 - spread * 0.12, abs(fract(rd.y / 8.0) - 0.5) * 2.0 + 0.02) * (1.0 - smoothstep(0.065, 0.085 + spread, abs(rd.x)));
    tar = mix(tar, vec3(0.60, 0.565, 0.47), dash * smoothstep(0.30, 0.52, t2.r * 0.45 + grain * 0.55) * 0.85 * (1.0 - smoothstep(60.0, 260.0, away)));
    // Sand and dust drift in from the sides, sand down by the beach.
    float dust = smoothstep(1.7, 3.3, abs(rd.x) + n1 * 1.6 + n2 * 2.4);
    tar = mix(tar, mix(dry * 0.80, trod * 1.05, smoothstep(8.0, 22.0, P.y)), dust * 0.82);
  }

  // Close by: the photographs. Each adds what is small to the colour that is there already.
  vec2 relief = vec2(0.0); float deep = 1.0;
  if (fine > 0.004) {
    vec2 dx = dPx.xz, dy = dPy.xz; float soft = t2.b;
    Lay none; none.k = vec3(1.0); none.n = vec2(0.0); none.r = 1.0; none.h = 0.5;
    Lay s1 = none, s2 = none, s3 = none, s4 = none, s5 = none;
    // The wind makes the ripples, and the last wave has taken them away again.
    if (sand > 0.01) { s1 = dyLay(L_SAND, uSurfMean[S_SAND], P.xz, dx, dy, soft); float beaten = wet * 0.72; s1.k = mix(s1.k, vec3(1.0), beaten); s1.h = mix(s1.h, 0.5, beaten); }
    if (scrub > 0.01) s2 = dyLay(L_GRASS, uSurfMean[S_GRASS], P.xz, dx, dy, soft);
    if (wood > 0.01) s3 = dyLay(L_FOREST, uSurfMean[S_FOREST], P.xz, dx, dy, soft);
    // Trodden earth: the crust and the grit of the rock it once was, small, with a leaf blown over it where there are trees.
    if (earth > 0.01) {
      s4 = dyLay(L_ROCK, uSurfMean[S_ROCK], P.xz * 1.9 + 3.1, dx * 1.9, dy * 1.9, soft); s4.k = mix(vec3(1.0), s4.k, 0.62); s4.n *= 0.8;
      float leaves = roofed * smoothstep(0.52, 0.64, t2.b + n1 * 0.3) * 0.8;
      if (leaves > 0.01) { Lay l = dyLay(L_FOREST, uSurfMean[S_FOREST], P.xz * 1.1, dx * 1.1, dy * 1.1, soft); s4.k = mix(s4.k, l.k, leaves); s4.n = mix(s4.n, l.n, leaves); s4.h = mix(s4.h, l.h, leaves); }
    }
    if (road > 0.01) s5 = dyLay(L_ROAD, uSurfMean[S_ROAD], P.xz, dx, dy, soft);
    // Where two of them meet the higher one shows: grass stands up out of the earth, sand lies between the stones.
    float all = sand + scrub + wood + earth + road;
    vec4 w = vec4(sand, scrub, wood, earth) * (vec4(s1.h, s2.h, s3.h, s4.h) + 0.18); float w5 = road * (s5.h + 0.18);
    w *= w * w; w5 *= w5 * w5; float sum = dot(w, vec4(1.0)) + w5;
    if (sum > 0.0) {
      w *= all / sum; w5 *= all / sum;
      sand = mix(sand, w.x, fine); scrub = mix(scrub, w.y, fine); wood = mix(wood, w.z, fine); earth = mix(earth, w.w, fine); road = mix(road, w5, fine);
    }
    ground *= mix(vec3(1.0), s1.k, fine); turf *= mix(vec3(1.0), s2.k, fine); litter *= mix(vec3(1.0), s3.k, fine); trod *= mix(vec3(1.0), s4.k, fine); tar *= mix(vec3(1.0), s5.k, fine);
    // Water fills the small shapes of the sand.
    relief = (s1.n * sand * mix(1.3, 0.35, wet) + s2.n * scrub * 1.2 + s3.n * wood * 1.5 + s4.n * earth + s5.n * road * 0.8) * fine;
    deep = mix(1.0, clamp(0.45 + 1.1 * (s1.h * sand + s2.h * scrub + s3.h * wood + s4.h * earth + s5.h * road + 0.5 * rock), 0.4, 1.25), fine * 0.8);
    // Somebody has walked here before: dents as wide as a foot, where the ground is loose.
    float loose = (sand * (1.0 - wet) + 0.5 * wood + 0.35 * earth) * (1.0 - smoothstep(14.0, 32.0, away));
    if (loose > 0.01) {
      vec2 q = P.xz * 0.33; vec2 qx = dx * 0.33, qy = dy * 0.33; float e = 0.05;
      float h0 = textureGrad(uBedTile, q, qx, qy).b;
      relief += vec2(h0 - textureGrad(uBedTile, q + vec2(e * 0.33, 0.0), qx, qy).b, h0 - textureGrad(uBedTile, q + vec2(0.0, e * 0.33), qx, qy).b) * loose * uSurfOn.x * 1.5;
    }
  }
  vec3 col = ground * sand + turf * scrub + litter * wood + trod * earth + tar * road;
  gloss = wet * sand; col *= deep;
  N = normalize(N + vec3(relief.x, 0.0, relief.y));

  // Leaves, painted: undergrowth under the nearest trees, treetops from a hill away. Real trees stand in front of it: planting.ts.
  float far = smoothstep(uForest.x, uForest.y, away) * smoothstep(1.6, 4.2, P.y);
  // Low scrub runs together into bushes; the grass on the headland stays grass, but it stands in tufts.
  float tops = max(far, 0.92 * smoothstep(16.0, 62.0, away) * roofed) * max(wood, scrub * mix(0.42, 0.8, smoothstep(8.6, 6.0, P.y)) * smoothstep(60.0, 200.0, away));
  if (tops > 0.004) {
    // On a steep hill they would be drawn out: read them from the side they face instead.
    bool ew = abs(N.x) > abs(N.z); float upright = smoothstep(0.78, 0.60, N.y);
    float hill = smoothstep(130.0, 260.0, away) * (1.0 - step(wood, scrub)); // out in the open it is always bushes
    vec4 c = vec4(0.0);
    for (int i = 0; i < 2; i++) {
      float share = i == 0 ? hill : 1.0 - hill;
      if (share < 0.004) continue;
      float k = i == 0 ? ${(1 / 88).toFixed(6)} : ${(1 / 23).toFixed(6)};
      vec4 a = textureGrad(uRock, vec3(P.xz * k, 1.0), dPx.xz * k, dPy.xz * k);
      vec4 b = textureGrad(uRock, vec3((ew ? P.zy : P.xy) * k * 1.2, 1.0), (ew ? dPx.zy : dPx.xy) * k * 1.2, (ew ? dPy.zy : dPy.xy) * k * 1.2);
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
  vec2 leaves_ = dyUnder(P, dPx.xz, dPy.xz, 0.0, away);
  float bareTop = (1.0 - far) * (1.0 - rock * 0.6);
  float under_ = leaves_.y * bareTop;
  float shadeHere = mix(1.0, mix(leaves_.x, 1.0, dyReal(P)), bareTop);
  // At the foot of a wall or a trunk.
  float corner = Y.g * (1.0 - smoothstep(120.0, 300.0, away));

  if (P.y < 0.5) {
    vec3 bed = dySeabed(P.xz, P.y);
    // Below the water's edge and not above it: up here it painted the wet sand over with dry.
    float under = 1.0 - smoothstep(-0.30, 0.05, P.y + rough * 0.12);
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
  // The houses, the trees and he himself throw real shadows (shade.ts).
  if (sunHere > 0.01 && dot(flatN, uSunDir) > 0.0) sunHere *= dyCast(P, flatN);
  reflectedLight.directDiffuse *= sunHere * shadeHere;
  // Under leaves the light from above is greener, and there is less of it.
  reflectedLight.indirectDiffuse *= open * mix(vec3(1.0), vec3(0.50, 0.60, 0.42), under_) * (1.0 - 0.62 * corner);
  reflectedLight.directDiffuse *= 1.0 - 0.30 * corner;
  #if NUM_DIR_LIGHTS > 0
  reflectedLight.indirectDiffuse += diffuseColor.rgb * directionalLights[0].color * RECIPROCAL_PI * dyThroughLeaves(under_) * (0.35 + 0.65 * dyShade(P.xz)) * (1.0 - 0.62 * corner);
  #endif
  // After dark the lamps that stand on it. By their light one sees what colour it has, which one does not by the moon's.
  if (uLampsOn > 0.0) reflectedLight.indirectDiffuse += col * vLamplight * vLamplight * (${LAMP_MOST.toFixed(1)} * uLampsOn * (1.0 - 0.30 * corner) * dyLampRelief(P, flatN, N));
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
    totalEmissiveRadiance += dySky(r, 0.4) * (0.02 + 0.7 * pow(1.0 - min(c, 1.0), 5.0)) * gloss * open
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
      const rows = rough === 2 ? n : rough === 1 ? 16 : 2;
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

type Tier = { quads: number; near: readonly [number, number, number, number] };
export const TIERS: Record<QualityTier, Tier> = {
  // Quads to a square's side, and how far squares of 6, 12, 24 and 48 m reach. The small ones are for feet: a net of three
  // metres' heights is bent, and with quads much wider than a third of a metre he would stand in it or over it at the edge of a terrace.
  high: { quads: 32, near: [0, 20, 48, 150] },
  medium: { quads: 24, near: [8, 18, 46, 146] },
  low: { quads: 16, near: [8, 17, 44, 142] },
};
const reachOf = (t: Tier, l: number): number => (l < 4 ? t.near[l] : t.near[3] * (1 << (l - 3)));
const LEAF = 6;
const MAX_NODES = 420;

/**
 * Where the net stays fine further out than elsewhere, as the share of its distance a place counts with: along the road
 * the hill was cut as steep as a wall, three steps wide, and a coarse net makes a saw of that. It changes slowly from
 * place to place, so that two squares side by side still agree on their common edge.
 */
export function keenMap(s: Survey, least: number): Uint8Array {
  const { n, cell } = s;
  const px = new Uint8Array(n * n).fill(255);
  const index = (v: number) => Math.min(n - 1, Math.max(0, Math.floor((v + s.size / 2) / cell)));
  const out = 44;
  for (let k = 1; k < ROAD.length; k++) {
    const [ax, az] = ROAD[k - 1];
    const [x, z] = ROAD[k];
    const l = Math.hypot(x - ax, z - az) || 1;
    // How steep it falls or rises beside it, on either side.
    let steep = 0;
    for (const side of [-1, 1])
      for (let d = 5; d <= 13; d += 4) {
        const at = (q: number) => s.groundAt(x - ((z - az) / l) * q * side, z + ((x - ax) / l) * q * side);
        steep = Math.max(steep, Math.abs(at(d + 2) - at(d - 2)) / 4);
      }
    const much = (1 - least) * ramp(0.38, 0.62, steep);
    if (much <= 0) continue;
    for (let j = index(z - out); j <= index(z + out); j++)
      for (let i = index(x - out); i <= index(x + out); i++) {
        const off = Math.hypot((i + 0.5) * cell - s.size / 2 - x, (j + 0.5) * cell - s.size / 2 - z);
        px[j * n + i] = Math.min(px[j * n + i], 255 * (1 - much * ramp(out, 16, off)));
      }
  }
  return px;
}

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
  /** Where people have been: a new one after setLand. */
  readonly ways: Ways;
  /** The photographs, when they arrive (render/surfaces.ts). Until then, and with null, the ground is painted. */
  setSurfaces(s: GroundSurfaces | null): void;
  /** What stands on the ground and where people walk on it, when that is known. Done a little every frame; `ready` once it lies there. */
  setLand(land: Land, ready?: (w: Ways) => void): void;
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

  // Lowest and highest of every square, for culling: from the finest up. And how much nearer than it is it counts.
  const levels: { n: number; lo: Float32Array; hi: Float32Array; keen: Float32Array }[] = [];
  const keen = keenMap(survey, quality === "low" ? 0.72 : 0.5);
  {
    const n = world.size / LEAF;
    const k = survey.n / n;
    const lo = new Float32Array(n * n);
    const hi = new Float32Array(n * n);
    const least = new Float32Array(n * n);
    for (let j = 0; j < n; j++)
      for (let i = 0; i < n; i++) {
        let a = 1e9;
        let b = -1e9;
        let e = 255;
        for (let y = -1; y <= k; y++)
          for (let x = -1; x <= k; x++) {
            const q = Math.min(survey.n - 1, Math.max(0, j * k + y)) * survey.n + Math.min(survey.n - 1, Math.max(0, i * k + x));
            const v = survey.height[q];
            if (v < a) a = v;
            if (v > b) b = v;
            if (keen[q] < e) e = keen[q];
          }
        least[j * n + i] = e / 255;
        lo[j * n + i] = a;
        hi[j * n + i] = b;
        if (i === 0 && j % 128 === 127) yield;
      }
    levels.push({ n, lo, hi, keen: least });
    for (let m = n; m > 1; m >>= 1) {
      const p = levels[levels.length - 1];
      const q = m >> 1;
      const l2 = new Float32Array(q * q);
      const h2 = new Float32Array(q * q);
      const k2 = new Float32Array(q * q);
      for (let j = 0; j < q; j++)
        for (let i = 0; i < q; i++) {
          const o = j * 2 * m + i * 2;
          l2[j * q + i] = Math.min(p.lo[o], p.lo[o + 1], p.lo[o + m], p.lo[o + m + 1]);
          h2[j * q + i] = Math.max(p.hi[o], p.hi[o + 1], p.hi[o + m], p.hi[o + m + 1]);
          k2[j * q + i] = Math.min(p.keen[o], p.keen[o + 1], p.keen[o + m], p.keen[o + m + 1]);
        }
      levels.push({ n: q, lo: l2, hi: h2, keen: k2 });
    }
  }

  yield;
  const land = yield* landTexture(survey, keen);
  handOver(land); // Only the card reads it.
  const ground = yield* groundTexture(survey);
  const zone = yield* zoneTexture(survey);
  yield;
  const cells = quality === "low" ? 1024 : 2048;
  let ways = yield* waysWork(survey, null, cells);
  yield* trunkShade(ways, TRUNKS.list);
  PATHS.ways = ways;
  let wayMap = wayTexture(ways);
  WAYS.uWays.value = wayMap;
  WAYS.uWaysN.value = cells;
  /** The new map, while it is being drawn. */
  let digging: { work: Work<Ways>; ready?: (w: Ways) => void } | null = null;
  yield;
  const rock = sheets(yield* rockTexture(), yield* crownTexture());
  STONE.uRock.value = rock;
  LAND.uGround.value = ground;
  ZONE.uZone.value = zone;
  LAND.uLandSize.value = world.size;
  const uniforms = {
    ...FOREST,
    ...SHADE,
    ...STONE,
    ...LAND,
    ...SEABED_UNIFORMS,
    ...WAYS,
    ...CAST,
    uEye: { value: new THREE.Vector3() },
    uQuads: { value: TIERS[quality].quads },
    uLand: { value: land },
    uLandN: { value: survey.n },
    ...ZONE,
    ...NEAREST,
    ...LAMPS_ON,
    ...LAMPLIGHT,
    uSwash: { value: 0 },
  };

  const material = new THREE.MeshLambertMaterial();
  material.name = "ground";
  Object.assign(material, BACK);
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${VERTEX_HEAD}`)
      .replace("#include <begin_vertex>", `vec3 transformed;\n{${VERTEX_BODY}}`);
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\n${FRAGMENT_HEAD}${LAMPS_GLSL}`)
      .replace("#include <map_fragment>", FRAGMENT_BODY)
      .replace("#include <normal_fragment_begin>", "vec3 normal = normalize((viewMatrix * vec4(N, 0.0)).xyz);\nvec3 nonPerturbedNormal = normal;")
      // His shadow comes out of shade.ts with the others. Three's own small map would be the seventeenth picture.
      .replace("#include <lights_fragment_begin>", "#undef USE_SHADOWMAP\n#include <lights_fragment_begin>")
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
  mesh.renderOrder = TURN.ground;
  SURF.uSurfOn.value.y = quality === "low" ? 0 : 1;

  const eye = new THREE.Vector3();
  const frustum = new THREE.Frustum();
  const m4 = new THREE.Matrix4();
  const box = new THREE.Box3();
  const stats = { triangles: 0 };
  let count = 0;
  let floor = -4;
  let before = performance.now();
  /** How far the coarser squares reach, as a share: less of them while he walks among trees and houses, which are in front of it all. */
  let far = 1;
  const reach = (l: number): number => reachOf(TIERS[tier], l) * (l < 3 ? 1 : far);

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
    if (l > 0 && box.distanceToPoint(eye) * L.keen[o] < reach(l - 1)) {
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
    nodes[count * 4 + 3] = reach(l);
    count++;
  };

  return {
    mesh,
    survey,
    stats,
    get ways() {
      return ways;
    },
    setSurfaces: laySurfaces,
    setLand(land, ready) {
      digging = {
        ready,
        work: (function* (): Work<Ways> {
          const shared = yield* waysOf(survey, land, cells);
          while (TRUNKS.busy) yield;
          const own: Ways = { ...shared, data: shared.data.slice() };
          yield* trunkShade(own, TRUNKS.list);
          return own;
        })(),
      };
    },
    update(camera, light, time) {
      // A slow machine draws few pictures: then each takes a bigger piece of the work.
      const now = performance.now();
      const slice = Math.min(50, Math.max(2.5, (now - before) * 0.12));
      before = now;
      if (digging) {
        while (digging && performance.now() - now < slice) {
          const step: IteratorResult<void, Ways> = digging.work.next();
          if (!step.done) continue;
          ways = PATHS.ways = step.value;
          wayMap.dispose();
          wayMap = wayTexture(ways);
          WAYS.uWays.value = wayMap;
          digging.ready?.(ways);
          digging = null;
        }
      }
      camera.getWorldPosition(eye);
      uniforms.uEye.value.copy(eye);
      m4.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(m4);
      // From above, the water paints its own bottom; only a diver sees the deep part of this mesh.
      floor = eye.y < 1.2 ? -64 : -4;
      count = 0;
      far = 1 - 0.34 * onFoot(survey, eye);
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
      SURF.uSurfOn.value.y = q === "low" ? 0 : 1;
      // The node list is shared with the new one: only the grid goes.
      old.dispose();
    },
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
      for (const t of [land, ground, zone, rock, shade.tex, wayMap]) t.dispose();
      if (WAYS.uWays.value === wayMap) WAYS.uWays.value = null;
      laySurfaces(null);
      if (SHADE.uShade.value === shade.tex) SHADE.uShade.value = null;
      if (STONE.uRock.value === rock) STONE.uRock.value = null;
      if (LAND.uGround.value === ground) LAND.uGround.value = null;
      bed.dispose();
    },
  };
}
