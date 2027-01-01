/**
 * The island's talk: who writes what on the phone, and when. The words are
 * content/feed.ts; this waits for something to happen, gives somebody a
 * moment to type, and keeps the rules: nothing twice in an hour, nothing
 * that is not so, never two at once, and quiet in between. What somebody has
 * promised to write (`write` with `done`) waits its turn and always comes.
 *
 * It rolls the same dice each time (life/dice.ts), so a suite can hold it.
 */
import { breakById } from "../../content/breaks";
import { CAST, CUES, LINES, type Cue, type Facts, type Line } from "../../content/feed";
import { garmentOf, kr, whole } from "../../content/shop";
import { boardOf } from "../../content/boards";
import type { BoardId, BreakId, Post, RideEvent, RideResult } from "../../types";
import { dice } from "./dice";

const TALK = {
  /** The same words again after so long, s. */
  again: 3600,
  /** Kept on the phone. */
  most: 30,
  /** How long somebody types, s: the least, and what chance adds. By how eager they are. */
  types: [4, 3.4, 2.6, 1.8],
  slow: 3,
  /** Since the last one, s. */
  gap: [40, 20, 9, 3],
  /** How often they bother at all. */
  bothers: [0.3, 0.55, 0.9, 1],
  /** Nothing happens: somebody writes anyway, after so long, s, and up to so much more. */
  idle: 48,
  idleMore: 62,
  /** With so much in his pocket he is talked about for that, too, kr. */
  rich: 5000,
} as const;

/** How eager they are who write something of their own. */
const WRITES = 2;

/** A good set on its way to a wave. */
export type Forecast = { break: BreakId; seconds: number; height: number };

export type Gossip = {
  /** The newest first. A new list when there is a new one. */
  readonly feed: Post[];
  /** What happened in a step. */
  hear(e: RideEvent): void;
  /** Something no event tells of. */
  cue(on: Cue, extra?: Partial<Facts>): void;
  /**
   * These words and no others, in a moment. With `done` it has been promised: it is never lost to anything else that
   * happens, and `done` is called when it stands there. Without, it gives way to the next one of its kind.
   */
  write(by: Line["who"], text: string, done?: () => void): void;
  step(dt: number): void;
};

const HOLES = /\{(\w+)(?::(\w+))?\}/g;
/** Fills in what stands in braces. Null when it asks for something nobody knows. */
export function fill(text: string, f: Partial<Facts>): string | null {
  let all = true;
  const out = text.replace(HOLES, (_, k: string, of?: string) => {
    if (of) return kr(boardOf(of as BoardId).price);
    const v = (f as Record<string, unknown>)[k];
    if (typeof v !== "string" || v === "") {
      all = false;
      return "";
    }
    return v;
  });
  return all ? whole(out) : null;
}

/** 48.2 s, 1 min 12 s: as the clock showed it, which leaves out the rest (clockText in content/copy.ts). */
export function took(seconds: number): string {
  const t = Math.floor(seconds * 10 + 1e-6);
  if (t < 600) return `${(t / 10).toFixed(1)} s`;
  const s = Math.floor(t / 10);
  return `${Math.floor(s / 60)} min ${s % 60} s`;
}

/** How long until something, the way one says it. */
export function inWords(seconds: number): string {
  if (seconds < 50) return `${Math.max(10, Math.round(seconds / 10) * 10)} seconds`;
  const m = Math.round(seconds / 60);
  return m <= 1 ? "a minute" : m === 2 ? "two minutes" : m === 3 ? "three minutes" : `${m} minutes`;
}

/** Which things a ride can be talked about for, and how much each of them is worth talking about. */
function cuesOf(r: RideResult, rides: number): [Cue, number][] {
  const out: [Cue, number][] = [];
  if (r.score >= 9.5) return [["perfect", 1]];
  if (rides === 1) return [["first", 1]];
  if (!r.made) out.push([r.score >= 4 ? "fell" : "wiped", 1]);
  else if (r.score >= 8) out.push(["great", 2]);
  else if (r.score >= 6) out.push(["good", 1.4]);
  else if (r.score >= 4) out.push(["tidy", 1]);
  else if (r.score < 2.5 && r.score > 0.6) out.push(["poor", 1]);
  // Whoever did not come out again is not asked how it was in there. Not first of all, anyway.
  if (r.barrel >= 1.6) out.push(["barrel", r.made ? 1.6 : 0.5]);
  if (r.seconds >= 40) out.push(["long", 1]);
  if (r.height >= 8) out.push(["big", 1.2]);
  if (r.topSpeed >= 17) out.push(["fast", 0.7]);
  if (r.tricks.some((t) => t.name === "air 360" || t.name === "air 540")) out.push(["air", 1.5]);
  if (r.best.includes("score") && r.score >= 5 && rides > 6) out.push(["best", 0.9]);
  return out;
}

export function createGossip(base: () => Facts, forecast: () => Forecast | null, seed: number): Gossip {
  let feed: Post[] = [];
  let clock = 0;
  let count = 0;
  let rolls = seed * 7919;
  let last = -99;
  let quiet = 0;
  let next: { line: Line; facts: Facts; at: number; eager: number } | null = null;
  /** Written by somebody in particular, and not about what has just happened: one after the other. */
  const owed: { who: Line["who"]; text: string; at: number; done?: () => void }[] = [];
  let answer: { who: Line["who"]; text: string; at: number; about: Post["about"] } | null = null;
  /** The clock at which a line, by its place in the list, was last said. */
  const said = new Map<number, number>();
  /** Nobody writes twice running. */
  let who: Line["who"] | null = null;
  let rich = false;
  const roll = (): number => dice(seed, rolls++, 77);
  const wait = (): number => TALK.idle + TALK.idleMore * roll();

  function post(by: Line["who"], text: string, about: Post["about"], day: number, level: number, eager: number): void {
    const hearts = Math.round(1 + roll() * 6 + eager * 5 * (0.5 + roll()) + level * level * 3 * (0.6 + roll() * 0.8));
    feed = [{ id: ++count, who: CAST[by].name, text, day, hearts, about }, ...feed].slice(0, TALK.most);
    who = by;
    last = clock;
    quiet = wait();
    // Whoever was about to say something reads this first.
    if (next) next.at = Math.max(next.at, clock + TALK.gap[next.eager]);
  }

  function choose(on: readonly Cue[], f: Facts, special: boolean): Line | null {
    const can: number[] = [];
    let own: number[] = [];
    let sure = -1;
    LINES.forEach((l, i) => {
      if (!on.includes(l.on) || (l.who === who && !l.sure)) return;
      const at = said.get(i);
      if (at !== undefined && clock - at < TALK.again) return;
      if (l.if && !l.if(f)) return;
      if (fill(l.text, f) === null || (l.then && fill(l.then[1], f) === null)) return;
      can.push(i);
      if (l.sure) sure = i;
      // Something that is only said about this one thing is better than something that is said about them all.
      if (l.if && f.id !== undefined) own.push(i);
    });
    if (!special || roll() < 0.25) own = [];
    const from = own.length > 0 ? own : can;
    if (from.length === 0) return null;
    const any = from[Math.floor(roll() * from.length)];
    const i = sure < 0 ? any : sure;
    said.set(i, clock);
    return LINES[i];
  }

  function plan(on: readonly Cue[], extra: Partial<Facts>, special = false): void {
    const eager = Math.max(...on.map((c) => CUES[c].eager));
    if (next && (next.eager > eager || next.line.sure)) return;
    if (roll() > TALK.bothers[eager]) return;
    const facts = { ...base(), ...extra };
    const line = choose(on, facts, special);
    if (!line) return;
    next = { line, facts, eager, at: Math.max(clock + TALK.types[eager] + roll() * TALK.slow, last + TALK.gap[eager]) };
  }

  function say(line: Line, f: Facts, eager: number, day: number): void {
    const { about } = CUES[line.on];
    post(line.who, fill(line.text, f) ?? "", about, day, f.level, eager);
    if (line.then) answer = { who: line.then[0], text: fill(line.then[1], f) ?? "", at: clock + 5 + roll() * 6, about };
  }

  /** What there is to say when nothing happens. */
  function idly(f: Facts): readonly Cue[] {
    const { hour } = f;
    const by: Cue = hour < 4.5 || hour >= 19.2 ? "night" : hour < 6.4 ? "dawn" : hour < 11 ? "morning" : hour < 13.5 ? "noon" : hour < 15.8 ? "afternoon" : hour < 17.8 ? "golden" : "sunset";
    const r = roll();
    if (r < 0.34) return [by];
    if (r < 0.66) return ["tip"];
    if (r < 0.8) return ["sea"];
    return ["life"];
  }

  function coming(): Partial<Facts> | null {
    const s = forecast();
    if (!s || s.seconds < 35 || s.seconds > 200) return null;
    return { wave: breakById(s.break).name, minutes: inWords(s.seconds), at: s.break };
  }

  // Somebody was here before him: a few from earlier on.
  const first = base();
  for (const [i, back] of [0.034, 0.019, 0.006].entries()) {
    const line = choose(i === 1 ? ["tip"] : i === 0 ? ["life"] : idly(first), first, false);
    if (line) say({ ...line, then: undefined }, first, 0, (((first.hour / 24 - back) % 1) + 1) % 1);
  }
  last = 0;
  quiet = 24;

  return {
    get feed() {
      return feed;
    },
    cue: (on, extra = {}) => plan([on], extra),
    write(by, text, done) {
      const old = done ? -1 : owed.findIndex((q) => !q.done);
      if (old >= 0) owed.splice(old, 1);
      owed.push({ who: by, text, at: clock + TALK.types[WRITES] + roll() * TALK.slow, done });
    },
    hear(e) {
      switch (e.k) {
        case "ride-over": {
          const r = e.ride;
          const f = base();
          const list = cuesOf(r, f.rides);
          if (list.length === 0) return;
          let sum = list.reduce((n, [, w]) => n + w, 0) * roll();
          const [on] = list.find(([, w]) => (sum -= w) <= 0) ?? list[0];
          plan([on], {
            at: r.break,
            made: r.made,
            wave: r.break ? breakById(r.break).name : undefined,
            score: r.score.toFixed(1),
            less: Math.max(0, r.score - 0.4 - roll() * 0.4).toFixed(1),
            seconds: String(Math.round(r.seconds)),
            inside: r.barrel.toFixed(1),
            height: r.height >= 9.95 ? String(Math.round(r.height)) : r.height.toFixed(1),
            kmh: String(Math.round(r.topSpeed * 3.6)),
          });
          return;
        }
        case "float":
          return plan(["float"], { found: String(e.found), left: String(e.total - e.found) });
        case "route": {
          if (e.did !== "end") return;
          const { medal } = e;
          const own = LINES.some((l) => l.on === "route" && l.if?.({ ...base(), id: e.id }));
          return plan(own && roll() < 0.6 ? ["route"] : [medal ?? "rang"], { id: e.id, medal, time: took(e.seconds) }, true);
        }
        case "plunge":
          if (e.score >= 7) plan(["dive"], { dive: e.score.toFixed(1), high: e.height.toFixed(0) });
          else if (e.score < 3 && e.height > 4) plan(["flat"], { high: e.height.toFixed(0) });
          return;
        case "tumble":
          if (e.hard > 9) plan(["ouch"], {});
          return;
        case "flow":
          if (e.count >= 6) plan(["flow"], { count: String(e.count) });
          return;
        case "coin":
          if (e.run >= 10) plan(["coins"], { count: String(e.run) });
          return;
        case "bought": {
          const g = garmentOf(e.what);
          return plan([!g ? "board" : g.part === "hair" ? "haircut" : "clothes"], { id: e.what, price: kr(e.price), thing: g ? g.name : boardOf(e.what as BoardId).name }, true);
        }
        case "board":
          if (e.did === "come") plan(["whistle"], { swam: !e.pos });
          return;
        case "use":
          if (e.what === "bell") plan(["bell"], {});
          else if (e.what === "radio") plan(["station"], {});
          else if (e.what === "photo") plan(["photo"], {});
          return;
        case "stoke":
          if (e.up && e.level >= 3) plan(["talk"], {});
          else if (!e.up && e.level === 1) plan(["hush"], {});
          return;
        case "money":
          if (e.have >= TALK.rich && !rich) {
            rich = true;
            plan(["rich"], {});
          }
          return;
        case "party":
          return plan([e.on ? "party" : "over"], {});
        default:
          return;
      }
    },
    step(dt) {
      clock += dt;
      if (answer && clock >= answer.at) {
        const f = base();
        post(answer.who, answer.text, answer.about, f.hour / 24, f.level, 1);
        answer = null;
      }
      const [q] = owed;
      const due = q !== undefined && clock >= q.at;
      if (due && !answer && clock >= last + TALK.gap[WRITES]) {
        const f = base();
        owed.shift();
        post(q.who, q.text, CUES.life.about, f.hour / 24, f.level, WRITES);
        q.done?.();
      } else if (next && clock >= next.at && !answer && !due) {
        const f = base();
        // The hour may have gone on; what happened has not changed.
        say(next.line, { ...next.facts, level: f.level }, next.eager, f.hour / 24);
        next = null;
      }
      if (!next && !answer && owed.length === 0 && clock - last > quiet) {
        const f = base();
        const set = roll() < 0.3 ? coming() : null;
        const facts = set ? { ...f, ...set } : f;
        const line = choose(set ? ["set"] : idly(f), facts, false);
        if (line) say(line, facts, 0, f.hour / 24);
        else {
          last = clock;
          quiet = wait() * 0.5;
        }
      }
    },
  };
}
