/**
 * The island as it is seen from the water: ground, plants, buildings.
 *
 * The ground is terrain.ts, what grows on it planting.ts, and where the
 * houses stand content/places.ts. The rest of this file is the houses: how
 * a few dozen models become a handful of draw calls, what their wood and
 * straw look like close by, what floats, and what is lit after dark. Last
 * comes the shower, which is not a house but has no other home.
 */
import * as THREE from "three";
import { BUILDINGS, FALL, SOLIDS, type Put, type Solid } from "../content/places";
import type { World } from "../sea/field";
import { createSea, makeWater, type Sea } from "../sea/sea";
import type { Light, QualityTier } from "../types";
import { AIR_GLSL, air, dress } from "./light";
import { WIND, plantingWork, type Planting } from "./planting";
import { SEABED_UNIFORMS, atOnce, dice, inPieces, noise, ramp, type Work } from "./seabed";
import { SHADE, SHADE_GLSL, surveyOf, terrainWork, type Survey, type Terrain } from "./terrain";

export type Island = {
  group: THREE.Group;
  /** Once a frame, after the camera has been moved (and its matrices with it). `time` is the sea's own. */
  update(camera: THREE.PerspectiveCamera, light: Light, time: number, dt: number): void;
  setQuality(q: QualityTier): void;
  /** Round things in the water that a rider bumps into. */
  solids: Solid[];
  /** What was handed to the renderer this frame. */
  readonly stats: { ground: Terrain["stats"]; plants: Planting["stats"]; buildings: { triangles: number; calls: number } };
  dispose(): void;
};

export type IslandOptions = { world: World; flora: { scene: THREE.Group }; places: { scene: THREE.Group }; quality: QualityTier };

/** The whole island, now. It takes two or three seconds, and the page stands still meanwhile. */
export const createIsland = (opts: IslandOptions): Island => atOnce(islandWork(opts));

/**
 * The same island, a few milliseconds at a time, with a `breath` between
 * (a turn of the event loop, or the next frame), so that whatever is
 * moving on the page goes on moving.
 */
export const buildIsland = (opts: IslandOptions, breath: () => Promise<unknown>, ms = 8): Promise<Island> => inPieces(islandWork(opts), breath, ms);

function* islandWork(opts: IslandOptions): Work<Island> {
  const group = new THREE.Group();
  group.name = "island";
  // The plants first: their shade goes into the ground's map.
  const plants = yield* plantingWork(opts.world, opts.flora.scene, opts.quality);
  const ground = yield* terrainWork(opts.world, opts.quality);
  const houses = yield* buildingsWork(opts.world, opts.places.scene, opts.quality);
  const shower = createShower(opts.world);
  group.add(ground.mesh, plants.group, houses.group, shower.group);
  let lent = false;
  return {
    group,
    stats: { ground: ground.stats, plants: plants.stats, buildings: houses.stats },
    update(camera, light, time, dt) {
      if (!lent && group.parent) {
        lent = true;
        lendBed(group.parent);
      }
      ground.update(camera, light, time);
      houses.update(camera, light, time, dt);
      shower.update(camera, time);
      // Last, so that they know what there is room for.
      plants.update(camera, ground.stats.triangles + houses.stats.triangles);
    },
    setQuality(q) {
      plants.setQuality(q);
      ground.setQuality(q);
      houses.setQuality(q);
    },
    solids: [...SOLIDS],
    dispose() {
      shower.dispose();
      houses.dispose();
      plants.dispose();
      ground.dispose();
      group.clear();
    },
  };
}

/**
 * The maps of the sea bed are made here, and the water reads them too: it
 * draws the bottom one sees through it (dySeabed). A material that has the
 * code and not the maps would read whatever picture lies in the first slot,
 * so before the first frame each of those in the scene is handed them.
 */
function lendBed(scene: THREE.Object3D): void {
  scene.traverse((o) => {
    const m = (o as THREE.Mesh).material;
    if (m instanceof THREE.ShaderMaterial && !("uBedMap" in m.uniforms) && m.fragmentShader.includes("DY_SEABED")) Object.assign(m.uniforms, SEABED_UNIFORMS);
  });
}

// ---------------------------------------------------------------- the models

/** What a surface is made of: the names of the materials in the file. The shader knows them by their place in this list. */
const STUFF = ["wood", "paint", "rock", "rust", "thatch", "cloth", "leaf", "rope", "lamp", "glass"] as const;
const LAMP = STUFF.indexOf("lamp");

/** One model at one level of detail, all its materials in one: ready to be stamped out. */
type Mould = {
  position: Float32Array;
  normal: Float32Array;
  tint: Uint8Array;
  /** What it is made of, how far it sways, out of step by how much. */
  sort: Uint8Array;
  /** The way the grain runs, and a number for each plank. */
  along: Int8Array;
  index: Uint32Array;
  lamps: THREE.Vector3[];
};

/**
 * Which way each board and pole lies. A plank is a scrap of mesh with no
 * tie to the next one, so the longest way through each scrap is its grain.
 */
function grainOf(p: Float32Array, index: Uint32Array, r: () => number): Int8Array {
  const n = p.length / 3;
  const up = new Int32Array(n);
  for (let i = 0; i < n; i++) up[i] = i;
  const root = (i: number): number => {
    while (up[i] !== i) {
      up[i] = up[up[i]];
      i = up[i];
    }
    return i;
  };
  for (let i = 0; i < index.length; i += 3) {
    const a = root(index[i]);
    up[root(index[i + 1])] = a;
    up[root(index[i + 2])] = a;
  }
  const parts = new Map<number, { n: number; m: Float64Array; way: [number, number, number, number] }>();
  for (let i = 0; i < n; i++) {
    const k = root(i);
    let q = parts.get(k);
    if (!q) parts.set(k, (q = { n: 0, m: new Float64Array(9), way: [0, 0, 0, 0] }));
    const x = p[i * 3];
    const y = p[i * 3 + 1];
    const z = p[i * 3 + 2];
    q.n++;
    const { m } = q;
    m[0] += x; m[1] += y; m[2] += z; m[3] += x * x; m[4] += y * y; m[5] += z * z; m[6] += x * y; m[7] += x * z; m[8] += y * z;
  }
  for (const q of parts.values()) {
    const { m } = q;
    const [cx, cy, cz] = [m[0] / q.n, m[1] / q.n, m[2] / q.n];
    const xx = m[3] / q.n - cx * cx;
    const yy = m[4] / q.n - cy * cy;
    const zz = m[5] / q.n - cz * cz;
    const xy = m[6] / q.n - cx * cy;
    const xz = m[7] / q.n - cx * cz;
    const yz = m[8] / q.n - cy * cz;
    let v: [number, number, number] = xx > yy && xx > zz ? [1, 0.1, 0.1] : yy > zz ? [0.1, 1, 0.1] : [0.1, 0.1, 1];
    for (let i = 0; i < 9; i++) {
      const w: [number, number, number] = [xx * v[0] + xy * v[1] + xz * v[2], xy * v[0] + yy * v[1] + yz * v[2], xz * v[0] + yz * v[1] + zz * v[2]];
      const l = Math.hypot(w[0], w[1], w[2]);
      if (l < 1e-9) break;
      v = [w[0] / l, w[1] / l, w[2] / l];
    }
    q.way = [v[0] * 127, v[1] * 127, v[2] * 127, r() * 127];
  }
  const out = new Int8Array(n * 4);
  for (let i = 0; i < n; i++) out.set(parts.get(root(i))!.way, i * 4);
  return out;
}

/** Everything under `node`, in its own frame, as one piece. */
function mouldOf(node: THREE.Object3D, r: () => number): Mould | null {
  const meshes: THREE.Mesh[] = [];
  node.updateWorldMatrix(true, true);
  node.traverse((o) => {
    if (o instanceof THREE.Mesh) meshes.push(o);
  });
  const back = node.matrixWorld.clone().invert();
  let n = 0;
  let k = 0;
  for (const m of meshes) {
    const g = m.geometry as THREE.BufferGeometry;
    n += g.getAttribute("position").count;
    k += g.index ? g.index.count : g.getAttribute("position").count;
  }
  if (!k) return null;
  const position = new Float32Array(n * 3);
  const normal = new Float32Array(n * 3);
  const tint = new Uint8Array(n * 4);
  const sort = new Uint8Array(n * 4);
  const index = new Uint32Array(k);
  const lit: THREE.Vector3[] = [];
  const at = new THREE.Matrix4();
  const turn = new THREE.Matrix3();
  const v = new THREE.Vector3();
  let v0 = 0;
  let i0 = 0;
  for (const m of meshes) {
    const g = m.geometry as THREE.BufferGeometry;
    const name = (Array.isArray(m.material) ? m.material[0] : m.material).name.toLowerCase();
    const stuff = Math.max(0, STUFF.findIndex((q) => name.startsWith(q)));
    const pos = g.getAttribute("position");
    const nor = g.getAttribute("normal");
    const col = g.getAttribute("color");
    const wind = g.getAttribute("uv1") ?? g.getAttribute("uv");
    const sways = name.startsWith("thatch") || name.startsWith("cloth") || name.startsWith("leaf");
    at.multiplyMatrices(back, m.matrixWorld);
    turn.getNormalMatrix(at);
    for (let i = 0; i < pos.count; i++) {
      const o = v0 + i;
      v.fromBufferAttribute(pos, i).applyMatrix4(at);
      position[o * 3] = v.x;
      position[o * 3 + 1] = v.y;
      position[o * 3 + 2] = v.z;
      if (stuff === LAMP) lit.push(v.clone());
      if (nor) v.fromBufferAttribute(nor, i).applyMatrix3(turn).normalize();
      else v.set(0, 1, 0);
      normal[o * 3] = v.x;
      normal[o * 3 + 1] = v.y;
      normal[o * 3 + 2] = v.z;
      // Albedo goes as its root: a byte has too few steps for the dark ones.
      tint[o * 4] = 255 * Math.sqrt(Math.min(1, col ? col.getX(i) : 0.4));
      tint[o * 4 + 1] = 255 * Math.sqrt(Math.min(1, col ? col.getY(i) : 0.4));
      tint[o * 4 + 2] = 255 * Math.sqrt(Math.min(1, col ? col.getZ(i) : 0.4));
      tint[o * 4 + 3] = 255;
      sort[o * 4] = stuff;
      if (!sways || !wind) continue;
      sort[o * 4 + 1] = 255 * Math.min(1, Math.max(0, wind.getX(i)));
      sort[o * 4 + 2] = 255 * (wind.getY(i) - Math.floor(wind.getY(i)));
    }
    if (g.index) for (let i = 0; i < g.index.count; i++) index[i0 + i] = v0 + g.index.getX(i);
    else for (let i = 0; i < pos.count; i++) index[i0 + i] = v0 + i;
    i0 += g.index ? g.index.count : pos.count;
    v0 += pos.count;
  }
  // Corners of glass within an arm's length of each other are one lamp.
  const lamps: { sum: THREE.Vector3; n: number }[] = [];
  for (const p of lit) {
    const near = lamps.find((l) => v.copy(l.sum).divideScalar(l.n).distanceTo(p) < 0.9);
    if (near) {
      near.sum.add(p);
      near.n++;
    } else lamps.push({ sum: p.clone(), n: 1 });
  }
  return { position, normal, tint, sort, index, along: grainOf(position, index, r), lamps: lamps.map((l) => l.sum.divideScalar(l.n)) };
}

type Stamp = { mould: Mould; at: THREE.Matrix4 };

/** Many copies as one mesh, in the world's own coordinates, with the light of `lamps` already on it. */
function cast(stamps: readonly Stamp[], lamps: readonly THREE.Vector3[]): THREE.InstancedBufferGeometry {
  let n = 0;
  let k = 0;
  for (const { mould } of stamps) {
    n += mould.position.length / 3;
    k += mould.index.length;
  }
  const position = new Float32Array(n * 3);
  const normal = new Int8Array(n * 4);
  const tint = new Uint8Array(n * 4);
  const sort = new Uint8Array(n * 4);
  const along = new Int8Array(n * 4);
  const index = n > 65535 ? new Uint32Array(k) : new Uint16Array(k);
  const turn = new THREE.Matrix3();
  const p = new THREE.Vector3();
  const q = new THREE.Vector3();
  let v0 = 0;
  let i0 = 0;
  for (const { mould, at } of stamps) {
    turn.setFromMatrix4(at);
    const count = mould.position.length / 3;
    tint.set(mould.tint, v0 * 4);
    sort.set(mould.sort, v0 * 4);
    for (let i = 0; i < count; i++) {
      const o = v0 + i;
      p.fromArray(mould.position, i * 3).applyMatrix4(at);
      position[o * 3] = p.x;
      position[o * 3 + 1] = p.y;
      position[o * 3 + 2] = p.z;
      q.fromArray(mould.normal, i * 3).applyMatrix3(turn).normalize();
      normal[o * 4] = q.x * 127;
      normal[o * 4 + 1] = q.y * 127;
      normal[o * 4 + 2] = q.z * 127;
      let warm = 0;
      for (const l of lamps) {
        const dx = l.x - p.x;
        const dy = l.y - p.y;
        const dz = l.z - p.z;
        const d2 = dx * dx + dy * dy + dz * dz;
        if (d2 > 64) continue;
        const facing = (dx * q.x + dy * q.y + dz * q.z) / Math.sqrt(d2 + 0.01);
        warm += ((0.3 + 0.7 * Math.max(0, facing)) * (1 - d2 / 64)) / (0.55 + d2 * 0.55);
      }
      sort[o * 4 + 3] = 255 * Math.min(1, warm * 0.75);
      q.fromArray(mould.along, i * 4).applyMatrix3(turn).normalize();
      along[o * 4] = q.x * 127;
      along[o * 4 + 1] = q.y * 127;
      along[o * 4 + 2] = q.z * 127;
      along[o * 4 + 3] = mould.along[i * 4 + 3];
    }
    for (let i = 0; i < mould.index.length; i++) index[i0 + i] = v0 + mould.index[i];
    v0 += count;
    i0 += mould.index.length;
  }
  const g = new THREE.InstancedBufferGeometry();
  g.setIndex(new THREE.BufferAttribute(index, 1));
  g.setAttribute("position", new THREE.BufferAttribute(position, 3));
  g.setAttribute("normal", new THREE.BufferAttribute(normal, 4, true));
  g.setAttribute("aTint", new THREE.BufferAttribute(tint, 4, true));
  g.setAttribute("aSort", new THREE.BufferAttribute(sort, 4, true));
  g.setAttribute("aAlong", new THREE.BufferAttribute(along, 4, true));
  g.computeBoundingSphere();
  return g;
}

// ---------------------------------------------------------------- the shader

const HOUSE_VERT = {
  head: /* glsl */ `
attribute vec4 aTint; attribute vec4 aSort; attribute vec4 aAlong; attribute vec4 aAt; attribute vec4 aTurn;
uniform vec4 uWind; uniform float uTime;
varying vec3 vP; varying vec3 vL; varying vec3 vNo; varying vec3 vNl; centroid varying vec4 vTint; flat varying vec4 vGrain; flat varying vec2 vWhat;
vec3 turned(vec4 q, vec3 v) { return v + 2.0 * cross(q.xyz, cross(q.xyz, v) + q.w * v); }
`,
  normal: /* glsl */ `
  vNl = normal; vec3 objectNormal = turned(aTurn, normal); vNo = objectNormal;
`,
  place: /* glsl */ `
  vec3 transformed = turned(aTurn, position) + aAt.xyz;
  vL = position; vTint = vec4(aTint.rgb * aTint.rgb, aSort.w); vGrain = vec4(aAlong.xyz, aAlong.w); vWhat = vec2(aSort.x * 255.0, aAt.w);
  if (aSort.y > 0.0) {
    // The same gusts that walk over the forest.
    float walk = dot(transformed.xz, uWind.xy) * 0.045 - uTime * 1.05 + 1.7 * sin(dot(transformed.xz, vec2(0.017, 0.023)));
    float gust = 0.5 + 0.5 * sin(walk) * (0.7 + 0.3 * sin(walk * 0.31 + 1.3));
    float ph = aSort.z * 6.2832; float s = aSort.y * uWind.z;
    transformed.xz += uWind.xy * s * (0.05 + 0.10 * gust) + uWind.xy * s * 0.05 * sin(uTime * 5.3 + ph + dot(position.xz, vec2(1.7, 2.3)));
    transformed.y += s * 0.035 * sin(uTime * 4.1 + ph * 1.3 + position.x * 2.0) * (0.4 + gust);
  }
  vP = transformed;
`,
};

const HOUSE_PARS = /* glsl */ `
varying vec3 vP; varying vec3 vL; varying vec3 vNo; varying vec3 vNl; centroid varying vec4 vTint; flat varying vec4 vGrain; flat varying vec2 vWhat;
uniform vec3 uEye; uniform sampler2D uBedTile; uniform float uLamps;
${SHADE_GLSL}
`;

const HOUSE_COLOUR = /* glsl */ `
  if (vWhat.y != 0.0 && abs(vWhat.y) < 1.0) {
    // Two levels of detail take turns, pixel by pixel, while one gives way to the other.
    float grid = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
    if (vWhat.y > 0.0 ? grid >= vWhat.y : grid < -vWhat.y) discard;
  }
  int what = int(vWhat.x + 0.5);
  float away = distance(uEye, vP); float close = 1.0 - smoothstep(22.0, 85.0, away);
  vec3 N = normalize(vNo); vec3 col = vTint.rgb; float gloss = 0.0; float tight = 40.0; float thin = 0.0;
  // Along the grain, and across it: one of two ways, whichever lies flatter on this side. Never by the normal itself, which turns from pixel to pixel.
  vec3 A = vGrain.xyz; float own = vGrain.w;
  vec3 S = normalize(cross(A, vec3(0.31, 0.17, 0.93))); if (abs(dot(vNl, S)) > 0.71) S = cross(A, S);
  vec2 q = vec2(dot(vL, A), dot(vL, S));
  if (what == 2) {
    // Columns: each a stone of its own, streaked along its length and cracked across where it pleased.
    vec4 a = texture(uBedTile, q * vec2(0.045, 0.17) + own * 7.3); vec4 b = texture(uBedTile, q * vec2(0.23, 0.47) + own * 3.1);
    float slow = texture(uBedTile, vP.xz * 0.019 + vP.y * 0.013).b - 0.5; float rough = (a.b - 0.5) + (b.b - 0.5) * 0.8 * close;
    float green = smoothstep(1.03, 1.22, col.g / max(col.r, 1e-3)); vec3 moss = mix(vec3(0.075, 0.125, 0.022), vec3(0.185, 0.235, 0.045), b.b);
    float j = q.x * 0.40 + own * 9.0 + 0.30 * (a.b - 0.5); float seam = smoothstep(0.030, 0.0, abs(fract(j) - 0.5)) * step(0.45, fract(own * 7.7 + floor(j) * 0.37)) * (0.3 + 0.7 * close);
    float tone = clamp(dot(col, vec3(0.34, 0.45, 0.21)) * 10.0, 0.25, 1.5);
    col = mix(vec3(0.088, 0.078, 0.067), vec3(0.215, 0.188, 0.150), clamp(0.42 + rough * 1.2 + (own - 0.5) * 0.7 + slow * 0.8, 0.0, 1.0)) * tone;
    col = mix(col, vec3(0.25, 0.155, 0.08) * tone, smoothstep(0.1, 0.5, slow + a.b - 0.5) * 0.35) * (1.0 - 0.5 * seam);
    // Green where the model is, and on every step the rain can lie on.
    col = mix(col, moss * (0.5 + 0.5 * tone), max(green * 0.85, smoothstep(0.45, 0.85, N.y + rough * 0.5) * 0.6) * smoothstep(0.8, 3.2, vP.y + slow * 2.0));
    float sea = vP.y - 1.25 - slow * 1.9; gloss = (1.0 - smoothstep(-0.95, 0.10, sea)) * 0.7; col = mix(col, col * 1.25 + 0.03, exp(-sea * sea * 1.3) * 0.5) * mix(1.0, 0.40, gloss / 0.7);
    N = normalize(N + S * rough * 0.34 - A * seam * 0.35);
  } else if (what == 4) {
    // Straw lies down the slope, a handful at a time.
    vec3 aside = normalize(cross(N, vec3(0.0, 1.0, 0.02))); vec3 down = cross(aside, N);
    vec2 w = vec2(dot(vL, aside), dot(vL, down));
    vec4 a = texture(uBedTile, w * vec2(1.5, 0.11)); vec4 b = texture(uBedTile, w.yx * vec2(0.35, 4.1) + 0.3);
    float straw = (a.b - 0.5) * 1.1 + (b.b - 0.5) * 0.8 * close;
    col *= 1.0 + straw * 0.75; N = normalize(N + aside * straw * 0.55);
  } else if (what == 0 || what == 7) {
    vec4 a = texture(uBedTile, q * vec2(0.16, 1.9) + own * 7.3); vec4 b = texture(uBedTile, q * vec2(0.6, 7.0) + own * 3.1);
    float grain = (a.b - 0.5) * 0.9 + (b.b - 0.5) * 0.7 * close;
    col *= (0.93 + 0.16 * own) * (1.0 + grain * 0.62); N = normalize(N + S * grain * 0.10);
  } else if (what == 1) {
    // Paint that has been out in the salt: thin on the edges, never quite even.
    vec4 a = texture(uBedTile, q * vec2(0.10, 0.9) + own * 5.0); vec4 b = texture(uBedTile, q * 0.9 + own);
    col *= 1.0 + (a.b - 0.5) * 0.26 + (b.a - 0.5) * 0.12 * close;
    col = mix(col, dot(col, vec3(0.4)) * vec3(1.05, 0.98, 0.88) + 0.03, smoothstep(0.66, 0.80, b.b * 0.6 + a.b * 0.5) * 0.30);
    gloss = 0.34; tight = 55.0;
  } else if (what == 3) {
    vec4 a = texture(uBedTile, vL.zy * 0.09 + vL.x * 0.05); vec4 b = texture(uBedTile, vL.zy * vec2(0.8, 0.22));
    col *= 0.80 + 0.5 * a.b + 0.35 * (b.b - 0.5); col = mix(col, vec3(0.30, 0.115, 0.035) * (0.6 + 0.8 * b.b), smoothstep(0.48, 0.70, a.b * 0.6 + b.b * 0.4) * 0.7);
    gloss = 0.10; tight = 18.0;
  } else if (what == 5) {
    thin = 0.75;
  } else if (what == 6) {
    thin = 0.9; col *= vec3(1.06, 1.12, 0.92);
  } else if (what == 9) {
    gloss = 1.0; tight = 220.0;
  }
  // What the sea has just let go of shines.
  gloss = max(gloss, (1.0 - smoothstep(0.15, 0.75, vP.y)) * 0.5);
  diffuseColor.rgb = mix(dyMoon(col), col, clamp(vTint.a * 2.0 * uLamps, 0.0, 1.0));
`;

const HOUSE_LIGHT = /* glsl */ `
  float sunHere = dyShade(vP.xz);
  reflectedLight.directDiffuse *= sunHere;
  vec3 toEye = (uEye - vP) / max(away, 1e-3);
  #if NUM_DIR_LIGHTS > 0
  if (thin > 0.0) {
    float nl = dot(normal, directLight.direction);
    reflectedLight.directDiffuse += diffuseColor.rgb * mix(vec3(1.0), vec3(1.4, 1.25, 0.5), float(what == 6)) * directLight.color * RECIPROCAL_PI * sunHere * thin * clamp(0.25 - nl, 0.0, 1.0);
  }
  #endif
  if (gloss > 0.01) {
    float c = max(dot(N, toEye), 0.0); vec3 r = reflect(-toEye, N);
    totalEmissiveRadiance += (dySky(r, what == 9 ? 0.05 : 0.45) * (0.02 + 0.5 * pow(1.0 - c, 5.0)) + uSun * pow(max(dot(r, uSunDir), 0.0), tight) * tight * 0.006 * sunHere) * gloss;
  }
  // After dark: the lamps, and what they fall on.
  if (what == 8) totalEmissiveRadiance += vec3(1.0, 0.60, 0.25) * (0.10 + 5.0 * uLamps);
  totalEmissiveRadiance += diffuseColor.rgb * vec3(1.0, 0.58, 0.25) * vTint.a * uLamps * 1.5;
`;

const NORMAL = "vec3 normal = normalize((viewMatrix * vec4(N, 0.0)).xyz);\nvec3 nonPerturbedNormal = normal;";

const GLOW_VERT = /* glsl */ `
precision highp float;
in vec2 position; in vec4 aLamp;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 uCam; uniform float uLamps; uniform vec3 uTowards;
out vec2 vAt; out float vA;
void main() {
  vec3 to = uCam - aLamp.xyz; float d = length(to); to /= max(d, 1e-3);
  float size = abs(aLamp.w);
  // The great lamp turns: it is only a glow until it looks at you.
  float look = aLamp.w < 0.0 ? 0.25 + 5.0 * pow(abs(dot(normalize(to.xz), uTowards.xz)), 90.0) : 1.0;
  vAt = position; vA = uLamps * look * exp(-d * 2.6e-4);
  vec4 v = viewMatrix * vec4(aLamp.xyz + to * min(size * 0.35, d * 0.5), 1.0);
  // Never less than a few pixels: that is how a village is seen from out at sea.
  v.xy += position * max(size, d * 0.0055) * (aLamp.w < 0.0 ? 0.6 + 0.4 * min(look, 3.0) : 1.0);
  gl_Position = projectionMatrix * v;
  if (uLamps <= 0.0) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}
`;
const GLOW_FRAG = /* glsl */ `
precision highp float;
in vec2 vAt; in float vA; out vec4 outColor;
void main() {
  float d2 = dot(vAt, vAt); if (d2 > 1.0) discard;
  float s = exp(-d2 * 38.0) * 1.5 + exp(-d2 * 7.0) * 0.16 * (1.0 - d2);
  outColor = vec4(mix(vec3(1.0, 0.50, 0.17), vec3(1.0, 0.80, 0.52), exp(-d2 * 30.0)) * s * vA, 0.0);
}
`;

const BEAM_VERT = /* glsl */ `
precision highp float;
in vec3 position;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 uCam; uniform float uLamps; uniform vec3 uTowards; uniform vec3 uFrom;
out vec2 vAt; out float vA;
void main() {
  // position: x along 0..1, y across -1..1, z which of the two.
  vec3 way = uTowards * position.z; vec3 at = uFrom + way * position.x * 520.0;
  vec3 across = cross(way, at - uCam); float l = length(across); across /= max(l, 1e-3);
  vAt = position.xy;
  // Looked at end on it has no side to show.
  vA = uLamps * smoothstep(0.02, 0.22, length(cross(way, normalize(uFrom - uCam))));
  gl_Position = projectionMatrix * viewMatrix * vec4(at + across * position.y * (0.7 + 17.0 * position.x), 1.0);
  if (uLamps <= 0.0) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
}
`;
const BEAM_FRAG = /* glsl */ `
precision highp float;
in vec2 vAt; in float vA; out vec4 outColor;
void main() {
  float a = vAt.y * vAt.y; float fade = 1.0 - vAt.x;
  outColor = vec4(vec3(1.0, 0.86, 0.62) * exp(-a * 5.0) * (1.0 - a) * fade * fade * vA * 0.085 / (0.35 + vAt.x * 2.2), 0.0);
}
`;

// ---------------------------------------------------------------- the houses

type HouseTier = { near: number; end: number; floats: number };
const TIERS: Record<QualityTier, HouseTier> = {
  // How far the best models reach; how far anything is drawn, in sizes of itself; how far things bob.
  high: { near: 120, end: 210, floats: 520 },
  medium: { near: 72, end: 150, floats: 340 },
  low: { near: 34, end: 100, floats: 200 },
};
/** Houses closer together than this go into one draw call, m. */
const SQUARE = 58;
/** What bobs: half its length and half its width, m, and how fast it answers the water, 1/s. */
const HULLS: Record<string, readonly [number, number, number]> = { boat: [2.6, 0.9, 5], canoe: [2.9, 0.8, 7], buoy: [1.1, 1.1, 6] };

type Drawn = { mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; at: THREE.InstancedBufferAttribute; turn: THREE.InstancedBufferAttribute; tris: number };
type Afloat = { put: Put; x: number; y: number; z: number; turn: THREE.Quaternion; awake: boolean };
/** Something that is drawn or not drawn as a whole. */
type Chunk = { ball: THREE.Sphere; lods: Drawn[]; afloat: Afloat[] };

export type Buildings = {
  group: THREE.Group;
  readonly stats: { triangles: number; calls: number };
  update(camera: THREE.PerspectiveCamera, light: Light, time: number, dt: number): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

function placed(p: Put, s: Survey, out: THREE.Matrix4): THREE.Matrix4 {
  const ground = p.on === "ground" || p.on === "hung" ? s.groundAt(p.x, p.z) : 0;
  const y = ground + (p.y ?? 0);
  const k = p.scale ?? 1;
  if (p.to) {
    // Hung between two things: as long as the way is.
    const [x1, z1] = p.to;
    const dx = x1 - p.x;
    const dz = z1 - p.z;
    const dy = p.on === "hung" ? s.groundAt(x1, z1) - ground : 0;
    const e = new THREE.Euler(0, Math.atan2(-dz, dx), Math.atan2(dy, Math.hypot(dx, dz)), "YZX");
    return out.compose(new THREE.Vector3(p.x, y, p.z), new THREE.Quaternion().setFromEuler(e), new THREE.Vector3(Math.hypot(dx, dy, dz) / 6, k, k));
  }
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(-(p.tilt ?? 0), p.yaw, 0, "YXZ"));
  if (p.on === "ground" && p.node === "canoe") {
    // Pulled up on the sand it lies as the sand does.
    const e = 1.5;
    const up = new THREE.Vector3(s.groundAt(p.x - e, p.z) - s.groundAt(p.x + e, p.z), 2 * e, s.groundAt(p.x, p.z - e) - s.groundAt(p.x, p.z + e)).normalize();
    q.premultiply(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), up));
  }
  return out.compose(new THREE.Vector3(p.x, y, p.z), q, new THREE.Vector3(k, k, k));
}

/** How high the water over (x, z) is. It is carried sideways too: look once where it is, then where what is here came from. */
function levelOf(sea: Sea): (x: number, z: number, t: number) => number {
  const water = makeWater();
  return (x, z, t) => {
    const a = sea.at(x, z, t, water);
    return sea.at(2 * x - a.x, 2 * z - a.z, t, water).y;
  };
}

export const createBuildings = (world: World, places: THREE.Object3D, quality: QualityTier): Buildings => atOnce(buildingsWork(world, places, quality));

function* buildingsWork(world: World, places: THREE.Object3D, quality: QualityTier): Work<Buildings> {
  const survey = surveyOf(world);
  const sea = createSea(world);
  const r = dice(61);
  const group = new THREE.Group();
  group.name = "buildings";

  // ---------------- the moulds that are needed, and in the file
  const wanted = new Set(BUILDINGS.map((p) => p.node));
  const moulds = new Map<string, Mould[]>();
  const models: { o: THREE.Object3D; node: string; lod: number }[] = [];
  places.traverse((o) => {
    const m = /^(.+?)_lod(\d)$/.exec(o.name);
    if (m && wanted.has(m[1])) models.push({ o, node: m[1], lod: Number(m[2]) });
  });
  for (const { o, node, lod } of models) {
    const all = moulds.get(node) ?? [];
    if (all[lod]) continue;
    const made = mouldOf(o, r);
    if (made) all[lod] = made;
    moulds.set(node, all);
    yield;
  }
  // Thinning a model out can leave a corner far from home: nothing in the coarse one may reach outside the fine one.
  for (const all of moulds.values()) {
    const [fine, coarse] = all;
    if (!fine || !coarse) continue;
    for (let c = 0; c < 3; c++) {
      let lo = 1e9;
      let hi = -1e9;
      for (let i = c; i < fine.position.length; i += 3) {
        lo = Math.min(lo, fine.position[i]);
        hi = Math.max(hi, fine.position[i]);
      }
      for (let i = c; i < coarse.position.length; i += 3) coarse.position[i] = Math.min(hi + 0.2, Math.max(lo - 0.2, coarse.position[i]));
    }
  }
  const mouldFor = (node: string, lod: number): Mould | undefined => {
    const all = moulds.get(node);
    return all?.[lod] ?? all?.[0] ?? all?.[1];
  };

  const uniforms = {
    ...SHADE,
    ...WIND,
    uBedTile: SEABED_UNIFORMS.uBedTile,
    uEye: { value: new THREE.Vector3() },
    uLamps: { value: 0 },
    uTowards: { value: new THREE.Vector3(1, 0, 0) },
    uFrom: { value: new THREE.Vector3(0, -99, 0) },
  };
  const material = new THREE.MeshLambertMaterial({ side: THREE.DoubleSide });
  material.name = "buildings";
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", `#include <common>\n${HOUSE_VERT.head}`)
      .replace("#include <beginnormal_vertex>", HOUSE_VERT.normal)
      .replace("#include <begin_vertex>", HOUSE_VERT.place);
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\n${HOUSE_PARS}`)
      .replace("#include <color_fragment>", HOUSE_COLOUR)
      // The normals in the file are right for both sides of a leaf or a sail: no flipping.
      .replace("#include <normal_fragment_begin>", NORMAL)
      .replace("#include <aomap_fragment>", HOUSE_LIGHT);
  };
  material.customProgramCacheKey = () => "dyning-buildings";
  dress(material);

  const drawn = (g: THREE.InstancedBufferGeometry, count: number, name: string): Drawn => {
    const at = new THREE.InstancedBufferAttribute(new Float32Array(count * 4), 4);
    const turn = new THREE.InstancedBufferAttribute(new Float32Array(count * 4), 4);
    for (let i = 0; i < count; i++) turn.setW(i, 1);
    at.setUsage(THREE.DynamicDrawUsage);
    turn.setUsage(THREE.DynamicDrawUsage);
    g.setAttribute("aAt", at);
    g.setAttribute("aTurn", turn);
    g.instanceCount = count;
    const mesh = new THREE.Mesh(g, material);
    mesh.name = name;
    mesh.frustumCulled = false;
    mesh.matrixAutoUpdate = false;
    mesh.visible = false;
    group.add(mesh);
    return { mesh, at, turn, tris: g.index!.count / 3 };
  };

  // ---------------- what stands: by squares
  const chunks: Chunk[] = [];
  const lamps: { at: THREE.Vector3; size: number }[] = [];
  const squares = new Map<string, Put[]>();
  for (const p of BUILDINGS) {
    if (p.on === "afloat" || !moulds.has(p.node)) continue;
    const key = `${Math.floor(p.x / SQUARE)},${Math.floor(p.z / SQUARE)}`;
    const had = squares.get(key);
    if (had) had.push(p);
    else squares.set(key, [p]);
  }
  const lampsOf = (p: Put, m: THREE.Matrix4) => (mouldFor(p.node, 0)?.lamps ?? []).map((l) => l.clone().applyMatrix4(m));
  for (const [key, puts] of squares) {
    const mine = puts.map((p) => ({ p, at: placed(p, survey, new THREE.Matrix4()) }));
    const lit = mine.flatMap(({ p, at }) => {
      const all = lampsOf(p, at);
      for (const l of all) lamps.push({ at: l, size: p.node === "lighthouse" && l.y - at.elements[13] > 9 ? -5 : 1.5 });
      return all;
    });
    const geos: THREE.InstancedBufferGeometry[] = [];
    for (const lod of [0, 1]) {
      geos.push(cast(mine.flatMap(({ p, at }) => {
        const mould = mouldFor(p.node, lod);
        return mould ? [{ mould, at }] : [];
      }), lit));
      yield;
    }
    const ball = geos[0].boundingSphere!.clone();
    chunks.push({ ball, lods: geos.map((g, i) => drawn(g, 1, `buildings:${key}_lod${i}`)), afloat: [] });
  }
  for (const l of lamps) if (l.size < 0) uniforms.uFrom.value.copy(l.at);

  // ---------------- what floats: one by one, or five buoys would be drawn when one is in view
  const still = new THREE.Matrix4();
  for (const p of BUILDINGS) {
    if (p.on !== "afloat" || !moulds.has(p.node)) continue;
    yield;
    const lit = lampsOf(p, still);
    const geos = [0, 1].map((lod) => cast([{ mould: mouldFor(p.node, lod)!, at: still }], lit));
    const ball = geos[0].boundingSphere!.clone();
    ball.center.set(p.x, 0.8, p.z);
    const turn = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), p.yaw);
    chunks.push({ ball, lods: geos.map((g, i) => drawn(g, 1, `buildings:${p.node}_lod${i}`)), afloat: [{ put: p, x: p.x, y: 0, z: p.z, turn, awake: false }] });
  }

  // ---------------- lamps
  const afloatLamps: { of: Afloat; from: THREE.Vector3; i: number }[] = [];
  for (const c of chunks)
    for (const a of c.afloat)
      for (const l of mouldFor(a.put.node, 0)?.lamps ?? []) {
        afloatLamps.push({ of: a, from: l, i: lamps.length });
        lamps.push({ at: l.clone().applyQuaternion(a.turn).add(new THREE.Vector3(a.x, 0, a.z)), size: 1.3 });
      }
  const glowAt = new THREE.InstancedBufferAttribute(new Float32Array(Math.max(1, lamps.length) * 4), 4).setUsage(THREE.DynamicDrawUsage);
  lamps.forEach((l, i) => glowAt.setXYZW(i, l.at.x, l.at.y, l.at.z, l.size));
  const sprite = new THREE.InstancedBufferGeometry();
  sprite.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2));
  sprite.setIndex([0, 1, 2, 0, 2, 3]);
  sprite.setAttribute("aLamp", glowAt);
  sprite.instanceCount = lamps.length;
  const light = { uCam: air.uCam, uLamps: uniforms.uLamps, uTowards: uniforms.uTowards, uFrom: uniforms.uFrom };
  const shine = (vertexShader: string, fragmentShader: string) =>
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader, fragmentShader, uniforms: light, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    });
  const glow = new THREE.Mesh(sprite, shine(GLOW_VERT, GLOW_FRAG));
  const beamGeo = new THREE.BufferGeometry();
  {
    // Two of them, back to back.
    const p: number[] = [];
    const ix: number[] = [];
    for (const side of [1, -1])
      for (let i = 0; i < 9; i++) {
        const u = (i / 8) ** 1.6;
        p.push(u, -1, side, u, 0, side, u, 1, side);
        if (i === 8) continue;
        const o = p.length / 3 - 3;
        for (const [a, b] of [[0, 1], [1, 2]]) ix.push(o + a, o + b, o + a + 3, o + b, o + b + 3, o + a + 3);
      }
    beamGeo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(p), 3));
    beamGeo.setIndex(ix);
  }
  const beam = new THREE.Mesh(beamGeo, shine(BEAM_VERT, BEAM_FRAG));
  for (const [m, name] of [[glow, "glow"], [beam, "beam"]] as const) {
    m.name = `buildings:${name}`;
    // Their corners are no places in the world: say where they are, or three works it out and gets nonsense.
    m.geometry.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 2000);
    m.frustumCulled = false;
    m.renderOrder = 4;
    m.visible = false;
    group.add(m);
  }

  // ---------------- each frame
  let tier = TIERS[quality];
  const stats = { triangles: 0, calls: 0 };
  const frustum = new THREE.Frustum();
  const both = new THREE.Matrix4();
  const up = new THREE.Vector3();
  const want = new THREE.Quaternion();
  const lean = new THREE.Quaternion();
  const north = new THREE.Vector3(0, 1, 0);
  const v = new THREE.Vector3();
  const levelAt = levelOf(sea);
  /** Is there a hill in the way? */
  const behindHill = (eye: THREE.Vector3, c: THREE.Sphere): boolean => {
    const d = c.center.distanceTo(eye);
    if (d < c.radius + 160) return false;
    for (let t = 0.05; t < 1 - (c.radius + 20) / d; t += 14 / d) {
      const y = survey.heightAt(eye.x + (c.center.x - eye.x) * t, eye.z + (c.center.z - eye.z) * t);
      if (y > eye.y + (c.center.y + c.radius * 0.6 + 4 - eye.y) * t + 6) return true;
    }
    return false;
  };
  const bob = (a: Afloat, time: number, dt: number) => {
    const [long, wide, quick] = HULLS[a.put.node] ?? [1, 1, 6];
    // Moored: it swings a little on its rope.
    const yaw = a.put.yaw + 0.10 * Math.sin(time * 0.21 + a.put.x) + 0.05 * Math.sin(time * 0.53 + a.put.z);
    const fx = Math.sin(yaw);
    const fz = Math.cos(yaw);
    const bow = levelAt(a.x + fx * long, a.z + fz * long, time);
    const stern = levelAt(a.x - fx * long, a.z - fz * long, time);
    const port = levelAt(a.x + fz * wide, a.z - fx * wide, time);
    const starboard = levelAt(a.x - fz * wide, a.z + fx * wide, time);
    const pitch = Math.max(-0.7, Math.min(0.7, (bow - stern) / (2 * long)));
    const roll = Math.max(-0.7, Math.min(0.7, (port - starboard) / (2 * wide)));
    up.set(-fx * pitch - fz * roll, 1, -fz * pitch + fx * roll).normalize();
    want.setFromUnitVectors(north, up).multiply(lean.setFromAxisAngle(north, yaw));
    const y = (bow + stern + port + starboard) / 4;
    if (!a.awake) {
      a.y = y;
      a.turn.copy(want);
      a.awake = true;
      return;
    }
    // A hull is heavy: it comes after.
    const k = 1 - Math.exp(-dt * quick);
    a.y += (y - a.y) * Math.min(1, k * 2);
    a.turn.slerp(want, k);
  };

  return {
    group,
    stats,
    update(camera, l, time, dt) {
      const eye = camera.position;
      uniforms.uEye.value.copy(eye);
      // Lit while there is still some light to be lit in.
      const on = ramp(0.12, -0.03, l.sunDir[1]);
      uniforms.uLamps.value = on;
      const a = time * 0.62;
      uniforms.uTowards.value.set(Math.cos(a), -0.012, Math.sin(a)).normalize();
      both.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(both);
      const zoom = Math.min(2.2, Math.max(0.6, 0.62 / Math.tan((camera.fov * Math.PI) / 360)));

      stats.triangles = stats.calls = 0;
      let moved = false;
      for (const c of chunks) {
        const d = Math.max(0, c.ball.center.distanceTo(eye) - c.ball.radius) / zoom;
        const f = c.afloat[0];
        if (f) {
          if (d < tier.floats) {
            bob(f, time, dt);
            moved = true;
          } else f.awake = false;
          c.ball.center.y = f.y + 0.8;
        }
        const seen = d < tier.end * c.ball.radius && frustum.intersectsSphere(c.ball) && !behindHill(eye, c.ball);
        // Little things have little to show: they change over sooner.
        const near = tier.near * Math.min(1, 0.35 + c.ball.radius / 26);
        const t = ramp(near * 0.92, near, d);
        c.lods.forEach((q, i) => {
          const here = seen && (i === 0 ? t < 1 : t > 0);
          q.mesh.visible = here;
          if (!here) return;
          stats.triangles += q.tris;
          stats.calls++;
          q.at.setXYZW(0, f ? f.x : 0, f ? f.y : 0, f ? f.z : 0, i === 0 ? -t : t);
          q.at.needsUpdate = true;
          if (f) {
            q.turn.setXYZW(0, f.turn.x, f.turn.y, f.turn.z, f.turn.w);
            q.turn.needsUpdate = true;
          }
        });
      }
      glow.visible = beam.visible = on > 0 && lamps.length > 0;
      if (on > 0) {
        stats.calls += 2;
        if (moved) {
          for (const q of afloatLamps) {
            v.copy(q.from).applyQuaternion(q.of.turn);
            glowAt.setXYZ(q.i, q.of.x + v.x, q.of.y + v.y, q.of.z + v.z);
          }
          glowAt.needsUpdate = true;
        }
      }
    },
    setQuality(q) {
      tier = TIERS[q];
    },
    dispose() {
      for (const c of chunks) for (const q of c.lods) q.mesh.geometry.dispose();
      for (const m of [glow, beam]) {
        m.geometry.dispose();
        m.material.dispose();
      }
      material.dispose();
      group.clear();
    },
  };
}

// ---------------------------------------------------------------- the shower

const FALL_VERT = /* glsl */ `
precision highp float;
in vec3 position; in vec3 normal; in vec4 aFlow;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix;
out vec4 vFlow; out vec3 vP; out vec3 vNo;
void main() { vFlow = aFlow; vP = position; vNo = normal; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }
`;
const WHITE_GLSL = /* glsl */ `
precision highp float;
uniform sampler2D uBedTile;
${AIR_GLSL}
${SHADE_GLSL}
// Broken water has no colour but the light's.
vec3 white(vec3 N, vec3 P, float thick) {
  return vec3(0.84, 0.91, 0.94) * (dySky(N, 1.0) * (0.72 + 0.4 * thick) + uSun * dyShade(P.xz) * (0.26 + 0.42 * max(dot(N, uSunDir), 0.0)) * (0.6 + 0.6 * thick));
}
`;
const FALL_FRAG = /* glsl */ `
${WHITE_GLSL}
in vec4 vFlow; in vec3 vP; in vec3 vNo; out vec4 outColor;
void main() {
  // Along the water it is told how long ago each drop left the top, so it gathers speed by itself and pulls out into threads.
  float u = vFlow.x; float t = vFlow.y - uTime; float k = vFlow.z;
  float a = texture(uBedTile, vec2(u * 0.10 + k, t * 0.17)).b - 0.5;
  float b = texture(uBedTile, vec2(u * 0.34 + k * 1.7, t * 0.36)).b - 0.5;
  float c = texture(uBedTile, vec2(u * 0.95 + k * 2.3, t * 0.85)).b - 0.5;
  float d = 0.95 - u * u * (1.0 + a) + a * 1.3 + b * 1.15 + c * 0.5;
  float alpha = smoothstep(0.30, 0.85, d) * vFlow.w;
  if (alpha < 0.01) discard;
  vec3 col = white(normalize(vNo + vec3(b, c * 0.5, a)), vP, clamp(0.5 + b * 1.5 + c, 0.0, 1.0));
  // Where it is thin one sees the wet rock through it.
  col *= mix(vec3(0.62, 0.78, 0.80), vec3(1.0), smoothstep(0.45, 1.05, d));
  outColor = vec4(dyAir(col, vP) * alpha, alpha);
}
`;
const MIST_VERT = /* glsl */ `
precision highp float;
in vec2 position; in vec4 aPuff;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform float uTime; uniform vec3 uFoot;
out vec2 vAt; out vec3 vP; out vec2 vHow;
void main() {
  // A puff rises, spreads and is gone, and begins again.
  float p = fract(uTime * (0.10 + 0.05 * aPuff.y) + aPuff.x);
  vec3 at = uFoot + vec3(cos(aPuff.z), 0.0, sin(aPuff.z)) * aPuff.w * (0.7 + 1.5 * p) + vec3(-1.6 * p, 0.8 + 5.2 * p * (0.6 + aPuff.y), -2.4 * p);
  vec4 v = viewMatrix * vec4(at, 1.0); v.xy += position * mix(1.9, 6.4, sqrt(p));
  vAt = position; vP = at; vHow = vec2(sin(3.1416 * sqrt(p)) * 0.34, aPuff.x);
  gl_Position = projectionMatrix * v;
}
`;
const MIST_FRAG = /* glsl */ `
${WHITE_GLSL}
in vec2 vAt; in vec3 vP; in vec2 vHow; out vec4 outColor;
void main() {
  float r = dot(vAt, vAt); if (r > 1.0) discard;
  float n = texture(uBedTile, vAt * 0.085 + vHow.y * 3.7 + vec2(0.0, -0.035 * uTime)).b;
  float alpha = (1.0 - r) * (1.0 - r) * smoothstep(0.22, 0.75, n + 0.25 * (1.0 - r)) * vHow.x;
  outColor = vec4(dyAir(white(vec3(0.0, 1.0, 0.0), vP, 0.6), vP) * alpha, alpha);
}
`;
const SUDS_FRAG = /* glsl */ `
${WHITE_GLSL}
in vec4 vFlow; in vec3 vP; in vec3 vNo; out vec4 outColor;
void main() {
  // Where it lands the sea is white, and the white drifts off in rings.
  float r = length(vFlow.xy); if (r > 1.0) discard;
  float a = texture(uBedTile, vP.xz * 0.045 + vFlow.xy * -0.06 * fract(uTime * 0.2)).b; float b = texture(uBedTile, vP.zx * 0.16 + uTime * vec2(0.013, -0.017)).b;
  float ring = 0.5 + 0.5 * sin(r * 26.0 - uTime * 4.2 + a * 9.0);
  float alpha = smoothstep(0.34, 0.80, 1.25 - r * 1.5 + (a - 0.5) * 0.9 + (b - 0.5) * 1.1 + (ring - 0.6) * 0.45 * smoothstep(0.15, 0.5, r)) * smoothstep(1.0, 0.75, r) * 0.9;
  if (alpha < 0.01) discard;
  outColor = vec4(dyAir(white(vec3(0.0, 1.0, 0.0), vP, b), vP) * alpha, alpha);
}
`;

/** The stream down the mountain, the fall into the cove, the mist where it lands and the white water round that. */
function createShower(world: World) {
  const s = surveyOf(world);
  const level = levelOf(createSea(world));
  const group = new THREE.Group();
  group.name = "shower";
  const foot = new THREE.Vector3(FALL.x, 0, FALL.z - FALL.leap);
  const uniforms = { ...air, ...SHADE, uBedTile: SEABED_UNIFORMS.uBedTile, uFoot: { value: foot } };
  const cloth = (vertexShader: string, fragmentShader: string) =>
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader, fragmentShader, uniforms, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    });

  // ---------------- one sheet after another: where its middle runs, how wide, when it gets there
  type Bit = { x: number; y: number; z: number; t: number; wide: number; thick: number };
  const p: number[] = [];
  const nor: number[] = [];
  const flow: number[] = [];
  const ix: number[] = [];
  const ACROSS = [-1, -0.5, 0, 0.5, 1];
  const sheet = (way: readonly Bit[], seed: number, up: number) => {
    const first = p.length / 3;
    way.forEach((b, i) => {
      const a = way[Math.max(0, i - 1)];
      const c = way[Math.min(way.length - 1, i + 1)];
      const dx = c.x - a.x;
      const dz = c.z - a.z;
      const flat = Math.hypot(dx, dz) || 1;
      const dy = c.y - a.y;
      const l = Math.hypot(flat, dy);
      // Aside is level; what is left is out of the hill.
      const [ax, az] = [-dz / flat, dx / flat];
      const [nx, ny, nz] = [(-dy * dx) / flat / l, flat / l, (-dy * dz) / flat / l];
      for (const u of ACROSS) {
        const lift = up * (1 - 0.7 * u * u);
        p.push(b.x + ax * u * b.wide + nx * lift, b.y + ny * lift, b.z + az * u * b.wide + nz * lift);
        nor.push(nx + ax * u * 0.7, ny, nz + az * u * 0.7);
        flow.push(u, b.t, seed, b.thick);
      }
      if (i === way.length - 1) return;
      for (let k = 0; k < ACROSS.length - 1; k++) {
        const o = first + i * ACROSS.length + k;
        ix.push(o, o + ACROSS.length, o + 1, o + 1, o + ACROSS.length, o + ACROSS.length + 1);
      }
    });
  };
  const cut = (): THREE.BufferGeometry => {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(p), 3));
    g.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(nor), 3));
    g.setAttribute("aFlow", new THREE.BufferAttribute(new Float32Array(flow), 4));
    g.setIndex(ix.slice());
    g.computeBoundingSphere();
    p.length = nor.length = flow.length = ix.length = 0;
    return g;
  };

  const { stream } = s;
  const n = stream.length / 3;
  let t = 0;
  if (n > 2) {
    const way = Array.from({ length: n }, (_, i): Bit => {
      const [x, y, z] = [stream[i * 3], stream[i * 3 + 1], stream[i * 3 + 2]];
      if (i) t += Math.hypot(x - stream[i * 3 - 3], y - stream[i * 3 - 2], z - stream[i * 3 - 1]) / 11;
      const down = i / (n - 1);
      return { x: x + 0.5 * noise(i * 0.31, 4.4), y, z, t, wide: (1.3 + 2.1 * ramp(0, 0.7, down)) * (1 + 0.45 * noise(i * 0.42, 1.5)), thick: ramp(0, 0.06, down) * ramp(1, 0.94, down) };
    });
    sheet(way, 0.13, 1.1);
    sheet(way.map((b, i) => ({ ...b, x: b.x + 1.1 * noise(i * 0.2, 9.5), wide: b.wide * 0.6, thick: b.thick * 0.8 })), 0.61, 1.7);
  }
  const thread = new THREE.Mesh(cut(), cloth(FALL_VERT, FALL_FRAG));

  const last = Math.sqrt((2 * FALL.lip) / 9.8);
  for (const [seed, out, wide, thick, lift] of [[0.27, 0.9, 1, 1, 0], [0.71, 1.03, 0.72, 0.9, 0.25], [0.45, 1.16, 0.4, 0.75, 0.4]] as const) {
    const way: Bit[] = [];
    // A few metres of stream first, and then nothing under it.
    for (let i = 0; i < 4; i++) way.push({ x: FALL.x, y: FALL.lip + 0.3 * (1 - i / 4), z: FALL.z + 5 * (1 - i / 4), t: -1.2 * (1 - i / 4), wide: FALL.wide * 0.42 * wide, thick: thick * ramp(0, 2, i) });
    for (let i = 0; i <= 18; i++) {
      const q = (i / 18) * last * 1.02;
      way.push({ x: FALL.x, y: FALL.lip - 4.9 * q * q, z: FALL.z - FALL.leap * out * (q / last), t: q, wide: FALL.wide * 0.5 * wide * (0.84 + 0.42 * (q / last)), thick });
    }
    sheet(way, seed, lift);
  }
  const fall = new THREE.Mesh(cut(), cloth(FALL_VERT, FALL_FRAG));

  // ---------------- suds, on the water as it is this moment
  const SIDE = 9;
  const REACH = 8.5;
  for (let j = 0; j < SIDE; j++)
    for (let i = 0; i < SIDE; i++) {
      const u = (2 * i) / (SIDE - 1) - 1;
      const v = (2 * j) / (SIDE - 1) - 1;
      p.push(foot.x + u * REACH, 0.08, foot.z - 0.8 + v * REACH);
      nor.push(0, 1, 0);
      flow.push(u, v, 0, 1);
      if (i === SIDE - 1 || j === SIDE - 1) continue;
      const o = j * SIDE + i;
      ix.push(o, o + SIDE, o + 1, o + 1, o + SIDE, o + SIDE + 1);
    }
  const suds = new THREE.Mesh(cut(), cloth(FALL_VERT, SUDS_FRAG));
  const lie = suds.geometry.getAttribute("position") as THREE.BufferAttribute;
  lie.setUsage(THREE.DynamicDrawUsage);

  // ---------------- mist
  const PUFFS = 14;
  const r = dice(83);
  const puffs = new THREE.InstancedBufferGeometry();
  puffs.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2));
  puffs.setIndex([0, 1, 2, 0, 2, 3]);
  puffs.setAttribute("aPuff", new THREE.InstancedBufferAttribute(Float32Array.from({ length: PUFFS * 4 }, (_, i) => (i % 4 === 0 ? (i / 4 + 0.6 * r()) / PUFFS : i % 4 === 1 ? r() : i % 4 === 2 ? r() * 6.2832 : 0.4 + 2.4 * r())), 4));
  puffs.instanceCount = PUFFS;
  puffs.boundingSphere = new THREE.Sphere(foot.clone().setY(4), 12);
  const mist = new THREE.Mesh(puffs, cloth(MIST_VERT, MIST_FRAG));

  const parts = [thread, fall, suds, mist];
  parts.forEach((m, i) => {
    m.name = `shower:${["thread", "fall", "suds", "mist"][i]}`;
    m.renderOrder = 2 + i * 0.1;
    m.frustumCulled = false;
    m.matrixAutoUpdate = false;
    group.add(m);
  });
  const frustum = new THREE.Frustum();
  const both = new THREE.Matrix4();

  return {
    group,
    update(camera: THREE.PerspectiveCamera, time: number) {
      const eye = camera.position;
      const d = eye.distanceTo(foot);
      both.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse);
      frustum.setFromProjectionMatrix(both);
      // The mountain has it on its far side: from the south there is nothing to draw.
      const side = eye.z < FALL.top.z + 60;
      thread.visible = side && d < 2000 && frustum.intersectsSphere(thread.geometry.boundingSphere!);
      const near = side && frustum.intersectsSphere(puffs.boundingSphere!);
      fall.visible = near && d < 1400;
      mist.visible = near && d < 700;
      suds.visible = near && d < 420;
      if (suds.visible && d < 240) {
        for (let i = 0; i < lie.count; i++) lie.setY(i, level(lie.getX(i), lie.getZ(i), time) + 0.07);
        lie.needsUpdate = true;
      }
    },
    dispose() {
      for (const m of parts) {
        m.geometry.dispose();
        m.material.dispose();
      }
      group.clear();
    },
  };
}
