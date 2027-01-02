/**
 * The one material nearly everything in the house wears: a tiling surface
 * from public/house/tex, tinted, lit by the light Cycles baked for it.
 *
 * Four light maps are added up, each with its own knob, so a room's lamps can
 * come on with all their bounced light, without a single live shadow being
 * computed. What goes about, or flaps in the wind, is not in a map: it asks the
 * block of light in the air (meadow.ts) how much of the sun there is where it is.
 */

import * as THREE from "three";
import { AIR, HEAD, LIGHTS } from "./glsl";

export type MaterialSpec = {
  /** Files in public/house/tex, without .webp: colour, and relief. */
  c?: string;
  n?: string;
  color: number[];
  rough?: number;
  metal?: boolean;
  emit?: number[];
  gain?: number;
  wake?: boolean;
  kind?: string;
};

export type LightMaps = {
  lamp?: THREE.Texture;
  aux?: THREE.Texture;
  sky?: THREE.Texture;
  key?: THREE.Texture;
  peaks: Record<string, number>;
};

/** One room's knobs, shared by all its materials. */
export type RoomUniforms = {
  uLampGain: { value: number };
  /** The lamps are baked as warm as they are; this is the bulb you put in. */
  uLampTint: { value: THREE.Color };
  uAuxGain: { value: number };
  uAuxColor: { value: THREE.Color };
  /** The one lamp that has a highlight, and lights what was not baked. */
  uLampPos: { value: THREE.Vector3 };
  /** How much of that one is on, where others are on beside it (0..1). */
  uNear: { value: number };
  uEnv: { value: THREE.CubeTexture | null };
  uEnvGain: { value: number };
  uBoxMin: { value: THREE.Vector3 };
  uBoxMax: { value: THREE.Vector3 };
  uBoxAt: { value: THREE.Vector3 };
};

export type SharedUniforms = Record<string, THREE.IUniform>;

const VERT = /* glsl */ `${HEAD}
in vec3 position; in vec3 normal; in vec2 uv; in vec2 uv1; in vec4 color;
uniform mat4 modelMatrix, viewMatrix, projectionMatrix; uniform mat3 normalMatrix;
// (centroid: on what is thinner than a dot, no guess from beside it)
out vec3 vWorld; centroid out vec3 vNormalW, vTint; out vec2 vUv, vUv1;
void main(){
  vec4 w = modelMatrix * vec4(position, 1.);
  vWorld = w.xyz; vNormalW = normalize(mat3(modelMatrix) * normal);
  vTint = color.rgb; vUv = uv; vUv1 = uv1;
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;

const FRAG = /* glsl */ `${HEAD}
in vec3 vWorld; centroid in vec3 vNormalW, vTint; in vec2 vUv, vUv1;
layout(location = 0) out vec4 outColor;
uniform vec3 cameraPosition;
uniform vec3 uColor; uniform float uRough;
uniform sampler2D uMapC, uMapN;
uniform sampler2D uLamp, uAux, uSky, uKey;
uniform vec4 uPeaks;                       // lamp aux sky key
uniform float uLampGain, uAuxGain, uNear; uniform vec3 uLampTint, uAuxColor; uniform vec3 uLampPos;
uniform samplerCube uEnv; uniform float uEnvGain; uniform vec3 uBoxMin, uBoxMax, uBoxAt;
uniform vec3 uEmit; uniform float uWake;
uniform vec4 uTorch; uniform vec3 uTorchColor;   // the visitor's own light: xyz, strength
uniform sampler2D uFoam; uniform vec4 uSea;      // calm height, strength, time, awake
${LIGHTS}
#ifndef LIGHTMAP
${AIR}
#endif
float lin(float s){ return s * s * (s * .3 + .7) ; }
vec3 bump(vec3 N, vec3 p, vec2 uv, vec3 t){
  vec3 dx = dFdx(p), dy = dFdy(p); vec2 ux = dFdx(uv), uy = dFdy(uv);
  vec3 a = cross(dy, N), b = cross(N, dx);
  vec3 T = a * ux.x + b * uy.x, B = a * ux.y + b * uy.y;
  float s = inversesqrt(max(max(dot(T, T), dot(B, B)), 1e-12));
  return normalize(T * (s * t.x) - B * (s * t.y) + N * t.z);
}
#ifdef SEA
float caustic(vec2 p){
  float t = uTime * .16;
  // two nets of light sliding over each other, seen slightly out of focus
  float a = textureLod(uFoam, p * .23 + vec2(t, t * .7) * .5, 1.6).r;
  float b = textureLod(uFoam, p * .19 + vec2(-t * .8, t * .55) * .5 + .37, 1.6).r;
  return smoothstep(.02, .55, a * b * 1.6 + min(a, b) * .35);
}
#endif
void main(){
  vec3 Ng = normalize(vNormalW); if (!gl_FrontFacing) Ng = -Ng;
  vec3 V = normalize(cameraPosition - vWorld);
  vec3 N = Ng;
  float rough = uRough * .6;
  vec3 albedo = uColor * vTint;
  #ifdef MAP_C
  albedo *= texture(uMapC, vUv).rgb;
  #endif
  #ifdef MAP_N
  vec3 nt = texture(uMapN, vUv).xyz;
  N = bump(Ng, vWorld, vUv, normalize(vec3((nt.xy * 2. - 1.) * BUMP, 1.)));
  rough = clamp(nt.z * uRough, .06, 1.);
  #endif
  // what turns away within one dot has its highlight spread over that dot: an
  // eye, a bell or a nail head far away shines, and does not spark
  vec3 bx = dFdx(Ng), by = dFdy(Ng); float r2 = rough * rough;
  rough = sqrt(sqrt(min(r2 * r2 + min(.5 * (dot(bx, bx) + dot(by, by)), .18), 1.)));

  vec3 toLamp = uLampPos - vWorld; vec3 L = normalize(toLamp);
  // (they share a light map: the one that can go out by itself has the two metres round it)
  float lamps = uLampGain * mix(uNear, 1., smoothstep(1.7, 2.1, length(toLamp)));
  vec3 irr; float sunny = 0.;
  #ifdef LIGHTMAP
  vec3 lamp = texture(uLamp, vUv1).rgb * uPeaks.x * lamps * uLampTint;
  float aux = lin(texture(uAux, vUv1).r) * uPeaks.y * uAuxGain;
  float sky = lin(texture(uSky, vUv1).r) * uPeaks.z;
  float key = lin(texture(uKey, vUv1).r) * uPeaks.w;
  // baked light knows nothing of the fine relief: lean it toward the lamp
  lamp *= clamp(1. + 1.2 * (dot(N, L) - dot(Ng, L)), .3, 1.9);
  key *= clamp(1. + 1.4 * (dot(N, uKeyDir) - dot(Ng, uKeyDir)), .2, 2.);
  irr = lamp + uAuxColor * aux + uSkyLight * sky + uKeyLight * key;
  sunny = clamp(key / max(dot(Ng, uKeyDir), .12), 0., 1.);
  #else
  // not baked: one lamp, and what there is of the day, with the shade in the tint
  float up = N.y * .5 + .5;
  float fall = 1. / (1. + dot(toLamp, toLamp) * .35);
  vec2 day = vWorld.y > -.3 ? air(vWorld) : vec2(0., .2);
  sunny = day.x;
  irr = uSkyLight * day.y * (.35 + .65 * up) + uKeyLight * day.x * max(dot(N, uKeyDir), 0.)
      + vec3(1., .72, .45) * uLampGain * uNear * fall * (max(dot(N, L), 0.) * 2.4 + .35);
  #endif

  // the lantern in the visitor's hand
  vec3 tl = uTorch.xyz - vWorld; float td = dot(tl, tl);
  irr += uTorchColor * uTorch.w * max(dot(N, tl * inversesqrt(td + 1e-4)), 0.) / (1. + td * 1.6);

  #ifdef SEA
  // light that has been through the water: on what lies under it, and thrown
  // up on the ceiling and the walls above
  // (not on the floor's own cut edge, which is outside)
  float under = smoothstep(uSea.x + .02, uSea.x - .05, vWorld.y) * step(vWorld.z, 2.195) * step(2.94, vWorld.y);
  vec2 cp = abs(Ng.y) > .5 ? vWorld.xz : (abs(Ng.x) > .5 ? vWorld.zy : vWorld.xy);
  float ca = caustic(cp);
  irr *= mix(vec3(1.), vec3(.55, .95, 1.) * .9, under);
  irr += vec3(.40, 1., .90) * ca * under * (.10 + .55 * uSea.y) * uLampGain;
  float thrown = smoothstep(4.6, 6.6, vWorld.y) * (Ng.y < -.4 ? 1. : .45);
  irr += vec3(.35, .95, .88) * caustic(cp * .6 + .2) * thrown * .10 * uSea.y * uLampGain;
  #endif

  // seen from along it a surface hides its own fine relief, and mirrors like a smooth one
  vec3 Nm = normalize(mix(Ng, N, mix(.1, 1., smoothstep(.1, .5, dot(Ng, V)))));
  float NV = clamp(dot(Nm, V), 0., 1.);
  float gl = 1. - rough;
  #ifdef METAL
  vec3 F0 = albedo; vec3 diff = albedo * .18;
  #else
  vec3 F0 = vec3(.04); vec3 diff = albedo;
  #endif
  vec3 F = F0 + (max(vec3(gl), F0) - F0) * pow(1. - NV, 5.);
  vec3 col = diff * irr;

  vec3 R = reflect(-V, Nm);
  // the reflection belongs to a room of a known size: bend it to fit
  vec3 inv = 1. / (R + sign(R) * 1e-4 + 1e-6);
  vec3 a = (uBoxMax - vWorld) * inv, b = (uBoxMin - vWorld) * inv;
  vec3 m = max(a, b); float dist = min(min(m.x, m.y), m.z);
  vec3 Rb = mix(R, normalize(vWorld + R * max(dist, 0.) - uBoxAt), step(0., dist));
  vec3 env = textureLod(uEnv, Rb, rough * 6.5).rgb * uEnvGain;
  float seen = clamp(dot(irr, vec3(.4)) * 2.2, 0., 1.);
  col += env * F * seen;

  // a live highlight from the lamp, and one from the sun where the sun gets to
  vec3 H = normalize(L + V); float al = max(rough * rough, .004);
  float nh = max(dot(N, H), 0.); float dd = nh * nh * (al * al - 1.) + 1.;
  float D = al * al / (3.14159 * dd * dd);
  #ifdef LIGHTMAP
  float vis = clamp(dot(texture(uLamp, vUv1).rgb, vec3(1.6)), 0., 1.);
  #else
  float vis = 1.;
  #endif
  col += vec3(1., .78, .5) * F * min(D, 60.) * max(dot(N, L), 0.) * vis * uLampGain * uNear * 2.2 / (1. + dot(toLamp, toLamp) * .5);
  #ifdef OUTDOORS
  vec3 Hs = normalize(uKeyDir + V); float ns = max(dot(N, Hs), 0.); float as = max(al, .012);
  float ds = ns * ns * (as * as - 1.) + 1.;
  vec3 Fs = F0 + (max(vec3(gl), F0) - F0) * pow(1. - max(dot(V, Hs), 0.), 5.);
  col += uKeyLight * Fs * min(as * as / (3.14159 * ds * ds), 24.) * sunny * max(dot(N, uKeyDir), 0.) * .5;
  #endif

  col += uEmit * mix(1., lamps, uWake);
  #ifndef HUNG
  col = fogged(col, vWorld, cameraPosition);
  #endif
  outColor = vec4(col, 1.);
}
`;

let white: THREE.DataTexture | null = null;
export function whiteTexture(): THREE.DataTexture {
  if (!white) {
    white = new THREE.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1);
    white.needsUpdate = true;
  }
  return white;
}
let black: THREE.DataTexture | null = null;
export function blackTexture(): THREE.DataTexture {
  if (!black) {
    black = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
    black.needsUpdate = true;
  }
  return black;
}
let blackCube: THREE.CubeTexture | null = null;
export function blackCubeTexture(): THREE.CubeTexture {
  if (!blackCube) {
    const face = () => {
      const t = new THREE.DataTexture(new Uint8Array([0, 0, 0, 255]), 1, 1);
      t.needsUpdate = true;
      return t;
    };
    blackCube = new THREE.CubeTexture([face(), face(), face(), face(), face(), face()] as unknown as HTMLImageElement[]);
    blackCube.needsUpdate = true;
  }
  return blackCube;
}

export function roomUniforms(): RoomUniforms {
  return {
    uLampGain: { value: 1 },
    uLampTint: { value: new THREE.Color(1, 1, 1) },
    uAuxGain: { value: 1 },
    uAuxColor: { value: new THREE.Color(1, 1, 1) },
    uLampPos: { value: new THREE.Vector3(0, -1e3, 0) }, // (nowhere near: a place without a lamp)
    uNear: { value: 1 },
    uEnv: { value: blackCubeTexture() },
    uEnvGain: { value: 1 },
    uBoxMin: { value: new THREE.Vector3(-60, -20, -60) },
    uBoxMax: { value: new THREE.Vector3(60, 60, 60) },
    uBoxAt: { value: new THREE.Vector3(0, 3, 0) },
  };
}

export type BakedOptions = {
  spec: MaterialSpec;
  name: string;
  surfaces: Map<string, THREE.Texture>;
  maps: LightMaps | null;
  room: RoomUniforms;
  shared: SharedUniforms;
  sea?: boolean;
  /** It stands in the garden, where the sun is. */
  outdoors?: boolean;
  /** The name over the house: it does not fade into the picture behind the garden. */
  hung?: boolean;
};

export function bakedMaterial(o: BakedOptions): THREE.RawShaderMaterial {
  const { spec, surfaces, maps, room, shared } = o;
  const c = spec.c ? surfaces.get(spec.c) : undefined;
  const n = spec.n ? surfaces.get(spec.n) : undefined;
  const defines: Record<string, string | number> = { BUMP: "1.0" };
  if (c) defines.MAP_C = 1;
  if (n) defines.MAP_N = 1;
  if (maps) defines.LIGHTMAP = 1;
  if (spec.metal) defines.METAL = 1;
  if (o.sea) defines.SEA = 1;
  if (o.hung) defines.HUNG = 1;
  if (o.outdoors) defines.OUTDOORS = 1;
  const emit = new THREE.Color(0, 0, 0);
  if (spec.emit) emit.setRGB(spec.emit[0], spec.emit[1], spec.emit[2]).multiplyScalar(spec.gain ?? 1);
  const p = maps?.peaks ?? {};
  const m = new THREE.RawShaderMaterial({
    name: o.name,
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    defines,
    uniforms: {
      ...shared,
      ...room,
      uColor: { value: new THREE.Color().setRGB(spec.color[0], spec.color[1], spec.color[2]) },
      uRough: { value: spec.rough ?? 1 },
      uMapC: { value: c ?? whiteTexture() },
      uMapN: { value: n ?? whiteTexture() },
      uLamp: { value: maps?.lamp ?? blackTexture() },
      uAux: { value: maps?.aux ?? blackTexture() },
      uSky: { value: maps?.sky ?? blackTexture() },
      uKey: { value: maps?.key ?? blackTexture() },
      uPeaks: { value: new THREE.Vector4(p.lamp ?? 0, p.aux ?? 0, p.sky ?? 0, p.key ?? 0) },
      uEmit: { value: emit },
      uWake: { value: spec.wake ? 1 : 0 },
    },
  });
  return m;
}
