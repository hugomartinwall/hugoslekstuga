import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import { beginner, hunter, idle } from "../../lib/dyning/bots/bots";
import { makeSight } from "../../lib/dyning/bots/see";
import { ASHORE, HINTS } from "../../lib/dyning/content/copy";
import { CARRIES, DENNIS } from "../../lib/dyning/content/errands";
import { CHATS, KNOCKS, LINES, TOPICS } from "../../lib/dyning/content/feed";
import { PAY } from "../../lib/dyning/content/shop";
import { unpackLand } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import { putRider } from "../../lib/dyning/sim/rider";
import type { Controls, RideEvent } from "../../lib/dyning/types";
import { Memory, sit, standIn, type Opening, type Shown, type Visit } from "./page";

/**
 * What somebody new is told, and when: the rules of the game with the words
 * of the page over them (page.ts), on the island itself. It is not asked
 * what the rules have in mind. It is asked what stood there to be read, for
 * how long, and what he was doing just then.
 */

const FILES = join(__dirname, "../../public/dyning");
const bytes = (name: string): ArrayBuffer => Uint8Array.from(readFileSync(join(FILES, name))).buffer;
/** The words of a hint as they stand on the page: the keys in it are drawn. */
const says = (words: string, hint: string): boolean => {
  const plain = hint.replace(/\s*\[[^\]]*\]\s*/g, " ").trim().split(/\. |, /)[0];
  return words.replace(/\s+/g, " ").includes(plain);
};
const long = (d: Shown): number => d.to - d.from;

// A minute of his life is a second or two here, and on a machine that has other things to do a good deal more.
const PATIENCE = 120_000;

describe.runIf(existsSync(join(FILES, "land.v1.bin")))("somebody new", { timeout: PATIENCE }, () => {
  let sea: Sea;
  let solid: Solid;
  beforeAll(async () => {
    const world = await unpackWorld(bytes("world.v1.bin"));
    const survey = surveyOf(world);
    sea = createSea(world);
    solid = createSolid(await unpackLand(bytes("land.v1.bin")), survey.groundAt, groundFabric(survey));
  }, PATIENCE);
  beforeEach(standIn);
  afterEach(() => {
    vi.unstubAllGlobals();
  });
  const visit = (more: Partial<Opening> = {}): Visit => sit({ sea, solid, ...more });
  /** He is carried there by the map, and it is light again. When that was. */
  const carried = (v: Visit, to: Parameters<Visit["s"]["goTo"]>[0]): number => {
    const { cuts } = v.s;
    v.s.goTo(to);
    expect(v.play(2, () => v.s.cuts > cuts && v.s.hud().veil === 0)).toBe(true);
    return v.s.simTime;
  };

  // ---------------------------------------------------------------- through the door to the town

  describe("who walks into town", () => {
    it("has nothing booked, paid or told while the door is shut, and all of it where he can see it", () => {
      const v = visit();
      v.s.begin("home");
      expect(v.s.mode).toBe("foot");
      expect(v.s.hud()).toMatchObject({ money: 0, hint: null, veil: 0 });
      expect(v.s.save).toMatchObject({ places: [], taught: [], rides: 0 });
      const opens = v.s.simTime;
      v.play(6);
      const [place] = v.all("place");
      expect(place).toMatchObject({ id: "hemma", first: true });
      // The door takes a second and a half to be out of the way.
      expect(place.t - opens).toBeGreaterThan(0.8);
      expect(place.t - opens).toBeLessThan(2);
      const [name] = v.read("card");
      expect(name.words).toContain("Hemma");
      expect(name.from).toBeCloseTo(place.t, 1);
      expect(long(name)).toBeGreaterThan(2.8);
      expect(v.all("money").map((e) => [e.sum, e.for])).toEqual([[PAY.place, "Hemma"]]);
      expect(v.s.life.money).toBe(PAY.place);
      expect(v.s.save.places).toEqual(["hemma"]);
      expect(v.s.save.taught).not.toContain("map");
    });

    it("is not greeted as somebody who has come out of the sea before he has been in it, and is when he has", () => {
      const v = visit();
      const greeted = (): boolean => v.s.feed.some((p) => LINES.some((l) => l.on === "ashore" && l.text === p.text));
      v.s.begin("home");
      expect(v.play(60, greeted)).toBe(false);
      // He knows that there is a town: nobody at sea asks him to come and see it.
      expect(v.s.save.taught).toContain("ashore");
      carried(v, "plask");
      v.play(2);
      expect(v.sail(56, -30, 120)).toBe(true);
      expect(v.play(60, greeted)).toBe(true);
      // What anybody on the beach calls out to him is true for whoever comes down the street as well, and so is what he is answered, over a table or through a door.
      for (const said of [...CARRIES.map((c) => c.call), ...Object.values(CHATS).flat(), ...Object.values(TOPICS).flat(), ...KNOCKS]) expect(said).not.toMatch(/\b(wet|dry)\b/i);
    });

    it("comes to Långdans for the first time when he comes there", () => {
      const v = visit();
      v.s.begin("home");
      v.play(3);
      const there = carried(v, "langdans");
      v.play(3);
      expect(v.all("place").find((e) => e.id === "langdans")).toMatchObject({ first: true });
      const name = v.read("card", there).find((d) => d.words.includes("Långdans"))!;
      expect(long(name)).toBeGreaterThan(2.4);
      expect(v.all("money").filter((e) => e.for === "Långdans").map((e) => e.sum)).toEqual([PAY.place]);
    });

    it("is told how a board is turned when he comes out to the waves for the first time, however long he has been about in town", () => {
      const v = visit();
      v.s.begin("home");
      v.play(70);
      const there = carried(v, "plask");
      v.play(12);
      const steer = v.read("hint", there).find((d) => says(d.words, HINTS.steer.keys))!;
      expect(steer.from - there).toBeLessThan(6);
      expect(long(steer)).toBeGreaterThan(2.4);
    });
  });

  // ---------------------------------------------------------------- the map

  describe("the map", () => {
    /** Somebody who does what he is told, and stays on land: he strolls to and fro before his door. */
    function stroll(v: Visit, seconds: number): void {
      const [x, , z] = v.pos();
      const end = v.s.simTime + seconds;
      for (let i = 0; v.s.simTime < end; i++) {
        v.walk(x + (i % 2 ? 0 : 7), z + (i % 2 ? 0 : -3), 0.8, { run: i % 3 === 2, jump: i % 4 === 1 && v.s.ticks % 160 < 40 });
        v.s.learn("look");
        v.play(1.5);
      }
    }

    it("is not known to somebody who was carried", () => {
      const v = visit();
      for (const to of ["home", "langdans", "shop"] as const) carried(v, to);
      for (const key of ["map", "lost"]) expect(v.s.save.taught, key).not.toContain(key);
    });

    it("is told to whoever stays on land as well, late, in words for somebody on land", () => {
      for (const hands of ["keys", "touch", "pad"] as const) {
        const v = visit({ hands });
        v.s.begin("home");
        const from = v.s.simTime;
        stroll(v, 100);
        const map = v.read("hint").filter((d) => says(d.words, ASHORE.map![hands]));
        expect(map.length, hands).toBeGreaterThan(0);
        expect(map[0].from - from).toBeGreaterThan(38);
        expect(map[0].from - from).toBeLessThan(75);
        expect(long(map[0])).toBeGreaterThan(2.4);
        // What the sea says about it is said at sea.
        expect(v.read("hint").some((d) => says(d.words, HINTS.map[hands]))).toBe(false);
      }
    });

    it("is told to somebody who stands by the water and does not go in, soon after that has been offered him", () => {
      const v = visit();
      v.s.begin("home");
      v.play(3);
      v.walk(-60, -28, 1.5);
      v.play(60);
      const at = (words: string): number => v.read("hint").find((d) => says(d.words, words))?.from ?? Infinity;
      expect(at(HINTS.water.keys)).toBeLessThan(at(ASHORE.map!.keys));
      expect(at(ASHORE.map!.keys)).toBeLessThan(88 + 60);
    });

    it("is one thing to learn, wherever he learned it", () => {
      const v = visit();
      v.s.begin("home");
      v.s.learn("map");
      stroll(v, 100);
      expect(v.read("hint").filter((d) => says(d.words, ASHORE.map!.keys))).toEqual([]);
      expect(v.s.save.taught).toContain("lost");
    });
  });

  // ---------------------------------------------------------------- how long

  describe("the time of a hint", () => {
    it.each([[[390, 844], true], [[844, 390], false]] as const)("on a page of %j under two thumbs stands still while somebody speaks, if that hides it: %s", (size, waits) => {
      const v = visit({ hands: "touch", size });
      carried(v, "shop");
      // Before the notice beside the shop, until he is told of the map there.
      v.walk(27.6, -73.6, 0.4);
      v.yaw = Math.PI;
      expect(v.play(5, () => v.s.hud().prompt?.key === "read", {}, { y: 0.5 })).toBe(true);
      expect(v.play(80, () => says(v.hint(), ASHORE.map!.touch))).toBe(true);
      v.play(1);
      const { act, line } = { act: { act: true }, line: v.root.querySelector(".dy-afoot")! };
      v.play(0.1, undefined, {}, act);
      let [spoken, stood] = [0, 1.1];
      while (v.hint() !== "") {
        v.step();
        const speaks = "data-line" in line.at;
        if (speaks) spoken += 1 / 60;
        if (!speaks || !waits) stood += 1 / 60;
        if (v.hint() !== "") expect(v.s.page?.hint).toBe(!speaks || !waits);
      }
      expect(spoken).toBeGreaterThan(1.5);
      expect(stood).toBeGreaterThan(8.7);
      expect(stood).toBeLessThan(9.3);
    });

    it("stands still while it has stepped back for something else on a small page", () => {
      const v = visit();
      v.s.begin("home");
      expect(v.play(12, () => v.hint() !== "")).toBe(true);
      const hint = v.root.querySelector(".dy-hint")!;
      const since = v.s.simTime;
      v.play(2);
      hint.dataset.back = "tag";
      v.play(4);
      delete hint.dataset.back;
      v.play(14, () => v.hint() === "");
      // Nine seconds to be read, and four in which nobody could.
      expect(v.s.simTime - since).toBeCloseTo(13, 0);
    });

    it("does not begin before it is there: one that something else has the place of is let go in the end, and comes when the place is free", () => {
      const v = visit();
      const map = (): Shown | undefined => v.read("hint").find((d) => says(d.words, ASHORE.map!.keys));
      carried(v, "shop");
      v.walk(27.6, -73.6, 0.4);
      v.yaw = Math.PI;
      // What the key does here stands where a hint would, for as long as he stands here.
      expect(v.play(5, () => v.s.hud().prompt?.key === "read", {}, { y: 0.5 })).toBe(true);
      expect(v.play(80, () => v.s.hud().hint === "map")).toBe(true);
      const since = v.s.simTime;
      expect(v.play(20, () => v.s.hud().hint !== "map")).toBe(true);
      expect(v.s.simTime - since).toBeCloseTo(12, 0);
      expect(map()).toBeUndefined();
      // He goes back to the door, and there he can read it.
      v.walk(19, -76, 0.4);
      expect(v.play(60, () => map() !== undefined)).toBe(true);
      v.play(10);
      expect(long(map()!)).toBeGreaterThan(8.7);
    });
  });

  // ---------------------------------------------------------------- at sea

  describe("on his first waves", () => {
    /** Hands off, for three rides: that is what somebody does who watches. */
    let passive: Visit;
    let rides: { on: number; off: number }[];
    /** Hands that turn him out to sea, and push. */
    const seaward = ({ s }: Visit): Partial<Controls> => {
      const { f } = s.rider;
      return { steer: Math.abs(Math.atan2(f[0], f[2])) > 0.2 ? 0.6 * Math.sign(f[0]) : 0, lean: 0.6 };
    };
    /** And hands that do as they are told: he points the way the waves go, and pushes. */
    const under = makeWater();
    const shoreward = ({ s }: Visit): Partial<Controls> => {
      const { f, a, b } = s.rider;
      sea.state(a, b, s.simTime, under);
      const off = f[0] * under.nz - f[2] * under.nx;
      return { steer: Math.abs(off) < 0.2 && f[0] * under.nx + f[2] * under.nz > 0 ? 0 : Math.sign(off), lean: 1 };
    };
    beforeAll(() => {
      standIn();
      passive = visit();
      passive.play(100, () => passive.all("ride-over").length > 2);
      passive.play(4);
      const off = passive.all("ride-over");
      rides = off.map((e) => ({ on: passive.all("wave-on").filter((w) => w.t < e.t).at(-1)!.t, off: e.t }));
      vi.unstubAllGlobals();
    }, PATIENCE);

    it("he is never asked anywhere while he rides, also not while his board is in the air", () => {
      expect(rides.length).toBeGreaterThan(2);
      for (const key of ["map", "ashore", "shop"] as const) {
        for (const d of passive.read("hint").filter((h) => says(h.words, HINTS[key].keys))) {
          for (const r of rides) expect(d.to < r.on + 0.6 || d.from > r.off, `${key} at ${d.from.toFixed(1)}, a ride from ${r.on.toFixed(1)} to ${r.off.toFixed(1)}`).toBe(true);
        }
      }
    });

    it("he is told of the map after the first of them, with the result beside it, and long enough", () => {
      const [first, second] = rides;
      const map = passive.read("hint").filter((h) => says(h.words, HINTS.map.keys));
      expect(map.length).toBeGreaterThan(0);
      expect(map[0].from).toBeGreaterThan(first.off);
      expect(map[0].to).toBeLessThan(second.on + 0.6);
      expect(long(map[0])).toBeGreaterThan(2.4);
      const card = passive.read("card").find((c) => c.kind === "result")!;
      expect(card.from).toBeLessThan(map[0].from + 1.5);
      expect(card.to).toBeGreaterThan(map[0].from);
    });

    it("the two of them have a place each, and keep it: it stands under the result, which has moved up for it", () => {
      const v = visit();
      const [hint, low] = [".dy-hint", ".dy-low"].map((q) => v.root.querySelector(q)!);
      const under = (): boolean => "data-beside" in hint.at;
      const up = (): boolean => "data-up" in low.at;
      expect(v.play(60, () => v.all("ride-over").length > 0)).toBe(true);
      expect(v.play(6, () => v.hint() !== "")).toBe(true);
      expect(says(v.hint(), HINTS.map.keys)).toBe(true);
      expect(v.card()).not.toBe("");
      expect([under(), up(), low.style["--dy-up"]]).toEqual([true, true, `${hint.offsetHeight}px`]);
      // Whichever of them goes first, the other one stays where it is.
      v.play(20, () => {
        if (v.hint() !== "") expect(under()).toBe(true);
        if (v.card() !== "") expect(up()).toBe(true);
        return v.hint() === "" && v.card() === "";
      });
      v.play(1);
      expect(up()).toBe(false);
      // What is said when nothing else is there has the middle of the page, as ever.
      carried(v, "home");
      expect(v.play(12, () => v.hint() !== "")).toBe(true);
      expect([under(), up()]).toEqual([false, false]);
    });

    it("he reads, and hears, why a fall came to less than what had stood in the corner", () => {
      const v = visit();
      const corner = v.root.querySelector(".dy-score")!;
      let was = 0;
      for (let n = 1; n <= 2; n++) {
        expect(v.play(60, () => (v.s.hud().ride ? ((was = Number(corner.textContent)), false) : v.all("ride-over").length >= n))).toBe(true);
        const { ride } = v.all("ride-over")[n - 1];
        expect(ride.made).toBe(false);
        expect(Math.abs(ride.cut!.from - was)).toBeLessThan(0.1);
        // That figure runs after the real one while he rides. Now it is over, and it is the one the card speaks of.
        expect(Number(corner.textContent)).toBe(ride.cut!.from);
        v.play(1);
        for (const words of [v.card(), v.heard()]) {
          expect(words).toContain(ride.score.toFixed(2));
          expect(words).toContain(`${ride.cut!.from.toFixed(2)}, until`);
        }
      }
    });

    it("what is up when a ride begins and nobody has read comes again after it, and what he has read does not come at once", () => {
      const v = visit();
      const over = (n: number) => () => v.all("ride-over").length >= n;
      v.play(60, over(1));
      // It is up, and he goes somewhere before he can have read it.
      expect(v.play(6, () => says(v.hint(), HINTS.map.keys))).toBe(true);
      expect(v.play(3, () => v.s.rider.mode === "ride")).toBe(true);
      carried(v, "langdans");
      const cut = v.read("hint").at(-1)!;
      expect(says(cut.words, HINTS.map.keys)).toBe(true);
      expect(long(cut)).toBeLessThan(2.4);
      expect(v.play(60, over(2))).toBe(true);
      expect(v.play(6, () => says(v.hint(), HINTS.map.keys))).toBe(true);
    });

    it("he is told to let go while he holds on, and not once he has let go", () => {
      const line = (v: Visit): Shown[] => v.read("hint").filter((h) => says(h.words, HINTS.line.keys));
      const v = visit();
      v.play(3, undefined, { steer: 0.8 });
      expect(v.play(20, () => v.s.hud().ride !== null)).toBe(true);
      v.play(0.8, undefined, { steer: 0.5 });
      v.play(5);
      expect(line(v)).toEqual([]);
      const w = visit();
      w.play(3, undefined, { steer: 0.8 });
      expect(w.play(20, () => w.s.hud().ride !== null)).toBe(true);
      expect(w.play(4, () => line(w).length > 0, { steer: 0.12 + 0.3 })).toBe(true);
    });

    it("and he has the time to read it: it does not flash by before a tube that closes over him two seconds after every take-off", () => {
      const turns = (t: number): number => (t % 3 < 0.5 ? 0.6 : t % 3 > 1.5 && t % 3 < 2 ? -0.6 : 0);
      for (const at of ["strupen", "langdans", "mormor"] as const) {
        for (const time of [20, 88, 150]) {
          const v = visit({ at, time });
          let ride = 0;
          for (let i = 0; i < 60 * 60; i++) {
            ride = v.s.hud().ride ? ride + 1 / 60 : 0;
            v.step({ steer: ride ? turns(ride) : 0 });
          }
          const line = v.read("hint").filter((h) => says(h.words, HINTS.line.keys));
          for (const h of line) expect(long(h), `${at} ${time}`).toBeGreaterThan(1.8);
          if (at === "mormor") expect(line.length, `${at} ${time}`).toBeGreaterThan(0);
        }
      }
    });

    it("he is told of a wave that is coming only where it will lift him, in time to read it, and it does when he does as he is told, at once or three seconds later", () => {
      const coming = (v: Visit): boolean => says(v.hint(), HINTS.catch.keys);
      let told = 0;
      for (const at of ["plask", "langdans", "strupen", "mormor"] as const) {
        for (const [time, out, lean] of [[88, 3, 0], [131, 4, -1], [214, 5, 0], [305, 3, -1], [412, 4, 0], [467, 5, -1]]) {
          const v = visit({ at, time });
          v.s.learn("steer");
          // He turns out to sea and pushes, lets the first one go by, and lies there. Or sits on the back of his board and holds his place.
          for (let i = 0; i < 60 * out; i++) v.step(seaward(v));
          if (!v.play(50, () => coming(v), { lean })) continue;
          const where = `${at}, ${time}: told at ${v.s.simTime.toFixed(1)}`;
          told++;
          expect(v.s.hud().incoming!.seconds, where).toBeGreaterThan(4);
          // One acts at once, one reads it in a second, and one in three. Whoever is quick about it is a little ahead of the wave, and it has to come up with him.
          v.play([0, 1, 3][told % 3], undefined, { lean });
          let lifted = false;
          for (let i = 0; i < 60 * 15 && !lifted; i++) {
            v.step(shoreward(v));
            lifted = v.s.hud().ride !== null;
          }
          expect(lifted, where).toBe(true);
        }
      }
      expect(told).toBeGreaterThan(5);
    });

    it("off the beach below the town no wave lifts anybody: there he is not told to wait for one, but how he gets to where they do", () => {
      for (const [x, z] of [[-57, 47], [-50, 58], [-59, 82], [-51, 66]]) {
        const v = visit();
        v.s.learn("steer");
        v.s.learn("go");
        v.play(0.5);
        putRider(v.s.rider, sea, x, z, v.s.simTime, 0, 1, 0);
        // He holds his place there, sitting on the back of the board.
        v.play(50, () => says(v.hint(), HINTS.back.keys), { lean: -1 });
        expect(v.read("hint").filter((h) => says(h.words, HINTS.catch.keys)), `${x} ${z}`).toEqual([]);
        expect(says(v.hint(), HINTS.back.keys), `${x} ${z}`).toBe(true);
      }
    });

    it("whoever is carried to where the waves stand up is not told there how one gets to it: what went by under him before that, went by somewhere else", () => {
      // Two have gone by under him, and neither would have had him. He opens the map before he has read how he gets back out.
      const v = visit({ at: "langdans", time: 2741 });
      putRider(v.s.rider, sea, -431.8, 147.8, v.s.simTime, 0.881, 0.473, 0.65);
      const back = (words: string): boolean => says(words, HINTS.back.keys);
      expect(v.play(40, () => back(v.hint()))).toBe(true);
      v.play(0.5);
      const light = carried(v, "langdans");
      v.play(8);
      expect(v.read("hint", light).filter((h) => back(h.words))).toEqual([]);
    });

    it("a board that leaves the water by itself has taught him no key: he is told of the crouch between two waves, and knows it when he has held it and let go", () => {
      for (const first of [7, 20, 41]) {
        const v = visit();
        // One thumb is all he uses: he turns a little, and looks what becomes of it.
        let seed = first;
        const dice = (): number => (seed = (seed * 16807) % 2147483647) / 2147483647;
        const told = (): Shown | undefined => v.read("hint").find((h) => h.words.includes("let go to spring"));
        while (v.s.simTime < 88 + 200 && !(told() && v.all("take-off").length > 0)) {
          v.play(0.4 + dice() * 1.1, undefined, { steer: dice() < 0.5 ? -1 : 1 });
          v.play(0.3 + dice() * 1.8);
        }
        expect(v.all("take-off").length, `${first}`).toBeGreaterThan(0);
        expect(v.s.save.taught, `${first}`).not.toContain("spring");
        expect(told(), `${first}`).toBeDefined();
        // He has read it, tries it wherever his board lies now, and has done with it.
        expect(v.play(20, () => v.s.rider.mode === "ride")).toBe(true);
        v.play(0.5, undefined, { crouch: true });
        v.play(0.1);
        expect(v.s.save.taught, `${first}`).toContain("spring");
      }
    });

    describe("and of the crouch", () => {
      const crouch = (v: Visit): boolean => v.hint().includes("let go to spring");
      /** Somebody who has been about for a while, and has never held the key. */
      const LONG = ["steer", "go", "map", "line", "carve", "ashore"];
      const known = (taught: readonly string[], rides: number): Memory => {
        const local = new Memory();
        local.setItem("hugoslekstuga:dyning:save", JSON.stringify({ v: 1, breaks: {}, floats: [], places: [], rides, taught }));
        return local;
      };
      /** He pushes out to sea for so long, and then he lies there. */
      const lies = (v: Visit, out: number, most: number): boolean => {
        for (let i = 0; i < 60 * most && !crouch(v); i++) v.step(i < 60 * out ? seaward(v) : {});
        return crouch(v);
      };

      it("he is told where there is time to read it and to try it: not with a wave upon him, and when one has him it is gone", () => {
        for (const time of [90, 91, 92, 93]) {
          const v = visit({ at: "strupen", time, local: known(LONG, 3) });
          // By the time he has been at full speed for a while the next one is there.
          expect(lies(v, 99, 40), `${time}`).toBe(true);
          expect(v.s.hud().incoming?.seconds ?? 99, `${time}`).toBeGreaterThan(3);
        }
        for (const time of [94, 96, 98]) {
          const v = visit({ time, local: known([...LONG, "catch"], 3) });
          expect(lies(v, 4, 20), `${time}`).toBe(true);
          const from = v.s.simTime;
          for (let i = 0; i < 60 * 12 && v.s.hud().ride === null; i++) v.step(shoreward(v));
          expect(v.s.hud().ride, `${time}`).not.toBeNull();
          v.play(Math.max(0, from + 2.5 - v.s.simTime) + 0.1);
          expect(crouch(v), `${time}`).toBe(false);
          expect(v.s.hud().ride, `${time}`).not.toBeNull();
        }
      });

      it("he is told as well when no wave that he waited for has ever had him: who has been on five has found out how", () => {
        expect(lies(visit({ time: 94, local: known(LONG, 4) }), 4, 20)).toBe(false);
        expect(lies(visit({ time: 94, local: known(LONG, 5) }), 4, 20)).toBe(true);
      });

      it("he is told who has it written down that he knows, by a game that took his board's leaps for his: once, and until he has done it", () => {
        const local = known([...LONG, "catch", "stall", "out", "spring", "back"], 30);
        const v = visit({ time: 94, local });
        expect(lies(v, 4, 20)).toBe(true);
        v.play(2.5);
        v.play(0.5, undefined, { crouch: true });
        v.play(0.5);
        expect(crouch(v)).toBe(false);
        expect(lies(visit({ time: 94, local }), 4, 20)).toBe(false);
        // And whoever does it before he is told needs no telling.
        const w = visit({ time: 94, local: known([...LONG, "catch", "spring"], 30) });
        w.play(0.5, undefined, { crouch: true });
        w.play(0.5);
        expect(lies(w, 4, 20)).toBe(false);
      });
    });

    it("nothing new is said to him in a tube: its clock has the place there, and it would be a blink", () => {
      const v = visit({ at: "strupen" });
      v.play(3, undefined, { steer: 0.8 });
      expect(v.play(60, () => v.s.hud().ride !== null)).toBe(true);
      v.play(2.25);
      let was = v.s.hud().hint;
      let inside = 0;
      const begun: string[] = [];
      v.play(7, () => {
        const { hint, ride } = v.s.hud();
        if (v.s.rider.barrelTime > 0) {
          inside++;
          if (hint && hint !== was) begun.push(hint);
        }
        was = hint;
        return ride === null;
      }, { steer: 0.42 });
      expect(inside).toBeGreaterThan(60);
      expect(begun).toEqual([]);
    });

    it("what the clock says last in a tube is what the card says after it, also when his board has hopped in there, and it never goes back", () => {
      for (const [at, time, hands] of [["mormor", 271, beginner], ["mormor", 1234, beginner], ["strupen", 1086, hunter], ["strupen", 890, idle], ["langdans", 966, idle]] as const) {
        const v = visit({ at, time });
        const bot = hands();
        const sight = makeSight(v.s);
        const clock = v.root.querySelector(".dy-tube-time")!;
        const where = `${at}, ${time}`;
        let was = 0;
        for (let i = 0; i < 60 * 60 && v.all("ride-over").length === 0; i++) {
          v.step(bot.hands(sight.look()));
          if (v.all("barrel-in").length === 0) continue;
          expect(Number(clock.textContent), where).toBeGreaterThanOrEqual(was);
          was = Number(clock.textContent);
        }
        expect(v.all("barrel-in").length, where).toBe(1);
        const { ride } = v.all("ride-over")[0];
        expect(ride.barrel, where).toBeGreaterThan(3);
        v.play(3, () => v.card() !== "");
        expect(v.card(), where).toContain(`${clock.textContent} seconds inside`);
      }
    });

    it("and whoever waits with a camera for two seconds in there has counted them as the clock has", () => {
      const v = visit({ at: "langdans", time: 966 });
      const bot = hunter();
      const sight = makeSight(v.s);
      const clock = v.root.querySelector(".dy-tube-time")!;
      const said: [string, RideEvent][] = [];
      for (let i = 0; i < 60 * 60 && v.all("ride-over").length === 0; i++) {
        v.step(bot.hands(sight.look()));
        for (const e of v.s.events) if (e.k === "barrel-out") said.push([clock.textContent, e]);
      }
      const two = DENNIS.proofs.find((p) => p.id === "barrel")!;
      expect(said.map(([shown, e]) => [shown, two.is(e)])).toEqual(said.map(([shown]) => [shown, Number(shown) >= 2]));
      // Two and a tenth, and no more: a longer one had been enough for everybody.
      expect(said.map(([shown]) => shown)).toContain("2.1");
    });
  });

  // ---------------------------------------------------------------- by the map

  describe("who goes somewhere by the map", () => {
    /** The first ride is over, he is on the next one, and has had enough of it. */
    function leaves(to: "shop" | "home" | "strupen", more: Partial<Opening> = {}): { v: Visit; light: number } {
      const v = visit(more);
      expect(v.play(60, () => v.all("ride-over").length > 0)).toBe(true);
      expect(v.play(30, () => v.s.hud().ride !== null)).toBe(true);
      v.play(5);
      expect(v.s.hud().ride).not.toBeNull();
      v.s.learn("map");
      return { v, light: carried(v, to) };
    }

    it.each([["shop", "Brädgården"], ["home", "Hemma"]] as const)("the %s: first the name of the place, then how one walks", (to, name) => {
      const { v, light } = leaves(to);
      v.play(12);
      const cards = v.read("card", light + 0.7);
      expect(cards.length).toBeGreaterThan(0);
      expect(cards[0].words).toContain(name);
      expect(long(cards[0])).toBeGreaterThan(2.4);
      // Nothing of the ride he broke off, nor its photograph.
      expect(cards.filter((c) => c.kind === "result")).toEqual([]);
      expect(v.read("print", light + 0.7)).toEqual([]);
      const [first] = v.read("hint", light);
      expect(says(first.words, HINTS.walk.keys)).toBe(true);
      expect(first.from - light).toBeLessThan(4.2);
      // And it stands there until he walks, for as long as a hint does.
      expect(long(first)).toBeGreaterThan(6);
    });

    it("a result that lay there already is gone with the light", () => {
      const v = visit();
      expect(v.play(60, () => v.all("ride-over").length > 0)).toBe(true);
      expect(v.play(4, () => v.card() !== "")).toBe(true);
      const light = carried(v, "shop");
      v.play(6);
      for (const what of ["card", "print"] as const) for (const d of v.read(what, light + 1)) expect(d.kind, d.words).not.toBe("result");
      expect(v.read("print", light + 1)).toEqual([]);
    });

    it("nor does it come along when he rides up on the beach himself: he has read how it went, and is told how one walks", () => {
      const v = visit({ at: "plask" });
      expect(v.play(60, () => v.s.hud().ride !== null)).toBe(true);
      expect(v.sail(56, -30, 90)).toBe(true);
      const off = v.s.simTime;
      v.play(9);
      const card = v.read("card").find((c) => c.kind === "result")!;
      expect(long(card)).toBeGreaterThan(3);
      // It lay there until he stepped off.
      expect(card.to - off).toBeGreaterThan(-0.1);
      for (const what of ["card", "print"] as const) for (const d of v.read(what, off).filter((e) => e.kind !== "name")) expect(d.to - off).toBeLessThan(1);
      const [first] = v.read("hint", off);
      expect(says(first.words, HINTS.walk.keys)).toBe(true);
      expect(first.from - off).toBeLessThan(5);
    });

    it.each([["home", "home"], ["to the next wave", "mormor"], ["back to where a wave comes", null]] as const)("and out of a tube, %s: its clock stays in there, and where he is now he is told what there is to know", (_, to) => {
      const v = visit();
      const clock = v.root.querySelector(".dy-tube")!;
      expect(v.play(60, () => v.s.rider.barrelTime > 1)).toBe(true);
      expect(clock.dataset.at).toBe("in");
      const light = carried(v, to);
      for (let i = 0; i < 9 * 60 && v.s.rider.barrelTime === 0; i++) {
        expect(clock.dataset.at, `${(v.s.simTime - light).toFixed(1)} s after it`).toBe("out");
        v.step();
      }
      if (to === "home") expect(v.read("hint", light).length).toBeGreaterThan(0);
    });

    /** Was he on a wave just then? */
    const rode = (v: Visit, t: number): boolean => v.all("wave-on").filter((e) => e.t <= t).length > v.all("ride-over").filter((e) => e.t <= t).length;

    it("who goes from one wave to another reads where he is before he reads how it went where he was", () => {
      // The next one lets him wait for a while.
      const v = visit({ time: 101 });
      expect(v.play(60, () => v.s.hud().ride !== null)).toBe(true);
      v.play(5);
      const light = carried(v, "strupen");
      v.play(8);
      const [first, second] = v.read("card", light);
      expect(first.words).toContain("Strupen");
      expect(long(first)).toBeGreaterThan(2.4);
      expect(second.kind).toBe("result");
      expect(rode(v, second.from)).toBe(false);
      expect(v.all("ride-over").length).toBe(1);
    });

    it("but not when the next wave has him by then: nobody reads of the last ride on the next one", () => {
      const { v, light } = leaves("strupen");
      v.play(20);
      const [first, ...more] = v.read("card", light);
      expect(first.words).toContain("Strupen");
      expect(long(first)).toBeGreaterThan(2.4);
      expect(v.all("wave-on").some((e) => e.t > light && e.t < light + 3)).toBe(true);
      for (const c of more) expect(rode(v, c.from), `${c.kind} at ${(c.from - light).toFixed(1)}`).toBe(false);
      // And what he reads then is how the one went that he has just been on.
      const overs = v.all("ride-over").filter((e) => e.t > light);
      for (const c of more.filter((d) => d.kind === "result")) expect(c.words).toContain(overs.filter((e) => e.t <= c.from).at(-1)!.ride.score.toFixed(2));
    });

    it.each([["strupen", "Strupen", 0.2], ["mormor", "Mormor", 0.2], ["plask", "Plask", 1.5]] as const)("with a result he has hardly seen, to %s: it makes room for the name of the place at once", (to, name, after) => {
      const v = visit();
      expect(v.play(60, () => v.all("ride-over").length > 0)).toBe(true);
      v.play(after);
      expect(v.card()).not.toBe("");
      v.s.learn("map");
      const light = carried(v, to);
      v.play(14);
      const told = v.read("card", light).find((d) => d.kind === "name")!;
      expect(told.words).toContain(name);
      expect(told.from - light).toBeLessThan(0.8);
      expect(long(told)).toBeGreaterThan(2.4);
      // What he has not read of it he may read after that, unless the next wave has him by then.
      for (const d of v.read("card", told.to)) expect(rode(v, d.from), `${d.kind} at ${d.from.toFixed(1)}`).toBe(false);
    });

    it.each([0.9, 1.3, 1.9, 2.6, 3.4])("%f s after a ride: he is not asked anywhere while he is on his way, nor before he knows where he is", (after) => {
      const v = visit({ life: { money: 5000, earned: 5000 } });
      expect(v.play(60, () => v.all("ride-over").length > 0)).toBe(true);
      v.s.learn("map");
      v.play(after);
      const asks = v.s.simTime;
      const light = carried(v, "strupen");
      v.play(8);
      const name = v.read("card", light).find((d) => d.words.includes("Strupen"))!;
      for (const d of v.read("hint", asks + 0.1)) expect(d.from - light, d.words).toBeGreaterThan(name.to - light);
    });

    it.each([0.1, 0.6, 1.2, 1.35])("back to the start in the middle of a ride, and %f s later by the map: nothing is there for a blink", (after) => {
      const v = visit({ life: { money: 5000, earned: 5000 }, time: 300 });
      expect(v.play(60, () => v.s.hud().ride !== null)).toBe(true);
      v.play(4);
      carried(v, null);
      v.play(after);
      v.s.learn("map");
      const light = carried(v, "langdans");
      expect(v.play(20, () => v.s.hud().ride !== null)).toBe(true);
      const on = v.s.simTime;
      v.play(2);
      for (const what of ["hint", "card", "print"] as const) {
        for (const d of v.read(what, light - 0.5).filter((q) => q.from > light - 0.5 && q.from < on)) {
          // When the wave has him it is his ride that counts, and how the last one went is over.
          expect((what === "hint" ? d.to : Math.min(d.to, on)) - d.from, `${what} at ${(d.from - light).toFixed(2)}: ${d.words}`).toBeGreaterThan(1.2);
        }
      }
    });

    it.each([["plask", "Plask", 0, "strupen", "Strupen"], ["home", "Hemma", 0.1, "shop", "Brädgården"], ["home", "Hemma", 0.3, "plask", "Plask"], ["mormor", "Mormor", 0, "home", "Hemma"]] as const)(
      "to %s, and on from there at once: nobody calls the next place %s",
      (a, was, after, b, name) => {
        const v = visit();
        v.play(2);
        v.s.learn("map");
        const { cuts } = v.s;
        v.s.goTo(a);
        expect(v.play(2, () => v.s.cuts > cuts)).toBe(true);
        v.play(after);
        const light = carried(v, b);
        v.play(14);
        const cards = v.read("card", light + 0.2);
        for (const c of cards) expect(c.words).not.toContain(was);
        expect(cards[0].words).toContain(name);
        expect(cards[0].from - light).toBeLessThan(0.8);
        // Where nobody has told him that he was, he has not been.
        const told = v.all("place").map((e) => e.name);
        expect(v.all("money").map((e) => e.for)).toEqual(told.filter((n, i) => told.indexOf(n) === i));
        if (a === "home") expect(told).not.toContain(was);
      },
    );

    it("is not taught anything on land before he knows where he is, also when he has been on land before", () => {
      const v = visit();
      carried(v, "home");
      v.play(7);
      carried(v, "langdans");
      v.play(3);
      const light = carried(v, "shop");
      v.play(8);
      const name = v.read("card", light).find((d) => d.words.includes("Brädgården"))!;
      const [hint] = v.read("hint", light - 0.6);
      expect(hint.from).toBeGreaterThan(name.to);
    });
  });

  // ---------------------------------------------------------------- what is only heard

  it("hears who thanks him and what he is paid for it, both, when it is one moment", () => {
    const v = visit();
    v.s.begin("home");
    v.play(4);
    v.step({}, {}, [{ k: "money", sum: 120, for: "The buns", have: 310 }, { k: "say", who: "Barbro", text: "Warm, too.", seconds: 3 }]);
    expect(v.overheard()).toBe("Barbro: Warm, too. 120 kronor. The buns. You have 310.");
    // And what comes a while later is said by itself.
    v.play(1);
    v.step({}, {}, [{ k: "money", sum: 20, for: "A place", have: 330 }]);
    expect(v.overheard()).toBe("20 kronor. A place. You have 330.");
  });

  // ---------------------------------------------------------------- what a place is called

  describe("the name of a place", () => {
    const names = (v: Visit, since = -Infinity): string[] => v.all("place").filter((e) => e.t > since).map((e) => e.name);

    it("is told whenever he has picked it on the map, long enough to be read, and paid for once", () => {
      const v = visit();
      const went = [["shop", "Brädgården"], ["home", "Hemma"], ["shop", "Brädgården"], ["plask", "Plask"], ["plask", "Plask"], ["home", "Hemma"]] as const;
      for (const [to, name] of went) {
        const was = v.s.simTime;
        const light = carried(v, to);
        v.play(5);
        const told = v.read("card", light).filter((d) => d.from > was);
        expect(told.length, name).toBeGreaterThan(0);
        expect(told[0].words, name).toContain(name);
        expect(told[0].from - light, name).toBeLessThan(0.8);
        expect(long(told[0]), name).toBeGreaterThan(2.4);
      }
      expect(v.all("money").map((e) => e.for)).toEqual(["Brädgården", "Hemma", "Plask"]);
    });

    it("comes to him where he stands and not one after the other: the quay is told when he walks out on it", () => {
      const v = visit();
      const light = carried(v, "shop");
      v.play(16);
      // In to the boards, and there he looks for a while.
      v.walk(19, -84);
      v.play(16);
      expect(names(v, light - 0.6)).toEqual(["Brädgården"]);
      v.walk(19, -77);
      expect(names(v, light - 0.6)).toEqual(["Brädgården"]);
      v.walk(19, -64);
      v.play(12, () => names(v, light - 0.6).length > 1);
      expect(names(v, light - 0.6)).toEqual(["Brädgården", "Kajen"]);
      expect(v.card()).toContain("Kajen");
    });

    it("stands until it can have been read, whatever comes after it, and waits for a hint that is up", () => {
      const v = visit();
      v.s.begin("home");
      v.play(2);
      for (const [x, z] of [[-48.3, -54.3], [-43, -58], [-20, -57], [-6, -69], [18, -70], [19, -80], [19, -70], [19, -64], [40, -64]]) v.walk(x, z, 1);
      v.play(6);
      const cards = v.read("card").filter((d) => d.kind === "name" && d.to < v.s.simTime - 0.1);
      expect(cards.length).toBeGreaterThan(2);
      for (const c of cards) {
        expect(long(c), c.words).toBeGreaterThan(2.4);
        for (const h of v.read("hint")) expect(h.to <= c.from || h.from >= c.to, `${h.words} and ${c.words}`).toBe(true);
      }
      // Paid when it is told, and at no other time.
      expect(v.all("money").filter((e) => e.sum === PAY.place).map((e) => e.t)).toEqual(v.all("place").filter((e) => e.first).map((e) => e.t));
    });

    it("of a wave he has only seen from the beach is still news when he comes out to it", () => {
      const v = visit();
      v.s.begin("home");
      // In sight of Plask, on the sand, and out from there.
      v.s.put([75, solid.ground(75, -34), -34], 0);
      v.play(2);
      expect(names(v)).not.toContain("Plask");
      expect(v.play(40, () => v.s.mode === "surf", {}, { y: 1, run: true })).toBe(true);
      v.play(12, () => names(v).includes("Plask"));
      expect(v.all("place").find((e) => e.id === "plask")).toMatchObject({ first: true });
    });
  });
});
