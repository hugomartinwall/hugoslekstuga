import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { AGAIN_PAYS, ALL, CAP, CARRIES, CAT, DENNIS, ERRANDS, NOON, NOTE, ORANGES, PELLE, TWINS, type Carry, type ErrandId } from "../../lib/dyning/content/errands";
import { CAST, CHATS, personOf } from "../../lib/dyning/content/feed";
import { LAPS } from "../../lib/dyning/content/pelle";
import { NAMED, wayOf } from "../../lib/dyning/content/people";
import { DAY } from "../../lib/dyning/content/tune";
import { joinLand, unpackLand, type Spot } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { createStore, type StorageLike } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import { newBook, parseBook, writeBook } from "../../lib/dyning/sim/errands/book";
import { createErrands, type Errands, type ErrandWorld } from "../../lib/dyning/sim/errands";
import { createOranges } from "../../lib/dyning/sim/errands/oranges";
import { createPelle, slowed } from "../../lib/dyning/sim/errands/pelle";
import { createPurse } from "../../lib/dyning/sim/life/purse";
import { TICK, unpackTrack } from "../../lib/dyning/sim/life/track";
import { createPeople } from "../../lib/dyning/sim/people";
import type { Frame, HudState, Mode, Move, RideEvent, V3 } from "../../lib/dyning/types";
import { createAfoot, type AfootHooks } from "../../lib/dyning/ui/afoot";
import type { Eye } from "../../lib/dyning/ui/place";

/**
 * People who want something: every one of them asked, carried, paid and
 * written about, on a flat island that has nothing on it but the places
 * where they stand. What may go wrong with it goes wrong here: he falls, he
 * swims, it melts, he forgets, and the page is loaded again in the middle.
 */

const HOUR = 1 / 24;
class Memory implements StorageLike {
  readonly map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, value);
  }
}

/** Who stands where on the flat island: the real ids, two hundred metres of it. */
const PLACES: readonly [id: string, k: Spot["k"], x: number, z: number, note?: string][] = [
  ["prata-barbro", "talk", 0, 0, "Barbro"],
  ["prata-gun", "talk", 0, 40, "Farmor Gun"],
  ["prata-glass", "talk", 30, 0, "Glass-Göran"],
  ["kallbad-5", "talk", 60, 60],
  ["prata-bageri", "talk", 60, 0, "Bagar-Lena"],
  ["tree_library_talk", "talk", -60, 0, "library"],
  ["prata-posten", "talk", 90, 0, "Posten"],
  ["fyrvaktaren", "talk", -90, 0, "Fyrvaktaren"],
  ["baren-ord", "talk", 90, 30, "the bar"],
  ["radio-prat", "talk", -90, 30, "Radio Saltvik"],
  ["byn-1", "talk", 90, 60, "Rut i Byn"],
  ["flaskpost-lucka", "talk", -90, 60],
  ["prata-kapten", "talk", 30, 30, "Kapten Blom"],
  ["prata-tvatt", "talk", -30, 0, "Tvätt-Maja"],
  ["prata-dennis", "talk", -30, 30, "Dennis (visiting)"],
  ["prata-tvillingar", "talk", 0, 80, "Siv and Sven"],
  ["torn-murare", "sit", -30, 60],
  ["klockan", "bell", -34, 60, "tower"],
];
const land = joinLand([
  {
    name: "flat", points: [-1, -3, -1, 1, -3, -1, 1, -3, 1], faces: [0, 2, 1], fabric: [0], lines: [], routes: [], walks: [], lamps: [], named: [],
    spots: PLACES.map(([id, k, x, z, note]) => ({ id, k, p: [x, 0, z] as V3, yaw: 0, ...(note ? { note } : {}) })),
  },
]);
const solid = createSolid(land, () => 0, () => "sand");
const at = (id: string): V3 => land.spots.find((s) => s.id === id)!.p;

type Opening = { local?: Memory; day?: number; who?: (spot: string) => boolean; isle?: Solid; level?: number; typing?: boolean };
/** Somebody who can be put anywhere, and who does what his hands are told at once. `typing`: whoever writes is not done with it yet. */
function visit({ local = new Memory(), day = 0.4, who = () => true, isle = solid, level = -1, typing = false }: Opening = {}) {
  const store = createStore(local);
  const purse = createPurse(store);
  const him = { mode: "foot" as Mode, move: "ground" as Move, p: [200, 0, 200] as V3, v: [0, 0, 0] as V3, yaw: 0, busy: false, seated: false, landed: true };
  const did: string[] = [];
  const wrote: { who: string; text: string }[] = [];
  const tried: { who: string; text: string }[] = [];
  const all: RideEvent[] = [];
  let queue: ((out: RideEvent[]) => void)[] = [];
  let hour = day;
  let t = 0;
  let sea = level;
  const roam = {
    get mode() { return him.mode; }, get move() { return him.move; }, get p() { return him.p; }, get v() { return him.v; }, get yaw() { return him.yaw; },
    get busy() { return him.busy; }, get seated() { return him.seated; }, get landed() { return him.landed; },
    gesture(name: string, _s: number, _at?: number, then?: (out: RideEvent[]) => void) {
      did.push(name);
      if (then) queue.push(then);
    },
  } as unknown as ErrandWorld["roam"];
  const errands: Errands = createErrands({
    solid: isle, roam, purse, water: () => sea, now: () => t, day: () => hour, between: () => 0, write: (by, text, done) => (typing ? tried : wrote).push({ who: by, text }) && !typing && done?.(), hint() {}, learn() {},
    somebody: who, mouth: (name) => (name === NOON.voice && who("torn-prat") ? [at("torn-murare")[0], 1.2, at("torn-murare")[2]] : null), him: () => him.p, seen: () => 0,
    book: { read: store.readErrands, write: store.writeErrands },
  });
  /** `events`: what happens in the first step of it. */
  function wait(seconds: number, events: readonly RideEvent[] = [], fast = false): RideEvent[] {
    const from = all.length;
    // Long waits in long steps: nothing here moves between two of them.
    const dt = fast ? 0.5 : 1 / 120;
    for (let i = 0, n = Math.max(1, Math.round(seconds / dt)); i < n; i++) {
      const out: RideEvent[] = i === 0 ? [...events] : [];
      const own = out.length;
      const now = queue;
      queue = [];
      for (const f of now) f(out);
      t += dt;
      hour = (hour + dt / 1320) % 1;
      errands.step(dt, out);
      purse.step?.(dt, out);
      all.push(...out.slice(own));
    }
    return all.slice(from);
  }
  const spotOf = (id: string): Spot => [...isle.land.spots, ...land.spots].find((s) => s.id === id)!;
  const go = (id: string, dx = 0, dz = 1.4): void => {
    const { p } = spotOf(id);
    him.p[0] = p[0] + dx;
    him.p[1] = p[1];
    him.p[2] = p[2] + dz;
  };
  /** As the island does it: his name, what he says. */
  function talk(id: string): string | null {
    go(id);
    const text = errands.talk(id, personOf(spotOf(id).note) ?? "");
    wait(0.1);
    return text;
  }
  const offers = (): string[] => errands.offers(him.p).map((o) => o.id);
  function use(id: string): RideEvent[] {
    const o = errands.offers(him.p).find((q) => q.id === id);
    if (!o) throw new Error(`nobody offers ${id}, only ${offers().join()}`);
    const from = all.length;
    o.use();
    wait(0.1);
    return all.slice(from);
  }
  const money = (from = 0): number => all.slice(from).reduce((n, e) => n + (e.k === "money" ? e.sum : 0), 0);
  const said = (from = 0): string[] => all.slice(from).flatMap((e) => (e.k === "say" ? [e.text] : []));
  return {
    errands, him, all, did, wrote, tried, wait, go, talk, use, offers, money, said, local, purse,
    get hour() { return hour; },
    set hour(v: number) { hour = v; },
    set sea(v: number) { sea = v; },
    /** The night, however it goes by. */
    sleep() {
      him.p = [200, 0, 200];
      wait(1, [], true);
      hour = 0.24;
      wait(20, [], true);
    },
    /** In a hammock: dark, and it is that hour. How much of the day it was. */
    nap(to: number): number {
      wait(2, [{ k: "use", what: "hammock", id: "hemma-hangmatta", pos: [0, 0, 0], note: null }]);
      const from = hour;
      hour = to;
      wait(1 / 120);
      return to - from;
    },
  };
}
type Visit = ReturnType<typeof visit>;
/** So many errands behind him, and the day long enough to become another. */
const known = (n: number, more: Record<string, unknown> = {}): Memory => {
  const local = new Memory();
  createStore(local).writeErrands(writeBook({ ...newBook(), day: 3, times: { twins: n }, last: { twins: 1 }, ...more }));
  return local;
};
const carry = (id: ErrandId): Carry => CARRIES.find((c) => c.id === id)!;
const nearly = (sum: number): number => Math.round(sum / 5) * 5;

// ---------------------------------------------------------------- the words

const texts = (): string[] => {
  const out: string[] = [NOTE, ABOUT_NOON(), ...NOON.ask, NOON.where, NOON.early, NOON.thanks, NOON.later[1], NOON.wish, NOON.call, NOON.forgot[1], ...TWINS.lines, TWINS.later[1]];
  for (const w of ALL) out.push(w.call, w.wish, ...w.ask, w.where);
  for (const c of CARRIES) out.push(c.line, c.give, c.leave, ...c.thanks.map((r) => r[1]), ...c.later.map((r) => r[2]), c.forgot[1], ...Object.values(c.lost ?? {}));
  for (const f of CAP.finds) out.push(f.take, f.said, f.back);
  out.push(CAP.thanks, CAP.leave, CAP.note, CAP.found[1], CAP.later[1], CAP.forgot[1]);
  out.push(CAT.lift, CAT.lifted, CAT.huff, CAT.fell, CAT.wet, CAT.left, CAT.waits, CAT.give, CAT.leave, CAT.note, CAT.found[1], ...CAT.thanks.map((r) => r[1]), CAT.later[1], CAT.forgot[1]);
  out.push(DENNIS.more, DENNIS.done);
  for (const g of GIVERS) out.push(g.no.key, g.no.said);
  for (const p of DENNIS.proofs) out.push(p.want, p.line, p.got);
  out.push(ORANGES.call, ...ORANGES.done.map((r) => r[1]));
  return out.filter((s) => s !== "");
};
const ABOUT_NOON = (): string => NOON.line;
/** Whoever sends him somewhere, and can be told that he will not. */
const GIVERS = [...CARRIES, CAP, CAT, DENNIS, NOON] as const;

describe("what they say", () => {
  it("is short, dry and in plain signs", () => {
    for (const s of texts()) {
      expect(s.length, s).toBeLessThanOrEqual(110);
      expect(s, s).not.toMatch(/[!–—;]|\.\.\.|\s\s/);
      expect(s, s).toMatch(/^[A-Z{]/);
    }
  });

  it("the ones who say it exist, and stand where one is sent", () => {
    for (const w of [...ALL, NOON]) {
      expect(w.who in CAST).toBe(true);
      if (w.voice) expect(Object.keys(CHATS), w.voice).toContain(w.voice);
      expect(w.dye).toMatch(/^#[0-9a-f]{6}$/);
    }
    for (const c of CARRIES) {
      expect(c.from).not.toBe(c.to);
      for (const table of [c.thanks, c.later] as readonly (readonly (readonly [number, ...unknown[]])[])[]) {
        // The best first, and there is something for him who has nothing left.
        expect(table.at(-1)![0]).toBe(0);
        for (let i = 1; i < table.length; i++) expect(table[i][0]).toBeLessThan(table[i - 1][0]);
      }
    }
    // Whoever has a name of his own is at home by day at the place the errand begins.
    for (const w of ALL) {
      const one = NAMED.find((n) => n.talks.test(w.from));
      if (one) expect(one.who, w.from).toBe(w.voice);
    }
  });

  it("nobody promises what is not so: what a fall costs, how many there are", () => {
    const buns = carry("buns");
    expect(buns.where).toContain("five");
    expect(buns.tumble).toBe(5);
    expect(buns.ask[0]).toContain("Forty");
    expect(buns.count).toBe(40);
    expect(carry("cones").ask[0]).toContain("Four");
    expect(carry("cones").count).toBe(4);
    expect(CAP.finds).toHaveLength(4);
  });
});

// ---------------------------------------------------------------- carrying

/** All of it, from the first word to the last. */
function run(v: Visit, c: Carry): number {
  const from = v.all.length;
  const first = v.talk(c.from);
  expect(c.ask, c.id).toContain(first);
  expect(v.errands.bag).toEqual({ thing: c.thing, left: c.count });
  v.wait(9);
  // And where it is, once.
  expect(v.said(from).filter((s) => s === c.where)).toHaveLength(1);
  v.go(c.to);
  expect(v.offers()).toEqual([`give:${c.id}`]);
  v.use(`give:${c.id}`);
  expect(v.errands.bag).toBeNull();
  expect(v.errands.line).toBeNull();
  return v.money(from);
}

describe("something for the bag", () => {
  it.each(CARRIES.map((c) => [c.id, c] as const))("%s: asked, carried, paid once, and back another day for two thirds", (_, c) => {
    const v = visit({ local: known(c.after) });
    const all = c.pay(c.count) + (c.quick?.more ?? 0);
    expect(run(v, c)).toBe(nearly(all));
    expect(v.did).toContain("put");
    // Not twice on one day, whoever he asks.
    expect(c.ask).not.toContain(v.talk(c.from));
    expect(v.talk(c.to)).toBeNull();
    // An hour later somebody writes about it.
    const wrote = v.wrote.length;
    v.wait(ERRANDS.later + 2, [], true);
    expect(v.wrote.slice(wrote).map((w) => w.text).some((t) => c.later.some((r) => r[2] === t))).toBe(true);
    // Another day: when they want it again.
    let again = 0;
    for (let day = 0; day < 12 && again === 0; day++) {
      v.wait(ERRANDS.rested, [], true);
      v.sleep();
      const from = v.all.length;
      const text = v.talk(c.from);
      if (text === null) continue;
      expect(text).toBe(c.ask[1]);
      v.go(c.to);
      v.use(`give:${c.id}`);
      again = v.money(from);
    }
    expect(again).toBe(nearly(all * AGAIN_PAYS));
  });

  it("he may simply speak to the one it is for: that is handing it over", () => {
    const v = visit();
    v.talk("prata-barbro");
    expect(v.talk("prata-gun")).toBe(carry("wax").thanks[0][1]);
    expect(v.money()).toBe(60);
    expect(v.errands.bag).toBeNull();
  });

  it("nobody there: it is put down, and the money is under the stone", () => {
    const v = visit({ who: (s) => s !== "prata-gun" });
    v.talk("prata-barbro");
    v.go("prata-gun");
    expect(v.errands.offers(v.him.p)[0].name).toBe(carry("wax").leave);
    v.use("give:wax");
    expect(v.said()).toContain(NOTE);
    expect(v.money()).toBe(60);
  });

  // What is offered stays on the glass for a moment after it is gone, and a thumb is quicker than that.
  it.each([...CARRIES.map((c) => ({ id: c.id, to: c.to, step: 0 as const, left: c.count })), { id: CAP.id, to: CAP.from, step: 1 as const, left: 2 }, { id: CAT.id, to: CAT.from, step: 1 as const, left: 1 }])(
    "$id: pressed twice, handed over once",
    ({ id, to, step, left }) => {
      const v = visit({ local: known(4, { now: { id, step, left, secs: 20, hurt: 0 }, finds: id === "cap" ? ["cap", "mug"] : [] }) });
      v.go(to);
      const give = v.errands.offers(v.him.p).find((o) => o.id === `give:${id}`)!;
      give.use();
      give.use();
      v.wait(0.1);
      give.use();
      v.wait(20);
      expect(v.all.filter((e) => e.k === "money")).toHaveLength(1);
      expect(v.did.filter((d) => d === "put")).toHaveLength(1);
      expect(v.errands.bag).toBeNull();
      // And whoever writes about it writes it once.
      v.wait(ERRANDS.later * 2, [], true);
      const wrote = v.wrote.map((w) => w.text);
      expect(wrote.length).toBeGreaterThan(0);
      expect(new Set(wrote).size).toBe(wrote.length);
    },
  );

  it("one thing at a time: with something in the bag nobody gives him another", () => {
    const v = visit({ local: known(3) });
    v.talk("prata-barbro");
    expect(v.talk("prata-posten")).toBeNull();
    expect(v.errands.bag?.thing).toBe("wax");
    // The one it is from says where, once more.
    expect(v.talk("prata-barbro")).toBe(carry("wax").where);
  });

  it("the first day it is the wax and the cat and noon; the others hear of him by and by", () => {
    const v = visit();
    for (const id of ["prata-glass", "prata-bageri", "prata-posten", "baren-ord", "byn-1", "prata-kapten", "prata-dennis"]) expect(v.talk(id), id).toBeNull();
    expect(run(v, carry("wax"))).toBe(60);
    expect(v.talk("prata-glass")).toBe(carry("cones").ask[0]);
  });

  it("buns: a hard fall costs five, a swim ten, and never the last one", () => {
    const v = visit({ local: known(1) });
    v.talk("prata-bageri");
    v.wait(0.1, [{ k: "tumble", hard: 12 }]);
    expect(v.errands.bag?.left).toBe(35);
    expect(v.errands.line?.more).toBe("35 left");
    v.him.move = "swim";
    v.wait(3);
    expect(v.errands.bag?.left).toBe(25);
    v.him.move = "ground";
    v.wait(1);
    v.go("tree_library_talk");
    v.use("give:buns");
    expect(v.money()).toBe(nearly(40 + 4 * 25));
    expect(v.said()).toContain("25 of 40. The birds say thank you.");
    // And one who falls all the way down has one left.
    const w = visit({ local: known(1) });
    w.talk("prata-bageri");
    for (let i = 0; i < 12; i++) w.wait(1, [{ k: "tumble", hard: 12 }]);
    expect(w.errands.bag?.left).toBe(1);
  });

  it("one of them is one: a bun, and a second", () => {
    const v = visit({ local: known(1) });
    v.talk("prata-bageri");
    for (let i = 0; i < 12; i++) v.wait(1, [{ k: "tumble", hard: 12 }]);
    v.go("tree_library_talk");
    v.use("give:buns");
    v.wait(ERRANDS.later + 5, [], true);
    const all = [...v.said(), ...v.wrote.map((w) => w.text)];
    expect(all.filter((s) => /\b1 [a-z]+s\b/.test(s))).toEqual([]);
    expect(v.wrote.map((w) => w.text).some((s) => /\bone bun\b/.test(s))).toBe(true);
  });

  it("cones: they melt one after the other, and what is left of them decides", () => {
    const c = carry("cones");
    const { after, each } = c.melts!;
    const left = [0, 1, 2, 3, 4].map((n) => {
      const v = visit({ local: known(1) });
      v.talk("prata-glass");
      v.wait(n === 0 ? after - 2 : after + each * (n - 1) + 1, [], true);
      expect(v.errands.bag?.left).toBe(4 - n);
      v.go("kallbad-5");
      v.use("give:cones");
      return v.money();
    });
    expect(left).toEqual([160, 130, 100, 70, 15]);
    // The clock is on the line under the map, and nowhere else.
    const v = visit({ local: known(1) });
    v.talk("prata-glass");
    v.wait(1);
    expect(v.errands.line!.hurry).toBeLessThan(0.05);
    v.wait(after, [], true);
    expect(v.errands.line!.hurry).toBeGreaterThan(0.4);
    expect(v.errands.line!.at).toEqual(at("kallbad-5"));
  });

  it("cones melt while he sleeps as well, as many as those hours make, and that is told once", () => {
    const c = carry("cones");
    const { after, each } = c.melts!;
    for (const [from, left] of [[0.4, 0], [0.685, 2], [0.7, 3], [0.725, 4]] as const) {
      const v = visit({ local: known(1), day: from });
      v.talk("prata-glass");
      const hours = v.nap(0.742);
      // He had them for two seconds before he slept.
      const { secs } = v.errands.book.now!;
      expect(secs - hours * DAY, `${from}`).toBeCloseTo(2, 0);
      expect(4 - left, `${from}`).toBe(secs < after ? 0 : Math.min(4, 1 + Math.floor((secs - after) / each)));
      expect(v.errands.bag, `${from}`).toEqual({ thing: "cones", left });
      expect(v.errands.line!.more).toBe(c.stands(left));
      expect(v.said().filter((s) => s === c.lost!.slept), `${from}`).toHaveLength(left < 4 ? 1 : 0);
      expect(v.said()).not.toContain(c.lost!.melt);
      // And from there on by the clock, as always.
      v.wait(each, [], true);
      expect(v.errands.bag!.left).toBe(left === 4 ? (secs + each > after ? 3 : 4) : Math.max(0, left - 1));
      v.go("kallbad-5");
      const { left: had } = v.errands.bag!;
      v.use("give:cones");
      expect(v.money()).toBe(c.pay(had));
    }
    // The sun somewhere else for another reason is no night's sleep: he has opened the page again.
    const v = visit({ local: known(1), day: 0.69 });
    v.talk("prata-glass");
    v.hour = 0.36;
    v.wait(1);
    expect(v.errands.bag!.left).toBe(4);
    // Nor is it one when he has lain down and been carried home before it was dark, and moves the sun by hand when he is there.
    v.wait(0.5, [{ k: "use", what: "hammock", id: "hemma-hangmatta", pos: [0, 0, 0], note: null }]);
    v.wait(10);
    v.hour = 0.74;
    v.wait(1);
    expect(v.errands.bag!.left).toBe(4);
    expect(v.said()).not.toContain(c.lost!.slept);
  });

  it("whoever has slept on the way was not quick, and what he took before he went to bed he still has in the morning", () => {
    for (const c of CARRIES) {
      if (!c.quick) continue;
      const v = visit({ local: known(3) });
      v.talk(c.from);
      v.nap(0.742);
      v.go(c.to);
      v.use(`give:${c.id}`);
      expect(v.money(), c.id).toBe(nearly(c.pay(c.count)));
      expect(v.said(), c.id).toContain(c.thanks.at(-1)![1]);
    }
    // The day was long enough for another one to begin: whoever asked him last evening has not waited in vain.
    const v = visit({ day: 0.38 });
    v.wait(ERRANDS.rested, [], true);
    v.talk("prata-barbro");
    const { day } = v.errands.book;
    v.nap(1.268);
    expect(v.errands.book.day).toBe(day + 1);
    expect(v.errands.bag).toEqual({ thing: "wax", left: 1 });
    expect(v.wrote.map((w) => w.text)).not.toContain(carry("wax").forgot[1]);
    // Nor has she when he lies down twice, until the evening and then until the morning. Or once, and the page is opened again after that: a new visit is a new day.
    for (const reopened of [false, true]) {
      const early = visit({ day: 0.05 });
      early.wait(ERRANDS.rested, [], true);
      early.talk("prata-barbro");
      const { day: then } = early.errands.book;
      early.nap(0.742);
      early.errands.keep();
      const late = reopened ? visit({ local: early.local, day: 0.742 }) : early;
      if (!reopened) late.nap(1.268);
      late.wait(ERRANDS.later + 5, [], true);
      expect(late.errands.book.day, `${reopened}`).toBe(then + 1);
      expect(late.errands.bag, `${reopened}`).toEqual({ thing: "wax", left: 1 });
      expect(late.wrote.map((w) => w.text), `${reopened}`).not.toContain(carry("wax").forgot[1]);
      // But whoever has walked about with it for a day has forgotten it, however much of that he has slept.
      late.wait(ERRANDS.rested, [], true);
      late.nap(1.268);
      late.wait(ERRANDS.later + 5, [], true);
      expect(late.errands.bag, `${reopened}`).toBeNull();
      expect(late.wrote.map((w) => w.text), `${reopened}`).toContain(carry("wax").forgot[1]);
    }
  });

  it("whoever has no name waits for it as long as he is on his way, and in the night for a while", () => {
    for (const c of CARRIES) {
      const v = visit({ local: known(3) });
      v.wait(1);
      expect([...v.errands.awaited], c.id).toEqual([]);
      v.talk(c.from);
      v.wait(1);
      // Who has a name has hours of his own.
      expect([...v.errands.awaited], c.id).toEqual(["cones", "buns", "letter"].includes(c.id) ? [c.to] : []);
      v.go(c.to);
      v.use(`give:${c.id}`);
      v.wait(1);
      expect([...v.errands.awaited], c.id).toEqual([]);
    }
    // Sent at a quarter past ten in the evening: they stay up for it, but not all night. In the morning they are there again.
    const v = visit({ local: known(3), day: 0.927 });
    const waits = v.errands.awaited;
    v.talk("byn-1");
    v.wait(60, [], true);
    expect([...waits]).toEqual(["flaskpost-lucka"]);
    v.wait(200, [], true);
    expect([...waits]).toEqual([]);
    v.hour = 0.26;
    v.wait(1);
    expect([...waits]).toEqual(["flaskpost-lucka"]);
  });

  it("a scratch in the record is heard, and it is played all the same", () => {
    const v = visit({ local: known(3) });
    v.talk("baren-ord");
    v.wait(0.1, [{ k: "tumble", hard: 12 }]);
    expect(v.errands.line?.more).toBe("one scratch");
    expect(v.errands.aired).toBe(0);
    v.go("radio-prat");
    v.use("give:record");
    expect(v.errands.aired).toBe(1);
    expect(v.money()).toBe(180 + 80);
  });

  it("he may forget it: the next morning somebody says so, and that was all", () => {
    const v = visit({ local: known(1) });
    v.talk("prata-bageri");
    v.wait(ERRANDS.rested + 10, [], true);
    v.sleep();
    expect(v.errands.bag).toBeNull();
    expect(v.money()).toBe(0);
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.wrote.map((w) => w.text)).toContain(carry("buns").forgot[1]);
  });

  it("the page is loaded again in the middle: it is still in the bag, as much of it as there was", () => {
    const local = known(1);
    const v = visit({ local });
    v.talk("prata-bageri");
    v.wait(4, [{ k: "tumble", hard: 12 }]);
    v.errands.keep();
    const w = visit({ local, day: 0.69 });
    expect(w.errands.bag).toEqual({ thing: "buns", left: 35 });
    expect(w.errands.line?.line).toBe(carry("buns").line);
    w.go("tree_library_talk");
    w.use("give:buns");
    expect(w.money()).toBe(nearly(40 + 4 * 35));
    w.errands.keep();
    // Loading again is no new day, and no new money.
    const x = visit({ local });
    expect(x.talk("prata-bageri")).toBeNull();
  });

  it("nobody sleeps himself rich: a day is a day when some of it has been lived", () => {
    const v = visit();
    run(v, carry("wax"));
    const { day } = v.errands.book;
    for (let i = 0; i < 5; i++) v.sleep();
    expect(v.errands.book.day).toBe(day);
    v.wait(ERRANDS.rested, [], true);
    v.sleep();
    expect(v.errands.book.day).toBe(day + 1);
  });
});

/** The same island with a tower on it, and with Klockar-Anders where he is to be talked to. */
const tower = createSolid(
  joinLand([
    {
      name: "tower", points: [-1, -3, -1, 1, -3, -1, 1, -3, 1], faces: [0, 2, 1], fabric: [0], lines: [], routes: [], walks: [], lamps: [], named: [],
      spots: [...land.spots.map((s) => ({ ...s })), { id: "torn-prat", k: "talk" as const, p: [-30, 0, 66] as V3, yaw: 0, note: "Klockar-Anders" }],
    },
  ]),
  () => 0, () => "sand",
);

describe("no, after all", () => {
  afterEach(() => vi.unstubAllGlobals());
  const hour = (id: string): number => (id === "noon" ? NOON.asks + 0.004 : 0.4);
  /** What stands on the key at the one who gave it, when it is one of theirs. */
  const key = (v: Visit, from: string): { key: string | null; name: string } | null => {
    const o = v.errands.offers(v.him.p).find((q) => q.id === from);
    return o ? { key: o.key, name: o.name } : null;
  };
  /** As the island does it: he presses the key that is there, theirs or its own. */
  const press = (v: Visit, from: string): void => {
    const o = v.errands.offers(v.him.p).find((q) => q.id === from);
    if (o) o.use();
    else v.errands.talk(from, personOf(tower.land.spots.find((q) => q.id === from)!.note) ?? "");
  };

  it.each(GIVERS.map((g) => [g.id, g] as const))("%s: told once more where it goes he can say no. A dry word, nothing lost, and later he has only to ask", (_, g) => {
    const v = visit({ isle: tower, local: known(3), day: hour(g.id) });
    const first = v.talk(g.from);
    expect(g.ask).toContain(first);
    v.wait(14);
    // To have been given it is no question yet: whoever has something for him has got rid of it.
    expect(key(v, g.from)).toBeNull();
    expect(v.errands.line).not.toBeNull();
    const { times, last, finds } = structuredClone(v.errands.book);
    const where = v.talk(g.from)!;
    expect(where).toBeTruthy();
    // As long as that stands on the screen the key is for talking.
    expect(key(v, g.from)).toBeNull();
    v.wait(8);
    expect(key(v, g.from)).toEqual({ key: "do", name: g.no.key });
    v.wait(1);
    const from = v.all.length;
    press(v, g.from);
    v.wait(0.5);
    expect(v.said(from)).toEqual([g.no.said]);
    expect(v.all.slice(from).find((e) => e.k === "say")).toMatchObject({ who: g.voice });
    expect(v.money(from)).toBe(0);
    expect(v.errands.line).toBeNull();
    expect(v.errands.bag).toBeNull();
    expect(v.errands.book).toMatchObject({ now: null, posing: false, noon: false, times, last, finds });
    // Whoever speaks to him now talks about something else, and nobody calls after him or writes that day.
    expect(key(v, g.from)).toBeNull();
    expect(v.talk(g.from)).toBeNull();
    v.wait(ERRANDS.later, [], true);
    expect(v.said(from)).not.toContain("call" in g ? g.call : "");
    expect(v.wrote.map((w) => w.text)).not.toContain(g.wish);
    // And there it is again.
    expect(v.talk(g.from)).toBe(first);
    v.wait(0.5);
    expect(v.errands.line).not.toBeNull();
  });

  it.each([0.1, 0.25, 0.5, 1])("whoever only hammers the key, every %f s, has it still", (every) => {
    for (const g of GIVERS) {
      const v = visit({ isle: tower, local: known(3), day: hour(g.id) });
      v.go(g.from);
      for (let s = 0; s < 20; s += every) {
        press(v, g.from);
        v.wait(every);
      }
      expect(v.errands.line, g.id).not.toBeNull();
      expect(v.said(), g.id).not.toContain(g.no.said);
    }
  });

  it("the words on the key have to have stood there for a moment before it does what they say", () => {
    const v = visit();
    v.talk("prata-barbro");
    v.wait(12);
    v.talk("prata-barbro");
    for (let i = 0; i < 1000 && !key(v, "prata-barbro"); i++) v.wait(1 / 60);
    expect(key(v, "prata-barbro")!.name).toBe(carry("wax").no.key);
    const from = v.all.length;
    v.wait(0.2);
    press(v, "prata-barbro");
    v.wait(0.2);
    expect(v.said(from)).toEqual([carry("wax").where]);
    expect(v.errands.bag?.thing).toBe("wax");
    // He looks at it, and presses again.
    for (let i = 0; i < 1000 && !key(v, "prata-barbro"); i++) v.wait(1 / 60);
    v.wait(0.6);
    press(v, "prata-barbro");
    v.wait(0.2);
    expect(v.errands.bag).toBeNull();
  });

  it("is said to the one who gave it, while she is there; whoever has been somewhere else since is told first", () => {
    let up = true;
    const v = visit({ who: (s) => s !== "prata-barbro" || up });
    v.talk("prata-barbro");
    v.wait(12);
    v.talk("prata-barbro");
    v.wait(8);
    expect(key(v, "prata-barbro")).not.toBeNull();
    up = false;
    expect(v.offers()).toEqual([]);
    up = true;
    expect(key(v, "prata-barbro")).not.toBeNull();
    v.go("prata-gun");
    expect(v.offers()).toEqual(["give:wax"]);
    v.wait(0.5);
    v.go("prata-barbro");
    v.wait(8);
    expect(key(v, "prata-barbro")).toBeNull();
    expect(v.talk("prata-barbro")).toBe(carry("wax").where);
    v.wait(8);
    expect(key(v, "prata-barbro")).not.toBeNull();
  });

  it("about the bell at any hour of that morning: at half past eight, when the page has been loaded again, and when he has just stopped asking", () => {
    for (const day of [0.36, NOON.last + 0.006]) {
      const v = visit({ isle: tower, local: known(3, { noon: true }), day });
      v.wait(1);
      expect(v.errands.line?.line, `${day}`).toBe(NOON.line);
      expect(v.talk("torn-prat"), `${day}`).toBe(NOON.where);
      v.wait(8);
      expect(key(v, "torn-prat"), `${day}`).toEqual({ key: "do", name: NOON.no.key });
      v.wait(1);
      press(v, "torn-prat");
      v.wait(0.5);
      expect(v.said().at(-1), `${day}`).toBe(NOON.no.said);
      expect(v.errands.line, `${day}`).toBeNull();
      // He does not ask before his time, and not after it either.
      v.wait(ERRANDS.later * 0.5, [], true);
      expect(v.talk("torn-prat"), `${day}`).toBeNull();
    }
  });

  it("whoever is told where it goes before they have got to it hears it once", () => {
    const v = visit();
    v.talk("prata-barbro");
    v.wait(1);
    expect(v.talk("prata-barbro")).toBe(carry("wax").where);
    v.wait(15);
    expect(v.said()).not.toContain(carry("wax").where);
  });

  const no = (v: Visit, from: string): void => {
    v.talk(from);
    v.wait(9);
    press(v, from);
    v.wait(0.5);
  };
  it("then somebody else may give him something at once, and the page that is loaded again knows of nothing", () => {
    const v = visit({ local: known(1) });
    v.talk("prata-barbro");
    v.wait(12);
    expect(v.talk("prata-glass")).toBeNull();
    no(v, "prata-barbro");
    v.errands.keep();
    const w = visit({ local: v.local });
    expect(w.errands.line).toBeNull();
    expect(v.talk("prata-glass")).toBe(carry("cones").ask[0]);
    // In the morning nobody misses what was never in his bag.
    w.wait(ERRANDS.rested + 10, [], true);
    w.sleep();
    w.wait(ERRANDS.later + 5, [], true);
    expect(w.wrote.map((q) => q.text)).not.toContain(carry("wax").forgot[1]);
  });

  it("what he has found is his to keep: the mug is still in the bag when he is asked again, and the cap he has is handed over", () => {
    const v = visit({ local: known(2) });
    const aboard = (i: number): void => void (v.him.p = [CAP.finds[i].p[0], CAP.finds[i].p[1] - 1, CAP.finds[i].p[2] + 0.6]);
    v.talk("prata-kapten");
    aboard(1);
    v.use("find:mug");
    v.wait(1);
    no(v, "prata-kapten");
    expect(v.errands.line).toBeNull();
    expect(v.errands.kept).toEqual(["mug"]);
    // The wreck is as it was, whether anybody has asked for it or not.
    expect(v.errands.finds.map((f) => f.id)).toEqual(["cap", "log", "duck"]);
    v.wait(ERRANDS.later, [], true);
    expect(v.talk("prata-kapten")).toBe(CAP.ask[0]);
    expect(v.errands.bag).toEqual({ thing: "cap", left: 1 });
    aboard(0);
    v.use("find:cap");
    v.wait(1);
    v.go("prata-kapten");
    v.wait(9);
    expect(v.talk("prata-kapten")).toBeNull();
    v.wait(9);
    expect(v.offers()).toEqual(["give:cap"]);
    v.use("give:cap");
    expect(v.money()).toBe(CAP.pay + CAP.each);
  });

  it("Skorpan stays where she is, on her roof or where he left her", () => {
    const v = visit();
    v.talk("prata-tvatt");
    const roof = [...v.errands.cat!.p];
    no(v, "prata-tvatt");
    expect(v.errands.cat!.p).toEqual(roof);
    v.him.p = [roof[0] + 1, roof[1], roof[2]];
    v.use("cat");
    v.wait(4);
    v.him.p = [40, 0, 10];
    v.wait(1);
    // In the bag she is not given back to anybody who is not Maja, and to her she is handed over.
    v.go("prata-tvatt");
    v.talk("prata-tvatt");
    v.wait(9);
    expect(v.offers()).toEqual(["give:cat"]);
    v.him.p = [40, 0, 10];
    v.wait(1);
    v.wait(0.5, [{ k: "tumble", hard: 12 }]);
    expect(v.talk("prata-tvatt")).toBe(CAT.waits);
    v.wait(9);
    press(v, "prata-tvatt");
    v.wait(0.5);
    expect(v.errands.line).toBeNull();
    expect(v.errands.cat!.p).toEqual([40, 0, 10]);
    // Asked again the same day he is not told that she is on a roof: she is down here, and he knows where.
    v.wait(ERRANDS.later, [], true);
    const from = v.all.length;
    expect(v.talk("prata-tvatt")).toBe(CAT.waits);
    v.wait(14);
    expect(v.said(from)).toEqual([]);
    expect(v.errands.line).toMatchObject({ line: CAT.left, at: [40, 0, 10], told: CAT.waits });
  });

  it("the words fit on a thumb's key, and say that he will not", () => {
    for (const g of GIVERS) {
      expect(g.no.key.length, g.no.key).toBeLessThanOrEqual(20);
      expect(g.no.key).toMatch(/ back$|^Tell (him|her) not today$/);
    }
    expect(new Set(GIVERS.map((g) => g.no.said)).size).toBe(GIVERS.length);
  });

  it("is told to whoever hears the page, though it only takes the place of talk on a key that is there already", () => {
    /** As much of a page as the key asks for: every part of it is there as soon as somebody asks. */
    const part = (inside = 0): unknown => ({
      dataset: {}, style: {}, children: Array.from({ length: inside }, () => part()),
      querySelector: () => part(4), append() {}, remove() {}, toggleAttribute() {}, setAttribute() {}, addEventListener() {}, removeEventListener() {},
    });
    vi.stubGlobal("document", { createElement: () => part() });
    const told: string[] = [];
    const afoot = createAfoot(part() as HTMLElement, { calm: () => true, hands: () => "keys", act() {}, tell: (words: string) => void told.push(words) } as unknown as AfootHooks);
    const frame = { dt: 1 / 60, day: 0.4, man: { pos: [0, 0, 0], yaw: 0, pose: makeWalkPose() } } as unknown as Frame;
    const shown = (key: string, name: string): string[] => {
      afoot.frame({ mode: "foot", prompt: { key, name }, ware: null, route: null, again: null, flow: 0, money: 0 } as unknown as HudState, frame, {} as Eye, false, null);
      return told.splice(0);
    };
    const back = carry("wax").no.key;
    expect(shown("talk", "Barbro")).toEqual(["E: Talk to Barbro."]);
    expect(shown("do", back)).toEqual([`E: ${back}.`]);
    expect(shown("do", back)).toEqual([]);
    // And when it is only talk again that is no news: what she says about it is what is heard.
    expect(shown("talk", "Barbro")).toEqual([]);
    afoot.destroy();
  });
});

/** Klockar-Anders, on the bench where he always sits. */
const askedAtNoon = (v: Visit): void => {
  v.go("torn-murare");
  v.use("noon");
  v.go("prata-barbro", 60, 60);
};

describe("what the phone quotes", () => {
  it.each([0, 1])("is what was said this time: %i times done before", (n) => {
    const times = Object.fromEntries(["wax", "cones", "buns", "record", "parcel", "letter", "cap", "cat", "proof", "noon", "twins"].map((id) => [id, n]).filter(([, k]) => k));
    // On some day each of them wants it again.
    const asked = (from: string, id: ErrandId, more: Record<string, unknown> = {}, day = 0.4): { text: string; told: string } => {
      for (let d = 5; d < 30; d++) {
        const v = visit({ day, local: known(3, { day: d, times: { twins: 3, ...times }, last: { twins: 1 }, ...more }) });
        const text = v.talk(from);
        if (text && (v.errands.book.now?.id === id || v.errands.book.posing || v.errands.book.noon)) return { text, told: v.errands.line!.told };
      }
      throw new Error(`nobody wants ${id}`);
    };
    for (const c of CARRIES) {
      const { text, told } = asked(c.from, c.id);
      expect(text).toBe(c.ask[n]);
      expect(told).toBe(`${text} ${c.where}`);
    }
    for (const x of [CAP, CAT, DENNIS]) {
      const { text, told } = asked(x.from, x.id, x === DENNIS ? { proofs: n * DENNIS.proofs.length } : {});
      expect(text).toBe(x.ask[n]);
      expect(told.startsWith(`${text} `), told).toBe(true);
    }
    const v = visit({ day: 0.45, local: known(1, n ? { times: { noon: 1 }, last: { noon: 1 } } : {}) });
    askedAtNoon(v);
    expect(v.said()).toContain(NOON.ask[n]);
    expect(v.errands.line!.told).toBe(`${NOON.ask[n]} ${NOON.where}`);
  });

  it("is nothing when nobody has asked him for it", () => {
    const v = visit();
    v.him.p = [CAP.finds[0].p[0], CAP.finds[0].p[1] - 1, CAP.finds[0].p[2] + 0.6];
    v.use("find:cap");
    expect(v.errands.line).toMatchObject({ line: CAP.home, told: "" });
    v.errands.keep();
    expect(visit({ local: v.local }).errands.line).toMatchObject({ line: CAP.home, told: "" });
    const w = visit();
    const c = w.errands.cat!;
    w.him.p = [c.p[0] + 1, c.p[1], c.p[2]];
    w.use("cat");
    expect(w.errands.line).toMatchObject({ line: CAT.home, told: "" });
  });
});

// ---------------------------------------------------------------- the ones who call

describe("how he hears of it", () => {
  it("somebody calls out when he comes by, once a day, and not when he runs or has something already", () => {
    const v = visit();
    v.wait(7);
    v.go("prata-barbro", 3, 3);
    v.wait(1);
    expect(v.said()).toEqual([carry("wax").call]);
    v.wait(90);
    expect(v.said()).toHaveLength(1);
    const w = visit();
    w.wait(7);
    w.him.v = [8.2, 0, 0];
    w.go("prata-barbro", 3, 3);
    w.wait(2);
    expect(w.said()).toEqual([]);
  });

  it("nobody has come by: it is written on the phone, one at a time and by day", () => {
    const v = visit();
    v.wait(ERRANDS.wish + ERRANDS.wishes * 2 + 5, [], true);
    expect(v.wrote.length).toBeGreaterThanOrEqual(1);
    expect(v.wrote.length).toBeLessThanOrEqual(3);
    for (const { text } of v.wrote) expect(ALL.map((w) => w.wish)).toContain(text);
    const night = visit({ day: 0.95 });
    night.wait(200, [], true);
    expect(night.wrote).toEqual([]);
  });
});

// ---------------------------------------------------------------- the cap, the cat, the camera, the bell, the twins

describe("the captain's cap", () => {
  const aboard = (v: Visit, i: number): void => void (v.him.p = [CAP.finds[i].p[0], CAP.finds[i].p[1] - 1, CAP.finds[i].p[2] + 0.6]);
  it("is on the wheel, and there are three more things", () => {
    const v = visit({ local: known(2) });
    expect(v.talk("prata-kapten")).toBe(CAP.ask[0]);
    expect(v.errands.finds).toHaveLength(4);
    for (let i = 0; i < 4; i++) {
      aboard(v, i);
      v.use(`find:${CAP.finds[i].id}`);
      expect(v.said()).toContain(CAP.finds[i].said);
    }
    expect(v.errands.finds).toHaveLength(0);
    expect(v.errands.bag).toEqual({ thing: "cap", left: 4 });
    v.go("prata-kapten");
    v.use("give:cap");
    expect(v.money()).toBe(CAP.pay + 3 * CAP.each);
    v.wait(30);
    for (const f of CAP.finds.slice(1)) expect(v.said()).toContain(f.back);
  });

  it("keeps the chair and the tub that his things lie in free of everybody, until they have been taken", () => {
    const v = visit({ local: known(2) });
    const free = (): string[] => CAP.finds.flatMap((f) => (f.seat && v.errands.elsewhere.has(f.seat) ? [f.id] : []));
    v.wait(1);
    expect(free()).toEqual(["log", "duck"]);
    expect(v.talk("prata-kapten")).toBe(CAP.ask[0]);
    v.wait(1);
    expect(free()).toEqual(["log", "duck"]);
    aboard(v, 2);
    v.use("find:log");
    v.wait(1);
    expect(free()).toEqual(["duck"]);
    aboard(v, 0);
    v.use("find:cap");
    v.go("prata-kapten");
    v.use("give:cap");
    v.wait(1);
    expect(free()).toEqual([]);
  });

  it("may be found by him whom nobody has asked", () => {
    const v = visit();
    aboard(v, 0);
    v.use("find:cap");
    expect(v.errands.line?.line).toBe(CAP.home);
    v.go("prata-kapten");
    v.use("give:cap");
    expect(v.money()).toBe(CAP.pay);
  });

  it("is hung up when the captain has gone home: paid all the same, and he writes about all of it", () => {
    let home = false;
    const v = visit({ local: known(2), who: (s) => s !== "prata-kapten" || home });
    for (const i of [0, 1, 3]) {
      aboard(v, i);
      v.use(`find:${CAP.finds[i].id}`);
    }
    const from = v.all.length;
    v.go("prata-kapten");
    expect(v.errands.offers(v.him.p)[0].name).toBe(CAP.leave);
    v.use("give:cap");
    expect(v.all.slice(from).filter((e) => e.k === "use")).toEqual([expect.objectContaining({ what: "sign", id: "prata-kapten" })]);
    v.wait(20);
    // Nobody is there, so nobody says anything.
    expect(v.said(from)).toEqual([CAP.note]);
    expect(v.money()).toBe(CAP.pay + 2 * CAP.each);
    v.wait(ERRANDS.later * 3, [], true);
    const wrote = v.wrote.map((w) => w.text);
    expect(wrote).toEqual(expect.arrayContaining([CAP.found[1], CAP.finds[1].back, CAP.finds[3].back]));
    expect(wrote).not.toContain(CAP.finds[2].back);
    // And there it all is, on his bench, until he comes and takes it in.
    expect(v.errands.finds.map((f) => [f.model, f.at, f.level])).toEqual([0, 1, 3].map((i) => [CAP.finds[i].model, CAP.finds[i].bench.p, true]));
    home = true;
    v.wait(1);
    expect(v.errands.finds).toEqual([]);
  });

  it("whoever took his mug along without being asked for anything is not written about when he has forgotten it", () => {
    const forgets = (asked: boolean): string[] => {
      const v = visit({ local: known(2) });
      if (asked) expect(v.talk("prata-kapten")).toBe(CAP.ask[0]);
      aboard(v, 1);
      v.use("find:mug");
      v.wait(ERRANDS.rested + 10, [], true);
      v.sleep();
      expect(v.errands.line).toBeNull();
      v.wait(ERRANDS.later + 5, [], true);
      return v.wrote.map((w) => w.text);
    };
    expect(forgets(true)).toContain(CAP.forgot[1]);
    expect(forgets(false)).not.toContain(CAP.forgot[1]);
  });
});

describe("Skorpan", () => {
  it("there is a roof for every day, and one is told which", () => {
    expect(CAT.roofs.length).toBeGreaterThanOrEqual(6);
    // Nine days in a row, nine roofs: and the first is the one nearest to where he comes from.
    const days = Array.from({ length: CAT.roofs.length }, (_, i) => ((i + 1) * 4 + CAT.roofs.length - 4) % CAT.roofs.length);
    expect(new Set(days).size).toBe(CAT.roofs.length);
    expect(days[0]).toBe(0);
    for (const r of CAT.roofs) {
      expect(CAT.where.replace("{where}", r.where).length).toBeLessThanOrEqual(80);
      expect(r.p[1]).toBeGreaterThan(5);
    }
  });

  const seek = (v: Visit): void => {
    const c = v.errands.cat!;
    v.him.p = [c.p[0] + 1, c.p[1], c.p[2]];
  };
  it("lets herself be fetched, and is taken home", () => {
    const v = visit();
    expect(v.talk("prata-tvatt")).toBe(CAT.ask[0]);
    expect(v.errands.line?.at).toEqual(v.errands.cat!.p);
    seek(v);
    v.wait(0.5);
    expect(v.errands.cat!.look).not.toBeNull();
    v.use("cat");
    expect(v.errands.bag).toEqual({ thing: "cat", left: 1 });
    expect(v.errands.cat).toBeNull();
    v.go("prata-tvatt");
    v.use("give:cat");
    expect(v.money()).toBe(CAT.pay);
    // And there she sits, beside the one she lives with, for the rest of the day.
    expect(v.errands.cat).toMatchObject({ home: true });
  });

  it("does not care to be run at, gets out when he falls, and stays ashore", () => {
    const v = visit();
    seek(v);
    const c = v.errands.cat!.p;
    v.him.p = [c[0] + 3, c[1], c[2]];
    v.him.v = [-6, 0, 0];
    v.wait(0.2);
    expect(v.errands.cat).toMatchObject({ huff: true, look: null });
    v.him.v = [0, 0, 0];
    seek(v);
    expect(v.offers()).not.toContain("cat");
    v.wait(5);
    v.use("cat");
    v.him.p = [10, 0, 10];
    v.wait(1);
    v.wait(0.5, [{ k: "tumble", hard: 12 }]);
    expect(v.errands.bag).toBeNull();
    expect(Math.hypot(v.errands.cat!.p[0] - 10, v.errands.cat!.p[2] - 10)).toBeLessThan(1);
    v.wait(5);
    seek(v);
    v.use("cat");
    v.him.p = [20, 0, 10];
    v.wait(1);
    v.him.move = "swim";
    v.him.p = [30, -1, 10];
    v.wait(0.5);
    expect(v.errands.cat!.p[0]).toBeCloseTo(20, 1);
    expect(v.said()).toContain(CAT.wet);
  });

  /** She is in the bag, that has been written down, and he has walked a bit with her since. */
  const fetched = (v: Visit): void => {
    seek(v);
    v.use("cat");
    v.wait(4);
    v.him.p = [40, 0, 10];
    v.wait(1);
  };
  /** Every visit begins on the water, also one that begins at home: for less than half a second, before the door opens (game.ts, begin). */
  const door = (v: Visit): void => {
    v.him.mode = "surf";
    v.him.p = [0, -1, 400];
    v.wait(0.4);
    v.him.mode = "foot";
    v.him.p = [100, 0, 100];
    v.wait(1);
  };
  it("is still in the bag when the page has been loaded again", () => {
    const local = new Memory();
    const v = visit({ local });
    fetched(v);
    v.errands.keep();
    const w = visit({ local, day: 0.69 });
    door(w);
    expect(w.errands.bag).toEqual({ thing: "cat", left: 1 });
    expect(w.errands.line?.line).toBe(CAT.home);
    expect(w.said()).toEqual([]);
    w.go("prata-tvatt");
    w.use("give:cat");
    expect(w.money()).toBe(CAT.pay);
  });

  it("goes to sea with nobody: she sits where he last stood, also when that was before the page was loaded again", () => {
    const local = new Memory();
    const v = visit({ local });
    fetched(v);
    v.errands.keep();
    // By the other door, straight on to a wave.
    const w = visit({ local, day: 0.69 });
    w.him.mode = "surf";
    w.him.p = [0, -1, 400];
    w.wait(20);
    expect(w.errands.bag).toBeNull();
    expect(w.said()).toEqual([CAT.wet]);
    expect(w.errands.cat!.p).toEqual([40, 0, 10]);
    // A book from before that was written down: nobody knows where he stood, and she has a roof.
    const x = visit({ local: known(1, { now: { id: "cat", step: 1, left: 1, secs: 30, hurt: 0 } }) });
    const roof = visit({ local: known(1) }).errands.cat!.p;
    x.him.mode = "surf";
    x.him.p = [0, -1, 400];
    x.wait(20);
    expect(x.errands.bag).toBeNull();
    expect(x.errands.cat!.p).toEqual(roof);
    expect(x.errands.line?.line).toBe(CAT.line);
  });

  it("is never let out in the air or in the water: a moped over the edge of the quay, a fall in the shallows", () => {
    const v = visit();
    fetched(v);
    // He counts as on the ground as long as he sits on it, also over the sea.
    v.him.p = [60, 7, 10];
    v.wait(1);
    v.him.move = "swim";
    v.him.p = [66, -1, 10];
    v.wait(0.5);
    expect(v.errands.cat!.p).toEqual([40, 0, 10]);
    v.him.move = "ground";
    v.wait(5);
    fetched(v);
    // The sea is over his ankles here.
    v.sea = 0.2;
    v.him.p = [80, 0, 10];
    v.wait(0.5, [{ k: "tumble", hard: 12 }]);
    expect(v.errands.bag).toBeNull();
    expect(v.errands.cat!.p).toEqual([40, 0, 10]);
  });

  it("where he let her out she is, and the line says so", () => {
    const local = new Memory();
    const v = visit({ local });
    v.talk("prata-tvatt");
    expect(v.errands.line?.line).toBe(CAT.line);
    fetched(v);
    v.wait(0.5, [{ k: "tumble", hard: 12 }]);
    // She is on no roof any more, so the phone does not say so either.
    expect(v.errands.line).toMatchObject({ line: CAT.left, at: [40, 0, 10], told: CAT.waits });
    // Maja knows it, too, and so does the page that is loaded again.
    expect(v.talk("prata-tvatt")).toBe(CAT.waits);
    v.errands.keep();
    const w = visit({ local });
    expect(w.errands.line).toMatchObject({ line: CAT.left, at: [40, 0, 10], told: CAT.waits });
  });

  it("nobody fetched her: the next morning Maja writes about it, and somebody else may ask him for something", () => {
    const v = visit({ local: known(1) });
    v.talk("prata-tvatt");
    v.wait(ERRANDS.rested + 10, [], true);
    expect(v.talk("prata-bageri")).toBeNull();
    v.sleep();
    expect(v.errands.line).toBeNull();
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.wrote.map((w) => w.text)).toContain(CAT.forgot[1]);
    v.hour = 0.4;
    expect(v.talk("prata-bageri")).toBe(carry("buns").ask[0]);
  });

  it("in the bag she stays there over the night, and is let out at the door when Maja has gone home", () => {
    let up = false;
    const v = visit({ who: (s) => s !== "prata-tvatt" || up });
    fetched(v);
    v.wait(ERRANDS.rested + 10, [], true);
    v.sleep();
    expect(v.errands.bag).toEqual({ thing: "cat", left: 1 });
    const from = v.all.length;
    v.go("prata-tvatt");
    expect(v.errands.offers(v.him.p)[0].name).toBe(CAT.leave);
    v.use("give:cat");
    // It is read, and nobody says it.
    expect(v.all.slice(from).filter((e) => e.k === "use")).toEqual([expect.objectContaining({ what: "sign", id: "prata-tvatt" })]);
    expect(v.all.slice(from).filter((e) => e.k === "say")).toEqual([expect.objectContaining({ who: "", text: CAT.note })]);
    expect(v.money()).toBe(CAT.pay);
    expect(v.errands.cat).toMatchObject({ home: true });
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.wrote.map((w) => w.text)).toContain(CAT.found[1]);
    expect(v.wrote.map((w) => w.text)).not.toContain(CAT.forgot[1]);
    // And with Maja there it is as it was.
    up = true;
    const w = visit({ who: () => up });
    fetched(w);
    w.go("prata-tvatt");
    expect(w.errands.offers(w.him.p)[0].name).toBe(CAT.give);
  });
});

describe("Dennis has a camera", () => {
  const done: Record<string, RideEvent> = {
    flow: { k: "flow", count: 5 } as RideEvent,
    dive: { k: "plunge", height: 6.4, score: 5 } as RideEvent,
    air: { k: "trick", name: "air" } as RideEvent,
    barrel: { k: "barrel-out", seconds: 2.2 } as RideEvent,
    mormor: { k: "ride-over", ride: { break: "mormor", seconds: 9 } } as unknown as RideEvent,
  };
  it("wants one thing at a time, each harder and better paid", () => {
    const v = visit({ local: known(1) });
    let last = 0;
    for (const p of DENNIS.proofs) {
      expect(v.talk("prata-dennis")).toBeTruthy();
      v.wait(8);
      expect(v.said()).toContain(p.want);
      expect(v.errands.line?.line).toBe(p.line);
      const from = v.all.length;
      // What was wanted before does not do.
      for (const [id, e] of Object.entries(done)) if (id !== p.id) v.wait(0.1, [e]);
      expect(v.money(from)).toBe(0);
      v.wait(0.1, [done[p.id]]);
      expect(v.money(from)).toBe(p.pay);
      expect(p.pay).toBeGreaterThan(last);
      last = p.pay;
      expect(v.wrote.at(-1)).toEqual({ who: "dennis", text: p.got });
    }
  });
});

describe("what they have promised to write", () => {
  const pose = (v: Visit): void => void v.wait(0.1, [{ k: "plunge", height: 6.4, score: 1 } as RideEvent]);
  it("Dennis writes about his picture at once, and it stays promised until it stands there", () => {
    const local = known(1, { proofs: 1, posing: true, times: { twins: 1, proof: 1 } });
    const v = visit({ local, typing: true });
    pose(v);
    expect(v.tried).toEqual([{ who: "dennis", text: DENNIS.proofs[1].got }]);
    v.wait(30);
    // Once is enough.
    expect(v.tried).toHaveLength(1);
    v.errands.keep();
    // The page has been loaded again before he had done with it.
    const w = visit({ local });
    w.wait(1);
    expect(w.wrote).toEqual([{ who: "dennis", text: DENNIS.proofs[1].got }]);
    w.errands.keep();
    const x = visit({ local });
    x.wait(1);
    expect(x.wrote).toEqual([]);
  });

  it("many at once: every one of them comes, and in their order", () => {
    const later = Array.from({ length: 14 }, (_, i) => ({ who: "gun" as const, text: `Number ${i}.`, in: i < 7 ? 3 : 3.2 }));
    const v = visit({ local: known(1, { later }) });
    // And somebody promises something in the middle of it.
    pose(v);
    v.talk("prata-barbro");
    v.go("prata-gun");
    v.use("give:wax");
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.wrote.map((w) => w.text).slice(0, 14)).toEqual(later.map((q) => q.text));
    expect(v.wrote.map((w) => w.text)).toContain(carry("wax").later[0][2]);
    expect(v.errands.book.later).toEqual([]);
  });

  it("Dennis has something to say about every picture, and about all of them", () => {
    const v = visit({ local: known(1) });
    const [first, ...rest] = [0, 1, 2, 3, 4].map(() => {
      const text = v.talk("prata-dennis");
      v.wait(0.5);
      expect(v.errands.line!.told.startsWith(`${text} `), text!).toBe(true);
      for (const e of [{ k: "flow", count: 5 }, { k: "plunge", height: 6.4, score: 5 }, { k: "trick", name: "air" }, { k: "barrel-out", seconds: 2.2 }, { k: "ride-over", ride: { break: "mormor", seconds: 9 } }] as unknown as RideEvent[]) if (v.errands.book.posing) v.wait(0.1, [e]);
      return text;
    });
    expect(first).toBe(DENNIS.ask[0]);
    expect(rest).toContain(DENNIS.more);
    expect(rest).toContain(DENNIS.ask[1]);
    expect(v.wrote.map((w) => w.text)).not.toContain(DENNIS.done);
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.wrote.filter((w) => w.text === DENNIS.done)).toEqual([{ who: "dennis", text: DENNIS.done }]);
  });
});

describe("noon", () => {
  it("he asks before twelve, and it counts when it is twelve", () => {
    const v = visit({ day: 0.42 });
    v.go("torn-murare");
    v.use("noon");
    expect(v.said()).toContain(NOON.ask[0]);
    expect(v.errands.line?.more).toMatch(/^it is 1[01]\.\d\d$/);
    v.wait(0.1, [{ k: "use", what: "bell", id: "klockan", pos: at("klockan"), note: null }]);
    expect(v.said()).toContain(NOON.early);
    expect(v.money()).toBe(0);
    v.hour = 11.9 * HOUR;
    v.wait(0.1, [{ k: "use", what: "bell", id: "klockan", pos: at("klockan"), note: null }]);
    expect(v.money()).toBe(NOON.pay);
    // Once is enough.
    v.wait(0.1, [{ k: "use", what: "bell", id: "klockan", pos: at("klockan"), note: null }]);
    expect(v.money()).toBe(NOON.pay);
  });

  it("is over when it is over: somebody writes that it was, once, and at midnight there is none", () => {
    const v = visit({ day: 0.45 });
    askedAtNoon(v);
    expect(v.errands.line?.line).toBe(NOON.line);
    v.wait((NOON.shut - 0.45) * 1320 - 5, [], true);
    expect(v.errands.line?.line).toBe(NOON.line);
    v.wait(10, [], true);
    expect(v.errands.line).toBeNull();
    // All the way round to the next morning, an hour at a time.
    for (let h = 0; h < 17; h++) {
      v.wait(55, [], true);
      expect(v.errands.line, `at ${(v.hour * 24).toFixed(1)}`).toBeNull();
    }
    expect(v.wrote.map((w) => w.text).filter((t) => t === NOON.forgot[1])).toHaveLength(1);
    expect(v.wrote.find((w) => w.text === NOON.forgot[1])!.who).toBe(NOON.who);
    expect(v.money()).toBe(0);
  });

  it("slept through it: the same; loaded again before it: it is still to come", () => {
    const v = visit({ day: 0.45 });
    askedAtNoon(v);
    v.errands.keep();
    // The page has its own morning: out of his door it is half past eight.
    const w = visit({ local: v.local, day: 0.69 });
    w.hour = 0.36;
    w.wait(1);
    expect(w.errands.line?.line).toBe(NOON.line);
    v.hour = 0.74;
    v.wait(ERRANDS.later + 5, [], true);
    expect(v.errands.line).toBeNull();
    expect(v.wrote.map((w) => w.text)).toContain(NOON.forgot[1]);
    // And a book in which it was never over, opened at night.
    const x = visit({ local: known(1, { noon: true }), day: 0.02 });
    expect(x.errands.line).toBeNull();
    x.wait(ERRANDS.later + 5, [], true);
    expect(x.errands.line).toBeNull();
    expect(x.wrote).toEqual([]);
  });

  it("it was noon that day and no other: whoever has slept twice since, or opened the page again, does not read it in the morning", () => {
    const v = visit({ day: 0.45 });
    askedAtNoon(v);
    v.nap(0.74);
    v.wait(5);
    expect(v.errands.line).toBeNull();
    expect(v.errands.book.later.map((q) => q.text)).toEqual([NOON.forgot[1]]);
    v.errands.keep();
    const w = visit({ local: v.local, day: 0.36 });
    v.nap(0.31);
    for (const one of [v, w]) {
      one.wait(ERRANDS.later + 5, [], true);
      // And it does not lie there until the next afternoon either.
      one.hour = 0.6;
      one.wait(ERRANDS.later + 5, [], true);
      expect(one.wrote.map((q) => q.text)).not.toContain(NOON.forgot[1]);
      expect(one.errands.book.later).toEqual([]);
    }
  });

  it("whoever is asked last still gets up there in time", () => {
    // All of Klocktornet, from the street to the rope, takes the robot 35.3 s (scripts/dyning/run-routes.ts). The bench stands halfway up.
    expect((NOON.shut - NOON.last) * 1320).toBeGreaterThan(35.3 * 1.3);
    const v = visit({ day: NOON.last + 0.002 });
    v.go("torn-murare");
    expect(v.offers()).toEqual([]);
  });
});

describe("the twins", () => {
  it("are not speaking, and then they are", () => {
    const v = visit({ local: known(1) });
    expect(v.talk("prata-tvillingar")).toBe(TWINS.ask[1]);
    for (const line of TWINS.lines) expect(v.talk("prata-tvillingar")).toBe(line);
    expect(v.money()).toBe(nearly(TWINS.pay * AGAIN_PAYS));
    expect(v.talk("prata-tvillingar")).toBeNull();
  });
});

// ---------------------------------------------------------------- Pelle

const FLAG = LAPS.trapporna;
/** The flag of Trapporna and nothing else, on a floor as high as it stands there. */
const post = joinLand([
  {
    name: "flag", points: [-1, -3, -1, 1, -3, -1, 1, -3, 1], faces: [0, 2, 1], fabric: [0], lines: [], walks: [], lamps: [], named: [], spots: [],
    routes: Object.entries(LAPS).map(([id, lap]) => {
      const [first, last] = [unpackTrack(lap.track)![0].p, unpackTrack(lap.track)!.at(-1)!.p];
      return { id, name: id[0].toUpperCase() + id.slice(1), about: "", grade: 1 as const, start: [...first, 1.57] as [number, number, number, number], gates: [[...last, 3] as [number, number, number, number]], coins: [], line: [] };
    }),
  },
]);
function atTheFlag(book = newBook()) {
  const him: V3 = [27.6 - 40, 2.75, -69];
  const said: string[] = [];
  const later: string[] = [];
  const paid: number[] = [];
  const now = { hour: 0.36, day: 1 };
  const pelle = createPelle({
    solid: createSolid(post, () => 2.75, () => "sand"), record: book.pelle, him: () => him, hour: () => now.hour, today: () => now.day,
    say: (t) => said.push(t), later: (t) => later.push(t), pay: (n) => paid.push(Math.round(n)), changed() {}, talks() {}, still: () => true,
  });
  const wait = (seconds: number, events: readonly RideEvent[] = []): void => {
    for (let i = 0; i < Math.round(seconds * 60); i++) pelle.step(1 / 60, i === 0 ? events : []);
  };
  const route = (did: "start" | "end" | "lost" | "again", seconds = 0, id = "trapporna"): RideEvent => ({ k: "route", id, did, seconds, medal: null, best: false, gate: 0 });
  /** Start with him, and be at the bell after so long. */
  const race = (seconds: number | null, id = "trapporna"): void => {
    wait(0.1, [route("start", 0, id)]);
    if (seconds === null) return void wait(200);
    wait(seconds - 0.1);
    wait(0.1, [route("end", seconds, id)]);
  };
  wait(1);
  return { pelle, him, said, later, paid, now, wait, race, route, book };
}
const last = unpackTrack(FLAG.track)!.at(-1)!.p;

describe("Pelle at a flag", () => {
  it("speaks as he does: small letters, and BIG ones for what matters", () => {
    for (const s of [...PELLE.call, ...PELLE.ask, ...PELLE.first, ...PELLE.nose, ...PELLE.second, PELLE.edge, ...PELLE.boasts, ...PELLE.alone, ...PELLE.whines]) {
      expect(s.length, s).toBeLessThanOrEqual(110);
      expect(s, s).not.toMatch(/[!–—;]|\.\.\.|\s\s|\.$/);
      // A capital has another one beside it, or stands for himself.
      expect(s.replace(/\{\w+\}/g, "").match(/\b[A-Z][a-z]/), s).toBeNull();
    }
    expect(NAMED.some((n) => n.who === PELLE.voice)).toBe(true);
  });

  it("is at the first flag of the town on the first morning, calls when one comes by, and says what one has to do", () => {
    const v = atTheFlag();
    expect(v.pelle.racer).not.toBeNull();
    expect(Math.hypot(v.pelle.racer!.p[0] - 27.6, v.pelle.racer!.p[2] + 69)).toBeLessThan(1.3);
    expect(v.said).toEqual([]);
    v.him[0] = 27.6 - 5;
    v.wait(2);
    expect(v.said).toEqual([expect.stringMatching(/race you/)]);
    // He looks at whom he talks to.
    const { yaw, p } = v.pelle.racer!;
    expect(Math.cos(yaw - Math.atan2(v.him[0] - p[0], v.him[2] - p[2]))).toBeGreaterThan(0.98);
    v.pelle.offer(v.him.map((q, i) => (i === 0 ? 27 : q)) as V3)!.use();
    expect(PELLE.ask).toContain(v.said[1]);
  });

  it("runs all of it, slower than the robot on the ground and hardly slower in the air", () => {
    const track = unpackTrack(FLAG.track)!;
    for (const slow of PELLE.slow) {
      const way = slowed(track, slow);
      expect(((way.length - 1) * TICK) / (FLAG.seconds * slow)).toBeCloseTo(1, 1);
      expect(way.at(-1)!.p[1]).toBeCloseTo(last[1], 0);
      for (let i = 1; i < way.length; i++) expect(Math.hypot(way[i].p[0] - way[i - 1].p[0], way[i].p[2] - way[i - 1].p[2]) / TICK).toBeLessThan(9.5);
    }
    // Silver beats him the first times. Later on it takes nearly gold.
    expect(PELLE.slow[0]).toBeGreaterThan(1.45);
    expect(PELLE.slow.at(-1)).toBeGreaterThan(1.12);
  });

  it("beaten: a hundred kronor once and two thirds after that, he is faster the next time, and it is written about", () => {
    const v = atTheFlag();
    v.him[0] = 27.6;
    const his = FLAG.seconds * PELLE.slow[0];
    v.wait(0.1, [v.route("start")]);
    expect(v.pelle.racer!.runs).toBe(true);
    v.wait(his * 0.5);
    expect(v.pelle.racer!.p[1]).toBeGreaterThan(3.5);
    v.him.splice(0, 3, ...last);
    v.wait(0.1, [v.route("end", his * 0.6)]);
    expect(v.paid).toEqual([PELLE.pay]);
    expect(v.later).toEqual([expect.stringMatching(/\w/)]);
    expect(v.later[0]).not.toMatch(/[{}]/);
    // He gets there after him, and has something to say about it.
    v.wait(his * 0.6);
    expect(v.said.some((s) => (PELLE.second as readonly string[]).includes(s))).toBe(true);
    expect(v.pelle.racer!.runs).toBe(false);
    expect(v.book.pelle.trapporna).toEqual({ won: 1, lost: 0, day: 1 });
    // Not again today; tomorrow at some hour, and faster.
    v.him[0] += 60;
    v.wait(2);
    expect(v.pelle.racer).not.toBeNull();
    v.now.day = 4;
    v.now.hour = 0.5;
    v.wait(1);
    v.him.splice(0, 3, 27.6, 2.75, -69);
    const slots = [0.36, 0.5, 0.7];
    let met = false;
    for (let day = 2; day < 8 && !met; day++)
      for (const h of slots) {
        v.now.day = day;
        v.now.hour = h;
        v.him[0] = 27.6 - 40;
        v.wait(1);
        if (Math.hypot(v.pelle.racer!.p[0] - 27.6, v.pelle.racer!.p[2] + 69) > 1.3) continue;
        met = true;
        v.wait(0.1, [v.route("start")]);
        const faster = FLAG.seconds * PELLE.slow[1];
        v.wait(faster + 0.4);
        expect(v.pelle.racer!.runs).toBe(false);
        v.wait(0.1, [v.route("end", faster + 0.6)]);
        break;
      }
    expect(met).toBe(true);
    expect(v.book.pelle.trapporna).toMatchObject({ won: 1, lost: 1 });
    expect(v.paid).toEqual([PELLE.pay]);
  });

  it("by a second is by a second, and never by 1 seconds", () => {
    const his = FLAG.seconds * PELLE.slow[0];
    const all: string[] = [];
    // Every line he has: which one it is depends on the day and on how often they have run.
    for (let day = 1; day < 60; day++) {
      for (const by of [-1.2, -0.4, 0.4, 1.2, 1.6]) {
        const v = atTheFlag({ ...newBook(), pelle: { trapporna: { won: 0, lost: day % 3, day: 0 } } });
        v.now.day = day;
        v.him[0] = 27.6;
        v.race(his + by);
        v.wait(8);
        all.push(...v.said, ...v.later);
      }
    }
    expect(all.filter((s) => /by a second\b/.test(s)).length).toBeGreaterThan(4);
    expect(all.filter((s) => /by 2 seconds\b/.test(s)).length).toBeGreaterThan(0);
    expect([...new Set(all.filter((s) => /\b1 seconds/.test(s)))]).toEqual([]);
  });

  it("not beaten, or never seen again: he has won, and says so to everybody", () => {
    const v = atTheFlag();
    v.him[0] = 27.6;
    v.race(FLAG.seconds * PELLE.slow[0] + 6);
    expect(v.paid).toEqual([]);
    expect(v.said.at(-1)).toMatch(/6/);
    expect(v.later).toHaveLength(1);
    const w = atTheFlag();
    w.him[0] = 27.6;
    w.race(null);
    expect(w.book.pelle.trapporna).toEqual({ won: 0, lost: 1, day: 1 });
    expect(w.later).toHaveLength(1);
    const x = atTheFlag();
    x.him[0] = 27.6;
    x.wait(0.1, [x.route("start")]);
    x.wait(3, [x.route("lost")]);
    expect(x.book.pelle.trapporna.lost).toBe(1);
  });

  it("begins again with whoever begins again: he is at the flag once more, and nobody has lost", () => {
    const v = atTheFlag();
    v.him[0] = 27.6;
    const his = FLAG.seconds * PELLE.slow[0];
    v.wait(0.1, [v.route("start")]);
    v.wait(his * 0.4);
    expect(v.pelle.racer!.runs).toBe(true);
    v.wait(0.1, [v.route("again")]);
    expect(v.pelle.racer!.runs).toBe(false);
    expect(Math.hypot(v.pelle.racer!.p[0] - 27.6, v.pelle.racer!.p[2] + 69)).toBeLessThan(1.3);
    expect(v.book.pelle.trapporna).toBeUndefined();
    v.wait(5);
    v.race(his * 0.7);
    expect(v.paid).toEqual([PELLE.pay]);
    expect(v.book.pelle.trapporna).toEqual({ won: 1, lost: 0, day: 1 });
    // One race a day: what he runs after that he runs alone.
    v.wait(0.1, [v.route("again")]);
    v.wait(0.1, [v.route("start")]);
    v.wait(3, [v.route("lost")]);
    expect(v.book.pelle.trapporna).toEqual({ won: 1, lost: 0, day: 1 });
  });

  it("goes home at night, and is one person: not at his castle while he is here", () => {
    const v = atTheFlag();
    v.now.hour = 0.93;
    v.wait(1);
    expect(v.pelle.racer).toBeNull();
    // Nobody vanishes before one's eyes.
    const w = atTheFlag();
    w.him[0] = 27.6 - 8;
    w.wait(1);
    w.now.hour = 0.93;
    w.wait(5);
    expect(w.pelle.racer).not.toBeNull();
    w.him[0] = 27.6 - 60;
    w.wait(1);
    expect(w.pelle.racer).toBeNull();
  });
});

// ---------------------------------------------------------------- oranges

/** A stair of twenty steps that goes down to the south, with a wall on either side of it, and the sea at its foot. */
const stair = (): ReturnType<typeof createSolid> => {
  const points: number[] = [];
  const faces: number[] = [];
  const quad = (a: V3, b: V3, c: V3, d: V3): void => {
    const n = points.length / 3;
    points.push(...a, ...b, ...c, ...d);
    faces.push(n, n + 1, n + 2, n, n + 2, n + 3);
  };
  const W = 1.6;
  quad([-W, 4, -4], [-W, 4, 0], [W, 4, 0], [W, 4, -4]);
  for (let i = 0; i < 20; i++) {
    const y = 4 - i * 0.2;
    const z = i * 0.4;
    quad([-W, y, z], [-W, y - 0.2, z], [W, y - 0.2, z], [W, y, z]);
    quad([-W, y - 0.2, z], [-W, y - 0.2, z + 0.4], [W, y - 0.2, z + 0.4], [W, y - 0.2, z]);
  }
  quad([-W, 0, 8], [-W, 0, 60], [W, 0, 60], [W, 0, 8]);
  for (const x of [-W, W]) {
    const c: V3[] = [[x, 6, -4], [x, -1, -4], [x, -1, 60], [x, 6, 60]];
    if (x > 0) c.reverse();
    quad(c[0], c[1], c[2], c[3]);
  }
  const made = joinLand([{ name: "stair", points, faces, fabric: new Array(faces.length / 3).fill(0), lines: [], routes: [], walks: [], lamps: [], named: [], spots: [] }]);
  return createSolid(made, () => -5, () => "sand");
};

describe("fourteen oranges", () => {
  const down = stair();
  it("roll down a stair faster than one walks, and stay between its walls", () => {
    const fruit = createOranges(down, () => -9);
    fruit.spill([0, 4, -0.6], 0, 3);
    expect(fruit.list).toHaveLength(14);
    let fast = 0;
    for (let i = 0; i < 120 * 14; i++) {
      fruit.step(1 / 120, null, 1.15);
      for (const o of fruit.list) {
        fast = Math.max(fast, Math.hypot(o.v[0], o.v[2]));
        expect(Math.abs(o.p[0])).toBeLessThan(1.62);
        expect(o.p[1]).toBeGreaterThan(-0.01);
        expect(o.p[1]).toBeLessThan(4.9);
      }
    }
    expect(fast).toBeGreaterThan(1.9);
    expect(fast).toBeLessThan(6);
    // Most of them have got to the foot of it.
    expect(fruit.list.filter((o) => o.p[1] < 0.3).length).toBeGreaterThanOrEqual(10);
    // And have come to rest somewhere: nothing rolls for ever.
    for (let i = 0; i < 120 * 40; i++) fruit.step(1 / 120, null, 1.15);
    expect(fruit.busy).toBe(false);
  });

  it("belong to him who gets hold of them, and to the sea after that", () => {
    const fruit = createOranges(down, (_x, z) => (z > 12 ? 0.2 : -9));
    fruit.spill([0, 4, -0.6], 0, 3);
    const him: V3 = [0, 2, 4];
    let got = 0;
    for (let i = 0; i < 120 * 40; i++) got += fruit.step(1 / 120, him, 1.15).length;
    const count = (state: string): number => fruit.list.filter((o) => o.state === state).length;
    expect(got).toBeGreaterThan(3);
    expect(got).toBe(count("his"));
    expect(count("his") + count("sea") + count("lies")).toBe(14);
  });

  it("the same crate gives up the same way every time", () => {
    const [a, b, c] = [7, 7, 8].map((seed) => {
      const fruit = createOranges(down, () => -9);
      fruit.spill([0, 4, -0.6], 0, seed);
      for (let i = 0; i < 120 * 6; i++) fruit.step(1 / 120, null, 1);
      return JSON.stringify(fruit.list.map((o) => o.p));
    });
    expect(a).toBe(b);
    expect(a).not.toBe(c);
  });

  it("each is ten kronor at once, and somebody says how it went", () => {
    const [crate] = ORANGES.crates;
    const v = visit({ local: known(1, { day: 1 }) });
    // It stands there until somebody comes.
    v.him.p = [crate.p[0] + 40, 0, crate.p[2]];
    v.wait(1);
    expect(v.errands.fruit?.spilt ?? false).toBe(false);
    v.him.p = [crate.p[0], crate.p[1], crate.p[2] + 3];
    v.wait(0.6);
    expect(v.errands.fruit!.spilt).toBe(true);
    // Here they fall sixteen metres, for there is no stair. He is quicker.
    v.him.p[1] = 0;
    v.wait(12);
    expect(v.said()).toContain(ORANGES.call);
    const coins = v.all.filter((e) => e.k === "coin");
    expect(coins.length).toBeGreaterThan(0);
    for (const e of coins) if (e.k === "coin") expect(e.worth).toBe(ORANGES.each);
    v.wait(80, [], true);
    expect(v.said().at(-1)).toMatch(new RegExp(`^(${coins.length} of 14|Fourteen)`));
    // Once a day.
    const n = v.said().filter((s) => s === ORANGES.call).length;
    v.him.p = [300, 0, 300];
    v.wait(5);
    v.him.p = [...crate.p];
    v.wait(5);
    expect(v.said().filter((s) => s === ORANGES.call)).toHaveLength(n);
  });
});

// ---------------------------------------------------------------- what is written down

describe("the book", () => {
  it("says the same when it is read again", () => {
    const b = { ...newBook(), day: 7, since: 12.3, now: { id: "buns" as const, step: 0, left: 31, secs: 44.2, hurt: 2 }, times: { wax: 2, buns: 1 }, last: { wax: 7 }, proofs: 2, posing: true, finds: ["mug"], cat: { p: [1, 2, 3] as V3, yaw: 0.5 }, later: [{ who: "gun" as const, text: "Hm.", in: 12 }], called: ["cat" as const], pelle: { taken: { won: 1, lost: 2, day: 6 } }, crate: 5 };
    expect(parseBook(writeBook(b))).toEqual(b);
  });

  it("does not take back what he has done in another tab", () => {
    const local = new Memory();
    const old = visit({ local });
    const v = visit({ local });
    // One tab stands there while he plays in the other, for days: carries wax, and beats Pelle.
    Object.assign(v.errands.book, { day: 5, times: { wax: 3, buns: 1 }, last: { wax: 5, buns: 2 }, proofs: 2, crate: 4 });
    v.errands.book.pelle.trapporna = { won: 2, lost: 1, day: 4 };
    v.errands.book.later.push({ who: "gun", text: "Hm.", in: 12 });
    v.wait(12);
    v.errands.keep();
    // And then he goes on in the first one, where he has carried a letter meanwhile.
    old.errands.book.times.letter = 1;
    old.errands.book.pelle.trapporna = { won: 0, lost: 2, day: 1 };
    old.errands.book.later.push({ who: "gun", text: "Hm.", in: 12 });
    old.wait(12);
    old.errands.keep();
    const book = parseBook(local.getItem("hugoslekstuga:dyning:errands"));
    expect(book).toMatchObject({ day: 5, times: { wax: 3, buns: 1, letter: 1 }, last: { wax: 5, buns: 2 }, proofs: 2, crate: 4 });
    expect(book.pelle.trapporna).toEqual({ won: 2, lost: 2, day: 4 });
    // What stands there and is no book is nothing to meet.
    local.setItem("hugoslekstuga:dyning:errands", "{");
    old.errands.book.later.push({ who: "gun", text: "Hm.", in: 12 });
    old.wait(12);
    old.errands.keep();
    expect(parseBook(local.getItem("hugoslekstuga:dyning:errands")).times).toEqual({ letter: 1 });
  });

  it("survives whatever somebody has written into it", () => {
    for (const raw of [null, "", "{", "[]", "7", '{"v":2}', '{"v":1}']) expect(parseBook(raw)).toEqual(newBook());
    const odd = parseBook(JSON.stringify({ v: 1, day: "x", now: { id: "money", left: 1e9 }, times: { wax: -4, buns: 2.7, cake: 9 }, later: [{ who: "nobody", text: "x" }, 4, { who: "gun", text: "x".repeat(400) }], cat: { p: [1, 2] }, finds: "all", pelle: { a: 3, taken: { won: "7" } } }));
    expect(odd).toEqual({ ...newBook(), times: { buns: 2 }, pelle: { taken: { won: 0, lost: 0, day: 0 } } });
    // What nobody can be in the middle of would never end, and nobody else would ask him for anything.
    for (const id of ["proof", "noon", "twins"]) expect(parseBook(JSON.stringify({ v: 1, now: { id, step: 0, left: 1 } })).now, id).toBeNull();
    expect(parseBook(JSON.stringify({ v: 1, now: { id: "cap", step: 7, left: 2, secs: 3, hurt: 0 } })).now).toEqual({ id: "cap", step: 1, left: 2, secs: 3, hurt: 0 });
  });
});

// ---------------------------------------------------------------- on the island as it is

const LAND = process.env.DYNING_LAND ?? join(__dirname, "../../public/dyning/land.v1.bin");
describe.skipIf(!existsSync(LAND))("the island itself", () => {
  let solid: Solid;
  let ground: (x: number, z: number) => number;
  const spot = (id: string): Spot | undefined => solid.land.spots.find((s) => s.id === id);
  const t = makeTouch();
  /** How far under a point there is something to stand on, m; null when there is nothing near. */
  const under = (p: V3, up = 0.6, down = 2.2): number | null => (solid.floor(p[0], p[1] + up, p[2], down, t) ? p[1] - t.p[1] : null);
  beforeAll(async () => {
    const survey = surveyOf(await unpackWorld(Uint8Array.from(readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"))).buffer));
    ground = survey.groundAt;
    solid = createSolid(await unpackLand(Uint8Array.from(readFileSync(LAND)).buffer), ground, groundFabric(survey));
  });

  it("has both ends of everything", () => {
    for (const c of CARRIES) for (const id of [c.from, c.to]) expect(spot(id), `${c.id}: ${id}`).toBeDefined();
    for (const id of [CAP.from, CAT.from, DENNIS.from, TWINS.from, NOON.seat, NOON.bell]) expect(spot(id), id).toBeDefined();
  });

  it("whoever wants something is there to want it, some hours of the day; and he who is to have it", () => {
    const people = createPeople(solid.land, { ground, solid });
    const hours = Array.from({ length: 26 }, (_, i) => 0.28 + i * 0.02);
    const up = (id: string): number => hours.filter((d) => people.due(id, d)).length;
    for (const c of CARRIES) {
      expect(up(c.from), `${c.id}: ${c.from}`).toBeGreaterThan(6);
      // Where nobody is, it is put down with the money under the stone. Both of them at once must be possible, though.
      if (spot(c.to)!.k === "talk") expect(hours.filter((d) => people.due(c.from, d) && people.due(c.to, Math.min(0.8, d + 0.05))).length, `${c.id}: ${c.to}`).toBeGreaterThan(2);
    }
    for (const id of [CAP.from, CAT.from, DENNIS.from, TWINS.from]) expect(up(id), id).toBeGreaterThan(6);
    // At ten to twelve he sits where he always sits.
    expect(people.due(NOON.seat, 0.45)).toBe(true);
  });

  it("what is hung up at the captain's when he has gone home is on his bench", () => {
    const hit = makeTouch();
    const door = spot(CAP.from)!.p;
    for (const f of CAP.finds) {
      const [x, y, z] = f.bench.p;
      expect(Math.hypot(x - door[0], z - door[2]), f.id).toBeLessThan(2.5);
      // The cap goes over the corner of the back, the rest stands on the seat.
      expect(solid.floor(x, y + 0.3, z, 0.6, hit), f.id).toBeTruthy();
      expect(hit.p[1] - y, f.id).toBeCloseTo(f.id === "cap" ? 0.03 : 0, 1);
      expect(hit.p[1] - door[1], f.id).toBeGreaterThan(f.id === "cap" ? 0.75 : 0.4);
    }
  });

  it("what the captain left on board stands on something, and his cap hangs on the wheel", () => {
    // How far under each of them it is, m: the wheel's foot, the barrel, the chair, and the rim of the tub the duck sits on the bottom of.
    const over: Record<string, readonly [number, number]> = { cap: [0.5, 0.8], mug: [-0.06, 0.02], log: [-0.06, 0.02], duck: [-0.45, -0.38] };
    for (const f of CAP.finds) {
      const d = under(f.p);
      expect(d, f.id).not.toBeNull();
      expect(d!, f.id).toBeGreaterThan(over[f.id][0]);
      expect(d!, f.id).toBeLessThan(over[f.id][1]);
    }
  });

  it("nobody else has his place where one of them lies, unless it is kept free for it", () => {
    for (const f of CAP.finds) {
      const there = solid.land.spots.filter((s) => wayOf(s.k, s.id, s.note) && Math.hypot(s.p[0] - f.p[0], s.p[1] - f.p[1], s.p[2] - f.p[2]) < 1).map((s) => s.id);
      expect(there, f.id).toEqual(f.seat ? [f.seat] : []);
    }
    // And while it is, nobody is there at any hour.
    const people = createPeople(solid.land, { ground, solid });
    const hours = Array.from({ length: 48 }, (_, i) => i / 48);
    const busy = (id: string): number => hours.filter((d) => people.due(id, d)).length;
    const seats = CAP.finds.flatMap((f) => f.seat ?? []);
    expect(seats.map(busy).every((n) => n > 0)).toBe(true);
    people.elsewhere = new Set(seats);
    expect(seats.map(busy)).toEqual([0, 0]);
  });

  it("Skorpan sits on something, wherever she sits", () => {
    for (const r of CAT.roofs) {
      const d = under(r.p);
      expect(d, r.where).not.toBeNull();
      expect(Math.abs(d!), r.where).toBeLessThan(0.7);
    }
  });

  it("Skorpan is never left where nobody gets to her: a book that says so has her back on her roof", () => {
    const left = (p: V3): V3 | null => visit({ isle: solid, level: 0, local: known(1, { now: { id: "cat", step: 0, left: 1, secs: 0, hurt: 0 }, cat: { p, yaw: 0 } }) }).errands.book.cat?.p ?? null;
    // In the street, on the pier and on a roof she may stay.
    for (const id of ["prata-tvatt", "kallbad-5", "torn-prat"]) {
      const { p } = spot(id)!;
      const q = left(p);
      expect(q, id).not.toBeNull();
      expect(Math.hypot(q![0] - p[0], q![1] - p[1], q![2] - p[2]), id).toBeLessThan(0.3);
    }
    // Under the sea, where she was for everybody who had loaded the page with her in the bag; out at sea; in the air.
    expect(left([0, -1.154, 0])).toBeNull();
    expect(left([900, 0.5, 900])).toBeNull();
    const [x, y, z] = spot("prata-tvatt")!.p;
    expect(left([x, y + 6, z])).toBeNull();
    // And in the wall of the laundry.
    expect(solid.ray([x, y + 0.4, z], [0, 0, -1], 12, t)).toBe(true);
    expect(left([x, y, t.p[2] - 0.1])).toBeNull();
  });

  it("every crate stands at the top of something, and what falls out of it goes down that", () => {
    for (const c of ORANGES.crates) {
      const d = under(c.p);
      expect(d, `${c.p}`).not.toBeNull();
      const fruit = createOranges(solid, () => 0);
      fruit.spill([c.p[0], c.p[1] - d!, c.p[2]], c.yaw, 3);
      for (let i = 0; i < 120 * 30 && fruit.busy; i++) fruit.step(1 / 120, null, 1);
      const down = fruit.list.map((o) => c.p[1] - d! - o.p[1]);
      expect(down.reduce((a, b) => a + b, 0) / down.length, `${c.p}`).toBeGreaterThan(3);
    }
  });

  it("Pelle's laps begin at the flags and end at the last hoop, with something to stand on", () => {
    for (const [id, lap] of Object.entries(LAPS)) {
      const route = solid.land.routes.find((r) => r.id === id);
      expect(route, id).toBeDefined();
      const way = unpackTrack(lap.track)!;
      const [first, last] = [way[0].p, way[way.length - 1].p];
      const { start: flag, gates } = route!;
      const hoop = gates[gates.length - 1];
      expect(Math.hypot(first[0] - flag[0], first[1] - flag[1], first[2] - flag[2]), `${id}, flag`).toBeLessThan(1.5);
      expect(Math.hypot(last[0] - hoop[0], last[2] - hoop[2]), `${id}, hoop`).toBeLessThan(hoop[3] + 1.5);
      while (way[way.length - 1].move === "air") way.pop();
      expect(Math.abs(under(way[way.length - 1].p) ?? 9), `${id}, floor`).toBeLessThan(0.5);
    }
  });
});
