/**
 * What the island's lamps give after dark to whatever does not have it in its
 * corners already.
 *
 * Walls, floors and streets were lit in Blender (kit.py, `lit` and `light`),
 * one lamp at a time and with everything that stands in the way. The rest of
 * the world asks here:
 *
 *   lampLight(list).at(p, out)    one answer for a whole person: a white thing at p, lit from all sides
 *   underLamps(material)          each spot of it by itself, by the lamps nearest to him (he, a board) or to where it is (the cat)
 *   litEach(material)             many of one thing, each by one answer as a person is: what people hold
 *   LAMPLIGHT_GLSL                     the ground, and what grows low on it: from the map of it (land/lamplight.ts)
 *   LAMPS_GLSL                    trees and stones, and in which way the sand's ripples are lit
 *
 * All of them go by the law of kit.py: a lamp gives colour · power · 7 / r² of
 * its light to what faces it, and fades out towards 6.5 + 6 √power metres. So
 * the sand beside a street is as bright as the street, and he as bright as the
 * room he stands in.
 *
 * Walls. On the map the ground has its shadows. For him somebody looks, once a
 * frame, whether a lamp can be seen from where he is; one that cannot still
 * gives a third, for a room sends light back from its walls. A tree asks how
 * much of its light a lamp lets out of its house. And whoever lives here is
 * lit through walls: they stand where the lamps are.
 */
import * as THREE from "three";
import { LAW, reachOf, type Lamplight } from "../land/lamplight";
import { LAMP_MOST } from "../land/mesh";
import { makeTouch, type Solid } from "../land/solid";
import type { Lamp } from "../land/format";
import type { V3 } from "../types";

/**
 * Somebody has no side that is his: of what would fall on a wall that faces
 * the lamp he gets so much. And close to a lamp he is not as bright as a wall
 * is there: he is as big as that himself. `hid`: what one behind a wall gives.
 * All measured against the rooms and streets round 1,186 spots and steps of
 * the island (test/dyning/lamps.test.ts).
 */
export const ROUND = { share: 0.38, soft: 2, hid: 0.35 } as const;
/** Of what falls on the ground a leaf close to it gets so much, on both its sides. */
const LEAF = 0.5;

/** So many a shader looks at. */
const MANY = 12;
/** The nearest lamps of somewhere: where each is, one over its reach to the fourth; how strong it is, of each colour, and how much of that gets there; how much it lets out. */
export type LampSet = { uLampAt: { value: THREE.Vector4[] }; uLampHue: { value: THREE.Vector4[] }; uLampOut: { value: number[] } };
export const lampSet = (): LampSet => ({
  uLampAt: { value: Array.from({ length: MANY }, () => new THREE.Vector4(0, -999, 0, 1)) },
  uLampHue: { value: Array.from({ length: MANY }, () => new THREE.Vector4(0, 0, 0, 1)) },
  uLampOut: { value: new Array<number>(MANY).fill(1) },
});
/** Those nearest to him: for everything that moves about, and for what stands round him. stage.ts keeps them. */
export const NEAREST = lampSet();
/** How much of them is on: 0 by day. land.ts keeps it. */
export const LAMPS_ON = { uLampsOn: { value: 0 } };

/** Nothing known yet: no light on the sand, and what grows there asks the lamps themselves. */
const blank = (): THREE.DataTexture => {
  const t = new THREE.DataTexture(new Uint8Array(4), 1, 1);
  t.needsUpdate = true;
  return t;
};
/** The map of the lamps' light on open ground. Its first corner, and one over its width and its height. */
export const LAMPLIGHT = { uLamplight: { value: blank() as THREE.Texture }, uLamplightAt: { value: new THREE.Vector4(0, 0, 1, 1) } };

/** The map has come (land/lamplight.ts). What it returns takes it away again. */
export function setLamplight({ x, z, step, nx, nz, light }: Lamplight): () => void {
  const t = new THREE.DataTexture(light, nx, nz);
  t.magFilter = THREE.LinearFilter;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.generateMipmaps = true;
  t.needsUpdate = true;
  LAMPLIGHT.uLamplight.value.dispose();
  LAMPLIGHT.uLamplight.value = t;
  LAMPLIGHT.uLamplightAt.value.set(x - step / 2, z - step / 2, 1 / (nx * step), 1 / (nz * step));
  return () => {
    t.dispose();
    if (LAMPLIGHT.uLamplight.value === t) LAMPLIGHT.uLamplight.value = blank();
  };
}

/**
 *   vec3 dyLampsRound(vec3 p, vec3 n)             on him and what is beside him: more on the side of the lamp, some all round
 *   vec3 dyLamps(vec3 p, vec3 n)                  on a surface at p that faces n, as in Blender
 *   vec3 dyLampsLeaf(vec3 p)                      on a leaf
 *   float dyLampRelief(vec3 p, vec3 flat, vec3 n) how much brighter a grain of the ground is than the ground there, for the way it is turned
 */
export const LAMPS_GLSL = /* glsl */ `
#ifndef DY_LAMPS
#define DY_LAMPS
uniform vec4 uLampAt[${MANY}]; uniform vec4 uLampHue[${MANY}]; uniform float uLampOut[${MANY}]; uniform float uLampsOn;
vec3 dyLampsRound(vec3 p, vec3 n) {
  vec3 sum = vec3(0.0);
  if (uLampsOn <= 0.0) return sum;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = max(dot(to, to), 1e-4);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    sum += uLampHue[i].rgb * (uLampHue[i].a * fade * fade * (${ROUND.share} + 0.27 * dot(n, to) / sqrt(d2)) / (d2 + ${ROUND.soft.toFixed(1)}));
  }
  return sum * uLampsOn;
}
vec3 dyLamps(vec3 p, vec3 n) {
  vec3 sum = vec3(0.0);
  if (uLampsOn <= 0.0) return sum;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = max(dot(to, to), 1e-4);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    sum += uLampHue[i].rgb * (uLampOut[i] * fade * fade * max(dot(n, to), 0.0) / (sqrt(d2) * max(d2, ${LAW.near})));
  }
  return min(sum, vec3(${LAMP_MOST.toFixed(1)})) * uLampsOn;
}
vec3 dyLampsLeaf(vec3 p) {
  vec3 sum = vec3(0.0);
  if (uLampsOn <= 0.0) return sum;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = dot(to, to);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    sum += uLampHue[i].rgb * (uLampOut[i] * fade * fade * ${ROUND.share} / (d2 + ${ROUND.soft.toFixed(1)}));
  }
  return sum * uLampsOn;
}
float dyLampRelief(vec3 p, vec3 plain, vec3 n) {
  float a = 0.02, b = 0.02;
  if (uLampsOn <= 0.0) return 1.0;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = max(dot(to, to), 1e-4);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    float w = (uLampHue[i].r + uLampHue[i].g) * uLampOut[i] * fade * fade / (sqrt(d2) * max(d2, ${LAW.near}));
    a += w * max(dot(n, to), 0.0); b += w * max(dot(plain, to), 0.0);
  }
  return min(a / b, 2.5);
}
#endif
`;

/**
 * Asked in a corner, not in each spot: the ground has no room for one picture more where it is painted.
 *
 *   vec3 dyLamplight(vec2 xz, float wide)    the root of what the ground there gets, by three colours. wide: how far off the next corner is, m
 *   vec3 dyLampsLow(vec3 p, vec3 foot)  on what grows at foot, a leaf at p: as the ground there, and further up as the lamps see it
 */
export const LAMPLIGHT_GLSL = /* glsl */ `
${LAMPS_GLSL}
uniform sampler2D uLamplight; uniform vec4 uLamplightAt;
vec3 dyLamplight(vec2 xz, float wide) { return textureLod(uLamplight, (xz - uLamplightAt.xy) * uLamplightAt.zw, max(log2(max(wide, 0.01)), 0.0)).rgb; }
vec3 dyLampsLow(vec3 p, vec3 foot) {
  if (uLampsOn <= 0.0) return vec3(0.0);
  vec4 g = textureLod(uLamplight, (foot.xz - uLamplightAt.xy) * uLamplightAt.zw, 0.0);
  float low = g.a * (1.0 - smoothstep(0.6, 3.0, p.y - foot.y));
  vec3 lit = g.rgb * g.rgb * ${(LAMP_MOST * LEAF).toFixed(1)} * uLampsOn;
  return low > 0.99 ? lit : mix(dyLampsLeaf(p), lit, low);
}
`;

/** Lights a material of three's that wears the air (light.ts, `dress`) by the lamps of `set`, each spot of it where it is. */
export function underLamps<M extends THREE.Material>(m: M, set: LampSet = NEAREST): M {
  const [before, key] = [m.onBeforeCompile, m.customProgramCacheKey];
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    Object.assign(s.uniforms, set, LAMPS_ON);
    s.fragmentShader = s.fragmentShader.replace("#include <common>", `#include <common>\n${LAMPS_GLSL}`).replace(
      "#include <lights_fragment_maps>",
      `#include <lights_fragment_maps>
  irradiance += PI * dyLampsRound(vDyWorld, inverseTransformDirection(geometryNormal, viewMatrix));`,
    );
  };
  m.customProgramCacheKey = () => `${key.call(m)}|under-lamps`;
  return m;
}

/**
 * Lights many of one thing that are drawn in one go, each by one answer (`at`, below), as those are lit who live here
 * (people/index.ts): they are seen from further off than the lamps nearest to him reach. The shape says what each has, in "aLit".
 */
export function litEach<M extends THREE.Material>(m: M): M {
  const [before, key] = [m.onBeforeCompile, m.customProgramCacheKey];
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nattribute vec3 aLit; varying vec3 vDyLit;").replace("#include <begin_vertex>", "#include <begin_vertex>\nvDyLit = aLit;");
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vDyLit;").replace(
      "#include <lights_fragment_maps>",
      `#include <lights_fragment_maps>
  irradiance += vDyLit * PI * (1.0 + 0.17 * inverseTransformDirection(geometryNormal, viewMatrix).y);`,
    );
  };
  m.customProgramCacheKey = () => `${key.call(m)}|lit-each`;
  return m;
}

export type LampLight = {
  /** What a white thing somewhere gets of all of them, when they are on: once over, from all sides. */
  at(p: Readonly<V3>, out: V3): V3;
  /**
   * Puts those nearest to p, somebody's chest, into a set. They come and go without a jump. In NEAREST, which is asked for
   * once a frame, what comes between him and one of them takes its light from him little by little, as a corner does.
   */
  near(p: Readonly<V3>, set?: LampSet): void;
  /** What stands between. Until somebody has said so: nothing. */
  behind(solid: Pick<Solid, "ray">): void;
  /** How much of its light each lets out (land/lamplight.ts). Until that has come: all of it. */
  lets(out: readonly number[]): void;
};

/** From his knees, from his chest and from his eyes, m from there. */
const LOOKS = [-0.9, -0.35, 0.25];

export function lampLight(list: readonly Lamp[]): LampLight {
  const all = list.map(({ p, colour, power = 1 }) => ({ p, reach: reachOf(power), hue: colour.map((c) => c * power * LAW.gives) as unknown as V3, out: 1 }));
  // One more than a set holds: how far that one is says where the others fade.
  const who = new Int32Array(MANY + 1);
  const far = new Float64Array(MANY + 1);
  let solid: Pick<Solid, "ray"> | null = null;
  const hit = makeTouch();
  const from: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, 0];
  /** What each of his looks last said of each lamp, how much of it he sees by now, and when he was last asked. */
  const told = new Uint8Array(all.length * LOOKS.length);
  const seen = new Float32Array(all.length);
  const when = new Int32Array(all.length).fill(-2);
  let turn = 0;
  /** Whether nothing stands between somebody and a lamp, its own glass and bracket left out. */
  const sees = (p: Readonly<V3>, high: number, lamp: V3): boolean => {
    let r = 0;
    for (let i = 0; i < 3; i++) {
      from[i] = p[i] + (i === 1 ? high : 0);
      dir[i] = lamp[i] - from[i];
      r += dir[i] * dir[i];
    }
    r = Math.sqrt(r);
    if (r < 0.6) return true;
    for (let i = 0; i < 3; i++) dir[i] /= r;
    return !solid!.ray(from, dir, r - 0.35, hit, true);
  };
  const atOnce = (p: Readonly<V3>, lamp: V3): number => LOOKS.reduce((n, high) => n + (sees(p, high, lamp) ? 1 : 0), 0) / LOOKS.length;
  return {
    at(p, out) {
      out[0] = out[1] = out[2] = 0;
      for (const l of all) {
        const d2 = (l.p[0] - p[0]) ** 2 + (l.p[1] - p[1]) ** 2 + (l.p[2] - p[2]) ** 2;
        if (d2 >= l.reach * l.reach) continue;
        const k = ((1 - (d2 * d2) / l.reach ** 4) ** 2 * ROUND.share) / (d2 + ROUND.soft);
        for (let i = 0; i < 3; i++) out[i] += l.hue[i] * k;
      }
      return out;
    },
    near(p, set = NEAREST) {
      let n = 0;
      for (let i = 0; i < all.length; i++) {
        const l = all[i];
        // By its reach: a weak one that is near does less than a strong one further off.
        const d = Math.sqrt((l.p[0] - p[0]) ** 2 + (l.p[1] - p[1]) ** 2 + (l.p[2] - p[2]) ** 2) / l.reach;
        if (n > MANY && d >= far[MANY]) continue;
        let k = n > MANY ? MANY : n++;
        for (; k > 0 && far[k - 1] > d; k--) {
          far[k] = far[k - 1];
          who[k] = who[k - 1];
        }
        far[k] = d;
        who[k] = i;
      }
      const edge = n > MANY ? far[MANY] : Infinity;
      const his = set === NEAREST;
      if (his) turn++;
      for (let k = 0; k < MANY; k++) {
        const hue = set.uLampHue.value[k];
        if (k >= Math.min(n, MANY)) {
          hue.set(0, 0, 0, 1);
          continue;
        }
        const i = who[k];
        const l = all[i];
        set.uLampAt.value[k].set(l.p[0], l.p[1], l.p[2], 1 / l.reach ** 4);
        set.uLampOut.value[k] = l.out;
        const t = Math.min(1, Math.max(0, (1 - far[k] / edge) / 0.25));
        const on = edge === Infinity ? 1 : t * t * (3 - 2 * t);
        let gets = 1;
        // One that does not reach him need not be looked for.
        if (solid && far[k] < 1) {
          if (!his) gets = atOnce(p, l.p);
          else if (LAMPS_ON.uLampsOn.value > 0) {
            // One look a picture is enough, as long as the others still say what they said last. Each for itself had him lit and dark by
            // turns, twenty times a second, wherever his eyes see over what his knees do not.
            const fresh = when[i] !== turn - 1;
            let part = 0;
            for (let j = 0; j < LOOKS.length; j++) {
              if (fresh || j === turn % LOOKS.length) told[i * LOOKS.length + j] = sees(p, LOOKS[j], l.p) ? 1 : 0;
              part += told[i * LOOKS.length + j] / LOOKS.length;
            }
            seen[i] = fresh ? part : seen[i] + (part - seen[i]) * 0.15;
            when[i] = turn;
            gets = seen[i];
          }
        }
        hue.set(l.hue[0] * on, l.hue[1] * on, l.hue[2] * on, ROUND.hid + (1 - ROUND.hid) * gets);
      }
    },
    behind(s) {
      solid = s;
    },
    lets(out) {
      if (out.length === all.length) out.forEach((o, i) => (all[i].out = o));
    },
  };
}
