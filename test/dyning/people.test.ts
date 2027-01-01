import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { LINEUP, LOOKS, NAMED, PEOPLE, wayOf } from "../../lib/dyning/content/people";
import { boardOf } from "../../lib/dyning/content/boards";
import { CHATS } from "../../lib/dyning/content/feed";
import { joinLand, unpackLand, type DistrictFile, type Land, type Spot, type SpotKind } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { readPlane, unpackWorld } from "../../lib/dyning/sea/field";
import { createSea } from "../../lib/dyning/sea/sea";
import { standing, wayside } from "../../lib/dyning/sim/life/board";
import { createPeople, type Now, type People, type Person } from "../../lib/dyning/sim/people";
import { waitAt } from "../../lib/dyning/sim/people/lineup";
import { laneBy, lanesOf } from "../../lib/dyning/sim/people/places";
import type { RideEvent, V3 } from "../../lib/dyning/types";

const LAND = process.env.DYNING_LAND ?? join(__dirname, "../../public/dyning/land.v1.bin");
const WORLD = join(__dirname, "../../public/dyning/world.v1.bin");
const bytes = (f: string): ArrayBuffer => Uint8Array.from(readFileSync(f)).buffer;

// ------------------------------------------------------------------ a square

const FLOOR = 2;
/** The square lies on an island of its own: ninety metres across, and then the sea. */
const ground = (x: number, z: number): number => (Math.abs(x) < 45 && Math.abs(z) < 45 ? FLOOR - 0.05 : -4);

/** A town with one house, benches, tables, a counter, a walk round it and a route straight through. */
function town(more: readonly Spot[] = []): Land {
  const part: DistrictFile = { name: "test", points: [], faces: [], fabric: [], lines: [], routes: [], spots: [], walks: [], lamps: [], named: [] };
  const box = (x0: number, y0: number, z0: number, x1: number, y1: number, z1: number): void => {
    const n = part.points.length / 3;
    for (const x of [x0, x1]) for (const y of [y0, y1]) for (const z of [z0, z1]) part.points.push(x, y, z);
    const quads = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]];
    for (const [a, b, c, d] of quads) {
      part.faces.push(n + a, n + b, n + c, n + a, n + c, n + d);
      part.fabric.push(0, 0);
    }
  };
  const spot = (id: string, k: SpotKind, x: number, y: number, z: number, yaw = 0, note?: string): void => {
    part.spots.push({ id, k, p: [x, FLOOR + y, z], yaw, ...(note ? { note } : {}) });
  };
  box(-44, FLOOR - 1, -44, 44, FLOOR, 44);
  // The house, and a wall one can stand behind.
  box(-14, FLOOR, -14, -6, FLOOR + 5, -6);
  box(10, FLOOR, 8, 20, FLOOR + 3, 8.4);
  // Benches in a row, a table with two chairs, a counter with somebody behind it.
  for (let i = 0; i < 8; i++) {
    const x = -30 + i * 8;
    box(x - 0.7, FLOOR, 23.8, x + 0.7, FLOOR + 0.45, 24.2);
    spot(`bank-${i}`, "sit", x, 0.45, 24, Math.PI);
  }
  for (const [i, x] of [-20, 4, 24].entries()) {
    box(x - 0.4, FLOOR, -24.4, x + 0.4, FLOOR + 0.74, -23.6);
    for (const [k, z, yaw] of [["a", -24.95, 0], ["b", -23.05, Math.PI]] as const) {
      box(x - 0.2, FLOOR, z - 0.2, x + 0.2, FLOOR + 0.45, z + 0.2);
      spot(`bord-${i}${k}`, "eat", x, 0.45, z, yaw);
    }
  }
  box(29.6, FLOOR, -3, 30.4, FLOOR + 1.05, -7);
  spot("bradgarden-hon", "work", 31, 0, -5, -Math.PI / 2, "Barbro");
  spot("prata-barbro", "talk", 29, 0, -5, Math.PI / 2, "Barbro: boards and opinions");
  // Some who stand about; two of them stand where the route runs, one in the middle of the wall, one in the sea.
  for (let i = 0; i < 9; i++) spot(`star-${i}`, "stand", -32 + i * 8, 0, 12 + (i % 3) * 3, i);
  spot("star-lane-1", "stand", 5, 0, 0.4, 0);
  spot("star-lane-2", "stand", -20, 0, -0.9, 0);
  spot("star-wall", "stand", 15, 0, 8.2, 0);
  spot("star-sea", "stand", 60, -2, 0, 0);
  spot("prata-1", "talk", 14, 0, 14, 0);
  spot("prata-2", "talk", 14, 0, 15.2, Math.PI);
  for (let i = 0; i < 6; i++) {
    const a = (i * Math.PI) / 3;
    spot(`elden-${i}`, "sit", -26 + Math.sin(a) * 2, 0.02, 34 + Math.cos(a) * 2, a + Math.PI);
  }
  const y = FLOOR;
  part.walks.push([[-36, y, -18], [0, y, -18], [36, y, -18]], [[36, y, -18], [36, y, 0], [36, y, 18]], [[36, y, 18], [0, y, 18], [-36, y, 18]], [[-36, y, 18], [-36, y, 0], [-36, y, -18]], [[0, y, -18], [0, y, 0], [0, y, 18]]);
  // Along the ground, and once above everybody's head.
  part.routes.push({ id: "rakt", name: "Straight", about: "", grade: 1, start: [-38, y, 0, Math.PI / 2], gates: [[38, y, 0, 1]], coins: [], line: [{ p: [-38, y, 0] }, { p: [38, y, 0] }] });
  part.routes.push({ id: "hogt", name: "High", about: "", grade: 1, start: [-38, y + 5, 12, 0], gates: [[38, y + 5, 12, 1]], coins: [], line: [{ p: [-38, y + 5, 12] }, { p: [38, y + 5, 12] }] });
  part.spots.push(...more);
  return joinLand([part]);
}

const still = (day: number, eye: V3, over: Partial<Now> = {}): Now => ({ day, time: 1000, mode: "foot", man: [eye[0], FLOOR, eye[2]], speed: 0, yaw: 0, camera: { p: eye, dir: [0, 0, 1] }, events: [], stoke: 0, party: false, ...over });
const feet = (p: Person): number => p.p[1] - (p.does === "sit" ? p.seat : 0);
const flat = (a: V3, b: V3): number => Math.hypot(a[0] - b[0], a[2] - b[2]);
const HOURS = [0.02, 0.12, 0.22, 0.27, 0.34, 0.42, 0.5, 0.6, 0.69, 0.72, 0.78, 0.85, 0.93];

/** What must be true of everybody, wherever he is. */
function sound(people: People, land: Land, solid: Solid, where: string): void {
  const lanes = lanesOf(land);
  const t = makeTouch();
  for (const p of people.list) {
    const y = feet(p);
    const id = `${where}: ${p.id} (${p.does})`;
    expect(p.p.every(Number.isFinite), id).toBe(true);
    // Not in the sea and not in the air: there is a floor under him, or a seat.
    expect(p.p[1], id).toBeGreaterThan(0);
    // (A swing hangs in the air, and so does whoever sits on it.)
    if (p.busy !== "swing") {
      expect(solid.floor(p.p[0], p.p[1] + 0.3, p.p[2], 0.65, t), id).toBe(true);
      expect(Math.abs(t.p[1] - p.p[1]), id).toBeLessThan(0.3);
    }
    // Out of the way of whoever runs, unless he walks there himself.
    if (p.does !== "walk" && !p.id.startsWith("walk-")) expect(laneBy(lanes, p.p[0], y, p.p[2], -1, null), id).toBeGreaterThanOrEqual(PEOPLE.clear);
    // Room for his chest.
    if (p.does === "stand" || p.does === "walk") {
      const from: V3 = [p.p[0], p.p[1] + 1.25, p.p[2]];
      let shut = 0;
      for (let i = 0; i < 4; i++) if (solid.ray(from, [Math.sin(i * 1.5708), 0, Math.cos(i * 1.5708)], 0.16, t)) shut++;
      expect(shut, `${id} in a wall`).toBeLessThan(2);
    }
  }
}
function alike(people: People, near: number): string[] {
  const out: string[] = [];
  people.list.forEach((a, i) => people.list.slice(i + 1).forEach((b) => a.look === b.look && Math.hypot(a.p[0] - b.p[0], a.p[1] - b.p[1], a.p[2] - b.p[2]) < near && out.push(`${a.id} and ${b.id}`)));
  return out;
}

describe("dyning: the people, on a square of boxes", () => {
  const land = town();
  const solid = createSolid(land, ground);
  const make = (seed = 7): People => createPeople(land, { ground, solid, seed });

  it("the same hour has the same people, and another hour others", () => {
    const at = (day: number): string => {
      const p = make();
      p.step(1 / 60, still(day, [0, FLOOR + 1.7, -30]));
      return p.list.map((q) => `${q.id}:${q.look}:${q.p.map((v) => v.toFixed(3)).join()}`).join(" ");
    };
    for (const day of HOURS) expect(at(day)).toBe(at(day));
    expect(at(0.5)).not.toBe(at(0.78));
    expect(new Set(HOURS.map(at)).size).toBeGreaterThan(6);
  });

  it("everybody has a floor, room, and is out of a runner's way, at every hour", () => {
    for (const day of HOURS) {
      const p = make();
      for (let i = 0; i < 60; i++) p.step(1 / 30, still(day, [0, FLOOR + 1.7, -30]));
      sound(p, land, solid, `day ${day}`);
      expect(alike(p, PEOPLE.apart)).toEqual([]);
      expect(p.list.map((q) => q.id)).not.toContain("star-sea");
    }
  });

  it("nobody comes or goes where one is looking", () => {
    const people = make();
    const t = makeTouch();
    // Half of the picture's corner angle at 60 degrees and 16:9 is under fifty.
    const cone = Math.cos((50 * Math.PI) / 180);
    const sees = (eye: V3, dir: V3, p: V3): boolean => {
      const to: V3 = [p[0] - eye[0], p[1] + 1.5 - eye[1], p[2] - eye[2]];
      const d = Math.hypot(...to);
      if (d > PEOPLE.hidden || (to[0] * dir[0] + to[1] * dir[1] + to[2] * dir[2]) / d < cone) return false;
      return !solid.ray(eye, [to[0] / d, to[1] / d, to[2] / d], d - 0.3, t);
    };
    let before = new Map<string, V3>();
    let changes = 0;
    const wrong: string[] = [];
    for (let i = 0; i < 9000; i++) {
      // He goes round the square and looks about, and a whole day goes by in five minutes.
      const s = i / 30;
      const eye: V3 = [Math.sin(s * 0.07) * 24, FLOOR + 1.8, Math.cos(s * 0.09) * 22];
      const yaw = s * 0.33 + Math.sin(s * 0.6);
      const dir: V3 = [Math.sin(yaw), 0, Math.cos(yaw)];
      people.step(1 / 30, still((0.3 + s / 300) % 1, eye, { time: 1000 + s, camera: { p: eye, dir } }));
      const now = new Map<string, V3>(people.list.map((p) => [p.id, [...p.p] as V3]));
      if (i > 0) {
        const look = (some: Map<string, V3>, others: Map<string, V3>, what: string): void => {
          for (const [id, p] of some) {
            if (others.has(id)) continue;
            changes++;
            // (Whoever gets up is another one from then on, at the same place.)
            if (sees(eye, dir, p) && ![...others.values()].some((q) => flat(q, p) < 0.8)) wrong.push(`${id} ${what} at ${s.toFixed(1)}`);
          }
        };
        look(now, before, "came");
        look(before, now, "went");
      }
      before = now;
    }
    expect(changes).toBeGreaterThan(40);
    expect(wrong).toEqual([]);
  });

  it("nobody meets himself: never two of one look close together, whoever walks where", () => {
    const people = make();
    const met = new Set<string>();
    for (let i = 0; i < 7200; i++) {
      const s = i / 30;
      const eye: V3 = [Math.sin(s * 0.05) * 20, FLOOR + 1.8, -26];
      people.step(1 / 30, still(0.68, eye, { time: 1000 + s, camera: { p: eye, dir: [0, 0, 1] } }));
      if (i % 15 === 0) for (const m of alike(people, 10.5)) met.add(m);
    }
    expect([...met]).toEqual([]);
  });

  it("whoever can be talked to is there, and whoever is there can be talked to", () => {
    const people = make();
    let there = 0;
    for (const day of HOURS) {
      const p = day === HOURS[0] ? people : make();
      for (let i = 0; i < 30; i++) p.step(1 / 30, still(day, [20, FLOOR + 1.7, 0]));
      for (const s of land.spots.filter((q) => q.k === "talk")) {
        const near = p.list.find((q) => q.does !== "walk" && flat(q.p, s.p) < 2.3);
        if (p.at(s.id)) {
          there++;
          expect(near, `${s.id} at ${day}`).toBeDefined();
        } else expect(p.list.some((q) => q.id === s.id), `${s.id} at ${day}`).toBe(false);
      }
      expect(p.at("bank-1")).toBe(false);
      expect(p.at("nobody")).toBe(false);
    }
    expect(there).toBeGreaterThan(4);
  });

  it("Barbro is behind her counter in the day, answers when she is spoken to, and has gone home at night", () => {
    const p = make();
    const eye: V3 = [27, FLOOR + 1.7, -5];
    const say = (events: readonly RideEvent[], seconds: number, day = 0.6): void => {
      for (let i = 0; i < seconds * 30; i++) p.step(1 / 30, still(day, eye, { man: [29, FLOOR, -5], camera: { p: eye, dir: [1, 0, 0] }, events: i ? [] : events }));
    };
    say([], 1);
    const her = p.list.find((q) => q.who === "Barbro");
    expect(her).toBeDefined();
    expect(her!.look).toBe(0);
    expect(p.at("prata-barbro")).toBe(true);
    say([{ k: "use", what: "talk", id: "prata-barbro", pos: [29, FLOOR, -5], note: null }], 0.2);
    say([{ k: "say", who: "Barbro", text: "Back already.", seconds: 3 }], 1);
    expect(her!.speaks).toBeGreaterThan(0.5);
    expect(her!.heed).toBeGreaterThan(0.8);
    const mouth = p.where("Barbro");
    expect(mouth).not.toBeNull();
    expect(flat(mouth!, her!.p)).toBeLessThan(0.3);
    expect(mouth![1]).toBeGreaterThan(FLOOR + 1.2);
    expect(p.where("")).toEqual(mouth);
    say([], 5);
    expect(her!.speaks).toBeLessThan(0.05);
    const night = make();
    night.step(1 / 60, still(0.05, eye));
    expect(night.at("prata-barbro")).toBe(false);
    expect(night.where("Barbro")).toBeNull();
  });

  it("whoever he runs at steps aside in time, and says so", () => {
    let met = 0;
    let oh = 0;
    for (const seed of [1, 2, 3, 4, 5, 6]) {
      for (const day of [0.5, 0.7, 0.78]) {
        const p = make(seed);
        const eye: V3 = [0, FLOOR + 2, 0];
        p.step(1 / 60, still(day, eye));
        const who = p.list.find((q) => q.does === "stand" && q.id.startsWith("star-"));
        if (!who) continue;
        met++;
        const to: V3 = [who.p[0], who.p[1], who.p[2]];
        const a = 0.7 * seed;
        let least = 9;
        const him: V3 = [to[0] + Math.sin(a) * 9, FLOOR, to[2] + Math.cos(a) * 9];
        for (let i = 0; i < 110; i++) {
          him[0] -= Math.sin(a) * (6 / 60);
          him[2] -= Math.cos(a) * (6 / 60);
          p.step(1 / 60, still(day, [him[0], FLOOR + 1.8, him[2]], { man: him, speed: 6, yaw: a + Math.PI, time: 1000 + i / 60 }));
          least = Math.min(least, flat(him, who.p));
          if (p.voices.some((v) => v.kind === "oh")) oh++;
        }
        expect(least, `${who.id}, seed ${seed}`).toBeGreaterThan(0.42);
        // And back again when he has gone.
        for (let i = 0; i < 300; i++) p.step(1 / 60, still(day, [him[0], FLOOR + 1.8, him[2]], { man: him }));
        const back = p.list.find((q) => q.id === who.id);
        if (back) expect(flat(back.p, to)).toBeLessThan(0.1);
      }
    }
    expect(met).toBeGreaterThan(5);
    expect(oh).toBeGreaterThan(2);
  });

  it("heads turn when he comes by, and turn back", () => {
    const p = make();
    const most = new Map<string, number>();
    for (let i = 0; i < 600; i++) {
      const s = i / 60;
      const him: V3 = [-34 + s * 6.8, FLOOR, 21.6];
      p.step(1 / 60, still(0.7, [him[0] - 3, FLOOR + 2, 20], { man: him, speed: 6.8, yaw: Math.PI / 2, time: 1000 + s }));
      for (const q of p.list) if (q.id.startsWith("bank-") && q.at && flat(q.at, him) < 0.1) most.set(q.id, Math.max(most.get(q.id) ?? 0, q.heed));
    }
    expect(most.size).toBeGreaterThan(0);
    for (const v of most.values()) expect(v).toBeGreaterThan(0.6);
    for (let i = 0; i < 900; i++) p.step(1 / 60, still(0.7, [34, FLOOR + 2, -34], { man: [40, FLOOR, -40] }));
    for (const q of p.list) if (most.has(q.id) && q.heed > 0.1) expect(flat(q.at!, [40, 0, -40])).toBeGreaterThan(1);
  });

  it("a good ride, a dive and a gold run are seen and cheered, a fall is winced at", () => {
    const after = (e: RideEvent, mode: Now["mode"] = "foot"): Map<string, number> => {
      const p = make();
      const eye: V3 = [0, FLOOR + 2, 8];
      const seen = new Map<string, number>();
      for (let i = 0; i < 30; i++) p.step(1 / 30, still(0.7, eye));
      const shown = new Set<string>();
      for (let i = 0; i < 75; i++) {
        p.step(1 / 30, still(0.7, eye, { mode, events: i ? [] : [e], time: 1001 + i / 30 }));
        for (const q of p.list) {
          if (!q.mood || shown.has(q.id + q.mood)) continue;
          shown.add(q.id + q.mood);
          seen.set(q.mood, (seen.get(q.mood) ?? 0) + 1);
        }
      }
      return seen;
    };
    const joy = (m: Map<string, number>): number => (m.get("clap") ?? 0) + (m.get("cheer") ?? 0) + (m.get("wave") ?? 0) + (m.get("shaka") ?? 0);
    expect(joy(after({ k: "plunge", height: 9, score: 7.5 } as RideEvent))).toBeGreaterThan(3);
    expect(joy(after({ k: "route", id: "rakt", did: "end", medal: "gold" } as RideEvent))).toBeGreaterThan(3);
    const fall = after({ k: "tumble" } as RideEvent);
    expect((fall.get("wince") ?? 0) + (fall.get("laugh") ?? 0)).toBeGreaterThan(0);
    expect(joy(fall)).toBe(0);
  });

  it("while a route is run, whoever walks stands back from it", () => {
    const lanes = lanesOf(land);
    const p = make();
    const near: string[] = [];
    for (let i = 0; i < 3600; i++) {
      const s = i / 30;
      const him: V3 = [-38 + ((s * 5) % 76), FLOOR, 0];
      p.step(1 / 30, still(0.7, [him[0] - 4, FLOOR + 2, 0], { time: 1000 + s, man: him, speed: 5, yaw: Math.PI / 2, camera: { p: [him[0] - 4, FLOOR + 2, 0], dir: [1, 0, 0] }, events: i === 30 ? [{ k: "route", id: "rakt", did: "start" } as RideEvent] : [] }));
      if (s > 20) for (const q of p.list) if (laneBy(lanes, q.p[0], q.p[1], q.p[2], 0, null) < 0.75) near.push(`${q.id} at ${s.toFixed(1)}`);
    }
    expect(near.length / 3000).toBeLessThan(0.02);
  });

  describe("whoever is out walking goes round what somebody left on his way, and back to his line:", () => {
    /** Sixteen seconds of everybody who walks, from the same beginning. */
    const go = (seed: number, round: People["round"]): Map<string, V3[]> => {
      const p = make(seed);
      p.round = round;
      const ways = new Map<string, V3[]>();
      for (let i = 0; i < 30 * 16; i++) {
        p.step(1 / 30, still(0.6, [20, FLOOR + 2, -5], { time: 1000 + i / 30 }));
        for (const q of p.list) if (q.id.startsWith("walk-")) ways.set(q.id, [...(ways.get(q.id) ?? []), [...q.p]]);
      }
      return ways;
    };
    /** From him to the line of it, from so far behind its place to so far before it, m. */
    const from = (q: V3, o: V3, yaw: number, back: number, fore: number): number => {
      const [dx, dz] = [q[0] - o[0], q[2] - o[2]];
      const l = Math.max(back, Math.min(fore, dx * Math.sin(yaw) + dz * Math.cos(yaw)));
      return Math.hypot(dx - Math.sin(yaw) * l, dz - Math.cos(yaw) * l);
    };
    /** Puts something in the way of three of them, turned three ways. */
    const put = (left: (at: V3, yaw: number) => People["round"][number], back: number, fore: number): void => {
      let many = 0;
      for (let seed = 1; seed < 20 && many < 3; seed++) for (const [id, way] of go(seed, [])) {
        const at = way[30 * 7];
        // Somebody who is on his way all the time.
        if (way.length < 30 * 16 || way.some((q, i) => i > 90 && i < 360 && flat(q, way[i - 15]) < 0.35)) continue;
        many++;
        for (const yaw of [0, 0.8, 1.6]) {
          const now = go(seed, [left(at, yaw)]).get(id)!;
          const least = Math.min(...now.slice(60).map((q) => from(q, at, yaw, back, fore)));
          expect(least, `${id}, it lies at ${yaw}`).toBeGreaterThan(0.42);
          expect(flat(now[30 * 15], way[30 * 15]), `${id}, afterwards`).toBeLessThan(0.3);
          // No leaps on the way round it.
          expect(Math.max(...now.slice(1).map((q, i) => flat(q, now[i])))).toBeLessThan(0.09);
        }
        if (many >= 3) break;
      }
      expect(many).toBeGreaterThan(1);
    };

    it("a moped", () => put((p, yaw) => ({ p, yaw, runs: false }), -0.88, 0.88));

    for (const id of ["potatisen", "mormors"] as const) it(`his board, ${id}, where it lies`, () => {
      const { tail, nose } = boardOf(id).size;
      put((pos, yaw) => wayside({ id, at: "ground", pos, forward: [Math.sin(yaw), 0, Math.cos(yaw)], up: [0, -1, 0] }), tail, nose);
    });

    it("his board, where it stands in the sand", () => put((at, yaw) => {
      const how = standing("gamla", at[0], at[1], at[2], yaw, 0.17);
      return wayside({ id: "gamla", at: "ground", pos: how.p, forward: how.f, up: how.n });
    }, 0, 0));

    it("and whoever turns round where his way ends, or before his double, does not leap to the other side of it", () => {
      let many = 0;
      for (let seed = 1; seed < 80; seed++) for (const [id, way] of go(seed, [])) {
        for (let i = 1; i < way.length; i++) {
          const d = flat(way[i], way[i - 1]);
          // Further than this it is another one, who came where nobody looks.
          if (d < 3) expect(d, `${id} of ${seed} at ${i}`).toBeLessThan(0.1);
        }
        // So far he goes in every second: one way at first, and back later on.
        const legs = way.filter((_, i) => i % 30 === 0).map((q, i, a) => (i ? [q[0] - a[i - 1][0], q[2] - a[i - 1][2]] : [0, 0]));
        if (legs.some((q, i) => legs.slice(i).some((o) => q[0] * o[0] + q[1] * o[1] < -0.4))) many++;
      }
      expect(many).toBeGreaterThan(2);
    });

    it("and whoever stops beside it stands beside it, and not on it, until he walks on", () => {
      const { tail, nose, wide } = boardOf("lagom").size;
      let many = 0;
      for (let seed = 1; seed < 200 && many < 4; seed++) for (const [id, way] of go(seed, [])) {
        // Here he has just come to a stop, and stands for three seconds and more.
        const i = way.findIndex((q, k) => k > 90 && k + 90 < way.length && flat(q, way[k + 90]) < 0.05 && flat(q, way[k - 15]) > 0.15);
        if (way.length < 30 * 16 || i < 0) continue;
        many++;
        for (const yaw of [0, 0.8, 1.6]) {
          const now = go(seed, [wayside({ id: "lagom", at: "ground", pos: way[i], forward: [Math.sin(yaw), 0, Math.cos(yaw)], up: [0, 1, 0] })]).get(id)!;
          expect(Math.min(...now.slice(60).map((q) => from(q, way[i], yaw, tail, nose))), `${id} of ${seed}, it lies at ${yaw}`).toBeGreaterThan(wide / 2 + 0.05);
          // Nor does he shuffle about there.
          expect(flat(now[i + 45], now[i + 85]), `${id} of ${seed}, it lies at ${yaw}`).toBeLessThan(0.05);
        }
        if (many >= 4) break;
      }
      expect(many).toBeGreaterThan(1);
    });

    it("and not one that is under his arm", () => {
      for (const at of ["feet", "arm", "water", "rack"] as const) expect(wayside({ id: "gamla", at, pos: [0, FLOOR, 0], forward: [0, 0, 1], up: [0, 1, 0] }).runs, at).toBe(true);
    });
  });

  it("says where one of them is, so that a board he has whistled for does not turn up in somebody's feet", () => {
    const p = make();
    for (let i = 0; i < 30; i++) p.step(1 / 30, still(0.5, [0, FLOOR + 1.7, -30]));
    expect(new Set(p.list.map((b) => b.does)).size).toBeGreaterThan(1);
    for (const b of p.list) {
      const y = feet(b);
      const at = (ahead: number, up = 0): V3 => [b.p[0] + Math.sin(b.yaw) * ahead, y + up, b.p[2] + Math.cos(b.yaw) * ahead];
      const id = `${b.id} (${b.does})`;
      // Where he stands, where his toes are when he sits, and along all of him when he lies; also for something that lies there or leans.
      for (const q of [at(0), at(0, 0.1), at(0, 1), at(b.does === "sit" ? b.feet + 0.3 : 0.5)]) expect(p.stands(q), id).toBe(true);
      // Not on the floor above him.
      expect(p.stands(at(0, 3)), id).toBe(false);
      // And no further round him than it takes.
      const clear = (q: V3): boolean => p.list.every((o) => flat(o.p, q) > 2);
      for (const q of [at(2.1), at(-2.1)]) if (clear(q)) expect(p.stands(q), id).toBe(false);
    }
  });

  it("at the party twenty dance round the fire", () => {
    const p = make();
    const eye: V3 = [-26, FLOOR + 1.8, 22];
    for (let i = 0; i < 60; i++) p.step(1 / 30, still(0.85, eye, { party: true }));
    const fire: V3 = [-26, FLOOR, 34];
    const there = p.list.filter((q) => flat(q.p, fire) < 9);
    expect(there.filter((q) => q.does === "dance").length).toBeGreaterThanOrEqual(14);
    expect(there.length).toBeGreaterThanOrEqual(18);
    const quiet = make();
    for (let i = 0; i < 60; i++) quiet.step(1 / 30, still(0.85, eye));
    expect(quiet.list.filter((q) => q.does === "dance")).toEqual([]);
  });

  it("whoever is somewhere else just now is not at his place as well", () => {
    const p = make();
    const eye: V3 = [27, FLOOR + 1.7, -5];
    p.elsewhere = new Set(["Barbro"]);
    p.step(1 / 60, still(0.6, eye));
    expect(p.at("prata-barbro")).toBe(false);
    expect(p.due("prata-barbro", 0.6)).toBe(false);
    p.elsewhere = new Set();
    // He looks the other way, and she is back.
    for (let i = 0; i < 150; i++) p.step(1 / 30, still(0.6, eye, { camera: { p: eye, dir: [-1, 0, 0] } }));
    expect(p.at("prata-barbro")).toBe(true);
  });

  it("what is only read, or happens to him, is said by nobody: not by the one he spoke to last either", () => {
    const p = make();
    const eye: V3 = [27, FLOOR + 1.7, -5];
    const go = (events: RideEvent[], seconds = 0.5): void => {
      for (let i = 0; i < seconds * 30; i++) p.step(1 / 30, still(0.6, eye, i ? {} : { events }));
    };
    const speaks = (): boolean => p.list.some((q) => q.id === "bradgarden-hon" && q.speaks > 0.3);
    const at: V3 = [29, FLOOR, -5];
    go([], 2);
    // Whoever has no name says it when he is spoken to: one goes with the other.
    go([{ k: "use", what: "talk", id: "prata-barbro", pos: at, note: null }, { k: "say", who: "", text: "Hm", seconds: 2 }]);
    expect(speaks()).toBe(true);
    go([], 6);
    expect(speaks()).toBe(false);
    go([{ k: "use", what: "sign", id: "prata-1", pos: at, note: null }, { k: "say", who: "", text: "Back soon", seconds: 2 }]);
    expect(speaks()).toBe(false);
    go([], 6);
    go([{ k: "say", who: "", text: "One cone fewer", seconds: 2 }]);
    expect(speaks()).toBe(false);
  });

  it("whoever waits for something he brings is there, he alone, and is gone again unseen when nobody waits", () => {
    const eye: V3 = [14, FLOOR + 1.7, 22];
    const there = { camera: { p: eye, dir: [0, 0, -1] as V3 } };
    const away = { camera: { p: eye, dir: [0, 0, 1] as V3 } };
    const p = make();
    const day = HOURS.find((d) => !p.due("prata-1", d) && !p.due("prata-2", d))!;
    expect(day).toBeDefined();
    p.step(1 / 60, still(day, eye, there));
    expect(p.at("prata-1")).toBe(false);
    const before = new Set(p.list.map((q) => q.id));
    const wait = new Set<string>();
    p.awaited = wait;
    wait.add("prata-1");
    // Not before his eyes.
    for (let i = 0; i < 120; i++) p.step(1 / 30, still(day, eye, there));
    expect(p.at("prata-1")).toBe(false);
    for (let i = 0; i < 60; i++) p.step(1 / 30, still(day, eye, away));
    expect(p.at("prata-1")).toBe(true);
    expect(p.at("prata-2")).toBe(false);
    // Nobody else has come for it.
    for (let i = 0; i < 60; i++) p.step(1 / 30, still(day, eye, there));
    expect(p.at("prata-1")).toBe(true);
    expect(p.list.filter((q) => !before.has(q.id) && !q.id.startsWith("walk-")).map((q) => q.id)).toEqual(["prata-1"]);
    // He has got it: as long as one looks he stands there or walks off, and then he has gone.
    wait.clear();
    let last: V3 | null = p.list.find((q) => q.id === "prata-1")!.p;
    for (let i = 0; i < 900 && last; i++) {
      p.step(1 / 30, still(day, eye, there));
      const q: Person | undefined = p.list.find((o) => o.id === "prata-1");
      if (q) expect(flat(q.p, last), `at ${i}`).toBeLessThan(0.2);
      last = q ? [...q.p] : null;
      if (!q) expect(p.list.some((o) => o.id === "prata-1")).toBe(false);
    }
    for (let i = 0; i < 60; i++) p.step(1 / 30, still(day, eye, away));
    expect(p.at("prata-1")).toBe(false);
  });

  it("four have a ball: one ball, from hand to hand, and it never jumps", () => {
    const four = [[28, 28, 1.57], [28, 32, 1.57], [34, 28, -1.57], [34, 32, -1.57]].map(([x, z, yaw], i): Spot => ({ id: `sand-boll-${i}`, k: "play", p: [x, FLOOR, z], yaw }));
    const court = town(four);
    const p = createPeople(court, { ground, solid: createSolid(court, ground) });
    const day = [0.45, 0.5, 0.55, 0.6, 0.65, 0.7].find((d) => p.due("sand-boll-0", d));
    expect(day).toBeDefined();
    // All of them, or none.
    for (const s of four) expect(p.due(s.id, day!)).toBe(true);
    const eye: V3 = [31, FLOOR + 1.8, 22];
    const touched = new Set<string>();
    let last: V3 | null = null;
    for (let i = 0; i < 1200; i++) {
      p.step(1 / 60, still(day!, eye, { time: 1000 + i / 60 }));
      const balls = p.list.filter((q) => q.ball);
      expect(balls.length).toBe(1);
      const [x, y, z] = balls[0].ball!;
      expect(y).toBeGreaterThan(FLOOR + 1.2);
      expect(y).toBeLessThan(FLOOR + 5);
      if (last) expect(Math.hypot(x - last[0], y - last[1], z - last[2]), `at ${i}`).toBeLessThan(0.2);
      last = [x, y, z];
      for (const q of p.list) {
        if (q.hit <= 0.9) continue;
        touched.add(q.id);
        expect(flat(q.p, last)).toBeLessThan(0.8);
      }
    }
    expect([...touched].sort()).toEqual(four.map((s) => s.id));
  });

  it("never more than so many, and the nearest first", () => {
    const p = make();
    p.most = 9;
    for (let i = 0; i < 300; i++) p.step(1 / 30, still(0.7, [0, FLOOR + 2, 20], { time: 1000 + i / 30 }));
    expect(p.list.length).toBeLessThanOrEqual(9);
    expect(p.list.length).toBeGreaterThan(5);
    p.list.forEach((q, i) => i && expect(q.far).toBeGreaterThanOrEqual(p.list[i - 1].far));
  });

  it("an island with nothing on it has nobody on it, and nothing breaks", () => {
    const p = createPeople(joinLand([]), { ground });
    for (let i = 0; i < 10; i++) p.step(1 / 30, still(0.7, [0, 3, 0], { events: [{ k: "say", who: "Barbro", text: "", seconds: 1 } as RideEvent] }));
    expect(p.list).toEqual([]);
    expect(p.near([0, 2, 0])).toBe(0);
    expect(p.where("")).toBeNull();
    expect(p.awake(0.5)).toBe(0);
  });
});

describe("dyning: the people, out on the water", async () => {
  const sea = createSea(await unpackWorld(bytes(WORLD)));
  it.each(["plask", "langdans"] as const)("%s: they wait beyond the break and beside it, and even a set only lifts them", (at) => {
    const p = createPeople(joinLand([]), { ground: () => -5, sea });
    const s = LINEUP.filter((q) => q.at === at);
    const w = waitAt(sea, at, s[0].along, s[0].out);
    expect(w).not.toBeNull();
    const eye: V3 = [w!.a, 3, w!.b + 9];
    const was = new Map<string, number>();
    const boards = new Set<string>();
    let up = -9;
    let down = 9;
    for (let i = 0; i < 3600; i++) {
      p.step(1 / 30, still(0.33, eye, { time: 1000 + i / 30, mode: "surf", man: [w!.a + 15, 0.5, w!.b] }));
      for (const q of p.list) {
        expect(q.does).toBe("straddle");
        boards.add(q.board!);
        // Nothing ever breaks where they are.
        expect(readPlane(sea.world.B, sea.world.size, q.p[0], q.p[2]), q.id).toBeLessThan(-0.5);
        expect(q.tilt[1], q.id).toBeGreaterThan(0.75);
        expect(Math.abs(q.p[1] - (was.get(q.id) ?? q.p[1])), q.id).toBeLessThan(0.2);
        was.set(q.id, q.p[1]);
        up = Math.max(up, q.p[1]);
        down = Math.min(down, q.p[1]);
      }
    }
    expect(was.size).toBeGreaterThan(1);
    expect(boards.size).toBe(was.size);
    expect(up - down).toBeGreaterThan(0.6);
  });
});

describe("dyning: the people, as they are written down", () => {
  it("whoever has a name is one of the twelve and has something to say", () => {
    for (const n of NAMED) {
      expect(LOOKS[n.look], n.who).toBeDefined();
      expect(CHATS[n.who], n.who).toBeDefined();
    }
    expect(new Set(LOOKS.map((l) => l.id)).size).toBe(12);
  });
  it("what is his is not for them: nobody stands in his wardrobe", () => {
    for (const k of ["board", "wear", "bell", "sign", "radio", "hammock", "photo", "door", "rack"] as const) expect(wayOf(k, "x", undefined)).toBeNull();
    for (const k of ["sit", "lean", "stand", "lie", "dance", "fish", "work", "play", "eat", "talk", "sell"] as const) expect(wayOf(k, "x", undefined)).not.toBeNull();
  });
});

// -------------------------------------------------------------- the real one


describe.runIf(existsSync(LAND))("dyning: the people, on the real island", async () => {
  if (!existsSync(LAND)) return;
  const land = await unpackLand(bytes(LAND));
  const survey = surveyOf(await unpackWorld(bytes(WORLD)));
  const solid = createSolid(land, survey.groundAt, groundFabric(survey));
  const make = (): People => createPeople(land, { ground: survey.groundAt, solid });

  it("sixty to two hundred and sixty are up, whatever the hour", () => {
    const p = make();
    for (let day = 0; day < 1; day += 0.02) {
      const n = p.awake(day);
      expect(n, `at ${day.toFixed(2)}`).toBeGreaterThanOrEqual(60);
      expect(n, `at ${day.toFixed(2)}`).toBeLessThanOrEqual(260);
    }
  });

  it.each([["kallbad-5", "prata-glass", 40], ["kallbad-5", "prata-glass", 24], ["flaskpost-lucka", "byn-1", 40], ["flaskpost-lucka", "byn-1", 24], ["tree_library_talk", "prata-bageri", 40], ["tree_library_talk", "prata-bageri", 24]] as const)("%s: whoever waits for what he brings from %s is there when he comes, with %i about, and has not come before his eyes", (id, from, most) => {
    const spot = (s: string): Spot => land.spots.find((q) => q.id === s)!;
    const [a, b] = [spot(from).p, spot(id).p];
    const far = Math.hypot(b[0] - a[0], b[2] - a[2]);
    for (let day = 0.26; day < 0.92; day += 0.06) {
      const p = make();
      p.most = most;
      p.awaited = new Set([id]);
      // How far there was left to go when the place was last empty.
      let empty = far;
      // As the gull flies, as fast as he runs, and looking there all the way.
      for (let s = 0; s < far - 3; s += 8.2 / 30) {
        const k = s / far;
        const x = a[0] + (b[0] - a[0]) * k;
        const z = a[2] + (b[2] - a[2]) * k;
        const y = Math.max(a[1] + (b[1] - a[1]) * k, survey.groundAt(x, z)) + 2;
        const dir: V3 = [(b[0] - x) / (far - s), (b[1] + 1 - y) / (far - s), (b[2] - z) / (far - s)];
        const l = Math.hypot(...dir);
        p.step(1 / 30, { ...still(day, [x, y, z], { camera: { p: [x, y, z], dir: dir.map((v) => v / l) as V3 } }), man: [x, y - 1.7, z] });
        if (!p.at(id)) empty = far - s;
        expect(p.list.length).toBeLessThanOrEqual(most);
      }
      expect(p.at(id), `at ${(day * 24).toFixed(1)}`).toBe(true);
      expect(empty, `at ${(day * 24).toFixed(1)}`).toBeGreaterThan(Math.min(60, far - 6));
    }
  });

  it("whoever waits at the hatch in the crater does not talk to the air: only when he is spoken to", () => {
    const at = land.spots.find((q) => q.id === "flaskpost-lucka")!;
    const eye: V3 = [at.p[0] + Math.sin(at.yaw) * 4, at.p[1] + 1.7, at.p[2] + Math.cos(at.yaw) * 4];
    const cam = { p: eye, dir: [-Math.sin(at.yaw), 0, -Math.cos(at.yaw)] as V3 };
    const p = make();
    p.awaited = new Set([at.id]);
    const him = (): Person | undefined => p.list.find((q) => q.id === at.id);
    for (let i = 0; i < 90; i++) {
      p.step(1 / 30, still(0.3, eye, { camera: cam }));
      expect(him()?.busy).toBe("hips");
    }
    p.step(1 / 30, still(0.3, eye, { camera: cam, events: [{ k: "use", what: "talk", id: at.id, pos: at.p, note: null }, { k: "say", who: "", text: "Hm", seconds: 3 }] }));
    for (let i = 0; i < 10; i++) p.step(1 / 30, still(0.3, eye, { camera: cam }));
    expect(him()?.busy).toBe("talk");
    for (let i = 0; i < 450; i++) p.step(1 / 30, still(0.3, eye, { camera: cam }));
    expect(him()?.busy).toBe("hips");
  });

  it.each([5, 7])("nobody who is out walking stands for ever before somebody he cannot get past: he turns round (%i)", (seed) => {
    // The pier of the bath house is narrow, and they sit and stand on both sides of it.
    const eye: V3 = [-92, 8, 14];
    const p = createPeople(land, { ground: survey.groundAt, solid, seed });
    p.most = 40;
    const stood = new Map<string, { p: V3; since: number }>();
    for (let i = 0; i < 30 * 75; i++) {
      p.step(1 / 30, { ...still(0.45, eye, { time: 1000 + i / 30 }), man: [eye[0], 200, eye[2]] });
      for (const q of p.list) {
        if (!q.id.startsWith("walk-")) continue;
        const s = stood.get(q.id);
        if (!s || flat(s.p, q.p) > 0.3) stood.set(q.id, { p: [...q.p], since: i });
        // Nobody halts for longer than twelve seconds of his own accord.
        else expect((i - s.since) / 30, `${q.id} at ${q.p.map((v) => v.toFixed(1))}`).toBeLessThan(14);
      }
    }
  });

  /** Where he is most: the square, the bar, the dance floor, the pier, the beach, the trees, the high town, the lighthouse's mast, the village. */
  const PLACES: Record<string, V3> = { square: [100, 4.65, -92], bar: [122, 2.92, -62], dance: [89, 2.92, -58], pier: [-92, 3.9, 6], beach: [10, 1.4, -44], trees: [-214, 15.3, -160], shop: [18, 4.7, -84], high: [66, 9.65, -118], radio: [-60, 127.5, -360], village: [470, 2.3, -90] };
  it.each(Object.keys(PLACES))("%s: on the floor, in nobody's way, nobody twice", (name) => {
    const at = PLACES[name];
    let all = 0;
    for (const day of [0.27, 0.5, 0.7, 0.78, 0.9]) {
      const p = make();
      const eye: V3 = [at[0], at[1] + 1.8, at[2] + 3.5];
      for (let i = 0; i < 40; i++) p.step(1 / 30, { ...still(day, eye), man: at });
      sound(p, land, solid, `${name} at ${day}`);
      expect(alike(p, PEOPLE.apart)).toEqual([]);
      all += p.list.length;
    }
    expect(all).toBeGreaterThan(5);
  });
});
