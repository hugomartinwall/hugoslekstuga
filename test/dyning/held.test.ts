/**
 * What is far from him by night: a guitar in somebody's hands, the cat on her
 * roof, what the captain left on board, oranges in a street, and Pelle at his
 * flag; his own board where he has put it down, and his photographs on their
 * walls. The lamps nearest to him say nothing about any of them, and each of
 * them is seen from further off than that: so they have the light of the
 * place where they are, as those who live there have.
 *
 * Node has no picture decoder, so the files are read without their pictures.
 */
import { readFileSync } from "node:fs";
import { inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { beforeAll, beforeEach, describe, expect, it } from "vitest";
import { CAP, CAT, ORANGES } from "../../lib/dyning/content/errands";
import { WALLS } from "../../lib/dyning/content/prints";
import { unpackLand } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { createBoards, lampsOfHis } from "../../lib/dyning/render/boards";
import { createErrandsView, type ErrandsSeen } from "../../lib/dyning/render/errands";
import { LAMPS_ON, NEAREST, ROUND, lampLight, lampSet, type LampLight, type LampSet } from "../../lib/dyning/render/lamps";
import { createPeopleView } from "../../lib/dyning/render/people";
import { createPrints } from "../../lib/dyning/render/prints";
import { createTokens } from "../../lib/dyning/render/tokens";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import { createOranges } from "../../lib/dyning/sim/errands/oranges";
import type { Person } from "../../lib/dyning/sim/people";
import type { Frame, V3 } from "../../lib/dyning/types";

const open = (name: string): ArrayBuffer => Uint8Array.from(readFileSync(`public/dyning/${name}`)).buffer;
const inflate = async (b: Uint8Array): Promise<Uint8Array<ArrayBuffer>> => new Uint8Array(inflateRawSync(b));
const bright = (v: readonly number[]): number => 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];

type Words = { images?: unknown; textures?: unknown; samplers?: unknown; extensionsUsed?: string[]; extensionsRequired?: string[]; materials: { name: string }[] };
/** A file of ours, as the game's loader would give it, but for the pictures. */
async function read(name: string): Promise<{ scene: THREE.Group }> {
  const file = readFileSync(`public/dyning/${name}`);
  const long = file.readUInt32LE(12);
  const words = JSON.parse(file.toString("utf8", 20, 20 + long)) as Words;
  delete words.images;
  delete words.textures;
  delete words.samplers;
  const known = (x: string): boolean => x !== "EXT_texture_webp" && x !== "EXT_texture_avif";
  words.extensionsUsed = words.extensionsUsed?.filter(known);
  words.extensionsRequired = words.extensionsRequired?.filter(known);
  words.materials = words.materials.map(({ name: n }) => ({ name: n }));
  const text = Buffer.from(JSON.stringify(words));
  const head = Buffer.alloc(Math.ceil(text.length / 4) * 4, " ");
  text.copy(head);
  const out = Buffer.concat([file.subarray(0, 20), head, file.subarray(20 + long)]);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(head.length, 12);
  const { scene } = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(Uint8Array.from(out).buffer, "");
  return { scene };
}

/** What a set gives a white thing at p, from all sides, as the shader reckons it. */
function from({ uLampAt, uLampHue }: LampSet, p: Readonly<V3>): V3 {
  const sum: V3 = [0, 0, 0];
  uLampAt.value.forEach((l, i) => {
    const d2 = (l.x - p[0]) ** 2 + (l.y - p[1]) ** 2 + (l.z - p[2]) ** 2;
    const h = uLampHue.value[i];
    const k = (h.w * Math.max(1 - d2 * d2 * l.w, 0) ** 2 * ROUND.share) / (d2 + ROUND.soft);
    [h.x, h.y, h.z].forEach((c, j) => (sum[j] += c * k));
  });
  return sum;
}
/** What the lamps give a thing that is drawn, or the n-th of many, by whatever its own shader asks. `up`: how high over where it stands. */
function gets(m: THREE.Mesh, n = 0, up = 0): V3 {
  const s = { uniforms: {} as Record<string, { value: unknown }>, vertexShader: THREE.ShaderLib.standard.vertexShader, fragmentShader: THREE.ShaderLib.standard.fragmentShader };
  (m.material as THREE.Material).onBeforeCompile(s as never, null as never);
  const sum: V3 = [0, 0, 0];
  const add = (v: readonly number[]): void => v.forEach((c, i) => (sum[i] += c));
  if (/irradiance \+= [^;]*dyLampsRound\(/.test(s.fragmentShader)) {
    const { x, y, z } = placeOf(m, n);
    add(from(s.uniforms as LampSet, [x, y + up, z]));
  }
  if (/irradiance \+= uLit \*/.test(s.fragmentShader)) add((s.uniforms.uLit.value as THREE.Vector3).toArray());
  if (/irradiance \+= vDyLit \*/.test(s.fragmentShader)) {
    expect(s.vertexShader).toContain("vDyLit = aLit;");
    const a = m.geometry.getAttribute("aLit") as THREE.InstancedBufferAttribute;
    expect(a.isInstancedBufferAttribute && a.meshPerAttribute).toBe(1);
    add([a.getX(n), a.getY(n), a.getZ(n)]);
  }
  return sum;
}
function placeOf(m: THREE.Mesh, n = 0): THREE.Vector3 {
  const at = new THREE.Matrix4();
  m.updateWorldMatrix(true, false);
  if ((m as THREE.InstancedMesh).isInstancedMesh) (m as THREE.InstancedMesh).getMatrixAt(n, at);
  return new THREE.Vector3().setFromMatrixPosition(at.premultiply(m.matrixWorld));
}

let people: { scene: THREE.Group };
let wanted: { scene: THREE.Group };
let moves: ArrayBuffer;
let solid: Solid;
let island: LampLight;
beforeAll(async () => {
  const land = await unpackLand(open("land.v1.bin"), inflate);
  const survey = surveyOf(await unpackWorld(open("world.v1.bin")));
  solid = createSolid(land, survey.groundAt, groundFabric(survey));
  island = lampLight(land.lamps);
  island.behind(solid);
  await MeshoptDecoder.ready;
  [people, wanted] = await Promise.all([read("people.v1.glb"), read("errands.v1.glb")]);
  moves = open("moves.v1.bin");
}, 60_000);
/** He is out on the headland, where there are no lamps. */
beforeEach(() => {
  LAMPS_ON.uLampsOn.value = 1;
  lampLight([]).near([0, 0, 0], NEAREST);
  return () => void (LAMPS_ON.uLampsOn.value = 0);
});

describe("what somebody holds", () => {
  const person = (id: string, p: V3, over: Partial<Person> = {}): Person => ({
    id, who: null, look: 3, wears: null, dye: -1, tall: 1, p, yaw: Math.PI, does: "stand", busy: null, seat: 0, feet: 0, desk: 0, deskAt: 0, back: 0, slope: 0, speed: 0, stride: 0,
    heed: 0, at: null, mood: null, k: 0, speaks: 0, since: 3, own: 0.5, far: p[2], board: null, tilt: [0, 1, 0], ball: null, hit: 0, ...over,
  });
  const list: Person[] = [
    person("nara", [-1, 0, 6], { does: "sit", seat: 0.45, busy: "guitar" }),
    person("pa-tjugo", [3, 0, 20], { does: "sit", seat: 0.45, busy: "guitar" }),
    person("langt-bort", [-5, 0, 48], { busy: "guitar" }),
    person("metar", [-3, 0, 19], { busy: "rod" }),
    person("metar-langt-bort", [7, 0, 42], { busy: "rod" }),
    person("dricker", [1, 0, 14], { busy: "cup" }),
    person("spelar", [6, 0, 30], { ball: [7.5, 2.4, 31] }),
  ];
  /** A lamp to the right: whoever stands further that way has more of it. */
  let on = 1;
  let asked = 0;
  const lamps = (p: V3, out: V3): V3 => {
    asked++;
    const k = (0.4 + p[0] * 0.03) * on;
    return (out[0] = k), (out[1] = k * 0.6), (out[2] = k * 0.3), out;
  };
  const camera = new THREE.PerspectiveCamera(60, 1.6, 0.1, 900);
  camera.position.set(0, 1.7, 0);
  camera.lookAt(0, 1.2, 20);
  camera.updateMatrixWorld();

  it("has the light of who holds it, from wherever one looks, and while the lamps come on", () => {
    const view = createPeopleView({ people, moves, quality: "low", lamps });
    /** What is drawn of what they have, whose it is, and how far its light is from his. */
    const look = (): Record<string, number> => {
      const his = new Map<string, V3>();
      const bodies = view.group.children.filter((o): o is THREE.SkinnedMesh => (o as THREE.SkinnedMesh).isSkinnedMesh && o.visible);
      for (const p of list) {
        const body = bodies.find((m) => Math.hypot(m.matrixWorld.elements[12] - p.p[0], m.matrixWorld.elements[14] - p.p[2]) < 1e-6)!;
        // Behind the bones, in the picture of them (people/index.ts).
        his.set(p.id, [...body.skeleton.boneMatrices!.slice(248 * 4, 248 * 4 + 3)] as unknown as V3);
      }
      const off: Record<string, number> = {};
      for (const m of view.group.children as THREE.InstancedMesh[]) {
        if (!m.isInstancedMesh || !m.visible) continue;
        for (let n = 0; n < m.count; n++) {
          const at = placeOf(m, n);
          const p = [...list].sort((a, b) => Math.hypot(a.p[0] - at.x, a.p[2] - at.z) - Math.hypot(b.p[0] - at.x, b.p[2] - at.z))[0];
          const has = gets(m, n);
          off[`${m.name}, ${p.id}`] = Math.max(...his.get(p.id)!.map((c, i) => Math.abs(c - has[i])));
        }
      }
      return off;
    };
    for (let i = 0; i < 90; i++) view.update(1 / 60, list, camera);
    const seen = look();
    expect(Object.keys(seen).sort()).toEqual([
      "people-ball, spelar", "people-cup, dricker", "people-guitar, langt-bort", "people-guitar, nara", "people-guitar, pa-tjugo", "people-line, metar", "people-rod, metar", "people-rod, metar-langt-bort",
    ]);
    for (const [what, off] of Object.entries(seen)) expect(off, what).toBeLessThan(1e-6);
    // The evening: picture by picture as bright as he is.
    for (let i = 0; i <= 120; i++) {
      on = i / 120;
      view.update(1 / 60, list, camera);
      for (const [what, off] of Object.entries(look())) expect(off, `${what}, lamps ${on.toFixed(2)}`).toBeLessThan(1e-6);
    }
    // And nobody has asked the lamps for it: each of them asks for himself, every sixth picture.
    asked = 0;
    for (let i = 0; i < 60; i++) view.update(1 / 60, list, camera);
    expect(asked).toBe(list.length * 10);
    view.dispose();
  });

  it("is lit by the same line as he is", () => {
    const view = createPeopleView({ people, moves, quality: "low", lamps });
    for (let i = 0; i < 30; i++) view.update(1 / 60, list, camera);
    const line = (m: THREE.Mesh): string[] => {
      const s = { uniforms: {}, vertexShader: "", fragmentShader: "#include <common>\n#include <lights_fragment_maps>" };
      (m.material as THREE.Material).onBeforeCompile(s as never, null as never);
      return s.fragmentShader.split("\n").filter((l) => /^\s*irradiance \+=/.test(l)).map((l) => l.trim());
    };
    const of = (what: (m: THREE.Mesh) => boolean): string[] => line(view.group.children.find((o) => what(o as THREE.Mesh)) as THREE.Mesh);
    const his = of((m) => (m as THREE.SkinnedMesh).isSkinnedMesh);
    expect(his.length).toBe(1);
    expect(of((m) => m.name === "people-guitar")).toEqual(his);
    view.dispose();
  });
});

describe("what lies or sits somewhere by itself", () => {
  const his: V3 = [-620, 3, 240];
  const frame = { mode: "foot", time: 0, dt: 1 / 60, man: { pos: his, vel: [0, 0, 0], yaw: 0, pose: makeWalkPose() }, board: { id: "gamla", at: "rack", pos: [0, 0, 0], forward: [0, 0, 1], up: [0, 1, 0] } } as unknown as Frame;
  const nothing: ErrandsSeen = { bag: null, cat: null, finds: [], fruit: null, racer: null, get solid() { return solid; } };
  const asked = { at: 0, near: 0 };
  const lamps = {
    lampAt: (p: V3, out: V3): V3 => (asked.at++, island.at(p, out)),
    lampsNear: (p: V3, set?: LampSet): void => (asked.near++, island.near(p, set)),
  };
  const view = (who: Parameters<typeof createErrandsView>[2] = null): ReturnType<typeof createErrandsView> => {
    const chest = new THREE.Bone();
    chest.name = "chest";
    const man = new THREE.SkinnedMesh(new THREE.BufferGeometry(), new THREE.MeshStandardMaterial());
    man.add(chest);
    man.bind(new THREE.Skeleton([chest]));
    return createErrandsView({ scene: wanted.scene.clone(true) }, man, who, lamps);
  };
  const shown = (v: { group: THREE.Group }, name: string): THREE.Mesh => {
    const all: THREE.Mesh[] = [];
    v.group.traverseVisible((o) => void ((o as THREE.Mesh).isMesh && o.name === name && all.push(o as THREE.Mesh)));
    expect(all.length, name).toBe(1);
    return all[0];
  };
  const from30 = (p: Readonly<V3>): V3 => [p[0] + 18, p[1] + 4, p[2] + 24];
  /** What he would have of them himself, if he stood there, a hand's breadth or two over the ground. */
  const there = (p: Readonly<V3>, up: number): number => {
    const set = lampSet();
    island.near([p[0], p[1] + 1.4, p[2]], set);
    return bright(from(set, [p[0], p[1] + up, p[2]]));
  };
  /** How much of that each has, where it is more than next to nothing. */
  const shares = new Map<string, number>();
  const note = (what: string, m: THREE.Mesh, p: Readonly<V3>): void => {
    const up = 0.15;
    const has = bright(gets(m, 0, up));
    const should = there(p, up);
    if (should > 0.02) shares.set(what, has / should);
    else expect(has, what).toBeLessThan(0.04);
  };
  beforeEach(() => shares.clear());
  const allTheirs = (): void => {
    for (const [what, share] of shares) {
      expect(share, what).toBeGreaterThan(0.8);
      expect(share, what).toBeLessThan(1.2);
    }
  };

  it("has the light of its place: the cat on each of her roofs", () => {
    const v = view();
    for (const r of CAT.roofs) {
      v.update(1 / 60, { ...nothing, cat: { p: r.p, yaw: r.yaw, look: null, huff: false, home: false } }, frame, from30(r.p));
      for (const name of ["cat", "cat_tail", "cat_head"]) note(`${name} ${r.where}`, shown(v, name), r.p);
    }
    expect(shares.size).toBeGreaterThan(9);
    allTheirs();
    v.dispose();
  });

  it("is not there when the camera is inside him: what he has on his back, with its straps", () => {
    const v = view();
    const drawn = (): number => {
      let n = 0;
      v.group.traverseVisible((o) => void ((o as THREE.Mesh).isMesh && n++));
      return n;
    };
    const buns = { ...nothing, bag: { thing: "buns", left: 6 } } as ErrandsSeen;
    for (const top of ["", "skjorta"]) {
      v.wear({ top } as Parameters<typeof v.wear>[0]);
      v.update(1 / 60, buns, frame, his);
      const all = drawn();
      expect(all, top).toBeGreaterThan(1);
      v.hide(true);
      expect(drawn(), top).toBe(0);
      // And the next picture is taken from further off.
      v.update(1 / 60, buns, frame, his);
      v.hide(false);
      expect(drawn(), top).toBe(all);
    }
    v.dispose();
  });

  it("has the light of its place: what the captain left, on board and on his bench, and the crates", () => {
    const v = view();
    const all = CAP.finds.map((f) => ({ ...f, at: f.p }));
    const bench = CAP.finds.map((f) => ({ ...f, at: f.bench.p, yaw: f.bench.yaw, level: true as const }));
    for (const [where, finds] of [["on board", all], ["on the bench", bench], ["with the cap taken", all.slice(1)]] as const) {
      v.update(1 / 60, { ...nothing, finds }, frame, from30(finds[0].at));
      for (const f of finds) note(`${f.id} ${where}`, shown(v, f.model), f.at);
    }
    expect(shares.size).toBe(11);
    for (const c of ORANGES.crates) {
      v.update(1 / 60, { ...nothing, fruit: { ...c, spilt: false, list: [] } }, frame, from30(c.p));
      note(`crate at ${c.p.join(", ")}`, shown(v, "crate"), c.p);
    }
    expect(shares.size).toBe(13);
    allTheirs();
    v.dispose();
  });

  it("asks for it once, as long as it stays where it is, and is made by the program there is", () => {
    const v = view();
    const [a, b] = CAT.roofs;
    const cat = { p: [...a.p] as V3, yaw: 0, look: null, huff: false, home: false };
    const seen = { ...nothing, cat, finds: CAP.finds.map((f) => ({ ...f, at: f.bench.p, level: true as const })), fruit: { p: ORANGES.crates[1].p, yaw: 0, spilt: true, list: [] } };
    asked.near = 0;
    for (let i = 0; i < 300; i++) v.update(1 / 60, seen, frame, from30([70, 8, -100]));
    expect(asked.near).toBeLessThanOrEqual(6);
    // She is the one thing of them that is somewhere else the next day.
    const before = asked.near;
    cat.p = [...b.p] as V3;
    for (let i = 0; i < 300; i++) v.update(1 / 60, seen, frame, from30([70, 8, -100]));
    expect(asked.near).toBe(before + 1);
    const keys = new Set<string>();
    v.group.traverse((o) => {
      const m = o as THREE.InstancedMesh;
      if (m.isMesh && !m.isInstancedMesh && !(m as unknown as THREE.SkinnedMesh).isSkinnedMesh) keys.add((m.material as THREE.Material).customProgramCacheKey());
    });
    expect(keys.size).toBe(1);
    v.dispose();
  });

  it("has the light of its place: each of fourteen oranges, in the crate and on their way down", () => {
    for (const c of ORANGES.crates) {
      const v = view();
      const fruit = createOranges(solid, () => 0);
      const crate = { ...c, spilt: false, list: fruit.list };
      const eye = from30(c.p);
      const dark: string[] = [];
      let lit = 0;
      const look = (when: string): void => {
        const all = shown(v, "oranges") as THREE.InstancedMesh;
        for (let n = 0; n < all.count; n++) {
          const { x, y, z } = placeOf(all, n);
          const should = bright(island.at([x, y, z], [0, 0, 0]));
          if (should < 0.05) continue;
          lit++;
          const has = bright(gets(all, n));
          if (has < should * 0.75 || has > should * 1.33) dark.push(`${when}: ${has.toFixed(3)} of ${should.toFixed(3)} at ${[x, y, z].map((q) => q.toFixed(1)).join(", ")}`);
        }
      };
      v.update(1 / 60, { ...nothing, fruit: crate }, frame, eye);
      look("in the crate");
      crate.spilt = true;
      fruit.spill(c.p, c.yaw, 7);
      asked.at = 0;
      let pictures = 0;
      for (let t = 0; t < 30 * 60 && fruit.busy; t++) {
        fruit.step(1 / 60, null, 0);
        v.update(1 / 60, { ...nothing, fruit: crate }, frame, eye);
        pictures++;
        if (t % 20 === 19) look(`after ${((t + 1) / 60).toFixed(1)} s`);
      }
      expect(lit, `the crate at ${c.p.join(", ")}`).toBeGreaterThan(100);
      expect(dark, `the crate at ${c.p.join(", ")}`).toEqual([]);
      // Not fourteen times a picture.
      expect(asked.at).toBeLessThan(pictures * 3);
      v.dispose();
    }
  });

  it("has the light of its place: Pelle, at his flag and on his way", () => {
    const v = view({ people, moves });
    const racer = { p: [0, 0, 0] as V3, yaw: 0, pose: makeWalkPose(), runs: false, glad: false };
    const body = (): THREE.Mesh => shown(v, "pelle");
    const should = (): V3 => island.at([racer.p[0], racer.p[1] + 1.3, racer.p[2]], [0, 0, 0]);
    // Under the lamps of Storgatan, sixty metres from where one looks.
    racer.p = [38, 9.65, -110];
    const eye: V3 = [38, 12, -50];
    v.update(1 / 60, { ...nothing, racer }, frame, eye);
    expect(bright(should())).toBeGreaterThan(0.05);
    gets(body()).forEach((c, i) => expect(c).toBeCloseTo(should()[i], 6));
    // At a run he is never far behind, and where he stops he has all of it.
    asked.at = 0;
    let most = 0;
    for (let i = 0; i < 240; i++) {
      racer.p = [38 + i * 0.07, 9.65, -110];
      v.update(1 / 60, { ...nothing, racer }, frame, eye);
      if (i % 10 === 9) most = Math.max(most, Math.abs(bright(gets(body())) - bright(should())));
    }
    expect(most).toBeLessThan(0.015);
    expect(asked.at).toBeLessThanOrEqual(40);
    for (let i = 0; i < 90; i++) v.update(1 / 60, { ...nothing, racer }, frame, eye);
    gets(body()).forEach((c, i) => expect(c).toBeCloseTo(should()[i], 3));
    v.dispose();
  });

  it("but what he has on his back has the light he has", () => {
    const v = view();
    island.near([38, 11, -110], NEAREST);
    v.update(1 / 60, { ...nothing, bag: { thing: "cat", left: 1 } }, frame, his);
    for (const name of ["sack", "cat_head", "cat_bag"]) expect(gets(shown(v, name)), name).toEqual(from(NEAREST, placeOf(shown(v, name)).toArray() as unknown as V3));
    v.dispose();
  });
});

describe("a photograph of his on a wall", () => {
  it("has the light of that wall, from wherever one looks, also once it is known what stands between", () => {
    const open = lampLight([{ p: [WALLS[0].p[0], WALLS[0].p[1] + 1, WALLS[0].p[2] + 1], colour: [1, 0.8, 0.5], power: 1 } as never]);
    let lamps: LampLight = open;
    const prints = createPrints(WALLS, (p, set) => lamps.near(p, set));
    const pieces = (i: number): THREE.Mesh[] => prints.group.children[i].children as THREE.Mesh[];
    // One lamp over his bed, and none anywhere else.
    for (const m of pieces(0)) expect(bright(gets(m))).toBeGreaterThan(0.1);
    for (const m of [...pieces(1), ...pieces(2)]) expect(bright(gets(m))).toBeLessThan(1e-3);
    lamps = island;
    prints.light();
    WALLS.forEach(({ p, yaw }, i) => {
      const before = lampSet();
      island.near([p[0] + Math.sin(yaw) * 0.6, p[1] + 0.35, p[2] + Math.cos(yaw) * 0.6], before);
      const wall = bright(from(before, p));
      expect(wall, `the lamps before wall ${i}`).toBeGreaterThan(0.05);
      for (const m of pieces(i)) expect(bright(gets(m)) / wall, `wall ${i}`).toBeCloseTo(1, 1);
    });
    prints.dispose();
  });
});

describe("what he has left behind him", () => {
  /** Where he is, and where his board: in his arm, or wherever he has put it. */
  const frame = (at: Frame["board"]["at"], pos: V3, man: V3, move: Frame["man"]["pose"]["move"] = "ground"): Frame =>
    ({ mode: "foot", man: { pos: man, vel: [0, 0, 0], yaw: 0, pose: { ...makeWalkPose(), move } }, board: { id: "gamla", at, pos, forward: [0, 0, 1], up: [0, 1, 0] } }) as unknown as Frame;
  let asked = 0;
  const his = lampsOfHis((p, set) => (asked++, island.near(p, set)));
  // The old board, a box of it.
  const scene = new THREE.Group();
  for (const k of [0, 1]) {
    const o = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial({ map: new THREE.Texture(), roughnessMap: new THREE.Texture() }));
    o.name = `gamla_lod${k}`;
    scene.add(o);
  }
  const board = createBoards({ id: "gamla", gltf: { scene } }).make("gamla", { wet: "his", near: true, lamps: his.lamps }) as THREE.Mesh;
  /** One picture: first the lamps nearest to him, as in stage.ts. What the board has of it all. */
  const picture = (f: Frame): number => {
    const { pos } = f.man;
    island.near([pos[0], pos[1] + 1.4, pos[2]], NEAREST);
    his.follow(f);
    board.position.set(...f.board.pos);
    return bright(gets(board));
  };

  it("has the light it had when he put it down: his board, from wherever he looks back at it", () => {
    // Before the shop, on the pier, in Storgatan and by the bar: all of them lit.
    for (const p of [[18, 4.65, -82], [-92, 2.4, -12], [139, 9.65, -123.8], [118, 2.75, -61.4]] as V3[]) {
      const where = p.join(", ");
      for (let i = 0; i < 60; i++) picture(frame("arm", [p[0], p[1] + 1, p[2]], p));
      const lies: V3 = [p[0] + 0.5, p[1] + 0.12, p[2] + 0.5];
      const was = picture(frame("arm", lies, p));
      expect(was, where).toBeGreaterThan(0.2);
      // In his arm it has the light he has, to the last digit.
      expect(was, where).toBe(bright(from(NEAREST, lies)));
      asked = 0;
      const put = picture(frame("ground", lies, p));
      expect(put / was, where).toBeGreaterThan(0.8);
      expect(put / was, where).toBeLessThan(1.25);
      // He goes: 20 m, 40 m, and out on the headland. And he comes back and takes it up again.
      for (const [x, z] of [[14, 14], [-28, 28], [-500, 300]]) for (let i = 0; i < 20; i++) expect(picture(frame("ground", lies, [p[0] + x, p[1], p[2] + z])), `${where}, seen from ${x}, ${z}`).toBe(put);
      expect(asked, where).toBe(1);
      for (let i = 0; i < 60; i++) picture(frame("ground", lies, p));
      expect(picture(frame("arm", lies, p)), where).toBe(bright(from(NEAREST, lies)));
      expect(asked, where).toBe(1);
    }
  });

  it("goes along with him on his moped, and has the light of the street when he has left it in the rack of one", () => {
    // Tvätt-Maja's, where it stands (content/moped.ts).
    const q: V3 = [140.9, 9.65, -125.4];
    const rack = (x: number): V3 => [q[0] + x, q[1] + 0.57, q[2] - 0.5];
    asked = 0;
    for (let x = 20; x >= 0; x -= 0.25) {
      const has = picture(frame("rack", rack(x), [q[0] + x, q[1], q[2]], "moped"));
      expect(has).toBe(bright(from(NEAREST, rack(x))));
    }
    expect(asked).toBe(0);
    const left = picture(frame("rack", rack(0), [q[0] - 0.7, q[1], q[2]]));
    expect(left).toBeGreaterThan(0.15);
    expect(picture(frame("rack", rack(0), [q[0] - 32, q[1], q[2]]))).toBe(left);
    // And it stays so when he drives by on another one.
    expect(picture(frame("rack", rack(0), [q[0] - 32, q[1], q[2]], "moped"))).toBe(left);
    expect(asked).toBe(1);
  });

  it("has the light of its wall: each of his photographs, for whoever looks in from the street", () => {
    const prints = createPrints(WALLS, island.near);
    expect(prints.group.children.length).toBe(WALLS.length);
    const hit = makeTouch();
    WALLS.forEach(({ p, yaw }, i) => {
      // What it has of the lamps nearest to him while he stands before it, here and there in the room.
      const round: number[] = [];
      for (const far of [1, 2, 3, 4, 5])
        for (const aside of [-1.5, 0, 1.5]) {
          const x = p[0] + Math.sin(yaw) * far + Math.cos(yaw) * aside;
          const z = p[2] + Math.cos(yaw) * far - Math.sin(yaw) * aside;
          if (!solid.floor(x, p[1] - 0.8, z, 4, hit)) continue;
          for (let k = 0; k < 40; k++) island.near([x, hit.p[1] + 1.4, z], NEAREST);
          round.push(bright(from(NEAREST, p)));
        }
      const [least, most] = [Math.min(...round), Math.max(...round)];
      expect(least, p.join(", ")).toBeGreaterThan(0.05);
      // And now he is out on the headland again.
      lampLight([]).near([0, 0, 0], NEAREST);
      for (const m of prints.group.children[i].children as THREE.Mesh[]) {
        expect(bright(gets(m)), p.join(", ")).toBeGreaterThan(least);
        expect(bright(gets(m)), p.join(", ")).toBeLessThan(most * 1.05);
      }
    });
    prints.dispose();
  });

  it("is told of it by the stage", () => {
    const stage = readFileSync("lib/dyning/render/stage.ts", "utf8");
    expect(stage).toMatch(/land\.lampsNear\(lamp\);\s*overHis\.follow\(frame\);/);
    expect(stage).toMatch(/land\.lampsBehind\(solid\);[^}]*prints\.light\(\);/);
  });
});

describe("a coin", () => {
  it("shines in a lit street, as much as the street does, from wherever one looks, and goes out with the lamps", () => {
    let on = 1;
    const coins = solid.land.routes.flatMap((r) => r.coins.map((p) => ({ p, gone: false, route: r.id })));
    const tokens = createTokens((p, out) => {
      island.at(p, out);
      for (let i = 0; i < 3; i++) out[i] *= on;
      return out;
    });
    tokens.coins(coins, 1);
    const drawn = (eye: V3): { got: V3; due: V3; p: V3 }[] => {
      for (let i = 0; i < 30; i++) tokens.update(eye, { keyDir: [0, 1, 0] } as never, i / 60, 1 / 60, 1);
      return (tokens.group.children as THREE.Mesh[]).flatMap((m) => {
        const [at, lit] = [m.geometry.getAttribute("aAt"), m.geometry.getAttribute("aLit")];
        if (!lit) return [];
        expect(((m.material as THREE.RawShaderMaterial).vertexShader.match(/vLit = aLit;/g) ?? []).length).toBe(1);
        expect((m.material as THREE.RawShaderMaterial).fragmentShader).toContain("s += vLit;");
        return Array.from({ length: (m.geometry as THREE.InstancedBufferGeometry).instanceCount }, (_, i) => {
          const c = coins.find(({ p }) => Math.hypot(p[0] - at.getX(i), p[1] - at.getY(i), p[2] - at.getZ(i)) < 0.06)!;
          return { got: [lit.getX(i), lit.getY(i), lit.getZ(i)] as V3, due: island.at(c.p, [0, 0, 0]), p: c.p };
        });
      });
    };
    // In the town, on the pier, and out at the light.
    for (const eye of [[44, 6, -71], [-93, 6, -12], [-500, 20, 40]] as V3[]) {
      const all = drawn(eye);
      expect(all.length, eye.join(", ")).toBeGreaterThan(10);
      for (const { got, due, p } of all) for (let i = 0; i < 3; i++) expect(got[i], p.join(", ")).toBeCloseTo(due[i], 5);
      expect(Math.max(...all.map(({ got }) => bright(got))), eye.join(", ")).toBeGreaterThan(0.2);
    }
    on = 0;
    for (const { got } of drawn([44, 6, -71])) expect(got).toEqual([0, 0, 0]);
    tokens.dispose();
    expect(readFileSync("lib/dyning/render/stage.ts", "utf8")).toContain("createTokens(land.lampAt)");
  });
});
