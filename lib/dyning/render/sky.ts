/**
 * The sky: air, trade-wind clouds, sun, moon and stars.
 *
 * The clouds are real volumes, marched through once and kept. Doing that for
 * every pixel of every frame would cost more than the rest of the game, so
 * they are drawn a tile at a time into a map of the upper half of the world,
 * from the water, looking out. Two maps take turns: while one is on show the
 * next is being drawn, and then one fades into the other. What they keep is
 * not colour but how much of the sun, of the sky above and of the sea below
 * each cloud sends on, so the colour can follow the hour every frame. And
 * both are slid along with the wind when they are read, so the clouds move
 * smoothly and nothing doubles during a fade.
 *
 * From that the dome is drawn at full sharpness, and, every few frames, a
 * finished picture of the sky with mip levels goes to `air.uSkyMap`: that is
 * what the water mirrors and what distance fades into.
 */
import * as THREE from "three";
import type { Light, QualityTier, V3 } from "../types";
import { air, hour, PAINT_GLSL } from "./light";

type Budget = {
  /** The cloud maps, and the finished one. */
  w: number;
  h: number;
  mapW: number;
  mapH: number;
  /** Tiles across and up. One is drawn a frame. */
  tx: number;
  ty: number;
  /** Steps along a ray, at most. */
  steps: number;
};
const BUDGETS: Record<QualityTier, Budget> = {
  low: { w: 1024, h: 256, mapW: 512, mapH: 128, tx: 8, ty: 4, steps: 72 },
  medium: { w: 2048, h: 512, mapW: 1024, mapH: 256, tx: 16, ty: 8, steps: 96 },
  high: { w: 3072, h: 768, mapW: 1024, mapH: 256, tx: 16, ty: 8, steps: 128 },
};

/** Seconds a map is shown before the next takes over, and how long that takes. */
const FADE_SECONDS = 3;

/** The trade wind: from the east-north-east, km/s. The rows of clouds lie along it. */
const WIND: readonly [number, number] = [-0.0114, 0.0038];

/** What the shaded side of a cloud leans to. */
const SHADE: V3 = [0.98, 0.9, 1.16];

/** Side of the square of clouds that repeats, km. */
const TILE = 28;
/** Cloud bottoms, and the tallest cloud above them, km. */
const BASE = 0.8;
const SPAN = 2.2;
/** The furthest a gap is measured, and how far round a roof is good for, km. */
const GAP = 3;
const ROOF = 0.4;
/** And how far the wind may pull a cloud out of its place: the marcher must know. */
const PULL = 0.3;

// ---------------------------------------------------------------- shaders

const HEAD = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler3D;
#define PI 3.14159265
// The map of the sky: see dySkyUv in light.ts. These two undo each other.
vec3 dirOf(vec2 uv) {
  float e = (exp(uv.y * 2.19722458) - 1.0) * 0.125;
  float y = 1.0 - (1.0 - e) * (1.0 - e);
  float a = (uv.x - 0.5) * 6.2831853, r = sqrt(max(0.0, 1.0 - y * y));
  return vec3(cos(a) * r, y, sin(a) * r);
}
vec2 uvOf(vec3 d) {
  float e = 1.0 - sqrt(max(0.0, 1.0 - clamp(d.y, 0.0, 1.0)));
  return vec2(atan(d.z, d.x + 1e-7) * 0.15915494 + 0.5, log(1.0 + 8.0 * e) * 0.45511961);
}
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec3 hash3(vec3 p) { p = fract(p * vec3(0.1031, 0.1030, 0.0973)); p += dot(p, p.yxz + 33.33); return fract((p.xxy + p.yxx) * p.zyx); }
// Along a ray that leaves the water: how far to a height, and how high at a distance. Kilometres; the world is round.
const float ROUND = 6360.0;
float reach(float y, float h) { float b = ROUND * y; return sqrt(b * b + 2.0 * ROUND * h + h * h) - b; }
float rise(float y, float t) { return t * y + t * t * (1.0 - y * y) / (2.0 * ROUND); }
`;

const FULL_VERT = /* glsl */ `
in vec3 position; out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

/**
 * One slice of the billow noise, which repeats in every direction. x: round
 * puffs with creases between them, three sizes; y: the same, finer; z: a
 * soft drift for bending things.
 */
const BILLOW_FRAG = /* glsl */ `
${HEAD}
in vec2 vUv; out vec4 o;
uniform float uZ;
float puffs(vec3 p, float n) {
  p *= n;
  vec3 i = floor(p), f = p - i;
  float best = 9.0;
  for (int z = -1; z <= 1; z++) for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec3 g = vec3(x, y, z);
    vec3 r = g + 0.15 + 0.7 * hash3(mod(i + g, n) + n * 7.0) - f;
    best = min(best, dot(r, r));
  }
  return clamp(1.0 - best * 1.25, 0.0, 1.0);
}
float soft(vec3 p, float n) {
  p *= n;
  vec3 i = floor(p), f = p - i;
  f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  float v = 0.0;
  for (int k = 0; k < 8; k++) {
    vec3 g = vec3(k & 1, (k >> 1) & 1, k >> 2);
    vec3 w = mix(1.0 - f, f, g);
    v += hash3(mod(i + g, n) + 91.0).x * w.x * w.y * w.z;
  }
  return v;
}
void main() {
  vec3 p = vec3(vUv, uZ);
  float a = puffs(p, 4.0), b = puffs(p + 0.37, 8.0), c = puffs(p + 0.71, 16.0);
  float d = puffs(p + 0.13, 28.0);
  float s = soft(p, 4.0) * 0.55 + soft(p + 0.5, 8.0) * 0.3 + soft(p + 0.2, 16.0) * 0.15;
  o = vec4(a * 0.58 + b * 0.28 + c * 0.14, b * 0.3 + c * 0.42 + d * 0.28, s, 1.0);
}
`;

/** High ice cloud: long combed threads. A tile, drawn once. */
const CIRRUS_FRAG = /* glsl */ `
${HEAD}
in vec2 vUv; out vec4 o;
float vn(vec2 p, vec2 n) {
  p *= n; vec2 i = floor(p), f = p - i; f = f * f * (3.0 - 2.0 * f);
  vec2 j = mod(i + 1.0, n); i = mod(i, n);
  return mix(mix(hash(i + n), hash(vec2(j.x, i.y) + n), f.x), mix(hash(vec2(i.x, j.y) + n), hash(j + n), f.x), f.y);
}
void main() {
  vec2 p = vUv;
  float bend = vn(p, vec2(3, 2)) - 0.5, curl = vn(p + 0.3, vec2(7, 5)) - 0.5;
  vec2 q = vec2(p.x, p.y + 0.16 * bend + 0.035 * curl);
  float where = vn(p + 0.11, vec2(3, 3)) * 0.6 + vn(p + 0.57, vec2(6, 7)) * 0.4;
  float thread = vn(q, vec2(5, 34)) * 0.34 + vn(q + 0.2, vec2(9, 71)) * 0.28 + vn(q + 0.4, vec2(17, 150)) * 0.22 + vn(q + 0.6, vec2(40, 300)) * 0.16;
  float body = smoothstep(0.46, 0.78, where);
  float c = body * smoothstep(0.30, 0.78, thread * 0.75 + body * 0.25);
  o = vec4(c, 0.0, 0.0, 1.0);
}
`;

/**
 * A tile of the cloud map. Out: x sun, y sky from above, z light from below,
 * all already weighed by how much shows; w how much of the sky is hidden.
 */
const CLOUD_FRAG = (steps: number) => /* glsl */ `
${HEAD}
in vec2 vUv; out vec4 o;
uniform sampler3D uBillow;
uniform sampler2D uPlan;
uniform vec3 uToLight;
uniform vec2 uDrift;
uniform vec2 uSize;
uniform float uSeed;
const float BASE = ${BASE.toFixed(3)}, SPAN = ${SPAN.toFixed(3)}, TILE = ${TILE.toFixed(1)}, GAP = ${GAP.toFixed(1)};
const float THICK = 34.0; // how much light a kilometre of cloud stops

// The plan of the clouds: see planClouds. Kilometres; w turns depth under the top into depth under the skin.
vec4 plan(vec3 q) {
  // The wind is stronger higher up: they lean. And it pulls their sides about, or every wall would stand straight.
  vec3 at = vec3(q.x + uDrift.x, q.y, q.z + uDrift.y);
  vec2 pull = textureLod(uBillow, at / 2.3 + 0.4, 1.0).xz - 0.5;
  vec4 w = textureLod(uPlan, (at.xz + vec2(0.26, -0.09) * q.y + pull * vec2(0.42, 0.55)) / TILE, 0.0);
  float steep = w.w * 14.0;
  return vec4(w.x * SPAN, w.y * SPAN, w.z * GAP, inversesqrt(1.0 + steep * steep));
}
float dense(vec3 q, vec4 p, float fine, float mip) {
  float under = p.x - q.y;
  if (under <= 0.0 || q.y < -0.04) return 0.0;
  vec3 at = vec3(q.x + uDrift.x, q.y, q.z + uDrift.y);
  vec3 n = textureLod(uBillow, at / 1.55, mip).xyz;
  // Small ones are rags, big ones are firm.
  float rag = smoothstep(0.55, 0.12, p.x);
  float s = under * p.w - (0.03 + 0.21 * min(p.x, 1.3)) * (1.0 - n.x);
  if (fine > 0.0) {
    float m = textureLod(uBillow, at / 0.37 + n.z * 0.15, mip).y;
    s -= fine * (0.035 + 0.05 * rag) * (1.0 - m);
  }
  float foot = smoothstep(-0.03, 0.09, q.y - 0.20 * (n.z - 0.42));
  return clamp(s / (0.03 + 0.07 * rag), 0.0, 1.0) * foot;
}
float lobe(float c, float g) { float k = 1.0 + g * g - 2.0 * g * c; return (1.0 - g * g) / (k * sqrt(k)); }

void main() {
  vec3 d = dirOf(vUv);
  // Low down the rays run almost level: end where haze has taken everything.
  float tIn = reach(d.y, BASE - 0.03), tOut = min(reach(d.y, BASE + SPAN), 75.0);
  float flatness = max(length(d.xz), 0.05);
  float pixel = 6.2831853 / uSize.x;
  float dice = hash(gl_FragCoord.xy + uSeed);
  float t = tIn + dice * 0.7 * max(0.011, tIn * pixel);
  float through = 1.0;
  vec3 got = vec3(0.0);
  float where = 0.0, seen = 0.0;
  float c = dot(d, uToLight);
  // Forward: the silver edge. Back and around: the white body.
  float p0 = 0.62 * lobe(c, 0.78) + 0.5 * lobe(c, -0.18), p1 = 0.55 * lobe(c, 0.45) + 0.6, p2 = 1.0;
  for (int i = 0; i < ${steps}; i++) {
    if (t > tOut || through < 0.015) break;
    float fine = max(0.011, t * pixel * 1.1);
    vec3 q = vec3(d.x * t, rise(d.y, t) - BASE, d.z * t);
    vec4 p = plan(q);
    if (p.z > fine) { t += p.z / flatness; continue; }
    if (q.y > p.y) { t += ${ROOF.toFixed(2)} / flatness; continue; }
    if (q.y > p.x) { t += fine; continue; }
    float near = clamp(1.4 - t * pixel / 0.03, 0.0, 1.0);
    float mip = max(0.0, log2(t * pixel / 0.016));
    float s = dense(q, p, near, mip);
    if (s > 0.004) {
      // How much cloud lies between here and the light.
      float od = 0.0, far = 0.0;
      for (int k = 0; k < 5; k++) {
        float leg = 0.045 * exp2(float(k) * 1.02);
        vec3 l = q + uToLight * (far + leg * 0.5);
        far += leg;
        od += dense(l, plan(l), k < 2 ? near * 0.7 : 0.0, mip + float(k) * 0.5) * leg;
      }
      od *= THICK;
      float sun = p0 * exp(-od) + 0.50 * p1 * exp(-od * 0.34) + 0.20 * p2 * exp(-od * 0.09);
      // Thin edges facing the light are darker than the body behind them.
      sun *= 1.0 - 0.45 * exp(-s * fine * THICK * 3.0 - od * 1.5) * (0.5 - 0.5 * c);
      float depth = p.x - q.y;
      float tall = clamp(q.y / max(p.x, 0.25), 0.0, 1.0);
      float sky = (0.35 + 0.65 * tall) * mix(1.0, exp(-depth * 1.6), 0.75) + 0.12;
      float sea = (1.0 - tall) * (1.0 - tall) * 0.8 + 0.12;
      float lets = exp(-s * THICK * fine);
      float w = through * (1.0 - lets);
      got += w * vec3(sun, sky, sea);
      where += w * t; seen += w;
      through *= lets;
      t += fine;
    } else t += fine;
  }
  if (seen > 0.0) {
    // What is far off sinks into the haze: the sky behind shows through it.
    float far = where / seen;
    float clear = exp(-far / 34.0) * smoothstep(75.0, 45.0, far);
    got *= clear; through = 1.0 - (1.0 - through) * clear;
  }
  o = vec4(got, 1.0 - through);
}
`;

/** Reading the cloud maps: both slid to where the wind has taken them by now, and lit by the hour. */
const SHOW_GLSL = /* glsl */ `
uniform sampler2D uCloudA, uCloudB, uCirrus;
uniform sampler3D uBillow;
uniform vec2 uSlideA, uSlideB, uHighDrift, uNow;
uniform float uFade, uShown;
uniform vec3 uCloudSun, uCloudSky, uCloudSea, uHighSun;
vec3 slide(vec3 d, vec2 by) {
  float t = reach(d.y, 1.25);
  vec2 p = d.xz * t - by;
  return normalize(vec3(p.x, d.y * t, p.y));
}
vec4 cloudsAt(vec3 d) {
  vec4 a = textureLod(uCloudA, uvOf(slide(d, uSlideA)), 0.0), b = textureLod(uCloudB, uvOf(slide(d, uSlideB)), 0.0);
  return mix(a, b, uFade) * uShown;
}
// The map is coarser than the screen. What it cannot hold is put back here from the noise the clouds were cut with: torn edges, and a grain in the light.
vec4 crisp(vec4 k, vec3 d, float px) {
  if (k.w < 0.004) return k;
  float t = reach(d.y, 1.3);
  float near = clamp(1.6 - t * px / 0.011, 0.0, 1.0);
  if (near <= 0.0) return k;
  vec3 p = vec3(d.x * t + uNow.x, d.y * t, d.z * t + uNow.y);
  float n = textureLod(uBillow, p / 0.44, 0.0).x * 0.62 + textureLod(uBillow, p / 0.40 + 0.3, 0.0).y * 0.38;
  float a = k.w + (n - 0.52) * 1.1 * near * sqrt(k.w) * (1.0 - k.w * k.w);
  a = mix(a, smoothstep(0.08, 0.92, a), 0.7 * near);
  a = clamp(a, 0.0, 1.0);
  vec3 c = k.xyz / k.w * a;
  c.x *= 1.0 + (n - 0.52) * 0.5 * near;
  return vec4(c, a);
}
vec3 lightClouds(vec4 k) { return k.x * uCloudSun + k.y * uCloudSky + k.z * uCloudSea; }
// Threads of ice nine kilometres up.
float cirrusAt(vec3 d) {
  float t = reach(max(d.y, 0.0), 9.0);
  vec2 p = d.xz * t;
  vec2 q = vec2(p.x * 0.95 - p.y * 0.31, p.x * 0.31 + p.y * 0.95) / vec2(88.0, 62.0) + uHighDrift;
  return texture(uCirrus, q).x * smoothstep(0.02, 0.22, d.y) * 0.62;
}
vec3 lightCirrus(vec3 d) {
  float c = max(dot(d, uLightAt), 0.0);
  return uHighSun * (0.13 + 0.13 * c * c + 0.20 * pow(c, 10.0)) + uCloudSky * 0.55;
}
`;

/** The finished sky, for mirrors and for haze. No sun, no stars. */
const MAP_FRAG = /* glsl */ `
${HEAD}
${PAINT_GLSL}
${SHOW_GLSL}
in vec2 vUv; out vec4 o;
void main() {
  vec3 d = dirOf(vUv);
  vec3 c = paintSky(d);
  float ice = cirrusAt(d);
  c = mix(c, lightCirrus(d), ice);
  vec4 k = cloudsAt(d);
  c = c * (1.0 - k.w) + lightClouds(k);
  o = vec4(c, 1.0);
}
`;

/** The dome: a triangle over the whole screen at the far end of the depth range. */
const DOME_VERT = /* glsl */ `
in vec3 position; out vec3 vDir;
uniform mat4 projectionMatrix, viewMatrix;
void main() {
  vec3 v = vec3((position.x + projectionMatrix[2][0]) / projectionMatrix[0][0], (position.y + projectionMatrix[2][1]) / projectionMatrix[1][1], -1.0);
  vDir = transpose(mat3(viewMatrix)) * v;
  gl_Position = vec4(position.xy, 1.0, 1.0);
}
`;

const DOME_FRAG = /* glsl */ `
${HEAD}
${PAINT_GLSL}
${SHOW_GLSL}
in vec3 vDir; out vec4 o;
uniform vec3 uSunAt, uSunDisc, uMoonAt, uMoonDisc;
uniform float uNight, uTime;
uniform mat3 uTurn;

// Stars: one to a cell of a cube round the eye, most of them faint.
vec3 stars(vec3 d, float n, float px) {
  vec3 a = abs(d);
  float m = max(a.x, max(a.y, a.z));
  vec3 p = d / m;
  vec2 f; float face;
  if (m == a.x) { f = p.yz; face = 1.0 + step(0.0, d.x); } else if (m == a.y) { f = p.xz; face = 3.0 + step(0.0, d.y); } else { f = p.xy; face = 5.0 + step(0.0, d.z); }
  f = (f * 0.5 + 0.5) * n;
  vec2 c = floor(f);
  vec3 h = hash3(vec3(c, face * 17.0 + n));
  vec2 at = c + 0.2 + 0.6 * h.xy;
  float r = length(f - at) * (2.0 / n) / px;
  float big = h.z * h.z; big *= big; big *= big; big *= big * h.z;
  float twinkle = 0.75 + 0.25 * sin(uTime * (2.0 + 5.0 * h.x) + h.y * 40.0);
  vec3 tint = mix(vec3(1.0, 0.78, 0.6), vec3(0.65, 0.8, 1.0), h.x);
  return mix(tint, vec3(1.0), 0.4) * exp(-r * r * (1.5 - 0.9 * big)) * (0.035 + 2.6 * big) * twinkle * step(0.35, h.y + big);
}
void main() {
  vec3 d = normalize(vDir);
  vec3 c = paintSky(d);
  float px = max(length(fwidth(d)) * 0.7, 2e-4);
  vec4 k = crisp(cloudsAt(d), d, px);
  float open = 1.0 - k.w;
  float ice = cirrusAt(d);
  if (uNight > 0.02 && d.y > 0.0) {
    vec3 e = uTurn * d;
    float band = dot(e, normalize(vec3(0.42, 0.55, 0.72)));
    vec3 q = e * 1.9;
    float w1 = textureLod(uBillow, q * 0.33, 0.0).z, w2 = textureLod(uBillow, q * 0.9 + 0.3, 0.0).z;
    float river = exp(-band * band * 26.0) * smoothstep(0.30, 0.78, w1 * 0.55 + w2 * 0.6);
    float lane = smoothstep(0.62, 0.40, textureLod(uBillow, q * 0.7 + 0.7, 0.0).z) * exp(-band * band * 260.0);
    river *= 1.0 - 0.75 * lane;
    float up = smoothstep(0.0, 0.3, d.y) * uNight * uNight;
    c += (vec3(0.055, 0.062, 0.088) * river + (stars(e, 30.0, px) + stars(e, 83.0, px) * (0.25 + 1.6 * river)) * 0.5) * up * (1.0 - ice);
  }
  if (uMoonDisc.z > 0.0) {
    float r = length(cross(d, uMoonAt)) / 0.0155;
    if (dot(d, uMoonAt) > 0.0 && r < 1.4) {
      vec3 s = normalize(cross(vec3(0.0, 1.0, 0.0), uMoonAt)), u = cross(uMoonAt, s);
      vec2 f = vec2(dot(d, s), dot(d, u)) / 0.0155;
      float z = sqrt(max(0.0, 1.0 - r * r));
      vec3 b = vec3(f, z);
      float seas = smoothstep(0.38, 0.62, textureLod(uBillow, b * 0.23 + vec3(0.21, 0.48, 0.1), 0.0).z * 0.6 + textureLod(uBillow, b * 0.6 + 0.3, 0.0).z * 0.4);
      float edge = smoothstep(1.02, 0.95, r);
      c = mix(c, uMoonDisc * mix(1.0, 0.55, seas) * (0.75 + 0.25 * z), edge);
    }
  }
  float s = max(dot(d, uSunAt), 0.0);
  float away = acos(min(s, 1.0));
  // The disc, a touch bigger than life, and the glare it throws in the eye.
  float disc = smoothstep(0.0118, 0.0098, away);
  vec3 blaze = uSunDisc * (disc + 0.030 * exp(-away * 38.0) + 0.0045 * exp(-away * 9.0));
  c += blaze * open * open;
  c = mix(c, lightCirrus(d), ice);
  c = c * open + lightClouds(k);
  // Below the horizon there is nearly always sea or land; where there is not, the haze goes on down.
  if (d.y < 0.0) c = mix(c, c * 0.75, clamp(-d.y * 6.0, 0.0, 1.0));
  o = vec4(c, 1.0);
}
`;

// ---------------------------------------------------------------- where the clouds stand

function dice(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * The plan of the clouds, seen from above. Composed, not sampled from noise:
 * trade cumulus gathers in rows along the wind, in families, one or two big
 * ones with small ones round their feet, and leaves clean sky between. Every
 * cloud is a heap of towers with round heads, higher towards its middle.
 *   r  how tall the cloud is here      g  the tallest within half a kilometre
 *   b  how far to the nearest cloud    a  how steep its top is here
 */
function planClouds(n: number): THREE.DataTexture {
  const top = new Float32Array(n * n);
  const km = n / TILE;
  const r = dice(7);
  // Nothing up there is round: the plan is laid on a sheet that has been pulled about.
  const L = 112;
  const pull = Float32Array.from({ length: L * L * 2 }, () => r() - 0.5);
  const pulled = (i: number, j: number, k: 0 | 1): number => {
    const u = ((((i / n) % 1) + 1) % 1) * L;
    const w = ((((j / n) % 1) + 1) % 1) * L;
    const a = u | 0;
    const b = w | 0;
    const fu = (u - a) ** 2 * (3 - 2 * (u - a));
    const fw = (w - b) ** 2 * (3 - 2 * (w - b));
    const v = (x: number, z: number): number => pull[((z % L) * L + (x % L)) * 2 + k];
    return (v(a, b) * (1 - fu) + v(a + 1, b) * fu) * (1 - fw) + (v(a, b + 1) * (1 - fu) + v(a + 1, b + 1) * fu) * fw;
  };
  const tower = (x: number, z: number, wide: number, tall: number): void => {
    const R = wide * km;
    const head = Math.min(wide * 0.9, tall * 0.8);
    const loose = 0.42 * km * Math.min(1, 0.45 + wide);
    const out = R + loose * 0.5;
    for (let j = Math.ceil(z * km - out); j <= z * km + out; j++)
      for (let i = Math.ceil(x * km - out); i <= x * km + out; i++) {
        const q = ((i - x * km + loose * pulled(i, j, 0)) ** 2 + (j - z * km + loose * pulled(i, j, 1)) ** 2) / (R * R);
        if (q >= 1) continue;
        const o = (((j % n) + n) % n) * n + (((i % n) + n) % n);
        top[o] = Math.max(top[o], tall - head * (1 - Math.sqrt(1 - q)));
      }
  };
  const heap = (x: number, z: number, wide: number, tall: number): void => {
    tower(x, z, wide * 0.62, tall);
    const many = 6 + Math.floor(wide * 22);
    for (let k = 0; k < many; k++) {
      // Evenly over the disc, by the golden angle, then pushed about.
      const at = Math.sqrt((k + 0.7) / many) * (0.85 + 0.3 * r());
      const a = k * 2.39996 + r() * 0.9;
      const w = wide * (0.2 + 0.2 * r()) * (1.15 - 0.35 * at);
      const h = tall * Math.sqrt(Math.max(0.04, 1 - at * at * 0.86)) * (0.82 + 0.3 * r());
      tower(x + Math.cos(a) * at * wide * 0.86, z + Math.sin(a) * at * wide * 0.86, Math.max(0.09, w), h);
    }
  };
  // The rows run along (-3, 1), the wind's way, which meets itself at the tile's edge.
  const ax = -3 / Math.sqrt(10);
  const az = 1 / Math.sqrt(10);
  const placed: [number, number, number][] = [];
  for (let tries = 0; tries < 1200 && placed.length < 86; tries++) {
    const row = Math.floor(r() * 3);
    const s = r() * TILE * Math.sqrt(10);
    const off = (row * TILE) / Math.sqrt(10) / 3 + (r() + r() + r() - 1.5) * 1.5;
    const x = ax * s - az * off;
    const z = az * s + ax * off;
    const size = 0.12 + 0.88 * r() ** 2.8;
    const wide = 0.24 + 0.72 * size;
    let clear = true;
    for (const [px, pz, pw] of placed) {
      const dx = ((((x - px) % TILE) + TILE * 1.5) % TILE) - TILE / 2;
      const dz = ((((z - pz) % TILE) + TILE * 1.5) % TILE) - TILE / 2;
      if (Math.hypot(dx, dz) < (wide + pw) * 1.2) clear = false;
    }
    if (!clear) continue;
    placed.push([x, z, wide]);
    const tall = 0.26 + 1.6 * size ** 1.3;
    heap(x, z, wide, tall);
    const kin = 2 + Math.floor(6 * size);
    for (let k = 0; k < kin; k++) {
      const a = r() * Math.PI * 2;
      const at = wide * (0.7 + 0.7 * r());
      // They string out down the wind.
      const bx = Math.cos(a) * at * 0.8 + ax * at * (r() - 0.4);
      const bz = Math.sin(a) * at * 0.8 + az * at * (r() - 0.4);
      heap(x + bx, z + bz, wide * (0.3 + 0.35 * r()), tall * (0.28 + 0.45 * r()));
    }
    for (let k = 0; k < 4; k++) {
      const a = r() * Math.PI * 2;
      const at = wide * (1.3 + 0.9 * r());
      tower(x + Math.cos(a) * at, z + Math.sin(a) * at, 0.1 + 0.14 * r(), 0.12 + 0.2 * r());
    }
  }

  // Coarser, for stepping: the roof over each place, and how far to the nearest cloud.
  const c = n / 4;
  const wrap = (i: number): number => ((i % c) + c) % c;
  const most = new Float32Array(c * c);
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const o = (j >> 2) * c + (i >> 2);
      most[o] = Math.max(most[o], top[j * n + i]);
    }
  const gap = new Float32Array(c * c);
  for (let o = 0; o < c * c; o++) gap[o] = most[o] > 0 ? 0 : 1e3;
  const near = [[-1, 0, 1], [0, -1, 1], [-1, -1, Math.SQRT2], [1, -1, Math.SQRT2]];
  // Two sweeps over the tile, there and back, and once more for the wrap.
  for (let turn = 0; turn < 4; turn++) {
    const dir = turn % 2 === 0 ? 1 : -1;
    for (let a = 0; a < c * c; a++) {
      const o = dir > 0 ? a : c * c - 1 - a;
      const i = o % c;
      const j = (o - i) / c;
      for (const [dx, dz, l] of near) gap[o] = Math.min(gap[o], gap[wrap(j + dz * dir) * c + wrap(i + dx * dir)] + l);
    }
  }
  const wide = Math.ceil(((ROOF + PULL) * c) / TILE) + 1;
  const across = new Float32Array(c * c);
  const roof = new Float32Array(c * c);
  for (let j = 0; j < c; j++)
    for (let i = 0; i < c; i++) for (let k = -wide; k <= wide; k++) across[j * c + i] = Math.max(across[j * c + i], most[j * c + wrap(i + k)]);
  for (let j = 0; j < c; j++)
    for (let i = 0; i < c; i++) for (let k = -wide; k <= wide; k++) roof[j * c + i] = Math.max(roof[j * c + i], across[wrap(j + k) * c + i]);

  const data = new Uint8Array(n * n * 4);
  const at = (i: number, j: number): number => top[((j + n) % n) * n + ((i + n) % n)];
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const o = j * n + i;
      const k = (j >> 2) * c + (i >> 2);
      const steep = (Math.hypot(at(i + 2, j) - at(i - 2, j), at(i, j + 2) - at(i, j - 2)) * km) / 4;
      data[o * 4] = Math.min(255, (top[o] / SPAN) * 255);
      data[o * 4 + 1] = Math.min(255, Math.ceil((roof[k] / SPAN) * 255));
      // A cell and a half short, so a step never lands inside.
      data[o * 4 + 2] = Math.min(255, (Math.max(0, ((gap[k] - 1.5) * TILE) / c - PULL) / GAP) * 255);
      data[o * 4 + 3] = Math.min(255, (steep / 14) * 255);
    }
  const t = new THREE.DataTexture(data, n, n, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = t.magFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

// ---------------------------------------------------------------- the sky itself

export type Sky = {
  mesh: THREE.Object3D;
  /** Once a frame, before the scene is drawn. Also writes air.uCam and air.uTime. */
  update(light: Light, time: number, camera: THREE.Camera): void;
  /** Draw the whole cloud map at once: for the loading screen, or after a jump in time. */
  fill(light: Light, time: number): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

type Shot = { rt: THREE.WebGLRenderTarget; time: number };

export function createSky(renderer: THREE.WebGLRenderer, quality: QualityTier): Sky {
  const tri = new THREE.BufferGeometry();
  tri.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const scene = new THREE.Scene();
  const eye = new THREE.Camera();
  const quad = new THREE.Mesh(tri);
  quad.frustumCulled = false;
  quad.matrixAutoUpdate = false;
  scene.add(quad);
  const pass = (frag: string, uniforms: Record<string, THREE.IUniform>): THREE.RawShaderMaterial =>
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: FULL_VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false, blending: THREE.NoBlending,
    });
  const draw = (m: THREE.Material, rt: THREE.WebGLRenderTarget, layer = 0): void => {
    quad.material = m;
    renderer.setRenderTarget(rt, layer);
    renderer.render(scene, eye);
  };
  // Every pass goes through here: the renderer is handed back as it was found.
  const quietly = (work: () => void): void => {
    const was = renderer.getRenderTarget();
    const face = renderer.getActiveCubeFace();
    const mip = renderer.getActiveMipmapLevel();
    const { autoClear } = renderer;
    const xr = renderer.xr.enabled;
    renderer.autoClear = false;
    renderer.xr.enabled = false;
    work();
    renderer.autoClear = autoClear;
    renderer.xr.enabled = xr;
    renderer.setRenderTarget(was, face, mip);
  };

  // ---------- drawn once ----------
  const plan = planClouds(1024);
  const N = 96;
  const billow = new THREE.WebGL3DRenderTarget(N, N, N, { depthBuffer: false });
  const bt = billow.texture;
  bt.minFilter = THREE.LinearMipmapLinearFilter;
  bt.magFilter = THREE.LinearFilter;
  bt.wrapS = bt.wrapT = (bt as THREE.Data3DTexture).wrapR = THREE.RepeatWrapping;
  const cirrus = new THREE.WebGLRenderTarget(1024, 1024, {
    depthBuffer: false, format: THREE.RedFormat, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping,
    minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, anisotropy: 4,
  });
  quietly(() => {
    const m = pass(BILLOW_FRAG, { uZ: { value: 0 } });
    for (let i = 0; i < N; i++) {
      m.uniforms.uZ.value = (i + 0.5) / N;
      // The mips are made after a draw: wait for the last slice.
      bt.generateMipmaps = i === N - 1;
      draw(m, billow, i);
    }
    m.dispose();
    const c = pass(CIRRUS_FRAG, {});
    draw(c, cirrus);
    c.dispose();
  });

  // ---------- shared uniforms ----------
  const v = (): THREE.IUniform<THREE.Vector3> => ({ value: new THREE.Vector3() });
  const paint = { uTop: v(), uMid: v(), uMid2: v(), uLow: v(), uLow2: v(), uGlow: v(), uLightAt: v() };
  const show = {
    uCloudA: { value: null as THREE.Texture | null }, uCloudB: { value: null as THREE.Texture | null },
    uCirrus: { value: cirrus.texture }, uBillow: { value: bt },
    uSlideA: { value: new THREE.Vector2() }, uSlideB: { value: new THREE.Vector2() }, uHighDrift: { value: new THREE.Vector2() }, uNow: { value: new THREE.Vector2() },
    uFade: { value: 0 }, uShown: { value: 0 },
    uCloudSun: v(), uCloudSky: v(), uCloudSea: v(), uHighSun: v(),
  };
  const domeU = {
    ...paint, ...show, uSunAt: v(), uSunDisc: v(), uMoonAt: v(), uMoonDisc: v(), uNight: { value: 0 }, uTime: { value: 0 }, uTurn: { value: new THREE.Matrix3() },
  };
  const dome = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: DOME_VERT, fragmentShader: DOME_FRAG, uniforms: domeU, depthWrite: false });
  const mesh = new THREE.Mesh(tri, dome);
  mesh.name = "sky";
  mesh.frustumCulled = false;
  // Last of the solid things: whatever stands in front has already closed those pixels.
  mesh.renderOrder = 1000;
  const mapM = pass(MAP_FRAG, { ...paint, ...show });

  // ---------- made again for each quality ----------
  let budget = BUDGETS[quality];
  let cloudM: THREE.RawShaderMaterial;
  let shots: [Shot, Shot];
  let map: THREE.WebGLRenderTarget;
  /** Which map is on show; the next tile of the other; how far the fade between them has come. */
  let front = 0;
  let tile = 0;
  let fading = false;
  let first = true;
  let frame = 0;
  let last = 0;

  const build = (): void => {
    const b = budget;
    const half = (w: number, h: number, mips: boolean): THREE.WebGLRenderTarget =>
      new THREE.WebGLRenderTarget(w, h, {
        type: THREE.HalfFloatType, depthBuffer: false, wrapS: THREE.RepeatWrapping, wrapT: THREE.ClampToEdgeWrapping,
        generateMipmaps: mips, minFilter: mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter, magFilter: THREE.LinearFilter,
      });
    shots = [{ rt: half(b.w, b.h, false), time: 0 }, { rt: half(b.w, b.h, false), time: 0 }];
    map = half(b.mapW, b.mapH, true);
    cloudM = pass(CLOUD_FRAG(b.steps), {
      uBillow: { value: bt }, uPlan: { value: plan }, uToLight: v(), uDrift: { value: new THREE.Vector2() },
      uSize: { value: new THREE.Vector2(b.w, b.h) }, uSeed: { value: 0 },
    });
    front = 0;
    tile = 0;
    fading = false;
    first = true;
    show.uShown.value = 0;
    show.uFade.value = 0;
    show.uCloudA.value = shots[0].rt.texture;
    show.uCloudB.value = shots[1].rt.texture;
    air.uSkyMap.value = map.texture;
    air.uSkyLod.value.set(Math.log2(b.mapW) - 4, 0);
  };
  const drop = (): void => {
    for (const s of shots) s.rt.dispose();
    map.dispose();
    cloudM.dispose();
    air.uSkyMap.value = null;
    air.uSkyLod.value.y = 0;
  };
  build();

  const START: V3 = [4, 0, 9]; // which part of the plan is overhead when the clock is at nought
  /** The clouds' own light: the sun from just under the rim still reaches them. */
  const toLight = (l: Light, out: THREE.Vector3): void => {
    if (l.day > 0.215 && l.day < 0.803) out.set(...l.sunDir);
    else out.set(...l.moonDir);
  };
  const drawTile = (light: Light, time: number): void => {
    const s = shots[1 - front];
    const u = cloudM.uniforms;
    if (tile === 0) {
      s.time = time;
      toLight(light, u.uToLight.value);
      u.uDrift.value.set(START[0] - WIND[0] * time, START[2] - WIND[1] * time);
      u.uSeed.value = (u.uSeed.value + 37) % 997;
    }
    const w = budget.w / budget.tx;
    const h = budget.h / budget.ty;
    s.rt.scissor.set((tile % budget.tx) * w, Math.floor(tile / budget.tx) * h, w, h);
    s.rt.scissorTest = true;
    draw(cloudM, s.rt);
    s.rt.scissorTest = false;
    tile++;
  };

  const set = (light: Light, time: number): void => {
    const p = (u: THREE.IUniform<THREE.Vector3>, c: readonly number[], k = 1): void => void u.value.set(c[0] * k, c[1] * k, c[2] * k);
    p(paint.uTop, hour.top);
    p(paint.uMid, hour.mid);
    p(paint.uMid2, hour.mid2);
    p(paint.uLow, hour.low);
    p(paint.uLow2, hour.low2);
    p(paint.uGlow, hour.glow);
    toLight(light, paint.uLightAt.value);
    p(show.uCloudSun, hour.cloud, 0.34);
    // Cloud lights cloud, so its shade is paler than the sky that fills it; but never grey: it leans to violet.
    const grey = light.sky[0] * 0.25 + light.sky[1] * 0.6 + light.sky[2] * 0.15;
    for (let i = 0; i < 3; i++) {
      const up = (light.sky[i] + (grey - light.sky[i]) * 0.3) * SHADE[i];
      const low = light.horizon[i];
      show.uCloudSky.value.setComponent(i, up * 0.95 + low * 0.1);
      show.uCloudSea.value.setComponent(i, up * 0.2 + low * 0.2 + light.bounce[i] * 0.35);
      show.uHighSun.value.setComponent(i, hour.cloud[i] * 0.9);
    }
    const [a, b] = shots;
    show.uSlideA.value.set(WIND[0] * (time - a.time), WIND[1] * (time - a.time));
    show.uSlideB.value.set(WIND[0] * (time - b.time), WIND[1] * (time - b.time));
    show.uNow.value.set(START[0] - WIND[0] * time, START[2] - WIND[1] * time);
    show.uHighDrift.value.set(time * 1.1e-4, time * -2e-5);
    p(domeU.uSunAt, light.sunDir);
    p(domeU.uSunDisc, hour.cloud, light.sunDir[1] > -0.03 ? 9 : 0);
    p(domeU.uMoonAt, light.moonDir);
    const moon = light.moonDir[1] > -0.02 ? 0.35 + 0.5 * light.night : 0;
    domeU.uMoonDisc.value.set(moon * 0.95, moon * 0.97, moon);
    domeU.uNight.value = light.night;
    domeU.uTime.value = time;
    // The stars turn once a day round a pole low in the north.
    turn.makeRotationAxis(POLE, light.day * Math.PI * 2);
    domeU.uTurn.value.setFromMatrix4(turn);
  };
  const turn = new THREE.Matrix4();
  const POLE = new THREE.Vector3(0, 0.29, -0.957);

  const finish = (): void => {
    draw(mapM, map);
    air.uSkyLod.value.y = 1;
  };
  /** The map just drawn goes on show. */
  const swap = (at: number): void => {
    front = 1 - front;
    tile = 0;
    show.uFade.value = at;
  };

  const fill = (light: Light, time: number): void =>
    quietly(() => {
      tile = 0;
      const n = budget.tx * budget.ty;
      for (let i = 0; i < n; i++) drawTile(light, time);
      swap(1 - front);
      fading = false;
      first = false;
      show.uShown.value = 1;
      set(light, time);
      finish();
    });

  return {
    mesh,
    fill,
    update(light, time, camera) {
      air.uCam.value.setFromMatrixPosition(camera.matrixWorld);
      air.uTime.value = time;
      const now = performance.now();
      const dt = Math.min(0.1, last ? (now - last) / 1000 : 0);
      last = now;
      frame++;
      quietly(() => {
        const n = budget.tx * budget.ty;
        if (first) {
          // Nothing overhead yet: a good share of it every frame until there is.
          for (let i = 0; i < Math.ceil(n / 8) && tile < n; i++) drawTile(light, time);
          if (tile >= n) {
            swap(1 - front);
            first = false;
          }
        } else if (fading) {
          const f = show.uFade.value + ((front === 1 ? 1 : -1) * dt) / FADE_SECONDS;
          show.uFade.value = Math.min(1, Math.max(0, f));
          if (show.uFade.value === front) fading = false;
        } else if (frame % 6 !== 0) {
          drawTile(light, time);
          if (tile >= n) {
            swap(show.uFade.value);
            fading = true;
          }
        }
        if (!first) show.uShown.value = Math.min(1, show.uShown.value + dt / 1.2);
        set(light, time);
        if (frame % 6 === 0 || frame < 3) finish();
      });
    },
    setQuality(q) {
      if (BUDGETS[q] === budget) return;
      drop();
      budget = BUDGETS[q];
      build();
    },
    dispose() {
      drop();
      plan.dispose();
      billow.dispose();
      cirrus.dispose();
      mapM.dispose();
      dome.dispose();
      tri.dispose();
    },
  };
}
