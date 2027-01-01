/**
 * The nine boards, as things to look at: under his feet, under his arm, dug
 * into the sand, thirty of them in a shop.
 *
 * A file for each, public/dyning/board-ID.v1.glb (made by
 * scripts/dyning/blender/boards.py): a near mesh and a far one, and two
 * pictures: what colour it is, and what it is like to the touch (red how high
 * it stands, green how rough, blue how much of it is metal). All nine share
 * one program; each is one draw call.
 *
 * Nobody waits at the door for nine boards when he has one. The one he has
 * comes first, the others when there is time (`add`), and whoever asks for one
 * that is still on its way gets it all the same: it is put in his hands when it
 * comes.
 *
 * Origin and axes are those of the old board in surfer.v1.glb: +z the nose, y
 * up, zero on the bottom between his feet. What differs in size is in
 * content/boards.ts.
 *
 * The materials wear the game's air already (light.ts, `dress`). Do not dress
 * them again: `material.userData.dressed` says so.
 */
import * as THREE from "three";
import type { GLTF } from "three/examples/jsm/loaders/GLTFLoader.js";
import { BOARDS, boardOf } from "../content/boards";
import type { BoardId, Frame, V3 } from "../types";
import { lampSet, NEAREST, underLamps, type LampSet } from "./lamps";
import { AIR_GLSL, air, dress } from "./light";

/**
 * How wet it is. "dry" and "wet" never change; every board that is "his"
 * follows `wet(k)`: he comes out of the sea with one board, not with three.
 */
export type Wetness = "dry" | "his" | "wet";

export type MakeBoard = {
  wet?: Wetness;
  /** Only the near mesh: for the one that is always close by. Else it changes to the plain one with the distance by itself. */
  near?: boolean;
  /** Where it changes, m. */
  at?: number;
  /** The lamps it stands under, for one that stays in its place: he may be far away and look at it. Else those nearest to him. */
  lamps?: LampSet;
};

/** What a file has in it, as the loader hands it over. */
type Model = Pick<GLTF, "scene">;

export type Boards = {
  /** Another file has come. Everything of this kind that has been made already is filled with it there and then (its shadow too: whoever keeps pictures of shadows takes them again). */
  add(id: BoardId, gltf: Model): void;
  /** Whether this one has come. */
  has(id: BoardId): boolean;
  /** One more of this kind. Cheap: thirty of them share all they have. Before its file has come there is nothing to see of it. */
  make(id: BoardId, how?: MakeBoard): THREE.Object3D;
  /** Its paint: a sheet with the deck, the bottom and the fins side by side. A grey dot until it has come. */
  print(id: BoardId): THREE.Texture;
  /** The height of whatever is on top of it, deck or grip, at (x, z). Until it has come: about. */
  deck(id: BoardId): (x: number, z: number) => number;
  /** Half its width at z. Until it has come: about. */
  half(id: BoardId): (z: number) => number;
  /** Once a frame: how wet his own boards are, 0..1; and 1 with land round him, 0 with the sea, for the light that comes back from below. */
  wet(k: number, dt?: number, land?: number): void;
  dispose(): void;
};

// ---------------------------------------------------------------- the look --

const PARS = /* glsl */ `
#include <lights_physical_pars_fragment>
uniform float uWet;
uniform float uLand;
uniform float uShow;
varying vec3 vShow;
// The net of light that ripples overhead draw on whatever is under them: 1 on the mean.
float dyRipples(vec3 w, vec3 to, float t) {
  vec2 q = (w.xz - to.xz / max(to.y, 0.3) * w.y) * 2.3;
  q += 0.6 * vec2(sin(q.y * 1.3 + t * 1.3), cos(q.x * 1.1 - t * 1.1));
  q += 0.3 * vec2(cos(q.y * 2.6 - t * 1.7), sin(q.x * 2.3 + t * 1.5));
  float a = 1.0 - abs(sin(q.x) * cos(q.y * 0.9));
  return 0.55 + 1.7 * a * a * a;
}
`;

/** Water on it: what is matt drinks it and goes dark, what is glossy carries it in drops. */
const WET = /* glsl */ `
#include <metalnessmap_fragment>
// Leaf under glass is never all mirror: a third of it is simply the colour of gold.
metalnessFactor *= 0.66;
float dyResin = 1.0 - smoothstep(0.40, 0.62, roughnessFactor);
#ifdef DY_AIR
if (uWet > 0.0) {
  diffuseColor.rgb *= 1.0 - 0.30 * uWet * (1.0 - dyResin);
  roughnessFactor = mix(roughnessFactor, min(roughnessFactor, 0.30), uWet * 0.8);
  // Drops: one in most cells of a grid, each its own size, and they stand still: a board is a slippery place, but they hold on.
  // Only where one of them is some pixels wide: smaller, they would be pepper.
  vec2 q = vMapUv * vec2(textureSize(map, 0)) / 7.0;
  vec2 fine = fwidth(q);
  float near = uWet * (1.0 - smoothstep(0.09, 0.17, max(fine.x, fine.y)));
  vec3 px = dFdx(vViewPosition), py = dFdy(vViewPosition);
  vec2 ux = dFdx(vMapUv), uy = dFdy(vMapUv);
  if (near > 0.0) {
    vec2 cell = floor(q);
    vec3 own = fract(sin(vec3(dot(cell, vec2(127.1, 311.7)), dot(cell, vec2(269.5, 183.3)), dot(cell, vec2(419.2, 371.9)))) * 43758.5453);
    float r = 0.12 + 0.30 * own.z * own.z;
    vec2 d = q - cell - 0.5 - (own.xy - 0.5) * (0.9 - 2.0 * r);
    float in_ = 1.0 - smoothstep(0.75, 1.0, length(d) / r);
    in_ *= step(0.35, fract(own.z * 7.31)) * near * dyResin;
    float det = ux.x * uy.y - ux.y * uy.x;
    vec3 along = (px * uy.y - py * ux.y) * sign(det), down = (py * ux.x - px * uy.x) * sign(det);
    normal = normalize(normal - in_ * 0.5 * (d.x * normalize(along + 1e-9) + d.y * normalize(down + 1e-9)) / r);
    roughnessFactor = mix(roughnessFactor, 0.05, in_);
    diffuseColor.rgb *= 1.0 - 0.12 * in_;
  }
}
#endif
`;

/** Resin over paint: a board is the glossiest thing on the sea. The grip and the wax are not; and gold is gold because of what it mirrors. */
const LIT = /* glsl */ `
#include <lights_fragment_end>
#ifdef DY_AIR
{
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 flat_ = inverseTransformDirection(nonPerturbedNormal, viewMatrix);
  vec3 v = normalize(uCam - vDyWorld);
  float gloss = 1.0 - smoothstep(0.22, 0.6, roughnessFactor);
  float film = 0.04 + 0.86 * pow(1.0 - saturate(dot(n, v)), 5.0);
  float air_ = 1.0 - uUnder;
  // The sum of the sky has the sea under it. Ashore it is sand and walls that send the sun back, warm, and what keeps the sun away
  // keeps some of the sky away as well: as with him who carries it (dyAbove and dyGround in skin.ts).
  float above = 1.0;
  vec3 back = vec3(0.0);
  if (uLand > 0.0) {
    float past = 1.0;
    #ifdef DY_CAST
    past = dyCastStill(vDyWorld + uSunDir * 0.08, uSunDir);
    #endif
    above = mix(1.0, mix(0.62, 1.0, past), uLand * (1.0 - uNight));
    back = uLand * uSun * (max(uSunDir.y, 0.0) * 0.80 + 0.09) * vec3(0.360, 0.290, 0.200) * (0.62 - 0.38 * n.y) * (0.25 + 0.75 * above);
  }
  // What the lamps give is in that sum as well, and none of it is taken away.
  reflectedLight.indirectDiffuse = (reflectedLight.indirectDiffuse + 0.6 * material.diffuseColor * (dySky(n, 1.0) - dyDome(n))) * above + material.diffuseColor * back;
  reflectedLight.indirectSpecular += dySky(reflect(-v, n), 0.10 + 0.5 * (1.0 - gloss)) * film * (0.35 + 0.65 * gloss) * air_;
  if (metalnessFactor > 0.01) {
    // Gold in blue light looks like brass in a cellar. It is allowed to remember the sun.
    vec3 s = dySky(reflect(-v, n), 0.22 + 0.5 * roughnessFactor);
    s = mix(s, vec3(1.30, 1.02, 0.70) * dot(s, vec3(0.32, 0.48, 0.20)), 0.8);
    reflectedLight.indirectSpecular += s * diffuseColor.rgb * metalnessFactor * mix(0.75, 1.15, air_);
    #if NUM_DIR_LIGHTS > 0
    // The glass on top has a sun of its own, small and white.
    vec3 h = normalize(uSunDir + v);
    float c = saturate(dot(flat_, h));
    reflectedLight.directSpecular += directLight.color * 0.35 * pow(c, 700.0) * step(0.0, dot(flat_, uSunDir)) * metalnessFactor * air_;
    #endif
  }
  reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
  if (uShow > 0.0) {
    // A lamp of its own, over its nose and a little in front: gold in a shop is only as good as what it has to mirror.
    vec3 to = vShow - vDyWorld;
    float far2 = dot(to, to);
    vec3 l = to / sqrt(far2 + 1e-6);
    vec3 lamp = vec3(1.0, 0.84, 0.55) * uShow / (0.35 + far2);
    float face = saturate(dot(n, l));
    float shine = saturate(dot(n, normalize(l + v)));
    reflectedLight.directDiffuse += material.diffuseColor * lamp * face;
    reflectedLight.directSpecular += lamp * face * (diffuseColor.rgb * metalnessFactor * (0.9 * pow(shine, 7.0) + 2.4 * pow(shine, 46.0)) + 1.6 * gloss * pow(saturate(dot(flat_, normalize(l + v))), 500.0));
  }
}
#endif
`;

/** Where that lamp hangs, seen from the board: over the deck, beyond the nose. */
const LAMP = "vec4(0.0, 0.62, 1.12, 1.0)";

function varnish(name: string, map: THREE.Texture, touch: THREE.Texture, wet: THREE.IUniform<number>, land: THREE.IUniform<number>, show: number, lamps: LampSet): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({ map, roughnessMap: touch, metalnessMap: touch, bumpMap: touch, bumpScale: 0.0024, roughness: 1, metalness: 1 });
  m.name = name;
  m.onBeforeCompile = (s) => {
    s.uniforms.uWet = wet;
    s.uniforms.uLand = land;
    s.uniforms.uShow = { value: show };
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vShow;").replace("#include <project_vertex>", `#include <project_vertex>\nvShow = (modelMatrix * ${LAMP}).xyz;`);
    s.fragmentShader = s.fragmentShader
      .replace("#include <lights_physical_pars_fragment>", PARS)
      .replace("#include <metalnessmap_fragment>", "")
      .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${WET.replace("#include <metalnessmap_fragment>", THREE.ShaderChunk.metalnessmap_fragment)}`)
      .replace("#include <lights_fragment_end>", LIT);
  };
  m.customProgramCacheKey = () => "dyning-boards";
  underLamps(dress(m), lamps);
  m.userData.dressed = true;
  return m;
}

// ------------------------------------------------------------ what it is like --

const clamp = (x: number, a: number, b: number): number => Math.min(b, Math.max(a, x));

type Field = { deck(x: number, z: number): number; half(z: number): number };

/** The deck as a grid of heights and the outline as a row of widths, read off the mesh once. */
function measure(g: THREE.BufferGeometry): Field {
  const p = g.attributes.position;
  const ix = g.index!;
  const box = new THREE.Box3().setFromBufferAttribute(p as THREE.BufferAttribute);
  const X = box.max.x;
  const [z0, z1] = [box.min.z, box.max.z];
  const W = 41;
  const H = 161;
  const top = new Float32Array(W * H).fill(-9);
  const cx = (i: number): number => ((i / (W - 1)) * 2 - 1) * X;
  const cz = (j: number): number => z0 + (j / (H - 1)) * (z1 - z0);
  for (let t = 0; t < ix.count; t += 3) {
    const [a, b, c] = [ix.getX(t), ix.getX(t + 1), ix.getX(t + 2)];
    const [ax, ay, az] = [p.getX(a), p.getY(a), p.getZ(a)];
    const [bx, by, bz] = [p.getX(b), p.getY(b), p.getZ(b)];
    const [dx, dy, dz] = [p.getX(c), p.getY(c), p.getZ(c)];
    const area = (bx - ax) * (dz - az) - (dx - ax) * (bz - az);
    if (Math.abs(area) < 1e-12) continue;
    const i0 = Math.max(0, Math.ceil(((Math.min(ax, bx, dx) / X + 1) / 2) * (W - 1)));
    const i1 = Math.min(W - 1, Math.floor(((Math.max(ax, bx, dx) / X + 1) / 2) * (W - 1)));
    const j0 = Math.max(0, Math.ceil(((Math.min(az, bz, dz) - z0) / (z1 - z0)) * (H - 1)));
    const j1 = Math.min(H - 1, Math.floor(((Math.max(az, bz, dz) - z0) / (z1 - z0)) * (H - 1)));
    for (let j = j0; j <= j1; j++)
      for (let i = i0; i <= i1; i++) {
        const u = ((cx(i) - ax) * (dz - az) - (dx - ax) * (cz(j) - az)) / area;
        const v = ((bx - ax) * (cz(j) - az) - (cx(i) - ax) * (bz - az)) / area;
        if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
        top[j * W + i] = Math.max(top[j * W + i], ay + (by - ay) * u + (dy - ay) * v);
      }
  }
  // Off its edge, and in the cut of a tail: the nearest height there is in that row, else in the row before.
  for (let j = 0; j < H; j++) {
    const row = top.subarray(j * W, j * W + W);
    for (let i = 1; i < W; i++) if (row[i] < -8) row[i] = row[i - 1];
    for (let i = W - 2; i >= 0; i--) if (row[i] < -8) row[i] = row[i + 1];
  }
  for (let j = 1; j < H; j++) if (top[j * W] < -8) top.copyWithin(j * W, (j - 1) * W, j * W);
  for (let j = H - 2; j >= 0; j--) if (top[j * W] < -8) top.copyWithin(j * W, (j + 1) * W, (j + 2) * W);

  const N = 96;
  const wide = new Float32Array(N + 1);
  for (let i = 0; i < p.count; i++) {
    const k = Math.round(((p.getZ(i) - z0) / (z1 - z0)) * N);
    wide[k] = Math.max(wide[k], Math.abs(p.getX(i)));
  }
  let last = 0;
  for (let i = 0; i <= N; i++) {
    if (wide[i] === 0) continue;
    for (let k = last + 1; k < i; k++) wide[k] = wide[last] + ((wide[i] - wide[last]) * (k - last)) / (i - last);
    last = i;
  }
  return {
    deck(x, z) {
      const u = clamp(((x / X + 1) / 2) * (W - 1), 0, W - 1.001);
      const v = clamp(((z - z0) / (z1 - z0)) * (H - 1), 0, H - 1.001);
      const [i, j] = [Math.floor(u), Math.floor(v)];
      const [a, b] = [u - i, v - j];
      const o = j * W + i;
      return (top[o] * (1 - a) + top[o + 1] * a) * (1 - b) + (top[o + W] * (1 - a) + top[o + W + 1] * a) * b;
    },
    half(z) {
      const v = clamp(((z - z0) / (z1 - z0)) * N, 0, N - 0.001);
      const i = Math.floor(v);
      return wide[i] + (wide[i + 1] - wide[i]) * (v - i);
    },
  };
}

// --------------------------------------------------------------- the boards --

/** Before its mesh is there: as long, as wide and as thick as it will be, and no more is said. */
function roughly(id: BoardId): Field {
  const { wide, tail, nose, deck } = boardOf(id).size;
  return {
    deck: () => deck,
    half: (z) => (wide / 2) * Math.sqrt(Math.max(0, 1 - Math.abs(clamp(z / (z > 0 ? nose : tail), 0, 1)) ** 2.4)),
  };
}

/** One dot of one colour. */
function dot(r: number, g: number, b: number, space: THREE.ColorSpace): THREE.DataTexture {
  const t = new THREE.DataTexture(new Uint8Array([r, g, b, 255]), 1, 1);
  t.colorSpace = space;
  t.needsUpdate = true;
  return t;
}

/** `first`: the board he has, which is there from the beginning. The others come through `add`. (The scene of one file with all of them in it does as well.) */
export function createBoards(first: { id: BoardId; gltf: Model } | Model): Boards {
  const wetness: Record<Wetness, THREE.IUniform<number>> = { dry: { value: 0 }, his: { value: 0 }, wet: { value: 1 } };
  const ashore: THREE.IUniform<number> = { value: 0 };
  // What stands in for a board that has not come: a triangle without a size, and paint of one dot. With something in every
  // place the program is the real one from the start, and nothing has to be compiled when the board is there.
  const nothing = new THREE.BufferGeometry();
  nothing.setAttribute("position", new THREE.BufferAttribute(new Float32Array(9), 3));
  nothing.setAttribute("normal", new THREE.BufferAttribute(new Float32Array([0, 1, 0, 0, 1, 0, 0, 1, 0]), 3));
  nothing.setAttribute("uv", new THREE.BufferAttribute(new Float32Array(6), 2));
  nothing.setIndex([0, 1, 2]);
  const grey = dot(128, 128, 128, THREE.SRGBColorSpace);
  const smooth = dot(128, 60, 0, THREE.NoColorSpace);

  type One = {
    /** Near and far, once they are there. */
    shapes: readonly [THREE.BufferGeometry, THREE.BufferGeometry] | null;
    map: THREE.Texture;
    touch: THREE.Texture;
    skin: { how: Wetness; lamps: LampSet; m: THREE.MeshStandardMaterial }[];
    field: Field | null;
    /** Those that have been made and are still empty. */
    waits: { mesh: THREE.Mesh; far: 0 | 1 }[];
  };
  const all = new Map<BoardId, One>(BOARDS.map(({ id }) => [id, { shapes: null, map: grey, touch: smooth, skin: [], field: null, waits: [] }]));

  function add(id: BoardId, gltf: Model): void {
    const one = all.get(id);
    if (!one || one.shapes) return;
    const [near, far] = [0, 1].map((k) => gltf.scene.getObjectByName(`${id}_lod${k}`) as THREE.Mesh | undefined);
    if (!near?.isMesh || !far?.isMesh) throw new Error(`dyning: this is not the board ${id}`);
    const was = near.material as THREE.MeshStandardMaterial;
    one.map = was.map!;
    one.touch = was.roughnessMap!;
    // Stretched away from the eye most of the time, and crisp all the same.
    one.map.anisotropy = 8;
    one.touch.anisotropy = 4;
    one.shapes = [near.geometry, far.geometry];
    one.field = null;
    was.dispose();
    for (const { m } of one.skin) {
      m.map = one.map;
      m.roughnessMap = m.metalnessMap = m.bumpMap = one.touch;
    }
    for (const w of one.waits) w.mesh.geometry = one.shapes[w.far];
    one.waits.length = 0;
  }
  if ("scene" in first) for (const { id } of BOARDS) add(id, first);
  else add(first.id, first.gltf);

  const skin = (one: One, id: BoardId, how: Wetness, lamps: LampSet): THREE.MeshStandardMaterial => {
    const had = one.skin.find((s) => s.how === how && s.lamps === lamps);
    if (had) return had.m;
    const m = varnish(`board ${id} ${how}`, one.map, one.touch, wetness[how], ashore, id === "guldfisken" && how === "dry" ? 1.7 : 0, lamps);
    one.skin.push({ how, lamps, m });
    return m;
  };
  const field = (id: BoardId): Field => {
    const one = all.get(id)!;
    return (one.field ??= one.shapes ? measure(one.shapes[0]) : roughly(id));
  };

  return {
    add,
    has: (id) => all.get(id)!.shapes !== null,
    make(id, how = {}) {
      const one = all.get(id)!;
      const m = skin(one, id, how.wet ?? "dry", how.lamps ?? NEAREST);
      const mesh = (far: 0 | 1): THREE.Mesh => {
        const o = new THREE.Mesh(one.shapes?.[far] ?? nothing, m);
        if (!one.shapes) one.waits.push({ mesh: o, far });
        o.name = `board ${id}`;
        o.userData.board = id;
        o.castShadow = o.receiveShadow = true;
        return o;
      };
      if (how.near) return mesh(0);
      const lod = new THREE.LOD();
      lod.name = `board ${id}`;
      lod.userData.board = id;
      lod.addLevel(mesh(0), 0);
      lod.addLevel(mesh(1), how.at ?? 11, 0.08);
      return lod;
    },
    print: (id) => all.get(id)!.map,
    deck: (id) => (x, z) => field(id).deck(x, z),
    half: (id) => (z) => field(id).half(z),
    wet(k, dt = 0, land = 0) {
      wetness.his.value = clamp(k, 0, 1);
      // As quickly as with him (skin.ts).
      ashore.value += (land - ashore.value) * (1 - Math.exp(-dt * 5));
    },
    dispose() {
      for (const one of all.values()) {
        for (const { m } of one.skin) m.dispose();
        for (const g of one.shapes ?? []) g.dispose();
        one.map.dispose();
        one.touch.dispose();
      }
      nothing.dispose();
      all.clear();
    },
  };
}

// ------------------------------------------------------------- his own by night --

/**
 * The lamps over his own board: those nearest to him, as long as he has it. Once he has put it down, or left it in the rack
 * of a moped, they are those of that place, looked for once: he looks back at it from the other end of the street, and the
 * ones nearest to him do not reach it from there. `lamps` is for `make`, `near` is LandView.lampsNear, and `follow` comes
 * once a frame.
 */
export function lampsOfHis(near: (p: V3, set: LampSet) => void): { readonly lamps: LampSet; follow(f: Pick<Frame, "board" | "man">): void } {
  const lamps = lampSet();
  const there = lampSet();
  const at: V3 = [NaN, NaN, NaN];
  const apart = (a: Readonly<V3>, b: Readonly<V3>): number => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  return {
    lamps,
    follow({ board, man }) {
      // In the rack of the moped he sits on it goes along with him.
      const left = board.at === "ground" || (board.at === "rack" && !(man.pose.move === "moped" && apart(board.pos, man.pos) < 2));
      if (left && !(apart(board.pos, at) < 0.5)) {
        for (let i = 0; i < 3; i++) at[i] = board.pos[i];
        // From a little over it, for it may lie.
        near([at[0], at[1] + 1.1, at[2]], there);
      }
      const from = left ? there : NEAREST;
      lamps.uLampAt.value = from.uLampAt.value;
      lamps.uLampHue.value = from.uLampHue.value;
      lamps.uLampOut.value = from.uLampOut.value;
    },
  };
}

// ------------------------------------------------------------ where it stands --

const up = new THREE.Vector3();
const face = new THREE.Vector3();
const nose = new THREE.Vector3();
const deck = new THREE.Vector3();
const side = new THREE.Vector3();
const turn = new THREE.Matrix4();

/**
 * Stand one that `make` has made on its tail. `p` is where the tail touches
 * the floor, the deck looks towards `yaw` (0 is +z, as everywhere) and leans
 * back `lean` degrees. `sink`: how deep it is dug in, m.
 */
export function standBoard(board: THREE.Object3D, p: Readonly<V3>, yaw: number, lean = 8, sink = 0): void {
  const { tail, jet } = boardOf(board.userData.board as BoardId).size;
  const a = (lean * Math.PI) / 180;
  up.set(0, 1, 0);
  face.set(Math.sin(yaw), 0, Math.cos(yaw));
  nose.copy(up).multiplyScalar(Math.cos(a)).addScaledVector(face, -Math.sin(a));
  deck.copy(face).multiplyScalar(Math.cos(a)).addScaledVector(up, Math.sin(a));
  side.crossVectors(deck, nose);
  turn.makeBasis(side, deck, nose);
  board.quaternion.setFromRotationMatrix(turn);
  // The lowest thing on it is the outlet of the jet or its tail, whichever is farther back, about 6 cm over its bottom line.
  board.position.set(p[0], p[1] - sink, p[2]).addScaledVector(nose, -Math.min(tail, jet[1])).addScaledVector(deck, -0.05);
}

// ------------------------------------------------------- what the gold one leaves --

export type GoldTrail = {
  readonly object: THREE.Points;
  /** Once a frame. It does nothing until the board under him is the gold one, and goes on a moment after. */
  update(frame: Frame): void;
  dispose(): void;
};

const GLINTS = 200;

/** Guldfisken sheds a little of what it cost: a few glints in the air behind it, that the sun finds one at a time. One draw call, and none when there are none. */
export function createGoldTrail(): GoldTrail {
  const at = new THREE.BufferAttribute(new Float32Array(GLINTS * 3), 3);
  const go = new THREE.BufferAttribute(new Float32Array(GLINTS * 3), 3);
  /** When it was lost, how long it lasts, which one it is. */
  const own = new THREE.BufferAttribute(new Float32Array(GLINTS * 3).fill(-99), 3);
  for (const a of [at, go, own]) a.setUsage(THREE.DynamicDrawUsage);
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", at);
  g.setAttribute("aGo", go);
  g.setAttribute("aOwn", own);
  const px = { value: 600 };
  const m = new THREE.ShaderMaterial({
    name: "gold trail",
    uniforms: { ...air, uPx: px },
    vertexShader: /* glsl */ `
attribute vec3 aGo;
attribute vec3 aOwn;
uniform float uTime;
uniform float uPx;
varying float vShine;
varying vec3 vAt;
void main() {
  float age = uTime - aOwn.x;
  float k = age / aOwn.y;
  // Light as leaf: the air stops it at once, and it sinks slowly, rocking.
  vec3 p = position + aGo * (1.0 - exp(-3.0 * age)) / 3.0 + vec3(0.03 * sin(age * 7.0 + aOwn.z * 40.0), -0.16 * age * age, 0.03 * cos(age * 6.0 + aOwn.z * 60.0));
  vAt = p;
  // It turns over as it goes, and catches the sun once every turn.
  float turn = 0.5 + 0.5 * sin(aOwn.z * 6.2832 + age * (7.0 + 16.0 * aOwn.z));
  vShine = k >= 0.0 && k < 1.0 ? (0.12 + 0.88 * pow(max(turn, 0.0), 7.0)) * smoothstep(0.0, 0.06, k) * (1.0 - k) : 0.0;
  vec4 e = viewMatrix * vec4(p, 1.0);
  gl_Position = vShine > 0.0 ? projectionMatrix * e : vec4(0.0, 0.0, 2.0, 1.0);
  gl_PointSize = clamp((0.018 + 0.026 * fract(aOwn.z * 9.7)) * uPx / max(-e.z, 0.1), 1.8, 16.0);
}`,
    fragmentShader: /* glsl */ `
${AIR_GLSL}
varying float vShine;
varying vec3 vAt;
void main() {
  vec2 q = abs(gl_PointCoord - 0.5) * 2.0;
  float star = max(1.0 - length(q), 0.0);
  star = star * star + 0.5 * max(1.0 - q.x * 7.0, 0.0) * (1.0 - q.y) + 0.5 * max(1.0 - q.y * 7.0, 0.0) * (1.0 - q.x);
  // It covers what is behind it: gold light that is only added to a blue sea comes out white. And it keeps a little of the day for the night.
  float a = min(star * vShine * 1.5, 1.0) * (1.0 - uUnder);
  vec3 light = uSun * 1.2 + uSkyUp * 0.4 + 0.2;
  // Gold at noon and gold at dusk: it does not take all of the hour's colour.
  light = mix(light, vec3(dot(light, vec3(0.333))), 0.45);
  gl_FragColor = vec4(dyAir(vec3(1.0, 0.62, 0.15) * light, vAt) * a, 0.9 * a);
}`,
    transparent: true,
    depthWrite: false,
    premultipliedAlpha: true,
  });
  const points = new THREE.Points(g, m);
  points.name = "gold trail";
  points.frustumCulled = false;
  points.visible = false;
  const view = new THREE.Vector4();
  points.onBeforeRender = (renderer, _scene, camera) => {
    px.value = renderer.getCurrentViewport(view).w * 0.5 * camera.projectionMatrix.elements[5];
  };

  let next = 0;
  let due = 0;
  let last = -99;
  const jet = boardOf("guldfisken").size.jet;
  // Not a die: the same row of numbers every time, so a film of it can be made twice.
  let seed = 7;
  const roll = (): number => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  return {
    object: points,
    update(frame) {
      const { rider, time } = frame;
      const speed = rider.pose.speed;
      const on = frame.mode === "surf" && frame.board.id === "guldfisken" && (rider.pose.mode === "ride" || rider.pose.mode === "air") && speed > 3.5;
      if (on && frame.dt > 0) {
        due = Math.min(6, due + frame.dt * Math.min(90, 16 + speed * 4.6));
        const [p, f, u] = [rider.pos, rider.forward, rider.up];
        const s = [f[1] * u[2] - f[2] * u[1], f[2] * u[0] - f[0] * u[2], f[0] * u[1] - f[1] * u[0]];
        for (; due >= 1; due--) {
          const across = (roll() - 0.5) * 0.34;
          const back = jet[1] - 0.02 + Math.abs(across) * 0.35;
          for (let i = 0; i < 3; i++) {
            at.array[next * 3 + i] = p[i] + f[i] * (back - roll() * speed * frame.dt) + u[i] * 0.06 + s[i] * across;
            go.array[next * 3 + i] = rider.vel[i] * 0.22 + (roll() - 0.5) * 1.3 + u[i] * (0.5 + roll() * 0.9);
          }
          own.array[next * 3] = time;
          own.array[next * 3 + 1] = 0.8 + 1.3 * roll();
          own.array[next * 3 + 2] = roll();
          next = (next + 1) % GLINTS;
        }
        last = time;
        for (const a of [at, go, own]) a.needsUpdate = true;
      }
      points.visible = time - last < 2.2 && time >= last;
    },
    dispose() {
      g.dispose();
      m.dispose();
    },
  };
}
