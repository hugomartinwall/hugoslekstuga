/**
 * Running a route: from the post with the flag, through its gates in their
 * order, to the bell. The clock starts when he passes the post, and nobody
 * has to press anything. Whoever wanders off is not told so for a good
 * while, and then only once. Whoever wants it once more can have it, with
 * one key, for as long as he may still be thinking of it.
 */
import { clocked, medalFor } from "../../content/routes";
import type { Route } from "../../land/format";
import type { HudState, Life, Medal, RideEvent, V3 } from "../../types";
import type { Solid } from "./contract";
import { createGhost, MOST, packTrack, TICK, unpackTrack, type Ghost, type Track } from "./track";

const RUN = {
  /** How near the post counts as passing it, m: on his feet, and on wheels, where the post stands beside the road. */
  post: 1.6,
  wide: 5.5,
  /** His body gives a gate this much more room, m. */
  body: 0.45,
  /** Further from its line than this he has left it, m; for so long, and it is over, s. */
  off: 15,
  away: 12,
  /** Passing the post again within this is still the same start, s. */
  again: 2.5,
  /** So long after its end he can have it once more, s, and by its bell, m, for as long as he stands there. */
  more: 20,
  bell: 10,
  /** Put back to its post he has all the time he wants: the clock waits until he has gone so far, m. */
  goes: 0.4,
} as const;

export type Finish = { route: Route; seconds: number; medal: Medal | null; best: boolean; had: Medal | null };

export type Runs = {
  readonly on: Route | null;
  readonly seconds: number;
  /** The one he can have once more: the one he is on, or has just been on. */
  readonly again: Route | null;
  /** He has been set down at its post, at p. What was on is over, and nobody says that it was lost. */
  back(r: Route, p: V3, out: RideEvent[]): void;
  step(p: V3, move: Track[number]["move"], yaw: number, speed: number, swims: boolean, life: Life, dt: number, out: RideEvent[]): Finish | null;
  /** One of its coins was taken. */
  coin(): void;
  /** He is somewhere else now: it is over. */
  stop(out: RideEvent[]): void;
  /** He is on his board: fallen in with it in his arm, or off to the waves. The clock has stopped, and he can have that one once more from out there. Of what had its bell before that he has gone away. */
  afloat(out: RideEvent[]): void;
  /** A step on the water. Once a wave has him he is at sea, and that key is the way back to the line-up. */
  sea(dt: number, rides: boolean): void;
  hud(): HudState["route"];
  ghost(): Ghost | null;
  /** The route for his own legs whose post stands within `m` of p. */
  near(p: V3, m: number): Route | null;
};

export type GhostBook = { read(route: string): string | null; write(route: string, track: string): void };

export function createRuns(solid: Solid, book: GhostBook, lay: (route: string) => void): Runs {
  const { routes } = solid.land;
  let on: Route | null = null;
  let seconds = 0;
  let gate = 0;
  let coins = 0;
  let away = 0;
  let look = 0;
  let next = 0;
  let track: Track = [];
  let play: ((s: number) => Ghost | null) | null = null;
  /** The posts he stands at: one has to leave it to start again. */
  let at: Route | null = null;
  /** The one that is over, for how long, s, and whether its bell has rung. */
  let last: Route | null = null;
  let over = 0;
  let rang = false;
  /** Where he was set down at a post, until he goes. */
  let waits: V3 | null = null;

  const tell = (did: "start" | "gate" | "end" | "lost", out: RideEvent[], medal: Medal | null = null, best = false): void => {
    if (on) out.push({ k: "route", id: on.id, did, seconds, medal, best, gate });
  };
  const ends = (r: Route, bell: boolean): void => {
    on = null;
    play = null;
    track = [];
    last = r;
    over = 0;
    rang = bell;
  };
  const byBell = (r: Route, p: V3): boolean => {
    const g = r.gates[r.gates.length - 1];
    return g !== undefined && Math.hypot(p[0] - g[0], p[2] - g[2]) < RUN.bell && Math.abs(p[1] - g[1]) < RUN.bell / 2;
  };

  function begin(r: Route, out: RideEvent[]): void {
    on = r;
    seconds = 0;
    gate = 0;
    coins = 0;
    away = 0;
    next = 0;
    track = [];
    lay(r.id);
    const had = unpackTrack(book.read(r.id));
    play = had ? createGhost(had) : null;
    tell("start", out);
  }

  /** How far he is from where the route goes, m, and how high it is there. */
  function gone(r: Route, p: V3): { far: number; at: V3 } {
    const pts: readonly V3[] = r.line.length > 1 ? r.line.map((q) => q.p) : [[r.start[0], r.start[1], r.start[2]], ...r.gates.map((g): V3 => [g[0], g[1], g[2]])];
    let far = Infinity;
    let near: V3 = pts[0];
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1];
      const b = pts[i];
      const dx = b[0] - a[0];
      const dy = b[1] - a[1];
      const dz = b[2] - a[2];
      const k = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy + (p[2] - a[2]) * dz) / (dx * dx + dy * dy + dz * dz || 1)));
      const q: V3 = [a[0] + dx * k, a[1] + dy * k, a[2] + dz * k];
      const d = Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
      if (d < far) {
        far = d;
        near = q;
      }
    }
    return { far, at: near };
  }

  const drop = (out: RideEvent[]): void => {
    tell("lost", out);
    if (on) ends(on, false);
  };

  return {
    get on() {
      return on;
    },
    get seconds() {
      return seconds;
    },
    get again() {
      return on ?? last;
    },
    back(r, p, out) {
      out.push({ k: "route", id: r.id, did: "again", seconds: 0, medal: null, best: false, gate: 0 });
      ends(r, false);
      // He is there: once more is not possible before he has begun.
      last = null;
      waits = [p[0], p[1], p[2]];
    },
    step(p, move, yaw, speed, swims, life, dt, out) {
      // One of them is for wheels and the others are for his own legs: whoever gets on or off has left the one he was on.
      const rides = move === "moped";
      if (on && !!on.wheels !== rides) drop(out);
      let here: Route | null = null;
      for (const r of routes) {
        if (!!r.wheels !== rides) continue;
        const dx = p[0] - r.start[0];
        const dz = p[2] - r.start[2];
        const near = rides ? RUN.wide : RUN.post;
        if (dx * dx + dz * dz < near * near && Math.abs(p[1] - r.start[1]) < 1.8) here = r;
      }
      if (waits) {
        // He stands where he was set down: at the post, and has not passed it.
        const goes = Math.hypot(p[0] - waits[0], p[2] - waits[2]) > RUN.goes;
        at = goes ? null : here;
        if (goes) waits = null;
      }
      if (here && here !== at) {
        // Another route's post on the way is not an invitation while he is busy with this one.
        if (!on || (on === here ? seconds > RUN.again : gate === 0)) begin(here, out);
      }
      at = here;
      if (!on) {
        over += dt;
        if (last && over > RUN.more && (!rang || swims || !byBell(last, p))) last = null;
        return null;
      }
      const r = on;
      seconds += dt;
      // A moped by itself would be no company, and longer than ten minutes nobody reads (track.ts).
      if (seconds >= next && !rides && track.length < MOST) {
        next += TICK;
        track.push({ p: [p[0], p[1], p[2]], yaw, move, speed });
      }
      const g = r.gates[gate];
      if (g) {
        const y = Math.max(p[1] + 0.2, Math.min(p[1] + 1.7, g[1]));
        if (Math.hypot(p[0] - g[0], y - g[1], p[2] - g[2]) < g[3] + RUN.body) {
          gate++;
          away = 0;
          if (gate < r.gates.length) tell("gate", out);
        }
      }
      if (gate >= r.gates.length) {
        // Hundredths, as they are written down. The clock shows tenths, and a record is only one when it can be read off it:
        // what is better by less than that is kept without a word.
        seconds = Math.round(seconds * 100) / 100;
        const was = life.routes[r.id];
        const medal = medalFor(r, seconds);
        const sooner = !was || was.best === 0 || seconds < was.best;
        const best = sooner && (!was || was.best === 0 || clocked(seconds) < clocked(was.best));
        tell("end", out, medal, best);
        if (sooner && !rides) {
          track.push({ p: [p[0], p[1], p[2]], yaw, move, speed });
          book.write(r.id, packTrack(track));
        }
        ends(r, true);
        return { route: r, seconds, medal, best, had: was?.medal ?? null };
      }
      look -= dt;
      if (look <= 0) {
        look = 0.2;
        const w = gone(r, p);
        // Over the sea falling in is part of it. In the town it is not.
        const wet = swims && solid.ground(w.at[0], w.at[2]) > 0.2;
        away = w.far > RUN.off || wet ? away + 0.2 : 0;
        if (away >= RUN.away || (wet && away > 1.5)) drop(out);
      }
      return null;
    },
    coin() {
      coins++;
    },
    stop(out) {
      if (on) drop(out);
      at = last = waits = null;
    },
    afloat(out) {
      if (on) drop(out);
      // What its bell has stopped was not stopped by the water. And whoever has only walked past a flag was on no route: nothing
      // tells him that a clock has stopped.
      if (rang || gate === 0) last = null;
      at = waits = null;
    },
    sea(dt, rides) {
      over += dt;
      if (rides || over > RUN.more) last = null;
    },
    hud() {
      if (!on) return null;
      const g = on.gates[gate];
      // They lie there again at six in the morning, whoever is on his way: nine of eight nobody has.
      return { id: on.id, name: on.name, seconds, gate, gates: on.gates.length, coins: Math.min(coins, on.coins.length), of: on.coins.length, next: g ? [g[0], g[1], g[2]] : null };
    },
    ghost: () => (on && play ? play(seconds) : null),
    near(p, m) {
      let best: Route | null = null;
      let far = m;
      for (const r of routes) {
        if (r.wheels) continue;
        const d = Math.hypot(p[0] - r.start[0], p[1] - r.start[1], p[2] - r.start[2]);
        if (d < far) {
          far = d;
          best = r;
        }
      }
      return best;
    },
  };
}
