/**
 * He stands before a shirt in Brädgården with that shirt on, and sees both in
 * one picture. So what is for sale there has to be what he gets: the pieces of
 * the wardrobe themselves (render/wares.ts), hung up with nobody in them
 * (render/hung.ts), on hooks, stands and pegs that the town's builder has left
 * empty for them (scripts/dyning/blender/town_low.py).
 *
 * Node has no picture decoder, so the files are read without their pictures.
 * Every stuff gets one here that is only itself: one can see that it is the same.
 */
import { readFileSync } from "node:fs";
import { inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { afterAll, beforeAll, describe, expect, it, vi } from "vitest";
import { FIRST_LOOK, itemById, WARDROBE } from "@/lib/dyning/content/wardrobe";
import { unpackLand, type Spot } from "@/lib/dyning/land/format";
import { SURFACES, unpackMesh, type Decoder, type MeshCell, type MeshFile } from "@/lib/dyning/land/mesh";
import { createSolid } from "@/lib/dyning/land/solid";
import { createWardrobe } from "@/lib/dyning/render/skin";
import { createWares, HOW, type Wares } from "@/lib/dyning/render/wares";
import { createWalker } from "@/lib/dyning/sim/walker";
import type { V3 } from "@/lib/dyning/types";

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
  scene.traverse((o) => {
    const m = (o as THREE.Mesh).material as THREE.MeshStandardMaterial | undefined;
    if (m) [m.map, m.normalMap] = [(m.map ??= new THREE.Texture()), (m.normalMap ??= new THREE.Texture())];
  });
  return { scene };
}

const bytes = (path: string): ArrayBuffer => Uint8Array.from(readFileSync(path)).buffer;
const inflate = async (b: Uint8Array) => new Uint8Array(inflateRawSync(b));
const mesh = (name: string): Promise<MeshFile> => unpackMesh(bytes(`public/dyning/${name}`), MeshoptDecoder as unknown as Decoder, inflate);

const TOPS = ["tshirt", "skjorta", "troja", "vatdrakt"];
const LEGS = ["shorts_korall", "shorts_rand", "linnebyxor", "jeans"];
const CLOTHES = [...TOPS, ...LEGS];

/** What the town is made of: a corner, and which surface it is of. */
type Corner = { p: THREE.Vector3; of: string };
const cornersOf = (c: MeshCell): Corner[] =>
  c.parts
    .filter((q) => !q.of && q.when !== 4)
    .flatMap(({ base, step, place, layer }) =>
      Array.from({ length: place.length / 4 }, (_, i): Corner => {
        const o = i * 4;
        return { p: new THREE.Vector3(base[0] + step * place[o], base[1] + step * place[o + 1], base[2] + step * place[o + 2]), of: SURFACES[layer[o]]?.[0] ?? "" };
      }),
    );

let spots: Spot[];
let corners: Corner[];
let town: MeshFile;
let props: MeshFile;
let file: { scene: THREE.Group };
let wares: Wares;
const seen: { shows: number } = { shows: 0 };

/** Everything hung up, as if somebody stood in the shop. */
async function hungUp(from: THREE.Object3D, fine = true, show: () => Promise<void> = async () => {}): Promise<Wares> {
  const w = createWares(from, spots, fine, show);
  const [x, y, z] = spots[0].p;
  w.update([x, y + 1.6, z]);
  while (!w.ready([x, y, z])) await new Promise((r) => setTimeout(r, 1));
  w.group.updateMatrixWorld(true);
  return w;
}
const thing = (w: Wares, id: string): THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial> =>
  w.group.children.find((m) => m.name === `for sale: ${id}`) as THREE.Mesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
const at = (m: THREE.Mesh, i: number): THREE.Vector3 => new THREE.Vector3().fromBufferAttribute(m.geometry.getAttribute("position"), i);
const all = (m: THREE.Mesh): THREE.Vector3[] => Array.from({ length: m.geometry.getAttribute("position").count }, (_, i) => at(m, i));
const boxOf = (m: THREE.Mesh): THREE.Box3 => new THREE.Box3().setFromPoints(all(m));
const faces = (m: THREE.Mesh): number[][] => Array.from({ length: m.geometry.index!.count / 3 }, (_, t) => [0, 1, 2].map((k) => m.geometry.index!.getX(t * 3 + k)));
/** How far a face looks the way its corners say: 1 quite, -1 it has its back there. */
function looks(m: THREE.Mesh, f: readonly number[]): number {
  const [a, b, c] = f.map((i) => at(m, i));
  const said = f.map((i) => new THREE.Vector3().fromBufferAttribute(m.geometry.getAttribute("normal"), i)).reduce((x, y) => x.add(y));
  return b.sub(a).cross(c.sub(a)).normalize().dot(said.normalize());
}

beforeAll(async () => {
  vi.stubGlobal("requestAnimationFrame", (f: () => void) => setTimeout(f, 0));
  spots = (await unpackLand(bytes("public/dyning/land.v1.bin"), inflate)).spots.filter((s) => s.k === "wear");
  [town, props, file] = await Promise.all([mesh("land-town_low.v1.bin"), mesh("props.v1.bin"), read("wear.v1.glb")]);
  const [x, , z] = spots[0].p;
  corners = town.cells.flatMap((c) => cornersOf(c).filter(({ p }) => Math.hypot(p.x - x, p.z - z) < 25));
  wares = await hungUp(file.scene, true, async () => void seen.shows++);
}, 60_000);
afterAll(() => {
  wares?.dispose();
  vi.unstubAllGlobals();
});

describe("what is for sale in Brädgården", () => {
  it("is everything there is to buy but boards, each in a place of its own", () => {
    const sold = WARDROBE.filter((i) => i.price > 0).map((i) => i.id);
    expect(spots.map((s) => s.note).sort()).toEqual([...sold].sort());
    expect(Object.keys(HOW).sort()).toEqual([...sold].sort());
    expect(wares.group.children.map((m) => m.name.replace("for sale: ", "")).sort()).toEqual([...sold].sort());
    // Made ready once, not once for each.
    expect(seen.shows).toBe(1);
  });

  it("is the very piece he gets: cut from the same cloth, with the same picture on it", () => {
    for (const { note: id = "" } of spots) {
      const his = file.scene.getObjectByName(id) as THREE.SkinnedMesh<THREE.BufferGeometry, THREE.MeshStandardMaterial>;
      const it = thing(wares, id);
      expect(it.geometry.getAttribute("uv"), id).toBe(his.geometry.getAttribute("uv"));
      expect(it.geometry.getAttribute("color"), id).toBe(his.geometry.getAttribute("color"));
      // Corner for corner, but that a little face can have been turned over.
      expect(faces(it).map((f) => [...f].sort((a, b) => a - b)), id).toEqual(faces(his).map((f) => [...f].sort((a, b) => a - b)));
      expect(it.material.map, id).toBe(his.material.map);
      expect(it.material.normalMap, id).toBe(his.material.normalMap);
      // But not his own stuff: his gets wet.
      expect(it.material, id).not.toBe(his.material);
    }
  });

  it("is not made a second time by the town: the hooks, the stands and the pegs are empty", () => {
    const local = new THREE.Vector3();
    for (const { note: id = "" } of spots) {
      const it = thing(wares, id);
      const box = boxOf(it).expandByScalar(0.03);
      const back = it.matrixWorld.clone().invert();
      const there = corners.filter(({ p }) => box.containsPoint(local.copy(p).applyMatrix4(back)));
      // Wood it may be, and the iron of a hook: what holds it up.
      expect([...new Set(there.map((c) => c.of))].filter((of) => of !== "timber" && !(of === "metal" && CLOTHES.includes(id))), id).toEqual([]);
      if (CLOTHES.includes(id)) expect(there.filter(({ p }) => p.y < it.position.y - 0.16).length, id).toBe(0);
    }
    expect(town.puts.map((p) => p.name)).not.toContain("wetsuit");
  });

  it("hangs on the rail, sits on a wooden head, stands on the table, has a peg for its nose", () => {
    const near = (p: THREE.Vector3, r: number): Corner[] => corners.filter((c) => Math.hypot(c.p.x - p.x, c.p.z - p.z) < r && Math.abs(c.p.y - p.y) < 0.3);
    const top = (l: Corner[]): number => Math.max(...l.map((c) => c.p.y));
    for (const { note: id = "", p } of spots) {
      const { position } = thing(wares, id);
      const how = HOW[id];
      if ("top" in how) {
        // The hook goes over a rail right above it.
        const rail = corners.filter((c) => c.of === "timber" && Math.abs(c.p.x - position.x) < 0.03 && Math.abs(c.p.y - position.y - 0.06) < 0.03);
        expect(Math.min(...rail.map((c) => c.p.z)), id).toBeLessThan(position.z - 0.2);
        expect(Math.max(...rail.map((c) => c.p.z)), id).toBeGreaterThan(position.z + 0.2);
        expect(top(near(position, 0.03).filter((c) => c.of === "metal")), id).toBeGreaterThan(position.y + 0.06);
      } else if ("inside" in how) expect(top(near(position, 0.075).filter((c) => c.of === "timber")), id).toBeCloseTo(position.y, 2);
      else if ("bridge" in how) expect(top(near(position, 0.012).filter((c) => c.of === "timber")), id).toBeCloseTo(position.y, 2);
      else {
        const table = town.puts.filter((q) => /^table/.test(q.name) && Math.hypot(q.p[0] - position.x, q.p[2] - position.z) < 1);
        expect(table.length, id).toBe(1);
        expect(table[0].p[1] + top(cornersOf(props.cells.find((c) => c.id === table[0].name)!)), id).toBeCloseTo(position.y, 2);
      }
      expect(Math.hypot(position.x - p[0], position.z - p[2]), id).toBeLessThan(0.35);
    }
  });

  it("hangs down, and does not stand there with its arms out", () => {
    for (const id of CLOTHES) {
      const his = file.scene.getObjectByName(id) as THREE.SkinnedMesh;
      const box = boxOf(thing(wares, id));
      expect(box.max.x - box.min.x, id).toBeLessThan(0.88);
      expect(box.max.z - box.min.z, id).toBeLessThan(0.18);
      expect(box.max.y, id).toBeLessThan(0);
      if (!TOPS.includes(id)) continue;
      // The end of the sleeve, which was out at his hand.
      const was = all(his).map((p) => Math.abs(p.x));
      const wide = Math.max(...was);
      const cuff = all(thing(wares, id)).filter((_, i) => was[i] > wide - 0.02);
      for (const p of cuff) expect(p.y, id).toBeLessThan(-0.12 - (wide - 0.24) * 0.6);
    }
  });

  it("takes the light as it does on him: no point of it looks nowhere, and no little face lies with its back to the front", () => {
    for (const { note: id = "" } of spots) {
      const [his, it] = [file.scene.getObjectByName(id) as THREE.SkinnedMesh, thing(wares, id)];
      const normal = it.geometry.getAttribute("normal");
      // Nowhere is no number on the graphics card, and one of those is a black hole in the whole picture.
      const nowhere = all(it).filter((_, i) => !(Math.hypot(normal.getX(i), normal.getY(i), normal.getZ(i)) > 0.95));
      expect(nowhere.length, id).toBe(0);
      const was = faces(his);
      const over = faces(it).filter((f, t) => {
        const [then, now] = [looks(his, was[t]), looks(it, f)];
        return Math.abs(then) > 0.3 && Math.abs(now) > 0.3 && then > 0 !== now > 0;
      });
      expect(over.length, id).toBe(0);
    }
  });

  it("is as large as what he puts on: cloth is folded, not stretched", () => {
    for (const id of CLOTHES) {
      const his = file.scene.getObjectByName(id) as THREE.SkinnedMesh;
      const it = thing(wares, id);
      const { array } = it.geometry.index!;
      const by: number[] = [];
      for (let i = 0; i < array.length; i += 3)
        for (const [a, b] of [[0, 1], [1, 2], [2, 0]]) {
          const long = at(his, array[i + a]).distanceTo(at(his, array[i + b]));
          if (long > 0.008) by.push(at(it, array[i + a]).distanceTo(at(it, array[i + b])) / long);
        }
      by.sort((a, b) => a - b);
      const share = (k: number): number => by[Math.floor(k * (by.length - 1))];
      expect(share(0.5), id).toBeGreaterThan(0.95);
      expect(share(0.5), id).toBeLessThan(1.05);
      expect(share(0.1), id).toBeGreaterThan(0.75);
      expect(share(0.9), id).toBeLessThan(1.25);
    }
  });

  it("goes neither into the wall nor into what hangs beside it", () => {
    // Seen from the front, in squares of three centimetres: where two hang before each other all of one is before all of the other.
    const map = (id: string): Map<string, [number, number]> => {
      const it = thing(wares, id);
      const out = new Map<string, [number, number]>();
      const q = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0, 1, 0), -it.rotation.y);
      for (const p of all(it)) {
        p.applyMatrix4(it.matrixWorld).applyQuaternion(q);
        const k = `${Math.floor(p.x / 0.03)} ${Math.floor(p.y / 0.03)}`;
        const [lo, hi] = out.get(k) ?? [Infinity, -Infinity];
        out.set(k, [Math.min(lo, p.z), Math.max(hi, p.z)]);
      }
      return out;
    };
    // The wall and its posts: the first thing behind the hooks, below the hangers.
    const hooks = CLOTHES.map((id) => thing(wares, id).position);
    const behind = corners.filter(({ p }) => p.x > hooks[0].x && p.x < hooks[0].x + 0.4 && p.y > hooks[0].y - 0.9 && p.y < hooks[0].y - 0.14 && p.z < hooks[0].z + 0.4 && p.z > hooks[7].z - 0.4);
    const wall = Math.min(...behind.map((c) => c.p.x));
    const maps = CLOTHES.map(map);
    for (const [i, id] of CLOTHES.entries()) {
      const it = thing(wares, id);
      for (const p of all(it)) expect(p.applyMatrix4(it.matrixWorld).x, id).toBeLessThan(wall);
      if (i === 0) continue;
      const signs = new Set<number>();
      for (const [k, [lo, hi]] of maps[i]) {
        const other = maps[i - 1].get(k);
        if (other) signs.add(lo > other[1] ? 1 : hi < other[0] ? -1 : 0);
      }
      expect(signs.size, `${CLOTHES[i - 1]} and ${id}`).toBeLessThanOrEqual(1);
      expect(signs.has(0), `${CLOTHES[i - 1]} and ${id}`).toBe(false);
    }
  });

  it("is nothing he walks into: he stops before it, as before a wall, and has it in reach there", async () => {
    // The shop has a floor of its own. What the ground is like under that does not matter here.
    const solid = createSolid(await unpackLand(bytes("public/dyning/land.v1.bin"), inflate), () => 0);
    const cloth = CLOTHES.flatMap((id) => all(thing(wares, id)).map((p) => p.applyMatrix4(thing(wares, id).matrixWorld)));
    for (const { note: id = "", p } of spots.filter((s) => CLOTHES.includes(s.note ?? ""))) {
      const walker = createWalker({ solid, water: () => -100 });
      walker.place([p[0] - 1.6, p[1], p[2]], Math.PI / 2);
      for (let i = 0; i < 360; i++) walker.step({ x: 1, z: 0, run: false, jump: false, down: false, act: false }, 1 / 120, []);
      // As wide as he is. His chest is some fifteen centimetres before the middle of him.
      const first = Math.min(...cloth.filter((q) => Math.abs(q.z - walker.p[2]) < 0.3).map((q) => q.x));
      expect(first - walker.p[0], id).toBeGreaterThan(0.2);
      expect(Math.hypot(p[0] - walker.p[0], p[2] - walker.p[2]), id).toBeLessThan(0.8);
    }
  });

  it("stays whole when his wardrobe cuts his own trousers down to what a shirt leaves of them", async () => {
    const [man, again] = await Promise.all([read("man.v1.glb"), read("wear.v1.glb")]);
    const w = createWares(again.scene, spots, false, async () => {});
    const kit = createWardrobe(man);
    kit.more(again);
    for (const legs of LEGS) kit.wear({ ...FIRST_LOOK, top: "skjorta", legs });
    const [x, y, z] = spots[0].p;
    w.update([x, y + 1.6, z]);
    while (!w.ready([x, y, z])) await new Promise((r) => setTimeout(r, 1));
    for (const id of LEGS) {
      expect(Array.from(thing(w, id).geometry.index!.array), id).toEqual(Array.from(thing(wares, id).geometry.index!.array));
      expect(Array.from(thing(w, id).geometry.getAttribute("position").array), id).toEqual(Array.from(thing(wares, id).geometry.getAttribute("position").array));
      // Where a machine has little to give, it hangs there without the relief.
      expect(thing(w, id).material.normalMap, id).toBeNull();
    }
    w.dispose();
    kit.dispose();
  });

  it("is given to the shop before the wardrobe takes the file apart", () => {
    const stage = readFileSync("lib/dyning/render/stage.ts", "utf8");
    const [given, taken] = [stage.indexOf("createWares("), stage.indexOf("surfer.more(")];
    expect(given).toBeGreaterThan(0);
    expect(taken).toBeGreaterThan(given);
  });

  it("is hung up when somebody comes near, is drawn while he is, and its shadow comes and goes with it", async () => {
    const w = createWares(file.scene, spots, false, async () => {});
    const [x, y, z] = spots[0].p;
    const away = (m: number): V3 => [x, y + 1.6, z + m];
    w.update(away(300));
    expect(w.group.children.length).toBe(0);
    // Far off nobody waits for it, close by he does.
    expect(w.ready(away(300))).toBe(true);
    expect(w.ready(away(5))).toBe(false);
    w.update(away(60));
    while (!w.ready(away(5))) await new Promise((r) => setTimeout(r, 1));
    expect(w.group.children.length).toBe(16);
    w.update(away(60));
    expect(w.group.visible).toBe(false);
    const before = (w.group.userData.casts as number | undefined) ?? 0;
    w.update(away(5));
    expect(w.group.visible).toBe(true);
    expect(w.group.userData.casts).toBe(before + 1);
    w.update(away(6));
    expect(w.group.userData.casts).toBe(before + 1);
    w.update(away(60));
    expect(w.group.visible).toBe(false);
    expect(w.group.userData.casts).toBe(before + 2);
    // Who stands just where it begins sways a little: it does not come and go with that.
    for (const [from, by] of [[5, 0.5], [60, -0.5]] as const) {
      w.update(away(from));
      const was = w.group.visible;
      let edge = from as number;
      while ((w.update(away(edge)), w.group.visible === was)) edge += by;
      const then = w.group.userData.casts as number;
      for (let i = 0; i < 40; i++) w.update(away(edge + 0.6 * Math.sin(i)));
      expect(w.group.userData.casts).toBe(then);
    }
    w.dispose();
  });

  it("is lit by the lamps of the shop, from wherever one looks at it", async () => {
    // After dark the light that is everybody's has the lamps in it he stands under (stage.ts). On the square before the shop those are none.
    const [x, y, z] = spots[0].p;
    const [away, shop, brighter]: V3[] = [[0, 0, 0], [0.4, 0.2, 0.1], [0.9, 0.4, 0.2]];
    let on = 1;
    const asked: number[][] = [];
    const w = createWares(file.scene, spots, false, async () => {}, (p, out) => {
      asked.push([...p]);
      for (let i = 0; i < 3; i++) out[i] = shop[i] * on;
      return out;
    });
    const more = (): number[][] =>
      spots.map(({ note = "" }) => {
        const s = { uniforms: {} as Record<string, { value: THREE.Vector3 }>, vertexShader: "", fragmentShader: "#include <common>\n#include <lights_fragment_maps>" };
        thing(w, note).material.onBeforeCompile(s as never, null as never);
        expect(s.fragmentShader).toMatch(/uniform vec3 uLit;[^]*<lights_fragment_maps>[^]*irradiance[^]*uLit/);
        return s.uniforms.uLit.value.toArray().map((v) => +v.toFixed(3));
      });
    const each = (v: readonly number[]): number[][] => spots.map(() => [...v]);
    w.update([x, y + 1.6, z + 12], away);
    while (!w.ready([x, y, z])) await new Promise((r) => setTimeout(r, 1));
    w.update([x, y + 1.6, z + 12], away);
    expect(more()).toEqual(each(shop));
    // They hang at the walls and the lamps in the middle: each has the light it is seen in by somebody who has come to look at it.
    for (const s of spots) expect(asked.some((p) => Math.hypot(p[0] - s.p[0] - 1.5 * Math.sin(s.yaw), p[1] - s.p[1] - 1.4, p[2] - s.p[2] - 1.5 * Math.cos(s.yaw)) < 0.01), s.note).toBe(true);
    // He tries on what hangs before him and sees both: then it is not darker than he is, under the lamp in the middle either.
    for (const his of [shop, brighter]) {
      w.update([x, y + 1.6, z + 2], his);
      expect(more()).toEqual(each(away));
    }
    // It gets light outside: they are asked one after the other, and soon all of them know.
    on = 0;
    for (let i = 0; i < spots.length; i++) w.update([x, y + 1.6, z + 12], away);
    expect(more()).toEqual(each(away));
    w.dispose();
    const stage = readFileSync("lib/dyning/render/stage.ts", "utf8");
    expect(stage).toMatch(/wares\?\.update\(c\.pos, lit\)/);
  });

  it("is hung up no further once the stage is gone", async () => {
    let shows = 0;
    const w = createWares(file.scene, spots, false, async () => void shows++);
    w.update([spots[0].p[0], spots[0].p[1], spots[0].p[2]]);
    w.dispose();
    await new Promise((r) => setTimeout(r, 300));
    expect(w.group.children.length).toBeLessThan(2);
    expect(shows).toBe(0);
  });
});

describe("what it says on the tags", () => {
  it("is true of the shirt: so many leaves, so many buttons", () => {
    const cut = readFileSync("scripts/dyning/blender/man.py", "utf8");
    const leaves = +cut.match(/def paint_skjorta[^]*?scattered\(t, (\d+),/)![1];
    // The buttons are sewn to nothing: each is a piece by itself, of the same few corners.
    const { array } = thing(wares, "skjorta").geometry.index!;
    const root = new Map<number, number>();
    const find = (i: number): number => {
      let r = i;
      while ((root.get(r) ?? r) !== r) r = root.get(r)!;
      root.set(i, r);
      return r;
    };
    for (let i = 0; i < array.length; i += 3) for (const j of [1, 2]) root.set(find(array[i]), find(array[i + j]));
    const pieces = new Map<number, number>();
    for (let i = 0; i < array.length; i += 3) pieces.set(find(array[i]), (pieces.get(find(array[i])) ?? 0) + 1);
    const buttons = [...pieces.values()].filter((n) => n === 27).length;
    const said = ["no", "one", "two", "three", "four", "five", "six", "seven"];
    expect({ leaves, buttons }).toEqual({ leaves: 34, buttons: 5 });
    expect(itemById("skjorta")!.line.toLowerCase()).toContain(`thirty-four leaves, ${said[buttons]} buttons`);
  });
});
