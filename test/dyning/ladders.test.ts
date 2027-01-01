import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { unpackLand, type Land, type Line } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, makeTouch, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createWalker, type Walker } from "../../lib/dyning/sim/walker";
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
let walker: Walker;
let wet: (x: number, z: number) => boolean;
beforeAll(async () => {
  const survey = surveyOf(await unpackWorld(open("world.v1.bin")));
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
  it("and the twelve houses out on the water each have one by their back door, out of the sea", () => {
    // From the sea on to somebody's floor: fifteen seconds at the most, and nobody swims there for nothing.
    const village = land.lines.filter((l) => l.k === "ladder" && ends(l)[0][1] < -0.5 && Math.hypot(l.a[0] - 475, l.a[2] + 75) < 48);
    expect(village.length).toBeGreaterThanOrEqual(12);
    for (const l of village) expect(feet(l).slice(0, 3).every((p) => climbs(l, p)), ends(l)[0].join(" ")).toBe(true);
  }, 60_000);
});
