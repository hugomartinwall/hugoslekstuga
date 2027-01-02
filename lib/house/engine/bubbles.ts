/**
 * Soap bubbles. Somebody on the roof blows them. They go where the breeze goes,
 * and last until they come to something, or until somebody touches them.
 *
 * There are never many, so each is moved here, one by one; what one looks like
 * is the shader's business. A bubble is hardly there at all: it is the garden
 * mirrored in its skin, once in front and once upside down in the back, in the
 * colours of a film thinner than light is long.
 */

import * as THREE from "three";
import type { SharedUniforms } from "./baked";
import { AIR, GARDEN, HEAD } from "./glsl";
import { clamp, drift, gust } from "./motion";

const MOST = { full: 26, light: 14 };
/** Seconds that are left of one when it has burst. */
const BURST = 0.34;

const VERT = /* glsl */ `${HEAD}
in vec2 position; in vec4 spot, state;   // where, how large; seconds old, seconds since it burst (or less than nothing), a number of its own
uniform mat4 viewMatrix, projectionMatrix;
out vec2 vP; out vec3 vAt; out vec4 vState; out vec2 vLight;
${AIR}
void main(){
  vec4 v = viewMatrix * vec4(spot.xyz, 1.);
  // fresh from the wand it still shakes
  float shake = .16 * exp(-state.x * 1.1) * sin(state.x * 9. + state.z * 6.) + .012 * sin(state.x * 3.1 + state.z * 9.);
  float r = spot.w * (state.y >= 0. ? 1.5 : 1.04);
  v.xy += position * r * vec2(1. + shake, 1. - shake);
  vP = position * (state.y >= 0. ? 1.5 : 1.04); vAt = spot.xyz; vState = state; vLight = air(spot.xyz);
  gl_Position = spot.w > 0. ? projectionMatrix * v : vec4(2., 2., 2., 1.);
}
`;

const FRAG = /* glsl */ `${HEAD}
in vec2 vP; in vec3 vAt; in vec4 vState; in vec2 vLight; layout(location = 0) out vec4 outColor;
uniform mat4 viewMatrix; uniform vec3 cameraPosition, uKeyLight, uKeyDir, uSkyLight;
${GARDEN}
/** The garden all round, and over it the open sky. */
vec3 mirrored(vec3 R){ return garden(R) + uSkyLight * (.12 + .75 * smoothstep(-.05, .75, R.y)); }
void main(){
  float d = length(vP);
  if (vState.y >= 0.) {
    // it has burst: a ring of drops, and nothing
    float age = vState.y / ${BURST.toFixed(2)}, a = atan(vP.y, vP.x), ring = 1. + .30 * age;
    float drops = smoothstep(.55, .95, sin(a * 17. + vState.z * 40. + sin(a * 5.) * 2.) * .5 + .5);
    float k = drops * smoothstep(.075, .0, abs(d - ring * (.97 + .05 * sin(a * 29.)))) * (1. - age) * (1. - age);
    if (k < .01) discard;
    vec3 c = uKeyLight * vLight.x * .30 + uSkyLight * .8;
    outColor = vec4(c * k, k * .5); return;
  }
  if (d > 1.) discard;
  float z = sqrt(1. - d * d); mat3 back = transpose(mat3(viewMatrix));
  vec3 n = back * vec3(vP, z), m = back * vec3(-vP, z), V = normalize(cameraPosition - vAt);
  float F = .055 + .945 * pow(1. - z, 2.1);
  // the skin is thin on top and runs down; the colours go round in it
  float skin = .30 + .42 * (.5 - vP.y * .5) + .09 * sin(vP.x * 4.3 + vState.x * .7 + vState.z * 20.) + .06 * sin(vP.y * 7. - vState.x * .9 + vP.x * 3.);
  float way = skin * sqrt(1. - (1. - z * z) * .565) * 2.66;
  vec3 film = .5 - .5 * cos(6.2832 * way / vec3(.650, .532, .450));
  film = max(mix(vec3(dot(film, vec3(.33))), film, 1.5) * 1.9 + .12, 0.);
  vec3 c = (mirrored(reflect(-V, n)) + mirrored(reflect(-V, m)) * .6) * film * F;
  // the sun in it, and the sun in its far wall
  vec3 H = normalize(V + uKeyDir);
  c += uKeyLight * vLight.x * (pow(max(dot(n, H), 0.), 260.) * 2. + pow(max(dot(m, H), 0.), 200.) * .7);
  // and the light that goes along in the skin and comes out at its edge
  c += uKeyLight * vLight.x * film * .07 * pow(1. - z, 1.5) * (.5 + .5 * dot(vP, normalize(vec2(.8, .35))));
  float a = clamp(F * .5, 0., 1.);
  #ifdef DEPTH
  if (max(a, dot(c, vec3(.3))) < .22) discard;
  #endif
  outColor = vec4(c, a);
}
`;

type Bubble = { p: THREE.Vector3; v: THREE.Vector3; r: number; age: number; life: number; burst: number; n: number; on: boolean };

export type Bubbles = ReturnType<typeof createBubbles>;

export function createBubbles(shared: SharedUniforms, full: boolean) {
  const most = full ? MOST.full : MOST.light;
  const all: Bubble[] = Array.from({ length: most }, () => ({ p: new THREE.Vector3(), v: new THREE.Vector3(), r: 0, age: 0, life: 0, burst: -1, n: 0, on: false }));
  const spot = new THREE.InstancedBufferAttribute(new Float32Array(most * 4), 4);
  const state = new THREE.InstancedBufferAttribute(new Float32Array(most * 4), 4);
  spot.setUsage(THREE.DynamicDrawUsage);
  state.setUsage(THREE.DynamicDrawUsage);
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 1, -1, 1, 1, -1, 1], 2));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  g.setAttribute("spot", spot);
  g.setAttribute("state", state);
  g.instanceCount = most;
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3);
  const make = (depth: boolean) =>
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3,
      vertexShader: VERT,
      fragmentShader: FRAG,
      uniforms: { ...shared },
      defines: depth ? { DEPTH: 1 } : {},
      transparent: true,
      colorWrite: !depth,
      depthWrite: depth,
      blending: THREE.CustomBlending,
      blendSrc: THREE.OneFactor,
      blendDst: THREE.OneMinusSrcAlphaFactor,
    });
  const group = new THREE.Group();
  // and once more without a colour, for the lens: it should know how near the rim is
  for (const depth of full ? [false, true] : [false]) {
    const mesh = new THREE.Mesh(g, make(depth));
    mesh.frustumCulled = false;
    mesh.renderOrder = depth ? 13 : 12;
    group.add(mesh);
  }
  let count = 0;
  let any = false;
  const to = new THREE.Vector3();
  const rnd = (n: number) => {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
  };
  function write(): void {
    all.forEach((b, i) => {
      spot.setXYZW(i, b.p.x, b.p.y, b.p.z, b.on ? b.r * Math.min(1, 0.15 + b.age * 5) : 0);
      state.setXYZW(i, b.age, b.burst, b.n, 0);
    });
    spot.needsUpdate = state.needsUpdate = true;
  }
  write();
  return {
    group,
    /** n of them leave the wand at `at`, blown toward `way`. */
    blow(at: THREE.Vector3, n: number, way?: THREE.Vector3): void {
      for (let i = 0; i < n; i++) {
        // when there are enough, the oldest makes room
        const b = all.find((x) => !x.on) ?? all.reduce((p, q) => (q.age > p.age ? q : p));
        const k = ++count;
        b.on = true;
        b.age = -i * 0.16;
        b.burst = -1;
        b.n = rnd(k);
        b.life = 11 + 9 * rnd(k + 0.3);
        b.r = 0.1 + 0.24 * rnd(k + 0.7) ** 1.6;
        b.p.copy(at);
        b.v.set(-0.5, 0.55, 0.55);
        if (way) b.v.copy(way).normalize().multiplyScalar(1.1);
        b.v.x += (rnd(k + 0.1) - 0.5) * 0.7;
        b.v.y += (rnd(k + 0.2) - 0.3) * 0.5;
        b.v.z += (rnd(k + 0.4) - 0.4) * 0.5;
      }
      any = true;
    },
    step(dt: number, t: number): void {
      if (!any) return;
      any = false;
      const wind = 0.34 + 0.4 * gust(t);
      for (const b of all) {
        if (!b.on) continue;
        any = true;
        b.age += dt;
        if (b.burst >= 0) {
          b.burst += dt;
          if (b.burst > BURST) b.on = false;
          continue;
        }
        if (b.age < 0) continue; // still in the wand
        const s = b.n * 40;
        // small ones rise, large ones sink
        to.set(wind + 0.25 * drift(t * 0.5, s), 0.16 - b.r * 0.45 + 0.16 * drift(t * 0.43, s + 3), 0.12 * drift(t * 0.37, s + 7));
        // they come round to the front of the house, where one sees them
        if (b.p.x > -5 && b.p.x < 5.5 && b.p.y < 11.8) to.z += clamp(3.4 - b.p.z, -0.3, 1) * 0.5;
        b.v.lerp(to, 1 - Math.exp(-dt * 0.9));
        b.p.addScaledVector(b.v, dt);
        if (b.age > b.life || b.p.y < 0.25 || b.p.x > 15 || b.p.x < -16 || b.p.y > 15) b.burst = 0;
      }
      write();
    },
    /** What a hand, or the pointer, runs into bursts. Where the first one was. */
    touch(ray: THREE.Ray, slack: number): THREE.Vector3 | null {
      if (!any) return null;
      let hit: Bubble | null = null;
      for (const b of all) {
        if (!b.on || b.burst >= 0 || b.age < 0.25) continue;
        if (ray.distanceToPoint(b.p) > b.r + slack) continue;
        b.burst = 0;
        hit ??= b;
      }
      return hit && hit.p;
    },
    dispose(): void {
      g.dispose();
      for (const m of group.children) ((m as THREE.Mesh).material as THREE.Material).dispose();
    },
  };
}
