/**
 * The sea, drawn.
 *
 * The mesh is a fan of rings round the eye, laid on the sea at rest: fine
 * at the feet, coarse at the horizon, finest straight ahead. The vertex
 * shader asks lib/dyning/sea/glsl.ts where each bit of water has gone, so
 * a lip folds over in the mesh just as it does under the board. The pixel
 * shader asks again for the slope, so the light runs smoothly over a face
 * that the mesh has only a dozen rows for.
 *
 * What gives water its look, in the order it is added up below:
 *   the bottom, seen through it, where it is shallow
 *   the light that has come in and been turned back: deep blue, or green
 *     where the wave is thin and the sun is behind it
 *   the sky in its surface, and the sun's glitter
 *   and the foam on top
 */
import * as THREE from "three";
import { SEA_GLSL, type SeaUniforms } from "../sea/glsl";
import { CROSS_SEAS, TAU } from "../sea/sea";
import type { Frame, QualityTier } from "../types";
import { CHOP_TILES, createChop, type Chop } from "./chop";
import { createWake, drawFoamTile, type Cut, type Wake } from "./foam";
import { air, AIR_GLSL } from "./light";
import { BACK, WATER } from "./order";
import { floatTarget } from "./pass";
import { SEABED_GLSL, SEABED_UNIFORMS } from "./seabed";

type Tier = { rings: number; spokes: number; chop: number; foam: number; wake: number; fine: number };
const TIERS: Record<QualityTier, Tier> = {
  high: { rings: 300, spokes: 330, chop: 256, foam: 1024, wake: 512, fine: 1 },
  medium: { rings: 220, spokes: 240, chop: 256, foam: 1024, wake: 384, fine: 1 },
  low: { rings: 150, spokes: 170, chop: 128, foam: 512, wake: 256, fine: 0 },
};

/** Ring radii: even steps near the eye, even *shares* further out, and a few long strides to the horizon. */
function ringRadii(n: number): Float32Array {
  const r = new Float32Array(n);
  const r0 = 3.2;
  const far = 3400;
  const m = n - 5;
  const l = Math.log(far / r0 + 1);
  for (let j = 0; j <= m; j++) r[j] = r0 * (Math.exp((l * j) / m) - 1);
  for (let j = m + 1; j < n; j++) r[j] = r[j - 1] * 1.55;
  return r;
}

function fan(rings: number, spokes: number): THREE.BufferGeometry {
  const r = ringRadii(rings);
  const ease = 0.42;
  const bend = (v: number) => Math.PI * (ease * v + (1 - ease) * v * v * v);
  const lean = (v: number) => Math.PI * (ease + 3 * (1 - ease) * v * v) * (2 / spokes);
  const pos = new Float32Array(rings * (spokes + 1) * 3);
  const step = new Float32Array(rings * (spokes + 1) * 2);
  let o = 0;
  for (let j = 0; j < rings; j++) {
    const dr = j < rings - 1 ? r[j + 1] - r[j] : r[j] - r[j - 1];
    for (let i = 0; i <= spokes; i++, o++) {
      const v = (i / spokes) * 2 - 1;
      const a = bend(v);
      pos[o * 3] = Math.sin(a) * r[j];
      pos[o * 3 + 1] = 0;
      pos[o * 3 + 2] = -Math.cos(a) * r[j];
      step[o * 2] = dr;
      step[o * 2 + 1] = r[j] * lean(v);
    }
  }
  const idx = new Uint32Array((rings - 1) * spokes * 6);
  o = 0;
  // From the feet outwards, so what is near is drawn first and hides the rest.
  for (let j = 0; j < rings - 1; j++)
    for (let i = 0; i < spokes; i++) {
      const a = j * (spokes + 1) + i;
      const b = a + 1;
      const c = a + spokes + 1;
      const d = c + 1;
      idx[o++] = a;
      idx[o++] = b;
      idx[o++] = c;
      idx[o++] = b;
      idx[o++] = d;
      idx[o++] = c;
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  g.setAttribute("aStep", new THREE.BufferAttribute(step, 2));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e6);
  return g;
}

const f = (v: number): string => (/[.e]/.test(String(v)) ? String(v) : `${v}.0`);

/** The slope of the small seas that run under the swell, by the sum that made them. */
const crossSlope = CROSS_SEAS.map(([len, amp, deg], i) => {
  const k = TAU / len;
  const r = (deg * Math.PI) / 180;
  const dx = Math.sin(r);
  const dz = -Math.cos(r);
  return `{ float ph = ${f(k)} * (${f(dx)} * q.x + ${f(dz)} * q.y) - uCross.${"xyz"[i]}; g -= vec2(${f(dx)}, ${f(dz)}) * (${f(amp * k)} * sin(ph)); }`;
}).join(" ");

const VERT = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
in vec3 position; in vec2 aStep;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix;
uniform vec4 uEye;      // where the fan stands (rest space) and which way it looks (sin, cos)
uniform vec2 uRider;    // the board's own water
uniform sampler2D uChopFar; uniform sampler2D uFoamTile;
uniform float uTime; uniform vec3 uCam;
${SEA_GLSL}
// Centroid: with several samples to a pixel, a pixel on a thin lip's edge would otherwise read these beyond the edge, and get nonsense.
out vec3 vWorld; out vec4 vRest;
centroid out vec4 vSig; centroid out vec3 vTn; centroid out vec3 vTe; centroid out vec4 vHs; centroid out vec4 vMix; centroid out vec4 vWave; centroid out float vOut;

vec2 crossGrad(vec2 q) { vec2 g = vec2(0.0); ${crossSlope} return g; }

void main() {
  vec2 q = uEye.xy + vec2(position.x * uEye.w - position.z * uEye.z, position.x * uEye.z + position.z * uEye.w);
  float r = length(position.xz);

  // Pull the rows together where the water folds, or a far lip has no row to stand on.
  DyWater w = dyState(q);
  vec2 out1 = r > 1e-3 ? (q - uEye.xy) / r : vec2(0.0, -1.0);
  float ca = dot(out1, w.n);
  float across = sqrt(aStep.x * aStep.x * ca * ca + aStep.y * aStep.y * (1.0 - ca * ca));
  float a = clamp(4.0 * across / w.W, 0.9, 4.0);
  float eps = mix(1.0, 0.12, dySm(-0.95, -0.25, w.B) * (1.0 - dySm(3.2, 5.0, w.B)));
  // The fold is ahead of the crest's own water: aim a little in front of the lip's tip.
  float sc = w.sigma - 0.1; float den = sc * sc + a * a;
  float to = sc * (1.0 - (1.0 - eps) * a * a / den);
  // And the nearest row stands exactly on the tip, or the edge of a far lip is a saw.
  float gap = across / w.W * (1.0 - (1.0 - eps) * a * a * (a * a - sc * sc) / (den * den));
  float tip = to + 0.1; float keep = smoothstep(0.5, 1.6, abs(tip) / max(gap, 1e-4));
  tip *= mix(1.0, keep, dySm(-0.35, -0.05, w.B) * (1.0 - dySm(2.6, 3.2, w.B)));
  q += w.n * (w.W * (tip - w.sigma));

  w = dyAt(q);
  vec2 n = w.n; vec2 e = vec2(-n.y, n.x);
  vec3 n3 = vec3(n.x, 0.0, n.y);
  vec4 s0 = dyShape(clamp(w.sigma, -4.5, 4.5), w.B, w.K);

  // How the wave itself changes from here to a step along and a step across, with the bit of its shape held still.
  float en = clamp(0.35 * across, 0.5, 14.0);
  float ee = clamp(0.35 * across, 1.0, 14.0);
  DyWater a1 = dyState(q + n * en);
  DyWater a2 = dyState(q + e * ee);
  float same1 = a1.k == w.k ? 1.0 : 0.0;
  float same2 = a2.k == w.k ? 1.0 : 0.0;
  vec4 s1 = dyShape(clamp(w.sigma, -4.5, 4.5), a1.B, a1.K);
  vec4 s2 = dyShape(clamp(w.sigma, -4.5, 4.5), a2.B, a2.K);
  vec2 g1 = (s1.xy * a1.H - s0.xy * w.H) / en * same1;
  vec2 g2 = (s2.xy * a2.H - s0.xy * w.H) / ee * same2;
  float open = dySm(1.5, 14.0, w.depth) * (1.0 - 0.65 * dySm(-0.7, 0.0, w.B) * dySm(3.0, 1.2, abs(w.sigma)));
  vec2 cg = crossGrad(q) * open;
  vTn = n3 * (1.0 + g1.x) + vec3(0.0, g1.y + dot(cg, n), 0.0);
  vTe = vec3(e.x, 0.0, e.y) + n3 * g2.x + vec3(0.0, g2.y + dot(cg, e), 0.0);
  float ds1 = (a1.sigma - w.sigma) / en * same1;
  float ds2 = (a2.sigma - w.sigma) / ee * same2;
  // Where one wave hands over to the next, sigma jumps from one end to the other: nothing there may be read off it.
  float on = 1.0 - smoothstep(3.6, 4.3, abs(w.sigma));
  vHs = vec4(w.H * ds1, w.H * ds2, n);
  vOut = clamp((a2.B - w.B) / ee * same2, -0.5, 0.5);
  vSig = vec4(clamp(w.sigma, -4.6, 4.6), w.B, w.K, on);

  vec3 p = w.p;
  p.y *= 1.0 - smoothstep(1800.0, 4000.0, r);
  // Real shape for the ripples close by, but never under the board: the board stands on the smooth water.
  float far = distance(q, uRider);
  float calm = smoothstep(1.6, 5.0, far);
  float close = 1.0 - smoothstep(18.0, 46.0, r);
  float shallow = dySm(0.0, 1.2, w.depth);
  p.y += textureLod(uChopFar, q / ${f(CHOP_TILES[0])}, 1.0).z * close * calm * shallow * 0.9;

  // Boiling white water has lumps the size of a car.
  // Not on the lip itself: it is thin, and its inside would show through.
  float boil = s0.w * smoothstep(0.75, 1.5, w.B) * on * smoothstep(0.16, 0.5, s0.z);
  vec2 d2 = dyShapeSlope(clamp(w.sigma, -4.5, 4.5), w.B, w.K);
  vec3 tn = vTn + (n3 * d2.x + vec3(0.0, d2.y, 0.0)) * vHs.x;
  vec3 te = vTe + (n3 * d2.x + vec3(0.0, d2.y, 0.0)) * vHs.y;
  vec3 up = normalize(cross(te, tn) + vec3(0.0, 1e-4, 0.0));
  if (boil > 0.02) {
    float ph = uTime / 2.6; float f0 = fract(ph); float f1 = fract(ph + 0.5);
    vec2 go = n * w.c * 2.6 * 0.9;
    float b0 = textureLod(uFoamTile, (q - go * f0) / 17.0, 2.0).g; float b1 = textureLod(uFoamTile, (q - go * f1) / 17.0 + 0.37, 2.0).g;
    float s = mix(b0, b1, abs(1.0 - 2.0 * f0));
    p += up * (s - 0.36) * boil * min(w.H, 9.0) * 0.36 * mix(0.35, 1.0, calm);
  }

  float age = -w.s / w.c; if (age < 0.0) age += uPeriod;
  vWorld = p;
  vRest = vec4(q, r, w.depth);
  vMix = vec4(w.F, age, calm, w.s / w.c);
  vWave = vec4(w.H, w.W, w.c, w.k);
  gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.0);
  // A lip is a thin sheet and the mesh is made of straight pieces: from
  // outside, bits of its inside would poke through. What faces away stands
  // a little further off, so the near side always wins.
  vec3 ray = p - uCam; float rd = length(ray);
  float away = smoothstep(-0.02, 0.12, dot(up, ray) / max(rd, 1e-3)) * on * smoothstep(-0.4, 0.0, w.B) * (1.0 - smoothstep(2.6, 3.4, w.B));
  if (away > 0.0) {
    vec4 back = projectionMatrix * viewMatrix * vec4(p + ray / max(rd, 1e-3) * away * min(0.14 * w.H + 0.6 * across, 2.0), 1.0);
    gl_Position.z = back.z / back.w * gl_Position.w;
  }
}
`;

const FRAG = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
in vec3 vWorld; in vec4 vRest;
centroid in vec4 vSig; centroid in vec3 vTn; centroid in vec3 vTe; centroid in vec4 vHs; centroid in vec4 vMix; centroid in vec4 vWave; centroid in float vOut;
out vec4 outColor;
${AIR_GLSL}
${SEA_GLSL}
${SEABED_GLSL}
uniform sampler2D uChopFar; uniform sampler2D uChopNear; uniform sampler2D uFoamTile; uniform sampler2D uWake; uniform vec3 uWakeAt;
uniform float uLostFar[10]; uniform float uLostNear[10]; uniform float uChopSize;
uniform vec2 uRider; uniform vec4 uBody; uniform vec3 uKeyDir; uniform vec3 uKey; uniform float uFine;

const vec3 EXT = vec3(0.42, 0.072, 0.046);          // what a metre of this water takes out of red, green, blue
const vec3 DEEP = vec3(0.0035, 0.056, 0.088);       // what a deep sea sends back
const vec3 MILK = vec3(0.10, 0.42, 0.43);           // the same with air beaten into it

float lost(float tab[10], float lod) { float l = clamp(lod, 0.0, 8.99); int i = int(l); return mix(tab[i], tab[i + 1], l - float(i)); }
float lodOf(vec2 uv) { vec2 a = dFdx(uv), b = dFdy(uv); return 0.5 * log2(max(dot(a, a), dot(b, b)) + 1e-12); }
// The foam tile as soft noise, laid so many metres wide. How coarse a copy of it will do is worked out once, and said: the sea is
// seen so much aslant that the card, left to choose, looks up to eight times for each of these, and there are a dozen of them in a face.
float coarse;
vec4 softly(vec2 at, float size) { return textureLod(uFoamTile, at, max(coarse - log2(size), 0.0)); }

// How much of this spot is white, for a given amount of foam. The soft edge widens with distance so that lace becomes a haze, not a flicker.
float lace(float v, float cover, float soft) { float th = mix(1.0 + soft, -soft, cover); return smoothstep(th - soft, th + soft, v); }

void main() {
  vec3 toEye = uCam - vWorld; float dist = length(toEye); vec3 V = toEye / max(dist, 1e-4);
  vec2 q = vRest.xy; coarse = lodOf(q) + log2(float(textureSize(uFoamTile, 0).x)) - 0.5;
  float sigma = vSig.x, B = vSig.y, K = vSig.z, on = vSig.w, H = vWave.x;
  vec2 n = normalize(vHs.zw); vec3 n3 = vec3(n.x, 0.0, n.y);

  // ---------------- the wave's own shape here ----------------
  vec4 sh = dyShape(clamp(sigma, -4.5, 4.5), B, K);
  vec2 d = dyShapeSlope(clamp(sigma, -4.5, 4.5), B, K) * on;
  vec3 bent = n3 * d.x + vec3(0.0, d.y, 0.0);
  vec3 Tn = vTn + bent * vHs.x;
  vec3 Te = vTe + bent * vHs.y;
  vec3 N = normalize(cross(Te, Tn));
  // Out where one triangle spans a whole swell its slope says nothing: the sea goes flat, and only rough.
  float away = smoothstep(1400.0, 3600.0, vRest.z);
  N = normalize(mix(N, vec3(0.0, 1.0, 0.0), away));
  bool below = uUnder > 0.5 && !gl_FrontFacing;
  if (below) N = -N;
  float stretch = max(dot(Tn, Tn), 0.2);
  float wide = max(dot(Te, Te), 0.2);

  // ---------------- small water ----------------
  float hush = smoothstep(0.0, 1.0, vRest.w);                           // the last centimetres over sand lie flat
  float ceiling = dySm(0.12, -0.3, N.y * (below ? -1.0 : 1.0)) * smoothstep(0.0, 0.5, B) * (1.0 - smoothstep(2.6, 3.1, B)) * on;
  float inTube = K * smoothstep(0.35, 0.95, B) * (1.0 - smoothstep(2.4, 2.95, B)) * max(smoothstep(0.03, 0.22, sigma), ceiling) * (1.0 - smoothstep(1.35, 2.0, sigma)) * on;
  float face = smoothstep(-0.05, 0.25, sigma) * (1.0 - smoothstep(1.5, 2.6, sigma)) * smoothstep(-0.7, -0.1, B) * (1.0 - smoothstep(2.0, 3.0, B)) * on;
  vec2 uvF = q / ${f(CHOP_TILES[0])}; vec2 uvN = q / ${f(CHOP_TILES[1])}; vec2 uvS = mat2(0.8, 0.6, -0.6, 0.8) * q / 2.63;
  vec4 cf = texture(uChopFar, uvF); vec4 cn = texture(uChopNear, uvN); vec4 cs = texture(uChopNear, uvS);
  // The wind comes in patches: here glass, there a dark ruffle.
  float gust = softly(q / 410.0 + vec2(uTime * 0.0011, -uTime * 0.0013), 410.0).g + 0.6 * softly(q / 170.0 - vec2(uTime * 0.0021, 0.0), 170.0).g;
  float ruffle = mix(0.55, 1.3, smoothstep(0.32, 0.75, gust)) * hush * (1.0 - 0.5 * face) * (1.0 - 0.45 * inTube);
  vec2 small = cs.xy * mat2(0.8, 0.6, -0.6, 0.8);
  vec2 slope = (cf.xy + cn.xy + small * 0.45) * ruffle;
  float bits = lodOf(uvF) , bitsN = lodOf(uvN), bitsS = lodOf(uvS);
  float lb = log2(uChopSize);
  float rough2 = (lost(uLostFar, bits + lb) + lost(uLostNear, bitsN + lb) + 0.2 * lost(uLostNear, bitsS + lb)) * ruffle * ruffle;

  // The board's track.
  vec2 wuv = (q - uWakeAt.xy) / uWakeAt.z + 0.5; vec4 wake = vec4(0.0); vec2 wg = vec2(0.0);
  float inWake = step(max(abs(wuv.x - 0.5), abs(wuv.y - 0.5)), 0.495);
  if (inWake > 0.5) {
    wake = texture(uWake, wuv);
    float tx = 1.0 / float(textureSize(uWake, 0).x);
    wg = vec2(texture(uWake, wuv + vec2(tx, 0.0)).g - texture(uWake, wuv - vec2(tx, 0.0)).g, texture(uWake, wuv + vec2(0.0, tx)).g - texture(uWake, wuv - vec2(0.0, tx)).g) / (2.0 * tx * uWakeAt.z);
    wake = max(wake, vec4(0.0, -1.0, 0.0, 0.0)) * dySm(0.495, 0.42, max(abs(wuv.x - 0.5), abs(wuv.y - 0.5)));
  }
  slope += wg;

  vec3 lift = (dot(slope, n) / stretch) * Tn + (dot(slope, vec2(-n.y, n.x)) / wide) * Te;
  vec3 Nw = normalize(N - (below ? -1.0 : 1.0) * lift);
  // A ripple can turn away from the eye on a surface seen edge-on: lean it back.
  float nv = dot(Nw, V); if (nv < 0.03) { Nw = normalize(Nw + V * (0.03 - nv)); nv = max(dot(Nw, V), 0.02); }

  // ---------------- light ----------------
  vec3 L = uKeyDir;
  float along = dot(L.xz, n);
  // The wave shades what lies before it when the sun is behind it. The top of the wave, in shares of H, and the ray that just clears it:
  float xt = mix(0.12, 1.0, smoothstep(-0.35, 1.3, B)), yt = mix(0.78, 0.56, smoothstep(0.4, 3.0, B));
  float xh = sigma * vWave.y / max(H, 0.3) + sh.x, clear = sh.y + (xh - xt) * L.y / max(-along, 0.04) - yt;
  // Under a lip there is shade behind the top as well as before it. Once the lip is down there is not.
  float begins = mix(0.4, 1.0, smoothstep(2.2, 3.0, B));
  float shade = along < 0.0 && H > 0.4 ? mix(1.0, smoothstep(-0.10, 0.12 + 0.05 * max(xh, 0.0), clear), on * smoothstep(0.0, 0.3, xh - xt * begins) * smoothstep(-0.95, -0.3, B)) : 1.0;
  float sunOn = shade * (1.0 - 0.94 * inTube);
  float openSky = 1.0 - 0.86 * inTube;
  float NL = dot(N, L);

  // ---------------- the water itself ----------------
  vec3 skyUp = dySky(vec3(0.0, 1.0, 0.0), 1.0);
  // How far the light has come through the wave to get here. From the back of it, along the sun's own way:
  float slopeB = 0.31, back = max(yt + 0.02 - sh.y + slopeB * (xh - mix(0.12, 0.42, smoothstep(-0.2, 0.7, B))), 0.02) / (max(L.y, 0.02) + slopeB * max(-along, 0.0));
  // or through a lip, which is thinner than that:
  float sheet = max(sh.z, 0.0);
  float standing = on * smoothstep(-0.98, -0.45, B) * (1.0 - 0.85 * smoothstep(2.2, 3.2, B));
  float path = mix(40.0, min(back, sheet * 1.15) * H, standing);
  float body3 = clamp(sheet * H, 0.0, 30.0);
  float toward = max(dot(-V, L), 0.0);
  float behind = dySm(0.45, -0.2, NL) * step(along, 0.25);
  // The face is water being drawn up it: everything in it is pulled into long streaks towards the lip.
  float grain = 0.65, drawn = 0.0;
  if (standing > 0.01) {
    grain = softly(q / 13.0 + 0.4, 13.0).g * 0.6 + softly(q / 41.0 + 0.7, 41.0).g * 0.9;
    float fine = 0.0;
    for (int i = 0; i < 4; i++) {
      drawn += softly((q + n * (float(i) * 3.3 - 5.0)) / 11.0 + 0.13, 11.0).g;
      if (dist < 26.0) fine += softly((q + n * (float(i) * 0.9 - 1.35)) / 3.1 + 0.57, 3.1).g;
    }
    drawn = clamp((drawn * 0.25 - 0.42) * 3.2 + 0.5 + (fine * 0.25 - 0.42) * 1.8 * dySm(26.0, 6.0, dist), 0.0, 1.0);
  }
  path *= mix(1.0, (0.45 + 0.95 * grain) * mix(1.65, 0.45, drawn), standing);
  vec3 through = exp(-(EXT + 0.012) * path);
  // Each ripple is a small lens for the light behind it.
  through *= 1.0 + clamp(dot(slope, n) * -1.5 + cn.w * 0.012, -0.32, 0.5) * standing;
  vec3 tint = vec3(0.62, 1.0, 0.86);
  // Turned towards the eye inside the wave, and straight through where it is only a sheet.
  vec3 glow = uKey * behind * through * tint * ((0.16 + 0.84 * toward * toward) * (1.0 - exp(-0.55 * body3)) * 0.30 + 0.16 * exp(-0.55 * body3) * (0.4 + 0.6 * toward));
  glow += skyUp * tint * exp(-(EXT + 0.02) * min(path, body3 * 1.2)) * 0.13 * standing;
  // A roof of clear water is a window, only a wavy one: the sky comes through it, and the sun as a blaze.
  if (ceiling > 0.001 && !below) {
    vec3 T = normalize(-V - Nw * 0.22);
    vec3 pane = exp(-(EXT + vec3(0.05, 0.02, 0.02)) * body3 * (1.2 + 0.8 * grain));
    glow += ceiling * pane * (dySky(normalize(vec3(T.x, max(T.y, 0.02), T.z)), 0.75) * mix(0.32, 0.62, drawn) + uKey * (0.05 + 0.55 * pow(toward, 10.0)));
  }

  // Inside the barrel light has two ways in: through the roof, and in at the mouth.
  vec3 e3 = vec3(-n.y, 0.0, n.x) * (vOut > 0.0 ? -1.0 : 1.0);
  float mouth = clamp((B - 0.3) / max(abs(vOut), 0.012), 0.0, 70.0);
  float wideOpen = atan(0.46 * H, mouth);
  float fromMouth = 1.0 - cos(wideOpen);
  vec3 mouthSky = inTube > 0.0 ? dySky(normalize(e3 + vec3(0.0, 0.22, 0.0) + n3 * 0.2), 0.9) : vec3(0.0);
  vec3 roof = (uKey * max(-along, 0.12) * 0.34 + skyUp * 0.2) * tint * exp(-(EXT + 0.02) * H * 0.17);
  vec3 entering = mix(uKey * max(L.y, 0.0) * mix(0.3, 1.0, sunOn) + skyUp * 1.15, mouthSky * fromMouth * 1.1 + roof * 0.75, inTube);
  float milk = 0.0;

  // ---------------- foam ----------------
  float age = clamp(vMix.y, 0.0, uPeriod), F = clamp(vMix.x, 0.0, 1.0);
  float own = sh.w * on;
  // White water does not end in a line: it throws itself down in front of its own feet.
  if (B > 0.75 && sigma > 0.0) {
    float reach = (0.35 + 0.5 * min(H, 4.0) * smoothstep(0.3, 0.75, texture(uFoamTile, q / 4.7 + 0.31).g)) / max(vWave.y, 0.5);
    own = max(own, dyShape(clamp(sigma - reach, -4.5, 4.5), B, K).w * on * smoothstep(0.75, 1.5, B) * 0.94);
  }
  float big = smoothstep(0.4, 3.2, H);
  float left = F * mix(0.62, 1.0, big) * (0.6 * exp(-age / mix(1.1, 3.4, big)) + mix(0.22, 0.36, big) * exp(-age / mix(5.0, 12.0, big)));
  // Behind the crest the wave has just passed: its own white water is still there.
  float level = vWorld.y + vRest.w;                                      // water standing over the ground
  float lap = sin(q.x * 0.043 + q.y * 0.031 + uTime * 0.36) * 0.5 + 0.5;
  float line = (level - 0.55 - 0.5 * lap) / 0.12; // Squares are multiplied, as in the board's track (foam.ts).
  float shore = (1.0 - smoothstep(0.02, 0.35 + 0.5 * lap, level)) * smoothstep(-0.6, -0.05, level) * 0.85 + 0.5 * exp(-line * line) * dySm(1.4, 0.4, level);
  // Close to, the last metres are clear water with froth on it, in rows and in rags, and not a sheet of white: the wave
  // that is spent has a white front as wide as a man is tall, and what it leaves behind is lace after a second or two.
  float beside = 1.0 - smoothstep(16.0, 90.0, vRest.z);
  float spent = beside * smoothstep(1.7, 0.7, level) * smoothstep(0.9, 1.8, B);
  if (beside > 0.0 && level < 1.7) {
    float rag = texture(uFoamTile, q / 9.0 + vec2(uTime * 0.006, 0.0)).g;
    float broad = texture(uFoamTile, q / 31.0 - vec2(0.0, uTime * 0.004)).g;
    float torn = smoothstep(0.36, 0.66, 0.55 * rag + 0.45 * broad);
    float ahead = max(vMix.w * vWave.z, 0.0);
    float front = exp(-pow(ahead / (0.5 + 0.8 * H), 2.0)) * (vMix.w >= 0.0 ? 1.0 : exp(-age / (0.35 + 0.5 * H)));
    float after = torn * 0.62 * exp(-age / 3.2) + 0.30 * torn * exp(-age / 9.0);
    float now = max(front, after);
    own = mix(own, min(own, now), spent);
    left = mix(left, min(left, after), spent);
    float rows = 0.0;
    for (int i = 0; i < 3; i++) {
      float at = 0.07 + 0.13 * float(i) + 0.05 * sin(uTime * (0.31 + 0.07 * float(i)) + q.x * 0.05 + float(i) * 2.1) + 0.12 * (broad - 0.5);
      float by = (level - at) / (0.014 + 0.010 * float(i));
      rows = max(rows, exp(-by * by) * smoothstep(0.30, 0.55, rag) * (0.9 - 0.2 * float(i)));
    }
    float brink = (level - 0.012) / 0.016, rim = exp(-brink * brink);
    shore = mix(shore, max(max(rim, rows), 0.36 * torn * (1.0 - smoothstep(0.2, 1.0, level))) * smoothstep(-0.6, -0.05, level), beside);
  }
  float cover = 1.0 - (1.0 - own) * (1.0 - left) * (1.0 - clamp(wake.r * 0.72, 0.0, 0.9)) * (1.0 - shore * 0.8);
  float boil = own * smoothstep(0.75, 1.4, B);
  float foam = 0.0, lump = 0.5, room = 0.6; vec2 lumpG = vec2(0.0); float airy = 0.0;
  if (cover > 0.004) {
    vec2 uv1 = q / 6.4, uv2 = q / 23.0 + 0.21;
    float soft = mix(0.09, 0.5, smoothstep(-6.0, -1.0, lodOf(uv1) + 4.0));
    vec4 t1 = texture(uFoamTile, uv1); vec4 t2 = texture(uFoamTile, uv2);
    if (boil > 0.01) {
      // White water runs with the wave: two copies that slide and take turns.
      float ph = uTime / 1.7; float f0 = fract(ph), f1 = fract(ph + 0.5); vec2 go = n * vWave.z * 1.7 * 0.92;
      vec4 b1 = mix(texture(uFoamTile, (q - go * f0) / 7.7), texture(uFoamTile, (q - go * f1) / 7.7 + 0.43), abs(1.0 - 2.0 * f0));
      vec4 b2 = mix(texture(uFoamTile, (q - go * f0) / 19.0), texture(uFoamTile, (q - go * f1) / 19.0 + 0.71), abs(1.0 - 2.0 * f0));
      t1 = mix(t1, b1, boil); t2 = mix(t2, b2, boil);
      // Hollows the size of a room: from far off, and from behind, they are what tells it from a sandbank. Their slopes are its
      // grain from there, so the card looks as sharply as it can.
      vec4 b3 = mix(texture(uFoamTile, (q - go * f0) / 67.0 + 0.19), texture(uFoamTile, (q - go * f1) / 67.0 + 0.55), abs(1.0 - 2.0 * f0));
      room = mix(0.6, smoothstep(0.12, 0.7, b3.g), boil); lumpG = (b3.ba - 0.5) * 1.6 * boil;
      // On its back it has had time to thin, and the water shows through.
      cover *= 1.0 - boil * smoothstep(0.25, -0.95, sigma) * (0.62 - 0.5 * room);
    }
    float v = mix(t1.r, t2.r, 0.38);
    if (spent > 0.0 && dist < 16.0) {
      // Froth at one's feet is made of bubbles.
      float bubbles = spent * (1.0 - smoothstep(5.0, 16.0, dist));
      v = mix(v, v * 0.62 + texture(uFoamTile, q / 1.7 + 0.6).r * 0.38, bubbles);
      soft = mix(soft, 0.14, bubbles);
    }
    lump = mix(t2.g, t1.g, 0.45); lumpG += (t1.ba - 0.5) * 0.9 + (t2.ba - 0.5) * 1.1;
    // Close to the eye it is threads and bubbles. The water in a lip is drawn out to many times its length and every picture
    // on it with it, until it looks like paper: this one is laid on nearly as fine as the stretch asks for, and that is measured
    // from where the crest is now. So two copies slide and take turns here as well.
    float close = (1.0 - smoothstep(4.0, 16.0, dist)) * on;
    if (close > 0.01) {
      float drawnOut = max(0.5 * log2(stretch) - 0.9, 0.0), k0 = floor(drawnOut), kf = smoothstep(0.2, 0.8, drawnOut - k0);
      float fineLod = max(log2(max(dist, 0.4) * 1.37) - 10.0 + log2(float(textureSize(uFoamTile, 0).x)), 0.0);
      float ph = uTime / 1.9, f0 = fract(ph), f1 = fract(ph + 0.5), s = sigma * vWave.y, go = vWave.z * 1.9;
      float x0 = exp2(k0) - 1.0, x1 = exp2(k0 + 1.0) - 1.0;
      vec2 at0 = q / 1.63, at1 = q / 1.63 + 0.41, by0 = n * (s + go * f0) / 1.63, by1 = n * (s + go * f1) / 1.63;
      vec4 d0 = mix(textureLod(uFoamTile, at0 + by0 * x0, fineLod), textureLod(uFoamTile, at0 + by0 * x1, fineLod), kf);
      vec4 d1 = mix(textureLod(uFoamTile, at1 + by1 * x0, fineLod), textureLod(uFoamTile, at1 + by1 * x1, fineLod), kf);
      vec4 fine = mix(d0, d1, abs(1.0 - 2.0 * f0));
      v = mix(v, v * 0.45 + fine.r * 0.55, close);
      lump = mix(lump, lump * 0.45 + fine.g * 0.55, close);
      lumpG += (fine.ba - 0.5) * 1.4 * close;
      // The sheet is never so white that no water shows between the threads.
      cover = min(cover, mix(1.0, 0.8, close * standing));
      soft = mix(soft, 0.16, close);
    }
    foam = lace(v, clamp(cover, 0.0, 1.0), soft);
    airy = smoothstep(0.0, 0.75, cover);
    milk = airy * 0.75;
  }

  // ---------------- what is under it ----------------
  vec3 body = DEEP * entering * mix(1.0, 0.75, face);
  body += MILK * entering * 0.11 * milk;
  vec3 water = body;
  float deepHere = vRest.w + vWorld.y;
  if (!below) {
    if (deepHere < 26.0) {
      vec3 T = refract(-V, Nw, 0.75);
      float down = max(-T.y, 0.16);
      float run = clamp(deepHere, 0.02, 40.0) / down;
      vec2 at = vWorld.xz + T.xz * run;
      float hb = -dyDepth(at);
      run = clamp((vWorld.y - hb) / down, 0.02, 60.0);
      if (uFine > 0.5) {
        at = vWorld.xz + T.xz * run; hb = -dyDepth(at);
        run = clamp((vWorld.y - hb) / down, 0.02, 60.0);
      }
      at = vWorld.xz + T.xz * run;
      vec3 bed = dySeabed(at, hb);
      float under = max(vWorld.y - hb, 0.02);
      // The ripples above are lenses: bright lines run over the sand.
      vec2 from = at + L.xz / max(L.y, 0.3) * under * 0.75;
      float bl = clamp(log2(1.0 + under * 0.55), 0.0, 5.0);
      float bend = textureLod(uChopNear, from / ${f(CHOP_TILES[1])}, bl).w * 0.085 + textureLod(uChopFar, from / ${f(CHOP_TILES[0])}, max(bl - 1.0, 0.0)).w * 0.55;
      float focus = smoothstep(0.0, 1.2, under) * exp(-under * 0.07);
      float lines = mix(1.0, exp(clamp(bend * 2.1, -1.4, 1.9)) * 0.86, focus);
      vec3 lit = bed * (uKey * max(L.y, 0.0) * lines * sunOn + skyUp * 0.95) * 0.92;
      vec3 way = exp(-EXT * (run + under / max(L.y, 0.45) * 0.8));
      vec3 seen = lit * way;
      // Shallow water over white sand is lit from both sides: that is the turquoise.
      float fill = 1.0 - exp(-run * 0.16);
      vec3 lagoon = vec3(0.012, 0.135, 0.15) * entering * exp(-under * 0.16);
      water = seen + (body + lagoon) * fill;
      water = mix(water, body, smoothstep(16.0, 26.0, deepHere));
    }
    water += glow * (1.0 - 0.5 * milk) * smoothstep(0.35, 1.4, H);
  }

  // ---------------- the sky in it ----------------
  float s2 = rough2 + 0.0011 + 0.0007 * dist / (dist + 60.0) + 0.012 * away;
  float rough = sqrt(s2);
  float F0 = 0.02;
  float fres = F0 + (1.0 - F0) * pow(1.0 - min(nv, 1.0), 5.0 * exp(-2.69 * rough)) / (1.0 + 22.7 * pow(rough, 1.5));
  vec3 R = reflect(-V, Nw);
  vec3 col;
  if (below) {
    // From underneath: a round window of sky, and all round it the sea looking back at itself.
    vec3 T = refract(-V, Nw, 1.333);
    float win = dot(T, T) > 0.0 ? 1.0 - (0.02 + 0.98 * pow(1.0 - clamp(dot(-T, Nw), 0.0, 1.0), 5.0)) : 0.0;
    vec3 out1 = dot(T, T) > 0.0 ? dySky(normalize(vec3(T.x, abs(T.y), T.z)), 0.2) + uKey * 3.0 * pow(max(dot(T, L), 0.0), 220.0) : vec3(0.0);
    // It is the light of the water he is in, whatever the shade in the hollow on the other side of it.
    vec3 lit = uKey * max(L.y, 0.0) + skyUp * 1.15;
    vec3 in1 = (DEEP * 2.4 + vec3(0.005, 0.05, 0.06)) * lit * mix(1.0, 0.72 + 0.5 * clamp(R.y + 0.35, 0.0, 1.0), inTube);
    // Through the wall of a hollow one sees the other wall of it, and no sky.
    out1 = mix(out1 * vec3(0.72, 0.95, 1.0), lit * vec3(0.03, 0.20, 0.21) + roof * 0.5, inTube);
    col = mix(in1, out1, win);
    // White water from below is a ceiling of clouds: light where it is thin, dark where it hangs down into the sea.
    float cloud = clamp(mix(lump, drawn, 0.55 * inTube) + 0.35 * dot(lumpG, L.xz), 0.0, 1.0);
    vec3 fl = mix(vec3(0.035, 0.20, 0.25), vec3(0.30, 0.62, 0.66), smoothstep(0.12, 0.88, cloud) * mix(1.0, 0.45 + 0.55 * room, boil)) * lit * (0.8 + 0.6 * toward);
    col = mix(col, fl, foam * 0.9);
  } else {
    // A steep face looks at the sea in front of it, not at the sky.
    float up = R.y;
    vec3 Rs = vec3(R.x, abs(R.y) * 0.9 + 0.02, R.z);
    vec3 mirror = dySky(normalize(Rs), clamp(rough * 2.2, 0.0, 1.0));
    vec3 seaBack = body * 2.0 + dySky(normalize(vec3(R.x, 0.04, R.z)), 1.0) * 0.25;
    mirror = mix(seaBack, mirror, smoothstep(-0.12, 0.06, up));
    if (inTube > 0.0) {
      // Inside the barrel the wall mirrors the bright mouth, the lit roof, and the dark foot of the wave.
      vec3 cave = mix(body * 1.4 + roof * 0.1, roof * 0.95, smoothstep(-0.25, 0.5, up));
      cave = mix(cave, dySky(normalize(vec3(R.x, max(up, 0.03), R.z)), 0.5), smoothstep(cos(min(wideOpen * 1.35, 1.5)), cos(wideOpen * 0.55), dot(R, normalize(e3 + vec3(0.0, 0.1, 0.0)))));
      mirror = mix(mirror, cave, inTube);
    }
    col = mix(water, mirror, fres);

    // ---------------- the sun on it ----------------
    vec3 Hv = normalize(V + L);
    float nh = max(dot(Nw, Hv), 0.0), nl = max(dot(Nw, L), 0.0), vh = max(dot(V, Hv), 0.0);
    float a2 = clamp(2.0 * s2 * 1.6 + 0.00025, 0.0003, 0.25);
    float dd = nh * nh * (a2 - 1.0) + 1.0;
    float D = a2 / (3.14159 * dd * dd);
    float k = sqrt(a2) * 0.5; float G = 1.0 / ((nl * (1.0 - k) + k) * (nv * (1.0 - k) + k) * 4.0 + 1e-3);
    float Fs = F0 + (1.0 - F0) * pow(1.0 - min(vh, 1.0), 5.0);
    col += uKey * min(D * G * Fs * nl, 60.0) * sunOn * (1.0 - foam) * 1.0;

    // ---------------- the foam on it ----------------
    if (foam > 0.003) {
      vec2 fg = lumpG * mix(1.4, 3.4, boil);
      // Its front is a heap of froth and not a wall: the light gets in from above, and a low one does not reach to shade itself.
      float heap = boil * (1.0 - clamp(N.y, 0.0, 1.0)) * smoothstep(-0.2, 0.2, sigma);
      vec3 Nf = normalize(normalize(N + vec3(0.0, 1.2 * heap, 0.0)) - (dot(fg, n) * Tn / sqrt(stretch) + dot(fg, vec2(-n.y, n.x)) * Te / sqrt(wide)));
      float wrap = clamp((dot(Nf, L) + 0.35) / 1.35, 0.0, 1.0);
      float sunFoam = mix(sunOn, 1.0, heap * mix(0.8, 0.25, smoothstep(0.8, 6.0, H)));
      float hole = mix(0.62, 1.0, smoothstep(0.12, 0.62, lump)) * mix(1.0, mix(0.58, 1.0, room), boil);
      // Under a high sun it is the whitest thing there is, and a little blue with it; a low one may gild it.
      vec3 white = mix(vec3(0.90, 0.93, 0.94), vec3(0.80, 0.87, 0.91), smoothstep(0.45, 0.85, L.y));
      vec3 amb = mix(skyUp, dySky(normalize(vec3(Nf.x, max(Nf.y, 0.08), Nf.z)), 1.0), 0.45) * mix(0.6, 1.0, Nf.y * 0.5 + 0.5) * openSky + inTube * (roof * 0.5 + mouthSky * fromMouth * 0.7);
      // White is white to an eye that has got used to the blue.
      amb = mix(amb, vec3(dot(amb, vec3(0.3, 0.5, 0.2))) * vec3(0.96, 1.0, 1.05), 0.38);
      // On a wave with the sun behind it even the froth takes the colour of the light that comes through.
      amb += uKey * through * tint * behind * standing * 0.3;
      // Froth on the roof is a paper lamp: the light is behind it.
      amb += ceiling * exp(-body3 * 0.35) * (uKey * (0.10 + 0.30 * max(-NL, 0.0) + 0.22 * toward * toward) + skyUp * 0.55) * mix(0.72, 1.12, drawn);
      // Foam is thick with light: the sun behind a lip or a boiling front comes out of it, warm.
      float hot = behind * (0.25 + 0.75 * toward * toward) * exp(-body3 * 0.4);
      // On the side the sun is on, an evening gilds foam only a little: any more, and it is a beach.
      vec3 plain = mix(uKey, vec3(dot(uKey, vec3(0.3, 0.5, 0.2))) * vec3(1.0, 0.985, 0.95), 0.6);
      vec3 fc = white * (plain * (wrap * 0.92 * mix(0.16, 1.0, sunFoam)) + uKey * hot * 0.5 + amb * 1.05) * 0.95 * hole;
      fc += body * 0.6;
      // A calm sea at night carries the lit clouds, and froth beside them would lie on it like dirt: it is never the darker of the two.
      fc = mix(fc, max(fc, col * 1.12), uNight);
      // Thin foam shows the water it lies on.
      col = mix(col, fc, foam * mix(0.72, 0.985, smoothstep(0.15, 0.8, cover)));
    }
    // The rider's shadow, soft: it is what sits the board on the water.
    vec3 rel = uBody.xyz - vWorld; float tl = dot(rel, L);
    if (uBody.w > 0.0 && dist < 60.0) {
      vec3 off = rel - L * tl; float dark = (1.0 - smoothstep(0.15, 0.75 + 0.05 * abs(tl), length(off * vec3(1.0, 0.72, 1.0)))) * step(-0.6, tl);
      col *= 1.0 - 0.34 * dark * uBody.w * sunOn;
    }
  }

  // ---------------- night: the sea lights up where it is stirred ----------------
  float stirred = clamp(wake.b * 1.2 + wake.r * 0.35 + boil * 0.32 * lump + own * 0.12, 0.0, 1.6);
  col += vec3(0.015, 0.42, 0.62) * uNight * stirred * (0.35 + 0.65 * foam) * 0.55;

#ifdef DEBUG
  if (DEBUG == 1) col = N * 0.5 + 0.5;
  if (DEBUG == 2) col = vec3(B < 0.0 ? 1.0 + B : 0.0, B > 0.0 ? B / 3.0 : 0.0, fract(sigma));
  if (DEBUG == 3) col = vec3(cover, foam, inTube);
  if (DEBUG == 4) col = vec3(sunOn);
  if (DEBUG == 5) col = through;
  if (DEBUG == 6) col = glow;
#endif
  // At a triangle's very edge the numbers can overshoot: never let one out.
  outColor = vec4(clamp(dyAir(col, vWorld), 0.0, 200.0), 1.0);
}
`;

export type WaterView = {
  readonly mesh: THREE.Mesh;
  readonly wake: Wake;
  /** The white-water tile: others may use it (spray, the wet sand). */
  readonly foamTile: THREE.Texture;
  /** Once a frame, before the scene is drawn. `eye` is the water under the camera at rest. */
  update(renderer: THREE.WebGLRenderer, frame: Pick<Frame, "time" | "dt" | "rider" | "camera">, eye: readonly [number, number], cuts: Cut[]): void;
  /** The light that casts shadows: the sun or the moon. */
  setKey(dir: readonly [number, number, number], light: readonly [number, number, number]): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
};

export function createWater(renderer: THREE.WebGLRenderer, sea: SeaUniforms, quality: QualityTier): WaterView {
  const type = floatTarget(renderer);
  const aniso = Math.min(8, renderer.capabilities.getMaxAnisotropy());
  const uniforms: Record<string, THREE.IUniform> = {
    ...sea,
    ...air,
    // The bottom that is seen through it: filled when the island is built.
    ...SEABED_UNIFORMS,
    uEye: { value: new THREE.Vector4(0, 0, 0, 1) },
    uRider: { value: new THREE.Vector2() },
    uBody: { value: new THREE.Vector4(0, -99, 0, 0) },
    uKeyDir: { value: new THREE.Vector3(-0.6, 0.4, 0.7).normalize() },
    uKey: { value: new THREE.Vector3(3, 2.6, 2) },
    uChopFar: { value: null },
    uChopNear: { value: null },
    uChopSize: { value: 256 },
    uLostFar: { value: new Float32Array(10) },
    uLostNear: { value: new Float32Array(10) },
    uFoamTile: { value: null },
    /** 1: look twice for where the eye meets the bottom. */
    uFine: { value: 1 },
    uWake: { value: null },
    uWakeAt: { value: new THREE.Vector3(0, 0, 1) },
  };
  const material = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    uniforms,
    side: THREE.DoubleSide,
    ...WATER,
    ...BACK,
  });
  const mesh = new THREE.Mesh(new THREE.BufferGeometry(), material);
  mesh.frustumCulled = false;
  mesh.matrixAutoUpdate = false;
  mesh.renderOrder = -1;
  mesh.name = "sea";

  let tier: QualityTier | null = null;
  let chop: Chop | null = null;
  let tile: THREE.WebGLRenderTarget | null = null;
  let wake: Wake | null = null;
  let wakeSize = 0;
  let foamSize = 0;

  const setQuality = (q: QualityTier) => {
    if (q === tier) return;
    tier = q;
    const t = TIERS[q];
    mesh.geometry.dispose();
    mesh.geometry = fan(t.rings, t.spokes);
    chop?.dispose();
    chop = createChop(t.chop, type, aniso);
    uniforms.uChopFar.value = chop.far;
    uniforms.uChopNear.value = chop.near;
    uniforms.uChopSize.value = t.chop;
    uniforms.uLostFar.value = chop.lostFar;
    uniforms.uLostNear.value = chop.lostNear;
    if (foamSize !== t.foam) {
      tile?.dispose();
      tile = drawFoamTile(renderer, t.foam, aniso);
      foamSize = t.foam;
      uniforms.uFoamTile.value = tile.texture;
    }
    if (wakeSize !== t.wake) {
      wake?.dispose();
      wake = createWake(t.wake, type);
      wakeSize = t.wake;
    }
    // A number and not a #define: nothing may have to be compiled in the middle of a wave.
    uniforms.uFine.value = t.fine;
  };
  setQuality(quality);

  return {
    mesh,
    get wake() {
      return wake as Wake;
    },
    get foamTile() {
      return (tile as THREE.WebGLRenderTarget).texture;
    },
    update(r, frame, eye, cuts) {
      chop?.update(r, frame.time);
      const [ra, rb] = frame.rider.rest;
      wake?.update(r, ra, rb, frame.dt, cuts);
      if (wake) {
        uniforms.uWake.value = wake.uniforms.uWake.value;
        (uniforms.uWakeAt.value as THREE.Vector3).copy(wake.uniforms.uWakeAt.value);
      }
      const [fx, , fz] = frame.camera.forward;
      const l = Math.hypot(fx, fz) || 1;
      // The fan's own "ahead" is north, -z.
      (uniforms.uEye.value as THREE.Vector4).set(eye[0], eye[1], fx / l, -fz / l);
      (uniforms.uRider.value as THREE.Vector2).set(ra, rb);
      const p = frame.rider.pos;
      (uniforms.uBody.value as THREE.Vector4).set(p[0], p[1] + 0.75, p[2], frame.rider.pose.mode === "fall" ? 0 : 1);
    },
    setKey(dir, light) {
      (uniforms.uKeyDir.value as THREE.Vector3).set(dir[0], dir[1], dir[2]);
      (uniforms.uKey.value as THREE.Vector3).set(light[0], light[1], light[2]);
    },
    setQuality,
    dispose() {
      mesh.geometry.dispose();
      material.dispose();
      chop?.dispose();
      tile?.dispose();
      wake?.dispose();
    },
  };
}
