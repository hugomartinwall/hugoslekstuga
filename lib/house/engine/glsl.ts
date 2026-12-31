/** Shader pieces shared by everything in the house. GLSL ES 3.00. */

export const HEAD = /* glsl */ `precision highp float;
precision highp int;
precision highp sampler2D;
precision highp samplerCube;
`;

export const NOISE = /* glsl */ `
float hash11(float p){ p = fract(p * .1031); p *= p + 33.33; p *= p + p; return fract(p); }
float hash12(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
vec2 hash22(vec2 p){ vec3 q = fract(vec3(p.xyx) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xx + q.yz) * q.zy); }
vec3 hash31(float p){ vec3 q = fract(vec3(p) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
float vnoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
  return mix(mix(hash12(i), hash12(i + vec2(1, 0)), f.x), mix(hash12(i + vec2(0, 1)), hash12(i + vec2(1, 1)), f.x), f.y); }
float fbm(vec2 p){ float a = .5, s = 0.; for (int i = 0; i < 4; i++) { s += a * vnoise(p); p = p * 2.03 + 17.; a *= .5; } return s; }
`;

/**
 * What the world ends in, to the sides and behind: mist. Where the ground is
 * cut (z = 2.2) it grows dark on the way down, as the ground does, so that
 * the evening does not begin once more under the house.
 */
export const MIST = /* glsl */ `
uniform vec3 uFog;
vec3 mist(vec3 dir, vec3 eye){
  float cut = eye.y + dir.y * (eye.z - 2.2) / max(-dir.z, .05);
  return uFog * mix(.28, 1., smoothstep(-5.5, -1.5, cut));
}
`;

/** What the time of day and the rooms' lamps are doing. */
export const LIGHTS = /* glsl */ `
uniform vec3 uSkyLight;   // open sky, from everywhere
uniform vec3 uKeyLight;   // the moon
uniform vec3 uKeyDir;     // toward it
${MIST}
uniform vec3 uFogWarm;
uniform float uTime;
vec3 fogged(vec3 col, vec3 world, vec3 eye){
  vec3 dir = normalize(world - eye);
  // only the forest and the hills are far enough away to feel the air
  float back = smoothstep(-4., -16., world.z) * .82 * exp(-max(world.y, 0.) * .05);
  // and to the left and right the world ends in mist, not at an edge
  float side = smoothstep(10.5, 15.6, abs(world.x));
  // the sun went down behind the hills, a little to the right
  float warm = smoothstep(.34, 0., abs(dir.x - .10)) * exp(-max(world.y, 0.) * .16);
  col = mix(col, mix(uFog, uFogWarm, warm * .5), back);
  return mix(col, mist(dir, eye), side);
}
`;

export const FULLSCREEN_VERT = /* glsl */ `precision highp float;
in vec3 position;
out vec2 vUv;
void main(){ vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }
`;
