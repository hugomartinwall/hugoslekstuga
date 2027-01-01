import { createHash } from "node:crypto";
import { readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import * as THREE from "three";
import { beforeAll, describe, expect, it } from "vitest";
import { beginner, idle, trimmer } from "../../lib/dyning/bots/bots";
import { sendOut } from "../../lib/dyning/bots/play";
import type { Bot } from "../../lib/dyning/bots/see";
import { BOARDS, boardOf, MEASURES, PLAIN } from "../../lib/dyning/content/boards";
import { rideLine } from "../../lib/dyning/content/copy";
import { SOLIDS } from "../../lib/dyning/content/places";
import { createBoards, standBoard } from "../../lib/dyning/render/boards";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { makeRider, putRider, stepRider } from "../../lib/dyning/sim/rider";
import type { BoardId, RideEvent } from "../../lib/dyning/types";
import { DRILLS, type Drill } from "../../scripts/dyning/board-drills";

/**
 * Nine boards. What is held here: the old one rides to the last bit as it did
 * when it was the only one; nobody changes boards on a wave; each of the
 * others is worth its money somewhere and breaks nothing anywhere; and the
 * models are as long as the game thinks they are.
 */

const H = 1 / 120;
let sea: Sea;
beforeAll(async () => {
  const bin = readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"));
  sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
});

/** The same row of numbers for the same seed. */
function dice(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

/** Forty seconds with hands thrown by dice: the rider alone, no rules and no judge. */
function thrown(board: BoardId, x: number, z: number, t0: number, seed: number): { print: string; x: number; events: number; sound: boolean; top: number } {
  const roll = dice(seed);
  const r = makeRider(board);
  putRider(r, sea, x, z, t0, 0, -1, 9);
  const h = createHash("sha256");
  const events: RideEvent[] = [];
  let c = { steer: 0, lean: 0, crouch: false };
  let sound = true;
  let top = 0;
  for (let i = 0; i < 120 * 40; i++) {
    if (i % 37 === 0) c = { steer: roll() < 0.4 ? 0 : roll() * 2 - 1, lean: roll() * 1.6 - 0.6, crouch: roll() < 0.3 };
    if (r.mode === "fall" && r.modeTime > 2) putRider(r, sea, x, z, t0 + i / 120, 0, -1, 9);
    stepRider(r, c, sea, t0 + i / 120, H, events);
    const all = [r.a, r.b, ...r.p, ...r.v, ...r.f, ...r.n, r.speed, r.balance, r.load, r.jet, r.spray, r.spin];
    sound &&= all.every(Number.isFinite);
    top = Math.max(top, r.speed);
    h.update(new Uint8Array(new Float64Array(all).buffer));
  }
  return { print: h.digest("hex").slice(0, 24), x: r.p[0], events: events.length, sound, top };
}

const on = (board: BoardId, bot: Bot): Bot => ({
  name: bot.name,
  hands(s) {
    s.g.rider.board = board;
    return bot.hands(s);
  },
});

describe("the old board", () => {
  // Written down before there was a second one. If the sea or content/tune.ts is changed on purpose these change too: then, and only then, write the new ones here.
  it.each([
    [-560, 230, 78, 3, "bb1c7e21c7c84472b71d40d2", -660.0549342189378, 58],
    [620, 1130, 60, 5, "ae56b769fca1783619273bf9", 607.5559858359471, 61],
    [-114, 660, 50, 9, "8ada5ec7757bd9b700f6dad9", -85.53139255449547, 67],
    [350, 190, 40, 12, "4c88e754cdcf2d5148bbaec8", 351.68829336755493, 57],
  ])("rides from (%i, %i) to the last bit as it always has", (x, z, t0, seed, print, end, events) => {
    const got = thrown("gamla", x, z, t0, seed);
    expect(got.x).toBe(end);
    expect(got.events).toBe(events);
    expect(got.print).toBe(print);
  });

  it("is the one with nothing to say about itself", () => {
    expect(boardOf("gamla").feel).toEqual(PLAIN);
    expect(boardOf("gamla").price).toBe(0);
    expect(makeRider().board).toBe("gamla");
  });
});

describe("changing boards", () => {
  it("waits until no wave has him", () => {
    const trim = trimmer();
    let asked = false;
    let changed = -1;
    let least = 1;
    const o = sendOut(sea, SOLIDS, "plask", 60, {
      name: "wants another",
      hands(s) {
        const r = s.g.rider;
        if (!asked && r.carried > 0.6) {
          r.board = "blixten";
          asked = true;
        } else if (asked && r.under === "blixten") {
          if (changed < 0) changed = r.carried;
        } else if (asked) {
          least = Math.min(least, r.carried);
          expect(r.feel).toBe(boardOf("gamla").feel);
        }
        return trim.hands(s);
      },
    });
    expect(asked).toBe(true);
    expect(o.ride!.seconds).toBeGreaterThan(5);
    // As long as the wave carried him he had the old one, and he has not got the new one with a wave under him.
    expect(least).toBeLessThan(1);
    if (changed >= 0) expect(changed).toBeLessThan(0.1);
  });

  it("is done at once on flat water, and when he is put out again", () => {
    const r = makeRider();
    putRider(r, sea, 0, 1500, 10, 0, -1, 0);
    r.board = "sillen";
    stepRider(r, { steer: 0, lean: 0, crouch: false }, sea, 10, H, []);
    expect(r.under).toBe("sillen");
    expect(r.feel).toBe(boardOf("sillen").feel);
    r.board = "mormors";
    putRider(r, sea, 0, 1500, 11, 0, -1, 0);
    expect([r.board, r.under]).toEqual(["mormors", "mormors"]);
  });
});

describe("the row of them", () => {
  it("is nine, each dearer than the one before, each with something to say", () => {
    expect(BOARDS.map((b) => b.id)).toEqual(["gamla", "bordet", "sillen", "potatisen", "lagom", "tvillingarna", "blixten", "mormors", "guldfisken"]);
    BOARDS.forEach((b, i) => {
      if (i) expect(b.price).toBeGreaterThan(BOARDS[i - 1].price);
      expect(b.line.length).toBeGreaterThan(12);
      expect(b.line).not.toMatch(/[!–—]/);
      for (const { key } of MEASURES) {
        expect(b[key]).toBeGreaterThanOrEqual(0);
        expect(b[key]).toBeLessThanOrEqual(10);
      }
    });
    expect(new Set(BOARDS.map((b) => b.line)).size).toBe(9);
  });

  it("breaks no number, whatever the hands do", () => {
    for (const b of BOARDS) {
      const got = thrown(b.id, -560, 230, 78, 21);
      expect(got.sound, b.name).toBe(true);
      expect(got.top, b.name).toBeLessThan(45);
    }
  });

  it("takes everybody along one of the waves, on every board", () => {
    for (const b of BOARDS) {
      const o = sendOut(sea, SOLIDS, "plask", 60, on(b.id, trimmer()));
      expect(o.ride, b.name).not.toBeNull();
      expect(o.ride!.metres, b.name).toBeGreaterThan(80);
    }
  });

  it("lets the lip of a small wave come down on a forgiving one: the tube is over, its clock stops, and he stands", () => {
    const told = (board: BoardId): string[] => sendOut(sea, SOLIDS, "langdans", 40, on(board, idle())).events.map((e) => e.k).filter((k) => ["barrel-in", "barrel-out", "lip-hit", "fall"].includes(k));
    expect(told("bordet")).toEqual(["barrel-in", "barrel-out"]);
    expect(told("gamla").slice(-2)).toEqual(["lip-hit", "fall"]);
  });

  it("and the card knows it: the lip at Strupen came down on him, his board took it, and he has not come out at the other end", () => {
    const { ride } = sendOut(sea, SOLIDS, "strupen", 460, on("potatisen", beginner()));
    expect(ride).toMatchObject({ made: true, washed: true });
    expect(ride!.barrel).toBeGreaterThan(20);
    expect(rideLine(ride!)).toMatch(/shut on you/);
  });
});

describe("what one buys them for", () => {
  /** What every board does in every drill (scripts/dyning/board-drills.ts), once for all that is asked below. */
  const got = new Map<string, Record<BoardId, number>>();
  beforeAll(() => {
    for (const d of DRILLS) got.set(d.id, Object.fromEntries(BOARDS.map((b) => [b.id, d.run(sea, b.id)])) as Record<BoardId, number>);
  }, 240_000);
  const order = (d: Drill): BoardId[] => {
    const v = got.get(d.id)!;
    return BOARDS.map((b) => b.id).sort((a, b) => (d.more ? v[b] - v[a] : v[a] - v[b]));
  };

  it("every one of them is the best of all at something, but the old one", () => {
    const won = new Set(DRILLS.map((d) => order(d)[0]));
    expect([...won].sort()).toEqual(BOARDS.map((b) => b.id).filter((id) => id !== "gamla").sort());
  });

  it("each at what its card promises", () => {
    const best = (id: string): BoardId => order(DRILLS.find((d) => d.id === id)!)[0];
    expect(Object.fromEntries(["lip", "crawl", "foam", "slide", "spin", "spring", "coin", "drop", "fast", "drive"].map((id) => [id, best(id)]))).toEqual({
      lip: "bordet", crawl: "sillen", foam: "potatisen", slide: "lagom", spin: "tvillingarna", spring: "blixten", coin: "blixten", drop: "mormors", fast: "mormors", drive: "guldfisken",
    });
  });

  it("the dearest is the best or the second best at nearly everything", () => {
    const places = DRILLS.map((d) => order(d).indexOf("guldfisken"));
    expect(places.filter((p) => p < 2).length).toBeGreaterThanOrEqual(Math.ceil(DRILLS.length * 0.75));
    // Hands off at Strupen, three others are carried as far as it is: there the four lie within two metres of each other.
    expect(Math.max(...places)).toBeLessThan(5);
  });

  it("lagom is a little better than the old one at every single thing, and not by much", () => {
    for (const d of DRILLS) {
      const { gamla, lagom } = got.get(d.id)!;
      if (d.more) expect(lagom, d.name).toBeGreaterThan(gamla);
      else expect(lagom, d.name).toBeLessThan(gamla);
      if (gamla > 0) expect(Math.max(lagom / gamla, gamla / lagom), d.name).toBeLessThan(2.3);
    }
  });

  it("the card in the shop says what the board does", () => {
    const of = (id: string): Record<BoardId, number> => got.get(id)!;
    const sums: Record<(typeof MEASURES)[number]["key"], (b: BoardId) => number> = {
      paddles: (b) => of("glide")[b],
      turns: (b) => -of("crawl")[b] - of("coin")[b] - of("fast")[b],
      holds: (b) => Math.min(30, boardOf(b).feel.holds) + of("drop")[b],
      flies: (b) => of("spring")[b] + of("spin")[b] / 200,
    };
    for (const { key } of MEASURES)
      for (const a of BOARDS) for (const b of BOARDS) if (a[key] - b[key] >= 2) expect(sums[key](a.id), `${key}: ${a.name} over ${b.name}`).toBeGreaterThan(sums[key](b.id));
  });
});

// ---------------------------------------------------------------- the models

type Gltf = {
  nodes: { name: string; mesh: number; extras?: Record<string, unknown> }[];
  meshes: { primitives: { attributes: Record<string, number>; indices: number; material: number }[] }[];
  accessors: { count: number; min?: number[]; max?: number[] }[];
  materials: { name: string }[];
  images: { name: string; mimeType: string; uri?: string }[];
};

describe("the files of the boards", () => {
  const path = (id: BoardId): string => join(__dirname, `../../public/dyning/board-${id}.v1.glb`);
  const read = (id: BoardId): Gltf => {
    const b = readFileSync(path(id));
    expect(b.toString("latin1", 0, 4)).toBe("glTF");
    return JSON.parse(b.toString("utf8", 20, 20 + b.readUInt32LE(12))) as Gltf;
  };

  it("are light: he waits at the door for one of them", () => {
    let all = 0;
    for (const { id } of BOARDS) {
      const { size } = statSync(path(id));
      expect(size, id).toBeLessThan(330_000);
      all += size;
    }
    expect(all).toBeLessThan(2.5e6);
  });

  it("have a near and a far one in them, as long, as wide and as thick as the game thinks", () => {
    for (const b of BOARDS) {
      const g = read(b.id);
      expect(g.materials.map((m) => m.name)).toEqual([b.id]);
      expect(g.images).toHaveLength(2);
      for (const i of g.images) expect([i.mimeType, i.uri]).toEqual(["image/webp", undefined]);
      const [near, far] = [0, 1].map((k) => g.nodes.find((n) => n.name === `${b.id}_lod${k}`)!);
      const prim = g.meshes[near.mesh].primitives[0];
      expect(g.accessors[prim.indices].count / 3).toBeLessThanOrEqual(4100);
      expect(g.accessors[g.meshes[far.mesh].primitives[0].indices].count / 3).toBeLessThanOrEqual(600);
      const { min, max } = g.accessors[prim.attributes.POSITION];
      expect(max![2]).toBeCloseTo(b.size.nose, 2);
      expect(min![2]).toBeCloseTo(Math.min(b.size.tail, b.size.jet[1]), 2);
      expect(max![0] - min![0]).toBeGreaterThan(b.size.wide - 0.004);
      const { long, wide, thick, tail, nose, deck, plug, jet } = b.size;
      expect(near.extras).toEqual({ long, wide, thick, tail, nose, deck, plug, jet: [...jet] });
    }
  });
});

describe("a board that is still on its way", () => {
  /** A file with the two meshes and nothing on them: enough to see where they go. */
  const file = (id: BoardId): { scene: THREE.Group } => {
    const scene = new THREE.Group();
    for (const k of [0, 1]) {
      const m = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.06, 2 - k), new THREE.MeshStandardMaterial({ map: new THREE.Texture(), roughnessMap: new THREE.Texture() }));
      m.name = `${id}_lod${k}`;
      scene.add(m);
    }
    return { scene };
  };

  it("can be asked for, and is there when it has come", () => {
    const boards = createBoards({ id: "gamla", gltf: file("gamla") });
    expect([boards.has("gamla"), boards.has("sillen")]).toEqual([true, false]);
    const inHand = boards.make("sillen", { near: true, wet: "his" }) as THREE.Mesh;
    const inShop = boards.make("sillen") as THREE.LOD;
    const skins = [inHand.material, (inShop.levels[0].object as THREE.Mesh).material] as THREE.MeshStandardMaterial[];
    const wide = boards.half("sillen");
    expect(wide(0)).toBeCloseTo(boardOf("sillen").size.wide / 2, 3);
    expect(wide(2)).toBe(0);
    standBoard(inShop, [3, 1, 2], 0);
    const stood = inShop.position.clone();

    const came = file("sillen");
    boards.add("sillen", came);
    const [near, far] = came.scene.children as THREE.Mesh[];
    expect(boards.has("sillen")).toBe(true);
    expect(inHand.geometry).toBe(near.geometry);
    expect(inShop.levels.map((l) => (l.object as THREE.Mesh).geometry)).toEqual([near.geometry, far.geometry]);
    // The very materials that somebody may have done something to by now, with the real paint.
    for (const m of skins) expect([m.map, m.bumpMap]).toEqual([boards.print("sillen"), m.roughnessMap]);
    expect(wide(0)).toBeCloseTo(0.25, 3);
    // And it stands where it stood.
    standBoard(inShop, [3, 1, 2], 0);
    expect(inShop.position.distanceTo(stood)).toBe(0);
    boards.dispose();
  });
});
