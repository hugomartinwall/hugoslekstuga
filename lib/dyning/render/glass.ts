/**
 * The glass floats, and the glint that gives them away.
 *
 * A float is as big as a head, and the sea is large. So each one catches
 * the light now and then with a small star that can be seen from far off:
 * something to steer towards, not a sign with an arrow on it.
 */
import * as THREE from "three";
import type { Light, V3 } from "../types";
import { underLamps } from "./lamps";
import { air, AIR_GLSL, dress } from "./light";

const NEAR = 260;

const GLINT_VERT = /* glsl */ `
precision highp float;
in vec3 position; in float aSeed; in float aShow;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform float uPx; uniform float uTime; uniform vec3 uCam;
out float vA; out vec3 vWorld;
void main() {
  vWorld = position;
  float d = distance(position, uCam);
  // Slow breathing, and every few seconds a flash.
  float t = uTime * 0.23 + aSeed * 7.0;
  float flash = pow(max(0.0, sin(6.2832 * fract(t))), 24.0);
  vA = aShow * (0.22 + 0.10 * sin(uTime * 1.7 + aSeed * 40.0) + flash) * smoothstep(${NEAR.toFixed(1)}, ${(NEAR * 0.7).toFixed(1)}, d) * smoothstep(1.5, 5.0, d);
  gl_Position = projectionMatrix * viewMatrix * vec4(position, 1.0);
  gl_PointSize = uPx * clamp(46.0 / max(d, 6.0), 0.55, 2.4) * (0.7 + 0.6 * flash);
}
`;
const GLINT_FRAG = /* glsl */ `
precision highp float;
in float vA; in vec3 vWorld; out vec4 outColor;
${AIR_GLSL}
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0; vec2 a = abs(p);
  float core = exp(-dot(p, p) * 26.0);
  float arms = exp(-a.x * 26.0 - a.y * 3.6) + exp(-a.y * 26.0 - a.x * 3.6);
  float s = (core * 1.3 + arms * 0.7) * smoothstep(1.0, 0.6, length(p)) * vA;
  outColor = vec4(mix(vec3(1.0, 0.94, 0.78), vec3(0.55, 1.0, 0.85), 0.35) * s * mix(3.2, 1.1, uNight), 0.0);
}
`;

export type Glass = {
  readonly group: THREE.Group;
  /** `at(i, out)` says where float i is; `gone` which have been found. */
  update(eye: V3, light: Light, time: number, pixels: number, at: (i: number, out: V3) => V3, gone: ReadonlySet<number>): void;
  dispose(): void;
};

export function createGlass(places: THREE.Object3D, count: number): Glass {
  const group = new THREE.Group();
  group.name = "glass floats";
  const batches: THREE.InstancedMesh[] = [];
  const own: { dispose(): void }[] = [];

  const source = places.getObjectByName("float_glass");
  const parts: { geometry: THREE.BufferGeometry; material: THREE.Material; at: THREE.Matrix4 }[] = [];
  if (source) {
    source.updateWorldMatrix(true, true);
    const back = new THREE.Matrix4().copy(source.matrixWorld).invert();
    source.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      parts.push({ geometry: m.geometry, material: m.material as THREE.Material, at: new THREE.Matrix4().multiplyMatrices(back, m.matrixWorld) });
    });
  }
  if (parts.length === 0) {
    const ball = new THREE.SphereGeometry(0.2, 20, 14);
    own.push(ball);
    parts.push({ geometry: ball, material: new THREE.MeshStandardMaterial({ name: "glass" }), at: new THREE.Matrix4().makeTranslation(0, 0.08, 0) });
  }
  for (const p of parts) {
    const glassy = /glass/i.test(p.material.name) || /glass/i.test(p.geometry.name);
    const material = glassy
      ? new THREE.MeshStandardMaterial({ color: 0x3fae8c, roughness: 0.08, metalness: 0, emissive: 0x0f5b46, emissiveIntensity: 0.5, vertexColors: p.geometry.hasAttribute("color") })
      : (p.material as THREE.MeshStandardMaterial).clone();
    underLamps(dress(material));
    own.push(material);
    const mesh = new THREE.InstancedMesh(p.geometry, material, count);
    mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
    mesh.frustumCulled = false;
    mesh.userData.at = p.at;
    own.push(mesh);
    batches.push(mesh);
    group.add(mesh);
  }

  const pos = new Float32Array(count * 3);
  const seed = new Float32Array(count);
  const show = new Float32Array(count);
  for (let i = 0; i < count; i++) seed[i] = (i * 0.618034) % 1;
  const dots = new THREE.BufferGeometry();
  const aPos = new THREE.BufferAttribute(pos, 3).setUsage(THREE.DynamicDrawUsage);
  const aShow = new THREE.BufferAttribute(show, 1).setUsage(THREE.DynamicDrawUsage);
  dots.setAttribute("position", aPos);
  dots.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  dots.setAttribute("aShow", aShow);
  const px = { value: 20 };
  const glint = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: GLINT_VERT,
    fragmentShader: GLINT_FRAG,
    uniforms: { ...air, uPx: px },
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
  });
  const points = new THREE.Points(dots, glint);
  points.frustumCulled = false;
  points.renderOrder = 5;
  group.add(points);
  own.push(dots, glint);

  const p: V3 = [0, 0, 0];
  const m = new THREE.Matrix4();
  const m2 = new THREE.Matrix4();
  const q = new THREE.Quaternion();
  const e = new THREE.Euler();
  const v = new THREE.Vector3();
  const size = new THREE.Vector3(1.35, 1.35, 1.35);
  return {
    group,
    update(eye, light, time, pixels, at, gone) {
      px.value = pixels * 26;
      let n = 0;
      for (let i = 0; i < count; i++) {
        if (gone.has(i)) {
          show[i] = 0;
          continue;
        }
        at(i, p);
        const d = Math.hypot(p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]);
        show[i] = d < NEAR ? 1 : 0;
        pos[i * 3] = p[0];
        pos[i * 3 + 1] = p[1] + 0.35;
        pos[i * 3 + 2] = p[2];
        if (d > 170) continue;
        e.set(0.25 * Math.sin(time * 0.9 + i), i * 2.1 + time * 0.05, 0.25 * Math.cos(time * 0.7 + i * 1.7));
        m.compose(v.set(p[0], p[1], p[2]), q.setFromEuler(e), size);
        for (const b of batches) b.setMatrixAt(n, m2.multiplyMatrices(m, b.userData.at as THREE.Matrix4));
        n++;
      }
      for (const b of batches) {
        b.count = n;
        b.visible = n > 0;
        b.instanceMatrix.needsUpdate = true;
      }
      aPos.needsUpdate = true;
      aShow.needsUpdate = true;
      void light;
    },
    dispose() {
      for (const o of own) o.dispose();
    },
  };
}
