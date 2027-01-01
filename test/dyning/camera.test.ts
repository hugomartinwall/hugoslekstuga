import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { beginner, carver, charger, hunter, trimmer } from "../../lib/dyning/bots/bots";
import { bearing, makeSight, type Bot } from "../../lib/dyning/bots/see";
import { SOLIDS } from "../../lib/dyning/content/places";
import { TUNE } from "../../lib/dyning/content/tune";
import { HELD } from "../../lib/dyning/input/hands";
import { noLand } from "../../lib/dyning/land/format";
import { createSolid, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { createRig, fovFor, type Rig } from "../../lib/dyning/render/camera";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import { createGameState, STATE } from "../../lib/dyning/sim/game-state";
import { sheetsAt, type Sheet } from "../../lib/dyning/sim/surface";
import { createWalker } from "../../lib/dyning/sim/walker";
import type { BreakId, Controls, Frame, V3 } from "../../lib/dyning/types";

/**
 * What the eye rides on. A camera that leaps a metre and back in one frame
 * is not seen in any still picture, and it is the first thing one feels: so
 * the robots surf here, sixty frames a second, and the camera is weighed.
 */

let sea: Sea;
beforeAll(async () => {
  const bin = readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"));
  sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
});

const DEG = Math.PI / 180;
const wrapped = (a: number): number => Math.atan2(Math.sin(a), Math.cos(a));
const at = (v: number[], q: number): number => [...v].sort((a, b) => a - b)[Math.floor(q * (v.length - 1))];

/** So many seconds of a robot's evening, seen: how hard the camera is pushed, m/s2, and how suddenly it turns, degrees a frame a frame. */
function film(bot: Bot, place: BreakId, seconds: number): { push: number[]; jolt: number[]; lost: number } {
  const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening, at: place });
  const sight = makeSight(state);
  const rig = createRig();
  const per = TUNE.hz / 60;
  const push: number[] = [];
  const jolt: number[] = [];
  const last: number[][] = [];
  let cuts = state.cuts;
  let lost = 0;
  for (let i = 0; i < seconds * 60; i++) {
    for (let k = 0; k < per; k++) state.step(bot.hands(sight.look()), 1 / TUNE.hz);
    if (state.cuts !== cuts) {
      cuts = state.cuts;
      rig.cut();
      last.length = 0;
    }
    const p = state.look().pos;
    rig.update({ rider: state.rider, p, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
    lost = Math.max(lost, Math.hypot(rig.pos[0] - p[0], rig.pos[1] - p[1], rig.pos[2] - p[2]));
    last.push([...rig.pos, ...rig.forward]);
    if (last.length > 3) last.shift();
    if (last.length < 3) continue;
    const bend = last[2].map((v, j) => v - 2 * last[1][j] + last[0][j]);
    push.push(Math.hypot(bend[0], bend[1], bend[2]) * 3600);
    jolt.push((Math.hypot(bend[3], bend[4], bend[5]) * 180) / Math.PI);
  }
  return { push, jolt, lost };
}

/** How far from the middle of the picture so much of him over his feet is: 1 is at the side of it, or at the top or the bottom. */
function spot(rig: Rig, p: V3, up: V3, h: number, aspect: number): { side: number; high: number } {
  const f = rig.forward;
  const flat = Math.hypot(f[0], f[2]);
  const d = [0, 1, 2].map((a) => p[a] + up[a] * h - rig.pos[a]);
  const deep = d[0] * f[0] + d[1] * f[1] + d[2] * f[2];
  if (deep < 0.2) return { side: Infinity, high: Infinity };
  const wide = deep * Math.tan((rig.fov * Math.PI) / 360);
  return { side: Math.abs(d[2] * f[0] - d[0] * f[2]) / flat / (wide * aspect), high: Math.abs(d[1] - deep * f[1]) / flat / wide };
}

/** Somewhere between his knees and his head he is in the picture. */
function shows(rig: Rig, p: V3, up: V3, aspect: number): boolean {
  return [0.5, 1, 1.5].some((h) => {
    const { side, high } = spot(rig, p, up, h, aspect);
    return side < 1 && high < 1;
  });
}

/** The pages it is played on, and how many pictures a second they give: a wide one, a phone held upright with the browser's bars and without, and one lying down. */
const PAGES = [
  [16 / 9, 60],
  [390 / 664, 30],
  [390 / 844, 60],
  [844 / 390, 120],
] as const;

/**
 * How calm a ride looks on one of them, until so many seconds after the wave has him (`hands` is told how long that is ago, less
 * than nothing before): how far down it looks, how steeply it stands over him, how much it turns in a second at its fastest, over
 * a tenth of one, how far to and fro, how far in all from the one end to the other, and how far from his nose it looks when it is
 * over, all in degrees; in how many pictures he is missing, and for how long in a row, s, he is so near the side of it that half of
 * him is cut off.
 */
function ridden(place: BreakId, time: number, seconds: number, hands: (since: number, sight: Parameters<Bot["hands"]>[0]) => Controls, page: number): { down: number; over: number; turn: number; sway: number; span: number; aside: number; missing: number; edge: number } {
  const [aspect, hz] = PAGES[page % PAGES.length];
  const state = createGameState(sea, SOLIDS, createStore(null), { time, at: place });
  const sight = makeSight(state);
  const rig = createRig();
  const ways: V3[] = [];
  const s = { down: 0, over: 0, turn: 0, sway: 0, span: 0, aside: 0, missing: 0, edge: 0 };
  let since = -1;
  let edge = 0;
  let way = 0;
  let round = 0;
  let least = 0;
  let most = 0;
  for (let i = 1; since < seconds; i++) {
    if (i > 50 * TUNE.hz) throw new Error(`no wave at ${place} in time`);
    state.step(hands(since, sight.look()), 1 / TUNE.hz);
    if (since >= 0) since += 1 / TUNE.hz;
    else if (state.rider.onFace > 0.5) since = 0;
    if (i % (TUNE.hz / hz)) continue;
    // Under water it is another picture.
    if (state.rider.mode === "fall") break;
    const { pos: p, up } = state.look();
    rig.update({ rider: state.rider, p, sea, time: state.time, dt: 1 / hz, aspect, calm: false, rumble: 0 });
    const f = rig.forward;
    s.down = Math.min(s.down, Math.asin(f[1]) / DEG);
    s.over = Math.max(s.over, Math.atan2(rig.pos[1] - p[1] - 0.95, Math.hypot(rig.pos[0] - p[0], rig.pos[2] - p[2])) / DEG);
    if (!shows(rig, p, up, aspect)) s.missing++;
    edge = spot(rig, p, up, 1, aspect).side > 0.85 ? edge + 1 / hz : 0;
    s.edge = Math.max(s.edge, edge);
    ways.push([...f]);
    if (ways.length > hz / 10 + 1) ways.shift();
    if (ways.length > 1) {
      const [a, b] = ways.slice(-2).map((v) => Math.atan2(v[0], v[2]));
      way += Math.abs(wrapped(b - a)) / DEG;
      round += wrapped(b - a) / DEG;
      least = Math.min(least, round);
      most = Math.max(most, round);
      s.aside = Math.abs(wrapped(b - Math.atan2(state.rider.f[0], state.rider.f[2]))) / DEG;
    }
    if (ways.length > hz / 10) s.turn = Math.max(s.turn, (Math.acos(Math.min(1, ways[0][0] * f[0] + ways[0][1] * f[1] + ways[0][2] * f[2])) / DEG) * 10);
  }
  s.sway = way - Math.abs(round);
  s.span = most - least;
  return s;
}

/** Turns his nose so many degrees from the way to the beach, and holds it there as a thumb does. */
function aim(sight: Parameters<Bot["hands"]>[0], off: number): number {
  const { nx, nz } = sight.w;
  const [x, , z] = sight.g.rider.p;
  const cos = Math.cos(off * DEG);
  const sin = Math.sin(off * DEG);
  return Math.max(-1, Math.min(1, 3 * bearing(sight, x + nx * cos - nz * sin, z + nz * cos + nx * sin)));
}

describe("the camera", () => {
  const cast: [string, () => Bot, BreakId][] = [
    ["somebody new", beginner, "langdans"],
    ["hard turns", carver, "langdans"],
    ["the tube", hunter, "strupen"],
    ["straight down the giant", charger, "mormor"],
  ];
  it.each(cast)("glides: %s", (_, bot, place) => {
    const { push, jolt, lost } = film(bot(), place, 45);
    // It was pushed at 300 at this mark before it had weight, and turned a whole degree in a frame.
    expect(at(push, 0.99)).toBeLessThan(110);
    expect(at(jolt, 0.99)).toBeLessThan(0.08);
    expect(at(jolt, 1)).toBeLessThan(0.4);
    // And with all its weight it is never left behind.
    expect(lost).toBeLessThan(20);
  });

  it.each(["langdans", "strupen", "plask", "mormor"] as const)("flies in over the wave at %s, and not through it", (place) => {
    const sheets: Sheet[] = [];
    for (let k = 0; k < 7; k++) {
      const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening + k * 1.9, at: place });
      const rig = createRig();
      rig.arrive(4.2);
      let deep = 0;
      for (let i = 0; i < 4.4 * 60; i++) {
        state.step({ steer: 0, lean: 0, crouch: false }, 1 / 60);
        if (state.rider.mode === "fall") break;
        rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
        sheetsAt(sea, rig.pos[0], rig.pos[2], state.time, sheets);
        let below = -1;
        for (let j = 0; j < sheets.length; j++) if (sheets[j].y < rig.pos[1]) below = j;
        if (below % 2 !== 0) deep++;
      }
      expect(deep).toBe(0);
    }
  });

  it("swings in to where he looks and never leaps, when he turns his back to the island on the way", () => {
    for (const key of [-1, 1]) {
      for (const from of [0, 0.8, 1.6]) {
        for (const hold of [1.2, 2]) {
          const state = createGameState(sea, SOLIDS, createStore(null));
          const rig = createRig();
          rig.arrive(4.2);
          let was: number[] | null = null;
          for (let i = 0; i < 4.4 * 60; i++) {
            const t = i / 60;
            state.step({ steer: t >= from && t < from + hold ? key : 0, lean: 0, crouch: false }, 1 / 60);
            if (state.rider.mode === "fall") break;
            rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
            const now: number[] = [...rig.pos, ...rig.forward];
            if (was) {
              const said = `key ${key} from ${from} s for ${hold} s, at ${t.toFixed(2)} s`;
              expect(Math.hypot(now[0] - was[0], now[1] - was[1], now[2] - was[2]), `m a picture, ${said}`).toBeLessThan(3);
              expect(Math.acos(Math.min(1, now[3] * was[3] + now[4] * was[4] + now[5] * was[5])) / DEG, `degrees a picture, ${said}`).toBeLessThan(6);
            }
            was = now;
          }
        }
      }
    }
  });

  it("forgets the flight it was on when he is carried somewhere else", () => {
    const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening, at: "plask" });
    const rig = createRig();
    const see = (): number => {
      const p = state.look().pos;
      rig.update({ rider: state.rider, p, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
      return Math.hypot(rig.pos[0] - p[0], rig.pos[1] - p[1], rig.pos[2] - p[2]);
    };
    rig.arrive(4.2);
    expect(see()).toBeGreaterThan(50);
    rig.cut();
    expect(see()).toBeLessThan(20);
  });

  it("knows water from the air in a hollow wave while he tumbles in it", () => {
    const sheets: Sheet[] = [];
    const n = { falls: 0, seen: 0, hollow: 0, wrong: 0, turns: 0 };
    for (let k = 0; k < 6; k++) {
      const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening + k * 37, at: "mormor" });
      const bot = beginner();
      const sight = makeSight(state);
      const rig = createRig();
      let was: boolean | null = null;
      for (let i = 0; i < 60 * 60; i++) {
        for (let j = 0; j < TUNE.hz / 60; j++) state.step(bot.hands(sight.look()), 1 / TUNE.hz);
        if (state.rider.mode !== "fall") {
          // One is enough of each.
          if (was !== null) break;
          if (i % 6 === 0) rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 0.1, aspect: 16 / 9, calm: false, rumble: 0 });
          continue;
        }
        if (was === null) n.falls++;
        rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
        const wet = rig.under > 0.5;
        if (was !== null && wet !== was) n.turns++;
        was = wet;
        sheetsAt(sea, rig.pos[0], rig.pos[2], state.time, sheets);
        // Within a hand's breadth of the surface it may be either.
        if (sheets.some((s) => Math.abs(s.y - rig.pos[1]) < 0.3)) continue;
        const over = sheets.filter((s) => s.y > rig.pos[1]).length;
        n.seen++;
        if (over === 2) n.hollow++;
        if (wet !== (over % 2 === 1)) n.wrong++;
      }
    }
    expect(n.falls).toBeGreaterThan(4);
    expect(n.hollow).toBeGreaterThan(100);
    expect(n.wrong / n.seen, JSON.stringify(n)).toBeLessThan(0.02);
    // In and out as the wave goes over him, and no flicker.
    expect(n.turns / n.falls).toBeLessThan(6);
  });

  /** A thumb that knows nothing: left, right, forwards, back, for a moment each. It gets him into places no good surfer ever sees. */
  function wild(seed: number): Bot {
    let x = seed * 7919 + 13;
    const roll = (): number => ((x = (x * 48271) % 2147483647) / 2147483647);
    let left = 0;
    let now = { steer: 0, lean: 0, crouch: false };
    return {
      name: "wild",
      hands() {
        left -= 1 / TUNE.hz;
        if (left <= 0) {
          left = 0.3 + roll() * 0.9;
          const a = roll();
          now = { steer: a < 0.35 ? 0 : (a < 0.67 ? -1 : 1) * (0.3 + 0.7 * roll()), lean: roll() < 0.5 ? 0 : roll() < 0.6 ? 1 : -1, crouch: roll() < 0.15 };
        }
        return now;
      },
    };
  }

  it.each([
    ["mormor", 3],
    ["mormor", 1],
    ["langdans", 3],
    ["strupen", 2],
  ] as const)("has him in the picture, and no water before him, whatever he does: %s, %i", (place, seed) => {
    const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening + seed * 37, at: place });
    const bot = wild(seed + 1);
    const sight = makeSight(state);
    const eyes = [16 / 9, 390 / 844].map((aspect) => ({ aspect, rig: createRig(), out: 0, behind: 0 }));
    const sheets: Sheet[] = [];
    let cuts = state.cuts;
    let n = 0;
    for (let i = 0; i < 25 * 60; i++) {
      for (let j = 0; j < TUNE.hz / 60; j++) state.step(bot.hands(sight.look()), 1 / TUNE.hz);
      const cut = state.cuts !== cuts;
      cuts = state.cuts;
      const { pos: p, up } = state.look();
      for (const e of eyes) {
        const { rig, aspect } = e;
        if (cut) rig.cut();
        rig.update({ rider: state.rider, p, sea, time: state.time, dt: 1 / 60, aspect, calm: false, rumble: 0 });
        if (state.rider.mode === "fall") continue;
        n++;
        if (!shows(rig, p, up, aspect)) e.out++;
        if (i % 3) continue;
        // How much water the way to his shoulders goes through.
        const to = [0, 1, 2].map((a) => p[a] + up[a] * 1.4);
        const far = Math.hypot(to[0] - rig.pos[0], to[1] - rig.pos[1], to[2] - rig.pos[2]);
        let wet = 0;
        for (let d = 0.2; d < far; d += 0.2) {
          const q = [0, 1, 2].map((a) => rig.pos[a] + ((to[a] - rig.pos[a]) * d) / far);
          if (sheetsAt(sea, q[0], q[2], state.time, sheets).filter((s) => s.y > q[1]).length % 2) wet += 0.2;
        }
        if (wet > 0.3) e.behind += 3;
      }
    }
    expect(n).toBeGreaterThan(1000);
    // The moment he goes up through the lip of the giant is the one that is left.
    for (const e of eyes) expect([e.out, e.behind <= 12], `${e.aspect}: ${e.out} out, ${e.behind} behind`).toEqual([0, true]);
  });

  const told = (s: object): string => JSON.stringify(s, (_, v: unknown) => (typeof v === "number" ? Math.round(v * 100) / 100 : v));
  /** Calm: not over his head and not steeply down on him, not round him in a moment, and never without him, or with half of him. */
  const calm = (s: ReturnType<typeof ridden>, what: string): void => {
    const say = `${what}: ${told(s)}`;
    expect(s.missing, say).toBe(0);
    expect(s.edge, say).toBeLessThan(0.1);
    expect(s.down, say).toBeGreaterThan(-35);
    expect(s.over, say).toBeLessThan(50);
    expect(s.turn, say).toBeLessThan(260);
  };

  it.each([
    ["plask", 93, 0],
    ["langdans", 73.3, 1],
    ["strupen", 252.9, 0],
    ["mormor", 93, 0],
  ] as const)("walks round him on the side of the beach, whichever way he turns when the wave has him and however long: %s", (place, time, lean) => {
    for (const steer of [-1, 1]) {
      for (const [i, hold] of [0.3, 0.8, 1.6, 3].entries()) {
        const s = ridden(place, time, hold + 2.5, (t) => ({ steer: t >= 0 && t < hold ? steer : 0, lean, crouch: false }), steer < 0 ? i : i + 2);
        calm(s, `${steer < 0 ? "left" : "right"}, ${hold} s`);
      }
    }
  });

  it.each([
    ["plask", 20, 1, 0.9],
    ["langdans", 94.2, 1, 0.9],
    ["strupen", 131.3, 1, 1.4],
    ["mormor", 131.3, -1, 0.9],
  ] as const)("and in the middle of a long ride: %s", (place, time, steer, hold) => {
    for (const page of [0, 2]) {
      const bot = trimmer();
      const s = ridden(place, time, hold + 7, (t, sight) => (t < 4 ? bot.hands(sight) : { steer: t < 4 + hold ? steer : 0, lean: 0, crouch: false }), page);
      calm(s, `page ${page}`);
    }
  });

  it("does not swing round him while he goes straight on", () => {
    // The side to which the wave will take him is a guess until it has him.
    for (const [i, [place, time]] of ([["plask", 20], ["plask", 59.9], ["plask", 113.1], ["langdans", 126.4], ["strupen", 99.8], ["mormor", 99.8]] as const).entries()) {
      const s = ridden(place, time, 4, () => ({ steer: 0, lean: 1, crouch: false }), i);
      calm(s, place);
      expect(s.sway, `${place} ${time}: ${told(s)}`).toBeLessThan(70);
    }
  });

  it("nor when his nose is a little to one side of that, unless he keeps to it", () => {
    // Nobody holds a thumb quite still, and as long as he looks at the beach the one side is as good as the other.
    for (const [i, [place, time, off, lean]] of ([["plask", 157.8, 12, 1], ["langdans", 82.8, 12, 0], ["strupen", 50.4, 12, 1], ["mormor", 136.5, -12, 0]] as const).entries()) {
      const s = ridden(place, time, 4, (_, sight) => ({ steer: aim(sight, off), lean, crouch: false }), i);
      calm(s, place);
      expect(s.span, `${place} ${time}: ${told(s)}`).toBeLessThan(130);
    }
    // But he wants to see where he goes.
    for (const [i, [place, time, off]] of ([["mormor", 44.65, -22], ["langdans", 152.05, 22]] as const).entries()) {
      const s = ridden(place, time, 6, (since, sight) => ({ steer: aim(sight, since < 0.5 ? 0 : off), lean: 0, crouch: false }), i);
      calm(s, place);
      expect(s.aside, `${place} ${time}: ${told(s)}`).toBeLessThan(90);
    }
  });

  it("and where it begins on a wave it begins on the side he is going to", () => {
    // He gets on his board in front of one: it has thought of no side yet, and a little to one side is all there is to go by.
    for (const place of ["plask", "langdans", "strupen", "mormor"] as const)
      for (const off of [-12, 12]) {
        const state = createGameState(sea, SOLIDS, createStore(null), { time: 60, at: place });
        const sight = makeSight(state);
        const { rider } = state;
        const w = makeWater();
        const nose = (): number => {
          const { nx, nz } = sea.state(rider.a, rider.b, state.time, w);
          return Math.atan2(rider.f[2] * nx - rider.f[0] * nz, rider.f[0] * nx + rider.f[2] * nz) / DEG;
        };
        for (let i = 0; rider.onFace < 0.9 || Math.abs(nose() - off) > 2; i++) {
          if (i > 50 * TUNE.hz) throw new Error(`no wave at ${place} in time`);
          state.step({ steer: aim(sight.look(), off), lean: 1, crouch: false }, 1 / TUNE.hz);
        }
        const { pos: p } = state.look();
        const rig = createRig();
        rig.update({ rider, p, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
        expect(((rig.pos[2] - p[2]) * w.nx - (rig.pos[0] - p[0]) * w.nz) * off, `${place}, his nose ${off} degrees off`).toBeLessThan(0);
      }
  });

  it("waits for him on the water when he falls and calm motion is on, and is never in it", () => {
    const sheets: Sheet[] = [];
    const n = { falls: 0, seen: 0, wet: 0, leaps: 0 };
    // He goes straight on, and so long after the wave has him he turns to the side where it is shut.
    for (const [place, time, steer, late] of [
      ["langdans", 156.7, 1, 1],
      ["langdans", 198.6, 1, 0.5],
      ["strupen", 240.5, 1, 0.5],
      ["strupen", 156.7, 1, 1],
      ["strupen", 198.6, 1, 1],
      ["mormor", 72.9, -1, 1],
      ["mormor", 114.8, -1, 0.5],
      ["mormor", 198.6, -1, 1],
    ] as const) {
      const state = createGameState(sea, SOLIDS, createStore(null), { time, at: place });
      const rig = createRig();
      let since = -1;
      let was: V3 | null = null;
      let fell = false;
      for (let i = 0; i < 14 * 60; i++) {
        for (let j = 0; j < TUNE.hz / 60; j++) {
          state.step({ steer: since >= late && since < late + 2 ? steer : 0, lean: 1, crouch: false }, 1 / TUNE.hz);
          if (since >= 0) since += 1 / TUNE.hz;
          else if (state.rider.onFace > 0.5) since = 0;
        }
        rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: true, rumble: 0 });
        if (state.rider.mode === "fall") {
          if (!fell) n.falls++;
          fell = true;
          n.seen++;
          sheetsAt(sea, rig.pos[0], rig.pos[2], state.time, sheets);
          if (sheets.filter((s) => s.y > rig.pos[1]).length % 2) n.wet++;
          if (was && Math.hypot(rig.pos[0] - was[0], rig.pos[1] - was[1], rig.pos[2] - was[2]) > 1) n.leaps++;
        } else if (fell) break;
        was = [...rig.pos];
      }
    }
    expect(n.falls).toBeGreaterThan(6);
    expect(n.wet, told(n)).toBe(0);
    // Out of a tube that shuts there is no other way up. It was ten before it knew one.
    expect(n.leaps, told(n)).toBeLessThan(5);
  });

  it("sees as much of the wave on a phone held upright as on a wide screen", () => {
    expect(fovFor(60, 16 / 9)).toBeCloseTo(60, 6);
    expect(fovFor(60, 390 / 844)).toBeGreaterThan(80);
    expect(fovFor(60, 390 / 844)).toBeLessThan(110);
  });
});

describe("the sea between two waves", () => {
  it("has no step in it where one wave's half ends and the next begins", () => {
    const before = makeWater();
    const after = makeWater();
    let seen = 0;
    for (let i = 0; i < 1500; i++) {
      // Spread evenly over the map and over a set, without dice.
      const a = ((i * 0.754877666) % 1) * 2200 - 1100;
      const b = ((i * 0.569840291) % 1) * 2200 - 1100;
      if (sea.depth(a, b) < 2) continue;
      let lo = 60 + ((i * 0.618034) % 1) * 91;
      let hi = lo + sea.world.period;
      const k = sea.state(a, b, lo, before).k;
      for (let j = 0; j < 40; j++) {
        const mid = (lo + hi) / 2;
        if (sea.state(a, b, mid, before).k === k) lo = mid;
        else hi = mid;
      }
      sea.at(a, b, lo, before);
      sea.at(a, b, hi, after);
      expect(Math.hypot(after.x - before.x, after.y - before.y, after.z - before.z)).toBeLessThan(0.03);
      seen++;
    }
    expect(seen).toBeGreaterThan(800);
  });
});

// ------------------------------------------------------------------ on land

type Box = [number, number, number, number, number, number];
type Man = Frame["man"];

/** Houses, walls and beams out of boxes: x, y, z of the one corner and of the other. */
function built(boxes: readonly Box[], ground: (x: number, z: number) => number): Solid {
  const land = noLand();
  const c: number[] = [];
  const quad = (a: V3, b: V3, d: V3, e: V3): void => void c.push(...a, ...b, ...d, ...a, ...d, ...e);
  for (const [x0, y0, z0, x1, y1, z1] of boxes) {
    quad([x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0]);
    quad([x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]);
    quad([x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]);
    quad([x1, y0, z0], [x0, y0, z0], [x0, y1, z0], [x1, y1, z0]);
    quad([x1, y0, z1], [x1, y0, z0], [x1, y1, z0], [x1, y1, z1]);
    quad([x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]);
  }
  land.corners = Float32Array.from(c);
  land.fabric = new Uint8Array(c.length / 9);
  return createSolid(land, ground);
}

/** Numbers in no order, the same ones every time. */
function shuffled(seed: number): () => number {
  let s = seed >>> 0;
  return () => {
    s = (Math.imul(s ^ (s >>> 15), 0x2c1b3c6d) + 0x9e3779b9) >>> 0;
    return ((s ^ (s >>> 13)) >>> 0) / 4294967296;
  };
}

/** A town nobody planned: houses with two to four metres between them, yards behind walls, rooms with a door in them. */
function town(seed: number): { boxes: Box[]; solid: Solid; ground(x: number, z: number): number } {
  const r = shuffled(seed);
  const boxes: Box[] = [];
  const ground = (x: number, z: number): number => 12 + 0.35 * Math.sin(x * 0.11) + 0.3 * Math.sin(z * 0.17 + 1) + 0.05 * Math.max(0, -z);
  let z = -46;
  while (z < 44) {
    const deep = 6 + r() * 5;
    let x = -48;
    while (x < 46) {
      const w = 5 + r() * 7;
      const g = Math.min(ground(x, z), ground(x + w, z), ground(x, z + deep), ground(x + w, z + deep));
      const kind = r();
      if (kind < 0.72) boxes.push([x, g - 0.5, z, x + w, g + 3 + r() * 6, z + deep]);
      else {
        const h = kind < 0.86 ? 1 + r() * 1.6 : 2.8;
        const gap = kind < 0.86 ? w / 2 : 0.5;
        boxes.push([x, g - 0.5, z, x + w, g + h, z + 0.25], [x, g - 0.5, z, x + 0.25, g + h, z + deep], [x + w - 0.25, g - 0.5, z, x + w, g + h, z + deep]);
        boxes.push([x, g - 0.5, z + deep - 0.25, x + w / 2 - gap + 1e-3, g + h, z + deep]);
        if (kind >= 0.86) boxes.push([x + w / 2 + gap, g - 0.5, z + deep - 0.25, x + w, g + h, z + deep], [x, g + 2.8, z, x + w, g + 3, z + deep]);
      }
      x += w + 2 + r() * 2;
    }
    z += deep + 2.2 + r() * 2.6;
  }
  return { boxes, ground, solid: built(boxes, ground) };
}

const standing = (pos: V3, yaw = 0): Man => ({ pos: [...pos], vel: [0, 0, 0], yaw, pose: makeWalkPose() });
const STILL = { x: 0, y: 0 };

describe("the camera on land", () => {
  const see = (rig: ReturnType<typeof createRig>, man: Man, solid: Solid | null, more: { look?: { x: number; y: number }; aspect?: number; calm?: boolean; dt?: number; time?: number } = {}): void =>
    rig.update({ rider: null as never, p: man.pos, sea, time: more.time ?? 60, dt: more.dt ?? 1 / 60, aspect: more.aspect ?? 1.6, calm: more.calm ?? false, rumble: 0, mode: "foot", man, solid, look: more.look ?? STILL });

  it("is never in a wall, in ten thousand places", () => {
    const { boxes, solid, ground } = town(7);
    const r = shuffled(3);
    const rig = createRig();
    const hit = makeTouch();
    let n = 0;
    let inside = 0;
    let hidden = 0;
    let low = 0;
    while (n < 10_000) {
      const x = r() * 90 - 45;
      const z = r() * 86 - 43;
      const y = ground(x, z);
      if (boxes.some((b) => x > b[0] - 0.3 && x < b[3] + 0.3 && z > b[2] - 0.3 && z < b[5] + 0.3 && b[1] < y + 1.8 && b[4] > y + 0.3)) continue;
      const aspect = [0.46, 1.6, 1.78, 2.16][n++ & 3];
      const man = standing([x, y, z], r() * 6.28);
      rig.cut();
      see(rig, man, solid, { look: { x: r() * 6.28, y: r() * 2.4 - 1.13 }, aspect });
      see(rig, man, solid, { look: { x: r() - 0.5, y: 0 }, aspect });
      const c = rig.pos;
      if (![...c, ...rig.forward, ...rig.up, rig.fov, rig.yaw, rig.fade, rig.under].every(Number.isFinite)) throw new Error(`no number at ${x}, ${z}`);
      if (boxes.some((b) => c[0] > b[0] && c[0] < b[3] && c[1] > b[1] && c[1] < b[4] && c[2] > b[2] && c[2] < b[5])) inside++;
      if (c[1] < ground(c[0], c[2]) + 0.08) low++;
      const d: V3 = [c[0] - x, c[1] - y - 1.45, c[2] - z];
      const l = Math.hypot(...d);
      for (let i = 0; i < 3; i++) d[i] /= l;
      if (l > 0.05 && solid.ray([x, y + 1.45, z], d, l - 0.02, hit, true)) hidden++;
    }
    expect(inside).toBe(0);
    expect(low).toBe(0);
    // The end of a wall may stand between them for half a second: nobody runs up to a man because of that.
    expect(hidden).toBeLessThan(15);
  });

  /** A lane between houses, as wide as `wide`, round four corners. */
  function lanes(wide: number): { solid: Solid; way: readonly (readonly [number, number])[] } {
    const way = [[0, 0], [0, 20], [13, 20], [13, 37], [-7, 37], [-7, 60]] as const;
    const boxes: Box[] = [];
    const s = 1;
    for (let x = -14; x < 20; x += s) {
      for (let z = -7; z < 68; z += s) {
        let near = 99;
        for (let i = 1; i < way.length; i++) {
          const [a, b] = way[i - 1];
          const [c, d] = way[i];
          const k = Math.max(0, Math.min(1, ((x - a) * (c - a) + (z - b) * (d - b)) / ((c - a) ** 2 + (d - b) ** 2)));
          near = Math.min(near, Math.max(Math.abs(a + (c - a) * k - x), Math.abs(b + (d - b) * k - z)));
        }
        if (near > wide / 2 + s / 2 - 0.01 && near < 5) boxes.push([x - s / 2, 11, z - s / 2, x + s / 2, 18, z + s / 2]);
      }
    }
    return { solid: built(boxes, () => 12), way };
  }

  it.each([["at a jog", false, 1.6], ["in a run", true, 1.6], ["on a phone held upright", false, 0.46]] as const)("follows somebody with nothing but keys round every corner, %s", (_, run, aspect) => {
    const { solid, way } = lanes(3);
    const walker = createWalker({ solid, water: () => -100 });
    walker.place([0, 12, 0], 0);
    const rig = createRig();
    const hit = makeTouch();
    const push: number[] = [];
    const jolt: number[] = [];
    const last: number[][] = [];
    let next = 1;
    let keys = 0;
    let hidden = 0;
    let gone = 0;
    let frames = 0;
    let was = 0;
    let leaps = 0;
    for (; frames < 60 * 40 && next < way.length; frames++) {
      const p = walker.p;
      // The fingers think again seven times a second, and they know eight ways.
      if (frames % 9 === 0) {
        const [x, z] = way[next];
        const d = wrapped(Math.atan2(x - p[0], z - p[2]) - rig.yaw) / (Math.PI / 4);
        if (Math.abs(d - keys) > 0.62) keys = Math.round(d);
      }
      const a = rig.yaw + (keys * Math.PI) / 4;
      for (let i = 0; i < 2; i++) walker.step({ x: Math.sin(a), z: Math.cos(a), run, jump: false, down: false, act: false }, 1 / 120, []);
      if (Math.hypot(way[next][0] - p[0], way[next][1] - p[2]) < 1.3) next++;
      see(rig, { pos: walker.p, vel: walker.v, yaw: walker.yaw, pose: walker.pose }, solid, { aspect });
      const d: V3 = [rig.pos[0] - p[0], rig.pos[1] - p[1] - 1.4, rig.pos[2] - p[2]];
      const l = Math.hypot(...d);
      if (frames > 0 && Math.abs(l - was) > 0.4) leaps++;
      was = l;
      for (let i = 0; i < 3; i++) d[i] /= l;
      if (solid.ray([p[0], p[1] + 1.4, p[2]], d, l - 0.02, hit, true)) hidden++;
      if (rig.fade > 0.3) gone++;
      last.push([...rig.pos, ...rig.forward]);
      if (last.length > 3) last.shift();
      if (last.length < 3) continue;
      const bend = last[2].map((v, j) => v - 2 * last[1][j] + last[0][j]);
      push.push(Math.hypot(bend[0], bend[1], bend[2]) * 3600);
      jolt.push((Math.hypot(bend[3], bend[4], bend[5]) * 180) / Math.PI);
    }
    // He got there, and it did not take him much longer than the way is long.
    expect(next).toBe(way.length);
    expect(frames / 60).toBeLessThan((97 / (run ? 6.4 : 4.2)) * 1.45);
    // One saw him all the time, and he was not in the way himself.
    expect(hidden / frames).toBeLessThan(0.02);
    expect(gone / frames).toBeLessThan(0.05);
    expect(leaps).toBeLessThan(4);
    expect(at(push, 0.95)).toBeLessThan(90);
    expect(at(jolt, 0.99)).toBeLessThan(0.36);
    // On a picture as slim as a phone's that stands up it has to swing round a corner now and then to keep him in it.
    expect(at(jolt, 1)).toBeLessThan(aspect < 1 ? 1.3 : 0.5);
  });

  it("glides over roofs, walls and gaps with him", () => {
    const G = 12;
    const boxes: Box[] = [];
    for (let i = 0; i < 8; i++) boxes.push([-3, G - 1, 12 + i * 0.32, 3, G + 0.17 * (i + 1), 20]);
    boxes.push([-4, G - 1, 28, 4, G + 1, 28.3], [-3, G - 1, 40, 3, G + 2.4, 48], [-3, G - 1, 51.4, 3, G + 2.4, 58], [-3, G - 1, 62, 3, G + 1.2, 66], [-3, G - 1, 66, 3, G + 2.6, 70], [-3, G - 1, 70, 3, G + 4.9, 76]);
    const solid = built(boxes, () => G);
    const walker = createWalker({ solid, water: () => -100 });
    walker.place([0, G, 2], 0);
    const rig = createRig();
    const last: V3[] = [];
    const push: number[] = [];
    const moves = new Set<string>();
    for (let i = 0; i < 60 * 24 && walker.p[2] < 92; i++) {
      const z = walker.p[2];
      const jump = (z > 47.2 && z < 49.5) || (z > 57.2 && z < 59.5);
      for (let k = 0; k < 2; k++) walker.step({ x: -walker.p[0] * 0.3, z: 1, run: true, jump, down: false, act: false }, 1 / 120, []);
      moves.add(walker.pose.move);
      see(rig, { pos: walker.p, vel: walker.v, yaw: walker.yaw, pose: walker.pose }, solid);
      last.push([...rig.pos]);
      if (last.length > 3) last.shift();
      if (last.length === 3) push.push(Math.hypot(...[0, 1, 2].map((j) => last[2][j] - 2 * last[1][j] + last[0][j])) * 3600);
      expect(Math.hypot(rig.pos[0] - walker.p[0], rig.pos[1] - walker.p[1], rig.pos[2] - walker.p[2])).toBeLessThan(6.5);
    }
    expect(walker.p[2]).toBeGreaterThan(90);
    expect(moves.has("air") && moves.has("mantle") && moves.has("vault")).toBe(true);
    expect(at(push, 0.99)).toBeLessThan(110);
    expect(at(push, 1)).toBeLessThan(260);
  });

  it("is turned by the hand at once, by as much as the hand says, and never against it", () => {
    const rig = createRig();
    const man = standing([0, 12, 0], 0.4);
    const solid = built([], () => 12);
    see(rig, man, solid);
    expect(rig.yaw).toBeCloseTo(0.4, 6);
    man.vel = [4.2, 0, 0];
    man.yaw = Math.PI / 2;
    for (let i = 0; i < 40; i++) {
      const before = rig.yaw;
      man.pos[0] += 4.2 / 60;
      see(rig, man, solid, { look: { x: 0.03, y: 0.001 } });
      expect(wrapped(rig.yaw - before)).toBeCloseTo(-0.03, 6);
    }
    // The finger lies still on the glass: it still has the view, however long he runs across it.
    const held = rig.yaw;
    for (let i = 0; i < 240; i++) {
      man.pos[0] += 4.2 / 60;
      see(rig, man, solid, { look: { x: HELD, y: 0 } });
    }
    expect(wrapped(rig.yaw - held)).toBeCloseTo(0, 5);
    // And for a second after it has gone; then it comes round behind him by itself.
    for (let i = 0; i < 58; i++) {
      man.pos[0] += 4.2 / 60;
      see(rig, man, solid);
    }
    expect(wrapped(rig.yaw - held)).toBeCloseTo(0, 5);
    for (let i = 0; i < 260; i++) {
      man.pos[0] += 4.2 / 60;
      see(rig, man, solid);
    }
    expect(Math.abs(wrapped(rig.yaw - man.yaw))).toBeLessThan(0.1);
  });

  it("does not move while he stands, wherever he looks", () => {
    const { solid, ground } = town(7);
    const rig = createRig();
    const man = standing([-49, ground(-49, -40), -40], 1);
    see(rig, man, solid, { look: { x: 1.2, y: 0.1 } });
    for (let i = 0; i < 180; i++) see(rig, man, solid);
    const p: V3 = [...rig.pos];
    const yaw = rig.yaw;
    man.yaw = -2;
    for (let i = 0; i < 300; i++) see(rig, man, solid, { time: 60 + i / 60 });
    expect(rig.yaw).toBeCloseTo(yaw, 9);
    expect(Math.hypot(rig.pos[0] - p[0], rig.pos[1] - p[1], rig.pos[2] - p[2])).toBeLessThan(0.02);
  });

  it("begins behind him where he is put, a little over his right shoulder", () => {
    const rig = createRig();
    const solid = built([], () => 12);
    for (const yaw of [0, 1.1, -2.6, 3.1]) {
      rig.cut();
      see(rig, standing([5, 12, 9], yaw), solid);
      expect(wrapped(rig.yaw - yaw)).toBeCloseTo(0, 6);
      const x = rig.pos[0] - 5;
      const z = rig.pos[2] - 9;
      const back = -(x * Math.sin(yaw) + z * Math.cos(yaw));
      const right = x * -Math.cos(yaw) + z * Math.sin(yaw);
      expect(back).toBeGreaterThan(3);
      expect(back).toBeLessThan(3.7);
      expect(right).toBeGreaterThan(0.2);
      expect(right).toBeLessThan(0.6);
      expect(rig.pos[1] - 12).toBeGreaterThan(1.5);
      expect(rig.pos[1] - 12).toBeLessThan(2.3);
      expect(rig.fade).toBe(0);
    }
  });

  it("leaves whoever asked for calm in peace: no lean, no dip, no other width, and never turned fast", () => {
    const solid = built([], () => 12);
    const rig = createRig();
    const man = standing([0, 12, 0], 0);
    see(rig, man, solid, { calm: true });
    const wide = rig.fov;
    man.yaw = 2;
    let most = 0;
    for (let i = 0; i < 240; i++) {
      man.vel = [Math.sin(2) * 8.2, 0, Math.cos(2) * 8.2];
      man.pos[0] += man.vel[0] / 60;
      man.pos[2] += man.vel[2] / 60;
      man.pose.move = i > 120 ? "wallrun" : "ground";
      man.pose.side = 1;
      man.pose.shock = i === 60 ? 11 : 0;
      const before = rig.yaw;
      see(rig, man, solid, { calm: true });
      most = Math.max(most, Math.abs(wrapped(rig.yaw - before)) * 60);
      expect(rig.fov).toBeCloseTo(wide, 6);
      expect(rig.up).toEqual([expect.closeTo(0, 9), expect.closeTo(1, 9), expect.closeTo(0, 9)]);
    }
    expect(most).toBeLessThan(60.5 * DEG);
    expect(most).toBeGreaterThan(30 * DEG);
  });

  it("does not pump behind a row of posts", () => {
    const posts: Box[] = [];
    for (let z = 4; z < 60; z += 3) posts.push([-0.75, 12, z, -0.5, 15.5, z + 0.25]);
    const solid = built(posts, () => 12);
    const rig = createRig();
    const man = standing([0, 12, 0], 0);
    man.vel = [0, 0, 4.2];
    let least = 9;
    for (let i = 0; i < 60 * 13; i++) {
      man.pos[2] += 4.2 / 60;
      see(rig, man, solid);
      least = Math.min(least, Math.hypot(rig.pos[0] - man.pos[0], rig.pos[2] - man.pos[2]));
    }
    expect(least).toBeGreaterThan(3);
  });

  it("lets him fade when it stands on his heels", () => {
    // A cupboard: a metre by a metre.
    const solid = built([[-3, 11, -3, 3, 16, -0.5], [-3, 11, 0.5, 3, 16, 3], [-3, 11, -3, -0.5, 16, 3], [0.5, 11, -3, 3, 16, 3], [-3, 14.2, -3, 3, 16, 3]], () => 12);
    const rig = createRig();
    see(rig, standing([0, 12, 0]), solid);
    expect(rig.fade).toBeGreaterThan(0.2);
    expect(Math.abs(rig.pos[0])).toBeLessThan(0.5);
    expect(Math.abs(rig.pos[2])).toBeLessThan(0.5);
  });

  it("goes from the board to his feet in one glide", () => {
    const state = createGameState(sea, SOLIDS, createStore(null), { time: STATE.opening, at: "langdans" });
    const bot = beginner();
    const sight = makeSight(state);
    const rig = createRig();
    const solid = built([], (x, z) => -sea.depth(x, z));
    const surf = (): void => {
      for (let k = 0; k < TUNE.hz / 60; k++) state.step(bot.hands(sight.look()), 1 / TUNE.hz);
      rig.update({ rider: state.rider, p: state.look().pos, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0, mode: "surf", solid });
    };
    // Nobody gets off in full flight: his ride is over, and the board hardly moves (sim/roam.ts, ROAM.glide).
    const slow = (): boolean => state.rider.mode === "ride" && Math.hypot(state.rider.v[0], state.rider.v[2]) < 3.2;
    for (let i = 0, still = 0; i < 60 * 90 && still < 30; i++) {
      surf();
      still = i > 300 && slow() ? still + 1 : 0;
    }
    expect(slow()).toBe(true);
    const last = [[...rig.pos, ...rig.forward], [...rig.pos, ...rig.forward]];
    surf();
    last.push([...rig.pos, ...rig.forward]);
    last.shift();
    const looked = rig.yaw;
    const man = standing([...state.look().pos], rig.yaw + 1);
    man.pose.move = "mount";
    const drift = [...state.rider.v];
    const sheets: Sheet[] = [];
    let push = 0;
    let jolt = 0;
    let under = 0;
    for (let i = 0; i < 90; i++) {
      const time = state.time + i / 60;
      // He glides on a little with the board, and goes up and down with the water he is in.
      const k = Math.exp(-i / 24);
      man.vel = [drift[0] * k, 0, drift[2] * k];
      man.pos[0] += man.vel[0] / 60;
      man.pos[2] += man.vel[2] / 60;
      sheetsAt(sea, man.pos[0], man.pos[2], time, sheets);
      man.pos[1] += (sheets[0].y - 1.25 * Math.min(1, i / 30) - man.pos[1]) * Math.min(1, (i + 1) / 20);
      rig.update({ rider: state.rider, p: man.pos, sea, time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0, mode: "foot", man, solid });
      last.push([...rig.pos, ...rig.forward]);
      if (last.length > 3) last.shift();
      const bend = last[2].map((v, j) => v - 2 * last[1][j] + last[0][j]);
      push = Math.max(push, Math.hypot(bend[0], bend[1], bend[2]) * 3600);
      jolt = Math.max(jolt, (Math.hypot(bend[3], bend[4], bend[5]) * 180) / Math.PI);
      sheetsAt(sea, rig.pos[0], rig.pos[2], time, sheets);
      if (rig.pos[1] < sheets[0].y + 0.1) under++;
    }
    // What pushes it here is the water that comes up under it: 200 is a wave's foot going by.
    expect(push).toBeLessThan(290);
    expect(jolt).toBeLessThan(0.3);
    expect(under).toBe(0);
    // He still looks where he looked, and the camera has come up to him.
    expect(Math.abs(wrapped(rig.yaw - looked))).toBeLessThan(0.05);
    expect(Math.hypot(rig.pos[0] - man.pos[0], rig.pos[2] - man.pos[2])).toBeLessThan(4.6);
  });
});
