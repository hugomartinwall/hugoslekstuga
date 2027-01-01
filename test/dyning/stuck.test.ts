import { describe, expect, it } from "vitest";
import { FABRICS, noLand } from "../../lib/dyning/land/format";
import { createSolid, type Solid } from "../../lib/dyning/land/solid";
import { createStuck, STUCK } from "../../lib/dyning/sim/walk/stuck";
import { createWalker, type Walker } from "../../lib/dyning/sim/walker";
import type { V3 } from "../../lib/dyning/types";

/**
 * He pushes this way and that and goes nowhere: then he is stuck, and only then. Worlds of boxes on
 * level ground, the real legs, and hands as somebody has them who wants out, or only plays about.
 */
const DT = 1 / 120;
type Box = [x0: number, x1: number, y0: number, y1: number, z0: number, z1: number];
type Push = { x?: number; z?: number; run?: boolean; jump?: boolean; down?: boolean };

function yard(boxes: readonly Box[], ground: (x: number, z: number) => number = () => 0): Solid {
  const corners: number[] = [];
  for (const [x0, x1, y0, y1, z0, z1] of boxes) {
    const p = [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]];
    for (const [a, b, c, d] of [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]) for (const k of [a, b, c, a, c, d]) corners.push(...p[k]);
  }
  return createSolid({ ...noLand(), corners: Float32Array.from(corners), fabric: new Uint8Array(corners.length / 9).fill(FABRICS.indexOf("stone")) }, ground);
}

/** When he is found to be stuck, s, or null if he never is; and where he was then. */
function watch(solid: Solid, at: V3, seconds: number, hands: (t: number, w: Walker) => Push, { sea = -999, carry = false } = {}) {
  const w = createWalker({ solid, water: () => sea });
  w.carry = carry;
  w.place(at, 0);
  const s = createStuck();
  for (let n = 0; n < seconds * 120; n++) {
    const h = { x: 0, z: 0, run: false, jump: false, down: false, act: false, ...hands(n * DT, w) };
    w.step(h, DT, []);
    if (s.step(w, h, DT)) return { after: n * DT, p: [...w.p] as V3, back: s.back(w.p), s, w };
  }
  return { after: null, p: [...w.p] as V3, back: s.back(w.p), s, w };
}
/** One key after the other, each for so long: forward, left, back, right; and now and then a jump. */
const keys = (each: number, jumps = true) => (t: number): Push => {
  const way = Math.floor(t / each) % 4;
  return { x: [0, -1, 0, 1][way], z: [1, 0, -1, 0][way], run: true, jump: jumps && t % 1.3 > 1 };
};
/** Four walls round a square, its inside so wide. */
const shaft = (wide: number, high: number, x = 0, z = 0): Box[] => {
  const [a, b] = [wide / 2, wide / 2 + 0.4];
  return [[x - b, x + b, 0, high, z + a, z + b], [x - b, x + b, 0, high, z - b, z - a], [x + a, x + b, 0, high, z - b, z + b], [x - b, x - a, 0, high, z - b, z + b]];
};

describe("he is stuck", () => {
  it("between four walls, when he has pushed at all of them for a while", () => {
    for (const wide of [0.6, 1, 1.5]) {
      const { after, p } = watch(yard(shaft(wide, 7)), [0.02, 0, -0.03], 20, keys(0.7));
      expect(after, `${wide} m`).not.toBeNull();
      expect(after!).toBeGreaterThan(STUCK.after - 0.1);
      expect(after!).toBeLessThan(STUCK.after + 4);
      expect(Math.hypot(p[0], p[2])).toBeLessThan(wide);
    }
  });
  it("also with a stick that goes round, and when he looks elsewhere all the time", () => {
    const well = yard(shaft(0.8, 7));
    expect(watch(well, [0, 0, 0], 20, (t) => ({ x: Math.sin(t * 0.9), z: Math.cos(t * 0.9), jump: t % 2 > 1.7 })).after).toBeLessThan(STUCK.after + 5);
    // Every key a little beside where it was the last time.
    expect(watch(well, [0, 0, 0], 20, (t) => { const a = Math.floor(t / 0.6) * (Math.PI / 2 + 0.15); return { x: Math.sin(a), z: Math.cos(a), jump: t % 2 > 1.7 }; }).after).toBeLessThan(STUCK.after + 5);
  });
  it("also with a stick that goes round and round, once in a second and a half, and with keys that are only tapped", () => {
    for (const wide of [0.6, 0.8, 1]) {
      const well = yard(shaft(wide, 7));
      for (const turn of [1.6, 2, 3, 4]) expect(watch(well, [0, 0, 0], 25, (t) => ({ x: Math.sin(t * turn), z: Math.cos(t * turn), jump: t % 2 > 1.7 })).after ?? Infinity, `${wide} m, ${turn} a second`).toBeLessThan(STUCK.after + 4);
      expect(watch(well, [0, 0, 0], 25, keys(0.5)).after ?? Infinity, `${wide} m`).toBeLessThan(STUCK.after + 1);
    }
  });
  it("in the water too, between the piles of a pier", () => {
    const cage = yard(shaft(0.8, 9).map(([a, b, , , c, d]) => [a, b, -7, 4, c, d] as Box), () => -6);
    for (const turn of [1.6, 3]) expect(watch(cage, [0, -1.2, 0], 25, (t) => ({ x: Math.sin(t * turn), z: Math.cos(t * turn), jump: t % 2 > 1.7 }), { sea: 0 }).after ?? Infinity, `${turn} a second`).toBeLessThan(STUCK.after + 4);
    expect(watch(cage, [0, -1.2, 0], 25, keys(0.5), { sea: 0 }).after ?? Infinity).toBeLessThan(STUCK.after + 2);
  });
  it("in a steep pit he slides back down into, whichever way he runs up", () => {
    const pit = yard([], (x, z) => Math.min(9, Math.max(0, Math.hypot(x, z) - 0.2) * 4));
    expect(watch(pit, [0, 0, 0], 30, keys(1)).after).not.toBeNull();
  });
  it("later, if it has not come to him to jump", () => {
    const { after } = watch(yard(shaft(0.8, 7)), [0, 0, 0], 30, keys(0.7, false));
    expect(after!).toBeGreaterThan(STUCK.slow - 0.1);
    expect(after!).toBeLessThan(STUCK.slow + 2);
  });
  it("and not when he stands there and wants nothing, nor when he only leans on the stick a little", () => {
    const well = yard(shaft(0.8, 7));
    expect(watch(well, [0, 0, 0], 40, () => ({})).after).toBeNull();
    expect(watch(well, [0, 0, 0], 40, (t) => ({ jump: t % 2 > 1.5 })).after).toBeNull();
    expect(watch(well, [0, 0, 0], 40, (t) => { const { x = 0, z = 0 } = keys(0.7)(t); return { x: x * 0.2, z: z * 0.2 }; }).after).toBeNull();
  });
});

describe("he is not stuck", () => {
  const some = (seed: number) => {
    let s = seed;
    return () => ((s = (Math.imul(s, 1664525) + 1013904223) | 0) >>> 0) / 4294967296;
  };
  it("when he pushes at a wall, into a corner, or at the end of a blind alley, for as long as he likes", () => {
    const wall = yard([[-9, 9, 0, 5, 0.5, 1]]);
    expect(watch(wall, [0, 0, 0], 40, (t) => ({ z: 1, run: true, jump: t % 1 > 0.8 })).after).toBeNull();
    const corner = yard([[-9, 9, 0, 5, 0.5, 1], [0.5, 1, 0, 5, -9, 1]]);
    expect(watch(corner, [0, 0, 0], 40, (t) => { const a = (Math.floor(t / 0.8) % 3) * (Math.PI / 4); return { x: Math.sin(a), z: Math.cos(a), jump: t % 2 > 1.5 }; }).after).toBeNull();
    const alley = yard([[-9, 9, 0, 5, 0.5, 1], [0.5, 1, 0, 5, -9, 1], [-1, -0.5, 0, 5, -9, 1]]);
    expect(watch(alley, [0, 0, 0], 40, (t) => { const a = ((Math.floor(t / 0.8) % 5) - 2) * (Math.PI / 4); return { x: Math.sin(a), z: Math.cos(a), jump: t % 2 > 1.5 }; }).after).toBeNull();
  });
  it("when he turns in circles on the spot, hops about, or shakes the stick", () => {
    const open = yard([]);
    for (const turn of [1, 2, 4, 7, 12]) for (const run of [false, true]) expect(watch(open, [0, 0, 0], 20, (t) => ({ x: Math.sin(t * turn), z: Math.cos(t * turn), run, jump: t % 1.5 > 1.3 })).after, `${turn} a second`).toBeNull();
    for (const each of [0.08, 0.15, 0.25, 0.35, 0.5]) expect(watch(open, [0, 0, 0], 20, keys(each)).after, `${each} s a key`).toBeNull();
    for (let seed = 1; seed < 12; seed++) {
      const roll = some(seed);
      let [until, x, z] = [0, 0, 0];
      const { after } = watch(open, [0, 0, 0], 30, (t) => {
        if (t >= until) {
          const a = roll() * 7;
          [until, x, z] = [t + 0.05 + roll() * 0.3, Math.sin(a), Math.cos(a)];
        }
        return { x, z, jump: t % 1.1 > 0.9 };
      });
      expect(after).toBeNull();
    }
  });
  it("where there is nothing he could be stuck at, however quickly he hammers the keys or whirls the stick", () => {
    const [open, deep] = [yard([]), yard([], () => -6)];
    const tapped = (each: number, jumps: boolean) => (t: number): Push => (t % each < each * 0.7 ? { ...keys(each, jumps)(t), run: false } : { jump: jumps && t % 1.3 > 1 });
    for (const jumps of [false, true]) {
      for (const each of [0.08, 0.1, 0.12, 0.15, 0.2, 0.25])
        for (const hands of [(t: number) => ({ ...keys(each, jumps)(t), run: false }), tapped(each, jumps)]) {
          expect(watch(open, [0, 0, 0], 20, hands).after, `on the ground, ${each} s a key`).toBeNull();
          expect(watch(open, [0, 0, 0], 20, hands, { carry: true }).after, `with his board, ${each} s a key`).toBeNull();
          expect(watch(deep, [0, -1.2, 0], 20, hands, { sea: 0 }).after, `in the water, ${each} s a key`).toBeNull();
        }
      for (const turn of [6, 8, 10, 13]) expect(watch(deep, [0, -1.2, 0], 20, (t) => ({ x: Math.sin(t * turn), z: Math.cos(t * turn), jump: jumps && t % 1.5 > 1.3 }), { sea: 0 }).after, `in the water, ${turn} a second`).toBeNull();
    }
  });
  it("on a small roof he keeps to, ducking at its edge", () => {
    const post = yard([[-0.4, 0.4, 0, 6, -0.4, 0.4]]);
    const { after, p } = watch(post, [0, 6, 0], 30, (t) => ({ ...keys(0.7, false)(t), run: false, down: true }));
    expect(p[1]).toBeCloseTo(6, 1);
    expect(after).toBeNull();
  });
  it("while he holds on to something: there are other keys for that", () => {
    const w = { p: [0, 0, 0] as V3, safe: [0, 0, 0] as V3, out: false, pose: { move: "hang" } } as unknown as Walker;
    const s = createStuck();
    for (let n = 0; n < 120 * 30; n++) expect(s.step(w, { x: 0, z: 0, run: false, jump: n % 90 === 0, down: false, act: false, ...keys(0.7)(n * DT) }, DT)).toBe(false);
  });
});

describe("where he is put back", () => {
  it("is where he last stood well, and not where he is stuck", () => {
    // Along a roof, and into the shaft at its end.
    const house = yard([[-8, -0.5, 0, 5, -3, 3], [0.5, 3, 0, 9, -3, 3], [-0.5, 0.5, 0, 9, 0.5, 3], [-0.5, 0.5, 0, 9, -3, -0.5]]);
    const r = watch(house, [-7, 5, 0], 40, (t, w) => (w.p[1] > 4 ? { x: 1 } : keys(0.7)(t)));
    expect(r.after).not.toBeNull();
    expect(r.p[1]).toBeLessThan(1.5);
    expect(r.back![1]).toBeCloseTo(5, 1);
    expect(r.back![0]).toBeLessThan(-1);
    expect(r.back![0]).toBeGreaterThan(-4);
  });
  it("and nowhere, if he has never stood anywhere else", () => {
    const r = watch(yard(shaft(0.8, 7)), [0, 0, 0], 20, keys(0.7));
    expect(r.after).not.toBeNull();
    expect(r.back).toBeNull();
  });
  it("counts from the beginning again once he is somewhere else", () => {
    const well = yard(shaft(0.8, 7, 30));
    const r = watch(well, [30, 0, 0], 20, keys(0.7));
    expect(r.after).not.toBeNull();
    r.w.place([0, 0, 0], 0);
    for (let n = 0; n < 120 * 12; n++) {
      const h = { x: 0, z: 0, run: false, jump: false, down: false, act: false, ...keys(0.3)(n * DT) };
      r.w.step(h, DT, []);
      expect(r.s.step(r.w, h, DT)).toBe(false);
    }
  });
});
