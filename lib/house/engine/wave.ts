/**
 * The water in the surfing room.
 *
 * Two meshes read the same table (wave-shape.ts): the surface, and the clean
 * front face where the house is cut open and the water with it. They are
 * drawn twice. First only their distances, added up: far sides plus, near
 * sides minus, which leaves exactly how much water each pixel looks through.
 * Then for real, with that thickness deciding how the light is swallowed,
 * scattered and let through: a thin lip glows, a deep body goes dark green.
 */

import * as THREE from "three";
import { blackCubeTexture, blackTexture, type RoomUniforms, type SharedUniforms } from "./baked";
import { HEAD } from "./glsl";
import { CALM, ROOM, TABLE_S, TABLE_U, U_TIP, waveTable } from "./wave-shape";

const SHAPE = /* glsl */ `
uniform sampler2D uTable; uniform float uTime, uAwake, uTilt;
const vec2 TS = vec2(${TABLE_U}., ${TABLE_S}.);
vec4 table(float u, float stage){
  vec2 p = vec2(clamp(u, 0., 1.) * (TS.x - 1.), clamp(stage / 4., 0., 1.) * (TS.y - 1.));
  vec2 i = min(floor(p), TS - 2.), f = p - i; ivec2 c = ivec2(i);
  return mix(mix(texelFetch(uTable, c, 0), texelFetch(uTable, c + ivec2(1, 0), 0), f.x),
             mix(texelFetch(uTable, c + ivec2(0, 1), 0), texelFetch(uTable, c + ivec2(1, 1), 0), f.x), f.y);
}
float ease(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0., 1.); return t * t * (3. - 2. * t); }
float h12(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float wob(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(h12(i), h12(i + vec2(1, 0)), f.x), mix(h12(i + vec2(0, 1)), h12(i + vec2(1, 1)), f.x), f.y) - .5; }
// how far the wave has come at depth v (0 the cut, 1 the back wall)
float stageAt(float v, float t){
  float barrel = 2.80 + .22 * ease(0., .30, v) + .82 * pow(ease(.42, 1., v), 1.4)
               + .075 * sin(t * .55 - v * 2.6) + .03 * sin(t * 1.31 + v * 7.);
  float pool = .42 + .34 * sin(t * .8 - v * 1.7) * sin(t * .37);
  return mix(pool, barrel, uAwake);
}
vec3 waveAt(float u, float v, float t, out vec4 info){
  float st = stageAt(v, t);
  vec4 q = table(u, st);
  float a = q.z;                                       // distance from the tip
  float body = ease(0., .16, u) * ease(1., .74, u);    // the walls stay put
  float high = clamp((q.y - .5) / 2.4, 0., 1.) * uAwake;
  vec2 p = q.xy;
  p.x += body * (.05 * sin(t * .5 + v * 2.2) + .025 * sin(t * 1.1 - v * 6.) * high);
  p.y += body * high * (.045 * sin(t * .62 + v * 1.8) + .03 * sin(t * 1.7 - v * 9.));
  // the falling edge is never straight
  float lip = exp(-abs(a) * 3.2) * uAwake * step(2., st);
  float z = mix(${ROOM.front.toFixed(1)}, ${ROOM.back.toFixed(1)}, v);
  float n1 = wob(vec2(z * 2.3 + 7., t * .7)), n2 = wob(vec2(z * 6.1, t * 1.3 + 9.)), n3 = wob(vec2(z * 17., t * 2.3));
  p.y += lip * (.34 * n1 + .22 * n2 + .13 * n3);
  p.x += lip * (.16 * n2 + .05 * n3);
  // chop on calm water, and the slope the house's turning gives it
  float calm = (1. - high) * ease(1.6, .7, q.y);
  p.y += calm * (.016 * sin(p.x * 5.2 - t * 2.1 + z * 2.) + .012 * sin(z * 6.1 + t * 1.7 - p.x * 2.3)
       + .007 * sin(p.x * 13. + z * 9. + t * 3.3)) * (1. + uAwake * .8);
  p.y += uTilt * (p.x - .55) * .5 * (1. - high * .6);
  info = vec4(a, q.w, st, q.y);
  return vec3(p.x, ${ROOM.floor.toFixed(2)} + max(p.y, .02), z);
}
`;

const VERT = /* glsl */ `${HEAD}
in vec4 position;          // u, v, how far down (0 surface, 1 floor), across the sheet 0..1
in vec3 pair;              // the u on the other side of a thin sheet, 0/1 use it, 1 on the cut face
uniform mat4 viewMatrix, projectionMatrix;
${SHAPE}
out vec3 vWorld, vNormalW, vAlong; out vec4 vInfo; out vec3 vCut; out float vDist; out vec2 vUV;
void main(){
  float t = uTime; vec4 info, i2;
  vec3 p = waveAt(position.x, position.y, t, info);
  vec3 n = vec3(0., 0., 1.), along = vec3(1., 0., 0.); float edge = 0.;
  if (pair.z < .5) {
    float e = .5 / 255.;
    vec3 a = waveAt(position.x - e, position.y, t, i2), b = waveAt(position.x + e, position.y, t, i2);
    vec3 c = waveAt(position.x, position.y - .006, t, i2), d = waveAt(position.x, position.y + .006, t, i2);
    if (position.y < .003) c = p + (p - d) * vec3(1., 1., 1.);
    along = normalize(b - a); n = normalize(cross(b - a, d - c));
  } else {
    if (pair.y > .5) {
      vec3 q = waveAt(pair.x, position.y, t, i2);
      p = mix(p, q, position.w); info = mix(info, i2, position.w);
    }
    p.y = mix(p.y, ${ROOM.floor.toFixed(2)}, position.z);
    edge = 9.; vec3 last = waveAt(0., position.y, t, i2);
    for (int i = 1; i <= 64; i++) {
      vec3 q = waveAt(float(i) / 64., position.y, t, i2); vec2 ab = q.xy - last.xy, ap = p.xy - last.xy;
      edge = min(edge, length(ap - ab * clamp(dot(ap, ab) / max(dot(ab, ab), 1e-6), 0., 1.))); last = q;
    }
  }
  vWorld = p; vNormalW = n; vAlong = along; vInfo = info; vCut = vec3(pair.z, edge, 0.); vUV = position.xy;
  vec4 view = viewMatrix * vec4(p, 1.); vDist = -view.z;
  gl_Position = projectionMatrix * view;
}
`;

const DEPTH_FRAG = /* glsl */ `${HEAD}
in float vDist; layout(location = 0) out vec4 outColor;
uniform sampler2D uBehind; uniform vec2 uThickRes;
void main(){
  float wall = texture(uBehind, gl_FragCoord.xy / uThickRes).a;
  if (vDist > wall) discard;
  outColor = gl_FrontFacing ? vec4(-vDist, 1., 0., 0.) : vec4(vDist, -1., 0., 0.);
}
`;

const FRAG = /* glsl */ `${HEAD}
in vec3 vWorld, vNormalW, vAlong; in vec4 vInfo; in vec3 vCut; in float vDist; in vec2 vUV;
layout(location = 0) out vec4 outColor;
uniform vec3 cameraPosition; uniform mat4 viewMatrix;
uniform sampler2D uBehind, uThick, uFoam, uRipple; uniform vec2 uRes;
uniform samplerCube uEnv; uniform float uEnvGain; uniform vec3 uBoxMin, uBoxMax, uBoxAt;
uniform vec3 uLampPos; uniform float uLampGain, uTime, uAwake;
uniform vec3 uSkyLight;
float ease(float a, float b, float x){ float t = clamp((x - a) / (b - a), 0., 1.); return t * t * (3. - 2. * t); }
vec3 room(vec3 p, vec3 R, float lod){
  vec3 inv = 1. / (R + sign(R) * 1e-4 + 1e-6);
  vec3 a = (uBoxMax - p) * inv, b = (uBoxMin - p) * inv; vec3 m = max(a, b);
  float d = min(min(m.x, m.y), m.z);
  return textureLod(uEnv, p + R * max(d, .01) - uBoxAt, lod).rgb * uEnvGain;
}
void main(){
  vec2 scr = gl_FragCoord.xy / uRes;
  vec3 V = normalize(cameraPosition - vWorld);
  vec3 N = normalize(vNormalW); float cut = vCut.x;
  if (dot(N, V) < 0.) N = -N;
  float arc = vInfo.x, sheet = vInfo.y, st = vInfo.z, z = vWorld.z, t = uTime;
  float high = ease(.55, 1.6, vWorld.y - ${ROOM.floor.toFixed(2)});
  float inside = ease(-.05, .25, arc);
  float back = ease(.45, 1., vUV.y);

  // the water runs: up the inside of the tube, over, and down the lip; down
  // the back it runs away from the crest
  float speed = mix(.35, 1.55, uAwake * max(high, .35));
  float toTip = ease(-1.5, -.7, arc) * (1. - inside);
  float f1 = arc + t * speed, f2 = arc - t * speed;
  vec3 r1 = texture(uRipple, vec2(z * .55, f1 * .30)).xyz * 2. - 1.;
  vec3 r2 = texture(uRipple, vec2(z * .55, f2 * .30)).xyz * 2. - 1.;
  vec3 r3 = texture(uRipple, vec2(z * 1.7 + .3, f1 * .75 + .1)).xyz * 2. - 1.;
  vec2 rip = mix(r1.xy, r2.xy, toTip) * .8 + r3.xy * .55;
  // grooves drawn out along the flow
  float gx = texture(uFoam, vec2(z * .85, f1 * .055)).g - texture(uFoam, vec2(z * .85 + .012, f1 * .055)).g;
  vec3 along = normalize(vAlong), side = vec3(0., 0., -1.);
  vec3 Nd = N;
  if (cut < .5) Nd = normalize(N + (along * rip.y + side * rip.x) * mix(.16, .30, high) + side * gx * .55 * high * uAwake);
  else Nd = normalize(N + vec3(r3.xy * .02, 0.));

  // how much water is in the way
  vec4 th = texture(uThick, scr);
  vec4 straight = texture(uBehind, scr);
  float T = clamp(th.r + max(th.g, 0.) * straight.a, 0., 9.);
  vec3 nv = mat3(viewMatrix) * Nd;
  vec2 off = -nv.xy * .055 * min(T, 1.2) * (cut > .5 ? .35 : 1.);
  off *= 14. / max(vDist, 4.);
  vec4 bent = texture(uBehind, scr + off);
  if (bent.a < vDist) bent = straight;
  vec3 through = bent.rgb * exp(-vec3(2.1, .60, .52) * T);

  // light on its way through the water
  vec3 toL = uLampPos - vWorld; float dl = length(toL); vec3 L = toL / dl;
  float lampAt = uLampGain * 1.25 / (1. + dl * dl * .30);
  float skin = exp(-sheet * 1.9);
  float behind = pow(clamp(dot(-V, L) * .5 + .5, 0., 1.), 2.);
  vec3 glow = vec3(.05, .50, .43) * lampAt * (.05 + skin * (.22 + .95 * behind));
  vec3 deep = vec3(.0015, .030, .042), bright = vec3(.014, .235, .225);
  float milk = 1. - exp(-T * 1.9);
  float down = ease(-.2, 2.6, vWorld.y - ${ROOM.floor.toFixed(2)});
  // shafts of lamplight, fanning out from the lamp through the body
  float ang = atan(vWorld.y - uLampPos.y, vWorld.x - uLampPos.x);
  float shaft = texture(uFoam, vec2(ang * 1.9, t * .013)).g * texture(uFoam, vec2(ang * 3.3 + .4, -t * .017)).g;
  vec3 scatter = mix(bright, deep, ease(.05, 2.4, T)) * (.34 + lampAt * 1.2) * mix(.45, 1.15, down) * (.62 + 1.5 * shaft) * (.55 + .5 * uAwake);
  vec3 body = through + scatter * milk + glow * (1. - exp(-T * 3.4)) * mix(.35, 1., high);

  // what it mirrors
  // (a ripple that leans away from the eye is hidden behind the one before it.
  // Left in, every one of them would be a bright dot of wallpaper)
  float edgeOn = dot(Nd, V);
  if (edgeOn < .22) Nd = normalize(Nd + V * (.22 - edgeOn));
  float NV = clamp(dot(Nd, V), 0., 1.);
  float F = .02 + .98 * pow(1. - NV, 5.);
  vec3 R = reflect(-V, Nd);
  vec3 mirror = room(vWorld, R, 1.2);
  vec3 H = normalize(L + V); float nh = max(dot(Nd, H), 0.);
  float spark = pow(nh, 900.) * 26. + pow(nh, 120.) * 1.5;
  vec3 col = mix(body, mirror, F * (cut > .5 ? .7 : 1.));
  col += vec3(1., .80, .52) * spark * uLampGain * .9 * ease(9., 1., dl);

  // foam
  vec2 fz = vec2(z * .50, f1 * .34), fy = vec2(z * .50, f2 * .34);
  vec3 lace = mix(texture(uFoam, fz).rgb, texture(uFoam, fy).rgb, toTip);
  vec3 lace2 = texture(uFoam, vec2(z * 1.25 + .4, f1 * .80 + .2)).rgb;
  float streak = texture(uFoam, vec2(z * .62 + .11, f1 * .060)).g;
  float web = max(lace.r, lace2.r * .8);
  float amount = 0.;
  amount += exp(-abs(arc) * 4.2) * 1.15;                                   // the lip's edge
  amount += (1. - inside) * ease(-1.35, -.1, arc) * .50;                   // the outside of the lip
  float from = (vWorld.x - 2.28) / .42, hit = exp(-from * from) * (1. - high) * ease(2.6, 3.1, st);
  amount += hit * 1.25;                                                     // where it lands
  amount += (1. - high) * .16 + back * .55 * high + back * (1. - high) * .5;
  amount += inside * high * ease(.52, .78, streak) * .60;                  // lines drawn up the face
  amount += exp(-min(abs(vWorld.x - ${ROOM.x0.toFixed(1)}), abs(${ROOM.x1.toFixed(1)} - vWorld.x)) * 5.) * .35;
  amount *= mix(.30, 1., uAwake);
  float edge = 1.02 - amount;
  float cover = ease(edge, edge + .34, web + (lace.b - .5) * .30 * ease(.3, .9, amount) + amount * .22);
  cover = max(cover, ease(.95, 1.45, amount + (lace2.g - .5) * .8));
  cover *= 1. - .70 * ease(.05, -.12, arc) * (1. - ease(.30, .70, web));  // what falls is clear water with lace on it: one sees him through it
  if (cut > .5) cover = exp(-vCut.y * 26.) * .42 * (.5 + lace2.r);
  float lam = clamp(dot(N, L) * .55 + .45, 0., 1.);
  vec3 white = vec3(.93, .97, .95) * (vec3(1., .86, .70) * lampAt * lam * 1.15 + vec3(.05, .11, .11) * (.4 + uAwake) + glow * .35 + uSkyLight * .2 * ease(-1.5, 2.2, vWorld.z));
  white *= .72 + .42 * lace.b;
  col = mix(col, white, clamp(cover, 0., 1.) * .93);

  // the cut face: a bright line of light along its rim
  if (cut > .5) col += vec3(.30, .95, .88) * (.10 + lampAt * .42) * (exp(-vCut.y * 46.) * .62 + exp(-vCut.y * 6.) * .10);
  outColor = vec4(col, 1.);
}
`;

function surfaceGeometry(nu: number, nv: number): THREE.BufferGeometry {
  const pos: number[] = [];
  const pair: number[] = [];
  const index: number[] = [];
  for (let j = 0; j <= nv; j++)
    for (let i = 0; i <= nu; i++) {
      pos.push(i / nu, j / nv, 0, 0);
      pair.push(0, 0, 0);
    }
  const w = nu + 1;
  for (let j = 0; j < nv; j++)
    for (let i = 0; i < nu; i++) {
      const a = j * w + i;
      index.push(a, a + 1, a + w, a + 1, a + w + 1, a + w);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 4));
  g.setAttribute("pair", new THREE.Float32BufferAttribute(pair, 3));
  g.setIndex(index);
  return g;
}

/** The face where the house, and the wave, are cut. */
function cutGeometry(): THREE.BufferGeometry {
  const pos: number[] = [];
  const pair: number[] = [];
  const index: number[] = [];
  const U = (i: number) => i / 30;
  // the lip and the roof of the tube: thin, so stitched from skin to skin
  const n = 56;
  const across = 4;
  for (let k = 0; k <= n; k++) {
    const f = k / n;
    const top = U_TIP + (U(5) - U_TIP) * f;
    const under = U_TIP + (U(21) - U_TIP) * f;
    for (let a = 0; a <= across; a++) {
      pos.push(top, 0, 0, a / across);
      pair.push(under, 1, 1);
    }
  }
  const w = across + 1;
  for (let k = 0; k < n; k++)
    for (let a = 0; a < across; a++) {
      const p = k * w + a;
      index.push(p, p + w, p + 1, p + 1, p + w, p + w + 1);
    }
  // the body and the calm water: straight down to the floor. Each column
  // starts on the surface, or on the line where the stitched part ends
  const cols: [number, number, number][] = [];
  for (let k = 0; k <= 40; k++) cols.push([U(5) * (k / 40), 0, 0]);
  for (let k = 1; k < 10; k++) cols.push([U(5), U(21), k / 10]);
  for (let k = 0; k <= 60; k++) cols.push([U(21) + (1 - U(21)) * (k / 60), 0, 0]);
  const down = 6;
  const base = pos.length / 4;
  for (const [u, other, k] of cols)
    for (let a = 0; a <= down; a++) {
      pos.push(u, 0, Math.pow(a / down, 1.6), k);
      pair.push(other, k > 0 ? 1 : 0, 1);
    }
  const h = down + 1;
  for (let k = 0; k < cols.length - 1; k++)
    for (let a = 0; a < down; a++) {
      const p = base + k * h + a;
      index.push(p, p + 1, p + h, p + 1, p + h + 1, p + h);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 4));
  g.setAttribute("pair", new THREE.Float32BufferAttribute(pair, 3));
  g.setIndex(index);
  return g;
}

export type Wave = {
  /** Drawn first, into the thickness target, with additive blending. */
  thickness: THREE.Scene;
  /** Drawn for real, over the finished room. */
  water: THREE.Scene;
  uniforms: Record<string, THREE.IUniform>;
  dispose: () => void;
};

export function createWave(shared: SharedUniforms, room: RoomUniforms, foam: THREE.Texture, ripple: THREE.Texture, fine: boolean): Wave {
  const table = new THREE.DataTexture(waveTable(), TABLE_U, TABLE_S, THREE.RGBAFormat, THREE.FloatType);
  table.needsUpdate = true;
  const uniforms: Record<string, THREE.IUniform> = {
    ...shared,
    ...room,
    uTable: { value: table },
    uFoam: { value: foam },
    uRipple: { value: ripple },
    uBehind: { value: blackTexture() },
    uThick: { value: blackTexture() },
    uThickRes: { value: new THREE.Vector2(1, 1) },
    uRes: { value: new THREE.Vector2(1, 1) },
    uAwake: { value: 1 },
    uTilt: { value: 0 },
  };
  uniforms.uEnv = room.uEnv ?? { value: blackCubeTexture() };
  const depth = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: DEPTH_FRAG,
    uniforms,
    side: THREE.DoubleSide,
    depthTest: false,
    depthWrite: false,
    transparent: true,
    blending: THREE.CustomBlending,
    blendEquation: THREE.AddEquation,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
    blendSrcAlpha: THREE.OneFactor,
    blendDstAlpha: THREE.OneFactor,
  });
  const skin = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: FRAG,
    uniforms,
    side: THREE.DoubleSide,
  });
  const surface = surfaceGeometry(fine ? 240 : 160, fine ? 96 : 56);
  const cut = cutGeometry();
  const thickness = new THREE.Scene();
  const water = new THREE.Scene();
  for (const g of [surface, cut]) {
    const a = new THREE.Mesh(g, depth);
    const b = new THREE.Mesh(g, skin);
    a.frustumCulled = b.frustumCulled = false;
    thickness.add(a);
    water.add(b);
  }
  return {
    thickness,
    water,
    uniforms,
    dispose() {
      table.dispose();
      surface.dispose();
      cut.dispose();
      depth.dispose();
      skin.dispose();
    },
  };
}

export { CALM, ROOM };
