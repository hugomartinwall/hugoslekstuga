/**
 * What is thin and grows: grass, petals, the leaves of a tree. Light falls on
 * one side of it and comes out on the other, yellower, and that is most of what
 * a summer evening looks like.
 *
 * It is not in the light maps, which have no room for a thousand leaves. Every
 * corner knows how much of the sun and of the sky gets there, and the rest is
 * worked out here, for both of its sides, once for a corner and not once for a
 * dot: a meadow costs next to nothing to fill in.
 */

import * as THREE from "three";
import type { MaterialSpec, RoomUniforms, SharedUniforms } from "./baked";
import { AIR, HEAD, LIGHTS } from "./glsl";

export const LEAF = /* glsl */ `
uniform vec3 uLampPos; uniform float uLampGain, uNear;
uniform vec4 uTorch; uniform vec3 uTorchColor;
const vec3 OPEN = vec3(-.301, .723, .622);   // where the sky is bright: WINDOW in kit.py
/** n: its front. warm: what the light takes along on its way through. What one sees of its front, and of its back. */
void lit(vec3 n, vec3 p, vec3 eye, vec3 tint, vec3 warm, float sun, float sky, out vec3 front, out vec3 back){
  vec3 V = normalize(eye - p), H = normalize(V + uKeyDir), key = uKeyLight * sun;
  float a = dot(n, uKeyDir), b = dot(n, OPEN) * .30, h = dot(n, H);
  vec3 one = key * max(a, 0.) + uSkyLight * sky * (.76 + b), two = key * max(-a, 0.) + uSkyLight * sky * (.76 - b);
  // a lamp, if there is one near, and the small light in the visitor's hand
  vec3 l = uLampPos - p; float far = dot(l, l), c = dot(n, l) * inversesqrt(far + 1e-4);
  vec3 lamp = vec3(1., .72, .45) * uLampGain * uNear / (1. + far * .35);
  one += lamp * (.3 + max(c, 0.) * 2.); two += lamp * (.3 + max(-c, 0.) * 2.);
  l = uTorch.xyz - p; far = dot(l, l); lamp = uTorchColor * uTorch.w / (1. + far * 1.6);
  one += lamp; two += lamp;
  front = tint * (one * .58 + two * warm * .42);
  back = tint * (two * .58 + one * warm * .42);
  // seen against the sun a blade shines along its whole length
  float f = .04 + .96 * pow(1. - max(dot(V, H), 0.), 5.);
  front += key * f * .5 * pow(max(h, 0.), 22.);
  back += key * f * .5 * pow(max(-h, 0.), 22.);
}
const vec3 GREEN = vec3(1.5, 1.4, .45), PETAL = vec3(1.05, 1., .95);
`;

const VERT = /* glsl */ `${HEAD}
in vec3 position; in vec3 normal; in vec4 color;   // its root of the tint times the sky, and its share of the sun
uniform mat4 modelMatrix, viewMatrix, projectionMatrix; uniform vec3 cameraPosition, uColor;
// (centroid: a leaf can be thinner than a dot, and its light must not be guessed
// from beside it)
centroid out vec3 vFront, vBack; out vec3 vWorld;
${LIGHTS}
${LEAF}
#ifdef ABOUT
${AIR}
#endif
void main(){
  vec4 w = modelMatrix * vec4(position, 1.);
  #ifdef ABOUT
  // a wing: it flies, and is lit by where it is
  vec2 day = air(w.xyz);
  #else
  // never quite still
  w.xyz += .011 * vec3(sin(uTime * 2.1 + w.x * 3.1 + w.y * 1.7), .4 * sin(uTime * 2.7 + w.z * 4.3), sin(uTime * 1.7 + w.y * 2.3 + w.x));
  vec2 day = vec2(color.a, 1.);
  #endif
  vWorld = w.xyz;
  lit(normalize(mat3(modelMatrix) * normal), w.xyz, cameraPosition, color.rgb * color.rgb * uColor, THROUGH, day.x, day.y, vFront, vBack);
  gl_Position = projectionMatrix * viewMatrix * w;
}
`;

/** One side or the other, and the picture behind the garden where the garden ends. */
export const LEAF_FRAG = /* glsl */ `${HEAD}
centroid in vec3 vFront, vBack; in vec3 vWorld; layout(location = 0) out vec4 outColor;
uniform vec3 cameraPosition;
${LIGHTS}
void main(){ outColor = vec4(fogged(gl_FrontFacing ? vFront : vBack, vWorld, cameraPosition), 1.); }
`;

/** The leaves on things that stand somewhere by themselves, and the wings of what flies `about`. (The meadow has its own way: meadow.ts.) */
export function leafMaterial(name: string, spec: MaterialSpec, room: RoomUniforms, shared: SharedUniforms, about = false): THREE.RawShaderMaterial {
  return new THREE.RawShaderMaterial({
    name,
    glslVersion: THREE.GLSL3,
    vertexShader: VERT,
    fragmentShader: LEAF_FRAG,
    defines: { THROUGH: about || name.startsWith("petal") ? "PETAL" : "GREEN", ...(about ? { ABOUT: 1 } : {}) },
    uniforms: { ...shared, ...room, uColor: { value: new THREE.Color().setRGB(spec.color[0], spec.color[1], spec.color[2]) } },
    side: THREE.DoubleSide,
  });
}
