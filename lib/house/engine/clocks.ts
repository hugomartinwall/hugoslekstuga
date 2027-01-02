/**
 * The dandelion clocks. Each has some ninety seeds, and every seed its own
 * parachute. Blown at, they let go, one after the other, and sail off over the
 * garden. A while later the clock is whole again: it is a good summer for them.
 *
 * Their whole life is worked out in the shader from the moment of the blow.
 */

import * as THREE from "three";
import type { Anchor } from "./assets";
import type { SharedUniforms } from "./baked";
import { AIR, HEAD, SWAY } from "./glsl";
import { PUSHED } from "./meadow";

/** Seconds: how long they are in the air, and when the first new ones are there. */
const SAIL = 11;
const AGAIN = 15;
/** So many seeds in a clock. */
const SEEDS = { full: 96, light: 64 };

const VERT = (clocks: number) => /* glsl */ `${HEAD}
in vec3 position; in vec4 seed; in float clock;   // a corner (z: 0 its parachute, 1 its stalk); which way it points, a number; whose it is
uniform mat4 viewMatrix, projectionMatrix; uniform vec3 cameraPosition, uSkyLight, uKeyLight, uKeyDir; uniform float uTime, uNow;
uniform vec4 uHead[${clocks}]; uniform vec3 uFoot[${clocks}]; uniform float uBlown[${clocks}];
out vec2 vP; out vec4 vCol; out float vStalk; out float vSeed;
${SWAY}
${PUSHED}
${AIR}
void main(){
  int i = int(clock + .5); vec4 head = uHead[i]; vec3 foot = uFoot[i];
  float off = foot.x < 0. ? -1. : 1.;   // away from the house, on both sides of it
  float age = uNow - uBlown[i] - seed.w * 1.5 - .25 * (1. - seed.x * off);   // the side the wind is on goes last
  float h = head.y - foot.y;
  vec2 go = sway(foot.xz, h, uTime) + pushed(head.xyz, h);
  vec3 mid = head.xyz + vec3(go.x, -dot(go, go) / (2. * h + .4), go.y), up = seed.xyz;
  float size = head.w, there = 1.;
  vec3 at = mid;
  if (age > 0. && age < ${SAIL.toFixed(1)}) {
    // let go: tipped over at first, then hanging under its parachute
    float s = seed.w, t = age;
    vec3 sail = vec3((.95 + .7 * s) * off, .30 + .22 * fract(s * 7.), .45 * (fract(s * 13.) - .35));
    at += seed.xyz * size * .2 + sail * (t - (1. - exp(-t * 1.6)) * .5) + vec3(sin(t * 1.1 + s * 30.), sin(t * 1.7 + s * 50.) * .5, cos(t * .9 + s * 20.)) * .22 * min(t, 2.);
    up = normalize(mix(seed.xyz, vec3(.25 * sin(t * 1.3 + s * 9.), 1., .25 * cos(t * 1.1 + s * 5.)), smoothstep(0., 1.4, t)));
    there = smoothstep(${SAIL.toFixed(1)}, ${(SAIL - 3).toFixed(1)}, age);
  } else if (age > 0.) there = smoothstep(${AGAIN.toFixed(1)}, ${(AGAIN + 5).toFixed(1)}, age - seed.w * 3.), size *= there;
  vec3 top = at + up * size;
  vec3 w, V = normalize(cameraPosition - top);
  if (position.z > .5) {
    // its stalk, as thin as can be
    vec3 side = normalize(cross(up, V));
    w = mix(at + up * size * .12, top, position.y * .5 + .5) + side * position.x * size * .012;
  } else {
    // its parachute: a wheel of hairs, and a little of a bowl, so that it is never seen quite from the side
    vec3 n = normalize(up + V * .5), a = normalize(cross(n, vec3(.13, .31, .94))), b = cross(n, a);
    w = top + (a * position.x + b * position.y) * size * .31 + V * size * .02;
  }
  vec2 l = air(top);
  // the sun comes through the whole ball: bright on its own side, and along the edge
  float on = .30 + .70 * smoothstep(-.5, 1., dot(up, uKeyDir)), rim = 1. - abs(dot(up, V));
  vCol = vec4((uKeyLight * l.x * .30 * on + uSkyLight * (.08 + .92 * l.y) * (.55 + .5 * rim)) * vec3(1., .98, .94), there * (.55 + .45 * max(rim, age > 0. && age < ${SAIL.toFixed(1)} ? 1. : 0.)));
  vP = position.xy; vStalk = position.z; vSeed = seed.w;
  gl_Position = there > .01 ? projectionMatrix * viewMatrix * vec4(w, 1.) : vec4(2., 2., 2., 1.);
}
`;

const FRAG = /* glsl */ `${HEAD}
in vec2 vP; in vec4 vCol; in float vStalk; in float vSeed; layout(location = 0) out vec4 outColor;
void main(){
  float a;
  if (vStalk > .5) a = .38;
  else {
    float d = length(vP); if (d > 1.) discard;
    float q = atan(vP.y, vP.x) * 6.5 + vSeed * 40.;
    // from far away the hairs run together
    float fine = smoothstep(1.3, .5, fwidth(q)), hair = mix(.30, smoothstep(.55, .97, abs(cos(q))), fine);
    a = hair * (1. - .45 * d) * smoothstep(1., .8, d) * .7 + smoothstep(.22, .04, d) * .75;
  }
  a *= vCol.a;
  #ifdef DEPTH
  if (a < .30) discard;
  #endif
  outColor = vec4(vCol.rgb * a, a);
}
`;

export type Clocks = ReturnType<typeof createClocks>;

/** `hands`: the meadow's uniforms, so that a clock swings with its stem when a hand goes by. */
export function createClocks(anchors: Record<string, Anchor>, shared: SharedUniforms, hands: Record<string, THREE.IUniform>, full: boolean) {
  const spots = Object.entries(anchors)
    .filter(([n]) => n.startsWith("clock:"))
    .sort((a, b) => Number(a[0].slice(6)) - Number(b[0].slice(6)))
    .map(([, a]) => a);
  const each = full ? SEEDS.full : SEEDS.light;
  const total = spots.length * each;
  const seed = new Float32Array(total * 4);
  const clock = new Float32Array(total);
  for (let c = 0; c < spots.length; c++)
    for (let i = 0; i < each; i++) {
      // spread evenly over a ball, but for the spot where its stem is
      const y = 1 - 1.88 * ((i + 0.5) / each);
      const r = Math.sqrt(1 - y * y);
      const a = i * 2.39996 + c;
      const k = Math.sin((c * 200 + i) * 12.9898) * 43758.5453;
      seed.set([r * Math.cos(a), y, r * Math.sin(a), k - Math.floor(k)], (c * each + i) * 4);
      clock[c * each + i] = c;
    }
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0, -1, -1, 1, 1, -1, 1, 1, 1, 1, -1, 1, 1], 3));
  g.setIndex([4, 5, 6, 4, 6, 7, 0, 1, 2, 0, 2, 3]);
  g.setAttribute("seed", new THREE.InstancedBufferAttribute(seed, 4));
  g.setAttribute("clock", new THREE.InstancedBufferAttribute(clock, 1));
  g.instanceCount = total;
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3);
  const blown = spots.map(() => -999);
  const uniforms: Record<string, THREE.IUniform> = {
    ...shared,
    uNow: hands.uNow,
    uStroke: hands.uStroke,
    uPush: hands.uPush,
    uReach: hands.uReach,
    uHead: { value: spots.map((a) => new THREE.Vector4(a.at[0], a.at[1], a.at[2], Number(a.r ?? 0.42))) },
    uFoot: { value: spots.map((a) => new THREE.Vector3().fromArray(a.foot as number[])) },
    uBlown: { value: blown },
  };
  const group = new THREE.Group();
  for (const depth of full ? [false, true] : [false]) {
    const m = new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: VERT(Math.max(1, spots.length)),
      fragmentShader: FRAG,
      uniforms,
      defines: depth ? { DEPTH: 1 } : {},
      side: THREE.DoubleSide,
      transparent: true,
      colorWrite: !depth,
      depthWrite: depth,
      blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor,
    });
    const mesh = new THREE.Mesh(g, m);
    mesh.frustumCulled = false;
    mesh.renderOrder = depth ? 9 : 8;
    group.add(mesh);
  }
  group.visible = spots.length > 0;
  let now = 0;
  return {
    group,
    step(t: number): void {
      now = t; // (the shader has it from the meadow)
    },
    /** Somebody blows at clock n. False while it is bare. */
    blow(n: number): boolean {
      if (!(n in blown) || now - blown[n] < AGAIN + 8) return false;
      blown[n] = now;
      return true;
    },
    dispose(): void {
      g.dispose();
      for (const m of group.children) ((m as THREE.Mesh).material as THREE.Material).dispose();
    },
  };
}
