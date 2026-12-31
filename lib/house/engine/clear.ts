/**
 * Everything one looks through, or that shines by itself: glass, ice, the
 * water that runs out under the door, the old games' screens, and the
 * turquoise light behind the closed French door.
 */

import * as THREE from "three";
import { blackCubeTexture, blackTexture, type LightMaps, type MaterialSpec, type RoomUniforms, type SharedUniforms } from "./baked";
import { HEAD, NOISE } from "./glsl";

const VERT = /* glsl */ `${HEAD}
in vec3 position; in vec3 normal; in vec2 uv; in vec2 uv1; in vec4 color;
uniform mat4 modelMatrix, viewMatrix, projectionMatrix;
out vec3 vWorld, vNormalW, vTint; out vec2 vUv, vUv1; out float vDist;
void main(){
  vec4 w = modelMatrix * vec4(position, 1.);
  vWorld = w.xyz; vNormalW = normalize(mat3(modelMatrix) * normal); vTint = color.rgb; vUv = uv; vUv1 = uv1;
  vec4 v = viewMatrix * w; vDist = -v.z; gl_Position = projectionMatrix * v;
}
`;

const SEEN = /* glsl */ `
uniform vec3 cameraPosition; uniform mat4 viewMatrix;
uniform sampler2D uBehind; uniform vec2 uRes;
uniform samplerCube uEnv; uniform float uEnvGain; uniform vec3 uBoxMin, uBoxMax, uBoxAt, uLampPos;
uniform float uLampGain, uAuxGain, uTime; uniform vec3 uSkyLight, uKeyLight, uKeyDir, uAuxColor;
vec3 mirrored(vec3 p, vec3 R, float lod){
  vec3 inv = 1. / (R + sign(R) * 1e-4 + 1e-6);
  vec3 a = (uBoxMax - p) * inv, b = (uBoxMin - p) * inv; vec3 m = max(a, b);
  float d = min(min(m.x, m.y), m.z);
  vec3 q = d > 0. ? p + R * d - uBoxAt : R;
  return textureLod(uEnv, q, lod).rgb * uEnvGain;
}
vec3 behindAt(vec2 off, float dist){
  vec2 s = gl_FragCoord.xy / uRes; vec4 a = texture(uBehind, s + off);
  return a.a < dist - .02 ? texture(uBehind, s).rgb : a.rgb;
}
`;

const GLASS = /* glsl */ `${HEAD}
in vec3 vWorld, vNormalW, vTint; in vec2 vUv, vUv1; in float vDist;
layout(location = 0) out vec4 outColor; uniform vec3 uColor;
${SEEN}
void main(){
  vec3 N = normalize(vNormalW), V = normalize(cameraPosition - vWorld); if (dot(N, V) < 0.) N = -N;
  float NV = clamp(dot(N, V), 0., 1.);
  float F = .045 + .955 * pow(1. - NV, 5.);
  vec2 off = -(mat3(viewMatrix) * N).xy * .020 * (1. - NV * NV) * 12. / max(vDist, 4.);
  vec3 col = behindAt(off, vDist) * mix(vec3(1.), uColor, .5) * (1. - .10 * (1. - NV));
  vec3 L = normalize(uLampPos - vWorld), H = normalize(L + V);
  col = mix(col, mirrored(vWorld, reflect(-V, N), .6), F);
  col += vec3(1., .82, .58) * pow(max(dot(N, H), 0.), 700.) * 7. * uLampGain;
  outColor = vec4(col, 1.);
}
`;

const ICE = /* glsl */ `${HEAD}
in vec3 vWorld, vNormalW, vTint; in vec2 vUv, vUv1; in float vDist;
layout(location = 0) out vec4 outColor; uniform vec3 uColor;
uniform sampler2D uLamp, uAux, uSky, uKey, uFoam; uniform vec4 uPeaks;
${NOISE}
${SEEN}
float lin(float s){ return s * s * (s * .3 + .7); }
void main(){
  vec3 N = normalize(vNormalW), V = normalize(cameraPosition - vWorld); if (dot(N, V) < 0.) N = -N;
  vec3 q = vWorld * vec3(9., 3.2, 9.);
  vec3 w = vec3(vnoise(q.xy + q.z), vnoise(q.yz + 7. + q.x), vnoise(q.zx + 3. + q.y)) - .5;
  N = normalize(N + w * .75);
  float NV = clamp(dot(N, V), 0., 1.);
  vec2 off = -(mat3(viewMatrix) * N).xy * .030 * 12. / max(vDist, 4.);
  vec3 through = behindAt(off, vDist) * vec3(.50, .78, .90);
  #ifdef LIGHTMAP
  vec3 irr = texture(uLamp, vUv1).rgb * uPeaks.x * uLampGain + uAuxColor * lin(texture(uAux, vUv1).r) * uPeaks.y * uAuxGain
           + uSkyLight * lin(texture(uSky, vUv1).r) * uPeaks.z + uKeyLight * lin(texture(uKey, vUv1).r) * uPeaks.w;
  #else
  vec3 irr = uSkyLight * .8 + uKeyLight * .5;
  #endif
  // ice takes the light in and gives it back from inside
  float crack = smoothstep(.45, .9, texture(uFoam, vUv * 1.7 + w.xy * .1).r);
  vec3 inside = (irr * 1.15 + uSkyLight * .35) * uColor * (.45 + .4 * crack);
  float F = .03 + .97 * pow(1. - NV, 4.);
  vec3 col = mix(through, inside, .42 + .25 * crack) + inside * pow(1. - NV, 2.) * .8;
  col = mix(col, mirrored(vWorld, reflect(-V, N), 1.5), F * .6);
  col += (uKeyLight * 3. + irr) * pow(max(dot(N, normalize(uKeyDir + V)), 0.), 120.) * 2.2;
  outColor = vec4(col, 1.);
}
`;

const GLOW = /* glsl */ `${HEAD}
in vec3 vWorld, vNormalW, vTint; in vec2 vUv, vUv1; in float vDist;
layout(location = 0) out vec4 outColor;
uniform vec3 uEmit; uniform sampler2D uFoam; uniform float uTime, uLampGain;
void main(){
  // lamplight that has come through a wave: it never holds still
  vec2 p = vWorld.xy * .33;
  float a = textureLod(uFoam, p + vec2(uTime * .021, uTime * .034), 2.).r, b = textureLod(uFoam, p * .8 + vec2(-uTime * .027, uTime * .019) + .4, 2.).r;
  float net = smoothstep(.02, .42, a * b * 1.8 + min(a, b) * .3);
  float up = smoothstep(2.8, 5.6, vWorld.y);
  outColor = vec4(uEmit * mix(vec3(.25, .65, .75), vec3(1.05, 1., .9), up) * (.34 + .95 * net) * uLampGain, 1.);
}
`;

const SCREEN = /* glsl */ `${HEAD}
in vec3 vWorld, vNormalW, vTint; in vec2 vUv, vUv1; in float vDist;
layout(location = 0) out vec4 outColor;
uniform vec3 cameraPosition; uniform sampler2D uPicture; uniform float uRow, uOn, uTime, uEnvGain; uniform samplerCube uEnv; uniform vec3 uBoxAt;
void main(){
  // a tube with a slight belly, thirty dots wide and sixteen high
  vec2 q = vUv * 2. - 1.; vec2 b = q * (1. + dot(q, q) * .035); vec2 uv = b * .5 + .5;
  float inside = step(max(abs(b.x), abs(b.y)), 1.);
  vec2 g = uv * vec2(30., 16.); vec2 c = floor(g);
  vec3 px = texelFetch(uPicture, ivec2(clamp(int(c.x), 0, 29), int(uRow) * 16 + clamp(int(c.y), 0, 15)), 0).rgb;
  px = px * px * (px * .3 + .7);
  // each dot has its own round edge when one comes close enough to see it
  vec2 f = fract(g) - .5; vec2 fw = fwidth(g); float near = smoothstep(.45, .12, max(fw.x, fw.y));
  float dot_ = smoothstep(.62, .30, length(max(abs(f) - .22, 0.)) * 2.4);
  px *= mix(1., dot_ * 1.22, near);
  float roll = .92 + .08 * sin(uv.y * 9. - uTime * 3.1);
  vec3 col = (px * 2.6 + vec3(.010, .012, .022)) * roll * uOn * inside;
  col *= smoothstep(1.25, .35, length(q * vec2(.8, .9)));
  vec3 N = normalize(vNormalW), V = normalize(cameraPosition - vWorld);
  col += textureLod(uEnv, reflect(-V, N), 2.).rgb * uEnvGain * (.05 + .5 * pow(1. - clamp(dot(N, V), 0., 1.), 5.));
  outColor = vec4(col, 1.);
}
`;

type Common = { shared: SharedUniforms; room: RoomUniforms; look: Record<string, THREE.IUniform> };

function raw(frag: string, uniforms: Record<string, THREE.IUniform>, extra: Partial<THREE.ShaderMaterialParameters> = {}, defines: Record<string, number> = {}) {
  return new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: frag, uniforms, defines, ...extra });
}

const linear = (c: number[]) => new THREE.Color().setRGB(c[0], c[1], c[2]);

/** What clear things look through: the finished solid picture. */
export function lookUniforms(): Record<string, THREE.IUniform> {
  return { uBehind: { value: blackTexture() }, uRes: { value: new THREE.Vector2(1, 1) } };
}

export function glassMaterial(o: Common, spec: MaterialSpec) {
  return raw(GLASS, { ...o.shared, ...o.room, ...o.look, uColor: { value: linear(spec.color) } });
}

export function iceMaterial(o: Common, spec: MaterialSpec, maps: LightMaps | null) {
  const p = maps?.peaks ?? {};
  return raw(
    ICE,
    {
      ...o.shared,
      ...o.room,
      ...o.look,
      uColor: { value: linear(spec.color) },
      uLamp: { value: maps?.lamp ?? blackTexture() },
      uAux: { value: maps?.aux ?? blackTexture() },
      uSky: { value: maps?.sky ?? blackTexture() },
      uKey: { value: maps?.key ?? blackTexture() },
      uPeaks: { value: new THREE.Vector4(p.lamp ?? 0, p.aux ?? 0, p.sky ?? 0, p.key ?? 0) },
    },
    {},
    maps ? { LIGHTMAP: 1 } : {},
  );
}

export function glowMaterial(o: Common, spec: MaterialSpec) {
  const e = spec.emit ?? [1, 1, 1];
  return raw(GLOW, { ...o.shared, ...o.room, uEmit: { value: linear(e).multiplyScalar(spec.gain ?? 1) } });
}

export function screenMaterial(o: Common, picture: THREE.Texture, row: number) {
  return raw(SCREEN, { ...o.shared, ...o.room, uEnv: o.room.uEnv ?? { value: blackCubeTexture() }, uPicture: { value: picture }, uRow: { value: row }, uOn: { value: 1 } }, { side: THREE.DoubleSide });
}

const SPILL_VERT = /* glsl */ `${HEAD}
in vec2 position;            // along the fall 0..1, across 0..1
uniform mat4 viewMatrix, projectionMatrix; uniform float uTime; uniform vec4 uSpout; // x y z0 z1
out vec3 vWorld; out vec2 vP; out float vDist; out vec3 vN;
vec3 at(float s, float w){
  float T = .775 * s;
  float z = mix(uSpout.z, uSpout.w, w), mid = (uSpout.z + uSpout.w) * .5;
  float pull = mix(1., .46, smoothstep(0., 1., s));
  z = mid + (z - mid) * pull + sin(s * 7. - uTime * 6. + w * 5.) * .018 * s;
  float x = uSpout.x + .3 * T + sin(w * 9. + uTime * 2.3) * .02 * s;
  return vec3(x, uSpout.y - 4.905 * T * T + .012 * sin(uTime * 3. + w * 11.) * (1. - s), z);
}
void main(){
  vec3 p = at(position.x, position.y);
  vec3 a = at(position.x + .02, position.y) - p, b = at(position.x, position.y + .04) - p;
  vN = normalize(cross(b, a)); vWorld = p; vP = position;
  vec4 v = viewMatrix * vec4(p, 1.); vDist = -v.z; gl_Position = projectionMatrix * v;
}
`;

const SPILL = /* glsl */ `${HEAD}
in vec3 vWorld; in vec2 vP; in float vDist; in vec3 vN;
layout(location = 0) out vec4 outColor; uniform sampler2D uFoam;
${SEEN}
void main(){
  float s = vP.x, w = vP.y;
  // falling water stretches: the pattern runs faster and longer further down
  float run = sqrt(s) * 1.55 - uTime * 1.35;
  float a = texture(uFoam, vec2(w * .42, run * .16)).g, b = texture(uFoam, vec2(w * .9 + .3, run * .27 + .2)).g;
  float lace = texture(uFoam, vec2(w * .7, run * .5)).r;
  float strands = a * .65 + b * .5;
  float edge = smoothstep(0., .12, w) * smoothstep(1., .88, w);
  float cover = smoothstep(mix(.02, .52, s), mix(.22, .74, s), strands * edge + .10 * (1. - s));
  if (cover < .02) discard;
  vec3 N = normalize(vN + vec3((a - .5) * .5, 0., (b - .5) * 1.6)), V = normalize(cameraPosition - vWorld);
  if (dot(N, V) < 0.) N = -N;
  vec2 off = -(mat3(viewMatrix) * N).xy * .016 * 12. / max(vDist, 4.);
  vec3 col = behindAt(off, vDist) * vec3(.72, .93, .95);
  float F = .03 + .97 * pow(1. - clamp(dot(N, V), 0., 1.), 5.);
  vec3 light = uSkyLight * 1.3 + uKeyLight * 1.5 + vec3(.10, .55, .50) * uAuxGain * mix(.9, .25, s) + vec3(1., .72, .42) * .18 * uLampGain;
  col = mix(col, light * .9, F * .6 + .10);
  float white = smoothstep(.42, .80, lace * .55 + strands * .5 + s * .20);
  col = mix(col, light * 1.25, white * .78);
  col += (uKeyLight * 5. + vec3(.12, .5, .45) * uAuxGain * (1. - s)) * pow(max(dot(N, normalize(uKeyDir + V)), 0.), 60.);
  outColor = vec4(col * cover, cover);
}
`;

/** The water that runs out under the high green door and falls to the ice. */
export function createSpill(o: Common, spout: { x: number; y: number; z0: number; z1: number }) {
  const nu = 40;
  const nv = 14;
  const pos: number[] = [];
  const index: number[] = [];
  for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) pos.push(i / nu, j / nv);
  for (let j = 0; j < nv; j++)
    for (let i = 0; i < nu; i++) {
      const a = j * (nu + 1) + i;
      index.push(a, a + nu + 1, a + 1, a + 1, a + nu + 1, a + nu + 2);
    }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 2));
  g.setIndex(index);
  // where it falls is worked out in the shader: tell three, which sorts by it
  g.boundingSphere = new THREE.Sphere(new THREE.Vector3(spout.x + 0.3, spout.y - 1.5, (spout.z0 + spout.z1) / 2), 1.8);
  const m = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: SPILL_VERT,
    fragmentShader: SPILL,
    uniforms: { ...o.shared, ...o.room, ...o.look, uSpout: { value: new THREE.Vector4(spout.x, spout.y, spout.z0, spout.z1) } },
    side: THREE.DoubleSide,
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  return mesh;
}
