/**
 * The judge: when a ride begins and ends, what was done on it, and what it
 * was worth.
 *
 * He sits on the beach. He does not see the hands, only what the board does
 * on the wave: every manoeuvre here is read from the motion, from which way
 * the nose points on the face and where on the face it is. He likes big
 * steep waves, being where it breaks, speed, different things done in one
 * go, and the barrel most of all; he has seen the third of the same turn
 * before. A tube only counts if you come out of it.
 *
 * All of it adds up to one number, `credit`, and the score is how far that
 * is up a curve that bends twice: slow to begin with, so that being taken
 * along by a wave is a two or a three and no more, and slow again at the
 * end, so that there is always something left to come back for. In between
 * lies what a surfer does. Nothing gets to the top by itself: standing there,
 * turning, and the tube each have a limit to what they can bring, and a nine
 * takes two of them on the same wave and coming out of it on your feet.
 *
 * The numbers were set by sending the robots of lib/dyning/bots out and
 * asking what each of them ought to get (scripts/dyning-balance.ts holds the
 * table and says who is outside it).
 */
import { smooth01, type Water } from "../sea/sea";
import type { BreakId, HudState, RideEvent, RideResult, TrickName, V3 } from "../types";
import type { Rider } from "./rider";
import { cross, dot, norm } from "./surface";

export const JUDGE = {
  /** On a face this long and it is a ride, s. */
  begin: 0.6,
  /** Off it this long and it was one, s. */
  fade: 1.5,
  /** Behind the crest this long: over the back, s. */
  over: 0.35,
  /** Shorter than this with nothing done on it, and nobody saw it, s. */
  least: 2.5,
  /** What a fall leaves of the score. */
  fell: 0.7,
  /** This much of the time in a tube nobody came out of counts. */
  shut: 0.55,
  /** Less than this taken off the figure he has just seen, and nobody has to be told why. */
  missed: 0.05,

  /** What standing on a full-size wave is worth, however long, and how soon most of it is had, s. After that it is up to him. */
  ride: 1.1,
  rideTime: 4,
  /** A second anywhere on the face is worth at least this much of one in the pocket. */
  edge: 0.5,
  /** The most the time in the tube can bring, how long it takes, s, and how late it comes: a look inside is a barrel in the list below, a long one is this. */
  tube: 3.8,
  tubeTime: 25,
  tubeLate: 2.4,
  /** At its mouth, where the lip still falls past him, a second counts for this much. */
  tubeMouth: 0.45,
  /** The most that turns can bring, however many: he has seen turns. And the most that leaving the water can. */
  turns: 1.15,
  airs: 1.5,
  /** A small wave is turned on nearly as well as a big one: this much of its size counts there. */
  turnSize: 0.3,
  /** The same thing again, and again. */
  stale: 0.3,
  /** Another kind of thing: this much more for everything, up to so many kinds. */
  variety: 0.09,
  kinds: 5,
  /** One thing after another without a rest. */
  flow: 0.16,
  flowTime: 3.2,
} as const;

/** What each is worth done well, once, on a wave of full size. */
export const WORTH: Readonly<Record<TrickName, number>> = {
  "bottom turn": 0.13,
  "top turn": 0.24,
  snap: 0.5,
  cutback: 0.55,
  floater: 0.5,
  drop: 0.45,
  air: 0.62,
  "air 180": 0.95,
  "air 360": 1.45,
  "air 540": 2,
  barrel: 0.16,
  "deep barrel": 0.27,
};

/** What is done with the face of the wave, and what is done over it. Each of the two has a limit to what it brings, however often. */
const TURNS: ReadonlySet<TrickName> = new Set(["bottom turn", "top turn", "snap", "cutback", "floater", "drop"]);
const AIRS: ReadonlySet<TrickName> = new Set(["air", "air 180", "air 360", "air 540"]);

/** The curve: credit to a score out of ten. It reaches the top only for a ride in a thousand. */
export function scoreOf(credit: number): number {
  return Math.min(10, 10.1 * (1 - Math.exp(-0.53 * Math.max(0, credit) ** 1.25)));
}

/** How much what is done on a wave this high is worth: 1 at about six metres, and a little one is not nothing. */
export function sizeWorth(H: number): number {
  return 0.42 + 0.58 * smooth01(0.8, 6, H) + 0.24 * smooth01(5.5, 13, H);
}

/** On the way to `most`, and never there. */
const upTo = (most: number, v: number): number => most * (1 - Math.exp(-v / most));

/** One sweep of the nose across the face, from one turning point to the next. */
type Sweep = {
  /** Up the face, or down it. */
  dir: 1 | -1;
  /** Where the nose pointed when it began, rad: 0 along the wave, up is positive. */
  from: number;
  /** And where it has to point to keep its height: the water runs up the face, so level is some way down. */
  level: number;
  /** The furthest it has come. */
  far: number;
  time: number;
  /** The fastest it went round, rad/s. */
  rate: number;
  /** The highest and the lowest it was on the face meanwhile, in sigma: small is high. */
  high: number;
  low: number;
  speed: number;
  told: boolean;
};

type Ride = {
  break: BreakId | null;
  k: number;
  seconds: number;
  height: number;
  topSpeed: number;
  metres: number;
  /** Seconds in tubes, by the clock he sees in there, and how many they were when this one began, or when the last one was over. */
  barrel: number;
  entered: number;
  /** His longest one, s, and whether it came down on his back. */
  longest: number;
  washed: boolean;
  /** Seconds where it counts, weighed by how near. */
  near: number;
  /** The wave's worth over the ride, by where it counted. */
  size: number;
  /** The most that the two of them have come to: a wave runs out and gets lower, and what he has he keeps. */
  stood: number;
  /** Credit for turns and for airs, before their limits, and for having come out of tubes. */
  turns: number;
  airs: number;
  tubes: number;
  /** Seconds of tube, weighed by how deep and how big: come out of, and in now. And only by how deep, in now, and of those at the back wall. */
  tube: number;
  inside: number;
  insideFor: number;
  deepFor: number;
  counts: Map<TrickName, number>;
  sinceTrick: number;
  chain: { name: TrickName; points: number; count: number }[];
};

export type Scorer = {
  /**
   * After each step: the rider, the water he stands on now, and the events
   * of that one step. What the judge has to say is added to them.
   */
  step(r: Rider, w: Water, dt: number, where: BreakId | null, events: RideEvent[]): void;
  /** For the screen, or null when nobody is riding. */
  live(): HudState["ride"];
  readonly riding: boolean;
  /** Seconds since the last ride ended. */
  readonly idle: number;
  /** He is being carried off: whatever this ride was, it ends here. */
  stop(events: RideEvent[]): void;
};

const e: V3 = [1, 0, 0];
const tn: V3 = [0, 0, -1];
const wrap = (a: number): number => {
  while (a > Math.PI) a -= 2 * Math.PI;
  while (a < -Math.PI) a += 2 * Math.PI;
  return a;
};

/**
 * Which way the nose points on the face: 0 along the crest the way the ride
 * goes (`line`: 1 along (-nz, nx), -1 the other way), up the face positive,
 * half a turn when it points back at the white water.
 */
export function headingOnFace(r: Rider, w: Water, line: number): number {
  e[0] = -w.nz;
  e[1] = 0;
  e[2] = w.nx;
  cross(r.n, e, tn);
  norm(tn);
  return Math.atan2(-dot(r.f, tn), dot(r.f, e) * line);
}

/** How near the part that matters he is, 0..1. The pocket is where the lip is about to go, or has just gone. */
function nearness(w: Water, r: Rider): number {
  const pocket = smooth01(-0.62, 0.02, w.B) * (1 - 0.65 * smooth01(1.9, 2.7, w.B));
  const steep = 0.45 + 0.55 * smooth01(0.95, 0.72, r.n[1]);
  return pocket * steep;
}

export function createScorer(): Scorer {
  let ride: Ride | null = null;
  let onFor = 0;
  let offFor = 0;
  let behindFor = 0;
  let idle = 99;
  let sinceFace = 9;
  /** Which way along the crest this ride goes, and for how long it has been going the other. */
  let line: 1 | -1 = 1;
  let back = 0;
  let heading: number | null = null;
  let sweep: Sweep | null = null;
  /** The nose has been turned back at the white water and has not come round again. */
  let cut: { time: number; B: number; speed: number } | null = null;
  /** Up on the lip, s, and how long since. */
  let top = 0;
  let sinceTop = 0;
  /** The jump he is in: the wave he left, or null when it was only a hop on the flat. */
  let jump: { H: number } | null = null;
  let flying = false;
  /** The highest he has stood, until the first drop is over. */
  let height = 0;
  let dropped = false;

  // The first seconds on a wave are worth the most: nobody gets a ten by standing still for a minute.
  // In the tube it is the other way round. Everybody is in there for a moment; it is the one who stays that they talk about.
  const credit = (q: Ride): number =>
    q.tubes +
    upTo(JUDGE.turns, q.turns) +
    upTo(JUDGE.airs, q.airs) +
    JUDGE.tube * (1 - Math.exp(-(((q.tube + q.inside) / JUDGE.tubeTime) ** JUDGE.tubeLate))) +
    q.stood;

  function forget(): void {
    onFor = offFor = behindFor = 0;
    heading = null;
    sweep = null;
    cut = null;
    top = sinceTop = 0;
    back = 0;
  }

  function begin(r: Rider, w: Water, where: BreakId | null, events: RideEvent[]): void {
    forget();
    // He may be in a tube already, with its clock running.
    const barrel = Math.min(JUDGE.begin, r.barrelTime);
    ride = {
      break: where, k: w.k, seconds: JUDGE.begin, height: w.H, topSpeed: 0, metres: 0, barrel, entered: 0, longest: 0, washed: false, near: 0, size: 0, stood: 0, turns: 0, airs: 0, tubes: 0, tube: 0, inside: 0, insideFor: 0, deepFor: 0,
      counts: new Map(), sinceTrick: 99, chain: [],
    };
    const side: V3 = [-w.nz, 0, w.nx];
    line = dot(r.f, side) * 6 + dot(r.v, side) >= 0 ? 1 : -1;
    height = r.p[1];
    dropped = false;
    events.push({ k: "wave-on", break: where, height: w.H });
  }

  /** `left`: he is carried away from it, on his feet. */
  function finish(made: boolean, events: RideEvent[], left = false): void {
    const q = ride;
    ride = null;
    forget();
    idle = 0;
    if (!q) return;
    let done = 0;
    for (const n of q.counts.values()) done += n;
    if (q.seconds < JUDGE.least && done === 0) return;
    const was = Math.round(scoreOf(credit(q)) * 100) / 100;
    // Whoever is taken out of a tube has not come out of it.
    if (!made || left) q.inside *= JUDGE.shut;
    const score = Math.round(scoreOf(credit(q)) * (made ? 1 : JUDGE.fell) * 100) / 100;
    const result: RideResult = {
      break: q.break,
      score,
      seconds: q.seconds,
      height: q.height,
      topSpeed: q.topSpeed,
      barrel: q.barrel,
      metres: q.metres,
      tricks: [...q.counts].map(([name, count]) => ({ name, count })),
      made,
      best: [],
    };
    if (q.barrel - q.entered > q.longest) result.inside = true;
    else if (q.washed) result.washed = true;
    if (was - score > JUDGE.missed) result.cut = { from: was, by: left ? "left" : q.insideFor > 0 ? "shut" : "fell" };
    events.push({ k: "ride-over", ride: result });
  }

  /** `quality` 0..1: how well it was done. */
  function tell(q: Ride, name: TrickName, quality: number, H: number, events: RideEvent[]): void {
    const n = (q.counts.get(name) ?? 0) + 1;
    q.counts.set(name, n);
    // A bottom turn is how you get anywhere: it does not make a ride various.
    let kinds = 0;
    for (const k of q.counts.keys()) if (k !== "bottom turn") kinds++;
    const various = 1 + JUDGE.variety * Math.min(JUDGE.kinds, Math.max(0, kinds - 1));
    const linked = q.sinceTrick < JUDGE.flowTime ? 1 + JUDGE.flow : 1;
    const turn = TURNS.has(name);
    const big = turn ? 1 + JUDGE.turnSize * (sizeWorth(H) - 1) : sizeWorth(H);
    const worth = (WORTH[name] * quality * big * various * linked) / (1 + JUDGE.stale * (n - 1));
    const before = scoreOf(credit(q));
    if (turn) q.turns += worth;
    else if (AIRS.has(name)) q.airs += worth;
    else q.tubes += worth;
    const points = Math.round((scoreOf(credit(q)) - before) * 100) / 100;
    q.sinceTrick = 0;
    const last = q.chain[q.chain.length - 1];
    if (last && last.name === name) {
      last.count = n;
      last.points += points;
    } else {
      q.chain.push({ name, points, count: n });
      if (q.chain.length > 5) q.chain.shift();
    }
    events.push({ k: "trick", name, points, count: n });
  }

  // ---------------------------------------------------------------- turns

  /** The nose goes up the face and down it: a turn is what lies between two of its turning points. */
  function turns(q: Ride, r: Rider, w: Water, dt: number, events: RideEvent[]): void {
    const now = headingOnFace(r, w, line);
    if (heading === null) {
      heading = now;
      sweep = null;
      return;
    }
    // The short way round. A fold of the lip can turn the ground under him faster than he can turn: that is not his doing.
    const step = Math.max(-12 * dt, Math.min(12 * dt, wrap(now - heading)));
    let h = heading + step;
    if (h > Math.PI * 1.5) h -= 2 * Math.PI;
    if (h < -Math.PI * 1.5) h += 2 * Math.PI;
    heading = h;
    const rate = step / dt;
    const start = (dir: 1 | -1, from: number): Sweep => ({
      dir, from, level: -Math.asin(Math.min(0.94, w.c / Math.max(1, r.speed))), far: h, time: 0, rate: Math.abs(rate), high: w.sigma, low: w.sigma, speed: r.speed, told: false,
    });
    if (!sweep) {
      if (Math.abs(rate) > 0.35) sweep = start(rate > 0 ? 1 : -1, h);
      return;
    }
    const s = sweep;
    s.time += dt;
    s.rate = Math.max(s.rate, Math.abs(rate));
    s.high = Math.min(s.high, w.sigma);
    s.low = Math.max(s.low, w.sigma);
    if ((h - s.far) * s.dir > 0) s.far = h;
    const turnedBack = (s.far - h) * s.dir > 0.12;
    const resting = Math.abs(rate) < 0.45 && s.time > 0.2;
    if (!turnedBack && !resting) return;
    s.told ||= weigh(q, s, w.H, events);
    if (turnedBack) sweep = start(-s.dir as 1 | -1, s.far);
    else if (Math.abs(rate) < 0.12) sweep = null;
  }

  /** What was that? True when it had a name. */
  function weigh(q: Ride, s: Sweep, H: number, events: RideEvent[]): boolean {
    if (s.speed < 5 || H < 1) return false;
    const turned = Math.abs(s.far - s.from);
    const quick = turned / Math.max(0.12, s.time);
    const fast = 0.6 + 0.4 * smooth01(6, 14, s.speed);
    // Seen from the beach: was he on his way up or down before it, and after?
    const before = s.from - s.level;
    const after = s.far - s.level;
    if (s.dir > 0) {
      if (s.low < 0.82 || before > 0.3 || after < 0.35 || turned < 0.5 || quick < 0.55) return false;
      tell(q, "bottom turn", fast * (0.6 + 0.4 * smooth01(0.5, 1.4, turned)), H, events);
      return true;
    }
    // All the way round to the white water is the first half of a cutback: that is told when it is done.
    if (s.far < -1.75 || before < 0.25 || after > 0.2 || turned < 0.45 || quick < 0.55) return false;
    if (s.high < 0.62 && turned > 0.95 && s.rate > 2.3) {
      tell(q, "snap", fast * (0.6 + 0.4 * smooth01(0.9, 1.8, turned)) * (0.8 + 0.2 * smooth01(0.6, 0.25, s.high)), H, events);
      return true;
    }
    if (s.high > 0.86) return false;
    tell(q, "top turn", fast * (0.55 + 0.45 * smooth01(0.45, 1.3, turned)) * (0.75 + 0.25 * smooth01(0.86, 0.45, s.high)), H, events);
    return true;
  }

  /** Down and back at the white water, and round again: a cutback. Turned for good, and the ride goes the other way now. */
  function wayRound(q: Ride, r: Rider, w: Water, along: number, dt: number, events: RideEvent[]): void {
    if (cut) {
      cut.time += dt;
      if (along > 0.3 && cut.time < 3.5) {
        tell(q, "cutback", (0.6 + 0.4 * smooth01(6, 13, cut.speed)) * (0.7 + 0.3 * smooth01(0.6, -0.3, cut.B)), w.H, events);
        cut = null;
      } else if (cut.time >= 3.5) cut = null;
    } else if (along < -0.25 && back < 0.5 && heading !== null && Math.sin(heading) < 0.4 && r.speed > 5) cut = { time: 0, B: w.B, speed: r.speed };
    back = along < -0.2 ? back + dt : Math.max(0, back - 3 * dt);
    if (back > 3) {
      line = -line as 1 | -1;
      back = 0;
      heading = null;
      cut = null;
    }
  }

  // ---------------------------------------------------------------- the lip

  /** Along the top of a lip that is going, and down in front of it again. */
  function floats(q: Ride, r: Rider, w: Water, along: number, dt: number, events: RideEvent[]): void {
    if (w.sigma > -0.65 && w.sigma < 0.16 && w.B > -0.08 && w.B < 2.4 && along > 0.2) {
      top += dt;
      sinceTop = 0;
      return;
    }
    if (top === 0) return;
    sinceTop += dt;
    if (w.sigma > 0.3 && r.onFace > 0.2) {
      if (top > 0.35) {
        tell(q, "floater", 0.55 + 0.45 * smooth01(0.35, 1.3, top), w.H, events);
        // Coming down from it is part of it: not a turn, and not a drop.
        if (sweep) sweep.told = true;
        dropped = true;
      }
      top = 0;
    } else if (sinceTop > 1.3 || w.sigma < -0.8) top = 0;
  }

  /** The way down from the top of a big one, once, at the start. */
  function drop(q: Ride, r: Rider, w: Water, events: RideEvent[]): void {
    if (dropped) return;
    height = Math.max(height, r.p[1]);
    const fell = height - r.p[1];
    if (q.seconds > 4.5) dropped = true;
    else if (r.v[1] > -0.4 && fell > Math.max(1.9, w.H * 0.34) && w.H > 3.4) {
      dropped = true;
      tell(q, "drop", 0.5 + 0.5 * smooth01(0.34, 0.75, fell / w.H), w.H, events);
    }
  }

  // ---------------------------------------------------------------- jumps and tubes

  function jumps(r: Rider, w: Water, events: RideEvent[]): void {
    const land = events.find((ev) => ev.k === "land");
    if (land && land.k === "land") {
      // The nose is somewhere else now: what it was doing before is not a turn.
      heading = null;
      sweep = null;
      if (ride && jump && land.airtime > 0.42 && land.clean > 0.3) {
        const spun = Math.abs(r.spin);
        const name: TrickName = spun > 8.5 ? "air 540" : spun > 5.3 ? "air 360" : spun > 2.5 ? "air 180" : "air";
        // Behind the wave it is still something. Back on it, it is the thing.
        const on = w.sigma > 0.05 && w.sigma < 3.2 ? 1 : 0.55;
        tell(ride, name, (0.45 + 0.55 * smooth01(0.4, 1.3, land.airtime)) * (0.5 + 0.5 * land.clean) * on, jump.H, events);
      }
    }
    if (r.mode !== "air") {
      jump = null;
      flying = false;
    } else if (!flying) {
      flying = true;
      // Off the lip, or sprung from the face. A board that skips off the bulge half way up has only hit a bump.
      const from = r.pop > 0.6 ? 1.05 : 0.58;
      jump = sinceFace < 0.5 && w.H > 1.1 && w.sigma < from && w.sigma > -0.6 ? { H: w.H } : null;
    }
  }

  function tubes(q: Ride, r: Rider, w: Water, dt: number, events: RideEvent[]): void {
    if (r.barrelTime > 0 && r.mode === "ride") {
      // At the mouth the lip is still falling past him. From where it lands he is in there, and at the back wall it closes.
      q.inside += (JUDGE.tubeMouth + (1 - JUDGE.tubeMouth) * smooth01(0.35, 1, w.B)) * r.barrel * sizeWorth(w.H) * dt;
      q.deepFor += smooth01(0.55, 1.75, w.B) * r.barrel * dt;
      q.insideFor += dt * r.barrel;
      q.barrel += dt;
      q.sinceTrick = 0;
      return;
    }
    // Out, one way or the other: a fall has been dealt with before this. A board that hops in there has not come out.
    if (q.barrel > q.entered && r.barrelTime === 0) {
      const seconds = q.barrel - q.entered;
      q.entered = q.barrel;
      // Some boards take a small lip on their back, and him with it.
      const washed = r.doused > 0;
      if (seconds > q.longest) {
        q.longest = seconds;
        q.washed = washed;
      }
      // Whoever waits for him outside has counted what the clock in there shows, and it shows tenths.
      const out = events.find((e) => e.k === "barrel-out");
      if (out?.k === "barrel-out" && !washed) out.seconds = Math.max(out.seconds, Number(seconds.toFixed(1)));
    }
    // What he has done in there is his as soon as he is in the air, also if he comes down in there again.
    if (q.insideFor === 0) return;
    const secs = q.insideFor;
    const deep = q.deepFor / secs > 0.24;
    q.tube += q.inside;
    q.inside = 0;
    q.insideFor = 0;
    q.deepFor = 0;
    if (secs < 0.6) return;
    tell(q, secs > 2.6 && deep ? "deep barrel" : "barrel", 0.5 + 0.5 * smooth01(0.6, 3.5, secs), w.H, events);
  }

  return {
    step(r, w, dt, where, events) {
      idle += dt;
      sinceFace = r.onFace > 0.3 && r.mode === "ride" ? 0 : sinceFace + dt;
      const q = ride;
      if (q) {
        q.seconds += dt;
        q.sinceTrick += dt;
      }
      if (r.mode === "fall") {
        onFor = 0;
        if (q) finish(false, events);
        return;
      }
      jumps(r, w, events);

      if (!q) {
        if (r.mode === "ride") onFor = r.onFace > 0.5 && w.H > 1 ? onFor + dt : Math.max(0, onFor - 2 * dt);
        if (onFor >= JUDGE.begin) begin(r, w, where, events);
        return;
      }

      const flat = Math.hypot(r.v[0], r.v[2]);
      q.topSpeed = Math.max(q.topSpeed, Math.hypot(flat, r.v[1]));
      q.metres += flat * dt;
      tubes(q, r, w, dt, events);
      if (r.mode === "air") {
        // Nobody is late for a wave while he is over it.
        offFor = Math.max(0, offFor - dt);
        return;
      }
      const on = (1 - 0.7 * r.foam) * smooth01(0.1, 0.6, r.onFace);
      const near = Math.max(JUDGE.edge, nearness(w, r) * (0.75 + 0.25 * smooth01(8, 17, flat))) * on * dt;
      q.near += near;
      q.size += sizeWorth(w.H) * near;
      if (q.near > 0) q.stood = Math.max(q.stood, (q.size / q.near) * JUDGE.ride * (1 - Math.exp(-q.near / JUDGE.rideTime)));
      if (r.onFace > 0.4) q.height = Math.max(q.height, w.H);
      const along = (r.f[0] * -w.nz + r.f[2] * w.nx) * line;
      turns(q, r, w, dt, events);
      wayRound(q, r, w, along, dt, events);
      floats(q, r, w, along, dt, events);
      drop(q, r, w, events);

      behindFor = w.sigma < -0.8 || w.k !== q.k ? behindFor + dt : 0;
      // Down in front of a wave that is still standing up is not the shoulder: it will have him again in a moment.
      const coming = w.k === q.k && w.sigma > 0 && w.sigma < 3.6 && w.B > -0.6 && w.B < 1.2;
      offFor = r.onFace < 0.22 && r.barrel < 0.3 && top === 0 ? offFor + dt * (coming ? 0.4 : 1) : 0;
      if (behindFor > JUDGE.over || offFor > JUDGE.fade) {
        // The time it took to be sure is not part of the ride.
        q.seconds = Math.max(JUDGE.begin, q.seconds - Math.max(behindFor, offFor));
        finish(true, events);
      }
    },
    live() {
      if (!ride) return null;
      return {
        score: Math.round(scoreOf(credit(ride)) * 100) / 100,
        seconds: ride.seconds,
        height: ride.height,
        barrel: ride.barrel,
        chain: ride.chain.map((c) => ({ ...c })),
      };
    },
    get riding() {
      return ride !== null;
    },
    get idle() {
      return idle;
    },
    stop(events) {
      if (ride) finish(true, events, true);
      forget();
    },
  };
}
