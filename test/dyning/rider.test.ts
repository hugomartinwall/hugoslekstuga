import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { carver, idle } from "../../lib/dyning/bots/bots";
import { sendOut } from "../../lib/dyning/bots/play";
import { BREAKS } from "../../lib/dyning/content/breaks";
import { FLOATS } from "../../lib/dyning/content/floats";
import { SOLIDS } from "../../lib/dyning/content/places";
import { TUNE } from "../../lib/dyning/content/tune";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState, STATE, type GameState, type StateOptions } from "../../lib/dyning/sim/game-state";
import { putRider } from "../../lib/dyning/sim/rider";
import type { BreakId, Controls, RideEvent } from "../../lib/dyning/types";

/**
 * The game without its picture, on the real sea: the shipped world file, the
 * real rider, the rules around him, stepped by hand. What is held here is
 * what no tuning may break: the same hands give the same ride, the frame
 * rate gives nothing and takes nothing, no hands can break the numbers, and
 * nobody has to wait for a wave.
 */

const H = 1 / TUNE.hz;
const still: Controls = { steer: 0, lean: 0, crouch: false };
const forward: Controls = { steer: 0, lean: 1, crouch: false };

let sea: Sea;
beforeAll(async () => {
  const bin = readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"));
  sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
});

const play = (opts?: StateOptions): GameState => createGameState(sea, SOLIDS, createStore(null), opts);

/** The same row of numbers for the same seed: no die is thrown in a suite. */
function dice(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
}

/** Everything about him that can differ. */
const trace = (g: GameState): number[] => {
  const { rider: r } = g;
  return [g.ticks, r.a, r.b, ...r.p, ...r.v, ...r.f, ...r.n, r.speed, r.balance, r.load, r.barrelTime, g.scorer.live()?.score ?? -1, g.cuts];
};

/** Hold these hands for so long, and hand back what happened. */
function hold(g: GameState, c: Controls, seconds: number, until?: (e: RideEvent[]) => boolean): RideEvent[] {
  const all: RideEvent[] = [];
  for (let i = 0; i < seconds * TUNE.hz; i++) {
    g.step(c, H);
    all.push(...g.events);
    if (until?.(all)) break;
  }
  return all;
}

describe("the same hands", () => {
  it("give the same ride, to the last bit", () => {
    const once = sendOut(sea, SOLIDS, "langdans", 78, carver(), 40);
    const again = sendOut(sea, SOLIDS, "langdans", 78, carver(), 40);
    expect(trace(again.state)).toEqual(trace(once.state));
    expect(again.events).toEqual(once.events);
    expect(once.events.length).toBeGreaterThan(3);
  });

  it("give the same ride at any frame rate", () => {
    // Half a second of each: hands that change in between two steps would be another ride.
    const roll = dice(7);
    const hands: Controls[] = Array.from({ length: 44 }, () => ({ steer: roll() < 0.4 ? 0 : roll() * 2 - 1, lean: roll() * 1.6 - 0.6, crouch: roll() < 0.3 }));
    const cut = dice(11);
    const uneven = (): number[] => {
      const out: number[] = [];
      let left = 0.5;
      while (left > 0.1) {
        const d = 0.001 + cut() * 0.09;
        out.push(d);
        left -= d;
      }
      return [...out, left];
    };
    const even = (fps: number) => (): number[] => Array.from({ length: fps / 2 }, () => 1 / fps);
    const run = (frames: () => number[]): { end: number[]; events: RideEvent[] } => {
      const g = play();
      const events: RideEvent[] = [];
      for (const c of hands) {
        for (const dt of frames()) {
          g.step(c, dt);
          events.push(...g.events);
        }
      }
      return { end: trace(g), events };
    };
    const want = run(even(TUNE.hz));
    expect(want.end[0]).toBe(22 * TUNE.hz);
    for (const frames of [even(10), even(30), even(60), even(144), even(240), uneven]) expect(run(frames)).toEqual(want);
  });

  it("are not caught up with after the tab has slept", () => {
    const g = play();
    g.step(still, 30);
    expect(g.ticks).toBe(Math.round(STATE.maxDt * TUNE.hz));
    g.step(still, Number.NaN);
    g.step(still, -4);
    expect(g.ticks).toBe(Math.round(STATE.maxDt * TUNE.hz));
  });
});

describe("between two steps", () => {
  it("he is drawn where the clock is, and never jumps back", () => {
    const g = play();
    expect(g.time).toBe(STATE.opening);
    expect(g.look().pos).toEqual(g.rider.p);
    // A screen that is faster than the steps: three pictures to one of them.
    let was = g.look();
    let then = g.time;
    for (let i = 0; i < 1200; i++) {
      g.step(still, H / 3);
      const now = g.look();
      const dt = g.time - then;
      expect(dt).toBeGreaterThanOrEqual(-1e-9);
      expect(dt).toBeLessThan(H * 0.7);
      const went = Math.hypot(now.pos[0] - was.pos[0], now.pos[1] - was.pos[1], now.pos[2] - was.pos[2]);
      expect(went).toBeLessThan(40 * H);
      was = now;
      then = g.time;
    }
    // Never more than one step behind.
    expect(g.simTime - g.time).toBeGreaterThanOrEqual(0);
    expect(g.simTime - g.time).toBeLessThanOrEqual(H + 1e-9);
  });
});

describe("whatever the hands do", () => {
  const sane = (g: GameState): void => {
    const { rider: r } = g;
    const all = [...trace(g), ...Object.values(g.pose()).filter((v): v is number => typeof v === "number"), ...Object.values(g.frameWave()).filter((v): v is number => typeof v === "number"), ...Object.values(g.look()).flat().filter((v): v is number => typeof v === "number")];
    expect(all.every(Number.isFinite)).toBe(true);
    expect(Math.hypot(...r.f)).toBeCloseTo(1, 4);
    expect(Math.hypot(...r.n)).toBeCloseTo(1, 4);
    // Inside the world, and somewhere near the water.
    expect(Math.hypot(r.p[0], r.p[2])).toBeLessThan(1536);
    expect(r.p[1]).toBeGreaterThan(-20);
    expect(r.p[1]).toBeLessThan(40);
    expect(Math.hypot(...r.v)).toBeLessThan(60);
    const hud = g.hud();
    expect(hud.veil).toBeGreaterThanOrEqual(0);
    expect(hud.veil).toBeLessThanOrEqual(1);
    if (hud.ride) {
      expect(hud.ride.score).toBeGreaterThanOrEqual(0);
      expect(hud.ride.score).toBeLessThanOrEqual(10);
      expect(hud.ride.barrel).toBeLessThanOrEqual(hud.ride.seconds + 1e-6);
    }
  };

  for (const [n, b] of BREAKS.entries()) {
    it(`nothing breaks at ${b.name}`, () => {
      const roll = dice(100 + n);
      const g = play({ at: b.id, time: 20 + n * 31.7 });
      let c: Controls = still;
      let left = 0;
      let falls = 0;
      for (let i = 0; i < 100 * 40; i++) {
        if (left-- <= 0) {
          // Held for a while, or shaken; now and then carried off to another wave in the middle of it.
          left = roll() < 0.3 ? 1 : Math.floor(roll() * 60);
          c = { steer: roll() < 0.3 ? 0 : Math.max(-1, Math.min(1, roll() * 3 - 1.5)), lean: Math.max(-1, Math.min(1, roll() * 3 - 1.2)), crouch: roll() < 0.35 };
          if (roll() < 0.01) g.goTo(roll() < 0.5 ? null : BREAKS[Math.floor(roll() * 4)].id);
        }
        g.step(c, roll() < 0.02 ? 0.25 : 1 / 40);
        for (const e of g.events) if (e.k === "fall") falls++;
        if (i % 5 === 0) sane(g);
      }
      // Whoever goes down comes up again.
      expect(g.cuts).toBeGreaterThanOrEqual(falls - 1);
    });
  }

  it("hands that are no number are no hands, and nothing of them stays in him", () => {
    for (const bad of [{ steer: NaN }, { lean: NaN }, { steer: Infinity, lean: -Infinity }]) {
      const g = play({ at: "plask", time: 20 });
      hold(g, forward, 1);
      g.step({ ...forward, ...bad }, H);
      for (let i = 0; i < TUNE.hz; i++) {
        g.step({ ...forward, steer: 0.3 }, H);
        if (i % 5 === 0) sane(g);
      }
    }
  });

  it("nobody gets through a break by way of the numbers: no speed, no height, no score out of nothing", () => {
    const roll = dice(5);
    const g = play({ at: "mormor", time: 50 });
    let top = 0;
    let high = 0;
    for (let i = 0; i < 90 * TUNE.hz; i++) {
      // The spring as fast as a hand can press it.
      g.step({ steer: Math.sin(i * 0.013) * (roll() < 0.5 ? 1 : 0.4), lean: 1, crouch: i % 14 < 7 }, H);
      top = Math.max(top, Math.hypot(...g.rider.v));
      high = Math.max(high, g.rider.p[1]);
    }
    expect(top).toBeLessThan(38);
    expect(high).toBeLessThan(26);
  });
});

describe("nobody waits for a wave", () => {
  /** Seconds until he is on one, or Infinity. */
  const wait = (g: GameState, c: Controls, most: number): number => {
    for (let i = 0; i < most * TUNE.hz; i++) {
      g.step(c, H);
      if (g.scorer.riding) return (i + 1) * H;
    }
    return Infinity;
  };

  // The sets come round after ninety-one seconds: seven waves, thirteen seconds apart.
  const clocks = Array.from({ length: 23 }, (_, i) => 3 + i * 4.13);

  it("the game opens on a wave: hands off, on every phase of the clock", () => {
    for (const time of [STATE.opening, ...clocks]) expect(wait(play({ time }), still, 8), `at ${time.toFixed(1)} s`).toBeLessThan(8);
  });

  it("and holding forward, which is what a new player does", () => {
    for (const time of [STATE.opening, ...clocks]) expect(wait(play({ time }), forward, 8), `at ${time.toFixed(1)} s`).toBeLessThan(8);
  });

  it("and pointing at the beach, with the jet or without: that is what the game tells him to do", () => {
    const w = makeWater();
    const waits: number[] = [];
    for (const b of BREAKS) {
      for (const [i, time] of clocks.entries()) {
        const g = play({ at: b.id, time });
        const lean = i % 2;
        let on = Infinity;
        for (let n = 0; n < 18 * TUNE.hz && on === Infinity; n++) {
          const { f, a, b: z } = g.rider;
          sea.state(a, z, g.simTime, w);
          const off = Math.atan2(f[0] * -w.nz + f[2] * w.nx, f[0] * w.nx + f[2] * w.nz);
          g.step({ steer: Math.abs(off) < 0.12 ? 0 : -Math.sign(off), lean, crouch: false }, H);
          if (g.scorer.riding) on = (n + 1) * H;
        }
        expect(on, `${b.name} at ${time.toFixed(1)} s, lean ${lean}`).toBeLessThan(18);
        waits.push(on);
      }
    }
    // Now and then the first one goes by under him. Nearly always it does not.
    expect(waits.filter((s) => s > 8).length).toBeLessThanOrEqual(waits.length * 0.08);
  });

  it("so does going to any of the four from the map", () => {
    const g = play();
    for (const b of [...BREAKS, BREAKS[0], BREAKS[2]]) {
      g.goTo(b.id);
      const before = g.cuts;
      const events = hold(g, still, STATE.veilUp + STATE.veilDark + 2 * H);
      expect(g.cuts).toBe(before + 1);
      expect(Math.hypot(g.rider.p[0] - b.x, g.rider.p[2] - b.z)).toBeLessThan(b.r * 1.25);
      // It is dark when he is moved, and light again when the wave comes.
      expect(g.hud().veil).toBeGreaterThan(0.9);
      expect(wait(g, still, 9), b.name).toBeLessThan(9);
      expect(g.hud().veil).toBe(0);
      expect(events.some((e) => e.k === "fall")).toBe(false);
    }
  });
});

describe("after a fall", () => {
  /** His feet go from under him. */
  const trip = (g: GameState): void => {
    g.rider.balance = -5;
  };

  it("he comes up near where he went down, with a wave on the way", () => {
    for (const b of BREAKS) {
      for (const time of [31, 55.5, 83]) {
        const g = play({ at: b.id, time });
        hold(g, still, 6.5);
        trip(g);
        const where = [g.rider.p[0], g.rider.p[2]];
        const cuts = g.cuts;
        const events = hold(g, still, 6, (e) => e.some((x) => x.k === "up"));
        const said = events.map((e) => e.k);
        expect(said).toContain("fall");
        expect(said).toContain("up");
        expect(g.cuts).toBe(cuts + 1);
        expect(g.rider.mode).toBe("ride");
        expect(Math.hypot(g.rider.p[0] - where[0], g.rider.p[2] - where[1]), `${b.name} at ${time}`).toBeLessThan(b.r * 1.6);
        let riding = false;
        for (let i = 0; i < 10 * TUNE.hz && !riding; i++) {
          g.step(still, H);
          riding = g.scorer.riding;
        }
        expect(riding, `${b.name} at ${time}`).toBe(true);
      }
    }
  });

  it("on open water he comes up where it is calm, close by", () => {
    const w = makeWater();
    for (const [x, z] of [[-1100, 300], [1100, -200], [60, -1180], [-400, 900], [330, -800]] as const) {
      const g = play();
      const t = g.simTime;
      putRider(g.rider, sea, x, z, t, 0, -1, 8);
      hold(g, still, 0.5);
      trip(g);
      const where = [g.rider.p[0], g.rider.p[2]];
      hold(g, still, 6, (e) => e.some((k) => k.k === "up"));
      expect(g.rider.mode).toBe("ride");
      expect(Math.hypot(g.rider.p[0] - where[0], g.rider.p[2] - where[1])).toBeLessThan(170);
      const events = hold(g, still, 14);
      expect(events.some((e) => e.k === "fall")).toBe(false);
      expect(sea.state(g.rider.a, g.rider.b, g.simTime, w).depth).toBeGreaterThan(1.5);
    }
  });

  it("and the ride it ended is over, once, and counted as not made", () => {
    const g = play();
    const events = hold(g, still, 9);
    expect(g.scorer.riding).toBe(true);
    trip(g);
    events.push(...hold(g, still, 1));
    const over = events.flatMap((e) => (e.k === "ride-over" ? [e.ride] : []));
    expect(over).toHaveLength(1);
    expect(over[0].made).toBe(false);
    expect(over[0].break).toBe("langdans");
    expect(g.save.rides).toBe(1);
    expect(g.save.breaks.langdans?.score).toBe(over[0].score);
  });
});

describe("the clock in the corner", () => {
  it("runs evenly, and does not change its mind from one moment to the next", () => {
    for (const [n, b] of BREAKS.entries()) {
      const g = play({ at: b.id, time: 30 + n * 17 });
      const roll = dice(n + 5);
      let c: Controls = still;
      let until = 0;
      let was: number | null = null;
      const turns: number[] = [];
      for (let i = 0; i < 60 * TUNE.hz; i++) {
        // About in the break, at all speeds, this way and that.
        if (i * H > until) {
          until = i * H + 0.4 + roll() * 2;
          c = { steer: roll() < 0.4 ? 0 : roll() * 2 - 1, lean: roll() < 0.5 ? 1 : roll() < 0.5 ? 0 : -0.5, crouch: false };
        }
        g.step(c, H);
        const { ride, incoming } = g.hud();
        const now = ride || !incoming ? null : incoming.seconds;
        // More than a second on or back between two steps: another wave.
        if (was !== null && now !== null && was > 0.5 && Math.abs(now - was) > 1) turns.push(i * H);
        was = now;
      }
      expect(turns.length, b.name).toBeLessThanOrEqual(4);
      for (let i = 1; i < turns.length; i++) expect(turns[i] - turns[i - 1], b.name).toBeGreaterThan(0.6);
    }
  });
});

describe("round the island", () => {
  it("whoever is stuck on the sand is fetched", () => {
    const g = play();
    // Up the beach in front of the lagoon, and going nowhere.
    let z = 60;
    while (sea.depth(-60, z) > -0.6 && z > -200) z -= 1;
    putRider(g.rider, sea, -60, z, g.simTime, 0, -1, 0);
    const cuts = g.cuts;
    hold(g, still, STATE.stranded + 3, () => g.cuts > cuts);
    if (g.cuts === cuts) {
      // Or the sand let him slide down again by himself.
      expect(sea.depth(g.rider.p[0], g.rider.p[2])).toBeGreaterThan(0.05);
    } else expect(sea.depth(g.rider.p[0], g.rider.p[2])).toBeGreaterThan(1);
    expect(g.rider.mode).toBe("ride");
  });

  it("so is whoever goes round and round in the shallows, with the jet or without", () => {
    for (const [steer, lean] of [[1, 1], [1, 0], [0, -1]]) {
      const g = play();
      let z = 60;
      while (sea.depth(-60, z) > 0.3 && z > -200) z -= 1;
      putRider(g.rider, sea, -60, z, g.simTime, 0, -1, 2);
      const cuts = g.cuts;
      hold(g, { steer, lean, crouch: false }, STATE.stranded + 2, () => g.cuts > cuts);
      expect(g.cuts, `steer ${steer}, lean ${lean}`).toBe(cuts + 1);
      expect(sea.depth(g.rider.p[0], g.rider.p[2])).toBeGreaterThan(1);
    }
  });

  it("and whoever sits where no wave goes is told the way back", () => {
    const g = play();
    putRider(g.rider, sea, 60, 168, g.simTime, 0, -1, 0);
    let told = false;
    for (let i = 0; i < 40 * TUNE.hz && !told; i++) {
      g.step({ steer: 0, lean: -1, crouch: false }, H);
      told = g.hud().hint === "back";
    }
    expect(told).toBe(true);
  });

  it("he can go anywhere on the map and is told where he is", () => {
    const g = play();
    for (const at of ["mormor", "strupen", "plask", "langdans"] as BreakId[]) {
      g.goTo(at);
      const events = hold(g, forward, 1);
      expect(events.some((e) => e.k === "place" && e.id === at)).toBe(true);
      const { x, z, heading } = g.here();
      expect(Math.hypot(x - g.rider.p[0], z - g.rider.p[2])).toBe(0);
      expect(heading).toBeGreaterThanOrEqual(0);
      expect(heading).toBeLessThan(Math.PI * 2);
      // The heading is a compass: 0 looks north, up the map.
      expect(Math.sin(heading)).toBeCloseTo(g.rider.f[0] / Math.hypot(g.rider.f[0], g.rider.f[2]), 6);
      expect(-Math.cos(heading)).toBeCloseTo(g.rider.f[2] / Math.hypot(g.rider.f[0], g.rider.f[2]), 6);
    }
    expect(g.hud().floats.total).toBe(FLOATS.length);
    expect(new Set(g.save.places)).toEqual(new Set(["langdans", "mormor", "strupen", "plask"]));
  });

  it("standing still in the lagoon is safe for as long as you like", () => {
    const g = play();
    putRider(g.rider, sea, 60, 168, g.simTime, 0, -1, 0);
    const events = hold(g, { steer: 0, lean: -1, crouch: false }, 60);
    expect(events.some((e) => e.k === "fall")).toBe(false);
  });

  it("an idle visitor's evening is a string of waves", () => {
    // Nobody touches anything for two and a half minutes. It is still surfing.
    const g = play();
    const events = hold(g, idle().hands(null as never), 150);
    const rides = events.flatMap((e) => (e.k === "ride-over" ? [e.ride] : []));
    expect(rides.length).toBeGreaterThanOrEqual(2);
    expect(rides.reduce((a, r) => a + r.seconds, 0)).toBeGreaterThan(35);
  });
});
