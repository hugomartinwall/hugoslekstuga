/**
 * What people want carried, as one sees it: the sack on his back and what
 * sticks out of it, Skorpan on her roof, what is left in the wheelhouse,
 * fourteen oranges on their way down a stair, and Pelle.
 *
 *   const view = createErrandsView(gltf, surfer.body, { people, moves }, land);   // people.v1.glb, moves.v1.bin: for Pelle
 *   scene.add(view.group); shade.cast(view.group, true);
 *   view.wear(look);                              // whose straps lie on what
 *   view.update(dt, errands, frame, camera.pos);  // after the surfer has moved
 *
 * One model (scripts/dyning/blender/errands.py) and one stuff: the file says
 * what every point is, the shader makes canvas, fur, glass and the skin of an
 * orange of it. What he has on his back is lit by the lamps nearest to him,
 * what lies or sits somewhere by the lamps of its own place. The sack hangs on
 * his chest by one matrix, the same that moves his shirt there. The cat has a
 * head of her own and uses it. The oranges are one mesh, each turned by as far
 * as it has come. Pelle has a body of his own (pelle.ts).
 */
import * as THREE from "three";
import { ABOARD_UP, type Thing } from "../content/errands";
import type { Errands } from "../sim/errands";
import type { Frame, Look, V3 } from "../types";
import type { Moves } from "./gait/clips";
import { lampSet, litEach, underLamps, type LampSet } from "./lamps";
import type { LandView } from "./land";
import { dress } from "./light";
import { createBoy, type Boy } from "./pelle";
import { receives } from "./shade";

type Model = { scene: THREE.Object3D };
type Islanders = { people: Model; moves: ArrayBuffer | Moves };
type Lamps = Pick<LandView, "lampAt" | "lampsNear">;
/** What is looked at every frame (sim/errands). */
export type ErrandsSeen = Pick<Errands, "bag" | "cat" | "finds" | "fruit" | "racer" | "solid">;

export type ErrandsView = {
  readonly group: THREE.Group;
  /** What he has on: over a thick jersey the straps lie further out. */
  wear(look: Look): void;
  update(dt: number, seen: ErrandsSeen | null, frame: Frame, eye: V3): void;
  /** The camera is inside him: what he has on his back is not drawn either. After `update`. */
  hide(gone: boolean): void;
  /** Those Pelle is one of have come, and later than this did. */
  meet(islanders: Islanders): void;
  /** Nothing swings that need not: for whoever has asked for that. */
  calm: boolean;
  dispose(): void;
};

const LOOKS = {
  /** Her head turns no further than this from where she sits, rad: aside, down and up. */
  aside: 1.25,
  down: 0.62,
  up: 0.55,
  /** How fast it goes there, 1/s. */
  turns: 5,
  /** Further off than this nobody sees her, m. */
  cat: 130,
  finds: 45,
  fruit: 120,
  /** An orange, m; and the crate on its side: half as high as it is deep. */
  orange: 0.04,
  crate: 0.18,
} as const;
const THICK: readonly string[] = ["skjorta", "troja", "vatdrakt"];

const VERT_PARS = /* glsl */ `
#include <common>
attribute vec4 aPaint;
attribute vec4 aLook;
varying vec4 vPaint;
varying vec4 vLook;
varying vec3 vSpot;
/** How much nearer than it is the depth is told that it is, m. */
uniform float uOver;
`;
const VERT = /* glsl */ `
#include <begin_vertex>
vPaint = aPaint;
vLook = aLook;
vSpot = position;
`;
/** The straps lie on his chest, and his shirt goes with his shoulders: where it would come through them by a hair they are in front. */
const PLACE = /* glsl */ `
#include <project_vertex>
if (uOver > 0.0) {
  float z = min(mvPosition.z + uOver, -0.05);
  gl_Position.z = (projectionMatrix[2][2] * z + projectionMatrix[3][2]) * mvPosition.z / z;
}
`;
const FRAG_PARS = /* glsl */ `
#include <common>
varying vec4 vPaint;
varying vec4 vLook;
varying vec3 vSpot;
/** How far her eyes are open: 1 wide, under -1 shut. */
uniform float uLid;
float dyWhat;
float dyHair;
float dyDot(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.x + p.y) * p.z); }
float dyBlot(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(dyDot(i), dyDot(i + vec3(1, 0, 0)), f.x), mix(dyDot(i + vec3(0, 1, 0)), dyDot(i + vec3(1, 1, 0)), f.x), f.y),
             mix(mix(dyDot(i + vec3(0, 0, 1)), dyDot(i + vec3(1, 0, 1)), f.x), mix(dyDot(i + vec3(0, 1, 1)), dyDot(i + vec3(1, 1, 1)), f.x), f.y), f.z);
}
bool dyIs(float what) { return abs(vPaint.a - what) < 0.09; }
/** Fine things go out before they begin to glitter. */
float dyFine(float per) { return 1.0 - smoothstep(0.25, 0.8, per * length(fwidth(vSpot))); }
`;
/** What it is made of. */
const PAINT = /* glsl */ `
#include <color_fragment>
{
  vec3 c = pow(max(vPaint.rgb, 0.0), vec3(2.2));
  dyHair = 0.5;
  if (dyIs(0.2)) {
    // Canvas: two threads over and two under, paler where it is worn, darker where it has been wet.
    float t = 1500.0;
    float up = vSpot.y * t, round_ = (abs(vSpot.x) > abs(vSpot.z + 0.235) ? vSpot.z : vSpot.x) * t;
    float weave = (0.5 + 0.5 * sin(up)) * (0.5 + 0.5 * sin(round_));
    float blot = dyBlot(vSpot * 17.0) * 0.6 + dyBlot(vSpot * 46.0) * 0.4;
    c *= mix(1.0, 0.76 + 0.48 * weave, dyFine(t * 0.32) * 0.8);
    c *= 0.80 + 0.36 * blot;
    c = mix(c, c * vec3(0.80, 0.76, 0.70), smoothstep(1.24, 1.10, vSpot.y) * 0.5);
  } else if (dyIs(0.4)) {
    // Fur. Red: stripes. Green: cream. Blue: how far along her they have come.
    float fine = dyFine(330.0);
    float strand = mix(0.5, dyBlot(vSpot * vec3(560.0, 120.0, 560.0)), fine);
    float tuft = dyBlot(vSpot * vec3(120.0, 48.0, 120.0));
    dyHair = strand * 0.6 + tuft * 0.4;
    float s = sin(vPaint.b * 92.0 + (tuft - 0.5) * 2.4 + (dyBlot(vSpot * 23.0) - 0.5) * 3.4);
    float stripe = smoothstep(0.02, 0.62, s + (strand - 0.5) * 0.7) * vPaint.r;
    vec3 coat = mix(vec3(0.225, 0.208, 0.188), vec3(0.052, 0.047, 0.044), stripe * 0.86);
    coat *= 0.62 + 0.76 * dyHair;
    // A little warmth where the light goes into it.
    coat = mix(coat, coat * vec3(1.18, 1.02, 0.86), tuft);
    float cream = smoothstep(0.34, 0.62, vPaint.g + (strand - 0.5) * 0.34 + (tuft - 0.5) * 0.22);
    c = mix(coat, vec3(0.66, 0.54, 0.41) * (0.72 + 0.50 * dyHair), cream);
  } else if (dyIs(0.6)) {
    // An eye: what is written in it is where on it one is.
    vec2 q = vPaint.rg * 2.0 - 1.0;
    float r = length(q);
    float slit = length(q / vec2(0.17, 0.66));
    vec3 iris = mix(vec3(0.30, 0.34, 0.075), vec3(0.58, 0.42, 0.075), smoothstep(0.62, 0.16, r));
    iris *= 0.75 + 0.5 * dyBlot(vec3(atan(q.y, q.x) * 9.0, r * 3.0, 1.0));
    c = mix(vec3(0.006), iris, smoothstep(0.86, 1.10, slit));
    c = mix(c, vec3(0.018, 0.014, 0.012), smoothstep(0.76, 0.86, r));
    // Her lids. The upper one is always a little down.
    float over = q.y - uLid + 0.30 * q.x * q.x + 0.16 * q.x;
    float under = -0.70 - q.y + 0.42 * q.x * q.x;
    float lid = max(over, under);
    c = mix(c, vec3(0.022, 0.018, 0.016), smoothstep(-0.10, -0.02, lid));
    c = mix(c, vec3(0.13, 0.12, 0.11), smoothstep(0.06, 0.16, lid));
    dyHair = smoothstep(-0.10, 0.0, lid);
  } else if (dyIs(0.8)) {
    // An orange: pores, and a paler side.
    float pore = dyBlot(vSpot * 620.0);
    c *= 0.90 + 0.22 * dyBlot(vSpot * 38.0);
    c *= mix(1.0, 0.82 + 0.36 * pore, dyFine(620.0 * 0.5));
  } else c *= 0.93 + 0.14 * dyBlot(vSpot * 60.0);
  diffuseColor.rgb = c;
}
`;
const ROUGH = /* glsl */ `
float roughnessFactor = clamp(vLook.x + (dyIs(0.6) ? dyHair * 0.8 : 0.0), 0.05, 1.0);
`;
const METAL = /* glsl */ `
float metalnessFactor = vLook.y;
{
  float deep = dyIs(0.4) ? 0.0011 * dyHair : 0.0;
  if (deep > 0.0) {
    vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition);
    vec3 r1 = cross(py, normal), r2 = cross(normal, px);
    float det = dot(px, r1) * faceDirection;
    vec3 g = sign(det) * (dFdx(deep) * r1 + dFdy(deep) * r2);
    normal = normalize(abs(det) * normal - clamp(g, -abs(det) * 0.7, abs(det) * 0.7));
  }
}
`;
/** The sky in what shines; light that goes into fur and comes out at its edge; and where it sees no sky, less of everything. */
const LIT = /* glsl */ `
#include <lights_fragment_end>
#ifdef DY_AIR
{
  float open_ = vLook.w;
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 v = normalize(uCam - vDyWorld);
  float edge = 1.0 - saturate(dot(n, v));
  reflectedLight.indirectDiffuse *= 0.14 + 0.86 * open_;
  reflectedLight.directDiffuse *= mix(1.0, smoothstep(0.0, 0.42, open_), 0.75);
  if (dyIs(0.4)) {
    float halo = pow(edge, 2.6) * (0.45 + 0.55 * open_) * (0.6 + 0.8 * dyHair);
    float back = pow(saturate(dot(-v, uSunDir)), 3.0);
    reflectedLight.indirectDiffuse += (dySky(n, 1.0) * 0.16 + uSun * 0.05 * back) * halo;
  } else {
    float gloss = 1.0 - smoothstep(0.22, 0.62, roughnessFactor);
    float film = 0.04 + 0.70 * pow(edge, 5.0);
    vec3 r = reflect(-v, n);
    vec3 s = dySky(vec3(r.x, abs(r.y) * 0.96 + 0.02, r.z), 0.02 + 0.62 * roughnessFactor);
    s = mix(uBounce * 1.1, s, smoothstep(-0.12, 0.12, r.y));
    reflectedLight.indirectSpecular += s * (film * gloss * (1.0 - metalnessFactor) + diffuseColor.rgb * metalnessFactor) * open_;
  }
  reflectedLight.directSpecular *= 0.25 + 0.75 * open_;
}
#endif
`;

function stuff(lid: { value: number }, over = 0, lit: (m: THREE.MeshStandardMaterial) => void = underLamps): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 1 });
  m.name = "errands";
  m.onBeforeCompile = (s) => {
    s.uniforms.uLid = lid;
    s.uniforms.uOver = { value: over };
    s.vertexShader = s.vertexShader.replace("#include <common>", VERT_PARS).replace("#include <begin_vertex>", VERT).replace("#include <project_vertex>", PLACE);
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", FRAG_PARS)
      .replace("#include <color_fragment>", PAINT)
      .replace("#include <roughnessmap_fragment>", ROUGH)
      .replace("#include <metalnessmap_fragment>", "")
      .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${METAL}`)
      .replace("#include <lights_fragment_end>", LIT);
  };
  m.customProgramCacheKey = () => "dyning-errands";
  lit(dress(m));
  receives(m, true);
  m.userData.dressed = true;
  return m;
}

/** What lies or sits somewhere by itself: what it is made of, the lamps of its place, and where that was when they were looked for. */
type Alone = { of: THREE.MeshStandardMaterial; near: LampSet; at: THREE.Vector3 };

/** How many of what he has are to be seen: out of forty buns, three heaps. */
const HEAPS: Partial<Record<Thing, (left: number) => number>> = { cones: (n) => n, buns: (n) => (n > 27 ? 3 : n > 13 ? 2 : 1) };
const Y = new THREE.Vector3(0, 1, 0);

export function createErrandsView(gltf: Model, man: THREE.SkinnedMesh, islanders: Islanders | null = null, lamps?: Lamps): ErrandsView {
  const group = new THREE.Group();
  group.name = "errands";
  const lid = { value: 0.42 };
  const material = stuff(lid);
  const worn = stuff(lid, 0.012);
  const apart: Alone[] = [];
  function alone(): Alone {
    const near = lampSet();
    const a = { of: stuff(lid, 0, (m) => underLamps(m, near)), near, at: new THREE.Vector3(NaN, NaN, NaN) };
    apart.push(a);
    return a;
  }
  /** Looked for once, and again when it has been put somewhere else. From a little over it: it lies on something. */
  function light(a: Alone, p: THREE.Vector3): void {
    if (a.at.equals(p)) return;
    a.at.copy(p);
    lamps?.lampsNear([p.x, p.y + 1.1, p.z], a.near);
  }
  const shapes = new Map<string, { g: THREE.BufferGeometry; at: THREE.Vector3 }>();
  const marks = new Map<string, THREE.Vector3>();
  gltf.scene.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) {
      marks.set(o.name, o.position.clone());
      return;
    }
    const g = m.geometry;
    if (g.attributes.color) {
      g.setAttribute("aPaint", g.attributes.color);
      g.setAttribute("aLook", g.attributes._look);
      g.deleteAttribute("color");
      g.deleteAttribute("_look");
    }
    shapes.set(m.name, { g, at: m.position.clone() });
    (m.material as THREE.Material).dispose();
  });
  const make = (name: string, on: THREE.Object3D, of = material): THREE.Mesh => {
    const s = shapes.get(name);
    if (!s) throw new Error(`dyning: nothing called ${name} among the errands`);
    const m = new THREE.Mesh(s.g, of);
    m.name = name;
    m.position.copy(s.at);
    m.castShadow = true;
    m.receiveShadow = false;
    on.add(m);
    return m;
  };

  // ---------- the sack: on his chest bone, by the matrix that moves his shirt
  const sack = new THREE.Group();
  sack.name = "sack";
  sack.matrixAutoUpdate = false;
  sack.visible = false;
  group.add(sack);
  const swing = new THREE.Group();
  sack.add(swing);
  make("sack", swing);
  const straps = make("straps", sack, worn);
  const over = make("straps_over", sack, worn);
  over.visible = false;
  const inside = new Map<Thing, THREE.Object3D[]>();
  for (const [thing, names] of Object.entries({
    wax: ["wax"],
    cones: ["cones_1", "cones_2", "cones_3", "cones_4"],
    buns: ["buns_1", "buns_2", "buns_3"],
    record: ["record"],
    parcel: ["parcel"],
    letter: ["letter"],
  } satisfies Partial<Record<Thing, string[]>>)) inside.set(thing as Thing, names.map((n) => make(n, swing)));
  const mouth = marks.get("mouth") ?? new THREE.Vector3(0, 1.462, -0.232);
  // His cap lies on top of what is in there, a little askew.
  const lost = make("cap", swing);
  lost.position.copy(mouth).add(new THREE.Vector3(0.004, 0.012, 0));
  lost.rotation.set(-0.22, 2.7, 0.10);
  inside.set("cap", [lost]);
  // She looks out backwards: at whoever comes after them.
  const stowed = new THREE.Group();
  stowed.position.copy(mouth);
  stowed.rotation.y = Math.PI;
  swing.add(stowed);
  make("cat_bag", stowed);
  const peeks = make("cat_head", stowed);
  peeks.position.set(0, 0.062, 0.002);
  inside.set("cat", [stowed]);
  const chest = man.skeleton.bones.findIndex((b) => b.name === "chest");
  const bone = man.skeleton.bones[chest] ?? null;
  const unrest = man.skeleton.boneInverses[chest] ?? new THREE.Matrix4();

  // ---------- Skorpan
  const cat = new THREE.Group();
  cat.name = "cat";
  cat.visible = false;
  group.add(cat);
  const hers = alone();
  const body = make("cat", cat, hers.of);
  const tail = make("cat_tail", cat, hers.of);
  const head = make("cat_head", cat, hers.of);

  // ---------- what is left on board, and what lies on the captain's bench afterwards
  const left = new Map<string, { m: THREE.Mesh; its: Alone }>();
  const lean = new THREE.Quaternion().setFromUnitVectors(Y, new THREE.Vector3(...ABOARD_UP).normalize());
  for (const name of ["cap", "mug", "log", "duck"]) {
    const its = alone();
    const m = make(name, group, its.of);
    m.visible = false;
    left.set(name, { m, its });
  }

  // ---------- fourteen oranges, and the crate they were in
  const wood = alone();
  const crate = make("crate", group, wood.of);
  crate.visible = false;
  crate.rotation.order = "YXZ";
  const peel = shapes.get("orange");
  const skin = stuff(lid, 0, litEach);
  const oranges = new THREE.InstancedMesh(peel!.g, skin, 14);
  const glow = new THREE.InstancedBufferAttribute(new Float32Array(14 * 3), 3);
  peel!.g.setAttribute("aLit", glow);
  oranges.name = "oranges";
  oranges.castShadow = true;
  oranges.receiveShadow = false;
  oranges.count = 0;
  oranges.visible = false;
  // They are all over the street: whether one sees them is not asked.
  oranges.frustumCulled = false;
  group.add(oranges);
  /** How each has turned, where it was in the last picture, and what the lamps give it. */
  const rolled = Array.from({ length: 14 }, (_, i) => ({ q: new THREE.Quaternion().setFromEuler(new THREE.Euler(i * 1.7, i * 2.9, i * 0.8)), p: new THREE.Vector3(), known: false, lit: [0, 0, 0] as V3 }));
  const turn = new THREE.Quaternion();
  const axle = new THREE.Vector3();
  const place = new THREE.Matrix4();
  const one = new THREE.Vector3(1, 1, 1);
  const here: V3 = [0, 0, 0];
  let count = 0;
  /** The i-th of them as the n-th that is drawn, at `spot`. Each asks the lamps for itself, for they are all over the street: by turns, as people do, and all at once when they have come into sight. */
  function lay(i: number, n: number, fresh: boolean): void {
    const { q, lit } = rolled[i];
    oranges.setMatrixAt(n, place.compose(spot, q, one));
    if (fresh || (count + i) % 6 === 0) lamps?.lampAt(spot.toArray(here), lit);
    glow.set(lit, n * 3);
  }
  /** As they lie in the crate while it still is one: the topmost of them, the others are taken on trust. */
  function heap(at: THREE.Object3D, fresh: boolean): void {
    at.updateMatrixWorld(true);
    rolled.forEach((r, i) => {
      const a = i % 5;
      const b = Math.floor(i / 5);
      spot.set((a - 2) * 0.083 + (b % 2) * 0.03 - 0.01, 0.235 + ((i * 7) % 5) * 0.006 - Math.abs(a - 2) * 0.006, (b - 1) * 0.088 + ((i * 3) % 4) * 0.004);
      at.localToWorld(spot);
      r.known = false;
      lay(i, i, fresh);
    });
    oranges.count = rolled.length;
  }
  function roll(list: NonNullable<ErrandsSeen["fruit"]>["list"], fresh: boolean): void {
    let n = 0;
    list.forEach((o, i) => {
      const r = rolled[i];
      if (!r) return;
      if (o.state === "his" || o.state === "sea") {
        r.known = false;
        return;
      }
      spot.set(o.p[0], o.p[1], o.p[2]);
      if (r.known) {
        // As far as it has come over the ground, about the axle that lies across its way.
        const x = spot.x - r.p.x;
        const z = spot.z - r.p.z;
        const d = Math.hypot(x, z);
        if (d > 1e-5 && d < 1) r.q.premultiply(turn.setFromAxisAngle(axle.set(z / d, 0, -x / d), d / LOOKS.orange));
      }
      r.p.copy(spot);
      r.known = true;
      lay(i, n++, fresh);
    });
    oranges.count = n;
  }

  // ---------- Pelle
  let boy: Boy | null = null;
  function meet({ people, moves }: Islanders): void {
    if (boy) return;
    boy = createBoy(people, moves, lamps?.lampAt);
    if (!boy) return;
    group.add(boy.group);
    // One more who throws a shadow (shade.ts, cast).
    group.userData.casts = ((group.userData.casts as number | undefined) ?? 0) + 1;
  }
  if (islanders) meet(islanders);

  // ---------- how she moves
  let time = 0;
  let aside = 0;
  let down = 0;
  let blink = 0;
  let nextBlink = 2;
  let flick = 0;
  let nextFlick = 1.5;
  /** A chance that is the same every time: what a cat does next is not worth more. */
  let seed = 5;
  const chance = (): number => {
    seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  function lively(dt: number, displeased: boolean): void {
    time += dt;
    nextBlink -= dt;
    if (nextBlink <= 0) {
      nextBlink = 2.5 + chance() * 5;
      blink = 0.34;
    }
    blink = Math.max(0, blink - dt);
    // Down fast and up slowly.
    const shut = blink > 0 ? Math.min(1, (0.34 - blink) / 0.09, blink / 0.18) : 0;
    lid.value = (displeased ? 0.16 : 0.42) - shut * 1.5;
    nextFlick -= dt;
    if (nextFlick <= 0) {
      nextFlick = displeased ? 0.5 + chance() * 0.5 : 2 + chance() * 5;
      flick = 1;
    }
    flick = Math.max(0, flick - dt * 2.2);
  }
  /** Her head towards a place that is given in her own axes, or to wherever cats look. */
  function gaze(m: THREE.Mesh, dt: number, to: THREE.Vector3 | null, away: boolean): void {
    let a = Math.sin(time * 0.31) * 0.5 + Math.sin(time * 0.13 + 2) * 0.35;
    let d = 0.06 + 0.08 * Math.sin(time * 0.21 + 1);
    if (to) {
      a = Math.atan2(to.x, to.z);
      d = -Math.atan2(to.y, Math.hypot(to.x, to.z));
      // Behind her: she looks as far as she can, and leaves it at that.
      if (away) {
        a = a > 0 ? -LOOKS.aside : LOOKS.aside;
        d = -0.18;
      }
    }
    const k = 1 - Math.exp(-dt * LOOKS.turns);
    aside += (Math.max(-LOOKS.aside, Math.min(LOOKS.aside, a)) - aside) * k;
    down += (Math.max(-LOOKS.up, Math.min(LOOKS.down, d)) - down) * k;
    m.rotation.set(down, aside, Math.sin(aside) * 0.10, "YXZ");
  }

  // ---------- how the sack swings: it is a little late
  const was = new THREE.Vector3();
  const now = new THREE.Vector3();
  const fast = new THREE.Vector3();
  const late = new THREE.Vector3();
  const pull = new THREE.Vector3();
  const back = new THREE.Matrix4();
  let known = false;
  function hang(dt: number, calm: boolean): void {
    if (!bone) return;
    bone.updateWorldMatrix(true, false);
    sack.matrix.multiplyMatrices(bone.matrixWorld, unrest);
    now.setFromMatrixPosition(bone.matrixWorld);
    if (!known || calm || dt <= 0 || now.distanceTo(was) > 2) {
      if (!known || now.distanceTo(was) > 2) late.set(0, 0, 0);
      fast.set(0, 0, 0);
    } else {
      // Its own speed runs after his: what is between the two is how it hangs.
      pull.subVectors(now, was).divideScalar(dt).sub(fast);
      late.copy(pull).multiplyScalar(-0.012);
      fast.addScaledVector(pull, 1 - Math.exp(-dt * 9));
    }
    known = true;
    was.copy(now);
    back.copy(sack.matrix).invert();
    late.transformDirection(back).multiplyScalar(Math.min(0.022, late.length()));
    swing.position.lerp(late, 1 - Math.exp(-dt * 18));
    sack.matrixWorldNeedsUpdate = true;
  }

  const spot = new THREE.Vector3();
  const local = new THREE.Vector3();
  let calm = false;
  return {
    group,
    get calm() {
      return calm;
    },
    set calm(v) {
      calm = v;
    },
    wear(look) {
      const thick = THICK.includes(look.top ?? "");
      over.visible = thick;
      straps.visible = !thick;
    },
    hide(gone) {
      if (gone) sack.visible = false;
    },
    update(dt, seen, frame, eye) {
      const bag = seen?.bag ?? null;
      const c = seen?.cat ?? null;
      sack.visible = bag !== null;
      if (bag || c) lively(dt, c?.huff ?? false);
      if (bag) {
        const most = HEAPS[bag.thing]?.(bag.left) ?? 9;
        for (const [thing, all] of inside) all.forEach((o, i) => (o.visible = thing === bag.thing && i < most));
        hang(dt, calm);
        if (bag.thing === "cat") gaze(peeks, dt, null, false);
      } else known = false;

      cat.visible = c !== null && Math.hypot(c.p[0] - eye[0], c.p[1] - eye[1], c.p[2] - eye[2]) < LOOKS.cat;
      if (c && cat.visible) {
        cat.position.set(c.p[0], c.p[1], c.p[2]);
        light(hers, cat.position);
        cat.rotation.y = c.yaw;
        cat.updateMatrixWorld(true);
        const { man: his } = frame;
        const to = c.look ?? (c.huff ? his.pos : null);
        if (to) {
          spot.set(to[0], to[1], to[2]);
          cat.worldToLocal(spot);
          local.copy(spot).sub(head.position);
        }
        gaze(head, dt, to ? local : null, c.huff);
        const f = flick > 0 ? Math.sin(flick * Math.PI) * Math.sin(flick * 9) : 0;
        tail.rotation.set(-Math.abs(f) * 0.35, 0.10 * Math.sin(time * 0.9) + f * 0.55, 0);
        const breath = 1 + 0.006 * Math.sin(time * 2.4);
        body.scale.set(breath, 1, breath);
      }

      const fruit = seen?.fruit ?? null;
      crate.visible = fruit !== null && Math.hypot(fruit.p[0] - eye[0], fruit.p[1] - eye[1], fruit.p[2] - eye[2]) < LOOKS.fruit;
      const fresh = !oranges.visible;
      oranges.visible = fruit !== null && (crate.visible || fruit.list.length > 0);
      if (fruit && crate.visible) {
        // It has gone over the way the street goes.
        crate.position.set(fruit.p[0], fruit.p[1] + (fruit.spilt ? LOOKS.crate : 0), fruit.p[2]);
        crate.rotation.set(fruit.spilt ? Math.PI / 2 : 0, fruit.yaw + (fruit.spilt ? 0 : 0.3), 0);
        light(wood, crate.position);
      }
      if (fruit && oranges.visible) {
        count++;
        if (fruit.spilt) roll(fruit.list, fresh);
        else heap(crate, fresh);
        oranges.instanceMatrix.needsUpdate = glow.needsUpdate = true;
      }

      if (boy && seen) boy.update(dt, seen.racer, seen.solid, frame, eye);

      for (const [name, { m, its }] of left) {
        const f = seen?.finds.find((x) => x.model === name);
        m.visible = f !== undefined && Math.hypot(f.at[0] - eye[0], f.at[1] - eye[1], f.at[2] - eye[2]) < LOOKS.finds;
        if (!f || !m.visible) continue;
        m.position.set(f.at[0], f.at[1], f.at[2]);
        light(its, m.position);
        m.quaternion.setFromAxisAngle(Y, f.yaw);
        // On board everything leans as she does.
        if (!f.level) m.quaternion.premultiply(lean);
      }
    },
    meet,
    dispose() {
      for (const { g } of shapes.values()) g.dispose();
      oranges.dispose();
      boy?.dispose();
      material.dispose();
      worn.dispose();
      skin.dispose();
      for (const a of apart) a.of.dispose();
      group.clear();
    },
  };
}
