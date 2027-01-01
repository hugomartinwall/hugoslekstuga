/**
 * Pelle, who is nine and stands at a flag.
 *
 * Three times a day he is at the start of a route and not at his castle.
 * There is nothing to say yes to: whoever starts the clock there has him
 * running beside him. He runs the way the robot ran once (content/pelle.ts),
 * only slower, as somebody of nine does; the ground takes most of what he
 * is slower by, so that what he jumps still falls as it should. Beaten he
 * wants to go again tomorrow, and is faster. Not beaten he is unbearable.
 */
import { LAPS } from "../../content/pelle";
import { PELLE } from "../../content/errands";
import { makeTouch, type Solid } from "../../land/solid";
import type { RideEvent, V3, WalkPose } from "../../types";
import { makeWalkPose } from "../afoot";
import { dice } from "../life/dice";
import type { Offer } from "../life/here";
import { createGhost, TICK, unpackTrack, type Ghost, type Track } from "../life/track";
import type { Book } from "./book";

/** How he is seen. `glad`: he has been here for a while already, and lets it be seen. */
export type Racer = { p: V3; yaw: number; pose: WalkPose; runs: boolean; glad: boolean };

const HIS = {
  /** He comes and goes when nobody is nearer than this, m. */
  unseen: 26,
  /** So far beside the post he waits, m, and so long until he has come over to the way he runs, s. */
  beside: 0.95,
  over: 2.2,
  /** He looks at who comes so near, m, and calls to him. */
  sees: 9,
  calls: 7.5,
  /** At the bell he waits so long for him, s, and stands about for so long after it. */
  waits: 40,
  after: 90,
  /** In the air he is slower by only this share of what he is slower by on the ground. */
  air: 0.32,
} as const;
const AIRY: ReadonlySet<string> = new Set(["air", "zip", "swing", "wallrun"]);

/** The same way in more time: how long he takes for it is `slow` times what the robot took. */
export function slowed(track: Track, slow: number): Track {
  const light = 1 + (slow - 1) * HIS.air;
  let airy = 0;
  for (let i = 1; i < track.length; i++) if (AIRY.has(track[i].move)) airy++;
  const all = track.length - 1;
  const heavy = airy < all ? (slow * all - light * airy) / (all - airy) : slow;
  const at = [0];
  for (let i = 1; i < track.length; i++) at.push(at[i - 1] + (AIRY.has(track[i].move) ? light : heavy));
  const out: Track = [];
  let i = 0;
  const end = at[at.length - 1];
  for (let s = 0; s <= end; s += 1) {
    while (i < track.length - 2 && at[i + 1] <= s) i++;
    const k = Math.min(1, (s - at[i]) / (at[i + 1] - at[i]));
    const a = track[i];
    const b = track[i + 1];
    const turn = Math.atan2(Math.sin(b.yaw - a.yaw), Math.cos(b.yaw - a.yaw));
    const p: V3 = [a.p[0] + (b.p[0] - a.p[0]) * k, a.p[1] + (b.p[1] - a.p[1]) * k, a.p[2] + (b.p[2] - a.p[2]) * k];
    const was = out[out.length - 1];
    out.push({ p, yaw: a.yaw + turn * k, move: k < 0.5 ? a.move : b.move, speed: was ? Math.hypot(p[0] - was.p[0], p[2] - was.p[2]) / TICK : 0 });
  }
  return out;
}

export type Needs = {
  solid: Solid;
  record: Book["pelle"];
  him(): V3;
  /** The hour, 0..1, and which day it is. */
  hour(): number;
  today(): number;
  say(text: string): void;
  /** On the phone, in a while. */
  later(text: string): void;
  pay(sum: number, what: string): void;
  /** Something about it has to be written down. */
  changed(): void;
  talks(): void;
  /** Nobody else is saying anything just now. */
  still(): boolean;
};

export type Pelle = {
  /** Null: he is at his castle, or in bed. */
  readonly racer: Racer | null;
  offer(p: V3): Offer | null;
  step(dt: number, events: readonly RideEvent[]): void;
};

/** `edge`: it ends with a leap into the sea. */
type Lap = { id: string; name: string; track: Track; seconds: number; stand: V3; yaw: number; edge: boolean };
type Run = { lap: Lap; t: number; total: number; way: Track; play: (s: number) => Ghost | null; over: boolean };

export function createPelle(w: Needs): Pelle {
  const { solid, record } = w;
  const touch = makeTouch();
  const laps: Lap[] = [];
  /** Beside a point, on the same floor and with nothing between: where somebody can stand. */
  const beside = (p: V3, yaw: number): V3 => {
    for (const side of [1, -1]) {
      const d: V3 = [Math.cos(yaw) * side, 0, -Math.sin(yaw) * side];
      const q: V3 = [p[0] + d[0] * HIS.beside, p[1], p[2] + d[2] * HIS.beside];
      if (solid.ray([p[0], p[1] + 0.5, p[2]], d, HIS.beside + 0.3, touch)) continue;
      if (solid.floor(q[0], q[1] + 0.4, q[2], 0.8, touch)) return [q[0], touch.p[1], q[2]];
    }
    return [...p];
  };
  for (const [id, { seconds, track: text }] of Object.entries(LAPS)) {
    const route = solid.land.routes.find((r) => r.id === id);
    const track = unpackTrack(text);
    if (!route || !track) continue;
    const start: V3 = [route.start[0], route.start[1], route.start[2]];
    // The island may have been built again since he ran there last.
    if (Math.hypot(track[0].p[0] - start[0], track[0].p[1] - start[1], track[0].p[2] - start[2]) > 1.5) continue;
    // Where it ends with a leap into the sea he stops on the edge. He is nine.
    const edge = track[track.length - 1].move === "air";
    while (edge && track.length > 20 && track[track.length - 1].move === "air") track.pop();
    laps.push({ id, name: route.name, track, seconds, stand: beside(start, route.start[3]), yaw: route.start[3], edge });
  }

  let stands: Lap | null = null;
  let called = false;
  let stood = 0;
  let run: Run | null = null;
  let there: { p: V3; yaw: number; since: number; glad: boolean } | null = null;
  let look = 0;
  let first = true;
  let yaw = 0;
  /** What he says when he gets there, when it could not be said before. */
  let owes: string | null = null;

  const far = (p: V3): number => {
    const q = w.him();
    return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
  };
  const pick = <T,>(list: readonly T[], n: number): T => list[Math.floor(dice(w.today(), n, 67) * list.length) % list.length];
  const beaten = (id: string): number => record[id]?.won ?? 0;

  /** At which flag he is now: another one each time, and not where he has raced today. */
  function wanted(): Lap | null {
    if (laps.length === 0) return null;
    const h = w.hour();
    const slot = PELLE.slots.findIndex(([from, to]) => h >= from && h < to);
    if (slot < 0) return null;
    const day = w.today();
    for (let i = 0; i < laps.length; i++) {
      const lap = laps[(day - 1 + slot + i * PELLE.slots.length) % laps.length];
      if (record[lap.id]?.day !== day) return lap;
    }
    return null;
  }

  function begin(lap: Lap): void {
    const slow = PELLE.slow[Math.min(beaten(lap.id), PELLE.slow.length - 1)];
    const way = slowed(lap.track, slow);
    run = { lap, t: 0, total: Math.round(lap.seconds * slow * 100) / 100, way, play: createGhost(way), over: false };
    stands = null;
    there = null;
    owes = null;
  }
  const said = (text: string, r: Run, yours: number): string => {
    const n = Math.round(Math.abs(yours - r.total));
    return text
      .replace("{n} seconds", n > 1 ? `${n} seconds` : "a second")
      .replace("{n}", String(n))
      .replace("{route}", r.lap.name)
      .replace("{his}", r.total.toFixed(1))
      .replace("{yours}", yours.toFixed(1));
  };

  /** The race is over. `yours`: his time, or null when he never came. */
  function settle(r: Run, yours: number | null): void {
    r.over = true;
    const { id } = r.lap;
    const was = record[id] ?? { won: 0, lost: 0, day: 0 };
    const won = yours !== null && yours < r.total;
    record[id] = { won: was.won + (won ? 1 : 0), lost: was.lost + (won ? 0 : 1), day: w.today() };
    const n = was.won + was.lost;
    if (won) {
      w.pay(was.won === 0 ? PELLE.pay : PELLE.pay * (2 / 3), said(PELLE.paid, r, yours));
      owes = r.lap.edge ? PELLE.edge : said(pick(PELLE.second, n), r, yours);
      w.later(said(pick(PELLE.whines, n + 1), r, yours));
    } else if (yours !== null) {
      w.say(said(yours - r.total < 1.5 ? pick(PELLE.nose, n) : pick(PELLE.first, n), r, yours));
      w.later(said(pick(PELLE.boasts, n + 1), r, yours));
    } else w.later(said(pick(PELLE.alone, n), r, 0));
    w.changed();
  }

  const racer: Racer = { p: [0, 0, 0], yaw: 0, pose: makeWalkPose(), runs: false, glad: false };
  const turned = (from: number, to: number, k: number): number => from + Math.atan2(Math.sin(to - from), Math.cos(to - from)) * k;

  return {
    get racer() {
      if (run && !there) {
        const g = run.play(Math.min(run.t, (run.way.length - 1.01) * TICK));
        if (!g) return null;
        // From where he stood over to the way he runs.
        const k = Math.max(0, 1 - run.t / HIS.over) ** 2;
        const a = run.way[0].p;
        for (let i = 0; i < 3; i++) racer.p[i] = g.p[i] + (run.lap.stand[i] - a[i]) * k;
        racer.yaw = g.yaw;
        racer.pose = g.pose;
        racer.runs = true;
        racer.glad = false;
        return racer;
      }
      const at = there ?? (stands ? { p: stands.stand, yaw: stands.yaw, since: 0, glad: false } : null);
      if (!at) return null;
      const pose = makeWalkPose();
      pose.time = stood;
      const d = far(at.p);
      if (d < HIS.sees) {
        const q = w.him();
        pose.look = [q[0], q[1] + 1.5, q[2]];
      }
      // Jumping up and down is how one waits when one is nine: he waves at whoever comes, and at the bell he has won.
      const beat = at.glad ? 1.7 : 4.6;
      const s = stood % beat;
      if (d < HIS.sees * 2 && s < 1.5) pose.gesture = { name: at.glad ? "cheer" : "wave", k: s / 1.5 };
      racer.p[0] = at.p[0];
      racer.p[1] = at.p[1];
      racer.p[2] = at.p[2];
      racer.yaw = yaw;
      racer.pose = pose;
      racer.runs = false;
      racer.glad = at.glad;
      return racer;
    },
    offer(p) {
      if (!stands || run) return null;
      const q = stands.stand;
      if (Math.abs(q[0] - p[0]) > 4 || Math.abs(q[2] - p[2]) > 4) return null;
      const lap = stands;
      return {
        id: "pelle", key: "talk", name: PELLE.voice, at: q, reach: 2.3, wide: 1.3,
        use() {
          called = true;
          w.talks();
          w.say(pick(PELLE.ask, (record[lap.id]?.won ?? 0) + (record[lap.id]?.lost ?? 0)));
        },
      };
    },
    step(dt, events) {
      stood += dt;
      for (const e of events) {
        if (e.k !== "route") continue;
        if (e.did === "start" && stands?.id === e.id && !run) begin(stands);
        else if (run && !run.over && run.lap.id === e.id) {
          if (e.did === "end") settle(run, e.seconds);
          else if (e.did === "lost") settle(run, null);
          else if (e.did === "again") {
            // Then he begins again as well: it was dark for a moment, and nobody has lost.
            stands = run.lap;
            yaw = stands.yaw;
            called = true;
            run = there = null;
          }
        }
      }
      if (run) {
        run.t += dt;
        if (!there && run.t >= (run.way.length - 1) * TICK) {
          const last = run.way[run.way.length - 1];
          there = { p: beside(last.p, last.yaw), yaw: last.yaw, since: 0, glad: !run.over };
          yaw = last.yaw;
          stood = 0;
          if (owes && far(there.p) < 18) w.say(owes);
          owes = null;
        }
        if (there) {
          there.since += dt;
          if (!run.over && there.since > HIS.waits) settle(run, null);
        }
        // Nobody is looking any more: he has gone home.
        if (there && run.over && (far(there.p) > HIS.unseen || there.since > HIS.after)) {
          if (far(there.p) > HIS.unseen) {
            run = null;
            there = null;
          }
        }
      }
      const at = there?.p ?? stands?.stand ?? null;
      if (at) {
        const q = w.him();
        const near = far(at) < HIS.sees;
        const to = near ? Math.atan2(q[0] - at[0], q[2] - at[2]) : (there?.yaw ?? stands?.yaw ?? 0);
        yaw = turned(yaw, to, 1 - Math.exp(-dt * 6));
      }
      look -= dt;
      if (look > 0 || run) return;
      look = 0.5;
      const now = wanted();
      if (stands && now?.id !== stands.id && far(stands.stand) > HIS.unseen) stands = null;
      if (!stands && now && (first || far(now.stand) > HIS.unseen)) {
        stands = now;
        yaw = now.yaw;
        called = false;
      }
      first = false;
      if (stands && !called && far(stands.stand) < HIS.calls && w.still()) {
        called = true;
        stood = 0;
        w.say(pick(PELLE.call, beaten(stands.id)));
      }
    },
  };
}
