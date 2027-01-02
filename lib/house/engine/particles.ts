/**
 * Everything small that moves by itself: what hangs in the air of a summer
 * evening, midges, spray and mist from the wave, smoke, steam, the fire, dust in
 * the lamplight, drips.
 *
 * One draw call. Each speck is a square that always faces the camera; its
 * whole life is worked out in the vertex shader from its seed and the time,
 * so nothing is stored and nothing is uploaded after the start.
 */

import * as THREE from "three";
import type { SharedUniforms } from "./baked";
import { AIR, CHANCE, HEAD } from "./glsl";

export type Spots = {
  smoke?: number[];
  steam?: number[];
  fire?: number[];
  splash?: number[];
  drip?: number[];
};

export const KIND = { pollen: 0, spray: 1, mist: 2, smoke: 3, steam: 4, fire: 5, dust: 6, splash: 7, near: 8, lip: 9, drip: 10, puff: 11, glint: 12, midge: 13 } as const;

const VERT = /* glsl */ `${HEAD}
in vec2 position; in vec4 seed; in float kind;
uniform mat4 viewMatrix, projectionMatrix; uniform float uTime, uPixel, uSurfOn; uniform vec2 uWind;
uniform vec3 uSmoke, uSteam, uFire, uSplash, uDrip; uniform vec3 uLampAt; uniform float uLampGain, uAuxGain;
uniform vec3 uSkyLight, uKeyLight; uniform vec2 uLens;   // where the lens is sharp, how fast it blurs
uniform vec4 uPuff, uGlint; uniform float uPuffSize, uNow;   // where, and when it began, by a clock that never stands still
out vec2 vP; out vec4 vCol; out float vDist; out float vSolid; out vec2 vSeed; out float vShape;
${CHANCE}
${AIR}
/** What falls on something small out there: the open sky, and the sun where it gets to. */
vec3 outdoors(vec3 p){ vec2 l = air(p); return uSkyLight * (.25 + .75 * l.y) * .75 + uKeyLight * l.x * .15; }
/** Outside the house, and over the ground. */
float outside(vec3 p){ return (1. - step(-3.3, p.x) * step(p.x, 4.4) * step(-2.6, p.z) * step(p.z, 2.32) * step(p.y, 10.3 - .9 * abs(p.x))) * (p.z < 2.3 ? smoothstep(.1, .5, p.y) : smoothstep(-1., .8, p.y)); }
float ease(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0., 1.); return t * t * (3. - 2. * t); }
const vec3 WARM = vec3(1., .70, .40);
void main(){
  int k = int(kind + .5); vec4 s = seed; float t = uTime;
  vec3 p = vec3(0.); float r = .02; vec3 col = vec3(1.); float a = 1., solid = 1., shape = 0.; vec2 stretch = vec2(1.); float spin = s.w * 6.283;
  if (k == 0) {
    // pollen and down: it hangs, rises a little, sinks a little, and goes where the breeze goes
    vec3 q = vec3(s.x + t * (.10 + .14 * s.w) * uWind.x / 30., s.y - t * (.045 * s.w - .018) / 15., s.z + t * .05 * uWind.y / 15.);
    q = fract(q);
    p = vec3(-15., -.6, -9.) + q * vec3(31., 15., 14.);
    p += vec3(sin(t * (.31 + .3 * s.x) + s.z * 40.) * .55, sin(t * (.23 + .2 * s.z) + s.y * 40.) * .35, cos(t * (.27 + .2 * s.y) + s.x * 40.) * .4);
    r = mix(.009, .026, s.w * s.w * s.w);
    vec2 l = air(p);
    // one sees it where the sun is behind it, which is to the right, and not at all
    // in the shade. And it is gold: white, it would be snowing
    a = outside(p) * ease(0., .08, q.y) * ease(1., .9, q.y) * ease(0., .05, q.x) * ease(1., .95, q.x) * l.x * mix(.2, 1., ease(-9., 5., p.x)) * (.45 + .4 * sin(t * (.9 + s.x * 1.7) + s.z * 30.));
    col = uKeyLight * vec3(1., .84, .42) * .22; solid = .6;
  } else if (k == 13) {
    // midges: three swarms, each dancing up and down over its own spot, where it is warm
    int w = int(s.w * 3.); vec3 m = w == 0 ? vec3(-9.6, 7.0, -1.2) : w == 1 ? vec3(7.0, 7.6, -1.6) : vec3(11.6, 5.6, .8);
    float q = s.x * 50.;
    m += vec3(sin(t * .21 + float(w) * 2.), sin(t * .17 + float(w)) * .5, cos(t * .19 + float(w) * 3.)) * .5;
    p = m + vec3(sin(t * (1.9 + s.y) + q) * .55 + sin(t * 5.3 + q * 3.) * .07, sin(t * (1.3 + 1.1 * s.z) + q * 2.) * .8 + sin(t * 7.1 + q) * .10, cos(t * (1.6 + s.x) + q * 1.7) * .5);
    r = .016; vec2 l = air(p); a = .75 * (.15 + .85 * l.x); col = uKeyLight * .30 * l.x + uSkyLight * .2; solid = .7;
  } else if (k == 8) {
    // a little of it right in front of the lens, far out of focus
    vec2 q = fract(s.xy + vec2(t * .009 * (1. + s.w) * uWind.x, t * .006 * (s.z - .35)));
    vec4 v = vec4((q * 2. - 1.) * 1.15, -.98, 1.);
    vP = position; vSeed = s.xy; vSolid = .35; vDist = -1.; vShape = 2.;
    // the sun is to the right
    vCol = vec4(uKeyLight * mix(.05, .16, q.x) + uSkyLight * .15, (.02 + .06 * s.z) * ease(0., .1, q.x) * ease(1., .9, q.x) * ease(0., .1, q.y) * ease(1., .9, q.y));
    v.xy += position * mix(.014, .05, s.w) * vec2(projectionMatrix[0][0] / projectionMatrix[1][1], 1.);
    gl_Position = v; return;
  } else if (k == 1 || k == 9) {
    // drops: thrown up where the lip lands, torn off along its edge
    float life = mix(.55, 1.15, s.w), n = floor(t / life + s.x * 7.), age = fract(t / life + s.x * 7.);
    vec3 h = hash31(n * 1.7 + s.y * 311.);
    float T = age * life; float z = mix(2.05, -2.05, fract(s.z + h.x));
    vec3 from, v;
    if (k == 1) { from = vec3(2.12 + (h.y - .5) * .5, 3.42, z); v = vec3((h.z - .42) * 2.6, 1.3 + 2.7 * h.x * h.y, (h.y - .5) * .9); }
    else { from = vec3(2.02 + (h.y - .5) * .22, 4.5 + h.z * .5, z); v = vec3(.25 + h.x * .8, .5 * h.y, (h.z - .5) * .4); }
    p = from + v * T + vec3(0., -4.9 * T * T * .82, 0.);
    r = mix(.006, .021, h.z * h.z * h.x + .1 * h.y); a = ease(0., .08, age) * ease(1., .7, age) * uSurfOn;
    a *= step(p.x, 3.98) * step(3.30, p.y) * step(p.z, 2.18);
    vec3 vv = v + vec3(0., -8. * T, 0.); stretch = vec2(1., 1. + min(length(vv) * .22, 1.6)); spin = atan(vv.x, vv.y);
    float d = length(uLampAt - p); col = vec3(1., .84, .64) * uLampGain * 2.1 / (1. + d * d * .5) + vec3(.06, .22, .22);
  } else if (k == 2) {
    // mist hanging over the landing
    float life = 3.4 + 2. * s.w, age = fract(t / life + s.x);
    p = vec3(2.15 + (s.y - .5) * .7 + (s.w - .3) * age * 1.1, 3.45 + age * (.5 + .6 * s.y), mix(1.9, -2., s.z));
    r = mix(.20, .62, age) * (.7 + .6 * s.w); a = .13 * ease(0., .2, age) * ease(1., .35, age) * uSurfOn; shape = 1.; solid = .5; spin += t * .1;
    float d = length(uLampAt - p); col = vec3(1., .82, .60) * uLampGain * 1.25 / (1. + d * d * .45) + vec3(.04, .16, .16);
    a *= step(p.x, 3.7);
  } else if (k == 3) {
    float life = 9., age = fract(t / life + s.x);
    vec3 w = vec3(uWind.x * .9, 0., uWind.y * .3);
    p = uSmoke + vec3((s.y - .5) * .12, age * (3.4 + s.w), (s.z - .5) * .12) + w * age * age * 3.4
      + vec3(sin(age * 5. + s.y * 6. + t * .3), 0., cos(age * 4. + s.z * 6.)) * .22 * age;
    r = mix(.08, .80, pow(age, .8)) * (.85 + .3 * s.w); a = .15 * ease(0., .06, age) * pow(1. - age, 1.5); shape = 1.; spin += t * .12 * (s.y - .5);
    col = outdoors(p);
  } else if (k == 4) {
    float life = 2.6, age = fract(t / life + s.x);
    p = uSteam + vec3((s.y - .5) * .02 + sin(age * 6. + s.y * 9. + t) * .035 * age + age * .05, age * .55, (s.z - .5) * .03);
    r = mix(.018, .13, age) * (.7 + .6 * s.w); a = .20 * ease(0., .12, age) * pow(1. - age, 1.5); shape = 1.;
    col = WARM * .85 * uLampGain + uSkyLight * .12;
  } else if (k == 5) {
    float life = .55 + .35 * s.w, age = fract(t / life + s.x);
    p = uFire + vec3((s.y - .5) * .15 * (1. - age * .7), -.05 + age * .16, .012 + s.z * .01);
    r = mix(.042, .008, age) * (.7 + .6 * s.w); a = ease(0., .15, age) * (1. - age); shape = 3.; solid = 0.;
    col = mix(vec3(6., 2.3, .55), vec3(3., .5, .06), age) * uAuxGain * .8;
  } else if (k == 6) {
    // dust, only where a lamp finds it, or the sun between the rafters
    bool up = s.w > .45; vec3 lo = up ? vec3(-2.4, 7., -1.9) : vec3(-2.3, .7, -1.8), hi = up ? vec3(2.5, 9.6, 2.) : vec3(2.3, 2.6, 2.);
    vec3 q = fract(s.xyz + vec3(sin(t * .05 + s.y * 9.) * .06, -t * .006 * (1. + s.x), cos(t * .04 + s.x * 9.) * .05));
    p = mix(lo, hi, q); r = .0055 + .005 * s.x; solid = .2;
    a = .5 * ease(0., .1, q.y) * ease(1., .9, q.y) * (.4 + .6 * sin(t * (.5 + s.x) + s.z * 30.));
    vec2 l = air(p); a *= .35 + .65 * ease(.05, .6, l.x);
    col = vec3(1., .80, .52) * 1.1 * uLampGain + uKeyLight * l.x * .22;
  } else if (k == 7) {
    float life = .5 + .3 * s.w, n = floor(t / life + s.x * 5.), age = fract(t / life + s.x * 5.); vec3 h = hash31(n * 2.3 + s.y * 97.);
    float T = age * life; vec3 v = vec3((h.x - .35) * 1.5, .7 + 1.5 * h.y, (h.z - .5) * 1.7);
    p = uSplash + vec3((h.y - .5) * .14, .02, (h.z - .5) * .32) + v * T + vec3(0., -4.9 * T * T, 0.);
    r = mix(.007, .020, h.x * h.y); a = ease(0., .1, age) * ease(1., .6, age) * .9; stretch = vec2(1., 1.5); spin = v.x;
    col = outdoors(p) * 1.5 + vec3(.05, .22, .20) * uAuxGain;
  } else if (k == 10) {
    float life = 2.4, age = fract(t / life + s.x); float T = max(age - .45, 0.) * life;
    p = uDrip + vec3(0., -4.9 * T * T, 0.); r = .012; stretch = vec2(1., 1. + T * 5.); spin = 0.;
    a = step(-3.1, p.y) * ease(0., .4, age); col = vec3(.8, .75, .6) * uAuxGain;
  } else if (k == 11) {
    // a small cloud, once: steam from the whistle, dust under the hare
    float age = (uNow - uPuff.w) / mix(.7, 1.3, s.w);
    if (age > 0. && age < 1.) {
      float go = 1. - exp(-3.4 * age); vec3 d = normalize(vec3(s.x - .5, .25 + s.y * .6, s.z - .5));
      p = uPuff.xyz + d * go * uPuffSize * 1.5 + vec3(.02, .55, 0.) * age * uPuffSize * 2.;
      r = uPuffSize * mix(.35, 1., go) * (.7 + .6 * s.w); a = .42 * ease(0., .08, age) * pow(1. - age, 1.5); shape = 1.; spin += t * (s.y - .5);
      col = outdoors(p) + WARM * .15;
    } else a = 0.;
  } else if (k == 12) {
    // something in the ground has caught the light
    float age = (uNow - uGlint.w) / .85;
    if (age > 0. && age < 1.) {
      float g = sin(age * 3.14159); p = uGlint.xyz; r = .17 * g; spin = .35 + age * .7; a = g; shape = 4.; solid = 0.;
      col = vec3(1., .88, .62) * 2.6;
    } else a = 0.;
  }
  if (a <= .001) { gl_Position = vec4(2., 2., 2., 1.); return; }
  vec4 v = viewMatrix * vec4(p, 1.); vDist = -v.z;
  if (k == 0 || k == 13) {
    // the lens again: what is out of focus is a wide, faint disc
    float wide = 1. + abs(vDist - uLens.x) * uLens.y; r *= wide; a /= pow(wide, 1.55); vP = position;
    if (wide > 2.2) shape = 2.;
  }
  // never thinner than a pixel: fade instead of flicker
  float px = r * projectionMatrix[1][1] / vDist * uPixel; float least = shape == 1. ? 0. : .85;
  if (px < least) { a *= (px * px) / (least * least); r *= least / max(px, 1e-4); }
  float c = cos(spin), n = sin(spin); vec2 q = position * stretch; q = vec2(c * q.x + n * q.y, -n * q.x + c * q.y);
  v.xy += q * r;
  vP = position; vSeed = s.xy; vCol = vec4(col, a); vSolid = solid; vShape = shape;
  gl_Position = projectionMatrix * v;
}
`;

const FRAG = /* glsl */ `${HEAD}
in vec2 vP; in vec4 vCol; in float vDist; in float vSolid; in vec2 vSeed; in float vShape;
layout(location = 0) out vec4 outColor; uniform sampler2D uFoam, uBehind; uniform vec2 uRes; uniform float uTime;
void main(){
  float d = length(vP); if (d > 1.) discard;
  float a; int shape = int(vShape + .5);   // the same at all four corners, and still not always a whole number between them
  if (shape == 1) {
    // smoke and mist: torn, never round (the streaks, both ways: the other two have an edge where they repeat)
    float n = texture(uFoam, vP * .16 + vSeed * 7. + vec2(0., -uTime * .012), 2.5).g * .6 + textureLod(uFoam, vP.yx * .30 + vSeed * 3., 3.).g * .6;
    a = smoothstep(1., .05, d + (n - .5) * .7);
  } else if (shape == 2) a = smoothstep(1., .72, d) * (.75 + .25 * smoothstep(.4, .95, d));
  else if (shape == 3) a = smoothstep(1., .0, d);
  else if (shape == 4) { vec2 q = abs(vP); a = (1. - d) * (1. - d) * (exp(-q.x * 30.) + exp(-q.y * 30.)) + exp(-d * d * 90.); }
  else a = smoothstep(1., .35, d);
  if (vDist > 0. && shape == 1) {
    float wall = texture(uBehind, gl_FragCoord.xy / uRes).a;
    a *= clamp((wall - vDist) * 2.2, 0., 1.);
  }
  a *= vCol.a;
  outColor = vec4(vCol.rgb * a, a * vSolid);
}
`;

/** The drop in the cellar: seconds between two, and how long one hangs before it falls. */
export const DRIP = { every: 2.4, hangs: 0.45, floor: -3.1 } as const;

export function createParticles(shared: SharedUniforms, look: Record<string, THREE.IUniform>, spots: Spots, full: boolean) {
  const plan: [number, number][] = [
    [KIND.pollen, full ? 900 : 320],
    [KIND.midge, full ? 66 : 30],
    [KIND.near, full ? 22 : 9],
    [KIND.spray, full ? 620 : 240],
    [KIND.lip, full ? 260 : 100],
    [KIND.mist, full ? 34 : 14],
    [KIND.smoke, spots.smoke ? 40 : 0],
    [KIND.steam, spots.steam ? 14 : 0],
    [KIND.fire, spots.fire ? 16 : 0],
    [KIND.dust, full ? 200 : 60],
    [KIND.splash, spots.splash ? (full ? 90 : 40) : 0],
    [KIND.drip, spots.drip ? 1 : 0],
    [KIND.puff, 14],
    [KIND.glint, 1],
  ];
  // big soft things first, so that drops land on top of the mist
  plan.sort((a, b) => Number(b[0] === KIND.mist || b[0] === KIND.smoke) - Number(a[0] === KIND.mist || a[0] === KIND.smoke));
  const total = plan.reduce((n, p) => n + p[1], 0);
  const seeds = new Float32Array(total * 4);
  const kinds = new Float32Array(total);
  let i = 0;
  // the same sky every time: a small generator with a fixed start
  let state = 20261231;
  const rnd = () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 4294967296;
  };
  for (const [kind, n] of plan)
    for (let k = 0; k < n; k++, i++) {
      kinds[i] = kind;
      for (let c = 0; c < 4; c++) seeds[i * 4 + c] = rnd();
      if (kind === KIND.drip) seeds[i * 4] = 0; // it falls on the beat: it can be heard (DRIP)
      if (kind === KIND.smoke) seeds[i * 4] = (k + 0.6 * seeds[i * 4]) / n; // one after the other: left to chance it goes up in lumps
    }
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 1, -1, 1, 1, -1, 1], 2));
  g.setIndex([0, 1, 2, 0, 2, 3]);
  g.setAttribute("seed", new THREE.InstancedBufferAttribute(seeds, 4));
  g.setAttribute("kind", new THREE.InstancedBufferAttribute(kinds, 1));
  g.instanceCount = total;
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 1e3); // two numbers per corner: three cannot measure it
  const v3 = (a?: number[]) => ({ value: new THREE.Vector3(...((a ?? [0, -50, 0]) as [number, number, number])) });
  const uniforms: Record<string, THREE.IUniform> = {
    ...shared,
    ...look,
    uPixel: { value: 500 },
    uLens: { value: new THREE.Vector2(20, 0.1) },
    uSurfOn: { value: 1 },
    uWind: { value: new THREE.Vector2(1, 0.4) },
    uSmoke: v3(spots.smoke),
    uSteam: v3(spots.steam),
    uFire: v3(spots.fire),
    uSplash: v3(spots.splash),
    uDrip: v3(spots.drip),
    uPuff: { value: new THREE.Vector4(0, -50, 0, -100) },
    uPuffSize: { value: 0.1 },
    uNow: { value: 0 },
    uGlint: { value: new THREE.Vector4(0, -50, 0, -100) },
    uLampAt: { value: new THREE.Vector3(2.45, 5.55, -0.75) },
    uLampGain: { value: 1 },
    uAuxGain: { value: 1 },
  };
  const m = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    uniforms,
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  mesh.renderOrder = 10;
  return {
    mesh,
    uniforms,
    /** One small cloud at a time is enough: the last one asked for is the one seen. */
    puff(at: THREE.Vector3, size: number, now: number): void {
      (uniforms.uPuff.value as THREE.Vector4).set(at.x, at.y, at.z, now);
      uniforms.uPuffSize.value = size;
    },
    glint(at: THREE.Vector3, now: number): void {
      (uniforms.uGlint.value as THREE.Vector4).set(at.x, at.y, at.z, now);
    },
  };
}
