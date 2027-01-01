import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { BOARDS, boardOf } from "../../lib/dyning/content/boards";
import { breakAt } from "../../lib/dyning/content/breaks";
import { clockText, promptWords } from "../../lib/dyning/content/copy";
import { CARRIES, type Carry, type ErrandId } from "../../lib/dyning/content/errands";
import { AWAY, CAST, CHATS, CUES, KNOCKS, LINES, personOf, SHORT, SOLD, SOLD_LAST, topicOf, TOPICS, type Cue, type Facts } from "../../lib/dyning/content/feed";
import { FLOATS } from "../../lib/dyning/content/floats";
import { NAMED } from "../../lib/dyning/content/people";
import { SOLIDS } from "../../lib/dyning/content/places";
import { WALLS } from "../../lib/dyning/content/prints";
import { MEDALS, medalFor, medalsOf } from "../../lib/dyning/content/routes";
import { AGAIN, garmentOf, kr, PAY, RESTED, ridePay, routePay, STOKE, whole } from "../../lib/dyning/content/shop";
import { FIRST_LOOK } from "../../lib/dyning/content/wardrobe";
import { FABRICS, joinLand, unpackLand, type DistrictFile, type Fabric, type Land, type Route, type Spot } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf, type Survey } from "../../lib/dyning/land/survey";
import { createRig } from "../../lib/dyning/render/camera";
import { createStore, type StorageLike } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import { createErrands, type Errands } from "../../lib/dyning/sim/errands";
import { createGameState, type Guest, type Ways } from "../../lib/dyning/sim/game-state";
import { createPlank, PLANK, standing } from "../../lib/dyning/sim/life/board";
import { createChannels } from "../../lib/dyning/sim/life/channels";
import { createCoins, hidingPlaces } from "../../lib/dyning/sim/life/coins";
import { createGossip, fill, took } from "../../lib/dyning/sim/life/gossip";
import { createHere, type Offer } from "../../lib/dyning/sim/life/here";
import { doorOf, MORNING, postOf, yardOf } from "../../lib/dyning/sim/life/doors";
import { homeRacks, whose } from "../../lib/dyning/sim/life/island";
import { createPurse } from "../../lib/dyning/sim/life/purse";
import { createTeacher, sees } from "../../lib/dyning/sim/life/teach";
import { createGhost, packTrack, unpackTrack, type Track } from "../../lib/dyning/sim/life/track";
import { makeRider } from "../../lib/dyning/sim/rider";
import { ROAM, type Roam, type Seat } from "../../lib/dyning/sim/roam";
import { placeRider } from "../../lib/dyning/sim/world";
import { createWalker, type Walker } from "../../lib/dyning/sim/walker";
import type { BoardId, BreakId, Controls, Life, LooseBoard, RideEvent, RideResult, Steps, V3 } from "../../lib/dyning/types";

/**
 * Life on land: a robot lives a whole little one on a small island of boxes
 * on the real beach, by the keys a player has. He rides in, walks, finds
 * coins, runs a route, buys a board with what he made and rides that one
 * out again. After it each rule by itself: the board that cannot be lost,
 * the money that adds up, the words that have to be so.
 */

// ---------------------------------------------------------------- a small island of boxes

type Box = { at: V3; size: V3; fabric?: Fabric };

/** Each stands with the middle of its foot at `at`. */
function boxes(list: readonly Box[]): Pick<DistrictFile, "points" | "faces" | "fabric"> {
  const points: number[] = [];
  const faces: number[] = [];
  const fabric: number[] = [];
  for (const { at: [x, y, z], size: [w, h, d], fabric: f = "stone" } of list) {
    const o = points.length / 3;
    for (const [i, j, k] of [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1], [0, 1, 0], [1, 1, 0], [1, 1, 1], [0, 1, 1]]) points.push(x + (i - 0.5) * w, y + j * h, z + (k - 0.5) * d);
    for (const [a, b, c, e] of [[4, 7, 6, 5], [0, 1, 2, 3], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]) {
      faces.push(o + a, o + b, o + c, o + a, o + c, o + e);
      fabric.push(FABRICS.indexOf(f), FABRICS.indexOf(f));
    }
  }
  return { points, faces, fabric };
}

const FLOOR = 2.6;
/** The top of the tower: a fall nobody walks away from. */
const TOWER = 26;

function toyLand(g: (x: number, z: number) => number, more: readonly Box[] = []): Land {
  const spots: Spot[] = [
    { id: "s-bordet", k: "board", p: [18, FLOOR, -56], yaw: 0, note: "bordet" },
    { id: "s-sillen", k: "board", p: [18.8, FLOOR, -56], yaw: 0, note: "sillen" },
    { id: "s-guldfisken", k: "board", p: [16, FLOOR, -56], yaw: 0, note: "guldfisken" },
    { id: "s-keps", k: "wear", p: [22, FLOOR + 1.4, -56], yaw: 0, note: "keps" },
    { id: "keeper", k: "talk", p: [20.4, FLOOR, -53.2], yaw: 0, note: "Barbro" },
    { id: "bed", k: "hammock", p: [-68, g(-68, -41) + 0.6, -41], yaw: 0, note: "hemma" },
    ...[0, 1, 2, 3, 4, 5].map((i): Spot => ({ id: `r${i}`, k: "rack", p: [-72 + i * 0.9, g(-72 + i * 0.9, -47), -47], yaw: 0 })),
    { id: "edge-a", k: "rack", p: [60, g(60, -34), -34], yaw: 0 },
    { id: "edge-b", k: "rack", p: [-10, g(-10, -34), -34], yaw: 0 },
    { id: "bell-1", k: "bell", p: [44, g(44, -51) + 1.6, -51], yaw: 0 },
    { id: "radio-1", k: "radio", p: [10, g(10, -48) + 1, -48], yaw: 0, note: "Radio Saltvik" },
    { id: "sign-1", k: "sign", p: [5, g(5, -48) + 1.2, -48], yaw: 0, note: "No diving. It is a road." },
    { id: "goran", k: "talk", p: [0, g(0, -48) + 1, -48], yaw: 0, note: "Glass-Göran" },
    { id: "view", k: "photo", p: [-5, g(-5, -48), -48], yaw: 0 },
    { id: "house", k: "door", p: [-14, g(-14, -48), -48], yaw: 0 },
  ];
  const route: Route = {
    id: "taken", name: "Taken", about: "Boxes.", grade: 1,
    start: [30, g(30, -44), -44, Math.PI / 2],
    gates: [[36, g(36, -44) + 1, -44, 1.2], [40, g(40, -46) + 1, -46, 1.2], [44, g(44, -49) + 1, -49, 1.2]],
    coins: [[33, g(33, -44) + 0.9, -44], [35, g(35, -44) + 0.9, -44], [37, g(37, -44.4) + 0.9, -44.4], [39, g(39, -45.6) + 0.9, -45.6], [42, g(42, -47.5) + 0.9, -47.5]],
    line: [{ p: [30, g(30, -44), -44] }, { p: [36, g(36, -44), -44] }, { p: [40, g(40, -46), -46] }, { p: [44, g(44, -49), -49] }],
  };
  const file: DistrictFile = {
    name: "toy",
    ...boxes([
      { at: [19, FLOOR - 1.5, -54.5], size: [10, 1.5, 5], fabric: "wood" },
      // Two steps up to it, and the wall behind the shelf.
      { at: [19, FLOOR - 1.6, -51], size: [10, 1, 0.8] },
      { at: [19, FLOOR - 1.6, -51.7], size: [10, 1.3, 0.6] },
      { at: [19, FLOOR, -57.1], size: [10, 3, 0.2], fabric: "wood" },
      // A pier: its deck is 1.3 m over the sea.
      { at: [100, 1, 0], size: [3, 0.3, 50], fabric: "wood" },
      // Something to put a coin on, and to climb.
      { at: [52, g(52, -46) - 0.5, -46], size: [3, 2.6, 3] },
      { at: [-30, 0, -50], size: [3, TOWER, 3] },
      ...more,
    ]),
    lines: [], routes: [route], spots,
    walks: [[[0, g(0, -46), -46], [28, g(28, -46), -46], [60, g(60, -46), -46]]],
    lamps: [], named: [{ id: "bradgarden", name: "Brädgården", x: 19, z: -55, r: 9, line: "Boards." }],
  };
  return joinLand([file]);
}

// ---------------------------------------------------------------- the robot's hands

let sea: Sea;
let survey: Survey;
let toy: Solid;
const WORLD = join(__dirname, "../../public/dyning/world.v1.bin");
const LAND = join(__dirname, "../../public/dyning/land.v1.bin");
const bytes = (file: string): ArrayBuffer => Uint8Array.from(readFileSync(file)).buffer;

beforeAll(async () => {
  sea = createSea(await unpackWorld(bytes(WORLD)));
  survey = surveyOf(sea.world);
  toy = createSolid(toyLand(survey.groundAt), survey.groundAt, groundFabric(survey));
});

class Memory implements StorageLike {
  readonly map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, value);
  }
}

const STILL: Steps = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false };
const wrap = (a: number): number => Math.atan2(Math.sin(a), Math.cos(a));

type Told = { t: number; e: RideEvent };
/** `fast`: while it says so he is wedged in, and his legs take him nowhere. */
type Opening = { life?: Partial<Life>; local?: Memory; land?: Solid | null; at?: BreakId; time?: number; day?: number; fast?: () => boolean };

/** A game, and somebody to play it at sixty pictures a second. */
function play({ life, local = new Memory(), land = toy, at = "plask", time = 88, day, fast }: Opening = {}) {
  const store = createStore(local);
  if (life) store.keepLife({ ...store.readLife(), ...life });
  let legs: Walker | null = null;
  const wedged = (real: Walker): Walker =>
    new Proxy(real, {
      get(on, key) {
        if (fast?.() && key === "step") return () => void real.v.fill(0);
        if (fast?.() && key === "rubs") return true;
        const is = Reflect.get(on, key, on) as unknown;
        return typeof is === "function" ? is.bind(on) : is;
      },
      set: (on, key, to) => Reflect.set(on, key, to, on),
    });
  const s = createGameState(sea, SOLIDS, store, land, { time, at, walker: (w) => wedged((legs = createWalker(w))) });
  if (day !== undefined) s.day = day;
  const told: Told[] = [];
  /** What the prompt said, and for how long. */
  const said: { word: string; from: number; to: number; acted: boolean }[] = [{ word: "", from: 0, to: 0, acted: true }];
  let t = 0;

  function step(surf: Partial<Controls> = {}, foot: Partial<Steps> = {}, view = 0): void {
    s.step({ surf: { steer: 0, lean: 0, crouch: false, ...surf }, foot: { ...STILL, ...foot } }, view, 1 / 60);
    t += 1 / 60;
    for (const e of s.events) told.push({ t, e });
    const h = s.hud();
    const word = h.prompt ? `${h.prompt.key} ${h.prompt.name}`.trim() : "";
    const last = said[said.length - 1];
    last.to = t;
    if (foot.act || foot.board || s.mode === "surf") last.acted = true;
    if (word !== last.word) said.push({ word, from: t, to: t, acted: s.events.some((e) => e.k === "board" || e.k === "mode" || e.k === "bought" || e.k === "wore") });
  }
  const pos = (): V3 => (s.mode === "foot" ? s.man().pos : s.rider.p);
  /** By board towards a place. */
  function sail(x: number, z: number, most: number, stop: () => boolean = () => false, near = 4): boolean {
    for (let i = 0; i < most * 60 && !stop(); i++) {
      const r = s.rider;
      const off = wrap(Math.atan2(x - r.p[0], z - r.p[2]) - Math.atan2(r.f[0], r.f[2]));
      const far = Math.hypot(x - r.p[0], z - r.p[2]);
      if (far < near) return true;
      step({ steer: Math.max(-1, Math.min(1, -off * 1.6)), lean: far > 25 ? 1 : far > 6 ? 0.3 : 0 });
    }
    return stop();
  }
  /** On his feet towards a place: he looks where he goes, and pushes the stick away from him. */
  function walk(x: number, z: number, near = 0.6, keys: Partial<Steps> = {}, stop: () => boolean = () => false): boolean {
    for (let i = 0; i < 60 * 60 && !stop(); i++) {
      const [px, , pz] = s.man().pos;
      if (Math.hypot(x - px, z - pz) < near) return true;
      step({}, { y: 1, ...keys }, Math.atan2(x - px, z - pz));
    }
    return stop();
  }
  const wait = (seconds: number, keys: Partial<Steps> = {}): void => {
    for (let i = 0; i < seconds * 60; i++) step({}, keys);
  };
  /** One press of a key, and a moment for what comes of it. */
  function press(key: "act" | "board", after = 1.2): void {
    step({}, { [key]: true });
    step({}, { [key]: true });
    wait(after);
  }
  const ashore = (): void => {
    expect(sail(56, -30, 90, () => s.mode === "foot")).toBe(true);
    wait(0.8);
  };
  const all = <K extends RideEvent["k"]>(k: K): Extract<RideEvent, { k: K }>[] => told.flatMap(({ e }) => (e.k === k ? [e as Extract<RideEvent, { k: K }>] : []));
  /** Stands him somewhere he could not get to on a toy. */
  const lift = (p: V3, yaw = 0): void => {
    legs!.place(p, yaw);
    step();
  };
  return { s, store, local, told, said, step, sail, walk, wait, press, ashore, all, pos, lift };
}

/** What went in and out of his pocket by what he was told, against what is in it. */
function adds(g: ReturnType<typeof play>, had: number): void {
  let sum = had;
  for (const { e } of g.told) {
    if (e.k === "money") {
      sum += e.sum;
      expect(e.have).toBe(sum);
    } else if (e.k === "coin") sum += e.worth;
    else if (e.k === "bought") sum -= e.price;
  }
  expect(g.s.life.money).toBe(sum);
}

// ---------------------------------------------------------------- the whole of it

describe("a whole little life", () => {
  it("rides in, walks, finds coins, runs a route, buys a board and rides that one out again", () => {
    const g = play({ life: { money: 700, earned: 700 } });
    const { s } = g;
    const { price } = boardOf("bordet");
    expect(s.mode).toBe("surf");
    expect(s.board()).toMatchObject({ id: "gamla", at: "feet" });

    // ---------- up on the beach: one step, and he stands there with it under his arm ----------
    g.ashore();
    expect(s.mode).toBe("foot");
    const beach = s.man();
    expect(Math.abs(beach.pos[1] - toy.ground(beach.pos[0], beach.pos[2]))).toBeLessThan(0.1);
    expect(s.board().at).toBe("arm");
    expect(beach.pose.carry).toBe(true);
    expect(g.all("mode").map((e) => e.mode)).toEqual(["foot"]);
    expect(g.all("board").map((e) => e.did)).toEqual(["off"]);
    expect(s.rider.mode).toBe("off");
    expect(s.look().pose.mode).toBe("off");

    // ---------- the route: from the post to the bell, and its coins in a row ----------
    g.walk(30, -44);
    expect(s.hud().route).toMatchObject({ id: "taken", name: "Taken", gate: 0, gates: 3, coins: 0, of: 5 });
    g.walk(36, -44);
    g.walk(40, -46);
    g.walk(44, -49);
    const did = g.all("route");
    expect(did.map((e) => e.did)).toEqual(["start", "gate", "gate", "end"]);
    const end = did[did.length - 1];
    expect(end.medal).toBe(medalFor(toy.land.routes[0], end.seconds));
    expect(end.best).toBe(true);
    expect(g.all("coin").map((e) => e.run)).toEqual([1, 2, 3, 4, 5]);
    expect(s.hud().route).toBeNull();
    expect(s.life.routes.taken).toMatchObject({ runs: 1, medal: end.medal });
    expect(g.all("money").some((e) => e.for === `Taken, ${end.medal}` && e.sum === PAY.first[end.medal!])).toBe(true);
    const earned = s.life.money;
    expect(earned).toBeGreaterThan(price);

    // ---------- the shop: stand before one, see what it is, and take it home ----------
    g.walk(19, -50);
    s.somebody = (id) => id === "keeper";
    g.walk(18, -54.9, 0.3);
    g.wait(0.5);
    expect(s.hud().prompt).toEqual({ key: "buy", name: boardOf("bordet").name });
    expect(s.hud().ware).toEqual({ kind: "board", id: "bordet", price, owned: false, using: false, can: true, note: false });
    expect(s.promptAt).toEqual([18, FLOOR, -56]);
    g.press("act", 1.6);
    expect(g.all("bought")).toEqual([{ k: "bought", what: "bordet", price }]);
    expect(g.all("say").pop()?.who).toBe("Barbro");
    expect(s.life).toMatchObject({ boards: ["gamla", "bordet"], board: "bordet" });
    expect(s.board()).toMatchObject({ id: "bordet", at: "arm" });
    // The old one has gone home.
    expect(s.racked.map((r) => r.id)).toEqual(["gamla"]);
    expect(Math.hypot(s.racked[0].p[0] + 70, s.racked[0].p[2] + 47)).toBeLessThan(4);

    // ---------- and out: a run-up is a push ----------
    g.walk(20, -36);
    g.walk(20, 10, 0.6, { run: true }, () => s.mode === "surf");
    expect(s.mode).toBe("surf");
    expect(s.rider.mode).toBe("ride");
    expect(s.rider.under).toBe("bordet");
    expect(Math.hypot(s.rider.v[0], s.rider.v[2])).toBeGreaterThan(4);
    for (let i = 0; i < 6 * 60; i++) g.step({ lean: 0.8 });
    expect(s.mode).toBe("surf");
    expect(sea.depth(s.rider.p[0], s.rider.p[2])).toBeGreaterThan(1.2);
    expect(s.board()).toMatchObject({ id: "bordet", at: "feet" });

    // ---------- money that adds up, and words that stand still ----------
    adds(g, 700);
    for (const w of g.said.slice(1, -1)) if (!w.acted) expect(w.to - w.from, w.word || "nothing").toBeGreaterThan(0.12);

    // ---------- and tomorrow it is all still there ----------
    s.keep();
    const again = createGameState(sea, SOLIDS, createStore(g.local), toy, { time: 88 });
    expect(again.life).toEqual(s.life);
    expect(again.rider.under).toBe("bordet");
    expect(again.racked.map((r) => r.id)).toEqual(["gamla"]);
  });

  it("the second time round the ghost of the first one runs with him, and a worse time is not a best", () => {
    const g = play({ life: { done: ["ashore"] } });
    g.ashore();
    const run = (slow: number): number => {
      const n = g.all("route").length;
      g.walk(30, -44);
      for (const [x, z] of [[36, -44], [40, -46], [44, -49]]) {
        g.wait(slow);
        g.walk(x, z);
      }
      const mine = g.all("route").slice(n);
      expect(mine.at(-1)).toMatchObject({ did: "end" });
      return mine.at(-1)!.seconds;
    };
    const first = run(0);
    // Round the post, and not past it.
    const back = (): void => {
      g.walk(37, -38);
      g.walk(26, -40);
    };
    back();
    expect(g.s.ghost).toBeNull();
    g.walk(30, -44);
    g.wait(0.5);
    const ghost = g.s.ghost!;
    expect(ghost).not.toBeNull();
    expect(Math.hypot(ghost.p[0] - 30, ghost.p[2] + 44)).toBeLessThan(4);
    expect(ghost).toMatchObject({ move: ghost.pose.move, speed: ghost.pose.speed });
    // He strolls: the ghost gets to the bell first, and then it is gone.
    back();
    const second = run(1.5);
    expect(second).toBeGreaterThan(first);
    expect(g.all("route").at(-1)!.best).toBe(false);
    expect(g.s.life.routes.taken).toMatchObject({ best: first, runs: 2 });
  });
});

describe("a record on a route", () => {
  it("is one that can be read off the clock: what is better only by hundredths is kept, and nobody makes anything of it", () => {
    const run = (was: number | null) => {
      const g = play({ life: { done: ["ashore"], routes: was === null ? {} : { taken: { best: was, medal: "gold", runs: 3 } } } });
      g.ashore();
      g.walk(30, -44);
      g.walk(36, -44);
      // So that it does not end on the last hundredth of a tenth.
      g.wait(0.05);
      g.walk(40, -46);
      g.walk(44, -49);
      const end = g.all("route").at(-1)!;
      expect(end.did).toBe("end");
      return { end, kept: g.s.life.routes.taken! };
    };
    const { seconds } = run(null).end;
    // The same legs on the same ground take the same time. What the clock showed the last time:
    const tenth = Math.floor(seconds * 10 + 1e-6);
    const same = (tenth * 10 + 9) / 100;
    expect(same).toBeGreaterThan(seconds);
    const quiet = run(same);
    expect(quiet.end).toMatchObject({ seconds, best: false });
    expect(quiet.kept).toMatchObject({ best: seconds, runs: 4 });
    const loud = run((tenth + 1) / 10);
    expect(loud.end).toMatchObject({ seconds, best: true });
    expect(loud.kept.best).toBe(seconds);
    // And no better is no better.
    const none = run((tenth - 1) / 10);
    expect(none.end.best).toBe(false);
    expect(none.kept.best).toBe((tenth - 1) / 10);
  });
});

// ---------------------------------------------------------------- once more

describe("a route once more", () => {
  /** On his way, with the first gate behind him. */
  const onTheWay = (o: Opening = {}, before: (g: ReturnType<typeof play>) => void = () => {}): ReturnType<typeof play> => {
    const g = play({ ...o, life: { done: ["ashore"], ...o.life } });
    g.ashore();
    before(g);
    g.walk(30, -44);
    g.walk(36, -44);
    expect(g.s.hud().route).toMatchObject({ gate: 1 });
    return g;
  };
  const did = (g: ReturnType<typeof play>, from = 0): string[] => g.all("route").slice(from).map((e) => e.did);
  /** He stands behind the post, on the ground, and looks along the way. */
  const atTheFlag = (g: ReturnType<typeof play>): void => {
    const { pos: [x, y, z], yaw } = g.s.man();
    expect(Math.hypot(x - 30, z + 44)).toBeLessThan(3.8);
    expect(x).toBeLessThan(30);
    expect(Math.abs(y - toy.ground(x, z))).toBeLessThan(0.1);
    expect(Math.abs(wrap(yaw - Math.PI / 2))).toBeLessThan(0.5);
  };

  it("in the middle of it: dark for a moment, he stands behind its flag, and the clock waits until he goes", () => {
    const g = onTheWay();
    const n = did(g).length;
    const had = g.all("coin").length;
    expect(had).toBeGreaterThan(0);
    expect(g.s.hud().again).toBe("Taken");
    expect(g.s.back()).toBe(true);
    // Pressed twice in a hurry it is one wish, and one wait.
    g.wait(0.1);
    expect(g.s.back()).toBe(false);
    let dark = 0;
    for (let i = 0; i < 80; i++) {
      g.step();
      dark = Math.max(dark, g.s.hud().veil);
    }
    expect(dark).toBeGreaterThan(0.95);
    expect(g.s.hud().veil).toBeLessThan(0.05);
    atTheFlag(g);
    expect(g.s.hud().route).toBeNull();
    // He looks about for as long as he wants to. And nobody says that it was lost.
    g.wait(8);
    expect(did(g, n)).toEqual(["again"]);
    g.walk(36, -44);
    g.walk(40, -46);
    g.walk(44, -49);
    expect(did(g, n)).toEqual(["again", "start", "gate", "gate", "end"]);
    // All of its coins lie there again.
    expect(g.all("coin").length - had).toBe(5);
  });

  it("after the bell: the medal and the money are his, and his best time runs with him", () => {
    const g = onTheWay();
    g.walk(40, -46);
    g.walk(44, -49);
    expect(did(g).at(-1)).toBe("end");
    const { life } = g.s;
    expect(life.routes.taken?.medal).not.toBeNull();
    g.s.back();
    g.wait(1.5);
    atTheFlag(g);
    expect(g.s.life.routes).toEqual(life.routes);
    expect(g.s.life.money).toBe(life.money);
    g.walk(33, -44);
    expect(g.s.hud().route).toMatchObject({ gate: 0 });
    expect(g.s.ghost).not.toBeNull();
    adds(g, 0);
  });

  it("and a bell that rings while it gets dark has rung", () => {
    const g = onTheWay();
    g.walk(40, -46);
    g.walk(43, -48.3, 0.5, {}, () => Math.hypot(g.pos()[0] - 44, g.pos()[2] + 49) < 2.2);
    expect(did(g).at(-1)).toBe("gate");
    // His legs stop with the key, but not at once.
    for (let i = 0; i < 12; i++) g.step({}, { y: 1, run: true }, Math.atan2(44 - g.pos()[0], -49 - g.pos()[2]));
    g.s.back();
    g.wait(1.5);
    atTheFlag(g);
    const last = did(g);
    if (last.includes("end")) expect(g.s.life.routes.taken).toMatchObject({ runs: 1 });
    expect(last.at(-1)).toBe("again");
    expect(last).not.toContain("lost");
  });

  it("with the board where it was: in the sand it stays, and under his arm it stays", () => {
    const g = onTheWay({}, (q) => {
      q.walk(24, -40);
      q.press("board");
      expect(q.s.board().at).toBe("ground");
    });
    const [x, , z] = g.s.board().pos;
    g.s.back();
    g.wait(1.5);
    atTheFlag(g);
    expect(g.s.board()).toMatchObject({ at: "ground" });
    expect(Math.hypot(g.s.board().pos[0] - x, g.s.board().pos[2] - z)).toBeLessThan(0.05);
    expect(g.s.man().pose.carry).toBe(false);

    const h = onTheWay();
    expect(h.s.board().at).toBe("arm");
    h.s.back();
    h.wait(1.5);
    atTheFlag(h);
    expect(h.s.board()).toMatchObject({ at: "arm" });
    expect(Math.hypot(h.s.board().pos[0] - h.pos()[0], h.s.board().pos[2] - h.pos()[2])).toBeLessThan(1);
    expect(h.s.man().pose.carry).toBe(true);
  });

  it("for twenty seconds after the clock has stopped, and by its bell for as long as he stands there", () => {
    const g = onTheWay();
    g.walk(0, -44, 1, { run: true });
    for (let i = 0; i < 30 * 60 && did(g).at(-1) !== "lost"; i++) g.step();
    expect(did(g).at(-1)).toBe("lost");
    expect(g.s.hud().again).toBe("Taken");
    g.wait(18);
    expect(g.s.hud().again).toBe("Taken");
    g.wait(4);
    expect(g.s.hud().again).toBeNull();
    // Dry, and nothing behind him: the key does nothing at all, and he is not thrown out to sea.
    const at = g.pos();
    const { cuts } = g.s;
    expect(g.s.back()).toBe(false);
    g.wait(2);
    expect(g.s.mode).toBe("foot");
    expect(g.s.cuts).toBe(cuts);
    expect(Math.hypot(g.pos()[0] - at[0], g.pos()[2] - at[2])).toBeLessThan(0.05);

    const h = onTheWay();
    h.walk(40, -46);
    h.walk(44, -49);
    expect(did(h).at(-1)).toBe("end");
    h.wait(60);
    expect(h.s.hud().again).toBe("Taken");
    h.walk(46, -34);
    h.wait(0.1);
    expect(h.s.hud().again).toBeNull();
    // And once he has gone from it, it does not come back by itself.
    h.walk(43, -48);
    expect(h.s.hud().again).toBeNull();
  });

  it("from the water it is the way to the flag while he is on a route, and otherwise back to the line-up, as from the board", () => {
    const g = play({ life: { done: ["ashore"] } });
    g.step();
    const out = (): void => {
      const { cuts } = g.s;
      expect(g.s.back()).toBe(true);
      g.wait(1.5);
      expect(g.s.cuts).toBe(cuts + 1);
      expect(g.s.mode).toBe("surf");
      expect(sea.depth(g.pos()[0], g.pos()[2])).toBeGreaterThan(1.5);
      expect(g.s.board().at).toBe("feet");
    };
    out();
    g.ashore();
    // Without the board: with it he would be up on it.
    g.walk(52, -42);
    g.press("board");
    g.lift([60, 0, 90]);
    g.wait(1);
    expect(g.s.man().pose.move).toBe("swim");
    out();

    const h = onTheWay();
    h.press("board");
    h.lift([60, 0, 90]);
    h.wait(1);
    expect(h.s.man().pose.move).toBe("swim");
    expect(h.s.hud().again).toBe("Taken");
    h.s.back();
    h.wait(1.5);
    expect(h.s.mode).toBe("foot");
    atTheFlag(h);
  });

  describe("into the water with the board in his arm", () => {
    /** Off the end of the pier at a run: he is up on it before he knows. */
    const overboard = (g: ReturnType<typeof play>): ReturnType<typeof play> => {
      expect(g.s.board().at).toBe("arm");
      g.lift([100, 1.3, 20]);
      for (let i = 0; i < 6 * 60 && g.s.mode === "foot"; i++) g.step({}, { y: 1, run: true });
      expect(g.s.mode).toBe("surf");
      return g;
    };
    /** That key takes him out to where the waves begin, on his board. */
    const toTheLineUp = (g: ReturnType<typeof play>, way?: "line-up"): void => {
      const at = g.pos();
      expect(g.s.back(way)).toBe(true);
      g.wait(1.5);
      expect(g.s.mode).toBe("surf");
      expect(Math.hypot(g.pos()[0] - at[0], g.pos()[2] - at[2])).toBeGreaterThan(60);
      expect(sea.depth(g.pos()[0], g.pos()[2])).toBeGreaterThan(1.5);
      expect(g.s.hud().again).toBeNull();
    };

    it("the clock has stopped, and for twenty seconds once more is the flag: on his feet, with the board in his arm", () => {
      const g = overboard(onTheWay());
      expect(did(g).at(-1)).toBe("lost");
      // The card comes with that very step, and names the key if there is one.
      expect(g.s.hud().again).toBe("Taken");
      g.wait(16);
      expect(g.s.hud().again).toBe("Taken");
      const n = did(g).length;
      expect(g.s.back()).toBe(true);
      g.wait(0.1);
      expect(g.s.hud().again).toBeNull();
      expect(g.s.back()).toBe(false);
      g.wait(1.5);
      expect(g.s.mode).toBe("foot");
      atTheFlag(g);
      expect(g.s.board()).toMatchObject({ at: "arm" });
      expect(g.s.man().pose.carry).toBe(true);
      // And from there it is a start like any other.
      g.wait(3);
      expect(g.s.hud().route).toBeNull();
      g.walk(36, -44);
      g.walk(40, -46);
      g.walk(44, -49);
      expect(did(g, n)).toEqual(["again", "start", "gate", "gate", "end"]);
      adds(g, 0);
    });

    it("whoever presses it before he is up on his board has it in his arm as well: it floats beside him for that second, and nobody has put it down", () => {
      // Every tenth of a second of it: on the pier, in the air, and while he gets on to it.
      const moves = new Set<string>();
      for (let soon = 0; soon < 40; soon++) {
        const g = onTheWay();
        g.lift([100, 1.3, 20]);
        for (let i = 0; i < soon * 6 && g.s.mode === "foot"; i++) g.step({}, { y: 1, run: true });
        if (g.s.mode !== "foot") break;
        moves.add(g.s.man().pose.move);
        expect(g.s.back(), `${soon}`).toBe(true);
        g.wait(1.5);
        expect(g.s.mode, `${soon}`).toBe("foot");
        atTheFlag(g);
        expect(g.s.board().at, `${soon}`).toBe("arm");
        expect(g.s.man().pose.carry, `${soon}`).toBe(true);
      }
      expect([...moves]).toEqual(expect.arrayContaining(["ground", "air", "mount"]));
    });

    it("for as long as it is the flag's nobody is told that it takes him to the waves, however many go by under him", () => {
      let told = 0;
      for (const time of [88, 90, 92, 94]) {
        const g = overboard(onTheWay({ time }));
        for (let i = 0; i < 45 * 60; i++) {
          g.step();
          const { hint, again } = g.s.hud();
          if (hint !== "back") continue;
          expect(again, `${time}`).toBeNull();
          told++;
        }
      }
      // And when it is the line-up's again he is.
      expect(told).toBeGreaterThan(0);
    });

    it("when they are over it is the way back to the line-up, as it always was", () => {
      const g = overboard(onTheWay());
      const from = g.s.simTime;
      for (let i = 0; i < 40 * 60 && g.s.hud().again !== null; i++) g.step();
      expect(g.s.simTime - from).toBeCloseTo(20, 0);
      toTheLineUp(g);
    });

    it("and as soon as a wave has him", () => {
      const g = overboard(onTheWay());
      const from = g.s.simTime;
      const n = g.all("wave-on").length;
      // He has paddled out at once.
      placeRider(g.s.rider, sea, g.s.rules.placeAt("plask", from), from);
      for (let i = 0; i < 18 * 60 && g.all("wave-on").length === n; i++) {
        expect(g.s.hud().again).toBe("Taken");
        g.step();
      }
      expect(g.all("wave-on")).toHaveLength(n + 1);
      expect(g.s.simTime - from).toBeLessThan(18);
      g.step();
      expect(g.s.hud().again).toBeNull();
      const { cuts } = g.s;
      expect(g.s.back()).toBe(true);
      g.wait(1.5);
      expect(g.s.mode).toBe("surf");
      expect(g.s.cuts).toBe(cuts + 1);
    });

    it("what stopped with its bell was not stopped by the water: out there the key is the line-up's at once", () => {
      const g = onTheWay();
      g.walk(40, -46);
      g.walk(44, -49);
      expect(did(g).at(-1)).toBe("end");
      expect(g.s.hud().again).toBe("Taken");
      overboard(g);
      expect(g.s.hud().again).toBeNull();
      toTheLineUp(g);
    });

    it("whoever has only walked past its post and never come to a gate has not run: on his board that key is the line-up's as ever, whether the clock stopped out there or before", () => {
      const past = (): ReturnType<typeof play> => {
        const g = play({ life: { done: ["ashore"] } });
        g.ashore();
        g.walk(30, -44);
        expect(g.s.hud().route).toMatchObject({ gate: 0 });
        return g;
      };
      const g = overboard(past());
      expect(g.all("route").at(-1)).toMatchObject({ did: "lost", gate: 0 });
      expect(g.s.hud().again).toBeNull();
      toTheLineUp(g);

      const h = past();
      h.walk(0, -44, 1, { run: true });
      for (let i = 0; i < 30 * 60 && did(h).at(-1) !== "lost"; i++) h.step();
      expect(h.all("route").at(-1)).toMatchObject({ did: "lost", gate: 0 });
      // On land that key does nothing else, and it costs nobody anything to leave it.
      expect(h.s.hud().again).toBe("Taken");
      overboard(h);
      expect(h.s.hud().again).toBeNull();
      toTheLineUp(h);
    });

    it("whoever lets himself be carried somewhere else has had enough of it", () => {
      for (const to of ["langdans", "home"] as const) {
        const g = overboard(onTheWay());
        g.s.goTo(to);
        g.wait(1.5);
        expect(g.s.mode).toBe(to === "home" ? "foot" : "surf");
        expect(g.s.hud().again, to).toBeNull();
      }
    });

    it("a key that means one of the two only does that and nothing else", () => {
      const g = overboard(onTheWay());
      toTheLineUp(g, "line-up");
      // And the other one has nothing to do now, at sea as little as on dry feet.
      const at = g.s.cuts;
      expect(g.s.back("flag")).toBe(false);
      g.wait(1.5);
      expect(g.s.cuts).toBe(at);
      const h = overboard(onTheWay());
      expect(h.s.back("flag")).toBe(true);
      h.wait(1.5);
      atTheFlag(h);
    });
  });

  it("when he has fallen so that he does not get up: it is the flag he wakes at, and nothing comes after him", () => {
    const g = onTheWay();
    g.lift([-30, TOWER, -52.2]);
    for (let i = 0; i < 8 * 60 && !(g.s.hud().veil > 0.2); i++) g.step({}, { y: 1 }, Math.PI);
    expect(g.all("tumble").length).toBeGreaterThan(0);
    g.s.back();
    g.wait(3);
    atTheFlag(g);
    expect(g.s.hud().veil).toBeLessThan(0.05);
    expect(g.s.man().pose.move).toBe("ground");
  });
});

// ---------------------------------------------------------------- without the land

describe("until the land is there", () => {
  it("he cannot get off: the beach is the end of the sea, and he is carried out again, as always", () => {
    const g = play({ land: null });
    const { s } = g;
    expect(s.solid).toBeNull();
    const cuts = s.cuts;
    g.sail(56, -30, 90, () => s.cuts > cuts);
    expect(s.cuts).toBeGreaterThan(cuts);
    for (let i = 0; i < 120; i++) g.step({}, { act: i % 20 < 10, board: i % 14 < 7 });
    expect(s.mode).toBe("surf");
    expect(g.all("mode")).toEqual([]);
    expect(s.hud()).toMatchObject({ mode: "surf", prompt: null, ware: null, route: null, board: null, flow: 0 });
    expect([s.coins.length, s.racked.length, s.ghost, s.promptAt]).toEqual([0, 0, null, null]);
    expect(s.man().pos).toEqual(s.look().pos);
    expect(s.board()).toMatchObject({ at: "feet", pos: s.look().pos });
  });

  it("and when it comes, in the middle of a ride, nothing happens to the ride", () => {
    const a = play({ land: null, at: "langdans" });
    const b = play({ land: null, at: "langdans" });
    for (let i = 0; i < 40 * 60; i++) {
      if (i === 300) b.s.land(toy);
      const hands = { steer: Math.sin(i / 50) * 0.7, lean: 0.5 };
      a.step(hands);
      b.step(hands);
    }
    expect(b.s.mode).toBe("surf");
    expect(b.s.rider).toEqual(a.s.rider);
    expect(b.s.coins.length).toBeGreaterThan(4);
  });

  it("the floats he found before there was anybody to sell them to are paid for the first time he stands there", () => {
    const local = new Memory();
    local.setItem("hugoslekstuga:dyning:save", '{"v":1,"breaks":{},"floats":[2,3,11],"places":[],"rides":9,"taught":[]}');
    const g = play({ local });
    expect(g.s.life.money).toBe(0);
    g.ashore();
    const old = g.all("money").filter((e) => /old/.test(e.for));
    expect(old).toEqual([{ k: "money", sum: 3 * PAY.float * g.s.hud().times, for: "3 old glass floats", have: old[0].have }]);
    adds(g, 0);
    const { money } = g.s.life;
    g.s.keep();
    // Once, and not every time.
    const again = play({ local });
    again.ashore();
    expect(again.all("money").filter((e) => /old/.test(e.for))).toEqual([]);
    adds(again, money);
  });
});

// ---------------------------------------------------------------- the board

// ---------------------------------------------------------------- what comes of a whistle

type Play = ReturnType<typeof play>;
/** Whether any of the board is in the picture, if no house stands before it: as wide as on a computer, taken from behind him and a little down, or from where it is said to be. */
function shows(g: Play, view: number, lens?: { p: V3; yaw: number } | null, houses?: Solid): boolean {
  const b = g.s.board();
  const [x, y, z] = g.pos();
  const yaw = lens?.yaw ?? view;
  const s = Math.sin(yaw);
  const c = Math.cos(yaw);
  const hit = makeTouch();
  // With his back to a wall it is taken from before that.
  const back = houses?.ray([x, y + 1.55, z], [-s, 0, -c], 3.3, hit, true) ? Math.max(0.2, hit.d - 0.2) : 3.3;
  const eye: V3 = lens?.p ?? [x - s * back, y + 1.55, z - c * back];
  return [-0.9, 0, 0.9].some((k) => {
    const [dx, dy, dz] = [0, 1, 2].map((i) => b.pos[i] + b.forward[i] * k - eye[i]);
    const along = dx * s + dz * c;
    const down = (8 * Math.PI) / 180;
    const deep = along * Math.cos(down) - dy * Math.sin(down);
    const high = along * Math.sin(down) + dy * Math.cos(down);
    const half = Math.tan(Math.PI / 6);
    if (deep < 0.2 || Math.abs(high) > deep * half || Math.abs(dx * c - dz * s) > deep * half * (16 / 9)) return false;
    const far = Math.hypot(dx, dy, dz);
    return !houses?.ray(eye, [dx / far, dy / far, dz / far], far - 0.3, hit, true);
  });
}
/** He whistles, looking along `view`, and goes on with what he does. What the board has said, after how long, and how far from him it is then. */
function whistles(g: Play, view: number, foot: Partial<Steps> = {}, most = 12, houses?: Solid) {
  const n = g.all("board").length;
  for (let i = 0; i < 2; i++) g.step({}, { ...foot, board: true }, view);
  expect(g.all("board")[n]?.did).toBe("whistle");
  let took = 2 / 60;
  while (g.all("board").length === n + 1 && took < most) {
    g.step({}, foot, view);
    took += 1 / 60;
  }
  const b = g.s.board();
  const p = g.pos();
  return { e: g.all("board")[n + 1], took, b, gap: Math.hypot(b.pos[0] - p[0], b.pos[2] - p[2]), seen: shows(g, view, null, houses) };
}

describe("his board when he is not on it", () => {
  it("lies on a low landing beside which he swims: no key is offered that he has to stand for, and it comes when he whistles", () => {
    const [x, z] = [80, 10];
    const g = play({ land: createSolid(toyLand(survey.groundAt, [{ at: [x, -3, z], size: [4, 3.6, 4], fabric: "wood" }]), survey.groundAt, groundFabric(survey)) });
    const { s } = g;
    g.ashore();
    g.lift([x + 0.6, 0.6, z], Math.PI / 2);
    g.press("board");
    expect(s.board().at).toBe("ground");
    const [bx, , bz] = s.board().pos;
    g.lift([x + 2.5, -1.2, bz]);
    g.wait(0.5);
    expect(s.man().pose.move).toBe("swim");
    expect(Math.hypot(g.pos()[0] - bx, g.pos()[2] - bz)).toBeLessThan(1.5);
    expect(s.hud().prompt?.key).not.toBe("mount");
    expect(s.hud().prompt?.key).not.toBe("pick");
    g.press("board");
    expect(g.all("board").map((e) => e.did)).toContain("whistle");
    for (let i = 0; i < 20 * 60 && s.hud().prompt?.key !== "mount"; i++) g.step();
    expect([s.board().at, s.hud().prompt?.key]).toEqual(["water", "mount"]);
    g.press("act");
    g.wait(1);
    expect(s.mode).toBe("surf");
  });

  it("and whoever hangs from the edge it lies beside has no hand free for it: nothing is offered, and it stays where he has put it", () => {
    const [x, z] = [80, 10];
    const g = play({ land: createSolid(toyLand(survey.groundAt, [{ at: [x, -3, z], size: [4, 5, 4], fabric: "wood" }]), survey.groundAt, groundFabric(survey)) });
    const { s } = g;
    g.ashore();
    g.lift([x + 1.3, 2, z], 0.4);
    g.press("board");
    expect(s.board().at).toBe("ground");
    const lay = [...s.board().pos];
    for (let i = 0; i < 240 && s.man().pose.move !== "hang"; i++) g.step({}, { y: 1, down: true }, Math.PI / 2);
    g.wait(0.4);
    expect(s.man().pose.move).toBe("hang");
    expect(Math.hypot(g.pos()[0] - lay[0], g.pos()[2] - lay[2])).toBeLessThan(1.5);
    expect(["mount", "pick"]).not.toContain(s.hud().prompt?.key);
    const n = g.all("board").length;
    g.press("board");
    expect(g.all("board").slice(n).map((e) => e.did)).toEqual([]);
    expect(s.board().pos).toEqual(lay);
    expect(s.man().pose.move).toBe("hang");
  });

  it("he puts it in the sand, where it stands, and takes it up again", () => {
    const g = play();
    g.ashore();
    g.walk(50, -40);
    g.press("board");
    const down = g.s.board();
    expect(down.at).toBe("ground");
    expect(down.forward[1]).toBeGreaterThan(0.95);
    // Before him, not in him, its tail in the ground.
    const { pos } = g.s.man();
    expect(Math.hypot(down.pos[0] - pos[0], down.pos[2] - pos[2])).toBeGreaterThan(0.6);
    const tail = down.pos[1] - boardOf("gamla").size.tail * -1 * down.forward[1];
    expect(Math.abs(tail - toy.ground(down.pos[0], down.pos[2]) + PLANK.dug)).toBeLessThan(0.25);
    expect(g.s.man().pose.carry).toBe(false);
    expect(g.s.hud().board).not.toBeNull();
    // It stands still.
    const at = [...down.pos];
    g.wait(2);
    expect(g.s.board().pos).toEqual(at);
    g.press("board");
    expect(g.s.board().at).toBe("arm");
    expect(g.all("board").map((e) => e.did)).toEqual(["off", "put", "pick"]);
  });

  it("on a wooden floor it lies, and with a wall before him he leans it on that", () => {
    const g = play();
    const { lies, tail } = boardOf("gamla").size;
    g.ashore();
    g.walk(19, -50);
    g.walk(19, -56.3, 0.3);
    g.press("board");
    const b = g.s.board();
    expect(b.at).toBe("ground");
    expect(b.forward[1]).toBeGreaterThan(0.95);
    expect(b.pos[1] + b.forward[1] * tail).toBeCloseTo(FLOOR, 1);
    // On this side of the wall behind the shelf (its nose bends away from that), and its deck to him.
    for (const k of [tail, 0, 0.4]) expect(b.pos[2] + b.forward[2] * k).toBeGreaterThan(-57);
    expect(b.up[2]).toBeGreaterThan(0.9);
    g.press("board");
    expect(g.s.board().at).toBe("arm");
    // The other way round there is only the floor.
    g.walk(19, -54.4, 0.3);
    g.press("board");
    expect(g.s.board().at).toBe("ground");
    expect(Math.abs(g.s.board().forward[1])).toBeLessThan(0.2);
    expect(g.s.board().pos[1]).toBeCloseTo(FLOOR + lies[0], 2);
  });

  it("he does not put it down in whoever stands before him", () => {
    const g = play();
    g.ashore();
    g.walk(50, -40);
    const { pos: [x, , z], yaw } = g.s.man();
    const [hx, hz] = [x + Math.sin(yaw) * 1.1, z + Math.cos(yaw) * 1.1];
    g.s.invite(() => ({ step() {}, stands: (q) => Math.hypot(q[0] - hx, q[2] - hz) < 1.1 }));
    g.press("board");
    const { at, pos } = g.s.board();
    expect(at).toBe("ground");
    expect(Math.hypot(pos[0] - hx, pos[2] - hz)).toBeGreaterThan(1.1);
    expect(Math.hypot(pos[0] - x, pos[2] - z)).toBeLessThan(PLANK.reach);
  });

  it("is up on it when he wades out, standing, at a walk as well", () => {
    const g = play();
    g.ashore();
    g.walk(56, 10, 0.6, {}, () => g.s.mode === "surf");
    expect(g.s.mode).toBe("surf");
    expect(g.all("board").map((e) => e.did)).toEqual(["off", "on"]);
    const on = g.told.findIndex(({ e }) => e.k === "board" && e.did === "on");
    // The way on to it is a move of its own, and short.
    expect(on).toBeGreaterThan(0);
    // And not off again at once, though it is shallow here.
    for (let i = 0; i < 60; i++) g.step({ lean: 1 });
    expect(g.s.mode).toBe("surf");
  });

  it("off it in deep water he swims beside it, and is up again with the same key", () => {
    const g = play();
    g.sail(56, 60, 90);
    for (let i = 0; i < 90; i++) g.step({ lean: -1 });
    expect(Math.hypot(g.s.rider.v[0], g.s.rider.v[2])).toBeLessThan(ROAM.slow);
    g.press("act", 0.9);
    expect(g.s.mode).toBe("foot");
    expect(g.s.man().pose.move).toBe("swim");
    expect(g.s.board().at).toBe("water");
    expect(g.s.hud().prompt).toEqual({ key: "mount", name: "Gamla" });
    g.press("act", 1.3);
    expect(g.s.mode).toBe("surf");
    expect(g.s.rider.mode).toBe("ride");
    const { pos } = g.s.look();
    expect(Number.isFinite(pos[0] + pos[1] + pos[2])).toBe(true);
  });

  it("comes down on the sand with him when he flies up on the beach, and not under it", () => {
    for (const [from, way] of [
      [[-564, 1.4, 28.5], [7, 4, -3.5]],
      [[-564, 2.2, 28.5], [9, 5, -4]],
      [[-562, 1.6, 27.5], [4, 2, -2]],
      [[-566, 3, 30], [10, 6, -4]],
    ] as [V3, V3][]) {
      const g = play({ at: "langdans" });
      const { s } = g;
      for (let i = 0; i < 100; i++) g.step();
      const flat = Math.hypot(way[0], way[2]);
      Object.assign(s.rider, { p: [...from], v: [...way], f: [way[0] / flat, 0, way[2] / flat], n: [0, 1, 0], mode: "air", modeTime: 0 });
      const heard: RideEvent[] = [];
      let flew = 0;
      for (let i = 0; i < 240; i++) {
        g.step();
        heard.push(...s.events);
        if (s.mode === "surf" && s.rider.mode === "air") flew++;
        for (const [who, p] of [["he", g.pos()], ["his board", s.board().pos]] as const) {
          const sand = survey.groundAt(p[0], p[2]);
          if (sand > 0.05) expect(p[1] - sand, `${who} at ${(i / 60).toFixed(2)} s, ${s.mode}, board ${s.board().at}`).toBeGreaterThan(-0.12);
        }
      }
      expect(flew, "steps in the air").toBeGreaterThan(35);
      // One step, and he stands there with it, as when he has ridden all the way in.
      expect(s.mode).toBe("foot");
      expect(survey.groundAt(g.pos()[0], g.pos()[2])).toBeGreaterThan(0.3);
      expect(s.board().at).toBe("arm");
      expect(heard.filter((e) => e.k === "land")).toHaveLength(1);
      expect(heard.some((e) => e.k === "touch-down" && e.on === "sand")).toBe(true);
      expect(heard.some((e) => e.k === "splash"), "splash on dry sand").toBe(false);
    }
  });

  it("from the board he gets up on a pier that is beside him, and it says so before", () => {
    const g = play();
    const says = (): boolean => g.s.hud().prompt !== null;
    g.sail(97.2, 20, 90, says, 3);
    // Along it, slowly, until it is in reach.
    for (let i = 0; i < 40 && !says(); i++) {
      g.sail(97.2, 20 - i, 4, says, 0.8);
      for (let k = 0; k < 40 && !says(); k++) g.step({ lean: -1 });
    }
    expect(g.s.hud().prompt).toEqual({ key: "off", name: "up" });
    expect(g.s.promptAt![1]).toBeCloseTo(1.3, 1);
    g.press("act", 1.4);
    expect(g.s.mode).toBe("foot");
    expect(g.s.man().pos[1]).toBeCloseTo(1.3, 1);
    expect(g.s.board().at).toBe("water");
  });

  it("comes when he whistles: over the water, at seven metres a second, and to his feet", () => {
    const g = play();
    g.sail(56, 60, 90);
    for (let i = 0; i < 90; i++) g.step({ lean: -1 });
    g.press("act", 0.9);
    // He swims ashore without it.
    g.walk(50, -30);
    const from = g.s.board().pos;
    const gap = Math.hypot(from[0] - g.pos()[0], from[2] - g.pos()[2]);
    expect(gap).toBeGreaterThan(40);
    g.press("board", 0.1);
    expect(g.all("board").at(-1)!.did).toBe("whistle");
    let fastest = 0;
    let was = g.s.board().pos;
    let took = 0;
    while (g.all("board").at(-1)!.did !== "come" && took < 40) {
      g.step();
      took += 1 / 60;
      const now = g.s.board().pos;
      fastest = Math.max(fastest, Math.hypot(now[0] - was[0], now[2] - was[2]) * 60);
      was = now;
    }
    expect(took).toBeLessThan(30);
    expect(fastest).toBeGreaterThan(5);
    expect(fastest).toBeLessThan(14);
    expect(Math.hypot(was[0] - g.pos()[0], was[2] - g.pos()[2])).toBeLessThan(gap * 0.6);
    expect(sea.depth(was[0], was[2])).toBeGreaterThan(-0.4);
  });

  /** Ashore, and the board is left standing in the sand at (x, z). */
  const leaves = (g: Play, x: number, z: number): void => {
    g.ashore();
    g.walk(x, z);
    g.press("board");
    expect(g.s.board().at).toBe("ground");
  };

  it("on land it turns up near him, on his own last steps, and not before his eyes", () => {
    const g = play();
    leaves(g, 44, -44);
    g.walk(-14, -46);
    const west = -Math.PI / 2;
    const { e, took, b, gap, seen } = whistles(g, west);
    expect(e).toMatchObject({ did: "come", pos: b.pos });
    expect(b.at).toBe("ground");
    expect(gap).toBeGreaterThan(2);
    expect(gap).toBeLessThan(10);
    expect(seen).toBe(false);
    // The whistle first, and no long wait after it.
    expect(took).toBeGreaterThan(0.25);
    expect(took).toBeLessThan(1.6);
    // Beside the way he came, dug in like one he has put down himself.
    expect(b.pos[0]).toBeGreaterThan(-14);
    expect(Math.abs(b.pos[2] + 46)).toBeLessThan(1.6);
    const foot = b.pos[1] - -boardOf("gamla").size.tail * b.forward[1];
    expect(Math.abs(foot - toy.ground(b.pos[0], b.pos[2]) + PLANK.dug)).toBeLessThan(0.25);
    // And it is his: he walks up to it and takes it.
    g.walk(b.pos[0], b.pos[2], 1.2);
    g.press("board");
    expect(g.s.board().at).toBe("arm");
  });

  it("turns up on the other side of him when he looks back the way he came", () => {
    const g = play();
    leaves(g, 44, -44);
    g.walk(-14, -46);
    const { b, gap, seen } = whistles(g, Math.PI / 2);
    expect(seen).toBe(false);
    expect(gap).toBeLessThan(10);
    expect(b.pos[0]).toBeLessThan(-15);
    expect(toy.ground(b.pos[0], b.pos[2])).toBeGreaterThan(0.5);
  });

  it("the picture knows better than he does what is seen: nothing turns up before it", () => {
    const g = play();
    leaves(g, 44, -44);
    g.walk(-14, -46);
    // Turned right round him: it looks him in the face, and at his own last steps behind him.
    const [x, y, z] = g.pos();
    g.s.camera = { p: [x - 3.4, y + 1.6, z], dir: [1, 0, 0] };
    const { b, gap } = whistles(g, -Math.PI / 2);
    expect(b.at).toBe("ground");
    expect(gap).toBeLessThan(10);
    expect(shows(g, 0, { p: [x - 3.4, y + 1.6, z], yaw: Math.PI / 2 })).toBe(false);
  });

  it("at home it stands in the rack when he turns round", () => {
    const g = play();
    leaves(g, -30, -42);
    g.walk(-68.5, -42.5);
    const { b, gap, seen } = whistles(g, 0);
    expect(b.at).toBe("rack");
    expect(gap).toBeLessThan(10);
    expect(seen).toBe(false);
  });

  it("looks in the same order each time he whistles: the second time it stands in the rack as well", () => {
    const g = play();
    leaves(g, -30, -42);
    for (const time of ["first", "second"]) {
      g.walk(-68.5, -42.5);
      const { b } = whistles(g, 0);
      expect(b.at, `the ${time} time`).toBe("rack");
      g.walk(b.pos[0], -46.2, 0.4);
      g.press("board", 1);
      expect(g.s.board().at).toBe("arm");
      g.walk(-30, -42);
      g.press("board", 1);
      expect(g.s.board().at).toBe("ground");
    }
  });

  it("stays where it is when it is near him already, and says so", () => {
    const g = play();
    leaves(g, 20, -42);
    g.walk(12.5, -42);
    const at = [...g.s.board().pos];
    const { e, b, took } = whistles(g, Math.PI / 2);
    expect(e).toMatchObject({ did: "here", pos: b.pos });
    expect(took).toBeLessThan(1.6);
    g.wait(1);
    expect(g.s.board().pos).toEqual(at);
    // It does not count as one that has come.
    expect(g.all("board").some((q) => q.did === "come")).toBe(false);
  });

  it("keeps that rack when he takes another of his boards, and does not move to the one that has just become free", () => {
    const g = play({ life: { done: ["ashore"], boards: ["gamla", "bordet", "sillen"] } });
    const { s } = g;
    const places = (): Record<string, number> => Object.fromEntries(s.racked.map((r) => [r.id, r.p[0]]));
    leaves(g, -30, -42);
    g.walk(-68.5, -42.5);
    const { bordet, sillen } = places();
    const { b } = whistles(g, 0);
    expect(b.at).toBe("rack");
    const [x] = b.pos;
    expect(x).toBeGreaterThan(sillen + 0.6);
    g.walk(sillen, -45.4, 0.3);
    for (let i = 0; i < 20; i++) g.step({}, { y: 0.05 }, Math.PI);
    g.wait(0.3);
    expect(s.hud().prompt).toEqual({ key: "ride", name: "Sillen" });
    g.press("act", 1);
    expect(s.board()).toMatchObject({ id: "sillen", at: "arm" });
    expect(places()).toEqual({ bordet, gamla: expect.closeTo(x, 5) });
    // That one comes home as well when he whistles, to where it has stood. Whichever he then takes on the phone, no rack holds two.
    g.walk(-30, -42);
    g.press("board", 1);
    g.walk(sillen + 1.7, -42.5, 0.4);
    const own = whistles(g, 0).b;
    expect(own).toMatchObject({ id: "sillen", at: "rack" });
    for (const id of ["gamla", "bordet", "sillen"] as const) {
      expect(s.ride(id)).toBe(true);
      expect(s.board()).toMatchObject({ id, at: "rack", pos: own.pos });
      const at = [own.pos[0], ...Object.values(places())].sort((a, b) => a - b);
      expect(at).toHaveLength(3);
      for (let i = 1; i < at.length; i++) expect(at[i] - at[i - 1], `${id}: ${at}`).toBeGreaterThan(0.5);
    }
  });

  it("on a pier it lies on the boards of it, all of it", () => {
    const g = play();
    leaves(g, 44, -44);
    g.lift([100, 1.35, -22]);
    g.wait(0.3);
    g.walk(100, -6);
    const { b, gap, seen } = whistles(g, 0);
    expect(b.at).toBe("ground");
    expect(gap).toBeLessThan(10);
    expect(seen).toBe(false);
    for (const k of [-0.8, 0, 0.8]) {
      expect(Math.abs(b.pos[0] + b.forward[0] * k - 100)).toBeLessThan(1.5);
      expect(Math.abs(b.pos[1] + b.forward[1] * k - 1.3)).toBeLessThan(0.12);
    }
  });

  it("up where there is no room behind him it waits below, where he climbed up", () => {
    const g = play();
    leaves(g, 20, -42);
    g.walk(46, -46);
    // Up on the block with free hands.
    for (let i = 0; i < 6 * 60 && !(g.pos()[1] > toy.ground(52, -46) + 1.9 && g.s.man().pose.move === "ground"); i++) g.step({}, { y: 1, jump: i % 50 < 14 }, Math.PI / 2);
    const [, top] = g.pos();
    expect(top).toBeGreaterThan(toy.ground(52, -46) + 1.9);
    const { b, gap, took } = whistles(g, Math.PI / 2);
    expect(b.at).toBe("ground");
    expect(b.pos[1]).toBeLessThan(top);
    expect(gap).toBeLessThan(10);
    // First it was looked for up here.
    expect(took).toBeGreaterThan(1);
    expect(took).toBeLessThan(4);
  });

  it("looks for some seconds where there is no place at all, and is then in the nearest rack", () => {
    const g = play();
    leaves(g, 20, -42);
    g.lift([-30, TOWER, -50]);
    g.wait(0.5);
    const lay = [...g.s.board().pos];
    const n = g.all("board").length;
    g.press("board", 4.5);
    expect(g.s.board().pos).toEqual(lay);
    g.wait(3);
    expect(g.all("board").slice(n).map((e) => e.did)).toEqual(["whistle", "come"]);
    const b = g.s.board();
    expect(b.at).toBe("rack");
    expect(Math.hypot(b.pos[0] + 10, b.pos[2] + 34)).toBeLessThan(0.6);
  });

  it("never goes further from him than it stands already: where there is no place, and every rack is further off, it stays and says where it is", () => {
    const g = play();
    leaves(g, -18, -42);
    g.lift([-30, TOWER, -50]);
    g.wait(0.5);
    const lay = [...g.s.board().pos];
    const n = g.all("board").length;
    g.press("board", 8);
    expect(g.all("board").slice(n).map((e) => e.did)).toEqual(["whistle", "here"]);
    expect(g.s.board()).toMatchObject({ at: "ground", pos: lay });
    expect(g.all("board").at(-1)!.pos).toEqual(lay);
    // And he can whistle again.
    g.press("board", 0.2);
    expect(g.all("board").at(-1)!.did).toBe("whistle");
  });

  it("does not stand in what somebody else has put there", () => {
    const g = play();
    leaves(g, 44, -44);
    g.walk(-14, -46);
    // Something stands on his last steps, all of them.
    g.s.invite(() => ({ step() {}, stands: (q) => q[0] > -14 && Math.abs(q[2] + 46) < 2.5 }));
    const { b, gap } = whistles(g, -Math.PI / 2);
    expect(gap).toBeLessThan(10);
    for (const k of [-0.8, 0, 0.8]) expect(b.pos[0] + b.forward[0] * k > -14 && Math.abs(b.pos[2] + b.forward[2] * k + 46) < 2.5).toBe(false);
  });

  it("comes swimming to whoever is in the water, from where it stood ashore", () => {
    const g = play();
    leaves(g, 44, -44);
    // Out without it, until he swims.
    g.walk(56, 40, 1, {}, () => g.s.man().pose.move === "swim" && g.pos()[2] > 30);
    expect(g.s.man().pose.move).toBe("swim");
    const n = g.all("board").length;
    g.press("board", 0);
    let took = 0;
    let out = NaN;
    while (g.all("board").length === n + 1 && took < 30) {
      const { at, pos } = g.s.board();
      if (at === "water" && Number.isNaN(out)) {
        // Set afloat where he does not see it, and no further off than it takes some seconds to swim.
        out = Math.hypot(pos[0] - g.pos()[0], pos[2] - g.pos()[2]);
        expect(shows(g, 0)).toBe(false);
        expect(out).toBeLessThan(100);
        expect(sea.depth(pos[0], pos[2])).toBeGreaterThan(0.4);
      }
      expect(at).not.toBe("rack");
      g.step();
      took += 1 / 60;
    }
    expect(out).toBeGreaterThan(8);
    expect(g.all("board").slice(n).map((e) => e.did)).toEqual(["whistle", "come"]);
    expect(took).toBeLessThan(20);
    const b = g.s.board();
    expect(b.at).toBe("water");
    expect(Math.hypot(b.pos[0] - g.pos()[0], b.pos[2] - g.pos()[2])).toBeLessThan(PLANK.swimReach);
    // Up on it, with the same key.
    g.press("board", 1.3);
    expect(g.s.mode).toBe("surf");
  });

  it("does not stay out on the water for somebody who is far up on land", () => {
    const g = play();
    g.sail(56, 60, 90);
    for (let i = 0; i < 90; i++) g.step({ lean: -1 });
    g.press("act", 0.9);
    g.walk(50, -30);
    g.walk(28, -46);
    g.walk(5, -47);
    const { b, gap, seen } = whistles(g, -Math.PI / 2, {}, 40);
    expect(b.at).toBe("ground");
    expect(gap).toBeLessThan(10);
    expect(seen).toBe(false);
  });

  it("left alone on the water it goes home by itself, and ends up on a beach", () => {
    const plank = createPlank(sea, createChannels(sea, SOLIDS), "gamla");
    const dt = 1 / 15;
    let t = 50;
    plank.float(56, 90, t, 0, 0);
    const man: V3 = [0, 40, -400];
    let steps = 0;
    while (plank.at === "water" && steps < 15 * 60 * 25) {
      plank.step(t, dt, man, null, []);
      t += dt;
      steps++;
      if (steps % 300 === 0) expect(Number.isFinite(plank.p[0] + plank.p[1] + plank.p[2])).toBe(true);
    }
    expect(plank.at).toBe("ground");
    const h = -sea.depth(plank.p[0], plank.p[2]);
    expect(h).toBeGreaterThan(0.5);
    expect(h).toBeLessThan(2);
  });

  it("the net it goes by is made a little at a time, and is the same net", () => {
    let asked = 0;
    const counted = { ...sea, depth: (x: number, z: number) => (asked++, sea.depth(x, z)) };
    const slow = createChannels(counted, SOLIDS);
    let most = 0;
    for (let i = 0; i < 20 * 60; i++) {
      const before = asked;
      slow.warm();
      most = Math.max(most, asked - before);
    }
    const all = asked;
    expect(all).toBeGreaterThan(50_000);
    expect(most).toBeLessThan(all / 50);
    // It is all there: nobody waits for it when he whistles, and nothing more is made after that.
    const home = slow.home();
    expect(asked).toBe(all);
    expect(home.far).toEqual(createChannels(sea, SOLIDS).home().far);
    // Whoever whistles while it is being made gets the same way as anybody.
    const half = createChannels(sea, SOLIDS);
    for (let i = 0; i < 520; i++) half.warm();
    expect(half.wayTo(100, 90).far).toEqual(slow.wayTo(100, 90).far);
    expect(half.home().far).toEqual(home.far);
  });

  it("what takes two hands he does not do with it, and is told so once", () => {
    const g = play();
    g.ashore();
    g.walk(49.8, -46, 0.3);
    const hints: string[] = [];
    for (let i = 0; i < 14; i++) {
      for (let k = 0; k < 60; k++) {
        g.step({}, { y: 1, jump: k < 20 }, Math.PI / 2);
        const { hint } = g.s.hud();
        if (hint && hints.at(-1) !== hint) hints.push(hint);
      }
    }
    expect(g.s.board().at).toBe("arm");
    expect(g.pos()[1]).toBeLessThan(toy.ground(49.8, -46) + 1.4);
    expect(hints.filter((h) => h === "hands").length).toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------- when it goes wrong

describe("when it goes wrong on land", () => {
  it("a fall nobody gets up from: it is dark for a moment, he stands on the beach again, and it cost no money", () => {
    const g = play({ life: { money: 90, earned: 90 } });
    g.ashore();
    const { s } = g;
    g.lift([-30, TOWER, -50]);
    g.wait(0.5);
    expect(g.pos()[1]).toBeGreaterThan(20);
    const over = (): V3 => {
      const cuts = s.cuts;
      let dark = 0;
      for (let i = 0; i < 12 * 60 && s.cuts === cuts; i++) {
        g.step({}, { y: 1 }, Math.PI / 2);
        dark = Math.max(dark, s.hud().veil);
      }
      expect(dark).toBeGreaterThan(0.99);
      expect(s.cuts).toBe(cuts + 1);
      g.wait(1.5);
      expect(s.hud().veil).toBe(0);
      expect(s.mode).toBe("foot");
      expect(g.all("tumble").at(-1)!.hard).toBeGreaterThan(ROAM.tooHard);
      return g.pos();
    };
    // The last good place he stood was the edge he fell from. Twice from there is once too often: then it is the beach.
    expect(over()[1]).toBeCloseTo(TOWER, 1);
    const at = over();
    expect(Math.abs(at[1] - toy.ground(at[0], at[2]))).toBeLessThan(0.3);
    expect(s.life.money).toBe(90 + g.all("money").reduce((n, e) => n + e.sum, 0) + g.all("coin").reduce((n, e) => n + e.worth, 0));
  });

  it("stuck where he has just come ashore: he stands on the beach there, and not where he walked before he went to sea", () => {
    let fast = false;
    const g = play({ fast: () => fast });
    const { s } = g;
    g.ashore();
    g.walk(30, -44);
    const walked = g.pos();
    // Off the pier, out to sea, and ashore again further along.
    g.lift([100, 1.3, 20]);
    for (let i = 0; i < 6 * 60 && s.mode === "foot"; i++) g.step({}, { y: 1, run: true });
    expect(s.mode).toBe("surf");
    expect(g.sail(60, 30, 60)).toBe(true);
    expect(g.sail(-10, -26, 120, () => s.mode === "foot", 0)).toBe(true);
    g.wait(0.8);
    const ashore = g.pos();
    fast = true;
    const cuts = s.cuts;
    for (let i = 0; i < 20 * 60 && s.cuts === cuts; i++) g.step({}, { y: 1 }, Math.floor(i / 42) * (Math.PI / 2));
    expect(s.cuts).toBe(cuts + 1);
    const at = g.pos();
    expect(Math.hypot(at[0] - walked[0], at[2] - walked[2]), `${walked}; ${ashore}; ${at}`).toBeGreaterThan(20);
    expect(Math.hypot(at[0] - ashore[0], at[2] - ashore[2]), `${walked}; ${ashore}; ${at}`).toBeLessThan(20);
  });

  it("stuck where he cannot get out again: it is dark for a moment, and he stands where he last stood well, with what he had under his arm", () => {
    // A flat roof, the wall of the next house behind it, and between the two a shaft that is not a metre wide.
    const [x, z, y] = [-4, -56, survey.groundAt(-4, -56) - 1];
    const house: Box[] = [
      { at: [x - 2.45, y, z], size: [4, 7, 8] },
      { at: [x + 2.45, y, z], size: [4, 12, 8] },
      { at: [x, y, z - 2.2], size: [0.9, 7, 3.6] },
      { at: [x, y, z + 2.2], size: [0.9, 7, 3.6] },
    ];
    const roof = y + 7;
    const g = play({ life: { money: 90, earned: 90 }, land: createSolid(toyLand(survey.groundAt, house), survey.groundAt, groundFabric(survey)) });
    g.ashore();
    const { s } = g;
    expect(s.board().at).toBe("arm");
    /** Over the roof, into the hole, and then every key in turn, and a jump now and then. */
    const caught = (): { after: number; dark: number } => {
      g.lift([x - 3.4, roof, z]);
      const cuts = s.cuts;
      let [after, dark] = [0, 0];
      for (let i = 0; i < 30 * 60 && s.cuts === cuts; i++) {
        const down = g.pos()[1] < roof - 2;
        if (down) after += 1 / 60;
        g.step({}, down ? { y: 1, run: true, jump: after % 1.3 > 1 } : { y: 1 }, down ? Math.floor(after / 0.7) * (Math.PI / 2) : Math.PI / 2);
        dark = Math.max(dark, s.hud().veil);
      }
      expect(s.cuts).toBe(cuts + 1);
      g.wait(1.5);
      expect(s.hud().veil).toBe(0);
      expect(s.man().pose.move).toBe("ground");
      return { after, dark };
    };
    const { after, dark } = caught();
    expect(after).toBeGreaterThan(5);
    expect(after).toBeLessThan(12);
    expect(dark).toBeGreaterThan(0.99);
    expect(g.pos()[1]).toBeCloseTo(roof, 1);
    expect(g.pos()[0]).toBeLessThan(x - 1);
    expect(s.board().at).toBe("arm");
    // At once again, from the same place: then it is the beach.
    caught();
    expect(Math.abs(g.pos()[1] - toy.ground(g.pos()[0], g.pos()[2]))).toBeLessThan(0.3);
    expect(Math.hypot(g.pos()[0] - x, g.pos()[2] - z)).toBeGreaterThan(6);
    expect(s.board().at).toBe("arm");
    expect(s.life.money).toBe(90 + g.all("money").reduce((n, e) => n + e.sum, 0) + g.all("coin").reduce((n, e) => n + e.worth, 0));
  });

  it("carried to a wave from land he is on his board there, and that is the one he had", () => {
    const g = play({ life: { boards: ["gamla", "lagom"], board: "lagom" } });
    g.ashore();
    g.walk(44, -44);
    g.press("board");
    g.s.goTo("strupen");
    g.wait(0.3);
    expect(g.s.hud().veil).toBeGreaterThan(0.5);
    g.wait(0.6);
    expect(g.s.mode).toBe("surf");
    expect(g.s.rider).toMatchObject({ mode: "ride", under: "lagom" });
    // It is a long wave, and he is put down where the next one breaks: somewhere along it.
    expect(breakAt(g.s.rider.p[0], g.s.rider.p[2]) ?? "strupen").toBe("strupen");
    expect(Math.hypot(g.s.rider.p[0] + 95, g.s.rider.p[2] - 230)).toBeLessThan(600);
    expect(g.all("mode").map((e) => e.mode)).toEqual(["foot", "surf"]);
    // On the water the keys of the land do nothing, and the hands of the water do.
    for (let i = 0; i < 120; i++) g.step({ lean: 0.5 });
    expect(g.s.mode).toBe("surf");
  });
});

describe("the two places of the map that are on land", () => {
  const facing = (g: ReturnType<typeof play>, x: number, z: number): number => {
    const { pos, yaw } = g.s.man();
    return Math.abs(wrap(Math.atan2(x - pos[0], z - pos[2]) - yaw));
  };

  it("from the sea and from land: through the dark, on his feet, the board under his arm, looking at what he came for", () => {
    const g = play({ life: { boards: ["gamla", "sillen"] } });
    for (const [to, x, z] of [["shop", 17.6, -56], ["home", -69.8, -47], ["shop", 17.6, -56]] as const) {
      g.s.goTo(to);
      g.wait(0.4);
      expect(g.s.hud().veil, to).toBeGreaterThan(0.5);
      g.wait(0.6);
      expect(g.s.mode).toBe("foot");
      expect(g.s.board()).toMatchObject({ id: "gamla", at: "arm" });
      const [px, py, pz] = g.pos();
      expect(Math.hypot(px - x, pz - z), to).toBeLessThan(5);
      expect(facing(g, x, z)).toBeLessThan(0.3);
      g.wait(1.5);
      expect(g.s.hud().veil).toBe(0);
      expect(Math.hypot(g.pos()[0] - px, g.pos()[1] - py, g.pos()[2] - pz)).toBeLessThan(0.1);
      // The board he left behind comes along as well.
      g.press("board");
      expect(g.s.board().at).not.toBe("arm");
    }
    expect(g.all("mode").map((e) => e.mode)).toEqual(["foot"]);
    g.s.goTo("plask");
    g.wait(1);
    expect(g.s.mode).toBe("surf");
    expect(g.s.board()).toMatchObject({ id: "gamla", at: "feet" });
  });

  it("a room has a door, and he is put down before it", () => {
    // Three walls, a roof, and a wide way out to the east. There is a small one to the north as well.
    const room = createSolid(
      joinLand([{
        name: "room",
        ...boxes([
          { at: [19, FLOOR - 0.2, -56], size: [30, 0.2, 24], fabric: "wood" },
          { at: [16, FLOOR, -52], size: [10, 3, 0.2] },
          { at: [13, FLOOR, -60], size: [4, 3, 0.2] },
          { at: [18.6, FLOOR, -60], size: [4.8, 3, 0.2] },
          { at: [11, FLOOR, -56], size: [0.2, 3, 8.2] },
          { at: [16, FLOOR + 3, -56], size: [10.4, 0.2, 8.4], fabric: "tile" },
          // The dearest one lies on a stone, in the middle.
          { at: [15.5, FLOOR, -56], size: [1.4, 0.6, 1.4] },
        ]),
        lines: [], routes: [], walks: [], lamps: [], named: [],
        spots: [[12, -53], [12, -59], [19, -53], [19, -59], [15.5, -56]].map(([x, z], i): Spot => ({ id: `w${i}`, k: "board", p: [x, FLOOR, z], yaw: 0, note: BOARDS[i + 1].id })),
      }]),
      () => 0,
    );
    const at = doorOf(room, room.land.spots)!;
    expect(at.p[0]).toBeGreaterThan(21.5);
    expect(at.p[0]).toBeLessThan(25);
    expect(Math.abs(at.p[2] + 56)).toBeLessThan(4);
    expect(at.p[1]).toBeCloseTo(FLOOR, 2);
    expect(Math.sin(at.yaw)).toBeLessThan(-0.7);
    expect(doorOf(room, [])).toBeNull();
  });

  it("home is where the island wants a morning to begin, when it says so", () => {
    const { home, bed } = homeRacks(toy.land.spots);
    const plain = yardOf(toy, home, bed)!;
    const says = (p: V3): Solid => ({ ...toy, land: { ...toy.land, spots: [...toy.land.spots, { id: MORNING, k: "photo", p, yaw: 2.07 }] } });
    const at: V3 = [plain.p[0] + 0.8, plain.p[1] + 0.05, plain.p[2] + 0.4];
    const there = yardOf(says(at), home, bed)!;
    expect([there.p[0], there.p[2], there.yaw]).toEqual([at[0], at[2], 2.07]);
    expect(there.p[1]).toBeCloseTo(plain.p[1], 1);
    // Written down a little too high it is the same place.
    expect(yardOf(says([at[0], at[1] + 1.2, at[2]]), home, bed)!.p[1]).toBeCloseTo(plain.p[1], 0);
  });

  it("without an island there is nothing to be carried to", () => {
    const g = play({ land: null });
    g.s.goTo("home");
    g.wait(1);
    expect(g.s.mode).toBe("surf");
    expect(g.s.hud().veil).toBe(0);
  });
});

describe("what he is told, and when", () => {
  /** Every hint that came up while he did something. */
  function hints(g: ReturnType<typeof play>, seconds: number, keys: Partial<Steps> = {}, view = 0): string[] {
    const seen: string[] = [];
    for (let i = 0; i < seconds * 60; i++) {
      g.step({}, keys, view);
      const { hint } = g.s.hud();
      if (hint && hint !== seen[seen.length - 1]) seen.push(hint);
    }
    return seen;
  }

  it("at his door how to walk, and nothing about a picture of himself before he has gone a few steps", () => {
    const { home, bed } = homeRacks(toy.land.spots);
    const { p } = yardOf(toy, home, bed)!;
    // The place where a morning begins is a view as well: he stands on it.
    const plain = toyLand(survey.groundAt);
    const land = createSolid({ ...plain, spots: [...plain.spots, { id: MORNING, k: "photo", p, yaw: 2.07 }] }, survey.groundAt, groundFabric(survey));
    const g = play({ land });
    g.s.goTo("home");
    g.wait(2.5);
    expect(g.s.mode).toBe("foot");
    expect(hints(g, 5)[0]).toBe("walk");
    const views = (): number => g.said.filter((w) => w.word === "photo").length;
    expect(views()).toBe(0);
    // Whoever comes back to it has come for it.
    g.walk(p[0] + 1, p[2] + 4.5);
    g.walk(p[0] + 0.5, p[2] + 0.5, 0.4);
    g.wait(1);
    expect(views()).toBe(1);
  });

  it("where nobody lives that the map takes him home, and not once he has had the map open", () => {
    const beach: V3 = [-300, survey.groundAt(-300, -45), -45];
    for (const knows of [false, true]) {
      const g = play();
      g.ashore();
      if (knows) g.s.learn("map");
      g.lift(beach);
      expect(hints(g, 40, { y: 0.02 }).includes("lost")).toBe(!knows);
    }
    // On his own beach nobody is lost.
    const g = play();
    g.ashore();
    expect(hints(g, 40, { y: 0.02 })).not.toContain("lost");
  });

  it("at sea that he can pay for a board, as soon as he can, and never again when he has them all", () => {
    const price = BOARDS.find((b) => b.price > 0)!.price;
    const seen = (life: Partial<Life>): number => {
      const g = play({ life, at: "langdans" });
      // Whoever has made that much knows how to get on to a wave.
      for (const key of ["steer", "go", "catch", "back", "line", "carve", "stall", "out", "spring"]) g.s.learn(key);
      for (let i = 0; i < 90 * 60 && g.all("ride-over").length === 0; i++) g.step({ steer: Math.sin(i / 40) * 0.6, lean: 0.4 });
      expect(g.all("ride-over").length).toBe(1);
      return hints(g, 29).filter((k) => k === "shop").length;
    };
    expect(seen({ money: price, earned: price })).toBe(1);
    expect(seen({})).toBe(0);
    expect(seen({ money: 90_000, earned: 90_000, boards: BOARDS.map((b) => b.id) })).toBe(0);
  });

  it("on land where the shop is, but not while he stands in it, and never asked anywhere twice within a minute", () => {
    const told = (where: V3): string[] => {
      const g = play({ life: { money: 5000, earned: 5000 } });
      g.ashore();
      g.press("board");
      for (const key of ["walk", "look", "jump", "run", "put", "water", "whistle", "flag"]) g.s.learn(key);
      g.lift(where);
      return hints(g, 60, { y: 0.02 });
    };
    // There it is the map that he is told of, after a while.
    expect(told([19, FLOOR, -54])).toEqual(["map"]);
    expect(told([-20, survey.groundAt(-20, -46), -46])).toEqual(["shop"]);
  });

  it("of a flag where he sees one, and not on the other side of a wall", () => {
    const told = (more: readonly Box[]): string[] => {
      const g = play({ land: createSolid(toyLand(survey.groundAt, more), survey.groundAt, groundFabric(survey)) });
      g.ashore();
      for (const key of ["walk", "look", "jump", "run", "put", "water", "whistle", "map"]) g.s.learn(key);
      g.lift([22, survey.groundAt(22, -44), -44]);
      return hints(g, 12, { y: 0.02 });
    };
    expect(told([])).toEqual(["flag"]);
    expect(told([{ at: [26, survey.groundAt(26, -44) - 0.5, -44], size: [0.3, 4, 6] }])).toEqual([]);
  });

  it("while the clock runs only what helps him along, and the rest when it has stopped", () => {
    const g = play();
    g.ashore();
    g.lift([30, survey.groundAt(30, -44), -44]);
    const on = hints(g, 50, { y: 0.02 });
    expect(g.s.hud().route).not.toBeNull();
    expect(on).toContain("look");
    expect(on.filter((k) => !["hands", "walk", "look", "jump", "run", "dive"].includes(k))).toEqual([]);
    g.lift([-20, survey.groundAt(-20, -46), -46]);
    expect(hints(g, 50, { y: 0.02 })).toContain("put");
    expect(g.s.hud().route).toBeNull();
  });

  it("the key for the board once: whoever has just read it beside a wall is not told again in other words", () => {
    const teacher = createTeacher(() => {});
    const said: { key: string; at: number }[] = [];
    for (let t = 0; t < 80; t += 1 / 60) {
      // He carries it about, and after half a minute he wants up somewhere with it.
      teacher.step({ speed: 1, move: "ground", board: "arm", gap: 0, shore: false, rich: false, flag: false, high: false, far: false, jump: false, wants: t > 30 && t < 31 }, 1 / 60, []);
      const key = teacher.next((k, when) => (when && (k === "hands" || k === "put") ? k : null));
      if (key && said.at(-1)?.key !== key) said.push({ key, at: t });
    }
    expect(said.map((w) => w.key)).toEqual(["hands", "put"]);
    expect(said[1].at - said[0].at).toBeGreaterThan(30);
  });

  it("three times what he will not do, in however many visits, and as often as he needs it what he needs", () => {
    const local = new Memory();
    const seen = [1, 2, 3, 4].map(() => {
      const g = play({ local });
      g.ashore();
      return hints(g, 42);
    });
    const times = (key: string): number[] => seen.map((v) => v.filter((k) => k === key).length);
    expect(times("look")).toEqual([1, 1, 1, 0]);
    // He stands there and does not know how to walk: today as well.
    expect(times("walk")[3]).toBeGreaterThan(0);
  });

  it("by Barbro what a board costs while he cannot pay it, and that he can when he can", () => {
    const tips = (kronor: number, own = false): string[] =>
      LINES.filter((l) => l.on === "tip" && l.who === "barbro" && /Bordet is|in his shorts/.test(l.text) && (!l.if || l.if({ ...FACTS, kronor, has: () => true, did: () => own }))).map((l) => l.text.slice(0, 8));
    const { price } = boardOf("bordet");
    expect(tips(price - 1)).toEqual(["Bordet i"]);
    expect(tips(price)).toEqual(["Somebody"]);
    expect(tips(price, true)).toEqual([]);
  });
});

// ---------------------------------------------------------------- what there is to do

describe("in the shop", () => {
  const inside = (life: Partial<Life>): ReturnType<typeof play> => {
    const g = play({ life: { done: ["ashore"], ...life } });
    g.ashore();
    g.walk(19, -50);
    return g;
  };

  it("without enough money nothing is bought, and he is told how much there is to go", () => {
    const { price } = boardOf("bordet");
    const g = inside({ money: price - 400, earned: price - 400 });
    const had = g.s.life.money;
    g.walk(18, -54.9, 0.3);
    g.wait(0.4);
    expect(g.s.hud().ware).toMatchObject({ id: "bordet", owned: false, can: false });
    g.press("act");
    expect(g.all("bought")).toEqual([]);
    expect(g.s.life).toMatchObject({ money: had, boards: ["gamla"] });
    expect(had).toBeLessThan(price);
    expect(g.all("say").at(-1)!.text).toContain(`${kr(price - had)}\u00a0kr`);
    expect(g.s.board()).toMatchObject({ id: "gamla", at: "arm" });
  });

  it("at night she has gone home: a note on the counter says it and nobody does, and what is bought is bought", () => {
    for (const [x, id] of [[18, "bordet"], [16, "guldfisken"]] as const) {
      const { price, name } = boardOf(id);
      const filled = (lines: readonly string[], what: string): string[] => lines.map((s) => whole(s.replace("%", what)));
      for (const up of [true, false]) {
        for (const money of [price - 400, price]) {
          const g = inside({ money, earned: money });
          g.s.somebody = (spot) => up && spot === "keeper";
          g.walk(x, -54.9, 0.3);
          g.wait(0.4);
          const by = price - g.s.life.money;
          expect(by > 0).toBe(money < price);
          // The key says which of the two it will be: to be asked, or to be read.
          const { prompt, ware } = g.s.hud();
          expect(promptWords(prompt!, ware, g.s.day).short).toBe(by <= 0 ? `Buy ${name}` : up ? "Ask" : "Read the note");
          g.press("act", 1.6);
          const said = g.all("say").at(-1)!;
          expect(said.who).toBe(up ? "Barbro" : "");
          const sold = id === "guldfisken" ? [up ? SOLD_LAST : AWAY.last] : up ? SOLD : AWAY.sold;
          expect(by > 0 ? filled(up ? SHORT : AWAY.short, kr(by)) : filled(sold, name)).toContain(said.text);
          expect(g.all("bought")).toEqual(by > 0 ? [] : [{ k: "bought", what: id, price }]);
          expect(g.s.board()).toMatchObject({ id: by > 0 ? "gamla" : id, at: "arm" });
          adds(g, money);
        }
      }
    }
  });

  it("once he has paid, nothing there asks him for the money he no longer has", () => {
    for (const [x, name, price] of [[18, boardOf("bordet").name, boardOf("bordet").price], [22, "Keps", garmentOf("keps")!.price]] as const) {
      const g = inside({ money: price, earned: price });
      g.walk(x, -54.9, 0.3);
      g.wait(0.4);
      expect(g.s.hud().prompt).toEqual({ key: "buy", name });
      g.step({}, { act: true });
      expect(g.all("bought").length).toBe(1);
      let asked = 0;
      for (let i = 0; i < 96; i++) {
        const { prompt } = g.s.hud();
        if (prompt?.key === "buy" && prompt.name === name) asked++;
        g.step();
      }
      expect(asked, name).toBe(0);
    }
  });

  it("clothes are on him while he stands before them, and stay on when he has paid", () => {
    const g = inside({ money: 500, earned: 500 });
    const { s } = g;
    const plain = s.outfit;
    const had = s.life.money;
    g.walk(22, -54.9, 0.3);
    g.wait(0.4);
    expect(s.hud()).toMatchObject({ prompt: { key: "buy", name: "Keps" }, ware: { kind: "wear", id: "keps", owned: false, can: true } });
    expect(s.outfit).toEqual({ ...plain, head: "keps" });
    expect(s.life.wears.head).toBeNull();
    // The same object as long as it is the same clothes: whoever dresses him looks at that.
    const on = s.outfit;
    g.wait(0.3);
    expect(s.outfit).toBe(on);
    g.walk(22, -51);
    expect(s.outfit).toEqual(plain);
    g.walk(22, -54.9, 0.3);
    g.wait(0.4);
    g.press("act");
    expect(s.life).toMatchObject({ wears: { head: "keps" }, money: had - garmentOf("keps")!.price });
    expect(s.hud().prompt).toEqual({ key: "wear", name: "Keps" });
    // Again: off. And again: on, for nothing.
    g.press("act");
    expect(s.life.wears.head).toBeNull();
    g.press("act");
    expect(s.life.wears.head).toBe("keps");
    expect(g.all("bought").length).toBe(1);
    expect(g.all("wore").length).toBe(3);
    adds(g, 500);
  });

  it("a key pressed twice in a hurry pays once, and does not take off him what he has just paid for", () => {
    for (const between of [0.15, 0.4, 0.8]) {
      const g = inside({ money: 500, earned: 500 });
      const { s } = g;
      g.walk(22, -54.9, 0.3);
      g.wait(0.4);
      g.press("act", between);
      // While he puts his money away nothing is asked about it: he has it on, and that is what the tag says.
      expect(s.hud(), `${between}`).toMatchObject({ prompt: null });
      g.press("act", 0.2);
      expect(s.life.wears.head, `${between}`).toBe("keps");
      expect(s.outfit.head).toBe("keps");
      expect([g.all("bought").length, g.all("wore").length]).toEqual([1, 1]);
      g.wait(1.2 - between);
      expect(s.hud()).toMatchObject({ prompt: { key: "wear", name: "Keps" }, ware: { id: "keps", using: true } });
      // From then on the key does what it says.
      g.press("act");
      expect(s.life.wears.head).toBeNull();
      adds(g, 500);
    }
  });

  it("another board of his is taken for nothing, in the shop and at home, and the one he had goes to its rack", () => {
    const g = inside({ boards: ["gamla", "bordet", "sillen"] });
    const { s } = g;
    expect(s.racked.map((r) => r.id)).toEqual(["bordet", "sillen"]);
    g.walk(18.8, -54.9, 0.25);
    g.wait(0.4);
    expect(s.hud().prompt).toEqual({ key: "ride", name: "Sillen" });
    g.press("act");
    expect(s.board()).toMatchObject({ id: "sillen", at: "arm" });
    expect(s.racked.map((r) => r.id)).toEqual(["bordet", "gamla"]);
    expect(s.life.board).toBe("sillen");
    // At home.
    g.walk(-60, -46);
    const { p } = s.racked[0];
    g.walk(p[0], p[2] + 1.1, 0.3);
    for (let i = 0; i < 40; i++) g.step({}, {}, Math.PI);
    g.walk(p[0], p[2] + 0.5, 0.3);
    g.wait(0.3);
    expect(s.hud().prompt).toEqual({ key: "ride", name: "Bordet" });
    g.press("act");
    expect(s.board()).toMatchObject({ id: "bordet", at: "arm" });
    expect(s.racked.map((r) => r.id)).toEqual(["sillen", "gamla"]);
    expect(g.all("bought")).toEqual([]);
  });

  it("the board he gives back stands where the one he takes has stood, and the others stay where they are", () => {
    const g = play({ life: { done: ["ashore"], boards: ["gamla", "bordet", "sillen", "potatisen", "lagom"] } });
    const { s } = g;
    const places = (): Record<string, number> => Object.fromEntries(s.racked.map((r) => [r.id, r.p[0]]));
    g.ashore();
    const before = places();
    expect(Object.keys(before)).toEqual(["bordet", "sillen", "potatisen", "lagom"]);
    g.walk(-60, -44);
    const x = before.sillen;
    g.walk(x, -45.4, 0.3);
    for (let i = 0; i < 20; i++) g.step({}, { y: 0.05 }, Math.PI);
    g.wait(0.3);
    expect(s.hud().prompt).toEqual({ key: "ride", name: "Sillen" });
    // Twice in a hurry, and he does not have the old one again.
    g.press("act", 0.45);
    g.press("act", 0.1);
    expect(s.hud().prompt).toBeNull();
    g.wait(1.2);
    expect(s.board()).toMatchObject({ id: "sillen", at: "arm" });
    const { sillen, ...rest } = before;
    expect(places()).toEqual({ ...rest, gamla: sillen });
    expect(s.hud().prompt).toEqual({ key: "ride", name: "Gamla" });
    // By the phone it is the same.
    expect(s.ride("lagom")).toBe(true);
    g.step();
    expect(places()).toEqual({ bordet: before.bordet, gamla: before.sillen, potatisen: before.potatisen, sillen: before.lagom });
  });

  it("they stand where he left them when the page has been loaded again as well", () => {
    const local = new Memory();
    const first = play({ local, life: { done: ["ashore"], money: 60_000, earned: 60_000 } });
    const places = (g: ReturnType<typeof play>): Record<string, number> => Object.fromEntries(g.s.racked.map((r) => [r.id, r.p[0]]));
    first.ashore();
    // Bought in another order than they hang in the shop: each of them comes home when he takes the next.
    for (const [x, id] of [[16, "guldfisken"], [18.8, "sillen"], [18, "bordet"]] as const) {
      first.walk(x, -51);
      first.walk(x, -54.9, 0.25);
      first.wait(0.4);
      first.press("act", 3);
      expect(first.s.board()).toMatchObject({ id, at: "arm" });
    }
    expect(first.s.ride("gamla")).toBe(true);
    first.step();
    const left = places(first);
    expect(Object.keys(left).sort()).toEqual(["bordet", "guldfisken", "sillen"]);
    expect(Object.keys(left)).not.toEqual(first.s.life.boards.filter((id) => id !== "gamla"));
    first.s.keep();
    const again = play({ local });
    expect(places(again)).toEqual(left);
    // And from there on as it always was: one for the other.
    expect(again.s.ride("sillen")).toBe(true);
    again.step();
    const { sillen, ...rest } = left;
    expect(places(again)).toEqual({ ...rest, gamla: sillen });
    again.s.keep();
    expect(places(play({ local }))).toEqual(places(again));
  });

  it("nothing is written down about that in an old game, or nonsense: then they stand in the order of the shop, each of his once", () => {
    const boards: BoardId[] = ["gamla", "bordet", "sillen", "potatisen"];
    const as = (text: string | null): (string | null)[] => {
      const local = new Memory();
      if (text !== null) local.setItem("hugoslekstuga:dyning:racks", text);
      const g = play({ local, life: { boards } });
      // To look is not to change anything.
      expect(local.getItem("hugoslekstuga:dyning:racks")).toBe(text);
      const at = homeRacks(toy.land.spots).home.map((s) => s.p[0]);
      return at.map((x) => g.s.racked.find((r) => r.p[0] === x)?.id ?? null);
    };
    const old = ["bordet", "sillen", "potatisen", null, null, null];
    for (const text of [null, "", "{", "null", "7", "{}", "[]", '"sillen"', "[1,2,{}]", '["mormors","nobody"]']) expect(as(text), String(text)).toEqual(old);
    expect(as('[null,"potatisen",null,"bordet","sillen"]')).toEqual([null, "potatisen", null, "bordet", "sillen", null]);
    // One of them is missing, one is not his, one is there twice, one is the one in his arm: they are all there, and once.
    expect(as('["potatisen","mormors","potatisen","gamla","bordet"]')).toEqual(["potatisen", "sillen", null, null, "bordet", null]);
    expect(as(JSON.stringify([null, null, null, null, null, null, null, null, "sillen", "bordet"]))).toEqual(["bordet", "sillen", "potatisen", null, null, null]);
  });

  describe("when the game is open in two tabs", () => {
    /** Two pages over one storage, and he is in the shop in both of them with the same money. */
    function tabs(money: number) {
      const local = new Memory();
      const open = (life?: Partial<Life>): ReturnType<typeof play> => {
        const g = play({ local, life });
        g.ashore();
        g.walk(19, -50);
        g.s.keep();
        return g;
      };
      return { local, both: [open({ done: ["ashore"], money, earned: money }), open()] as const };
    }
    const before = (g: ReturnType<typeof play>, x: number, id: string): void => {
      g.walk(x, -54.9, 0.3);
      g.wait(0.4);
      expect(g.s.hud().ware?.id).toBe(id);
    };
    /** What he has found in this one himself. */
    const found = (g: ReturnType<typeof play>): number => g.told.reduce((n, { e }) => n + (e.k === "money" ? e.sum : e.k === "coin" ? e.worth : 0), 0);
    const there = (local: Memory): Life => createStore(local).readLife();

    it("what he has bought in the one is not sold to him again in the other: it is his there as well, and paid for once", () => {
      for (const [x, id, price] of [[18.8, "sillen", boardOf("sillen").price], [22, "keps", garmentOf("keps")!.price]] as const)
        for (const order of [[0, 1], [1, 0]] as const) {
          const { local, both } = tabs(price + 600);
          const [one, other] = order.map((i) => both[i]);
          before(other, x, id);
          before(one, x, id);
          one.press("act", 3);
          one.s.keep();
          expect(one.all("bought").map((e) => e.what)).toEqual([id]);
          // Nothing has told him yet, and he wants it here, too.
          expect(other.s.hud().prompt?.key).toBe("buy");
          other.press("act", 3);
          other.s.keep();
          expect(other.all("bought"), id).toEqual([]);
          if (id === "keps") expect(other.s.life.wears.head).toBe(id);
          else expect(other.s.board()).toMatchObject({ id, at: "arm" });
          const left = 600 + found(one) + found(other);
          expect(other.s.life.money, id).toBe(left);
          one.s.keep();
          expect(there(local).money, id).toBe(left);
          expect([...there(local).boards, ...there(local).owns].filter((w) => w === id)).toEqual([id]);
        }
    });

    it("and what he has paid in the one he does not have in the other: there is so much to go", () => {
      const { price } = boardOf("bordet");
      const { both: [one, other], local } = tabs(price + 50);
      before(other, 18.8, "sillen");
      before(one, 18, "bordet");
      one.press("act", 3);
      one.s.keep();
      const left = there(local).money;
      expect(left).toBeLessThan(boardOf("sillen").price);
      other.press("act", 3);
      expect(other.all("bought")).toEqual([]);
      expect(other.s.life).toMatchObject({ money: left, boards: ["gamla", "bordet"] });
      expect(other.all("say").at(-1)!.text).toContain(kr(boardOf("sillen").price - left));
    });

    it("a haircut is paid for once", () => {
      const { local, both: [one, other] } = tabs(600);
      const had = there(local).money;
      for (const g of [one, other]) {
        expect(g.s.wear("hair", "buzz")).toBe(true);
        g.step();
        g.s.keep();
        expect(there(local).money).toBe(had - garmentOf("buzz")!.price);
      }
      expect(one.all("bought").length + other.all("bought").length).toBe(1);
      expect(other.s.life.wears.hair).toBe("buzz");
    });

    it("two windows beside each other, and nobody waits for the other: what is paid for is written down that moment", () => {
      const { local, both: [one, other] } = tabs(boardOf("sillen").price + 600);
      before(other, 18.8, "sillen");
      before(one, 18.8, "sillen");
      // Something has just been written down: whatever comes next could wait for two seconds.
      one.s.ride("gamla");
      one.s.keep();
      one.press("act", 0);
      other.press("act", 3);
      expect(one.all("bought").length + other.all("bought").length).toBe(1);
      expect(there(local).money).toBe(600 + found(one) + found(other));
      // From the phone the page lies still, and no step comes after it.
      const had = there(local).money;
      for (const g of [one, other]) expect(g.s.wear("hair", "buzz")).toBe(true);
      expect(there(local).money).toBe(had - garmentOf("buzz")!.price);
      expect(one.s.life.wears.hair).toBe("buzz");
      expect(other.s.life.wears.hair).toBe("buzz");
    });

    it("and pressed twice in a hurry, what is his already is not put on and taken off again", () => {
      const { both: [one, other] } = tabs(garmentOf("keps")!.price + 200);
      before(other, 22, "keps");
      before(one, 22, "keps");
      one.press("act", 0);
      other.press("act", 0.1);
      other.press("act", 2);
      expect(other.all("bought")).toEqual([]);
      expect(other.s.life.wears.head).toBe("keps");
    });

    it("the page that is seen again knows what has come and gone: the money, the prices, and a board in the rack at home. To look writes nothing down", () => {
      const { local, both: [one, other] } = tabs(boardOf("sillen").price + 300);
      before(one, 18.8, "sillen");
      one.press("act", 3);
      one.s.keep();
      const stood = [...local.map];
      expect(other.s.racked).toEqual([]);
      other.s.meet();
      expect(other.s.life).toMatchObject({ money: one.s.life.money, earned: one.s.life.earned, boards: ["gamla", "sillen"], board: "gamla" });
      expect(other.s.racked.map((r) => r.id)).toEqual(["sillen"]);
      expect([...local.map]).toEqual(stood);
      before(other, 18.8, "sillen");
      expect(other.s.hud()).toMatchObject({ prompt: { key: "ride" }, ware: { owned: true } });
      // And whatever both of them find from now on adds up, as it always has.
      const had = there(local).money;
      for (const [g, x] of [[one, 30], [other, 52]] as const) {
        const own = found(g);
        g.walk(x, -44, 1);
        g.s.keep();
        expect(found(g), `${x}`).toBeGreaterThanOrEqual(own);
      }
      for (const g of [one, other]) g.s.meet();
      expect(there(local).money).toBeGreaterThanOrEqual(had);
      expect(one.s.life.money).toBe(there(local).money);
      expect(other.s.life.money).toBe(there(local).money);
    });
  });

  it("from the phone: only what is his, never without trousers, and a haircut has its price", () => {
    const g = play({ life: { money: 200, earned: 200, owns: ["shorts", "linne", "keps"], boards: ["gamla", "lagom"] } });
    const { s } = g;
    expect(s.wear("head", "keps")).toBe(true);
    expect(s.wear("head", "halmhatt")).toBe(false);
    expect(s.wear("feet", "keps")).toBe(false);
    expect(s.wear("legs", null)).toBe(false);
    expect(s.wear("hair", null)).toBe(false);
    expect(s.wear("top", null)).toBe(true);
    expect(s.wear("dye", "#3f8f96")).toBe(true);
    expect(s.wear("dye", "blue")).toBe(false);
    expect(s.wear("hair", "knut")).toBe(true);
    expect(s.wear("hair", "langt")).toBe(false);
    expect(s.wear("hair", "surf")).toBe(true);
    expect(s.life).toMatchObject({ money: 80, wears: { head: "keps", top: null, legs: "shorts", hair: "surf", dye: "#3f8f96" } });
    expect(s.outfit).toBe(s.life.wears);
    expect(s.ride("mormors")).toBe(false);
    expect(s.ride("lagom")).toBe(true);
    g.step();
    expect(g.all("bought")).toEqual([{ k: "bought", what: "knut", price: 120 }]);
    adds(g, 200);
    // At sea he goes on on the one he stands on until he is put on the water again.
    s.goTo("plask");
    for (let i = 0; i < 60; i++) g.step();
    expect(s.rider.under).toBe("lagom");
  });
});

describe("small things", () => {
  it("what somebody says because he asked is heard out: for a second the key does nothing, and after that it is the next sentence", () => {
    for (const between of [0.1, 0.35, 0.8]) {
      const g = play({ life: { done: ["ashore"] } });
      g.s.somebody = () => true;
      g.ashore();
      g.walk(0, -43);
      g.walk(0, -46.6, 0.3);
      g.wait(0.4);
      const said = (): string[] => g.all("say").map((e) => e.text);
      expect(said()).toEqual([]);
      g.press("act", between);
      const first = said();
      expect(first.length).toBe(1);
      // Two presses in a hurry are one. What the key is for is on it all the while.
      expect(g.s.hud().prompt).toEqual({ key: "talk", name: "Glass-Göran" });
      g.press("act", 0.1);
      expect(said(), `${between}`).toEqual(first);
      expect(g.s.hud().prompt).toEqual({ key: "talk", name: "Glass-Göran" });
      g.wait(1);
      g.press("act", 0.1);
      expect(said().length, `${between}`).toBe(2);
    }
  });

  it("a hammock: dark, and it is evening; from there it is morning. The sea goes on, and what was news yesterday is news again, if there was a day between", () => {
    const g = play({ day: 0.5, life: { done: ["ashore"] } });
    g.ashore();
    g.press("board");
    const { s } = g;
    const slept: number[] = [];
    const sleep = (): void => {
      g.walk(-68, -42.2, 0.3);
      g.wait(0.3);
      expect(s.hud().prompt).toEqual({ key: "sleep", name: "" });
      const before = slept.length;
      const t = s.simTime;
      g.step({}, { act: true });
      let dark = 0;
      for (let i = 0; i < 240; i++) {
        g.step();
        dark = Math.max(dark, s.hud().veil);
        if (s.slept !== null) {
          slept.push(s.slept);
          // The picture is dark when the sun jumps.
          expect(s.hud().veil).toBeGreaterThan(0.95);
          s.day = s.slept;
        }
      }
      expect(slept.length).toBe(before + 1);
      expect(dark).toBeGreaterThan(0.99);
      expect(s.simTime - t).toBeCloseTo(241 / 60, 1);
      expect(s.hud().veil).toBe(0);
      expect(s.mode).toBe("foot");
    };
    g.walk(-60, -42);
    const turn = s.coinsTurn;
    sleep();
    expect(slept[0]).toBeGreaterThan(0.72);
    sleep();
    expect(slept[1]).toBeLessThan(0.3);
    // Two naps in a row are no new day: the light is another, and nothing else.
    expect(s.coinsTurn).toBe(turn);
    sleep();
    g.wait(RESTED - s.simTime + 88);
    sleep();
    expect(slept[3]).toBeLessThan(0.3);
    expect(s.coinsTurn).toBeGreaterThan(turn);
    expect(g.all("use").filter((e) => e.what === "hammock").length).toBe(4);
    // There is one word on it, and that is what the place is called.
    expect(g.all("say").filter((e) => e.text === "hemma")).toEqual([]);
  });

  it("carried to a wave while he is falling asleep: he is awake there, and no morning comes after him", () => {
    const g = play({ day: 0.5, life: { done: ["ashore"] } });
    g.ashore();
    g.press("board");
    g.walk(-68, -42.2, 0.3);
    g.wait(0.3);
    const { s } = g;
    g.step({}, { act: true });
    g.wait(0.5);
    s.goTo("plask");
    let slept = 0;
    const cuts = s.cuts;
    for (let i = 0; i < 300; i++) {
      g.step();
      if (s.slept !== null) slept++;
    }
    expect(s.mode).toBe("surf");
    expect(s.cuts).toBe(cuts + 1);
    expect(s.board().at).toBe("feet");
    expect(s.hud().veil).toBe(0);
    // And not when he comes ashore again either.
    s.goTo("home");
    for (let i = 0; i < 200; i++) {
      g.step();
      if (s.slept !== null) slept++;
    }
    expect(s.mode).toBe("foot");
    expect(slept).toBe(0);
  });

  it("a bell, a radio, a sign, a view, a door and somebody to talk to: each says what it was", () => {
    const g = play();
    g.ashore();
    g.press("board");
    const at = (x: number, z: number, word: string, name = ""): void => {
      g.walk(x, z + 1.1, 0.3);
      for (let i = 0; i < 20; i++) g.step({}, { y: 0.05 }, Math.PI);
      g.wait(0.2);
      expect(g.s.hud().prompt, word).toEqual({ key: word, name });
      g.press("act", 0.8);
    };
    at(44, -51, "ring");
    at(10, -48, "radio");
    at(5, -48, "read");
    // Nobody is offered a talk with nobody.
    g.walk(0, -46.9, 0.3);
    g.wait(0.3);
    expect(g.s.hud().prompt).toBeNull();
    g.s.somebody = (id) => id === "goran";
    at(0, -48, "talk", "Glass-Göran");
    at(-5, -48, "photo");
    at(-14, -48, "knock");
    expect(g.all("use").map((e) => [e.what, e.id])).toEqual([["bell", "bell-1"], ["radio", "radio-1"], ["sign", "sign-1"], ["talk", "goran"], ["photo", "view"], ["door", "house"]]);
    const says = g.all("say");
    expect(says[0]).toMatchObject({ who: "", text: "No diving. It is a road." });
    expect(CHATS["Glass-Göran"]).toContain(says[1].text);
    // Whoever has no name has something else to say each time he is asked, and at some places it is about the place.
    expect([topicOf("library"), topicOf("bait, ice, advice"), topicOf("Vid baren"), topicOf("splicing a rope"), topicOf(undefined)]).toEqual(["library", "bait", "bar", "", ""]);
    expect(says[1].seconds).toBeGreaterThan(2);
    expect(KNOCKS).toContain(says[2].text);
  });

  it("nothing is offered to somebody who runs past", () => {
    const g = play();
    g.ashore();
    g.walk(-12, -46.4);
    const from = g.said.length;
    g.walk(26, -46.4, 0.6, { run: true });
    expect(g.said.slice(from).filter((w) => w.word !== "")).toEqual([]);
  });

  it("a coin is worth what the island thinks of him, and the loose ones are not all there every day", () => {
    const coins = createCoins(toy);
    const first = coins.list;
    expect(first.length).toBeGreaterThan(0);
    expect(first.every((c) => c.route === "taken" && !c.gone)).toBe(true);
    // The loose ones are looked for while he does something else. When they are found it is another list, and what lay there lies there still.
    for (let i = 0; i < 2000 && coins.list === first; i++) coins.look();
    expect(coins.list.slice(0, first.length)).toEqual(first);
    const places = hidingPlaces(toy);
    expect(places).toEqual(hidingPlaces(toy));
    expect(coins.list.filter((c) => c.route === null).map((c) => c.p)).toEqual(places);
    const taken = coins.list[0];
    const take = (): number[] => [...coins.gather([taken.p[0], taken.p[1] - 0.9, taken.p[2]])].map((c) => c.worth);
    expect(take()).toEqual([PAY.coin]);
    expect(take()).toEqual([]);
    // Laid out again for another run it is worth less each time, and in the end one krona. It lies there all the same, for it shows the way. In the morning it is worth what it was.
    const worth: number[] = [];
    for (let i = 0; i < 6; i++) {
      coins.lay("taken");
      expect(taken.gone).toBe(false);
      worth.push(...take());
    }
    expect(worth).toEqual([3, 2, 1, 1, 1, 1]);
    expect(taken.gone).toBe(true);
    // The others of that route have only been taken so many times as they have been taken.
    expect(coins.list[1]).toMatchObject({ gone: false, worth: PAY.coin });
    coins.morning(1);
    expect(take()).toEqual([PAY.coin]);
  });

  it("no loose coin hangs over the tip of a post, where nobody can stand", () => {
    // Three metres high and as wide as a hand is long, all over the place but on the way itself.
    const posts: Box[] = [];
    for (let x = -2; x < 62; x += 0.65)
      for (let z = -56; z < -36; z += 0.65) if (Math.abs(z + 46) > 2.5) posts.push({ at: [x, survey.groundAt(x, z), z], size: [0.24, 3, 0.24], fabric: "wood" });
    const places = hidingPlaces(createSolid(toyLand(survey.groundAt, posts), survey.groundAt, groundFabric(survey)));
    const tips = places.filter(([x, , z]) => posts.some(({ at }) => Math.abs(at[0] - x) <= 0.12 && Math.abs(at[2] - z) <= 0.12));
    expect(tips).toEqual([]);
    expect(places.length).toBeGreaterThan(0);
  });
});

// ---------------------------------------------------------------- something with wheels

/** A tea trolley: it goes where one pushes the stick, eight metres a second, and carries a board on its side. */
function trolley(at: V3, ways: Ways) {
  const p: V3 = [...at];
  const v: V3 = [0, 0, 0];
  let yaw = Math.PI / 2;
  const told = { gone: 0, rides: 0, presses: 0 };
  const seat: Seat = {
    p, v,
    get yaw() {
      return yaw;
    },
    step(hands, act, dt, out) {
      yaw -= hands.x * 1.5 * dt;
      const speed = Math.max(0, hands.y) * 8;
      v[0] = Math.sin(yaw) * speed;
      v[2] = Math.cos(yaw) * speed;
      p[0] += v[0] * dt;
      p[2] += v[2] * dt;
      p[1] = ways.solid.ground(p[0], p[2]);
      // Into a lamp post: it stands, and he does not.
      if (hands.jump) return { p: [p[0], p[1] + 0.7, p[2]], yaw, v: [v[0], 2, v[2]], hard: 14 };
      if (!act) return null;
      told.presses++;
      ways.purse.earn(20, "Tea trolley, 9 m", out);
      return { p: [p[0] + Math.cos(yaw) * 0.8, p[1], p[2] - Math.sin(yaw) * 0.8], yaw };
    },
    pose(q) {
      q.crouch = 0.25;
    },
    board: () => ({ p: [p[0], p[1] + 0.6, p[2]], f: [Math.sin(yaw), 0, Math.cos(yaw)], n: [Math.cos(yaw), 0, -Math.sin(yaw)] }),
    gone() {
      told.gone++;
    },
  };
  const guest: Guest = {
    offers: () => [{
      id: "trolley", key: "borrow", name: "the tea trolley", at: p, reach: 1.6, wide: Math.PI,
      use() {
        if (!ways.roam.sit(seat)) return;
        told.rides++;
        ways.hint("trolley");
        ways.write("maja", "My tea trolley has gone past. There was tea on it.");
      },
    }],
    step() {},
  };
  return { guest, told, p };
}

describe("something with wheels", () => {
  it("carries him and his board, is no way to run a route, and is left where he gets off", () => {
    const g = play({ life: { money: 0, done: ["ashore"] } });
    const { s } = g;
    let cart: ReturnType<typeof trolley> | null = null;
    s.invite((ways) => (cart = trolley([20, toy.ground(20, -44), -44], ways)).guest);
    // And somebody who wants something, who is there as well.
    const heard = new Set<string>();
    s.invite((ways) => ({
      talk: (spot, who) => (spot === "goran" && who === "Glass-Göran" ? "Four cones to the bath house. They melt." : null),
      step(_, out) {
        for (const e of out) {
          heard.add(e.k);
          if (e.k === "mode" && e.mode === "surf") ways.purse.earn(60, "her wax", out);
        }
      },
    }));
    s.somebody = () => true;
    const { told, p } = cart!;
    g.ashore();
    g.walk(19.4, -43, 0.4);
    g.wait(0.5);
    expect(s.board().at).toBe("arm");
    expect(s.hud().prompt).toEqual({ key: "borrow", name: "the tea trolley" });
    // He gets on, and his finger stays on the key for a while, and comes down again at once.
    let leap = 0;
    const step = (keys: Partial<Steps> = {}): void => {
      const was = g.pos();
      g.step({}, keys);
      leap = Math.max(leap, Math.hypot(g.pos()[0] - was[0], g.pos()[1] - was[1], g.pos()[2] - was[2]));
    };
    for (let i = 0; i < 12; i++) step({ act: true });
    step();
    step({ act: true });
    for (let i = 0; i < 36; i++) step();
    expect([told.rides, told.presses]).toEqual([1, 0]);
    // Into the seat and not on to it by magic.
    expect(leap).toBeLessThan(0.09);
    expect(leap).toBeGreaterThan(0.01);
    expect(s.hud()).toMatchObject({ mode: "foot", prompt: { key: "off", name: "seat", quiet: true } });
    expect(s.man().pose.crouch).toBe(0.25);
    const lost = g.all("route").length;
    let far = 0;
    let gap = 0;
    // Along the promenade, past the post of the route: his board comes along, and no clock starts.
    for (let i = 0; i < 60 * 3; i++) {
      const was = [...g.pos()];
      g.step({}, { y: 1 });
      const q = g.pos();
      far += Math.hypot(q[0] - was[0], q[2] - was[2]);
      const b = s.board();
      expect(b.at).toBe("rack");
      gap = Math.max(gap, Math.hypot(b.pos[0] - q[0], b.pos[2] - q[2]));
    }
    expect(far).toBeGreaterThan(20);
    expect(gap).toBeLessThan(0.05);
    expect(g.all("route").length).toBe(lost);
    expect(s.hud()).toMatchObject({ route: null, prompt: { key: "off", quiet: true }, hint: "trolley" });
    expect(g.all("coin").length).toBeGreaterThan(1);
    // The board key does nothing up there.
    g.press("board", 0.3);
    expect(s.board().at).toBe("rack");
    const had = s.life.money;
    leap = 0;
    step({ act: true });
    for (let i = 0; i < 36; i++) step();
    expect(leap).toBeLessThan(0.09);
    expect([told.presses, s.life.money]).toEqual([1, had + 20]);
    expect(Math.hypot(g.pos()[0] - p[0], g.pos()[2] - p[2])).toBeCloseTo(0.8, 1);
    // It hangs there until he takes it.
    expect(s.board().at).toBe("rack");
    g.press("board", 1);
    expect(s.board().at).toBe("arm");
    expect(g.all("board").filter((e) => e.did === "pick").length).toBe(1);
    adds(g, 0);
    // Carried to a wave from there: it is told so, and he is on his board.
    g.wait(0.3);
    g.walk(p[0] - 1, p[2], 0.4);
    g.wait(0.4);
    g.press("act", 1);
    expect(told.rides).toBe(2);
    s.goTo("plask");
    g.wait(2);
    expect(told.gone).toBe(1);
    expect([s.mode, s.board().at]).toEqual(["surf", "feet"]);
    expect(g.all("money").filter((e) => e.for === "her wax").length).toBe(1);
    expect([...heard]).toEqual(expect.arrayContaining(["mode", "board", "money", "coin"]));
    adds(g, 0);
    // Whoever wants something says so, and nobody else does.
    s.goTo("home");
    g.wait(2);
    g.walk(0, -43.5);
    g.walk(0, -46.9, 0.4);
    g.wait(0.5);
    g.press("act", 0.5);
    expect(g.all("say").at(-1)).toMatchObject({ who: "Glass-Göran", text: "Four cones to the bath house. They melt." });
    expect(s.feed.some((q) => q.text.startsWith("My tea trolley"))).toBe(true);
  });

  it("throws him: head over heels, up again, and it costs him nothing but the look of it", () => {
    const g = play({ life: { money: 40, earned: 40, done: ["ashore"] } });
    const { s } = g;
    let cart: ReturnType<typeof trolley> | null = null;
    s.invite((ways) => (cart = trolley([20, toy.ground(20, -44), -44], ways)).guest);
    const { p } = cart!;
    g.ashore();
    g.walk(19.4, -43, 0.4);
    g.wait(0.5);
    g.press("act", 1);
    for (let i = 0; i < 60; i++) g.step({}, { y: 1 });
    const from = [...p];
    g.step({}, { y: 1, jump: true });
    const cuts = s.cuts;
    let up = 0;
    for (let i = 1; i <= 60 * 5 && !up; i++) {
      g.step({}, {});
      expect(s.hud().veil).toBe(0);
      if (g.all("tumble").length && s.man().pose.move === "ground") up = i / 60;
    }
    expect(g.all("tumble").map((e) => e.hard)).toEqual([14]);
    expect(up).toBeGreaterThan(1);
    expect(up).toBeLessThan(4);
    // Further on than the trolley, on his feet, where he fell and not on a beach.
    expect(Math.hypot(g.pos()[0] - from[0], g.pos()[2] - from[2])).toBeGreaterThan(2);
    expect([s.mode, s.cuts, s.board().at]).toEqual(["foot", cuts, "rack"]);
    adds(g, 40);
  });
});

// ---------------------------------------------------------------- money, and being talked about

const ride = (part: Partial<RideResult> = {}): RideResult => ({
  break: "langdans", score: 5.21, seconds: 30, height: 4.8, topSpeed: 15.2, barrel: 1.4, metres: 320, tricks: [], made: true, best: [], ...part,
});

describe("what things pay", () => {
  it("better rides pay more, and more than in proportion; bigger waves too", () => {
    let last = 0;
    for (let s = 1; s <= 10; s += 0.5) {
      const now = ridePay(s, 5);
      expect(now).toBeGreaterThan(last);
      last = now;
    }
    expect(ridePay(8, 5) / 8).toBeGreaterThan(ridePay(4, 5) / 4);
    expect(ridePay(6, 12)).toBeGreaterThan(ridePay(6, 5));
    expect(ridePay(0.8, 5)).toBe(0);
    expect(ridePay(NaN, 5)).toBe(0);
  });

  it("three tries to a gold are worth as much as one", () => {
    const steps = [routePay("bronze", null), routePay("silver", "bronze"), routePay("gold", "silver")];
    expect(steps.reduce((n, s) => n + s.sum, 0)).toBe(PAY.first.gold);
    expect(routePay("silver", "gold")).toEqual({ sum: PAY.after.silver, first: false });
    expect(routePay(null, "gold")).toEqual({ sum: PAY.slow, first: false });
  });

  it("a time that reads as the medal's own time has the medal", () => {
    for (const [id, m] of Object.entries(MEDALS)) {
      const route: Route = { ...toy.land.routes[0], id };
      for (const medal of ["gold", "silver", "bronze"] as const) {
        const { [medal]: goal } = m!;
        for (let h = 0; h < 10; h++) {
          // Hundredths, as sim/life/runs.ts writes them down. The clock and the card leave them out.
          const seconds = Math.round((goal + h / 100) * 100) / 100;
          expect(clockText(seconds)).toBe(clockText(goal));
          expect(medalFor(route, seconds), `${id} in ${seconds}`).toBe(medal);
        }
        const late = Math.round((goal + 0.1) * 100) / 100;
        expect(medalFor(route, late), `${id} in ${late}`).not.toBe(medal);
      }
    }
  });

  it("the same small thing again pays less, until the next morning", () => {
    const purse = createPurse(createStore(null));
    const shares = Array.from({ length: 12 }, () => purse.again("dive", "7,-3"));
    for (let i = 1; i < shares.length; i++) expect(shares[i]).toBeLessThanOrEqual(shares[i - 1]);
    expect(shares.at(-1)).toBe(AGAIN.dive.at(-1));
    // Somewhere else it is news.
    expect(purse.again("dive", "8,-3")).toBe(1);
    purse.morning();
    expect(purse.again("dive", "7,-3")).toBe(1);
  });

  it("stoke rises in steps, multiplies, and is slowly forgotten: a level in about four minutes", () => {
    const purse = createPurse(createStore(null));
    const out: RideEvent[] = [];
    purse.stir(2.3, 0, out);
    expect(purse.level).toBe(2);
    expect(purse.earn(100, "x", out)).toBe(100 * STOKE.times[2]);
    purse.stir(4, 0, out);
    expect([purse.level, purse.party]).toEqual([5, true]);
    let seconds = 0;
    const levels = [purse.level];
    while (purse.level > 0 && seconds < 4000) {
      purse.step(1, out);
      seconds++;
      if (purse.level !== levels.at(-1)) levels.push(purse.level);
    }
    expect(levels).toEqual([5, 4, 3, 2, 1, 0]);
    expect(seconds / 5).toBeGreaterThan(200);
    expect(seconds / 5).toBeLessThan(320);
    // One party, from five until three.
    expect(out.filter((e) => e.k === "party")).toEqual([{ k: "party", on: true }, { k: "party", on: false }]);
    const ups = out.flatMap((e) => (e.k === "stoke" ? [`${e.up ? "+" : "-"}${e.level}`] : []));
    expect(ups).toEqual(["+2", "+5", "-4", "-3", "-2", "-1", "-0"]);
  });

  it("where people see it, it is worth more", () => {
    const [alone, seen] = [createPurse(createStore(null)), createPurse(createStore(null))];
    alone.stir(1, 0, []);
    seen.stir(1, 20, []);
    expect(seen.stoke).toBeCloseTo(alone.stoke * 2, 5);
  });

  it("a ride pays when it is over, times what they say about him, and says which it was", () => {
    const g = play({ at: "langdans", land: toy });
    const paid = () => g.all("money").find((e) => /^(Långdans|Open sea) /.test(e.for));
    for (let i = 0; i < 90 * 60 && !paid(); i++) g.step({ steer: Math.sin(i / 40) * 0.6, lean: 0.4 });
    const over = g.all("ride-over").find((e) => e.ride.score >= PAY.rideFrom)!;
    expect(paid()!.for).toContain(over.ride.score.toFixed(1));
    adds(g, 0);
  });
});

// ---------------------------------------------------------------- the prompt

describe("the word for the action key", () => {
  const offer = (id: string, x: number, z: number, part: Partial<Offer> = {}): Offer => ({ id, key: "talk", name: id, at: [x, 0.9, z], reach: 1.5, wide: 1, use: () => {}, ...part });

  it("does not flicker between two things that are as near, nor at the edge of its reach", () => {
    const here = createHere();
    const two = [offer("a", -0.5, 1), offer("b", 0.5, 1)];
    const seen: (string | null)[] = [];
    for (let i = 0; i < 300; i++) {
      // He shifts his weight, and his nose goes to and fro.
      here.step(two, [Math.sin(i * 1.7) * 0.06, 0, Math.cos(i * 2.3) * 0.06], [0, 0, 0], Math.sin(i * 0.9) * 0.25, 1 / 30);
      const now = here.now?.id ?? null;
      if (seen.at(-1) !== now) seen.push(now);
    }
    expect(seen.length).toBeLessThanOrEqual(2);
    here.clear();
    const one = [offer("a", 0, 1.5)];
    seen.length = 0;
    for (let i = 0; i < 300; i++) {
      here.step(one, [0, 0, Math.sin(i * 1.3) * 0.12], [0, 0, 0], 0, 1 / 30);
      const now = here.now?.id ?? null;
      if (seen.at(-1) !== now) seen.push(now);
    }
    expect(seen.length).toBeLessThanOrEqual(2);
  });

  it("never blinks at somebody who runs past the edge of things", () => {
    for (let side = 0; side < 1.6; side += 0.05) for (const speed of [1.7, 3.7, 7.3]) {
      const here = createHere();
      const list = [offer("view", side, 0, { reach: 1.4, wide: Math.PI }), offer("bell", side + 0.7, 1.1), offer("door", side, 2.3, { wide: 0.9 })];
      let word: string | null = null;
      let from = -9;
      for (let t = 0; t < 12 / speed; t += 1 / 30) {
        here.step(list, [0, 0, t * speed - 5], [0, 0, speed], 0, 1 / 30);
        const now = here.now?.id ?? null;
        if (now === word) continue;
        if (word !== null) expect(t - from, `${word} at ${speed} m/s, ${side.toFixed(2)} m beside him`).toBeGreaterThan(0.33);
        word = now;
        from = t;
      }
      // And it is gone again when he is.
      expect(word).toBeNull();
    }
  });

  it("is about the one he faces, one at a time, and goes when he turns away", () => {
    const here = createHere();
    const list = [offer("before", 0, 1.2), offer("behind", 0, -0.8)];
    for (let i = 0; i < 10; i++) here.step(list, [0, 0, 0], [0, 0, 0], 0, 1 / 30);
    expect(here.now?.id).toBe("before");
    for (let i = 0; i < 10; i++) here.step(list, [0, 0, 0], [0, 0, 0], Math.PI, 1 / 30);
    expect(here.now?.id).toBe("behind");
    for (let i = 0; i < 10; i++) here.step(list, [0, 0, 0], [0, 0, 0], Math.PI / 2, 1 / 30);
    expect(here.now).toBeNull();
    // At a run: only what he runs to.
    for (let i = 0; i < 10; i++) here.step([offer("side", 1.2, 0.4)], [0, 0, 0], [0, 0, 6], 0.6, 1 / 30);
    expect(here.now).toBeNull();
    for (let i = 0; i < 10; i++) here.step([offer("ahead", 0, 1.4)], [0, 0, 0], [0, 0, 6], 0, 1 / 30);
    expect(here.now?.id).toBe("ahead");
  });
});

// ---------------------------------------------------------------- the way of a run

describe("the way of a run", () => {
  it("is as he went, to a few centimetres, and small", () => {
    const track: Track = Array.from({ length: 600 }, (_, i) => ({
      p: [Math.sin(i / 30) * 40 + i * 0.3, 3 + Math.abs(Math.sin(i / 9)) * 2, Math.cos(i / 25) * 30],
      yaw: Math.sin(i / 20) * 7,
      move: i % 50 < 10 ? "air" : i % 70 < 12 ? "wallrun" : "ground",
      speed: 5,
    }));
    const text = packTrack(track);
    // A minute of it.
    expect(text.length).toBeLessThan(5200);
    const back = unpackTrack(text)!;
    expect(back.length).toBe(track.length);
    back.forEach((q, i) => {
      for (let k = 0; k < 3; k++) expect(Math.abs(q.p[k] - track[i].p[k])).toBeLessThan(0.03);
      expect(Math.abs(wrap(q.yaw - track[i].yaw))).toBeLessThan(0.06);
      expect(q.move).toBe(track[i].move);
    });
    const ghost = createGhost(back);
    const g = ghost(12.34)!;
    expect(Math.hypot(g.p[0] - (Math.sin(123.4 / 30) * 40 + 123.4 * 0.3), g.p[2] - Math.cos(123.4 / 25) * 30)).toBeLessThan(0.2);
    expect(ghost(60)).toBeNull();
    for (const bad of [null, "", "2AB", "1", "1!!", text.slice(0, 40).replace(/.$/, "é")]) expect(unpackTrack(bad)).toBeNull();
  });
});

// ---------------------------------------------------------------- the words

const FACTS: Facts = {
  board: "Tvillingarna", money: "19,990", hour: 14, rides: 40, level: 5, kronor: 19990, landed: true, watched: true, shod: true, has: () => true, did: () => false,
  wave: "Långdans", score: "10.0", less: "9.6", seconds: "104", inside: "11.4", height: "14.2", kmh: "88", route: "Trädtopparna", time: "2 min 48.8 s", dive: "9.8", high: "42", count: "14",
  price: "19,000", thing: "Jeans, avklippta", found: "23", left: "14", minutes: "three minutes", where: FLOATS.map((f) => f.where).sort((a, b) => b.length - a.length)[0],
};

describe("what the island says", () => {
  const texts = LINES.flatMap((l) => [l.text, ...(l.then ? [l.then[1]] : [])]);

  it("is short, dry, and never the same", () => {
    expect(texts.length).toBeGreaterThanOrEqual(160);
    for (const text of texts) {
      const whole = fill(text, FACTS);
      expect(whole, text).not.toBeNull();
      expect(whole!.length, whole!).toBeLessThanOrEqual(110);
      expect(text, text).not.toMatch(/!|—|–|  |\bcrime\b|\bpolice\b/);
    }
    for (const text of [...SHORT, ...SOLD, SOLD_LAST, ...AWAY.short, ...AWAY.sold, AWAY.last, ...KNOCKS, ...Object.values(CHATS).flat(), ...Object.values(TOPICS).flat()]) expect(text).not.toMatch(/!|—|–|  /);
    // An answer may be short enough to come back; a post may not.
    const own = LINES.map((l) => `${l.who} ${l.text} ${l.then?.[1] ?? ""}`);
    expect(new Set(own).size).toBe(own.length);
  });

  it("everybody has something to say, and there is something to say about everything", () => {
    const writes = new Set(LINES.flatMap((l) => [l.who, ...(l.then ? [l.then[0]] : [])]));
    expect([...writes].sort()).toEqual(Object.keys(CAST).sort());
    for (const cue of Object.keys(CUES) as Cue[]) expect(LINES.filter((l) => l.on === cue).length, cue).toBeGreaterThan(0);
    for (const s of SHORT) expect(s).toContain("%");
    for (const s of [...SOLD, SOLD_LAST]) expect(s).toContain("%");
    // What stands on the note stands there by day as well, when she has only gone out for a moment: it says nothing about the hour.
    for (const s of [...AWAY.short, ...AWAY.sold, AWAY.last]) {
      expect(s).toMatch(/^Back soon\. .*%/);
      expect(s).not.toMatch(/night|sleep|bed|tomorrow|morning/i);
      expect(s.length).toBeLessThan(80);
    }
  });

  it("calls whoever has his place somewhere by his name there as well", () => {
    const at = (id: string, k: Spot["k"], x: number, note?: string): Spot => ({ id, k, p: [x, 0, 0], yaw: 0, note });
    const all = [at("tree_square_talk", "talk", 0, "forest"), at("prata-glass", "talk", 9, "Glass-Göran"), at("glass-disk", "sell", 10), at("tg-prat-1", "talk", 40), at("kg-stand", "sell", 60, "fruit")];
    expect(all.map((s) => whose(s, all))).toEqual(["Björn", "Glass-Göran", "Glass-Göran", "", ""]);
    // Everybody the people's own table knows by name has something to say.
    for (const n of NAMED) expect(CHATS[n.who], n.who).toBeDefined();
  });

  it("knows who somebody is by what is written where he stands, and does not take a price list for a name", () => {
    expect([personOf("Glass-Göran"), personOf("Barbro, Brädgården"), personOf("fish, by weight, by mood"), personOf(undefined), personOf("")]).toEqual(["Glass-Göran", "Barbro", null, null, null]);
  });

  it("asks for nothing that is not known: every pair of braces is a fact", () => {
    const known = new Set(Object.keys(FACTS));
    for (const text of texts) for (const [, k, of] of text.matchAll(/\{(\w+)(?::(\w+))?\}/g)) expect(of ? BOARDS.some((b) => b.id === of) : known.has(k), `${k} in ${text}`).toBe(true);
  });

  it("talks of nothing that is not there: on an island without routes and shops nobody mentions one", () => {
    const bare: Facts = { ...FACTS, landed: false, watched: false, has: () => false };
    const names = /Klockgatan|Genvägen|aqueduct|Byn|Storgatan|Brädgården|wreck|mast|pool|Guldfisken|Bordet is|Sillen likes|hammock|roof/i;
    for (const l of LINES) {
      if (!["tip", "life", "sea", "set", "dawn", "morning", "noon", "afternoon", "golden", "sunset", "night"].includes(l.on)) continue;
      if (l.if && !l.if(bare)) continue;
      // The roof of a wave is a roof wherever one is.
      if (/hollow one/.test(l.text)) continue;
      expect(l.text).not.toMatch(names);
    }
  });

  it("nothing twice in an hour, never two at once, and quiet in between", () => {
    const posts: { t: number; text: string }[] = [];
    let hour = 6;
    const g = createGossip(() => ({ ...FACTS, hour: hour % 24, has: () => true }), () => ({ break: "mormor", seconds: 80, height: 11 }), 5);
    let last = g.feed;
    for (const p of last) posts.push({ t: 0, text: p.text });
    let shown = 0;
    for (let t = 0; t < 7200; t += 0.25) {
      hour += (0.25 / 1320) * 24;
      if (t % 45 === 0) g.hear({ k: "ride-over", ride: ride({ score: 1 + ((t * 7) % 83) / 10, made: t % 90 === 0, barrel: (t % 7) * 0.6 }) });
      if (t % 170 === 0) g.hear({ k: "route", id: "taken", did: "end", seconds: 60, medal: "gold", best: true, gate: 9 });
      if (t % 210 === 0) g.hear({ k: "plunge", height: 12, score: (t / 210) % 10, flips: 1 });
      g.step(0.25);
      if (g.feed !== last) {
        const fresh = g.feed.slice(0, g.feed.findIndex((p) => p.id === last[0]?.id));
        expect(fresh.length).toBe(1);
        posts.push({ t, text: fresh[0].text });
        last = g.feed;
        shown++;
      }
      expect(g.feed.length).toBeLessThanOrEqual(30);
    }
    const seen = new Map<string, number>();
    for (const p of posts) {
      const before = seen.get(p.text);
      if (before !== undefined) expect(p.t - before, p.text).toBeGreaterThanOrEqual(3595);
      seen.set(p.text, p.t);
    }
    // Two or three a minute when a lot happens, not ten.
    expect(shown / 120).toBeGreaterThan(0.6);
    expect(shown / 120).toBeLessThan(3.2);
    expect(g.feed.every((p, i) => i === 0 || p.id < g.feed[i - 1].id)).toBe(true);
  });

  it("when the last board there is has been sold it is on the radio, whatever else there is to talk about", () => {
    for (let seed = 1; seed <= 40; seed++) {
      const g = createGossip(() => ({ ...FACTS, has: () => true }), () => null, seed);
      g.hear({ k: "bought", what: "guldfisken", price: boardOf("guldfisken").price });
      g.hear({ k: "stoke", level: 5, up: true });
      g.hear({ k: "party", on: true });
      for (let t = 0; t < 30; t += 0.25) g.step(0.25);
      expect(g.feed.map((p) => p.text).join("\n"), `${seed}`).toContain("Guldfisken is sold.");
    }
  });

  it("asks him to take his shoes off in the trees when he has some on, and is pleased with him when he has none", () => {
    // The boxes again, and this time they are Björn's.
    const plain = toyLand(survey.groundAt);
    const trees = createSolid({ ...plain, routes: [{ ...plain.routes[0], id: "tradtopparna", name: "Trädtopparna" }] }, survey.groundAt, groundFabric(survey));
    const written = (feet: string | null): string => {
      const all: string[] = [];
      for (let rides = 0; rides < 8; rides++) {
        const local = new Memory();
        // Who writes is a roll of the dice, and those go by what he has done.
        local.setItem("hugoslekstuga:dyning:save", JSON.stringify({ v: 1, breaks: {}, floats: [], places: [], rides, taught: [] }));
        const g = play({ local, land: trees, life: { done: ["ashore"], owns: ["shorts", "linne", "sneakers"], wears: { ...FIRST_LOOK, feet } } });
        g.ashore();
        g.lift([28, survey.groundAt(28, -44), -44]);
        for (const [x, z] of [[30, -44], [36, -44], [40, -46], [44, -49]]) g.walk(x, z);
        expect(g.all("route").at(-1)!.did).toBe("end");
        g.wait(25);
        all.push(...g.s.feed.map((q) => q.text));
      }
      return all.join("\n");
    };
    const [bare, shod] = [written(null), written("sneakers")];
    expect(shod).toContain("Shoes off next time.");
    expect(bare).not.toContain("Shoes off");
    expect(bare).toContain("Visitor in the trees.");
    expect(shod.match(/Visitor in the trees\..*/)![0]).not.toBe(bare.match(/Visitor in the trees\..*/)![0]);
  });

  it("a board that swims to him is one thing to write about, and one that is suddenly there another", () => {
    const written = (did: "come" | "here", pos?: V3): string => {
      const all: string[] = [];
      for (let seed = 1; seed <= 40; seed++) {
        const g = createGossip(() => ({ ...FACTS, has: () => true }), () => null, seed);
        const old = g.feed;
        g.hear({ k: "board", did, pos });
        for (let t = 0; t < 46; t += 0.25) g.step(0.25);
        all.push(...g.feed.filter((q) => !old.includes(q)).map((q) => q.text));
      }
      return all.join("\n");
    };
    const [water, land, near] = [written("come"), written("come", [30, 2.8, -60]), written("here", [30, 2.8, -60])];
    expect(water).toContain("a board came swimming");
    expect(water).not.toContain("One whistle");
    expect(land).toContain("One whistle");
    expect(land).not.toContain("came swimming");
    // It was there all the time: nobody writes about that.
    expect(near).not.toMatch(/came swimming|One whistle/);
  });

  it("what somebody has promised to write waits its turn, and comes whatever else there is to talk about", () => {
    for (let seed = 1; seed <= 40; seed++) {
      const g = createGossip(() => ({ ...FACTS, has: () => true }), () => null, seed);
      const kept: string[] = [];
      const posts: { t: number; text: string }[] = [];
      let top = g.feed[0].id;
      for (const text of ["One.", "Two.", "Three."]) g.write("dennis", text, () => kept.push(text));
      for (let t = 0; t < 60; t += 0.25) {
        // The dive that Dennis has a picture of is talked about by others as well, and so is all that comes after it.
        if (t % 3 === 0) {
          g.hear({ k: "plunge", height: 8, score: 1, flips: 0 });
          g.hear({ k: "stoke", level: 5, up: true });
          g.hear({ k: "party", on: t % 6 === 0 });
        }
        g.step(0.25);
        const fresh = g.feed.filter((p) => p.id > top);
        expect(fresh.length, `${seed}: at once`).toBeLessThanOrEqual(1);
        top = g.feed[0].id;
        posts.push(...fresh.map((p) => ({ t, text: p.text })));
      }
      const own = posts.filter((p) => /^(One|Two|Three)\.$/.test(p.text));
      expect(own.map((p) => p.text), `${seed}`).toEqual(["One.", "Two.", "Three."]);
      expect(kept).toEqual(["One.", "Two.", "Three."]);
      // Each of them soon, but nobody is interrupted before he has had his answer; and none on the heels of the one before.
      expect(own[0].t).toBeLessThan(25);
      expect(own[2].t).toBeLessThan(50);
      for (let i = 1; i < posts.length; i++) expect(posts[i].t - posts[i - 1].t, `${seed}: ${posts[i].text}`).toBeGreaterThanOrEqual(2.9);
      // And the others have their say again when they are done.
      expect(posts.at(-1)!.text).not.toBe("Three.");
    }
  });

  it("what nobody waits for gives way to what came after it: five jumps on a moped are not five posts", () => {
    const g = createGossip(() => ({ ...FACTS, has: () => true }), () => null, 3);
    for (let i = 1; i <= 5; i++) {
      g.write("siv", `${i} metres on a moped. Lovely.`);
      g.step(0.25);
    }
    for (let t = 0; t < 40; t += 0.25) g.step(0.25);
    expect(g.feed.map((p) => p.text).filter((s) => /moped\. Lovely/.test(s))).toEqual(["5 metres on a moped. Lovely."]);
  });

  it("says times the way one says them", () => {
    expect([took(48.23), took(60), took(72.4), took(180)]).toEqual(["48.2 s", "1 min 0 s", "1 min 12 s", "3 min 0 s"]);
    // And as he has read them on the clock himself: no tenth more, and no other minute.
    expect([took(43.09), took(59.97), took(119.96)]).toEqual([43.09, 59.97, 119.96].map((t) => (t < 60 ? `${clockText(t)} s` : "1 min 59 s")));
  });
});

// ---------------------------------------------------------------- the island itself, when it is packed

describe.runIf(existsSync(LAND))("the real island", () => {
  let land: Land;
  let solid: Solid;
  beforeAll(async () => {
    land = await unpackLand(bytes(LAND));
    solid = createSolid(land, survey.groundAt, groundFabric(survey));
  });

  it("has racks at home for his boards, and others to whistle one to", () => {
    const { home, others } = homeRacks(land.spots);
    expect(home.length).toBeGreaterThanOrEqual(6);
    expect(others.length).toBeGreaterThan(3);
  });

  it("sells every board but the old one, and only what there is", () => {
    const sold = land.spots.flatMap((s) => (s.k === "board" ? [s.note] : []));
    for (const b of BOARDS) if (b.price > 0) expect(sold, b.id).toContain(b.id);
    for (const s of land.spots) if (s.k === "wear") expect(garmentOf(s.note ?? ""), s.note ?? "").not.toBeNull();
  });

  it("every route has its medals, in their order", () => {
    for (const r of land.routes) {
      const m = medalsOf(r);
      expect(m.gold, r.id).toBeLessThan(m.silver);
      expect(m.silver, r.id).toBeLessThan(m.bronze);
    }
  });

  it("his photographs hang on a wall, a finger's breadth from it and not in it, and nothing stands before them", () => {
    const hit = makeTouch();
    for (const { p, yaw } of WALLS) {
      const out: V3 = [Math.sin(yaw), 0, Math.cos(yaw)];
      for (const [a, b] of [[0, 0], [-0.44, -0.29], [0.44, -0.29], [-0.44, 0.29], [0.44, 0.29]]) {
        const eye: V3 = [p[0] + Math.cos(yaw) * a + out[0] * 0.5, p[1] + b, p[2] - Math.sin(yaw) * a + out[2] * 0.5];
        expect(solid.ray(eye, [-out[0], 0, -out[2]], 1, hit), p.join()).toBe(true);
        expect(hit.d - 0.5, p.join()).toBeGreaterThan(0.003);
        expect(hit.d - 0.5, p.join()).toBeLessThan(0.025);
        expect(solid.ray(eye, out, 0.8, hit), p.join()).toBe(false);
      }
    }
  });

  it("in the shop one sees none of the flags outside, though two of them are near, and in the street one does", () => {
    const near = (p: V3): Route[] => land.routes.filter((r) => Math.hypot(p[0] - r.start[0], p[1] - r.start[1], p[2] - r.start[2]) < 14);
    const shelves = land.spots.filter((s) => s.k === "board");
    expect(shelves.flatMap((s) => near(s.p)).length).toBeGreaterThan(0);
    for (const s of shelves) for (const r of near(s.p)) expect(sees(solid, s.p, r.start), `${s.id} ${r.id}`).toBe(false);
    const { start } = land.routes.find((r) => r.id === "trapporna")!;
    expect(sees(solid, [start[0] - 8, start[1], start[2] + 1], start)).toBe(true);
  });

  it("everything in the shop is offered to whoever stands before it, and nothing to somebody with his nose to the wall outside", () => {
    const g = play({ land: solid });
    g.s.goTo("shop");
    g.wait(3);
    const floor = makeTouch();
    /** What he is asked about who stands at x, z and looks at a place, and has been asked about nothing before. */
    const at = (x: number, z: number, to: V3): string | null => {
      for (const [a, b] of [[22.5, -75], [x, z]]) {
        g.s.put([a, solid.floor(a, 6, b, 3, floor) ? floor.p[1] : solid.ground(a, b), b], Math.atan2(to[0] - x, to[2] - z));
        g.wait(0.6);
      }
      return g.s.hud().ware?.id ?? null;
    };
    const wares = land.spots.filter((s) => s.k === "board" || s.k === "wear");
    // A step to the side where something else hangs in the way.
    for (const s of wares) {
      const [out, along] = [[Math.sin(s.yaw), Math.cos(s.yaw)], [Math.cos(s.yaw), -Math.sin(s.yaw)]];
      expect([0, 0.5, -0.5].some((a) => at(s.p[0] + out[0] + along[0] * a, s.p[2] + out[1] + along[1] * a, s.p) === s.note), s.note).toBe(true);
    }
    // Behind the boards is the street, behind those in the window the yard; the others stand about the room.
    const about = ["guldfisken", "flipflops", "sneakers", "solglasogon", "runda", "glasogon_sport"];
    for (const s of wares) if (!about.includes(s.note!)) expect(at(s.p[0] - Math.sin(s.yaw) * 0.95, s.p[2] - Math.cos(s.yaw) * 0.95, s.p), `${s.note}, from outside`).toBeNull();
  });

  describe("where somebody wants something of him", () => {
    /** They are all where they always are, as the page has them. He has done for them before what `times` says. */
    function visit(times: Partial<Record<ErrandId, number>> = {}) {
      const local = new Memory();
      createStore(local).writeErrands(JSON.stringify({ v: 1, day: 2, since: 0, times, last: {} }));
      const g = play({ land: solid, local, day: 0.4, life: { done: ["ashore"] } });
      const { s, store } = g;
      s.somebody = () => true;
      let errands: Errands | null = null;
      s.invite((ways) => (errands = createErrands({ ...ways, somebody: () => true, mouth: () => null, him: () => s.rider.p, seen: () => 0, book: { read: store.readErrands, write: store.writeErrands } })));
      s.goTo("home");
      g.wait(2);
      /** Before whoever is to be spoken to at this spot. */
      const before = (id: string): void => {
        const { p, yaw } = land.spots.find((q) => q.id === id)!;
        s.put([p[0] + Math.sin(yaw) * 1.5, p[1] + 0.05, p[2] + Math.cos(yaw) * 1.5], yaw + Math.PI);
        g.wait(2.5);
      };
      const said = (): string[] => g.all("say").map((e) => e.text);
      return { ...g, before, said, errands: errands! as Errands };
    }
    /** What has to have been done before they think of him. */
    const earlier = (e: Carry): Partial<Record<ErrandId, number>> => Object.fromEntries((["wax", "cones", "buns", "parcel"] as const).filter((id) => id !== e.id).slice(0, e.after).map((id) => [id, 1]));

    it("the thanks stand, also when he has pressed twice: whoever has got what he brought is heard out", () => {
      for (const e of CARRIES)
        for (const between of [0.1, 0.25, 0.6]) {
          const g = visit(earlier(e));
          const name = `${e.id}, ${between}`;
          g.before(e.from);
          g.press("act", 1.2);
          expect(g.errands.bag, name).not.toBeNull();
          g.wait(14);
          g.before(e.to);
          expect(g.s.hud().prompt, name).toEqual({ key: "do", name: e.give });
          const had = g.said().length;
          const { money } = g.s.life;
          g.press("act", between);
          g.press("act", 0.9 - between);
          const thanks = g.said().slice(had);
          expect(thanks.length, `${name}: ${thanks.join(" / ")}`).toBe(1);
          expect(e.thanks.map(([, text]) => text.replace(/\{left\}|\{count\}/g, ""))[0].slice(0, 5), name).toBe(thanks[0].slice(0, 5));
          expect(g.s.life.money, name).toBeGreaterThan(money);
          // And who wants to hear what else they have to say asks for it.
          const paid = g.s.life.money;
          g.wait(0.3);
          g.press("act", 0.2);
          expect(g.said().length, name).toBe(had + 2);
          expect(g.s.life.money, name).toBe(paid);
        }
    });

    it("he lies down in his hammock with the cones on his back, and gets up with four sticks", () => {
      const g = visit({ wax: 1 });
      g.before("prata-glass");
      g.press("act", 1.2);
      expect(g.errands.bag).toEqual({ thing: "cones", left: 4 });
      const { bed } = homeRacks(land.spots);
      g.s.put([bed!.p[0] + 1.2, bed!.p[1] + 0.05, bed!.p[2]], -Math.PI / 2);
      g.wait(1);
      expect(g.s.hud().prompt?.key).toBe("sleep");
      const had = g.said().length;
      g.press("act", 0);
      for (let i = 0; i < 240; i++) {
        g.step();
        // As the page does it.
        if (g.s.slept !== null) g.s.day = g.s.slept;
      }
      expect(g.errands.bag).toEqual({ thing: "cones", left: 0 });
      expect(g.errands.line).toMatchObject({ more: "four sticks", hurry: null });
      expect(g.said().slice(had)).toEqual([CARRIES.find((e) => e.id === "cones")!.lost!.slept]);
    });

    it("whoever only hammers the key still has what he carries, in whatever time he does it", () => {
      for (const every of [0.2, 0.5, 0.8, 0.9, 1, 1.1]) {
        const g = visit({ wax: 1 });
        g.before("prata-glass");
        for (let t = 0; t < 14; t += every) g.press("act", every);
        expect(g.errands.bag, `${every}`).toMatchObject({ thing: "cones" });
      }
    });

    it("nothing is for sale while she speaks: the next press is her next sentence, and the price hangs there again when she is done or he has gone a step", () => {
      for (const then of ["asks again", "waits", "goes a step"] as const) {
        const g = visit();
        // At the counter, with the sunglasses right before him.
        g.s.put([16.6, 4.76, -87.3], Math.PI);
        g.wait(1.5);
        expect(g.s.hud().prompt).toEqual({ key: "talk", name: "Barbro" });
        g.press("act", 0);
        const at = g.told.length;
        const wax = CARRIES[0];
        expect(g.said()).toEqual([wax.ask[0]]);
        const sale = (seconds: number): number => {
          for (let i = 0; i < seconds * 60; i++) {
            g.step();
            if (g.s.hud().ware || g.s.hud().prompt?.key !== "talk") return i / 60;
          }
          return seconds;
        };
        if (then === "asks again") {
          expect(sale(1.1)).toBe(1.1);
          g.press("act", 0);
          // Not what the glasses cost, but where Gun is.
          expect(g.said()).toEqual([wax.ask[0], wax.where]);
          expect(sale(2)).toBe(2);
        } else if (then === "waits") {
          // Both of her sentences, and then the glasses are there, without his having moved.
          const long = sale(30);
          const both = g.told.slice(0).filter(({ e }) => e.k === "say").reduce((sum, { e }) => sum + (e.k === "say" ? e.seconds : 0), 0);
          expect(g.said()).toEqual([wax.ask[0], wax.where]);
          expect(long).toBeGreaterThan(both - 0.1);
          expect(long).toBeLessThan(both + 1.5);
          expect(g.s.hud()).toMatchObject({ prompt: { key: "buy" }, ware: { id: "glasogon_sport" } });
        } else {
          // Along the counter, to the next pair.
          g.wait(0.3);
          g.walk(15.9, -87.7, 0.2);
          g.wait(0.4);
          expect(g.said()).toEqual([wax.ask[0]]);
          expect(g.s.hud()).toMatchObject({ prompt: { key: "buy" }, ware: { kind: "wear" } });
        }
        expect(g.told.slice(at).filter(({ e }) => e.k === "bought")).toEqual([]);
      }
    });
  });

  it("every route can be had once more from where its flag is: he stands there, sees the way before him, and has only to go", () => {
    for (const r of land.routes) {
      if (r.wheels) continue;
      const g = play({ land: solid });
      g.s.goTo("home");
      g.wait(2);
      const [x, y, z, yaw] = r.start;
      g.s.put([x, y + 0.05, z], yaw);
      g.wait(0.2);
      expect(g.all("route").at(-1), r.id).toMatchObject({ id: r.id, did: "start" });
      g.s.back();
      g.wait(1.2);
      const at = g.pos();
      expect(g.all("route").at(-1), r.id).toMatchObject({ id: r.id, did: "again" });
      expect(Math.hypot(at[0] - x, at[2] - z), r.id).toBeLessThan(3.3);
      expect(Math.abs(at[1] - y), r.id).toBeLessThan(1);
      // On something, and with room round him: nothing pushes him, and the clock waits.
      g.wait(3);
      const now = g.pos();
      expect(Math.hypot(now[0] - at[0], now[1] - at[1], now[2] - at[2]), r.id).toBeLessThan(0.02);
      expect(g.s.man().pose.move, r.id).toBe("ground");
      expect(g.all("route").at(-1)!.did, r.id).toBe("again");
      expect(Math.abs(wrap(g.s.man().yaw - yaw)), r.id).toBeLessThan(1);
      // He has come for the clock: no view asks him for a picture first.
      expect(g.s.hud().prompt?.key, r.id).not.toBe("photo");
      // Straight on, as he looks.
      const view = g.s.man().yaw;
      for (let i = 0; i < 60 && g.all("route").at(-1)!.did === "again"; i++) g.step({}, { y: 1, run: true }, view);
      expect(g.all("route").at(-1), r.id).toMatchObject({ id: r.id, did: "start" });
    }
  });

  it("by every flag he is set down on free ground as high as the flag's own: in no step and no stone, under none, on no edge, and one sees him from behind", () => {
    const hit = makeTouch();
    for (const r of land.routes) {
      const { p, yaw } = postOf(solid, r);
      const [x, y, z] = p;
      // What one sees from above at that place is what he stands on, and so it is a hand's breadth from his heels and his toes.
      expect(solid.floor(x, y + 1, z, 1.3, hit), r.id).toBe(true);
      expect(Math.abs(hit.p[1] - y), `${r.id}: the floor over his feet`).toBeLessThan(0.08);
      for (let i = 0; i < 8; i++) {
        const a = (i / 8) * Math.PI * 2;
        expect(solid.floor(x + Math.sin(a) * 0.2, y + 0.5, z + Math.cos(a) * 0.2, 0.9, hit), `${r.id}: on an edge`).toBe(true);
      }
      expect(solid.floor(r.start[0], r.start[1] + 1, r.start[2], 1.6, hit), r.id).toBe(true);
      expect(Math.abs(hit.p[1] - y), `${r.id}: as high as the flag`).toBeLessThan(0.3);
      // All round him there is air: for his feet (the ground may rise beside them), and for the rest of him.
      for (const [h, wide] of [[0.15, 0.12], [0.3, 0.25], [0.45, 0.25], [0.9, 0.25], [1.5, 0.25]]) {
        for (let i = 0; i < 16; i++) {
          const a = (i / 16) * Math.PI * 2;
          expect(solid.ray([x, y + h, z], [Math.sin(a), 0, Math.cos(a)], wide, hit), `${r.id}: ${h} m up, in something`).toBe(false);
        }
      }
      // And whoever looks over his shoulder has him before him down to his hips, on a wide page and on an upright one.
      for (const aspect of [16 / 9, 390 / 844]) {
        const rig = createRig();
        rig.cut();
        for (let i = 0; i < 150; i++) rig.update({ rider: makeRider(), p, sea, time: 60, dt: 1 / 60, aspect, calm: false, rumble: 0, mode: "foot", man: { pos: p, vel: [0, 0, 0], yaw, pose: makeWalkPose() }, solid });
        for (const h of [0.95, 1.35, 1.65]) {
          const to: V3 = [rig.pos[0] - x, rig.pos[1] - y - h, rig.pos[2] - z];
          const l = Math.hypot(...to);
          expect(solid.ray([x, y + h, z], [to[0] / l, to[1] / l, to[2] / l], l - 0.05, hit, true), `${r.id}: hidden ${h} m up at ${aspect.toFixed(2)}`).toBe(false);
        }
      }
    }
  });

  describe("a whistle", () => {
    const hit = makeTouch();
    const BEACH: V3 = [-20, 1.1, -42];
    /** He is at a place, and his board stands or lies somewhere else. */
    function somewhere(p: V3, yaw: number, left: V3): Play {
      const g = play({ land: solid });
      let roam: Roam | null = null;
      g.s.invite((ways) => ((roam = ways.roam), { step() {} }));
      g.s.goTo("home");
      g.wait(2);
      g.s.put(p, yaw);
      roam!.plank.set(left === BEACH ? standing("gamla", ...left, 0, PLANK.dug) : { p: left, f: [0, 0, 1], n: [0, 1, 0] }, "ground");
      g.wait(0.4);
      return g;
    }
    /** Where it has turned up is a place for a board: it is dry, no wall goes through it, and all of it lies on something. `took`: the last places he is offered are no better than those he would take himself. */
    function fits(b: LooseBoard, where: string, took = 0): void {
      const [x, y, z] = b.pos;
      expect(y, `${where}: dry`).toBeGreaterThan(0.35);
      const stands = b.forward[1] > 0.5;
      // On its fins and its belly its nose goes down a little: this is the line that it rests on.
      const [up, dips] = stands ? [0, 0] : boardOf(b.id).size.lies;
      // One that leans on a wall has that at its back: before its deck there is nothing.
      const from: V3 = stands ? [x + b.up[0] * 0.14, y + b.up[1] * 0.14, z + b.up[2] * 0.14] : [x, y + (took > 3 ? 0.3 : 0.1), z];
      for (const k of stands ? [1] : [1, -1]) expect(solid.ray(from, [b.forward[0] * k, (b.forward[1] + dips) * k, b.forward[2] * k], stands ? 0.7 : 0.85, hit), `${where}: in something`).toBe(false);
      if (took > 3) return;
      for (const k of stands ? [0] : [-0.75, -0.35, 0, 0.35, 0.75]) {
        const q = [0, 1, 2].map((i) => b.pos[i] + b.forward[i] * k);
        q[1] += dips * k - up;
        const under = Math.max(solid.ground(q[0], q[2]), solid.floor(q[0], q[1] + 0.4, q[2], 1.6, hit) ? hit.p[1] : -99);
        expect(q[1] - under, `${where}: something comes up through it`).toBeGreaterThan(-0.05);
        expect(q[1] - under, `${where}: it lies on nothing`).toBeLessThan(stands ? 1.1 : 0.25);
      }
    }

    /** He could walk straight from one to the other: no step between them is higher than his knee. */
    function joined(a: V3, b: V3): boolean {
      const n = Math.ceil(Math.hypot(b[0] - a[0], b[2] - a[2]) / 0.4);
      let h = a[1];
      for (let i = 1; i <= n; i++) {
        if (!solid.floor(a[0] + ((b[0] - a[0]) * i) / n, h + 0.5, a[2] + ((b[2] - a[2]) * i) / n, 1, hit)) return false;
        h = hit.p[1];
      }
      return true;
    }

    it("brings it to him in every street: near, outside the picture, and where there is room for it", () => {
      const walks = (land.walks as readonly (readonly V3[])[]).filter((q) => q.length > 2);
      let far = 0;
      for (let i = 0; i < 14; i++) {
        const q = walks[Math.floor((i * walks.length) / 14)];
        const g = somewhere([q[0][0], q[0][1] + 0.1, q[0][2]], 0, BEACH);
        // He has come a little way along it.
        const off = (x: number, z: number): [number, number] => [x - g.pos()[0], z - g.pos()[2]];
        for (const [x, , z] of q.slice(1)) {
          for (let k = 0; k < 360 && Math.hypot(...off(x, z)) > 0.8 && Math.hypot(...off(q[0][0], q[0][2])) < 12; k++) g.step({}, { y: 1 }, Math.atan2(...off(x, z)));
        }
        // Now ahead, now to the side, now back where he came from.
        const view = g.s.man().yaw + [0, Math.PI / 2, Math.PI, -Math.PI / 3][i % 4];
        const where = `walk ${walks.indexOf(q)}, ${g.pos().map((v) => v.toFixed(1)).join(" ")}`;
        const { e, b, gap, seen, took } = whistles(g, view, {}, 12, solid);
        expect(e?.did, where).toBe("come");
        expect(seen, where).toBe(false);
        if (gap > 10.5) far++;
        else fits(b, where, took);
      }
      // Where the ground is too steep to put anything down it is in the next rack.
      expect(far).toBeLessThanOrEqual(1);
    });

    it("lies clear of what stands about in a street, also when that is low, whichever way he looks", () => {
      const { line } = land.routes.find((r) => r.id === "trapporna")!;
      for (const [i, { p: [x, y, z] }] of line.slice(1, 6).entries()) {
        const yaw = Math.atan2(line[i + 2].p[0] - x, line[i + 2].p[2] - z);
        for (const turn of [0, Math.PI / 2, Math.PI, -Math.PI / 3]) {
          const { b, gap, took } = whistles(somewhere([x, y + 0.05, z], yaw, BEACH), yaw + turn, {}, 12, solid);
          const where = `${x.toFixed(1)} ${z.toFixed(1)}, turned ${turn.toFixed(1)}`;
          expect(gap, where).toBeLessThan(10);
          if (b.at === "ground") fits(b, where, took);
        }
      }
    });

    it("does not leave it at the head of the stairs when he has come down some that are as steep as a ladder", () => {
      // From one point of a way to the next: the steepest three there are.
      const steep = (land.walks as readonly (readonly V3[])[])
        .flatMap((q) => q.slice(1).map((b, i): [V3, V3] => (q[i][1] > b[1] ? [q[i], b] : [b, q[i]])))
        .filter(([a, b]) => Math.hypot(a[0] - b[0], a[2] - b[2]) > 3)
        .sort(([a, b], [c, d]) => (c[1] - d[1]) / Math.hypot(c[0] - d[0], c[2] - d[2]) - (a[1] - b[1]) / Math.hypot(a[0] - b[0], a[2] - b[2]))
        .slice(0, 3);
      for (const [top, foot] of steep) {
        const g = somewhere([top[0], top[1] + 0.1, top[2]], Math.atan2(foot[0] - top[0], foot[2] - top[2]), BEACH);
        g.walk(foot[0], foot[2], 0.8);
        const where = `${top.map((v) => v.toFixed(1)).join(" ")} to ${g.pos().map((v) => v.toFixed(1)).join(" ")}`;
        const { b, gap } = whistles(g, g.s.man().yaw, {}, 12, solid);
        if (gap < 10.5) expect(Math.abs(b.pos[1] - g.pos()[1]), where).toBeLessThan(gap + 0.8);
      }
    });

    it("brings it home to him from the beach, and down to him from a roof", () => {
      // On his own terrace, and in the street beside the house on which it lies.
      for (const [p, left] of [[[-62.8, 2.1, -44], BEACH], [[0, 4.7, -79], [0, 8.71, -85]]] as [V3, V3][]) {
        for (const view of [0, Math.PI]) {
          const where = `${p.join(" ")}, looking ${view ? "north" : "south"}`;
          const { b, gap, seen } = whistles(somewhere(p, view, left), view, {}, 12, solid);
          expect(gap, where).toBeLessThan(10);
          expect(seen, where).toBe(false);
          expect(Math.abs(b.pos[1] - p[1]), where).toBeLessThan(1.6);
          if (b.at === "ground") fits(b, where);
        }
      }
    });

    it("on a roof it is on his own, or down beside the house, and never on another one", () => {
      // Every so often along the ways over the roofs, wherever he can stand with something high under him.
      const roofs: { at: V3; yaw: number }[] = [{ at: [0, 8.7, -85], yaw: 0 }, { at: [0, 8.7, -85], yaw: Math.PI }];
      for (const { line, wheels } of land.routes) {
        if (wheels) continue;
        line.slice(0, -1).forEach(({ p: [x, y, z] }, i) => {
          if (y < Math.max(0, solid.ground(x, z)) + 2.6 || !solid.floor(x, y + 0.4, z, 0.9, hit) || hit.n[1] < 0.8) return;
          if (roofs.some(({ at }) => Math.hypot(at[0] - x, at[2] - z) < 24)) return;
          roofs.push({ at: [x, hit.p[1] + 0.05, z], yaw: Math.atan2(line[i + 1].p[0] - x, line[i + 1].p[2] - z) });
        });
      }
      expect(roofs.length).toBeGreaterThan(15);
      let far = 0;
      for (const { at, yaw } of roofs) {
        const where = at.map((v) => v.toFixed(1)).join(" ");
        const { e, b, gap, seen, took } = whistles(somewhere(at, yaw, BEACH), yaw, {}, 12, solid);
        if (gap > 10) {
          // No room up here and none down there: then it is in the nearest rack, or nearer to him than that already.
          expect(e?.did === "here" || b.at === "rack", where).toBe(true);
          far++;
          continue;
        }
        expect(seen, where).toBe(false);
        // Up on the wreck there is the sea all round him, and it lies there.
        if (b.at === "water") continue;
        fits(b, where, took);
        // A pier is no roof, and is higher over the sea than a step is over the ground.
        const ground = solid.ground(b.pos[0], b.pos[2]);
        expect(joined(at, b.pos) || b.pos[1] < (ground < 0.2 ? 3.4 : ground + 2.7), `${where}: on another roof`).toBe(true);
      }
      expect(far).toBeLessThanOrEqual(2);
    });

    it("on the pier it lies on the pier", () => {
      const g = somewhere([-92, 2.5, -14], 0, BEACH);
      g.walk(-92, -4, 0.6);
      const { b, gap } = whistles(g, 0, {}, 12, solid);
      expect(gap).toBeLessThan(10);
      expect(b.pos[1]).toBeGreaterThan(2.3);
      fits(b, "the pier");
    });

    it("swims after him when he has gone into the sea without it, from the pier or from the beach, and he does not see where it sets out", () => {
      for (const left of [[-92, 2.52, -14] as V3, BEACH]) {
        const g = somewhere([-84, -0.6, 24], Math.PI / 2, left);
        for (let i = 0; i < 90; i++) g.step({}, { y: 1 }, Math.PI / 2);
        expect(g.s.man().pose.move).toBe("swim");
        const n = g.all("board").length;
        for (let i = 0; i < 2; i++) g.step({}, { board: true }, Math.PI / 2);
        let afloat = false;
        let took = 0;
        for (; took < 25 && g.all("board").at(-1)!.did !== "come"; took += 1 / 60) {
          if (!afloat && g.s.board().at === "water") {
            afloat = true;
            expect(shows(g, Math.PI / 2, null, solid)).toBe(false);
          }
          g.step({}, {}, Math.PI / 2);
        }
        expect(g.all("board").slice(n).map((e) => [e.did, e.pos])).toEqual([["whistle", undefined], ["come", undefined]]);
        expect(took).toBeLessThan(16);
        const b = g.s.board();
        expect(b.at).toBe("water");
        expect(Math.hypot(b.pos[0] - g.pos()[0], b.pos[2] - g.pos()[2])).toBeLessThan(2.4);
        g.press("act", 1.6);
        expect(g.s.mode).toBe("surf");
      }
    });

    it("waits beside the pier he stands on, under the open sky, and not under his feet", () => {
      for (const [x, y, z] of [[-97.4, 2.4, 7.6], [-92, 3.9, 13], [-92, 3.9, 34], [-86.7, 3.9, 45], [474, 2.5, -90]] as V3[]) {
        const where = `${x} ${z}`;
        const g = play({ land: solid });
        let roam: Roam | null = null;
        g.s.invite((ways) => ((roam = ways.roam), { step() {} }));
        g.s.goTo("home");
        g.wait(2);
        g.s.put([x, y + 0.05, z], 0);
        // He has got off it somewhere out there.
        roam!.plank.float(x + (x < 0 ? 38 : 0), z + (x < 0 ? 0 : -40), 88, 0, 0);
        g.wait(0.5);
        expect(whistles(g, 0, {}, 25, solid).e?.did, where).toBe("come");
        g.wait(2);
        const { at, pos } = g.s.board();
        expect(at, where).toBe("water");
        expect(Math.hypot(pos[0] - g.pos()[0], pos[2] - g.pos()[2]), where).toBeLessThan(13);
        expect(solid.ray([pos[0], pos[1] + 0.3, pos[2]], [0, 1, 0], 8, hit), `${where}: under the boards`).toBe(false);
      }
    });

    it("finds its way between the piles of a pier, and is not suddenly somewhere else", () => {
      for (const [x, y, z, side] of [[492.1, 2.1, -75.1, 0.3], [471.8, 2.5, -82.4, 5], [461.8, 2.1, -88.3, 5], [-92, 3.9, 34, 5]]) {
        const where = `${x} ${z}, from ${side}`;
        const g = play({ land: solid });
        let roam: Roam | null = null;
        g.s.invite((ways) => ((roam = ways.roam), { step() {} }));
        g.s.goTo("home");
        g.wait(2);
        g.s.put([x, y + 0.05, z], 0);
        // It floats out there, and he looks that way.
        roam!.plank.float(x + Math.sin(side) * 40, z + Math.cos(side) * 40, 88, 0, 0);
        g.wait(0.5);
        g.step({}, { board: true }, side);
        const was = [...g.s.board().pos];
        let took = Infinity;
        for (let i = 0; i < 20 * 60 && took === Infinity; i++) {
          g.step({}, {}, side);
          const { pos } = g.s.board();
          expect(Math.hypot(pos[0] - was[0], pos[2] - was[2]), `${where}: gone, after ${(i / 60).toFixed(1)} s`).toBeLessThan(1);
          for (let k = 0; k < 3; k++) was[k] = pos[k];
          if (g.s.events.some((e) => e.k === "board" && e.did === "come")) took = i / 60;
        }
        expect(took, where).toBeLessThan(14);
      }
    });

    it("stops beside whoever floats there, in the open and close by the pier, and stays within his reach", () => {
      for (const [x, z] of [[0, 10], [-84, 24], [-90, 30]]) {
        const g = somewhere([x, -0.6, z], 0, BEACH);
        const gap = (): number => Math.hypot(g.s.board().pos[0] - g.pos()[0], g.s.board().pos[2] - g.pos()[2]);
        g.wait(1);
        expect(whistles(g, 0, {}, 20, solid).e?.did, `${x} ${z}`).toBe("come");
        // He lies there, and then he swims on: away from it, to this side and to that, and to where it is. (Between the piles he cannot.)
        for (const away of x === -90 ? [null] : [null, 0, 1.5, -1.5, Math.PI]) {
          const where = `${x} ${z}, ${away === null ? "where it came to" : `swims, ${away.toFixed(1)}`}`;
          const { pos } = g.s.board();
          const yaw = Math.atan2(g.pos()[0] - pos[0], g.pos()[2] - pos[2]) + (away ?? 0);
          const foot = { y: away === null ? 0 : 1 };
          for (let i = 0; i < 90; i++) g.step({}, foot, yaw);
          expect(g.s.man().pose.move, where).toBe("swim");
          // It is never in his way, and no further off than he can take hold of it, whether he swims or not.
          let least = Infinity;
          let most = 0;
          for (let i = 0; i < 4 * 60; i++) {
            least = Math.min(least, gap());
            most = Math.max(most, gap());
            g.step({}, foot, yaw);
          }
          for (let i = 0; i < 3 * 60; i++) {
            least = Math.min(least, gap());
            most = Math.max(most, gap());
            g.step();
          }
          expect(most, where).toBeLessThan(PLANK.swimReach);
          expect(least, where).toBeGreaterThan(0.8);
        }
        g.press("act", 1.6);
        expect(g.s.mode).toBe("surf");
      }
    });

    it("keeps to his side when it has come, in white water too, and lets him go when he goes", () => {
      for (const [x, z] of [[-140, 30], [-94, 24], [0, 300]]) {
        const where = `${x} ${z}`;
        const g = somewhere([x, -0.6, z], 0, BEACH);
        g.wait(1);
        expect(whistles(g, 0, {}, 25, solid).e?.did, where).toBe("come");
        let within = 0;
        for (let i = 0; i < 10 * 60; i++) {
          g.step();
          const b = g.s.board().pos;
          if (Math.hypot(b[0] - g.pos()[0], b[2] - g.pos()[2]) < PLANK.swimReach) within++;
        }
        expect(within / 600, where).toBeGreaterThan(0.9);
        // He is somewhere else all at once, and in the water there as well. Nobody has asked it to come after him.
        const was = [...g.s.board().pos];
        g.s.put([x, -0.6, z < 100 ? z + 60 : z - 60], 0);
        g.wait(3);
        const b = g.s.board().pos;
        expect(Math.hypot(b[0] - g.pos()[0], b[2] - g.pos()[2]), where).toBeGreaterThan(30);
        expect(Math.hypot(b[0] - was[0], b[2] - was[2]), where).toBeLessThan(25);
      }
    });

    it("comes to meet him when he has whistled from the pier and jumps in, also on its other side", () => {
      for (const [x, y, z, yaw, out] of [[322.5, 0.9, -706, Math.PI / 2, -40], [458, 2.1, -71.6, -Math.PI / 2, -40], [-97.4, 1.5, 27, Math.PI / 2, 40]]) {
        const where = `${x} ${z}`;
        const g = play({ land: solid });
        let roam: Roam | null = null;
        g.s.invite((ways) => ((roam = ways.roam), { step() {} }));
        g.s.goTo("home");
        g.wait(2);
        g.s.put([x, y + 0.05, z], yaw);
        roam!.plank.float(x + out, z, 88, 0, 0);
        g.wait(0.5);
        expect(whistles(g, yaw, {}, 25, solid).e?.did, where).toBe("come");
        const gap = (): number => Math.hypot(g.s.board().pos[0] - g.pos()[0], g.s.board().pos[2] - g.pos()[2]);
        expect(gap(), where).toBeGreaterThan(PLANK.swimReach);
        // While he stands there it stays where it is.
        const [bx, , bz] = g.s.board().pos;
        g.wait(5);
        expect(Math.hypot(g.s.board().pos[0] - bx, g.s.board().pos[2] - bz), where).toBeLessThan(1);
        // In with a run.
        for (let i = 0; i < 240 && g.s.man().pose.move !== "swim"; i++) g.step({}, { y: 1, run: true }, yaw);
        expect(g.s.man().pose.move, where).toBe("swim");
        g.wait(4);
        expect(gap(), where).toBeLessThan(PLANK.swimReach);
        g.press("act", 1.6);
        expect(g.s.mode, where).toBe("surf");
      }
    });
  });

  it("he comes out of his door, nobody asks him anything, and the first word is how one walks", () => {
    const g = play({ land: solid });
    g.s.goTo("home");
    let first: string | null = null;
    for (let i = 0; i < 600 && !first; i++) {
      g.step();
      first = g.s.mode === "foot" ? g.s.hud().hint : null;
      expect(g.s.hud().prompt).toBeNull();
    }
    expect(first).toBe("walk");
  });

  it("somebody rides in, stands on the beach and walks up to the town", () => {
    const g = play({ land: solid });
    g.ashore();
    expect(g.s.mode).toBe("foot");
    expect(g.s.coins.length).toBeGreaterThan(20);
    g.walk(20, -60, 2, {}, () => false);
    expect(Number.isFinite(g.pos()[0] + g.pos()[1] + g.pos()[2])).toBe(true);
  });
});
