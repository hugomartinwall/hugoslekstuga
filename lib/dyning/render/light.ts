/**
 * The light of the hour, and the air it travels through.
 *
 * `setHour` works out where the sun and the moon stand and what colour that
 * makes everything, and writes it into `air`, which every material shares.
 * sky.ts paints the picture overhead from the same numbers.
 *
 * All light here is counted the same way: how bright a white card is when
 * that light is the only one, before exposure. A card facing the sun is
 * `key`, one lying under open sky is `sky`. So a shader made by hand says
 *
 *   albedo * (uSun * max(dot(n, uSunDir), 0.) + mix(uBounce, uSkyUp, n.y * .5 + .5))
 *
 * and three's own lamps, which count otherwise, get the same colours at an
 * intensity of PI: see makeLamps.
 */
import * as THREE from "three";
import type { Light, V3 } from "../types";

/** Shared by every material: the same objects, so one write reaches all of them. */
export const air = {
  /** The key light: the sun by day, the moon by night. */
  uSunDir: { value: new THREE.Vector3(-0.62, 0.36, 0.7).normalize() },
  uSun: { value: new THREE.Vector3(1.3, 0.95, 0.58) },
  uSkyUp: { value: new THREE.Vector3(0.22, 0.42, 0.78) },
  uHorizon: { value: new THREE.Vector3(0.85, 0.78, 0.7) },
  uBounce: { value: new THREE.Vector3(0.3, 0.26, 0.2) },
  uNight: { value: 0 },
  uCam: { value: new THREE.Vector3() },
  uTime: { value: 0 },
  /** 0 above the water, 1 below. In between, the waterline stands that far up the glass. */
  uUnder: { value: 0 },
  /** The plane through the eye and that line: directions on its negative side look through water. sky.ts keeps it. */
  uGlass: { value: new THREE.Vector3(0, 1, 0) },
  /** The painted sky, for reflections and haze. sky.ts fills it; until then dySky paints a plain one. */
  uSkyMap: { value: null as THREE.Texture | null },
  /** Its last mip, and 1 once it is there. */
  uSkyLod: { value: new THREE.Vector2(6, 0) },
  /** Light from everywhere at once, for a surface that faces d: [0] + [1] d.x + [2] d.y + [3] d.z. */
  uAround: { value: [new THREE.Vector3(0.3, 0.38, 0.5), new THREE.Vector3(), new THREE.Vector3(0.0, 0.08, 0.2), new THREE.Vector3()] },
  /** Haze per metre: everywhere, and in the salt air just over the water. */
  uHaze: { value: new THREE.Vector2(1.3e-4, 0.9e-4) },
  /** The colour of the water when you are in it. */
  uDeep: { value: new THREE.Vector3(0.02, 0.16, 0.19) },
  /**
   * The clouds from above (its w), for their shadows on what is far off. And how that lies over the ground just now:
   * shifted by x and y, z tiles to a metre, taking w of the light. sky.ts keeps both.
   */
  uSkyShade: { value: null as THREE.Texture | null },
  uSkyShadeAt: { value: new THREE.Vector4(0, 0, 0, 0) },
} satisfies Record<string, THREE.IUniform>;

/**
 * GLSL every material may use, once per shader. Declares the uniforms above.
 *   vec3 dySky(vec3 dir, float rough)   linear radiance of the sky that way (no sun disc), rough 0..1:
 *                                       0 a mirror, 1 what a matt white surface facing that way gathers
 *   vec3 dyAir(vec3 col, vec3 world)    what is left of a colour after the air between it and the camera;
 *                                       far off, a cloud's shadow may lie on it too
 */
export const AIR_GLSL = /* glsl */ `
#ifndef DY_AIR
#define DY_AIR
uniform vec3 uSunDir; uniform vec3 uSun; uniform vec3 uSkyUp; uniform vec3 uHorizon; uniform vec3 uBounce;
uniform float uNight; uniform vec3 uCam; uniform float uTime; uniform float uUnder; uniform vec3 uGlass;
uniform highp sampler2D uSkyMap; uniform vec2 uSkyLod; uniform vec2 uHaze; uniform vec3 uDeep; uniform vec3 uAround[4];
uniform highp sampler2D uSkyShade; uniform vec4 uSkyShadeAt;

// Where a direction lies on the painted sky: round the compass, and up with most of the rows near the horizon.
vec2 dySkyUv(vec3 d) {
  float e = 1.0 - sqrt(max(0.0, 1.0 - clamp(d.y, 0.0, 1.0)));
  return vec2(atan(d.z, d.x + 1e-7) * 0.15915494 + 0.5, log(1.0 + 8.0 * e) * 0.45511961);
}
vec3 dySkyLod(vec3 d, float lod) {
  if (uSkyLod.y > 0.5) return textureLod(uSkyMap, dySkyUv(d), lod).rgb;
  float e = clamp(d.y, 0.0, 1.0);
  float s = max(dot(d, uSunDir), 0.0);
  return mix(uHorizon, uSkyUp, pow(e, 0.45)) + uSun * (0.30 * pow(s, 8.0) + 0.15 * pow(s, 2.0)) * (1.0 - 0.6 * e);
}
vec3 dySky(vec3 d, float rough) {
  // The mips cannot blur over the zenith; past a point the sum of everything takes over.
  float all = smoothstep(0.55, 0.95, rough);
  vec3 soft = max(uAround[0] + uAround[1] * d.x + uAround[2] * d.y + uAround[3] * d.z, 0.0);
  if (all >= 1.0) return soft;
  float lod = sqrt(clamp(rough, 0.0, 1.0)) * uSkyLod.x;
  // Of a ruffled surface one sees the slopes that lean towards the eye, and they mirror a higher, bluer piece of sky than a still one would.
  float lift = 0.6 * rough * (1.0 - abs(d.y));
  if (d.y >= 0.0) return mix(dySkyLod(normalize(vec3(d.x, d.y + lift, d.z)), lod), soft, all);
  // Under the horizon a mirror sees the sea: the low sky again, darker the steeper it looks.
  vec3 sky = dySkyLod(normalize(vec3(d.x, -d.y * 0.35 + 0.02 + lift, d.z)), max(lod, 2.0));
  float down = clamp(-d.y * 3.0, 0.0, 1.0);
  return mix(mix(sky, sky * vec3(0.10, 0.16, 0.18) + uDeep * 0.6, down * (2.0 - down)), soft, all);
}

vec3 dyAir(vec3 col, vec3 world) {
  vec3 v = world - uCam;
  float d = length(v);
  vec3 dir = v / max(d, 1e-3);
  if (uUnder > 0.99 || (uUnder > 0.01 && dot(dir, uGlass) < 0.0)) {
    vec3 T = exp(-d * vec3(0.30, 0.085, 0.075));
    float up = clamp(dir.y * 0.5 + 0.5, 0.0, 1.0);
    vec3 fog = uDeep * mix(0.30, 2.1, up * up) * (1.0 + 0.6 * pow(max(dot(dir, uSunDir), 0.0), 3.0));
    return col * T + fog * (1.0 - T);
  }
  // The shadows of the clouds wander over what is far off. Near by the sun always shines: the waves live by it. A mirror gives up less of its light than land does.
  if (d > 300.0 && uSkyShadeAt.w > 0.0) {
    float shade = uSkyShadeAt.w * smoothstep(300.0, 900.0, d) * textureLod(uSkyShade, world.xz * uSkyShadeAt.z + uSkyShadeAt.xy, 0.0).w;
    col *= 1.0 - shade * mix(vec3(0.50, 0.42, 0.32), vec3(0.84, 0.76, 0.60), smoothstep(0.5, 6.0, world.y));
  }
  // Clear air everywhere, and a layer of salt that thins out over fifty metres.
  float y0 = max(uCam.y, 0.0) * 0.02;
  float dy = clamp(v.y * 0.02, -30.0, 30.0);
  float low = exp(-y0) * (abs(dy) > 1e-3 ? (1.0 - exp(-dy)) / dy : 1.0);
  float od = d * (uHaze.x + uHaze.y * clamp(low, 0.0, 1.0));
  // Blue is scattered first: what comes through is warmer, what is added is bluer.
  vec3 T = exp(-od * vec3(0.74, 1.0, 1.42));
  vec3 back = dySkyLod(normalize(vec3(dir.x, max(dir.y, 0.0) + 0.015, dir.z)), 3.6);
  return col * T + back * (1.0 - T);
}
#endif
`;

/** Give a stock three material the game's air instead of three's fog. Call once per material, before it is first drawn. */
export function dress<M extends THREE.Material>(m: M): M {
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (shader, renderer) => {
    before?.call(m, shader, renderer);
    Object.assign(shader.uniforms, air);
    shader.vertexShader = shader.vertexShader
      .replace("#include <common>", "#include <common>\nvarying vec3 vDyWorld;")
      .replace(
        "#include <project_vertex>",
        `#include <project_vertex>
  { vec4 dyW = vec4(transformed, 1.0);
  #ifdef USE_BATCHING
    dyW = batchingMatrix * dyW;
  #endif
  #ifdef USE_INSTANCING
    dyW = instanceMatrix * dyW;
  #endif
    vDyWorld = (modelMatrix * dyW).xyz; }`,
      );
    shader.fragmentShader = shader.fragmentShader
      .replace("#include <common>", `#include <common>\nvarying vec3 vDyWorld;\n${AIR_GLSL}`)
      .replace("#include <opaque_fragment>", "#include <opaque_fragment>\n  gl_FragColor.rgb = dyAir(gl_FragColor.rgb, vDyWorld);");
  };
  // Three tells one shader from another by the text of the hook, and the text of ours is always the same: name the one before it too.
  const key = m.customProgramCacheKey;
  m.customProgramCacheKey = () => `${key ? key.call(m) : ""}|${before ? before.toString() : ""}|dy-air`;
  return m;
}

/**
 * Wait for the programs of what `renderer.compile` has sent off. The same as compileAsync, which trips when a material
 * is thrown away while it waits; a page may well be left while it is loading.
 */
export async function settled(renderer: THREE.WebGLRenderer, sent: Iterable<THREE.Material>): Promise<void> {
  const left = new Set(sent);
  for (;;) {
    for (const m of left) {
      const { currentProgram } = renderer.properties.get(m) as { currentProgram?: { isReady(): boolean } };
      if (!currentProgram || currentProgram.isReady()) left.delete(m);
    }
    if (left.size === 0) return;
    await new Promise((r) => setTimeout(r, 10));
  }
}

// ---------------------------------------------------------------- where the sun and the moon stand

const RAD = Math.PI / 180;

/** A light's way over the sky: a tilted circle that rises, tops out and sets where it is told to (degrees; bearings clockwise from north). */
type Path = { ux: number; uz: number; cu: number; cy: number; pu: number; py: number; r: number; half: number };

function pathOver(rise: number, set: number, top: number): Path {
  const mid = ((rise + set) / 2) * RAD;
  const wide = Math.cos(((set - rise) / 2) * RAD);
  // In the upright plane through the circle's top: from the line between rise and set to the top.
  const du = Math.cos(top * RAD) - wide;
  const dy = Math.sin(top * RAD);
  const l = Math.hypot(du, dy);
  const pu = du / l;
  const py = dy / l;
  const off = -py * wide;
  const r = Math.sqrt(1 - off * off);
  const cy = off * pu;
  return { ux: Math.sin(mid), uz: -Math.cos(mid), cu: -off * py, cy, pu, py, r, half: Math.acos(-cy / (r * py)) };
}

/** The point at angle `a` from the top of the path (negative before it). */
function along(p: Path, a: number, out: V3): V3 {
  const u = p.cu + p.r * Math.cos(a) * p.pu;
  const w = p.r * Math.sin(a);
  out[0] = p.ux * u - p.uz * w;
  out[1] = p.cy + p.r * Math.cos(a) * p.py;
  out[2] = p.uz * u + p.ux * w;
  return out;
}

const SUN_PATH = pathOver(97, 247.5, 64);
const MOON_PATH = pathOver(104, 262, 57);
export const SUNRISE = 0.25;
export const SUNSET = 0.77;

/** Even by day; after sunset it sinks at half speed, so there is time for a dusk. */
function sunAngle(day: number): number {
  const d = ((day - SUNRISE) % 1 + 1) % 1;
  const span = SUNSET - SUNRISE;
  const { half } = SUN_PATH;
  if (d <= span) return half * ((2 * d) / span - 1);
  const s = (d - span) / (1 - span);
  return half + (2 * Math.PI - 2 * half) * (s - (0.5 * Math.sin(2 * Math.PI * s)) / (2 * Math.PI));
}

// ---------------------------------------------------------------- the film

/**
 * How light becomes a colour on the screen. The stock curves (ACES, AgX)
 * turn a lagoon to grey milk, so this one is drawn for turquoise and coral:
 * a short toe, a straight middle, a long shoulder; and it is laid half on
 * the brightest channel, which keeps the hue, and half on each channel by
 * itself, which is how a real highlight goes pale. post.ts develops the
 * picture with FILM_GLSL; `unfilm` runs it backwards, so the hours below
 * can be written as the colours one sees.
 */
const FILM = { mid: 0.18, toe: 1.25, line: 0.5, far: 1.8, keep: 0.62 } as const;
export const FILM_GLSL = /* glsl */ `
vec3 dyCurve(vec3 x) {
  vec3 t = clamp(x / ${FILM.mid.toFixed(3)}, 0.0, 1.0);
  vec3 w = t * t * (3.0 - 2.0 * t);
  vec3 low = mix(${FILM.mid.toFixed(3)} * pow(max(t, 1e-5), vec3(${FILM.toe.toFixed(3)})), x, w);
  vec3 high = 1.0 - ${(1 - FILM.line).toFixed(3)} * pow(1.0 + max(x - ${FILM.line.toFixed(3)}, 0.0) * ${(1 / (1 - FILM.line) / FILM.far).toFixed(5)}, vec3(-${FILM.far.toFixed(3)}));
  return mix(low, high, step(${FILM.line.toFixed(3)}, x));
}
vec3 dyFilm(vec3 c) {
  float n = max(max(c.r, c.g), max(c.b, 1e-5));
  float t = dyCurve(vec3(n)).x;
  vec3 o = mix(dyCurve(c), c * (t / n), ${FILM.keep.toFixed(3)});
  // Brighter than any paint: it burns towards white. Slowly at first, or the sun's glow would have an edge where that begins.
  float w = clamp((n - 2.0) / 14.0, 0.0, 1.0);
  return mix(o, vec3(t), w * sqrt(w) * (1.06 - 0.16 * w) / (w + 0.06));
}
`;
function curve(x: number): number {
  const { mid, toe, line, far } = FILM;
  if (x >= line) return 1 - (1 - line) * (1 + (x - line) / (1 - line) / far) ** -far;
  const t = Math.min(1, x / mid);
  const w = t * t * (3 - 2 * t);
  return mid * Math.max(t, 1e-5) ** toe * (1 - w) + x * w;
}
/** The film, for one colour, in place of a GPU: out may be the same array as c. */
export function film(c: V3, out: V3): V3 {
  const n = Math.max(c[0], c[1], c[2], 1e-5);
  const t = curve(n);
  const w = Math.min(1, Math.max(0, (n - 2) / 14));
  const burn = (w * Math.sqrt(w) * (1.06 - 0.16 * w)) / (w + 0.06);
  for (let i = 0; i < 3; i++) {
    const o = curve(c[i]) * (1 - FILM.keep) + c[i] * (t / n) * FILM.keep;
    out[i] = o + (t - o) * burn;
  }
  return out;
}
/** The light that comes out of the film as this colour, given as one reads it off a screen. */
export function unfilm(hex: string): V3 {
  const want = [1, 3, 5].map((i) => {
    const v = Math.min(0.95, parseInt(hex.slice(i, i + 2), 16) / 255);
    return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  const c: V3 = [want[0], want[1], want[2]];
  const got: V3 = [0, 0, 0];
  for (let k = 0; k < 60; k++) {
    film(c, got);
    for (let i = 0; i < 3; i++) c[i] *= Math.min(1.6, Math.max(0.6, want[i] / Math.max(got[i], 1e-6)));
  }
  return c;
}

// ---------------------------------------------------------------- what colour that is

/**
 * One row for every hour worth painting; between them everything eases. The
 * sky's colours are written as they look on the screen at that hour's
 * exposure. It has a sun's side and a far side, each with a colour on the
 * horizon and one a hand's breadth up, and one colour overhead for both:
 * see skyAt below for how they meet.
 */
type Row = {
  day: number;
  exposure: number;
  /** The key light: the sun, or by night the moon. Linear, on a white card. */
  sun: V3;
  /** Overhead. */
  top: string;
  /** A hand up: on the sun's side, on the far side. */
  mid: string;
  mid2: string;
  /** On the horizon: the same two. */
  low: string;
  low2: string;
  /** What the air round the sun glows with, linear, and what falls on the clouds. */
  glow: V3;
  cloud: V3;
};

const ROWS: readonly Row[] = [
  { day: 0.0, exposure: 1.8, sun: [0.1, 0.14, 0.22], top: "#07112c", mid: "#132750", mid2: "#102347", low: "#24436c", low2: "#1f3d66", glow: [0.05, 0.075, 0.12], cloud: [0.2, 0.29, 0.48] },
  { day: 0.195, exposure: 1.7, sun: [0.075, 0.1, 0.16], top: "#0d1836", mid: "#26345e", mid2: "#182a54", low: "#4d486c", low2: "#283b66", glow: [0.03, 0.03, 0.04], cloud: [0.14, 0.2, 0.34] },
  { day: 0.21, exposure: 1.6, sun: [0.04, 0.053, 0.085], top: "#162350", mid: "#4c4a80", mid2: "#283668", low: "#96606e", low2: "#40497c", glow: [0, 0, 0], cloud: [0.05, 0.045, 0.07] },
  { day: 0.233, exposure: 1.4, sun: [0, 0, 0], top: "#28437a", mid: "#94749c", mid2: "#4e5a90", low: "#ee8f70", low2: "#74689a", glow: [0.35, 0.15, 0.1], cloud: [0.5, 0.2, 0.2] },
  { day: 0.252, exposure: 1.15, sun: [0.8, 0.33, 0.16], top: "#3d6aa8", mid: "#d3a5b0", mid2: "#8290c4", low: "#eea274", low2: "#c795b0", glow: [1.2, 0.6, 0.3], cloud: [2.9, 1.4, 0.8] },
  { day: 0.272, exposure: 1.0, sun: [1.7, 1.05, 0.58], top: "#3f7dbf", mid: "#dbb3b4", mid2: "#8ba9da", low: "#efb98a", low2: "#dcb4c4", glow: [1.15, 0.6, 0.26], cloud: [3.7, 2.5, 1.6] },
  { day: 0.33, exposure: 0.95, sun: [2.3, 1.85, 1.3], top: "#2c78cb", mid: "#8ec3e6", mid2: "#74afe2", low: "#ebe2cc", low2: "#c4dcec", glow: [0.72, 0.68, 0.5], cloud: [4.2, 3.6, 2.8] },
  { day: 0.42, exposure: 0.92, sun: [2.45, 2.2, 1.8], top: "#1f6dcb", mid: "#62b0ea", mid2: "#56a6e6", low: "#c4e5ee", low2: "#b3dcee", glow: [0.46, 0.6, 0.55], cloud: [4.5, 4.1, 3.5] },
  { day: 0.51, exposure: 0.9, sun: [2.5, 2.35, 2.05], top: "#1a66c8", mid: "#58abea", mid2: "#50a4e8", low: "#bbe3ee", low2: "#addcee", glow: [0.4, 0.57, 0.55], cloud: [4.6, 4.3, 3.8] },
  { day: 0.6, exposure: 0.92, sun: [2.45, 2.15, 1.7], top: "#1e6ccb", mid: "#66b0e8", mid2: "#54a5e6", low: "#d1e6e8", low2: "#b0dbee", glow: [0.54, 0.66, 0.54], cloud: [4.5, 4.0, 3.2] },
  { day: 0.68, exposure: 0.97, sun: [2.45, 1.8, 1.1], top: "#1f70c6", mid: "#b4d5e2", mid2: "#5ba6df", low: "#efdeae", low2: "#b7d8ec", glow: [0.9, 0.7, 0.32], cloud: [4.4, 3.4, 2.2] },
  { day: 0.7, exposure: 0.98, sun: [2.45, 1.66, 0.92], top: "#1f70c2", mid: "#d6dac8", mid2: "#62a7dc", low: "#f0d391", low2: "#bed4e8", glow: [1.07, 0.67, 0.25], cloud: [4.4, 3.2, 1.9] },
  { day: 0.72, exposure: 1.0, sun: [2.4, 1.5, 0.72], top: "#2070be", mid: "#ecd2a0", mid2: "#6ba8da", low: "#efc672", low2: "#c3cfe4", glow: [1.2, 0.68, 0.2], cloud: [4.4, 2.95, 1.55] },
  { day: 0.745, exposure: 1.03, sun: [2.15, 1.05, 0.38], top: "#2764ae", mid: "#efb67a", mid2: "#80a2d2", low: "#eea64c", low2: "#d3b0c0", glow: [1.45, 0.68, 0.16], cloud: [4.3, 2.3, 0.98] },
  { day: 0.76, exposure: 1.08, sun: [1.55, 0.6, 0.17], top: "#2a4f97", mid: "#e5946f", mid2: "#8d8abf", low: "#ee8d3c", low2: "#cd949e", glow: [1.5, 0.58, 0.12], cloud: [3.8, 1.6, 0.58] },
  { day: 0.77, exposure: 1.15, sun: [0.8, 0.24, 0.068], top: "#253f82", mid: "#d2756f", mid2: "#7b70aa", low: "#ee7034", low2: "#a5788d", glow: [1.2, 0.36, 0.08], cloud: [2.9, 0.95, 0.38] },
  { day: 0.779, exposure: 1.3, sun: [0, 0, 0], top: "#1f346f", mid: "#ad5f84", mid2: "#5a5792", low: "#ea6a3c", low2: "#6a699a", glow: [0.7, 0.18, 0.07], cloud: [1.5, 0.38, 0.26] },
  { day: 0.79, exposure: 1.4, sun: [0.02, 0.028, 0.045], top: "#1b2c63", mid: "#8a5590", mid2: "#474b86", low: "#e66b48", low2: "#525a8c", glow: [0.35, 0.09, 0.05], cloud: [0.55, 0.15, 0.14] },
  { day: 0.803, exposure: 1.52, sun: [0.047, 0.063, 0.1], top: "#152152", mid: "#5f448a", mid2: "#323a74", low: "#d66a5c", low2: "#3b4678", glow: [0, 0, 0], cloud: [0.05, 0.04, 0.06] },
  { day: 0.825, exposure: 1.7, sun: [0.085, 0.115, 0.185], top: "#0f1a40", mid: "#33366e", mid2: "#1d2d5c", low: "#7d5076", low2: "#2a3c69", glow: [0.04, 0.035, 0.05], cloud: [0.15, 0.2, 0.34] },
  { day: 0.87, exposure: 1.8, sun: [0.1, 0.14, 0.22], top: "#07112c", mid: "#14284f", mid2: "#102347", low: "#28446c", low2: "#1f3d66", glow: [0.05, 0.075, 0.12], cloud: [0.2, 0.29, 0.48] },
];

/** Between these the sun lights the clouds and the air round it, and outside them the moon: at both moments that light is nought. */
const FIRST_LIGHT = 0.21;
const LAST_LIGHT = 0.803;

/** The same row in linear light, before exposure, which is what the shaders and the sums want. */
type Colours = { exposure: number; sun: V3; top: V3; mid: V3; mid2: V3; low: V3; low2: V3; glow: V3; cloud: V3 };
export type Hour = Colours & {
  /** Towards what lights the clouds and makes the air glow. */
  at: V3;
  /** Which way over the ground the sun is, x and z: the warm side of the sky, before it rises and after it has set too. */
  side: [number, number];
};
const COLOURS = ["sun", "top", "mid", "mid2", "low", "low2", "glow", "cloud"] as const;
const HOURS: readonly Colours[] = ROWS.map((r) => {
  const seen = (hex: string): V3 => unfilm(hex).map((v) => v / r.exposure) as V3;
  return { exposure: r.exposure, sun: r.sun, top: seen(r.top), mid: seen(r.mid), mid2: seen(r.mid2), low: seen(r.low), low2: seen(r.low2), glow: r.glow, cloud: r.cloud };
});

/** This very moment. One object, rewritten in place; sky.ts paints from it. */
export const hour: Hour = {
  exposure: 1, sun: [0, 0, 0], top: [0, 0, 0], mid: [0, 0, 0], mid2: [0, 0, 0], low: [0, 0, 0], low2: [0, 0, 0], glow: [0, 0, 0], cloud: [0, 0, 0], at: [0, 1, 0], side: [0, 1],
};

function readHours(day: number): void {
  const n = ROWS.length;
  let j = n - 1;
  for (let i = 0; i < n; i++) if (ROWS[i].day <= day) j = i;
  const a = HOURS[j];
  const b = HOURS[(j + 1) % n];
  const from = ROWS[j].day;
  const span = (((ROWS[(j + 1) % n].day - from) % 1) + 1) % 1;
  const t = Math.min(1, (day - from) / span);
  for (let j = 0; j < COLOURS.length; j++) {
    const k = COLOURS[j];
    for (let i = 0; i < 3; i++) hour[k][i] = a[k][i] + (b[k][i] - a[k][i]) * t;
  }
  hour.exposure = a.exposure + (b.exposure - a.exposure) * t;
}

/**
 * The clear sky in one direction: a colour overhead, with the middle one
 * and then the low one laid over it, each fading upwards the way haze does,
 * and a glow round the light. No bands: there is no edge anywhere in it.
 * PAINT_GLSL is the same sum for the GPU.
 */
const FADE_MID = 0.3;
const FADE_LOW = 0.085;
export const PAINT_GLSL = /* glsl */ `
uniform vec3 uTop, uMid, uMid2, uLow, uLow2, uGlow, uLightAt; uniform vec2 uSide;
vec3 paintSky(vec3 d) {
  float y = max(d.y, 0.0);
  float side = 0.5 + 0.5 * dot(d.xz, uSide) / max(1e-4, length(d.xz));
  vec3 mid = mix(uMid2, uMid, side * side), low = mix(uLow2, uLow, side * side);
  float a = exp(-y / ${FADE_MID}), b = exp(-y / ${FADE_LOW});
  vec3 c = uTop + (mid - uTop) * a + (low - mid) * b * a;
  float s = max(dot(d, uLightAt), 0.0), s2 = s * s, s8 = s2 * s2 * s2 * s2;
  return c + uGlow * (0.10 * s2 * s2 + 0.42 * s8 * s8 + 0.7 * exp(-(1.0 - s) * 160.0)) * (0.55 + 0.45 * a);
}
`;
function skyAt(x: number, y: number, z: number, out: V3): V3 {
  const l = hour.at;
  const side = (0.5 + (0.5 * (x * hour.side[0] + z * hour.side[1])) / Math.max(1e-4, Math.hypot(x, z))) ** 2;
  const a = Math.exp(-y / FADE_MID);
  const b = Math.exp(-y / FADE_LOW) * a;
  const s = Math.max(0, x * l[0] + y * l[1] + z * l[2]);
  const g = (0.1 * s ** 4 + 0.42 * s ** 16 + 0.7 * Math.exp((s - 1) * 160)) * (0.55 + 0.45 * a);
  for (let i = 0; i < 3; i++) {
    const mid = hour.mid2[i] + (hour.mid[i] - hour.mid2[i]) * side;
    const low = hour.low2[i] + (hour.low[i] - hour.low2[i]) * side;
    out[i] += hour.top[i] + (mid - hour.top[i]) * a + (low - mid) * b + hour.glow[i] * g;
  }
  return out;
}

const smooth = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

const light: Light = {
  day: 0, sunDir: [0, 1, 0], moonDir: [0, 1, 0], sun: [0, 0, 0], moon: [0, 0, 0], sky: [0, 0, 0], horizon: [0, 0, 0], bounce: [0, 0, 0],
  keyDir: [0, 1, 0], key: [0, 0, 0], night: 0, exposure: 1,
};

/**
 * Work out the light of the hour and write it into `air`. The object it
 * returns is always the same one, rewritten: copy it if you want to keep it.
 */
export function setHour(day: number): Light {
  const d = ((day % 1) + 1) % 1;
  readHours(d);
  along(SUN_PATH, sunAngle(d), light.sunDir);
  along(MOON_PATH, 2 * Math.PI * (d - 0.985), light.moonDir);
  const high = Math.asin(light.sunDir[1]) / RAD;
  light.day = d;
  light.night = 1 - smooth(-11, -1.5, high);
  light.exposure = hour.exposure;
  // The table's key is the sun until it has gone, and the moon after.
  const byDay = d >= 0.233 && d < 0.779;
  for (let i = 0; i < 3; i++) {
    light.sun[i] = byDay ? hour.sun[i] : 0;
    light.moon[i] = byDay ? 0 : hour.sun[i];
    light.key[i] = hour.sun[i];
    light.keyDir[i] = byDay ? light.sunDir[i] : light.moonDir[i];
  }
  const lit = d > FIRST_LIGHT && d < LAST_LIGHT ? light.sunDir : light.moonDir;
  for (let i = 0; i < 3; i++) hour.at[i] = lit[i];
  const flat = Math.hypot(light.sunDir[0], light.sunDir[2]) || 1;
  hour.side[0] = light.sunDir[0] / flat;
  hour.side[1] = light.sunDir[2] / flat;
  gather();

  air.uSunDir.value.fromArray(light.keyDir);
  air.uSun.value.fromArray(light.key);
  air.uSkyUp.value.fromArray(light.sky);
  air.uHorizon.value.fromArray(light.horizon);
  air.uBounce.value.fromArray(light.bounce);
  air.uNight.value = light.night;
  air.uDeep.value.set(0.012, 0.11, 0.135).multiplyScalar(light.key[1] * (0.25 + Math.max(0, light.keyDir[1])) * 0.62 + light.sky[1] * 0.95);
  return light;
}

/** How far up the glass the water stands, 0..1 from the bottom of the picture: a little out of it at both ends. */
export const waterline = (under: number): number => -0.12 + 1.24 * under;

/** What water over sand sends back up. */
const SEND_BACK: V3 = [0.07, 0.11, 0.12];
/** Heights to look at, how much of the dome each stands for, and how much of it is cloud. */
const RINGS = [{ y: 0.1127, share: 5 / 18, cover: 0.5 }, { y: 0.5, share: 8 / 18, cover: 0.3 }, { y: 0.8873, share: 5 / 18, cover: 0.2 }] as const;
const seen: V3 = [0, 0, 0];

/**
 * The light that comes from everywhere but the key: the painted sky with
 * its clouds, summed over the dome, and the sea below. Kept as a mean and a
 * lean, so a white thing is lit warm from the side of the sunset and cool
 * from the other.
 */
function gather(): void {
  const { sky, horizon, bounce } = light;
  const around = air.uAround.value;
  const mean = around[0].setScalar(0);
  const ex = around[1].setScalar(0);
  const ey = around[2].setScalar(0);
  const ez = around[3].setScalar(0);
  horizon[0] = horizon[1] = horizon[2] = 0;
  const N = 8;
  for (let j = 0; j < RINGS.length; j++) {
    const { y, share, cover } = RINGS[j];
    const r = Math.sqrt(1 - y * y);
    for (let i = 0; i < N; i++) {
      const a = ((i + 0.5) / N) * 2 * Math.PI;
      const x = Math.cos(a) * r;
      const z = Math.sin(a) * r;
      seen[0] = seen[1] = seen[2] = 0;
      skyAt(x, y, z, seen);
      for (let k = 0; k < 3; k++) {
        const cloud = hour.cloud[k] * 0.15 + (hour.top[k] + hour.mid[k] + hour.mid2[k]) * 0.19;
        const c = (seen[k] + (cloud - seen[k]) * cover) * (share / N) * 0.5;
        mean.setComponent(k, mean.getComponent(k) + c);
        ex.setComponent(k, ex.getComponent(k) + 2 * c * x);
        ey.setComponent(k, ey.getComponent(k) + 2 * c * y);
        ez.setComponent(k, ez.getComponent(k) + 2 * c * z);
      }
      skyAt(Math.cos(a) * 0.9982, 0.06, Math.sin(a) * 0.9982, horizon);
    }
  }
  const down = Math.max(0, light.keyDir[1]);
  for (let k = 0; k < 3; k++) {
    horizon[k] /= N * RINGS.length;
    const up = mean.getComponent(k) + ey.getComponent(k);
    // The sea is a dim sky below, half the world wide.
    const sea = (light.key[k] * down + up) * SEND_BACK[k] + horizon[k] * 0.1;
    mean.setComponent(k, mean.getComponent(k) + 0.5 * sea);
    ey.setComponent(k, ey.getComponent(k) - 0.5 * sea);
    sky[k] = mean.getComponent(k) + ey.getComponent(k);
    bounce[k] = Math.max(0, mean.getComponent(k) - ey.getComponent(k));
  }
}

/** Three's own lamps, set from a Light: for stock materials. The key is the one that casts shadows. */
export type Lamps = { key: THREE.DirectionalLight; sky: THREE.HemisphereLight; set(l: Light): void };
export function makeLamps(): Lamps {
  const key = new THREE.DirectionalLight(0xffffff, Math.PI);
  const sky = new THREE.HemisphereLight(0xffffff, 0xffffff, Math.PI);
  return {
    key,
    sky,
    set(l) {
      key.color.setRGB(...l.key);
      key.position.set(...l.keyDir).multiplyScalar(500).add(key.target.position);
      sky.color.setRGB(...l.sky);
      sky.groundColor.setRGB(...l.bounce);
    },
  };
}
