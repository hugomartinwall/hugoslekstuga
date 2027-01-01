import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { SOLIDS } from "../../lib/dyning/content/places";
import { unpackLand, type Land, type Line } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { createFollow } from "../../lib/dyning/render/follow";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState } from "../../lib/dyning/sim/game-state";
import { createWalker, type Walker } from "../../lib/dyning/sim/walker";
import { placeRider } from "../../lib/dyning/sim/world";
import type { V3 } from "../../lib/dyning/types";

/**
 * Every ladder on the island as it is packed, with the real legs: somebody stands at its foot or swims
 * there, goes up to it and pushes on, and that is all. A district that is built again can put a roof, a
 * rail or a landing in the way of one, and it looks no different for that.
 */
const open = (name: string): ArrayBuffer => Uint8Array.from(readFileSync(join(__dirname, "../../public/dyning", name))).buffer;
const DT = 1 / 120;
const STILL = { x: 0, z: 0, run: false, jump: false, down: false, act: false };

let land: Land;
let solid: Solid;
let sea: Sea;
let walker: Walker;
let wet: (x: number, z: number) => boolean;
beforeAll(async () => {
  const world = await unpackWorld(open("world.v1.bin"));
  const survey = surveyOf(world);
  sea = createSea(world);
  land = await unpackLand(open("land.v1.bin"));
  solid = createSolid(land, survey.groundAt, groundFabric(survey));
  wet = (x, z) => survey.groundAt(x, z) < -0.2;
  walker = createWalker({ solid, water: (x, z) => (wet(x, z) ? 0 : -999) });
}, 60_000);

const ends = (l: Line): [V3, V3] => (l.a[1] < l.b[1] ? [l.a, l.b] : [l.b, l.a]) as [V3, V3];

/** Where he can stand, or swim, before the foot of one: the nearest first. */
function feet(l: Line): V3[] {
  const [[x, y, z]] = ends(l);
  const [s, c] = [Math.sin(l.yaw ?? 0), Math.cos(l.yaw ?? 0)];
  const t = makeTouch();
  const out: V3[] = [];
  for (const back of [0.9, 1.3, 0.6, 1.8, 0.2, 2.4]) {
    for (const side of [0, -0.4, 0.4, -0.9, 0.9, -1.5, 1.5]) {
      const [px, pz] = [x - s * back + c * side, z - c * back - s * side];
      if (solid.floor(px, y + 1.7, pz, 3.2, t)) out.push([px, t.p[1], pz]);
      else if (y < -0.3 && wet(px, pz)) out.push([px, -0.9, pz]);
    }
  }
  return out;
}

/** He goes to it from there and pushes the way one climbs it. Does he stand where it ends? Or, if he turns `back` two or three rungs up and pushes the way he came: is he off it again? */
function climbs(l: Line, from: V3, back = false): boolean {
  const [foot, head] = ends(l);
  const yaw = l.yaw ?? 0;
  walker.place([from[0], from[1] + 0.03, from[2]], yaw);
  for (let i = 0; i < 30; i++) walker.step(STILL, DT, []);
  let on = false;
  for (let i = 0; i < 120 * (5 + (head[1] - foot[1]) * 1.4); i++) {
    const [dx, dz] = [foot[0] - walker.p[0], foot[2] - walker.p[2]];
    const far = Math.hypot(dx, dz);
    on ||= walker.pose.move === "climb" || far < 0.45;
    walker.step({ ...STILL, x: on ? Math.sin(yaw) : dx / far, z: on ? Math.cos(yaw) : dz / far }, DT, []);
    if (back && walker.pose.move === "climb" && walker.p[1] > Math.min(foot[1] + 1, head[1] - 1.6)) break;
    if (walker.pose.move === "ground" && walker.p[1] > head[1] - 0.9) return !back;
  }
  if (!back || walker.pose.move !== "climb") return false;
  for (let i = 0; i < 120 * 6; i++) walker.step({ ...STILL, x: -Math.sin(yaw), z: -Math.cos(yaw) }, DT, []);
  return walker.pose.move !== "climb";
}

/**
 * Up it, and then out over its top with one key held, the real picture behind him, sixty of them a second: `key` says whether
 * it is pressed, by how long he has been on it. Until he is off it again and it has been held for so long `after` that, or he
 * has been on it for so long, s. `up`: how far up the same one that has taken him again, m. `turns`: how he turns the picture
 * himself, by how long he has been off it, radians a second; and `astray`: for how long he then goes another way than it looks, s.
 */
function overTheTop(l: Line, key: (on: number) => number, most = 12, after = 0, turns: (off: number) => number = () => 0): { on: number; move: string; y: number; up: number; astray: number } {
  const state = createGameState(sea, SOLIDS, createStore(null), solid, { time: 88, at: "plask" });
  const { pos, pose } = state.man();
  const back = (l.yaw ?? 0) + Math.PI;
  const picture = createFollow();
  let on = 0;
  let off = 0;
  let low = -Infinity;
  let up = 0;
  let astray = 0;
  let was: V3 = [0, 0, 0];
  if (!feet(l).some((p) => climbs(l, p))) return { on, move: pose.move, y: pos[1], up, astray };
  state.put([...walker.p], back);
  picture.start({ yaw: back, pitch: -0.1 });
  for (let t = 0; t < 3 + most + after && on < most; t += 1 / 60) {
    const look = { x: off ? turns(off) / 60 : 0, y: 0 };
    state.step({ surf: { steer: 0, lean: 0, crouch: false }, foot: { x: 0, y: key(on), lookX: look.x, lookY: 0, run: false, jump: false, down: false, act: false, board: false } }, picture.yaw, 1 / 60);
    picture.update({ man: state.man(), solid, look, sea, time: state.time, dt: 1 / 60, aspect: 16 / 9, calm: false, rumble: 0 });
    const [{ move }, [x, y, z]] = [state.man().pose, state.man().pos];
    const [dx, dz] = [x - was[0], z - was[2]];
    if (off > 1 && Math.hypot(dx, dz) > 0.3 / 60 && Math.cos(Math.atan2(dx, dz) - picture.yaw) < 0.7) astray += 1 / 60;
    was = [x, y, z];
    if (!off && move === "climb") on += 1 / 60;
    else if (on > 0) {
      if (!off) low = y;
      // Or he has gone over some other edge since, and that is that.
      if ((off += 1 / 60) > after || y < low - 1.5) break;
      if (move === "climb" && Math.hypot(x - ends(l)[0][0], z - ends(l)[0][2]) < 0.8) up = Math.max(up, y - low);
    }
  }
  return { on, move: state.man().pose.move, y: state.man().pos[1], up, astray };
}

describe("every ladder on the island", () => {
  it("brings up whoever goes to its foot and pushes on", () => {
    const ladders = land.lines.filter((l) => l.k === "ladder");
    expect(ladders.length).toBeGreaterThan(70);
    const not = ladders.filter((l) => !feet(l).some((p) => climbs(l, p)));
    expect(not.map((l) => `from ${ends(l)[0].join(" ")} to ${ends(l)[1].join(" ")}`).join("; "), "nobody gets up these").toBe("");
  }, 120_000);
  it("and lets him off at its foot when he goes back down it, on to the ground or into the water", () => {
    const held = land.lines.filter((l) => l.k === "ladder" && !feet(l).some((p) => climbs(l, p, true)));
    expect(held.map((l) => `from ${ends(l)[0].join(" ")} to ${ends(l)[1].join(" ")}`).join("; "), "nobody gets off these").toBe("");
  }, 120_000);
  it("and takes him all the way down with the one key that took him over its top, though the picture comes round behind him meanwhile", () => {
    const long = land.lines.filter((l) => l.k === "ladder" && ends(l)[1][1] - ends(l)[0][1] >= 4);
    let down = 0;
    const held: string[] = [];
    for (const l of long) {
      const { on, move, y } = overTheTop(l, () => 1);
      // Where his first step leads somewhere else there is nothing to be seen.
      if (on > 0) down++;
      if (on > 0 && move === "climb") held.push(`from ${ends(l)[0].join(" ")} to ${ends(l)[1].join(" ")}: still on it at ${y.toFixed(1)}`);
    }
    expect(down).toBeGreaterThan(8);
    expect(held.join("; "), "half way down the key that took him there says something else").toBe("");
    // At its foot he is off it, and the picture still looks at it: whoever has not let go by then goes away from it, and not up it again.
    const again = long.map((l) => overTheTop(l, () => 1, 12, 4)).filter(({ up }) => up > 1).length;
    expect(again, "so many of them have him going up and down for as long as he holds the key").toBe(0);
    // But whoever turns the picture himself down there goes where it looks, also with the key held. (On the mountain a rock may lead him for a while.)
    const quarter = (way: number) => (off: number): number => (off > 0.3 && off < 0.8 ? way * Math.PI : 0);
    const astray = long.flatMap((l) => [1, -1].map((way) => overTheTop(l, () => 1, 12, 4, quarter(way)).astray)).filter((s) => s > 1.8);
    expect(astray.map((s) => s.toFixed(1)).join(" "), "so long he goes another way than the picture looks, s").toBe("");
    // Let go and pressed anew it is the picture that says what it means: he looks at the ladder now, and into the picture is up.
    const longest = long.reduce((m, l) => (ends(l)[1][1] - ends(l)[0][1] > ends(m)[1][1] - ends(m)[0][1] ? l : m));
    const [before, after] = [3.7, 4.9].map((most) => overTheTop(longest, (on) => (on > 3.6 && on < 3.7 ? 0 : 1), most));
    expect([before.move, after.move]).toEqual(["climb", "climb"]);
    expect(after.y).toBeGreaterThan(before.y + 0.6);
  }, 120_000);
  it("and the twelve houses out on the water each have one by their back door, out of the sea", () => {
    // From the sea on to somebody's floor: fifteen seconds at the most, and nobody swims there for nothing.
    const village = land.lines.filter((l) => l.k === "ladder" && ends(l)[0][1] < -0.5 && Math.hypot(l.a[0] - 475, l.a[2] + 75) < 48);
    expect(village.length).toBeGreaterThanOrEqual(12);
    for (const l of village) expect(feet(l).slice(0, 3).every((p) => climbs(l, p)), ends(l)[0].join(" ")).toBe(true);
  }, 60_000);
  it("and takes two hands also of him who takes his board up at its foot and pushes on in the same moment: the board stays where it lies", () => {
    const state = createGameState(sea, SOLIDS, createStore(null), solid, { time: 88, at: "plask" });
    const step = (view: number, y: number, board = false): void => state.step({ surf: { steer: 0, lean: 0, crouch: false }, foot: { x: 0, y, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board } }, view, 1 / 60);
    const t = makeTouch();
    let up = 0;
    const both: string[] = [];
    for (const l of land.lines.filter((m) => m.k === "ladder" && ends(m)[0][1] > 0.3)) {
      const [foot] = ends(l);
      const yaw = l.yaw ?? 0;
      const from = [0.9, 1.2, 0.7].map((d): V3 => [foot[0] - Math.sin(yaw) * d, foot[1] + 1.2, foot[2] - Math.cos(yaw) * d]).find((q) => solid.floor(...q, 2.4, t));
      if (!from) continue;
      from[1] = t.p[1];
      // At home he has it under his arm. He puts it down there with his back to the ladder, turns round, takes it up again and goes.
      if (state.board().at !== "arm") state.goTo("home");
      for (let i = 0; i < 90; i++) step(0, 0);
      expect(state.board().at).toBe("arm");
      state.put(from, yaw + Math.PI);
      for (let i = 0; i < 80; i++) step(yaw + Math.PI, 0, i > 20 && i < 23);
      if (state.board().at !== "ground") continue;
      state.put(from, yaw);
      step(yaw, 0);
      for (let i = 0; i < 90; i++) {
        step(yaw, 1, i < 4);
        if (state.man().pose.move !== "climb") continue;
        if (state.board().at === "arm") {
          both.push(`${foot.map((v) => v.toFixed(0))}`);
          break;
        }
        if (i === 89) up++;
      }
    }
    expect(both.join("; "), "he climbs with it under his arm").toBe("");
    expect(up).toBeGreaterThan(15);
  }, 60_000);

  it("and whoever lies on his board behind one of them and is told that he can climb up is up there then, and not on a rim of the wall that pushes him off it again", () => {
    const village = land.lines.filter((l) => l.k === "ladder" && ends(l)[0][1] < -0.5 && Math.hypot(l.a[0] - 475, l.a[2] + 75) < 48);
    const t = makeTouch();
    let up = 0;
    const wet: string[] = [];
    for (const l of village) {
      const [foot] = ends(l);
      const state = createGameState(sea, SOLIDS, createStore(null), solid, { time: 40, at: "plask" });
      const wait = (steps: number, act = false, stop = (): boolean => false): void => {
        for (let n = 0; n < steps && !stop(); n++) state.step({ surf: { steer: 0, lean: 0, crouch: false }, foot: { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act, board: false } }, 0, 1 / 60);
      };
      const offered = (): boolean => state.mode === "surf" && state.hud().prompt?.name === "up";
      for (let i = 0; i < 12; i++) {
        const way = (i / 12) * Math.PI * 2;
        const [x, z] = [foot[0] - Math.sin(way) * 1.15, foot[2] - Math.cos(way) * 1.15];
        // Under a floor nobody lies on a board.
        if (solid.floor(x, 2.2, z, 2.1, t)) continue;
        if (state.mode !== "surf") state.goTo("plask");
        wait(90);
        placeRider(state.rider, sea, { a: x, b: z, fx: Math.sin(way), fz: Math.cos(way), speed: 0, wave: null }, state.simTime);
        wait(90, false, offered);
        if (!offered()) continue;
        wait(2, true);
        wait(90);
        // His board never lies quite still: when the key comes too late he has glided on.
        if (state.mode === "surf") continue;
        up++;
        const [, y] = state.man().pos;
        if (y < 0.3) wet.push(`from ${x.toFixed(1)} ${z.toFixed(1)}: ${y.toFixed(1)}`);
      }
    }
    expect(up).toBeGreaterThan(20);
    expect(wet.join("; "), "he is back in the water").toBe("");
  }, 120_000);

  it("and so is he who comes gliding and presses what he has just read: the board is half a metre further on by then", () => {
    const village = land.lines.filter((l) => l.k === "ladder" && ends(l)[0][1] < -0.5 && Math.hypot(l.a[0] - 475, l.a[2] + 75) < 48);
    const state = createGameState(sea, SOLIDS, createStore(null), solid, { time: 40, at: "plask" });
    const wait = (steps: number, act = false, stop = (): boolean => false): void => {
      for (let n = 0; n < steps && !stop(); n++) state.step({ surf: { steer: 0, lean: 0, crouch: false }, foot: { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act, board: false } }, 0, 1 / 60);
    };
    const offered = (): boolean => state.mode === "surf" && state.hud().prompt?.name === "up";
    let pressed = 0;
    const left: string[] = [];
    for (const l of village) {
      const [foot] = ends(l);
      for (const aside of [-0.9, -0.5, 0, 0.5, 0.9]) for (const after of [6, 11]) for (const speed of [2, 2.9]) {
        const way = (l.yaw ?? 0) + aside;
        if (state.mode !== "surf") state.goTo("plask");
        wait(60);
        placeRider(state.rider, sea, { a: foot[0] - Math.sin(way) * 3.5, b: foot[2] - Math.cos(way) * 3.5, fx: Math.sin(way), fz: Math.cos(way), speed, wave: null }, state.simTime);
        // What he was offered where he came from is gone first.
        wait(13);
        wait(240, false, offered);
        wait(after);
        if (!offered()) continue;
        pressed++;
        wait(2, true);
        wait(100);
        if (state.mode === "surf" || state.man().pos[1] < 0.3) left.push(`${foot.map((v) => v.toFixed(0))} ${aside} ${after}: ${state.mode}`);
      }
    }
    expect(pressed).toBeGreaterThan(40);
    expect(left.join("; "), "he has pressed it, and is not up there").toBe("");
  }, 120_000);
});
