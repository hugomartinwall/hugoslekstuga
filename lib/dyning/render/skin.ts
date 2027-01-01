/**
 * What he is made of, and what he has on.
 *
 * public/dyning/man.v1.glb is him, his hair and what he has on the first
 * time; wear.v1.glb is every other haircut and piece of clothing, and comes
 * when play has begun. All of it is on one skeleton
 * (scripts/dyning/blender/man.py). `createWardrobe` gives them their
 * materials and dresses him:
 *
 *   const kit = createWardrobe(gltf);          // once; the stage then calls `dress` on every material, as on all others
 *   kit.wear(look);                            // shows what he wears and hides what lies under it
 *   kit.more(gltf);                            // wear.v1.glb: hangs beside the body, dressed as he was last told. Gives the new
 *                                              // meshes: `dress` their materials too. Until then his first clothes stand in
 *   kit.update(wet, dt, land);                 // once a frame: 0 dry, 1 just out of the sea; and 1 when he has land round him, 0 the sea
 *   kit.lift                                   // how thick a sole he stands on, m
 *   kit.mood(joy, strain);                     // 0..1 each: the corners of the mouth and the brows
 *
 * No two meshes share a material, so whoever walks over the meshes may dress
 * each one's without looking for doubles. The people of the island
 * (people.v1.glb) are of one piece each, and so is what they are made of:
 *
 *   const own = livingMaterial(m, kindOf(m));  // once for each of the file's materials ("folk"), before `dress`
 *   own.uTint.value.set(...);                  // other colours on the same clothes: for that a copy of the model needs a clone of the material
 *
 * How the light falls on them: skin lets it creep past the edge of a shadow
 * and turns it red on the way, ears and fingers glow when the sun is behind
 * them, hair shines along the strand and burns at the fringe, cloth hardly
 * shines at all, and what is wet is darker and mirrors the sky.
 */
import * as THREE from "three";
import type { Look } from "../types";

export type Wardrobe = {
  /** Everything he could have on, himself first. Those he does not wear are invisible. */
  readonly meshes: readonly THREE.SkinnedMesh[];
  readonly skeleton: THREE.Skeleton;
  /** The sole under his feet now, m. */
  readonly lift: number;
  wear(look: Look): void;
  /** The rest of the wardrobe has come. `fine`: his skin at twice the fineness too, 16 MB more for the graphics card. Gives what is new. */
  more(gltf: { scene: THREE.Object3D }, fine?: boolean): readonly THREE.SkinnedMesh[];
  update(wet: number, dt: number, land?: number): void;
  mood(joy: number, strain: number): void;
  dispose(): void;
};

export type LivingKind = "skin" | "hair" | "cloth" | "folk";
/** What a material of ours can be told while it is on. uTint: what the clothes of an islander are multiplied by. uLand: 1 with land round him, 0 the sea. */
export type Living = { uWet: { value: number }; uTint: { value: THREE.Color }; uLand: { value: number } };

/** In the files' custom data: what the script knows and the picture does not show. */
type Extras = { kind?: LivingKind; weave?: number[]; cover?: string[]; press?: number; sole?: number; part?: keyof Look };

// ------------------------------------------------------------ the shaders --

const TOOLS = /* glsl */ `
uniform float uWet;
#ifdef DY_FOLK
uniform vec3 uTint;
#endif
float dyHash(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float dyNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3.0 - 2.0 * f);
  return mix(mix(dyHash(i), dyHash(i + vec2(1.0, 0.0)), f.x), mix(dyHash(i + vec2(0.0, 1.0)), dyHash(i + vec2(1.0, 1.0)), f.x), f.y);
}
// A drop somewhere in each cell: which way it leans (xy), and whether one is here (z).
vec3 dyBead(vec2 p, float many) {
  vec2 i = floor(p);
  float r = dyHash(i + 7.3);
  if (r > many * 0.62) return vec3(0.0);
  vec2 d = fract(p) - 0.5 - 0.4 * (vec2(dyHash(i), dyHash(i + 3.1)) - 0.5);
  d /= 0.14 + 0.22 * dyHash(i + 11.9);
  float l = dot(d, d);
  return l < 1.0 ? vec3(d, 1.0 - l * l) : vec3(0.0);
}
// The net of light that ripples overhead draw on whatever is under them: 1 on the mean.
float dyRipples(vec3 w, vec3 to, float t) {
  vec2 q = (w.xz - to.xz / max(to.y, 0.3) * w.y) * 2.3;
  q += 0.6 * vec2(sin(q.y * 1.3 + t * 1.3), cos(q.x * 1.1 - t * 1.1));
  q += 0.3 * vec2(cos(q.y * 2.6 - t * 1.7), sin(q.x * 2.3 + t * 1.5));
  float a = 1.0 - abs(sin(q.x) * cos(q.y * 0.9));
  return 0.55 + 1.7 * a * a * a;
}
#ifdef DY_AIR
uniform float uLand;
// The sum of the sky (light.ts) has the sea under it. That is right for a man on a wave; ashore it is the sand and the walls
// that send the sun back, warm, and every wall has that from land.ts (dyBack). With the sea still under him he stood in the
// shade beside them as blue as a ghost. And what keeps the sun from him there keeps some of the sky from him as well.
float dyAbove(float past) { return mix(1.0, mix(0.62, 1.0, past), uLand * (1.0 - uNight)); }
vec3 dyGround(vec3 n, float above) {
  float ashore = uLand;
  #ifdef DY_FOLK
  // Nobody tells an islander when he goes for a swim.
  ashore *= smoothstep(0.3, 1.2, vDyWorld.y);
  #endif
  return ashore * uSun * (max(uSunDir.y, 0.0) * 0.80 + 0.09) * vec3(0.360, 0.290, 0.200) * (0.62 - 0.38 * n.y) * (0.25 + 0.75 * above);
}
#endif
`;

/**
 * How open each point lies is kept apart from its colour: it dims the light
 * of the sky, and that of the sun hardly. An islander is of one piece: what
 * each point of him is stands beside it, 1 skin, a half hair, 0 cloth.
 */
const OPEN = /* glsl */ `
vec3 dyOpen = vec3(1.0);
#if defined( USE_COLOR_ALPHA )
dyOpen = vColor.rgb;
#elif defined( USE_COLOR )
dyOpen = vColor;
#endif
#if defined( DY_FOLK ) && defined( USE_COLOR_ALPHA )
float dyFlesh = smoothstep(0.70, 0.90, vColor.a);
float dyWool = 1.0 - smoothstep(0.15, 0.30, abs(vColor.a - 0.5));
dyOpen = mix(dyOpen, saturate(dyOpen * 1.5), dyWool);
diffuseColor.rgb *= mix(vec3(1.0), vColor.rgb * 1.5, dyWool);
diffuseColor.rgb *= mix(uTint, vec3(1.0), max(dyFlesh, dyWool));
#else
const float dyFlesh = 1.0;
const float dyWool = 0.0;
#endif
`;

/**
 * After the loops over the lamps `directLight` still holds the sun as the shadow map lets it through here. `all`: ask everywhere
 * how much of it comes past the houses, and not only where that is not known already.
 */
const sunlight = (all: boolean): string => /* glsl */ `
  vec3 L = directionalLights[0].direction;
  vec3 sun = directionalLights[0].color * RECIPROCAL_PI;
  float open = saturate(dot(directLight.color, vec3(1.0)) / max(dot(directionalLights[0].color, vec3(1.0)), 1e-4));
  float into = saturate(-dot(geometryViewDir, L));
  // The houses and the trees are in it only on the side that faces the sun (shade.ts, receives). What reaches round the edge
  // and through him has to have come past them as well, or in the shade of a wall he is lit along his limbs by a sun he does not see.
  float facing = smoothstep(-0.08, 0.2, dot(nonPerturbedNormal, L));
  float past = 1.0;
  #ifdef DY_CAST
  past = ${all ? "dyCastStill(vDyWorld + uSunDir * 0.08, uSunDir)" : "facing < 1.0 ? dyCastStill(vDyWorld + uSunDir * 0.08, uSunDir) : open"};
  #endif
`;

/** After `sunlight`: whether the houses and the trees let the sun past to him here, whatever he himself keeps from it. */
const PAST = /* glsl */ `
  dyPast = past;
  #ifdef DY_CAST
  // Turned to the sun, only his own shade and the others' together are known yet: ask for theirs alone.
  if (facing >= 1.0 && past < 0.99) dyPast = dyCastStill(vDyWorld + uSunDir * 0.08, uSunDir);
  #else
  dyPast = 1.0;
  #endif
`;

const SKIN: Readonly<Record<string, string>> = {
  roughnessmap_pars_fragment: `#include <roughnessmap_pars_fragment>\n${TOOLS}`,
  color_fragment: OPEN,
  // The red of this picture says what a place is (0 skin, a half the mouth, 1 an eye), the blue how thin it is.
  roughnessmap_fragment: /* glsl */ `
#include <roughnessmap_fragment>
#ifdef USE_ROUGHNESSMAP
float dyWhat = texelRoughness.r;
float dyThin = texelRoughness.b;
#else
float dyWhat = 0.0;
float dyThin = 0.0;
#endif
float dyEye = smoothstep(0.70, 0.90, dyWhat);
float dySkin = (1.0 - smoothstep(0.20, 0.42, dyWhat)) * dyFlesh;
#ifdef USE_MAP
float dyPatch = 0.6 * dyNoise(vMapUv * 34.0) + 0.4 * dyNoise(vMapUv * 90.0);
#else
float dyPatch = 0.5;
#endif
float dyWet = smoothstep(dyPatch - 0.22, dyPatch + 0.22, uWet * 1.44 - 0.22) * dySkin;
diffuseColor.rgb *= mix(vec3(1.0), vec3(0.80, 0.73, 0.69), dyWet);
roughnessFactor = mix(roughnessFactor, 0.26, dyWet * 0.85);
// An eye lies in the shade of its lids and lashes. As light as its picture is, it shone out of his face; and a little greyer.
diffuseColor.rgb = mix(diffuseColor.rgb, mix(diffuseColor.rgb, vec3(dot(diffuseColor.rgb, vec3(0.2126, 0.7152, 0.0722))), 0.4) * vec3(0.62, 0.58, 0.55), dyEye);
`,
  normal_fragment_maps: /* glsl */ `
#include <normal_fragment_maps>
#if defined( USE_NORMALMAP_TANGENTSPACE ) && defined( USE_MAP )
if (dyWet > 0.02) {
  // Drops stand on him while he is wet. Smaller than a pixel they would only glitter: there they are left out.
  vec2 q = vMapUv * 300.0;
  float near = 1.0 - smoothstep(0.35, 0.9, max(fwidth(q.x), fwidth(q.y)));
  vec3 b = dyBead(q, dyWet) + dyBead(q * 0.47 + 17.0, dyWet * 0.7);
  normal = normalize(normal + (tbn[0] * b.x + tbn[1] * b.y) * 0.55 * near);
  roughnessFactor = mix(roughnessFactor, 0.10, saturate(b.z) * near);
}
#endif
`,
  lights_fragment_end: /* glsl */ `
#include <lights_fragment_end>
float dyEdge = 1.0 - saturate(dot(geometryNormal, geometryViewDir));
float dyPast = 1.0;
#if NUM_DIR_LIGHTS > 0
{
  ${sunlight(false)}${PAST}  float nl = dot(geometryNormal, L);
  float round_ = dot(nonPerturbedNormal, L);
  // Turned away from the sun every surface lies in its own shadow: that one does not count.
  float seep = mix(0.42 * past, open, facing);
  // Red travels furthest under the skin: it sees the shape and not the pores, and gets furthest round the edge.
  vec3 n3 = mix(vec3(nl), vec3(round_), vec3(0.80, 0.50, 0.35));
  vec3 wrap = vec3(0.26, 0.13, 0.10);
  vec3 creep = max((n3 + wrap) / (1.0 + wrap), 0.0) * seep - max(nl, 0.0) * open;
  // The rim of a shadow is lit from inside by what goes in beside it.
  float rim = 4.0 * open * (1.0 - open) * max(round_, 0.0);
  creep += vec3(0.085, 0.010, 0.0) * rim;
  vec3 through = vec3(1.0, 0.27, 0.12) * dyThin * (0.55 * saturate(0.25 - round_) + 0.9 * into * into);
  through += vec3(1.0, 0.40, 0.20) * 0.22 * into * into * into * dyEdge * dyEdge * dyEdge;
  through *= past;
  reflectedLight.directDiffuse += material.diffuseColor * sun * dySkin * (creep + through);
  #ifdef DY_FOLK
  {
    // Cloth lets a little of the sun through, hair more: neither ends as sharply as a wall does.
    float loose = max((nl + 0.3) / 1.3, 0.0) - max(nl, 0.0);
    reflectedLight.directDiffuse += material.diffuseColor * sun * past * ((1.0 - dyFlesh) * 0.14 * max(-nl, 0.0) + dyWool * (loose * open + 0.35 * into * into * dyEdge * dyEdge));
  }
  #endif
  // Deep between the lips and the teeth the sun does not get in.
  reflectedLight.directDiffuse *= mix(vec3(1.0), dyOpen, mix(0.85, 0.30, dySkin));
  reflectedLight.directSpecular *= mix(1.0, dyOpen.g, 0.6);
}
#endif
#ifdef DY_AIR
{
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 r = reflect(normalize(vDyWorld - uCam), n);
  // The light of the whole sky, from where it comes, and not only from above and below. A part of it comes back out of the skin red;
  // what the ground sends him is red enough as it is.
  float above = dyAbove(dyPast);
  // What the lamps give is in that sum as well and is not the sky's: of theirs nothing is taken away.
  vec3 all = (reflectedLight.indirectDiffuse + 0.65 * material.diffuseColor * (dySky(n, 1.0) - dyDome(n))) * above * mix(vec3(1.0), vec3(1.10, 0.98, 0.95), dySkin);
  reflectedLight.indirectDiffuse = (all + material.diffuseColor * dyGround(n, above)) * dyOpen * mix(1.0, 0.62, dyEye);
  float shut = saturate(dyOpen.g * 1.4 - 0.4);
  float film = (0.028 + 0.42 * pow(dyEdge, 5.0)) * mix(0.60, 1.25, dyWet) * (r.y < 0.0 ? 0.55 : 1.0);
  film = mix(film, 0.045 + 0.5 * pow(dyEdge, 5.0), dyEye);
  film *= mix(0.35, 1.0, max(dyFlesh, dyEye));
  float dull = mix(mix(0.55, 0.16, dyWet), 0.02, dyEye);
  reflectedLight.indirectSpecular += dySky(r, dull) * film * shut * above * (1.0 - uUnder);
  reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
}
#else
reflectedLight.indirectDiffuse *= dyOpen;
#endif
`,
};

const HAIR: Readonly<Record<string, string>> = {
  roughnessmap_pars_fragment: `#include <roughnessmap_pars_fragment>\n${TOOLS}`,
  // Far off a strand is thinner than a pixel and the small pictures let more and more of it through: without this he would go bald with distance.
  map_fragment: /* glsl */ `
#ifdef USE_MAP
vec4 dyTexel = texture2D(map, vMapUv);
{
  vec2 size = vec2(textureSize(map, 0));
  vec2 a = dFdx(vMapUv) * size, b = dFdy(vMapUv) * size;
  dyTexel.a = saturate(dyTexel.a * (1.0 + 0.30 * max(0.0, 0.5 * log2(max(dot(a, a), dot(b, b))))));
}
diffuseColor *= dyTexel;
#endif
`,
  // Two thirds is his colour as it is: roots are darker, what the sun has bleached is lighter.
  color_fragment: /* glsl */ `
#if defined( USE_COLOR_ALPHA )
diffuseColor.rgb *= vColor.rgb * 1.5;
float dyShut = vColor.g * 1.5;
#elif defined( USE_COLOR )
diffuseColor.rgb *= vColor * 1.5;
float dyShut = vColor.g * 1.5;
#else
float dyShut = 1.0;
#endif
diffuseColor.rgb *= mix(vec3(1.0), vec3(0.50, 0.44, 0.40), uWet);
`,
  // Both sides of a lock are lit as the head is round, not as the ribbon happens to lie.
  normal_fragment_begin: /* glsl */ `
#include <normal_fragment_begin>
normal = normalize(vNormal);
nonPerturbedNormal = normal;
`,
  lights_physical_fragment: /* glsl */ `
#include <lights_physical_fragment>
material.specularColor = vec3(0.0);
material.specularF90 = 0.0;
`,
  lights_fragment_end: /* glsl */ `
#include <lights_fragment_end>
{
  float edge = 1.0 - saturate(dot(geometryNormal, geometryViewDir));
  // Along the strand, from the root to the tip: down the picture.
  vec3 T = vec3(0.0, -1.0, 0.0);
  #ifdef USE_MAP
  {
    vec3 a = dFdx(-vViewPosition), b = dFdy(-vViewPosition);
    vec2 s = dFdx(vMapUv), t = dFdy(vMapUv);
    vec3 way = (b * s.x - a * t.x) * (s.x * t.y - t.x * s.y < 0.0 ? -1.0 : 1.0);
    float l = length(way);
    if (l > 1e-9) T = way / l;
    T = normalize(T - geometryNormal * dot(T, geometryNormal) * 0.5);
  }
  float strand = dyTexel.g - 0.55;
  #else
  float strand = 0.0;
  #endif
  float dyPast = 1.0;
  #if NUM_DIR_LIGHTS > 0
  {
    ${sunlight(true)}
    dyPast = past;
    float nl = dot(geometryNormal, L);
    float tl = dot(T, L);
    float round_ = saturate((nl + 0.32) / 1.32);
    // A lock of hair is no wall: some light always gets through it.
    float lit = mix(0.22, 1.0, open) * past;
    float wool = round_ * (0.42 + 0.58 * sqrt(max(0.0, 1.0 - tl * tl)));
    reflectedLight.directDiffuse = material.diffuseColor * vec3(1.10, 1.02, 0.94) * sun * (wool * lit + into * into * (0.14 + 1.5 * edge * edge * edge) * mix(0.4, 1.0, open) * past);
    vec3 H = normalize(L + geometryViewDir);
    // Every strand throws its light back from a place of its own.
    float h1 = dot(normalize(T + geometryNormal * (0.06 + 0.75 * strand)), H);
    float h2 = dot(normalize(T - geometryNormal * (0.16 - 0.60 * strand)), H);
    float s1 = pow(max(0.0, 1.0 - h1 * h1), mix(42.0, 120.0, uWet));
    float s2 = pow(max(0.0, 1.0 - h2 * h2), 11.0);
    vec3 tint = sqrt(max(material.diffuseColor, 0.0));
    vec3 gloss = mix(tint, vec3(1.0, 0.95, 0.88), 0.35) * s1 * mix(0.050, 0.30, uWet) + tint * s2 * 0.085;
    reflectedLight.directSpecular = sun * gloss * smoothstep(-0.25, 0.35, nl) * open * past * saturate(dyShut * 1.2) * (0.25 + 1.5 * saturate(strand + 0.35));
  }
  #endif
  #ifdef DY_AIR
  {
    vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
    vec3 v = normalize(vDyWorld - uCam);
    // What the sky sends into a head of hair comes out again warmer: it has been through many strands.
    float above = dyAbove(dyPast);
    reflectedLight.indirectDiffuse = (reflectedLight.indirectDiffuse + 0.65 * material.diffuseColor * (dySky(n, 1.0) - dyDome(n))) * vec3(1.34, 1.16, 1.00) * above + material.diffuseColor * dyGround(n, above) * 0.8;
    vec3 r = reflect(v, normalize(n + 0.25 * inverseTransformDirection(T, viewMatrix)));
    reflectedLight.indirectSpecular += dySky(r, mix(0.6, 0.25, uWet)) * mix(sqrt(max(material.diffuseColor, 0.0)), vec3(1.0), 0.25) * (0.012 + 0.07 * pow(edge, 4.0)) * mix(1.0, 2.6, uWet) * saturate(dyShut) * (1.0 - uUnder);
    reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
  }
  #endif
}
`,
};

const CLOTH: Readonly<Record<string, string>> = {
  roughnessmap_pars_fragment: `#include <roughnessmap_pars_fragment>\n${TOOLS}\nuniform vec3 uWeave;`,
  color_fragment: OPEN,
  // Red here: 0 cloth, a half rubber, leather or straw, 1 glass and metal.
  roughnessmap_fragment: /* glsl */ `
#include <roughnessmap_fragment>
#ifdef USE_ROUGHNESSMAP
float dyWhat = texelRoughness.r;
#else
float dyWhat = 0.0;
#endif
float dyGlass = smoothstep(0.72, 0.92, dyWhat);
float dyCloth = 1.0 - smoothstep(0.15, 0.40, dyWhat);
#ifdef USE_MAP
float dyPatch = 0.65 * dyNoise(vMapUv * 7.0) + 0.35 * dyNoise(vMapUv * 26.0);
#else
float dyPatch = 0.5;
#endif
float dyWet = smoothstep(dyPatch - 0.18, dyPatch + 0.18, uWet * 1.36 - 0.18) * (1.0 - dyGlass);
diffuseColor.rgb *= mix(vec3(1.0), mix(vec3(0.86), vec3(0.52, 0.54, 0.58), dyCloth), dyWet);
roughnessFactor = mix(roughnessFactor, mix(0.28, 0.48, dyCloth), dyWet * 0.9);
`,
  normal_fragment_maps: /* glsl */ `
#include <normal_fragment_maps>
#if defined( USE_NORMALMAP_TANGENTSPACE ) && defined( USE_MAP )
if (uWeave.z > 0.0) {
  // The threads themselves, over one and under the next, as long as they are wider than a pixel.
  vec2 w = vMapUv * uWeave.xy;
  float near = (1.0 - smoothstep(0.25, 0.75, max(fwidth(w.x), fwidth(w.y)))) * dyCloth;
  if (near > 0.0) {
    vec2 f = fract(w) - 0.5;
    vec2 g = mod(floor(w.x) + floor(w.y), 2.0) > 0.5 ? vec2(f.x * 2.0, f.y * 0.7) : vec2(f.x * 0.7, f.y * 2.0);
    normal = normalize(normal + (tbn[0] * g.x + tbn[1] * g.y) * uWeave.z * near);
    diffuseColor.rgb *= 1.0 - near * uWeave.z * 0.7 * dot(f, f);
  }
}
#endif
`,
  lights_physical_fragment: /* glsl */ `
#include <lights_physical_fragment>
material.specularColor *= mix(1.0, mix(0.45, 0.9, dyWet), dyCloth);
material.specularF90 *= mix(1.0, mix(0.30, 0.8, dyWet), dyCloth);
`,
  lights_fragment_end: /* glsl */ `
#include <lights_fragment_end>
{
  float edge = 1.0 - saturate(dot(geometryNormal, geometryViewDir));
  float dyPast = 1.0;
  #if NUM_DIR_LIGHTS > 0
  {
    ${sunlight(false)}${PAST}    float nl = dot(geometryNormal, L);
    // Thin cloth glows with the sun behind it, and its fluff catches the light at the edge.
    float through = 0.16 * max(-nl, 0.0) * (1.0 - 0.5 * dyWet) + 0.10 * into * into * edge * edge;
    through *= past;
    float seep = mix(0.6 * past, open, smoothstep(-0.05, 0.2, nl));
    float wrap = max((nl + 0.12) / 1.12, 0.0) * seep - max(nl, 0.0) * open;
    reflectedLight.directDiffuse += material.diffuseColor * sun * dyCloth * (through + wrap);
    reflectedLight.directDiffuse *= mix(vec3(1.0), dyOpen, 0.45);
  }
  #endif
  #ifdef DY_AIR
  {
    vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
    vec3 r = reflect(normalize(vDyWorld - uCam), n);
    float above = dyAbove(dyPast);
    reflectedLight.indirectDiffuse = ((reflectedLight.indirectDiffuse + 0.65 * material.diffuseColor * (dySky(n, 1.0) - dyDome(n))) * above + material.diffuseColor * dyGround(n, above)) * dyOpen;
    float shut = saturate(dyOpen.g * 1.3 - 0.3);
    float film = mix((0.03 + 0.5 * pow(edge, 5.0)), 0.05 + 0.8 * pow(edge, 5.0), dyGlass);
    film *= mix(1.0, mix(0.16, 0.65, dyWet), dyCloth);
    float dull = mix(mix(max(0.25, roughnessFactor), 0.35, dyWet), 0.03, dyGlass);
    reflectedLight.indirectSpecular += dySky(r, dull) * film * shut * above * (1.0 - uUnder);
    reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
  }
  #else
  reflectedLight.indirectDiffuse *= dyOpen;
  #endif
}
`,
};

/** An islander, all of him: skin where he is skin, and the rest plainer than on the hero, who is looked at from nearer. */
const FOLK: Readonly<Record<string, string>> = {
  ...SKIN,
  map_fragment: HAIR.map_fragment,
  normal_fragment_begin: /* glsl */ `
#include <normal_fragment_begin>
if (dyWool > 0.5) {
  normal = normalize(vNormal);
  nonPerturbedNormal = normal;
}
`,
  lights_physical_fragment: /* glsl */ `
#include <lights_physical_fragment>
material.specularColor *= mix(1.0, 0.45, (1.0 - dyFlesh) * (1.0 - dyEye));
material.specularF90 *= mix(1.0, 0.35, (1.0 - dyFlesh) * (1.0 - dyEye));
`,
};

const CHUNKS: Readonly<Record<LivingKind, Readonly<Record<string, string>>>> = { skin: SKIN, hair: HAIR, cloth: CLOTH, folk: FOLK };

/**
 * Makes one of the file's materials into skin, hair or cloth, or into an
 * islander, who is all three. Before `dress`, and once. Gives what can be
 * turned while it is on.
 */
export function livingMaterial(m: THREE.MeshStandardMaterial, kind: LivingKind, weave: readonly number[] = [0, 0, 0]): Living {
  const own: Living = { uWet: { value: 0 }, uTint: { value: new THREE.Color(1, 1, 1) }, uLand: { value: kind === "folk" ? 1 : 0 } };
  const all = { ...own, uWeave: { value: new THREE.Vector3(weave[0] ?? 0, weave[1] ?? 0, weave[2] ?? 0) } };
  const chunks = CHUNKS[kind];
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, all);
    for (const [at, code] of Object.entries(chunks)) s.fragmentShader = s.fragmentShader.replace(`#include <${at}>`, code);
  };
  if (kind === "folk") m.defines = { ...m.defines, DY_FOLK: "" };
  // The hook reads the same for all of them: without a name of its own the second would get the first one's program.
  m.customProgramCacheKey = () => `dyning-living-${kind}`;
  if (kind === "hair" || kind === "folk") {
    m.side = THREE.DoubleSide;
    m.alphaTest = 0.36;
    // On a target with samples the edge of a strand is as fine as the samples are.
    m.alphaToCoverage = true;
    m.transparent = false;
  }
  // Tinted glass one can see his eyes through is still the nearest thing there: what comes after must know.
  if (kind === "cloth" && m.transparent) m.depthWrite = true;
  for (const t of [m.map, m.normalMap, m.roughnessMap]) if (t) t.anisotropy = 8;
  return own;
}

/** How far the hem of a loose shirt slides along what it lies on, m. */
const SLIDES = 0.03;
/** How far it can be blown or thrown off him, m: one that is sewn shut all the way round, and one that hangs open. */
const FLIES = { shut: 0.035, open: 0.14 } as const;

/**
 * A loose shirt. It is fastened to him as what he has on below is, so a knee
 * that comes up carries it. `_hem` says how much of each point hangs free from
 * the chest instead, in front and behind (the bones hem_F and hem_B, which
 * swing), and which way is out there, folded into two numbers. Outwards it goes
 * as far as they carry it. Where they would take it in through what is under
 * it, it stays lying on that: along it, it slides a little way (SLIDES), and
 * rides up on it as it does. A shirt that is one tube cannot fly like one that
 * is open: it comes a few centimetres off him (FLIES), or he runs in a skirt.
 */
const hung = (lit: boolean): string => /* glsl */ `
#include <skinning_vertex>
#ifdef USE_SKINNING
{
  float free = _hem.x + _hem.y;
  if (free > 0.0) {
    mat4 on = skinWeight.x * boneMatX + skinWeight.y * boneMatY + skinWeight.z * boneMatZ + skinWeight.w * boneMatW;
    mat4 off = _hem.x * getBoneMatrix(uHem.x) + _hem.y * getBoneMatrix(uHem.y);
    vec3 way = vec3(_hem.zw, 1.0 - abs(_hem.z) - abs(_hem.w));
    if (way.z < 0.0) way.xy = (1.0 - abs(way.yx)) * vec2(way.x < 0.0 ? -1.0 : 1.0, way.y < 0.0 ? -1.0 : 1.0);
    way = normalize((on * (bindMatrix * vec4(way, 0.0))).xyz);
    vec3 by = (off * skinVertex).xyz - free * skinned.xyz;
    float sunk = dot(by, way);
    // The deeper it would sink, the less it goes.
    float go = smoothstep(-0.10, 0.03, sunk);
    vec3 slid = by - way * sunk;
    slid *= go * min(1.0, ${SLIDES.toFixed(3)} / max(length(slid), 1e-4));
    float off_ = uFlies * (1.0 - exp(-max(sunk, 0.0) / uFlies));
    by = slid + way * (off_ * go + min(0.02, 0.3 * length(slid)));
    transformed = (bindMatrixInverse * vec4(skinned.xyz + by, 1.0)).xyz;
    ${lit ? "vNormal = normalize(mix(vNormal, normalize(normalMatrix * (bindMatrixInverse * (off * (bindMatrix * vec4(normal, 0.0)))).xyz), free * smoothstep(-0.03, 0.01, sunk) * (sunk > 0.001 ? off_ / sunk : 1.0)));" : ""}
  }
}
#endif
`;
function hangs(m: THREE.Material, skeleton: THREE.Skeleton, lit: boolean, flies: number): void {
  const bone = (name: string): number => Math.max(0, skeleton.bones.findIndex((b) => b.name === name));
  const uHem = { value: new THREE.Vector2(bone("hem_F"), bone("hem_B")) };
  const uFlies = { value: flies };
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    s.uniforms.uHem = uHem;
    s.uniforms.uFlies = uFlies;
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute vec4 _hem;\nuniform vec2 uHem;\nuniform float uFlies;").replace("#include <skinning_vertex>", hung(lit));
  };
  m.customProgramCacheKey = () => (lit ? "dyning-living-cloth-hung" : "dyning-deep-hung");
}

/** How much deeper trousers are drawn than they lie where a shirt hangs over them, m. */
const GIVES_WAY = 0.06;
/**
 * Trousers under a shirt. In a deep crouch the seat comes out a finger's width
 * past the cloth that hangs over it. Where a shirt lies over them when he
 * stands (`under`) they are drawn in the same place, but as deep as if they
 * lay a little further off: the shirt is then the nearer of the two.
 */
function yields(m: THREE.Material, lit: boolean): void {
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute float under;").replace(
      "#include <project_vertex>",
      /* glsl */ `
#include <project_vertex>
{
  vec4 deeper = projectionMatrix * vec4(mvPosition.xy, mvPosition.z - ${GIVES_WAY.toFixed(3)} * under, 1.0);
  gl_Position.z = deeper.z / deeper.w * gl_Position.w;
}
`,
    );
  };
  m.customProgramCacheKey = () => (lit ? "dyning-living-cloth-under" : "dyning-deep-under");
}

/** What the file says a material is; a name will do when it says nothing. */
export function kindOf(m: THREE.Material): LivingKind {
  const said = (m.userData as Extras).kind;
  if (said) return said;
  return /folk/.test(m.name) ? "folk" : /hair|brow|lash/.test(m.name) ? "hair" : /skin|body|eye/.test(m.name) ? "skin" : "cloth";
}

// ----------------------------------------------------------- the wardrobe --

/** How far his skin draws in under what he wears, m: nothing of it can then come through at a hem. */
const DRAWN_IN = 0.006;
/** The parts of a look that are meshes of that name. */
const PARTS = ["top", "legs", "feet", "head", "eyes"] as const;

const skinned = (o: THREE.Object3D): o is THREE.SkinnedMesh => (o as THREE.SkinnedMesh).isSkinnedMesh === true;

type Attribute = THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
function places(p: Attribute): Float32Array {
  const out = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    out[i * 3] = p.getX(i);
    out[i * 3 + 1] = p.getY(i);
    out[i * 3 + 2] = p.getZ(i);
  }
  return out;
}

/** The body, whole and as it is under a given set of clothes; or trousers whose string goes away under a shirt. */
type Covered = {
  mesh: THREE.SkinnedMesh;
  index: Uint16Array | Uint32Array;
  rest: Float32Array;
  normal: Attribute;
  cover: Uint32Array;
  bit: Map<string, number>;
  /** The body: one number for each place on him. Along a seam of the picture two points lie in one. */
  place: Uint32Array | null;
  /** Trousers: how much of each point a shirt lies over (yields). */
  under: THREE.BufferAttribute | null;
};

function placed(rest: Float32Array): Uint32Array {
  const first = new Map<string, number>();
  const out = new Uint32Array(rest.length / 3);
  for (let i = 0; i < out.length; i++) {
    const at = `${Math.round(rest[i * 3] * 1e4)},${Math.round(rest[i * 3 + 1] * 1e4)},${Math.round(rest[i * 3 + 2] * 1e4)}`;
    const n = first.get(at) ?? i;
    if (n === i) first.set(at, i);
    out[i] = n;
  }
  return out;
}

function covered(mesh: THREE.SkinnedMesh): Covered | null {
  const g = mesh.geometry;
  const said = (mesh.userData as Extras).cover;
  const c = g.getAttribute("_cover");
  if (!said || !c || !g.index) return null;
  const cover = new Uint32Array(c.count);
  for (let i = 0; i < c.count; i++) cover[i] = (c.getX(i) | (c.getY(i) << 16)) >>> 0;
  const p = g.getAttribute("position");
  const rest = places(p);
  // The card has no use for it.
  g.deleteAttribute("_cover");
  const under = (mesh.userData as Extras).part === "legs" ? new THREE.BufferAttribute(new Float32Array(c.count), 1) : null;
  if (under) g.setAttribute("under", under);
  return { mesh, index: g.index.array.slice() as Uint16Array | Uint32Array, rest, normal: g.getAttribute("normal"), cover, bit: new Map(said.map((n, i) => [n, (1 << i) >>> 0])), place: under ? null : placed(rest), under };
}

/**
 * How much of each point of his trousers a shirt lies over: all of it to just
 * below the hem (what is left out of them ends 4 cm above it), and nothing
 * further down. Asked in slices round him: no hem is of one height.
 */
function lowered(b: Covered, mask: number, to: THREE.BufferAttribute): void {
  const slices = 24;
  const low = new Float32Array(slices).fill(Infinity);
  const slice = (i: number): number => Math.min(slices - 1, Math.floor(((Math.atan2(b.rest[i * 3], b.rest[i * 3 + 2]) + Math.PI) / (2 * Math.PI)) * slices));
  for (let i = 0; i < b.cover.length; i++) {
    if (!(b.cover[i] & mask)) continue;
    const k = slice(i);
    low[k] = Math.min(low[k], b.rest[i * 3 + 1]);
  }
  for (let i = 0; i < b.cover.length; i++) {
    const hem = low[slice(i)];
    to.setX(i, hem === Infinity ? 0 : THREE.MathUtils.smoothstep(b.rest[i * 3 + 1], hem - 0.10, hem - 0.06));
  }
  to.needsUpdate = true;
}

/** Leaves out the triangles that lie wholly under something, and draws in the skin at the hems. */
function putUnder(b: Covered, worn: readonly string[]): void {
  let mask = 0;
  for (const w of worn) mask = (mask | (b.bit.get(w) ?? 0)) >>> 0;
  const g = b.mesh.geometry;
  const out = g.index as THREE.BufferAttribute;
  const to = out.array as Uint16Array | Uint32Array;
  // Of his skin a ring more stays, inside every edge of cloth. The edge is cut straighter than the skin under it is: at the bottom
  // of a neckline one looked in past both, at the white inside of the shirt's back.
  const ring = b.place ? new Uint8Array(b.cover.length) : null;
  if (ring && b.place) {
    for (let i = 0; i < b.index.length; i += 3) {
      if (b.cover[b.index[i]] & mask && b.cover[b.index[i + 1]] & mask && b.cover[b.index[i + 2]] & mask) continue;
      for (let k = 0; k < 3; k++) ring[b.place[b.index[i + k]]] = 1;
    }
  }
  const stays = (i: number): boolean => !(b.cover[i] & mask) || (ring !== null && b.place !== null && ring[b.place[i]] === 1);
  let n = 0;
  for (let i = 0; i < b.index.length; i += 3) {
    const [x, y, z] = [b.index[i], b.index[i + 1], b.index[i + 2]];
    if (!stays(x) && !stays(y) && !stays(z)) continue;
    to[n++] = x;
    to[n++] = y;
    to[n++] = z;
  }
  out.needsUpdate = true;
  g.setDrawRange(0, n);
  const p = g.getAttribute("position");
  for (let i = 0; i < b.cover.length; i++) {
    const k = b.cover[i] & mask ? DRAWN_IN : 0;
    p.setXYZ(i, b.rest[i * 3] - b.normal.getX(i) * k, b.rest[i * 3 + 1] - b.normal.getY(i) * k, b.rest[i * 3 + 2] - b.normal.getZ(i) * k);
  }
  p.needsUpdate = true;
  if (b.under) lowered(b, mask, b.under);
}

/** Hair as it grows, and as it lies under a hat: how far each point is pressed in, and which triangles are inside the crown. */
type Pressed = { mesh: THREE.SkinnedMesh; index: Uint16Array | Uint32Array; rest: Float32Array; press: Float32Array; under: Uint8Array; on: boolean };

function pressable(mesh: THREE.SkinnedMesh): Pressed | null {
  const g = mesh.geometry;
  const d = g.getAttribute("_press");
  if (!d || !g.index) return null;
  const n = d.count;
  const rest = places(g.getAttribute("position"));
  const press = new Float32Array(n * 3);
  const under = new Uint8Array(n);
  // Kept as parts of the furthest any of them moves, m.
  const far = (mesh.userData as Extras).press ?? 1;
  for (let i = 0; i < n; i++) {
    press[i * 3] = d.getX(i) * far;
    press[i * 3 + 1] = d.getY(i) * far;
    press[i * 3 + 2] = d.getZ(i) * far;
    under[i] = d.getW(i) > 0.5 ? 1 : 0;
  }
  g.deleteAttribute("_press");
  return { mesh, index: g.index.array.slice() as Uint16Array | Uint32Array, rest, press, under, on: false };
}

function press(h: Pressed, hat: boolean): void {
  if (h.on === hat) return;
  h.on = hat;
  const g = h.mesh.geometry;
  const p = g.getAttribute("position");
  const k = hat ? 1 : 0;
  for (let i = 0; i < h.under.length; i++) p.setXYZ(i, h.rest[i * 3] + h.press[i * 3] * k, h.rest[i * 3 + 1] + h.press[i * 3 + 1] * k, h.rest[i * 3 + 2] + h.press[i * 3 + 2] * k);
  p.needsUpdate = true;
  const out = g.index as THREE.BufferAttribute;
  const to = out.array as Uint16Array | Uint32Array;
  let n = 0;
  for (let i = 0; i < h.index.length; i += 3) {
    if (hat && h.under[h.index[i]] && h.under[h.index[i + 1]] && h.under[h.index[i + 2]]) continue;
    to[n++] = h.index[i];
    to[n++] = h.index[i + 1];
    to[n++] = h.index[i + 2];
  }
  out.needsUpdate = true;
  g.setDrawRange(0, n);
}

/** What moves a little when his mood does: a bone, and how far joy and strain carry it, m. */
type Feature = { bone: THREE.Bone; rest: THREE.Vector3; joy: readonly [number, number, number]; strain: readonly [number, number, number] };

/** Hair takes a dye less purely than a tin shows it, and salt and sun take a little more out of it. */
function paled(c: THREE.Color): THREE.Color {
  const grey = 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b;
  return c.lerp(new THREE.Color(grey, grey, grey), 0.24).multiplyScalar(1.1);
}

/** Where he has nothing of what is asked for, this is what he has on: there is always something. Nobody goes without trousers, whatever is written down about him. */
const STANDS_IN: Partial<Record<(typeof PARTS)[number], string>> = { top: "linne", legs: "shorts" };

export function createWardrobe(gltf: { scene: THREE.Object3D }): Wardrobe {
  const meshes: THREE.SkinnedMesh[] = [];
  const found = (root: THREE.Object3D): THREE.SkinnedMesh[] => {
    const all: THREE.SkinnedMesh[] = [];
    root.updateMatrixWorld(true);
    root.traverse((o) => {
      if (skinned(o)) all.push(o);
    });
    return all.sort((a, b) => Number(b.name === "body") - Number(a.name === "body"));
  };
  const his = found(gltf.scene);
  const first = his[0];
  if (!first) throw new Error("dyning: nobody in man.v1.glb");
  // The loader makes a skeleton for every mesh, all of the same bones. One is enough: it is written once a frame.
  const skeleton = first.skeleton;
  const wet: Living[] = [];
  const hues: THREE.MeshStandardMaterial[] = [];
  const taken = new Set<THREE.Material>();
  const byName = new Map<string, THREE.SkinnedMesh>();
  const locks = new Map<string, Pressed>();
  const layers: Covered[] = [];
  /** The picture of the strands: one for all heads of hair, in the file with the first of them. */
  let strands: THREE.Texture | null = null;
  const take = (mesh: THREE.SkinnedMesh): void => {
    if (mesh.skeleton !== skeleton) {
      mesh.skeleton.dispose();
      mesh.bind(skeleton, first.bindMatrix);
    }
    mesh.frustumCulled = false;
    let m = (Array.isArray(mesh.material) ? mesh.material[0] : mesh.material) as THREE.MeshStandardMaterial;
    if (taken.has(m)) m = m.clone();
    taken.add(m);
    mesh.material = m;
    const kind = kindOf(m);
    if (kind === "hair") {
      m.map ??= strands;
      strands ??= m.map;
      hues.push(m);
    }
    wet.push(livingMaterial(m, kind, (m.userData as Extras).weave));
    if (mesh.geometry.getAttribute("_hem")) {
      const flies = mesh.name === "skjorta" ? FLIES.open : FLIES.shut;
      hangs(m, skeleton, true, flies);
      // The shadow he throws on himself is of the shirt as it hangs, or it would lie in its own.
      const deep = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
      hangs(deep, skeleton, false, flies);
      mesh.customDepthMaterial = deep;
    }
    meshes.push(mesh);
    byName.set(mesh.name, mesh);
    const h = mesh.name.startsWith("hair_") ? pressable(mesh) : null;
    if (h) locks.set(mesh.name, h);
    const c = covered(mesh);
    if (c) layers.push(c);
    if (c?.under) {
      yields(m, true);
      const deep = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
      yields(deep, false);
      mesh.customDepthMaterial = deep;
    }
  };
  his.forEach(take);
  const bodyMesh = byName.get("body");

  const features: Feature[] = [];
  for (const [side, x] of [["L", 1], ["R", -1]] as const) {
    const mouth = skeleton.getBoneByName(`mouth_${side}`);
    const brow = skeleton.getBoneByName(`brow_${side}`);
    if (mouth) features.push({ bone: mouth, rest: mouth.position.clone(), joy: [x * 0.0045, 0.0048, -0.0030], strain: [x * 0.0030, -0.0022, -0.0010] });
    if (brow) features.push({ bone: brow, rest: brow.position.clone(), joy: [x * 0.0005, 0.0032, 0], strain: [-x * 0.0018, -0.0034, 0.0008] });
  }

  let lift = 0;
  let damp = 0;
  let ashore = 0;
  let worn = "";
  let told: Look | null = null;

  const wear = (look: Look): void => {
    told = look;
    const wanted = byName.has(look.hair) ? look.hair : `hair_${look.hair}`;
    const hair = byName.has(wanted) ? wanted : "hair_surf";
    // The suit is top and trousers in one.
    const suit = look.top === "vatdrakt" && byName.has("vatdrakt");
    const on: string[] = [];
    for (const part of PARTS) {
      if (suit && part === "legs") continue;
      const id = look[part];
      const own = id && (byName.get(id)?.userData as Extras | undefined)?.part === part;
      const there = own ? id : id || part === "legs" ? STANDS_IN[part] : null;
      if (there && byName.has(there)) on.push(there);
    }
    for (const h of hues) paled(h.color.set(look.dye));
    const now = `${hair}|${on.join("|")}`;
    if (now === worn) return;
    worn = now;
    lift = 0;
    for (const m of meshes) {
      const mine = m === bodyMesh || m.name === hair || on.includes(m.name) || (!bodyMesh && !(m.userData as Extras).part);
      m.visible = mine;
      if (mine) lift = Math.max(lift, (m.userData as Extras).sole ?? 0);
    }
    for (const l of layers) if (l.mesh.visible) putUnder(l, on);
    const lock = locks.get(hair);
    if (lock) press(lock, !!look.head && byName.has(look.head));
  };

  return {
    meshes,
    skeleton,
    get lift() {
      return lift;
    },
    wear,
    more(rest, fine = false) {
      const fresh = found(rest.scene).filter((m) => !byName.has(m.name));
      // They hang where he does, and are told of the light what he is told.
      for (const m of fresh) {
        take(m);
        first.parent?.add(m);
        m.position.copy(first.position);
        m.quaternion.copy(first.quaternion);
        m.scale.copy(first.scale);
        m.layers.mask = first.layers.mask;
        m.castShadow = first.castShadow;
        m.receiveShadow = first.receiveShadow;
        m.visible = false;
      }
      const scrap = rest.scene.getObjectByName("skin_fine") as THREE.Mesh | undefined;
      const from = scrap?.material as THREE.MeshStandardMaterial | undefined;
      const to = bodyMesh?.material as THREE.MeshStandardMaterial | undefined;
      if (scrap && from && to) {
        const [old, now] = fine ? [to, from] : [from, from];
        const gone = [old.map, old.normalMap, old.roughnessMap, old.metalnessMap];
        if (fine) {
          to.map = now.map;
          to.normalMap = now.normalMap;
          to.roughnessMap = now.roughnessMap;
          to.metalnessMap = now.metalnessMap;
        }
        for (const x of gone) x?.dispose();
        from.dispose();
        scrap.geometry.dispose();
        scrap.removeFromParent();
      }
      worn = "";
      if (told) wear(told);
      return fresh;
    },
    update(now, dt, land = 0) {
      // Wet at once, dry by and by: the caller knows how wet he is, this only takes the step out of it.
      damp += (now - damp) * (1 - Math.exp(-dt * (now > damp ? 9 : 2)));
      ashore += (land - ashore) * (1 - Math.exp(-dt * 5));
      for (const w of wet) {
        w.uWet.value = damp;
        w.uLand.value = ashore;
      }
    },
    mood(joy, strain) {
      for (const f of features) {
        f.bone.position.set(f.rest.x + f.joy[0] * joy + f.strain[0] * strain, f.rest.y + f.joy[1] * joy + f.strain[1] * strain, f.rest.z + f.joy[2] * joy + f.strain[2] * strain);
      }
    },
    dispose() {
      for (const m of meshes) {
        m.geometry.dispose();
        const mat = m.material as THREE.MeshStandardMaterial;
        for (const t of [mat.map, mat.normalMap, mat.roughnessMap, mat.metalnessMap]) t?.dispose();
        mat.dispose();
        m.customDepthMaterial?.dispose();
      }
      skeleton.dispose();
    },
  };
}
