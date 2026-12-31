/**
 * The old moped: a small two-stroke that has been tampered with, and what is
 * loose on it.
 *
 * Four loops of its firing lie in the strip (sound-land.py: two real small
 * engines, cut into single bangs and laid as a two-stroke lays them):
 * standing, pulling low, pulling high, and rolling with the grip shut. Each
 * is played as fast as the engine turns, and what is heard is the one or
 * two that are nearest to that, so none of them is ever stretched far. How
 * far the grip is turned decides between pulling and shut. Beside them, the
 * mudguard and the chain, shaken by the road.
 *
 * Its nodes are made when it starts and let go of when it has stopped: a
 * moped that nobody rides costs nothing.
 */
import { smooth01 } from "../sea/sea";
import type { V3 } from "../types";
import { STRIPS } from "./cuts";
import { Knob } from "./graph";
import { coarse, type Voices } from "./voices";

/** One that runs, as it is this frame. */
export type Running = {
  p: V3;
  /** 0 it stands and runs, 1 all it has. */
  revs: number;
  /** How far the grip is turned, 0..1. */
  gas: number;
  /** m/s, and what it rolls on (a fabric, "road"): that is what shakes it. */
  speed?: number;
  on?: string;
};
/** What it just did, by its own names (sim/moped). Those it has no sound for keep quiet: that it starts and stops is heard from whether it runs. */
export type MopedDid = { did: string; pos: V3; hard: number };

/** Where something is, from here (ashore.ts). */
type From = (p: V3, reach: number) => { readonly pan: number; readonly vol: number; readonly hz: number; readonly away: number };

export type Moped = {
  /** Does it run, or has it just stopped? */
  readonly on: boolean;
  record(buffer: AudioBuffer, late: number): void;
  forget(now: number): void;
  /** Once a frame: how it runs, or null and it stops. */
  ride(m: Running | null, from: From, now: number): void;
  /** Down on its springs, or into something, 0..1. */
  bump(p: V3, hard: number, from: From): void;
  /** Whatever else it did. */
  did(e: MopedDid, from: From, now: number): void;
  end(): void;
};

/** What each loop turns at as it is recorded, firings a second. */
const TURNS = { idle: 25, pull: 52, full: 104, shut: 78 } as const;
type Loop = keyof typeof TURNS;
const LOOPS: readonly Loop[] = ["idle", "pull", "full", "shut"];
/** Standing, and flat out: 1450 and 7000 turns a minute. */
const SLOW = 24;
const FAST = 117;
/** How each is played, at the most and at the least. */
const STRETCH: Record<Loop, readonly [number, number]> = { idle: [0.8, 2], pull: [0.55, 1.8], full: [0.5, 1.3], shut: [0.35, 1.5] };
/** How much of the road comes up into the mudguard. */
const ROUGH: Readonly<Record<string, number>> = { road: 0.4, stone: 1, tile: 0.7, wood: 0.8, metal: 0.8, earth: 0.55, plaster: 0.5, sand: 0.2, leaf: 0.4, cloth: 0.15, glass: 0.4 };
/** Half as loud this far off, m: it is a small thing that is heard a long way. */
const REACH = 13;
/** From the kick until it stands and runs by itself, s. */
const CATCHES_S = 0.62;

export function createMoped(ctx: BaseAudioContext, out: AudioNode, v: Voices, rand: () => number, level: number): Moped {
  let buffer: AudioBuffer | null = null;
  let late = 0;
  type Works = { sources: AudioBufferSourceNode[]; nodes: AudioNode[]; vol: Record<Loop | "loose", Knob>; rate: Record<Loop | "loose", Knob>; hz: Knob; far: Knob; pan: Knob | null; farParam: AudioParam };
  let works: Works | null = null;
  const dying = new Set<AudioBufferSourceNode>();
  let runs = false;
  let began = 0;
  let stopped = -99;
  let gas = 0;
  let turns = SLOW;
  let was = 0;
  let away = Number.NaN;
  let bent = 1;
  let n = 0;
  /** A wheel that slides says so many times a second: once in a while is enough. */
  let slidAt = -9;

  function build(b: AudioBuffer): Works {
    const nodes: AudioNode[] = [];
    const sources: AudioBufferSourceNode[] = [];
    const far = ctx.createGain();
    far.gain.value = 0;
    nodes.push(far);
    let pan: AudioParam | null = null;
    if (typeof ctx.createStereoPanner === "function") {
      const p = ctx.createStereoPanner();
      far.connect(p);
      p.connect(out);
      pan = p.pan;
      nodes.push(p);
    } else far.connect(out);
    const air = ctx.createBiquadFilter();
    coarse(air);
    air.type = "lowpass";
    air.frequency.value = 6000;
    air.Q.value = 0.4;
    air.connect(far);
    nodes.push(air);
    const one = (name: Loop | "loose"): { vol: Knob; rate: Knob } => {
      const [at, seconds] = STRIPS.moped.cuts[name];
      const s = ctx.createBufferSource();
      const g = ctx.createGain();
      g.gain.value = 0;
      s.buffer = b;
      s.loop = true;
      s.loopStart = at + late;
      s.loopEnd = at + seconds + late;
      s.connect(g);
      g.connect(air);
      s.start(0, at + late + rand() * seconds * 0.9);
      sources.push(s);
      nodes.push(g);
      return { vol: new Knob(g.gain, 0.045, 0.02), rate: new Knob(s.playbackRate, 0.05, 0.004, 0.001) };
    };
    const made = { idle: one("idle"), pull: one("pull"), full: one("full"), shut: one("shut"), loose: one("loose") };
    const each = <K extends "vol" | "rate">(k: K) => ({ idle: made.idle[k], pull: made.pull[k], full: made.full[k], shut: made.shut[k], loose: made.loose[k] });
    return { sources, nodes, vol: each("vol"), rate: each("rate"), hz: new Knob(air.frequency, 0.08, 0.02, 1), far: new Knob(far.gain, 0.06), pan: pan && new Knob(pan, 0.08, 0, 0.012), farParam: far.gain };
  }

  function scrap(now: number, tau: number): void {
    const w = works;
    if (!w) return;
    works = null;
    w.farParam.setTargetAtTime(0, now, tau);
    for (const s of w.sources) {
      dying.add(s);
      s.onended = () => {
        s.onended = null;
        s.disconnect();
        dying.delete(s);
        if (s === w.sources[0]) for (const x of w.nodes) x.disconnect();
      };
      s.stop(now + tau * 8);
    }
  }

  function bump(p: V3, hard: number, from: From, at = 0): void {
    const h = Math.min(1, Math.max(0, hard));
    if (h < 0.04) return;
    const s = from(p, 10);
    n = (n + 1 + Math.floor(rand() * 2)) % 3;
    const how = { vol: (0.35 + 1.1 * h) * s.vol, pan: s.pan, hz: Math.min(s.hz, 2200 + 7000 * h), rate: (1.08 - 0.16 * h) * (0.96 + 0.08 * rand()), at, bus: "land" } as const;
    v.piece("moped", n === 0 ? "bump-1" : n === 1 ? "bump-2" : "bump-3", how);
  }

  return {
    get on() {
      return runs;
    },
    record(b, by) {
      buffer = b;
      late = by;
    },
    forget(now) {
      buffer = null;
      scrap(now, 0.1);
    },
    ride(m, from, now) {
      if (!m) {
        if (runs) {
          runs = false;
          stopped = now;
          scrap(now, 0.02);
          away = Number.NaN;
        }
        return;
      }
      const s = from(m.p, REACH);
      const seen = { vol: s.vol, pan: s.pan, hz: s.hz, away: s.away };
      const dt = Math.min(0.1, Math.max(0.001, now - was));
      was = now;
      if (!runs) {
        runs = true;
        // Off for half a second is not off: he let it stall and caught it.
        const warm = now - stopped < 0.6 || m.revs > 0.25;
        began = warm ? now - CATCHES_S : now;
        gas = 0;
        turns = SLOW;
        if (!warm) v.piece("moped", "kick", { vol: 1.25 * seen.vol, pan: seen.pan, hz: seen.hz, bus: "land" });
      }
      if (!buffer) return;
      works ??= build(buffer);
      const w = works;
      const revs = Math.min(1, Math.max(0, Number.isFinite(m.revs) ? m.revs : 0));
      gas += (Math.min(1, Math.max(0, Number.isFinite(m.gas) ? m.gas : 0)) - gas) * (1 - Math.exp(-dt / 0.05));
      turns += (SLOW + (FAST - SLOW) * revs - turns) * (1 - Math.exp(-dt / 0.05));
      // Standing it is never quite steady.
      const f = turns * (1 + 0.025 * (1 - revs) * Math.sin(now * 2.1) * Math.sin(now * 0.83));

      // Whoever drives past sounds higher as he comes than when he has gone by.
      const goes = Number.isFinite(away) ? (seen.away - away) / dt : 0;
      away = seen.away;
      if (Math.abs(goes) < 40) bent += (1 - Math.max(-0.12, Math.min(0.12, goes / 343)) - bent) * (1 - Math.exp(-dt / 0.12));

      const stands = 1 - smooth01(27, 42, f);
      const high = smooth01(58, 90, f);
      const root = Math.sqrt;
      const up = smooth01(0, CATCHES_S, now - began - 0.45);
      const pull = root(gas) * (0.72 + 0.5 * revs);
      const shut = root(1 - gas);
      const loud = {
        idle: 0.62 * root(stands) * (1 - 0.45 * gas),
        pull: pull * root((1 - high) * (1 - stands * (1 - 0.6 * gas))),
        full: pull * root(high),
        shut: shut * root(1 - stands) * (0.42 + 0.36 * revs),
      };
      for (const k of LOOPS) {
        const [least, most] = STRETCH[k];
        w.vol[k].to(up * loud[k], now);
        if (loud[k] > 0.01) w.rate[k].to(Math.min(most, Math.max(least, f / TURNS[k])) * bent, now);
      }
      const speed = Math.abs(m.speed ?? 0);
      w.vol.loose.to((0.1 * stands + 0.75 * (ROUGH[m.on ?? "road"] ?? 0.5) * smooth01(0.5, 11, speed)) * up, now);
      w.rate.loose.to(0.75 + 0.05 * Math.min(12, speed), now);
      w.far.to(level * seen.vol, now);
      w.hz.to(Math.min(seen.hz, 3600 + 5200 * gas), now);
      w.pan?.to(seen.pan, now);
    },
    did(e, from, now) {
      const s = from(e.pos, 10);
      const { vol, pan, hz } = s;
      const h = Math.min(1, Math.max(0, (Number.isFinite(e.hard) ? e.hard : 0) / 8));
      switch (e.did) {
        case "touch":
          bump(e.pos, 1.15 * h - 0.08, from);
          return;
        case "bump":
          bump(e.pos, 0.2 + h, from);
          return;
        case "hop":
          bump(e.pos, 0.1, from);
          return;
        case "scrape":
        case "skid":
          if (now - slidAt < 0.3) return;
          slidAt = now;
          if (e.did === "scrape") v.piece("moped", "loose", { vol: (0.6 + h) * vol, pan, hz, rate: 0.8, dur: 0.35, bus: "land" });
          else v.piece("moped", rand() < 0.5 ? "skid-1" : "skid-2", { vol: (0.45 + 0.6 * h) * vol, pan, hz, rate: 0.9 + 0.2 * rand(), bus: "land" });
          return;
        case "crash":
          bump(e.pos, 1, from);
          v.piece("moped", "loose", { vol: 1.5 * vol, pan, hz, rate: 0.9, dur: 1.1, at: 0.05, bus: "land" });
          v.piece("moped", "skid-1", { vol: 0.8 * vol, pan, hz, rate: 0.8, at: 0.09, bus: "land" });
          bump(e.pos, 0.45, from, 0.42);
          return;
        case "cough":
          v.piece("moped", "stop", { vol: 1.5 * vol, pan, hz, rate: 0.82, bus: "land" });
          return;
      }
    },
    bump,
    end() {
      const w = works;
      works = null;
      for (const s of [...(w?.sources ?? []), ...dying]) {
        s.onended = null;
        try {
          s.stop();
        } catch {
          // Already stopped.
        }
        s.disconnect();
      }
      for (const x of w?.nodes ?? []) x.disconnect();
      dying.clear();
    },
  };
}
