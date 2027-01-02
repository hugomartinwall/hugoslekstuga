/**
 * The meadow: every plant round the house, in life size. A few dozen patterns
 * (meadow.glb), each drawn wherever meadow.bin says that one of it stands. They
 * sway in the breeze, swing where a hand has gone through them, and are lit live
 * from the block of light in the same file. What flies through the garden asks
 * that block too.
 */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import type { RoomUniforms, SharedUniforms } from "./baked";
import { AIR, HEAD, LIGHTS, SWAY } from "./glsl";
import { LEAF, LEAF_FRAG } from "./leaf";
import { clamp } from "./motion";

/** What is known of one plant, in numbers: x y z size, turn and two ways to lean, and one by chance. */
const EACH = 8;
/** The garden in squares, metres: what is not in the picture is left out a square at a time. */
const SQUARE = 2.8;
/** A hand's way through the grass is kept in so many stretches, each at most so many seconds long. */
const STROKES = 7;
const STRETCH = 0.14;
/** A phone plants the ones whose number is below this. */
const FEWER = 0.6;

/** How far hands push what stands at w, h metres above its root. Needs uNow and viewMatrix. */
export const PUSHED = /* glsl */ `
uniform vec4 uStroke[${STROKES}], uPush[${STROKES}]; uniform float uReach;   // a stretch of the way, from xy to zw, as seen one metre from the eye; when it began and ended, and which way it pushed
vec2 pushed(vec3 w, float h){
  vec3 eye = (viewMatrix * vec4(w, 1.)).xyz; vec2 go = vec2(0.); float wide = 1.33 * uReach;
  for (int i = 0; i < ${STROKES}; i++) {
    vec4 p = uPush[i]; if (uNow - p.y > 2.6) continue;
    // all that stands along the line of sight is touched, and swings back and forth until it is still
    vec2 a = uStroke[i].xy * -eye.z, b = uStroke[i].zw * -eye.z - a; float l = max(length(b), 1e-4);
    b /= l; a = eye.xy - a;
    float along = dot(a, b), off = a.x * b.y - a.y * b.x, age = uNow - mix(p.x, p.y, clamp(along / l, 0., 1.));
    // (one stretch begins where the last one ended, and together they are one way)
    go += p.zw * exp(-off * off / (uReach * uReach)) * (smoothstep(-wide, wide, along) + smoothstep(-wide, wide, l - along) - 1.) * sin(age * 7.) * exp(-age * 2.3);
  }
  return go * min(h * .55, 1.6);
}
`;

const VERT = /* glsl */ `${HEAD}
in vec3 position; in vec3 normal; in vec4 color;
in vec4 root, way;   // where it stands and how large it is; its turn, its lean, its number
uniform mat4 modelMatrix, viewMatrix, projectionMatrix; uniform vec3 cameraPosition; uniform float uNow;
centroid out vec3 vFront, vBack; out vec3 vWorld;
${LIGHTS}
${LEAF}
${AIR}
${SWAY}
${PUSHED}
void main(){
  float a = cos(way.x), b = sin(way.x), c = cos(way.y), d = sin(way.y), e = cos(way.z), f = sin(way.z);
  mat3 turn = mat3(a, 0., -b, 0., 1., 0., b, 0., a) * mat3(1., 0., 0., 0., c, d, 0., -d, c) * mat3(e, f, 0., -f, e, 0., 0., 0., 1.);
  vec3 p = turn * (modelMatrix * vec4(position, 1.)).xyz * root.w;
  float h = max(p.y, 0.);
  vec3 w = root.xyz + p;
  vec2 go = sway(root.xz, h, uTime) + pushed(w, h);
  // it bends, and grows no longer by it
  p.xz += go; p.y -= dot(go, go) / (2. * h + .4);
  w = root.xyz + p; vWorld = w;
  vec2 light = air(w);
  vec3 tint = color.rgb * color.rgb * (.90 + .22 * way.w);
  lit(normalize(turn * normal), w, cameraPosition, tint, color.a < .75 ? GREEN : PETAL, light.x, .04 + .96 * light.y, vFront, vBack);
  gl_Position = projectionMatrix * viewMatrix * vec4(w, 1.);
}
`;

/** The light in the air over the whole garden. */
export type Air = ReturnType<typeof readAir>;
export function readAir(bytes: Uint8Array<ArrayBuffer>, from: number[], span: number[], size: number[]) {
  const [nx, ny, nz] = size;
  const texture = new THREE.Data3DTexture(bytes, nx, ny, nz);
  texture.format = THREE.RGFormat;
  texture.minFilter = texture.magFilter = THREE.LinearFilter;
  texture.unpackAlignment = 1;
  texture.needsUpdate = true;
  return {
    texture,
    from: new THREE.Vector3().fromArray(from),
    span: new THREE.Vector3().fromArray(span),
    /** The share of the sun and of the sky at a place, for whoever asks from here. */
    at(x: number, y: number, z: number, out: { sun: number; sky: number }): void {
      const i = Math.floor(clamp((x - from[0]) / span[0], 0, 0.9999) * nx);
      const j = Math.floor(Math.sqrt(clamp((y - from[1]) / span[1], 0, 0.9999)) * ny);
      const k = Math.floor(clamp((z - from[2]) / span[2], 0, 0.9999) * nz);
      const n = ((k * ny + j) * nx + i) * 2;
      out.sun = bytes[n] / 255;
      out.sky = bytes[n + 1] / 255;
    },
  };
}

type Kind = { mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; buffer: THREE.InstancedInterleavedBuffer; all: Float32Array; runs: { square: number; from: number; to: number }[] };

export type Meadow = ReturnType<typeof createMeadow>;

export function createMeadow(m: LoadedModel, file: ArrayBuffer, shared: SharedUniforms, room: RoomUniforms, light: boolean) {
  const plan = m.info.anchors.plants.kinds as [string, number][];
  const block = m.info.anchors.air as unknown as { at: number[]; span: number[]; size: number[] };
  const total = plan.reduce((n, k) => n + k[1], 0);
  const raw = new Int16Array(file, 0, total * EACH);
  const air = readAir(new Uint8Array(file, total * EACH * 2), block.at, block.span, block.size);

  const uniforms: Record<string, THREE.IUniform> = {
    ...shared,
    ...room,
    uNow: { value: 0 },
    uReach: { value: 1 },
    uStroke: { value: Array.from({ length: STROKES }, () => new THREE.Vector4()) },
    uPush: { value: Array.from({ length: STROKES }, () => new THREE.Vector4(-99, -99, 0, 0)) },
  };
  const material = new THREE.RawShaderMaterial({ name: "meadow", glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: LEAF_FRAG, uniforms, side: THREE.DoubleSide });

  // the squares, each with a box round all that stands in it
  const squares = new Map<number, THREE.Box3>();
  const square = (x: number, z: number) => Math.floor((x + 40) / SQUARE) * 100 + Math.floor((z + 40) / SQUARE);
  const group = new THREE.Group();
  group.name = "meadow";
  const kinds: Kind[] = [];
  let at = 0;
  for (const [name, count] of plan) {
    const first = at;
    at += count;
    const part = m.parts.get(name);
    let pattern: THREE.Mesh | null = null;
    part?.traverse((o) => {
      if ((o as THREE.Mesh).isMesh) pattern = o as THREE.Mesh;
    });
    if (!part || !pattern) continue;
    const mesh0: THREE.Mesh = pattern;
    const shape = mesh0.geometry;
    shape.computeBoundingBox();
    part.updateMatrixWorld(true);
    // from packed corners to the plant as it was made, its foot at the origin
    const own = mesh0.matrixWorld.clone().premultiply(new THREE.Matrix4().makeTranslation(-part.position.x, -part.position.y, -part.position.z));
    const size = shape.boundingBox!.clone().applyMatrix4(own);
    const wide = Math.max(-size.min.x, size.max.x, -size.min.z, size.max.z);
    const some: { square: number; v: number[] }[] = [];
    for (let i = first; i < at; i++) {
      const q = raw.subarray(i * EACH, i * EACH + EACH);
      const chance = q[7] / 32767;
      if (light && chance > FEWER) continue;
      const v = [q[0] / 1000, q[1] / 1000, q[2] / 1000, q[3] / 10000, q[4] / 10000, q[5] / 10000, q[6] / 10000, chance];
      // fewer, and each a little larger: the lawn still covers the ground
      if (light && name.startsWith("lawn")) v[3] *= 1.18;
      const s = square(v[0], v[2]);
      some.push({ square: s, v });
      let box = squares.get(s);
      if (!box) squares.set(s, (box = new THREE.Box3()));
      const r = wide * v[3] + 0.3 + size.max.y * v[3] * 0.12;
      box.expandByPoint(new THREE.Vector3(v[0] - r, v[1], v[2] - r));
      box.expandByPoint(new THREE.Vector3(v[0] + r, v[1] + size.max.y * v[3] + 0.2, v[2] + r));
    }
    if (!some.length) continue;
    some.sort((p, q) => p.square - q.square);
    const all = new Float32Array(some.length * EACH);
    const runs: Kind["runs"] = [];
    some.forEach((s, i) => {
      all.set(s.v, i * EACH);
      const last = runs[runs.length - 1];
      if (last?.square === s.square) last.to = i + 1;
      else runs.push({ square: s.square, from: i, to: i + 1 });
    });
    const buffer = new THREE.InstancedInterleavedBuffer(all.slice(), EACH);
    buffer.setUsage(THREE.DynamicDrawUsage);
    const g = new THREE.InstancedBufferGeometry();
    for (const k of ["position", "normal", "color"]) g.setAttribute(k, shape.getAttribute(k));
    g.setIndex(shape.index);
    g.setAttribute("root", new THREE.InterleavedBufferAttribute(buffer, 4, 0));
    g.setAttribute("way", new THREE.InterleavedBufferAttribute(buffer, 4, 4));
    g.instanceCount = some.length;
    const mesh = new THREE.Mesh(g, material);
    mesh.name = name;
    mesh.matrixAutoUpdate = false;
    mesh.matrix.copy(own);
    mesh.frustumCulled = false;
    mesh.renderOrder = 5; // after the house, which hides a part of it
    group.add(mesh);
    kinds.push({ mesh, buffer, all, runs });
  }

  const seen = new Map<number, boolean>([...squares.keys()].map((k) => [k, true]));
  const ways = Array.from({ length: STROKES }, () => ({ from: new THREE.Vector3(), to: new THREE.Vector3(), x: 0, z: 0 }));
  const end = new THREE.Vector3();
  let way = 0;
  let strokedAt = -99;
  return {
    group,
    air,
    uniforms,
    /** Only what stands in the picture is drawn. */
    thin(frustum: THREE.Frustum, camera: THREE.Camera): void {
      const push = uniforms.uPush.value as THREE.Vector4[];
      // (the oldest stretch fades while the newest grows: its place is the next to be taken)
      const left = 1 - clamp((uniforms.uNow.value - push[way].x) / STRETCH, 0, 1);
      ways.forEach((s, i) => {
        if (uniforms.uNow.value - push[i].y > 2.6) return;
        push[i].z = s.x * (i === (way + 1) % STROKES ? left : 1);
        push[i].w = s.z * (i === (way + 1) % STROKES ? left : 1);
        const v = (uniforms.uStroke.value as THREE.Vector4[])[i];
        end.copy(s.from).applyMatrix4(camera.matrixWorldInverse);
        v.x = end.x / -end.z;
        v.y = end.y / -end.z;
        end.copy(s.to).applyMatrix4(camera.matrixWorldInverse);
        v.z = end.x / -end.z;
        v.w = end.y / -end.z;
      });
      let same = true;
      for (const [k, box] of squares) {
        const now = frustum.intersectsBox(box);
        if (now !== seen.get(k)) same = false;
        seen.set(k, now);
      }
      if (same) return;
      for (const k of kinds) {
        let n = 0;
        const to = k.buffer.array as Float32Array;
        for (const r of k.runs) {
          if (!seen.get(r.square)) continue;
          to.set(k.all.subarray(r.from * EACH, r.to * EACH), n * EACH);
          n += r.to - r.from;
        }
        k.mesh.geometry.instanceCount = n;
        k.mesh.visible = n > 0;
        if (!n) continue;
        k.buffer.clearUpdateRanges();
        k.buffer.addUpdateRange(0, n * EACH);
        k.buffer.needsUpdate = true;
      }
    },
    /** A hand goes through the grass: it is at `p` now. What is within `reach` metres of its way is pushed along. */
    stroke(p: THREE.Vector3, now: number, reach: number): void {
      const push = uniforms.uPush.value as THREE.Vector4[];
      const begin = (at: THREE.Vector3) => {
        way = (way + 1) % STROKES;
        ways[way].from.copy(at);
        ways[way].to.copy(at);
        ways[way].x = ways[way].z = 0;
        push[way].set(strokedAt, strokedAt, 0, 0);
      };
      const rested = now - strokedAt > 0.25;
      uniforms.uReach.value = reach;
      if (rested) {
        // it lay still, or comes in from somewhere else
        strokedAt = now;
        return begin(p);
      }
      const was = ways[way];
      const turned = (p.x - was.to.x) * was.x - (p.y - was.to.y) * was.z < 0;
      if (now - push[way].x > STRETCH || turned) begin(was.to);
      strokedAt = push[way].y = now;
      const s = ways[way];
      s.to.copy(p);
      const dx = p.x - s.from.x;
      const dy = p.y - s.from.y;
      const far = Math.hypot(dx, dy);
      if (!far) return;
      const quick = far / Math.max(now - push[way].x, 0.016);
      const force = clamp(quick / (reach * 12), 0.25, 1) * reach * 2;
      s.x = (dx / far) * force;
      s.z = (-dy / far) * force * 0.6;
    },
    step(now: number): void {
      uniforms.uNow.value = now;
    },
    dispose(): void {
      for (const k of kinds) k.mesh.geometry.dispose();
      material.dispose();
      air.texture.dispose();
    },
  };
}
