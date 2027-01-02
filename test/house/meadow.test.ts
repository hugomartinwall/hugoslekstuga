import { readFileSync } from "node:fs";
import { gunzipSync } from "node:zlib";
import { describe, expect, it } from "vitest";
import { readAir } from "@/lib/house/engine/meadow";
import { sway } from "@/lib/house/engine/motion";
import { MODELS } from "@/lib/house/models";

/*
 * The meadow comes as a bag of numbers: where each plant stands, and how light
 * it is everywhere in the garden. The two ends of it are written in two
 * languages (scripts/house/modules/meadow.py and lib/house/engine/meadow.ts).
 */

const info = MODELS.meadow;
const kinds = info.anchors.plants.kinds as unknown as [string, number][];
const block = info.anchors.air as unknown as { at: number[]; span: number[]; size: number[] };
const bag = gunzipSync(readFileSync("public/house/meadow.bin.gz"));
const total = kinds.reduce((n, k) => n + k[1], 0);
const [nx, ny, nz] = block.size;
const plant = (i: number) => Array.from({ length: 8 }, (_, k) => bag.readInt16LE((i * 8 + k) * 2));

describe("the meadow", () => {
  it("has in its bag what its list says, and nothing else", () => {
    expect(bag.length).toBe(total * 16 + nx * ny * nz * 2);
    for (const [name, n] of kinds) {
      expect(n, name).toBeGreaterThan(0);
      expect(info.parts, name).toHaveProperty([name]);
    }
  });

  it("stands in the garden, and not in the house", () => {
    for (let i = 0; i < total; i++) {
      const [x, y, z, size, , , , chance] = plant(i);
      expect(Math.abs(x / 1000)).toBeLessThan(30);
      expect(Math.abs(y / 1000)).toBeLessThan(3);
      expect(size).toBeGreaterThan(0);
      expect(chance).toBeGreaterThanOrEqual(0);
      const indoors = Math.abs(x / 1000) < 2.7 && z / 1000 > -2.3 && z / 1000 < 2.2;
      expect(indoors, `plant ${i} at ${x / 1000}, ${z / 1000}`).toBe(false);
    }
  });

  it("has its dandelion clocks and its seats for butterflies outside the walls", () => {
    // (a storey sticks out over the lawn: what stands beside the house can still come up through a floor)
    const storeys = [
      { x: [-2.76, 2.76], y: [0, 2.75] },
      { x: [-3.1, 4.3], y: [2.66, 10.4] },
    ];
    const heads = Object.entries(info.anchors).filter(([name]) => /^(clock|perch):/.test(name));
    expect(heads.length).toBeGreaterThan(12);
    for (const [name, a] of heads) {
      const [x, y, z] = a.at;
      const r = Number(a.r);
      for (const s of storeys) {
        const inside = x + r > s.x[0] && x - r < s.x[1] && y + r > s.y[0] && y - r < s.y[1] && z + r > -2.4 && z - r < 2.3;
        expect(inside, `${name} at ${a.at}`).toBe(false);
      }
    }
  });

  it("is light in the open, and dark under the floor", () => {
    const air = readAir(new Uint8Array(bag.subarray(total * 16)), block.at, block.span, block.size);
    const out = { sun: 0, sky: 0 };
    air.at(-6, 11.5, 1, out);
    expect(out.sun).toBeGreaterThan(0.6);
    expect(out.sky).toBeGreaterThan(0.6);
    air.at(0, 1.6, 0, out); // in the workshop: what light there is comes from its own lamps
    expect(out.sun).toBeLessThan(0.35);
  });

  it("sways in the browser as in the shader", () => {
    const glsl = readFileSync("lib/house/engine/glsl.ts", "utf8");
    const body = glsl.slice(glsl.indexOf("vec2 sway("), glsl.indexOf("}", glsl.indexOf("vec2 sway(")));
    const js = body
      .replace(/^.*\n/, "")
      .replace(/float (\w+) =/g, "const $1 =")
      .replace(/xz\.x/g, "x")
      .replace(/xz\.y/g, "z")
      .replace(/\bsin\(/g, "Math.sin(")
      .replace(/return k \* vec2\((.*), (\.010.*)\);/, "return [k * ($1), k * ($2)];");
    const shader = new Function("x", "z", "h", "t", js) as (x: number, z: number, h: number, t: number) => [number, number];
    const here = { x: 0, z: 0 };
    for (let n = 0; n < 60; n++) {
      const [x, z, h, t] = [n * 0.7 - 15, 2 - n * 0.2, (n % 12) * 0.9, n * 1.3];
      sway(x, z, h, t, here);
      const there = shader(x, z, h, t);
      expect(here.x).toBeCloseTo(there[0], 9);
      expect(here.z).toBeCloseTo(there[1], 9);
    }
  });
});
