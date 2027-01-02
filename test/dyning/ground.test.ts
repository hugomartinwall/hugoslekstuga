/**
 * The ground he walks on, and what grows on it: that it is where the rules
 * think it is, that nothing with a trunk stands in the road or in a room,
 * that the ways people run are free, and that the same tuft of grass is
 * there when he comes by again.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { beforeAll, describe, expect, it } from "vitest";
import { ROAD, TOWN } from "../../lib/dyning/content/grading";
import { joinLand, type DistrictFile, type Land } from "../../lib/dyning/land/format";
import { surveyOf, type Survey } from "../../lib/dyning/land/survey";
import { makeReader, makeSower, NEAR_MODELS } from "../../lib/dyning/render/near";
import { createPlanting, type Planting } from "../../lib/dyning/render/planting";
import { setHour } from "../../lib/dyning/render/light";
import { TURN } from "../../lib/dyning/render/order";
import { bareAt, createTerrain, grassAt, keenMap, MEADOWS, meadowAt, readWays, roadAt, ROAD_HALF, TIERS, waysOf, type Terrain, type Ways } from "../../lib/dyning/render/terrain";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import type { V3 } from "../../lib/dyning/types";

const root = join(__dirname, "..", "..");
const bytes = (path: string): ArrayBuffer => Uint8Array.from(readFileSync(join(root, path))).buffer;

let world: World;
let s: Survey;
let plants: Planting;
let ground: Terrain;

beforeAll(async () => {
  world = await unpackWorld(bytes("public/dyning/world.v1.bin"));
  s = surveyOf(world);
  const flora = await new GLTFLoader().parseAsync(bytes("public/dyning/flora.v1.glb"), "");
  plants = createPlanting(world, flora.scene, "high");
  // What the ground is painted by, near.ts reads as well: it has to be there first, as in the game.
  ground = createTerrain(world, "high");
}, 120_000);

/** Dice that always fall the same. */
const dice = (seed: number) => () => (seed = (seed * 16807) % 2147483647) / 2147483647;

/** How far from the line through these points, m. */
function beside(line: readonly (readonly [number, number])[], x: number, z: number): number {
  let best = 1e9;
  for (let i = 1; i < line.length; i++) {
    const [ax, az] = line[i - 1];
    const [lx, lz] = [line[i][0] - ax, line[i][1] - az];
    const t = Math.max(0, Math.min(1, ((x - ax) * lx + (z - az) * lz) / (lx * lx + lz * lz || 1)));
    best = Math.min(best, Math.hypot(x - ax - lx * t, z - az - lz * t));
  }
  return best;
}

/** The trunks one by one. */
function* trunksOf(p: Planting) {
  for (let i = 0, k = 0; i < p.trunks.length; i += 5, k += 4) {
    const [x, y, z, r, high] = p.trunks.subarray(i, i + 5);
    yield { x, y, z, r: Math.abs(r), palm: r < 0, high, bend: p.bends.subarray(k, k + 4) };
  }
}

/** A house on the ground: four walls, a floor and a flat roof. */
function house(x: number, z: number, w: number, d: number): Pick<DistrictFile, "points" | "faces" | "fabric"> {
  const y = s.groundAt(x, z);
  const points: number[] = [];
  const faces: number[] = [];
  for (const [i, j, k] of [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1], [0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]]) points.push(x + (i - 0.5) * w, y - 1 + j * 5, z + (k - 0.5) * d);
  for (const [a, b, c, e] of [[4, 7, 6, 5], [0, 1, 2, 3], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]) faces.push(a, b, c, a, c, e);
  return { points, faces, fabric: faces.filter((_, i) => i % 3 === 0).map(() => 0) };
}

describe("the ground", () => {
  it("is drawn where his feet are, on every machine", () => {
    // Round him the net is as fine as TIERS says: the finest squares are 6 m, unless they begin at 12.
    for (const { quads, near } of Object.values(TIERS)) {
      const q = (near[0] > 0 ? 6 : 12) / quads;
      const r = dice(7);
      const off: number[] = [];
      for (let k = 0; k < 40_000; k++) {
        const x = -420 + 640 * r();
        const z = -660 + 640 * r();
        const [i, j] = [Math.floor(x / q), Math.floor(z / q)];
        const [fx, fz] = [x / q - i, z / q - j];
        const h = (a: number, b: number) => s.groundAt((i + a) * q, (j + b) * q);
        const y = (i + j) & 1
          ? fx + fz < 1 ? h(0, 0) + (h(1, 0) - h(0, 0)) * fx + (h(0, 1) - h(0, 0)) * fz : h(1, 1) + (h(0, 1) - h(1, 1)) * (1 - fx) + (h(1, 0) - h(1, 1)) * (1 - fz)
          : fz > fx ? h(0, 0) + (h(0, 1) - h(0, 0)) * fz + (h(1, 1) - h(0, 1)) * fx : h(0, 0) + (h(1, 0) - h(0, 0)) * fx + (h(1, 1) - h(1, 0)) * fz;
        off.push(Math.abs(y - s.groundAt(x, z)));
      }
      off.sort((a, b) => a - b);
      // And the dents the vertex shader puts on it are a centimetre.
      expect(off[Math.floor(off.length * 0.999)] + 0.012).toBeLessThan(0.04);
    }
  });

  it("knows the road, and where the meadows are", async () => {
    const land = joinLand([]);
    const step = waysOf(s, land);
    let ways: Ways | null = null;
    for (let q = step.next(); ; q = step.next()) if (q.done) { ways = q.value; break; }
    if (!ways) throw new Error("no ways");
    for (let i = 4; i < ROAD.length - 4; i += 3) {
      const [x, z] = ROAD[i];
      expect(roadAt(ways, x, z)).toBeLessThan(0.05);
      const [bx, bz] = ROAD[i + 1];
      const l = Math.hypot(bx - x, bz - z);
      expect(roadAt(ways, (x + bx) / 2 + ((bz - z) / l) * 2, (z + bz) / 2 - ((bx - x) / l) * 2)).toBeCloseTo(2, 0);
    }
    for (const [x, z] of MEADOWS) expect(meadowAt(x, z)).toBeGreaterThan(0.6);
    expect(meadowAt(-356, -156)).toBe(0);
  });

  it("is bare where the town stands and green again beside the road", () => {
    for (const p of TOWN) if (p.k === "pad" && p.clear === 1) expect(bareAt(s, p.x, p.z), `${p.x}, ${p.z}`).toBe(true);
    let green = 0;
    let n = 0;
    for (let k = 30; k < ROAD.length - 4; k += 2) {
      const [ax, az] = ROAD[k - 1];
      const [x, z] = ROAD[k];
      const l = Math.hypot(x - ax, z - az);
      for (const side of [-6, 6]) {
        n++;
        if (grassAt(s, x - ((z - az) / l) * side, z + ((x - ax) / l) * side) > 0.45) green++;
      }
    }
    expect(green / n).toBeGreaterThan(0.75);
  });

  it("is one net: where two sizes of square meet, the finer one has slid onto the coarser", () => {
    const camera = new THREE.PerspectiveCamera(75, 1.7, 0.2, 9000);
    for (const q of ["high", "low"] as const) {
      const t = createTerrain(world, q);
      const { quads } = TIERS[q];
      const px = keenMap(s, q === "low" ? 0.72 : 0.5);
      const w = s.n;
      const keen = (x: number, z: number): number => {
        const [u, v] = [(x / s.size + 0.5) * w - 0.5, (z / s.size + 0.5) * w - 0.5];
        const [i, j] = [Math.floor(u), Math.floor(v)];
        const at = (a: number, b: number) => px[(j + b) * w + i + a];
        return ((at(0, 0) * (1 - u + i) + at(1, 0) * (u - i)) * (1 - v + j) + (at(0, 1) * (1 - u + i) + at(1, 1) * (u - i)) * (v - j)) / 255;
      };
      let rims = 0;
      for (const [x, z, up, ax, az] of [[66, -118, 1.6, 60, -200], [-190, -150, 34, -240, -205], [-60, 20, 2, -100, -300], [-330, -240, 1.6, -300, -330]]) {
        camera.position.set(x, Math.max(0, s.groundAt(x, z)) + up, z);
        camera.lookAt(ax, s.groundAt(ax, az), az);
        camera.updateMatrixWorld();
        camera.updateProjectionMatrix();
        t.update(camera, setHour(0.6), 0);
        const g = t.mesh.geometry as THREE.InstancedBufferGeometry;
        const a = g.getAttribute("aNode").array;
        const at = new Map<string, number>();
        for (let k = 0; k < g.instanceCount; k++)
          for (let j = 0; j < a[k * 4 + 2]; j += 6) for (let i = 0; i < a[k * 4 + 2]; i += 6) at.set(`${(a[k * 4] + i) / 6},${(a[k * 4 + 1] + j) / 6}`, k);
        for (let k = 0; k < g.instanceCount; k++) {
          const [nx, nz, side, reach] = a.slice(k * 4, k * 4 + 4);
          for (let i = 1; i < quads; i += 2) {
            const d = (i * side) / quads;
            for (const [vx, vz, ox, oz] of [[nx + d, nz, 0, -1], [nx + d, nz + side, 0, 1], [nx, nz + d, -1, 0], [nx + side, nz + d, 1, 0]]) {
              const o = at.get(`${Math.floor((vx + ox) / 6)},${Math.floor((vz + oz) / 6)}`);
              if (o === undefined || a[o * 4 + 2] <= side) continue;
              rims++;
              const seen = Math.hypot(vx - camera.position.x, s.groundAt(vx, vz) - camera.position.y, vz - camera.position.z) * keen(vx, vz);
              expect((seen / reach - 0.74) * 4.2).toBeGreaterThanOrEqual(1);
            }
          }
        }
      }
      expect(rims).toBeGreaterThan(500);
      t.dispose();
    }
  }, 60_000);
});

describe("the trees", () => {
  it("are painted before the ground they stand on, and both after the houses", () => {
    const seen = plants.group.children.filter((m) => /^plants:.*_lod\d$/.test(m.name));
    expect(seen.length).toBeGreaterThan(10);
    for (const m of seen) expect(m.renderOrder, m.name).toBe(TURN.plants);
    expect(ground.mesh.renderOrder).toBe(TURN.ground);
    // From the mountain's top the depth cannot tell the ground from the paving that lies on it, and whoever is painted last wins: that
    // was the paving once. So the ground stands back by the least there is (and the sea with it: order.test.ts).
    expect(ground.mesh.material).toMatchObject({ polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: 1, depthFunc: THREE.LessEqualDepth });
  });

  it("stand where nobody has cleared the ground, and not in the road", () => {
    const road = ROAD.map(([x, z]) => [x, z] as const);
    let n = 0;
    for (const { x, z, r, palm } of trunksOf(plants)) {
      n++;
      expect(s.read(s.clear, x, z)).toBeLessThan(palm ? 0.76 : 0.6);
      if (s.read(s.clear, x, z) > 0.3 && beside(road, x, z) < ROAD_HALF + r + 0.4) throw new Error(`a trunk in the road at ${x.toFixed(1)}, ${z.toFixed(1)}`);
    }
    expect(n).toBeGreaterThan(10_000);
  });

  it("can be walked into and climbed: a foot on the ground, a height, and which way a palm leans", () => {
    let palms = 0;
    let lean = 0;
    for (const { x, y, z, r, palm, high, bend } of trunksOf(plants)) {
      expect(Math.abs(y - s.groundAt(x, z))).toBeLessThan(0.01);
      expect(r).toBeGreaterThan(0.08);
      expect(r).toBeLessThan(1.4);
      expect(high).toBeGreaterThan(0.7);
      if (!palm) continue;
      palms++;
      const far = Math.hypot(bend[2], bend[3]);
      expect(far).toBeLessThan(9);
      expect(high).toBeLessThan(26);
      lean += far;
    }
    expect(palms).toBeGreaterThan(200);
    expect(lean / palms).toBeGreaterThan(0.5);
  });

  it("get out of the way of a route, a walk and a house, and leave the rest of the wood alone", () => {
    // Through the thick of it.
    const line: V3[] = [[-356, 0, -156], [-340, 0, -160], [-322, 0, -150]].map(([x, , z]) => [x, s.groundAt(x, z), z]);
    const walk: V3[] = [[-330, 0, -186], [-316, 0, -196]].map(([x, , z]) => [x, s.groundAt(x, z), z]);
    const at: readonly [number, number] = [-350, -174];
    const file: DistrictFile = {
      name: "test", ...house(at[0], at[1], 8, 6), lines: [], spots: [], lamps: [], named: [], walks: [walk],
      routes: [{ id: "r", name: "", about: "", grade: 1, start: [line[0][0], line[0][1], line[0][2], 0], gates: [], coins: [], line: line.map((p) => ({ p })) }],
    };
    const land: Land = joinLand([file]);
    const before = [...trunksOf(plants)];
    const flat = (l: readonly V3[]) => l.map((p) => [p[0], p[2]] as const);
    const inWay = (list: typeof before) =>
      list.filter(({ x, z, r }) => Math.min(beside(flat(line), x, z), beside(flat(walk), x, z)) < 1.55 + r || (Math.abs(x - at[0]) < 4 && Math.abs(z - at[1]) < 3));
    expect(inWay(before).length).toBeGreaterThan(1);
    let ready = false;
    plants.setLand(land, () => (ready = true));
    const camera = new THREE.PerspectiveCamera(60, 1.6, 0.2, 9000);
    camera.position.set(-356, 16, -156);
    camera.updateMatrixWorld();
    for (let i = 0; i < 4000 && !ready; i++) plants.update(camera);
    expect(ready).toBe(true);
    const after = [...trunksOf(plants)];
    expect(inWay(after)).toEqual([]);
    expect(before.length - after.length).toBeLessThan(inWay(before).length + 30);
  }, 60_000);
});

describe("what lies and grows close by", () => {
  const all = (list: Float32Array) => Array.from({ length: list.length / 10 }, (_, i) => list.subarray(i * 10, i * 10 + 10));

  it("is the same whenever he comes by", () => {
    const [a, b] = [makeSower(s), makeSower(s)];
    for (const [i, j] of [[-28, -14], [-2, -6], [-60, -26], [-25, -13]]) {
      const first = a(i, j, null);
      a(3, 3, null);
      expect(first.length).toBeGreaterThan(0);
      expect(Array.from(a(i, j, null))).toEqual(Array.from(first));
      expect(Array.from(b(i, j, null))).toEqual(Array.from(first));
    }
  });

  it("stands on the ground, in its own square, and has a model", () => {
    const sow = makeSower(s);
    for (let j = -90; j < 4; j += 7)
      for (let i = -80; i < 40; i += 7)
        for (const q of all(sow(i, j, null))) {
          expect(Math.floor(q[0] / 6)).toBe(i);
          expect(Math.floor(q[2] / 6)).toBe(j);
          expect(Math.abs(q[1] - s.groundAt(q[0], q[2]))).toBeLessThan(0.08);
          expect(q[3]).toBeGreaterThan(0.2);
          expect(q[3]).toBeLessThan(2.4);
          expect(NEAR_MODELS[q[9]]).toBeTruthy();
        }
  });

  it("keeps off floors, walls and the asphalt, and is thick in a meadow", () => {
    const [hx, hz] = [-160, -84];
    const file: DistrictFile = { name: "test", ...house(hx, hz, 9, 7), lines: [], spots: [], lamps: [], named: [], walks: [], routes: [] };
    const work = waysOf(s, joinLand([file]));
    let ways: Ways | null = null;
    for (let q = work.next(); ; q = work.next()) if (q.done) { ways = q.value; break; }
    if (!ways) throw new Error("no ways");
    const sow = makeSower(s);
    let grass = 0;
    for (let j = Math.floor((hz - 9) / 6); j <= Math.floor((hz + 9) / 6); j++)
      for (let i = Math.floor((hx - 9) / 6); i <= Math.floor((hx + 9) / 6); i++)
        for (const q of all(sow(i, j, ways))) {
          expect(Math.abs(q[0] - hx) < 4 && Math.abs(q[2] - hz) < 3).toBe(false);
          expect(readWays(ways, q[0], q[2], 2)).toBe(0);
          grass++;
        }
    expect(grass).toBeGreaterThan(400);
    for (let k = 6; k < ROAD.length - 6; k += 9)
      for (const q of all(sow(Math.floor(ROAD[k][0] / 6), Math.floor(ROAD[k][1] / 6), ways))) expect(roadAt(ways, q[0], q[2])).toBeGreaterThan(ROAD_HALF - 0.4);
    // A square of the town: paved by whoever built it, or not yet, but no grass through it.
    const [x, z] = [66, -124];
    for (let j = Math.floor((z - 6) / 6); j <= Math.floor((z + 6) / 6); j++)
      for (let i = Math.floor((x - 12) / 6); i <= Math.floor((x + 12) / 6); i++) for (const q of all(sow(i, j, ways))) expect(bareAt(s, q[0], q[2])).toBe(false);
  });

  it("is in the file, every model with its place in the picture", () => {
    const b = readFileSync(join(root, "public/dyning/near.v1.glb"));
    const head = JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)).toString("utf8")) as { meshes: { name: string; primitives: { attributes: Record<string, number> }[] }[]; images: unknown[] };
    const names = new Set(head.meshes.map((m) => m.name));
    // And the ones that planting.ts asks for: `_far` is the same tree from twenty steps away.
    const trees = ["tree_a", "tree_b", "tree_c", "flamboyant", "bush", "hibiscus"].flatMap((n) => [n, `${n}_far`]);
    for (const name of [...NEAR_MODELS, ...trees, "palm_a", "palm_b", "palm_c", "pandanus"]) expect(names.has(name), name).toBe(true);
    for (const m of head.meshes) expect(Object.keys(m.primitives[0].attributes).sort()).toEqual(["COLOR_0", "NORMAL", "POSITION", "TEXCOORD_0", "TEXCOORD_1"]);
    expect(head.images.length).toBe(2);
    expect(b.length).toBeLessThan(2_400_000);
  });

  it("reads the ground as it is painted: every place is something", () => {
    const read = makeReader(s);
    const spot = { y: 0, sand: 0, rock: 0, grass: 0, wood: 0, earth: 0, shut: false, slow: 0, quick: 0 };
    const r = dice(11);
    for (let k = 0; k < 4000; k++) {
      read(-600 + 1100 * r(), -700 + 800 * r(), spot, null);
      expect(spot.sand + spot.rock + spot.grass + spot.wood).toBeCloseTo(1, 4);
    }
  });
});
