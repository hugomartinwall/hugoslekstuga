/**
 * Evenings with somebody who does everything at once: the whole game as
 * game.ts puts it together (the sea, him, the mopeds, whoever wants
 * something from him, whoever lives here), on the island as it is built,
 * with hands that are thrown like dice, on a screen that goes at 30 frames a
 * second and then at 240. Nobody looks at how it feels, only at what must
 * hold whatever he does: a number is a number, his money is what he was told
 * he got, he is on the island or in the sea, what he has is written down,
 * and the map takes him where it says.
 *
 * It finds what nobody thought of, so a red one here is worth its while: the
 * seed and the second are in what it says, and they come out the same again.
 */
import { existsSync, readFileSync } from "node:fs";
import { beforeAll, describe, expect, it } from "vitest";
import { CAP, CARRIES, CAT, DENNIS, NOON } from "@/lib/dyning/content/errands";
import { SOLIDS } from "@/lib/dyning/content/places";
import { unpackLand, type Land } from "@/lib/dyning/land/format";
import { createSolid, groundFabric, type Solid } from "@/lib/dyning/land/solid";
import { surveyOf, type Survey } from "@/lib/dyning/land/survey";
import { createStore, type StorageLike } from "@/lib/dyning/save";
import { unpackWorld } from "@/lib/dyning/sea/field";
import { createSea, type Sea } from "@/lib/dyning/sea/sea";
import { createErrands, type Errands } from "@/lib/dyning/sim/errands";
import { newBook, writeBook } from "@/lib/dyning/sim/errands/book";
import { createGameState, type GameState } from "@/lib/dyning/sim/game-state";
import { wayside } from "@/lib/dyning/sim/life/board";
import { createMopeds, type Mopeds } from "@/lib/dyning/sim/moped/yard";
import { createPeople } from "@/lib/dyning/sim/people";
import type { Controls, RideEvent, Steps, V3 } from "@/lib/dyning/types";

/** `DYNING_LAND=FILE` tries an island that is not in the house yet. */
const LAND = process.env.DYNING_LAND ?? "public/dyning/land.v1.bin";
type Isle = { sea: Sea; land: Land; solid: Solid; survey: Survey };

class Disk implements StorageLike {
  readonly map = new Map<string, string>();
  constructor(readonly room = Infinity) {}
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    let all = value.length;
    for (const [k, v] of this.map) if (k !== key) all += v.length;
    if (all > this.room) throw new Error("QuotaExceededError");
    this.map.set(key, value);
  }
}

function dice(seed: number): () => number {
  let a = (seed * 7919 + 13) | 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** The first thing in there that is no number and should be one. */
function rotten(v: unknown, at: string, deep = 0): string | null {
  if (typeof v === "number") return Number.isFinite(v) ? null : `${at} is ${v}`;
  if (v === null || typeof v !== "object" || deep > 5) return null;
  for (const [k, q] of Object.entries(v)) {
    const said = rotten(q, `${at}.${k}`, deep + 1);
    if (said) return said;
  }
  return null;
}

const BY_MAP = ["plask", "langdans", "strupen", "mormor", "home", "shop"] as const;
const HANDS = (): Steps => ({ x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false });
const REST: Controls = { steer: 0, lean: 0, crouch: false };

/** The game, and one frame of it at a time: what was wrong with it, if anything was. */
function table(w: Isle, disk: StorageLike | null) {
  const store = createStore(disk);
  const state: GameState = createGameState(w.sea, SOLIDS, store);
  const people = createPeople(w.land, { ground: w.survey.groundAt, solid: w.solid, sea: w.sea });
  people.most = 40;
  let mopeds: Mopeds | null = null;
  let errands: Errands | null = null;
  // As game.ts puts them together: whoever is out walking goes round a moped he has left and round his board, who races him is not at his place, and who waits for him is.
  const plank = wayside(state.board());
  state.invite((ways) => {
    mopeds = createMopeds(ways);
    people.round = [plank, ...mopeds.all];
    return mopeds;
  });
  state.invite((ways) => {
    errands = createErrands({ ...ways, somebody: (s) => state.somebody(s), mouth: people.where, him: () => state.rider.p, seen: () => state.eyes(state.rider.p), book: { read: store.readErrands, write: store.writeErrands } });
    people.elsewhere = errands.elsewhere;
    people.awaited = errands.awaited;
    return errands;
  });
  state.land(w.solid);
  state.eyes = (p) => people.near(p);
  state.somebody = (s) => people.at(s);
  const folk = { day: 0.4, time: 0, mode: state.mode, man: [0, 0, 0] as V3, speed: 0, yaw: 0, camera: { p: [0, 0, 0] as V3, dir: [0, 0, 1] as V3 }, events: [] as readonly RideEvent[], stoke: 0, party: false };
  let money = state.life.money;
  let under = 0;
  let nobody = 0;
  let frames = 0;
  return {
    state, store, day: 0.4,
    get mopeds(): Mopeds {
      return mopeds!;
    },
    get errands(): Errands {
      return errands!;
    },
    frame(surf: Controls, foot: Steps, view: number, dt: number): string | null {
      frames++;
      this.day = (this.day + dt / 1320) % 1;
      state.day = this.day;
      state.step({ surf, foot }, view, dt);
      if (state.slept !== null) this.day = state.slept;
      const man = state.man();
      const { pos, vel, yaw } = man;
      Object.assign(folk, { day: this.day, time: state.time, mode: state.mode, man: pos, speed: Math.hypot(vel[0], vel[2]), yaw, events: state.events, stoke: state.stoke, party: state.party });
      folk.camera = { p: [pos[0] - Math.sin(view) * 4, pos[1] + 2, pos[2] - Math.cos(view) * 4], dir: [Math.sin(view), 0, Math.cos(view)] };
      wayside(state.board(), plank);
      people.step(dt, folk);

      const said = rotten({ man, look: state.look(), board: state.board(), hud: state.hud(), wave: state.frameWave(), events: state.events }, "it")
        ?? (frames % 11 ? null : rotten({ people: people.list, ghost: state.ghost, racked: state.racked, line: errands!.line, cat: errands!.cat, mopeds: mopeds!.all.map((m) => m.look(mopeds!.between())) }, "it"));
      if (said) return said;
      for (const e of state.events) money += e.k === "coin" ? e.worth : e.k === "money" ? e.sum : e.k === "bought" ? -e.price : 0;
      if (money !== state.life.money || money < 0) return `he has ${state.life.money} kr and was told of ${money}`;
      // For a blink, in the dark, that is right: the map was touched while he was climbing on, and has to wait for him.
      nobody = state.mode === "surf" && state.rider.mode === "off" ? nobody + dt : 0;
      if (nobody > 0.8) return "he is on his board and nobody is on it";
      under = state.mode === "foot" && pos[1] < w.solid.ground(pos[0], pos[2]) - 1.5 ? under + dt : 0;
      if (under > 1.5) return "he is under the ground";
      if (Math.hypot(pos[0], pos[2]) > 1700 || pos[1] > 400 || pos[1] < -60) return `he is out of the world, at ${pos.map(Math.round).join(", ")}`;
      if (state.feed.length > 60 || state.events.length > 40) return `too much is said: ${state.feed.length} posts, ${state.events.length} events`;
      return null;
    },
  };
}

describe.skipIf(!existsSync(LAND))("an evening with somebody who does everything at once", () => {
  let w: Isle;
  beforeAll(async () => {
    const bytes = (f: string): ArrayBuffer => Uint8Array.from(readFileSync(f)).buffer;
    const world = await unpackWorld(bytes("public/dyning/world.v1.bin"));
    const survey = surveyOf(world);
    const land = await unpackLand(bytes(LAND));
    w = { sea: createSea(world), land, survey, solid: createSolid(land, survey.groundAt, groundFabric(survey)) };
  }, 60_000);

  /** Plays so many seconds of it. `odd` is asked now and then for something quite different. */
  function play(g: ReturnType<typeof table>, seed: number, seconds: number, odd: (roll: () => number) => string): string[] {
    const roll = dice(seed);
    const wrong: string[] = [];
    const foot = HANDS();
    const surf = { ...REST };
    const held = { jump: 0, act: 0, board: 0, down: 0 };
    const often = { jump: 0.9, act: 1.2, board: 0.15, down: 0.25 };
    let [view, turn, hold, next, dt] = [0, 0, 0, 3, 1 / 60];
    let last = "nothing";
    for (let t = 0; t < seconds && wrong.length < 3; t += dt) {
      if (roll() < 0.01) dt = [1 / 30, 1 / 60, 1 / 60, 1 / 120, 1 / 240, 0.1][Math.floor(roll() * 6)];
      hold -= dt;
      if (hold <= 0) {
        hold = 0.2 + roll() ** 2 * 5;
        const push = roll() < 0.2 ? 0 : roll() < 0.3 ? roll() : 1;
        foot.x = (roll() - 0.5) * push;
        foot.y = roll() < 0.8 ? push : -push;
        foot.run = roll() < 0.65;
        turn = view + (roll() - 0.5) * (roll() < 0.3 ? 6 : 1.6);
        surf.steer = roll() < 0.25 ? 0 : roll() * 2 - 1;
        surf.lean = roll() < 0.5 ? 1 : roll() * 2 - 1;
        surf.crouch = roll() < 0.2;
      }
      view += (turn - view) * Math.min(1, dt * 3);
      for (const k of ["jump", "act", "board", "down"] as const) {
        if (held[k] > 0) held[k] -= dt;
        else if (roll() < often[k] * dt) held[k] = 0.02 + roll() * 0.4;
        foot[k] = held[k] > 0;
      }
      next -= dt;
      if (next <= 0) {
        next = roll() < 0.15 ? roll() * 0.6 : 2 + roll() * 9;
        last = odd(roll);
      }
      const said = g.frame(surf, foot, view, dt);
      if (said) wrong.push(`seed ${seed}, second ${t.toFixed(2)}, after ${last}: ${said}`);
    }
    return wrong;
  }

  it.each([
    ["on a device that keeps what it is given", 1, new Disk()],
    ["on one with no room for any of it", 2, new Disk(900)],
    ["on one that keeps nothing", 3, null],
  ] as const)("holds together, %s", (_, seed, disk) => {
    if (disk?.room === Infinity) createStore(disk).keepLife({ ...createStore(null).readLife(), money: 9000, earned: 9000 });
    const g = table(w, disk);
    const { spots, routes } = w.land;
    const wrong = play(g, seed, 45, (roll) => {
      const k = roll();
      const some = <T,>(all: readonly T[]): T => all[Math.floor(roll() * all.length)];
      if (k < 0.15) {
        const to = some(BY_MAP);
        g.state.goTo(to);
        return `the map to ${to}`;
      }
      if (k < 0.5) {
        const s = some(spots);
        g.state.put([s.p[0], s.p[1] + 0.02, s.p[2]], s.yaw);
        return `standing at ${s.id}`;
      }
      if (k < 0.62) {
        const r = some(routes);
        g.state.put([r.start[0], r.start[1], r.start[2]], r.start[3]);
        return `standing at the post of ${r.id}`;
      }
      if (k < 0.75) {
        const m = some(g.mopeds.all);
        g.state.put([m.p[0] + 0.8, m.p[1] + 0.1, m.p[2]], 0);
        return `standing by the moped ${m.id}`;
      }
      if (k < 0.85) {
        g.day = roll();
        return `the sun put to ${g.day.toFixed(2)}`;
      }
      if (k < 0.93) {
        const b = some(g.state.life.boards);
        g.state.ride(b);
        return `the board ${b}`;
      }
      g.state.keep();
      g.errands.keep();
      return "all of it written down";
    });
    expect(wrong).toEqual([]);
    if (disk?.room !== Infinity) return;
    // And tomorrow he has what he had.
    g.state.keep();
    const { money, earned, boards, owns, done } = createStore(disk).readLife();
    const { life } = g.state;
    expect({ money, earned, boards, owns, done }).toEqual({ money: life.money, earned: life.earned, boards: life.boards, owns: life.owns, done: life.done });
  });

  it("whoever has given him something takes it back, and the key says so before it does: with everything else about them that one can press", () => {
    for (const x of [...CARRIES, CAP, CAT, DENNIS, NOON]) {
      const disk = new Disk();
      createStore(disk).writeErrands(writeBook({ ...newBook(), day: 3, times: { twins: 3 }, last: { twins: 1 } }));
      const g = table(w, disk);
      const s = w.land.spots.find((q) => q.id === x.from)!;
      const wait = (seconds: number, foot: Steps = HANDS()): void => {
        for (let t = 0; t < seconds; t += 1 / 30) expect(g.frame(REST, foot, s.yaw + Math.PI, 1 / 30)).toBeNull();
      };
      const press = (): void => {
        wait(1 / 30, { ...HANDS(), act: true });
        wait(0.5);
      };
      const key = (): ReturnType<GameState["hud"]>["prompt"] => g.state.hud().prompt;
      g.state.goTo("home");
      wait(2);
      // A quarter past ten: all of them are up, and Anders asks.
      g.day = 0.427;
      g.state.put([s.p[0] + Math.sin(s.yaw) * 1.5, s.p[1] + 0.05, s.p[2] + Math.cos(s.yaw) * 1.5], s.yaw + Math.PI);
      wait(2);
      expect(key(), x.id).toEqual({ key: "talk", name: x.voice });
      press();
      wait(12);
      // He has it, and she says where, and says it again when he asks.
      expect(g.errands.line, x.id).not.toBeNull();
      expect(key(), x.id).toEqual({ key: "talk", name: x.voice });
      press();
      expect(key(), x.id).toEqual({ key: "talk", name: x.voice });
      wait(8);
      expect(key(), x.id).toEqual({ key: "do", name: x.no.key });
      const { money } = g.state.life;
      press();
      wait(1);
      expect(g.errands.line, x.id).toBeNull();
      expect(g.state.life.money, x.id).toBe(money);
      expect(key(), x.id).toEqual({ key: "talk", name: x.voice });
      press();
      expect(g.errands.line, x.id).toBeNull();
    }
  });

  it("whoever has something for him has the first word at their counter; then what lies on it is there as well, until he comes again", () => {
    const g = table(w, new Disk());
    const lies = w.land.spots.find((s) => s.note === "glasogon_sport")!;
    const wait = (seconds: number): void => {
      for (let t = 0; t < seconds; t += 1 / 60) expect(g.frame(REST, HANDS(), 0, 1 / 60)).toBeNull();
    };
    const offered = (): string | null => {
      const { prompt, ware } = g.state.hud();
      return ware?.id ?? prompt?.name ?? null;
    };
    const stand = (away: number): void => g.state.put([lies.p[0] + away, lies.p[1] + 0.05, lies.p[2] + 1.1 + away], Math.PI);
    g.state.goTo("shop");
    wait(2);
    for (let i = 0; i < 2; i++) {
      stand(0);
      wait(1.5);
      expect(offered()).toBe("Barbro");
      wait(4);
      expect(offered()).toBe(lies.note);
      stand(4);
      wait(1);
    }
    // And when he has heard her out, and has something from her, nothing is in the way of anything.
    stand(0);
    wait(1);
    g.frame(REST, { ...HANDS(), act: true }, 0, 1 / 60);
    wait(8);
    expect(g.errands.line).not.toBeNull();
    // She is still saying where it goes.
    expect(offered()).toBe("Barbro");
    wait(4);
    stand(0);
    wait(1);
    expect(offered()).toBe(lies.note);
  });

  it("the map takes him there, whatever he was in the middle of", () => {
    const g = table(w, new Disk());
    const wrong: string[] = [];
    for (let i = 0; i < 12 && wrong.length < 3; i++) {
      // A few seconds of anything, somewhere, and then the map is opened.
      const s = w.land.spots[(i * 37) % w.land.spots.length];
      if (i % 3) g.state.put([s.p[0], s.p[1] + 0.02, s.p[2]], s.yaw);
      wrong.push(...play(g, 100 + i, 2 + (i % 5) * 0.7, () => "a while"));
      const to = BY_MAP[(i * 5) % BY_MAP.length];
      g.state.goTo(to);
      for (let n = 0; n < 5 * 60; n++) g.frame(REST, HANDS(), 0, 1 / 60);
      const want = to === "home" || to === "shop" ? "foot" : "surf";
      if (g.state.mode !== want || (want === "surf" && g.state.rider.mode === "off")) wrong.push(`${i}: to ${to}, and he is ${g.state.mode}, ${g.state.rider.mode}`);
    }
    expect(wrong).toEqual([]);
  });
});
