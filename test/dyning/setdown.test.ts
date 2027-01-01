/**
 * Where his board ends up when he puts it down (sim/life/setdown.ts), held to
 * the models themselves: the points of each board as it is drawn are laid on a
 * yard of boxes, and none of them may be in anything. Before, one lay in nine
 * had something coming up through it, and the rest of them hung a hand's
 * breadth over the stones.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { BOARDS, boardOf } from "@/lib/dyning/content/boards";
import { FABRICS, noLand, type Fabric } from "@/lib/dyning/land/format";
import { createSolid, type Solid } from "@/lib/dyning/land/solid";
import { setdown, type Down } from "@/lib/dyning/sim/life/setdown";
import type { BoardId, V3 } from "@/lib/dyning/types";

type Box = { x: [number, number]; y: [number, number]; z: [number, number]; on?: Fabric };

/** The floor of the yard is so high over the sea, m, and everything below is told from that floor. */
const UP = 2;
/** Boxes on a level floor, or on one that is higher in places. */
function yard(boxes: readonly Box[], floor: Fabric = "stone", high: (x: number, z: number) => number = () => 0): Solid {
  const c: number[] = [];
  const f: number[] = [];
  for (const { x, y, z, on = "stone" } of boxes) {
    const at = (i: number): number[] => [x[i & 1], y[(i >> 1) & 1] + UP, z[i >> 2]];
    for (const [a, b, d, e] of [[0, 1, 5, 4], [2, 6, 7, 3], [0, 2, 3, 1], [4, 5, 7, 6], [0, 4, 6, 2], [1, 3, 7, 5]])
      for (const t of [[a, b, d], [a, d, e]]) {
        for (const k of t) c.push(...at(k));
        f.push(FABRICS.indexOf(on));
      }
  }
  return createSolid({ ...noLand(), corners: Float32Array.from(c), fabric: Uint8Array.from(f) }, (x, z) => high(x, z) + UP, () => floor as never);
}
/** Where he puts it who stands there. */
function put(solid: Solid, id: BoardId, [x, y, z]: V3, facing: number, taken?: (q: V3) => boolean): Down | null {
  const how = setdown(solid, id, [x, y + UP, z], facing, taken);
  return how && { ...how, p: [how.p[0], how.p[1] - UP, how.p[2]], y: how.y - UP };
}
/** How high what stands there reaches, by the boxes themselves: the highest top at x, z. */
const top = (boxes: readonly Box[], x: number, z: number): number => Math.max(0, ...boxes.filter((b) => x > b.x[0] && x < b.x[1] && z > b.z[0] && z < b.z[1]).map((b) => b.y[1]));
/** How deep in a box it is. */
const inside = ({ x, y, z }: Box, p: V3): number => Math.min(p[0] - x[0], x[1] - p[0], p[1] - y[0], y[1] - p[1], p[2] - z[0], z[1] - p[2]);

const points = new Map<BoardId, V3[]>();
/** The board as it is drawn near him, point by point, from the middle of it. */
function drawn(id: BoardId): V3[] {
  const has = points.get(id);
  if (has) return has;
  const b = readFileSync(join(__dirname, `../../public/dyning/board-${id}.v1.glb`));
  const n = b.readUInt32LE(12);
  const words = JSON.parse(b.toString("utf8", 20, 20 + n)) as {
    nodes: { name: string; mesh: number }[];
    meshes: { primitives: { attributes: Record<string, number> }[] }[];
    accessors: { bufferView: number; byteOffset?: number; componentType: number; normalized?: boolean; count: number }[];
    bufferViews: { byteOffset?: number; byteStride?: number }[];
  };
  const a = words.accessors[words.meshes[words.nodes.find((v) => v.name === `${id}_lod0`)!.mesh].primitives[0].attributes.POSITION];
  const v = words.bufferViews[a.bufferView];
  const short = a.componentType === 5122;
  const wide = short ? 2 : 4;
  const from = 20 + n + 8 + (v.byteOffset ?? 0) + (a.byteOffset ?? 0);
  const out: V3[] = [];
  for (let i = 0; i < a.count; i++) out.push([0, 1, 2].map((k) => { const at = from + i * (v.byteStride ?? wide * 3) + k * wide; return short ? b.readInt16LE(at) / (a.normalized ? 32767 : 1) : b.readFloatLE(at); }) as V3);
  points.set(id, out);
  return out;
}
/** And where those are when it lies there. */
function laid(id: BoardId, { p, f, n }: Down): V3[] {
  const r: V3 = [n[1] * f[2] - n[2] * f[1], n[2] * f[0] - n[0] * f[2], n[0] * f[1] - n[1] * f[0]];
  return drawn(id).map((q) => [0, 1, 2].map((i) => p[i] + r[i] * q[0] + n[i] * q[1] + f[i] * q[2]) as V3);
}
const dice = (seed: number) => (): number => {
  seed = (seed * 48271) % 2147483647;
  return seed / 2147483647;
};
const ALL = BOARDS.map((b) => b.id);

describe("how each board rests, as content/boards.ts has it", () => {
  it("is how its own model does: on its fins and its belly, and with its back to a wall", () => {
    const lean = (12 * Math.PI) / 180;
    for (const id of ALL) {
      const { tail, lies, leans } = boardOf(id).size;
      const all = drawn(id);
      let mid = Infinity;
      let dips = 0;
      for (const p of all.filter((q) => q[2] < 0 && q[1] < -0.03)) for (const q of all) {
        if (q[2] <= 0) continue;
        const k = (q[1] - p[1]) / (q[2] - p[2]);
        if (p[1] - k * p[2] < mid) {
          mid = p[1] - k * p[2];
          dips = k;
        }
      }
      expect([-mid, dips].map((v) => +v.toFixed(3)), id).toEqual([...lies]);
      const out = Math.max(...all.map((q) => (q[2] - tail) * Math.sin(lean) - q[1] * Math.cos(lean)));
      const up = -Math.min(...all.map((q) => (q[2] - tail) * Math.cos(lean) + q[1] * Math.sin(lean)));
      expect([out, up].map((v) => +v.toFixed(3)), id).toEqual([...leans]);
    }
  });
});

describe("on stones", () => {
  it("it lies on them, across his way, with nothing in them and no air under it", () => {
    const floor = yard([]);
    for (const id of ALL) for (let k = 0; k < 8; k++) {
      const how = put(floor, id, [0, 0, 0], k)!;
      expect([how.stands, how.even, how.y], id).toEqual([false, true, 0]);
      const low = laid(id, how);
      const least = Math.min(...low.map((p) => p[1]));
      expect(Math.abs(least), id).toBeLessThan(0.004);
      // Its fins and its belly both, and its nose free of them.
      const touch = drawn(id).filter((_, i) => low[i][1] < 0.006);
      expect(touch.some((p) => p[2] < 0) && touch.some((p) => p[2] > 0), id).toBe(true);
      expect(Math.abs(how.f[0] * Math.sin(k) + how.f[2] * Math.cos(k)), id).toBeLessThan(0.36);
      // Before his feet, and not in them.
      const near = Math.min(...low.map((p) => Math.hypot(p[0], p[2])));
      expect(near).toBeGreaterThan(0.25);
      expect(near).toBeLessThan(0.75);
    }
  });

  it("over a step, a kerb or a low wall it lies on the edges of them, and nothing comes up through it", () => {
    const roll = dice(7);
    let over = 0;
    for (let n = 0; n < 400; n++) {
      const id = ALL[n % ALL.length];
      const boxes: Box[] = [
        { x: [-9, 9], y: [-1, 0.05 + roll() * 0.25], z: [0.3 + roll() * 1.2, 9] },
        { x: [0.2 + roll(), 9], y: [-1, 0.05 + roll() * 0.2], z: [-9, 9] },
      ];
      const q: V3 = [0, 0, 0];
      const how = put(yard(boxes), id, q, (roll() - 0.5) * 3);
      if (!how) continue;
      if (!how.even) over++;
      let rests = Infinity;
      for (const p of laid(id, how)) {
        const air = p[1] - top(boxes, p[0], p[2]);
        rests = Math.min(rests, air);
      }
      expect(rests, `${n} ${id}`).toBeGreaterThan(-0.035);
      expect(rests, `${n} ${id}`).toBeLessThan(0.08);
    }
    expect(over).toBeGreaterThan(60);
  });

  it("on a stair it is not in the next step up, whichever way he stands there", () => {
    const roll = dice(11);
    const stair: Box[] = Array.from({ length: 14 }, (_, i) => ({ x: [-4, 4], y: [-1, (i + 1) * 0.16], z: [i * 0.34 - 2, 9] }));
    let had = 0;
    for (let n = 0; n < 180; n++) {
      const id = ALL[n % ALL.length];
      const z = roll() * 1.6 - 0.4;
      const how = put(yard(stair), id, [0, top(stair, 0, z), z], roll() * 6.28);
      if (!how) continue;
      had++;
      let deep = -Infinity;
      for (const p of laid(id, how)) for (const b of stair) deep = Math.max(deep, inside(b, p));
      expect(deep, `${n} ${id}`).toBeLessThan(0.035);
    }
    expect(had).toBeGreaterThan(20);
  });

  it("beside a wall no end of it is in that, and between four of them he keeps it", () => {
    const roll = dice(3);
    for (let n = 0; n < 300; n++) {
      const id = ALL[n % ALL.length];
      const walls: Box[] = [
        { x: [-9, 9], y: [-1, 3], z: [0.5 + roll() * 1.5, 9] },
        { x: [0.5 + roll() * 1.5, 9], y: [-1, 3], z: [-9, 9] },
        { x: [-9, -0.4 - roll() * 2], y: [-1, 0.3 + roll()], z: [-9, 9] },
      ];
      const how = put(yard(walls), id, [0, 0, 0], roll() * 6.28);
      if (!how) continue;
      let deep = -Infinity;
      for (const p of laid(id, how)) for (const b of walls) deep = Math.max(deep, inside(b, p));
      expect(deep, `${n} ${id}`).toBeLessThan(0.012);
    }
    const cell: Box[] = [{ x: [0.5, 2], y: [0, 3], z: [-2, 2] }, { x: [-2, -0.5], y: [0, 3], z: [-2, 2] }, { x: [-2, 2], y: [0, 3], z: [0.5, 2] }, { x: [-2, 2], y: [0, 3], z: [-2, -0.5] }];
    const low: Box = { x: [-2, 2], y: [1.9, 2.2], z: [-2, 2] };
    for (let k = 0; k < 12; k++) for (const id of ALL) expect(put(yard([...cell, low]), id, [0, 0, 0], k / 2), id).toBeNull();
  });
});

describe("where there is less room for it than one sees at once", () => {
  /** Would something upright at x, z come up through the deck of it, well inside its rails? */
  const through = (id: BoardId, { p, f, n }: Down, x: number, z: number): boolean => {
    const r = [n[1] * f[2] - n[2] * f[1], n[0] * f[1] - n[1] * f[0]];
    const d = r[0] * f[2] - r[1] * f[0];
    const across = ((x - p[0]) * f[2] - (z - p[2]) * f[0]) / d;
    const along = (r[0] * (z - p[2]) - r[1] * (x - p[0])) / d;
    return drawn(id).some((q) => Math.abs(q[2] - along) < 0.05 && Math.abs(q[0]) > Math.abs(across) + 0.05);
  };

  it("no post comes up through it, however thin that is", () => {
    const roll = dice(13);
    let near = 0;
    for (let n = 0; n < 900; n++) {
      const id = ALL[n % ALL.length];
      const posts = Array.from({ length: 4 }, () => [(roll() - 0.5) * 3, (roll() - 0.5) * 3] as const).filter(([x, z]) => Math.hypot(x, z) > 0.4);
      const how = put(yard(posts.map(([x, z]) => ({ x: [x - 0.025, x + 0.025], y: [-1, 2.5], z: [z - 0.025, z + 0.025], on: "metal" }))), id, [0, 0, 0], roll() * 6.28);
      if (!how) continue;
      for (const [x, z] of posts) {
        if (Math.hypot(x - how.p[0], z - how.p[2]) < 1) near++;
        expect(through(id, how, x, z), `${n} ${id}`).toBe(false);
      }
    }
    expect(near).toBeGreaterThan(400);
  });

  it("where a path is cut into the slope no end of it is in the earth beside that", () => {
    const roll = dice(17);
    let near = 0;
    for (let n = 0; n < 120; n++) {
      const id = ALL[n % ALL.length];
      const [edge, turn, up] = [0.45 + roll() * 1.3, roll() * 6.28, 0.3 + roll() * 1.5];
      const bank = (x: number, z: number): number => (x * Math.sin(turn) + z * Math.cos(turn) > edge ? up : 0);
      const how = put(yard([], "earth", bank), id, [0, 0, 0], roll() * 6.28);
      if (!how) continue;
      if (edge < 1.1) near++;
      // It may lie on the edge of it, and it may lie before it.
      for (const p of laid(id, how)) expect(bank(p[0], p[2]) - p[1], `${n} ${id}`).toBeLessThan(0.05);
    }
    expect(near).toBeGreaterThan(20);
  });

  it("where steps go down into the sea it is on a dry one of them, and out on the last one he keeps it", () => {
    const sea = -UP;
    const steps: Box[] = Array.from({ length: 12 }, (_, i) => ({ x: [-4, 4], y: [sea - 2, sea - 0.9 + i * 0.16], z: [i * 0.34, 9] }));
    let dry = 0;
    for (const id of ALL) for (let k = 0; k < 12; k++) for (const z of [0.2, 1.2, 1.9, 2.5, 3.2]) {
      const q: V3 = [0, Math.max(...steps.filter((b) => z > b.z[0]).map((b) => b.y[1])), z];
      const how = put(yard(steps, "stone", () => sea - 2), id, q, k / 2);
      if (!how) continue;
      dry++;
      expect(how.y - sea, `${id} from ${z}`).toBeGreaterThan(0.3);
    }
    expect(dry).toBeGreaterThan(60);
    for (const id of ALL) expect(put(yard(steps, "stone", () => sea - 2), id, [0, sea - 0.9, 0.2], 0), id).toBeNull();
  });
});

describe("with somebody there", () => {
  it("it is not in whoever he talks to, on stones, in the sand and before a wall; and where they stand all round he puts it down all the same", () => {
    const wall: Box = { x: [-4, 4], y: [0, 3.5], z: [1.1, 2] };
    for (const [what, solid] of [["stones", yard([])], ["sand", yard([], "sand")], ["wall", yard([wall])]] as const) for (const id of ALL) for (let k = 0; k < 12; k++) {
      const look = what === "wall" ? (k - 6) / 9 : k / 2;
      const far = 0.9 + (k % 3) * 0.3;
      const [x, z] = what === "wall" ? [(k % 2 ? 0.5 : -0.5) * far, 0.6] : [Math.sin(look) * far, Math.cos(look) * far];
      const how = put(solid, id, [0, 0, 0], look, (q) => Math.hypot(q[0] - x, q[2] - z) < 1.1)!;
      const near = Math.min(...laid(id, how).map((p) => Math.hypot(p[0] - x, p[2] - z)));
      expect(near, `${what} ${id} ${k}`).toBeGreaterThan(0.5);
      expect(put(solid, id, [0, 0, 0], look, () => true), what).toEqual(put(solid, id, [0, 0, 0], look));
    }
  });
});

describe("with a wall before him", () => {
  const wall: Box = { x: [-4, 4], y: [0, 3.5], z: [1, 2], on: "plaster" };
  it("he leans it on that: its tail on the floor, its back touching the wall, its deck to him", () => {
    for (const id of ALL) for (const turn of [-0.5, 0, 0.5]) for (const far of [0, 0.3]) {
      const how = put(yard([wall]), id, [0, 0, far], turn)!;
      expect([how.stands, how.even], id).toEqual([true, true]);
      expect(how.n[2], id).toBeLessThan(-0.9);
      const at = laid(id, how);
      expect(Math.abs(Math.min(...at.map((p) => p[1]))), id).toBeLessThan(0.006);
      expect(Math.abs(1 - Math.max(...at.map((p) => p[2]))), id).toBeLessThan(0.006);
      // Not in him, and not further than he can put it.
      const near = Math.min(...at.filter((p) => p[1] < 1.6).map((p) => Math.hypot(p[0], p[2] - far)));
      expect(near, id).toBeGreaterThan(0.2);
      expect(near, id).toBeLessThan(1.1);
    }
  });
  it("not on a pane, not where something sticks out of it, not on one that is too low, nor under an awning: there it lies", () => {
    const others: [string, Box[]][] = [
      ["glass", [{ ...wall, on: "glass" }]],
      ["ledge", [wall, { x: [-4, 4], y: [1, 1.15], z: [0.9, 1.1] }]],
      ["cornice", [wall, { x: [-4, 4], y: [1.5, 1.7], z: [0.7, 1.1] }]],
      ["low", [{ ...wall, y: [0, 1.1] }]],
      ["awning", [wall, { x: [-4, 4], y: [1.5, 1.55], z: [-1, 1], on: "cloth" }]],
      ["bench", [wall, { x: [-4, 4], y: [0.1, 0.5], z: [0.55, 1] }]],
    ];
    for (const [what, boxes] of others) for (const id of ALL) {
      const how = put(yard(boxes), id, [0, 0, -0.3], 0);
      expect(how?.stands ?? false, `${what} ${id}`).toBe(false);
      if (!how) continue;
      let deep = -Infinity;
      for (const p of laid(id, how)) for (const b of boxes) deep = Math.max(deep, inside(b, p));
      expect(deep, `${what} ${id}`).toBeLessThan(0.035);
    }
  });
});

describe("in the sand", () => {
  it("it stands on its tail, its deck to him, where no wave takes it and where nothing is in its way", () => {
    for (const id of ALL) {
      const how = put(yard([], "sand"), id, [0, 0, 0], 0.4)!;
      expect(how.stands, id).toBe(true);
      expect(how.f[1], id).toBeGreaterThan(0.98);
      expect(how.n[0] * how.p[0] + how.n[2] * how.p[2], id).toBeLessThan(0);
      // So deep in it, and no deeper.
      const low = Math.min(...laid(id, how).map((p) => p[1]));
      expect(-low, id).toBeGreaterThan(0.1);
      expect(-low, id).toBeLessThan(0.3);
      expect(put(yard([], "sand", () => 0.4 - UP), id, [0, 0.4 - UP, 0], 0.4), id).toBeNull();
    }
    const roll = dice(5);
    for (let n = 0; n < 200; n++) {
      const id = ALL[n % ALL.length];
      const things: Box[] = Array.from({ length: 3 }, () => {
        const [x, z, w] = [(roll() - 0.5) * 3, (roll() - 0.5) * 3, 0.04 + roll() * 0.3];
        return { x: [x - w, x + w], y: [-1, 0.4 + roll() * 2], z: [z - w, z + w], on: "wood" };
      });
      if (things.some((b) => inside(b, [0, 0.2, 0]) > -0.35)) continue;
      const how = put(yard(things, "sand"), id, [0, 0, 0], roll() * 6.28);
      if (!how) continue;
      let deep = -Infinity;
      for (const p of laid(id, how)) if (p[1] > 0.6) for (const b of things) deep = Math.max(deep, inside(b, p));
      expect(deep, `${n} ${id}`).toBeLessThan(0.02);
    }
  });
});
