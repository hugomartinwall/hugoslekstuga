/**
 * Sends the robot surfers of lib/dyning/bots out to each of the four waves
 * and prints what came back: how many starts became a ride, how long it
 * lasted, what the judge said, how often they went down, how long they were
 * in the barrel and how fast they got.
 *
 *   npx tsx scripts/dyning-balance.ts                 the table, 14 starts a cell
 *   npx tsx scripts/dyning-balance.ts --starts=40     more of them
 *   npx tsx scripts/dyning-balance.ts --at=mormor --bot=charger --list
 *                                                     one cell, ride by ride
 *   npx tsx scripts/dyning-balance.ts --board=sillen  the same on another board
 *   npx tsx scripts/dyning-balance.ts --boards        all nine boards on all four waves, side by side, what each is best at,
 *                                                     and what it is like without a robot on it (--starts=6: some four minutes)
 *   npx tsx scripts/dyning-balance.ts --roam=600      the cruiser for ten minutes
 *   npx tsx scripts/dyning-balance.ts --open          which clocks make a good opening (STATE.opening)
 *
 * Beside the middle score stands what it ought to be, with a mark when it is not.
 * Nothing in it is random: the same sea, the same clocks, the same hands.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { beginner, BOTS, cruiser, idle } from "../lib/dyning/bots/bots";
import { sendOut, stayOut, type Outing } from "../lib/dyning/bots/play";
import type { Bot } from "../lib/dyning/bots/see";
import { BOARDS } from "../lib/dyning/content/boards";
import { BREAKS } from "../lib/dyning/content/breaks";
import { FLOATS } from "../lib/dyning/content/floats";
import { SOLIDS } from "../lib/dyning/content/places";
import { unpackWorld } from "../lib/dyning/sea/field";
import { createSea, type Sea } from "../lib/dyning/sea/sea";
import { STATE } from "../lib/dyning/sim/game-state";
import type { BoardId, RideResult } from "../lib/dyning/types";
import { DRILLS, patient } from "./dyning/board-drills";

const flag = (name: string): string | null => {
  const hit = process.argv.find((a) => a === `--${name}` || a.startsWith(`--${name}=`));
  return hit ? (hit.split("=")[1] ?? "") : null;
};

const mean = (v: number[]): number => (v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0);
const at = (v: number[], q: number): number => (v.length ? [...v].sort((a, b) => a - b)[Math.min(v.length - 1, Math.floor(q * v.length))] : 0);
const middle = (v: number[]): number => (v.length ? (at(v, 0.5) + [...v].sort((a, b) => a - b)[(v.length - 1) >> 1]) / 2 : 0);
const f = (v: number, d = 1, w = 5): string => v.toFixed(d).padStart(w);

/**
 * What the middle one of their rides ought to get, from and to: what the
 * judge's numbers (sim/score.ts) were set by. Of all of these together about
 * one in fifteen should be over nine, and one in fifty over nine and a half.
 * The flyer has learned everything there is: he is what is left to come back for.
 */
const ASKED: Readonly<Record<string, Readonly<Record<string, readonly [number, number]>>>> = {
  plask: { idle: [1.5, 2.5], beginner: [2, 3.5], trimmer: [2.5, 4], carver: [4.5, 6], flyer: [5, 6.8] },
  langdans: { idle: [2, 3], beginner: [3, 4.5], trimmer: [3.5, 5], carver: [6, 7.5], flyer: [7.6, 8.8], hunter: [5.5, 7.5] },
  strupen: { idle: [2.5, 4], beginner: [3.5, 5], trimmer: [4, 5.5], carver: [6.5, 8], flyer: [6.5, 8.5], hunter: [7, 8.5] },
  mormor: { idle: [3, 4], beginner: [4, 5.5], trimmer: [5, 6.5], carver: [7, 8.5], flyer: [8, 9.2], hunter: [7.5, 8.5] },
};

/** The same robot, who has brought a board: it is under him before his first step. */
const on = (board: BoardId, bot: Bot): Bot => ({
  name: bot.name,
  hands(s) {
    s.g.rider.board = board;
    return bot.hands(s);
  },
});

/** What came back of one robot on one board at one wave. */
type Cell = { board: BoardId; at: string; bot: string; starts: number; rides: RideResult[]; airs: number; airtime: number };

function sendAll(sea: Sea, board: BoardId, at: string | null, starts: number): Cell[] {
  const out: Cell[] = [];
  for (const b of BREAKS) {
    if (at && b.id !== at) continue;
    for (const one of BOTS) {
      const bot = one().name;
      if (bot === "cruiser" || bot === "charger") continue;
      // In the tube they all have to know what they stand on.
      const make = bot === "hunter" ? patient : one;
      const cell: Cell = { board, at: b.id, bot, starts, rides: [], airs: 0, airtime: 0 };
      for (let i = 0; i < starts; i++) {
        const o = sendOut(sea, SOLIDS, b.id, 40 + i * (91 / starts), on(board, make()));
        if (o.ride) cell.rides.push(o.ride);
        for (const e of o.events) if (e.k === "land" && e.airtime > 0.42) {
          cell.airs++;
          cell.airtime = Math.max(cell.airtime, e.airtime);
        }
      }
      out.push(cell);
    }
  }
  return out;
}

/** Nine boards, four waves: each board's own robots, the middle one of their rides, and at the end who is best at what. */
function sideBySide(sea: Sea, cells: readonly Cell[]): void {
  const boards = BOARDS.filter((b) => cells.some((c) => c.board === b.id));
  const waves = BREAKS.filter((b) => cells.some((c) => c.at === b.id));
  const names = [...new Set(cells.map((c) => c.bot))];
  const of = (board: string, at: string | null, bots: readonly string[]): Cell[] => cells.filter((c) => c.board === board && (!at || c.at === at) && bots.includes(c.bot));
  const rides = (list: readonly Cell[]): RideResult[] => list.flatMap((c) => c.rides);
  /** The middle score of each robot, and the mean of those. */
  const judged = (list: readonly Cell[]): number => mean(list.map((c) => middle(c.rides.map((r) => r.score))));
  const fell = (list: readonly Cell[]): number => (100 * rides(list).filter((r) => !r.made).length) / Math.max(1, rides(list).length);

  console.log("the middle score, robot by robot (and how many in a hundred went down)");
  for (const w of waves) {
    console.log(`\n${w.name.padEnd(13)} ${names.map((n) => n.padStart(13)).join("")}     mean   best   missed`);
    for (const b of boards) {
      const row = names.map((n) => {
        const c = of(b.id, w.id, [n]);
        return `${f(judged(c), 2, 7)} (${String(Math.round(fell(c))).padStart(3)})`.padStart(13);
      });
      const all = of(b.id, w.id, names);
      const missed = all.reduce((n, c) => n + c.starts - c.rides.length, 0);
      console.log(`${b.name.padEnd(13)} ${row.join("")}   ${f(judged(all), 2)}  ${f(Math.max(...all.map((c) => middle(c.rides.map((r) => r.score)))), 2)}   ${missed || ""}`);
    }
  }

  const scores = rides(cells).map((r) => r.score);
  console.log(`\nof these ${scores.length} rides over 9: ${((100 * scores.filter((s) => s > 9).length) / scores.length).toFixed(1)} %, over 9.5: ${((100 * scores.filter((s) => s > 9.5).length) / scores.length).toFixed(1)} %`);

  const small = ["plask"];
  const beginners = ["idle", "beginner"];
  /** What one would buy a board for. More is better in all of them. */
  const ends: [string, (b: string) => number][] = [
    ["stands: in a hundred rides of beginners, made", (b) => 100 - fell(waves.flatMap((w) => of(b, w.id, beginners)))],
    ["beginner's score, all waves", (b) => judged(waves.flatMap((w) => of(b, w.id, beginners)))],
    ["small waves (Plask), all robots", (b) => judged(small.flatMap((w) => of(b, w, names)))],
    ["small waves, turning", (b) => judged(small.flatMap((w) => of(b, w, ["carver"])))],
    ["trimmed: score", (b) => judged(waves.flatMap((w) => of(b, w.id, ["trimmer"])))],
    ["trimmed: metres", (b) => mean(rides(waves.flatMap((w) => of(b, w.id, ["trimmer"]))).map((r) => r.metres))],
    ["speed: the middle top speed, m/s", (b) => middle(rides(of(b, null, ["trimmer", "carver", "flyer"])).map((r) => r.topSpeed))],
    ["speed at Langdans, m/s", (b) => middle(rides(of(b, "langdans", ["trimmer", "carver", "flyer"])).map((r) => r.topSpeed))],
    ["Langdans, turning", (b) => judged(of(b, "langdans", ["carver"]))],
    ["Langdans, all robots", (b) => judged(of(b, "langdans", names))],
    ["airs: flyer's score", (b) => judged(waves.flatMap((w) => of(b, w.id, ["flyer"])))],
    ["airs: how many a ride", (b) => of(b, null, ["flyer"]).reduce((n, c) => n + c.airs, 0) / Math.max(1, rides(of(b, null, ["flyer"])).length)],
    ["airs: the longest, s", (b) => Math.max(...of(b, null, names).map((c) => c.airtime))],
    ["barrels: hunter's score", (b) => judged(waves.flatMap((w) => of(b, w.id, ["hunter"])))],
    ["Strupen, all robots", (b) => judged(of(b, "strupen", names))],
    ["Mormor, all robots", (b) => judged(of(b, "mormor", names))],
    ["Mormor, turning", (b) => judged(of(b, "mormor", ["carver"]))],
    ["everything", (b) => judged(waves.flatMap((w) => of(b, w.id, names)))],
    ["the worst wave", (b) => Math.min(...waves.map((w) => judged(of(b, w.id, names))))],
  ];
  /** One line for each thing: a number for every board, and the best three. */
  const compare = (head: string, rows: readonly (readonly [name: string, more: boolean, (b: BoardId) => number])[]): void => {
    console.log(`\n${head.padEnd(50)}${boards.map((b) => b.name.slice(0, 8).padStart(9)).join("")}   best`);
    for (const [name, more, count] of rows) {
      const v = boards.map((b) => count(b.id));
      const order = v.map((_, i) => i).sort((p, q) => (more ? v[q] - v[p] : v[p] - v[q]));
      console.log(`${name.padEnd(50)}${v.map((x) => f(x, 2, 9)).join("")}   ${order.slice(0, 3).map((i) => boards[i].name).join(", ")}`);
    }
  };
  compare("the robots", ends.map(([name, count]) => [name, true, count] as const));
  // And without them: the same hands on every board, and no luck with the waves.
  compare("measured", DRILLS.map((d) => [d.name, d.more, (b: BoardId) => d.run(sea, b)] as const));
}

async function main(): Promise<void> {
  const bin = readFileSync(join(__dirname, "../public/dyning/world.v1.bin"));
  const sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
  const starts = Number(flag("starts") ?? 14);
  const only = flag("at");
  const who = flag("bot");
  const list = flag("list") !== null;

  const under = (flag("board") || "gamla") as BoardId;
  if (!BOARDS.some((b) => b.id === under)) throw new Error(`no such board: ${under}`);

  if (flag("boards") !== null) {
    // With a file for each board the work can be shared: --board=sillen --boards --save=a.json, and then --boards --read=a.json,b.json.
    const read = flag("read");
    const cells = read ? read.split(",").flatMap((p) => JSON.parse(readFileSync(p, "utf8")) as Cell[]) : (flag("board") ? [under] : BOARDS.map((b) => b.id)).flatMap((b) => sendAll(sea, b, only, starts));
    const save = flag("save");
    if (save) writeFileSync(save, JSON.stringify(cells));
    else sideBySide(sea, cells);
    return;
  }

  if (flag("roam") !== null) {
    const secs = Number(flag("roam") || 600);
    const out = stayOut(sea, SOLIDS, "langdans", 78, on(under, cruiser()), secs);
    const falls = out.events.filter((e) => e.k === "fall").length;
    console.log(`cruiser, ${secs} s: ${out.rides.length} rides, ${falls} falls, ${out.state.rules.found.size} floats, places ${[...out.state.rules.seen].join(" ")}`);
    for (const r of out.rides) console.log(`  ${(r.break ?? "open sea").padEnd(9)} ${f(r.score, 2)} ${f(r.seconds)} s ${f(r.height)} m`);
    const left = FLOATS.filter((_, i) => !out.state.rules.found.has(i)).map((q) => q.where);
    if (left.length > 0) console.log(`  not found: ${left.join("; ")}`);
    return;
  }

  if (flag("open") !== null) {
    // The first ride of somebody who does nothing, and of somebody who only holds forward, for every phase of a set.
    const rows = Array.from({ length: 91 }, (_, i) => {
      const [a, b] = [idle(), beginner()].map((bot) => sendOut(sea, SOLIDS, STATE.opensAt, 13 + i, bot, 45));
      const secs = (o: Outing): number => o.ride?.seconds ?? (o.state.scorer.live()?.seconds ?? 0);
      const high = (o: Outing): number => o.ride?.height ?? (o.state.scorer.live()?.height ?? 0);
      return { t: 13 + i, wait: [a.wait ?? 99, b.wait ?? 99], secs: [secs(a), secs(b)], high: [high(a), high(b)] };
    });
    // Long enough for both, a big one, and not on it before he has looked round.
    const worth = (r: (typeof rows)[number]): number => Math.min(30, r.secs[0]) + Math.min(30, r.secs[1]) + 3 * r.high[0] - 4 * Math.abs(r.wait[0] - 3.4);
    rows.sort((p, q) => worth(q) - worth(p));
    console.log(`clock  hands off: wait  ride  high   forward: wait  ride  high     (now ${STATE.opening})`);
    for (const r of [...rows.slice(0, 12), ...rows.filter((q) => q.t === STATE.opening)]) console.log(`${f(r.t, 0)}           ${f(r.wait[0])} ${f(r.secs[0])} ${f(r.high[0])}            ${f(r.wait[1])} ${f(r.secs[1])} ${f(r.high[1])}`);
    const late = rows.filter((r) => Math.max(...r.wait) > 8);
    console.log(late.length === 0 ? "at every clock both are on a wave within 8 s" : `not on a wave within 8 s: ${late.map((r) => r.t).join(" ")}`);
    return;
  }

  const all: number[] = [];
  console.log("break     bot       took   wait  seconds (longest)   score: low  mid  (asked)    high best   fell   barrel s (longest)  top m/s  tricks");
  for (const b of BREAKS) {
    if (only && b.id !== only) continue;
    for (const make of BOTS) {
      const name = make().name;
      if (who ? name !== who : name === "cruiser") continue;
      const outs: Outing[] = [];
      for (let i = 0; i < starts; i++) outs.push(sendOut(sea, SOLIDS, b.id, 40 + i * 6.7, on(under, make())));
      const rides = outs.flatMap((o) => (o.ride ? [o.ride] : []));
      const scores = rides.map((r) => r.score);
      const asked = ASKED[b.id]?.[name];
      if (asked) all.push(...scores);
      const mid = middle(scores);
      const mark = !asked ? "" : `${mid < asked[0] ? "<" : mid > asked[1] ? ">" : " "}(${asked[0]}-${asked[1]})`;
      const tricks = new Map<string, number>();
      for (const r of rides) for (const t of r.tricks) tricks.set(t.name, (tricks.get(t.name) ?? 0) + t.count);
      const waits = outs.flatMap((o) => (o.wait === null ? [] : [o.wait]));
      console.log(
        `${b.id.padEnd(9)} ${name.padEnd(9)} ${String(rides.length).padStart(2)}/${String(starts).padEnd(3)}${f(mean(waits))}  ${f(mean(rides.map((r) => r.seconds)))} (${f(at(rides.map((r) => r.seconds), 1), 0, 3)})        ` +
          `${f(at(scores, 0.1), 2)}${f(mid, 2)} ${mark.padEnd(11)}${f(at(scores, 0.9), 2)}${f(at(scores, 1), 2)}   ${f((100 * rides.filter((r) => !r.made).length) / Math.max(1, rides.length), 0, 3)}%   ` +
          `${f(mean(rides.map((r) => r.barrel)))} (${f(at(rides.map((r) => r.barrel), 1))})     ${f(at(rides.map((r) => r.topSpeed), 1))}   ` +
          [...tricks].map(([n, c]) => `${n} ${(c / rides.length).toFixed(1)}`).join(", "),
      );
      if (list) {
        for (const [i, o] of outs.entries()) {
          const r = o.ride;
          console.log(
            r
              ? `   t ${f(40 + i * 6.7, 0)} score ${f(r.score, 2)} ${r.made ? "made" : "fell"} ${f(r.seconds)} s ${f(r.height)} m barrel ${f(r.barrel)} top ${f(r.topSpeed)} ${f(r.metres, 0)} m  ${r.tricks.map((t) => `${t.name} ${t.count}`).join(", ")}`
              : `   t ${f(40 + i * 6.7, 0)} no ride (wait ${o.wait ?? "for ever"})`,
          );
        }
      }
    }
  }
  const over = (s: number): string => `${((100 * all.filter((v) => v > s).length) / Math.max(1, all.length)).toFixed(1)} %`;
  if (all.length > 0) console.log(`of these ${all.length} rides over 9: ${over(9)}, over 9.5: ${over(9.5)}`);
}

void main();
