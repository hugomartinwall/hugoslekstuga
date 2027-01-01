import { describe, expect, it } from "vitest";
import { rideFacts } from "../../lib/dyning/content/copy";
import { WARDROBE } from "../../lib/dyning/content/wardrobe";
import { better, createStore, KEY, meetLives, noSave, parseLife, parseSave, type StorageLike } from "../../lib/dyning/save";
import { newLife } from "../../lib/dyning/sim/afoot";
import { createPurse } from "../../lib/dyning/sim/life/purse";
import type { DyningSave, Life, RideResult } from "../../lib/dyning/types";

/**
 * What the game keeps on the device: a few keys behind lib/dyning/save.ts,
 * over storages handed in here. Nothing in it may ever be lost by a second
 * tab, a storage that is blocked, or a record somebody has written in.
 */

class Memory implements StorageLike {
  readonly map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, value);
  }
}

/** As a private window's, or a full one's. */
class Blocked implements StorageLike {
  getItem(): string | null {
    throw new Error("SecurityError");
  }
  setItem(): void {
    throw new Error("QuotaExceededError");
  }
}

const ride = (part: Partial<RideResult> = {}): RideResult => ({
  break: "langdans", score: 5.21, seconds: 30, height: 4.8, topSpeed: 15.2, barrel: 1.4, metres: 320, tricks: [], made: true, best: [], ...part,
});

describe("the keys", () => {
  it("are the game's own, under the site's namespace", () => {
    expect(KEY).toEqual({
      save: "hugoslekstuga:dyning:save",
      life: "hugoslekstuga:dyning:life",
      muted: "hugoslekstuga:dyning:muted",
      music: "hugoslekstuga:dyning:music",
      motion: "hugoslekstuga:dyning:motion",
      quality: "hugoslekstuga:dyning:quality",
      hands: "hugoslekstuga:dyning:hands",
      errands: "hugoslekstuga:dyning:errands",
      racks: "hugoslekstuga:dyning:racks",
    });
  });

  it("nothing is read or written before it is asked for", () => {
    let calls = 0;
    createStore({
      getItem: () => (calls++, null),
      setItem: () => void calls++,
    });
    expect(calls).toBe(0);
  });
});

describe("the record", () => {
  it("is empty to begin with", () => {
    expect(createStore(new Memory()).readSave()).toEqual({ v: 1, breaks: {}, floats: [], places: [], rides: 0, taught: [] });
  });

  it("comes back as it was written", () => {
    const local = new Memory();
    const a = createStore(local);
    a.rideEnded(ride());
    a.rideEnded(ride({ break: "mormor", score: 8.4, height: 12.1 }));
    a.rideEnded(ride({ break: null }));
    a.floatFound(7);
    a.floatFound(3);
    a.placeSeen("bryggan");
    const kept = a.learned("steer");
    expect(kept).toEqual({
      v: 1,
      breaks: {
        langdans: { score: 5.21, height: 4.8, speed: 15.2, barrel: 1.4, metres: 320, rides: 1 },
        mormor: { score: 8.4, height: 12.1, speed: 15.2, barrel: 1.4, metres: 320, rides: 1 },
      },
      floats: [3, 7],
      places: ["bryggan"],
      rides: 3,
      taught: ["steer"],
    });
    expect(createStore(local).readSave()).toEqual(kept);
    expect([...local.map.keys()]).toEqual([KEY.save]);
  });

  it("keeps the best of each thing by itself, and says which were beaten", () => {
    const s = createStore(new Memory());
    // The first of anything is a first of everything: only the score is news.
    expect(s.rideEnded(ride()).best).toEqual(["score"]);
    expect(s.rideEnded(ride({ score: 4, height: 6 })).best).toEqual(["height"]);
    expect(s.rideEnded(ride({ score: 5.21, topSpeed: 15.2, height: 6 })).best).toEqual([]);
    const last = s.rideEnded(ride({ score: 9.1, height: 3, topSpeed: 18, barrel: 6.2, metres: 900 }));
    expect(last.best).toEqual(["score", "speed", "barrel", "metres"]);
    expect(last.save.breaks.langdans).toEqual({ score: 9.1, height: 6, speed: 18, barrel: 6.2, metres: 900, rides: 4 });
    // Out on the open sea there is nothing to beat.
    expect(s.rideEnded(ride({ break: null, score: 10 })).best).toEqual([]);
  });

  it("calls nothing a record that cannot be read off the card, and keeps it all the same", () => {
    const s = createStore(new Memory());
    s.rideEnded(ride({ barrel: 0 }));
    const inside = (r: RideResult): boolean => rideFacts(r).some((f) => f.of === "seconds inside");
    // A look into the tube, and no figure on the card speaks of it.
    for (const [barrel, told] of [[0.08, false], [0.5, false], [0.7, true], [0.72, false], [0.83, true]] as const) {
      const r = ride({ barrel });
      expect(s.rideEnded(r).best, `${barrel}`).toEqual(told ? ["barrel"] : []);
      expect(told && !inside(r), `${barrel}`).toBe(false);
    }
    expect(s.readSave().breaks.langdans!.barrel).toBe(0.83);
    // 4.8 metres and 4.8 metres, 55 km/h and 55 km/h, and a step further out.
    expect(s.rideEnded(ride({ barrel: 0, height: 4.83, topSpeed: 15.3, metres: 320.3 })).best).toEqual([]);
    expect(s.rideEnded(ride({ barrel: 0, height: 4.93, topSpeed: 15.6, metres: 324 })).best).toEqual(["height", "speed", "metres"]);
  });

  it("calls nothing a record that an earlier card has shown already, however it is rounded there", () => {
    // From ten metres on the card writes whole ones.
    const big = createStore(new Memory());
    big.rideEnded(ride({ height: 13.85 }));
    expect(big.rideEnded(ride({ height: 14.02 })).best).toEqual([]);
    expect(big.rideEnded(ride({ height: 14.5 })).best).toEqual(["height"]);
    // Half a second inside was kept, and no card has spoken of it.
    const tube = createStore(new Memory());
    tube.rideEnded(ride({ barrel: 0.58 }));
    expect(tube.rideEnded(ride({ barrel: 0.62 })).best).toEqual(["barrel"]);
    // And whatever lies near a rounding: what is kept has two decimals, and the card was written from all of them.
    let at = 7;
    const dice = (): number => (at = (at * 16807) % 2147483647) / 2147483647;
    const KINDS = [["height", "metre wave"], ["speed", "km/h"], ["barrel", "seconds inside"]] as const;
    for (let who = 0; who < 300; who++) {
      const s = createStore(new Memory());
      const shown = { height: 0, speed: 0, barrel: 0 };
      const about = 2 + dice() * 12;
      for (let n = 0; n < 12; n++) {
        const r = ride({ height: about + dice() * 0.6, topSpeed: 14 + dice(), barrel: dice() * 1.2 });
        const { best } = s.rideEnded(r);
        for (const [k, of] of KINDS) {
          const now = Number(rideFacts(r).find((f) => f.of === of)?.figure ?? 0);
          if (n > 0 && best.includes(k)) expect(now, `${k} ${JSON.stringify(r)}`).toBeGreaterThan(shown[k]);
          // And what is better by more than one step of the card is never kept in silence.
          const step = k === "speed" || now >= 10 ? 1 : 0.1;
          if (n > 0 && !best.includes(k)) expect(now - shown[k], `${k} ${JSON.stringify(r)}`).toBeLessThan(k === "barrel" && shown.barrel === 0 ? 0.65 : step * 1.5);
          shown[k] = Math.max(shown[k], now);
        }
      }
    }
  });

  it("does not count a float or a place twice", () => {
    const s = createStore(new Memory());
    s.floatFound(4);
    s.floatFound(4);
    s.placeSeen("fyren");
    s.placeSeen("fyren");
    s.learned("carve");
    const { floats, places, taught } = s.learned("carve");
    expect({ floats, places, taught }).toEqual({ floats: [4], places: ["fyren"], taught: ["carve"] });
  });

  it("two tabs meet in the better of each", () => {
    const local = new Memory();
    const a = createStore(local);
    const b = createStore(local);
    a.readSave();
    b.readSave();
    a.rideEnded(ride({ score: 7, height: 4 }));
    a.floatFound(1);
    b.rideEnded(ride({ score: 6, height: 5 }));
    b.floatFound(2);
    b.placeSeen("grytan");
    const kept = a.readSave();
    expect(kept.breaks.langdans).toMatchObject({ score: 7, height: 5, rides: 2 });
    expect(kept.floats).toEqual([1, 2]);
    expect(kept.places).toEqual(["grytan"]);
    expect(kept.rides).toBe(2);
  });

  it("a storage that was emptied meanwhile takes nothing away from a tab that is open", () => {
    const local = new Memory();
    const s = createStore(local);
    s.floatFound(5);
    local.map.clear();
    expect(s.readSave().floats).toEqual([5]);
    s.floatFound(6);
    expect(createStore(local).readSave().floats).toEqual([5, 6]);
  });

  it("hands out copies: nobody writes in it by accident", () => {
    const s = createStore(new Memory());
    s.rideEnded(ride());
    const one = s.readSave();
    one.floats.push(99);
    one.breaks.langdans!.score = 10;
    expect(s.readSave().floats).toEqual([]);
    expect(s.readSave().breaks.langdans!.score).toBe(5.21);
    expect(noSave()).not.toBe(noSave());
  });

  it("merging is the same both ways round, and with itself", () => {
    const a: DyningSave = { ...noSave(), breaks: { plask: { score: 3, height: 2, speed: 9, barrel: 0, metres: 40, rides: 2 } }, floats: [9, 1], rides: 4, taught: ["go"] };
    const b: DyningSave = { ...noSave(), breaks: { plask: { score: 2, height: 3, speed: 8, barrel: 1, metres: 60, rides: 1 }, strupen: { score: 9, height: 6, speed: 16, barrel: 5, metres: 90, rides: 1 } }, floats: [1, 2], rides: 2, taught: ["map"] };
    const ab = better(a, b);
    const ba = better(b, a);
    expect(ab.breaks).toEqual(ba.breaks);
    expect(ab.floats).toEqual([1, 2, 9]);
    expect([...ab.taught].sort()).toEqual([...ba.taught].sort());
    expect(better(ab, ab)).toEqual(ab);
    expect(ab.breaks.plask).toEqual({ score: 3, height: 3, speed: 9, barrel: 1, metres: 60, rides: 2 });
  });
});

describe("a record somebody has been in", () => {
  it("anything that is not a record is none", () => {
    for (const raw of [null, "", "{", "null", "7", '"hej"', "[]", "{}", '{"v":2,"rides":9}', '{"v":"1"}']) expect(parseSave(raw)).toEqual(noSave());
  });

  it("what cannot be read is left out, and the rest is kept", () => {
    const raw = JSON.stringify({
      v: 1,
      rides: -4,
      floats: [3, "4", 5.5, -1, 1e9, null, 3, 8],
      places: ["fyren", 7, "", "x".repeat(400), "fyren"],
      taught: { steer: true },
      breaks: {
        langdans: { score: 99, height: "tall", speed: null, barrel: 2.123456, metres: 200, rides: 3 },
        strupen: "deep",
        mormor: { score: 6, height: 11, speed: 20, barrel: 0, metres: 300 },
        atlantis: { score: 10, rides: 1 },
      },
    });
    expect(parseSave(raw)).toEqual({
      v: 1,
      rides: 0,
      floats: [3, 8],
      places: ["fyren"],
      taught: [],
      breaks: {
        langdans: { score: 10, height: 0, speed: 0, barrel: 2.12, metres: 200, rides: 3 },
        mormor: { score: 6, height: 11, speed: 20, barrel: 0, metres: 300, rides: 1 },
      },
    });
  });

  it("is played on from, and is whole again the first time it is written", () => {
    const local = new Memory();
    local.setItem(KEY.save, '{"v":1,"floats":"all of them","breaks":{"plask":{"score":4,"rides":1}}}');
    const s = createStore(local);
    s.floatFound(2);
    expect(JSON.parse(local.getItem(KEY.save)!)).toEqual({
      v: 1, breaks: { plask: { score: 4, height: 0, speed: 0, barrel: 0, metres: 0, rides: 1 } }, floats: [2], places: [], rides: 0, taught: [],
    });
  });

  it("takes nothing in that is not a number from a ride either", () => {
    const s = createStore(new Memory());
    const { save } = s.rideEnded(ride({ score: NaN, height: Infinity, topSpeed: -3 }));
    expect(save.breaks.langdans).toEqual({ score: 0, height: 0, speed: 0, barrel: 1.4, metres: 320, rides: 1 });
  });
});

// ---------------------------------------------------------------- the land's half

const rich = (part: Partial<Life>): Life => ({ ...newLife(), ...part });

describe("his life on land", () => {
  it("is somebody who has just come, until there is something to keep", () => {
    const s = createStore(new Memory());
    expect(s.readLife()).toEqual({
      money: 0, earned: 0, boards: ["gamla"], board: "gamla", owns: ["shorts", "linne"],
      wears: { hair: "surf", dye: "#c79a5a", top: "linne", legs: "shorts", feet: null, head: null, eyes: null }, routes: {}, done: [],
    });
    // What he comes in is in the wardrobe, and costs nothing.
    const { top, legs } = s.readLife().wears;
    for (const id of [top, legs]) expect(WARDROBE.find((w) => w.id === id)?.price).toBe(0);
  });

  it("comes back as it was written", () => {
    const local = new Memory();
    const life = rich({
      money: 412, earned: 2312, boards: ["gamla", "sillen"], board: "sillen", owns: ["shorts", "linne", "keps"],
      wears: { hair: "kort", dye: "#3f8f96", top: null, legs: "shorts", feet: null, head: "keps", eyes: null },
      routes: { taken: { best: 48.23, medal: "silver", runs: 3 } }, done: ["ashore", "float:3"],
    });
    expect(createStore(local).keepLife(life)).toEqual(life);
    expect(createStore(local).readLife()).toEqual(life);
    expect([...local.map.keys()]).toEqual([KEY.life]);
  });

  it("touches nothing of the record of the sea, and that nothing of it: no float and no best is lost on the way ashore", () => {
    const local = new Memory();
    // As the page wrote it before there was any land.
    const old = '{"v":1,"breaks":{"langdans":{"score":7.31,"height":5.2,"speed":16,"barrel":2.1,"metres":410,"rides":19}},"floats":[0,4,17],"places":["fyren"],"rides":31,"taught":["steer","carve"]}';
    local.setItem(KEY.save, old);
    const s = createStore(local);
    expect(s.readLife()).toEqual(newLife());
    s.keepLife(rich({ money: 300, earned: 300, done: ["float:0", "float:4", "float:17"] }));
    expect(local.getItem(KEY.save)).toBe(old);
    expect(s.readSave()).toEqual(parseSave(old));
    // And a page from before, still open in another tab, writes its own again without a word about money.
    s.floatFound(5);
    expect(createStore(local).readLife().money).toBe(300);
    expect(createStore(local).readSave()).toMatchObject({ floats: [0, 4, 5, 17], rides: 31 });
  });

  it("two tabs that earn and spend at once end up with one honest sum", () => {
    const local = new Memory();
    createStore(local).keepLife(rich({ money: 1000, earned: 1000 }));
    const a = createStore(local);
    const b = createStore(local);
    let la = a.readLife();
    let lb = b.readLife();
    // The one surfs, the other goes to the shop.
    la = a.keepLife({ ...la, money: la.money + 400, earned: la.earned + 400, done: ["ashore"] });
    lb = b.keepLife({ ...lb, money: lb.money - 900, boards: [...lb.boards, "bordet"], board: "bordet" });
    expect(lb).toMatchObject({ money: 500, earned: 1400, boards: ["gamla", "bordet"], done: ["ashore"] });
    la = a.keepLife({ ...la, money: la.money + 50, earned: la.earned + 50 });
    expect(la).toMatchObject({ money: 550, earned: 1450, boards: ["gamla", "bordet"], board: "gamla" });
    expect(createStore(local).readLife().money).toBe(550);
  });

  it("a tab that only looks again finds what the other has bought and paid, and writes nothing down for it; what it has made itself is not lost by that", () => {
    const local = new Memory();
    createStore(local).keepLife({ ...newLife(), money: 2500, earned: 2500 });
    const here = createPurse(createStore(local));
    const there = createPurse(createStore(local));
    there.spend(1900);
    there.change({ boards: ["gamla", "sillen"], board: "sillen" });
    there.once("float:3");
    there.keep(true);
    const stood = local.getItem(KEY.life);
    here.meet();
    expect(here.life).toMatchObject({ money: 600, earned: 2500, boards: ["gamla", "sillen"], board: "gamla" });
    expect(here.once("float:3")).toBe(false);
    expect(local.getItem(KEY.life)).toBe(stood);
    // And both go on. Each of them looks when it likes, and as often.
    for (let i = 0; i < 3; i++) {
      here.pocket(40);
      there.pocket(25);
      there.keep(true);
      here.meet();
      here.meet();
      here.spend(10);
      here.keep(true);
      there.meet();
    }
    for (const p of [here, there]) expect(p.life).toMatchObject({ money: 600 + 3 * 55, earned: 2500 + 3 * 65 });
    expect(parseLife(local.getItem(KEY.life))).toMatchObject({ money: 600 + 3 * 55, earned: 2500 + 3 * 65 });
  });

  it("the best of each route is kept, whoever ran it, and every run counts once", () => {
    const was = rich({ routes: { taken: { best: 60, medal: "bronze", runs: 2 } } });
    const disk = rich({ routes: { taken: { best: 50, medal: "silver", runs: 3 }, bryggan: { best: 30, medal: null, runs: 1 } } });
    const now = rich({ routes: { taken: { best: 44, medal: "gold", runs: 4 } } });
    expect(meetLives(disk, was, now).routes).toEqual({ taken: { best: 44, medal: "gold", runs: 5 }, bryggan: { best: 30, medal: null, runs: 1 } });
    // With itself it is itself.
    expect(meetLives(now, now, now)).toEqual(now);
  });

  it("a storage that was emptied meanwhile does not empty his pockets", () => {
    const local = new Memory();
    const s = createStore(local);
    let life = s.keepLife(rich({ money: 700, earned: 900, boards: ["gamla", "lagom"], done: ["ashore"] }));
    local.map.clear();
    life = s.keepLife({ ...life, money: life.money + 5, earned: life.earned + 5 });
    expect(life).toMatchObject({ money: 705, earned: 905, boards: ["gamla", "lagom"], done: ["ashore"] });
  });

  it("anything that is not a life is none, and what can be read of a broken one is kept", () => {
    for (const raw of [null, "", "{", "null", "7", "[]", "{}", '{"v":2,"money":9}']) expect(parseLife(raw)).toEqual(newLife());
    const raw = JSON.stringify({
      v: 1, money: 1e30, earned: "all of it", boards: ["lagom", "titanic", 4, "bordet", "lagom"], board: "guldfisken", owns: ["keps", 7, "keps"],
      wears: { hair: 3, dye: "red", top: null, legs: null, feet: "sneakers", head: ["keps"] },
      routes: { taken: { best: 41.234, medal: "platinum", runs: 0 }, "": { best: 3 }, broken: "yes" }, done: "everything",
    });
    expect(parseLife(raw)).toEqual({
      money: 1e9, earned: 1e9, boards: ["gamla", "bordet", "lagom"], board: "gamla", owns: ["shorts", "linne", "keps"],
      wears: { hair: "surf", dye: "#c79a5a", top: null, legs: "shorts", feet: "sneakers", head: null, eyes: null },
      routes: { taken: { best: 41.23, medal: null, runs: 1 } }, done: [],
    });
  });

  it("is written when it is worth keeping, and not every time he picks up a coin", () => {
    const local = new Memory();
    let writes = 0;
    const purse = createPurse(createStore({ getItem: (k) => local.getItem(k), setItem: (k, v) => (writes++, local.setItem(k, v)) }));
    for (let i = 0; i < 10 * 120; i++) {
      if (i % 30 === 0) purse.pocket(5);
      purse.step(1 / 120, []);
      purse.keep();
    }
    // Forty coins in ten seconds: a write every other second.
    expect(writes).toBeGreaterThan(3);
    expect(writes).toBeLessThanOrEqual(5);
    const before = writes;
    for (let i = 0; i < 10 * 120; i++) {
      purse.step(1 / 120, []);
      purse.keep();
    }
    expect(writes - before).toBeLessThanOrEqual(1);
    purse.pocket(5);
    purse.keep(true);
    expect(createStore(local).readLife().money).toBe(purse.life.money);
    expect(purse.life.money).toBe(41 * 5);
  });

  it("keeps the way of his best run of each route, one key each, and nothing that is too big to be one", () => {
    const local = new Memory();
    const s = createStore(local);
    expect(s.readGhost("taken")).toBeNull();
    s.writeGhost("taken", "1ABC");
    s.writeGhost("bryggan", "1" + "A".repeat(200_000));
    expect(createStore(local).readGhost("taken")).toBe("1ABC");
    expect(createStore(local).readGhost("bryggan")).toBeNull();
    expect([...local.map.keys()]).toEqual(["hugoslekstuga:dyning:ghost:taken"]);
  });

  it("keeps which board stands in which rack at home, and of what is no board of his shop it makes an empty one", () => {
    const local = new Memory();
    const s = createStore(local);
    expect(s.readRacks()).toEqual([]);
    s.writeRacks(["sillen", null, "gamla"]);
    expect(createStore(local).readRacks()).toEqual(["sillen", null, "gamla"]);
    expect([...local.map.keys()]).toEqual([KEY.racks]);
    const read = (text: string): unknown => {
      local.setItem(KEY.racks, text);
      return createStore(local).readRacks();
    };
    for (const text of ["", "{", "null", "7", "{}", '"sillen"']) expect(read(text), text).toEqual([]);
    // One of them cannot stand in two racks.
    expect(read('[1,"sillen",{},"planka","sillen",["gamla"],null,"gamla"]')).toEqual([null, "sillen", null, null, null, null, null, "gamla"]);
  });
});

/** One with so much room in it, and no more. */
class Small extends Memory {
  constructor(readonly room: number) {
    super();
  }
  override setItem(key: string, value: string): void {
    let all = key.length + value.length;
    for (const [k, v] of this.map) if (k !== key) all += k.length + v.length;
    if (all > this.room) throw new Error("QuotaExceededError");
    super.setItem(key, value);
  }
}

describe("a storage that says no", () => {
  it("when it is full has room for what he has and what he has done: a picture goes for it, and no more than are in the way", () => {
    const picture = `data:image/jpeg;base64,${"x".repeat(50_000)}`;
    const disk = new Small(100_600);
    const store = createStore(disk);
    store.writePhoto("plask", picture);
    store.writePhoto("langdans", picture);
    store.keepLife({ ...store.readLife(), money: 1200, earned: 1200, done: Array.from({ length: 40 }, (_, i) => `coins:somewhere-${i}`) });
    store.floatFound(7);
    store.writeErrands(JSON.stringify({ v: 1, day: 3 }));
    expect(parseLife(disk.getItem(KEY.life)).money).toBe(1200);
    expect(parseSave(disk.getItem(KEY.save)).floats).toEqual([7]);
    expect(disk.getItem(KEY.errands)).toContain('"day":3');
    // He sees both for as long as he plays, and one of them tomorrow.
    expect(Object.keys(store.readPhotos()).sort()).toEqual(["langdans", "plask"]);
    expect(Object.keys(createStore(disk).readPhotos())).toEqual(["langdans"]);
  });

  it("when it can be read and not written in any more, what he has paid stays paid", () => {
    const disk = new Memory();
    createStore(disk).keepLife(rich({ money: 9010, earned: 9010 }));
    disk.setItem = () => {
      throw new Error("QuotaExceededError");
    };
    const store = createStore(disk);
    const buys = (life: Life, id: "bordet" | "sillen", price: number): Life => store.keepLife({ ...life, money: life.money - price, boards: [...life.boards, id], board: id });
    let life = buys(store.readLife(), "bordet", 900);
    expect(life).toMatchObject({ money: 8110, earned: 9010 });
    // The tab was away for a moment, and what stands on the device is still what he had before.
    expect(store.readLife().money).toBe(8110);
    life = buys(life, "sillen", 1900);
    expect(life).toMatchObject({ money: 6210, earned: 9010 });
    life = store.keepLife({ ...life, money: life.money + 1, earned: life.earned + 1 });
    expect(life).toMatchObject({ money: 6211, earned: 9011, board: "sillen" });
    expect(life.boards).toEqual(expect.arrayContaining(["bordet", "sillen"]));
  });

  it.each([["blocked", new Blocked()], ["none at all", null]])("%s: the game plays from memory and says nothing", (_, local) => {
    const s = createStore(local);
    expect(s.readSave()).toEqual(noSave());
    s.rideEnded(ride());
    s.floatFound(1);
    expect(s.readSave()).toMatchObject({ rides: 1, floats: [1] });
    s.writeMuted(true);
    s.writeMusic(false);
    s.writeMotion("on");
    s.writeQuality("low");
    s.writeHands({ latch: true, lefty: true, sense: 2, flip: false });
    s.writeGhost("taken", "1ABC");
    expect([s.readMuted(), s.readMusic(), s.readMotion(), s.readQuality()]).toEqual([true, false, "on", "low"]);
    expect(s.readHands()).toEqual({ latch: true, lefty: true, sense: 2, flip: false });
    expect(s.readGhost("taken")).toBe("1ABC");
    expect(s.readErrands()).toBeNull();
    s.writeErrands('{"v":1}');
    expect(s.readErrands()).toBe('{"v":1}');
    s.writeRacks([null, "gamla"]);
    expect(s.readRacks()).toEqual([null, "gamla"]);
    const life = s.keepLife({ ...s.readLife(), money: 60, earned: 60 });
    expect(s.keepLife({ ...life, money: 20 })).toMatchObject({ money: 20, earned: 60 });
  });
});

describe("the settings", () => {
  it("are what a new visitor gets, until they are set", () => {
    const s = createStore(new Memory());
    expect([s.readMuted(), s.readMusic(), s.readMotion(), s.readQuality()]).toEqual([false, true, "auto", "auto"]);
  });

  it("come back in another tab", () => {
    const local = new Memory();
    const a = createStore(local);
    a.writeMuted(true);
    a.writeMusic(false);
    a.writeMotion("off");
    a.writeQuality("high");
    a.writeHands({ latch: true, lefty: false, sense: 9, flip: true });
    a.writeErrands('{"v":1,"day":2}');
    const b = createStore(local);
    // Who wants what from him is not a setting, but it is kept in the same way: as it was written.
    expect(b.readErrands()).toBe('{"v":1,"day":2}');
    expect([b.readMuted(), b.readMusic(), b.readMotion(), b.readQuality()]).toEqual([true, false, "off", "high"]);
    // As quick as it goes, and no quicker.
    expect(b.readHands()).toEqual({ latch: true, lefty: false, sense: 2.5, flip: true });
    expect([...local.map.keys()].sort()).toEqual([KEY.motion, KEY.music, KEY.muted, KEY.quality, KEY.hands, KEY.errands].sort());
  });

  it("and nonsense in them is as good as nothing", () => {
    const local = new Memory();
    for (const k of Object.values(KEY)) local.setItem(k, "banana");
    const s = createStore(local);
    expect([s.readMuted(), s.readMusic(), s.readMotion(), s.readQuality()]).toEqual([false, true, "auto", "auto"]);
    const plain = { latch: false, lefty: false, sense: 1, flip: false };
    expect(s.readHands()).toEqual(plain);
    expect(s.readRacks()).toEqual([]);
    local.setItem(KEY.hands, '{"latch":"yes","sense":null,"flip":true}');
    expect(s.readHands()).toEqual({ ...plain, flip: true });
  });
});
