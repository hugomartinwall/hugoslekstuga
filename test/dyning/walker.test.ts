/**
 * Hugo on foot (sim/walker.ts), what he stands on (land/solid.ts) and the
 * robot that runs the routes (bots/runner.ts): every move, every number of
 * content/legs.ts that a route is built by, and a short run of the search
 * that tries to get him stuck, through or shaken.
 */
import { describe, expect, it } from "vitest";
import { runRoute } from "@/lib/dyning/bots/runner";
import { GAPS, LEGS } from "@/lib/dyning/content/legs";
import { FABRICS, FACE, noLand, type Fabric, type Hint, type Line, type LineKind, type Route } from "@/lib/dyning/land/format";
import { createSolid, makeTouch, solidWork, type Solid } from "@/lib/dyning/land/solid";
import { createWalker, type WalkHands, type Walker } from "@/lib/dyning/sim/walker";
import type { Move, RideEvent, V3 } from "@/lib/dyning/types";

const DT = 1 / 120;
const DRY = -50;

/** A yard to try him in: boxes, slopes, lines. */
class Yard {
  private c: number[] = [];
  private f: number[] = [];
  private lines: Line[] = [];
  private hexa(p: number[][], fabric: Fabric, hold: number): this {
    for (const [a, b, c, d] of [
      [0, 1, 2, 3],
      [7, 6, 5, 4],
      [0, 4, 5, 1],
      [1, 5, 6, 2],
      [2, 6, 7, 3],
      [3, 7, 4, 0],
    ])
      for (const t of [
        [a, b, c],
        [a, c, d],
      ]) {
        for (const k of t) this.c.push(...p[k]);
        this.f.push(FABRICS.indexOf(fabric) + hold);
      }
    return this;
  }
  box(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, fabric: Fabric = "stone", hold = 0, yaw = 0): this {
    const [cx, cz, c, s] = [(x0 + x1) / 2, (z0 + z1) / 2, Math.cos(yaw), Math.sin(yaw)];
    const r = (x: number, y: number, z: number): number[] => [cx + (x - cx) * c + (z - cz) * s, y, cz - (x - cx) * s + (z - cz) * c];
    return this.hexa([r(x0, y0, z0), r(x1, y0, z0), r(x1, y0, z1), r(x0, y0, z1), r(x0, y1, z0), r(x1, y1, z0), r(x1, y1, z1), r(x0, y1, z1)], fabric, hold);
  }
  /** Rises towards +z. */
  ramp(x0: number, x1: number, z0: number, z1: number, y0: number, y1: number, t = 0.3): this {
    return this.hexa([[x0, y0 - t, z0], [x1, y0 - t, z0], [x1, y1 - t, z1], [x0, y1 - t, z1], [x0, y0, z0], [x1, y0, z0], [x1, y1, z1], [x0, y1, z1]], "stone", 0);
  }
  line(k: LineKind, a: V3, b: V3, yaw?: number): this {
    this.lines.push({ k, a, b, ...(yaw === undefined ? {} : { yaw }) });
    return this;
  }
  get faces(): number {
    return this.f.length;
  }
  land() {
    return { ...noLand(), corners: Float32Array.from(this.c), fabric: Uint8Array.from(this.f), lines: this.lines };
  }
  solid(ground: (x: number, z: number) => number = () => 0): Solid {
    return createSolid(this.land(), ground);
  }
}

type Track = { w: Walker; p: V3; moves: Move[]; events: (RideEvent & { t: number })[]; top: number; low: number; fast: number };
/** Lets him go for so long, and remembers what he did. */
function run(solid: Solid, at: V3, seconds: number, hands: (t: number, w: Walker) => Partial<WalkHands>, o: { yaw?: number; v?: V3; sea?: number; carry?: boolean; each?: (w: Walker, t: number) => void; until?: (w: Walker) => boolean } = {}): Track {
  const w = createWalker({ solid, water: () => o.sea ?? DRY });
  w.place(at, o.yaw ?? 0, o.v);
  if (o.carry) w.carry = true;
  const r: Track = { w, p: [...at] as V3, moves: [w.pose.move], events: [], top: at[1], low: at[1], fast: 0 };
  for (let n = 0; n < seconds * 120; n++) {
    const out: RideEvent[] = [];
    w.step({ x: 0, z: 0, run: false, jump: false, down: false, act: false, ...hands(n * DT, w) }, DT, out);
    for (const e of out) r.events.push({ ...e, t: n * DT });
    if (w.pose.move !== r.moves[r.moves.length - 1]) r.moves.push(w.pose.move);
    r.top = Math.max(r.top, w.p[1]);
    r.low = Math.min(r.low, w.p[1]);
    r.fast = Math.max(r.fast, Math.hypot(w.v[0], w.v[2]));
    r.p = [...w.p] as V3;
    o.each?.(w, n * DT);
    if (o.until?.(w)) break;
  }
  return r;
}
const heard = (r: Track, k: RideEvent["k"]) => r.events.filter((e) => e.k === k);
const ahead = { z: 1 };
const running = { z: 1, run: true };

const some = (seed: number) => {
  let s = seed >>> 0 || 1;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
};
/** Time on the processor, not on the wall: other programs may be busy here. */
const spent = (work: () => void): number => {
  const p = process as unknown as { threadCpuUsage?: () => { user: number; system: number } };
  const now = (): number => (p.threadCpuUsage ? (p.threadCpuUsage().user + p.threadCpuUsage().system) / 1000 : performance.now());
  const from = now();
  work();
  return now() - from;
};

describe("what is hard (land/solid.ts)", () => {
  const yard = new Yard()
    .box(-2, 2, 0, 3, 4, 5, "plaster")
    .box(-2, 2, 0, 3, 2, 2.1, "cloth", FACE.through)
    .box(5, 5.1, 0, 3, 3, 3.1, "metal")
    .box(5, 8, 0, 3, 6, 7, "wood", FACE.holds);
  const solid = yard.solid((x, z) => (z > 20 ? (z - 20) * 0.5 : 0));
  const t = makeTouch();

  it("a ray meets the first thing there is, with the side it shows", () => {
    expect(solid.ray([0, 1, 0], [0, 0, 1], 50, t)).toBe(true);
    expect(t.d).toBeCloseTo(4, 5);
    expect(t.n[2]).toBeCloseTo(-1, 5);
    expect(t.fabric).toBe("plaster");
    expect(solid.ray([0, 1, 0], [0, 0, 1], 3.9, t)).toBe(false);
    // From inside, the same wall shows its other side.
    expect(solid.ray([0, 1, 4.5], [0, 0, 1], 5, t)).toBe(true);
    expect(t.n[2]).toBeCloseTo(-1, 5);
    // Over everything, and down on to the ground, and into a hill.
    expect(solid.ray([0, 9, 0], [0, -1, 0], 50, t)).toBe(true);
    expect(t.d).toBeCloseTo(9, 2);
    expect(solid.ray([20, 1, 0], [0, 0, 1], 60, t)).toBe(true);
    expect(t.d).toBeCloseTo(22, 1);
  });
  it("the camera looks through a post, he does not", () => {
    expect(solid.ray([5.05, 1, 0], [0, 0, 1], 20, t)).toBe(true);
    expect(t.d).toBeCloseTo(3, 3);
    expect(solid.ray([5.05, 1, 0], [0, 0, 1], 20, t, true)).toBe(true);
    expect(t.d).toBeCloseTo(6, 3);
    expect(t.hold & FACE.holds).toBeTruthy();
  });
  it("finds the floor, and cracks between boards are none", () => {
    const boards = new Yard();
    for (let k = 0; k < 20; k++) boards.box(-1, 1, 1.95, 2, k * 0.15, k * 0.15 + 0.12, "wood");
    const deck = boards.solid();
    for (let z = 0.02; z < 2.9; z += 0.013) {
      expect(deck.floor(0, 2.5, z, 4, t)).toBe(true);
      expect(t.p[1]).toBeCloseTo(2, 4);
      expect(t.fabric).toBe("wood");
    }
    expect(deck.floor(0, 1.5, 1, 4, t)).toBe(true);
    expect(t.p[1]).toBe(0);
    expect(deck.floor(0, 2.5, 1, 0.2, t)).toBe(false);
  });
  it("knows the trees, and may be told of others", () => {
    const s = new Yard().solid();
    s.trunks(Float32Array.of(0, 0, 5, 0.3, 4, 3, 0, 5, -0.2, 8));
    expect(s.ray([0, 1, 0], [0, 0, 1], 20, t)).toBe(true);
    expect(t.d).toBeCloseTo(4.7, 4);
    expect(s.ray([3, 6, 0], [0, 0, 1], 20, t)).toBe(true);
    expect(t.hold & FACE.holds).toBeTruthy();
    s.trunks(new Float32Array(0));
    expect(s.ray([0, 1, 0], [0, 0, 1], 20, t)).toBe(false);
  });
  it("is built in pieces, quickly, and an island's worth of it is no slower to ask", () => {
    const y = new Yard();
    const r = some(4);
    while (y.faces < 80000) {
      const [x, z, w, l] = [r() * 600, r() * 600, 0.2 + r() * 6, 0.2 + r() * 6];
      y.box(x, x + w, r() * 20, 20 + r() * 3, z, z + l, "stone", 0, r() * 3);
    }
    const land = y.land();
    let breaths = 0;
    let big: Solid | null = null;
    const ms = spent(() => {
      const work = solidWork(land, () => 0);
      for (;;) {
        const step = work.next();
        if (step.done) {
          big = step.value;
          break;
        }
        breaths++;
      }
    });
    expect(breaths).toBeGreaterThan(40);
    // 130 ms where it was written.
    expect(ms).toBeLessThan(500);
    let hits = 0;
    const us = (spent(() => {
      for (let k = 0; k < 20000; k++) if (big!.ray([r() * 600, 1 + r() * 20, r() * 600], [0.6, 0, 0.8], 12, t)) hits++;
    }) * 1000) / 20000;
    expect(hits).toBeGreaterThan(1000);
    expect(us).toBeLessThan(40);
  });
});

describe("on his feet", () => {
  const flat = new Yard().solid();

  it("jogs, runs and gets into a sprint, and stops within a step or two", () => {
    expect(run(flat, [0, 0, 0], 2, () => ahead).fast).toBeCloseTo(LEGS.jog, 1);
    const r = run(flat, [0, 0, 0], 6, () => running);
    expect(r.fast).toBeCloseTo(LEGS.sprint, 1);
    expect(run(flat, [0, 0, 0], 1.2, () => running).fast).toBeLessThan(LEGS.sprint - 0.8);
    expect(run(flat, [0, 0, 0], 2, () => ({ z: 0.4 })).fast).toBeLessThan(LEGS.walk + 0.4);
    const stop = run(flat, [0, 0, 0], 3, (t) => (t < 2 ? running : {}));
    expect(stop.w.still).toBe(true);
    expect(run(flat, [0, 0, 0], 3, () => running, { carry: true }).fast).toBeLessThan(LEGS.sprint * LEGS.carrying + 0.05);
  });
  it("puts a foot down where the animator does: two to a stride, left and right in turn", () => {
    const r = run(flat, [0, 0, 0], 3, () => ahead);
    const steps = heard(r, "step") as unknown as { foot: number; t: number }[];
    expect(steps.length).toBeGreaterThan(8);
    for (let k = 1; k < steps.length; k++) expect(steps[k].foot).toBe(-steps[k - 1].foot);
  });
  it("jumps as high as it says, for a tap and for a jump that is held, and in between for a thumb", () => {
    const high = (hold: number) => run(flat, [0, 0, 0], 1.5, (t) => ({ jump: t < hold }));
    const tap = high(0.001);
    const held = high(0.6);
    expect(tap.top).toBeCloseTo((LEGS.jumpTap * LEGS.jumpTap) / (2 * LEGS.gravity), 1);
    expect(held.top).toBeCloseTo((LEGS.jumpHeld * LEGS.jumpHeld) / (2 * LEGS.gravity), 1);
    // The shortest press anybody manages, and one that is meant.
    expect(high(0.07).top).toBeLessThan(1.22);
    expect(high(0.15).top).toBeGreaterThan(1.3);
    expect(high(0.15).top).toBeLessThan(1.45);
    for (const r of [tap, held]) {
      expect(heard(r, "leap")).toHaveLength(1);
      expect(heard(r, "touch-down")).toHaveLength(1);
    }
  });
  it("takes steps of 0.45 m without noticing, up and down, and no seam or crack catches him", () => {
    const y = new Yard().box(-2, 2, -1, LEGS.step - 0.01, 6, 9);
    for (let k = 0; k < 100; k++) y.box(-2, 2, LEGS.step - 0.06 + (k % 3) * 0.004, LEGS.step - 0.01 + (k % 3) * 0.004, 9 + k * 0.16, 9 + k * 0.16 + 0.14, "wood");
    let slowest = 9;
    let jolt = 0;
    let was = 0;
    const r = run(y.solid(), [0, 0, -4], 4, () => running, {
      each: (w) => {
        if (w.p[2] > 10) slowest = Math.min(slowest, w.v[2]);
        if (w.p[2] > 10) {
          jolt = Math.max(jolt, Math.abs(w.p[1] - was));
        }
        was = w.p[1];
      },
    });
    expect(r.w.p[2]).toBeGreaterThan(17);
    expect(r.moves).toEqual(["ground"]);
    expect(slowest).toBeGreaterThan(5.7);
    expect(jolt).toBeLessThan(0.002);
  });
  it("runs up a stair as fast as it can be run, and slides on what is too steep to stand on", () => {
    const y = new Yard();
    for (let k = 0; k < 20; k++) y.box(-1, 1, -0.5, 0.17 * (k + 1), 3 + 0.3 * k, 3.3 + 0.3 * k);
    y.box(-1, 1, 0, 3.4, 9, 12);
    const r = run(y.solid(), [0, 0, 0], 2.05, () => running);
    expect(r.w.p[1]).toBeCloseTo(3.4, 1);
    expect(r.moves).toEqual(["ground"]);
    const roof = new Yard().ramp(-3, 3, 0, 3, 0, 3 * (LEGS.steep + 0.35)).solid();
    const down = run(roof, [0, 2.8 * 1.4, 2.8], 1.6, () => ({}));
    expect(down.w.p[1]).toBeLessThan(0.3);
    const lies = new Yard().ramp(-3, 3, 0, 3, 0, 3 * (LEGS.steep - 0.15)).solid();
    expect(run(lies, [0, 2 * 0.9, 2], 1.6, () => ({})).w.p[1]).toBeCloseTo(1.8, 1);
  });
  it("goes under a bar in a slide, and stays low as long as he must", () => {
    const y = new Yard().box(-3, 3, 1.15, 3, 8, 11).solid();
    const r = run(y, [0, 0, 0], 3, (_, w) => ({ ...running, down: w.p[2] > 6.6 && w.p[2] < 8 }));
    expect(r.moves).toContain("slide");
    expect(r.w.p[2]).toBeGreaterThan(12);
    expect(heard(r, "slide")).toHaveLength(1);
  });
  it("on a bed under a low roof he stands, and can go: there is no room there to bounce in", () => {
    // The one at home: 1.25 m from the mattress to the roof over it, a wall behind it.
    const bed = new Yard().box(-1, 1, 0.3, 0.5, 2, 3.2, "cloth", FACE.bounce).box(-3, 3, 1.75, 2, 2.1, 4, "wood").box(-3, 3, 0, 2, 3.3, 3.5, "wood").solid();
    let on = 0;
    for (let n = 0; n < 60; n++) {
      const roll = some(n + 1);
      const at = 0.05 + roll() * 0.4;
      const side = (roll() - 0.5) * 0.8;
      const r = run(bed, [(roll() - 0.5) * 1.2, 0, 0.6 + roll() * 0.9], 5, (t) => (t < at + 0.55 ? { z: 1, x: side, run: n % 2 === 0, jump: t > at && t < at + 0.12 } : t < 3 ? {} : { z: -1 }));
      if (!r.moves.includes("air")) continue;
      const late = heard(r, "bounce").filter((e) => e.t > 2);
      on++;
      expect(late.length, `hop ${n}, bounces in three seconds`).toBeLessThan(6);
      expect(r.p[2], `hop ${n}, after two seconds of pushing away from it`).toBeLessThan(1.5);
    }
    expect(on).toBeGreaterThan(20);
  });
  it("and at the head of it, closer to the board than he could have walked: away from it he may go, through it he may not", () => {
    // The same bed seen from its side, and the board at its head: no higher than a step, and no room on top of it.
    const bed = new Yard().box(-1, 1, 0.3, 0.5, 2, 3.2, "cloth", FACE.bounce).box(1, 1.18, 0, 0.92, 2, 3.2, "wood").box(-3, 3, 1.75, 2, 2.1, 4, "wood").box(-3, 3, 0, 2, 3.3, 3.5, "wood").solid();
    let close = 0;
    for (let n = 0; n < 40; n++) {
      const roll = some(n + 1);
      const at = 0.02 + roll() * 0.2;
      const x = 0.6 + roll() * 0.38;
      const hop = { z: 1, x: (roll() - 0.5) * 0.4 };
      const on = (t: number): Partial<WalkHands> => (t < at + 0.6 ? { ...hop, jump: t > at && t < at + 0.12 } : {});
      const lies = run(bed, [x, 0, 1.55], 1.5, on);
      if (lies.p[1] < 0.45 || lies.p[0] > 1 || lies.p[0] < 0.8) continue;
      close++;
      for (const [name, way] of [["back the way he came", { z: -1 }], ["along the bed", { x: -1 }], ["both", { x: -0.7, z: -0.7 }]] as const) {
        const r = run(bed, [x, 0, 1.55], 3, (t) => (t < 1.5 ? on(t) : way));
        expect(Math.hypot(r.p[0] - lies.p[0], r.p[2] - lies.p[2]), `hop ${n}, ${name}`).toBeGreaterThan(0.5);
      }
      expect(run(bed, [x, 0, 1.55], 3.5, (t) => (t < 1.5 ? on(t) : { x: 1 })).p[0], `hop ${n}, at the board`).toBeLessThan(1);
    }
    expect(close).toBeGreaterThan(5);
    // And where there is one on two sides of him he does not get into the corner by pushing at both.
    let both = 0;
    for (let n = 0; n < 40; n++) {
      const roll = some(n + 1);
      const deep = 2.5 + roll() * 0.3;
      const box = new Yard().box(-1, 1, 0.3, 0.5, 2, deep, "cloth").box(1, 1.18, 0, 0.92, 2, deep + 0.18, "wood").box(-1, 1, 0, 0.92, deep, deep + 0.18, "wood").box(-3, 3, 1.75, 2, 2.1, 5, "wood").solid();
      const x = 0.75 + roll() * 0.2;
      const on = (t: number): Partial<WalkHands> => (t < 0.6 ? { z: 1, jump: t > 0.05 && t < 0.15 } : {});
      const lies = run(box, [x, 0, 1.55], 1.5, on);
      if (lies.p[1] > 0.6 || lies.p[1] < 0.45 || 1 - lies.p[0] > 0.19 || deep - lies.p[2] > 0.19) continue;
      both++;
      const into = run(box, [x, 0, 1.55], 6, (t) => (t < 1.5 ? on(t) : { x: 0.7 + 0.2 * Math.sin(t * 5), z: 0.7 - 0.2 * Math.sin(t * 5) }));
      expect(Math.max(into.p[0] - 1, into.p[2] - deep), `corner ${n}`).toBeLessThan(0);
      const back = run(box, [x, 0, 1.55], 3.5, (t) => (t < 1.5 ? on(t) : { x: -0.7, z: -0.7 }));
      expect(Math.hypot(back.p[0] - lies.p[0], back.p[2] - lies.p[2]), `corner ${n}, and back`).toBeGreaterThan(0.5);
    }
    expect(both).toBeGreaterThan(5);
  });
  it("up and down on one spot is no row of moves, from one awning to the next is", () => {
    const sheet = new Yard().box(-2, 2, 0.6, 0.7, 1, 4, "cloth", FACE.bounce).box(-2, 2, 0.6, 0.7, 7, 10, "cloth", FACE.bounce).solid();
    const on = { v: [0, -4, 0] as V3 };
    const still = run(sheet, [0, 2, 2.5], 30, () => ({}), on);
    expect(heard(still, "bounce").length).toBeGreaterThan(15);
    expect(heard(still, "flow")).toEqual([]);
    const over = run(sheet, [0, 2, 2.5], 4, () => running, on);
    expect(heard(over, "bounce").length).toBeGreaterThan(1);
    expect(heard(over, "flow").length).toBeGreaterThan(0);
  });
  it("gets down from a box again that he sits on under an awning", () => {
    // A stall on the square: a table, a box of oranges on it, and the cloth no higher over that than he is on his knees.
    const stall = new Yard().box(-1.2, 1.2, 0, 0.86, -0.5, 0.5).box(-0.3, 0.3, 0.86, 1.18, -0.3, 0.1).box(-1.3, 1.3, 2.28, 2.36, -0.8, 0.8).solid();
    for (let way = 0; way < 8; way++) {
      const [x, z] = [Math.sin((way / 8) * 2 * Math.PI), Math.cos((way / 8) * 2 * Math.PI)];
      const r = run(stall, [0, 1.18, -0.1], 2.5, (t) => (t < 0.3 ? {} : { x, z, run: true }));
      expect(r.w.p[1], `way ${way}`).toBeCloseTo(0, 2);
    }
  });
  it("and from a bunk of any height, whichever way he leaves it", () => {
    // As high as he may come down in one step is more than he can step up: the rim behind him is no ceiling either.
    for (let high = 0.3; high < 0.9; high += 0.01) {
      const bunk = new Yard().box(-1, 1, high - 0.2, high, 2, 3.2, "cloth").box(-3, 3, high + 1.25, high + 1.5, 2.1, 4, "wood").box(-3, 3, 0, high + 1.25, 3.3, 3.5, "wood").solid();
      for (let way = -3; way <= 3; way++) {
        const r = run(bunk, [way * 0.15, high, 2.9], 3.5, () => ({ x: Math.sin(way * 0.4), z: -Math.cos(way * 0.4) }));
        expect(r.w.p[2], `${high.toFixed(2)} m, way ${way}`).toBeLessThan(1.5);
      }
    }
  });
});

describe("who climbs a ladder and pushes on", () => {
  const up = (y: Yard, at: V3, seconds = 9): Track => run(y.solid(), at, seconds, (_, w) => (w.pose.move === "ground" && w.p[1] > 1.5 ? {} : ahead));
  it("is up where it leads to, also where it ends under the rim: his hands reach that far from the last rung", () => {
    for (const over of [0, 0.3, 0.6, 0.75]) expect(up(new Yard().box(-3, 3, 0, 5 + over, 5, 12).line("ladder", [0, 0, 4.9], [0, 5, 4.9], 0), [0, 0, 3]).w.p[1], `${over} m`).toBeCloseTo(5 + over, 1);
  });
  it("does not get off it behind it, on to the foot that it stands on", () => {
    // As at the harbour light: a step round the tower, and the ladder an arm's length from the wall.
    const light = new Yard().box(-1.4, 1.4, 0, 0.42, 4.4, 8).box(-1, 1, 0, 5, 5.45, 8).line("ladder", [0, 0.42, 4.9], [0, 5, 4.9], 0);
    for (const x of [-0.25, 0, 0.25]) expect(up(light, [x, 0, 3]).w.p[1], `${x}`).toBeCloseTo(5, 1);
  });
  it("nor half way, on to a ledge that the ladder goes past", () => {
    // As at the stern of the wreck: the hull goes in under the deck, and there is the rudder.
    const stern = new Yard().box(-1, 1, 0, 2, 5.35, 8).box(-2, 2, 4.8, 5, 5.1, 9).line("ladder", [0, 0, 4.9], [0, 5, 4.9], 0);
    expect(up(stern, [0, 0, 3]).w.p[1]).toBeCloseTo(5, 1);
    // One that he can all but step on to is another thing.
    expect(up(new Yard().box(-1, 1, 0, 2, 5.05, 8).box(-2, 2, 4.8, 5, 6.5, 9).line("ladder", [0, 0, 4.9], [0, 5, 4.9], 0), [0, 0, 3], 4).w.p[1]).toBeCloseTo(2, 1);
  });
  it("nor over the side: the top of a wall beside it is no place to get off at, as long as it goes on", () => {
    // As at the stern of the wreck, where her rail comes round close by the ladder to the boat deck, and the sea is behind it.
    for (const way of [-1, 1]) {
      const stern = new Yard().box(-3, 3, -1, 0, 0, 5.4).box(-0.36, 0.36, 0, 2.4, 5.06, 5.12).box(way * 0.5 - 0.7, way * 0.5 + 0.7, 0, 1, 5.35, 5.45, "metal", 0, way * 0.8).box(-3, 3, 2.3, 2.45, 5, 9).line("ladder", [0, 0, 4.9], [0, 2.45, 4.9], 0);
      for (const x of [-0.3, 0, 0.3]) expect(up(stern, [x, 0, 3], 5).w.p[1], `${way} ${x}`).toBeCloseTo(2.45, 1);
    }
  });
  it("and is not held at its foot by a rail beside it: that is no roof", () => {
    // As at the nest in the forest: his hip against the rail, and the rail's upper edge at his elbow.
    for (const x of [0.13, 0.17, -0.23, -0.27]) expect(up(new Yard().box(-3, 3, -1, 0, 0, 5).box(x, x + 0.1, 0, 1, 3.4, 5).box(-3, 3, 3.9, 4.1, 5, 9).line("ladder", [0, 0, 4.9], [0, 4.1, 4.9], 0), [0, 0, 3], 7).w.p[1], `${x}`).toBeCloseTo(4.1, 1);
    // A roof is one.
    expect(up(new Yard().box(-3, 3, -1, 0, 0, 5).box(-3, 3, 2.9, 3.1, 0, 9).line("ladder", [0, 0, 4.9], [0, 4.1, 4.9], 0), [0, 0, 3], 7).w.p[1]).toBeLessThan(1.2);
  });
  it("and down it the same way: at its foot he is off it, a step over the ground or up to his chest in the water", () => {
    /** Over the edge of a roof and down its ladder, pushing on all the while. */
    const down = (foot: number, ground: number, sea = DRY, k: LineKind = "ladder"): Track => run(new Yard().box(-3, 3, 3.8, 4, 5, 9).line(k, [0, foot, 4.9], [0, 4, 4.9], 0).solid(() => ground), [0, 4, 5.4], 9, () => ({ x: 0, z: -1 }), { sea });
    for (const over of [0, 0.1, 0.16, 0.3, 0.45]) {
      const r = down(over, 0);
      expect(r.moves, `${over} m`).toContain("climb");
      expect([r.w.pose.move, r.w.p[2] < 3], `${over} m`).toEqual(["ground", true]);
    }
    // As at the back door of a house in the floating village, and at the steps of every pier: also when the sea is low, or the ladder short.
    for (const [foot, sea] of [[-1.2, 0], [-1.2, 0.4], [-1.2, -0.35], [-0.9, 0], [-1.6, 0]]) {
      const r = down(foot, -3, sea);
      expect(r.moves, `${foot} ${sea}`).toContain("climb");
      expect([r.w.pose.move, r.w.p[2] < 3], `${foot} ${sea}`).toEqual(["swim", true]);
    }
    // Where it ends high over everything he holds on, until he lets go himself.
    const r = down(2, 0);
    expect([r.w.pose.move, r.w.p[1] > 1.8]).toEqual(["climb", true]);
  });
});

describe("the gaps a route is built by", () => {
  /** Two roofs so far apart. He jumps `early` metres before the edge. */
  const over = (gap: number, hands: Partial<WalkHands>, early: number, back = 14, drop = 0): boolean => {
    const y = new Yard().box(-2, 2, 0, 6, -30, 0).box(-2, 2, 0, 6 - drop, gap, gap + 20).solid();
    const r = run(y, [0, 6, -back], back / 3 + 2.5, (_, w) => ({ ...hands, jump: w.p[2] > -early && (w.pose.move !== "ground" || w.p[2] < 0.3) }), { until: (w) => w.p[2] > gap + 2 || w.p[1] < 1 });
    return r.w.p[2] > gap && r.low > 6 - drop - 2.4;
  };
  it("easy: with a jog, ten times out of ten", () => {
    for (let k = 0; k < 10; k++) expect(over(GAPS.easy, ahead, 0.02 + k * 0.05, 6 + k * 0.37), `jumping ${(0.02 + k * 0.05).toFixed(2)} m before the edge`).toBe(true);
  });
  it("good: in a run, not with a jog on his feet", () => {
    for (let k = 0; k < 6; k++) expect(over(GAPS.good, running, 0.05 + k * 0.08, 7), `run ${k}`).toBe(true);
    const jog = run(new Yard().box(-2, 2, 0, 6, -30, 0).box(-2, 2, 0, 6, GAPS.good, 20).solid(), [0, 6, -5], 1.9, (_, w) => ({ ...ahead, jump: w.p[2] > -0.1 && w.p[2] < 4 }));
    expect(jog.moves.slice(0, 3)).not.toEqual(["ground", "air", "ground"]);
  });
  it("hard: only in a sprint", () => {
    expect(over(GAPS.hard, running, 0.15, 26)).toBe(true);
    expect(over(GAPS.hard, ahead, 0.05, 26)).toBe(false);
  });
  it("and further for each metre down", () => {
    expect(over(GAPS.easy + 0.8 * 2, ahead, 0.1, 6, 2)).toBe(true);
    expect(over(GAPS.good + 0.8 * 2, running, 0.15, 8, 2)).toBe(true);
  });
});

describe("with his hands", () => {
  const block = (h: number, deep = 40) => new Yard().box(-3, 3, -1, h, 5, 5 + deep).solid();
  it("vaults what is low and thin, without losing his speed", () => {
    for (const h of [0.6, 0.9, 1.25]) {
      const r = run(block(h, 0.4), [0, 0, 0], 1.9, () => running);
      expect(r.moves, `${h} m`).toContain("vault");
      expect(r.w.p[2]).toBeGreaterThan(7);
      expect(heard(r, "hand").length).toBeGreaterThanOrEqual(1);
    }
  });
  it("gets up on 2.6 m from standing and 3.5 m in a run, and not on what is higher", () => {
    const stand = run(block(LEGS.reach - 0.02), [0, 0, 4.5], 2.4, (t) => ({ z: 1, jump: t > 0.05 && t < 0.35 }));
    expect(stand.w.p[1]).toBeCloseTo(LEGS.reach - 0.02, 1);
    const fast = run(block(LEGS.reachRunning - 0.05), [0, 0, 0], 3.2, (_, w) => ({ ...running, jump: w.p[2] > 4 && w.p[1] < 0.1 && w.pose.move === "ground" }));
    expect(fast.w.p[1]).toBeCloseTo(LEGS.reachRunning - 0.05, 1);
    const no = run(block(4.4), [0, 0, 0], 3.2, (t) => ({ ...running, jump: Math.sin(t * 9) > 0 }));
    expect(no.w.p[1]).toBeLessThan(2);
  });
  it("does not pull himself up through a roof: the one that lies on the wall, nor one he stands under", () => {
    // As the board shop is built: a wall of 3.2 m with a sill on top, and the roof comes down over it a hand's breadth higher.
    const house = new Yard().box(-3, 3, -1, 3.2, 5, 5.9).ramp(-3, 3, 2, 6.6, 5.05, 2.75, 0.15).solid();
    // And a wall of 3.2 m with a floor let into it at 2.7 m, which he runs at from below.
    const under = new Yard().box(-3, 3, -1, 3.2, 5, 5.9).box(-3, 3, 2.5, 2.7, -4, 5).solid();
    for (const [name, y] of [["house", house], ["under", under]] as const)
      for (const jump of [() => false, (_: number, w: Walker) => w.p[2] > 4 && w.p[1] < 0.1, (t: number) => Math.sin(t * 9) > 0]) {
        const r = run(y, [0, 0, 0], 4, (t, w) => ({ ...running, jump: jump(t, w) }));
        // He may hang from it, and kick off from the wall: up to where his head is under the roof.
        expect(r.top, name).toBeLessThan(2.7);
        expect(r.w.p[2], name).toBeLessThan(5);
      }
    // With nothing over it he gets up there.
    const free = run(new Yard().box(-3, 3, -1, 3.2, 5, 5.9).solid(), [0, 0, 0], 1.9, () => running);
    expect(free.top).toBeGreaterThan(3.1);
  });
  it("hangs from an edge, shimmies along it, and drops when he lets go", () => {
    const y = new Yard().box(-3, 3, 2.2, 2.5, 1, 1.1).box(-3, 3, 0, 9, 1.1, 2).solid();
    const r = run(y, [0, 0, 0.6], 3.4, (t) => ({ z: t < 0.8 ? 1 : 0, jump: t > 0.1 && t < 0.3, x: t > 1 && t < 2.5 ? 1 : 0, down: t > 2.8 }));
    expect(r.moves).toContain("hang");
    expect(r.w.p[0]).toBeGreaterThan(1.2);
    expect(r.w.p[0]).toBeLessThan(LEGS.shimmy * 1.6 + 0.2);
    expect(r.w.p[1]).toBeCloseTo(0, 3);
  });
  it("runs along a wall for a while, and leaves it with a leap", () => {
    const y = new Yard().box(1, 2, 0, 9, 0, 30).solid();
    let on = 0;
    const r = run(y, [0.3, 0, -9], 3.2, (_, w) => ({ z: 0.9, x: w.p[2] > -1 ? 0.35 : 0, run: true, jump: w.p[2] > -0.6 && w.p[2] < 0.8 }), { each: (w) => (on += w.pose.move === "wallrun" ? DT : 0) });
    expect(r.moves).toContain("wallrun");
    expect(on).toBeGreaterThan(0.5);
    expect(on).toBeLessThanOrEqual(LEGS.wallTime + 0.02);
    const slow = run(y, [0.3, 0, -3], 3, (_, w) => ({ z: 0.35, x: 0.1, jump: w.p[2] > -0.6 && w.p[2] < 0.8 }));
    expect(slow.moves).not.toContain("wallrun");
  });
  it("does none of it with the board under his arm", () => {
    const r = run(block(2.2), [0, 0, 0], 3, (t) => ({ ...running, jump: Math.sin(t * 9) > 0 }), { carry: true });
    for (const m of ["mantle", "wallup", "hang", "climb", "wallrun"] as Move[]) expect(r.moves).not.toContain(m);
    expect(r.w.p[2]).toBeLessThan(5);
  });
});

describe("falling, and water", () => {
  const off = (h: number, go: Partial<WalkHands> = ahead) => run(new Yard().box(-3, 3, 0, h, -9, 0).solid(), [0, h, -1.6], 4.5, () => go);
  it("rolls out of four metres, lies there after nine, wakes up elsewhere after sixteen", () => {
    const low = off(3);
    expect(low.moves).not.toContain("tumble");
    expect(low.moves).not.toContain("roll");
    const roll = off(6);
    expect(roll.moves).toContain("roll");
    expect((heard(roll, "touch-down") as unknown as { rolled: boolean }[]).some((e) => e.rolled)).toBe(true);
    const hurt = off(LEGS.hurt + 1);
    expect(hurt.moves).toContain("tumble");
    expect(heard(hurt, "tumble")).toHaveLength(1);
    expect(hurt.w.out).toBe(false);
    expect(hurt.w.pose.move).toBe("ground");
    const far = off(LEGS.far + 1);
    expect(far.w.out).toBe(true);
    expect((heard(far, "tumble")[0] as unknown as { hard: number }).hard).toBeGreaterThan(22);
    far.w.place([0, 20, -4], 0);
    expect(far.w.out).toBe(false);
  });
  it("goes head over heels when something knocks his legs away: at once, or when he comes down", () => {
    const flat = new Yard().solid();
    const w = createWalker({ solid: flat, water: () => -50 });
    const goes = (seconds: number): { moves: string[]; told: RideEvent[] } => {
      const moves: string[] = [];
      const told: RideEvent[] = [];
      for (let n = 0; n < seconds * 120; n++) {
        w.step({ x: 0, z: 1, run: true, jump: false, down: false, act: false }, 1 / 120, told);
        if (moves[moves.length - 1] !== w.pose.move) moves.push(w.pose.move);
      }
      return { moves, told };
    };
    w.place([0, 0, 0], 0, [0, 0, 7]);
    w.trip?.(16);
    const now = goes(3);
    expect(now.moves).toEqual(["tumble", "ground"]);
    expect(now.told.filter((e) => e.k === "tumble")).toEqual([{ k: "tumble", hard: 16 }]);
    expect(w.out).toBe(false);
    w.place([0, 1.2, 0], 0, [0, 3, 10]);
    w.trip?.();
    const thrown = goes(4);
    expect(thrown.moves).toEqual(["air", "tumble", "ground"]);
    expect(thrown.told.filter((e) => e.k === "tumble" || e.k === "touch-down")).toHaveLength(1);
    // It is over then: the next jump ends on his feet.
    w.place([0, 1, 0], 0);
    expect(goes(1.5).moves).toEqual(["air", "ground"]);
  });
  it("remembers where he stood safely", () => {
    const r = off(LEGS.far + 1);
    expect(r.w.safe[1]).toBeCloseTo(LEGS.far + 1, 2);
    expect(r.w.safe[2]).toBeLessThan(-0.2);
  });
  it("comes to no harm in deep water, from however high, and swims ashore", () => {
    const y = new Yard().box(-3, 3, -9, 18, -9, 0).solid((_, z) => (z < 0 ? 0.5 : Math.min(0.8, -7 + Math.max(0, z - 10) * 0.45)));
    const r = run(y, [0, 18, -2], 26, () => running, { sea: 0 });
    expect(r.moves).not.toContain("tumble");
    expect(heard(r, "plunge")).toHaveLength(1);
    expect((heard(r, "plunge")[0] as unknown as { height: number }).height).toBeGreaterThan(16);
    expect(r.moves).toContain("under");
    expect(r.moves).toContain("swim");
    expect(r.w.pose.move).toBe("ground");
  });
  it("gives a dive that is stretched out in time a better mark than one that is not", () => {
    const y = new Yard().box(-3, 3, -9, 10, -9, 0).solid((_, z) => (z < 0 ? 0.5 : -9));
    const dive = (from: number, to: number) => {
      const r = run(y, [0, 10, -4], 3.5, (_, w) => ({ ...running, jump: w.p[2] > -0.3 && w.pose.move === "ground", down: w.pose.move === "air" && w.pose.time > from && w.pose.time < to }), { sea: 0 });
      return (heard(r, "plunge")[0] as unknown as { score: number }).score;
    };
    expect(dive(0.15, 0.65)).toBeGreaterThan(6);
    expect(dive(0.3, 9)).toBeLessThan(3);
    expect(dive(9, 9)).toBe(0);
  });
});

/** Little routes, one for each thing he can be told. */
type P = [number, number, number, Hint?];
const route = (id: string, line: P[], yaw = 0): Route => {
  const e = line[line.length - 1];
  return { id, name: id, about: "", grade: 2, start: [line[0][0], line[0][1], line[0][2], yaw], gates: [[e[0], e[1] + 1, e[2], 1.2]], coins: [], line: line.map((q) => ({ p: [q[0], q[1], q[2]] as V3, ...(q[3] ? { do: q[3] } : {}) })) };
};
const roof = (y: Yard, h: number, z0: number, z1: number): Yard => y.box(-3, 3, 0, h, z0, z1);
const LITTLE: [name: string, does: Move[], solid: () => Solid, line: P[], sea?: number, yaw?: number][] = [
  ["over roofs", ["air"], () => roof(roof(roof(new Yard(), 5, -10, 0), 5.4, 3.6, 10), 4, 14.5, 22).solid(), [[0, 5, -8], [0, 5, -0.2, "jump"], [0, 5.4, 5], [0, 5.4, 9.8, "jump"], [0, 4, 17], [0, 4, 21]]],
  ["over roofs, and nobody says so", ["air"], () => roof(roof(new Yard(), 5, -10, 0), 5.4, 3.6, 10).solid(), [[0, 5, -8], [0, 5.4, 5], [0, 5.4, 9]]],
  ["over three walls", ["vault"], () => new Yard().box(-3, 3, -1, 1, 5, 5.4).box(-3, 3, -1, 0.7, 10, 11).box(-3, 3, -1, 1.25, 16, 16.2).solid(), [[0, 0, 0], [0, 0, 5, "vault"], [0, 0, 8], [0, 0, 20]]],
  ["up two storeys", ["wallup", "mantle"], () => roof(roof(new Yard(), 2.4, 6, 10), 5.6, 10, 20).solid(), [[0, 0, 0], [0, 0, 5.4, "climb"], [0, 2.4, 6.6], [0, 2.4, 9.4, "climb"], [0, 5.6, 11], [0, 5.6, 16]]],
  ["under a beam", ["slide"], () => new Yard().box(-3, 3, 1.1, 3, 8, 10).solid(), [[0, 0, 0], [0, 0, 6.6, "slide"], [0, 0, 11], [0, 0, 16]]],
  ["along a wall", ["wallrun"], () => new Yard().box(-4, 1, 0, 3, -12, 0).box(1, 2, 0, 9, -2, 12).box(-4, 1, 0, 3, 9, 18).solid(), [[0, 3, -10], [0.4, 3, -0.3, "wall"], [0, 3, 10.5], [0, 3, 16]]],
  ["up between two walls", ["air"], () => new Yard().box(1.4, 3, 0, 12, -3, 3).box(-4, -1.4, 0, 7, -3, 3).solid(), [[-0.8, 0, 0], [1.1, 0.4, 0, "wall"], [-1.1, 1.8, 0, "wall"], [1.1, 3.2, 0, "wall"], [-1.1, 4.6, 0, "wall"], [1.1, 6, 0, "wall"], [-2.4, 7, 0]], DRY, Math.PI / 2],
  ["down a wire", ["zip"], () => roof(new Yard(), 12, -9, 0).line("zip", [0, 14.2, 0.6], [0, 3, 40]).solid(), [[0, 12, -8], [0, 12, -0.2, "zip"], [0, 0, 40], [0, 0, 48]]],
  ["round two bars", ["swing"], () => roof(roof(new Yard(), 5, -9, 0), 5, 12, 18).line("bar", [-1, 7.4, 2.4], [1, 7.4, 2.4]).line("bar", [-1, 7.6, 7.4], [1, 7.6, 7.4]).solid(), [[0, 5, -8], [0, 5, -0.2, "swing"], [0, 5.5, 6.9, "swing"], [0, 5, 13.5], [0, 5, 16]]],
  ["on a hanging rope", ["swing"], () => roof(roof(new Yard(), 4, -9, 0), 4, 9, 16).line("swing", [0, 10, 3], [0, 4.6, 3]).solid(), [[0, 4, -8], [0, 4, -0.2, "swing"], [0, 4, 10], [0, 4, 14]]],
  ["over a tight rope", ["balance"], () => roof(roof(new Yard(), 4, -9, 0), 4, 9, 16).line("rope", [0, 4, 0], [0, 4, 9]).solid(), [[0, 4, -6], [0, 4, 0], [0, 4, 9], [0, 4, 14]]],
  ["hand over hand under a rope", ["hang"], () => roof(roof(new Yard(), 4, -9, 0), 3.4, 9, 16).line("rope", [0, 6.4, -1], [0, 6.2, 10]).solid(), [[0, 4, -6], [0, 4, -0.2, "hang"], [0, 3.4, 9.6], [0, 3.4, 14]]],
  ["up a ladder", ["climb"], () => roof(new Yard(), 6, 5, 12).line("ladder", [0, 0, 4.9], [0, 6, 4.9], 0).solid(), [[0, 0, 0], [0, 0, 4.6, "climb"], [0, 6, 5.8], [0, 6, 10]]],
  ["down a pole", ["climb"], () => roof(new Yard(), 8, -9, 0).line("pole", [0, 0, 0.8], [0, 9.4, 0.8]).solid(), [[0, 8, -6], [0, 8, -0.3, "jump"], [0, 0, 1.4], [0, 0, 8]]],
  ["by way of an awning", ["air"], () => roof(roof(new Yard(), 9, -9, 0), 5.4, 6, 14).box(-2, 2, 2.6, 2.7, 1, 4, "cloth", FACE.bounce).solid(), [[0, 9, -7], [0, 9, -0.2, "drop"], [0, 2.7, 2.6], [0, 5.4, 7.4], [0, 5.4, 12]]],
  ["over a beam", ["ground"], () => roof(roof(new Yard(), 5, -9, 0), 5, 8, 14).box(-0.12, 0.12, 4.7, 5, 0, 8).solid(), [[1, 5, -7], [0, 5, -0.4], [0, 5, 8], [1, 5, 13]]],
  ["from post to post", ["air"], () => roof(new Yard(), 3, -8, 0).box(-0.4, 0.4, 0, 2.2, 2.6, 3.4).box(-1.4, -0.6, 0, 2.4, 5.6, 6.4).box(-3, 3, 0, 2, 8.6, 14).solid(), [[0, 3, -6], [0, 3, -0.2, "jump"], [0, 2.2, 3, "jump"], [-1, 2.4, 6, "jump"], [0, 2, 9.6], [0, 2, 12.5]]],
  ["through the water", ["swim", "mantle"], () => new Yard().box(-2, 2, -9, 0.8, 12, 20).solid((_, z) => (z < 0 ? 0.6 : Math.max(-3, 0.6 - z))), [[0, 0.6, -3], [0, -1, 10], [0, 0.8, 13], [0, 0.8, 17]], 0],
  ["head first off a cliff", ["air", "under"], () => new Yard().box(-3, 3, -9, 12, -9, 0).solid((_, z) => (z < 0 ? 0.5 : -8)), [[0, 12, -7], [0, 12, -0.2, "dive"], [0, -1, 7]], 0],
];
describe("the robot, over a little route for each move", () => {
  for (const [name, does, solid, line, sea, yaw] of LITTLE)
    it(name, () => {
      const res = runRoute(route(name, line, yaw), solid(), { water: () => sea ?? DRY });
      expect(res.lost).toBeNull();
      expect(res.ok).toBe(true);
      for (const m of does) expect(res.moves[m] ?? 0, m).toBeGreaterThan(0);
    });
  it("says what became of him when a route cannot be run", () => {
    const res = runRoute(route("too far", [[0, 6, -8], [0, 6, -0.2, "jump"], [0, 6, 12], [0, 6, 14]]), roof(roof(new Yard(), 6, -10, 0), 6, 10, 16).solid(), {});
    expect(res.ok).toBe(false);
    expect(res.lost?.point).toBe(1);
  });
});

// ---------------------------------------------------------------- the search

/** A yard full of what an island can have, thrown there. */
function junk(seed: number): { solid: Solid; ground: (x: number, z: number) => number; sea: number } {
  const r = some(seed * 7919 + 13);
  const R = (a: number, b: number): number => a + (b - a) * r();
  const pick = <T>(a: readonly T[]): T => a[Math.floor(r() * a.length)];
  const y = new Yard();
  const wild = pick([0, 1.2, 3]);
  const shore = r() < 0.3;
  const phase = R(0, 6);
  const ground = (x: number, z: number): number => wild * (Math.sin(x * 0.31 + phase) * Math.cos(z * 0.27) + 0.4 * Math.sin(x * 0.9 + z * 0.7)) + (shore ? 1 - z * 0.28 : 0);
  for (let k = 0; k < 60; k++) {
    const [x, z] = [R(-13, 13), R(-13, 13)];
    const g = ground(x, z);
    const [w, l, h] = [pick([0.05, 0.2, 0.6, 1.5, 4]), pick([0.1, 0.6, 2, 5]), pick([0.25, 0.45, 0.9, 1.3, 2, 2.6, 3.4, 5])];
    const up = r() < 0.6 ? 0 : pick([0.5, 0.9, 1.3, 1.8, 2.4, 3.5]);
    const hold = pick([0, 0, 0, 0, 0, FACE.smooth, FACE.holds, FACE.bounce]);
    const what = r();
    if (what < 0.75) y.box(x - w / 2, x + w / 2, g + up - (up ? 0 : 0.6), g + up + (up ? 0.12 : h), z - l / 2, z + l / 2, pick(FABRICS), hold, r() < 0.5 ? 0 : R(0, 3));
    else if (what < 0.9) for (let n = 0; n < 9; n++) y.box(x, x + 1.2, g - 0.5, g + 0.2 * (n + 1), z + 0.3 * n, z + 0.3 * (n + 1));
    else y.ramp(x, x + 2, z, z + 3, g, g + 3 * R(0.2, 2.2));
  }
  for (const k of ["ladder", "pole", "rope", "zip", "bar", "swing"] as LineKind[]) {
    const [x, z, a] = [R(-12, 12), R(-12, 12), R(0, 6.3)];
    const g = ground(x, z);
    if (k === "ladder" || k === "pole") y.line(k, [x, g, z], [x, g + R(2, 7), z], k === "ladder" ? a : undefined);
    else if (k === "swing") y.line(k, [x, g + R(4, 9), z], [x, g + R(0.8, 3), z]);
    else y.line(k, [x, g + R(1.6, 5), z], [x + Math.sin(a) * 6, g + R(1, 4), z + Math.cos(a) * 6]);
  }
  return { solid: y.solid(ground), ground, sea: shore ? 0 : DRY };
}

/** Somebody who does not know what he wants, over such a yard. What went wrong, and a sum of all he did. */
function lost(seed: number, steps: number): { faults: string[]; sum: number } {
  const { solid, ground, sea } = junk(seed);
  const r = some(seed * 104729 + 7);
  const t = makeTouch();
  const w = createWalker({ solid, water: () => sea });
  const drop = (): void => {
    const [x, z] = [(r() - 0.5) * 24, (r() - 0.5) * 24];
    w.place([x, Math.max(solid.floor(x, 14, z, 40, t) ? t.p[1] : -99, ground(x, z)), z], r() * 6.28);
  };
  drop();
  const faults: string[] = [];
  const h: WalkHands = { x: 0, z: 0, run: false, jump: false, down: false, act: false };
  const out: RideEvent[] = [];
  let [turn, jump, down, sum, moved, wet] = [0, 0, 0, 0, 0, 0];
  let was: V3 = [...w.p] as V3;
  let anchor: V3 = [...w.p] as V3;
  for (let n = 0; n < steps && faults.length < 5; n++) {
    if (n % 2000 === 1999 || Math.abs(w.p[0]) > 20 || Math.abs(w.p[2]) > 20 || (w.out && w.pose.time > 1)) {
      drop();
      was = [...w.p] as V3;
      anchor = [...w.p] as V3;
      moved = n;
    }
    if ((turn -= DT) < 0) {
      turn = r() * 2;
      const a = r() * 6.2832;
      const l = r() < 0.12 ? 0 : 1;
      h.x = Math.sin(a) * l;
      h.z = Math.cos(a) * l;
      h.run = r() < 0.65;
    }
    if ((jump -= DT) < 0) {
      h.jump = !h.jump;
      jump = h.jump ? r() * 0.4 : r() * 1.2;
    }
    if ((down -= DT) < 0) {
      h.down = !h.down;
      down = h.down ? r() * 0.7 : r() * 4;
    }
    out.length = 0;
    w.step(h, DT, out);
    const far = Math.hypot(w.p[0] - was[0], w.p[1] - was[1], w.p[2] - was[2]);
    const at = `seed ${seed} step ${n} ${w.pose.move} at ${w.p.map((v) => v.toFixed(2)).join(" ")}`;
    if (![...w.p, ...w.v, w.yaw, w.pose.k].every(Number.isFinite)) return { faults: [...faults, `no number: ${at}`], sum };
    if (far > 0.26) faults.push(`jumps ${far.toFixed(2)} m: ${at}`);
    if (Math.hypot(...w.v) > 32) faults.push(`too fast: ${at}`);
    wet = w.pose.move === "swim" || w.pose.move === "under" ? 90 : wet - 1;
    if (wet < 0 && w.p[1] < ground(w.p[0], w.p[2]) - 0.6) faults.push(`under the ground: ${at}`);
    was = [...w.p] as V3;
    sum = (sum * 31 + w.p[0] + w.p[1] * 3 + w.p[2] * 7 + w.pose.stride + out.length) % 1e6;
    if (Math.hypot(w.p[0] - anchor[0], w.p[1] - anchor[1], w.p[2] - anchor[2]) > 0.7) {
      anchor = [...w.p] as V3;
      moved = n;
    } else if (n - moved > 480 && !w.out) {
      // Four seconds in one place. Can somebody who wants to get away?
      let free = false;
      for (let k = 0; k < 24 && !free; k++)
        for (let i = 0; i < 170 && !free; i++) {
          w.step({ x: Math.sin((k * Math.PI) / 6), z: Math.cos((k * Math.PI) / 6), run: true, jump: k >= 12 && i % 70 > 10 && i % 70 < 45, down: false, act: false }, DT, out);
          free = Math.hypot(w.p[0] - anchor[0], w.p[1] - anchor[1], w.p[2] - anchor[2]) > 1.2 || w.pose.move === "tumble";
        }
      if (!free) faults.push(`no way out: ${at}`);
      drop();
      was = [...w.p] as V3;
      anchor = [...w.p] as V3;
      moved = n;
    }
  }
  return { faults, sum };
}

describe("whatever he is told, wherever", () => {
  it("never gets stuck, falls through, leaves the ground's top side or is suddenly elsewhere", () => {
    const faults = Array.from({ length: 12 }, (_, k) => lost(k + 1, 6000).faults).flat();
    expect(faults).toEqual([]);
  }, 60_000);
  it("does the same for the same hands, to the last bit", () => {
    for (const seed of [3, 8]) expect(lost(seed, 5000).sum).toBe(lost(seed, 5000).sum);
  }, 30_000);
  it("costs next to nothing, with sixty thousand faces round him", () => {
    const y = new Yard();
    const r = some(9);
    while (y.faces < 60000) {
      const [x, z] = [r() * 150 - 75, r() * 150 - 75];
      y.box(x, x + 0.3 + r() * 4, -1, r() * 3, z, z + 0.3 + r() * 4, "stone", 0, r() * 3);
    }
    const w = createWalker({ solid: y.solid(), water: () => DRY });
    w.place([0, 3.2, 0], 0);
    const out: RideEvent[] = [];
    const hands = (n: number): WalkHands => ({ x: Math.sin(n / 300), z: Math.cos(n / 300), run: true, jump: n % 200 < 40, down: false, act: false });
    for (let n = 0; n < 3000; n++) w.step(hands(n), DT, out);
    const us = (spent(() => {
      for (let n = 3000; n < 9000; n++) {
        out.length = 0;
        w.step(hands(n), DT, out);
      }
    }) * 1000) / 6000;
    expect(us).toBeLessThan(80);
  }, 30_000);
});
