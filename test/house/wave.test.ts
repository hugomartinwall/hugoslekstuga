import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { CALM, ROOM, TABLE_S, TABLE_U, U_CREST, U_TIP, stageAt, waterAt, waveCurve, waveTable } from "@/lib/house/engine/wave-shape";

/*
 * The wave in the sitting room is drawn by a shader that reads a table. The
 * table is made here, so its shape can be held without a graphics card.
 */

const table = waveTable();
const at = (i: number, j: number) => {
  const o = (j * TABLE_U + i) * 4;
  return { x: table[o], y: table[o + 1], arc: table[o + 2], thick: table[o + 3] };
};

describe("the wave's table", () => {
  it("stays in the room, whatever the stage", () => {
    for (let j = 0; j < TABLE_S; j++)
      for (let i = 0; i < TABLE_U; i++) {
        const p = at(i, j);
        expect(p.x).toBeGreaterThan(ROOM.x0 - 1e-4);
        expect(p.x).toBeLessThan(ROOM.x1 + 1e-4);
        expect(p.y).toBeGreaterThan(0.2);
        expect(ROOM.floor + p.y).toBeLessThan(ROOM.ceiling - 0.4);
      }
  });

  it("meets both walls", () => {
    for (let j = 0; j < TABLE_S; j++) {
      expect(at(0, j).x).toBeCloseTo(ROOM.x0, 2);
      expect(at(TABLE_U - 1, j).x).toBeCloseTo(ROOM.x1, 2);
    }
  });

  it("is a calm pool to begin with", () => {
    for (let i = 0; i < TABLE_U; i++) expect(Math.abs(at(i, 0).y - CALM)).toBeLessThan(0.2);
  });

  it("throws its lip over a hollow at three quarters", () => {
    const j = Math.round(((TABLE_S - 1) * 3) / 4);
    const tip = at(Math.round(U_TIP * (TABLE_U - 1)), j);
    const crest = at(Math.round(U_CREST * (TABLE_U - 1)), j);
    expect(tip.x - crest.x).toBeGreaterThan(0.8);
    expect(crest.y - tip.y).toBeGreaterThan(1.4);
    // the inside of the tube is behind the lip, and there is air between
    let back = Infinity;
    for (let i = Math.round(U_TIP * (TABLE_U - 1)); i < TABLE_U; i++) {
      const p = at(i, j);
      if (Math.abs(p.y - 1.3) < 0.25) back = Math.min(back, p.x);
    }
    expect(tip.x - back).toBeGreaterThan(1.5);
  });

  it("measures the way from the tip, both ways", () => {
    for (let j = 0; j < TABLE_S; j += 8)
      for (let i = 1; i < TABLE_U; i++) expect(at(i, j).arc).toBeGreaterThan(at(i - 1, j).arc);
  });

  it("has no jumps between neighbours", () => {
    for (let j = 1; j < TABLE_S; j++)
      for (let i = 0; i < TABLE_U; i++) {
        const a = at(i, j);
        const b = at(i, j - 1);
        expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeLessThan(0.16);
      }
  });
});

describe("what rides it", () => {
  it("gets the same stage as the shader", () => {
    // stageAt is written twice, here and in GLSL: the numbers must match
    const glsl = readFileSync("lib/house/engine/wave.ts", "utf8");
    const js = readFileSync("lib/house/engine/wave-shape.ts", "utf8");
    const line = (text: string, start: string) => {
      const from = text.indexOf(start);
      expect(from, start).toBeGreaterThan(-1);
      return [...text.slice(from + start.length, text.indexOf(";", from)).matchAll(/\d*\.?\d+\.?/g)].map((m) => Number(m[0]));
    };
    expect(line(glsl, "float barrel =")).toEqual(line(js, "const barrel ="));
    expect(line(glsl, "float pool =")).toEqual(line(js, "const pool ="));
  });

  it("is a barrel along the whole room when awake, a pool when not", () => {
    for (let v = 0; v <= 1; v += 0.1)
      for (let t = 0; t < 60; t += 3.7) {
        expect(stageAt(v, t, 1)).toBeGreaterThan(2.6);
        expect(stageAt(v, t, 1)).toBeLessThan(4.1);
        expect(stageAt(v, t, 0)).toBeLessThan(0.8);
        expect(stageAt(v, t, 0)).toBeGreaterThan(0);
      }
  });

  it("stands on the water, inside the room", () => {
    for (let t = 0; t < 40; t += 0.9)
      for (let u = 0.02; u < 1; u += 0.07) {
        const p = waterAt(u, 0.4, t, 1);
        expect(p.y).toBeGreaterThan(ROOM.floor + 0.2);
        expect(p.y).toBeLessThan(ROOM.ceiling - 0.3);
        expect(Number.isFinite(p.slope)).toBe(true);
      }
  });

  it("passes through the points it was drawn from", () => {
    expect(waveCurve(U_TIP, 3)[0]).toBeCloseTo(2.09, 5);
    expect(waveCurve(U_TIP, 3)[1]).toBeCloseTo(0.9, 5);
  });
});
