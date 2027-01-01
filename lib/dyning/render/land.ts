/**
 * How the houses, streets, bridges and ruins are drawn, and everything
 * loose that stands about in them.
 *
 * What scripts/dyning/land-pack.ts packed (land/mesh.ts) goes to the
 * graphics card nearly as it is. A corner knows by a number (its slot)
 * which part it belongs to, and a small table says where that part lies and
 * how much of it is to be seen just now: so dozens of cells are one draw
 * call, and so are the hundred kinds of loose things, however often each of
 * them stands there.
 *
 * Every cell of 32 m is there three times. From afar it is a few hundred
 * faces, with its windows and doors as pictures on them; from across the
 * square a plain model of it; and close by it is all there is (what is
 * smaller than a hand only from across the street). They take turns pixel
 * by pixel while one gives way to the other. The plain one, and the bare
 * shape that throws the shadows of both, are made of corners of the full
 * one, so they cost next to no memory. The close ones may come long after
 * play has begun: `near` takes a district when it has been fetched, and it
 * is laid out a few milliseconds a frame.
 *
 * One look for all (SKIN): the surface's own colour and relief times the
 * tint, weather on it that depends on where in the world it is (streaks,
 * moss, salt, damp), the sun with real shadows (shade.ts), the sky as far
 * as it can be seen, what the sunlit ground sends back up, and after dark
 * the lamps, whose light was worked out when the models were made.
 */
import * as THREE from "three";
import type { Lamp } from "../land/format";
import { CARD, CELL, DRESSED, LAMP_MOST, SURFACES, UV_STEP, ownOfPut, type Cards, type Look, type MeshCell, type MeshFile, type MeshPart, type Put, type When } from "../land/mesh";
import type { Solid } from "../land/solid";
import type { Light, QualityTier, V3 } from "../types";
import { AIR_GLSL, air } from "./light";
import { handOver } from "./pictures";
import { WIND } from "./planting";
import { SEABED_UNIFORMS, ramp } from "./seabed";
import { SHADOW, SHADOW_GLSL, castOf } from "./shade";
import { MEAN, RELIEF_GLSL, type Surfaces } from "./surfaces";
import { LAMPS_ON, lampLight, type LampLight, type LampSet } from "./lamps";
import { SHADE, SHADE_GLSL } from "./terrain";

export type LandView = {
  group: THREE.Group;
  /** A district from close by, when it has come in: land-NAME.v1.bin, unpacked. What stands about in it waits for `things`, or things for it. */
  near(name: string, file: MeshFile): void;
  /** The loose things themselves: props.v1.bin, unpacked. */
  things(file: MeshFile): void;
  /** Until they are there everything has the mean colour of its surface. */
  setSurfaces(s: Surfaces | null): void;
  /** The lamps: each gets a glow round it. */
  setLamps(lamps: readonly Lamp[]): void;
  /** Once a frame, before the picture is drawn. `eye`: where it is seen from. */
  update(eye: V3, light: Light, dt: number): void;
  /** He has been carried somewhere: with the next `update` every cell is what it should be there at once, instead of taking turns. */
  cut(): void;
  /** Everything within some thirty or forty metres of `at` is laid out as it is from close by. As long as it is not, laying out goes faster and nothing fades: ask while nobody can see. */
  ready(at: V3): boolean;
  /** What the lamps give a white thing at p just now, from all sides, linear: for those who walk about in their light (lamps.ts). */
  lampAt(p: V3, out: V3): V3;
  /** Puts the lamps nearest to p into a set: NEAREST, that of everything which moves, or one that stays where it is. */
  lampsNear(p: V3, set?: LampSet): void;
  /** What stands between them and him, and how much of its light each lets out of its house (lamps.ts). */
  lampsBehind(solid: Pick<Solid, "ray">): void;
  lampsLet(out: readonly number[]): void;
  setQuality(q: QualityTier): void;
  /** What the last picture was made of, and how much is waiting to be laid out. */
  readonly stats: { triangles: number; calls: number; loose: number; waiting: number };
  dispose(): void;
};

type Tier = {
  /** How far off a cell may be to be more than what one sees from afar, m; to be all it is; and to have what is smaller than a hand. */
  near: number;
  close: number;
  fine: number;
  /** The same for a loose thing; and how far one of a given size is seen at all: the least, for each metre of it, the most. */
  thing: number;
  least: number;
  each: number;
  most: number;
};
const TIERS: Record<QualityTier, Tier> = {
  high: { near: 105, close: 40, fine: 44, thing: 26, least: 34, each: 95, most: 230 },
  medium: { near: 84, close: 29, fine: 34, thing: 19, least: 28, each: 80, most: 190 },
  low: { near: 46, close: 13, fine: 14, thing: 8, least: 16, each: 42, most: 95 },
};

// ---------------------------------------------------------------- the shader

/** Slots in a row of the table; each has two texels. */
const ROW = 128;
/** Loose things in a row of theirs; each has three texels. */
const PUTS = 256;
const LIST = 1024;

const VERT = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
in vec4 place; in vec4 normal; in vec2 uv; in vec4 tint; in vec4 layer; in vec4 lamp;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix;
uniform sampler2D uSlots; uniform float uRepeat[${SURFACES.length}]; uniform vec4 uWind; uniform float uTime; uniform vec3 uEye; uniform float uDay; uniform float uTall; uniform float uPlain;
#ifdef LOOSE
uniform sampler2D uPuts; uniform sampler2D uList;
#endif
#ifdef SKIN
out vec3 vP; out vec3 vN; out vec2 vSt; out vec4 vTint; out vec4 vLamp; flat out vec2 vShow; flat out vec4 vOf; flat out int vWhat;
#else
out vec2 vSt; flat out vec2 vShow;
#endif
float spread(float a, float b, float x) { return clamp((x - a) / (b - a), 0.0, 1.0); }
void main() {
  int slot = int(place.w + 0.5); ivec2 at = ivec2((slot % ${ROW}) * 2, slot / ${ROW});
  vec4 A = texelFetch(uSlots, at, 0); vec4 B = texelFetch(uSlots, at + ivec2(1, 0), 0);
  vec3 P = A.xyz + place.xyz * A.w; vec3 N = normal.xyz; vec2 show = B.xy; float own = max(normal.w, 0.0);
  vec4 paint = vec4(tint.rgb * tint.rgb, tint.a); vec3 lit = lamp.rgb * lamp.rgb * ${LAMP_MOST.toFixed(1)}; float loose = 0.0;
#ifdef LOOSE
  int o = int(B.x + 0.5) + gl_InstanceID; int i = int(texelFetch(uList, ivec2(o % ${LIST}, o / ${LIST}), 0).r + 0.5);
  ivec2 q = ivec2((i % ${PUTS}) * 3, i / ${PUTS});
  vec4 C = texelFetch(uPuts, q, 0); vec4 D = texelFetch(uPuts, q + ivec2(1, 0), 0); vec4 E = texelFetch(uPuts, q + ivec2(2, 0), 0);
  float c = cos(C.w), s = sin(C.w); P *= D.w;
  P = vec3(c * P.x + s * P.z, P.y, c * P.z - s * P.x) + C.xyz; N = vec3(c * N.x + s * N.z, N.y, c * N.z - s * N.x);
  float mine = floor(E.w); E.w -= mine;
  // Close by the near one, further off the plain one, and where that ends nothing.
  float d = distance(uEye, C.xyz); float turn = 1.0 - spread(B.z - 1.1, B.z, d);
#ifdef SKIN
  show = B.y > 0.5 ? vec2(0.0, turn) : vec2(turn, 1.0 - spread(B.w * 0.88, B.w, d));
#else
  show = vec2(0.0, 1.0);
#endif
  // Each stands in its own light: how much sky there is over it, and the lamps.
  paint *= vec4(D.xyz, E.w); lit = lit + E.xyz * (0.55 + 0.45 * N.y); own = fract(own * 0.9921875 + mine / 64.0); loose = 1.0;
#else
#ifdef SKIN
  // A plain version has the same corners as the close one, and what that one leaves of the share of both.
  if (uPlain > 0.5) show = B.yz;
  // What is smaller than a hand is let go of sooner.
  if (B.w > 0.0) show.y = min(show.y, 1.0 - spread(B.w * 0.8, B.w, distance(uEye, P)));
#else
  show = vec2(0.0, 1.0);
#endif
#endif
  if (layer.w > 0.0) {
    // The same gusts that walk over the forest.
    float walk = dot(P.xz, uWind.xy) * 0.045 - uTime * 1.05 + 1.7 * sin(dot(P.xz, vec2(0.017, 0.023)));
    float gust = 0.5 + 0.5 * sin(walk) * (0.7 + 0.3 * sin(walk * 0.31 + 1.3));
    float ph = own * 6.2832; float w = layer.w * uWind.z;
    P.xz += uWind.xy * w * (0.05 + 0.15 * gust + 0.06 * sin(uTime * 5.3 + ph + dot(P.xz, vec2(1.7, 2.3))));
    P.y += w * 0.045 * sin(uTime * 4.1 + ph * 1.3 + P.x * 2.0) * (0.4 + gust);
  }
  int what = int(layer.x * 255.0 + 0.5);
  if (what >= ${DRESSED.mark}) { what -= ${DRESSED.mark}; paint.rgb *= ${DRESSED.light.toFixed(2)}; }
#ifdef CUT
  vSt = vec2(uv.x, (uv.y + uTall - 1.0) / uTall);
#elif defined(FAR)
  if (what == ${CARD}) {
    // A window on its wall: a step nearer to the eye than the wall, which is not quite where it was; and nothing from behind.
    vec3 e = uEye - P; if (dot(e, N) <= 0.0) show.y = -1.0; P += e * (0.7 / max(length(e), 1.0)); vSt = uv;
  } else {
    // How the picture lies is not told from afar: along the wall and down it, down the roof, and flat on the ground.
    float l = length(N.xz); vec3 along = l > 0.15 * length(N) ? vec3(-N.z, 0.0, N.x) / l : vec3(1.0, 0.0, 0.0);
    vSt = vec2(dot(P, along), dot(P, cross(normalize(N), along))) / uRepeat[what];
  }
#else
  vSt = uv * ${(32767 * UV_STEP).toFixed(8)} / uRepeat[what];
#endif
  vShow = show;
#ifdef SKIN
  vP = P; vN = N; vTint = paint; vWhat = what;
  // Windows come on one after another when it gets dark, and most go out again in the night.
  float glow = lamp.w * smoothstep(0.0, 0.012, uDay < 0.5 ? 0.262 + 0.02 * own - uDay : uDay - 0.768 - 0.05 * own);
  float bed = fract(own * 7.31); if (bed < 0.72) { float off = 0.93 + bed * 0.22; glow *= 1.0 - smoothstep(off, off + 0.004, uDay < 0.5 ? uDay + 1.0 : uDay); }
  vLamp = vec4(lit, glow); vOf = vec4(layer.y, layer.z, own, loose);
#endif
  if (show.y <= show.x) gl_Position = vec4(2.0, 2.0, 2.0, 1.0);
  else gl_Position = projectionMatrix * (viewMatrix * vec4(P, 1.0));
}
`;

/** What a surface takes on in twenty years by the sea: streaks, moss, dust and sun, and how much of the sky it mirrors. */
const HABITS: Record<(typeof SURFACES)[number][0], readonly [streaks: number, moss: number, dust: number, shine: number]> = {
  plaster: [0.85, 0.45, 0.35, 0.25],
  plaster_worn: [0.75, 0.6, 0.35, 0.2],
  stone_wall: [0.35, 0.9, 0.3, 0.3],
  cobble: [0.15, 0.7, 0.55, 0.5],
  flag: [0.2, 0.55, 0.6, 0.45],
  concrete: [0.9, 0.7, 0.4, 0.3],
  planks: [0.3, 0.35, 0.6, 0.3],
  painted: [0.5, 0.2, 0.5, 0.5],
  timber: [0.25, 0.2, 0.5, 0.35],
  thatch: [0.2, 0.4, 0.3, 0.1],
  rooftile: [0.35, 0.75, 0.45, 0.4],
  tin: [0.5, 0.1, 0.3, 0.9],
  metal: [0.4, 0.05, 0.3, 0.9],
  cloth: [0.1, 0.05, 0.4, 0.05],
  rope: [0.1, 0.2, 0.3, 0.05],
  rock: [0.3, 0.9, 0.2, 0.4],
  moss: [0.2, 0.5, 0.1, 0.2],
  sand: [0, 0, 0.2, 0.2],
  grass: [0, 0.2, 0.2, 0.15],
  forest: [0, 0.4, 0.1, 0.15],
  road: [0.2, 0.2, 0.6, 0.4],
  azulejo: [0.35, 0.1, 0.15, 1],
  bark: [0.2, 0.7, 0.1, 0.15],
  brick: [0.4, 0.7, 0.4, 0.3],
  floor: [0.05, 0, 0.3, 0.8],
};

const SKIN_PARS = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D; precision highp sampler2DArray; precision highp sampler2DShadow;
in vec3 vP; in vec3 vN; in vec2 vSt; in vec4 vTint; in vec4 vLamp; flat in vec2 vShow; flat in vec4 vOf; flat in int vWhat;
uniform mat4 viewMatrix; uniform sampler2D uBedTile; uniform float uLamps; uniform float uSwash; uniform float uFine; uniform vec2 uClose;
uniform sampler2DArray uColour; uniform sampler2DArray uRelief; uniform float uHave; uniform vec4 uMean[${SURFACES.length + 1}]; uniform vec4 uHabit[${SURFACES.length + 1}];
#ifdef FAR
uniform sampler2D uCards;
#endif
out vec4 outColor;
${AIR_GLSL}
${SHADE_GLSL}
${SHADOW_GLSL}
${RELIEF_GLSL}
float dyGrid() { return fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))); }
/** Half of it is there: one of two versions. And what comes between him and his camera steps aside. */
void dyThin(float away) {
  float g = dyGrid();
  if (g < vShow.x || g >= vShow.y) discard;
  if (away < uClose.y && g > smoothstep(uClose.x, uClose.y, away)) discard;
}
/** The lamps burn a little unsteadily, not all of them together. */
float dyFlame(vec3 P) { return 0.955 + 0.045 * sin(uTime * 7.3 + P.x * 0.7) * sin(uTime * 4.1 + P.z * 0.6 + P.y) + 0.025 * sin(uTime * 13.7 + P.x * 0.31 - P.z * 0.4); }
/** How much of the sky it sees: a wall can at best see half of it, and the light of the hour knows that already. */
float dyOpen(float sky, float up) { return min(1.08, sky / (up > 0.0 ? mix(0.68, 1.0, up) : mix(0.68, 0.40, -up))); }
/** Sunlight that streets and walls send back: warm, and only where there is some sky for the sun to come from. A street in the shade on a summer's day is bright. */
vec3 dyBack(vec3 n, float open) { return uSun * (max(uSunDir.y, 0.0) * 0.80 + 0.09) * vec3(0.360, 0.290, 0.200) * (0.62 - 0.38 * n.y) * (0.25 + 0.75 * open); }
`;

const SURFACE_FRAG = /* glsl */ `
${SKIN_PARS}
void main() {
  vec3 toEye = uCam - vP; float away = length(toEye); toEye /= max(away, 1e-3);
#ifdef THIN
  dyThin(away);
#endif
  float side = gl_FrontFacing ? 1.0 : -1.0;
  vec3 P = vP; vec3 F = normalize(vN) * (vOf.y > 0.5 ? side : 1.0); vec3 N = F;
  vec4 habit = uHabit[vWhat]; vec4 mean = uMean[vWhat]; vec3 col = mean.rgb; vec4 rel = vec4(0.5, 0.5, mean.a, 0.5);
  float have = uHave; vec3 lit = vec3(1.0);
#ifdef FAR
  if (vWhat == ${CARD}) {
    vec4 card = texture(uCards, vSt); if (card.a < 0.45) discard;
    col = card.rgb; have = 0.0; lit = texture(uCards, vSt + vec2(0.0, 0.5)).rgb / max(col * vTint.rgb, vec3(1e-3));
  }
#endif
  if (have > 0.0) {
    col = mix(col, texture(uColour, vec3(vSt, vWhat)).rgb, have);
    rel = mix(rel, dyRelief(texture(uRelief, vec3(vSt, vWhat))), have);
  }
  // A wall seen from its side: along it, and up. Not by the way it faces, which turns from pixel to pixel on round things.
  vec2 w = abs(F.y) > 0.62 ? P.xz : abs(F.x) > abs(F.z) ? P.zy : P.xy;
  vec4 slow = texture(uBedTile, w * 0.043 + 0.17);
  if (uFine > 0.5 && have > 0.0 && away < 60.0) {
    // Its own picture once more, much larger: so that no two repeats of it are alike.
    vec3 big = textureLod(uColour, vec3(vSt.yx * 0.231 + 0.37, vWhat), 3.0).rgb;
    float l = dot(big, vec3(0.34, 0.5, 0.16)) / max(dot(mean.rgb, vec3(0.34, 0.5, 0.16)), 1e-3);
    col *= mix(1.0, clamp(l, 0.55, 1.6), 0.55 * (1.0 - smoothstep(30.0, 60.0, away)));
  }
  col *= vTint.rgb; vec3 bare = col; float rough = rel.b; float gloss = vOf.x; float open = dyOpen(vTint.a, F.y); float hole = clamp(rel.a * 2.0, 0.0, 1.3);

  // Twenty years by the sea.
  float n1 = slow.b - 0.5; float upright = 1.0 - smoothstep(0.35, 0.75, abs(F.y));
  if (habit.x + habit.y > 0.0) {
    vec4 run = texture(uBedTile, vec2(w.x * 0.37, w.y * 0.045) + 0.61);
    float streak = smoothstep(0.50, 0.78, run.b + n1 * 0.55 + (1.0 - vTint.a) * 0.18) * upright;
    float corner = smoothstep(0.62, 0.18, vTint.a + n1 * 0.25);
    float dirt = clamp((streak * 0.27 + corner * 0.30) * habit.x, 0.0, 1.0);
    col *= mix(vec3(1.0), vec3(0.60, 0.545, 0.465), dirt); rough = mix(rough, 0.95, dirt * 0.5);
    // Moss wherever it is damp: on the side the sun never dries, in corners, in the joints first.
    float shady = smoothstep(0.15, -0.75, F.z) * upright + smoothstep(0.55, 0.9, F.y) * 0.45;
    float moss = smoothstep(0.62, 0.95, shady * 0.42 + corner * 0.52 + slow.b * 0.55 + (0.5 - rel.a) * 0.8 - 0.02) * habit.y * smoothstep(1.2, 5.0, P.y);
    col = mix(col, mix(vec3(0.055, 0.080, 0.018), vec3(0.145, 0.170, 0.042), run.a) * (0.6 + 0.8 * hole), moss * 0.72); rough = mix(rough, 0.97, moss);
    // Salt, a hand of it, where the spray gets to.
    float salt = smoothstep(6.0, 1.2, P.y) * smoothstep(0.52, 0.74, slow.b + run.a * 0.12) * 0.30;
    col = mix(col, vec3(0.62, 0.60, 0.55), salt * (0.4 + 0.6 * habit.x));
  }
  // What lies in the sun goes pale, and dust and sand lie on what lies flat.
  float flat_ = smoothstep(0.75, 0.97, F.y) * habit.z; float dust = flat_ * smoothstep(0.40, 0.75, slow.b * 0.8 + (0.55 - rel.a) * 0.9 + slow.a * 0.12);
  col = mix(col, mix(vec3(dot(col, vec3(0.35, 0.45, 0.2))) * vec3(1.10, 1.02, 0.90), vec3(0.50, 0.405, 0.265), 0.55), dust * 0.42);

  // Dark and shining where the last wave has been, green a little below.
  float tide = P.y - uSwash - 0.30 + n1 * 0.7; float wet = 1.0 - smoothstep(0.0, 0.55, tide);
  if (wet > 0.0) {
    float weed = smoothstep(0.25, -0.35, tide) * (1.0 - smoothstep(0.35, 0.75, rel.a + n1)) * habit.y;
    col = mix(col, vec3(0.045, 0.060, 0.016), weed * 0.7) * mix(1.0, 0.46, wet); gloss = max(gloss, wet * 0.85);
  }
  rough = mix(rough, 0.16 + 0.25 * rough, gloss);

  // Which way it leans here. The two ways along the surface come from how the picture lies on it.
  if (have > 0.0) {
    vec2 lean = (rel.xy * 2.0 - 1.0) * have * (1.0 - 0.6 * gloss * wet) * (1.0 - smoothstep(35.0, 130.0, away) * 0.6);
    vec3 q0 = dFdx(P), q1 = dFdy(P); vec2 s0 = dFdx(vSt), s1 = dFdy(vSt);
    vec3 a = cross(q1, F), b = cross(F, q0); vec3 T = a * s0.x + b * s1.x, B = a * s0.y + b * s1.y; float most = max(dot(T, T), dot(B, B));
    if (most > 0.0) N = normalize(F + (T * lean.x + B * lean.y) * inversesqrt(most) * side);
  }

  // Light. First the sun, or the moon.
  float cosF = dot(F, uSunDir); float sun = 0.0; float nl = dot(N, uSunDir);
  if (cosF > 0.0 && nl > 0.0) sun = dyShade(P.xz) * dyCast(P, F) * smoothstep(0.0, 0.08, cosF);
  float nv = max(dot(N, toEye), 1e-3); vec3 skin = dyMoon(col);
  float ao = 0.35 + 0.65 * min(hole, 1.0);
  vec3 light = uSun * max(nl, 0.0) * sun * mix(0.62, 1.0, smoothstep(0.1, 0.85, hole)) + (dySky(N, 1.0) * open + dyBack(N, open)) * ao;
  if (vOf.y > 0.5) light += uSun * max(-nl, 0.0) * dyShade(P.xz) * vec3(0.62, 0.55, 0.42) * vTint.rgb * dyCast(P, -F);
  vec3 sum = skin * light;
  // What it mirrors.
  float shine = max(habit.w, gloss) * (1.0 - 0.55 * smoothstep(60.0, 220.0, away));
  if (shine > 0.05 && rough < 0.93) {
    vec3 H = normalize(toEye + uSunDir); float nh = max(dot(N, H), 0.0); float a = max(rough * rough, 0.02); float k = nh * nh * (a * a - 1.0) + 1.0;
    float fres = 0.04 + 0.96 * pow(1.0 - clamp(dot(toEye, H), 0.0, 1.0), 5.0);
    sum += uSun * min(a * a / (k * k), 60.0) * 0.25 / max(nv + max(nl, 0.0), 0.12) * fres * max(nl, 0.0) * sun * shine;
    if (rough < 0.72) {
      vec3 R = reflect(-toEye, N); float edge = pow(1.0 - min(nv, 1.0), 5.0);
      sum += dySky(R, rough) * (0.04 + max(0.0, 0.96 - rough) * edge) * shine * open * ao * smoothstep(0.72, 0.45, rough);
    }
  }
  // After dark: the lamps, and what glows by itself.
  float on = uLamps * dyFlame(P);
  sum += col * vLamp.rgb * on * (0.6 + 0.4 * ao) + bare * lit * vLamp.w * uLamps * 2.6;
  outColor = vec4(dyAir(sum, P), 1.0);
}
`;

const CUT_FRAG = /* glsl */ `
${SKIN_PARS}
uniform sampler2D uCut;
void main() {
  vec3 toEye = uCam - vP; float away = length(toEye); toEye /= max(away, 1e-3);
  dyThin(away);
  vec4 c = texture(uCut, vSt);
  // As wide on the screen as it is in the picture: far off the alpha is a mean, and a mean of leaves is not half a leaf.
  vec2 px = fwidth(vSt * vec2(textureSize(uCut, 0))); float lod = max(0.0, 0.5 * log2(max(dot(px, px) * 0.5, 1e-6)));
  float a = c.a * (1.0 + 0.22 * min(lod, 5.0));
#ifdef DEEP_EDGE
  a = clamp((a - 0.5) / max(fwidth(a), 0.08) + 0.5, 0.0, 1.0); if (a < 0.02) discard;
#else
  if (a < 0.5) discard; a = 1.0;
#endif
  float side = gl_FrontFacing ? 1.0 : -1.0; vec3 F = normalize(vN) * side; vec3 col = c.rgb * vTint.rgb;
  float leaf = smoothstep(0.0, 0.12, max(col.g - col.b, col.r - col.g) - 0.01) * step(12.5, float(vWhat)) * (1.0 - step(13.5, float(vWhat)));
  float open = min(1.05, vTint.a * 1.25); float cosF = dot(F, uSunDir); float sun = dyShade(vP.xz) * dyCast(vP, cosF > 0.0 ? F : -F);
  float thin = vWhat == 13 ? 0.62 : 0.0;
  vec3 skin = dyMoon(col); vec3 through = mix(vec3(0.9), vec3(1.25, 1.1, 0.55), leaf);
  vec3 light = uSun * sun * (max(cosF, 0.0) + thin * through * max(-cosF, 0.0)) + (dySky(F, 1.0) * open + dyBack(F, open));
  vec3 sum = skin * light; float gloss = max(vOf.x, vWhat == 12 ? 0.35 : 0.0);
  if (gloss > 0.02) { vec3 R = reflect(-toEye, F); sum += dySky(R, 0.4) * (0.03 + 0.5 * pow(1.0 - clamp(dot(F, toEye), 0.0, 1.0), 5.0)) * gloss * open; }
  sum += col * vLamp.rgb * uLamps * dyFlame(vP) + col * vLamp.w * uLamps * 3.2;
  outColor = vec4(dyAir(sum, vP), a);
}
`;

/** Panes: dark inside by day, with the sky on them, and lit after dark. One that lies flat is still water. */
const PANE_FRAG = /* glsl */ `
${SKIN_PARS}
void main() {
  vec3 toEye = uCam - vP; float away = length(toEye); toEye /= max(away, 1e-3);
  dyThin(away);
  vec3 F = normalize(vN); if (dot(F, toEye) < 0.0) F = -F; vec3 N = F; float open = min(1.0, vTint.a * 1.3); float lying = smoothstep(0.85, 0.97, abs(F.y));
  if (lying > 0.5) {
    vec2 q = vP.xz * 0.21; vec4 a = texture(uBedTile, q + uTime * vec2(0.011, 0.006)); vec4 b = texture(uBedTile, q.yx * 1.7 - uTime * vec2(0.013, -0.009));
    N = normalize(F + vec3(a.b - 0.5, 0.0, b.b - 0.5) * 0.16);
  } else {
    // Old glass was blown and rolled: each pane mirrors a little askew.
    vec4 a = texture(uBedTile, (abs(F.x) > abs(F.z) ? vP.zy : vP.xy) * 0.34 + vOf.z * 7.0); N = normalize(F + (vec3(a.b, a.a, a.b) - 0.5) * 0.030 + (fract(vOf.z * vec3(17.1, 31.7, 47.3)) - 0.5) * 0.045);
  }
  float nv = max(dot(N, toEye), 0.0); float fres = 0.045 + 0.955 * pow(1.0 - min(nv, 1.0), 5.0); vec3 R = reflect(-toEye, N);
  float cosF = max(dot(F, uSunDir), 0.0); float sun = cosF > 0.0 ? dyShade(vP.xz) * dyCast(vP, F) : 0.0;
  vec3 mirror = dySky(R, 0.04) * fres * mix(0.35, 1.0, open) + uSun * pow(max(dot(R, uSunDir), 0.0), 900.0) * 26.0 * fres * sun;
  // A window looks into a dark room. What is as good as white is the glass of a show case: one looks through that.
  float clear = (1.0 - lying) * step(0.86, min(vTint.r, min(vTint.g, vTint.b)));
  // After dark the little lit room behind the pane is what one sees: the glass must not lie over it as it does by day.
  float body = mix(mix(0.72, 0.05, clear) * (1.0 - 0.78 * uLamps), mix(0.55, 0.92, smoothstep(0.15, 0.9, 1.0 - nv)), lying);
  vec3 col = dyMoon(vTint.rgb); vec3 inside = col * (uSun * cosF * sun * 0.35 + dySky(F, 1.0) * open) * mix(0.16, 0.75, lying);
  // Somebody is at home: brighter low down where the lamp stands, and a curtain on one side.
  vec2 st = vSt; vec3 home = mix(vec3(1.0, 0.56, 0.20), vec3(1.0, 0.72, 0.38), fract(vOf.z * 5.7)) * (0.75 + 0.35 * texture(uBedTile, vP.xy * 0.5 + vP.zy * 0.5).b);
  vec3 sum = inside * body + mirror + home * vLamp.w * uLamps * 1.7 + col * vLamp.rgb * uLamps * 0.10;
  outColor = vec4(dyAir(sum, vP), clamp(max(body, vLamp.w * uLamps) + fres, 0.0, 1.0));
  // The air is laid on for a thing that is all there: take off what shows through.
  outColor.rgb = max(outColor.rgb, 0.0);
}
`;

const DEPTH_FRAG = /* glsl */ `
precision highp float; precision highp sampler2D;
in vec2 vSt; flat in vec2 vShow; uniform sampler2D uCut; out vec4 outColor;
vec4 pack(float v) {
  if (v <= 0.0) return vec4(0.0); if (v >= 1.0) return vec4(1.0);
  float u; float a = modf(v * 16777216.0, u); float b = modf(u / 256.0, u); float g = modf(u / 256.0, u); return vec4(u / 255.0, g * 256.0 / 255.0, b * 256.0 / 255.0, a);
}
void main() {
#ifdef CUT
  if (texture(uCut, vSt).a < 0.42) discard;
#endif
  outColor = pack(gl_FragCoord.z);
}
`;

const GLOW_VERT = /* glsl */ `
precision highp float;
in vec2 position; in vec4 aLamp; in vec3 aColour;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform vec3 uCam; uniform float uLamps; uniform float uTime;
out vec2 vAt; out vec3 vC;
void main() {
  vec3 to = uCam - aLamp.xyz; float d = length(to); to /= max(d, 1e-3);
  float flame = 0.95 + 0.05 * sin(uTime * 7.3 + aLamp.x * 0.7) * sin(uTime * 4.1 + aLamp.z * 0.6);
  vAt = position; vC = aColour * uLamps * flame * exp(-d * 6.0e-4) * smoothstep(0.3, 1.2, d);
  float size = aLamp.w * 2.2; vec4 v = viewMatrix * vec4(aLamp.xyz + to * min(size * 0.35, d * 0.5), 1.0);
  // Never less than a few pixels: that is how a town is seen from out at sea.
  v.xy += position * max(size, d * 0.0038);
  gl_Position = uLamps <= 0.0 ? vec4(2.0, 2.0, 2.0, 1.0) : projectionMatrix * v;
}
`;
const GLOW_FRAG = /* glsl */ `
precision highp float;
in vec2 vAt; in vec3 vC; out vec4 outColor;
void main() {
  float d2 = dot(vAt, vAt); if (d2 > 1.0) discard;
  float s = exp(-d2 * 38.0) * 1.7 + exp(-d2 * 7.0) * 0.17 * (1.0 - d2);
  outColor = vec4(mix(vC, vec3(dot(vC, vec3(0.34, 0.5, 0.16))) * vec3(1.35, 1.12, 0.82), exp(-d2 * 30.0) * 0.6) * s, 0.0);
}
`;

// ---------------------------------------------------------------- the pieces

/** Three draws a list of pieces of one mesh in one go (it does so for its own BatchedMesh, and asks for no more than these). */
class Pieces extends THREE.Mesh<THREE.BufferGeometry, THREE.Material> {
  readonly isBatchedMesh = true;
  readonly colorTexture = null;
  readonly _colorsTexture = null;
  readonly _matricesTexture = null;
  readonly _indirectTexture = null;
  _multiDrawStarts: Int32Array;
  _multiDrawCounts: Int32Array;
  _multiDrawInstances: Int32Array | null = null;
  _multiDrawCount = 0;
  constructor(g: THREE.BufferGeometry, m: THREE.Material, most: number, instanced: boolean) {
    super(g, m);
    this._multiDrawStarts = new Int32Array(most);
    this._multiDrawCounts = new Int32Array(most);
    if (instanced) this._multiDrawInstances = new Int32Array(most);
    this.frustumCulled = false;
    this.matrixAutoUpdate = false;
  }
}

/** A part of a cell or of a loose thing, where it lies in its sheet. */
type Piece = { slot: number; look: Look; start: number; count: number; when: When; /** It is made of the corners of the close one, and has the slot of that one. */ plain: boolean; lo: V3; hi: V3 };
/** A part on its way into a sheet, with the plainer versions that are made of its corners. */
type Laid = { part: MeshPart; slot: number; also: readonly MeshPart[] };
/** Many parts as one mesh. */
type Sheet = { geometry: THREE.BufferGeometry; pieces: Piece[]; wide: number };

type Cell = {
  key: string;
  lo: V3;
  hi: V3;
  /** Its near versions have been laid out. */
  here: boolean;
  /** 0: the one for afar is shown, 1: a near one. */
  k: number;
  /** 0: of the near ones the plain one, 1: all there is. */
  j: number;
  far: number[];
  near: { slot: number; when: When }[];
  /** It has a version that only throws the shadow. */
  casts: boolean;
};
const SPAN: [from: number, until: number] = [0, 0];
/** From which to which of the pixels a part of a cell is shown, 0..1. It is one and the same pair every time: read it before you ask again. */
const shareOf = (c: Cell, far: boolean, when: When): Readonly<typeof SPAN> => {
  const j = Math.min(c.j, c.k);
  SPAN[0] = far ? c.k : when === 2 ? j : 0;
  SPAN[1] = far ? 1 : when === 0 ? j : when === 4 ? 0 : c.k;
  return SPAN;
};
/** A step on the way, and no further: what is there stays there. */
const toward = (x: number, goal: number, step: number): number => (x < goal ? Math.min(goal, x + step) : Math.max(goal, x - step));
type Of<T> = { owner: T; far: boolean; piece: Piece };
const NONE: readonly never[] = [];

const MOST_CORNERS = 60000;

/** Once the graphics card has it, our own copy goes: a phone has to hold the whole island. (A page that loses its graphics fetches everything anew.) */
function sent(a: THREE.BufferAttribute): THREE.BufferAttribute {
  a.onUpload(() => {
    a.array = a.array.slice(0, 0);
  });
  return a;
}

/** Puts parts together as sheets of at most so many corners. Give each part its slot first. */
function* laySheets(parts: readonly Laid[], out: (s: Sheet) => void): Generator<void> {
  let from = 0;
  while (from < parts.length) {
    let n = 0;
    let k = 0;
    let to = from;
    while (to < parts.length && (to === from || n + parts[to].part.place.length / 4 <= MOST_CORNERS)) {
      n += parts[to].part.place.length / 4;
      k += parts[to].part.index.length;
      for (const p of parts[to].also) k += p.index.length;
      to++;
    }
    const place = new Uint16Array(n * 4);
    const normal = new Int8Array(n * 4);
    const uv = new Int16Array(n * 2);
    const tint = new Uint8Array(n * 4);
    const layer = new Uint8Array(n * 4);
    const lamp = new Uint8Array(n * 4);
    const index = n > 65535 ? new Uint32Array(k) : new Uint16Array(k);
    const pieces: Piece[] = [];
    let v = 0;
    let i = 0;
    const lay = (p: MeshPart, slot: number, first: number): void => {
      for (let a = 0; a < p.index.length; a++) index[i + a] = p.index[a] + first;
      pieces.push({ slot, look: p.look, start: i, count: p.index.length, when: p.when, plain: p.of !== undefined && p.when === 2, lo: p.lo, hi: p.hi });
      i += p.index.length;
    };
    const first: number[] = [];
    for (let q = from; q < to; q++) {
      const { part: p, slot } = parts[q];
      const c = p.place.length / 4;
      place.set(p.place, v * 4);
      for (let a = 0; a < c; a++) place[(v + a) * 4 + 3] = slot;
      normal.set(p.normal, v * 4);
      uv.set(p.uv, v * 2);
      tint.set(p.tint, v * 4);
      layer.set(p.layer, v * 4);
      lamp.set(p.lamp, v * 4);
      lay(p, slot, v);
      first.push(v);
      v += c;
      if (c > 4000) yield;
    }
    // The plainer ones after them, each kind by itself, so that neighbours are drawn as one here too.
    for (const when of [2, 4] as const) for (let q = from; q < to; q++) for (const p of parts[q].also) if (p.when === when) lay(p, parts[q].slot, first[q - from]);
    const g = new THREE.BufferGeometry();
    g.setIndex(sent(new THREE.BufferAttribute(index, 1)));
    g.setAttribute("place", sent(new THREE.BufferAttribute(place, 4)));
    g.setAttribute("normal", sent(new THREE.BufferAttribute(normal, 4, true)));
    g.setAttribute("uv", sent(new THREE.BufferAttribute(uv, 2, true)));
    g.setAttribute("tint", sent(new THREE.BufferAttribute(tint, 4, true)));
    g.setAttribute("layer", sent(new THREE.BufferAttribute(layer, 4, true)));
    g.setAttribute("lamp", sent(new THREE.BufferAttribute(lamp, 4, true)));
    // It is never asked where it is: what is in view is decided piece by piece.
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);
    out({ geometry: g, pieces, wide: n > 65535 ? 4 : 2 });
    from = to;
    yield;
  }
}

/** Numbers the shaders look up, by row and column. */
type Table = { value: THREE.DataTexture; data: Float32Array; rows: number; /** Make room for so many rows; `keep` what is there. */ room(rows: number, keep: boolean): void };
function table(wide: number, first: number, format: THREE.PixelFormat, each: number): Table {
  const make = (rows: number, data: Float32Array<ArrayBuffer>): THREE.DataTexture => {
    const t = new THREE.DataTexture(data, wide, rows, format, THREE.FloatType);
    t.minFilter = t.magFilter = THREE.NearestFilter;
    t.generateMipmaps = false;
    t.needsUpdate = true;
    return t;
  };
  const data = new Float32Array(wide * first * each);
  const self: Table = {
    value: make(first, data),
    data,
    rows: first,
    room(rows, keep) {
      if (rows <= self.rows) return;
      const more = new Float32Array(wide * rows * each);
      if (keep) more.set(self.data);
      self.value.dispose();
      self.value = make(rows, more);
      self.data = more;
      self.rows = rows;
    },
  };
  return self;
}

/** The windows and doors of all the island as one picture. */
function pictures(c: Cards): THREE.DataTexture {
  const t = new THREE.DataTexture(new Uint8Array(c.rgba), c.wide, c.high, THREE.RGBAFormat, THREE.UnsignedByteType);
  t.colorSpace = THREE.SRGBColorSpace;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.generateMipmaps = true;
  t.anisotropy = 4;
  t.needsUpdate = true;
  handOver(t);
  return t;
}

// ---------------------------------------------------------------- the view

/** A kind of loose thing: where its puts are in the lists, how big it is and how far it is seen. */
type Kind = { name: string; /** It has a picture of its own on the wall afar. */ card: boolean; /** It lies in its wall and is mostly glass: it throws no shadow. */ flat: boolean; /** It hangs on a wall: so does its shadow. */ hung: boolean; radius: number; middle: number; near: Piece[]; far: Piece[]; nearSlots: number[]; farSlots: number[]; puts: number[]; from: number; counts: { near: number; far: number } };

/** `cut`: the picture everything cut out comes from (surfaces.ts). Without it there are no leaves and no signs. */
export function createLand(files: { far: MeshFile; lamps?: readonly Lamp[]; cut?: THREE.Texture | null }, surfaces: Surfaces | null, quality: QualityTier): LandView {
  let tier = TIERS[quality];
  const group = new THREE.Group();
  group.name = "land";
  group.userData.casts = 0;
  const stats = { triangles: 0, calls: 0, loose: 0, waiting: 0 };

  /** The numbers of the last picture stay until the next one begins: others (the plants) ask in between. */
  let counted = false;
  const count = (triangles: number, calls: number): void => {
    if (!counted) stats.triangles = stats.calls = 0;
    counted = true;
    stats.triangles += triangles;
    stats.calls += calls;
  };

  // ---------------------------------------------------------------- what the shaders share
  const slots = table(ROW * 2, 64, THREE.RGBAFormat, 4);
  let slotCount = 0;
  const newSlot = (p: MeshPart): number => {
    const s = slotCount++;
    if (s >= ROW * 64) throw new Error("dyning: more parts than the table has room for");
    slots.data.set([p.base[0], p.base[1], p.base[2], p.step, 0, 1, 0, 0], s * 8);
    slots.value.needsUpdate = true;
    return s;
  };
  const say = (slot: number, a: number, b: number, c = 0, d = 0) => {
    slots.data.set([a, b, c, d], slot * 8 + 4);
    slots.value.needsUpdate = true;
  };
  /** From which to which of the pixels a cell's part has just now, 0..1; and until where its plain version has them after it. */
  const share = (slot: number, from: number, until: number, plain: number) => {
    slots.data[slot * 8 + 4] = from;
    slots.data[slot * 8 + 5] = until;
    slots.data[slot * 8 + 6] = plain;
    slots.value.needsUpdate = true;
  };
  /** Parts of what is smaller than a hand. */
  const fines: number[] = [];
  const shared = {
    ...air,
    ...SHADE,
    ...SHADOW,
    ...WIND,
    uBedTile: SEABED_UNIFORMS.uBedTile,
    uSlots: slots as THREE.IUniform,
    uEye: { value: new THREE.Vector3() },
    uDay: { value: 0.5 },
    uLamps: { value: 0 },
    uSwash: { value: 0 },
    uFine: { value: quality === "low" ? 0 : 1 },
    /** From where to where, m, a thing in front of the camera goes away. */
    uClose: { value: new THREE.Vector2(0.28, 0.8) },
    uColour: { value: null as THREE.Texture | null },
    uRelief: { value: null as THREE.Texture | null },
    uHave: { value: 0 },
    uCut: { value: files.cut ?? null },
    uTall: { value: files.cut ? files.cut.image.height / files.cut.image.width : 1 },
    uPlain: { value: 0 },
    uRepeat: { value: Float32Array.from(SURFACES, (s) => s[1]) },
    uMean: { value: [...MEAN.map((m) => new THREE.Vector4(...m)), new THREE.Vector4(0.4, 0.4, 0.4, 0.55)] },
    uHabit: { value: [...SURFACES.map((s) => new THREE.Vector4(...HABITS[s[0]])), new THREE.Vector4(0.1, 0, 0, 0.7)] },
    uCards: { value: null as THREE.Texture | null },
  };
  const puts = table(PUTS * 3, 16, THREE.RGBAFormat, 4);
  const list = table(LIST, 8, THREE.RedFormat, 1);
  const castList = table(LIST, 8, THREE.RedFormat, 1);

  const material = (frag: string, defines: Record<string, string>, more: Partial<THREE.ShaderMaterialParameters> = {}, uniforms: Record<string, THREE.IUniform> = {}): THREE.RawShaderMaterial =>
    new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: frag, defines, uniforms: { ...shared, ...uniforms }, side: THREE.DoubleSide, ...more });
  const loose = { uPuts: puts, uList: list };
  const looseCast = { uPuts: puts, uList: castList };
  const smooth = quality !== "low";
  const edge: Record<string, string> = smooth ? { DEEP_EDGE: "" } : {};
  const glassy: Partial<THREE.ShaderMaterialParameters> = { transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquation: THREE.AddEquation };
  const push: Partial<THREE.ShaderMaterialParameters> = { polygonOffset: true, polygonOffsetFactor: 1.6, polygonOffsetUnits: 3 };
  const mats = {
    /** Cells that are all there: nothing of them is left out, so the card can skip what is hidden. */
    solid: material(SURFACE_FRAG, { SKIN: "" }),
    thin: material(SURFACE_FRAG, { SKIN: "", THIN: "" }),
    plain: material(SURFACE_FRAG, { SKIN: "" }, {}, { uPlain: { value: 1 } }),
    plainThin: material(SURFACE_FRAG, { SKIN: "", THIN: "" }, {}, { uPlain: { value: 1 } }),
    far: material(SURFACE_FRAG, { SKIN: "", FAR: "" }),
    farThin: material(SURFACE_FRAG, { SKIN: "", FAR: "", THIN: "" }),
    cut: material(CUT_FRAG, { SKIN: "", CUT: "", ...edge }, { alphaToCoverage: smooth }),
    pane: material(PANE_FRAG, { SKIN: "" }, glassy),
    things: material(SURFACE_FRAG, { SKIN: "", THIN: "", LOOSE: "" }, {}, loose),
    thingsCut: material(CUT_FRAG, { SKIN: "", CUT: "", LOOSE: "", ...edge }, { alphaToCoverage: smooth }, loose),
    thingsPane: material(PANE_FRAG, { SKIN: "", LOOSE: "" }, glassy, loose),
    deep: material(DEPTH_FRAG, {}, push),
    deepFar: material(DEPTH_FRAG, { FAR: "" }, push),
    deepCut: material(DEPTH_FRAG, { CUT: "" }, push),
    deepThings: material(DEPTH_FRAG, { LOOSE: "" }, push, looseCast),
    deepThingsCut: material(DEPTH_FRAG, { LOOSE: "", CUT: "" }, push, looseCast),
  };
  for (const m of Object.values(mats)) m.shadowSide = THREE.DoubleSide;

  /**
   * A program is made for what is drawn with it for the first time, and that would be when he walks up to the first house: a
   * fifth of a second on a phone, just then. So there is a triangle of no size in every one of these stuffs from the start; it
   * is made ready with everything else, drawn with the first pictures, and gone.
   */
  const scraps = new THREE.Group();
  scraps.name = "land scraps";
  const scrap = new THREE.BufferGeometry();
  scrap.setAttribute("place", new THREE.BufferAttribute(new Uint16Array(12), 4));
  scrap.setAttribute("normal", new THREE.BufferAttribute(new Int8Array(12), 4, true));
  scrap.setAttribute("uv", new THREE.BufferAttribute(new Int16Array(6), 2, true));
  for (const name of ["tint", "layer", "lamp"]) scrap.setAttribute(name, new THREE.BufferAttribute(new Uint8Array(12), 4, true));
  for (const [name, m] of Object.entries(mats)) {
    const mesh = new THREE.Mesh(scrap, m);
    mesh.name = `scrap ${name}`;
    mesh.frustumCulled = false;
    if (name.startsWith("deep")) {
      mesh.castShadow = true;
      mesh.customDepthMaterial = m;
    }
    scraps.add(mesh);
  }
  group.add(scraps);

  // ---------------------------------------------------------------- what is in view
  const m4 = new THREE.Matrix4();
  const view = new THREE.Frustum();
  const box = new THREE.Box3();
  const ball = new THREE.Sphere();
  let seenBy: THREE.Camera | null = null;
  let seenAt = -1;
  let frameNo = 0;
  const lookFrom = (c: THREE.Camera): void => {
    if (seenBy === c && seenAt === frameNo && castOf(c) === null) return;
    seenBy = c;
    seenAt = frameNo;
    view.setFromProjectionMatrix(m4.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse));
  };
  const inView = (p: Piece): boolean => {
    box.min.set(p.lo[0], p.lo[1], p.lo[2]);
    box.max.set(p.hi[0], p.hi[1], p.hi[2]);
    return view.intersectsBox(box);
  };
  const eye = new THREE.Vector3();
  /** How far from the eye a box begins. */
  const offBox = (lo: V3, hi: V3): number => Math.hypot(Math.max(lo[0] - eye.x, 0, eye.x - hi[0]), Math.max(lo[1] - eye.y, 0, eye.y - hi[1]), Math.max(lo[2] - eye.z, 0, eye.z - hi[2]));

  // ---------------------------------------------------------------- the cells
  const cells = new Map<string, Cell>();
  const cellOf = (key: string): Cell => {
    let c = cells.get(key);
    if (!c) cells.set(key, (c = { key, lo: [Infinity, Infinity, Infinity], hi: [-Infinity, -Infinity, -Infinity], here: false, k: 0, j: 0, far: [], near: [], casts: false }));
    return c;
  };
  const sheets: Sheet[] = [];

  function show(sheet: Sheet, owners: Map<number, { cell: Cell; far: boolean }>): void {
    sheets.push(sheet);
    for (const look of [0, 1, 2] as const) {
      const mine: Of<Cell>[] = [];
      for (const piece of sheet.pieces) {
        const o = owners.get(piece.slot);
        if (o && piece.look === look) mine.push({ owner: o.cell, far: o.far, piece });
      }
      if (!mine.length) continue;
      const afar = mine[0].far;
      // What is all there, and what is on its way in or out or right in front of the camera, by themselves; and so are the plain versions.
      for (const [plain, thin] of look === 0 ? [[false, false], [false, true], [true, false], [true, true]] : [[false, true]]) {
        const shown = mine.filter(({ piece }) => piece.plain === plain && piece.when !== 4);
        if (plain && !shown.length) continue;
        const mesh = new Pieces(sheet.geometry, look === 0 ? (afar ? (thin ? mats.farThin : mats.far) : plain ? (thin ? mats.plainThin : mats.plain) : thin ? mats.thin : mats.solid) : look === 1 ? mats.cut : mats.pane, mine.length, false);
        mesh.name = `land ${look}${afar ? " far" : ""}${plain ? " plain" : ""}${thin ? " thin" : ""}`;
        const fill = (shadow: ReturnType<typeof castOf>): void => {
          let n = 0;
          const all: readonly Of<Cell>[] = look === 1 && !shared.uCut.value ? NONE : shadow === null ? shown : mine;
          // By number, here and in what it asks: it comes round some thousands of times a frame, and `of` and `[a, b] =` would leave something to clear away each time.
          for (let i = 0; i < all.length; i++) {
            const { owner: c, far, piece } = all[i];
            if (shadow === "far") {
              if (!far) continue;
            } else if (shadow !== null) {
              // A plain one throws the shadow of all there is.
              if (far ? c.k >= 0.5 : c.k < 0.5 || (c.casts && look === 0 ? piece.when !== 4 : piece.when < 2)) continue;
            } else {
              const span = shareOf(c, far, piece.when);
              const from = span[0];
              const until = span[1];
              if (until <= from) continue;
              let part = from > 0 || until < 1;
              if (piece.when === 1) {
                const d = offBox(piece.lo, piece.hi);
                if (d > tier.fine) continue;
                part ||= d + Math.hypot(piece.hi[0] - piece.lo[0], piece.hi[1] - piece.lo[1], piece.hi[2] - piece.lo[2]) > tier.fine * 0.8;
              }
              if (look === 0) {
                const close = !far && eye.x > piece.lo[0] - 0.9 && eye.x < piece.hi[0] + 0.9 && eye.y > piece.lo[1] - 0.9 && eye.y < piece.hi[1] + 0.9 && eye.z > piece.lo[2] - 0.9 && eye.z < piece.hi[2] + 0.9;
                if ((part || close) !== thin) continue;
              }
            }
            if (!inView(piece)) continue;
            // Neighbours in the sheet are drawn as one.
            const at = piece.start * sheet.wide;
            if (n > 0 && mesh._multiDrawStarts[n - 1] + mesh._multiDrawCounts[n - 1] * sheet.wide === at) mesh._multiDrawCounts[n - 1] += piece.count;
            else {
              mesh._multiDrawStarts[n] = at;
              mesh._multiDrawCounts[n++] = piece.count;
            }
            if (shadow === null) count(piece.count / 3, 0);
          }
          mesh._multiDrawCount = n;
          if (n && shadow === null) count(0, 1);
        };
        mesh.onBeforeRender = (_r, _s, camera) => {
          lookFrom(camera);
          fill(null);
        };
        if (look !== 2 && (look === 1 || !(plain || thin))) {
          mesh.castShadow = true;
          mesh.customDepthMaterial = look === 0 ? (afar ? mats.deepFar : mats.deep) : mats.deepCut;
          mesh.onBeforeShadow = (_r, _o, _c, shadowCamera) => {
            const which = castOf(shadowCamera);
            if (which === null) mesh._multiDrawCount = 0;
            else {
              lookFrom(shadowCamera);
              fill(which);
            }
          };
        }
        mesh.renderOrder = look === 2 ? 3 : 0;
        group.add(mesh);
      }
    }
  }

  const grow = (c: Cell, p: MeshPart) => {
    for (let a = 0; a < 3; a++) {
      c.lo[a] = Math.min(c.lo[a], p.lo[a]);
      c.hi[a] = Math.max(c.hi[a], p.hi[a]);
    }
  };
  function* layCells(name: string | null, list_: readonly MeshCell[]): Generator<void> {
    const owners = new Map<number, { cell: Cell; far: boolean }>();
    const parts: Laid[] = [];
    const fresh: Cell[] = [];
    // One look after the other, and what is small by itself, so that neighbours can be drawn as one.
    for (const [look, when] of [[0, 3], [0, 0], [0, 2], [0, 4], [0, 1], [1, 3], [1, 0], [1, 1], [2, 3], [2, 0], [2, 1]] as const) {
      for (const m of list_) {
        const cell = cellOf(name === null ? m.id : `${name}/${m.id}`);
        for (const part of m.parts) {
          if (part.look !== look || part.when !== when || part.of) continue;
          const also = m.parts.filter((p) => p.of === part);
          const slot = newSlot(part);
          if (when === 1) fines.push(slot);
          say(slot, 0, name === null ? 1 : 0, 0, when === 1 ? tier.fine : 0);
          if (name === null) cell.far.push(slot);
          else cell.near.push({ slot, when });
          cell.casts ||= when === 4 || also.some((p) => p.when === 4);
          grow(cell, part);
          owners.set(slot, { cell, far: name === null });
          parts.push({ part, slot, also });
        }
        if (name !== null && !fresh.includes(cell)) fresh.push(cell);
      }
    }
    yield* laySheets(parts, (s) => show(s, owners));
    for (const c of fresh) c.here = true;
  }

  // ---------------------------------------------------------------- the loose things
  const kinds = new Map<string, Kind>();
  let putCount = 0;
  /** Those that have come before the things they are, and the cell each stands in. */
  let unplaced: { put: Put; cell: Cell }[] = [];
  /** What hangs on walls and is a picture from afar: it is there as long as its wall is the close one, however far off. */
  const carded = new Set(files.far.cards?.names ?? []);
  const cellBy: Cell[] = [];
  /** x, y, z and radius of each. */
  let where = new Float32Array(0);

  function* layKinds(file: MeshFile): Generator<void> {
    const parts: Laid[] = [];
    const owners = new Map<number, { kind: Kind; far: boolean }>();
    for (const c of file.cells) {
      let k = kinds.get(c.id);
      if (!k) kinds.set(c.id, (k = { name: c.id, card: carded.has(c.id), flat: c.id.startsWith("window_"), hung: /^(door|shutters|lamp_wall)/.test(c.id), radius: 0, middle: 0, near: [], far: [], nearSlots: [], farSlots: [], puts: [], from: 0, counts: { near: 0, far: 0 } }));
      let low = Infinity;
      let high = -Infinity;
      for (const part of c.parts) {
        const slot = newSlot(part);
        owners.set(slot, { kind: k, far: c.far });
        (c.far ? k.farSlots : k.nearSlots).push(slot);
        parts.push({ part, slot, also: [] });
        low = Math.min(low, part.lo[1]);
        high = Math.max(high, part.hi[1]);
        k.radius = Math.max(k.radius, Math.hypot(Math.max(-part.lo[0], part.hi[0]), Math.max(-part.lo[2], part.hi[2]), (part.hi[1] - part.lo[1]) / 2));
      }
      if (!c.far) k.middle = (low + high) / 2;
    }
    parts.sort((a, b) => a.part.look - b.part.look);
    yield* laySheets(parts, (sheet) => {
      sheets.push(sheet);
      for (const look of [0, 1, 2] as const) {
        const mine: Of<Kind>[] = [];
        for (const piece of sheet.pieces) {
          const o = owners.get(piece.slot);
          if (o && piece.look === look) mine.push({ owner: o.kind, far: o.far, piece });
        }
        if (!mine.length) continue;
        const mesh = new Pieces(sheet.geometry, look === 0 ? mats.things : look === 1 ? mats.thingsCut : mats.thingsPane, mine.length, true);
        mesh.name = `things ${look}`;
        const fill = (shadow: boolean): void => {
          let n = 0;
          const all: readonly Of<Kind>[] = look === 1 && !shared.uCut.value ? NONE : mine;
          for (let i = 0; i < all.length; i++) {
            const { owner: k, far, piece } = all[i];
            const many = far ? k.counts.far : k.counts.near;
            if (!many) continue;
            mesh._multiDrawStarts[n] = piece.start * sheet.wide;
            mesh._multiDrawCounts[n] = piece.count;
            mesh._multiDrawInstances![n++] = many;
            if (!shadow) count(piece.count / 3 * many, 0);
          }
          mesh._multiDrawCount = n;
          if (n && !shadow) count(0, 1);
        };
        mesh.onBeforeRender = (_r, _s, camera) => {
          pick(camera, false);
          fill(false);
        };
        if (look !== 2) {
          mesh.castShadow = true;
          mesh.customDepthMaterial = look === 0 ? mats.deepThings : mats.deepThingsCut;
          mesh.onBeforeShadow = (_r, _o, _c, shadowCamera) => {
            const which = castOf(shadowCamera);
            if (which !== "wide") {
              mesh._multiDrawCount = 0;
              return;
            }
            pick(shadowCamera, true);
            fill(true);
          };
        }
        mesh.renderOrder = look === 2 ? 3 : 0;
        group.add(mesh);
      }
    });
  }

  let pickedBy: THREE.Camera | null = null;
  let pickedAt = -1;
  /** Which of them are to be drawn for this camera: their numbers go in the list, kind by kind, the near ones and then the plain ones. */
  function pick(c: THREE.Camera, shadow: boolean): void {
    if (pickedBy === c && pickedAt === frameNo) return;
    pickedBy = c;
    pickedAt = frameNo;
    lookFrom(c);
    const to = shadow ? castList : list;
    const { data } = to;
    let all = 0;
    for (const k of kinds.values()) {
      const reach = reachOf(k);
      const near = Math.min(tier.thing + k.radius * 5, reach);
      k.counts.near = k.counts.far = 0;
      if (shadow && k.flat) continue;
      let a = k.from;
      let b = k.from + k.puts.length;
      for (const i of k.puts) {
        if (k.card && cellBy[i].far.length && cellBy[i].k <= 0) continue;
        const x = where[i * 4];
        const y = where[i * 4 + 1];
        const z = where[i * 4 + 2];
        const d2 = (x - eye.x) ** 2 + (y - eye.y) ** 2 + (z - eye.z) ** 2;
        if (d2 > reach * reach) continue;
        ball.center.set(x, y, z);
        ball.radius = where[i * 4 + 3];
        if (!view.intersectsSphere(ball)) continue;
        const d = Math.sqrt(d2);
        // Nobody misses the shadow of a chair across the square, or of a shutter on its own wall.
        if (shadow && (ball.radius < 0.3 || d > (k.hung ? 12 : 16 + 28 * (ball.radius - 0.25)))) continue;
        // The shader looks from the foot, this from the middle: a little more than it needs.
        if (!shadow && d < near + 1.5) data[a++] = i;
        if (shadow || d > near - 3) data[b++] = i;
      }
      k.counts.near = a - k.from;
      k.counts.far = b - k.from - k.puts.length;
      all += k.counts.near + k.counts.far;
    }
    to.value.needsUpdate = true;
    if (!shadow) stats.loose = all;
  }
  const reachOf = (k: Kind): number => k.card ? tier.near + 75 : Math.min(tier.most, tier.least + tier.each * Math.max(0, k.radius - 0.25));

  /** Kinds and their places in the lists, after more of them have come or the reach has changed. */
  function sortKinds(): void {
    let from = 0;
    for (const k of kinds.values()) {
      k.from = from;
      from += k.puts.length * 2;
      const reach = reachOf(k);
      const near = Math.min(tier.thing + k.radius * 5, reach);
      for (const s of k.nearSlots) say(s, k.from, 1, near, reach);
      for (const s of k.farSlots) say(s, k.from + k.puts.length, 0, near, reach);
    }
    for (const l of [list, castList]) l.room(Math.ceil(from / LIST), false);
    pickedBy = null;
  }

  function putUp(): void {
    if (!kinds.size || !unplaced.length) return;
    const more = unplaced.filter((p) => kinds.has(p.put.name));
    unplaced = [];
    if (!more.length) return;
    const n = putCount + more.length;
    puts.room(Math.ceil(n / PUTS), true);
    const grown = new Float32Array(n * 4);
    grown.set(where);
    where = grown;
    for (const { put: p, cell } of more) {
      const k = kinds.get(p.name)!;
      const i = putCount++;
      cellBy[i] = cell;
      const t = p.tint ?? [1, 1, 1];
      puts.data.set([p.p[0], p.p[1], p.p[2], p.yaw, t[0], t[1], t[2], p.scale, p.lamp[0], p.lamp[1], p.lamp[2], Math.min(p.sky, 0.999) + ownOfPut(p.p[0], p.p[2])], i * 12);
      where.set([p.p[0], p.p[1] + k.middle * p.scale, p.p[2], k.radius * p.scale], i * 4);
      k.puts.push(i);
    }
    puts.value.needsUpdate = true;
    sortKinds();
    group.userData.casts++;
  }

  // ---------------------------------------------------------------- the glow round the lamps
  let lamps: LampLight = lampLight([]);
  const glowMat = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: GLOW_VERT,
    fragmentShader: GLOW_FRAG,
    uniforms: { ...air, uLamps: shared.uLamps },
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
    blendEquation: THREE.AddEquation,
  });
  let glow: THREE.Mesh<THREE.InstancedBufferGeometry> | null = null;
  function setLamps(l: readonly Lamp[]): void {
    lamps = lampLight(l);
    if (glow) {
      group.remove(glow);
      glow.geometry.dispose();
      glow = null;
    }
    if (!l.length) return;
    const g = new THREE.InstancedBufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 1, -1, 1, 1, -1, 1]), 2));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.setAttribute("aLamp", new THREE.InstancedBufferAttribute(Float32Array.from(l.flatMap((q) => [...q.p, q.size])), 4));
    g.setAttribute("aColour", new THREE.InstancedBufferAttribute(Float32Array.from(l.flatMap((q) => [...q.colour])), 3));
    g.instanceCount = l.length;
    g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e5);
    glow = new THREE.Mesh(g, glowMat);
    glow.frustumCulled = false;
    glow.renderOrder = 6;
    glow.name = "land glow";
    group.add(glow);
  }

  // ---------------------------------------------------------------- first of all
  const waiting: Generator<void>[] = [];
  const first = layCells(null, files.far.cells);
  while (!first.next().done);
  setLamps(files.lamps ?? []);
  if (files.far.cards) shared.uCards.value = pictures(files.far.cards);
  function setSurfaces(s: Surfaces | null): void {
    shared.uColour.value = s?.colour ?? null;
    shared.uRelief.value = s?.relief ?? null;
    if (!s) shared.uHave.value = 0;
  }
  setSurfaces(surfaces);
  if (surfaces) shared.uHave.value = 1;

  let fade = 1;
  /** Nobody is looking: no turns, and more of the frame for laying out. */
  let hurry = false;
  /** Districts that are laid out. */
  const laid = new Set<string>();
  return {
    group,
    stats,
    cut() {
      hurry = true;
    },
    ready(at) {
      let all = kinds.size > 0 && !unplaced.length;
      for (const c of cells.values()) {
        if (!all) break;
        const d = Math.hypot(Math.max(c.lo[0] - at[0], 0, at[0] - c.hi[0]), Math.max(c.lo[1] - at[1], 0, at[1] - c.hi[1]), Math.max(c.lo[2] - at[2], 0, at[2] - c.hi[2]));
        if (d < Math.min(40, tier.near - 14)) all = laid.has(c.key.slice(0, c.key.indexOf("/"))) && (!c.near.length || c.k === 1);
      }
      if (!all) hurry = true;
      return all;
    },
    near(name, file) {
      waiting.push(
        (function* () {
          yield* layCells(name, file.cells);
          for (const put of file.puts) unplaced.push({ put, cell: cellOf(`${name}/${Math.floor(put.p[0] / CELL)}_${Math.floor(put.p[2] / CELL)}`) });
          putUp();
          laid.add(name);
          group.userData.casts++;
        })(),
      );
    },
    things(file) {
      waiting.push(
        (function* () {
          yield* layKinds(file);
          putUp();
        })(),
      );
    },
    setSurfaces(s) {
      setSurfaces(s);
      fade = s ? 0 : 1;
    },
    setLamps,
    update(at, light, dt) {
      if (++frameNo === 4) {
        group.remove(scraps);
        scrap.dispose();
      }
      counted = false;
      eye.set(at[0], at[1], at[2]);
      shared.uEye.value.copy(eye);
      shared.uDay.value = light.day;
      shared.uLamps.value = LAMPS_ON.uLampsOn.value = ramp(0.12, -0.03, light.sunDir[1]);
      shared.uSwash.value = 0.13 * (0.5 + 0.5 * Math.sin(air.uTime.value * 0.5));
      if (shared.uColour.value && shared.uHave.value < 1) {
        fade = Math.min(1, fade + dt * 1.6);
        shared.uHave.value = fade;
      }
      const t0 = performance.now();
      while (waiting.length && performance.now() - t0 < (hurry ? 14 : 2.5)) if (waiting[0].next().done) waiting.shift();
      stats.waiting = waiting.length;
      for (const c of cells.values()) {
        const d = offBox(c.lo, c.hi);
        // A margin, or one who paces up and down on the line would have it blink.
        const want = c.here && c.near.length && d < tier.near + (c.k > 0.5 ? 6 : 0) ? 1 : 0;
        const wish = want && d < tier.close + (c.j > 0.5 ? 4 : 0) ? 1 : 0;
        if (c.k === want && c.j === wish) continue;
        const was = c.k >= 0.5;
        const step = hurry ? 1 : dt * 2.4;
        c.k = toward(c.k, want, step);
        c.j = toward(c.j, wish, step);
        for (const { slot, when } of c.near) share(slot, ...shareOf(c, false, when), c.k);
        for (const slot of c.far) share(slot, c.k, 1, 0);
        if (c.k >= 0.5 !== was) group.userData.casts++;
      }
      hurry = false;
    },
    lampAt(p, out) {
      const on = shared.uLamps.value;
      if (on > 0) lamps.at(p, out);
      for (let i = 0; i < 3; i++) out[i] = on > 0 ? out[i] * on : 0;
      return out;
    },
    lampsNear: (p, set) => lamps.near(p, set),
    lampsBehind: (solid) => lamps.behind(solid),
    lampsLet: (out) => lamps.lets(out),
    setQuality(q) {
      tier = TIERS[q];
      shared.uFine.value = q === "low" ? 0 : 1;
      for (const s of fines) slots.data[s * 8 + 7] = tier.fine;
      slots.value.needsUpdate = true;
      sortKinds();
    },
    dispose() {
      for (const s of sheets) s.geometry.dispose();
      for (const m of Object.values(mats)) m.dispose();
      glowMat.dispose();
      shared.uCards.value?.dispose();
      glow?.geometry.dispose();
      slots.value.dispose();
      puts.value.dispose();
      list.value.dispose();
      castList.value.dispose();
      waiting.length = 0;
      group.clear();
    },
  };
}
