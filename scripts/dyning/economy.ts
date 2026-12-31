/**
 * What a visit is worth. Sends somebody out for half an hour of everything:
 * some minutes of waves, ashore, a route or two, a walk through the town, the
 * shop when there is money for it, and out again. Prints what was in his
 * pocket as the minutes went, what it came from, and when he could buy which
 * board. All of it goes through the real game: the same sea, the same land,
 * the same steps a visitor's hands take.
 *
 *   npx tsx scripts/dyning/economy.ts                    everybody, half an hour each
 *   npx tsx scripts/dyning/economy.ts --who=ordinary     one of them: ordinary, able, expert, idler, runner
 *   npx tsx scripts/dyning/economy.ts --minutes=60 --turns=3
 *   npx tsx scripts/dyning/economy.ts --land=FILE        another island than public/dyning/land.v1.bin
 *
 * It ought to say: the first board after about ten minutes for somebody
 * ordinary, and that the idler and the runner, who do the same small thing
 * all the time, make less than whoever plays.
 */
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { beginner, carver, flyer, hunter, idle, trimmer } from "../../lib/dyning/bots/bots";
import { createRunner } from "../../lib/dyning/bots/runner";
import { makeSight, type Bot } from "../../lib/dyning/bots/see";
import { BOARDS } from "../../lib/dyning/content/boards";
import { SOLIDS } from "../../lib/dyning/content/places";
import { medalsOf } from "../../lib/dyning/content/routes";
import { TUNE } from "../../lib/dyning/content/tune";
import { unpackLand, type Route } from "../../lib/dyning/land/format";
import { createSolid, groundFabric, type Solid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { createStore } from "../../lib/dyning/save";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, type Sea } from "../../lib/dyning/sea/sea";
import { createGameState, type GameState } from "../../lib/dyning/sim/game-state";
import { createWalker, type Walker } from "../../lib/dyning/sim/walker";
import type { BreakId, Controls, Steps, V3 } from "../../lib/dyning/types";

const ROOT = join(__dirname, "../..");
const flag = (name: string): string | undefined => process.argv.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3);

const STILL: Steps = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false };
const FLAT: Controls = { steer: 0, lean: 0, crouch: false };

/** The same rolls every time. */
function rolls(seed: number): () => number {
  let s = seed * 7919 + 13;
  return () => ((s = (s * 48271) % 2147483647) % 10000) / 10000;
}

/** Somebody who surfs now like this one and now like that one: after each wave he tries something else. */
function mixed(roll: () => number, of: readonly (readonly [number, () => Bot])[]): Bot {
  const pick = (): Bot => {
    let r = roll() * of.reduce((n, [w]) => n + w, 0);
    for (const [w, make] of of) if ((r -= w) <= 0) return make();
    return of[0][1]();
  };
  let now = pick();
  let was = false;
  return {
    name: "mixed",
    hands(s) {
      const on = s.g.scorer.riding;
      if (was && !on) now = pick();
      was = on;
      return now.hands(s);
    },
  };
}

type Somebody = {
  surfs: readonly (readonly [number, () => Bot])[];
  at: readonly BreakId[];
  /** Minutes at sea, and routes ashore, each time round. */
  sea: number;
  routes: number;
  /** How many times the robot's time he needs for a route, and whether it is always the same one. */
  slow: number;
  same?: string;
  /** Finding the way from one thing on land to the next, s: he is put there, and a visitor walks. */
  walk: number;
  /** Places he only walks about in, each time ashore. */
  strolls: number;
  about: string;
};

const WHO: Readonly<Record<string, Somebody>> = {
  ordinary: { surfs: [[35, beginner], [25, idle], [30, trimmer], [10, carver]], at: ["langdans", "langdans", "plask", "strupen"], sea: 4, routes: 1, slow: 1.8, walk: 40, strolls: 2, about: "never done it before" },
  able: { surfs: [[30, trimmer], [50, carver], [20, hunter]], at: ["langdans", "strupen", "langdans", "mormor"], sea: 4, routes: 2, slow: 1.35, walk: 25, strolls: 2, about: "has the hang of it" },
  expert: { surfs: [[40, carver], [40, hunter], [20, flyer]], at: ["strupen", "langdans", "mormor"], sea: 4, routes: 2, slow: 1.05, walk: 15, strolls: 1, about: "as good as it gets" },
  idler: { surfs: [[1, idle]], at: ["plask"], sea: 60, routes: 0, slow: 1, walk: 0, strolls: 0, about: "hands in his lap, on the small wave, all day" },
  runner: { surfs: [[1, idle]], at: ["plask"], sea: 0, routes: 1, slow: 1.05, same: "trapporna", walk: 0, strolls: 0, about: "the shortest route, again and again" },
};

type Told = { t: number; sum: number; from: string };

function visit(sea: Sea, solid: Solid, who: Somebody, seed: number, minutes: number) {
  const roll = rolls(seed);
  let legs: Walker | null = null;
  const state: GameState = createGameState(sea, SOLIDS, createStore(null), solid, { time: 88 + seed * 137, at: who.at[0], walker: (w) => (legs = createWalker(w)) });
  const dt = 1 / TUNE.hz;
  const sight = makeSight(state);
  const got: Told[] = [];
  const bought: { t: number; id: string }[] = [];
  const pocket: number[] = [];
  let t = 0;
  let levels = 0;
  let steps = 0;
  let rides = 0;
  let medals = "";
  const end = minutes * 60;

  function step(surf: Controls, foot: Steps): void {
    state.day = (0.69 + t / 1320) % 1;
    state.step({ surf, foot }, 0, dt);
    t += dt;
    levels += state.hud().stoke;
    if (++steps % (TUNE.hz * 60) === 0) pocket.push(state.life.money);
    for (const e of state.events) {
      if (e.k === "money") got.push({ t, sum: e.sum, from: /^Dive/.test(e.for) ? "dives" : / \d+\.\d/.test(e.for) ? "rides" : /float/.test(e.for) ? "floats" : solid.land.routes.some((r) => e.for.startsWith(r.name) && !/^\S+$/.test(e.for)) ? "routes" : "places" });
      else if (e.k === "coin") got.push({ t, sum: e.worth, from: "coins" });
      else if (e.k === "bought") bought.push({ t, id: e.what });
      else if (e.k === "ride-over") rides++;
      else if (e.k === "route" && e.did === "end") medals += e.medal ? e.medal[0].toUpperCase() : "-";
    }
  }
  const wait = (s: number): void => {
    for (let i = 0; i < s * TUNE.hz && t < end; i++) step(FLAT, STILL);
  };

  function surf(at: BreakId, s: number): void {
    state.goTo(at);
    wait(1);
    const bot = mixed(roll, who.surfs);
    let told = 0;
    for (let i = 0; i < s * TUNE.hz && t < end; i++) {
      if (state.mode === "foot") {
        // He has glided on to the beach. He looks about a little and goes back to it.
        wait(6);
        state.goTo(at);
        wait(1);
      }
      step({ ...bot.hands(sight.look()) }, STILL);
      told = state.hud().hint === "back" ? told + dt : 0;
      if (told > 1.5) {
        state.goTo(null);
        told = 0;
      }
    }
  }

  const put = (p: V3, yaw: number): void => {
    state.put(p, yaw);
    if (state.board().at === "arm") {
      step(FLAT, { ...STILL, board: true });
      wait(0.8);
      state.put(p, yaw);
    }
  };

  /** A route, by the robot's legs: he stands at the post for as long as somebody slower would have needed more. */
  function run(r: Route): void {
    wait(who.walk);
    const robot = medalsOf(r).gold / 1.12;
    put([r.start[0], r.start[1], r.start[2]], r.start[3]);
    wait(robot * (who.slow - 1));
    const bot = createRunner(r, solid);
    for (let i = 0; i < (robot * 1.6 + 6) * TUNE.hz && t < end; i++) {
      const h = bot.hands(legs!, dt);
      step(FLAT, { ...STILL, x: -h.x, y: h.z, run: h.run, jump: h.jump, down: h.down, act: h.act });
      if (state.events.some((e) => e.k === "route" && e.did !== "start" && e.did !== "gate") || legs!.out) break;
    }
    wait(3);
  }

  function shop(): void {
    const next = BOARDS.find((b) => !state.life.boards.includes(b.id));
    if (!next || state.life.money < next.price) return;
    const s = solid.land.spots.find((q) => q.k === "board" && q.note === next.id);
    state.goTo("shop");
    wait(8);
    if (!s) return;
    for (const far of [0.9, 1.1, 1.25]) {
      state.put([s.p[0] + Math.sin(s.yaw) * far, s.p[1], s.p[2] + Math.cos(s.yaw) * far], s.yaw + Math.PI);
      wait(1);
      if (state.hud().ware?.id !== next.id) continue;
      step(FLAT, { ...STILL, act: true });
      return wait(4);
    }
  }

  let round = 0;
  const { routes, named } = solid.land;
  // Not the one down the mountain road: that is for a moped, and this one goes on foot.
  const grades = routes.filter((r) => !r.wheels).sort((a, b) => a.grade - b.grade || a.coins.length - b.coins.length);
  let route = 0;
  let place = 0;
  while (t < end) {
    if (who.sea > 0) surf(who.at[round % who.at.length], who.sea * 60);
    if (who.routes + who.strolls > 0 && t < end) {
      state.goTo("home");
      wait(5);
      for (let i = 0; i < who.routes && t < end; i++) run(who.same ? routes.find((r) => r.id === who.same)! : grades[route++ % grades.length]);
      for (let i = 0; i < who.strolls && t < end; i++) {
        wait(who.walk / 2);
        const n = named[place++ % named.length];
        state.put([n.x, solid.ground(n.x, n.z), n.z], 0);
        wait(15);
      }
      shop();
    }
    round++;
  }
  return { state, got, bought, pocket, rides, medals, stoke: levels / Math.max(1, steps) };
}

async function main(): Promise<void> {
  const file = flag("land") ?? join(ROOT, "public", "dyning", "land.v1.bin");
  if (!existsSync(file)) {
    console.log(`there is no ${file} yet: say --land=FILE`);
    process.exitCode = 1;
    return;
  }
  const bytes = (f: string): ArrayBuffer => Uint8Array.from(readFileSync(f)).buffer;
  const world = await unpackWorld(bytes(join(ROOT, "public", "dyning", "world.v1.bin")));
  const survey = surveyOf(world);
  const solid = createSolid(await unpackLand(bytes(file)), survey.groundAt, groundFabric(survey));
  const sea = createSea(world);
  const minutes = Number(flag("minutes") ?? 30);
  const turns = Number(flag("turns") ?? 2);
  for (const name of (flag("who") ?? Object.keys(WHO).join(",")).split(",")) {
    const who = WHO[name];
    if (!who) {
      console.log(`nobody is called ${name}. There are: ${Object.keys(WHO).join(", ")}`);
      continue;
    }
    console.log(`\n${name}: ${who.about}`);
    for (let seed = 1; seed <= turns; seed++) {
      const v = visit(sea, solid, who, seed, minutes);
      const from = new Map<string, number>();
      for (const g of v.got) from.set(g.from, (from.get(g.from) ?? 0) + g.sum);
      const { earned } = v.state.life;
      const first = v.got.reduce<{ sum: number; at: number | null }>((n, g) => ({ sum: n.sum + g.sum, at: n.at ?? (n.sum + g.sum >= BOARDS[1].price ? g.t : null) }), { sum: 0, at: null }).at;
      console.log(
        `  ${String(earned).padStart(6)} kr in ${minutes} min, ${Math.round(earned / minutes)} a minute; ${BOARDS[1].price} kr after ${first === null ? "-" : `${(first / 60).toFixed(1)} min`}; stoke ${v.stoke.toFixed(1)} on average; ${v.rides} rides, routes ${v.medals || "none"}\n` +
          `         from ${[...from].sort((a, b) => b[1] - a[1]).map(([k, n]) => `${k} ${n}`).join(", ")}\n` +
          `         in his pocket every 5 min: ${v.pocket.filter((_, i) => i % 5 === 4).join(" ")}${v.bought.length ? `; bought ${v.bought.map((b) => `${b.id} at ${(b.t / 60).toFixed(0)} min`).join(", ")}` : ""}`,
      );
    }
  }
}

void main();
