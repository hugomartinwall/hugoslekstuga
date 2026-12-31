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
import { HEAD, NOISE } from "./glsl";

const VERT = /* glsl */ `precision highp float;
in vec3 position; out vec2 vNdc;
void main(){ vNdc = position.xy; gl_Position = vec4(position.xy, 1., 1.); }
`;

const STRETCH = 4.2;

const FRAG = /* glsl */ `${HEAD}
in vec2 vNdc; layout(location = 0) out vec4 outColor;
uniform mat4 uUnproject; uniform vec3 cameraPosition; uniform float uTime;
uniform vec3 uZenith, uMid, uHorizon, uGlow; uniform float uStars;
${NOISE}
void main(){
  vec4 f = uUnproject * vec4(vNdc, 1., 1.); vec3 d = normalize(f.xyz / f.w - cameraPosition);
  float e = min(asin(clamp(d.y, -1., 1.)) * 57.2958 * ${STRETCH.toFixed(1)}, 88.);  // degrees up
  float az = atan(d.x, -d.z) * 57.2958 * 1.8;                // 0 straight behind the house
  vec3 col = mix(uHorizon, uMid, smoothstep(-3., 11., e));
  col = mix(col, uZenith, smoothstep(8., 44., e));
  // the sun went down behind the hills, a little to the right
  float s = exp(-pow((az - 10.) / 34., 2.));
  col += uGlow * s * (exp(-max(e + 1., 0.) * .30) * 1.0 + exp(-max(e, 0.) * .10) * .16);
  // long thin clouds, lit from below
  vec2 p = vec2(az * .045 + uTime * .0016, e * .26);
  float c = smoothstep(.50, .80, fbm(p * vec2(1., 1.5) + 3.)) * smoothstep(-2., 4., e) * smoothstep(34., 12., e);
  col = mix(col, uMid * .72 + uGlow * s * .55 * exp(-max(e, 0.) * .10) + uHorizon * .22, c * .62);
  // stars
  vec2 g = vec2(az * cos(e * .01745), e) * 1.15; vec2 gi = floor(g);
  vec2 h = hash22(gi); float r = length(fract(g) - .15 - h * .7);
  float tw = .72 + .28 * sin(uTime * (1.2 + h.x * 2.5) + h.y * 40.);
  float mag = pow(hash12(gi + 9.), 7.);
  col += vec3(.82, .90, 1.) * smoothstep(.055 + mag * .05, .0, r) * (.10 + 1.7 * mag) * tw * uStars * smoothstep(6., 30., e) * (1. - c);
  col *= smoothstep(-14., -2., e) * .92 + .08;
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
    uStars: { value: 1 },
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
