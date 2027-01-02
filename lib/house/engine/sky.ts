/**
 * What is behind everything: the picture of the garden that lies beyond this
 * one (GARDEN in glsl.ts), all the way round. A long lens sees only a few
 * degrees of it at a time. It is drawn last, where nothing solid stands.
 */

import * as THREE from "three";
import type { SharedUniforms } from "./baked";
import { GARDEN, HEAD } from "./glsl";

const VERT = /* glsl */ `precision highp float;
in vec3 position; out vec2 vNdc;
void main(){ vNdc = position.xy; gl_Position = vec4(position.xy, 1., 1.); }
`;

const FRAG = /* glsl */ `${HEAD}
in vec2 vNdc; layout(location = 0) out vec4 outColor;
uniform mat4 uUnproject; uniform vec3 cameraPosition;
${GARDEN}
void main(){
  vec4 f = uUnproject * vec4(vNdc, 1., 1.);
  outColor = vec4(garden(normalize(f.xyz / f.w - cameraPosition)), 1.);
}
`;

export function createSky(shared: SharedUniforms) {
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const uniforms: Record<string, THREE.IUniform> = {
    uTime: shared.uTime,
    uGarden: shared.uGarden,
    uGardenGain: shared.uGardenGain,
    uUnproject: { value: new THREE.Matrix4() },
  };
  const m = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: FRAG, uniforms, depthWrite: false, depthFunc: THREE.LessEqualDepth });
  const mesh = new THREE.Mesh(g, m);
  mesh.frustumCulled = false;
  mesh.renderOrder = 50; // after everything solid: only where nothing stands
  return {
    mesh,
    aim(camera: THREE.PerspectiveCamera) {
      uniforms.uUnproject.value.multiplyMatrices(camera.matrixWorld, camera.projectionMatrixInverse);
    },
    dispose() {
      g.dispose();
      m.dispose();
    },
  };
}
