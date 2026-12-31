import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { beginner, carver, charger, hunter } from "../../lib/dyning/bots/bots";
import { makeSight, type Bot } from "../../lib/dyning/bots/see";
import { SOLIDS } from "../../lib/dyning/content/places";
import { TUNE } from "../../lib/dyning/content/tune";
import { createRig, fovFor } from "../../lib/dyning/render/camera";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState, STATE } from "../../lib/dyning/sim/game-state";
import { sheetsAt, type Sheet } from "../../lib/dyning/sim/surface";
import type { BreakId } from "../../lib/dyning/types";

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
