/**
 * How he moves off the board, checked by numbers: feet stay where they come
 * down, hands where they hold on, nothing bends the wrong way, nothing pops
 * whatever order things come in, and thirty frames a second go the way a
 * hundred and forty-four do. How it looks is another matter: that was judged by
 * eye, on film strips.
 */
import { readFileSync } from "node:fs";
import * as THREE from "three";
import { describe, expect, it } from "vitest";
import { strideAt } from "@/lib/dyning/content/legs";
import { MACHINE } from "@/lib/dyning/content/moped";
import { createSurfer, type IslandSurfer } from "@/lib/dyning/render/surfer";
import { JOINTS, KEPT, Mix, UP, unpackMoves, type Clip } from "@/lib/dyning/render/gait/clips";
import type { Ground } from "@/lib/dyning/render/gait/feet";
import { createRig, SIDES, type Limb, type Rig } from "@/lib/dyning/render/gait/rig";
import { createWalk, type Man, type Walk } from "@/lib/dyning/render/gait/walk";
import type { Frame, Gesture, LooseBoard, Move, RiderPose, V3, WalkPose } from "@/lib/dyning/types";

const DEG = Math.PI / 180;
const FILE = readFileSync("public/dyning/moves.v1.bin");
const bytes = FILE.buffer.slice(FILE.byteOffset, FILE.byteOffset + FILE.length) as ArrayBuffer;
const library = unpackMoves(bytes);

// ---------------------------------------------------------------- a man without a picture of him

type Json = {
  accessors: { bufferView: number; byteOffset?: number; componentType: number; count: number; type: string; normalized?: boolean }[];
  bufferViews: { byteOffset?: number; byteStride?: number }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number }[] }[];
  nodes: { name: string; mesh?: number; skin?: number; children?: number[]; translation?: number[]; rotation?: number[]; scale?: number[] }[];
  skins: { joints: number[] }[];
  scenes: { nodes: number[] }[];
};

/** Bones, and one triangle of skin so that there is something to hang on them. */
function load(name: string): THREE.Group {
  const file = readFileSync(`public/dyning/${name}`);
  const json = JSON.parse(file.toString("utf8", 20, 20 + file.readUInt32LE(12))) as Json;
  const joints = new Set(json.skins.flatMap((s) => s.joints));
  const nodes = json.nodes.map((n, i): THREE.Object3D => {
    const o = joints.has(i) ? new THREE.Bone() : new THREE.Group();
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
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(9), 3));
  g.setAttribute("skinIndex", new THREE.BufferAttribute(new Uint16Array(12), 4));
  g.setAttribute("skinWeight", new THREE.BufferAttribute(Float32Array.from([1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0]), 4));
  const skin = new THREE.SkinnedMesh(g, new THREE.MeshStandardMaterial());
  skin.name = "body";
  scene.add(skin);
  skin.bind(new THREE.Skeleton(json.skins[0].joints.map((j) => nodes[j] as THREE.Bone)), new THREE.Matrix4());
  return scene;
}
const MEN = ["man.v1.glb", "surfer.v1.glb"];

const floorOf = (h: (x: number, z: number) => number): Ground => (x, y, z, drop, out) => {
  const f = h(x, z);
  if (y < f || y - drop > f) return false;
  out.d = y - f;
  out.p[0] = x;
  out.p[1] = f;
  out.p[2] = z;
  const e = 0.01;
  const nx = -(h(x + e, z) - h(x - e, z)) / (2 * e);
  const nz = -(h(x, z + e) - h(x, z - e)) / (2 * e);
  const l = Math.hypot(nx, 1, nz);
  out.n[0] = nx / l;
  out.n[1] = 1 / l;
  out.n[2] = nz / l;
  return true;
};
const flat = floorOf(() => 0);

function somebody(who = MEN[0], ground: Ground | null = flat): { rig: Rig; walk: Walk } {
  const rig = createRig(load(who), who);
  return { rig, walk: createWalk(rig, library, { calm: () => false, ground: () => ground, lift: () => 0 }) };
}
const still = (over: Partial<WalkPose> = {}): WalkPose => ({
  move: "ground", time: 0, k: 0, speed: 0, rise: 0, turn: 0, slope: 0, stride: 0, side: 0, grip: [null, null], ledge: 0, flip: 0, spin: 0, crouch: 0, shock: 0, carry: false, wet: 0, puff: 0, look: null, gesture: null, ...over,
});
const stands = (): Man => ({ pos: [0, 0, 0], vel: [0, 0, 0], yaw: 0, pose: still() });
/** As the walker would: on by so much, and his strides counted by the way he goes. */
function goes(m: Man, v: number, turn: number, dt: number): void {
  m.yaw += turn * dt;
  m.vel = [Math.sin(m.yaw) * v, 0, Math.cos(m.yaw) * v];
  m.pos = [m.pos[0] + m.vel[0] * dt, m.pos[1], m.pos[2] + m.vel[2] * dt];
  m.pose.speed = v;
  m.pose.turn = turn;
  m.pose.stride += (v / strideAt(v)) * dt;
}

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

/** How far a knee or an elbow is folded, degrees: nought is straight, less than that the wrong way. */
function fold(rig: Rig, l: Limb): number {
  const q = rig.Q[l.a].clone().invert().multiply(rig.Q[l.b]);
  const s = q.w < 0 ? -1 : 1;
  // At rest it is a little bent already.
  return (2 * Math.atan2(s * (q.x * l.h.x + q.y * l.h.y + q.z * l.h.z), Math.abs(q.w)) + l.d1.angleTo(l.d2)) / DEG;
}
const bend = (rig: Rig, a: string, b: string): number => rig.Q[rig.at[a]].angleTo(rig.Q[rig.at[b]]) / DEG;

/** What a body can do: said once, held always. */
function wellMade(rig: Rig, when: string): void {
  for (const s of SIDES) {
    const knee = fold(rig, rig.legs[s]);
    const elbow = fold(rig, rig.arms[s]);
    expect(knee, `knee ${s}, ${when}`).toBeGreaterThan(-1);
    expect(knee, `knee ${s}, ${when}`).toBeLessThan(158);
    expect(elbow, `elbow ${s}, ${when}`).toBeGreaterThan(-1);
    expect(elbow, `elbow ${s}, ${when}`).toBeLessThan(158);
    expect(bend(rig, `shin_${s}`, `foot_${s}`), `ankle ${s}, ${when}`).toBeLessThan(64);
    expect(bend(rig, `forearm_${s}`, `hand_${s}`), `wrist ${s}, ${when}`).toBeLessThan(118);
    expect(bend(rig, `foot_${s}`, `toe_${s}`), `toes ${s}, ${when}`).toBeLessThan(72);
  }
  expect(bend(rig, "chest", "head"), `neck, ${when}`).toBeLessThan(84);
  expect(bend(rig, "hips", "chest"), `back, ${when}`).toBeLessThan(80);
  for (let i = 0; i < rig.Q.length; i++) expect(Number.isFinite(rig.Q[i].x + rig.Q[i].y + rig.Q[i].z + rig.Q[i].w + rig.P[i].x + rig.P[i].y + rig.P[i].z)).toBe(true);
}

/** The points a foot stands on, in the world. */
function soles(rig: Rig, walk: Walk): { heel: THREE.Vector3; ball: THREE.Vector3; planted: boolean }[] {
  return SIDES.map((s, i) => {
    const a = rig.at[`foot_${s}`];
    const t = rig.restP[rig.at[`toe_${s}`]];
    const r = rig.restP[a];
    const put = (v: THREE.Vector3): THREE.Vector3 => v.applyQuaternion(rig.Q[a]).add(rig.P[a]).add(walk.origin);
    return { heel: put(new THREE.Vector3(0, -r.y, -0.045)), ball: put(new THREE.Vector3(t.x - r.x, -r.y, t.z - r.z)), planted: walk.feet.foot[i].planted };
  });
}

/** Watches feet that are down: how far each point of them has crept since it touched, m. */
function watch(h: (x: number, z: number) => number = () => 0): { see(rig: Rig, walk: Walk): void; crept: number; lowest: number } {
  const at: ({ heel?: THREE.Vector3; ball?: THREE.Vector3 } | null)[] = [null, null];
  const w = {
    crept: 0,
    lowest: 9,
    see(rig: Rig, walk: Walk): void {
      soles(rig, walk).forEach((f, i) => {
        for (const k of ["heel", "ball"] as const) w.lowest = Math.min(w.lowest, f[k].y - h(f[k].x, f[k].z));
        if (!f.planted) {
          at[i] = null;
          return;
        }
        const l = (at[i] ??= {});
        for (const k of ["heel", "ball"] as const) {
          if (f[k].y - h(f[k].x, f[k].z) > 0.008) continue;
          l[k] ??= f[k].clone();
          w.crept = Math.max(w.crept, Math.hypot(f[k].x - l[k].x, f[k].z - l[k].z));
        }
      });
    },
  };
  return w;
}

// ---------------------------------------------------------------- the library

const NEEDED = [
  "idle", "idle_b", "idle_look", "idle_tired", "stroll", "walk", "brisk", "jog", "run", "fast", "sprint", "stop", "leap", "spring", "jump", "land", "roll", "slide", "tumble", "fall", "tuck", "dive",
  "vault", "up_low", "up_high", "wall_up", "hang", "shimmy", "climb", "zip", "swing", "rope", "balance", "crawl", "breast", "tread", "under", "hop_on", "climb_on", "hop_off",
  "sit", "sit_edge", "lean", "hammock", "pick", "whistle", "wave", "cheer", "shaka", "point", "ring", "pay", "phone", "shake", "talk", "talk_b", "talk_c", "dance", "dance_b", "dance_c", "stretch",
];
const between = (c: Clip, a: number, b: number, j: number): number => {
  let d = 0;
  for (let k = 0; k < 4; k++) d += c.q[(a * JOINTS + j) * 4 + k] * c.q[(b * JOINTS + j) * 4 + k];
  return (2 * Math.acos(Math.min(1, Math.abs(d)))) / DEG;
};

describe("the library", () => {
  it("is small and has everything", () => {
    expect(FILE.length).toBeLessThan(1_200_000);
    for (const n of NEEDED) expect(library.all.has(n), n).toBe(true);
    expect(() => library.get("moonwalk")).toThrow();
  });

  it("goes on from the last picture of a loop to the first as it goes on between any two", () => {
    for (const c of library.all.values()) {
      if (!c.loop) continue;
      for (let j = 0; j < JOINTS; j++) {
        let most = 0;
        for (let i = 1; i < c.n; i++) most = Math.max(most, between(c, i - 1, i, j));
        expect(between(c, c.n - 1, 0, j), `${c.name}, ${KEPT[j]}`).toBeLessThan(most * 1.25 + 1);
      }
      const h = (i: number): THREE.Vector3 => new THREE.Vector3(c.h[i * 3], c.h[i * 3 + 1], c.h[i * 3 + 2]);
      let most = 0;
      for (let i = 1; i < c.n; i++) most = Math.max(most, h(i).distanceTo(h(i - 1)));
      expect(h(0).distanceTo(h(c.n - 1)), `${c.name}, hips`).toBeLessThan(most * 1.25 + 0.002);
    }
  });

  it("does not jerk", () => {
    for (const c of library.all.values()) {
      // What spins as a whole is another matter.
      if (c.name === "roll" || c.name === "tumble") continue;
      for (let j = 0; j < JOINTS; j++) for (let i = 1; i < c.n; i++) expect(between(c, i - 1, i, j), `${c.name}, ${KEPT[j]} at ${i}`).toBeLessThan(50);
    }
  });

  it("puts the left foot down at nought and the right one at a half, in every gait", () => {
    const gaits = ["stroll", "walk", "brisk", "jog", "run", "fast", "sprint"].map((n) => library.get(n));
    gaits.forEach((c, i) => {
      if (i) expect(c.speed).toBeGreaterThan(gaits[i - 1].speed);
      expect(c.down[0] & 1, `${c.name}: left at 0`).toBe(1);
      expect(c.down[c.n / 2] & 2, `${c.name}: right at a half`).toBe(2);
      // And not before.
      expect(c.down[c.n - 2] & 1, `${c.name}: left before it`).toBe(0);
    });
  });
});

// ---------------------------------------------------------------- walking and running

describe("on the ground", () => {
  it("does not slide, at any speed, on any screen", () => {
    for (const who of MEN) {
      for (const fps of [30, 60, 144]) {
        for (const v of [0.4, 0.8, 1.4, 1.7, 2.6, 3.4, 4.2, 5.4, 6.4, 7.3, 8.2]) {
          const { rig, walk } = somebody(who);
          const m = stands();
          const w = watch();
          for (let i = 0; i < fps * 4; i++) {
            goes(m, Math.min(v, (i / fps) * 9), 0, 1 / fps);
            walk.update(1 / fps, m, null, null);
            w.see(rig, walk);
            if (i % 7 === 0) wellMade(rig, `${who} at ${v} m/s`);
          }
          expect(w.crept, `${who}, ${v} m/s, ${fps} a second`).toBeLessThan(0.02);
          expect(w.lowest, `${who}, ${v} m/s, ${fps} a second: through the floor`).toBeGreaterThan(-0.02);
        }
      }
    }
  }, 60_000);

  it("does not slide in a bend, nor when he starts, stops and turns about", () => {
    const { rig, walk } = somebody();
    const m = stands();
    const w = watch();
    const r = dice(3);
    let v = 0;
    let want = 0;
    let turn = 0;
    for (let i = 0; i < 60 * 60; i++) {
      if (i % 50 === 0) {
        want = [0, 1.2, 3.4, 5, 7.6][Math.floor(r() * 5)];
        turn = r() < 0.4 ? 0 : (r() * 2 - 1) * (want > 5 ? 2 : 4.5);
      }
      v += Math.max(-0.5, Math.min(0.16, want - v));
      goes(m, Math.max(0, v), turn, 1 / 60);
      walk.update(1 / 60, m, null, null);
      w.see(rig, walk);
      if (i % 5 === 0) wellMade(rig, `after ${i} frames`);
    }
    expect(w.crept).toBeLessThan(0.02);
    expect(w.lowest).toBeGreaterThan(-0.03);
  });

  it("puts his feet on the steps of a stair, up and down", () => {
    const stair = (_x: number, z: number): number => (z < 0 ? 0 : Math.min(20, Math.floor(z / 0.31) + 1) * 0.17);
    for (const way of [1, -1]) {
      const { rig, walk } = somebody(MEN[0], floorOf(stair));
      const m = stands();
      m.pos = [0, 0, way > 0 ? -2 : 9];
      m.yaw = way > 0 ? 0 : Math.PI;
      let through = 0;
      let stood = 0;
      for (let i = 0; i < 60 * 6; i++) {
        goes(m, 1.9, 0, 1 / 60);
        // As the walker has him: up over the edges, not from step to step.
        const z = m.pos[2];
        const want = z < 0 ? 0 : Math.min(3.4, (z / 0.31) * 0.17 + 0.085);
        m.pose.slope = z > 0 && want < 3.4 ? way * (0.17 / 0.31) : 0;
        m.pos[1] = want;
        walk.update(1 / 60, m, null, null);
        if (i < 30) continue;
        for (const f of soles(rig, walk)) {
          if (!f.planted) continue;
          // Under the ball: a heel may stand over the edge.
          const over = f.ball.y - stair(f.ball.x, f.ball.z);
          through = Math.min(through, over);
          if (Math.abs(over) < 0.015) stood++;
        }
        wellMade(rig, "on the stair");
      }
      expect(through, way > 0 ? "up" : "down").toBeGreaterThan(-0.04);
      expect(stood).toBeGreaterThan(120);
    }
  });

  it("has the hill under his feet when it is steep, running or sliding", () => {
    for (const [slope, v] of [[0.7, 5], [-0.6, 6.6], [-0.72, 7], [-0.95, 7], [-1.15, 10]] as const) {
      const { rig, walk } = somebody(MEN[0], floorOf((_x, z) => slope * z));
      const m = stands();
      let high = -9;
      let through = 0;
      for (let i = 0; i < 60 * 3; i++) {
        goes(m, Math.min(v, i * 0.2), 0, 1 / 60);
        m.pos[1] = slope * m.pos[2];
        m.pose.slope = slope;
        m.pose.rise = slope * m.pose.speed;
        walk.update(1 / 60, m, null, null);
        if (i < 30) continue;
        wellMade(rig, `on a hill of ${slope}`);
        for (const s of SIDES) high = Math.max(high, rig.P[rig.at[`foot_${s}`]].y - rig.P[rig.at.hips].y);
        for (const f of soles(rig, walk)) if (f.planted) through = Math.min(through, f.ball.y - slope * f.ball.z);
      }
      // Behind him it comes up, but never as high as he sits.
      expect(high, `on a hill of ${slope}`).toBeLessThan(0);
      expect(through, `on a hill of ${slope}`).toBeGreaterThan(-0.03);
    }
  });

  it("is the same man on a slow screen and on a fast one", () => {
    // Every fifteenth of a second, for three and a half.
    const run = (fps: number): THREE.Quaternion[][] => {
      const { rig, walk } = somebody();
      const m = stands();
      const all: THREE.Quaternion[][] = [];
      for (let i = 0; i < fps * 4; i++) {
        // As fast as he was in the middle of it: then he has come as far on either.
        const t = (i + 0.5) / fps;
        goes(m, t < 1 ? t * 5 : 5, t > 1.5 ? 0.8 : 0, 1 / fps);
        walk.update(1 / fps, m, null, null);
        if (((i + 1) * 15) % fps === 0 && i >= fps / 2) all.push(KEPT.map((n) => rig.Q[rig.at[n]].clone()));
      }
      return all;
    };
    const [slow, fast] = [run(30), run(150)];
    expect(slow.length).toBe(fast.length);
    let sum = 0;
    slow.forEach((s, i) => s.forEach((q, j) => {
      const deg = q.angleTo(fast[i][j]) / DEG;
      sum += deg;
      // A foot that comes down between two pictures comes down with the next one: for a moment that is a frame of a shin at full speed.
      expect(deg, `${KEPT[j]} at ${((i + 8) / 15).toFixed(2)} s`).toBeLessThan(20);
    }));
    expect(sum / slow.length / KEPT.length).toBeLessThan(2);
  });

  it("takes little time", () => {
    const { walk } = somebody();
    const m = stands();
    const all: number[] = [];
    for (let i = 0; i < 900; i++) {
      goes(m, 5, 0.3, 1 / 60);
      const t = performance.now();
      walk.update(1 / 60, m, null, null);
      if (i > 300) all.push(performance.now() - t);
    }
    // The middle one of six hundred, and room for a slow machine that has other things to do: 0.05 ms when it is alone.
    expect(all.sort((a, b) => a - b)[all.length >> 1]).toBeLessThan(0.6);
  });
});

// ---------------------------------------------------------------- hands

/** Where what he holds lies in his hand. */
function palm(rig: Rig, walk: Walk, i: number): THREE.Vector3 {
  const s = SIDES[i];
  const h = rig.hands[s];
  return h.palm.clone().multiplyScalar(0.98).addScaledVector(h.y, -0.022).applyQuaternion(rig.Q[rig.at[`hand_${s}`]]).add(rig.P[rig.at[`hand_${s}`]]).add(walk.origin);
}

describe("his hands", () => {
  /** Six metres of rope, his hands 1.7 m over his feet along it. */
  const rope = (t: number, up: number): V3 => [0, 6 - (6 - up) * Math.cos(0.7 * Math.sin(t * 1.6)), (6 - up) * Math.sin(0.7 * Math.sin(t * 1.6))];
  const holds: { name: string; pose(t: number): Partial<WalkPose>; pos?(t: number): V3 }[] = [
    { name: "a rope that swings", pose: (t) => ({ move: "swing", k: 0.7 * Math.sin(t * 1.6), grip: [rope(t, 1.72), rope(t, 2.02)] }), pos: (t) => rope(t, 0) },
    { name: "an edge", pose: () => ({ move: "hang", ledge: 2.08, grip: [[0.2, 2.08, 0.32], [-0.2, 2.08, 0.32]] }) },
    { name: "a ladder", pose: (t) => ({ move: "climb", stride: t, rise: 1, speed: 1, grip: [[0.18, 1.2 + 0.3 * Math.ceil(t - 0.25), 0.36], [-0.18, 1.5 + 0.3 * Math.floor(t), 0.36]] }), pos: (t) => [0, t * 0.3, 0] },
    { name: "a wire", pose: () => ({ move: "zip", speed: 9, ledge: 2.08, grip: [[0.07, 2.08, 0], [-0.07, 2.08, 0]] }) },
  ];
  it("are within a centimetre of what they hold", () => {
    for (const who of MEN) {
      for (const h of holds) {
        const { rig, walk } = somebody(who, null);
        const m = stands();
        const since = [0, 0];
        const last: V3[] = [[0, 0, 0], [0, 0, 0]];
        for (let i = 0; i < 180; i++) {
          const t = i / 60;
          m.pose = still(h.pose(t));
          if (h.pos) m.pos = h.pos(t);
          walk.update(1 / 60, m, null, null);
          wellMade(rig, h.name);
          m.pose.grip.forEach((g, k) => {
            if (!g) return;
            // On its way to it, or from one rung to the next, it has a fifth of a second.
            since[k] = Math.hypot(g[0] - last[k][0], g[1] - last[k][1], g[2] - last[k][2]) > 0.02 ? 0 : since[k] + 1 / 60;
            last[k] = g;
            if (since[k] < 0.22) return;
            expect(palm(rig, walk, k).distanceTo(new THREE.Vector3(...g)), `${who}, ${h.name}, hand ${k}, frame ${i}`).toBeLessThan(0.01);
          });
        }
      }
    }
  });
});

// ---------------------------------------------------------------- whatever comes

/** How long those that run from 0 to 1 take, s (sim/walk/body.ts). */
const LONG: Partial<Record<Move, number>> = { roll: 0.58, tumble: 1.75, land: 0.45, vault: 0.42, mantle: 0.7, wallup: 0.42, slide: 0.9, mount: 0.6, wallrun: 1.25, rest: 1.7, moped: 0.5 };
const MOVES: Move[] = ["ground", "air", "land", "roll", "slide", "vault", "mantle", "wallup", "wallrun", "hang", "climb", "balance", "zip", "swing", "swim", "under", "tumble", "mount", "rest", "moped"];
const GESTURES: Gesture[] = ["pick", "put", "whistle", "wave", "cheer", "point", "ring", "pay", "talk", "phone", "stretch", "shake"];

describe("whatever comes next", () => {
  it("nothing pops, through two hundred changes of mind", () => {
    const { rig, walk } = somebody();
    const r = dice(11);
    const m = stands();
    const was = KEPT.map(() => new THREE.Quaternion());
    const now = new THREE.Quaternion();
    const hips = new THREE.Vector3();
    let worst = { deg: 0, who: "", when: "" };
    let hop = { m: 0, when: "" };
    let before = "";
    let shown = false;
    for (let n = 0; n < 200; n++) {
      const move = MOVES[Math.floor(r() * MOVES.length)];
      const v = r() < 0.2 ? 0 : r() * 8;
      const turn = (r() - 0.5) * 4;
      const seconds = 0.12 + r() * 0.8;
      const side = r() < 0.5 ? -1 : 1;
      const held = move === "hang" || move === "climb" || move === "zip" || move === "swing" || move === "moped" || (move === "mantle" && r() < 0.7) || (move === "vault" && r() < 0.7);
      const up = (r() - 0.5) * 14;
      const g = r() < 0.25 ? GESTURES[Math.floor(r() * GESTURES.length)] : null;
      const y = move === "vault" ? 0.9 : move === "mantle" ? 1.6 : move === "moped" ? 1 : 2.08;
      const base: V3 = [...m.pos];
      for (let i = 0; i < seconds * 60; i++) {
        const k = Math.min(1, i / 60 / (LONG[move] ?? 0.8));
        goes(m, move === "hang" || move === "climb" ? 0 : v, turn, 1 / 60);
        const c = Math.cos(m.yaw);
        const s = Math.sin(m.yaw);
        const hand = (o: number): V3 => [base[0] + o * 0.2 * c + s * 0.34 + (m.pos[0] - base[0]), base[1] + y, base[2] - o * 0.2 * s + c * 0.34 + (m.pos[2] - base[2])];
        m.pose = {
          ...m.pose, move, k, time: i / 60, side, rise: move === "air" ? up - 18 * (i / 60) : 0, flip: move === "air" && r() < 0 ? 1 : 0,
          grip: held ? (move === "vault" ? (side < 0 ? [hand(1), null] : [null, hand(-1)]) : [hand(1), hand(-1)]) : [null, null], ledge: held ? y : 0,
          gesture: g ? { name: g, k } : null, puff: r() < 0.01 ? r() : m.pose.puff, shock: i === 0 && move !== "air" ? r() * 12 : m.pose.shock * 0.85, crouch: move === "roll" ? 1 : 0, wet: move === "swim" ? 1 : 0,
        };
        walk.update(1 / 60, m, null, null);
        KEPT.forEach((b, j) => {
          const q = rig.Q[rig.at[b]];
          if (UP[j] < 0) now.copy(q);
          else now.copy(rig.Q[rig.at[KEPT[UP[j]]]]).invert().multiply(q);
          const deg = now.angleTo(was[j]) / DEG;
          if (shown && deg > worst.deg) worst = { deg, who: b, when: `${before} to ${move}, frame ${i}` };
          was[j].copy(now);
        });
        const h = rig.P[rig.at.hips].clone().add(walk.origin);
        const d = h.distanceTo(hips);
        if (shown && d > hop.m) hop = { m: d, when: `${before} to ${move}, frame ${i}` };
        hips.copy(h);
        shown = true;
        wellMade(rig, `${before} to ${move}, frame ${i}`);
      }
      before = move;
    }
    expect(worst.deg, `${worst.who}: ${worst.when}`).toBeLessThan(25);
    // At eight metres a second he is 13 cm further on every frame anyway.
    expect(hop.m, hop.when).toBeLessThan(0.34);
  });

  it("numbers that are none do him no harm", () => {
    const { rig, walk } = somebody();
    const m = stands();
    for (let i = 0; i < 40; i++) {
      goes(m, 3, 0, 1 / 60);
      walk.update(1 / 60, m, null, null);
    }
    const bad: Man = { pos: [NaN, 0, Infinity], vel: [NaN, NaN, NaN], yaw: NaN, pose: still({ speed: NaN, stride: NaN, k: NaN, grip: [[NaN, 0, 0], null], look: [NaN, 0, 0], shock: Infinity, puff: NaN }) };
    for (let i = 0; i < 5; i++) walk.update(i === 2 ? NaN : 1 / 60, bad, null, null);
    for (let i = 0; i < 60; i++) {
      goes(m, 3, 0, 1 / 60);
      walk.update(1 / 60, m, null, null);
    }
    wellMade(rig, "afterwards");
    expect(rig.P[rig.at.hips].y).toBeGreaterThan(0.7);
  });
});

describe("on a moped", () => {
  it("sits on the seat, his hands on the bars and his feet on the pegs, whichever way it leans", () => {
    for (const [slope, lean, steer] of [[0, 0, 0], [0, 0.55, 0.1], [0, -0.55, -0.1], [0.35, 0.2, 0], [-0.3, 0, 0.2]] as const) {
      const { rig, walk } = somebody(MEN[0], null);
      const m = stands();
      const over = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -Math.atan(slope)).multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 0, 1), lean));
      const put = (p: readonly number[], o = 1): THREE.Vector3 => new THREE.Vector3(p[0] * o, p[1], p[2]).applyQuaternion(over);
      const bar = (o: number): THREE.Vector3 => {
        const head = new THREE.Vector3(...MACHINE.head);
        const g = new THREE.Vector3(MACHINE.grip[0] * o, MACHINE.grip[1], MACHINE.grip[2]).sub(head);
        return put(g.applyAxisAngle(new THREE.Vector3(0, Math.cos(MACHINE.rake), -Math.sin(MACHINE.rake)), steer).add(head).toArray());
      };
      const when = `slope ${slope}, over by ${lean}, bars by ${steer}`;
      for (let i = 0; i < 120; i++) {
        goes(m, 9, 0, 1 / 60);
        m.pos[1] = slope * m.pos[2];
        const k = Math.min(1, i / 30);
        const hold = (o: number): V3 => bar(o).add(new THREE.Vector3(...m.pos)).toArray();
        m.pose = still({ move: "moped", k, speed: 9, slope, side: 1, stride: m.pose.stride, grip: k > 0.4 ? [hold(1), hold(-1)] : [null, null] });
        walk.update(1 / 60, m, null, null);
        wellMade(rig, when);
      }
      SIDES.forEach((s, i) => {
        const o = i ? -1 : 1;
        expect(palm(rig, walk, i).distanceTo(bar(o).add(new THREE.Vector3(...m.pos))), `hand ${s}, ${when}`).toBeLessThan(0.01);
        const f = soles(rig, walk)[i];
        const peg = put(MACHINE.peg, o).add(new THREE.Vector3(...m.pos));
        // Somewhere between his heel and the ball of his foot, and on it.
        const on = new THREE.Line3(f.heel, f.ball).closestPointToPoint(peg, true, new THREE.Vector3());
        expect(on.distanceTo(peg), `foot ${s}, ${when}`).toBeLessThan(0.05);
      });
      const seat = put(MACHINE.seat);
      const up = new THREE.Vector3(0, 1, 0).applyQuaternion(over);
      expect(rig.P[rig.at.hips].clone().sub(seat).dot(up), when).toBeGreaterThan(0.06);
      expect(rig.P[rig.at.hips].clone().sub(seat).dot(up), when).toBeLessThan(0.14);
    }
  });
});

// ---------------------------------------------------------------- the whole of him, with his board

const RIDES: RiderPose = { mode: "ride", modeTime: 5, crouch: 0.3, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 8, spin: 0, grab: 0, joy: 0, shock: 0 };

function frame(over: { mode: "surf" | "foot"; man?: Man; board?: LooseBoard; at?: V3; time: number }): Frame {
  const at = over.at ?? [0, 0, 0];
  return {
    mode: over.mode, time: over.time, man: over.man ?? stands(), board: over.board ?? { id: "gamla", at: "feet", pos: at, forward: [0, 0, 1], up: [0, 1, 0] },
    rider: { pos: at, vel: [0, 0, 8], forward: [0, 0, 1], up: [0, 1, 0], ctrl: 0, throttle: 0, pose: RIDES },
  } as unknown as Frame;
}

describe("off the board and on it", () => {
  const whole = (): IslandSurfer => createSurfer({ man: { scene: load(MEN[0]) }, boards: null, moves: bytes }, { ground: flat });

  it("is not drawn when the camera is inside him, nor is the board in his arm: the one he has put down is", () => {
    const s = whole();
    const plank = s.group.getObjectByName("plank")!;
    const drawn = (o: THREE.Object3D | null): boolean => !o || (o.visible && drawn(o.parent));
    const at = (where: LooseBoard["at"]): Frame => frame({ mode: "foot", time: 1, board: { id: "gamla", at: where, pos: [0, 0.1, 1], forward: [0, 0, 1], up: [0, 1, 0] } });
    for (const where of ["arm", "ground", "water", "rack"] as const) {
      s.update(1 / 60, at(where));
      s.hide(true);
      expect(drawn(s.body), where).toBe(false);
      expect(drawn(plank), where).toBe(where !== "arm");
      s.hide(false);
      expect(drawn(s.body) && drawn(plank), where).toBe(true);
    }
    // And on the water the camera never comes that near.
    s.update(1 / 60, frame({ mode: "surf", time: 2 }));
    s.hide(true);
    expect(drawn(s.body) || drawn(plank)).toBe(false);
    s.dispose();
    // The bag of an errand hangs in a group of its own, and goes with him.
    const stage = readFileSync("lib/dyning/render/stage.ts", "utf8");
    expect(stage).toMatch(/const inside = \(shot\.fade \?\? 0\) >= 0\.5;\s+surfer\.hide\(inside\);\s+wanted\?\.hide\(inside\);/);
  });

  it("is one body all the way", () => {
    const s = whole();
    const bones = s.body.skeleton.bones.filter((b) => KEPT.includes(b.name));
    const was = bones.map(() => new THREE.Quaternion());
    const q = new THREE.Quaternion();
    const up = new THREE.Quaternion();
    /** The bone above that is kept as well. */
    const over = bones.map((b) => {
      let o = b.parent;
      while (o && !KEPT.includes(o.name)) o = o.parent;
      return o;
    });
    const head = new THREE.Vector3();
    const wasHead = new THREE.Vector3();
    const worst = { deg: 0, who: "" };
    let hop = 0;
    let t = 0;
    const m = stands();
    m.pos = [0, 0.02, 0];
    const see = (first: boolean): void => {
      s.group.updateMatrixWorld(true);
      bones.forEach((b, i) => {
        b.getWorldQuaternion(q);
        const o = over[i];
        if (o) q.premultiply(o.getWorldQuaternion(up).invert());
        const deg = q.angleTo(was[i]) / DEG;
        if (!first && deg > worst.deg) Object.assign(worst, { deg, who: `${b.name} at ${t.toFixed(2)}` });
        was[i].copy(q);
      });
      s.body.skeleton.bones.find((b) => b.name === "head")?.getWorldPosition(head);
      if (!first) hop = Math.max(hop, head.distanceTo(wasHead));
      wasHead.copy(head);
    };
    const play = (seconds: number, f: (k: number) => Frame): void => {
      const n = Math.round(seconds * 60);
      for (let i = 0; i < n; i++) {
        t += 1 / 60;
        s.update(1 / 60, f((i + 1) / n));
        see(t < 0.02);
      }
    };
    const surf = (): Frame => frame({ mode: "surf", time: t });
    play(1, surf);
    // Off into deep water, a little swim, on again, off on to land, and a run with it.
    for (let round = 0; round < 3; round++) {
      play(0.55, (k) => {
        m.pos = [-0.8 * k, 0.02 - 1.27 * k * k + 0.4 * k * (1 - k), 0];
        m.pose = still({ move: "mount", k, side: 1, rise: -2 * k });
        return frame({ mode: "foot", man: m, time: t, board: { id: "gamla", at: "water", pos: [0, 0, 0], forward: [0, 0, 1], up: [0, 1, 0] } });
      });
      play(0.7, () => {
        m.pose = still({ move: "swim", wet: 1 });
        return frame({ mode: "foot", man: m, time: t, board: { id: "gamla", at: "water", pos: [0, 0, 0], forward: [0, 0, 1], up: [0, 1, 0] } });
      });
      play(0.95, (k) => {
        const up = Math.min(1, k / 0.62);
        const f = Math.max(0, Math.min(1, (k - 0.1) / 0.65));
        m.pos = [-0.8 * (1 - f * f * (3 - 2 * f)), -1.25 * (1 - up * up * (3 - 2 * up)), 0];
        m.pose = still({ move: "mount", k, side: 1, wet: 1 });
        return frame({ mode: "foot", man: m, time: t, board: { id: "gamla", at: "water", pos: [0, 0, 0], forward: [0, 0, 1], up: [0, 1, 0] } });
      });
      play(0.8, surf);
    }
    expect(worst.deg, worst.who).toBeLessThan(25);
    expect(hop).toBeLessThan(0.16);
  });

  it("carries it clear of the ground, with his hand on it", () => {
    const s = whole();
    const m = stands();
    const board = s.group.getObjectByName("plank");
    expect(board).toBeDefined();
    for (let i = 0; i < 240; i++) {
      goes(m, i < 90 ? 0 : 3.4, 0, 1 / 60);
      m.pose.carry = true;
      s.update(1 / 60, frame({ mode: "foot", man: m, time: i / 60, board: { id: "gamla", at: "arm", pos: [0, -9, 0], forward: [0, 0, 1], up: [0, 1, 0] } }));
      if (i < 40 || !board) continue;
      s.group.updateMatrixWorld(true);
      const at = (x: number, y: number, z: number): THREE.Vector3 => board.localToWorld(new THREE.Vector3(x, y, z));
      for (const z of [-0.9, 0, 0.9]) for (const x of [-0.26, 0.26]) expect(at(x, 0, z).y, `frame ${i}`).toBeGreaterThan(0.2);
      const hand = s.body.skeleton.bones.find((b) => b.name === "fingers_R")?.getWorldPosition(new THREE.Vector3());
      expect(hand).toBeDefined();
      if (!hand) continue;
      const in_ = board.worldToLocal(hand);
      expect(Math.abs(in_.y - 0.03), "his knuckles from the middle of it").toBeLessThan(0.09);
      expect(Math.abs(in_.x)).toBeLessThan(0.31);
    }
  });

  it("starts afresh when he is put down somewhere else", () => {
    const s = whole();
    const m = stands();
    for (let i = 0; i < 30; i++) {
      goes(m, 4, 0, 1 / 60);
      s.update(1 / 60, frame({ mode: "foot", man: m, time: i / 60 }));
    }
    m.pos = [300, 20, -100];
    m.pose = still();
    for (let i = 0; i < 2; i++) s.update(1 / 60, frame({ mode: "foot", man: m, time: 1 + i / 60 }));
    s.group.updateMatrixWorld(true);
    const hips = s.body.skeleton.bones.find((b) => b.name === "hips")?.getWorldPosition(new THREE.Vector3());
    expect(hips?.distanceTo(new THREE.Vector3(300, 20.93, -100))).toBeLessThan(0.2);
  });

  it("stands on his board from the first moment when he is taken from land to a wave", () => {
    const s = whole();
    const m = stands();
    for (let i = 0; i < 30; i++) {
      goes(m, 4, 0, 1 / 60);
      s.update(1 / 60, frame({ mode: "foot", man: m, time: i / 60 }));
    }
    const hips = s.body.skeleton.bones.find((b) => b.name === "hips");
    const at = new THREE.Vector3();
    for (let i = 0; i < 60; i++) {
      s.update(1 / 60, frame({ mode: "surf", at: [300, 2, -100], time: 1 + i / 60 }));
      s.group.updateMatrixWorld(true);
      // It is dark for a moment on such a journey, and light again long before he had come all that way.
      expect(hips?.getWorldPosition(at).distanceTo(new THREE.Vector3(300, 2.75, -100)), `frame ${i}`).toBeLessThan(0.5);
    }
  });
});

describe("a number that is none", () => {
  // Every frame of him is made from the one before it. So a single one of these, wherever it came from, would stay in him for good, and a man who is nowhere is not drawn.
  const isSomewhere = (s: IslandSurfer): boolean => {
    let ok = true;
    s.group.updateMatrixWorld(true);
    s.group.traverse((o) => {
      ok &&= o.matrixWorld.elements.every(Number.isFinite);
    });
    return ok;
  };

  for (const then of ["foot", "surf"] as const) {
    it(`costs him one frame, and not the rest of the day: next he is ${then === "foot" ? "on his feet" : "on his board"}`, () => {
      const moves = unpackMoves(bytes);
      const s = createSurfer({ man: { scene: load(MEN[0]) }, boards: null, moves }, { ground: flat });
      const m = stands();
      let t = 0;
      const step = (mode: "foot" | "surf"): void => s.update(1 / 60, frame({ mode, man: m, time: (t += 1 / 60) }));
      for (let i = 0; i < 30; i++) step("foot");
      expect(isSomewhere(s)).toBe(true);
      // One bad moment, in every picture there is of him.
      const kept = [...moves.all.values()].map((c) => c.q.slice());
      for (const c of moves.all.values()) c.q.fill(NaN);
      step("foot");
      expect(isSomewhere(s)).toBe(false);
      [...moves.all.values()].forEach((c, i) => c.q.set(kept[i]));
      for (let i = 0; i < 90; i++) {
        step(then);
        expect(isSomewhere(s), `frame ${i}`).toBe(true);
      }
      const hips = s.body.skeleton.bones.find((b) => b.name === "hips")?.getWorldPosition(new THREE.Vector3());
      expect(hips?.y).toBeGreaterThan(0.6);
    });
  }
});

describe("several at once", () => {
  it("lays one move over another without losing either", () => {
    const m = new Mix();
    m.add(library.get("walk"), 0.3, 1);
    m.add(library.get("run"), 0.3, 1);
    m.end();
    for (let j = 0; j < JOINTS; j++) expect(Math.hypot(m.q[j * 4], m.q[j * 4 + 1], m.q[j * 4 + 2], m.q[j * 4 + 3])).toBeCloseTo(1, 5);
    expect(m.h[1]).toBeGreaterThan(0.7);
    // In the mirror left is right, and twice in the mirror is as before.
    const [a, b] = [new Mix(), new Mix()];
    a.add(library.get("vault"), 0.4, 1, true);
    b.add(library.get("vault"), 0.4, 1);
    a.end();
    b.end();
    expect(a.h[0]).toBeCloseTo(-b.h[0], 5);
    const [l, r] = [KEPT.indexOf("thigh_L") * 4, KEPT.indexOf("thigh_R") * 4];
    expect(Math.abs(a.q[l] * b.q[r] - a.q[l + 1] * b.q[r + 1] - a.q[l + 2] * b.q[r + 2] + a.q[l + 3] * b.q[r + 3])).toBeCloseTo(1, 5);
  });
});
