/**
 * What the island's lamps give after dark to whatever does not have it in its
 * corners already.
 *
 * Walls, floors and streets were lit in Blender (kit.py, `lit` and `light`),
 * one lamp at a time and with everything that stands in the way. The rest of
 * the world asks here:
 *
 *   lampLight(list).at(p, out)    one answer for a whole person: a white thing at p, lit from all sides
 *   underLamps(material)          each spot of it by itself, by the lamps nearest to him: he, a board, the cat
 *   LAMPS_GLSL                    the same for a shader that does its own sums: the sand, the leaves
 *
 * All of them go by the law of kit.py: a lamp gives colour · power · 7 / r² of
 * its light to what faces it, and fades out towards 6.5 + 6 √power metres. So
 * the sand beside a street is as bright as the street, and he as bright as the
 * room he stands in. They do not ask for walls: the light of a lamp behind one
 * comes through, and in a room that makes up for what its walls send back.
 */
import * as THREE from "three";
import { LAMP_MOST } from "../land/mesh";
import type { Lamp } from "../land/format";
import type { V3 } from "../types";

/** As in kit.py. */
export const LAW = { gives: 7, reach: [6.5, 6], near: 0.16 } as const;
/**
 * Somebody has no side that is his: of what would fall on a wall that faces
 * the lamp he gets so much. And close to a lamp he is not as bright as a wall
 * is there: he is as big as that himself. Both measured against the rooms and
 * streets round 1,186 spots and steps of the island (test/dyning/lamps.test.ts).
 */
export const ROUND = { share: 0.38, soft: 2 } as const;

const reachOf = (power: number): number => LAW.reach[0] + LAW.reach[1] * Math.sqrt(power);

/** So many a shader looks at. */
const MANY = 12;
/** The nearest lamps of somewhere: where each is, one over its reach to the fourth; and how strong it is, of each colour. */
export type LampSet = { uLampAt: { value: THREE.Vector4[] }; uLampHue: { value: THREE.Vector3[] } };
export const lampSet = (): LampSet => ({
  uLampAt: { value: Array.from({ length: MANY }, () => new THREE.Vector4(0, -999, 0, 1)) },
  uLampHue: { value: Array.from({ length: MANY }, () => new THREE.Vector3()) },
});
/** Those nearest to him: for everything that moves about, and for the ground. stage.ts keeps them. */
export const NEAREST = lampSet();
/** How much of them is on: 0 by day. land.ts keeps it. */
export const LAMPS_ON = { uLampsOn: { value: 0 } };

/**
 *   vec3 dyLamps(vec3 p, vec3 n)        on a surface at p that faces n, as in Blender
 *   vec3 dyLampsRound(vec3 p, vec3 n)   on something that stands free: more on the side of the lamp, some all round. n 0: a leaf
 */
export const LAMPS_GLSL = /* glsl */ `
#ifndef DY_LAMPS
#define DY_LAMPS
uniform vec4 uLampAt[${MANY}]; uniform vec3 uLampHue[${MANY}]; uniform float uLampsOn;
vec3 dyLamps(vec3 p, vec3 n) {
  vec3 sum = vec3(0.0);
  if (uLampsOn <= 0.0) return sum;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = max(dot(to, to), 1e-4);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    sum += uLampHue[i] * (fade * fade * max(dot(n, to), 0.0) / (sqrt(d2) * max(d2, ${LAW.near})));
  }
  return min(sum, vec3(${LAMP_MOST.toFixed(1)})) * uLampsOn;
}
vec3 dyLampsRound(vec3 p, vec3 n) {
  vec3 sum = vec3(0.0);
  if (uLampsOn <= 0.0) return sum;
  for (int i = 0; i < ${MANY}; i++) {
    vec3 to = uLampAt[i].xyz - p; float d2 = max(dot(to, to), 1e-4);
    float fade = max(1.0 - d2 * d2 * uLampAt[i].w, 0.0);
    sum += uLampHue[i] * (fade * fade * (${ROUND.share} + 0.27 * dot(n, to) / sqrt(d2)) / (d2 + ${ROUND.soft.toFixed(1)}));
  }
  return sum * uLampsOn;
}
#endif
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

export type LampLight = {
  /** What a white thing somewhere gets of all of them, when they are on: once over, from all sides. */
  at(p: Readonly<V3>, out: V3): V3;
  /** Puts those nearest to p into a set. They come and go without a jump. */
  near(p: Readonly<V3>, set?: LampSet): void;
};

export function lampLight(list: readonly Lamp[]): LampLight {
  const all = list.map(({ p, colour, power = 1 }) => ({ p, reach: reachOf(power), hue: colour.map((c) => c * power * LAW.gives) as unknown as V3 }));
  // One more than a set holds: how far that one is says where the others fade.
  const who = new Int32Array(MANY + 1);
  const far = new Float64Array(MANY + 1);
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
      for (let k = 0; k < MANY; k++) {
        const hue = set.uLampHue.value[k];
        if (k >= Math.min(n, MANY)) {
          hue.setScalar(0);
          continue;
        }
        const l = all[who[k]];
        set.uLampAt.value[k].set(l.p[0], l.p[1], l.p[2], 1 / l.reach ** 4);
        const t = Math.min(1, Math.max(0, (1 - far[k] / edge) / 0.25));
        hue.fromArray(l.hue).multiplyScalar(edge === Infinity ? 1 : t * t * (3 - 2 * t));
      }
    },
  };
}
