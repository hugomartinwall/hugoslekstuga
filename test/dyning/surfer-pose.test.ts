/**
 * The surfer's body, checked by numbers: feet stay on the deck, nothing
 * becomes NaN, no bone grows, and thirty frames a second stand the way a
 * hundred and forty-four do.
 *
 * Node has no picture decoder, so the model is read here by hand: bones,
 * skin and board, without its textures.
 */
import { readFileSync } from "node:fs";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { createSurfer, deckMap, type Surfer, type SurferOptions } from "@/lib/dyning/render/surfer";
import type { RiderPose } from "@/lib/dyning/types";

const FILE = readFileSync("public/dyning/surfer.v1.glb");

type Json = {
  accessors: { bufferView: number; byteOffset?: number; componentType: number; count: number; type: string; normalized?: boolean }[];
  bufferViews: { byteOffset?: number; byteLength: number; byteStride?: number }[];
  materials: { name: string }[];
  meshes: { name: string; primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  nodes: { name: string; mesh?: number; skin?: number; children?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }[];
  skins: { inverseBindMatrices: number; joints: number[] }[];
  scenes: { nodes: number[] }[];
  images?: { bufferView: number }[];
};

function readGlb(file: Buffer): { json: Json; bin: DataView } {
  const jsonLength = file.readUInt32LE(12);
  const json = JSON.parse(file.toString("utf8", 20, 20 + jsonLength)) as Json;
  const at = 20 + jsonLength + 8;
  return { json, bin: new DataView(file.buffer, file.byteOffset + at, file.length - at) };
}

const SIZE: Record<string, number> = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT4: 16 };

function load(): THREE.Group {
  const { json, bin } = readGlb(FILE);
  const read = (i: number): THREE.BufferAttribute => {
    const a = json.accessors[i];
    const v = json.bufferViews[a.bufferView];
    const n = SIZE[a.type];
    const [bytes, get, full]: [number, (o: number) => number, number] = {
      5121: [1, (o: number) => bin.getUint8(o), 255],
      5123: [2, (o: number) => bin.getUint16(o, true), 65535],
      5125: [4, (o: number) => bin.getUint32(o, true), 1],
      5126: [4, (o: number) => bin.getFloat32(o, true), 1],
    }[a.componentType as 5121 | 5123 | 5125 | 5126] as [number, (o: number) => number, number];
    const stride = v.byteStride ?? bytes * n;
    const start = (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
    const out = new Float32Array(a.count * n);
    for (let e = 0; e < a.count; e++) for (let k = 0; k < n; k++) out[e * n + k] = get(start + e * stride + k * bytes) / (a.normalized ? full : 1);
    return new THREE.BufferAttribute(out, n);
  };
  const NAMES: Record<string, string> = { POSITION: "position", NORMAL: "normal", TEXCOORD_0: "uv", COLOR_0: "color", JOINTS_0: "skinIndex", WEIGHTS_0: "skinWeight" };
  const geometry = (p: Json["meshes"][0]["primitives"][0]): THREE.BufferGeometry => {
    const g = new THREE.BufferGeometry();
    for (const [k, i] of Object.entries(p.attributes)) g.setAttribute(NAMES[k], read(i));
    g.setIndex(new THREE.BufferAttribute(Uint32Array.from(read(p.indices).array), 1));
    return g;
  };
  const material = (i: number): THREE.MeshStandardMaterial => {
    const m = new THREE.MeshStandardMaterial();
    m.name = json.materials[i].name;
    return m;
  };
  const joints = new Set(json.skins.flatMap((s) => s.joints));
  const nodes = json.nodes.map((n, i): THREE.Object3D => {
    let o: THREE.Object3D;
    if (joints.has(i)) o = new THREE.Bone();
    else if (n.mesh === undefined) o = new THREE.Group();
    else {
      const parts = json.meshes[n.mesh].primitives.map((p) =>
        n.skin === undefined ? new THREE.Mesh(geometry(p), material(p.material)) : new THREE.SkinnedMesh(geometry(p), material(p.material)),
      );
      if (parts.length === 1) o = parts[0];
      else o = new THREE.Group().add(...parts);
    }
    o.name = n.name;
    if (n.translation) o.position.fromArray(n.translation);
    if (n.rotation) o.quaternion.fromArray(n.rotation);
    if (n.scale) o.scale.fromArray(n.scale);
    return o;
  });
  json.nodes.forEach((n, i) => n.children?.forEach((c) => nodes[i].add(nodes[c])));
  const scene = new THREE.Group();
  json.scenes[0].nodes.forEach((n) => scene.add(nodes[n]));
  scene.updateMatrixWorld(true);
  json.nodes.forEach((n, i) => {
    if (n.skin === undefined) return;
    const s = json.skins[n.skin];
    const inv = read(s.inverseBindMatrices).array;
    const mesh = nodes[i] as THREE.SkinnedMesh;
    mesh.bind(new THREE.Skeleton(s.joints.map((j) => nodes[j] as THREE.Bone), s.joints.map((_, k) => new THREE.Matrix4().fromArray(inv, k * 16))), new THREE.Matrix4());
  });
  return scene;
}

const make = (o?: SurferOptions): Surfer => createSurfer({ scene: load() }, o);

const STILL: RiderPose = {
  mode: "ride", modeTime: 5, crouch: 0, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 10, spin: 0, grab: 0, joy: 0, shock: 0,
};

/** Numbers that come out the same every time. */
function dice(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function anyPose(r: () => number, mode: RiderPose["mode"]): RiderPose {
  const s = (): number => r() * 2 - 1;
  return {
    mode, modeTime: r() * 4, crouch: r(), rail: s(), turn: s(), weight: s(), pop: r() < 0.3 ? r() : 0, barrel: r() < 0.4 ? r() : 0,
    wall: ([-1, 0, 1] as const)[Math.floor(r() * 3)], wobble: r() < 0.4 ? r() : 0, speed: r() * 28, spin: s() * 9, grab: r(), joy: r() < 0.3 ? r() : 0, shock: r() * 5 - 1,
  };
}

const bones = (s: Surfer): Map<string, THREE.Bone> => new Map(s.body.skeleton.bones.map((b) => [b.name, b]));
const where = (o: THREE.Object3D): THREE.Vector3 => new THREE.Vector3().setFromMatrixPosition(o.matrixWorld);

/** The lowest the sole of a foot gets over the deck, and the highest its middle: metres, seen from the board. */
function soles(s: Surfer): { side: "L" | "R"; low: number; ankle: THREE.Vector3; off: number }[] {
  s.group.updateMatrixWorld(true);
  s.body.skeleton.update();
  const deck = deckMap(s.board);
  const inv = new THREE.Matrix4().copy(s.board.matrixWorld).invert();
  const p = s.body.geometry.attributes.position;
  const ix = s.body.geometry.attributes.skinIndex;
  const wt = s.body.geometry.attributes.skinWeight;
  const v = new THREE.Vector3();
  return (["L", "R"] as const).map((side) => {
    const mine = new Set(s.body.skeleton.bones.flatMap((b, i) => (b.name === `foot_${side}` || b.name === `toe_${side}` ? [i] : [])));
    let low = Infinity;
    let off = 0;
    let n = 0;
    for (let i = 0; i < p.count; i++) {
      // Only what belongs to the foot, and of that only its underside in the rest pose.
      let w = 0;
      for (let k = 0; k < 4; k++) if (mine.has(ix.getComponent(i, k))) w += wt.getComponent(i, k);
      if (w < 0.98 || p.getY(i) > 0.012) continue;
      s.body.getVertexPosition(i, v);
      v.applyMatrix4(s.body.matrixWorld).applyMatrix4(inv);
      const h = v.y - deck(v.x, v.z);
      low = Math.min(low, h);
      off += h;
      n++;
    }
    return { side, low, off: off / n, ankle: where(bones(s).get(`foot_${side}`)!).applyMatrix4(inv) };
  });
}

function finite(s: Surfer): boolean {
  s.group.updateMatrixWorld(true);
  const ok = (o: THREE.Object3D): boolean => o.matrixWorld.elements.every(Number.isFinite);
  let all = ok(s.board);
  s.group.traverse((o) => {
    all &&= ok(o);
    if (o.name === "leash") all &&= Array.from((o as THREE.Mesh).geometry.attributes.position.array).every(Number.isFinite);
  });
  return all;
}

describe("the model", () => {
  const { json } = readGlb(FILE);
  const count = (name: string): number => json.meshes.filter((m) => m.name.startsWith(name)).flatMap((m) => m.primitives).reduce((n, p) => n + json.accessors[p.indices].count / 3, 0);

  it("keeps to its size", () => {
    expect(FILE.length).toBeLessThan(1_600_000);
    expect(count("body")).toBeGreaterThan(8000);
    expect(count("body")).toBeLessThanOrEqual(14000);
    expect(count("board")).toBeGreaterThan(3000);
    expect(count("board")).toBeLessThanOrEqual(5000);
  });

  it("has the bones and the materials the game asks for", () => {
    const names = new Set(json.nodes.map((n) => n.name));
    for (const b of ["hips", "spine", "chest", "neck", "head", "hair_1", "hair_2", "hair_3"]) expect(names).toContain(b);
    for (const b of ["clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"]) for (const s of ["L", "R"]) expect(names).toContain(`${b}_${s}`);
    expect(json.materials.map((m) => m.name)).toEqual(expect.arrayContaining(["deck", "board_bottom", "fins"]));
  });

  it("stands on the ground, faces +Z, and is as tall as a person", () => {
    const scene = load();
    const at = (n: string): THREE.Vector3 => where(scene.getObjectByName(n)!);
    expect(at("toe_L").z).toBeGreaterThan(at("foot_L").z);
    expect(at("hand_L").x).toBeGreaterThan(0.3);
    const box = new THREE.Box3().setFromBufferAttribute((scene.getObjectByName("body") as THREE.SkinnedMesh).geometry.attributes.position as THREE.BufferAttribute);
    expect(box.min.y).toBeCloseTo(0, 2);
    expect(box.max.y).toBeGreaterThan(1.7);
    expect(box.max.y).toBeLessThan(1.82);
  });

  it("has a deck that a picture fits: nose at v = 1, once across", () => {
    const { board } = make();
    const g = board.geometry;
    const mats = board.material as THREE.Material[];
    const deck = g.groups.find((x) => mats[x.materialIndex!].name === "deck")!;
    let nose = { z: -9, v: 0 };
    let tail = { z: 9, v: 0 };
    for (let i = deck.start; i < deck.start + deck.count; i++) {
      const k = g.index!.getX(i);
      const z = g.attributes.position.getZ(k);
      const u = g.attributes.uv.getX(k);
      const v = g.attributes.uv.getY(k);
      expect(u).toBeGreaterThanOrEqual(-0.001);
      expect(u).toBeLessThanOrEqual(1.001);
      if (z > nose.z) nose = { z, v };
      if (z < tail.z) tail = { z, v };
    }
    expect(nose.v).toBeGreaterThan(0.98);
    expect(tail.v).toBeLessThan(0.02);
  });

  it("moves a sleeve's end and the arm in it as one, and has no more than its triangles", () => {
    const s = make();
    const b = bones(s);
    s.group.updateMatrixWorld(true);
    const g = s.body.geometry;
    const v = new THREE.Vector3();
    for (const side of ["L", "R"]) {
      const from = where(b.get(`upperarm_${side}`)!);
      const along = where(b.get(`forearm_${side}`)!).sub(from).normalize();
      const mine = s.body.skeleton.bones.findIndex((x) => x.name === `upperarm_${side}`);
      let n = 0;
      for (let i = 0; i < g.attributes.position.count; i++) {
        v.fromBufferAttribute(g.attributes.position, i).sub(from);
        const t = v.dot(along);
        // The last two centimetres of the sleeve, skin and cloth: 0.168 m down the arm.
        if (t < 0.15 || t > 0.171 || v.addScaledVector(along, -t).length() > 0.085) continue;
        let w = 0;
        for (let k = 0; k < 4; k++) if (g.attributes.skinIndex.getComponent(i, k) === mine) w += g.attributes.skinWeight.getComponent(i, k);
        expect(w, `vertex ${i} at the end of sleeve ${side}`).toBeGreaterThan(0.97);
        n++;
      }
      expect(n).toBeGreaterThan(30);
    }
  });
});

describe("the surface", () => {
  it("finds its places in three's own shader, and keeps body and board apart", () => {
    const s = make();
    const print = (m: THREE.Material): string => {
      const shader = { uniforms: {}, vertexShader: "", fragmentShader: THREE.ShaderLib.standard.fragmentShader };
      m.onBeforeCompile(shader as unknown as THREE.WebGLProgramParametersWithUniforms, null as unknown as THREE.WebGLRenderer);
      return shader.fragmentShader;
    };
    // A chunk three has renamed would be skipped without a word, and he would be plastic again.
    const body = [s.body.material].flat().map(print);
    for (const f of body) for (const part of ["float dyRipples(", "float dyHair =", "vec3 creep ="]) expect(f).toContain(part);
    const board = [s.board.material].flat().map(print);
    expect(board).toHaveLength(3);
    for (const f of board) for (const part of ["float dyRipples(", "float gloss ="]) expect(f).toContain(part);
    // The stage looks for these two, to put the game's air in front of him.
    for (const f of [...body, ...board]) for (const part of ["#include <common>", "#include <opaque_fragment>"]) expect(f).toContain(part);
    const keys = [s.body.material, s.board.material].map((m) => [m].flat()[0].customProgramCacheKey());
    expect(keys[0]).not.toBe(keys[1]);
  });
});

describe("the stance", () => {
  it("keeps both soles on the deck, whatever the rider does", () => {
    const s = make({ bank: 0.5 });
    const r = dice(4);
    let t = 0;
    let home: THREE.Vector3[] | null = null;
    for (let i = 0; i < 90; i++) {
      const p = anyPose(r, r() < 0.75 ? "ride" : "air");
      s.group.rotation.set((r() - 0.5) * 2, r() * 6, (r() - 0.5) * 2);
      const n = 1 + Math.floor(r() * 12);
      for (let k = 0; k < n; k++) s.update(0.004 + r() * 0.05, p, (t += 0.03));
      const f = soles(s);
      home ??= f.map((x) => x.ankle);
      f.forEach((x, k) => {
        expect(x.ankle.distanceTo(home![k]), `${x.side} foot slid`).toBeLessThan(0.002);
        expect(x.low, `${x.side} foot through the deck`).toBeGreaterThan(-0.012);
        expect(Math.abs(x.off), `${x.side} foot off the deck`).toBeLessThan(0.012);
      });
    }
  });

  it("stands regular: left foot in front, the back one over the pad, toes to the right rail", () => {
    const s = make();
    for (let i = 0; i < 60; i++) s.update(1 / 60, STILL, i / 60);
    const [front, back] = soles(s);
    expect(front.ankle.z).toBeGreaterThan(0.2);
    expect(back.ankle.z).toBeLessThan(-0.405);
    expect(back.ankle.z).toBeGreaterThan(-0.835);
    const b = bones(s);
    const toe = where(b.get("toe_R")!).sub(where(b.get("foot_R")!));
    expect(toe.x).toBeLessThan(-0.08);
  });

  it("folds up when the face gets steep, whichever side the wave is on", () => {
    for (const wall of [-1, 1] as const) {
      const [level, down] = [0, 0.62].map((pitch) => {
        const s = make({ bank: 0.5 });
        s.group.rotation.x = pitch;
        for (let i = 0; i < 120; i++) s.update(1 / 60, { ...STILL, wall }, i / 60);
        s.group.updateMatrixWorld(true);
        return s.board.worldToLocal(where(bones(s).get("hips")!)).y;
      });
      expect(level - down, `wall ${wall}`).toBeGreaterThan(0.04);
    }
  });

  it("drops in along the board when his back is to the wall: one hand ahead of him, one behind", () => {
    const s = make({ bank: 0.5 });
    s.group.rotation.x = 0.62;
    for (let i = 0; i < 120; i++) s.update(1 / 60, { ...STILL, wall: -1 }, i / 60);
    s.group.updateMatrixWorld(true);
    const at = (n: string): THREE.Vector3 => s.board.worldToLocal(where(bones(s).get(n)!));
    expect(at("hand_L").z - at("upperarm_L").z).toBeGreaterThan(0.3);
    expect(at("hand_R").z - at("upperarm_R").z).toBeLessThan(-0.25);
  });

  it("holds the rail from below: no finger comes up through the deck", () => {
    for (const p of [{ mode: "air", grab: 1 }, { mode: "ride", barrel: 1, wall: -1, crouch: 0.4 }] as const) {
      const s = make({ bank: 0.5 });
      // Tipped the way it lies on a wall: that is where the hand sits highest on the rail.
      s.group.rotation.set(-0.24, 0, 0.31);
      for (let i = 0; i < 90; i++) s.update(1 / 60, { ...STILL, ...p, modeTime: i / 60 }, i / 60);
      s.group.updateMatrixWorld(true);
      s.body.skeleton.update();
      const deck = deckMap(s.board);
      const inv = new THREE.Matrix4().copy(s.board.matrixWorld).invert();
      const mine = s.body.skeleton.bones.findIndex((b) => b.name === "fingers_R");
      const { position, skinIndex, skinWeight } = s.body.geometry.attributes;
      const b = s.board.geometry.attributes.position;
      const v = new THREE.Vector3();
      let under = 0;
      for (let i = 0; i < position.count; i++) {
        let w = 0;
        for (let k = 0; k < 4; k++) if (skinIndex.getComponent(i, k) === mine) w += skinWeight.getComponent(i, k);
        if (w < 0.9) continue;
        s.body.getVertexPosition(i, v);
        v.applyMatrix4(s.body.matrixWorld).applyMatrix4(inv);
        let wide = 0;
        for (let k = 0; k < b.count; k++) if (Math.abs(b.getZ(k) - v.z) < 0.04) wide = Math.max(wide, Math.abs(b.getX(k)));
        // Beside the board they may be anywhere; over it they are under it.
        if (Math.abs(v.x) > wide - 0.03) continue;
        expect(v.y, `${p.mode}: a finger ${(wide - Math.abs(v.x)).toFixed(3)} m in from the rail`).toBeLessThan(deck(v.x, v.z) - 0.008);
        under++;
      }
      expect(under, `${p.mode}: fingers round the rail`).toBeGreaterThan(20);
    }
  });

  it("lays a knee on the deck, not in it", () => {
    const r = dice(33);
    const low = [{ barrel: 1, wall: 1, crouch: 0.4 }, { barrel: 1, wall: -1, crouch: 0.4 }, { rail: 1, turn: 0.75, wall: 1, speed: 14, crouch: 0.2 }] as const;
    for (let n = 0; n < 40; n++) {
      const s = make({ bank: 0.5 });
      s.group.rotation.set((r() - 0.3) * 1.2, 0, (r() - 0.5) * 1.4);
      const p = n < 12 ? { ...STILL, ...low[n % 3] } : anyPose(r, "ride");
      for (let i = 0; i < 40; i++) s.update(1 / 30, p, i / 30);
      s.group.updateMatrixWorld(true);
      const deck = deckMap(s.board);
      for (const side of ["L", "R"]) {
        const knee = s.board.worldToLocal(where(bones(s).get(`shin_${side}`)!));
        expect(knee.y - deck(0, knee.z), `knee ${side}, ${n}`).toBeGreaterThan(0.036);
      }
    }
  });

  it("never stretches a bone", () => {
    const s = make({ bank: 0.5 });
    const b = bones(s);
    const rest = new Map<string, number>();
    s.group.updateMatrixWorld(true);
    for (const x of b.values()) if ((x.parent as THREE.Bone).isBone) rest.set(x.name, where(x).distanceTo(where(x.parent!)));
    const r = dice(9);
    for (let i = 0; i < 160; i++) {
      s.group.rotation.set(r() * 6, r() * 6, r() * 6);
      s.update(r() * 0.1, anyPose(r, (["ride", "air", "fall"] as const)[Math.floor(r() * 3)]), i * 0.05);
      s.group.updateMatrixWorld(true);
      for (const [name, l] of rest) expect(where(b.get(name)!).distanceTo(where(b.get(name)!.parent!)), name).toBeCloseTo(l, 4);
    }
  });

  it("bends no knee or elbow backwards", () => {
    const s = make({ bank: 0.5 });
    const b = bones(s);
    const r = dice(21);
    const pole = new THREE.Vector3();
    for (let i = 0; i < 200; i++) {
      s.group.rotation.set((r() - 0.5) * 2, r() * 6, (r() - 0.5) * 2);
      s.update(0.03, anyPose(r, r() < 0.6 ? "ride" : "air"), i * 0.03);
      s.group.updateMatrixWorld(true);
      for (const side of ["L", "R"]) {
        const [hip, knee, ankle, toe] = [`thigh_${side}`, `shin_${side}`, `foot_${side}`, `toe_${side}`].map((n) => where(b.get(n)!));
        // The knee lies on the toes' side of the line from hip to ankle.
        pole.copy(knee).sub(hip.clone().lerp(ankle, knee.distanceTo(hip) / (knee.distanceTo(hip) + knee.distanceTo(ankle))));
        if (pole.length() > 0.02) expect(pole.dot(toe.sub(ankle)), `knee ${side}`).toBeGreaterThan(-0.004);
      }
    }
  });
});

describe("nothing snaps", () => {
  const FPS = 60;
  const facing = (o: THREE.Object3D): THREE.Quaternion => o.getWorldQuaternion(new THREE.Quaternion());
  const PARTS = ["hips", "chest", "head", "upperarm_L", "upperarm_R", "forearm_L", "forearm_R", "twist_R", "hand_L", "hand_R", "thigh_L", "thigh_R", "shin_L", "shin_R"];

  /** Plays `frame` and says how far the board and each part of the body turned in the world between one frame and the next, at most: radians. */
  function furthest(s: Surfer, frames: number, frame: (i: number) => RiderPose): Map<string, number> {
    const parts: [string, THREE.Object3D][] = [["board", s.board], ...PARTS.map((n) => [n, bones(s).get(n)!] as [string, THREE.Object3D])];
    const was = parts.map(([, o]) => facing(o));
    const most = new Map<string, number>();
    for (let i = 0; i < frames; i++) {
      const p = frame(i);
      s.update(1 / FPS, p, i / FPS);
      s.group.updateMatrixWorld(true);
      parts.forEach(([n, o], k) => {
        const q = facing(o);
        most.set(n, Math.max(most.get(n) ?? 0, q.angleTo(was[k])));
        was[k].copy(q);
      });
    }
    return most;
  }

  // The simulation lays the board flat between one frame and the next, and what it shows can be a frame behind its mode.
  for (const [mode, late] of [["ride", 0], ["ride", 1], ["fall", 0], ["fall", 1]] as const) {
    it(`when he ${mode === "ride" ? "lands" : "falls"}, with the sea ${late ? "one frame behind" : "at once"}`, () => {
      const s = make({ bank: 0.5 });
      const flying = new THREE.Quaternion().setFromEuler(new THREE.Euler(-0.5, 0.3, 0.35));
      const flat = new THREE.Quaternion().setFromEuler(new THREE.Euler(0.15, 0.2, -0.1));
      s.group.quaternion.copy(flying);
      for (let i = 0; i < 40; i++) s.update(1 / FPS, { ...STILL, mode: "air", modeTime: i / FPS, rail: 0.4, turn: 0.3 }, 0);
      s.group.updateMatrixWorld(true);
      expect(flying.angleTo(flat)).toBeGreaterThan(0.6);
      const most = furthest(s, 45, (i) => {
        if (i >= late) s.group.quaternion.copy(flat);
        return { ...STILL, mode, modeTime: i / FPS, rail: 0.4, turn: 0.3 };
      });
      for (const [n, a] of most) expect(a, n).toBeLessThan(0.26);
      if (mode === "fall") return;
      // And then it lies on the water.
      for (let i = 0; i < 30; i++) s.update(1 / FPS, STILL, 1);
      s.group.updateMatrixWorld(true);
      expect(facing(s.board).angleTo(flat)).toBeLessThan(0.01);
    });
  }

  it("while the back hand takes the rail in a barrel, and lets it go", () => {
    const s = make({ bank: 0.5 });
    const ramp = (i: number, a: number, b: number): number => Math.min(1, Math.max(0, (i - a) / (b - a)));
    for (let i = 0; i < 60; i++) s.update(1 / FPS, { ...STILL, wall: -1, joy: 1, speed: 13 }, 0);
    s.group.updateMatrixWorld(true);
    const most = furthest(s, 150, (i) => ({ ...STILL, wall: -1, speed: 13, joy: 1 - ramp(i, 0, 30), crouch: 0.4 * ramp(i, 10, 25), barrel: ramp(i, 10, 25) - ramp(i, 90, 102) }));
    for (const [n, a] of most) expect(a, n).toBeLessThan(0.36);
  });

  it("when the sea rattles the board: the legs take it, the head stays", () => {
    const s = make({ bank: 0.5 });
    const swing = (o: THREE.Object3D, rest: THREE.Quaternion): number => facing(o).angleTo(rest);
    for (let i = 0; i < 90; i++) s.update(1 / FPS, STILL, 0);
    s.group.updateMatrixWorld(true);
    const head = bones(s).get("head")!;
    const from = [facing(s.board), facing(head)];
    let [board, body] = [0, 0];
    for (let i = 0; i < 120; i++) {
      s.group.rotation.x = 0.14 * Math.sin((i / FPS) * 2 * Math.PI * 4);
      s.update(1 / FPS, STILL, 0);
      s.group.updateMatrixWorld(true);
      board = Math.max(board, swing(s.board, from[0]));
      body = Math.max(body, swing(head, from[1]));
    }
    expect(board).toBeGreaterThan(0.13);
    expect(body).toBeLessThan(board * 0.4);
  });
});

describe("whatever comes in", () => {
  it("stays finite under any numbers at all, and through every change of mode", () => {
    const s = make({ bank: 0.5 });
    const r = dice(77);
    const bad = [NaN, Infinity, -Infinity, 1e9, -1e9, 0];
    for (let i = 0; i < 900; i++) {
      const p = anyPose(r, (["ride", "air", "fall"] as const)[Math.floor(r() * 3)]) as Record<string, unknown>;
      if (r() < 0.5) for (const k of Object.keys(p)) if (k !== "mode" && r() < 0.3) p[k] = bad[Math.floor(r() * bad.length)];
      s.group.position.set(r() * 400, r() * 10, r() * 400);
      s.group.quaternion.set(r() - 0.5, r() - 0.5, r() - 0.5, r() - 0.5).normalize();
      s.update(r() < 0.1 ? [0, 5, NaN, -1][i % 4] : r() * 0.1, p as RiderPose, r() < 0.05 ? NaN : i * 0.02);
      expect(finite(s), `step ${i}: ${JSON.stringify(p)}`).toBe(true);
    }
  });

  it("is himself again a second after the sea has thrown the board about", () => {
    const [thrown, spared] = [make({ bank: 0.5 }), make({ bank: 0.5 })];
    let t = 0;
    const run = (frames: number, turn?: (i: number) => void): void => {
      for (let i = 0; i < frames; i++) {
        turn?.(i);
        t += 1 / 60;
        for (const s of [thrown, spared]) s.update(1 / 60, STILL, t);
        expect(finite(thrown), `frame ${i}`).toBe(true);
      }
    };
    run(60);
    // Over and over, further than anybody can lean, for as long as a bad wipe-out takes.
    const r = dice(5);
    const axis = new THREE.Vector3();
    run(240, (i) => {
      if (i % 30 === 0) axis.set(r() - 0.5, 0, r() - 0.5).normalize();
      thrown.group.quaternion.premultiply(new THREE.Quaternion().setFromAxisAngle(axis, 0.35));
    });
    thrown.group.quaternion.identity();
    run(90);
    spared.group.updateMatrixWorld(true);
    for (const n of ["hips", "chest", "head", "hand_L", "hand_R"]) expect(where(bones(thrown).get(n)!).distanceTo(where(bones(spared).get(n)!)), n).toBeLessThan(0.01);
  });

  it("lets go of the board in a fall, keeps it on the leash, and is back on it afterwards", () => {
    const s = make();
    let t = 0;
    const run = (p: RiderPose, seconds: number): void => {
      for (let i = 0; i < seconds * 60; i++) s.update(1 / 60, { ...p, modeTime: p.mode === "ride" ? 9 : i / 60 }, (t += 1 / 60));
      s.group.updateMatrixWorld(true);
    };
    run(STILL, 1);
    run({ ...STILL, mode: "fall", speed: 0 }, 1);
    const hips = where(bones(s).get("hips")!);
    const gap = where(s.board).distanceTo(hips);
    expect(gap).toBeGreaterThan(0.8);
    expect(gap).toBeLessThan(2.4);
    expect(hips.length()).toBeLessThan(1.1);
    run(STILL, 1);
    expect(where(s.board).length()).toBeLessThan(1e-3);
    for (const f of soles(s)) expect(Math.abs(f.off)).toBeLessThan(0.012);
  });

  it("stands the same at 30 and at 144 frames a second", () => {
    const at = (hz: number): THREE.Vector3[] => {
      const s = make({ bank: 0.5, reducedMotion: () => true });
      const p = { ...STILL };
      for (let i = 0; i <= hz * 2; i++) {
        const t = i / hz;
        const turn = t > 0.5 ? 0.6 : 0;
        s.update(1 / hz, { ...p, turn, rail: turn, wall: 1 }, 40 + t);
      }
      s.group.updateMatrixWorld(true);
      return ["hips", "chest", "head", "hand_L", "hand_R"].map((n) => where(bones(s).get(n)!));
    };
    const a = at(30);
    const b = at(144);
    a.forEach((p, i) => expect(p.distanceTo(b[i])).toBeLessThan(0.012));
  });
});
