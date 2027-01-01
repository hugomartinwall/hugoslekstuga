import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { ROAD } from "../../lib/dyning/content/grading";
import { HOME, JUMP, JUMP_POSTS, jumpPay, jumpWords, MACHINE, MOPEDS, mountainRace, RACE, RIDE, SUNK, WORDS } from "../../lib/dyning/content/moped";
import { SOLIDS } from "../../lib/dyning/content/places";
import { medalsOf } from "../../lib/dyning/content/routes";
import { FABRICS, joinLand, noLand, type DistrictFile, type Fabric, type Route } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf, type Survey } from "../../lib/dyning/land/survey";
import { createStore, type StorageLike } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState } from "../../lib/dyning/sim/game-state";
import { createRuns } from "../../lib/dyning/sim/life/runs";
import { createMoped, handsOn, onFork, onIt, type Moped, type MopedEvent, type MopedHands, type MopedPose } from "../../lib/dyning/sim/moped/moped";
import { createDriver, DOWN_THE_ROAD, UP_THE_ROAD } from "../../lib/dyning/sim/moped/robot";
import { createMopeds, type Mopeds } from "../../lib/dyning/sim/moped/yard";
import { createNear, makePush } from "../../lib/dyning/sim/walk/near";
import { createWalker } from "../../lib/dyning/sim/walker";
import type { RideEvent, Steps, V3 } from "../../lib/dyning/types";

/**
 * The moped: that it goes the way its tables say, that nothing on the
 * island stops it dead, throws it over the houses or swallows it, and that
 * he gets on it, does something with it and is off it again in the game
 * itself, by the keys a player has.
 */

const DT = 1 / 120;
const DRY = (): number => -60;

// ---------------------------------------------------------------- a yard of boxes

class Yard {
  readonly points: number[] = [];
  readonly faces: number[] = [];
  readonly fabric: number[] = [];
  /** Four corners below, four above, each round the same way. */
  hexa(p: readonly V3[], fabric: Fabric): this {
    const o = this.points.length / 3;
    for (const q of p) this.points.push(...q);
    for (const [a, b, c, d] of [[0, 1, 2, 3], [7, 6, 5, 4], [0, 4, 5, 1], [1, 5, 6, 2], [2, 6, 7, 3], [3, 7, 4, 0]]) {
      this.faces.push(o + a, o + b, o + c, o + a, o + c, o + d);
      this.fabric.push(FABRICS.indexOf(fabric), FABRICS.indexOf(fabric));
    }
    return this;
  }
  box(x0: number, x1: number, y0: number, y1: number, z0: number, z1: number, fabric: Fabric = "stone"): this {
    return this.hexa([[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1], [x0, y1, z0], [x1, y1, z0], [x1, y1, z1], [x0, y1, z1]], fabric);
  }
  /** From y0 at z0 to y1 at z1. */
  ramp(x0: number, x1: number, z0: number, z1: number, y0: number, y1: number): this {
    return this.hexa([[x0, y0 - 0.4, z0], [x1, y0 - 0.4, z0], [x1, y1 - 0.4, z1], [x0, y1 - 0.4, z1], [x0, y0, z0], [x1, y0, z0], [x1, y1, z1], [x0, y1, z1]], "stone");
  }
  file(name = "yard"): DistrictFile {
    return { name, points: this.points, faces: this.faces, fabric: this.fabric, lines: [], routes: [], spots: [], walks: [], lamps: [], named: [] };
  }
  solid(ground: (x: number, z: number) => number = () => 0, on: Fabric = "stone"): Solid {
    return createSolid(this.points.length ? joinLand([this.file()]) : noLand(), ground, () => on);
  }
}

const NOTHING: MopedHands = { steer: 0, gas: 0, brake: 0, hard: false };

function on(solid: Solid, p: V3, yaw = 0, water: (x: number, z: number) => number = DRY): Moped {
  const m = createMoped({ solid, water });
  m.place(p, yaw);
  m.mount([]);
  return m;
}
/** So many seconds of it; what it said. */
function run(m: Moped, seconds: number, hands: (t: number) => Partial<MopedHands> = () => ({}), each?: (t: number) => void): MopedEvent[] {
  const said: MopedEvent[] = [];
  for (let i = 0; i < Math.round(seconds * 120); i++) {
    m.step({ ...NOTHING, ...hands(i * DT) }, DT, said);
    each?.(i * DT);
  }
  return said;
}
const did = (all: readonly MopedEvent[], what: MopedEvent["did"]): MopedEvent[] => all.filter((e) => e.did === what);
/** Goes at so many m/s. */
const at = (m: Moped, v: number) => (): Partial<MopedHands> => ({ gas: m.speed < v ? Math.min(1, 0.3 + v / 8) : 0 });

/** How deep any of it is in something that is not for standing on. */
const hit = makePush();
const sky = makeTouch();
function deep(solid: Solid, m: Moped): number {
  const near = createNear(solid);
  near.refresh(m.p);
  let worst = 0;
  for (const s of [0.45, 0, -0.45]) {
    const x = m.p[0] + Math.sin(m.yaw) * s;
    const z = m.p[2] + Math.cos(m.yaw) * s;
    if (near.push(x, m.p[1] + s * Math.tan(m.pose.pitch), z, 0.4, 0.7, 0.12, hit) && Math.abs(hit.n[1]) < 0.7) worst = Math.max(worst, hit.depth);
  }
  return worst;
}

// ---------------------------------------------------------------- how it goes

describe("the moped", () => {
  const street = new Yard().solid();

  it("goes, stops and turns by its table", () => {
    const m = on(street, [0, 0, 0]);
    let there = 0;
    run(m, 9, () => ({ gas: 1 }), (t) => {
      if (!there && m.speed > 12.3) there = t;
    });
    expect(there).toBeGreaterThan(3.6);
    expect(there).toBeLessThan(4.9);
    expect(m.speed).toBeCloseTo(RIDE.top, 1);
    const z = m.p[2];
    let far = 0;
    run(m, 3, () => ({ brake: 1 }), () => {
      far = Math.max(far, m.p[2] - z);
    });
    expect(far).toBeGreaterThan(9.5);
    expect(far).toBeLessThan(12);
    // He walks it backwards, and not faster than that.
    const back = m.p[2];
    run(m, 3, () => ({ brake: 1 }));
    expect(back - m.p[2]).toBeGreaterThan(2.6);
    expect(m.pose.speed).toBeCloseTo(-RIDE.back, 1);

    /** How wide it turns at a speed, m. */
    const round = (v: number): number => {
      const q = on(street, [0, 0, 0]);
      run(q, v * 0.5 + 1, at(q, v));
      run(q, 1.2, () => ({ ...at(q, v)(), steer: 1 }));
      let way = 0;
      let turn = 0;
      let last = [q.p[0], q.p[2], q.yaw];
      run(q, 1.5, () => ({ ...at(q, v)(), steer: 1 }), () => {
        way += Math.hypot(q.p[0] - last[0], q.p[2] - last[1]);
        turn += last[2] - q.yaw;
        last = [q.p[0], q.p[2], q.yaw];
      });
      return way / turn;
    };
    // To the right is a turn that takes the yaw down, so all of these are over nought.
    expect(round(1.7)).toBeGreaterThan(2);
    expect(round(1.7)).toBeLessThan(2.5);
    expect(round(12.5)).toBeGreaterThan(12);
    expect(round(12.5)).toBeLessThan(16);
  });

  it("is quick down a hill and slow up one", () => {
    const up = on(new Yard().solid((_, z) => z * 0.125), [0, 0, 0]);
    run(up, 9, () => ({ gas: 1 }));
    expect(up.speed).toBeGreaterThan(7.3);
    expect(up.speed).toBeLessThan(8.8);
    const down = on(new Yard().solid((_, z) => -z * 0.125), [0, 0, 0]);
    run(down, 14, () => ({ gas: 1 }));
    expect(Math.hypot(...(down.v as [number, number, number]))).toBeGreaterThan(14.5);
    expect(down.speed).toBeLessThan(17.5);
  });

  it("stands without a tremor, on a slope and on cobbles, whichever way it looks", () => {
    for (const slope of [0, 0.06, 0.14, 0.25])
      for (const yaw of [0, 0.9, 1.6, 2.7, 4.4]) {
        const m = on(new Yard().solid((x, z) => z * slope + 0.03 * Math.sin(x * 5) * Math.sin(z * 4.3)), [0, 0, 0], yaw);
        run(m, 3);
        const q = m.pose;
        const was = [...m.p, m.yaw, q.pitch, q.lean, ...q.dive];
        let most = 0;
        run(m, 3, () => ({}), () => {
          [...m.p, m.yaw, q.pitch, q.lean, ...q.dive].forEach((v, i) => (most = Math.max(most, Math.abs(v - was[i]))));
        });
        expect(most, `slope ${slope}, yaw ${yaw}`).toBeLessThan(1e-6);
      }
  });

  it("takes a kerb at any angle, and its corner on the inside of a bend, without standing still", () => {
    let least = 1;
    for (const h of [0.12, 0.22])
      for (const v of [1.5, 5, 11])
        for (let a = 0; a < 360; a += 11.25)
          for (const beside of [-0.4, 0, 0.3]) {
            const r = (a * Math.PI) / 180;
            const [tx, tz] = [6 + Math.cos(r) * beside, 6 - Math.sin(r) * beside];
            const p: V3 = [tx - Math.sin(r) * 14, 0, tz - Math.cos(r) * 14];
            if (Math.abs(p[0]) < 7.2 && Math.abs(p[2]) < 7.2) continue;
            const m = on(new Yard().box(-6, 6, -1, h, -6, 6).solid(), p, r);
            let had = 0;
            const said = run(m, 14 / v + 3, at(m, v), () => {
              const far = Math.hypot(m.p[0] - tx, m.p[2] - tz);
              if (far > 1.5 && far < 3.5) had = Math.max(had, m.speed);
              else if (far < 1.4 && had > v * 0.6) least = Math.min(least, m.speed / had);
            });
            expect(did(said, "crash").length, `${h} m at ${v}, ${a} degrees`).toBe(0);
          }
    expect(least).toBeGreaterThan(0.5);
  }, 60_000);

  it("rattles down a flight of stairs and does not go up one", () => {
    const flight = new Yard().box(-6, 6, -1, 2.55, -30, 0);
    for (let i = 0; i < 14; i++) flight.box(-1.5, 1.5, -1, 2.38 - i * 0.17, i * 0.3, i * 0.3 + 0.3);
    const solid = flight.solid();
    for (const v of [2, 5, 11]) {
      const m = on(solid, [0, 2.55, v > 9 ? -26 : -12]);
      const said = run(m, 20 / v + 4, at(m, v));
      expect(did(said, "crash").length, `down at ${v}`).toBe(0);
      expect(m.p[2]).toBeGreaterThan(6);
      expect(m.p[1]).toBeCloseTo(0, 1);
    }
    for (const v of [3, 6, 12]) {
      const m = on(solid, [0, 0, v > 9 ? 36 : 20], Math.PI);
      let high = 0;
      run(m, 36 / v + 3, at(m, v), () => (high = Math.max(high, m.p[1])));
      expect(high, `up at ${v}`).toBeLessThan(2);
    }
  });

  it("flies off an edge: three metres are fine, four are not", () => {
    for (const [h, v, fine] of [[1, 4, true], [2, 12.5, true], [3, 3, true], [3, 8, true], [3, 12.5, true], [4.2, 8, false], [4.2, 12.5, false]] as const) {
      const m = on(new Yard().box(-5, 5, -1, h, -60, 0).solid(), [0, h, v > 9 ? -40 : -16]);
      const said = run(m, v > 9 ? 7 : 4 + 18 / v, at(m, v));
      expect(did(said, "crash").length === 0, `${h} m at ${v}`).toBe(fine);
      if (fine && h > 1.5 && v > 6) {
        const [e] = did(said, "jump");
        expect(e.height).toBeGreaterThan(h - 0.5);
        expect(e.length).toBeGreaterThan(3);
        expect(jumpPay(e.length, e.height) > 0).toBe(e.length >= JUMP.from);
      }
    }
    // A ramp up, and off it: for this he has come.
    const m = on(new Yard().ramp(-2, 2, 0, 6, 0, 1.3).solid(), [0, 0, -40]);
    const said = run(m, 7, () => ({ gas: 1 }));
    expect(did(said, "crash").length).toBe(0);
    expect(did(said, "jump")[0].length).toBeGreaterThan(5);
  });

  it("slides along a wall, knocks against one, and at speed throws him over it", () => {
    const solid = new Yard().box(-60, 60, -1, 3, 0, 0.5).solid();
    const into = (degrees: number, v: number): { m: Moped; said: MopedEvent[] } => {
      const a = (degrees * Math.PI) / 180;
      const d = v > 9 ? 34 : 14;
      const m = on(solid, [-Math.cos(a) * d - 5, 0, -Math.sin(a) * d - 1.2], Math.PI / 2 - a);
      return { m, said: run(m, d / v + (v > 9 ? 5 : 4), at(m, v)) };
    };
    for (const v of [3, 6, 12.5]) {
      const { m, said } = into(20, v);
      expect(did(said, "crash").length, `along it at ${v}`).toBe(0);
      expect(m.speed).toBeGreaterThan(v * 0.8);
      expect(m.p[2]).toBeLessThan(0);
    }
    const slow = into(90, 4.5);
    expect(slow.m.state).toBe("ride");
    expect(did(slow.said, "bump").length).toBeGreaterThan(0);
    expect(slow.m.p[2]).toBeLessThan(-0.5);
    const fast = into(90, 12.5);
    const [e] = did(fast.said, "crash");
    expect(e.hard).toBeGreaterThan(RIDE.crash);
    // Ahead, and up.
    expect(e.v[2]).toBeGreaterThan(2);
    expect(e.v[1]).toBeGreaterThan(2);
    // It lies on its side, and comes to rest; then he picks it up.
    run(fast.m, 4);
    const turned = fast.m.pose.rolled[0];
    run(fast.m, 0.5);
    expect(Math.abs(fast.m.pose.rolled[0] - turned)).toBeGreaterThan(0.15);
    run(fast.m, 12);
    expect(fast.m.state).toBe("down");
    expect(Math.abs(fast.m.pose.lean)).toBeGreaterThan(1.2);
    expect(fast.m.still).toBe(true);
    fast.m.lift();
    run(fast.m, 2);
    expect(fast.m.state).toBe("stand");
    expect(Math.abs(fast.m.pose.lean)).toBeLessThan(0.2);
  });

  it("coughs in shallow water and is gone in deep", () => {
    const beach = new Yard().solid((_, z) => -Math.max(0, z) * 0.06, "sand");
    const m = on(beach, [0, 0, -8], 0, () => 0);
    let first = 0;
    const said = run(m, 30, () => ({ gas: 1 }), () => {
      if (!first && m.pose.wet > RIDE.cough) first = m.p[2];
    });
    const [cough] = did(said, "cough");
    expect(cough.pos[2]).toBeGreaterThan(4);
    expect(cough.pos[2]).toBeCloseTo(first, 0);
    // It cannot be lost on a beach: on his own legs he gets it no further out than to his waist, and back up where it dries.
    expect(did(said, "gone").length).toBe(0);
    expect(m.pose.wet).toBeLessThan(0.9);
    const dry = run(m, 16, () => ({ brake: 1 }));
    expect(did(dry, "start").length).toBe(1);
    expect(m.pose.wet).toBeLessThan(0.1);
    // Off the end of a pier it is another thing.
    const pier = new Yard().box(-2, 2, -9, 1.2, -30, 0).solid(() => -4, "sand");
    const over = on(pier, [0, 1.2, -28], 0, () => 0);
    expect(did(run(over, 8, () => ({ gas: 1 })), "gone").length).toBe(1);
    expect(over.state).toBe("down");
  });

  it("is the same ride twice, to the last bit", () => {
    const yard = new Yard().box(-3, 3, -1, 0.2, 20, 40).ramp(4, 9, 10, 18, 0, 1.2).box(-12, -9, -1, 2, -20, 60);
    const ride = (): number[] => {
      const m = on(yard.solid((x, z) => 0.2 * Math.sin(x * 0.3) * Math.cos(z * 0.21)), [0, 0, 0], 0.1);
      const row: number[] = [];
      run(m, 14, (t) => ({ gas: Math.sin(t * 2.3) > -0.5 ? 1 : 0, steer: Math.sin(t * 1.7) * 0.8, brake: Math.sin(t * 2.3) < -0.7 ? 1 : 0, hard: Math.sin(t * 5.1) > 0.98 }), (t) => {
        if (Math.round(t * 120) % 30 === 0) row.push(...m.p, m.yaw, m.pose.pitch, m.pose.lean, m.pose.revs);
      });
      return row;
    };
    expect(ride()).toEqual(ride());
  });
});

// ---------------------------------------------------------------- anywhere, with anybody

describe("two hundred rides by somebody who has never driven", () => {
  it("never ends in a wall, under the ground or over the roofs", () => {
    let seed = 11;
    const rnd = (): number => (seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296;
    // A small hilly town: blocks of every height with lanes between them, ramps, stairs, a wall with a gap, awnings.
    const hill = (x: number, z: number): number => 1.4 * Math.sin(x * 0.07) * Math.cos(z * 0.06) + 0.02 * x;
    const town = new Yard();
    for (let i = -5; i <= 5; i++)
      for (let j = -5; j <= 5; j++) {
        const [x, z] = [i * 9 + rnd() * 2, j * 9 + rnd() * 2];
        const y = hill(x + 2.5, z + 2.5);
        const h = [0.15, 0.22, 0.5, 0.8, 1.2, 2.2, 3, 6][Math.floor(rnd() * 8)];
        const [w, d] = [2 + rnd() * 4, 2 + rnd() * 4];
        const kind = rnd();
        if (kind < 0.62) town.box(x, x + w, y - 2, y + h, z, z + d);
        else if (kind < 0.8) town.ramp(x, x + w, z, z + d, y - 0.1, y + 0.4 + rnd() * 1.8);
        else if (kind < 0.9) for (let k = 0; k < 9; k++) town.box(x, x + 2.4, y - 2, y + 0.17 * (k + 1), z + k * 0.3, z + 6);
        else town.box(x, x + w, y + 1.1 + rnd() * 1.4, y + 2.9, z, z + 1.2, "wood");
      }
    const solid = town.solid(hill);
    let crashes = 0;
    let far = 0;
    for (let k = 0; k < 200; k++) {
      const start: V3 = [(rnd() - 0.5) * 80, 0, (rnd() - 0.5) * 80];
      start[1] = hill(start[0], start[2]);
      const m = createMoped({ solid, water: DRY });
      m.place(start, rnd() * 6.28);
      // Not from inside a house.
      if (deep(solid, m) > 0 || solid.ray([start[0], start[1] + 0.1, start[2]], [0, 1, 0], 12, sky)) continue;
      m.mount([]);
      const h: MopedHands = { ...NOTHING, gas: 1 };
      let until = 0;
      let ground = m.p[1];
      let high = 0;
      for (let i = 0; i < 12 * 120 && m.state === "ride"; i++) {
        if (i * DT > until) {
          until += 0.25 + rnd() * 2;
          h.steer = rnd() < 0.3 ? 0 : Math.max(-1, Math.min(1, (rnd() * 2 - 1) * 1.3));
          h.gas = rnd() < 0.8 ? 1 : 0;
          h.brake = h.gas === 0 && rnd() < 0.5 ? 1 : 0;
          h.hard = rnd() < 0.08;
        }
        const said: MopedEvent[] = [];
        m.step(h, DT, said);
        crashes += did(said, "crash").length;
        if (m.pose.air === 0) ground = m.p[1];
        high = Math.max(high, m.p[1] - ground);
      }
      far += Math.hypot(m.p[0] - start[0], m.p[2] - start[2]);
      const where = `ride ${k}, at ${m.p.map((v) => v.toFixed(1)).join(", ")}`;
      expect(Number.isFinite(m.p[0] + m.p[1] + m.p[2] + m.yaw + m.pose.pitch), where).toBe(true);
      expect(m.p[1], where).toBeGreaterThan(solid.ground(m.p[0], m.p[2]) - 0.35);
      expect(deep(solid, m), where).toBeLessThan(0.06);
      expect(high, where).toBeLessThan(6);
    }
    // They did go somewhere, and most of them came home.
    expect(far / 200).toBeGreaterThan(8);
    expect(crashes).toBeLessThan(110);
  }, 90_000);
});

// ---------------------------------------------------------------- the mountain

const WORLD = join(__dirname, "../../public/dyning/world.v1.bin");
const MODEL = join(__dirname, "../../public/dyning/moped.v1.glb");
let sea: Sea;
let survey: Survey;
beforeAll(async () => {
  sea = createSea(await unpackWorld(Uint8Array.from(readFileSync(WORLD)).buffer));
  survey = surveyOf(sea.world);
});

describe("the mountain road", () => {
  type Drive = { seconds: number; said: MopedEvent[]; off: number; done: boolean; high: number; race: Extract<RideEvent, { k: "route" }>[]; coins: number };
  const drive = (way: typeof UP_THE_ROAD, bold: number, brake: number): Drive => {
    const race = mountainRace();
    const solid = createSolid({ ...noLand(), routes: [race] }, survey.groundAt, groundFabric(survey));
    // The clock of the island itself.
    const runs = createRuns(solid, { read: () => null, write: () => {} }, () => {});
    const life = createStore(new Memory()).readLife();
    const told: RideEvent[] = [];
    const left = new Set(race.coins);
    const d = createDriver(way, { bold, brake, wide: 2.2 });
    const [a, b] = [way[0], way[1]];
    const m = on(solid, [a[0], survey.groundAt(a[0], a[1]), a[1]], Math.atan2(b[0] - a[0], b[1] - a[1]));
    const said: MopedEvent[] = [];
    let t = 0;
    let off = 0;
    let high = 0;
    while (!d.done && t < 260 && m.state === "ride") {
      m.step(d.hands(m, DT), DT, said);
      t += DT;
      off = Math.max(off, d.off);
      high = Math.max(high, m.p[1] - survey.groundAt(m.p[0], m.p[2]));
      runs.step(m.p, "moped", m.yaw, m.speed, false, life, DT, told);
      for (const c of left) if (Math.hypot(m.p[0] - c[0], m.p[2] - c[2]) < 1) left.delete(c);
    }
    return { seconds: t, said, off, high, done: d.done, race: told.flatMap((e) => (e.k === "route" ? [e] : [])), coins: race.coins.length - left.size };
  };

  it("is driven down and up again without a fall, and in the time the medals are made of", () => {
    const down = drive(DOWN_THE_ROAD, 0.95, 5.6);
    expect(down.done).toBe(true);
    expect(did(down.said, "crash").length).toBe(0);
    expect(down.off).toBeLessThan(1.6);
    expect(down.high).toBeLessThan(1.2);
    // Gold is for somebody who drives nearly as well as he does; bronze is for whoever stays on the road.
    const [start, ...rest] = down.race;
    const end = rest.pop()!;
    expect([start.did, end.did, end.medal, end.best]).toEqual(["start", "end", "gold", true]);
    expect(rest.length).toBe(mountainRace().gates.length - 1);
    expect(rest.every((e, i) => e.did === "gate" && e.gate === i + 1)).toBe(true);
    // Behind the finish is the gate of the town, at x -46, and a house not four metres behind that: at full speed he has to be able to stop.
    expect(-46 - RACE.to[0]).toBeGreaterThan(RIDE.top ** 2 / (2 * RIDE.brake) + 5);
    const { gold, silver, bronze } = medalsOf(mountainRace());
    expect(end.seconds).toBeGreaterThan(80);
    expect(gold / end.seconds).toBeGreaterThan(1.08);
    expect(gold / end.seconds).toBeLessThan(1.2);
    expect(silver).toBeGreaterThan(gold * 1.1);
    expect(bronze).toBeGreaterThan(silver * 1.15);
    // Some coins lie where he drives anyway, and the others are for the next time.
    expect(down.coins).toBeGreaterThan(mountainRace().coins.length * 0.5);
    const up = drive(UP_THE_ROAD, 0.82, 5.2);
    expect(up.done).toBe(true);
    expect(did(up.said, "crash").length).toBe(0);
    expect(up.seconds).toBeLessThan(170);
    // From below it is only a road.
    expect(up.race.some((e) => e.did === "end")).toBe(false);
    expect(Math.hypot(ROAD[0][0] - ROAD[ROAD.length - 1][0], ROAD[0][1] - ROAD[ROAD.length - 1][1])).toBeGreaterThan(200);
  }, 60_000);
});

// ---------------------------------------------------------------- what is said and drawn

describe("the machine and the words", () => {
  it("is built where the tables say: seat, grips, pegs, rack, lamp and smoke", () => {
    if (!existsSync(MODEL)) return;
    const b = readFileSync(MODEL);
    const j = JSON.parse(b.toString("utf8", 20, 20 + b.readUInt32LE(12))) as { nodes: { name: string; translation?: number[]; children?: number[] }[] };
    const place = new Map<string, number[]>();
    const walk = (i: number, o: number[]): void => {
      const n = j.nodes[i];
      const p = o.map((v, k) => v + (n.translation?.[k] ?? 0));
      place.set(n.name, p);
      for (const c of n.children ?? []) walk(c, p);
    };
    const child = new Set(j.nodes.flatMap((n) => n.children ?? []));
    j.nodes.forEach((_, i) => {
      if (!child.has(i)) walk(i, [0, 0, 0]);
    });
    const { seat, grip, peg, board, lamp, tail, smoke, head, half, wheel } = MACHINE;
    const mirror = (q: readonly number[]): number[] => [-q[0], q[1], q[2]];
    for (const [name, q] of Object.entries({ seat, grip_L: grip, grip_R: mirror(grip), foot_L: peg, foot_R: mirror(peg), board, lamp, tail, smoke, fork: head, wheel_front: [0, wheel, half], wheel_rear: [0, wheel, -half] }))
      q.forEach((v, k) => expect(place.get(name)?.[k], `${name} ${k}`).toBeCloseTo(v, 3));
    for (const name of ["body", "stand", "strap", "far"]) expect(place.has(name), name).toBe(true);
    expect(b.length).toBeLessThan(350 * 1024);
  });

  it("puts his hands where the grips are when it leans and turns", () => {
    const m = on(new Yard().solid(), [3, 0, 5], 0.7);
    run(m, 3, () => ({ gas: 1 }));
    run(m, 0.6, () => ({ gas: 1, steer: 1 }));
    const q: MopedPose = m.look(1);
    expect(q.lean).toBeGreaterThan(0.3);
    const hand: V3 = [0, 0, 0];
    onIt(q, onFork(q.steer, MACHINE.grip, [0, 0, 0]), hand);
    hand.forEach((v, i) => expect(q.hold.hands[0][i]).toBeCloseTo(v, 6));
    // Over to the right: that hand is the lower one.
    expect(q.hold.hands[1][1]).toBeLessThan(q.hold.hands[0][1] - 0.15);
  });

  it("says what is so, briefly", () => {
    const all = [...Object.values(WORDS).flatMap((q) => [[q.who, q.borrowed], [q.who, q.back], [q.who, q.away]]), ...JUMP_POSTS.map((q) => [q.who, q.text]), ...SUNK.map((q) => [q.who, q.text]), [HOME.who, HOME.text], ["radio", RACE.about]];
    for (const [who, text] of all) {
      expect(text.length, text).toBeLessThanOrEqual(110);
      if (who !== "pelle") expect(text, text).not.toMatch(/!/);
      expect(text, text).not.toMatch(/[—–]/);
    }
    expect(new Set(all.map(([, text]) => text)).size).toBe(all.length);
    expect(new Set(MOPEDS.map((q) => q.id)).size).toBe(MOPEDS.length);
    for (const q of MOPEDS) expect(WORDS[q.id].who).toBe(q.whose);
    expect(jumpWords(9.2)).toBe("Moped, 9 m. The moped is fine.");
    expect(jumpWords(9.6)).toBe("Moped, 10 m. The moped is thinking about it.");
    expect([jumpPay(4.9, 3), jumpPay(5, 0), jumpPay(9, 1) > jumpPay(7, 1), jumpPay(90, 9)]).toEqual([0, 20, true, JUMP.most]);
  });

  it("takes a thumb and two keys for the same thing", () => {
    expect(handsOn({ x: 0, y: 1, jump: false })).toMatchObject({ gas: 1, brake: 0, steer: 0, hard: false });
    expect(handsOn({ x: -0.707, y: 0.707, jump: false })).toMatchObject({ gas: 1, steer: -1 });
    expect(handsOn({ x: 0, y: -1, jump: true })).toMatchObject({ gas: 0, brake: 1, hard: true });
    expect(handsOn({ x: 0.04, y: 0.05, jump: false })).toMatchObject({ gas: 0, brake: 0, steer: 0 });
  });
});

// ---------------------------------------------------------------- in the game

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

describe("in the game", () => {
  /** On the real beach: a long quay one can drive off at one end and not at the other, a pier, and a hammock, which makes it his home. */
  function play(routes: Route[] = [], racks: V3[] = []) {
    const g = survey.groundAt;
    const yard = new Yard().box(-60, -4, 0, 5, -52, -47).box(-61, -60, 0, 9, -54, -45).box(28, 34, -6, 1.6, -44, 14, "wood").file();
    yard.spots.push({ id: "bed", k: "hammock", p: [-68, g(-68, -41) + 0.6, -41], yaw: 0, note: "hemma" });
    yard.spots.push(...racks.map((p, i) => ({ id: `rack-${i}`, k: "rack" as const, p, yaw: 0 })));
    yard.routes.push(...routes);
    const land = createSolid(joinLand([yard]), g, groundFabric(survey));
    const s = createGameState(sea, SOLIDS, createStore(new Memory()), land, { time: 88, at: "plask", walker: createWalker });
    let mopeds: Mopeds | null = null;
    s.invite((ways) => (mopeds = createMopeds(ways)));
    const told: RideEvent[] = [];
    const step = (keys: Partial<Steps> = {}, view = 0): void => {
      s.step({ surf: { steer: 0, lean: 0, crouch: false }, foot: { ...STILL, ...keys } }, view, 1 / 60);
      told.push(...s.events);
    };
    const wait = (seconds: number, keys: Partial<Steps> = {}): void => {
      for (let i = 0; i < seconds * 60; i++) step(keys);
    };
    const press = (key: "act" | "board", after: number): void => {
      step({ [key]: true });
      step({ [key]: true });
      wait(after);
    };
    const all = <K extends RideEvent["k"]>(k: K): Extract<RideEvent, { k: K }>[] => told.flatMap((e) => (e.k === k ? [e as Extract<RideEvent, { k: K }>] : []));
    return { s, land, told, step, wait, press, all, mopeds: mopeds! as Mopeds };
  }
  type Game = ReturnType<typeof play>;
  /** He stands beside it with the board under his arm, and looks at it. */
  function beside(g: Game, p: V3, yaw: number): void {
    const { s, mopeds } = g;
    mopeds.put("fyren", p, yaw);
    s.goTo("home");
    g.wait(2.5);
    const to: V3 = [p[0] - Math.cos(yaw) * 1, p[1], p[2] + Math.sin(yaw) * 1];
    s.put(to, yaw + Math.PI / 2);
    g.wait(0.6);
    expect(s.hud().prompt).toEqual({ key: "borrow", name: "the keeper's moped" });
  }

  it("has a key to get off by, for whoever has nothing but a thumb to press it with", () => {
    const g = play();
    const { s, mopeds } = g;
    beside(g, [-56, 5, -49.5], Math.PI / 2);
    g.press("act", 0.8);
    expect(mopeds.his?.id).toBe("fyren");
    // The thumb's key is there as long as there is something for it to do (input/touch.ts), and on a keyboard nothing stands in the picture while he drives.
    for (let i = 0; i < 90; i++) {
      g.step({ y: 1 });
      expect(s.hud().prompt, `step ${i}`).toEqual({ key: "off", name: "seat", quiet: true });
    }
    // Once he has stood there for a while it is worth saying to everybody.
    g.wait(4, { y: -1 });
    g.wait(3.5);
    expect(s.man().pose.move).toBe("moped");
    expect(s.hud().prompt).toEqual({ key: "off", name: "seat", quiet: false });
    g.press("act", 2);
    expect(mopeds.his).toBeNull();
    expect(s.hud().prompt?.key).not.toBe("off");
  });

  it("is borrowed, carries him and his board, pays for a jump, and is left on its stand", () => {
    const g = play();
    const { s, mopeds } = g;
    beside(g, [-56, 5, -49.5], Math.PI / 2);
    expect(s.board().at).toBe("arm");
    g.press("act", 0.8);
    expect(mopeds.his?.id).toBe("fyren");
    expect(s.man().pose.move).toBe("moped");
    expect(s.board().at).toBe("rack");
    expect(mopeds.his?.loaded).toBe(true);
    expect(g.all("moped").map((e) => e.did)).toContain("start");
    const had = s.life.money;
    // Along the quay, and off the end of it.
    let slip = 0;
    let gap = 0;
    for (let i = 0; i < 60 * 9 && !g.all("moped").some((e) => e.did === "jump" || e.did === "crash"); i++) {
      g.step({ y: 1 });
      const { pos, pose } = s.man();
      const [l, r] = pose.grip;
      const q = mopeds.his!.look(0);
      expect(q.state).toBe("ride");
      // His hands are said where the machine is drawn, not where it was a step ago.
      slip = Math.max(slip, Math.abs(Math.hypot((l![0] + r![0]) / 2 - pos[0], (l![2] + r![2]) / 2 - pos[2]) - Math.hypot((q.hold.hands[0][0] + q.hold.hands[1][0]) / 2 - q.p[0], (q.hold.hands[0][2] + q.hold.hands[1][2]) / 2 - q.p[2])));
      gap = Math.max(gap, Math.hypot(s.board().pos[0] - pos[0], s.board().pos[2] - pos[2]));
    }
    expect(slip).toBeLessThan(0.12);
    expect(gap).toBeLessThan(0.75);
    const [jump] = g.all("moped").filter((e) => e.did === "jump");
    expect(jump.length).toBeGreaterThan(5);
    const [paid] = g.all("money").filter((e) => e.for.startsWith("Moped"));
    expect(paid.for).toMatch(/^Moped, \d+ m\. The moped is/);
    expect(s.life.money).toBeGreaterThanOrEqual(had + paid.sum);
    expect(paid.sum).toBeGreaterThanOrEqual(20);
    // He wants off, and holds the gas all the same: first it stands.
    const fast = Math.hypot(s.man().vel[0], s.man().vel[2]);
    expect(fast).toBeGreaterThan(8);
    g.step({ act: true, y: 1 });
    g.wait(4, { y: 1 });
    expect(mopeds.his).toBeNull();
    expect(s.man().pose.move).toBe("ground");
    g.wait(1);
    const it_ = mopeds.all.find((q) => q.id === "fyren")!;
    const q = it_.look(1);
    expect([q.state, q.stand, it_.runs]).toEqual(["stand", 1, false]);
    // His board stays on it until he takes it.
    expect(s.board().at).toBe("rack");
    // Somebody has written about it.
    g.wait(12);
    expect(s.feed.some((p) => p.text === WORDS.fyren.borrowed)).toBe(true);
  }, 60_000);

  it("throws him over the handlebars, lies there, and is picked up", () => {
    const g = play();
    const { s, mopeds } = g;
    beside(g, [-12, 5, -49.5], -Math.PI / 2);
    g.press("act", 0.8);
    expect(mopeds.his?.id).toBe("fyren");
    for (let i = 0; i < 60 * 9 && !g.all("moped").some((e) => e.did === "crash"); i++) g.step({ y: 1 });
    expect(g.all("moped").filter((e) => e.did === "crash").length).toBe(1);
    expect(mopeds.his).toBeNull();
    g.wait(4);
    expect(g.all("tumble").length).toBeGreaterThan(0);
    expect(s.man().pose.move).toBe("ground");
    const it_ = mopeds.all.find((q) => q.id === "fyren")!;
    expect(it_.look(1).state).toBe("down");
    const [x, y, z] = it_.p;
    expect(y).toBeCloseTo(5, 0);
    s.put([x + 1, 5, z], -Math.PI / 2);
    g.wait(0.8);
    expect(s.hud().prompt?.key).toBe("lift");
    g.press("act", 1.6);
    expect(it_.look(1).state).toBe("stand");
    expect(s.hud().prompt?.key).toBe("borrow");
  }, 60_000);

  it("runs its own route once more with the same key: he sits on it again behind the flag, also when it has thrown him, and the board hangs where it hung", () => {
    // Along the quay to the west, with a wall across it before the bell.
    const g = play([{
      id: "kajen", name: "Kajen", about: "A quay.", grade: 1, wheels: true, start: [-20, 5, -49.5, -Math.PI / 2],
      gates: [[-32, 6, -49.5, 2], [-44, 6, -49.5, 2], [-70, 6, -49.5, 2]], coins: [], line: [{ p: [-20, 5, -49.5] }, { p: [-70, 5, -49.5] }],
    }]);
    const { s, mopeds } = g;
    beside(g, [-7, 5, -49.5], -Math.PI / 2);
    g.press("act", 0.8);
    const runs = (): string[] => g.all("route").map((e) => e.did);
    const atTheFlag = (): void => {
      expect(mopeds.his?.id).toBe("fyren");
      const { pos: [x, , z], pose } = s.man();
      expect(pose.move).toBe("moped");
      expect(x).toBeGreaterThan(-20);
      expect(Math.hypot(x + 20, z + 49.5)).toBeLessThan(3);
      expect(mopeds.his!.look(1).state).toBe("ride");
      expect(s.board().at).toBe("rack");
      expect(Math.hypot(s.board().pos[0] - x, s.board().pos[2] - z)).toBeLessThan(0.8);
      expect(mopeds.his!.loaded).toBe(true);
      expect(s.hud().veil).toBeLessThan(0.05);
    };
    for (let i = 0; i < 60 * 6 && s.man().pos[0] > -36; i++) g.step({ y: 1 });
    expect(runs()).toEqual(["start", "gate"]);
    expect(s.hud().again).toBe("Kajen");
    s.back();
    g.wait(1.6);
    atTheFlag();
    // The clock waits until he drives.
    g.wait(4);
    expect(runs()).toEqual(["start", "gate", "again"]);
    for (let i = 0; i < 60 * 9 && !g.all("moped").some((e) => e.did === "crash"); i++) g.step({ y: 1 });
    expect(mopeds.his).toBeNull();
    g.wait(3);
    expect(runs()).toEqual(["start", "gate", "again", "start", "gate", "gate", "lost"]);
    expect(s.hud().again).toBe("Kajen");
    s.back();
    g.wait(1.6);
    atTheFlag();
    g.wait(1, { y: 1 });
    expect(runs().at(-1)).toBe("start");
    // Off it, dry, and with nothing behind him: the key does nothing.
    g.press("act", 3);
    g.wait(21);
    const at = s.man().pos;
    s.back();
    g.wait(1);
    expect(s.mode).toBe("foot");
    expect(Math.hypot(s.man().pos[0] - at[0], s.man().pos[2] - at[2])).toBeLessThan(0.05);
  }, 60_000);

  /** Along the quay to where he is at x, looking the way he goes. */
  function along(g: Game, x: number): void {
    const view = Math.sign(x - g.s.man().pos[0]) * (Math.PI / 2);
    for (let i = 0; i < 60 * 20 && Math.abs(g.s.man().pos[0] - x) > 0.4; i++) g.step({ y: 1 }, view);
    g.wait(0.4);
    expect(g.s.man().pos[0]).toBeCloseTo(x, 0);
  }
  /** From all of his board to the line of one of them, m: flat, or 9 when it is over it or under it. */
  function clear(g: Game, id: string): number {
    const { p, yaw } = g.mopeds.all.find((q) => q.id === id)!;
    const b = g.s.board();
    const [s1, c1] = [Math.sin(yaw), Math.cos(yaw)];
    return Math.min(
      ...[-0.9, -0.45, 0, 0.45, 0.9].map((k) => {
        const [x, y, z] = [0, 1, 2].map((i) => b.pos[i] + b.forward[i] * k - p[i]);
        const l = Math.max(-0.66, Math.min(0.66, x * s1 + z * c1));
        return y < -0.3 || y > 1.3 ? 9 : Math.hypot(x - s1 * l, z - c1 * l);
      }),
    );
  }

  it("is nothing his board turns up in when he whistles, wherever somebody has left it", () => {
    const whistled = (moped: V3 | null) => {
      const g = play();
      g.s.goTo("home");
      g.wait(2.5);
      g.s.put([-57, 5, -49.5], Math.PI / 2);
      g.wait(0.6);
      g.press("board", 1);
      expect(g.s.board().at).toBe("ground");
      along(g, -24);
      // While he has his back to it somebody leaves one on the way he came.
      if (moped) g.mopeds.put("kajen", moped, 0.4);
      for (let i = 0; i < 2; i++) g.step({ board: true }, Math.PI / 2);
      for (let i = 0; i < 60 * 5 && g.all("board").at(-1)!.did !== "come"; i++) g.step({}, Math.PI / 2);
      const b = g.s.board();
      expect(b.at).toBe("ground");
      expect(Math.hypot(b.pos[0] - g.s.man().pos[0], b.pos[2] - g.s.man().pos[2])).toBeLessThan(10);
      return { g, b };
    };
    const { b } = whistled(null);
    const { g } = whistled([b.pos[0], 5, b.pos[2]]);
    expect(clear(g, "kajen")).toBeGreaterThan(0.6);
  }, 60_000);

  it("keeps the board that hangs on it when he whistles beside it, and it answers from there", () => {
    const g = play();
    const { s, mopeds } = g;
    beside(g, [-56, 5, -49.5], Math.PI / 2);
    g.press("act", 0.8);
    g.press("act", 2);
    expect(mopeds.his).toBeNull();
    expect(s.board().at).toBe("rack");
    along(g, -50);
    g.press("board", 1.5);
    const said = g.all("board");
    expect(said.slice(-2).map((e) => e.did)).toEqual(["whistle", "here"]);
    expect(Math.hypot(said.at(-1)!.pos![0] - s.board().pos[0], said.at(-1)!.pos![2] - s.board().pos[2])).toBeLessThan(0.05);
    // And it goes where the moped goes, as before.
    along(g, -55.2);
    g.press("act", 0.8);
    expect(mopeds.his?.id).toBe("fyren");
    expect(mopeds.his!.loaded).toBe(true);
    for (let i = 0; i < 60 * 2; i++) g.step({ y: 1 });
    const { pos } = s.man();
    expect(pos[0]).toBeGreaterThan(-50);
    expect(Math.hypot(s.board().pos[0] - pos[0], s.board().pos[2] - pos[2])).toBeLessThan(0.75);
  }, 60_000);

  it("has no board any more when he has whistled it off it, also when that went to another rack", () => {
    const g = play([], [[-20, 5, -51]]);
    const { s, mopeds } = g;
    beside(g, [-56, 5, -49.5], Math.PI / 2);
    g.press("act", 0.8);
    g.press("act", 2);
    const it_ = mopeds.all.find((q) => q.id === "fyren")!;
    expect(it_.loaded).toBe(true);
    along(g, -26);
    // He looks back to it, and the rack is behind him.
    for (let i = 0; i < 2; i++) g.step({ board: true }, -Math.PI / 2);
    for (let i = 0; i < 60 * 5 && g.all("board").at(-1)!.did !== "come"; i++) g.step({}, -Math.PI / 2);
    expect(s.board().at).toBe("rack");
    expect(Math.hypot(s.board().pos[0] + 20, s.board().pos[2] + 51)).toBeLessThan(1);
    g.step();
    expect(it_.loaded).toBe(false);
  }, 60_000);

  it("is home again in the morning, whether he has watched the sun come up or slept", () => {
    const g = play();
    const { s, mopeds } = g;
    const it_ = mopeds.all.find((q) => q.id === "fyren")!;
    const own = [...it_.p];
    const off = (): number => Math.hypot(it_.p[0] - own[0], it_.p[2] - own[2]);
    s.goTo("home");
    g.wait(2.5);
    for (const [from, to, home] of [
      [0.2, 0.26, true],
      [0.85, 0.3, true],
      [0.3, 0.85, false],
      [0.3, 0.2, false],
    ] as const) {
      s.day = from;
      g.step();
      // On the mountain, and nobody near who would see it go.
      mopeds.put("fyren", [40, survey.groundAt(40, -300), -300], 0);
      g.step();
      expect(off()).toBeGreaterThan(300);
      s.day = to;
      g.step();
      if (home) expect(off(), `${from} to ${to}`).toBeLessThan(0.1);
      else expect(off(), `${from} to ${to}`).toBeGreaterThan(300);
    }
  }, 60_000);

  it("is not there before its picture is", () => {
    const g = play();
    const { s, mopeds } = g;
    beside(g, [-30, 5, -49.5], 0);
    mopeds.drawn = false;
    g.wait(0.2);
    expect(s.hud().prompt?.key).not.toBe("borrow");
    // The view says so, with the first frame that shows them.
    mopeds.drawn = true;
    g.wait(0.2);
    expect(s.hud().prompt?.key).toBe("borrow");
  }, 60_000);

  it("is a thing that stands there: he goes round it, and does not drive another one through it", () => {
    const g = play();
    const { s, mopeds } = g;
    const line = (): number => Math.hypot(s.man().pos[0] + 30, Math.max(0, Math.abs(s.man().pos[2] + 49.5) - 0.66));
    mopeds.put("kajen", [-30, 5, -49.5], 0);
    s.goTo("home");
    g.wait(2.5);
    // From both sides, straight at it: he stands before it, and his legs stand as well.
    for (const from of [-1, 1]) {
      s.put([-30 + from * 2.2, 5, -49.5], -from * (Math.PI / 2));
      g.wait(0.5);
      let near = 9;
      for (let i = 0; i < 60 * 2.5; i++) {
        g.step({ y: 1 }, -from * (Math.PI / 2));
        near = Math.min(near, line());
      }
      expect(near).toBeGreaterThan(0.38);
      expect(near).toBeLessThan(0.75);
      expect(s.man().pose.speed).toBeLessThan(0.5);
      expect(Math.sign(s.man().pos[0] + 30)).toBe(from);
    }
    // With a jump he is over it.
    s.put([-32.6, 5, -49.5], Math.PI / 2);
    g.wait(0.5);
    for (let i = 0; i < 60 * 1.6; i++) g.step({ y: 1, run: true, jump: i > 22 && i < 40 }, Math.PI / 2);
    expect(s.man().pos[0]).toBeGreaterThan(-29.4);
    // At walking pace it is a knock, and at speed he goes on without it.
    beside(g, [-34, 5, -49.5], Math.PI / 2);
    g.press("act", 0.8);
    const hit = mopeds.all.find((q) => q.id === "kajen")!;
    /** From the one he sits on to the line of the other, m. */
    const apart = (): number => {
      const q = mopeds.his!.look(1);
      const { p, yaw } = hit.look(1);
      const [s1, c1] = [Math.sin(yaw), Math.cos(yaw)];
      return Math.min(
        ...[-0.63, 0, 0.63].map((e) => {
          const x = q.p[0] + Math.sin(q.yaw) * e - p[0];
          const z = q.p[2] + Math.cos(q.yaw) * e - p[2];
          const l = Math.max(-0.72, Math.min(0.72, x * s1 + z * c1));
          return Math.hypot(x - s1 * l, z - c1 * l);
        }),
      );
    };
    let gap = 9;
    for (let i = 0; i < 60 * 2.2; i++) {
      g.step({ y: 0.6 });
      gap = Math.min(gap, apart());
    }
    expect(gap).toBeGreaterThan(0.3);
    expect(gap).toBeLessThan(0.5);
    expect(mopeds.his?.id).toBe("fyren");
    expect(g.all("moped").some((e) => e.did === "crash")).toBe(false);
    expect(g.all("moped").some((e) => e.did === "bump")).toBe(true);
    // It is no rock: over it goes, away from him, lies about where it stood, and can be picked up.
    expect(hit.look(1).state).toBe("down");
    expect(hit.look(1).lean).toBeLessThan(-1);
    expect(hit.p[0]).toBeGreaterThan(-30.02);
    expect(hit.p[0]).toBeLessThan(-29.2);
    g.press("act", 2);
    mopeds.put("kajen", [-30, 5, -49.5], 0);
    beside(g, [-55, 5, -49.5], Math.PI / 2);
    g.press("act", 0.8);
    for (let i = 0; i < 60 * 9 && mopeds.his; i++) g.step({ y: 1 });
    expect(g.all("moped").some((e) => e.did === "crash")).toBe(true);
    expect(mopeds.all.find((q) => q.id === "fyren")!.p[0]).toBeLessThan(-30.3);
    expect(hit.look(1).state).toBe("down");
  }, 60_000);

  it("is not lost in the sea: he swims, and it stands where he got on", () => {
    const g = play();
    const { s, mopeds } = g;
    const [x, z] = [31, -40];
    beside(g, [x, 1.6, z], 0);
    g.press("act", 0.8);
    for (let i = 0; i < 60 * 40 && mopeds.his; i++) g.step({ y: 1 });
    expect(g.all("moped").map((e) => e.did)).toEqual(expect.arrayContaining(["start", "gone"]));
    g.wait(3);
    expect(s.man().pose.move === "swim" || s.man().pose.move === "under" || s.mode === "surf").toBe(true);
    const it_ = mopeds.all.find((q) => q.id === "fyren")!;
    expect(it_.look(1).state).toBe("stand");
    expect(Math.hypot(it_.p[0] - x, it_.p[2] - z)).toBeLessThan(0.1);
  }, 60_000);
});
