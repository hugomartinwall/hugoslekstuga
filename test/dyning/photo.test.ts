import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { carver, idle } from "../../lib/dyning/bots/bots";
import { makeSight, type Bot } from "../../lib/dyning/bots/see";
import { SOLIDS } from "../../lib/dyning/content/places";
import { TUNE } from "../../lib/dyning/content/tune";
import { createPhotographer, frameFor, PRINT, worthOf, type Snap } from "../../lib/dyning/render/photo";
import { createStore, type StorageLike } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState, STATE } from "../../lib/dyning/sim/game-state";
import { topAt } from "../../lib/dyning/sim/surface";
import type { BreakId } from "../../lib/dyning/types";

/**
 * The photographer in the channel: what is worth a picture, where to stand
 * for it, and that a picture is kept, or gone without, quietly.
 */

type R = Parameters<typeof worthOf>[0];
const like = (part: object): R => ({ mode: "ride", v: [0, 0, 0], spin: 0, grab: 0, onFace: 1, barrel: 0, barrelTime: 0, spray: 0, rail: 0, ...part }) as unknown as R;
const five = { H: 5, sigma: 1, clear: 0, seconds: 5 };

describe("what a moment is worth", () => {
  it("nothing: a fall, the flat, the first second", () => {
    expect(worthOf(like({ mode: "fall", barrel: 1 }), five)).toBe(0);
    expect(worthOf(like({ onFace: 0 }), five)).toBe(0);
    expect(worthOf(like({}), { ...five, seconds: 0.5 })).toBe(0);
  });

  it("standing there, then a turn, then the barrel, and more the bigger the wave", () => {
    const stand = worthOf(like({}), five);
    const turn = worthOf(like({ spray: 0.9, rail: 0.9 }), five);
    const tube = worthOf(like({ barrel: 1 }), five);
    expect(stand).toBeGreaterThan(0);
    expect(turn).toBeGreaterThan(stand);
    expect(tube).toBeGreaterThan(turn);
    expect(worthOf(like({ barrel: 1, barrelTime: 2 }), five)).toBeGreaterThan(tube);
    expect(worthOf(like({}), { ...five, H: 12 })).toBeGreaterThan(stand);
  });

  it("an air at the top of it, and not on the way up", () => {
    expect(worthOf(like({ mode: "air", v: [0, 5, 0] }), { ...five, clear: 2 })).toBe(0);
    expect(worthOf(like({ mode: "air" }), { ...five, clear: 2 })).toBeGreaterThan(2.7);
  });
});

describe("the print", () => {
  it.each([[1280, 720], [390, 844], [844, 390], [960, 640]])("is cut whole out of the middle of %i by %i", (w, h) => {
    const cut = frameFor(46, w, h);
    expect(cut.w / cut.h).toBeCloseTo(PRINT, 6);
    expect(cut.x).toBeGreaterThanOrEqual(0);
    expect(cut.y).toBeGreaterThanOrEqual(0);
    expect(cut.x * 2 + cut.w).toBeCloseTo(w, 6);
    expect(cut.y * 2 + cut.h).toBeCloseTo(h, 6);
    // What is left after the cut has the angle that was asked for.
    const half = Math.tan((cut.fov * Math.PI) / 360);
    expect((Math.atan((half * cut.h) / h) * 360) / Math.PI).toBeCloseTo(46, 6);
  });
});

describe("on the real sea", () => {
  let sea: Sea;
  beforeAll(async () => {
    const bin = readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"));
    sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
  });

  type Taken = { snap: Snap; p: number[]; time: number };
  /** A robot rides here until a ride is over; what was taken of it. */
  function outing(id: BreakId, bot: Bot): { taken: Taken[]; seconds: number } {
    const g = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening, at: id });
    const sight = makeSight(g);
    const lens = createPhotographer();
    const h = 1 / TUNE.hz;
    let taken: Taken[] = [];
    for (let i = 0; i < 150 * TUNE.hz; i++) {
      g.step(bot.hands(sight.look()), h);
      for (const e of g.events) {
        if (e.k === "wave-on") {
          lens.reset();
          taken = [];
        } else if (e.k === "ride-over" && e.ride.seconds > 4) return { taken, seconds: e.ride.seconds };
      }
      const p = g.look().pos;
      const snap = lens.watch({ rider: g.rider, p, sea, time: g.time, dt: h, riding: g.hud().ride !== null, slow: false });
      if (snap) taken.push({ snap, p: [...p], time: g.time });
    }
    throw new Error("nobody rode");
  }

  it.each(["plask", "langdans", "strupen", "mormor"] as const)("a ride at %s has its picture, and only a handful are taken", (id) => {
    for (const make of [idle, carver]) {
      const { taken, seconds } = outing(id, make());
      expect(taken.length).toBeGreaterThan(0);
      expect(taken.length).toBeLessThan(4 + seconds / 2);
      taken.forEach(({ snap, p, time }, i) => {
        // Each one better than the last.
        if (i) expect(snap.worth).toBeGreaterThan(taken[i - 1].snap.worth);
        // Out of the water, near enough to know him, and pointed at him.
        const [x, y, z] = snap.pos;
        expect(y).toBeGreaterThan(topAt(sea, x, z, time) + 0.3);
        const d = [p[0] - x, p[1] + 0.8 - y, p[2] - z];
        const far = Math.hypot(d[0], d[1], d[2]);
        expect(far).toBeGreaterThan(4);
        expect(far).toBeLessThan(40);
        const off = Math.acos(Math.min(1, (d[0] * snap.forward[0] + d[1] * snap.forward[1] + d[2] * snap.forward[2]) / far));
        expect((off * 180) / Math.PI).toBeLessThan(snap.fov * 0.45);
      });
    }
  });
});

describe("the wall", () => {
  const url = "data:image/jpeg;base64,/9j/4AAQ";
  const memory = (): StorageLike & { map: Map<string, string> } => {
    const map = new Map<string, string>();
    return { map, getItem: (k) => map.get(k) ?? null, setItem: (k, v) => void map.set(k, v) };
  };

  it("keeps one for each wave, and the next visit has it", () => {
    const local = memory();
    const store = createStore(local);
    expect(store.readPhotos()).toEqual({});
    expect(store.writePhoto("strupen", url)).toEqual({ strupen: url });
    expect([...local.map.keys()]).toEqual(["hugoslekstuga:dyning:photo:strupen"]);
    expect(createStore(local).readPhotos()).toEqual({ strupen: url });
  });

  it("has nothing on it that is not a picture", () => {
    const local = memory();
    local.map.set("hugoslekstuga:dyning:photo:plask", "javascript:alert(1)");
    local.map.set("hugoslekstuga:dyning:photo:mormor", `${url}${"A".repeat(700_000)}`);
    const store = createStore(local);
    expect(store.readPhotos()).toEqual({});
    expect(store.writePhoto("plask", "data:text/html,hello")).toEqual({});
  });

  it("plays on where nothing can be written", () => {
    const store = createStore({
      getItem: () => {
        throw new Error("SecurityError");
      },
      setItem: () => {
        throw new Error("QuotaExceededError");
      },
    });
    expect(store.writePhoto("langdans", url)).toEqual({ langdans: url });
    expect(store.readPhotos()).toEqual({ langdans: url });
  });
});
