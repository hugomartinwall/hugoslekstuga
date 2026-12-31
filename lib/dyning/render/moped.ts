/**
 * The mopeds as one sees them.
 *
 * There is one model (scripts/dyning/blender/moped.py) and it is dressed in
 * here: the file only says what every point of it is, and the shader makes
 * paint with chips in it, chrome with rust in it, wood, dust, and glass that
 * lights up in the evening. They all go through the same two programs, one for
 * near and one for far off; each has its own tank's colour and its own lamps.
 *
 * Whatever goes with driving is here as well: the light on the road in front
 * of it after dark, the blue smoke when it starts, and the board in its rack.
 */
import * as THREE from "three";
import { MACHINE } from "../content/moped";
import { onIt, type MopedPose } from "../sim/moped/moped";
import type { MopedSeen } from "../sim/moped/yard";
import type { RideEvent, V3 } from "../types";
import { air, dress } from "./light";
import { receives } from "./shade";

type Model = { scene: THREE.Object3D };

/** How far off it is one plain piece, m. */
const FAR = 15;
/** Not there at all, m. */
const GONE = 420;

const SMALL = 256;
/** What paint, rust and leather have in common: blotches, scratches, specks, pores. Drawn once, repeats without a seam. */
function grain(): THREE.DataTexture {
  const data = new Uint8Array(SMALL * SMALL * 4);
  let seed = 7;
  const rand = (): number => {
    seed = (seed * 1664525 + 1013904223) >>> 0;
    return seed / 4294967296;
  };
  const lattice = (n: number): Float32Array => Float32Array.from({ length: n * n }, rand);
  const layers = [8, 16, 32, 64, 128].map((n) => ({ n, v: lattice(n) }));
  const at = (l: { n: number; v: Float32Array }, x: number, y: number): number => {
    const u = (x / SMALL) * l.n;
    const w = (y / SMALL) * l.n;
    const i = Math.floor(u);
    const j = Math.floor(w);
    const s = u - i;
    const t = w - j;
    const a = s * s * (3 - 2 * s);
    const b = t * t * (3 - 2 * t);
    const g = (p: number, q: number): number => l.v[(q % l.n) * l.n + (p % l.n)];
    return (g(i, j) * (1 - a) + g(i + 1, j) * a) * (1 - b) + (g(i, j + 1) * (1 - a) + g(i + 1, j + 1) * a) * b;
  };
  const lines = new Float32Array(SMALL * SMALL);
  for (let k = 0; k < 230; k++) {
    let x = rand() * SMALL;
    let y = rand() * SMALL;
    const a = rand() * Math.PI * 2;
    const long = 6 + rand() ** 3 * 90;
    const deep = 0.25 + 0.75 * rand();
    for (let s = 0; s < long; s += 0.6) {
      const i = (((Math.round(y) % SMALL) + SMALL) % SMALL) * SMALL + (((Math.round(x) % SMALL) + SMALL) % SMALL);
      lines[i] = Math.max(lines[i], deep * Math.sin((s / long) * Math.PI));
      x += Math.cos(a) * 0.6;
      y += Math.sin(a) * 0.6;
    }
  }
  for (let y = 0; y < SMALL; y++)
    for (let x = 0; x < SMALL; x++) {
      const o = (y * SMALL + x) * 4;
      const [a, b, c, d, e] = layers.map((l) => at(l, x, y));
      data[o] = 255 * Math.min(1, Math.max(0, 0.5 + 1.25 * (a * 0.36 + b * 0.28 + c * 0.2 + d * 0.16 - 0.5)));
      data[o + 1] = 255 * lines[y * SMALL + x];
      data[o + 2] = 255 * Math.max(0, e * 1.9 - 1) ** 0.8;
      data[o + 3] = 255 * (0.5 * d + 0.5 * e);
    }
  const t = new THREE.DataTexture(data, SMALL, SMALL, THREE.RGBAFormat);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

const VERT_PARS = /* glsl */ `
#include <common>
attribute vec4 aPaint;
attribute vec4 aLook;
varying vec4 vPaint;
varying vec4 vLook;
varying vec3 vSpot;
varying vec3 vFace;
varying vec3 vDyRight;
`;
const VERT = /* glsl */ `
#include <begin_vertex>
vPaint = aPaint;
vLook = aLook;
vSpot = position;
vFace = normal;
vDyRight = mat3(modelMatrix) * vec3(1.0, 0.0, 0.0);
`;
const FRAG_PARS = /* glsl */ `
#include <common>
varying vec4 vPaint;
varying vec4 vLook;
varying vec3 vSpot;
varying vec3 vFace;
varying vec3 vDyRight;
uniform sampler2D uGrain;
uniform vec3 uTint;
/** The lamps: how much they are on, and the brake's. */
uniform vec2 uLamps;
/** What the street lamps give a white thing where it stands. */
uniform vec3 uStreet;
float dyRust;
`;
/** What it is made of. */
const PAINT = /* glsl */ `
#include <color_fragment>
{
  vec3 c = pow(vPaint.rgb, vec3(2.2));
  if (vPaint.a > 0.9) c *= uTint;
  float worn = vLook.z;
  #ifdef MOPED_NEAR
  vec3 side = vFace * vFace;
  side *= side;
  side /= side.x + side.y + side.z + 1e-5;
  vec4 big = texture2D(uGrain, vSpot.zy * 2.7) * side.x + texture2D(uGrain, vSpot.xz * 2.7) * side.y + texture2D(uGrain, vSpot.xy * 2.7) * side.z;
  vec4 fine = texture2D(uGrain, vSpot.yz * 9.3 + 0.37) * side.x + texture2D(uGrain, vSpot.zx * 9.3 + 0.37) * side.y + texture2D(uGrain, vSpot.yx * 9.3 + 0.37) * side.z;
  float n = big.r * 0.62 + fine.r * 0.38;
  float bite = worn * 0.60;
  dyRust = worn > 0.02 ? 1.0 - smoothstep(bite - 0.012, bite + 0.012, n) : 0.0;
  vec3 rust = mix(vec3(0.115, 0.038, 0.014), vec3(0.30, 0.115, 0.040), fine.r);
  // Round a chip there is a rim of what was under the paint.
  float rim = (1.0 - smoothstep(bite + 0.012, bite + 0.034, n)) * step(0.02, worn) * (1.0 - vLook.y);
  c = mix(c, c * 0.45 + vec3(0.16, 0.15, 0.135), rim * 0.8);
  c = mix(c, rust, dyRust);
  // Hair scratches: lighter on paint, darker on chrome. And specks of dirt.
  float hair = max(big.g, fine.g * 0.7) * min(1.0, worn * 3.0);
  c = mix(c, vLook.y > 0.5 ? c * 0.72 : mix(c, vec3(0.75), 0.35), hair * 0.5);
  c *= 1.0 - 0.28 * fine.b * min(1.0, worn * 2.5);
  c *= 0.94 + 0.12 * big.r;
  if (vPaint.a > 0.06 && vPaint.a < 0.19) {
    // Fruit crate: the years run along the board, wide in the middle of it, and it has gone grey where hands were.
    float along = abs(vFace.x) > abs(vFace.z) ? vSpot.z : vSpot.x;
    vec4 w = texture2D(uGrain, vec2(along * 0.42 + 0.13 * vSpot.y, vSpot.y * 3.6 + 0.31));
    vec4 w2 = texture2D(uGrain, vec2(along * 1.1, vSpot.y * 15.0));
    float year = 0.5 + 0.5 * sin((w.r * 9.0 + vSpot.y * 90.0) * 2.2);
    c *= mix(vec3(0.62, 0.55, 0.47), vec3(1.10, 1.08, 1.04), 0.30 + 0.45 * year + 0.45 * (w2.r - 0.3));
    c = mix(c, vec3(dot(c, vec3(0.34, 0.40, 0.26))) * vec3(1.02, 0.98, 0.92), 0.28 * w.r);
  }
  #else
  dyRust = 0.0;
  c = mix(c, vec3(0.20, 0.09, 0.04), worn * worn * 0.5);
  #endif
  diffuseColor.rgb = c;
}
`;
const ROUGH = /* glsl */ `
float roughnessFactor = clamp(vLook.x + 0.5 * dyRust, 0.04, 1.0);
`;
const METAL = /* glsl */ `
float metalnessFactor = vLook.y * (1.0 - dyRust);
#ifdef MOPED_NEAR
{
  if (vPaint.a > 0.2 && vPaint.a < 0.35) {
    // The glass of the lamp is ground in upright ribs.
    vec3 right = normalize(mat3(viewMatrix) * vDyRight);
    normal = normalize(normal + right * 0.17 * sin(vSpot.x * 520.0));
  }
  // Rubber and leather have pores, everything else is smooth but for its rust.
  float deep = 0.0011 * smoothstep(0.42, 0.9, vLook.x) + 0.0016 * dyRust;
  if (deep > 0.0) {
    vec3 side = vFace * vFace; side *= side; side /= side.x + side.y + side.z + 1e-5;
    float h = deep * (texture2D(uGrain, vSpot.zy * 7.1).a * side.x + texture2D(uGrain, vSpot.xz * 7.1).a * side.y + texture2D(uGrain, vSpot.xy * 7.1).a * side.z);
    vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition);
    vec3 r1 = cross(py, normal), r2 = cross(normal, px);
    float det = dot(px, r1) * faceDirection;
    vec3 g = sign(det) * (dFdx(h) * r1 + dFdy(h) * r2);
    normal = normalize(abs(det) * normal - g);
  }
}
#endif
`;
const GLOW = /* glsl */ `
#include <emissivemap_fragment>
if (vPaint.a > 0.15 && vPaint.a < 0.9) {
  vec3 seen = normalize(vViewPosition);
  float face = saturate(dot(normal, seen));
  if (vPaint.a < 0.35) {
    // Behind the glass there is a mirror and a bulb.
    diffuseColor.rgb *= 0.55 + 0.35 * face;
    totalEmissiveRadiance += vec3(1.0, 0.80, 0.50) * uLamps.x * (1.6 + 7.0 * pow(face, 6.0));
  } else if (vPaint.a < 0.6) totalEmissiveRadiance += vec3(1.0, 0.045, 0.02) * (0.9 * uLamps.x + 2.6 * uLamps.y) * (0.5 + 0.9 * face);
  else totalEmissiveRadiance += diffuseColor.rgb * vec3(1.0, 0.82, 0.55) * 0.22 * uLamps.x;
}
`;
/** The sky in its paint and its chrome; and where it sees none of it, darkness. */
const LIT = /* glsl */ `
#include <lights_fragment_end>
#ifdef DY_AIR
{
  float open_ = vLook.w;
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 v = normalize(uCam - vDyWorld);
  vec3 r = reflect(-v, n);
  float gloss = 1.0 - smoothstep(0.24, 0.62, roughnessFactor);
  float film = 0.04 + 0.72 * pow(1.0 - saturate(dot(n, v)), 5.0);
  // A house that keeps the sun from it keeps some of the sky from it as well: as with him who sits on it (dyAbove in skin.ts).
  float past = 1.0;
  #ifdef DY_CAST
  past = dyCastStill(vDyWorld + uSunDir * 0.08, uSunDir);
  #endif
  float above = mix(mix(0.62, 1.0, past), 1.0, uNight);
  // What the ground and the walls send back, warm: every wall has the same (dyBack in land.ts), or it stands beside them as if the sea were under it.
  vec3 back = uSun * (max(uSunDir.y, 0.0) * 0.80 + 0.09) * vec3(0.360, 0.290, 0.200) * (0.62 - 0.38 * n.y) * (0.25 + 0.75 * above);
  // The scene's own soft light has the lamps in it that light the camera's man: this one stands under others.
  reflectedLight.indirectDiffuse = material.diffuseColor * (dySky(n, 1.0) * above + back + uStreet * (0.50 + 0.24 * n.y)) * (0.12 + 0.88 * open_);
  reflectedLight.directDiffuse *= mix(1.0, smoothstep(0.0, 0.42, open_), 0.75);
  // What it mirrors: the sky, a street under it, and a dark line where the houses and the hills stand.
  vec3 s = dySky(vec3(r.x, abs(r.y) * 0.96 + 0.02, r.z), 0.02 + 0.62 * roughnessFactor);
  vec3 street = uBounce * vec3(1.05, 0.98, 0.88) + uSun * 0.10 * max(uSunDir.y, 0.0);
  s = mix(street * (0.55 + 0.45 * smoothstep(0.0, -0.8, r.y)), s, smoothstep(-0.10, 0.10, r.y));
  s *= 1.0 - 0.38 * exp(-r.y * r.y * 60.0) * (1.0 - roughnessFactor);
  s += uStreet * (0.12 + 2.6 * pow(saturate(r.y), 14.0));
  float seen = mix(open_ * open_, open_, 0.4);
  reflectedLight.indirectSpecular += s * film * gloss * seen * (1.0 - metalnessFactor);
  reflectedLight.indirectSpecular += s * diffuseColor.rgb * metalnessFactor * (0.10 + 0.90 * seen);
  reflectedLight.directSpecular *= 0.25 + 0.75 * seen;
  #if NUM_DIR_LIGHTS > 0
  // Fifty coats of wax: a small sun of its own on top of the paint.
  vec3 h = normalize(uSunDir + v);
  reflectedLight.directSpecular += directLight.color * 0.55 * pow(saturate(dot(n, h)), 900.0) * step(0.0, dot(n, uSunDir)) * gloss * seen;
  #endif
}
#endif
`;

type Coat = { tint: THREE.Color; lamps: THREE.Vector2; street: THREE.Vector3 };

function skin(near: boolean, { tint, lamps, street }: Coat, map: THREE.Texture): THREE.MeshStandardMaterial {
  const m = new THREE.MeshStandardMaterial({ color: 0xffffff, roughness: 1, metalness: 1 });
  m.name = `moped ${near ? "near" : "far"}`;
  if (near) m.defines = { ...m.defines, MOPED_NEAR: "" };
  m.onBeforeCompile = (s) => {
    s.uniforms.uTint = { value: tint };
    s.uniforms.uLamps = { value: lamps };
    s.uniforms.uStreet = { value: street };
    s.uniforms.uGrain = { value: map };
    s.vertexShader = s.vertexShader.replace("#include <common>", VERT_PARS).replace("#include <begin_vertex>", VERT);
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", FRAG_PARS)
      .replace("#include <color_fragment>", PAINT)
      .replace("#include <roughnessmap_fragment>", ROUGH)
      .replace("#include <metalnessmap_fragment>", "")
      .replace("#include <normal_fragment_maps>", `#include <normal_fragment_maps>\n${METAL}`)
      .replace("#include <emissivemap_fragment>", GLOW)
      .replace("#include <lights_fragment_end>", LIT);
  };
  m.customProgramCacheKey = () => `dyning-moped-${near ? 1 : 0}`;
  dress(m);
  receives(m, true);
  m.userData.dressed = true;
  return m;
}

/** What its nodes are called in the file. */
const PARTS = ["body", "fork", "wheel_front", "wheel_rear", "stand", "strap", "far"] as const;
type PartName = (typeof PARTS)[number];

export type MopedBody = {
  /** Put this where the world is. It is moved by `pose`. */
  readonly root: THREE.Group;
  /** A board hangs on this: nose ahead, its deck away from the machine, its middle at nought. */
  readonly rack: THREE.Group;
  /** As it stands or goes now. `eye`: who looks. `lit`: how much its lamps are on, 0..1. */
  pose(q: Readonly<MopedPose>, eye: Readonly<V3>, lit: number): void;
  tint(hex: string): void;
  /** What the lamps of the street give a white thing there: linear. */
  street(c: Readonly<V3>): void;
  /** Is there a board in the rack. */
  strap(on: boolean): void;
  dispose(): void;
};

export type MopedKit = {
  make(tint: string): MopedBody;
  dispose(): void;
};

const X = new THREE.Vector3(1, 0, 0);
const STEM = new THREE.Vector3(0, Math.cos(MACHINE.rake), -Math.sin(MACHINE.rake));

export function createMopedKit(gltf: Model): MopedKit {
  const shapes = new Map<PartName, THREE.BufferGeometry>();
  const places = new Map<PartName, THREE.Vector3>();
  let axis = new THREE.Vector3(1, 0, 0);
  let turn = 1.4;
  for (const name of PARTS) {
    const o = gltf.scene.getObjectByName(name) as THREE.Mesh | undefined;
    if (!o?.isMesh) throw new Error(`dyning: this moped has no ${name}`);
    const g = o.geometry;
    if (g.attributes.color) {
      g.setAttribute("aPaint", g.attributes.color);
      g.setAttribute("aLook", g.attributes._look);
      g.deleteAttribute("color");
      g.deleteAttribute("_look");
    }
    shapes.set(name, g);
    places.set(name, o.position.clone());
    if (name === "stand") {
      const e = o.userData as { axis?: number[]; turn?: number };
      if (e.axis) axis = new THREE.Vector3(...(e.axis as [number, number, number]));
      if (e.turn) turn = e.turn;
    }
    (o.material as THREE.Material).dispose();
  }
  const map = grain();
  const made = new Set<MopedBody>();

  function make(hex: string): MopedBody {
    const colour = new THREE.Color();
    const lamps = new THREE.Vector2();
    const street = new THREE.Vector3();
    const coat = { tint: colour, lamps, street };
    const near = skin(true, coat, map);
    const far = skin(false, coat, map);
    const root = new THREE.Group();
    root.name = "moped";
    const close = new THREE.Group();
    const part = (name: PartName, m: THREE.Material, on: THREE.Object3D): THREE.Mesh => {
      const o = new THREE.Mesh(shapes.get(name), m);
      o.name = name;
      o.position.copy(places.get(name)!);
      o.castShadow = true;
      o.receiveShadow = false;
      on.add(o);
      return o;
    };
    part("body", near, close);
    const fork = part("fork", near, close);
    const front = part("wheel_front", near, fork);
    const back = part("wheel_rear", near, close);
    const stand = part("stand", near, close);
    const strap = part("strap", near, close);
    strap.visible = false;
    const off = part("far", far, root);
    root.add(close);
    const rack = new THREE.Group();
    rack.position.set(...(MACHINE.board as unknown as [number, number, number]));
    rack.rotation.z = -Math.PI / 2;
    root.add(rack);
    const y0 = front.position.y;
    const y1 = back.position.y;
    root.rotation.order = "YXZ";
    const it: MopedBody = {
      root,
      rack,
      pose(q, eye, lit) {
        root.position.set(q.p[0], q.p[1], q.p[2]);
        root.rotation.set(-q.pitch, q.yaw, q.lean);
        const d = Math.hypot(q.p[0] - eye[0], q.p[1] - eye[1], q.p[2] - eye[2]);
        root.visible = d < GONE;
        // A little further when it goes than when it comes, so that it never flickers between the two.
        const isNear = d < FAR + (close.visible ? 1 : -1);
        close.visible = isNear;
        off.visible = !isNear;
        lamps.set(lit, lit > 0 || q.state === "ride" ? q.brake : 0);
        if (!isNear) return;
        fork.quaternion.setFromAxisAngle(STEM, -q.steer);
        front.quaternion.setFromAxisAngle(X, q.rolled[0]);
        back.quaternion.setFromAxisAngle(X, q.rolled[1]);
        front.position.y = y0 + q.dive[0];
        back.position.y = y1 + q.dive[1];
        const up = 1 - q.stand;
        stand.quaternion.setFromAxisAngle(axis, turn * up * up * (3 - 2 * up));
      },
      tint(h) {
        colour.set(h);
      },
      street(c) {
        street.set(c[0], c[1], c[2]);
      },
      strap(on) {
        strap.visible = on;
      },
      dispose() {
        root.removeFromParent();
        near.dispose();
        far.dispose();
        made.delete(it);
      },
    };
    it.tint(hex);
    made.add(it);
    return it;
  }

  return {
    make,
    dispose() {
      for (const m of [...made]) m.dispose();
      for (const g of shapes.values()) g.dispose();
      map.dispose();
    },
  };
}

// ------------------------------------------------------- the light on the road --

const LONG = 13;
const ACROSS = 7;

export type MopedLight = {
  readonly mesh: THREE.Mesh;
  /** `floor`: how high the ground is there, looking down from h. `lit` 0 is off. */
  update(q: Readonly<MopedPose>, lit: number, floor: (x: number, z: number, h: number) => number): void;
  dispose(): void;
};

/** A cloth of light that lies on whatever is in front of it. */
export function createMopedLight(): MopedLight {
  const g = new THREE.BufferGeometry();
  const n = LONG * ACROSS;
  const place = new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage);
  const uv = new Float32Array(n * 2);
  const ix: number[] = [];
  for (let j = 0; j < LONG; j++)
    for (let i = 0; i < ACROSS; i++) {
      uv[(j * ACROSS + i) * 2] = i / (ACROSS - 1);
      uv[(j * ACROSS + i) * 2 + 1] = j / (LONG - 1);
      if (i && j) {
        const a = (j - 1) * ACROSS + i - 1;
        ix.push(a, a + ACROSS, a + 1, a + 1, a + ACROSS, a + ACROSS + 1);
      }
    }
  g.setAttribute("position", place);
  g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
  g.setIndex(ix);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
  const uLit = { value: 0 };
  const m = new THREE.ShaderMaterial({
    uniforms: { uLit, uCam: air.uCam },
    transparent: true,
    depthWrite: false,
    blending: THREE.AdditiveBlending,
    side: THREE.DoubleSide,
    polygonOffset: true,
    polygonOffsetFactor: -4,
    polygonOffsetUnits: -8,
    vertexShader: "varying vec2 vUv; varying vec3 vAt; void main() { vUv = uv; vAt = position; gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0); }",
    fragmentShader: /* glsl */ `
      varying vec2 vUv; varying vec3 vAt; uniform float uLit; uniform vec3 uCam;
      void main() {
        float x = (vUv.x - 0.5) * 2.0;
        float y = vUv.y;
        // Brightest some metres ahead, soft on every side, with the ribs of the glass in it.
        float along = smoothstep(0.0, 0.16, y) * pow(1.0 - y, 1.35);
        float across = exp(-x * x * 3.4) * (1.0 - smoothstep(0.82, 1.0, abs(x)));
        float ribs = 0.93 + 0.07 * cos(x * 46.0);
        float k = along * across * ribs * uLit * 0.62;
        gl_FragColor = vec4(vec3(1.0, 0.78, 0.46) * k * exp(-distance(vAt, uCam) * 0.012), 1.0);
      }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.name = "moped light";
  mesh.frustumCulled = false;
  mesh.renderOrder = 3;
  mesh.visible = false;
  mesh.castShadow = false;
  return {
    mesh,
    update(q, lit, floor) {
      uLit.value = lit;
      mesh.visible = lit > 0.01;
      if (!mesh.visible) return;
      const a = q.yaw - q.steer * 0.85;
      const s = Math.sin(a);
      const c = Math.cos(a);
      const x0 = q.p[0] + Math.sin(q.yaw) * MACHINE.lamp[2];
      const z0 = q.p[2] + Math.cos(q.yaw) * MACHINE.lamp[2];
      const reach = 15 + 6 * Math.max(-0.4, Math.min(0.4, q.pitch));
      const p = place.array as Float32Array;
      for (let j = 0; j < LONG; j++) {
        const t = j / (LONG - 1);
        const f = 0.7 + reach * t ** 1.25;
        const wide = 0.55 + f * 0.27;
        const over = q.p[1] + 1.3;
        for (let i = 0; i < ACROSS; i++) {
          const w = ((i / (ACROSS - 1)) * 2 - 1) * wide - q.lean * f * 0.25;
          const o = (j * ACROSS + i) * 3;
          const x = x0 + s * f + c * w;
          const z = z0 + c * f - s * w;
          let h = floor(x, z, over);
          if (!Number.isFinite(h)) h = q.p[1];
          // Up a wall it does not go: there it is cut off.
          h = Math.max(q.p[1] - 0.4 - f * 0.45, Math.min(q.p[1] + 0.5 + f * 0.35, h));
          p[o] = x;
          p[o + 1] = h + 0.035;
          p[o + 2] = z;
        }
      }
      place.needsUpdate = true;
    },
    dispose() {
      g.dispose();
      m.dispose();
      mesh.removeFromParent();
    },
  };
}

// --------------------------------------------------------- the smoke and the dust --

const PUFFS = 44;
export type MopedSmoke = {
  readonly points: THREE.Points;
  /** A cough of it: how much, 0..1. `dust` is what a wheel throws up on a dry road. */
  puff(at: Readonly<V3>, v: Readonly<V3>, much: number, dust?: boolean): void;
  update(dt: number): void;
  dispose(): void;
};

/** Blue, thin, and gone in two seconds: a drop too much oil. */
export function createMopedSmoke(): MopedSmoke {
  const g = new THREE.BufferGeometry();
  const at = new THREE.BufferAttribute(new Float32Array(PUFFS * 3), 3).setUsage(THREE.DynamicDrawUsage);
  /** How old, 0..1; how much; and 1 when it is dust. */
  const age = new THREE.BufferAttribute(new Float32Array(PUFFS * 3).fill(9), 3).setUsage(THREE.DynamicDrawUsage);
  g.setAttribute("position", at);
  g.setAttribute("aAge", age);
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
  const uHigh = { value: 900 };
  const m = new THREE.ShaderMaterial({
    uniforms: { uSkyUp: air.uSkyUp, uSun: air.uSun, uHigh },
    transparent: true,
    depthWrite: false,
    vertexShader: /* glsl */ `
      attribute vec3 aAge; varying float vK; varying float vTurn; varying float vDust; uniform float uHigh;
      void main() {
        vec4 q = viewMatrix * vec4(position, 1.0);
        gl_Position = projectionMatrix * q;
        float t = clamp(aAge.x, 0.0, 1.0);
        vDust = aAge.z;
        vK = aAge.x >= 1.0 ? 0.0 : aAge.y * smoothstep(0.0, 0.08, t) * (1.0 - t) * (1.0 - t);
        vTurn = position.x * 7.0 + aAge.y * 40.0;
        gl_PointSize = vK <= 0.0 ? 0.0 : (0.07 + (0.55 + 0.5 * vDust) * sqrt(t)) * projectionMatrix[1][1] * uHigh * 0.5 / max(0.3, -q.z);
      }`,
    fragmentShader: /* glsl */ `
      varying float vK; varying float vTurn; varying float vDust; uniform vec3 uSkyUp; uniform vec3 uSun;
      void main() {
        vec2 q = gl_PointCoord * 2.0 - 1.0;
        float r = length(q);
        float a = atan(q.y, q.x);
        float edge = 0.80 + 0.12 * sin(a * 3.0 + vTurn) + 0.08 * sin(a * 5.0 - vTurn * 1.7);
        float k = vK * smoothstep(edge, 0.0, r);
        if (k < 0.004) discard;
        vec3 smoke = uSkyUp * vec3(0.72, 0.74, 0.80) + uSun * vec3(0.24, 0.25, 0.29);
        vec3 dust = uSkyUp * vec3(0.52, 0.44, 0.34) + uSun * vec3(0.30, 0.24, 0.16);
        gl_FragColor = vec4(mix(smoke, dust, vDust), k * mix(0.55, 0.42, vDust));
      }`,
  });
  const points = new THREE.Points(g, m);
  points.name = "moped smoke";
  points.frustumCulled = false;
  points.visible = false;
  points.onBeforeRender = (r) => {
    uHigh.value = r.getRenderTarget()?.height ?? r.domElement.height;
  };
  const vel = new Float32Array(PUFFS * 3);
  const life = new Float32Array(PUFFS).fill(1);
  let next = 0;
  let left = 0;
  return {
    points,
    puff(p, v, much, dust = false) {
      const i = next;
      next = (next + 1) % PUFFS;
      const w = Math.sin(i * 12.9898) * 43758.5453;
      const r = w - Math.floor(w);
      for (let k = 0; k < 3; k++) (at.array as Float32Array)[i * 3 + k] = p[k];
      vel[i * 3] = v[0] + (r - 0.5) * 0.5;
      vel[i * 3 + 1] = 0.16 + 0.25 * r;
      vel[i * 3 + 2] = v[2] + (((r * 7.3) % 1) - 0.5) * 0.5;
      const a = age.array as Float32Array;
      a[i * 3] = 0;
      a[i * 3 + 1] = much;
      a[i * 3 + 2] = dust ? 1 : 0;
      life[i] = 1.1 + 1.1 * r;
      left = 3;
    },
    update(dt) {
      left -= dt;
      points.visible = left > 0;
      if (!points.visible) return;
      const p = at.array as Float32Array;
      const a = age.array as Float32Array;
      for (let i = 0; i < PUFFS; i++) {
        if (a[i * 3] >= 1) continue;
        a[i * 3] = Math.min(1, a[i * 3] + dt / life[i]);
        const slow = Math.exp(-2.6 * dt);
        for (let k = 0; k < 3; k++) p[i * 3 + k] += vel[i * 3 + k] * dt;
        vel[i * 3] *= slow;
        vel[i * 3 + 2] *= slow;
      }
      at.needsUpdate = age.needsUpdate = true;
    },
    dispose() {
      g.dispose();
      m.dispose();
      points.removeFromParent();
    },
  };
}

// ---------------------------------------------------------- all of them together --

/** What the stage is told: `Mopeds` in sim/moped/yard.ts is one. */
export type MopedsSeen = {
  readonly all: readonly MopedSeen[];
  /** How far between the last two steps the picture is, 0..1. */
  between(): number;
  /** The highest thing at x, z that is not over h: for the light on the road. */
  floor(x: number, z: number, h: number): number;
  /** Told by the picture, the first time it shows them: before that nobody can borrow one. */
  drawn?: boolean;
};

export type MopedsView = {
  readonly group: THREE.Group;
  /** Once a frame. `night` 0..1 (Light.night), `events` this frame's. */
  update(dt: number, seen: MopedsSeen | null, events: readonly RideEvent[], eye: Readonly<V3>, night: number): void;
  dispose(): void;
};

/** What goes for smoke, seconds: from the start on it coughs, then it clears its throat, then it runs. */
const COUGHS = 0.75;
const WARMING = 9;

/**
 * Every moped of the island, wherever it stands, and what the one that runs
 * trails behind it. `lamps`: what the street lamps give a white thing
 * somewhere (LandView.lampAt).
 */
export function createMopedsView(gltf: Model, lamps?: (p: V3, out: V3) => V3): MopedsView {
  const kit = createMopedKit(gltf);
  const light = createMopedLight();
  const smoke = createMopedSmoke();
  const group = new THREE.Group();
  group.name = "mopeds";
  group.userData.casts = 0;
  group.add(light.mesh, smoke.points);
  const bodies = new Map<string, { body: MopedBody; lit: number; street: V3; wait: number }>();
  // The first of them is made at once and waits: so its programs can be made before anybody looks (`rehearse` in stage.ts).
  let spare: MopedBody | null = kit.make("#ffffff");
  spare.root.visible = false;
  group.add(spare.root);
  group.userData.casts++;
  const spot: V3 = [0, 0, 0];
  const glow: V3 = [0, 0, 0];
  const back: V3 = [0, 0, 0];
  /** Since the engine caught, s; and until the next puff, of smoke and of dust. */
  let warm = 99;
  let next = 0;
  let dry = 0;

  /** What comes out behind the one that runs. */
  function trails(dt: number, q: Readonly<MopedPose>): void {
    warm += dt;
    const s = Math.sin(q.yaw);
    const c = Math.cos(q.yaw);
    next -= dt;
    // Thick at first, a breath of it while it is cold, and again whenever it has to pull.
    const pulls = q.gas > 0.5 && Math.abs(q.speed) < 6 ? 0.34 : 0;
    const much = warm < COUGHS ? 0.95 - 0.5 * (warm / COUGHS) : Math.max(pulls, warm < WARMING ? 0.22 : 0.07);
    if (next <= 0) {
      next = warm < COUGHS ? 0.055 : pulls ? 0.11 : 0.3;
      onIt(q, MACHINE.smoke, spot);
      const push = 0.5 + 0.9 * q.gas;
      back[0] = q.v[0] * 0.45 - s * push;
      back[2] = q.v[2] * 0.45 - c * push;
      smoke.puff(spot, back, much);
    }
    dry -= dt;
    const loose = q.on === "earth" || q.on === "sand" ? 1 : q.on === "leaf" ? 0.25 : q.on === "stone" ? 0.12 : 0;
    const dust = loose * Math.min(1, Math.max(0, Math.abs(q.speed) - 3) / 8 + Math.abs(q.slip) * 2) * (q.air > 0 || q.wet > 0 ? 0 : 1);
    if (dry <= 0 && dust > 0.05) {
      dry = 0.06;
      spot[0] = q.p[0] - s * 0.75;
      spot[1] = q.p[1] + 0.12;
      spot[2] = q.p[2] - c * 0.75;
      back[0] = q.v[0] * 0.25;
      back[2] = q.v[2] * 0.25;
      smoke.puff(spot, back, dust * 0.8, true);
    }
  }

  return {
    group,
    update(dt, seen, events, eye, night) {
      // For benches: whoever has the picture can get at them.
      group.userData.seen = seen;
      if (seen && seen.drawn === false) seen.drawn = true;
      const k = seen ? seen.between() : 0;
      const dark = Math.min(1, Math.max(0, (night - 0.3) / 0.35));
      for (const e of events) if (e.k === "moped" && e.did === "start") warm = next = 0;
      let runs = false;
      for (const one of seen?.all ?? []) {
        let it = bodies.get(one.id);
        if (!it) {
          const body = spare ?? kit.make(one.tint);
          if (!spare) group.userData.casts++;
          spare = null;
          body.tint(one.tint);
          group.add(body.root);
          bodies.set(one.id, (it = { body, lit: 0, street: [0, 0, 0], wait: 0 }));
        }
        const q = one.look(k);
        const want = one.runs ? dark : 0;
        it.lit += (want - it.lit) * Math.min(1, 7 * dt);
        if (it.lit < 0.004) it.lit = 0;
        // Which lamps it stands under is asked for now and then; the one he sits on goes from one to the next.
        it.wait -= dt;
        if (lamps && night > 0 && (one.runs || it.wait <= 0)) {
          it.wait = 0.5;
          spot[0] = q.p[0];
          spot[1] = q.p[1] + 0.8;
          spot[2] = q.p[2];
          lamps(spot, glow);
          for (let i = 0; i < 3; i++) it.street[i] = glow[i];
        } else if (night <= 0) it.street.fill(0);
        it.body.street(it.street);
        it.body.pose(q, eye, it.lit);
        it.body.strap(one.loaded);
        if (one.runs) {
          runs = true;
          if (dt > 0) trails(dt, q);
          light.update(q, it.lit, seen!.floor);
        }
      }
      if (!runs) light.mesh.visible = false;
      smoke.update(dt);
    },
    dispose() {
      light.dispose();
      smoke.dispose();
      kit.dispose();
      group.removeFromParent();
    },
  };
}
