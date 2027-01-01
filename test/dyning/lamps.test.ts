import { readFileSync } from "node:fs";
import { inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import * as THREE from "three";
import { beforeAll, describe, expect, it } from "vitest";
import { unpackLand, type Lamp, type Land } from "../../lib/dyning/land/format";
import { LAMP_MOST, unpackMesh, type MeshFile } from "../../lib/dyning/land/mesh";
import { LAMPS_GLSL, LAW, lampLight, lampSet, underLamps, type LampSet } from "../../lib/dyning/render/lamps";
import { dress } from "../../lib/dyning/render/light";
import { livingMaterial } from "../../lib/dyning/render/skin";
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
    set.uLampHue.value[i].toArray().forEach((c, j) => (sum[j] += c * k));
  });
  return bright(sum);
}

describe("the island's lamps", () => {
  let land: Land;
  let town: MeshFile;
  beforeAll(async () => {
    land = await unpackLand(open("land.v1.bin"), inflate);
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
    const much: number[] = [];
    const spots = [...land.spots.map((s) => s.p), ...land.walks.flat()];
    for (const p of spots) {
      if (p[0] < -60 || p[0] > 200 || p[2] < -115 || p[2] > -20) continue;
      const room = round([p[0], p[1] + 1.1, p[2]]);
      if (room > 0.05) much.push(room / Math.max(1e-3, bright(light.at([p[0], p[1] + 1.4, p[2]], [0, 0, 0]))));
    }
    much.sort((a, b) => a - b);
    expect(much.length).toBeGreaterThan(200);
    const [low, mid, high] = [0.1, 0.5, 0.9].map((q) => much[Math.floor(much.length * q)]);
    // With every lamp as strong as the next it was three times as bright round him as he was himself, and seven in the worst tenth.
    expect(mid).toBeGreaterThan(0.75);
    expect(mid).toBeLessThan(1.35);
    expect(low).toBeGreaterThan(0.35);
    expect(high).toBeLessThan(2.2);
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
    for (const file of ["terrain", "planting", "near"]) expect(read(`lib/dyning/render/${file}.ts`), file).toMatch(/dyLamps(Round)?\(/);
    for (const file of ["creatures", "errands", "boards", "prints", "island", "glass"]) expect(read(`lib/dyning/render/${file}.ts`), file).toMatch(/underLamps\(/);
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
