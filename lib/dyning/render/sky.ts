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
 * what the water mirrors and what distance fades into. And the plan they
 * were built from goes to `air.uSkyShade`: seen from above, clouds are
 * shadows, and dyAir lets them wander over the far land and sea.
 *
 * Far out to the south-south-east stands one thunderhead, always the same,
 * fifteen times as big as the rest. It has a small map of its own.
 */
import * as THREE from "three";
import type { Light, QualityTier, V3 } from "../types";
import { air, hour, PAINT_GLSL, settled, waterline } from "./light";
import { TURN } from "./order";
import { floatTarget } from "./pass";
import { handOver } from "./pictures";

type Budget = {
  /** The cloud map, the far cloud's, and the finished sky. */
  w: number;
  h: number;
  farW: number;
  farH: number;
  mapW: number;
  mapH: number;
  /** Tiles across and up in the cloud map: one is drawn a frame. */
  tx: number;
  ty: number;
  /** Steps along a ray, at most. */
  steps: number;
};
const BUDGETS: Record<QualityTier, Budget> = {
  low: { w: 1536, h: 256, farW: 320, farH: 112, mapW: 512, mapH: 128, tx: 12, ty: 8, steps: 72 },
  medium: { w: 3072, h: 512, farW: 512, farH: 176, mapW: 1024, mapH: 256, tx: 24, ty: 8, steps: 96 },
  high: { w: 4096, h: 768, farW: 768, farH: 256, mapW: 1024, mapH: 256, tx: 32, ty: 8, steps: 128 },
};
/** The far cloud's map is drawn in this many strips. */
const STRIPS = 8;

/** How long one map takes to give way to the next, s. */
const FADE_SECONDS = 3;
/** Clouds drawn for another hour than this (in days) or this long ago (s) are out of date: the clock has been moved. */
const OTHER_HOUR = 0.045;
const LONG_AGO = 45;
/** While time stands still and somebody drags the hour about, a much smaller difference shows. */
const DRAGGED = 0.012;
/** Then the next ones are drawn in this many frames, and simply take their place. */
const HURRY = 4;

/** The trade wind: from the east-north-east, km/s. The rows of clouds lie along it. */
const WIND: readonly [number, number] = [-0.0114, 0.0038];

/** What the shaded side of a cloud leans to. */
const SHADE: V3 = [1.0, 0.92, 1.12];
/** The last light on the thunderhead, when the sun has gone from everything else. */
const ROSE: V3 = [2.7, 1.0, 0.74];

/** Side of the square of clouds that repeats, km. */
const TILE = 28;
/** The same for their shadows. Half the size: one true shadow would cover the island from shore to shore, and patches of light are the picture. */
const SHADE_TILE = 8;
/** Cloud bottoms, and the tallest cloud above them, km. */
const BASE = 0.8;
const SPAN = 2.2;
/** The volume that says how far it is to the outline of a cloud: cells across (a power of two) and up, and what it can hold, km outside and inside. */
const HULL = 256;
const HULL_UP = 24;
const OUTSIDE = 0.3;
const INSIDE = 0.5;
/** The furthest a gap is measured, and how far round a roof is good for, km. */
const GAP = 3;
const ROOF = 0.4;
/** And how far the wind and the puffs may carry a cloud beyond its outline: the marcher must know. */
const PULL = 0.4;

/** The square of ice cloud that repeats, km: along the way it is combed, and across. */
const ICE: readonly [number, number] = [84, 66];

/** The thunderhead: which way over the ground (x, z), how far off, km, and the piece of sky its map covers: half its width in radians, and the sine of its height. */
const FAR_AT: readonly [number, number] = [Math.sin((150 * Math.PI) / 180), -Math.cos((150 * Math.PI) / 180)];
const FAR_OFF = 40;
const FAR_WIDE = 0.56;
const FAR_TALL = 0.34;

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
float spread(vec2 p) { return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); } // neighbours share out 0..1 between them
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
 * puffs with creases between them, three sizes; y: the same, finer; z and
 * w: soft drifts for bending things.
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
  return clamp(1.0 - best * 2.0, 0.0, 1.0);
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
  float s2 = soft(p + 0.625, 4.0) * 0.65 + soft(p + 0.875, 8.0) * 0.35;
  o = vec4(a * 0.44 + b * 0.34 + c * 0.22, b * 0.3 + c * 0.42 + d * 0.28, s, s2);
}
`;

/**
 * High ice cloud, over a tile that is drawn once. First where the crystals
 * fall from (x), and which way the wind turns up there (y, z); then each is
 * drawn out down that wind into a tail that thins as it goes. That is done
 * twice: the long strides of the second combing are wider than the grain,
 * and without a short one before it they would leave a row of beads.
 */
const ICE_HEAD = /* glsl */ `
${HEAD}
in vec2 vUv; out vec4 o;
const vec2 ICE = vec2(${ICE[0].toFixed(1)}, ${ICE[1].toFixed(1)}); // km to a tile
`;
const SEED_FRAG = /* glsl */ `
${ICE_HEAD}
float vn(vec2 p, vec2 n) {
  p *= n; vec2 i = floor(p), f = p - i; f = f * f * (3.0 - 2.0 * f);
  vec2 j = mod(i + 1.0, n); i = mod(i, n);
  return mix(mix(hash(i + n), hash(vec2(j.x, i.y) + n), f.x), mix(hash(vec2(i.x, j.y) + n), hash(j + n), f.x), f.y);
}
void main() {
  vec2 p = vUv;
  float bank = vn(p + 0.11, vec2(3, 3)) * 0.55 + vn(p + 0.57, vec2(8, 7)) * 0.45;
  float tuft = vn(p + 0.23, vec2(31, 27)) * 0.6 + vn(p + 0.41, vec2(67, 59)) * 0.4;
  float grain = vn(p + 0.79, vec2(410, 330));
  float x = smoothstep(0.46, 0.80, bank) * smoothstep(0.42, 0.82, tuft) * (0.1 + 1.5 * grain * grain * grain);
  float turn = 2.6 * (vn(p + 0.37, vec2(3, 4)) - 0.5) + 1.3 * (vn(p + 0.63, vec2(7, 6)) - 0.5);
  o = vec4(x, cos(turn) * 0.5 + 0.5, sin(turn) * 0.5 + 0.5, 1.0);
}
`;
const COMB_FRAG = /* glsl */ `
${ICE_HEAD}
uniform sampler2D uSeed;
uniform float uStride, uLast; // km; and whether this is the combing that shows
void main() {
  vec2 p = vUv, way = textureLod(uSeed, p, 0.0).yz;
  float ice = 0.0, all = 0.0, w = 1.0;
  for (int i = 0; i < 64; i++) {
    vec3 s = textureLod(uSeed, p, 0.0).xyz;
    ice += s.x * w; all += w; w *= 0.955;
    p -= normalize(s.yz - 0.5) * uStride / ICE;
  }
  ice /= all;
  o = vec4(mix(ice, smoothstep(0.015, 0.40, ice), uLast), way, 1.0);
}
`;

/**
 * A tile of the cloud map. Out: x sun, y sky from above, z light from below,
 * all already weighed by how much shows; w how much of the sky is hidden.
 */
const CLOUD_FRAG = /* glsl */ `
${HEAD}
in vec2 vUv; out vec4 o;
uniform sampler3D uBillow, uHull;
uniform sampler2D uPlan;
uniform vec3 uToLight;
uniform vec2 uDrift;
uniform vec2 uSize;
uniform float uSeed;
uniform int uSteps; // not a constant: the same program serves every quality, so changing it costs no compiling in the middle of a wave
const float BASE = ${BASE.toFixed(3)}, SPAN = ${SPAN.toFixed(3)}, TILE = ${TILE.toFixed(1)}, GAP = ${GAP.toFixed(1)};
// How much a kilometre of cloud stops of the sunlight, and of the view: firmer, or the small puffs would melt together.
const float THICK = 34.0, SOLID = 80.0;
// The wind is stronger higher up: they lean.
const vec2 LEAN = vec2(0.26, -0.09);

// How far inside the outline of a cloud, km; outside it is below nought. See planClouds.
float hull(vec3 q) {
  vec3 at = vec3(q.x + uDrift.x, q.y, q.z + uDrift.y);
  // Nothing up there is round: the wind pulls it about.
  vec2 pull = textureLod(uBillow, at / 2.3 + 0.4, 1.0).wz - 0.5;
  vec2 p = (at.xz + LEAN * q.y + pull * 0.6) / TILE;
  return textureLod(uHull, vec3(p, (q.y + 0.05) / (SPAN + 0.1)), 0.0).x * ${(OUTSIDE + INSIDE).toFixed(3)} - ${OUTSIDE.toFixed(3)};
}
// How deep the creases go between the puffs: in keeping with the size of the cloud, or they would split the head of a small one.
float relief(float top) { return 0.335 * clamp(top, 0.15, 1.3); }
// x: how thick the cloud is, 0..1. y: about how far that is from changing, km: below nought it is empty here.
vec2 dense(vec3 q, float top, float d, float fine, float mip) {
  if (q.y < -0.04) return vec2(0.0, -0.05);
  // Heaped above, calm below.
  float calm = smoothstep(0.02, 0.38, q.y), deep = relief(top) * (0.6 + 0.4 * calm);
  vec3 at = vec3(q.x + uDrift.x, q.y, q.z + uDrift.y);
  vec3 n = textureLod(uBillow, at / 2.4, mip).xyz;
  // The bottom is flat, and the edge round it is rounded off.
  float skin = d + deep * 0.5, sole = (q.y + 0.05) * 3.0;
  float s = (skin <= 0.0 ? skin : skin + sole - sqrt(skin * skin + sole * sole)) - deep * (1.0 - n.x);
  // Small clouds are rags, and so is the rim of a big one's foot: it is always just coming or going. But mostly where the
  // cloud is soft: torn where it is firm, it sheds crumbs.
  float soft = smoothstep(0.34, 0.66, n.z);
  float rag = max(smoothstep(0.55, 0.12, top) * (0.6 + 0.4 * soft), smoothstep(0.26, 0.04, q.y) * 0.8 * soft);
  if (fine > 0.0) {
    float m = textureLod(uBillow, at / 0.55 + n.z * 0.15, mip).y;
    s -= fine * (0.036 + 0.040 * rag) * (1.0 - m);
  }
  float foot = smoothstep(-0.03, 0.09, q.y - 0.20 * (n.z - 0.42));
  // Firm in one place and coming undone in the next.
  return vec2(clamp(s / (0.015 + 0.085 * rag * soft), 0.0, 1.0) * foot, s);
}
float lobe(float c, float g) { float k = 1.0 + g * g - 2.0 * g * c; return (1.0 - g * g) / (k * sqrt(k)); }

void main() {
  vec3 d = dirOf(vUv);
  // Low down the rays run almost level: end where haze has taken everything.
  float tIn = reach(d.y, BASE - 0.03), tOut = min(reach(d.y, BASE + SPAN), 75.0);
  float flatness = max(length(d.xz), 0.05);
  float pixel = 6.2831853 / uSize.x;
  float dice = spread(gl_FragCoord.xy + uSeed);
  float t = tIn + dice * 0.7 * max(0.011, tIn * pixel);
  float through = 1.0;
  vec3 got = vec3(0.0);
  float where = 0.0, seen = 0.0;
  float c = dot(d, uToLight);
  // Forward: the silver edge, a thread and no more, or every small cloud before the sun would wear a neon tube. Back and around: the
  // white body. And what has been thrown about inside for a while: a small cloud glows with it, a big one keeps it.
  float edge = 0.50 * lobe(c, 0.74), p0 = 0.5 * lobe(c, -0.18), p1 = 0.55 * lobe(c, 0.45) + 0.6, p2 = 0.4 + 0.9 * lobe(c, 0.35);
  for (int i = 0; i < uSteps; i++) {
    if (t > tOut || through < 0.015) break;
    float fine = max(0.011, t * pixel * 1.1);
    vec3 q = vec3(d.x * t, rise(d.y, t) - BASE, d.z * t);
    // Over open sea, and over the roofs: long steps.
    vec3 p = textureLod(uPlan, (q.xz + uDrift + LEAN * q.y) / TILE, 0.0).xyz * vec3(SPAN, SPAN, GAP);
    if (p.z > fine) { t += p.z / flatness; continue; }
    if (q.y > p.y) { t += ${ROOF.toFixed(2)} / flatness; continue; }
    float h = hull(q), deep = relief(p.x);
    // No puff stands out further than this.
    float off = -h - 0.36 * deep;
    if (off > 0.0) { t += max(fine, off * 0.75); continue; }
    // The smallest puffs, while a cell of the map is small enough to hold them; after that they would only be beads.
    float near = clamp(1.3 - t * pixel / 0.017, 0.0, 1.0);
    float mip = max(0.0, log2(t * pixel / 0.022));
    vec2 thick = dense(q, p.x, h, near, mip);
    float s = thick.x;
    // Long strides across the creases, and half ones through the skin, or it would show how they fell.
    float stride = max(fine * 0.5, thick.y * -0.45);
    if (s > 0.004) {
      // How much cloud lies between here and the light.
      float od = 0.0, far = 0.0;
      for (int k = 0; k < 5; k++) {
        float leg = 0.045 * exp2(float(k) * 1.02);
        vec3 l = q + uToLight * (far + leg * 0.5);
        far += leg;
        float lh = hull(l);
        if (lh > -0.36 * deep) od += dense(l, p.x, lh, k < 2 ? near * 0.7 : 0.0, mip + float(k) * 0.5).x * leg;
      }
      od *= THICK;
      // The creases between the puffs lie deeper than their heads, and get less from everywhere.
      float open = exp(-max(h + 0.3 * deep, 0.0) * 4.5);
      float sun = edge * exp(-od * 1.9) + p0 * exp(-od) + 0.50 * p1 * exp(-od * 0.36) * (0.45 + 0.55 * open) + 0.20 * p2 * exp(-od * 0.09) * (0.4 + 0.6 * open);
      // Thin edges facing the light are darker than the body behind them.
      sun *= 1.0 - 0.45 * exp(-s * fine * THICK * 3.0 - od * 1.5) * (0.5 - 0.5 * c);
      float tall = clamp(q.y / max(p.x, 0.25), 0.0, 1.0);
      float sky = ((0.35 + 0.65 * tall) * mix(1.0, exp(-max(p.x - q.y, 0.0) * 1.6), 0.75) + 0.12) * (0.45 + 0.65 * open);
      // A thick belly is darker than a thin one.
      float sea = ((1.0 - tall) * (1.0 - tall) * 0.8 + 0.12) * (0.62 + 0.85 * exp(-max(h, 0.0) * 6.0));
      float lets = exp(-s * SOLID * stride);
      float w = through * (1.0 - lets);
      got += w * vec3(sun, sky, sea);
      where += w * t; seen += w;
      through *= lets;
    }
    t += stride;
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

/**
 * The thunderhead: a tower with lesser ones round its foot, one head that
 * shoots through, and the flat roof that the high wind has drawn out of it.
 * Its map covers only the piece of sky it stands in. Out: as above.
 */
const FAR_GLSL = /* glsl */ `
const vec2 FAR_AHEAD = vec2(${FAR_AT[0].toFixed(5)}, ${FAR_AT[1].toFixed(5)}), FAR_RIGHT = vec2(${(-FAR_AT[1]).toFixed(5)}, ${FAR_AT[0].toFixed(5)});
const float FAR_WIDE = ${FAR_WIDE.toFixed(3)}, FAR_TALL = ${FAR_TALL.toFixed(3)};
`;
const FAR_FRAG = /* glsl */ `
${HEAD}
${FAR_GLSL}
in vec2 vUv; out vec4 o;
uniform sampler3D uBillow;
uniform vec3 uToLight;
uniform float uDusk; // below this height the sun has set already, km
const float OFF = ${FAR_OFF.toFixed(1)}, THICK = 3.6;
float head(vec3 q, float x, float z, float tall, float r) { return r - length(vec3(q.x - x, max(q.y - tall + r, 0.0), q.z - z)); }
// How deep inside, km. x to the right, y up, z away from us.
float inside(vec3 q) {
  float waist = 5.6 + 1.6 * smoothstep(7.5, 2.5, q.y) + 2.6 * smoothstep(8.2, 11.6, q.y);
  float d = min(waist - length(vec2(q.x + 0.12 * q.y - 0.6, q.z)), 12.2 - q.y);
  d = max(d, max(head(q, -0.9, 0.0, 13.9, 3.0), head(q, 4.3, -1.8, 9.2, 2.6)));
  d = max(d, max(head(q, 6.7, -0.6, 7.0, 2.4), head(q, 9.3, 0.4, 4.9, 2.1)));
  d = max(d, max(head(q, 12.0, -0.4, 3.2, 1.7), head(q, -4.7, -1.9, 7.4, 2.4)));
  d = max(d, max(head(q, -6.9, -0.3, 4.8, 2.1), head(q, -9.4, 0.5, 2.9, 1.6)));
  d = max(d, max(head(q, 1.3, -4.0, 6.4, 2.4), head(q, -2.3, -3.8, 4.7, 2.2)));
  float edge = length(vec2((q.x + 6.0) / (q.x > -6.0 ? 14.0 : 18.0), q.z / 10.0));
  float thin = mix(2.2, 0.3, smoothstep(0.1, 1.0, edge));
  return max(d, min(min(12.0 - q.y, q.y - 12.0 + thin), (1.0 - edge) * 8.0));
}
float dense(vec3 q, float deep) {
  if (deep <= 0.0) return 0.0;
  float ice = smoothstep(9.0, 11.2, q.y);
  // Turrets on turrets, none so small that the map, which has a cell to every ninety metres, would turn them to grain.
  vec3 a = textureLod(uBillow, q / 13.0 + 0.1, 0.0).xyz, b = textureLod(uBillow, q / 7.7 + 0.3, 0.0).xyz;
  // Heaped below, combed out along the wind above.
  float comb = textureLod(uBillow, vec3(q.x / 34.0, q.y / 9.0, q.z / 6.0) + 0.17, 0.0).z;
  float s = deep - mix(2.3, 0.2, ice) * (1.0 - a.x) - mix(0.36, 0.1, ice) * (1.0 - b.y) - ice * max(0.0, 0.62 - comb) * 2.6 * exp(-deep * 0.8);
  return clamp(s / mix(0.14, 0.7, ice), 0.0, 1.0) * smoothstep(0.65, 1.0, q.y);
}
float lobe(float c, float g) { float k = 1.0 + g * g - 2.0 * g * c; return (1.0 - g * g) / (k * sqrt(k)); }
void main() {
  float across = (vUv.x - 0.5) * 2.0 * FAR_WIDE, y = vUv.y * FAR_TALL, r = sqrt(1.0 - y * y);
  vec3 way = vec3(sin(across) * r, y, cos(across) * r);
  vec3 L = vec3(dot(uToLight.xz, FAR_RIGHT), uToLight.y, dot(uToLight.xz, FAR_AHEAD));
  float t = (OFF - 11.0) / way.z + spread(gl_FragCoord.xy) * 0.22, end = (OFF + 11.0) / way.z;
  float c = dot(way, L);
  float p0 = 0.62 * lobe(c, 0.7) + 0.5 * lobe(c, -0.18), p1 = 0.55 * lobe(c, 0.4) + 0.6;
  float through = 1.0;
  vec4 got = vec4(0.0);
  for (int i = 0; i < 72; i++) {
    if (t > end || through < 0.02) break;
    vec3 q = vec3(way.x * t, rise(y, t), way.z * t - OFF);
    float deep = inside(q);
    if (deep < -0.15) { t += -deep * 0.75; continue; }
    float s = dense(q, deep);
    if (s > 0.004) {
      float od = 0.0, far = 0.0;
      for (int k = 0; k < 5; k++) {
        float leg = 0.3 * exp2(float(k));
        vec3 l = q + L * (far + leg * 0.5);
        far += leg;
        od += dense(l, inside(l)) * leg;
      }
      od *= THICK;
      float sun = p0 * exp(-od) + 0.50 * p1 * exp(-od * 0.34) + 0.20 * exp(-od * 0.09);
      sun *= smoothstep(uDusk - 0.5, uDusk + 0.9, q.y);
      float tall = clamp(q.y / 11.0, 0.0, 1.0);
      float sky = (0.35 + 0.65 * tall) * mix(1.0, exp(-max(deep, 0.0) * 0.7), 0.6) + 0.12;
      float sea = (1.0 - tall) * (1.0 - tall) * 0.8 + 0.1;
      // The haze is thick below and thin above: its foot is all but gone, its roof stands clear.
      float high = max(q.y, 0.05) / 2.4;
      float clear = exp(-(t / 34.0) * 1.05 * (1.0 - exp(-high)) / high);
      float lets = exp(-s * THICK * 0.22);
      got += vec4(sun, sky, sea, 1.0) * (through * (1.0 - lets) * clear);
      through *= lets;
    }
    t += 0.22;
  }
  o = got;
}
`;

/** Reading the cloud maps: both slid to where the wind has taken them by now, and lit by the hour. */
const SHOW_GLSL = /* glsl */ `
${FAR_GLSL}
uniform sampler2D uCloudA, uCloudB, uFarA, uFarB, uCirrus;
uniform sampler3D uBillow;
uniform vec2 uSlideA, uSlideB, uHighDrift, uNow;
uniform float uFade;
uniform vec3 uCloudSun, uCloudSky, uCloudSea, uHighSun, uFarSun;
vec3 slide(vec3 d, vec2 by) {
  float t = reach(d.y, 1.25);
  vec2 p = d.xz * t - by;
  return normalize(vec3(p.x, d.y * t, p.y));
}
#ifdef CLOSE
// On the dome each of the map's cells is two or three pixels wide: a rounder filter than the plain one, or they show as a grid.
vec4 readClouds(sampler2D t, vec2 uv) {
  vec2 size = vec2(textureSize(t, 0)), p = uv * size - 0.5, i = floor(p), f = p - i, r = 1.0 - f;
  vec2 far0 = r * r * r / 6.0, far1 = f * f * f / 6.0;
  vec2 w1 = far1 + (1.0 + 3.0 * f * (1.0 + f * r)) / 6.0, w0 = 1.0 - w1;
  vec2 at0 = (i + 0.5 - far0 / w0) / size, at1 = (i + 1.5 + far1 / w1) / size;
  return (textureLod(t, at0, 0.0) * w0.x + textureLod(t, vec2(at1.x, at0.y), 0.0) * w1.x) * w0.y
    + (textureLod(t, vec2(at0.x, at1.y), 0.0) * w0.x + textureLod(t, at1, 0.0) * w1.x) * w1.y;
}
#else
vec4 readClouds(sampler2D t, vec2 uv) { return textureLod(t, uv, 0.0); }
#endif
// Both drawings only while one fades into the other.
vec4 cloudsAt(vec3 d) {
  if (uFade <= 0.0) return readClouds(uCloudA, uvOf(slide(d, uSlideA)));
  vec4 b = readClouds(uCloudB, uvOf(slide(d, uSlideB)));
  return uFade >= 1.0 ? b : mix(readClouds(uCloudA, uvOf(slide(d, uSlideA))), b, uFade);
}
// The thunderhead, if it stands that way. It is too far off for the wind to show.
vec3 behind(vec3 c, vec3 d) {
  float ahead = dot(d.xz, FAR_AHEAD);
  vec2 uv = vec2(atan(dot(d.xz, FAR_RIGHT), max(ahead, 1e-4)) / (2.0 * FAR_WIDE) + 0.5, d.y / FAR_TALL);
  if (ahead <= 0.0 || abs(uv.x - 0.5) >= 0.5 || abs(uv.y - 0.5) >= 0.5) return c;
  vec4 k = mix(textureLod(uFarA, uv, 0.0), textureLod(uFarB, uv, 0.0), uFade);
  return c * (1.0 - k.w) + k.x * uFarSun + k.y * uCloudSky + k.z * uCloudSea;
}
// The map is coarser than the screen. What it cannot hold is put back here from the noise the clouds were cut with: a finer edge, and a grain in the light.
vec4 crisp(vec4 k, vec3 d, float px) {
  if (k.w < 0.004) return k;
  float t = reach(d.y, 1.3);
  float near = clamp(1.5 - t * px / 0.006, 0.0, 1.0);
  if (near <= 0.0) return k;
  // On a ball round the eye, not on the slanting sheet the clouds lie in, or it would be squeezed into fur. The ball doubles with distance, one fading into the next.
  float z = log2(t), T = exp2(floor(z));
  vec3 by = vec3(uNow.x, 0.0, uNow.y);
  vec2 n1 = textureLod(uBillow, (d * T + by) / 0.15, 0.0).xy, n2 = textureLod(uBillow, (d * T * 2.0 + by) / 0.15, 0.0).xy;
  float n = dot(mix(n1, n2, fract(z)), vec2(0.6, 0.4)) - 0.46;
  float a = k.w + n * 0.5 * near * sqrt(k.w) * (1.0 - k.w * k.w);
  a = clamp(mix(a, smoothstep(0.05, 0.95, a), 0.7 * near), 0.0, 1.0);
  vec3 c = k.xyz / k.w * a;
  c.x *= 1.0 + n * 0.25 * near;
  return vec4(c, a);
}
vec3 lightClouds(vec4 k) { return k.x * uCloudSun + k.y * uCloudSky + k.z * uCloudSea; }
// Threads of ice nine kilometres up.
float cirrusAt(vec3 d) {
  float t = reach(max(d.y, 0.0), 9.0);
  vec2 p = d.xz * t;
  // Combed across the sunset, not towards it: seen end on they would all run to one point.
  vec2 q = vec2(p.x * 0.743 + p.y * 0.669, p.y * 0.743 - p.x * 0.669) / vec2(${ICE[0].toFixed(1)}, ${ICE[1].toFixed(1)}) + uHighDrift;
  return texture(uCirrus, q).x * smoothstep(0.02, 0.22, d.y) * 0.5;
}
// White laid thinly over blue looks lilac on a screen: the light it has from the sky leans to green to make up for that.
vec3 lightCirrus(vec3 d) {
  float c = max(dot(d, uLightAt), 0.0);
  return uHighSun * (0.145 + 0.13 * c * c + 0.20 * pow(c, 10.0)) + uCloudSky * vec3(0.34, 0.74, 0.50);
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
  vec3 c = behind(paintSky(d), d);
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
#define CLOSE
${PAINT_GLSL}
${SHOW_GLSL}
in vec3 vDir; out vec4 o;
uniform vec3 uSunAt, uSunDisc, uMoonAt, uMoonDisc;
uniform float uNight, uTime;
uniform mat3 uTurn;
uniform float uUnder;
uniform vec3 uGlass, uDeep, uSunDir;

// Stars: at most one to a cell of a cube round the eye, and as many to a hand's breadth in its corners as anywhere. As in
// the real sky there are a dozen faint ones to every bright one, and all are round: measured from star to eye, not on the cube.
vec3 stars(vec3 d, float n, float px, float least, float low) {
  vec3 a = abs(d);
  float m = max(a.x, max(a.y, a.z));
  bool onX = m == a.x, onY = !onX && m == a.y;
  vec3 p = d / m;
  vec2 c = floor(((onX ? p.yz : onY ? p.xz : p.xy) * 0.5 + 0.5) * n);
  vec3 h = hash3(vec3(c, n + 17.0 * (onX ? 1.0 + step(0.0, d.x) : onY ? 3.0 + step(0.0, d.y) : 5.0 + step(0.0, d.z))));
  vec2 at = (c + 0.2 + 0.6 * h.xy) / n * 2.0 - 1.0;
  vec3 s = onX ? vec3(sign(d.x), at) : onY ? vec3(at.x, sign(d.y), at.y) : vec3(at, sign(d.z));
  float off = length(s), r = distance(d, s / off) / px;
  float shine = min(least * pow(h.z + 1e-4, -0.82), 1.7) * step(fract(h.x * 71.3 + h.y * 37.7), 1.0 / (off * off * off));
  float big = min(shine * 0.6, 1.0);
  shine *= 1.0 + (0.10 + 0.30 * low) * sin(uTime * (2.0 + 5.0 * h.x) + h.y * 40.0);
  return mix(vec3(1.0, 0.74, 0.52), vec3(0.70, 0.84, 1.0), smoothstep(0.0, 0.7, h.x)) * shine * exp(-r * r * (1.15 - 0.62 * big));
}
// The river of stars across them: a warm heart, blue shores, and dust before it.
const vec3 RIVER = vec3(0.4205, 0.5507, 0.7209), HEART = vec3(0.2169, 0.7106, -0.6693);
float drift(vec3 q) { return textureLod(uBillow, q, 0.0).z; }
void main() {
  vec3 d = normalize(vDir);
  vec3 c = paintSky(d);
  float px = max(length(fwidth(d)) * 0.7, 2e-4);
  // Under water the sky is the water's affair. But out where its surface ends one looked past it, over the bottom, at the
  // bright horizon: a white streak in the middle of the sea. There is the deep there, as at the end of every other look.
  if (uUnder > 0.99 || (uUnder > 0.01 && dot(d, uGlass) < 0.0)) {
    float up = clamp(d.y * 0.5 + 0.5, 0.0, 1.0);
    o = vec4(uDeep * mix(0.30, 2.1, up * up) * (1.0 + 0.6 * pow(max(dot(d, uSunDir), 0.0), 3.0)), 1.0);
    return;
  }
  vec4 k = crisp(cloudsAt(d), d, px);
  float open = 1.0 - k.w;
  float ice = cirrusAt(d);
  if (uNight > 0.02 && d.y > 0.0) {
    vec3 e = uTurn * d;
    float w = drift(e * 1.1), w2 = drift(e * 2.7 + 0.3), w3 = drift(e * 6.7 + 0.6), w4 = drift(e * 14.0 + 0.1);
    float across = dot(e, RIVER) + 0.14 * (w - 0.5), b2 = across * across;
    float heart = max(0.5 + 0.5 * dot(e, HEART), 0.0);
    heart *= heart * heart;
    float puff = smoothstep(0.30, 0.66, w * 0.2 + w2 * 0.35 + w3 * 0.3 + w4 * 0.15);
    float river = (exp(-b2 * (120.0 - 75.0 * heart)) * (0.25 + 0.75 * puff) + 0.25 * exp(-b2 * 14.0) * puff) * (0.45 + 0.85 * heart);
    // The dust splits it down the middle, and frays.
    float rift = across + 0.10 * (w2 - 0.5) + 0.03;
    float dust = smoothstep(0.42, 0.60, w2 * 0.3 + w3 * 0.4 + w4 * 0.3 + 0.16 * exp(-rift * rift * 900.0)) * exp(-rift * rift * 170.0);
    river *= 1.0 - 0.88 * dust;
    float up = smoothstep(0.0, 0.3, d.y) * uNight * uNight;
    // Up close it is not smoke but stars: too many to tell apart, and just not quite.
    vec3 sand = min(stars(e, 437.0, px, 0.0075, 0.0), 0.15) * 2.8;
    c += ((mix(vec3(0.036, 0.049, 0.083), vec3(0.087, 0.077, 0.079), heart * exp(-b2 * 60.0)) + sand) * river
      + stars(e, 62.0, px, 0.020, 1.0 - d.y) + stars(e, 171.0, px, 0.011, 1.0 - d.y) * (0.3 + 2.4 * river)) * up * (1.0 - ice);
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
  // The disc, a touch bigger than life, and the glare it throws in the eye: white hot close by, gold further out. High up
  // nobody can look at it and see that it is round; through the thick air over the horizon one can.
  float disc = smoothstep(0.0118, 0.0098, away), hot = 0.25 + 0.75 * smoothstep(0.02, 0.24, uSunAt.y);
  vec3 blaze = uSunDisc * (disc + hot * 0.20 * exp(-away * 60.0) + vec3(1.0, 0.86, 0.60) * (0.019 * exp(-away * 12.0) + 0.0045 * exp(-away * 5.0)));
  c = behind(c + blaze * open * open, d);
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
 * Where the clouds stand. Composed, not sampled from noise: trade cumulus
 * gathers in rows along the wind, in families, one or two big ones with
 * small ones round their feet, and leaves clean sky between. Every cloud is
 * a heap of swells with round heads, higher towards its middle.
 *
 * Two pictures of it. `hull`, a volume: how far each point is inside the
 * outline of the heaps, or outside; the puffs are cut from that. And `plan`,
 * from above, so that a ray can cross the empty parts in long strides:
 *   r  how tall the cloud is here      g  the tallest within half a kilometre
 *   b  how far to the nearest cloud    a  how much of a shadow it throws, softened
 */
function planClouds(): { plan: THREE.DataTexture; hull: THREE.Data3DTexture } {
  const n = HULL;
  /** Any whole number `& wrap` lies on the tile. */
  const wrap = n - 1;
  const cell = TILE / n;
  const floor = (SPAN + 0.1) / HULL_UP;
  const solid = new Uint8ClampedArray(n * n * HULL_UP);
  const top = new Float32Array(n * n);
  const r = dice(7);
  /**
   * One swell of rising air: a ball low down, a smaller one for its head (which may lean: ox, oz), and the skin drawn
   * tight over both. So it draws in as it climbs, and its foot is a little narrower than its waist. Every place in reach
   * takes the word of whichever swell it is deepest inside.
   */
  const swell = (x: number, z: number, wide: number, tall: number, ox = 0, oz = 0, slim = 0.42): void => {
    const slender = Math.min(1, Math.max(0, tall / wide - 1));
    const head = wide * (1 - slim * slender);
    const high = tall - head;
    const low = slender > 0 ? Math.min(wide * 0.35, high * 0.5) : high;
    ox *= slender;
    oz *= slender;
    // From ball to ball: how long, and how the skin slopes against that.
    const long = Math.hypot(ox, high - low, oz);
    const b = long > 0 ? (wide - head) / long : 0;
    const a = Math.sqrt(1 - b * b);
    const far = Math.max(wide, head + Math.hypot(ox, oz)) + OUTSIDE;
    const j0 = Math.ceil((z - far) / cell - 0.5);
    const j1 = Math.floor((z + far) / cell - 0.5);
    const i0 = Math.ceil((x - far) / cell - 0.5);
    const i1 = Math.floor((x + far) / cell - 0.5);
    for (let k = 0; k < HULL_UP; k++) {
      const y = (k + 0.5) * floor - 0.05 - low;
      if (y + low >= tall + OUTSIDE) break;
      for (let j = j0; j <= j1; j++) {
        const dz = (j + 0.5) * cell - z;
        const row = k * n * n + (j & wrap) * n;
        for (let i = i0; i <= i1; i++) {
          const dx = (i + 0.5) * cell - x;
          const all = dx * dx + y * y + dz * dz;
          let deep: number;
          if (long > 0) {
            const along = (dx * ox + y * (high - low) + dz * oz) / long;
            const aside = Math.sqrt(Math.max(0, all - along * along));
            const at = a * along - b * aside;
            if (at <= 0) deep = wide - Math.sqrt(all);
            else if (at < a * long) deep = wide - a * aside - b * along;
            else deep = head - Math.sqrt(aside * aside + (along - long) ** 2);
          } else deep = wide - Math.sqrt(all);
          if (deep <= -OUTSIDE) continue;
          const v = ((deep + OUTSIDE) / (OUTSIDE + INSIDE)) * 255;
          const o = row + (i & wrap);
          if (v > solid[o]) solid[o] = v;
        }
      }
    }
  };
  const heap = (x: number, z: number, wide: number, tall: number): void => {
    swell(x, z, wide * 0.6, tall, 0, 0, 0.2);
    const many = 6 + Math.floor(wide * 20);
    for (let k = 0; k < many; k++) {
      // Evenly over the disc, by the golden angle, then pushed about. They lean out from the middle, like a cauliflower,
      // and hardly ever stand higher than it does: two heads alike would look like the ears of a cat.
      const at = Math.sqrt((k + 0.7) / many) * (0.85 + 0.3 * r());
      const a = k * 2.39996 + r() * 0.9;
      const w = wide * (0.22 + 0.2 * r()) * (1.15 - 0.35 * at);
      const h = tall * Math.sqrt(Math.max(0.04, 1 - at * at * 0.86)) * (0.76 + 0.3 * r());
      const c = Math.cos(a) * at * wide;
      const s = Math.sin(a) * at * wide;
      swell(x + c * 0.86, z + s * 0.86, Math.max(0.09, w), h, c * 0.26, s * 0.26);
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
      swell(x + Math.cos(a) * at, z + Math.sin(a) * at, 0.1 + 0.14 * r(), 0.12 + 0.2 * r());
    }
  }
  // How tall it is over each place: where a column last comes out of the outline, between one layer and the next.
  const skin = (OUTSIDE / (OUTSIDE + INSIDE)) * 255;
  for (let o = 0; o < n * n; o++) {
    let k = HULL_UP - 1;
    while (k >= 0 && solid[k * n * n + o] <= skin) k--;
    if (k < 0) continue;
    const v = solid[k * n * n + o];
    const above = k + 1 < HULL_UP ? solid[(k + 1) * n * n + o] : 0;
    top[o] = Math.max(0.02, (k + 0.5 + (v - skin) / (v - above)) * floor - 0.05);
  }

  // For the strides, half as fine: how far to the nearest cloud (two sweeps over the tile, there and back, and once more for the wrap)...
  const c = n / 2;
  const wrapC = c - 1;
  const most = new Float32Array(c * c);
  for (let o = 0; o < n * n; o++) {
    const p = (((o / n) | 0) >> 1) * c + ((o & wrap) >> 1);
    if (top[o] > most[p]) most[p] = top[o];
  }
  const gap = new Float32Array(c * c);
  for (let o = 0; o < c * c; o++) gap[o] = most[o] > 0 ? 0 : 1e3;
  for (let turn = 0; turn < 4; turn++) {
    const dir = turn % 2 === 0 ? 1 : -1;
    for (let a = 0; a < c * c; a++) {
      const o = dir > 0 ? a : c * c - 1 - a;
      const i = o & wrapC;
      const j = (o - i) / c;
      const back = ((j - dir) & wrapC) * c;
      const l = (i - dir) & wrapC;
      gap[o] = Math.min(gap[o], gap[j * c + l] + 1, gap[back + i] + 1, gap[back + l] + Math.SQRT2, gap[back + ((i + dir) & wrapC)] + Math.SQRT2);
    }
  }
  // ...and the roof over each place: the tallest that a stride might meet.
  const wide = Math.ceil((ROOF + PULL) / cell / 2) + 1;
  const across = new Float32Array(c * c);
  const roof = new Float32Array(c * c);
  for (let j = 0; j < c; j++)
    for (let i = 0; i < c; i++) for (let k = -wide; k <= wide; k++) across[j * c + i] = Math.max(across[j * c + i], most[j * c + ((i + k) & wrapC)]);
  for (let j = 0; j < c; j++)
    for (let i = 0; i < c; i++) for (let k = -wide; k <= wide; k++) roof[j * c + i] = Math.max(roof[j * c + i], across[((j + k) & wrapC) * c + i]);

  // A shadow from so high up has no edge: smoothed along, and then across.
  let shadow = top.map((h) => Math.min(1, Math.max(0, (h - 0.06) / 0.4)));
  for (const by of [1, n]) {
    const at = (o: number, k: number): number => (by === 1 ? (o & ~wrap) | ((o + k) & wrap) : (o + k * n) & (n * n - 1));
    const from = shadow;
    shadow = from.map((v, o) => v * 0.375 + (from[at(o, 1)] + from[at(o, -1)]) * 0.25 + (from[at(o, 2)] + from[at(o, -2)]) * 0.0625);
  }

  const flat = new Uint8ClampedArray(n * n * 4);
  for (let j = 0; j < n; j++)
    for (let i = 0; i < n; i++) {
      const o = j * n + i;
      const p = (j >> 1) * c + (i >> 1);
      flat[o * 4] = (top[o] / SPAN) * 255;
      // The puffs stand out of the outline, upwards too.
      flat[o * 4 + 1] = roof[p] > 0 ? Math.ceil(((roof[p] + 0.16) / SPAN) * 255) : 0;
      // A cell and a half short, so a step never lands inside.
      flat[o * 4 + 2] = (((gap[p] - 1.5) * cell * 2 - PULL) / GAP) * 255;
      flat[o * 4 + 3] = THREE.MathUtils.smoothstep(shadow[o], 0.03, 0.4) * 255;
    }
  const plan = new THREE.DataTexture(new Uint8Array(flat.buffer), n, n, THREE.RGBAFormat, THREE.UnsignedByteType);
  const hull = new THREE.Data3DTexture(new Uint8Array(solid.buffer), n, n, HULL_UP);
  hull.format = THREE.RedFormat;
  hull.type = THREE.UnsignedByteType;
  for (const t of [plan, hull]) {
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
    handOver(t);
  }
  return { plan, hull };
}

// ---------------------------------------------------------------- the sky itself

export type Sky = {
  mesh: THREE.Object3D;
  /**
   * Once a frame, before the scene is drawn and after air.uUnder is set;
   * also writes air.uCam, air.uTime and air.uGlass. The very first call draws all the clouds at once: make it
   * behind the loading picture.
   */
  update(light: Light, time: number, camera: THREE.Camera): void;
  /**
   * Better than leaving it to the first call: gets the shaders ready in the background, then draws the first clouds
   * a few tiles at a time and lets the page breathe between. Give it the hour and the time of the first frame.
   */
  warm(light: Light, time: number): Promise<void>;
  /** Quick, and safe in the middle of play: what is on show stays until it has been drawn again at the new size. */
  setQuality(q: QualityTier): void;
  dispose(): void;
};

/** One drawing of the clouds: the near ones, the far one, and the moment it shows. */
type Shot = { near: THREE.WebGLRenderTarget; far: THREE.WebGLRenderTarget; time: number; day: number };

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
  // The renderer is borrowed for these passes, and handed back as it was found.
  const lent = { rt: null as THREE.WebGLRenderTarget | null, face: 0, mip: 0, autoClear: true, xr: false };
  const borrow = (): void => {
    lent.rt = renderer.getRenderTarget();
    lent.face = renderer.getActiveCubeFace();
    lent.mip = renderer.getActiveMipmapLevel();
    lent.autoClear = renderer.autoClear;
    lent.xr = renderer.xr.enabled;
    renderer.autoClear = false;
    renderer.xr.enabled = false;
  };
  const handBack = (): void => {
    renderer.autoClear = lent.autoClear;
    renderer.xr.enabled = lent.xr;
    renderer.setRenderTarget(lent.rt, lent.face, lent.mip);
  };

  // ---------- drawn once ----------
  const { plan, hull } = planClouds();
  const N = 96;
  const billow = new THREE.WebGL3DRenderTarget(N, N, N, { depthBuffer: false });
  const bt = billow.texture;
  bt.minFilter = THREE.LinearMipmapLinearFilter;
  bt.magFilter = THREE.LinearFilter;
  bt.wrapS = bt.wrapT = (bt as THREE.Data3DTexture).wrapR = THREE.RepeatWrapping;
  const round = { depthBuffer: false, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping } as const;
  const cirrus = new THREE.WebGLRenderTarget(1024, 1024, {
    ...round, format: THREE.RedFormat, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: true, anisotropy: 4,
  });
  borrow();
  const slices = pass(BILLOW_FRAG, { uZ: { value: 0 } });
  for (let i = 0; i < N; i++) {
    slices.uniforms.uZ.value = (i + 0.5) / N;
    // The mips are made after a draw: wait for the last slice.
    bt.generateMipmaps = i === N - 1;
    draw(slices, billow, i);
  }
  slices.dispose();
  const seeds = new THREE.WebGLRenderTarget(1024, 1024, round);
  const combed = new THREE.WebGLRenderTarget(1024, 1024, round);
  const sow = pass(SEED_FRAG, {});
  const comb = pass(COMB_FRAG, { uSeed: { value: seeds.texture }, uStride: { value: 0.02 }, uLast: { value: 0 } });
  draw(sow, seeds);
  draw(comb, combed);
  comb.uniforms.uSeed.value = combed.texture;
  comb.uniforms.uStride.value = 0.24;
  comb.uniforms.uLast.value = 1;
  draw(comb, cirrus);
  sow.dispose();
  comb.dispose();
  seeds.dispose();
  combed.dispose();
  handBack();

  // ---------- shared uniforms ----------
  const v = (): THREE.IUniform<THREE.Vector3> => ({ value: new THREE.Vector3() });
  const flat = (): THREE.IUniform<THREE.Vector2> => ({ value: new THREE.Vector2() });
  const none = (): THREE.IUniform<THREE.Texture | null> => ({ value: null });
  const paint = { uTop: v(), uMid: v(), uMid2: v(), uLow: v(), uLow2: v(), uGlow: v(), uLightAt: v(), uSide: flat() };
  const show = {
    uCloudA: none(), uCloudB: none(), uFarA: none(), uFarB: none(), uCirrus: { value: cirrus.texture }, uBillow: { value: bt },
    uSlideA: flat(), uSlideB: flat(), uHighDrift: flat(), uNow: flat(), uFade: { value: 0 },
    uCloudSun: v(), uCloudSky: v(), uCloudSea: v(), uHighSun: v(), uFarSun: v(),
  };
  const domeU = {
    ...paint, ...show, uSunAt: v(), uSunDisc: v(), uMoonAt: v(), uMoonDisc: v(), uNight: { value: 0 }, uTime: { value: 0 }, uTurn: { value: new THREE.Matrix3() },
    uUnder: air.uUnder, uGlass: air.uGlass, uDeep: air.uDeep, uSunDir: air.uSunDir,
  };
  const dome = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: DOME_VERT, fragmentShader: DOME_FRAG, uniforms: domeU, depthWrite: false });
  const mesh = new THREE.Mesh(tri, dome);
  mesh.name = "sky";
  mesh.frustumCulled = false;
  // Last of the solid things: whatever stands in front has already closed those pixels.
  mesh.renderOrder = TURN.sky;
  const mapM = pass(MAP_FRAG, { ...paint, ...show });

  // ---------- made again for each quality ----------
  let budget = BUDGETS[quality];
  const type = floatTarget(renderer);
  const half = (w: number, h: number, round: boolean, mips: boolean): THREE.WebGLRenderTarget =>
    new THREE.WebGLRenderTarget(w, h, {
      type, depthBuffer: false, wrapS: round ? THREE.RepeatWrapping : THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping,
      generateMipmaps: mips, minFilter: mips ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter, magFilter: THREE.LinearFilter,
    });
  const room = (): Omit<Shot, "time" | "day"> => ({ near: half(budget.w, budget.h, true, false), far: half(budget.farW, budget.farH, false, false) });
  const nearM = pass(CLOUD_FRAG, {
    uBillow: { value: bt }, uPlan: { value: plan }, uHull: { value: hull }, uToLight: v(), uDrift: flat(), uSize: flat(), uSeed: { value: 0 }, uSteps: { value: 0 },
  });
  const farM = pass(FAR_FRAG, { uBillow: { value: bt }, uToLight: v(), uDusk: { value: 0 } });
  const picture = (): THREE.WebGLRenderTarget => half(budget.mapW, budget.mapH, true, true);
  let map = picture();
  /** `air` belongs to the page, and a page may make its next sky before it throws this one away: whichever is drawn says so, every frame. */
  const own = (): void => {
    air.uSkyMap.value = map.texture;
    air.uSkyLod.value.set(Math.log2(budget.mapW) - 4, 1);
    air.uSkyShade.value = plan;
  };
  const shots: [Shot, Shot] = [{ ...room(), time: 0, day: 0 }, { ...room(), time: 0, day: 0 }];
  const hang = (): void => {
    show.uCloudA.value = shots[0].near.texture;
    show.uCloudB.value = shots[1].near.texture;
    show.uFarA.value = shots[0].far.texture;
    show.uFarB.value = shots[1].far.texture;
  };
  hang();
  /** Which drawing is on show, and the next piece of the other. */
  let front = 0;
  let piece = 0;
  let ready = false;
  let fading = false;
  /** The finished picture is out of date: draw it again now, not in a few frames. */
  let stale = true;
  let frame = 0;
  let last = 0;

  /**
   * Which part of the plan is overhead when the clock is at nought, km. Chosen by eye, for a game that opens at 98 s in the
   * honey hour: nothing before the sun while it is high (the light does not know of a cloud there), a tall heap beside the
   * peak, the sun going down between two low ones, and the Milky Way standing clear over the island when night has come.
   */
  const START: readonly [number, number] = [5.6, 26.6];
  const pieces = (): number => budget.tx * budget.ty + STRIPS;
  /** The next piece of the drawing that is not on show. */
  const drawPiece = (light: Light, time: number): void => {
    const s = shots[1 - front];
    const n = nearM.uniforms;
    if (piece === 0) {
      if (s.near.width !== budget.w) {
        // The quality has changed since it was last drawn.
        s.near.dispose();
        s.far.dispose();
        Object.assign(s, room());
        hang();
      }
      s.time = time;
      s.day = light.day;
      n.uToLight.value.fromArray(hour.at);
      n.uDrift.value.set(START[0] - WIND[0] * time, START[1] - WIND[1] * time);
      n.uSize.value.set(budget.w, budget.h);
      n.uSteps.value = budget.steps;
      n.uSeed.value = (n.uSeed.value + 37) % 997;
      farM.uniforms.uToLight.value.fromArray(hour.at);
      // The sun leaves the ground first and the top of the tower last.
      const under = Math.min(0, Math.asin(hour.at[1]));
      farM.uniforms.uDusk.value = 6360 * (1 / Math.cos(under) - 1) - (under < 0 ? 0 : 5);
    }
    const i = piece++;
    const tiles = budget.tx * budget.ty;
    const rt = i < tiles ? s.near : s.far;
    const across = i < tiles ? budget.tx : STRIPS;
    const w = rt.width / across;
    const h = i < tiles ? rt.height / budget.ty : rt.height;
    const k = i < tiles ? i : i - tiles;
    rt.scissor.set((k % across) * w, Math.floor(k / across) * h, w, h);
    rt.scissorTest = true;
    draw(i < tiles ? nearM : farM, rt);
    rt.scissorTest = false;
  };

  const turn = new THREE.Matrix4();
  const POLE = new THREE.Vector3(0, 0.29, -0.957);
  const setAll = (light: Light, time: number): void => {
    paint.uTop.value.fromArray(hour.top);
    paint.uMid.value.fromArray(hour.mid);
    paint.uMid2.value.fromArray(hour.mid2);
    paint.uLow.value.fromArray(hour.low);
    paint.uLow2.value.fromArray(hour.low2);
    paint.uGlow.value.fromArray(hour.glow);
    paint.uLightAt.value.fromArray(hour.at);
    paint.uSide.value.fromArray(hour.side);

    show.uCloudSun.value.fromArray(hour.cloud).multiplyScalar(0.34);
    show.uHighSun.value.fromArray(hour.cloud).multiplyScalar(0.9);
    // High up the day is longer, and ends in rose.
    const high = (light.sunDir[1] * 180) / Math.PI;
    const rose = hour.at[1] === light.sunDir[1] ? 1 - THREE.MathUtils.smoothstep(high, -1, 4) : 0;
    const left = THREE.MathUtils.smoothstep(high, -6.2, -2.4);
    // What fills their shade comes from overhead and from the far side of the sky: blue against the gold. Cloud lights
    // cloud, so it is paler than the sky itself; but never grey.
    const { sky, horizon, bounce } = light;
    const far = (hour.top[0] + hour.mid2[0]) * 0.125 + (hour.top[1] + hour.mid2[1]) * 0.3 + (hour.top[2] + hour.mid2[2]) * 0.075;
    const grey = sky[0] * 0.25 + sky[1] * 0.6 + sky[2] * 0.15;
    for (let i = 0; i < 3; i++) {
      const blue = sky[i] * 0.2 + ((hour.top[i] + hour.mid2[i]) * 0.4 * grey) / far;
      const up = (blue * 0.7 + grey * 0.3) * SHADE[i];
      show.uCloudSky.value.setComponent(i, up * 0.95 + horizon[i] * 0.04);
      show.uCloudSea.value.setComponent(i, up * 0.2 + horizon[i] * 0.11 + bounce[i] * 0.35);
      show.uFarSun.value.setComponent(i, 0.34 * (hour.cloud[i] + (ROSE[i] * left - hour.cloud[i]) * rose));
    }

    const a = time - shots[0].time;
    const b = time - shots[1].time;
    show.uSlideA.value.set(WIND[0] * a, WIND[1] * a);
    show.uSlideB.value.set(WIND[0] * b, WIND[1] * b);
    show.uNow.value.set(START[0] - WIND[0] * time, START[1] - WIND[1] * time);
    show.uHighDrift.value.set(time * 1.1e-4, time * -2e-5);

    // Where the light that a cloud stops would have come down, and how much of all the light there that is. When the sun
    // stands low it would be far away, and the moon's shadows nobody sees.
    const to = light.keyDir;
    const slant = 1.2 / Math.max(0.12, to[1]);
    const direct = light.key[1] * Math.max(0, to[1]);
    const over = show.uNow.value;
    air.uSkyShadeAt.value.set(
      ((to[0] * slant + over.x) / SHADE_TILE) % 1, ((to[2] * slant + over.y) / SHADE_TILE) % 1, 0.001 / SHADE_TILE,
      (direct / (direct + sky[1])) * THREE.MathUtils.smoothstep(to[1], 0.1, 0.25) * (1 - light.night),
    );

    domeU.uSunAt.value.fromArray(light.sunDir);
    domeU.uSunDisc.value.fromArray(hour.cloud).multiplyScalar(light.sunDir[1] > -0.03 ? 9 : 0);
    domeU.uMoonAt.value.fromArray(light.moonDir);
    const moon = light.moonDir[1] > -0.02 ? 0.35 + 0.5 * light.night : 0;
    domeU.uMoonDisc.value.set(moon * 0.95, moon * 0.97, moon);
    domeU.uNight.value = light.night;
    domeU.uTime.value = time % 6283.1853;
    // The stars turn once a day round a pole low in the north.
    domeU.uTurn.value.setFromMatrix4(turn.makeRotationAxis(POLE, light.day * Math.PI * 2));
  };

  /** The drawing that has just been finished goes on show: at once, or fading. */
  const swap = (slowly: boolean): void => {
    front = 1 - front;
    piece = 0;
    fading = slowly;
    if (!slowly) show.uFade.value = front;
  };
  /** The hour has been moved while the clock stood still. */
  let dragged = false;
  /** How wrong a drawing is by now: over 1 it should not be seen. */
  const wrong = (s: Shot, day: number, time: number): number =>
    Math.max(Math.abs(((day - s.day + 1.5) % 1) - 0.5) / (dragged ? DRAGGED : OTHER_HOUR), Math.abs(time - s.time) / LONG_AGO);
  /** The hours of the last frame, and of the finished picture. */
  let dayWas = -1;
  let hourOf = -1;
  let gone = false;

  return {
    mesh,
    update(light, time, camera) {
      air.uCam.value.setFromMatrixPosition(camera.matrixWorld);
      air.uTime.value = time;
      // Up, less so much of ahead: the plane through the eye and the waterline on the glass.
      const m = camera.matrixWorld.elements;
      const rise = (2 * waterline(air.uUnder.value) - 1) / camera.projectionMatrix.elements[5];
      air.uGlass.value.set(m[4] + m[8] * rise, m[5] + m[9] * rise, m[6] + m[10] * rise);
      const dt = Math.min(0.1, Math.max(0, time - last));
      if (dt > 0) dragged = false;
      else if (dayWas >= 0 && light.day !== dayWas) dragged = true;
      last = time;
      dayWas = light.day;
      frame++;
      borrow();
      const off = wrong(shots[front], light.day, time);
      if (!ready || off > 1) {
        // Nothing to show yet, or the wrong hour. What is being drawn is finished only if it is well begun and comes
        // nearer than what is on show: while somebody drags the hour about this goes round and round, always a few
        // frames behind.
        const next = wrong(shots[1 - front], light.day, time);
        if (piece > 0 && next > 1 && (piece < pieces() / HURRY || next > off * 0.85)) piece = 0;
        fading = false;
        show.uFade.value = front;
        for (let n = ready ? Math.ceil(pieces() / HURRY) : pieces(); n > 0 && piece < pieces(); n--) drawPiece(light, time);
        if (piece >= pieces()) {
          swap(false);
          ready = stale = true;
        }
      } else if (fading) {
        const f = show.uFade.value + ((front === 1 ? 1 : -1) * dt) / FADE_SECONDS;
        show.uFade.value = Math.min(1, Math.max(0, f));
        fading = show.uFade.value !== front;
      } else if (dt > 0 && frame % 6 !== 0) {
        drawPiece(light, time);
        if (piece >= pieces()) swap(true);
      }
      setAll(light, time);
      if (stale || Math.abs(light.day - hourOf) > 0.002 || (dt > 0 && frame % 6 === 0)) {
        draw(mapM, map);
        hourOf = light.day;
        stale = false;
      }
      own();
      handBack();
    },
    async warm(light, time) {
      const sent: THREE.Material[] = [];
      borrow();
      for (const [m, rt] of [[nearM, shots[0].near], [farM, shots[0].far], [mapM, map]] as const) {
        quad.material = m;
        renderer.setRenderTarget(rt);
        for (const one of renderer.compile(scene, eye)) sent.push(one);
      }
      handBack();
      await settled(renderer, sent);
      while (!gone && !ready) {
        borrow();
        for (let n = 0; n < budget.tx && piece < pieces(); n++) drawPiece(light, time);
        handBack();
        if (piece >= pieces()) {
          swap(false);
          ready = true;
        }
        // A frame's time for each row, or they would only queue up on the card and hold the loading picture there. Not an animation frame: those never come to a tab in the background.
        await new Promise((r) => setTimeout(r, 16));
      }
    },
    setQuality(q) {
      if (BUDGETS[q] === budget) return;
      budget = BUDGETS[q];
      if (map.width !== budget.mapW) {
        map.dispose();
        map = picture();
        stale = true;
      }
      piece = 0;
    },
    dispose() {
      gone = true;
      for (const s of shots) {
        s.near.dispose();
        s.far.dispose();
      }
      map.dispose();
      nearM.dispose();
      farM.dispose();
      if (air.uSkyMap.value === map.texture) {
        air.uSkyMap.value = air.uSkyShade.value = null;
        air.uSkyLod.value.y = air.uSkyShadeAt.value.w = 0;
      }
      plan.dispose();
      hull.dispose();
      billow.dispose();
      cirrus.dispose();
      mapM.dispose();
      dome.dispose();
      tri.dispose();
    },
  };
}
