/**
 * lib/dyning/sea/sea.ts for the GPU: the same sums in the same order, so
 * the water on the screen is the water under the board. Change one,
 * change the other.
 */
import * as THREE from "three";
import type { World } from "./field";
import { PROFILE_H, PROFILE_W, SIGMA_MAX, profiles } from "./profile";
import { CROSS_SEAS, TAU } from "./sea";

const f = (v: number): string => {
  const s = String(v);
  return /[.e]/.test(s) ? s : `${s}.0`;
};

const crossGlsl = CROSS_SEAS.map(([len, amp, deg], i) => {
  const k = TAU / len;
  const r = (deg * Math.PI) / 180;
  const dx = Math.sin(r);
  const dz = -Math.cos(r);
  return `{ float ph = ${f(k)} * (${f(dx)} * q.x + ${f(dz)} * q.y) - uCross.${"xyz"[i]}; float A = ${f(amp)} * open; float sn = A * sin(ph);
      w.p.y += A * cos(ph); w.p.x -= ${f(dx)} * sn; w.p.z -= ${f(dz)} * sn; }`;
}).join("\n    ");

export const SEA_GLSL = /* glsl */ `
#ifndef DY_SEA
#define DY_SEA
uniform highp sampler2D uFieldT;
uniform highp sampler2D uFieldB;
uniform highp sampler2D uFieldG;
uniform highp sampler2D uPlunge;
uniform highp sampler2D uSpill;
uniform highp sampler2D uPlungeSlope;
uniform highp sampler2D uSpillSlope;
uniform float uSize; uniform float uPeriod; uniform float uWaveT; uniform float uWaveK; uniform vec3 uCross;

struct DyWater { vec3 p; vec2 n; float s; float sigma; float B; float H; float K; float F; float W; float c; float k; float foam; float thick; float depth; };

float dySm(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }

// The arrival time needs every bit it has: blended by hand from whole floats.
float dyArrival(vec2 q) {
  float N = float(textureSize(uFieldT, 0).x);
  vec2 u = clamp((q / uSize + 0.5) * N - 0.5, 0.0, N - 1.0);
  vec2 i = min(floor(u), N - 2.0); vec2 fr = u - i; ivec2 o = ivec2(i);
  float a = texelFetch(uFieldT, o, 0).r; float b = texelFetch(uFieldT, o + ivec2(1, 0), 0).r;
  float c = texelFetch(uFieldT, o + ivec2(0, 1), 0).r; float d = texelFetch(uFieldT, o + ivec2(1, 1), 0).r;
  return mix(mix(a, b, fr.x), mix(c, d, fr.x), fr.y);
}
float dyDepth(vec2 q) { return -textureLod(uFieldB, q / uSize + 0.5, 0.0).g; }

float dySetSize(float k) {
  float inSet = 0.5 + 0.5 * cos(${f(TAU)} * k / 7.0);
  return 0.8 + 0.2 * inSet + 0.045 * sin(k * 2.399) + 0.03 * sin(k * 1.113 + 0.6);
}
float dyWobble(float k, vec2 q) {
  return 0.16 * sin(q.x * 0.021 + q.y * 0.013 + k * 2.1) + 0.1 * sin(q.x * -0.037 + q.y * 0.044 + k * 4.7) + 0.06 * sin(k * 3.3);
}
float dyWidth(float B, float H, float c) {
  float swell = 0.145 * c * uPeriod;
  float steep = max(0.9, H * 1.02);
  float t = B < 3.0 ? dySm(-1.0, -0.12, B) : 1.0 - dySm(3.0, 5.0, B);
  return swell + (min(swell, steep) - swell) * t;
}
float dyHollow(float K, float H) { return dySm(0.28, 0.62, K) * dySm(1.1, 2.4, H); }

DyWater dyState(vec2 q) {
  DyWater w;
  float T = dyArrival(q);
  vec2 uv = q / uSize + 0.5;
  vec4 G = textureLod(uFieldG, uv, 0.0);
  vec4 Q = textureLod(uFieldB, uv, 0.0);
  float g = length(G.xy) + 1e-6;
  w.n = G.xy / g;
  w.c = g * 25.0;
  vec2 past = q - clamp(q, -0.5 * uSize, 0.5 * uSize);
  float tau = (uWaveT - T - dot(past, w.n) / w.c) / uPeriod;
  float kk = floor(tau + 0.5);
  w.k = uWaveK + kk;
  w.s = -(tau - kk) * uPeriod * w.c;
  w.H = G.z * dySetSize(w.k);
  // Near the crest the state is read where the crest is: see sea.ts.
  vec2 lq = q - w.n * (w.s * (1.0 - dySm(0.4, 1.15, abs(w.s) / max(0.9, w.H * 1.02))));
  float B = textureLod(uFieldB, lq / uSize + 0.5, 0.0).r;
  w.B = clamp(B + dyWobble(w.k, lq) * dySm(-0.75, -0.2, B) * (1.0 - dySm(1.6, 3.0, B)), -1.0, 5.0);
  w.K = dyHollow(G.w, w.H);
  w.F = Q.b;
  w.W = dyWidth(w.B, w.H, w.c);
  w.sigma = w.s / w.W;
  w.depth = -Q.g;
  return w;
}

vec2 dyShapeUv(float sigma, float B) {
  float a = min(1.0, abs(sigma) / ${f(SIGMA_MAX)});
  float u = 0.5 + 0.5 * sign(sigma) * sqrt(a);
  return vec2((u * ${f(PROFILE_W - 1)} + 0.5) / ${f(PROFILE_W)}, ((clamp(B, -1.0, 5.0) + 1.0) * ${f((PROFILE_H - 1) / 6)} + 0.5) / ${f(PROFILE_H)});
}
vec4 dyShape(float sigma, float B, float K) {
  vec2 uv = dyShapeUv(sigma, B);
  return mix(textureLod(uSpill, uv, 0.0), textureLod(uPlunge, uv, 0.0), K);
}
// How fast reach and height change with sigma: for normals.
vec2 dyShapeSlope(float sigma, float B, float K) {
  vec2 uv = dyShapeUv(sigma, B);
  return mix(textureLod(uSpillSlope, uv, 0.0).rg, textureLod(uPlungeSlope, uv, 0.0).rg, K);
}

DyWater dyAt(vec2 q) {
  DyWater w = dyState(q);
  vec4 sh = dyShape(clamp(w.sigma, -${f(SIGMA_MAX)}, ${f(SIGMA_MAX)}), w.B, w.K);
  float reach = sh.x * w.H;
  w.p = vec3(q.x + w.n.x * reach, sh.y * w.H, q.y + w.n.y * reach);
  float open = dySm(1.5, 14.0, w.depth) * (1.0 - 0.65 * dySm(-0.7, 0.0, w.B) * dySm(3.0, 1.2, abs(w.sigma)));
  if (open > 0.001) {
    ${crossGlsl}
  }
  w.foam = sh.w;
  w.thick = sh.z * w.H;
  return w;
}
#endif
`;

export type SeaUniforms = {
  uFieldT: THREE.IUniform<THREE.DataTexture>;
  uFieldB: THREE.IUniform<THREE.DataTexture>;
  uFieldG: THREE.IUniform<THREE.DataTexture>;
  uPlunge: THREE.IUniform<THREE.DataTexture>;
  uSpill: THREE.IUniform<THREE.DataTexture>;
  uPlungeSlope: THREE.IUniform<THREE.DataTexture>;
  uSpillSlope: THREE.IUniform<THREE.DataTexture>;
  uSize: THREE.IUniform<number>;
  uPeriod: THREE.IUniform<number>;
  uWaveT: THREE.IUniform<number>;
  uWaveK: THREE.IUniform<number>;
  uCross: THREE.IUniform<THREE.Vector3>;
};

const half = THREE.DataUtils.toHalfFloat;

function halfTexture(n: number, m: number, fill: (i: number, out: number[]) => void): THREE.DataTexture {
  const data = new Uint16Array(n * m * 4);
  const px = [0, 0, 0, 0];
  for (let i = 0; i < n * m; i++) {
    fill(i, px);
    data[i * 4] = half(px[0]);
    data[i * 4 + 1] = half(px[1]);
    data[i * 4 + 2] = half(px[2]);
    data[i * 4 + 3] = half(px[3]);
  }
  const t = new THREE.DataTexture(data, n, m, THREE.RGBAFormat, THREE.HalfFloatType);
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping;
  t.generateMipmaps = false;
  t.needsUpdate = true;
  return t;
}

/** Put the world and the wave's shape on the GPU. One set of uniforms, shared by everything that draws water. */
export function makeSeaUniforms(world: World): { uniforms: SeaUniforms; setTime(t: number): void; dispose(): void } {
  const arrival = new THREE.DataTexture(world.T.data as Float32Array<ArrayBuffer>, world.T.n, world.T.n, THREE.RedFormat, THREE.FloatType);
  arrival.minFilter = arrival.magFilter = THREE.NearestFilter;
  arrival.generateMipmaps = false;
  arrival.needsUpdate = true;

  const n = world.B.n;
  const m = world.F.n;
  const F = world.F.data;
  const fieldB = halfTexture(n, n, (i, o) => {
    const x = (i % n) >> 1;
    const y = Math.floor(i / n) >> 1;
    o[0] = world.B.data[i];
    o[1] = world.height.data[i];
    o[2] = F[y * m + x];
    o[3] = 0;
  });
  const fieldG = halfTexture(m, m, (i, o) => {
    o[0] = world.gx.data[i];
    o[1] = world.gz.data[i];
    o[2] = world.H.data[i];
    o[3] = world.K.data[i];
  });
  const tabs = profiles();
  const table = (tab: Float32Array) =>
    halfTexture(PROFILE_W, PROFILE_H, (i, o) => {
      for (let c = 0; c < 4; c++) o[c] = tab[i * 4 + c];
    });
  const slopeTable = (tab: Float32Array) =>
    halfTexture(PROFILE_W, PROFILE_H, (i, o) => {
      o[0] = tab[i * 2];
      o[1] = tab[i * 2 + 1];
      o[2] = o[3] = 0;
    });
  const plunge = table(tabs.plunge);
  const spill = table(tabs.spill);
  const plungeSlope = slopeTable(tabs.plungeSlope);
  const spillSlope = slopeTable(tabs.spillSlope);

  const uniforms: SeaUniforms = {
    uFieldT: { value: arrival },
    uFieldB: { value: fieldB },
    uFieldG: { value: fieldG },
    uPlunge: { value: plunge },
    uSpill: { value: spill },
    uPlungeSlope: { value: plungeSlope },
    uSpillSlope: { value: spillSlope },
    uSize: { value: world.size },
    uPeriod: { value: world.period },
    uWaveT: { value: 0 },
    uWaveK: { value: 0 },
    uCross: { value: new THREE.Vector3() },
  };
  const omega = CROSS_SEAS.map(([len]) => Math.sqrt((9.81 * TAU) / len));
  return {
    uniforms,
    setTime(t) {
      const k = Math.floor(t / world.period);
      uniforms.uWaveK.value = k;
      uniforms.uWaveT.value = t - k * world.period;
      uniforms.uCross.value.set((omega[0] * t) % TAU, (omega[1] * t) % TAU, (omega[2] * t) % TAU);
    },
    dispose() {
      for (const t of [arrival, fieldB, fieldG, plunge, spill, plungeSlope, spillSlope]) t.dispose();
    },
  };
}
