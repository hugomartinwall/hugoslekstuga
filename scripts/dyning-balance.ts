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
 *   npx tsx scripts/dyning-balance.ts --roam=600      the cruiser for ten minutes
 *   npx tsx scripts/dyning-balance.ts --open          which clocks make a good opening (STATE.opening)
 *
 * Nothing in it is random: the same sea, the same clocks, the same hands.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beginner, BOTS, cruiser, idle } from "../lib/dyning/bots/bots";
import { sendOut, stayOut, type Outing } from "../lib/dyning/bots/play";
import { BREAKS } from "../lib/dyning/content/breaks";
import { FLOATS } from "../lib/dyning/content/floats";
import { SOLIDS } from "../lib/dyning/content/places";
import { unpackWorld } from "../lib/dyning/sea/field";
import { createSea } from "../lib/dyning/sea/sea";
import { STATE } from "../lib/dyning/sim/game-state";

const flag = (name: string): string | null => {
  const hit = process.argv.find((a) => a === `--${name}` || a.startsWith(`--${name}=`));
  return hit ? (hit.split("=")[1] ?? "") : null;
};

const mean = (v: number[]): number => (v.length ? v.reduce((a, b) => a + b, 0) / v.length : 0);
const at = (v: number[], q: number): number => (v.length ? [...v].sort((a, b) => a - b)[Math.min(v.length - 1, Math.floor(q * v.length))] : 0);
const f = (v: number, d = 1, w = 5): string => v.toFixed(d).padStart(w);

async function main(): Promise<void> {
  const bin = readFileSync(join(__dirname, "../public/dyning/world.v1.bin"));
  const sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
  const starts = Number(flag("starts") ?? 14);
  const only = flag("at");
  const who = flag("bot");
  const list = flag("list") !== null;

  if (flag("roam") !== null) {
    const secs = Number(flag("roam") || 600);
    const out = stayOut(sea, SOLIDS, "langdans", 78, cruiser(), secs);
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

  console.log("break     bot       took   wait  seconds (longest)   score: low  mid high best   fell   barrel s (longest)  top m/s  tricks");
  for (const b of BREAKS) {
    if (only && b.id !== only) continue;
    for (const make of BOTS) {
      const name = make().name;
      if (who ? name !== who : name === "cruiser") continue;
      const outs: Outing[] = [];
      for (let i = 0; i < starts; i++) outs.push(sendOut(sea, SOLIDS, b.id, 40 + i * 6.7, make()));
      const rides = outs.flatMap((o) => (o.ride ? [o.ride] : []));
      const scores = rides.map((r) => r.score);
      const tricks = new Map<string, number>();
      for (const r of rides) for (const t of r.tricks) tricks.set(t.name, (tricks.get(t.name) ?? 0) + t.count);
      const waits = outs.flatMap((o) => (o.wait === null ? [] : [o.wait]));
      console.log(
        `${b.id.padEnd(9)} ${name.padEnd(9)} ${String(rides.length).padStart(2)}/${String(starts).padEnd(3)}${f(mean(waits))}  ${f(mean(rides.map((r) => r.seconds)))} (${f(at(rides.map((r) => r.seconds), 1), 0, 3)})        ` +
          `${f(at(scores, 0.1), 2)}${f(at(scores, 0.5), 2)}${f(at(scores, 0.9), 2)}${f(at(scores, 1), 2)}   ${f((100 * rides.filter((r) => !r.made).length) / Math.max(1, rides.length), 0, 3)}%   ` +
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
}

void main();
