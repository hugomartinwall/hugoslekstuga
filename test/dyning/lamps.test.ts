import { readFileSync } from "node:fs";
import { deflateRawSync, inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import * as THREE from "three";
import { beforeAll, describe, expect, it } from "vitest";
import { noLand, unpackLand, type Lamp, type Land } from "../../lib/dyning/land/format";
import { LAW, groundLight, lamplightOf, letsOut, packLamplight, reachOf, unpackLamplight, type Lamplight } from "../../lib/dyning/land/lamplight";
import { LAMP_MOST, unpackMesh, type MeshFile } from "../../lib/dyning/land/mesh";
import { ramp } from "../../lib/dyning/land/noise";
import { createSolid, groundFabric, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { LAMPLIGHT, LAMPS_GLSL, LAMPS_ON, NEAREST, ROUND, lampLight, lampSet, setLamplight, underLamps, type LampSet } from "../../lib/dyning/render/lamps";
import { dress, setHour } from "../../lib/dyning/render/light";
import { createMopedsView } from "../../lib/dyning/render/moped";
import { livingMaterial } from "../../lib/dyning/render/skin";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createMoped } from "../../lib/dyning/sim/moped/moped";
import type { V3 } from "../../lib/dyning/types";

const open = (name: string): ArrayBuffer => {
  const b = readFileSync(`public/dyning/${name}`);
  return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
};
const inflate = async (b: Uint8Array): Promise<Uint8Array<ArrayBuffer>> => new Uint8Array(inflateRawSync(b));
const bright = (v: readonly number[]): number => 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2];
const read = (path: string): string => readFileSync(path, "utf8");

/** What a set gives on a floor at p, as the shader reckons it. */
function floor(set: LampSet, p: V3): number {
  const sum = [0, 0, 0];
  set.uLampAt.value.forEach((l, i) => {
    const to = [l.x - p[0], l.y - p[1], l.z - p[2]];
    const d2 = Math.max(to[0] ** 2 + to[1] ** 2 + to[2] ** 2, 1e-4);
    const k = (Math.max(1 - d2 * d2 * l.w, 0) ** 2 * Math.max(to[1], 0)) / (Math.sqrt(d2) * Math.max(d2, LAW.near));
    set.uLampHue.value[i].toArray().slice(0, 3).forEach((c, j) => (sum[j] += c * k));
  });
  return bright(sum);
}

/** What a set gives a white thing at p, as the shader reckons it: those behind a wall give less. */
function onHim(set: LampSet, p: V3): number {
  let sum = 0;
  set.uLampAt.value.forEach((l, i) => {
    const d2 = (l.x - p[0]) ** 2 + (l.y - p[1]) ** 2 + (l.z - p[2]) ** 2;
    const h = set.uLampHue.value[i];
    sum += (bright([h.x, h.y, h.z]) * h.w * Math.max(1 - d2 * d2 * l.w, 0) ** 2 * ROUND.share) / (d2 + ROUND.soft);
  });
  return sum;
}
/** A wall at x = 2, so high and endless. */
const wallOf = (high: number): Pick<Solid, "ray" | "ground"> => ({
  ground: () => 0,
  ray(p, d, far, out) {
    const t = (2 - p[0]) / (d[0] || 1e-9);
    const y = p[1] + d[1] * t;
    if (t < 0 || t > far || y < 0 || y > high) return false;
    out.d = t;
    return true;
  },
});
/** With all the lamps on. What is his own, the set that is asked for once a frame, is empty afterwards. */
function byNight(what: () => void): void {
  const was = LAMPS_ON.uLampsOn.value;
  LAMPS_ON.uLampsOn.value = 1;
  try {
    what();
  } finally {
    LAMPS_ON.uLampsOn.value = was;
    lampLight([]).near([0, 0, 0], NEAREST);
  }
}

describe("the island's lamps", () => {
  let land: Land;
  let town: MeshFile;
  let solid: Solid;
  let map: Lamplight;
  beforeAll(async () => {
    land = await unpackLand(open("land.v1.bin"), inflate);
    const survey = surveyOf(await unpackWorld(open("world.v1.bin")));
    solid = createSolid(land, survey.groundAt, groundFabric(survey));
    map = await unpackLamplight(open("lamplight.v1.bin"), inflate);
    await MeshoptDecoder.ready;
    town = await unpackMesh(open("land-town_low.v1.bin"), MeshoptDecoder, inflate);
  });

  it("go by one law in Blender and here", () => {
    const kit = read("scripts/dyning/blender/kit.py");
    expect(kit).toContain(`np.asarray(L["colour"]) * w * ${LAW.gives.toFixed(1)}`);
    expect(kit).toContain(`reach = ${LAW.reach[0]} + ${LAW.reach[1].toFixed(1)} * math.sqrt(w)`);
    expect(kit).toContain(`np.clip(1 - (r / reach) ** 4, 0, 1) ** 2`);
    expect(kit).toContain(`np.maximum(far2[i], ${LAW.near})`);
    expect(kit).toContain('"power": power');
    expect(LAMPS_GLSL).toContain(`max(d2, ${LAW.near})`);
    expect(LAMPS_GLSL).toContain(`vec3(${LAMP_MOST.toFixed(1)})`);
  });

  it("each say how strong they are", () => {
    expect(land.lamps.length).toBeGreaterThan(500);
    const power = land.lamps.map((l) => l.power ?? 1);
    for (const p of power) expect(p).toBeGreaterThan(0.1);
    expect(Math.max(...power)).toBeGreaterThan(2);
    expect(new Set(power).size).toBeGreaterThan(6);
  });

  it("make him as bright as the room and the street he stands in", () => {
    // What is round somebody, by what Blender has painted into it: everything within 2.4 m that faces him.
    const cells = new Map<string, number[][]>();
    for (const c of town.cells)
      for (const q of c.parts) {
        if (q.look !== 0 || (q.when !== 0 && q.when !== 3)) continue;
        const at = (i: number): number[] => [0, 1, 2].map((a) => q.base[a] + q.step * q.place[i * 4 + a]);
        for (let t = 0; t < q.index.length; t += 3) {
          const ids = [q.index[t], q.index[t + 1], q.index[t + 2]];
          const [A, B, C] = ids.map(at);
          const [u, v] = [B.map((x, k) => x - A[k]), C.map((x, k) => x - A[k])];
          const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
          const area = Math.hypot(...n) / 2;
          if (area < 0.002) continue;
          const lamp = ids.map((i) => bright([0, 1, 2].map((a) => (q.lamp[i * 4 + a] / 255) ** 2 * LAMP_MOST)));
          const m = Math.max(1, Math.min(60, Math.ceil(area * 6)));
          for (let s = 0; s < m; s++) {
            let [a, b] = [((s + 0.5) * 0.618034) % 1, (s + 0.5) / m];
            if (a + b > 1) [a, b] = [1 - a, 1 - b];
            const p = A.map((x, k) => x * (1 - a - b) + B[k] * a + C[k] * b);
            const key = p.map((x) => Math.floor(x / 2.4)).join();
            let list = cells.get(key);
            if (!list) cells.set(key, (list = []));
            list.push([...p, ...n.map((x) => x / area / 2), lamp[0] * (1 - a - b) + lamp[1] * a + lamp[2] * b, area / m]);
          }
        }
      }
    const round = (p: V3): number => {
      let [sum, all] = [0, 0];
      const c = p.map((x) => Math.floor(x / 2.4));
      for (let i = -1; i <= 1; i++)
        for (let j = -1; j <= 1; j++)
          for (let k = -1; k <= 1; k++)
            for (const g of cells.get(`${c[0] + i},${c[1] + j},${c[2] + k}`) ?? []) {
              const d = [p[0] - g[0], p[1] - g[1], p[2] - g[2]];
              if (d[0] ** 2 + d[1] ** 2 + d[2] ** 2 > 5.76 || d[0] * g[3] + d[1] * g[4] + d[2] * g[5] <= 0) continue;
              sum += g[6] * g[7];
              all += g[7];
            }
      return all > 2 ? sum / all : 0;
    };
    const light = lampLight(land.lamps);
    light.behind(solid);
    const set = lampSet();
    const his = (p: V3): number => {
      light.near(p, set);
      return onHim(set, p);
    };
    const much: number[] = [];
    let wide = 0;
    const spots = [...land.spots.map((s) => s.p), ...land.walks.flat()];
    for (const p of spots) {
      if (p[0] < -60 || p[0] > 200 || p[2] < -115 || p[2] > -20) continue;
      const room = round([p[0], p[1] + 1.1, p[2]]);
      if (room > 0.05) much.push(room / Math.max(1e-3, his([p[0], p[1] + 1.4, p[2]])));
      // And those who live here, who are lit through walls.
      if (room > 0.05) wide += Math.log(room / Math.max(1e-3, bright(light.at([p[0], p[1] + 1.4, p[2]], [0, 0, 0]))));
    }
    much.sort((a, b) => a - b);
    expect(much.length).toBeGreaterThan(200);
    const [low, mid, high] = [0.1, 0.5, 0.9].map((q) => much[Math.floor(much.length * q)]);
    // With every lamp as strong as the next it was three times as bright round him as he was himself, and seven in the worst tenth.
    expect(mid).toBeGreaterThan(0.75);
    expect(mid).toBeLessThan(1.35);
    expect(low).toBeGreaterThan(0.6);
    expect(high).toBeLessThan(1.7);
    expect(Math.exp(wide / much.length)).toBeGreaterThan(0.7);
    expect(Math.exp(wide / much.length)).toBeLessThan(1.3);
  }, 60_000);

  it("are taken up and let go of without a jump on the ground", () => {
    const light = lampLight(land.lamps);
    const set = lampSet();
    // Along the quay and up through the town, a hand's breadth at a time; looked at is the ground 6 m ahead of him and 4 m beside.
    let [worst, most] = [0, 0];
    let was: number[] | null = null;
    for (let t = 0; t < 2000; t++) {
      const p: V3 = [-60 + t * 0.1, 3, -62 - 20 * Math.sin(t / 180)];
      light.near(p, set);
      const now: number[] = [];
      // The same spots of ground for a metre, then the next ones.
      const from = Math.floor(t / 10);
      for (const [x, z] of [[6, 0], [0, 4], [-3, -3]]) now.push(floor(set, [-60 + from + x, 2, -62 - 20 * Math.sin((from * 10) / 180) + z]));
      if (was && t % 10) for (let i = 0; i < now.length; i++) worst = Math.max(worst, Math.abs(now[i] - was[i]));
      most = Math.max(most, ...now);
      was = now;
    }
    expect(most).toBeGreaterThan(0.3);
    expect(worst).toBeLessThan(0.02);
  });

  it("are the nearest by their reach, and the ground under one of them has all its light", () => {
    const far: Lamp[] = Array.from({ length: 30 }, (_, i) => ({ p: [30 + i * 4, 3, 0], colour: [1, 0.5, 0.2], size: 0.3, power: 1 }));
    const [weak, strong]: Lamp[] = [{ p: [6, 3, 0], colour: [1, 0.5, 0.2], size: 0.3, power: 0.35 }, { p: [0, 3, 7], colour: [1, 0.5, 0.2], size: 0.3, power: 3 }];
    const set = lampSet();
    const light = lampLight([...far, weak, strong]);
    light.near([0, 1, 0], set);
    expect([...set.uLampAt.value[0].toArray().slice(0, 3), ...set.uLampAt.value[1].toArray().slice(0, 3)]).toEqual([...strong.p, ...weak.p]);
    // 3 m under it: colour · power · 7 / 9, and next to nothing lost on the way.
    expect(floor(set, [0, 0, 7])).toBeCloseTo((bright(strong.colour) * 3 * 7) / 9, 1);
    // One lamp, and no lamp at all.
    lampLight([weak]).near([0, 1, 0], set);
    expect(set.uLampHue.value.map((h) => h.x > 0)).toEqual([true, ...new Array(11).fill(false)]);
    lampLight([]).near([0, 1, 0], set);
    expect(set.uLampHue.value.every((h) => h.x === 0)).toBe(true);
    expect(lampLight([]).at([0, 0, 0], [1, 1, 1])).toEqual([0, 0, 0]);
  });

  it("throw the shadows of this island on the sand, and not those of an older one", () => {
    // Fifty spots that have light and fifty that lie near a lamp and have none, reckoned again.
    expect(map.out.length).toBe(land.lamps.length);
    const at = (x: number, z: number): number => (Math.round((z - map.z) / map.step) * map.nx + Math.round((x - map.x) / map.step)) * 4;
    const near = (x: number, z: number): Lamp[] => land.lamps.filter((l) => Math.hypot(l.p[0] - x, l.p[2] - z) < reachOf(l.power ?? 1) + 2);
    let [lit, dark, shut] = [0, 0, 0];
    for (let i = 0; i < 4000 && (lit < 50 || dark < 50); i++) {
      const l = land.lamps[(i * 37) % land.lamps.length];
      const [x, z] = [Math.round(l.p[0] + ((i * 7) % 17) - 8), Math.round(l.p[2] + ((i * 11) % 17) - 8)];
      const has = [0, 1, 2].map((k) => (map.light[at(x, z) + k] / 255) ** 2 * LAMP_MOST);
      if (bright(has) > 0.02 ? lit >= 50 : dark >= 50) continue;
      const g = groundLight(near(x, z), solid, x, z, map.step);
      if (g.bare === 0) {
        shut++;
        continue;
      }
      if (bright(has) > 0.02) lit++;
      else dark++;
      for (let k = 0; k < 3; k++) expect(Math.abs(Math.sqrt(has[k]) - Math.sqrt(Math.min(g.light[k], LAMP_MOST))), `${x}, ${z}`).toBeLessThan(0.012);
    }
    expect([lit, dark]).toEqual([50, 50]);
    expect(shut).toBeGreaterThan(5);
    // Below the quay and behind the houses it stays dark, where more came through the walls than a street has.
    for (const [x, z] of [[-94, -18], [-90, -35], [149, -74]]) {
      expect(bright(groundLight(near(x, z), { ground: solid.ground, ray: () => false }, x, z, 1).light), `${x}, ${z}`).toBeGreaterThan(0.5);
      expect(Math.max(...map.light.subarray(at(x, z), at(x, z) + 3)), `${x}, ${z}`).toBeLessThan(6);
    }
  }, 30_000);

  it("light what a wall leaves to them: the sand in front of it and not behind it, and him little by little", () => {
    // A wall at x = 2, three metres high; a lamp at two metres and a half, two metres before it.
    const wall = wallOf(3);
    const one: Lamp = { p: [0, 2.5, 0], colour: [1, 0.5, 0.2], size: 0.3, power: 1 };
    const made = lamplightOf([one], wall);
    const on = (x: number, z: number): number => (made.light[(Math.round(z - made.z) * made.nx + Math.round(x - made.x)) * 4] / 255) ** 2 * LAMP_MOST;
    expect(on(0, 0)).toBeCloseTo(LAW.gives / 2.5 ** 2, 1);
    expect(on(-4, 0)).toBeGreaterThan(0.15);
    for (const x of [3, 4, 5]) expect(on(x, 0)).toBe(0);
    expect(made.out).toEqual([1]);
    // One in a box lets out nothing.
    expect(letsOut([0, 2.5, 0], { ray: (_p, _d, _far, out) => ((out.d = 1), true) })).toBe(0);

    const light = lampLight([one]);
    light.behind(wall);
    byNight(() => {
      const has = (x: number): number => {
        light.near([x, 1.4, 0], NEAREST);
        return NEAREST.uLampHue.value[0].w;
      };
      // Put down there he has it at once.
      expect(has(1)).toBe(1);
      const way = Array.from({ length: 60 }, () => has(2.6));
      for (let i = 1; i < way.length; i++) expect(Math.abs(way[i] - way[i - 1])).toBeLessThan(0.11);
      expect(way[59]).toBeCloseTo(ROUND.hid, 2);
    });
  });

  it("stand still while he does and go one way at a time while he walks, also where only his eyes look over the wall", () => {
    // A metre and sixty of wall: right behind it his eyes see the lamp, from 3.2 m on his chest does too, and from 4.4 m his knees.
    const light = lampLight([{ p: [0, 2.5, 0], colour: [1, 0.5, 0.2], size: 0.3, power: 1 }]);
    light.behind(wallOf(1.6));
    byNight(() => {
      const has = (x: number): number => {
        light.near([x, 1.4, 0], NEAREST);
        return NEAREST.uLampHue.value[0].w;
      };
      // A second and a half to get used to the place, and from then on nothing may move.
      for (const [x, sees] of [[1, 3], [2.6, 1], [4, 2], [5, 3]]) {
        for (let i = 0; i < 90; i++) has(x);
        const now = Array.from({ length: 9 }, () => has(x));
        expect(Math.max(...now) - Math.min(...now), `${x} m`).toBeLessThan(1e-3);
        expect(now[8], `${x} m`).toBeCloseTo(ROUND.hid + ((1 - ROUND.hid) * sees) / 3, 3);
      }
      // Past the wall at a walk, 60 pictures a second: into its shadow and out of it again, and that is once down and once up.
      for (let i = 0; i < 90; i++) has(1);
      const way = Array.from({ length: 260 }, (_, i) => has(1 + (i * 1.4) / 60));
      const ways = way.slice(1).map((v, i) => v - way[i]).filter((d) => Math.abs(d) > 1e-5).map(Math.sign);
      expect(Math.min(...way)).toBeLessThan(ROUND.hid + 0.25);
      expect(ways.filter((d, i) => i > 0 && d !== ways[i - 1])).toEqual([1]);
    });
  });

  it("stand still on him wherever one can stand on this island", () => {
    const light = lampLight(land.lamps);
    light.behind(solid);
    byNight(() => {
      const moves: string[] = [];
      let lit = 0;
      for (const s of land.spots) {
        const p: V3 = [s.p[0], s.p[1] + 1.4, s.p[2]];
        for (let i = 0; i < 60; i++) light.near(p);
        const now = [0, 1, 2].map(() => (light.near(p), onHim(NEAREST, p)));
        if (now[0] < 0.05) continue;
        lit++;
        const by = (Math.max(...now) - Math.min(...now)) / now[0];
        if (by > 0.005) moves.push(`${s.k} at ${s.p.map((v) => v.toFixed(1)).join(", ")}: ${(by * 100).toFixed(1)} %`);
      }
      expect(lit).toBeGreaterThan(100);
      expect(moves).toEqual([]);
    });
  }, 30_000);

  it("have a map that comes back out of its file as it went in, and lies where the ground does", async () => {
    const one: Lamplight = { x: -3, z: 7, step: 2, nx: 2, nz: 3, light: new Uint8Array(24).map((_, i) => i * 9), out: [1, 0.25] };
    const { head, body } = packLamplight(one);
    const file = new Uint8Array(Buffer.concat([head, deflateRawSync(body)])).buffer;
    expect(await unpackLamplight(file, inflate)).toEqual(one);
    await expect(unpackLamplight(new Uint8Array(12).buffer, inflate)).rejects.toThrow();
    const gone = setLamplight(one);
    const a = LAMPLIGHT.uLamplightAt.value;
    // The middle of the second texel of the third row.
    expect((-1 - a.x) * a.z).toBeCloseTo(0.75, 9);
    expect((11 - a.y) * a.w).toBeCloseTo(5 / 6, 9);
    gone();
    expect((LAMPLIGHT.uLamplight.value.image as { data: Uint8Array }).data.every((v) => v === 0)).toBe(true);
  });
});

describe("what the lamps fall on", () => {
  const made = (m: THREE.Material): { uniforms: Record<string, unknown>; vertexShader: string; fragmentShader: string } => {
    const { vertexShader, fragmentShader } = THREE.ShaderLib.standard;
    const s = { uniforms: {} as Record<string, unknown>, vertexShader, fragmentShader };
    m.onBeforeCompile(s as never, null as never);
    return s;
  };

  it("gets all of their light, and no longer a third of it", () => {
    // Of the sky two thirds come from where it is brighter and darker, and not only from above and below. What the lamps give is not
    // the sky's: it was in the third that was left over, and he stood in a bright room as dark as on the beach.
    for (const kind of ["skin", "hair", "cloth", "folk"] as const) {
      const m = new THREE.MeshStandardMaterial();
      livingMaterial(m, kind);
      const f = made(dress(m)).fragmentShader;
      expect(f, kind).not.toMatch(/mix\(\s*reflectedLight\.indirectDiffuse/);
      expect(f, kind).toMatch(/reflectedLight\.indirectDiffuse \+ 0\.65 \* material\.diffuseColor \* \(dySky\(n, 1\.0\) - dyDome\(n\)\)/);
    }
    const boards = read("lib/dyning/render/boards.ts");
    expect(boards).not.toMatch(/mix\(\s*reflectedLight\.indirectDiffuse/);
    expect(boards).toContain("(dySky(n, 1.0) - dyDome(n))");
  });

  it("is each thing where it is: nobody's lamps are in everybody's light", () => {
    const stage = read("lib/dyning/render/stage.ts");
    expect(stage).toMatch(/dome\.color\.setRGB\(light\.sky\[0\], light\.sky\[1\], light\.sky\[2\]\)/);
    expect(stage).toMatch(/dome\.groundColor\.setRGB\(light\.bounce\[0\], light\.bounce\[1\], light\.bounce\[2\]\)/);
    for (const file of ["terrain", "planting", "near"]) expect(read(`lib/dyning/render/${file}.ts`), file).toMatch(/dyLamp(sLow|light)\(/);
    for (const file of ["creatures", "errands", "boards", "prints", "island", "glass"]) expect(read(`lib/dyning/render/${file}.ts`), file).toMatch(/underLamps\(/);
  });

  it("comes alight and goes out with them: a moped in the street, and the one he rides", () => {
    // The pieces the file has, each of them a box.
    const scene = new THREE.Group();
    for (const name of ["body", "fork", "wheel_front", "wheel_rear", "stand", "strap", "far"]) {
      const o = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
      o.name = name;
      scene.add(o);
    }
    let on = 0;
    const view = createMopedsView({ scene }, (_p, out) => ((out[0] = on), (out[1] = on * 0.6), (out[2] = on * 0.3), out));
    const [parked, his] = (["kajen", "hemma"] as const).map((id, i) => {
      const m = createMoped({ solid: createSolid(noLand(), () => 0, () => "stone"), water: () => -60 });
      m.place([i * 4, 0, 0], 0);
      return { id, tint: "#7fb4c8", p: m.p, yaw: 0, runs: i === 1, loaded: false, look: () => m.pose };
    });
    const seen = { all: [parked, his], between: () => 1, floor: () => 0 };
    view.update(1 / 60, seen, [], [0, 2, 5], 0);
    const street = view.group.getObjectsByProperty("name", "far").map((o) => (made((o as THREE.Mesh).material as THREE.Material).uniforms.uStreet as { value: THREE.Vector3 }).value);
    expect(street.length).toBe(2);
    // An evening and a morning at sixty pictures a second, 22 minutes to the day, and the lamps as land.ts turns them on and off.
    for (const [from, to, when] of [[0.735, 0.8, "evening"], [0.2, 0.29, "morning"]] as const) {
      let [least, most] = [1, 0];
      // How far each of them is from what the lamps give, and how far it jumps from one picture to the next.
      const off = [0, 0];
      const jump = [0, 0];
      const was: number[] = [];
      for (let day: number = from; day < to; day += 1 / 60 / 1320) {
        const light = setHour(day);
        on = ramp(0.12, -0.03, light.sunDir[1]);
        view.update(1 / 60, seen, [], [0, 2, 5], light.night);
        [least, most] = [Math.min(least, on), Math.max(most, on)];
        street.forEach(({ x }, i) => {
          off[i] = Math.max(off[i], Math.abs(x - on));
          jump[i] = Math.max(jump[i], Math.abs(x - (was[i] ?? x)));
          was[i] = x;
        });
      }
      expect([least, most], when).toEqual([0, 1]);
      expect(Math.max(...off), `${when}: parked ${off[0].toFixed(3)}, his ${off[1].toFixed(3)}`).toBeLessThan(0.01);
      expect(Math.max(...jump), `${when}: parked ${jump[0].toFixed(3)}, his ${jump[1].toFixed(3)}`).toBeLessThan(0.01);
    }
    view.dispose();
  });

  it("is put into a shader once, whatever else is done to it", () => {
    const m = underLamps(dress(new THREE.MeshStandardMaterial()));
    const s = made(m);
    expect(s.fragmentShader.split("vec3 dyLampsRound(").length).toBe(2);
    expect(s.fragmentShader).toMatch(/#include <lights_fragment_maps>\n\s*irradiance \+= PI \* dyLampsRound\(vDyWorld/);
    expect(s.uniforms).toHaveProperty("uLampAt");
    expect(s.uniforms).toHaveProperty("uLampsOn");
    expect(m.customProgramCacheKey()).not.toBe(dress(new THREE.MeshStandardMaterial()).customProgramCacheKey());
  });
});
