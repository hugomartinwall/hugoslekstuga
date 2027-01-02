/** Shader pieces shared by everything in the house. GLSL ES 3.00. */

export const HEAD = /* glsl */ `precision highp float;
precision highp int;
precision highp sampler2D;
precision highp sampler3D;
precision highp samplerCube;
`;

/** Three numbers between 0 and 1 that belong to this one, and to no other near it. */
export const CHANCE = /* glsl */ `
vec3 hash31(float p){ vec3 q = fract(vec3(p) * vec3(.1031, .1030, .0973)); q += dot(q, q.yzx + 33.33); return fract((q.xxy + q.yzz) * q.zyx); }
`;

/**
 * What is behind the garden: more garden, in one picture all the way round
 * (scripts/house/garden_view.py), from 22.5 degrees down to 45 up. It is far
 * out of focus, so it can be small. Eight bits are too few for a sun and for
 * the shade under a hedge, so what is stored is its logarithm.
 */
export const GARDEN = /* glsl */ `
uniform sampler2D uGarden; uniform float uGardenGain, uTime;
vec3 garden(vec3 d){
  vec2 uv = vec2(atan(d.x, -d.z) * .15915494 + .5, (45. - asin(clamp(d.y, -1., 1.)) * 57.2957795) / 67.5);
  // the leaves back there move as well: one sees it on the light that comes through between them
  uv += vec2(sin(uTime * .37 + uv.y * 23.) + sin(uTime * .61 + uv.x * 71.), sin(uTime * .47 + uv.x * 53.)) * vec2(.00035, .0011);
  vec3 c = exp2(textureLod(uGarden, uv, 0.).rgb * 11.5 - 9.) - .00195;
  float light = smoothstep(.5, 3., max(c.r, c.g));
  return c * uGardenGain * (1. + .20 * light * sin(uTime * 1.3 + uv.x * 290.) * sin(uTime * .9 + uv.y * 61.));
}
`;

/**
 * How much of the sun (x) and of the open sky (y) is left at a place in the
 * garden, with the house and every blade of grass in the way: the block of
 * small boxes that modules/meadow.py worked out. Low down they lie closer.
 */
export const AIR = /* glsl */ `
uniform sampler3D uAir; uniform vec3 uAirFrom, uAirSpan;
vec2 air(vec3 p){
  vec3 q = clamp((p - uAirFrom) / uAirSpan, 0., 1.);
  return textureLod(uAir, vec3(q.x, sqrt(q.y), q.z), 0.).rg;
}
`;

/** How far the breeze takes a plant: sway() in motion.ts, line for line. */
export const SWAY = /* glsl */ `
vec2 sway(vec2 xz, float h, float t){
  float k = h * h / (h + 2.5);
  float roll = sin(t * .8 - xz.x * .22 + xz.y * .31);
  float own = sin(t * 1.9 + xz.x * 1.7 + xz.y * 2.3);
  return k * vec2(.022 * roll + .011 * own, .010 * sin(t * 1.3 + xz.x * .9 - xz.y * 1.1));
}
`;

/** What the time of day is doing. */
export const LIGHTS = /* glsl */ `
uniform vec3 uSkyLight;   // open sky, from everywhere
uniform vec3 uKeyLight;   // the sun
uniform vec3 uKeyDir;     // toward it
${GARDEN}
/** Far to the sides and far back the garden becomes the picture behind it: it does not end at an edge.
    (LEFT and RIGHT in scripts/house/garden.py) The earth it is cut out of does go on, past any window. */
float gone(vec3 p){
  float side = 1. - smoothstep(-28.3, -24.6, p.x) + smoothstep(16.6, 19.3, p.x), back = smoothstep(-5.5, -14.5, p.z) * .72;
  return 1. - (1. - side * (1. - smoothstep(1.75, 2.05, p.z))) * (1. - back);
}
vec3 fogged(vec3 col, vec3 world, vec3 eye){
  float k = gone(world);
  return k > .002 ? mix(col, garden(normalize(world - eye)), k) : col;
}
`;

export const FULLSCREEN_VERT = /* glsl */ `precision highp float;
in vec3 position;
out vec2 vUv;
void main(){ vUv = position.xy * .5 + .5; gl_Position = vec4(position.xy, 0., 1.); }
`;
