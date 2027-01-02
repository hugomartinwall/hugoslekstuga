/**
 * What swims in the bay, and what flies over it.
 *
 * Nobody asks for any of it, and none of it is in the way: the animals have
 * business of their own. Dolphins come when somebody goes fast over open
 * water, and leave when it stops being fun. Turtles graze on the lagoon's
 * floor and come up to breathe. A manta goes round. A school of fish pours
 * itself over the sand. Far out a whale blows, and once in a long while
 * throws all of itself into the air. Frigatebirds hang over the peaks,
 * white terns fly the faces of the waves, and flying fish burst out of the
 * water ahead of the board.
 *
 * How they are drawn. One instanced mesh for each kind, bent in the vertex
 * shader (SHAPES) by the second UV map that creatures.py writes, 'swim'.
 * The sea is opaque and paints its own floor, so an animal under it would
 * simply be gone. Everything that swims is therefore drawn twice: as it is,
 * where it is out of the water; and once more right after the sea, the way
 * it looks through it. That second one stands where the eye finds it, not
 * where it is (Snell's bend, the same one water.ts gives the sea bed), with
 * the red taken out of it, and as faint as the glare on the surface allows.
 *
 * Once it runs nothing is allocated, and the sea is asked for its height
 * some twenty times a frame.
 */
import * as THREE from "three";
import type { Cue } from "../audio/cues";
import type { Frame, QualityTier } from "../types";
import { underLamps } from "./lamps";
import { air, AIR_GLSL, dress } from "./light";
import { ON_WATER } from "./order";
import { dice, noise } from "./seabed";
import { WIND } from "./spray";

export type CreatureEnv = {
  /** Height of the water at a place, m. */
  heightAt(x: number, z: number, t: number): number;
  /** Depth of the still water there, m; negative on land. */
  depthAt(x: number, z: number): number;
};

export type CreatureCue = Extract<Cue, { k: "whale" | "dolphin" }>;

export type Creatures = {
  group: THREE.Group;
  /** What of it is painted on the water, and has its turn right after the sea (order.ts). */
  readonly laid: readonly THREE.Object3D[];
  update(dt: number, frame: Frame): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
  /** What could be heard this frame, for the audio's cue(). Emptied when the next update begins. */
  readonly cues: readonly CreatureCue[];
};

type Tier = { dolphins: number; turtles: number; mantas: number; fish: number; frigates: number; terns: number; flying: number; drops: number };
const TIERS: Record<QualityTier, Tier> = {
  high: { dolphins: 5, turtles: 5, mantas: 2, fish: 56, frigates: 8, terns: 8, flying: 12, drops: 320 },
  medium: { dolphins: 4, turtles: 4, mantas: 1, fish: 36, frigates: 6, terns: 6, flying: 9, drops: 220 },
  low: { dolphins: 3, turtles: 3, mantas: 1, fish: 20, frigates: 4, terns: 4, flying: 6, drops: 120 },
};
const MOST = TIERS.high;

const TAU = Math.PI * 2;
const G = 9.81;
const clamp = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
/** Math.hypot makes a new array at every call, and is slow at it. */
const len = (x: number, z: number): number => Math.sqrt(x * x + z * z);
/** The share of the way something has gone after dt, when it closes in at k per second. */
const gone = (k: number, dt: number): number => 1 - Math.exp(-k * dt);
/** The short way round from one bearing to another. */
const round = (from: number, to: number): number => {
  const d = (to - from) % TAU;
  return d > Math.PI ? d - TAU : d < -Math.PI ? d + TAU : d;
};

/** Where there is a floor worth grazing on and no wave to break on anybody's back: x from, to, z from, to. */
const LAGOONS = [
  [-330, 262, 22, 232],
  [428, 560, -6, 168],
  [262, 384, -850, -744],
] as const;
const calmAt = (x: number, z: number): boolean => {
  for (let i = 0; i < LAGOONS.length; i++) {
    const l = LAGOONS[i];
    if (x > l[0] && x < l[1] && z > l[2] && z < l[3]) return true;
  }
  return false;
};

// ---------------------------------------------------------------- how each of them bends

/**
 * GLSL. Each kind has `void dyShape(inout vec3 p, inout vec3 n)`, which may
 * read `uv` (along the animal, and how far out on a wing or a fin) and `iA`,
 * four numbers of its own that the code below sets every frame.
 */
const TOOLS_GLSL = /* glsl */ `
// The whole body as a bow: k is how hard it is drawn, 1/m; nose and tail go down when it is positive.
void dyBow(inout vec3 p, inout vec3 n, float k) {
  k = abs(k) < 1e-4 ? 1e-4 : k;
  float f = k * p.z; float s = sin(f); float c = cos(f);
  p = vec3(p.x, (c - 1.0) / k + p.y * c, s / k + p.y * s);
  n = vec3(n.x, n.y * c - n.z * s, n.z * c + n.y * s);
}
// The same, sideways: into a turn.
void dyLean(inout vec3 p, inout vec3 n, float k) {
  k = abs(k) < 1e-4 ? 1e-4 : k;
  float f = k * p.z; float s = sin(f); float c = cos(f);
  p = vec3((1.0 - c) / k + p.x * c, p.y, s / k - p.x * s);
  n = vec3(n.x * c + n.z * s, n.y, n.z * c - n.x * s);
}
`;

/**
 * A wing, a flipper, half a manta: every bit of it turned by dyLift(q), q 0
 * at the root and 1 at the tip. Its length stays what it is, so the tips
 * come in as they go up.
 */
const WING_GLSL = /* glsl */ `
void dyWing(inout vec3 p, inout vec3 n, float root, float span) {
  float s = abs(p.x) - root;
  if (s <= 0.0) return;
  float q = s / span; float side = sign(p.x); vec2 at = vec2(0.0);
  for (int i = 0; i < 5; i++) { float a = dyLift(q * (float(i) + 0.5) / 5.0); at += vec2(cos(a), sin(a)); }
  at *= s / 5.0;
  float a = dyLift(q); float c = cos(a); float d = sin(a);
  p = vec3(side * (root + at.x - p.y * d), at.y + p.y * c, p.z);
  n = vec3(n.x * c - side * n.y * d, side * n.x * d + n.y * c, n.z);
}
`;

/** Up and down, as things with lungs swim. iA: the stroke, how strong, the bow, the lean. */
const stroke = (long: number, deep: number, from: number, lag: number): string => /* glsl */ `
float dyStroke(float u) { float w = smoothstep(${from.toFixed(3)}, 1.1, u); return iA.y * ${deep.toFixed(3)} * w * sin(iA.x - u * ${lag.toFixed(2)}); }
void dySwim(inout vec3 p, inout vec3 n) {
  float u = uv.x; float y = dyStroke(u); float m = (dyStroke(u - 0.02) - y) / ${(0.02 * long).toFixed(4)};
  p = vec3(p.x, p.y + y, p.z - m * p.y);
  n = vec3(n.x, n.y + m * n.z, n.z - m * n.y);
}
`;

const bird = (root: number, span: number, wrist: number): string => /* glsl */ `
// iA: how far up the arm is, how far up the hand, how far the hand is folded back, how wide the tail is.
float dyLift(float q) { return mix(iA.x, iA.y, smoothstep(${(wrist - 0.1).toFixed(3)}, ${(wrist + 0.1).toFixed(3)}, q)); }
${WING_GLSL}
void dyShape(inout vec3 p, inout vec3 n) {
  float hand = max(abs(p.x) - ${(root + span * wrist).toFixed(4)}, 0.0);
  p.z -= hand * iA.z * 1.1; p.x -= sign(p.x) * hand * iA.z * 0.42;
  p.x *= 1.0 + iA.w * smoothstep(0.80, 1.0, uv.x) * (1.0 - step(0.01, uv.y));
  // On the way down the wing bites, on the way up it feathers.
  float bite = (iA.y - iA.x) * 0.5 * uv.y; p.y += p.z * bite; n.z -= bite * n.y;
  dyWing(p, n, ${root.toFixed(4)}, ${span.toFixed(4)});
}
`;

const SHAPES = {
  dolphin: /* glsl */ `
${TOOLS_GLSL}${stroke(2.6, 0.3, 0.2, 3.4)}
void dyShape(inout vec3 p, inout vec3 n) {
  float fin = uv.y * step(uv.x, 0.6);
  p.y += fin * (0.05 * sin(iA.x * 0.5) - 0.05); p.z -= fin * 0.05;
  p.y -= uv.y * step(0.8, uv.x) * iA.y * 0.09 * cos(iA.x - uv.x * 3.4);
  dySwim(p, n); dyLean(p, n, iA.w); dyBow(p, n, iA.z);
}
`,
  whale: /* glsl */ `
${TOOLS_GLSL}${stroke(13, 0.95, 0.25, 2.8)}
// iA.w: how high it holds its wings, radians.
void dyShape(inout vec3 p, inout vec3 n) {
  float arm = uv.y * step(uv.x, 0.6);
  if (arm > 0.0) {
    float a = iA.w * smoothstep(0.0, 0.22, arm); float c = cos(a); float s = sin(a); float side = sign(p.x);
    vec2 r = vec2(abs(p.x) - 0.92, p.y + 0.72);
    p.x = side * (0.92 + r.x * c - r.y * s); p.y = -0.72 + r.x * s + r.y * c;
    n = vec3(n.x * c - side * n.y * s, side * n.x * s + n.y * c, n.z);
  }
  p.y -= uv.y * step(0.8, uv.x) * iA.y * 0.32 * cos(iA.x - uv.x * 2.8);
  dySwim(p, n); dyBow(p, n, iA.z);
}
`,
  turtle: /* glsl */ `
// iA: the stroke, how strong, how high the head is held.
float dyLift(float q) { return iA.y * 0.72 * sin(iA.x - 0.9 * q) - 0.10; }
${WING_GLSL}
void dyShape(inout vec3 p, inout vec3 n) {
  float head = smoothstep(0.17, 0.05, uv.x);
  p.y += iA.z * 0.10 * head; p.z -= iA.z * 0.02 * head;
  if (uv.y > 0.0) {
    if (uv.x < 0.6) {
      // A flipper is a wing under water: it turns over at each end of the stroke.
      float turn = -iA.y * 0.85 * cos(iA.x - 0.9 * uv.y) * smoothstep(0.0, 0.5, uv.y);
      float s = sin(turn); float c = cos(turn); float z = p.z - 0.24 + 0.34 * uv.y * uv.y; float y = p.y + 0.02;
      p.z += z * (c - 1.0) + y * s; p.y += -z * s + y * (c - 1.0);
      n = vec3(n.x, n.y * c - n.z * s, n.z * c + n.y * s);
      dyWing(p, n, 0.17, 0.66);
    } else {
      p.y += uv.y * 0.07 * iA.y * sin(iA.x + 1.8 + sign(p.x) * 1.2);
    }
  }
}
`,
  manta: /* glsl */ `
${TOOLS_GLSL}
// iA: the stroke, how strong, the bow. The stroke runs out along the wing, and the tips are the last to know.
float dyLift(float q) { return iA.y * sin(iA.x - 1.9 * q) * (0.16 + 0.86 * q) + 0.05; }
${WING_GLSL}
void dyShape(inout vec3 p, inout vec3 n) {
  float back = max(-0.95 - p.z, 0.0);
  p.x += back * 0.10 * sin(iA.x * 0.5 + back * 1.3); p.y += back * 0.08 * sin(iA.x - 1.2 - back);
  dyWing(p, n, 0.2, 1.9);
  p.y -= iA.y * 0.20 * sin(iA.x - 0.5);
  dyBow(p, n, iA.z);
}
`,
  frigatebird: bird(0.035, 1.065, 0.36),
  tern: bird(0.018, 0.372, 0.4),
  fish: /* glsl */ `
// iA: the beat of the tail, how strong, the lean.
${TOOLS_GLSL}
void dyShape(inout vec3 p, inout vec3 n) {
  float u = uv.x; float w = 0.12 + 0.88 * u * u; float ph = iA.x - u * 4.6;
  float m = iA.y * 0.024 * w * 4.6 / 0.27 * cos(ph);
  p.x += iA.y * 0.024 * w * sin(ph); n = vec3(n.x - m * n.z, n.y, n.z + m * n.x);
  dyLean(p, n, iA.z);
}
`,
  flying_fish: /* glsl */ `
// iA: the beat of the tail, how strong, how far the wings are open, how far up they are held.
float dyLift(float q) { return iA.w; }
${WING_GLSL}
void dyShape(inout vec3 p, inout vec3 n) {
  float u = uv.x;
  if (uv.y > 0.0) {
    // Shut, they lie along the body.
    vec2 root = vec2(0.012, u < 0.5 ? 0.044 : -0.046); float side = sign(p.x); vec2 r = vec2(abs(p.x), p.z) - root;
    float a = (1.0 - iA.z) * 1.3; float c = cos(a); float s = sin(a);
    p.x = side * (root.x + r.x * c + r.y * s); p.z = root.y - r.x * s + r.y * c;
    dyWing(p, n, 0.012, 0.16);
  } else {
    p.x += iA.y * 0.03 * u * u * sin(iA.x - u * 3.0);
  }
}
`,
} as const;
type Name = keyof typeof SHAPES;

// ---------------------------------------------------------------- seen through the water

/** The water here is water.ts's: what a metre of it takes out, and what the deep and the lagoon send back. */
const UNDER_GLSL = /* glsl */ `
const vec3 DY_EXT = vec3(0.42, 0.072, 0.046);
// The net of light that ripples draw on whatever is under them. 1 on the mean.
float dyNet(vec2 p, float t) {
  vec2 q = p * 1.2;
  q += 0.60 * vec2(sin(q.y * 1.3 + t * 0.9), cos(q.x * 1.1 - t * 0.8));
  q += 0.34 * vec2(cos(q.y * 2.3 - t * 1.3), sin(q.x * 2.1 + t * 1.1));
  float a = abs(sin(q.x) * cos(q.y * 0.9));
  float b = 1.0 - a; b *= b;
  return 0.62 + 1.45 * b * b;
}
// What the water sends back by itself, all the way down, over a floor \`bed\` down.
vec3 dyBack(float bed) {
  return (vec3(0.0035, 0.056, 0.088) + vec3(0.012, 0.135, 0.15) * exp(-bed * 0.16)) * (uSun * max(uSunDir.y, 0.0) + uSkyUp * 1.15);
}
`;

/**
 * The small water where an animal meets it. The sea's own ripples are in textures of water.ts; these are a few sines in
 * their manner, close enough for a strip as wide as an animal.
 */
const LAP_GLSL = /* glsl */ `
// How much higher than its flat piece the water stands at a body, -1..1.
float dyLap(vec2 p, float t) {
  return 0.46 * sin(p.x * 3.1 + p.y * 1.7 - t * 3.1 + 1.3 * sin(p.y * 1.3 + t)) + 0.33 * sin(p.y * 5.3 - p.x * 2.9 + t * 4.3) + 0.21 * sin(p.x * 9.1 + p.y * 7.3 - t * 6.1);
}
`;
const RIPPLE_GLSL = /* glsl */ `
// Which way the ripples lean, those that are not too fine for a pixel this wide.
vec2 dyRipple(vec2 p, float t, float px) {
  vec2 s = vec2(0.0); float k = 1.7;
  for (int i = 0; i < 6; i++) {
    float a = 2.33 + 1.15 * sin(float(i) * 2.7 + 0.6); vec2 d = vec2(cos(a), sin(a));
    vec2 g = d * (cos(dot(d, p) * k - sqrt(9.81 * k) * t + float(i) * 2.4) * 0.085 * (1.0 - smoothstep(0.5, 1.9, k * px)));
    s += g; p += g * 2.2 / k; k *= 1.63;
  }
  return s;
}
`;

const OUT_GLSL = /* glsl */ `
// The place on the water where the light of a point under it comes out towards the eye. The water is a flat
// piece through \`on\`, with a slope. deep: how far under it the point is. run: how far its light goes in water.
// face: the cosine at which the eye looks at the surface there. show: 0 when the eye is on the wrong side of it.
vec3 dyOut(vec3 w, vec3 on, vec2 slope, out float deep, out float run, out float face, out float show) {
  vec3 N = normalize(vec3(-slope.x, 1.0, -slope.y));
  float h = dot(uCam - on, N); float d = dot(on - w, N); deep = d; run = 0.0; vec3 e = w; show = smoothstep(0.0, 0.3, h); h = max(h, 0.05);
  if (d > 0.0) {
    vec3 foot = uCam - N * h; vec3 to = w + N * d - foot; float D = length(to); vec3 dir = to / max(D, 1e-4);
    // Newton, from the answer for looking straight down.
    float x = D * h / (h + 0.75 * d);
    for (int i = 0; i < 3; i++) {
      float l = inversesqrt(x * x + h * h); float st = 0.75 * x * l; float ct = sqrt(1.0 - st * st); float ci = h * l;
      x = clamp(x - (x + d * st / ct - D) / (1.0 + 0.75 * d * ci * ci * ci / (h * ct * ct * ct)), 0.0, D);
    }
    e = foot + dir * x; run = sqrt((D - x) * (D - x) + d * d);
  }
  vec3 r = uCam - e; face = max(dot(r, N) / max(length(r), 1e-3), 0.0);
  return e;
}
// It is drawn a little on this side of that place: the sea is rough and the piece is flat. A wave in front still hides it.
vec4 dyStand(vec3 e, float face) {
  vec3 r = uCam - e; float l = length(r);
  return projectionMatrix * viewMatrix * vec4(e + r / l * min(0.22 / max(face, 0.05) + 0.12, 0.45 * l), 1.0);
}
`;

/** What the glare leaves: the same Fresnel as the sea's, at a middling roughness. */
const GLARE_GLSL = /* glsl */ `
float dyClear(float face) { return 1.0 - (0.02 + 0.98 * pow(1.0 - clamp(face, 0.0, 1.0), 3.43) / 2.19); }
`;

const ghostVert = (shape: string): string => /* glsl */ `
precision highp float; precision highp int;
in vec3 position; in vec3 normal; in vec2 uv; in vec4 color; in mat4 instanceMatrix; in vec4 iA; in vec4 iW; in vec2 iS;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 uCam; uniform float uTime; uniform float uFar;
centroid out vec3 vN; centroid out vec3 vCol; centroid out vec3 vAt; centroid out vec3 vTop; centroid out vec4 vHow; centroid out vec3 vSea;
${shape}
${OUT_GLSL}
void main() {
  vec3 p = position; vec3 n = normal; dyShape(p, n);
  vec3 w = (instanceMatrix * vec4(p, 1.0)).xyz; vec3 o = instanceMatrix[3].xyz; vec3 on = vec3(o.x, iW.x, o.z);
  vN = mat3(instanceMatrix) * n; vCol = color.rgb; vAt = w; vSea = vec3(iW.yz, iS.x);
  // The ripples between it and the eye never hold still.
  float under = clamp(on.y - w.y, 0.0, 2.0) * 0.045;
  w.xz += under * vec2(sin(w.z * 3.1 + uTime * 2.3) + sin(w.x * 1.7 - uTime * 1.6), cos(w.x * 2.8 - uTime * 2.0) + sin(w.z * 1.9 + uTime * 1.4));
  float deep, run, face, show;
  vec3 e = dyOut(w, on, iW.yz, deep, run, face, show);
  vTop = e; vHow = vec4(deep, run, face, show * iS.y * (1.0 - smoothstep(uFar * 0.6, uFar, distance(e, uCam))));
  gl_Position = dyStand(e, face);
}
`;

const GHOST_FRAG = /* glsl */ `
precision highp float; precision highp int;
centroid in vec3 vN; centroid in vec3 vCol; centroid in vec3 vAt; centroid in vec3 vTop; centroid in vec4 vHow; centroid in vec3 vSea;
out vec4 outColor;
${AIR_GLSL}
${UNDER_GLSL}
${RIPPLE_GLSL}
void main() {
  // A hand's breadth over the water too: the sea is rough, and may stand higher here than it was asked to.
  if (vHow.x < -0.4 || vHow.w < 0.004) discard;
  float deep = max(vHow.x, 0.0);
  vec3 N = normalize(vN);
  // Light comes in bent towards straight down.
  vec3 L = vec3(uSunDir.x * 0.75, 0.0, uSunDir.z * 0.75); L.y = sqrt(1.0 - dot(L.xz, L.xz));
  float net = mix(1.0, dyNet(vAt.xz + L.xz / L.y * deep, uTime), smoothstep(0.0, 0.5, deep) * exp(-deep * 0.07));
  vec3 lit = clamp(vCol, 0.0, 1.0) * (uSun * max(uSunDir.y, 0.0) / L.y * max(dot(N, L), 0.0) * net + mix(uBounce * 0.9, uSkyUp * 0.95, N.y * 0.5 + 0.5));
  // Light spreads out as it leaves the water, so whatever is dipped goes dark at once: that is what draws a waterline.
  vec3 c = lit * mix(1.0, 0.62, smoothstep(0.0, 0.05, deep)) * exp(-DY_EXT * (vHow.y + 0.25 + deep / max(uSunDir.y, 0.45) * 0.8));
  // At night the sea lights up where it is stirred, and an animal is drawn in it as a rim of cold fire.
  float rim = 1.0 - abs(dot(N, normalize(uCam - vAt)));
  float fire = (0.03 + 1.1 * rim * rim * rim) * (0.25 + 0.9 * dyNet(vAt.xz * 2.1 + vAt.y * 1.7, uTime * 1.6));
  c += vec3(0.012, 0.34, 0.50) * uNight * fire * exp(-deep * 0.35) * 0.6;
  // The sea that is already drawn here is the water in front of it and the water behind it. What is in front stays, more of it
  // the deeper the animal is; over a near floor there is no water behind it but the floor, and that has to go.
  float front = exp(-vHow.y * 0.16);
  float a = mix(front, 1.0, smoothstep(16.0, 6.0, vSea.z));
  c += dyBack(vSea.z) * (a - front);
  // The surface goes with it, so it is laid on again: ripples, with the sky in them and the sun.
  vec3 V = normalize(uCam - vTop); vec2 s = vSea.xy + dyRipple(vTop.xz, uTime, length(fwidth(vTop.xz)));
  vec3 W = normalize(vec3(-s.x, 1.0, -s.y)); float nv = dot(W, V); if (nv < 0.03) { W = normalize(W + V * (0.03 - nv)); nv = 0.03; }
  float F = 0.02 + 0.98 * pow(1.0 - min(nv, 1.0), 3.8) / 1.6; vec3 R = reflect(-V, W);
  vec3 H = normalize(V + uSunDir); float nh = max(dot(W, H), 0.0); float dd = nh * nh * (0.006 - 1.0) + 1.0;
  vec3 glint = uSun * min(0.0011 / (dd * dd) * (0.02 + 0.98 * pow(1.0 - clamp(dot(V, H), 0.0, 1.0), 5.0)) * max(dot(W, uSunDir), 0.0) / (nv * 4.0 + 0.1), 40.0);
  c = c * (1.0 - F) + (dySky(normalize(vec3(R.x, abs(R.y) * 0.9 + 0.02, R.z)), 0.2) * F + glint) * a;
  // Water is not quite clear: what is deep in it has no hard edge.
  float show = vHow.w * mix(1.0, smoothstep(0.0, 0.5, abs(dot(N, V))), smoothstep(0.4, 4.0, vHow.y) * 0.75);
  outColor = vec4(max(dyAir(c / a, vTop), 0.0), 1.0) * (a * show);
}
`;

/** Of a skin: how rough, how wet, how much light comes through its thin parts, how white the water breaks on it; how far off it is lost from sight under water, m; half its length, m. */
type Look = { rough: number; wet: number; thin: number; white: number; far: number; reach: number };

/** The animal itself, where it is out of the water (or where the eye is in it): three's own light, plus what is special about the skin. */
function skinOf(name: Name, look: Look): THREE.MeshStandardMaterial {
  const swims = look.far > 0;
  // The larger it is, the larger the water that laps at it.
  const big = Math.sqrt(look.reach);
  const lap = (0.038 * big).toFixed(4);
  const fine = (1.7 / big).toFixed(3);
  const line = (0.022 * big).toFixed(4);
  const m = new THREE.MeshStandardMaterial({ name, vertexColors: true, roughness: look.rough, metalness: 0 });
  m.onBeforeCompile = (s) => {
    s.vertexShader = s.vertexShader
      .replace("#include <common>", `#include <common>\nattribute vec4 iA;\nvarying float vThin;\n${swims ? "attribute vec4 iW;\nvarying float vDeep;\n" : ""}${SHAPES[name]}`)
      .replace("#include <beginnormal_vertex>", "vec3 dyP = position; vec3 objectNormal = normal; dyShape(dyP, objectNormal); vThin = uv.y;")
      .replace(
        "#include <begin_vertex>",
        `vec3 transformed = dyP;${swims ? "\n{ vec3 w = mat3(instanceMatrix) * dyP; vDeep = iW.x + dot(iW.yz, w.xz) - instanceMatrix[3].y - w.y; }" : ""}`,
      );
    s.fragmentShader = s.fragmentShader
      .replace("#include <common>", `#include <common>\nvarying float vThin;${swims ? "\nvarying float vDeep;" : ""}`)
      // It ends at the piece of water the other drawing of it begins at. Where the real sea is lower than that, both would show.
      .replace("void main() {", `${UNDER_GLSL}${LAP_GLSL}\nvoid main() {${swims ? `\n  float dyPx = fwidth(vDeep); float dyDeep = vDeep + ${lap} * dyLap(vDyWorld.xz * ${fine}, uTime);\n  if (dyDeep > 0.01 && uUnder < 0.5) discard;` : ""}`)
      .replace(
        "#include <opaque_fragment>",
        /* glsl */ `
  { vec3 dyN = inverseTransformDirection(normal, viewMatrix); vec3 dyV = normalize(uCam - vDyWorld);
    if (uUnder > 0.5) outgoingLight *= 0.55 + 0.6 * dyNet(vDyWorld.xz - uSunDir.xz * vDyWorld.y, uTime);
    ${
      look.wet > 0
        ? `// Wet: a film that mirrors the sky, most of it where the skin turns away.
    float dyF = 0.03 + 0.97 * pow(1.0 - clamp(dot(dyN, dyV), 0.0, 1.0), 5.0);
    outgoingLight += dySky(reflect(-dyV, dyN), 0.12) * dyF * ${look.wet.toFixed(2)} * (1.0 - uUnder);`
        : ""
    }
    ${
      look.thin > 0
        ? `// Held against the sun, feathers and fins let it through.
    outgoingLight += diffuseColor.rgb * uSun * max(dot(-dyN, uSunDir), 0.0) * ${look.thin.toFixed(2)} * smoothstep(0.0, 0.25, vThin);`
        : ""
    }
    ${
      swims
        ? `// The waterline: just over it the skin is dark from the last ripple, and along it runs a thread of white that breaks and closes.
    if (uUnder < 0.5) {
      float dyLevel = max(sqrt(max(1.0 - dyN.y * dyN.y, 0.0)), 0.22); float dyOff = (0.01 - dyDeep) / dyLevel; dyPx /= dyLevel;
      outgoingLight *= 1.0 - 0.42 * smoothstep(${line} * 6.0, 0.0, dyOff);
      float dyTorn = smoothstep(-0.35, 0.6, dyLap(vDyWorld.xz * ${fine} * 2.7 + 5.0, uTime * 0.6)); float dyWide = ${line} * (0.25 + 1.9 * dyTorn) + dyPx * 1.5;
      vec3 dyFoam = vec3(0.86, 0.91, 0.93) * (mix(uSun, vec3(dot(uSun, vec3(0.3, 0.5, 0.2))), 0.7) * max(uSunDir.y, 0.0) + uSkyUp) * 0.86 + vec3(0.012, 0.34, 0.50) * uNight * 0.5;
      // Not right down to the edge: that is cut off pixel by pixel, and dark against dark it does not show.
      outgoingLight = mix(outgoingLight, dyFoam, smoothstep(0.0, dyWide * 0.45, dyOff) * smoothstep(dyWide, dyWide * 0.55, dyOff) * (0.08 + 0.92 * dyTorn) * ${look.white.toFixed(2)});
    }`
        : ""
    }
  }
  #include <opaque_fragment>`,
      );
  };
  // The hook reads the same for all of them: without a name of its own each would get the first one's program.
  m.customProgramCacheKey = () => `dyning-${name}`;
  return underLamps(dress(m));
}

/** How things are laid over the sea: already multiplied, and in with the solid things, so that renderOrder alone says when. */
const LAID = {
  ...ON_WATER,
  glslVersion: THREE.GLSL3,
  transparent: false,
  depthWrite: false,
  blending: THREE.CustomBlending,
  blendSrc: THREE.OneFactor,
  blendDst: THREE.OneMinusSrcAlphaFactor,
} as const;

/** Where one of them is, m, and how it lies: the nose along (yaw, pitch); a positive roll lifts the +x side. */
type Body = { x: number; y: number; z: number; yaw: number; pitch: number; roll: number };

/** The water over (or under) one animal: its height and which way it slopes. Asked for one slope at a time. */
type Wet = { y: number; sx: number; sz: number; turn: boolean };
const wetOf = (): Wet => ({ y: 0, sx: 0, sz: 0, turn: false });

/** All the animals of one kind. */
class Herd {
  /** How many are drawn this frame. */
  n = 0;
  private readonly body: THREE.InstancedMesh | null = null;
  readonly ghost: THREE.InstancedMesh | null = null;
  private readonly most: number;
  private readonly at: Float32Array;
  private readonly a: Float32Array;
  private readonly w: Float32Array;
  private readonly s: Float32Array;
  private readonly live: { needsUpdate: boolean }[] = [];
  private readonly own: { dispose(): void }[] = [];
  private above = false;
  private below = false;

  constructor(scene: THREE.Object3D, readonly name: Name, most: number, look: Look, group: THREE.Group) {
    this.most = most;
    this.reach = look.reach;
    this.a = new Float32Array(most * 4);
    this.w = new Float32Array(most * 4);
    this.s = new Float32Array(most * 2);
    const from = meshOf(scene, name);
    if (!from) {
      // A file without it is a bay without it.
      this.at = new Float32Array(most * 16);
      return;
    }
    const iA = new THREE.InstancedBufferAttribute(this.a, 4).setUsage(THREE.DynamicDrawUsage);
    const iW = new THREE.InstancedBufferAttribute(this.w, 4).setUsage(THREE.DynamicDrawUsage);
    const iS = new THREE.InstancedBufferAttribute(this.s, 2).setUsage(THREE.DynamicDrawUsage);
    const dress_ = (): THREE.BufferGeometry => {
      const g = new THREE.BufferGeometry();
      for (const [k, v] of Object.entries(from.attributes)) if (k !== "uv1") g.setAttribute(k, v);
      g.setAttribute("iA", iA);
      if (look.far > 0) g.setAttribute("iW", iW);
      g.setIndex(from.index);
      this.own.push(g);
      return g;
    };
    const skin = skinOf(name, look);
    const body = new THREE.InstancedMesh(dress_(), skin, most);
    body.name = name;
    body.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    this.at = body.instanceMatrix.array as Float32Array;
    this.body = body;
    this.own.push(skin, body);
    this.live.push(body.instanceMatrix, iA);
    if (look.far > 0) {
      // Nothing sorts it, the sea has filled the depth in. creatures.py has put the triangles in the order a painter would.
      const g = dress_();
      g.setAttribute("iS", iS);
      const m = new THREE.RawShaderMaterial({ ...LAID, name: `${name} under water`, vertexShader: ghostVert(SHAPES[name]), fragmentShader: GHOST_FRAG, uniforms: { ...air, uFar: { value: look.far } } });
      const ghost = new THREE.InstancedMesh(g, m, most);
      ghost.instanceMatrix = body.instanceMatrix;
      ghost.name = `${name} under water`;
      ghost.renderOrder = -0.8;
      this.ghost = ghost;
      this.own.push(m, ghost);
      this.live.push(iW, iS);
    }
    for (const o of [this.body, this.ghost]) {
      if (!o) continue;
      o.frustumCulled = false;
      o.matrixAutoUpdate = false;
      // Never asked for, but the renderer would work one out to sort by.
      o.boundingSphere = new THREE.Sphere();
      o.count = 0;
      o.visible = false;
      group.add(o);
    }
  }
  /** Half its length, m: how far it sticks up out of the place it is at. */
  readonly reach: number;

  clear(): void {
    this.n = 0;
    this.above = this.below = false;
  }

  /** One more: where it is, how large, its four numbers (see SHAPES), and the water it is in. */
  add(b: Body, size: number, a0: number, a1: number, a2: number, a3: number, wet?: Wet, bed = 40, show = 1): void {
    if (this.n >= this.most) return;
    const i = this.n++;
    const sy = Math.sin(b.yaw);
    const cy = Math.cos(b.yaw);
    const sp = Math.sin(b.pitch);
    const cp = Math.cos(b.pitch);
    const sr = Math.sin(b.roll);
    const cr = Math.cos(b.roll);
    // Up without the roll, and the side: then both turned about the nose.
    const ux = -sy * sp;
    const uz = -cy * sp;
    const m = this.at;
    const o = i * 16;
    m[o] = (cy * cr + ux * sr) * size;
    m[o + 1] = cp * sr * size;
    m[o + 2] = (-sy * cr + uz * sr) * size;
    m[o + 3] = 0;
    m[o + 4] = (ux * cr - cy * sr) * size;
    m[o + 5] = cp * cr * size;
    m[o + 6] = (uz * cr + sy * sr) * size;
    m[o + 7] = 0;
    m[o + 8] = sy * cp * size;
    m[o + 9] = sp * size;
    m[o + 10] = cy * cp * size;
    m[o + 11] = 0;
    m[o + 12] = b.x;
    m[o + 13] = b.y;
    m[o + 14] = b.z;
    m[o + 15] = 1;
    const q = i * 4;
    this.a[q] = a0;
    this.a[q + 1] = a1;
    this.a[q + 2] = a2;
    this.a[q + 3] = a3;
    const reach = this.reach * size;
    if (wet) {
      this.w[q] = wet.y;
      this.w[q + 1] = wet.sx;
      this.w[q + 2] = wet.sz;
      this.s[i * 2] = bed;
      this.s[i * 2 + 1] = show;
      if (b.y - reach < wet.y) this.below = true;
      if (b.y + reach > wet.y) this.above = true;
    } else this.above = true;
  }

  flush(under: boolean): void {
    if (this.body) {
      this.body.count = this.n;
      this.body.visible = this.n > 0 && (this.above || under);
    }
    if (this.ghost) {
      this.ghost.count = this.n;
      this.ghost.visible = this.n > 0 && this.below && !under;
    }
    if (this.n > 0) for (const b of this.live) b.needsUpdate = true;
  }

  get geometry(): THREE.BufferGeometry | null {
    return this.body?.geometry ?? null;
  }

  dispose(): void {
    for (const o of this.own) o.dispose();
  }
}

function meshOf(scene: THREE.Object3D, name: string): THREE.BufferGeometry | null {
  let g: THREE.BufferGeometry | null = null;
  scene.getObjectByName(name)?.traverse((o) => {
    if (!g && (o as THREE.Mesh).isMesh) g = (o as THREE.Mesh).geometry;
  });
  return g;
}

// ---------------------------------------------------------------- marks: shade on the sand, foam on the water

const CELL = 96;
/** Four pictures in a row: a turtle, a manta and a dolphin from above, as shade; and a patch of foam. */
const SHADES: readonly Name[] = ["turtle", "manta", "dolphin"];
const FOAM = 3;
/** Half the side of the picture, m. */
const SHADE_SIZE: Record<string, number> = { turtle: 0.92, manta: 2.2, dolphin: 1.55 };

function drawMarks(herds: Record<Name, Herd>): THREE.DataTexture {
  const w = CELL * 4;
  const px = new Float32Array(w * CELL);
  SHADES.forEach((name, cell) => {
    const g = herds[name].geometry;
    if (!g) return;
    const p = g.attributes.position;
    const ix = g.index;
    const s = CELL / 2 / SHADE_SIZE[name];
    const count = ix ? ix.count : p.count;
    for (let i = 0; i < count; i += 3) {
      const [a, b, c] = [0, 1, 2].map((k) => (ix ? ix.getX(i + k) : i + k));
      const ax = p.getX(a) * s + CELL / 2, ay = p.getZ(a) * s + CELL / 2;
      const bx = p.getX(b) * s + CELL / 2, by = p.getZ(b) * s + CELL / 2;
      const cx = p.getX(c) * s + CELL / 2, cy = p.getZ(c) * s + CELL / 2;
      const area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
      if (Math.abs(area) < 1e-6) continue;
      for (let y = Math.max(0, Math.floor(Math.min(ay, by, cy))); y <= Math.min(CELL - 1, Math.ceil(Math.max(ay, by, cy))); y++)
        for (let x = Math.max(0, Math.floor(Math.min(ax, bx, cx))); x <= Math.min(CELL - 1, Math.ceil(Math.max(ax, bx, cx))); x++) {
          const u = ((bx - x) * (cy - y) - (by - y) * (cx - x)) / area;
          const v = ((cx - x) * (ay - y) - (cy - y) * (ax - x)) / area;
          if (u >= -0.02 && v >= -0.02 && u + v <= 1.02) px[y * w + cell * CELL + x] = 1;
        }
    }
  });
  // Foam: bubbles leave a net of white between them, small ones inside big ones, close in the middle and torn at the rim.
  const roll = dice(91);
  const nets = [7, 17].map((n) => ({ n, at: Array.from({ length: n * n }, () => [0.05 + 0.9 * roll(), 0.05 + 0.9 * roll()]) }));
  for (let y = 0; y < CELL; y++)
    for (let x = 0; x < CELL; x++) {
      const u = (x + 0.5) / CELL;
      const v = (y + 0.5) / CELL;
      const wu = u + 0.03 * noise(u * 8, v * 8) + 0.012 * noise(u * 22, v * 22);
      const wv = v + 0.03 * noise(u * 8 + 40, v * 8 + 7) + 0.012 * noise(u * 22 + 40, v * 22);
      const lace = nets.map(({ n, at }) => {
        let one = 9;
        let two = 9;
        const i = Math.floor(wu * n);
        const j = Math.floor(wv * n);
        for (let q = j - 1; q <= j + 1; q++)
          for (let p = i - 1; p <= i + 1; p++) {
            if (p < 0 || q < 0 || p >= n || q >= n) continue;
            const [a, b] = at[q * n + p];
            const d = Math.hypot(wu * n - p - a, wv * n - q - b);
            if (d < one) {
              two = one;
              one = d;
            } else if (d < two) two = d;
          }
        return 1 - smooth(0, 0.62, two - one);
      });
      const mid = Math.hypot(u - 0.5, v - 0.5) * 2;
      const r = mid * 0.9 + 0.62 * noise(u * 3.4 + 3, v * 3.4 + 11) + 0.36 * noise(u * 8 + 5, v * 8) + 0.16 * noise(u * 19, v * 19);
      const thick = 0.5 + 0.7 * noise(u * 6 + 70, v * 6);
      // Mostly gaps: what holds together is the net, and it is only close where the most of it was thrown.
      px[y * w + FOAM * CELL + x] = clamp(smooth(1, 0, r) * smooth(1, 0.7, mid) * (0.12 + 0.5 * lace[0] ** 1.5 + 0.44 * lace[1] ** 1.5 * (0.25 + thick) + 0.14 * noise(u * 40, v * 40)), 0, 1);
    }
  // The sun is not a point, and water is not glass: soften the shade.
  for (let pass = 0; pass < 2; pass++) {
    const was = px.slice();
    for (let c = 0; c < FOAM; c++)
      for (let y = 1; y < CELL - 1; y++)
        for (let x = c * CELL + 1; x < (c + 1) * CELL - 1; x++) {
          let sum = 0;
          for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) sum += was[(y + j) * w + x + i];
          px[y * w + x] = sum / 9;
        }
  }
  const t = new THREE.DataTexture(Uint8Array.from(px, (v) => Math.round(v * 255)), w, CELL, THREE.RedFormat, THREE.UnsignedByteType);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearFilter;
  t.needsUpdate = true;
  return t;
}

const MARK_VERT = /* glsl */ `
precision highp float; precision highp int;
in vec3 position; in vec4 iC; in vec4 iD; in vec4 iW;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 uCam;
out vec2 vUv; out vec4 vHow; out vec3 vTop; out vec2 vKind;
${OUT_GLSL}
void main() {
  // iC: the middle, half the side. iD: which way it is turned, the picture, how much, how far worn away. iW: the water over it, and how much longer than wide it is.
  vec2 c = position.xz * iC.w * vec2(1.0, 1.0 + iW.w); float s = sin(iD.x); float k = cos(iD.x);
  vec3 w = iC.xyz + vec3(c.x * k + c.y * s, 0.0, -c.x * s + c.y * k);
  vec3 on = vec3(iC.x, iW.x, iC.z);
  if (iD.y > 2.5) w.y = on.y + dot(iW.yz, w.xz - on.xz) + 0.02;
  float deep, run, face, show;
  vec3 e = dyOut(w, on, iW.yz, deep, run, face, show);
  vTop = e; vHow = vec4(max(deep, 0.0), run, face, show * iD.z); vKind = iD.yw;
  vUv = vec2((iD.y + position.x * 0.49 + 0.5) / 4.0, position.z * 0.49 + 0.5);
  gl_Position = dyStand(e, face);
}
`;
const MARK_FRAG = /* glsl */ `
precision highp float; precision highp int;
in vec2 vUv; in vec4 vHow; in vec3 vTop; in vec2 vKind;
out vec4 outColor;
uniform sampler2D uMarks;
${AIR_GLSL}
${GLARE_GLSL}
void main() {
  float t = texture(uMarks, vUv).r;
  if (vKind.x > 2.5) {
    float soft = 0.16 + 0.4 * clamp(length(fwidth(vUv)) * 40.0, 0.0, 1.0); float lo = max(vKind.y - soft, 0.04);
    float a = smoothstep(lo, lo + 2.0 * soft, t) * vHow.w;
    if (a < 0.004) discard;
    // White at every hour, as the sea's own is.
    vec3 sun = mix(uSun, vec3(dot(uSun, vec3(0.3, 0.5, 0.2))) * vec3(1.0, 0.985, 0.95), 0.75);
    vec3 c = vec3(0.86, 0.91, 0.93) * (sun * max(uSunDir.y, 0.0) + uSkyUp) * 0.9 + vec3(0.012, 0.34, 0.50) * uNight * 0.5;
    outColor = vec4(dyAir(c, vTop) * a, a);
  } else {
    float a = t * vHow.w * dyClear(vHow.z) * exp(-vHow.y * 0.12);
    outColor = vec4(vec3(0.0), a);
  }
}
`;

/** Pictures laid flat: some on the sea bed, some on the sea. */
class Marks {
  private n = 0;
  private readonly c: Float32Array;
  private readonly d: Float32Array;
  private readonly w: Float32Array;
  private readonly live: THREE.InstancedBufferAttribute[] = [];
  readonly mesh: THREE.Mesh;
  private readonly g = new THREE.InstancedBufferGeometry();
  private readonly m: THREE.RawShaderMaterial;
  constructor(private readonly most: number, map: THREE.Texture, order: number) {
    this.c = new Float32Array(most * 4);
    this.d = new Float32Array(most * 4);
    this.w = new Float32Array(most * 4);
    const flat = new THREE.PlaneGeometry(2, 2, 4, 4).rotateX(-Math.PI / 2);
    this.g.index = flat.index;
    this.g.setAttribute("position", flat.attributes.position);
    for (const [k, v] of [["iC", this.c], ["iD", this.d], ["iW", this.w]] as const) {
      const a = new THREE.InstancedBufferAttribute(v, 4).setUsage(THREE.DynamicDrawUsage);
      this.g.setAttribute(k, a);
      this.live.push(a);
    }
    this.m = new THREE.RawShaderMaterial({ ...LAID, name: "marks", vertexShader: MARK_VERT, fragmentShader: MARK_FRAG, uniforms: { ...air, uMarks: { value: map } }, side: THREE.DoubleSide });
    this.g.boundingSphere = new THREE.Sphere();
    this.mesh = new THREE.Mesh(this.g, this.m);
    this.mesh.name = order > -0.8 ? "foam of creatures" : "shade of creatures";
    this.mesh.renderOrder = order;
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.visible = false;
  }
  clear(): void {
    this.n = 0;
  }
  add(x: number, y: number, z: number, half: number, yaw: number, cell: number, much: number, worn: number, wet: Wet, long = 0): void {
    if (this.n >= this.most) return;
    const o = this.n++ * 4;
    this.c[o] = x;
    this.c[o + 1] = y;
    this.c[o + 2] = z;
    this.c[o + 3] = half;
    this.d[o] = yaw;
    this.d[o + 1] = cell;
    this.d[o + 2] = much;
    this.d[o + 3] = worn;
    this.w[o] = wet.y;
    this.w[o + 1] = wet.sx;
    this.w[o + 2] = wet.sz;
    this.w[o + 3] = long;
  }
  flush(under: boolean): void {
    this.g.instanceCount = this.n;
    this.mesh.visible = this.n > 0 && !under;
    if (this.n > 0) for (const a of this.live) a.needsUpdate = true;
  }
  dispose(): void {
    this.g.dispose();
    this.m.dispose();
  }
}

// ---------------------------------------------------------------- water in the air

const PUFF = 0;
const DROPS = 1;
const HAZE = 2;
/** Water torn as it is thrown: a film, fingers out of it, and the drops they break into. */
const TORN = 3;
const PIX = 96;

/** The four pictures, in a row. Red and green the way it faces, blue how open, alpha how much water there is. */
function drawSpouts(): THREE.DataTexture {
  const w = PIX * 4;
  const much = new Float32Array(w * PIX);
  const high = new Float32Array(w * PIX);
  const roll = dice(27);
  const unit = (k: number): number => ((k + 0.5) / PIX) * 2 - 1;
  const pixel = (x: number): number => clamp(Math.floor(((x + 1) / 2) * PIX), 0, PIX - 1);
  const ink = (cell: number, x: number, y: number, m: number, h: number): void => {
    const i = y * w + cell * PIX + x;
    if (m <= much[i]) return;
    much[i] = m;
    high[i] = h;
  };
  /** One drop, longer than wide: it is on its way somewhere. */
  const bead = (cell: number, x: number, y: number, rad: number, long: number, m: number): void => {
    const r = Math.max(rad, 0.95 / PIX);
    for (let j = pixel(y - r * 1.7); j <= pixel(y + r * 1.7); j++)
      for (let k = pixel(x - r * long * 1.7); k <= pixel(x + r * long * 1.7); k++) {
        const e = Math.hypot((unit(k) - x) / long, unit(j) - y) / r;
        ink(cell, k, j, smooth(1.6, 0.2, e) * m, 0.1 + Math.sqrt(Math.max(0, 1 - e * e * 0.5)) * r);
      }
  };
  const heaps = Array.from({ length: 26 }, (_, i) => {
    const d = i < 7 ? 0.24 + 0.14 * roll() : 0.62 * Math.sqrt(roll());
    const a = i < 7 ? ((i + 0.8 * roll()) / 7) * TAU : roll() * TAU;
    return [Math.cos(a) * d, Math.sin(a) * d, i < 7 ? -0.05 : 0.2 * (1 - d), i < 7 ? 0.3 + 0.1 * roll() : 0.1 + 0.12 * roll()];
  });
  for (let j = 0; j < PIX; j++)
    for (let k = 0; k < PIX; k++) {
      const x = unit(k);
      const y = unit(j);
      const r = Math.hypot(x, y);
      // Looked up a little to the side, by noise: no billow is round.
      const wx = x + 0.15 * noise(x * 2.6, y * 2.6) + 0.06 * noise(x * 7, y * 7);
      const wy = y + 0.15 * noise(x * 2.6 + 31, y * 2.6 + 9) + 0.06 * noise(x * 7 + 31, y * 7);
      let sum = 0;
      for (const [a, b, c, s] of heaps) sum += Math.exp((c + s * (1 - ((wx - a) ** 2 + (wy - b) ** 2) / (s * s))) * 10);
      const h = Math.max(-0.4, Math.log(sum + 0.02) / 10);
      const grain = 0.5 * noise(x * 21, y * 21) + 0.6 * noise(x * 44 + 5, y * 44);
      const solid = smooth(-0.22, 0.44, h);
      ink(PUFF, k, j, clamp(solid * (0.86 + 0.16 * grain) + (1 - Math.abs(solid * 2 - 1)) * grain * 0.85, 0, 1) * smooth(1, 0.8, r), h + 0.012 * grain);
      const n = 0.5 + 0.55 * noise(wx * 2.4 + 60, wy * 2.4) + 0.32 * noise(wx * 5.5 + 60, wy * 5.5) + 0.2 * noise(wx * 13, wy * 13 + 60) + 0.12 * noise(x * 40, y * 40);
      ink(HAZE, k, j, clamp(Math.exp(-2.7 * r * r) * smooth(1, 0.5, r) * (0.16 + 1.05 * n), 0, 1), 0.4 * Math.exp(-1.6 * r * r) + 0.05 * n);
      // The film between the fingers, full of holes.
      const u = (x + 1) / 2;
      const wide = 0.16 + 0.42 * u + 0.12 * noise(x * 5 + 90, y * 3);
      const hole = 1 - Math.abs(noise(x * 2.6 + 90, y * 6)) * 1.5 - Math.abs(noise(x * 7 + 90, y * 15)) * 0.5;
      ink(TORN, k, j, smooth(wide, wide * 0.3, Math.abs(y)) * smooth(0.02, 0.3, u) * smooth(0.85, 0.3, u) * smooth(u * 1.2 - 0.05, u * 1.2 + 0.5, hole) * 0.75, 0.09 + 0.05 * hole);
    }
  // Drops are laid like tiles, several across a picture, so that they are small: none of them on the edge.
  for (let q = 0; q < 300; q++) bead(DROPS, (roll() * 2 - 1) * 0.9, (roll() * 2 - 1) * 0.93, 0.012 + 0.055 * roll() ** 5, 1.2 + 0.8 * roll(), 0.1 + 0.9 * roll() ** 1.6);
  for (let q = 0; q < 10; q++) {
    // They all come from one place behind the picture, so they fan.
    const fan = (roll() + roll() - 1) * 0.6;
    const from = -0.94 + 0.5 * roll() ** 2;
    const end = Math.min(0.88, from + 0.55 + 1.2 * roll() ** 2);
    const bend = (roll() - 0.5) * 0.9;
    const thick = 0.014 + 0.05 * roll() ** 2;
    const beat = 14 + 15 * roll();
    const at = (x: number): number => fan * (x + 1.9) * 0.62 + bend * (x + 0.9) ** 2 * 0.3 + 0.07 * noise(x * 3 + 70, q * 3.3);
    for (let k = pixel(from); k <= pixel(end); k++) {
      const x = unit(k);
      const u = (x - from) / (end - from);
      // It necks between the drops it is about to be.
      const t = thick * (1 - 0.55 * u) * (1 + 0.95 * u * Math.sin(x * beat + q * 2)) + 0.007;
      const m = smooth(0, 0.28, u) * smooth(1, 0.9, u) * (0.5 + 0.5 * roll());
      for (let j = pixel(at(x) - t * 1.7); j <= pixel(at(x) + t * 1.7); j++) {
        const v = Math.abs(unit(j) - at(x)) / t;
        ink(TORN, k, j, smooth(1.65, 0.25, v) * m, 0.1 + Math.sqrt(Math.max(0, 1 - v * v * 0.4)) * t);
      }
    }
    for (let b = 0; b < 18; b++) {
      const x = end - 0.4 + roll() * (1.3 - end);
      const y = at(Math.min(x, 0.92)) + (roll() - 0.5) * 0.34 * roll();
      if (x < 0.92 && Math.abs(y) < 0.92) bead(TORN, x, y, 0.007 + 0.02 * roll() ** 3, 1.3 + 1.2 * roll(), 0.4 + 0.6 * roll());
    }
  }
  const d = new Uint8Array(w * PIX * 4);
  for (let c = 0; c < 4; c++)
    for (let j = 0; j < PIX; j++)
      for (let k = 0; k < PIX; k++) {
        const i = j * w + c * PIX + k;
        const l = high[k > 0 ? i - 1 : i] - high[k < PIX - 1 ? i + 1 : i];
        const u = high[j > 0 ? i - w : i] - high[j < PIX - 1 ? i + w : i];
        const nx = (l * PIX) / 4 + unit(k) * 0.55;
        const ny = (u * PIX) / 4 + unit(j) * 0.55;
        const m = Math.hypot(nx, ny, 1.15);
        const rim = Math.min(j, k, PIX - 1 - j, PIX - 1 - k);
        d[i * 4] = (nx / m) * 127 + 128;
        d[i * 4 + 1] = (ny / m) * 127 + 128;
        d[i * 4 + 2] = clamp(0.5 + high[i] * 1.1, 0, 1) * 255;
        d[i * 4 + 3] = clamp(much[i], 0, 1) * Math.min(1, rim / 3) * 255;
      }
  const t = new THREE.DataTexture(d, w, PIX, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  return t;
}

const SPOUT_VERT = /* glsl */ `
precision highp float; precision highp int;
in vec2 position; in vec4 iP; in vec4 iQ; in vec4 iV;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix;
out vec2 vUv; out vec2 vOn; out vec4 vMix; out vec3 vL; out vec3 vU; out vec3 vKey; out vec3 vGlow; out vec3 vSky; out vec3 vLow; out vec3 vAdd; out vec3 vMul;
${AIR_GLSL}
void main() {
  // iP: the middle, half the size. iQ: how much, how far worn away, the picture, how high over the water its middle is.
  // iV: the way it flies, m/s, for those that are drawn out along it; and how a round one is turned.
  float r = iP.w; vec2 X = vec2(cos(iV.w), sin(iV.w)); vec2 half_ = vec2(r);
  if (dot(iV.xyz, iV.xyz) > 0.0) {
    vec2 ax = (mat3(viewMatrix) * iV.xyz).xy; float l = length(ax); X = l > 1e-3 ? ax / l : vec2(1.0, 0.0);
    float s = min(l * 0.05, r); half_ = vec2(r + 0.5 * s, r / sqrt(1.0 + 0.5 * s / r));
  }
  vec2 Y = vec2(-X.y, X.x);
  vec4 mv = viewMatrix * vec4(iP.xyz, 1.0); float away = -mv.z;
  vec2 off = X * position.x * half_.x + Y * position.y * half_.y; if (iQ.z < 0.5) off.y *= 0.6;
  // Drawn a little nearer than it is, at the same place on the screen, so that it is not cut off flat by the sea.
  float pull = min(r * 0.5, away * 0.3);
  mv.xy = (mv.xy + off) * (away - pull) / max(away, 1e-3); mv.z += pull;
  gl_Position = projectionMatrix * mv;
  float y = iQ.w + (viewMatrix[0][1] * off.x + viewMatrix[1][1] * off.y);
  vMix = vec4(iQ.x * smoothstep(0.3 + 0.4 * r, 1.2 + 2.6 * r, away) * (1.0 - uUnder), iQ.y, iQ.z, y / (0.08 + r * 0.35));
  vUv = vec2((iQ.z + position.x * 0.485 + 0.5) / 4.0, position.y * 0.485 + 0.5);
  // Where on the picture; for drops, where on the tiles, and that is somewhere else for every one of them.
  vOn = position; if (iQ.z > 0.5 && iQ.z < 1.5) vUv = position * vec2(1.25, 1.35) + iV.w * vec2(3.7, 5.3);
  vec3 s = mat3(viewMatrix) * uSunDir; vec3 u = vec3(viewMatrix[1][0], viewMatrix[1][1], viewMatrix[1][2]);
  vL = vec3(dot(s.xy, X), dot(s.xy, Y), s.z); vU = vec3(dot(u.xy, X), dot(u.xy, Y), u.z);
  // Fine drops throw the light on ahead: spray against the sun is a lamp.
  vec3 V = normalize(iP.xyz - uCam); float mu = dot(V, uSunDir);
  // As on all the foam: what the light only falls on is white, whatever the hour, and what it comes through is gilded.
  vec3 plain = vec3(dot(uSun, vec3(0.3, 0.5, 0.2))) * vec3(1.0, 0.985, 0.95);
  vKey = mix(uSun, plain, 0.75); vGlow = mix(uSun, plain, 0.35) * min(0.12 / pow(1.52 - 1.44 * mu, 1.5), 2.4);
  vec3 rim = dySky(normalize(vec3(V.x, 0.12, V.z)), 1.0);
  vSky = mix(rim, uSkyUp, 0.55); vLow = mix(rim, uSkyUp, 0.4) * vec3(0.42, 0.64, 0.68) + vec3(0.0, 0.3, 0.38) * uNight * 0.5;
  vAdd = dyAir(vec3(0.0), iP.xyz); vMul = dyAir(vec3(1.0), iP.xyz) - vAdd;
}
`;
const SPOUT_FRAG = /* glsl */ `
precision highp float; precision highp int;
in vec2 vUv; in vec2 vOn; in vec4 vMix; in vec3 vL; in vec3 vU; in vec3 vKey; in vec3 vGlow; in vec3 vSky; in vec3 vLow; in vec3 vAdd; in vec3 vMul;
out vec4 outColor; uniform sampler2D uPix;
void main() {
  bool drops = vMix.z > 0.5 && vMix.z < 1.5; float e = vMix.y * 0.9; vec4 t;
  if (drops) {
    vec2 k = vec2(0.97 / 4.0, 0.97); t = textureGrad(uPix, vec2(0.25, 0.0) + (fract(vUv) + 0.015) * k, dFdx(vUv) * k, dFdy(vUv) * k);
    // Fewer of them further out, and a mist between them that is drops too small to see.
    float mist = texture(uPix, vec2((2.5 + vOn.x * 0.485) / 4.0, 0.5 + vOn.y * 0.485)).a;
    e = max(e, dot(vOn, vOn) * 0.8); t.a = clamp((t.a - e) / 0.55, 0.0, 1.0) + 0.12 * mist * (1.0 - vMix.y);
  } else t = texture(uPix, vUv);
  float a = (drops ? min(t.a, 1.0) : clamp((t.a - e) / (0.25 + 0.65 * (1.0 - e)), 0.0, 1.0)) * vMix.x * smoothstep(-0.4, 0.8, vMix.w);
  if (a < 0.004) discard;
  vec3 n = vec3(t.rg * 2.0 - 1.0, 0.0); n.z = sqrt(max(0.0, 1.0 - dot(n.xy, n.xy)));
  // White water is a surface, breath is not: light goes through that.
  float solid = vMix.z < 0.5 ? 1.0 : vMix.z < 1.5 ? 0.4 : vMix.z < 2.5 ? 0.1 : 0.55;
  float lit = clamp(dot(n, vL) * 0.5 + 0.5, 0.0, 1.0); float thin = exp(-2.4 * t.a * solid);
  vec3 c = vKey * mix(0.34, 0.86 * lit * (0.55 + 0.45 * t.b), solid) + vGlow * mix(1.0, 0.15 + 0.7 * thin, solid);
  c += mix(vLow, vSky, dot(n, vU) * 0.5 + 0.5) * (0.62 + 0.38 * t.b);
  outColor = vec4((c * vMul + vAdd) * a, a);
}
`;

/** What the animals throw up: blows, splashes, drips. */
class Spouts {
  private n = 0;
  private readonly f: Float32Array[];
  private readonly p: Float32Array;
  private readonly q: Float32Array;
  private readonly v: Float32Array;
  private readonly live: THREE.InstancedBufferAttribute[] = [];
  private readonly g = new THREE.InstancedBufferGeometry();
  private readonly m: THREE.RawShaderMaterial;
  private readonly map = drawSpouts();
  readonly mesh: THREE.Mesh;
  private readonly roll = dice(5150);
  constructor(room: number, public most: number) {
    this.f = Array.from({ length: 13 }, () => new Float32Array(room));
    this.p = new Float32Array(room * 4);
    this.q = new Float32Array(room * 4);
    this.v = new Float32Array(room * 4);
    this.g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2));
    this.g.setIndex([0, 1, 2, 0, 2, 3]);
    for (const [k, v] of [["iP", this.p], ["iQ", this.q], ["iV", this.v]] as const) {
      const a = new THREE.InstancedBufferAttribute(v, 4).setUsage(THREE.DynamicDrawUsage);
      this.g.setAttribute(k, a);
      this.live.push(a);
    }
    this.m = new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, name: "spouts", vertexShader: SPOUT_VERT, fragmentShader: SPOUT_FRAG, uniforms: { ...air, uPix: { value: this.map } },
      transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
    });
    this.g.boundingSphere = new THREE.Sphere();
    this.mesh = new THREE.Mesh(this.g, this.m);
    this.mesh.name = "spouts";
    // With the spray, just before it.
    this.mesh.renderOrder = 19;
    this.mesh.frustumCulled = false;
    this.mesh.matrixAutoUpdate = false;
    this.mesh.visible = false;
  }

  /** One of them. sea: how high the water is where it falls. drag: how soon it goes with the wind instead of its own way, 1/s. */
  throw(kind: number, x: number, y: number, z: number, vx: number, vy: number, vz: number, secs: number, half: number, grow: number, much: number, drag: number, sea: number): void {
    if (this.n >= this.most) return;
    const i = this.n++;
    const { f, v } = this;
    f[0][i] = x;
    f[1][i] = y;
    f[2][i] = z;
    f[3][i] = vx;
    f[4][i] = vy;
    f[5][i] = vz;
    f[6][i] = 0;
    f[7][i] = secs;
    f[8][i] = half;
    f[9][i] = grow;
    f[10][i] = much;
    f[11][i] = drag;
    f[12][i] = sea;
    this.q[i * 4 + 2] = kind;
    // A torn sheet keeps the way it was thrown: it would turn head over heels at the top.
    const long = kind === TORN;
    v[i * 4] = long ? vx : 0;
    v[i * 4 + 1] = long ? vy : 0;
    v[i * 4 + 2] = long ? vz : 0;
    v[i * 4 + 3] = this.roll() * TAU;
  }

  /** A body goes in or comes out. size: about half as wide as the hole it makes, m. high: how far up it throws the water. vx, vz: how fast it goes along. */
  splash(x: number, sea: number, z: number, vx: number, vz: number, size: number, high: number): void {
    const { roll } = this;
    const v = len(vx, vz);
    const fx = v > 0.1 ? vx / v : 0;
    const fz = v > 0.1 ? vz / v : 1;
    // Drawn out along the way it goes.
    const long = 1 + Math.min(1.6, v * 0.1);
    const up = Math.sqrt(2 * G * high);
    const air_ = (2 * up) / G;
    const some = clamp(0.6 + size * 0.8, 0.7, 2.6);
    const put = (kind: number, rise: number, out: number, secs: number, half: number, grow: number, much: number, drag: number): void => {
      const a = roll() * TAU;
      // From all over the hole. From its rim alone it is two heaps when seen from the side, one at each end.
      const d = 0.2 + 0.85 * Math.sqrt(roll());
      const along = Math.cos(a) * size * long * d;
      const across = Math.sin(a) * size * d;
      const push = size * out;
      this.throw(
        kind, x + fx * along - fz * across, sea + 0.03, z + fz * along + fx * across,
        vx * 0.32 + (fx * Math.cos(a) - fz * Math.sin(a)) * push, up * rise, vz * 0.32 + (fz * Math.cos(a) + fx * Math.sin(a)) * push,
        secs, half, grow, much, drag, sea,
      );
    };
    // Sheets first, and no two of a size; what flies highest is torn the smallest.
    for (let i = 0; i < 9 * some; i++) {
      const k = roll();
      put(TORN, 0.3 + 0.62 * k, 1.2 + 1.9 * roll(), air_ * (0.32 + 0.36 * k), high * (0.15 + 0.36 * roll() ** 2), high * 0.26, 0.5 + 0.45 * roll(), 0.35);
    }
    // A big splash has more drops, not bigger ones.
    for (let i = 0; i < 18 * some; i++) put(DROPS, 0.35 + 0.9 * roll(), 1.1 + 2.3 * roll(), air_ * (0.55 + 0.5 * roll()), Math.min(0.6, high * (0.1 + 0.18 * roll()) + size * 0.09), Math.min(0.85, high * 0.4), 0.95, 0.3);
    // The white at its foot stays low, and is rags and no balls.
    for (let i = 0; i < 8 * some; i++) put(PUFF, 0.06 + 0.26 * roll(), 0.7 + 1.3 * roll(), air_ * (0.28 + 0.3 * roll()), size * (0.1 + 0.24 * roll() ** 2) + 0.03, size * 0.24, 0.85, 0.8);
    for (let i = 0; i < 1.4 * some; i++) put(HAZE, 0.4 * roll(), 0.5, air_ * 0.7 + 0.2 + size * 0.4 * roll(), size * 0.5 + high * 0.15, size * 0.5 + high * 0.22, 0.1 + 0.055 * Math.min(4, size), 1.2);
  }

  /** One gasp of breath: up, wider as it goes, and then away on the wind. */
  blow(x: number, y: number, z: number, vx: number, vz: number, high: number, n: number, much: number): void {
    const { roll } = this;
    for (let i = 0; i < n; i++) {
      const k = 0.35 + 0.65 * roll();
      const a = roll() * TAU;
      const wide = high * 0.55 * Math.sqrt(roll());
      const wet = roll() < 0.3;
      const ux = Math.cos(a) * wide;
      const uy = Math.sqrt(2.6 * G * high) * k;
      const uz = Math.sin(a) * wide;
      // Some of it is on its way already, or for a moment it is one ball.
      const on = roll() * 0.12;
      this.throw(wet ? DROPS : HAZE, x + ux * on, y + uy * on, z + uz * on, vx + ux, uy, vz + uz, (0.5 + 0.42 * Math.sqrt(high)) * (0.7 + 0.6 * roll()), high * 0.055, high * (0.12 + 0.12 * k), (wet ? 0.6 : 1) * much, wet ? 0.9 : 1.9, y - 4);
    }
  }

  update(dt: number, seen: (x: number, y: number, z: number, r: number, far: number) => boolean): void {
    const [px, py, pz, vx, vy, vz, age, life, size, grow, much, drag, sea] = this.f;
    const { p, q, v } = this;
    for (let i = 0; i < this.n; i++) {
      age[i] += dt;
      if (age[i] >= life[i] || (py[i] + size[i] < sea[i] && vy[i] < 0)) {
        const l = --this.n;
        for (let k = 0; k < this.f.length; k++) this.f[k][i] = this.f[k][l];
        q[i * 4 + 2] = q[l * 4 + 2];
        for (let k = 0; k < 4; k++) v[i * 4 + k] = v[l * 4 + k];
        i--;
        continue;
      }
      const o = i * 4;
      const kind = q[o + 2];
      const light = kind === HAZE;
      const k = gone(drag[i], dt);
      vx[i] += (WIND[0] * 0.7 - vx[i]) * k;
      vz[i] += (WIND[2] * 0.7 - vz[i]) * k;
      vy[i] += light ? (0.2 - vy[i]) * k * 1.4 : -G * dt - vy[i] * k * 0.35;
      px[i] += vx[i] * dt;
      py[i] += vy[i] * dt;
      pz[i] += vz[i] * dt;
      if (kind === DROPS) {
        v[o] = vx[i];
        v[o + 1] = vy[i];
        v[o + 2] = vz[i];
      }
      const t = age[i] / life[i];
      const r = size[i] + grow[i] * Math.sqrt(t);
      p[o] = px[i];
      p[o + 1] = py[i];
      p[o + 2] = pz[i];
      p[o + 3] = r;
      q[o] = seen(px[i], py[i], pz[i], r, 900) ? much[i] * smooth(0, 0.08, t) * (light ? (1 - t) ** 1.4 : 1 - smooth(0.75, 1, t)) : 0;
      q[o + 1] = light ? t * 0.3 : kind === PUFF ? 0.34 + 0.62 * t : 0.75 * t * t;
      q[o + 3] = py[i] - sea[i];
    }
  }

  flush(under: boolean): void {
    this.g.instanceCount = this.n;
    this.mesh.visible = this.n > 0 && !under;
    if (this.n > 0) for (const a of this.live) a.needsUpdate = true;
  }

  dispose(): void {
    this.g.dispose();
    this.m.dispose();
    this.map.dispose();
  }
}

// ---------------------------------------------------------------- the animals

type Dolphin = Body & { vx: number; vy: number; vz: number; dep: number; sink: number; lat: number; air: boolean; out: boolean; spin: number; beat: number; amp: number; bow: number; lean: number; wait: number; wet: Wet };
type Turtle = Body & { v: number; aim: number; beat: number; amp: number; head: number; does: "graze" | "rise" | "breathe" | "sink" | "flee"; left: number; size: number; show: number; bed: number; wet: Wet; here: boolean };
type Manta = Body & { v: number; beat: number; amp: number; glide: number; show: number; bed: number; rush: number; seed: number; size: number; wet: Wet; here: boolean };
type Frigate = Body & { a: number; r: number; way: number; high: number; v: number; beat: number; flap: number; rest: number; seed: number; local: boolean };
type Tern = Body & { v: number; vy: number; yr: number; lat: number; fwd: number; h: number; left: number; beat: number; flap: number; wet: Wet };
type Flyer = Body & { v: number; way: number; left: number; long: number; high: number; beat: number; open: number; wet: Wet };
type Foam = { x: number; z: number; yaw: number; long: number; half: number; grow: number; age: number; life: number; wet: Wet };

const body = (): Body => ({ x: 0, y: -50, z: 0, yaw: 0, pitch: 0, roll: 0 });
const many = <T>(n: number, make: (i: number) => T): T[] => Array.from({ length: n }, (_, i) => make(i));
/** One to write on, for those that are drawn a little differently from how they are. */
const one = body();
const as = (b: Body): Body => {
  one.x = b.x;
  one.y = b.y;
  one.z = b.z;
  one.yaw = b.yaw;
  one.pitch = b.pitch;
  one.roll = b.roll;
  return one;
};

/** Where the dolphins of a pod like to be: to the right of the rider, and ahead of him, m. */
const SLOTS = [[-3.1, 4.6], [3.7, 3.4], [-5.4, 8.6], [6.3, 7.4], [1.5, 12.5]] as const;
const SCHOOL = { v: 1, fright: 0, bed: 4, show: 0, here: false };

export function createCreatures(gltf: { scene: THREE.Group }, env: CreatureEnv, quality: QualityTier): Creatures {
  let tier = TIERS[quality];
  const roll = dice(20011);
  const between = (a: number, b: number): number => a + (b - a) * roll();
  const group = new THREE.Group();
  group.name = "creatures";

  const herd = (name: Name, most: number, rough: number, wet: number, thin: number, white: number, far: number, reach: number): Herd => new Herd(gltf.scene, name, most, { rough, wet, thin, white, far, reach }, group);
  const herds: Record<Name, Herd> = {
    dolphin: herd("dolphin", MOST.dolphins, 0.42, 0.6, 0, 0.9, 90, 1.4),
    whale: herd("whale", 1, 0.44, 0.7, 0, 0.8, 420, 7.5),
    turtle: herd("turtle", MOST.turtles, 0.42, 0.4, 0, 0.6, 85, 0.35),
    manta: herd("manta", MOST.mantas, 0.5, 0.5, 0, 0.5, 120, 1.0),
    fish: herd("fish", MOST.fish, 0.32, 0.4, 0, 0, 60, 0.12),
    frigatebird: herd("frigatebird", MOST.frigates, 0.8, 0, 0.35, 0, 0, 1),
    tern: herd("tern", MOST.terns, 0.85, 0, 0.62, 0, 0, 0.4),
    flying_fish: herd("flying_fish", MOST.flying, 0.25, 0.8, 0.8, 0, 0, 0.2),
  };
  const all = Object.values(herds);
  const marks = drawMarks(herds);
  const shade = new Marks(MOST.turtles + MOST.mantas + MOST.dolphins, marks, -0.9);
  const froth = new Marks(14, marks, -0.7);
  const spouts = new Spouts(MOST.drops, tier.drops);
  group.add(shade.mesh, froth.mesh, spouts.mesh);

  // ---------- the eye and the rider ----------
  const eye = { x: 0, y: 0, z: 0, fx: 0, fy: 0, fz: -1, rx: 1, rz: 0, under: false };
  /** The rider, and the way he is going, steadied: what follows him should not twitch when he does. */
  const him = { x: 0, z: 0, vx: 0, vz: 0, v: 0, hx: 0, hz: -1, seen: false };
  let now = 0;
  /** How much of a new slope is believed at once. Measured thirty times a second or a hundred, it settles in the same time. */
  let quick = 0.6;

  const seen = (x: number, y: number, z: number, r: number, far: number): boolean => {
    const dx = x - eye.x;
    const dy = y - eye.y;
    const dz = z - eye.z;
    return dx * eye.fx + dy * eye.fy + dz * eye.fz > -r && dx * dx + dy * dy + dz * dz < far * far;
  };
  const apart = (b: { x: number; z: number }): number => len(b.x - him.x, b.z - him.z);
  /** Look at the water at a place: its height every time, and its two slopes by turns. */
  const look = (w: Wet, x: number, z: number, step = 1.5): Wet => {
    w.y = env.heightAt(x, z, now);
    w.turn = !w.turn;
    const s = clamp((env.heightAt(x + (w.turn ? step : 0), z + (w.turn ? 0 : step), now) - w.y) / step, -1.6, 1.6);
    if (w.turn) w.sx += (s - w.sx) * quick;
    else w.sz += (s - w.sz) * quick;
    return w;
  };

  /**
   * The piece of water one sees an animal through. That is not the one over it but the one its light comes out of on the
   * way to the eye, and for something deep that is metres nearer, on another ripple. Given as if it were over it.
   */
  const through = (w: Wet, b: Body): Wet => {
    const dx = eye.x - b.x;
    const dz = eye.z - b.z;
    const l = Math.max(len(dx, dz), 0.1);
    const s = (0.75 * l) / len(l, Math.max(eye.y - w.y, 0.3));
    const out = Math.min((clamp(w.y - b.y, 0, 12) * s) / Math.sqrt(1 - s * s), l * 0.9) / l;
    look(w, b.x + dx * out, b.z + dz * out);
    w.y -= (w.sx * dx + w.sz * dz) * out;
    return w;
  };

  // ---------- what can be heard ----------
  const cues: CreatureCue[] = [];
  const spare: CreatureCue[] = many(4, () => ({ k: "dolphin", pan: 0, near: 0 }));
  const call = (k: "dolphin" | "whale", x: number, z: number, reach: number): void => {
    const dx = x - eye.x;
    const dz = z - eye.z;
    const d = len(dx, dz);
    if (d > reach || cues.length >= spare.length) return;
    const c = spare[cues.length];
    c.k = k;
    c.pan = clamp((dx * eye.rx + dz * eye.rz) / Math.max(d, 4), -1, 1);
    c.near = 1 - d / reach;
    cues.push(c);
  };

  // ---------- foam that is left lying ----------
  const foams: Foam[] = many(14, () => ({ x: 0, z: 0, yaw: 0, long: 0, half: 0, grow: 0, age: 1, life: 0, wet: wetOf() }));
  /** Given a way, it is drawn out along it: `long` times its width more. */
  const lay = (x: number, z: number, half: number, grow: number, life: number, yaw = roll() * TAU, long = 0.25): void => {
    let f = foams[0];
    for (const g of foams) if (g.life - g.age < f.life - f.age) f = g;
    Object.assign(f, { x, z, yaw, long, half, grow, age: 0, life });
    look(f.wet, x, z);
    look(f.wet, x, z);
  };

  // ---------------------------------------------------------------- dolphins

  const pod = { does: "away" as "away" | "with" | "leave", fun: 0, dull: 0, wait: 8, stay: 0, t: 0, quiet: 0 };
  const dolphins: Dolphin[] = many(MOST.dolphins, () => ({ ...body(), vx: 0, vy: 0, vz: 0, dep: 3, sink: 0, lat: 0, air: false, out: false, spin: 0, beat: roll() * TAU, amp: 1, bow: 0, lean: 0, wait: 2, wet: wetOf() }));

  /** How far in front of the rider, m. */
  const ahead = (b: { x: number; z: number }): number => (b.x - him.x) * him.hx + (b.z - him.z) * him.hz;

  const meet = (): void => {
    pod.does = "with";
    pod.t = pod.dull = 0;
    pod.stay = between(24, 40);
    for (let i = 0; i < MOST.dolphins; i++) {
      const d = dolphins[i];
      const [lat, fwd] = SLOTS[i];
      d.lat = lat;
      // From behind and from below: they are simply there.
      const back = 15 + 4 * i - fwd * 0.3;
      d.x = him.x - him.hx * back - him.hz * lat * 1.4;
      d.z = him.z - him.hz * back + him.hx * lat * 1.4;
      d.dep = 3.4;
      d.sink = 0;
      d.y = env.heightAt(d.x, d.z, now) - d.dep;
      d.vx = him.vx * 1.2;
      d.vz = him.vz * 1.2;
      d.vy = d.spin = d.pitch = d.roll = d.bow = 0;
      d.yaw = Math.atan2(d.vx, d.vz);
      d.air = d.out = false;
      d.wait = 2.2 + i * 0.35 + roll();
    }
  };

  const leap = (d: Dolphin, h: number, spin: number): void => {
    d.air = true;
    // Those well ahead of him like to cross his bow, and then that is their side.
    if (ahead(d) > 6 && Math.abs(d.lat) < 6 && roll() < 0.6) {
      const over = -2 * d.lat / (2 * Math.sqrt((2 * h) / G) + 0.5);
      d.vx -= him.hz * over;
      d.vz += him.hx * over;
      d.lat = -d.lat;
    }
    d.vy = Math.sqrt(2 * G * (h + Math.max(0.1, d.dep)));
    d.spin = spin ? (spin * TAU * G) / (2 * Math.sqrt(2 * G * h) + 1) : 0;
  };

  function runPod(dt: number, f: Frame): void {
    const w = f.wave;
    const deep = env.depthAt(him.x, him.z);
    const open = f.rider.pose.mode !== "fall" && deep > 3.2 && w.lipDistance > 12 && w.barrel < 0.1;
    const fast = him.v > 9 && open;
    pod.fun = clamp(pod.fun + (fast ? dt : -1.5 * dt), 0, 7);
    pod.quiet -= dt;
    if (pod.does === "away") {
      pod.wait -= dt;
      if (pod.wait <= 0 && pod.fun > 5.5) meet();
      return;
    }
    pod.t += dt;
    if (pod.does === "with") {
      pod.dull = clamp(pod.dull + (him.v < 6 || f.rider.pose.mode === "fall" ? dt : -dt), 0, 9);
      if (pod.t > pod.stay || pod.dull > 3.5 || deep < 2.4) {
        pod.does = "leave";
        pod.t = 0;
        // One more, all together.
        for (let i = 0; i < tier.dolphins; i++) dolphins[i].wait = 0.1 + i * 0.12;
      }
    } else if (pod.t > 6) {
      pod.does = "away";
      pod.wait = between(45, 75);
      return;
    }
    // Along a wave they ride it too: in its face with him, not behind it.
    const upx = -w.nx;
    const upz = -w.nz;
    for (let i = 0; i < tier.dolphins; i++) {
      const d = dolphins[i];
      const wasY = d.y;
      look(d.wet, d.x, d.z);
      let ux: number;
      let uz: number;
      let settled = false;
      const side = d.lat < 0 ? -1 : 1;
      if (pod.does === "with") {
        let lat = d.lat + 1.2 * Math.sin(now * 0.37 + i * 1.9);
        const fwd = SLOTS[i][1] + 2.4 * Math.sin(now * 0.29 + i * 2.7);
        if (w.riding) {
          const up = (-him.hz * upx + him.hx * upz) * lat;
          const most = 0.32 * w.H;
          if (up > most) lat *= most / up;
        }
        const gx = him.x + him.hx * fwd - him.hz * lat - d.x;
        const gz = him.z + him.hz * fwd + him.hx * lat - d.z;
        const g = len(gx, gz);
        settled = g < 6;
        const k = Math.min(1.15, 9 / Math.max(g, 1e-3));
        ux = him.vx + gx * k;
        uz = him.vz + gz * k;
      } else {
        const a = side * smooth(0, 2.5, pod.t) * 1.25;
        const v = Math.max(10, him.v * 0.95);
        ux = (him.hx * Math.cos(a) - him.hz * Math.sin(a)) * v;
        uz = (him.hz * Math.cos(a) + him.hx * Math.sin(a)) * v;
      }
      if (!d.air) {
        const k = gone(2.6, dt);
        d.vx += (ux - d.vx) * k;
        d.vz += (uz - d.vz) * k;
      }
      d.x += d.vx * dt;
      d.z += d.vz * dt;
      const v = len(d.vx, d.vz);
      d.wait -= dt;
      if (d.air) {
        d.vy -= G * dt;
        d.y += d.vy * dt;
        if (d.vy < 0 && d.y < d.wet.y - 0.12) {
          d.air = false;
          d.dep = d.wet.y - d.y;
          d.sink = Math.min(3.2, -d.vy * 0.55);
        }
      } else {
        const want = pod.does === "leave" && pod.t > 1.4 ? 7 : pod.t < 1.5 ? 1.6 : 0.62 + 0.3 * Math.sin(now * 0.9 + i * 2.1);
        d.dep += d.sink * dt + clamp((want - d.dep) * 1.5, -2.2, 1.6) * dt;
        d.sink *= Math.exp(-2.8 * dt);
        d.y = d.wet.y - d.dep;
        if (d.wait <= 0 && d.dep < 1.5 && (settled || pod.does === "leave")) {
          const r = roll();
          // Mostly low and easy; now and then one that means it.
          if (r < 0.52) leap(d, between(0.3, 0.6), 0);
          else if (r < 0.88) leap(d, between(0.9, 1.6), 0);
          else leap(d, between(2, 2.8), roll() < 0.6 ? side : 0);
          d.wait = between(1.8, 5);
          const mate = dolphins[(i + 1) % tier.dolphins];
          if (roll() < 0.5 && !mate.air) mate.wait = Math.min(mate.wait, between(0.1, 0.3));
          if (pod.quiet <= 0) {
            call("dolphin", d.x, d.z, 60);
            pod.quiet = between(3, 7);
          }
        }
      }
      const out = d.y > d.wet.y + 0.02;
      if (out !== d.out) {
        d.out = out;
        const hard = clamp(Math.abs(d.vy) / 6, 0.25, 1.1);
        if (Math.abs(d.vy) > 1) {
          spouts.splash(d.x, d.wet.y, d.z, d.vx, d.vz, (out ? 0.42 : 0.62) * hard + 0.12, (out ? 0.35 : 0.8) * hard);
          if (!out || hard > 0.6) lay(d.x, d.z, 0.34 + 0.34 * hard, 0.5, 2, d.yaw + between(-0.3, 0.3), 1.1);
          if (out && roll() < 0.6) spouts.blow(d.x + Math.sin(d.yaw) * 0.75, d.wet.y + 0.4, d.z + Math.cos(d.yaw) * 0.75, d.vx * 0.6, d.vz * 0.6, 0.8, 9, 0.34);
        }
      }
      // It points where it goes, and bends the way its path does.
      const yaw = Math.atan2(d.vx, d.vz);
      const yr = v > 1 ? round(d.yaw, yaw) * gone(7, dt) : 0;
      d.yaw += yr;
      const climb = dt > 0 ? (d.y - wasY) / dt : 0;
      const dp = (clamp(Math.atan2(climb, Math.max(v, 3)), -1.1, 1.1) - d.pitch) * gone(9, dt);
      d.pitch += dp;
      const rate = dt > 0 ? 1 / dt : 0;
      d.bow += (clamp((-dp * rate * 2.6) / Math.max(v, 6), -0.25, 0.4) - d.bow) * gone(8, dt);
      d.lean += (clamp((yr * rate) / Math.max(v, 6), -0.3, 0.3) - d.lean) * gone(5, dt);
      if (d.air) d.roll += d.spin * dt;
      else {
        d.spin = 0;
        d.roll = round(0, d.roll);
        d.roll += (clamp(-yr * rate * v * 0.08, -0.8, 0.8) - d.roll) * gone(4, dt);
      }
      d.beat += dt * TAU * (1.2 + v * 0.075);
      d.amp += ((d.air ? 0.3 : 0.95) - d.amp) * gone(5, dt);
      if (seen(d.x, d.y, d.z, 3, 220)) {
        herds.dolphin.add(d, 1, d.beat, d.amp, d.bow, d.lean, d.wet, deep);
        cast(2, d, 1, d.wet, 1);
      }
    }
  }

  /** Its shade on the sand, if there is sand near enough under it. */
  function cast(cell: number, b: Body, size: number, wet: Wet, show: number): void {
    const bed = env.depthAt(b.x, b.z);
    const up = b.y + bed;
    if (bed > 9 || bed < 0.3 || up < 0.02) return;
    const s = air.uSunDir.value;
    const lx = s.x * 0.75;
    const lz = s.z * 0.75;
    const ly = Math.sqrt(1 - lx * lx - lz * lz);
    const sx = b.x - (lx / ly) * up;
    const sz = b.z - (lz / ly) * up;
    shade.add(sx, -env.depthAt(sx, sz) + 0.02, sz, SHADE_SIZE[SHADES[cell]] * size * (1 + up * 0.04), b.yaw, cell, 0.62 * Math.exp(-up * 0.16) * show * smooth(0.02, 0.3, s.y), 0, wet);
  }

  // ---------------------------------------------------------------- the lagoon's own: turtles, a manta, a school

  /** A place in calm water between two depths, near the rider but not under his nose; ahead of him when he is on his way. */
  const spot = { x: 0, z: 0 };
  const findSpot = (from: number, to: number, shallow: number, deep: number): boolean => {
    const on = him.v > 2;
    for (let i = 0; i < 9; i++) {
      const a = on && i < 7 ? Math.atan2(him.hz, him.hx) + between(-0.55, 0.55) : roll() * TAU;
      const r = on ? between(Math.max(from, 28), to) : between(from, to);
      const x = him.x + Math.cos(a) * r;
      const z = him.z + Math.sin(a) * r;
      if (!calmAt(x, z)) continue;
      const d = env.depthAt(x, z);
      if (d < shallow || d > deep) continue;
      spot.x = x;
      spot.z = z;
      return true;
    }
    return false;
  };
  /** He has left it behind, and further than one sees through the water: it can be somewhere else. */
  const lost = (b: Body, away: number): boolean => him.v > 2 && away > 54 && ahead(b) < -40;
  /** Steer clear of the shallows and the surf: the way round to turn, or 0 when it is clear ahead. */
  const shy = (x: number, z: number, yaw: number, ahead: number, shallow: number): number => {
    if (fair(x + Math.sin(yaw) * ahead, z + Math.cos(yaw) * ahead, shallow)) return 0;
    if (fair(x + Math.sin(yaw + 0.9) * ahead, z + Math.cos(yaw + 0.9) * ahead, shallow)) return 1;
    return fair(x + Math.sin(yaw - 0.9) * ahead, z + Math.cos(yaw - 0.9) * ahead, shallow) ? -1 : 1;
  };
  const fair = (x: number, z: number, shallow: number): boolean => calmAt(x, z) && env.depthAt(x, z) > shallow;
  let search = 0;

  const turtles: Turtle[] = many(MOST.turtles, (i) => ({ ...body(), v: 0.2, aim: 0, beat: roll() * TAU, amp: 0.2, head: 0, does: "graze", left: 4 + i * 5, size: between(0.92, 1.14), show: 0, bed: 4, wet: wetOf(), here: false }));

  function runTurtles(dt: number): void {
    for (let i = 0; i < tier.turtles; i++) {
      const u = turtles[i];
      const away = apart(u);
      if (!u.here || away > 130 || lost(u, away)) {
        u.here = false;
        if (search > 0 && findSpot(14, 72, 1.7, 5.6)) {
          search--;
          u.x = spot.x;
          u.z = spot.z;
          u.yaw = u.aim = roll() * TAU;
          u.y = -env.depthAt(u.x, u.z) + 0.3;
          u.does = "graze";
          u.left = between(3, 22);
          u.show = 0;
          u.here = true;
        }
        continue;
      }
      u.bed = env.depthAt(u.x, u.z);
      const floor = -u.bed + 0.26 * u.size;
      const near = seen(u.x, u.y, u.z, 2, 95);
      if (near || u.does !== "graze") through(u.wet, u);
      // It floats, it does not stand: the crown of the shell and the head are all that comes out.
      const top = u.wet.y - 0.2 * u.size;
      u.left -= dt;
      u.show = Math.min(1, u.show + dt * 0.7);
      if (away < 6.5 && him.v > 3 && u.does !== "flee") {
        u.does = "flee";
        u.left = 2.6;
        u.aim = Math.atan2(u.x - him.x, u.z - him.z) + between(-0.6, 0.6);
      }
      let v = 0.2;
      let pitch = -0.06;
      let amp = 0.24;
      let head = 0;
      let y = floor;
      let rise = 0.35;
      switch (u.does) {
        case "graze":
          // Head down, a little on, head down.
          v = Math.sin(now * 0.31 + i * 2.2) > 0.2 ? 0.26 : 0.04;
          head = -0.7 + 0.3 * Math.sin(now * 1.7 + i);
          u.aim += 0.12 * Math.sin(now * 0.17 + i * 3.1) * dt;
          if (u.left < 0) u.does = "rise";
          break;
        case "rise":
          v = 0.75;
          pitch = 0.45;
          amp = 0.95;
          y = top;
          rise = 0.62;
          if (u.y > top - 0.12) {
            u.does = "breathe";
            u.left = between(3.6, 6);
            spouts.blow(u.x + Math.sin(u.yaw) * 0.78 * u.size, u.wet.y + 0.12, u.z + Math.cos(u.yaw) * 0.78 * u.size, 0, 0, 0.35, 7, 0.5);
            lay(u.x, u.z, 0.4, 0.35, 1.8);
          }
          break;
        case "breathe":
          v = 0.16;
          pitch = 0.1;
          amp = 0.3;
          head = 1;
          y = top;
          rise = 6;
          if (u.left < 0) u.does = "sink";
          break;
        case "sink":
          v = 0.8;
          pitch = -0.42;
          amp = 0.8;
          rise = 0.55;
          if (u.y < floor + 0.12) {
            u.does = "graze";
            u.left = between(12, 32);
          }
          break;
        case "flee":
          v = 2.7;
          pitch = -0.22;
          amp = 1.15;
          y = Math.max(floor + 0.3, Math.min(u.y, top - 0.8));
          rise = 1.2;
          if (u.left < 0) u.does = "sink";
          break;
      }
      const turn = shy(u.x, u.z, u.yaw, 3.5, 1.3);
      if (turn) u.aim = u.yaw + turn;
      const yr = clamp(round(u.yaw, u.aim) * 1.4, -1.1, 1.1) * dt;
      u.yaw += yr;
      u.v += (v - u.v) * gone(1.6, dt);
      const was = u.y;
      u.y += clamp((y - u.y) * 2.5, -rise, rise) * dt;
      u.y = Math.max(u.y, floor - 0.04);
      u.x += Math.sin(u.yaw) * u.v * dt;
      u.z += Math.cos(u.yaw) * u.v * dt;
      u.pitch += (pitch * (u.does === "rise" || u.does === "sink" ? clamp((Math.abs(u.y - was) / Math.max(dt, 1e-4)) * 2.5, 0, 1) : 1) - u.pitch) * gone(2, dt);
      u.roll += ((-yr / Math.max(dt, 1e-4)) * 0.5 - u.roll) * gone(3, dt);
      u.amp += (amp - u.amp) * gone(2, dt);
      u.head += (head - u.head) * gone(3, dt);
      u.beat += dt * TAU * (0.16 + 0.42 * Math.min(u.v, 1.6));
      if (near) {
        herds.turtle.add(u, u.size, u.beat, u.amp, u.head, 0, u.wet, u.bed, u.show);
        cast(0, u, u.size, u.wet, u.show);
      }
    }
  }

  const mantas: Manta[] = many(MOST.mantas, (i) => ({ ...body(), v: 1.6, beat: i * 2, amp: 0.4, glide: 0, show: 0, bed: 4, rush: 0, seed: i * 41, size: 1 - i * 0.18, wet: wetOf(), here: false }));

  function runMantas(dt: number): void {
    for (let i = 0; i < tier.mantas; i++) {
      const u = mantas[i];
      const away = apart(u);
      if (!u.here || away > 150 || lost(u, away)) {
        u.here = false;
        if (search > 0 && findSpot(26, 80, 3.1, 11)) {
          search--;
          u.x = spot.x;
          u.z = spot.z;
          // Across the rider's way, sooner or later.
          u.yaw = Math.atan2(him.x - u.x, him.z - u.z) + between(-0.9, 0.9);
          u.y = -env.depthAt(u.x, u.z) + 1;
          u.show = 0;
          u.here = true;
        }
        continue;
      }
      const s = now * 0.11 + u.seed;
      u.bed = env.depthAt(u.x, u.z);
      const near = seen(u.x, u.y, u.z, 4, 130);
      if (near) through(u.wet, u);
      u.show = Math.min(1, u.show + dt * 0.5);
      if (away < 9 && him.v > 4) u.rush = 1;
      u.rush = Math.max(0, u.rush - dt * 0.35);
      const turn = shy(u.x, u.z, u.yaw, 9, 2.7);
      let want = turn ? turn * 0.55 : 0.2 * Math.sin(s * 1.7) + 0.13 * Math.sin(s * 0.63 + 1);
      // It is curious, and keeps its distance.
      if (!turn && away > 45) want += 0.12 * Math.sign(round(u.yaw, Math.atan2(him.x - u.x, him.z - u.z)));
      const yr = want + (-u.roll / 2.1 - want) * Math.exp(-0.9 * dt);
      u.yaw += yr * dt;
      u.roll = -yr * 2.1;
      // A few strokes, and then a long glide on them.
      u.glide = smooth(-0.2, 0.5, Math.sin(s * 5.1)) * (1 - u.rush);
      u.amp += (0.16 + 0.42 * (1 - u.glide) + 0.12 * u.rush - u.amp) * gone(1.2, dt);
      u.beat += dt * TAU * (0.2 + 0.16 * (1 - u.glide) + 0.22 * u.rush);
      u.v += (1.35 + 0.45 * (1 - u.glide) + 3 * u.rush - u.v) * gone(1, dt);
      const y = Math.min(-u.bed + 1.05 + 0.4 * Math.sin(s * 2.3), u.wet.y - 1.1);
      const vy = clamp((y - u.y) * 0.8, -0.6, 0.6);
      u.y += vy * dt;
      u.x += Math.sin(u.yaw) * u.v * dt;
      u.z += Math.cos(u.yaw) * u.v * dt;
      u.pitch += (Math.atan2(vy, u.v) * 0.8 - u.pitch) * gone(2, dt);
      if (near) {
        herds.manta.add(u, u.size, u.beat, u.amp, 0.02 * Math.sin(u.beat - 1), 0, u.wet, u.bed, u.show);
        cast(1, u, u.size, u.wet, u.show);
      }
    }
  }

  const school = { ...body(), ...SCHOOL, wet: wetOf() };
  const places = many(MOST.fish, (i) => {
    const a = i * 2.39996;
    const r = Math.sqrt((i + 0.5) / MOST.fish) * 1.1;
    return { side: Math.cos(a) * r, along: Math.sin(a) * r * 1.9, up: (((i * 0.618034) % 1) - 0.5) * 0.95, seed: roll() * TAU, size: between(1.15, 1.6) };
  });

  function runSchool(dt: number): void {
    const u = school;
    const away = apart(u);
    if (!u.here || away > 110 || lost(u, away)) {
      u.here = false;
      if (search > 0 && findSpot(14, 60, 1.9, 6)) {
        search--;
        Object.assign(u, { x: spot.x, z: spot.z, yaw: roll() * TAU, y: -env.depthAt(spot.x, spot.z) * 0.55, here: true, show: 0, fright: 0 });
      }
      return;
    }
    u.bed = env.depthAt(u.x, u.z);
    u.show = Math.min(1, u.show + dt * 0.6);
    if (away < 5.5 && him.v > 3) u.fright = 1;
    u.fright = Math.max(0, u.fright - dt * 0.55);
    const turn = shy(u.x, u.z, u.yaw, 5, 1.6);
    const run = u.fright > 0.6 ? Math.sign(round(u.yaw, Math.atan2(u.x - him.x, u.z - him.z))) * 2 : 0;
    u.yaw += (turn ? turn * 0.9 : run || 0.34 * Math.sin(now * 0.23) + 0.2 * Math.sin(now * 0.51 + 2)) * dt;
    u.v += (0.75 + 0.35 * Math.sin(now * 0.4) + 3.2 * u.fright - u.v) * gone(3, dt);
    u.x += Math.sin(u.yaw) * u.v * dt;
    u.z += Math.cos(u.yaw) * u.v * dt;
    u.y += (-u.bed * (0.5 + 0.14 * Math.sin(now * 0.3)) - u.y) * gone(0.8, dt);
    if (!seen(u.x, u.y, u.z, 5, 70)) return;
    through(u.wet, u);
    const s = Math.sin(u.yaw);
    const c = Math.cos(u.yaw);
    const wide = 1 + 1.5 * u.fright * u.fright;
    for (let i = 0; i < tier.fish; i++) {
      const p = places[i];
      const t = now * (0.5 + 0.2 * Math.sin(p.seed)) + p.seed;
      // Each drifts about its place, and a turn runs through them from the front to the back.
      const side = (p.side + 0.28 * Math.sin(t)) * wide;
      const along = (p.along + 0.34 * Math.cos(t * 0.83)) * wide;
      one.x = u.x + s * along + c * side;
      one.y = clamp(u.y + p.up * wide, -u.bed + 0.15, u.wet.y - 0.25);
      one.z = u.z + c * along - s * side;
      one.yaw = u.yaw + 0.3 * Math.sin(now * 1.15 + along * 0.9) + 0.7 * u.fright * Math.sin(p.seed * 3);
      one.pitch = 0.1 * Math.sin(t * 1.3);
      one.roll = 0.12 * Math.sin(t);
      herds.fish.add(one, p.size, now * (9 + 8 * u.fright) * (1 + 0.1 * Math.sin(p.seed)) + p.seed * 4, 0.6 + 0.8 * u.fright, 0, 0, u.wet, u.bed, u.show);
    }
  }

  // ---------------------------------------------------------------- the whale

  type WhaleDoes = "deep" | "roll" | "wave" | "dive" | "breach";
  const whale = { ...body(), does: "deep" as WhaleDoes, t: 0, left: 14, blows: 3, blown: false, breath: 0, vy: 0, bow: 0, arms: -0.15, beat: 0, amp: 0.6, v: 2, breach: between(70, 130), again: false, drip: 0, bed: 50, side: 1, wet: wetOf() };

  /** Deep water a good way off, where the eye may well be looking. */
  const placeWhale = (): boolean => {
    const facing = Math.atan2(eye.fx, eye.fz);
    const near = env.depthAt(him.x, him.z) > 15;
    for (let i = 0; i < 14; i++) {
      const a = facing + between(-1.15, 1.15) * (i < 9 ? 0.7 : 2.4);
      const r = near ? between(75, 210) : between(150, 420);
      const x = eye.x + Math.sin(a) * r;
      const z = eye.z + Math.cos(a) * r;
      if (Math.abs(x) > 1500 || Math.abs(z) > 1500) continue;
      // Side on is how one wants to see a whale.
      const yaw = a + (roll() < 0.5 ? 1 : -1) * between(1.1, 1.9);
      if (env.depthAt(x, z) < 21 || env.depthAt(x + Math.sin(yaw) * 70, z + Math.cos(yaw) * 70) < 21) continue;
      Object.assign(whale, { x, z, yaw, side: roll() < 0.5 ? 1 : -1 });
      return true;
    }
    return false;
  };

  /** A place on the whale, from its middle: so far towards the nose, so far up. Left in `on`. */
  const on = { x: 0, y: 0, z: 0 };
  const onWhale = (along: number, up: number): typeof on => {
    const cp = Math.cos(whale.pitch);
    const sp = Math.sin(whale.pitch);
    on.x = whale.x + Math.sin(whale.yaw) * (along * cp - up * sp);
    on.y = whale.y + along * sp + up * cp;
    on.z = whale.z + Math.cos(whale.yaw) * (along * cp - up * sp);
    return on;
  };

  /** White water where the surface cuts it, once at each of these moments. */
  const wash = (dt: number, half: number, long: number, ...at: readonly number[]): void => {
    const u = whale;
    for (let i = 0; i < at.length; i++) {
      if (u.t < at[i] || u.t - dt >= at[i]) continue;
      const sp = Math.sin(u.pitch);
      onWhale(Math.abs(sp) > 0.2 ? clamp((u.wet.y - u.y) / sp, -6.5, 6.5) : between(-2.5, 2), 0);
      lay(on.x, on.z, half, half * 0.8, 5.5, u.yaw + between(-0.2, 0.2), long);
    }
  };

  function runWhale(dt: number): void {
    const u = whale;
    u.t += dt;
    u.breach -= dt;
    if (u.does === "deep") {
      if (u.t < u.left) return;
      if (!placeWhale()) {
        u.t = 0;
        u.left = 4;
        return;
      }
      u.t = 0;
      u.blown = false;
      u.pitch = u.roll = u.bow = 0;
      look(u.wet, u.x, u.z, 5);
      if (u.breach <= 0) {
        u.does = "breach";
        u.breach = between(240, 420);
        u.again = roll() < 0.4;
        u.y = u.wet.y - 15;
        u.vy = 9.6;
      } else {
        u.does = "roll";
        u.blows = 3 + Math.floor(roll() * 3);
        u.y = u.wet.y - 5;
      }
    }
    look(u.wet, u.x, u.z, 5);
    u.bed = env.depthAt(u.x, u.z);
    u.x += Math.sin(u.yaw) * u.v * Math.cos(u.pitch) * dt;
    u.z += Math.cos(u.yaw) * u.v * Math.cos(u.pitch) * dt;
    u.beat += dt * TAU * (0.12 + 0.03 * u.v);
    const sea = u.wet.y;
    let y = sea - 5;
    let pitch = 0;
    let bow = 0;
    let arms = -0.15;
    let tilt = 0;
    let v = 2.6;
    let amp = 0.7;
    let ease = 1.6;
    switch (u.does) {
      case "roll": {
        // Up, a breath, and the long back going over like a wheel.
        const k = u.t / 6.2;
        const lift = Math.sin(Math.PI * clamp(k, 0, 1));
        y = sea - 2.7 + 2.5 * lift;
        pitch = 0.24 * Math.cos(Math.PI * clamp(k, 0, 1));
        bow = 0.055 * lift;
        ease = 4;
        wash(dt, 1.1, 1.5, 2.2, 3.7, 5.1);
        if (!u.blown && (onWhale(2.7, 0.62).y > sea || k > 0.42)) {
          u.blown = true;
          u.breath = 0.9;
          call("whale", u.x, u.z, 480);
        }
        if (u.breath > 0) {
          // It comes hard, and tails off.
          onWhale(2.7, 0.75);
          for (u.drip += dt * 60; u.drip > 1; u.drip--) spouts.blow(on.x, Math.max(on.y, sea + 0.2), on.z, Math.sin(u.yaw) * u.v, Math.cos(u.yaw) * u.v, 1.6 + 3.2 * Math.min(1, u.breath / 0.7), 1, 0.9);
          u.breath -= dt;
        }
        if (u.t > 9.4) {
          u.t = 0;
          u.blown = false;
          u.blows--;
          if (u.blows <= 0) u.does = roll() < 0.3 ? "wave" : "dive";
        }
        break;
      }
      case "wave": {
        // On its side, a wing in the air as if to ask something. Then down with it.
        const up = smooth(0, 1.8, u.t) * (1 - smooth(6.2, 7.6, u.t));
        const slap = smooth(4.4, 4.9, u.t);
        tilt = u.side * 1.25 * up;
        y = sea - 2.2 + 1.35 * up;
        arms = 0.1 + 0.5 * up - 0.95 * slap * up;
        v = 1.2;
        amp = 0.2;
        ease = 3;
        if (!u.blown && u.t > 4.85) {
          u.blown = true;
          const s = Math.sin(u.yaw);
          const c = Math.cos(u.yaw);
          const sx = u.x + s * 0.2 - c * u.side * 3.2;
          const sz = u.z + c * 0.2 + s * u.side * 3.2;
          spouts.splash(sx, sea, sz, 0, 0, 1.7, 2.1);
          lay(sx, sz, 1.8, 1.6, 5);
        }
        if (u.t > 8.4) {
          u.does = "dive";
          u.t = 0;
          u.blown = false;
        }
        break;
      }
      case "dive": {
        // The tail is the last to go, straight up and streaming.
        const k = u.t / 9.5;
        pitch = -0.1 - 1.24 * smooth(0.1, 0.5, k);
        y = sea - 0.6 - 3.7 * smooth(0.14, 0.5, k) - 8 * smooth(0.5, 1, k) ** 1.4;
        bow = 0.085 * smooth(0, 0.14, k) * (1 - smooth(0.28, 0.52, k));
        amp = 0.35 * (1 - smooth(0.1, 0.35, k));
        v = 2.6;
        ease = 5;
        wash(dt, 1.25, 0.4, 2, 3.1, 4.3, 5.6);
        onWhale(-7.6, 0);
        u.drip += dt * 26;
        while (u.drip > 1) {
          u.drip--;
          if (on.y > sea + 0.6) spouts.throw(DROPS, on.x + between(-1.8, 1.8) * Math.cos(u.yaw), on.y - 0.2, on.z - between(-1.8, 1.8) * Math.sin(u.yaw), 0, -0.6, 0, 1.2, 0.3, 0.25, 0.8, 0.3, sea);
        }
        if (!u.blown && on.y < sea && k > 0.5) {
          u.blown = true;
          lay(u.x - Math.sin(u.yaw) * 3, u.z - Math.cos(u.yaw) * 3, 2.6, 2.4, 9);
        }
        if (k > 1) {
          u.does = "deep";
          u.t = 0;
          u.left = between(16, 34);
        }
        break;
      }
      case "breach": {
        const height = u.y - sea;
        if (height > -3.2 || u.vy < 0) u.vy -= 7.4 * dt;
        u.y += u.vy * dt;
        // Out, over, and down on its back.
        const over = smooth(4.5, -7.5, u.vy);
        pitch = 1.3 - 1.05 * over;
        tilt = u.side * 1.9 * smooth(8, -6, u.vy);
        bow = -0.03 * smooth(-4, 1, height);
        arms = 0.15 + 0.75 * smooth(-3, 1, height);
        v = 3.2;
        amp = 0.5 * (1 - smooth(-6, 0, height));
        ease = 14;
        if (height > -4 && u.vy > 4) {
          u.drip += dt * 40;
          while (u.drip > 1) {
            u.drip--;
            const a = roll() * TAU;
            spouts.throw(roll() < 0.5 ? PUFF : DROPS, u.x + Math.cos(a) * 1.5, sea, u.z + Math.sin(a) * 1.5, Math.cos(a) * 1.6, between(3, 6.5), Math.sin(a) * 1.6, 1.3, 0.7, 0.9, 0.8, 0.5, sea);
          }
          if (!u.blown) {
            u.blown = true;
            lay(u.x, u.z, 3, 2.4, 6);
          }
        } else if (height > 0) {
          u.drip += dt * 34;
          while (u.drip > 1) {
            u.drip--;
            onWhale(between(-4, 4.6), -0.6);
            if (on.y > sea) spouts.throw(DROPS, on.x, on.y, on.z, between(-0.8, 0.8), u.vy * 0.6, between(-0.8, 0.8), 1.6, 0.5, 0.5, 0.75, 0.3, sea);
          }
        }
        if (u.vy < 0 && height < -0.9 && u.blown) {
          // Thirty tonnes.
          const s = Math.sin(u.yaw);
          const c = Math.cos(u.yaw);
          for (let i = -1; i <= 1; i++) spouts.splash(u.x + s * i * 3.4, sea, u.z + c * i * 3.4, 0, 0, 2.6 - Math.abs(i) * 0.5, 4.6 - Math.abs(i) * 1.4);
          lay(u.x, u.z, 6, 5, 12);
          lay(u.x + s * 5, u.z + c * 5, 3.6, 4, 9);
          call("whale", u.x, u.z, 620);
          u.t = 0;
          u.blown = false;
          if (u.again) {
            u.again = false;
            u.does = "deep";
            u.left = 5;
            u.breach = 0;
          } else {
            u.does = "roll";
            u.blows = 2;
          }
          u.vy = 0;
        }
        break;
      }
    }
    if (u.does !== "breach") u.y += (y - u.y) * gone(ease, dt);
    u.pitch += (pitch - u.pitch) * gone(ease, dt);
    u.roll += (tilt - u.roll) * gone(ease, dt);
    u.bow += (bow - u.bow) * gone(3, dt);
    u.arms += (arms - u.arms) * gone(5, dt);
    u.amp += (amp - u.amp) * gone(2, dt);
    u.v += (v - u.v) * gone(1, dt);
    if (seen(u.x, u.y, u.z, 9, 1200)) herds.whale.add(u, 1, u.beat, u.amp, u.bow, u.arms, u.wet, u.bed);
  }

  // ---------------------------------------------------------------- birds

  // One in three hangs over the peaks. The others keep an eye on the rider, a little ahead of him and high enough to have the sky behind them.
  const frigates: Frigate[] = many(MOST.frigates, (i) => {
    const local = i % 3 !== 1;
    return { ...body(), pitch: 0.03, a: roll() * TAU, r: local ? between(26, 62) : between(80, 190), way: i % 2 ? 1 : -1, high: local ? between(13, 34) : between(330, 420), v: between(8, 10.5), beat: 0, flap: 0, rest: between(3, 12), seed: roll() * 90, local };
  });
  const mast = { x: 0, z: 0, set: false };

  function runFrigates(dt: number): void {
    if (!mast.set || len(mast.x - him.x, mast.z - him.z) > 300) {
      mast.x = him.x + him.hx * 60;
      mast.z = him.z + him.hz * 60;
      mast.set = true;
    }
    const k = gone(0.06, dt);
    mast.x += (him.x + him.hx * 60 - mast.x) * k;
    mast.z += (him.z + him.hz * 60 - mast.z) * k;
    for (let i = 0; i < tier.frigates; i++) {
      const b = frigates[i];
      const r = b.r * (1 + 0.22 * Math.sin(now * 0.05 + b.seed));
      const a0 = b.a;
      b.a += ((b.way * b.v) / r) * dt;
      const cx = b.local ? mast.x : 60 + 46 * Math.sin(now * 0.021 + b.seed);
      const cz = b.local ? mast.z : -430 + 46 * Math.cos(now * 0.017 + b.seed);
      b.x = cx + Math.cos(b.a) * r;
      b.z = cz + Math.sin(b.a) * r;
      // The warm air that holds them up goes over the trees too.
      const y = Math.max(b.high + (b.local ? 5 : 18) * Math.sin(now * 0.09 + b.seed), 30 - env.depthAt(b.x, b.z));
      b.y += (y - b.y) * (b.y < 0 ? 1 : gone(0.5, dt));
      if (dt > 0 && b.a !== a0) b.yaw = Math.atan2(-Math.sin(b.a) * b.way, Math.cos(b.a) * b.way);
      b.rest -= dt;
      if (b.rest < 0) b.rest = between(7, 18);
      // Hardly ever a wingbeat: three or four, and it is up again.
      b.flap += ((b.rest < 1.3 ? 1 : 0) - b.flap) * gone(4, dt);
      b.beat += dt * TAU * 2.1;
      if (!seen(b.x, b.y, b.z, 4, 1500)) continue;
      const far = len(len(b.x - eye.x, b.z - eye.z), b.y - eye.y);
      const soar = 0.05 * Math.sin(now * 0.7 + b.seed);
      const up = b.flap * Math.sin(b.beat);
      // Which way it leans: into the circle, and the circle is on its left when it goes round one way and right the other.
      b.roll = b.way * 0.36 + 0.05 * Math.sin(now * 0.5 + b.seed);
      // A speck is not a bird: far off they are drawn larger than life.
      const size = 1.3 + 1.3 * smooth(30, 220, far) + 2.4 * smooth(500, 1200, far);
      herds.frigatebird.add(b, size, 0.13 + soar + 0.5 * up, -0.1 + soar + 0.62 * b.flap * Math.sin(b.beat - 0.9), 0.1 + 0.08 * Math.sin(now * 0.31 + b.seed), 0.5 + 0.5 * Math.sin(now * 0.23 + b.seed * 2));
    }
  }

  const terns: Tern[] = many(MOST.terns, () => ({ ...body(), v: 10, vy: 0, yr: 0, lat: 0, fwd: 20, h: 3, left: 0, beat: roll() * TAU, flap: 1, wet: wetOf() }));
  let flock = false;
  let odd = false;

  function runTerns(dt: number, f: Frame): void {
    if (!flock) {
      flock = true;
      for (const b of terns) {
        const a = roll() * TAU;
        b.x = him.x + Math.cos(a) * between(40, 90);
        b.z = him.z + Math.sin(a) * between(40, 90);
        b.y = env.heightAt(b.x, b.z, now) + between(4, 9);
        b.yaw = roll() * TAU;
        b.left = 0;
      }
    }
    odd = !odd;
    const skim = f.wave.riding || him.v > 7;
    for (let i = 0; i < tier.terns; i++) {
      const b = terns[i];
      b.left -= dt;
      const gx0 = him.x + him.hx * b.fwd - him.hz * b.lat - b.x;
      const gz0 = him.z + him.hz * b.fwd + him.hx * b.lat - b.z;
      const g0 = len(gx0, gz0);
      if (b.left < 0 || g0 < 5) {
        // A new errand: low along the water, or up and round.
        const low = roll() < (skim ? 0.62 : 0.4);
        const s = roll() < 0.5 ? 1 : -1;
        b.lat = s * (low ? between(4, 24) : between(8, 44));
        b.fwd = low ? between(14, 46) : between(-6, 60);
        b.h = low ? between(0.45, 1.3) : between(3, 11);
        b.left = between(2.5, 6);
      }
      const want = Math.atan2(gx0, gz0);
      const yr = clamp(round(b.yaw, want) * 1.9, -1.6, 1.6);
      b.yr += (yr - b.yr) * gone(4, dt);
      b.yaw += b.yr * dt;
      b.v += (clamp(8.5 + g0 * 0.16 + him.v * 0.35, 8.5, 26) - b.v) * gone(1.2, dt);
      b.x += Math.sin(b.yaw) * b.v * dt;
      b.z += Math.cos(b.yaw) * b.v * dt;
      // Half of them look down each frame: the sea is asked often enough as it is.
      if ((i & 1) === (odd ? 1 : 0)) b.wet.y = env.heightAt(b.x + Math.sin(b.yaw) * b.v * 0.12, b.z + Math.cos(b.yaw) * b.v * 0.12, now + 0.12);
      const land = Math.max(0, -env.depthAt(b.x, b.z));
      const vy = clamp((Math.max(b.wet.y, land + 6 * Math.min(1, land)) + b.h - b.y) * 2.1, -4, 4.5);
      b.vy += (vy - b.vy) * gone(5, dt);
      b.y = Math.max(b.y + b.vy * dt, b.wet.y + 0.22);
      b.pitch += (Math.atan2(b.vy, b.v) * 0.8 - b.pitch) * gone(5, dt);
      b.roll += (clamp(-b.yr * b.v * 0.075, -1.05, 1.05) - b.roll) * gone(6, dt);
      // Low over the water the air holds them up; climbing is work.
      const work = clamp(0.35 + b.vy * 0.3 + Math.abs(b.yr) * 0.12 + 0.3 * Math.sin(now * 0.9 + i * 2.3) - (b.h < 1.4 ? 0.35 : 0), 0.04, 1);
      b.flap += (work - b.flap) * gone(3, dt);
      b.beat += dt * TAU * 3.3;
      if (!seen(b.x, b.y, b.z, 2, 420)) continue;
      const far = len(len(b.x - eye.x, b.z - eye.z), b.y - eye.y);
      const s = Math.sin(b.beat);
      // The body goes down as the wings go up.
      as(b).y -= 0.05 * b.flap * s;
      herds.tern.add(one, 1.12 + 1.1 * smooth(50, 260, far), 0.16 + 0.62 * b.flap * s, -0.03 + 0.78 * b.flap * Math.sin(b.beat - 1), 0.14 + 0.2 * (1 - b.flap), 0.25 * Math.sin(now + i));
    }
  }

  // ---------------------------------------------------------------- flying fish

  const flyers: Flyer[] = many(MOST.flying, () => ({ ...body(), v: 0, way: 0, left: 0, long: 1, high: 0.6, beat: 0, open: 0, wet: wetOf() }));
  const burst = { wait: 6 };

  function runFlyers(dt: number, f: Frame): void {
    burst.wait -= dt;
    if (burst.wait < 0) {
      if (him.v > 7.5 && f.rider.pose.mode === "ride" && f.wave.lipDistance > 9 && f.wave.barrel < 0.1 && env.depthAt(him.x + him.hx * 14, him.z + him.hz * 14) > 2.2) {
        burst.wait = between(11, 28);
        // To one side of him and only just ahead, and about as fast as he is: that way he flies with them for a while.
        const lead = roll() < 0.5 ? 1 : -1;
        const from = between(4, 7);
        const lat = -lead * between(1.6, 3.6);
        for (let i = 0; i < tier.flying; i++) {
          const b = flyers[i];
          const fan = lead * between(0, 0.3) + between(-0.12, 0.12);
          const on = from + between(0, 6);
          const side = lat + between(-2.6, 2.6);
          b.x = him.x + him.hx * on - him.hz * side;
          b.z = him.z + him.hz * on + him.hx * side;
          b.yaw = Math.atan2(him.hx, him.hz) - fan;
          b.way = between(-0.22, 0.22);
          b.v = him.v * 0.92 + between(1, 4);
          b.long = between(1.5, 2.9);
          // Not all at once: a burst is a ripple.
          b.left = b.long + i * between(0.02, 0.07);
          b.high = between(0.5, 1.5);
          b.open = 0;
          b.wet.y = env.heightAt(b.x, b.z, now);
        }
      } else burst.wait = 0.5;
    }
    for (let i = 0; i < MOST.flying; i++) {
      const b = flyers[i];
      if (b.left <= 0) continue;
      const was = b.left;
      b.left -= dt;
      if (b.left > b.long) continue;
      const k = 1 - Math.max(0, b.left) / b.long;
      b.yaw += b.way * dt;
      b.v *= Math.exp(-0.16 * dt);
      b.x += Math.sin(b.yaw) * b.v * dt;
      b.z += Math.cos(b.yaw) * b.v * dt;
      b.wet.y = env.heightAt(b.x, b.z, now);
      const wasY = b.y;
      // Up quickly, then a long flat glide.
      b.y = b.wet.y - 0.06 + b.high * Math.min(1, 3.4 * k) ** 0.7 * (1 - k ** 3);
      if (was > b.long) {
        b.y = b.wet.y;
        spouts.splash(b.x, b.wet.y, b.z, Math.sin(b.yaw) * b.v, Math.cos(b.yaw) * b.v, 0.2, 0.3);
      } else if (dt > 0) b.pitch += (clamp(Math.atan2((b.y - wasY) / dt, b.v), -0.6, 0.6) - b.pitch) * gone(12, dt);
      if (b.left <= 0) {
        spouts.splash(b.x, b.wet.y, b.z, Math.sin(b.yaw) * b.v * 0.5, Math.cos(b.yaw) * b.v * 0.5, 0.2, 0.28);
        continue;
      }
      b.open += ((k > 0.93 ? 0.2 : 1) - b.open) * gone(13, dt);
      b.roll += (-b.way * 0.8 - b.roll) * gone(4, dt);
      b.beat += dt * TAU * (k < 0.2 ? 14 : 3);
      if (!seen(b.x, b.y, b.z, 1, 90)) continue;
      as(b).pitch += 0.06;
      herds.flying_fish.add(one, 1.8, b.beat, k < 0.25 ? 1 : 0.15, b.open, 0.16 + 0.05 * Math.sin(b.beat * 2.1));
    }
  }

  // ---------------------------------------------------------------- once a frame

  function update(dt: number, f: Frame): void {
    cues.length = 0;
    now = f.time;
    const step = clamp(dt, 0, 0.1);
    quick = Math.max(gone(55, step), 0.2);
    const { pos, forward, up } = f.camera;
    eye.x = pos[0];
    eye.y = pos[1];
    eye.z = pos[2];
    eye.fx = forward[0];
    eye.fy = forward[1];
    eye.fz = forward[2];
    const rx = forward[1] * up[2] - forward[2] * up[1];
    const rz = forward[0] * up[1] - forward[1] * up[0];
    const l = len(rx, rz) || 1;
    eye.rx = rx / l;
    eye.rz = rz / l;
    eye.under = f.camera.under > 0.5;

    const r = f.rider;
    // Carried somewhere else in the blink of an eye: whoever was with him is not.
    if (him.seen && len(r.pos[0] - him.x, r.pos[2] - him.z) > 30) {
      pod.does = "away";
      pod.fun = 0;
      pod.wait = Math.max(pod.wait, 6);
      flock = false;
      him.seen = false;
      for (const b of flyers) b.left = 0;
      if (whale.does !== "deep" && apart(whale) > 60) Object.assign(whale, { does: "deep", t: 0, left: 8 });
    }
    him.x = r.pos[0];
    him.z = r.pos[2];
    him.vx = r.vel[0];
    him.vz = r.vel[2];
    him.v = len(him.vx, him.vz);
    const k = him.seen ? gone(1.8, step) : 1;
    const slow = him.v < 1.5;
    const hx = slow ? r.forward[0] : him.vx / him.v;
    const hz = slow ? r.forward[2] : him.vz / him.v;
    him.hx += (hx - him.hx) * k;
    him.hz += (hz - him.hz) * k;
    const h = len(him.hx, him.hz);
    if (h > 0.05) {
      him.hx /= h;
      him.hz /= h;
    } else {
      him.hx = hx;
      him.hz = hz;
    }
    him.seen = true;

    for (const o of all) o.clear();
    shade.clear();
    froth.clear();
    // Two searches for a new home a frame, for all of them together.
    search = 2;
    runPod(step, f);
    runMantas(step);
    runTurtles(step);
    runSchool(step);
    runWhale(step);
    runFrigates(step);
    runTerns(step, f);
    runFlyers(step, f);

    for (let i = 0; i < foams.length; i++) {
      const o = foams[i];
      if (o.age >= o.life) continue;
      o.age += step;
      if (!seen(o.x, o.wet.y, o.z, o.half + o.grow, 500)) continue;
      look(o.wet, o.x, o.z);
      const t = o.age / o.life;
      froth.add(o.x, 0, o.z, o.half + o.grow * Math.sqrt(t), o.yaw, FOAM, 0.72 * smooth(0, 0.05, t) * (1 - smooth(0.5, 1, t)), 0.3 + 0.42 * t, o.wet, o.long);
    }
    spouts.update(step, seen);

    for (const o of all) o.flush(eye.under);
    shade.flush(eye.under);
    froth.flush(eye.under);
    spouts.flush(eye.under);
  }

  return {
    group,
    laid: [shade.mesh, ...all.flatMap((o) => (o.ghost ? [o.ghost] : [])), froth.mesh],
    cues,
    update,
    setQuality(q) {
      tier = TIERS[q];
      spouts.most = tier.drops;
    },
    dispose() {
      for (const o of all) o.dispose();
      shade.dispose();
      froth.dispose();
      spouts.dispose();
      marks.dispose();
      group.clear();
    },
  };
}
