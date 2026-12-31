/**
 * The evening behind the forest: blue hour, a last warm band, first stars.
 *
 * A long lens sees only a few degrees of real sky, all of it horizon. So
 * this is what a model-maker would hang up behind the house: a painted
 * backdrop, a whole evening sky drawn into the part the lens can see
 * (STRETCH times as steep as the real one).
 */

import * as THREE from "three";
import type { SharedUniforms } from "./baked";
import { HEAD, MIST, NOISE } from "./glsl";

const VERT = /* glsl */ `precision highp float;
in vec3 position; out vec2 vNdc;
void main(){ vNdc = position.xy; gl_Position = vec4(position.xy, 1., 1.); }
`;

const STRETCH = 4.2;

const FRAG = /* glsl */ `${HEAD}
in vec2 vNdc; layout(location = 0) out vec4 outColor;
uniform mat4 uUnproject; uniform vec3 cameraPosition; uniform float uTime;
uniform vec3 uZenith, uMid, uHorizon, uGlow; uniform float uStars, uAurora;
${NOISE}
${MIST}
/** The northern lights: two slow curtains, brightest along the hem. */
vec3 aurora(float az, float e){
  vec3 sum = vec3(0.);
  for (int i = 0; i < 2; i++) {
    float k = float(i), u = az * .020 + k * 3.7;
    float hem = 14. + k * 10. + 6. * sin(u * 2.3 + uTime * .031 + k * 2.) + 9. * (vnoise(vec2(u * 3., uTime * .045 + k * 9.)) - .5);
    float up = e - hem;
    // fine rays, leaning into each other as the curtain folds
    float fold = vnoise(vec2(u * 5., uTime * .06 + k));
    float ray = vnoise(vec2(az * .62 + fold * 14., uTime * .22 + k * 5.));
    ray = .30 + .70 * ray * ray;
    float veil = smoothstep(-1.6, 1.0, up) * exp(-max(up, 0.) * mix(.22, .085, ray));
    // here and there, never all over
    float here = smoothstep(.36, .74, vnoise(vec2(u * 1.5 - uTime * .013, k * 4. + 2.4)));
    sum += mix(vec3(.10, .80, .52), vec3(.34, .20, .70), smoothstep(1., 17., up)) * veil * ray * here;
  }
  return sum;
}
/** How high a far ridge stands, in real degrees, with the tops of its trees. */
float ridge(float a, float k){
  float h = mix(.1, 2.3 - k * .9, smoothstep(.2, .8, fbm(vec2(a * (.06 + k * .05) + k * 11.3 + 4., k * 5.1))));
  float c = a * (6.5 - k * 2.5), i = floor(c), x = fract(c);
  float top = max((.35 + .65 * hash11(i + k * 71.)) * (1. - abs(x - .5) * 1.9),
              max(hash11(i - 1. + k * 71.) * (1. - (x + .5) * 1.9), hash11(i + 1. + k * 71.) * (1. - (1.5 - x) * 1.9)));
  return h + max(top, 0.) * (.16 + k * .16);
}
void main(){
  vec4 f = uUnproject * vec4(vNdc, 1., 1.); vec3 d = normalize(f.xyz / f.w - cameraPosition);
  float e = min(asin(clamp(d.y, -1., 1.)) * 57.2958 * ${STRETCH.toFixed(1)}, 88.);  // degrees up
  float az = atan(d.x, -d.z) * 57.2958 * 1.8;                // 0 straight behind the house
  vec3 col = mix(uHorizon, uMid, smoothstep(-2., 7., e));
  col = mix(col, uZenith, smoothstep(4., 30., e));
  // the sun went down behind the hills, a little to the right
  float sun = (az - 10.) / 34., s = exp(-sun * sun);
  col += uGlow * s * (exp(-max(e + 1., 0.) * .36) + exp(-max(e, 0.) * .13) * .10);
  // long thin clouds, lit from below
  vec2 p = vec2(az * .045 + uTime * .0016, e * .26);
  float c = smoothstep(.50, .80, fbm(p * vec2(1., 1.5) + 3.)) * smoothstep(-2., 4., e) * smoothstep(34., 12., e);
  col = mix(col, uMid * .72 + uGlow * s * .55 * exp(-max(e, 0.) * .10) + uHorizon * .22, c * .62);
  col += aurora(az, e) * uAurora * (1. - c * .7);
  // stars, placed on the real sky: stretched like the rest they would be dashes
  vec2 g = vec2(az / 1.8 * cos(e * .0042), e / ${STRETCH.toFixed(1)}) * 2.3; vec2 gi = floor(g);
  vec2 h = hash22(gi); float r = length(fract(g) - .15 - h * .7);
  float tw = .72 + .28 * sin(uTime * (1.2 + h.x * 2.5) + h.y * 40.);
  float mag = pow(hash12(gi + 9.), 7.);
  col += vec3(.82, .90, 1.) * smoothstep(.062 + mag * .05, .012, r) * (.10 + 1.7 * mag) * tw * uStars * smoothstep(5., 24., e) * (1. - c);
  // two far ridges, each standing in the mist of the valley before it, and
  // under the horizon nothing but the mist the ground ends in
  float up = e / ${STRETCH.toFixed(1)}, side = az / 1.8;
  for (int i = 0; i < 2; i++) {
    float k = float(i), top = ridge(side, k) - .3 - k * .5;
    float edge = smoothstep(top + .02, top - .02, up);
    vec3 far = mix(uHorizon * .42 + uGlow * s * .035, uFog * .42, k);
    col = mix(col, mix(uFog, far, smoothstep(-1.5, top, up)), edge);
  }
  col = mix(mist(d, cameraPosition), col, smoothstep(-1.4, -.6, up));
  outColor = vec4(col, 1.);
}
`;

export function createSky(shared: SharedUniforms) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const uniforms: Record<string, THREE.IUniform> = {
    uTime: shared.uTime,
    uUnproject: { value: new THREE.Matrix4() },
    uZenith: { value: new THREE.Color() },
    uMid: { value: new THREE.Color() },
    uHorizon: { value: new THREE.Color() },
    uGlow: { value: new THREE.Color() },
    uFog: shared.uFog,
    uStars: { value: 1 },
    uAurora: { value: 0.26 },
  };
  const m = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, uniforms, depthWrite: false, depthFunc: THREE.LessEqualDepth });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  mesh.renderOrder = 50; // after everything solid: only where nothing stands
  return {
    mesh,
    uniforms,
    aim(camera: THREE.PerspectiveCamera) {
      uniforms.uUnproject.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);
    },
    dispose() {
      g.dispose();
      m.dispose();
    },
  };
}
