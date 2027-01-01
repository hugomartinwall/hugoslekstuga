/**
 * What the world does to the one on the board, and where he begins.
 *
 * The ride itself is sim/rider.ts. This is everything around it: the round
 * things that stand in the water, the soft wall at the end of the map, the
 * glass floats, the names of places, when the next good wave stands up,
 * and the most important rule of the game: where you are put down so that
 * there is a wave under you a few seconds later, whatever the sea is doing
 * just then.
 *
 * Nothing here is a list of spots and times. A break is followed along its
 * own line of falling lips, out of the solved swell, so a reef that is moved
 * and baked again still starts its rider in the right place.
 */
import { BREAKS, breakAt, breakById, type BreakSpot } from "../content/breaks";
import { FLOATS } from "../content/floats";
import { PLACES, type Solid } from "../content/places";
import { TUNE } from "../content/tune";
import { readPlane } from "../sea/field";
import { makeWater, setSize, smooth01, TAU, type Sea } from "../sea/sea";
import type { BreakId, Controls, RideEvent, V3 } from "../types";
import { makeRider, putRider, stepRider, type Rider } from "./rider";
import { cross, norm } from "./surface";

export const WORLD = {
  /** The world ends softly here, m from its middle. */
  edge: 1430,
  /** Half a board: how near a round thing the middle of it may come, m. */
  girth: 0.5,
  /** Into something round at this speed, m/s: a knock, and a fall. */
  knock: 2,
  crash: 8.5,
  /** How near is near enough to a float, m: from the rider's middle, not his feet. */
  reach: 3.2,
  /** A wave worth telling about, m. */
  worth: 1.2,
  /** How far broken the wave is when it meets a rider who has just been put down. */
  meetAt: -0.35,
  /**
   * Whoever has a wave coming up behind him waits for it (`patience`): from so long before it, s, where it will be
   * broken between this far and this far. Any less and it only lifts him; any more and it is one to get away from.
   */
  waitFor: 7,
  waitFrom: -0.45,
  waitTo: 1,
  /** For the last of it, s, he gets going again, at this much of its speed: it takes whoever moves with it more surely. But where it will be broken further than `still` he had better stay. */
  paddle: 1.7,
  paddleAt: 0.5,
  still: -0.2,
  /** Somebody who comes by faster than this, m/s, is on his way somewhere, and is let through. */
  brisk: 9,
  /** From here to here of having been taken (`Rider.carried`) his hands become his own again, and stay his own when it has had him this long, s. */
  loose: 0.5,
  free: 0.8,
  taken: 1,
} as const;

/** One step along a break's line: where the wave stands at `meetAt`, and when. */
export type LinePoint = {
  x: number;
  z: number;
  /** When a crest is there, s, for the wave named 0. */
  T: number;
  H: number;
  nx: number;
  nz: number;
  /** How much longer the wave goes on breaking along the line from here, s. */
  left: number;
  /** How far the lip would leave a board behind at the worst moment of the next twelve seconds, m: here it all comes down at once. */
  rush: number;
};

/** A place to begin from. */
export type Start = {
  a: number;
  b: number;
  fx: number;
  fz: number;
  speed: number;
  /** The wave it was chosen for: which of the train, seconds until its crest is there, its height, m. Null on calm water. */
  wave: { k: number; seconds: number; height: number } | null;
};

/** The next good wave: which of the train, when its crest is where the rider is now, s, and how high it stands up near him, m. */
export type Incoming = { k: number; seconds: number; height: number };

/** A search for a start that has not been finished. Each step hands over the best there is so far. */
export type Search = Generator<Start | null, Start, undefined>;

/** Finish it now. */
export function finish(s: Search): Start {
  for (;;) {
    const n = s.next();
    if (n.done) return n.value;
  }
}

export type WorldRules = {
  readonly sea: Sea;
  readonly solids: readonly Solid[];
  /** Which floats have been found. The keeper of the save fills it; `step` adds to it. */
  readonly found: Set<number>;
  /** Places that have been visited, breaks among them. */
  readonly seen: Set<string>;
  /** After each step of the rider. `busy`: he is on a wave, so the names of places wait. "ashore": he walks, and what a place is called is for the land to say. */
  step(r: Rider, t: number, dt: number, busy: boolean | "ashore", events: RideEvent[]): void;
  /** Where float `i` is at time `t`. */
  floatAt(i: number, t: number, out: V3): V3;
  /** The next wave that stands up near the rider, or null when neither of the next two does. */
  nextWave(r: Rider, t: number): Incoming | null;
  /** Seconds until the crest of wave `k` is where he is: below zero it has gone by. */
  due(r: Rider, k: number, t: number): number;
  /**
   * Would the next wave, `seconds` from now, lift him if he did as the line about it says? He goes on as he is (`lean`)
   * while he reads it, and then points at the beach and pushes. A bit at a time, like `seek`. What a clock in the corner
   * is right to announce, a wave that stands up somewhere round him, is not yet one that will have him: it may be too low,
   * or broken long before it is here, or he is out of its way before it comes.
   */
  lifts(r: Rider, t: number, seconds: number, lean: number): Generator<undefined, boolean, undefined>;
  /**
   * What his hands come to while a wave is on its way to him. The jet is a good deal faster than a wave: whoever does
   * what everybody does, look at the beach and lean forward, would leave every one of them behind and end on the sand.
   * So the board holds itself back, just enough, and the moment the wave has him his hands are his own again. One for
   * each rider: it remembers whether he waits.
   */
  patience(): (r: Rider, c: Controls, t: number, dt: number) => Controls;
  /** Where to begin at a break at time `t`; with `near`, as close to that point as its wave allows. */
  placeAt(id: BreakId, t: number, near?: readonly [number, number]): Start;
  /**
   * The same, a bit at a time: a step of the search is a third of a
   * millisecond, and fifty of them are enough as a rule, so it can be done
   * behind a moving picture, for a moment that has not come yet. The likeliest are looked at first: whoever runs
   * out of time takes the best so far.
   */
  seek(id: BreakId, t: number, near?: readonly [number, number]): Search;
  /** Open water close by, where nothing breaks. */
  placeCalm(x: number, z: number, fx?: number, fz?: number): Start;
  /** Where to begin again after going down at (x, z): at the break it was, or close by on open water. A bit at a time, like `seek`. */
  seekAfter(x: number, z: number, t: number, fx?: number, fz?: number): Search;
  placeAfter(x: number, z: number, t: number, fx?: number, fz?: number): Start;
  /** The lines of a break: the side it is named for, and the other. */
  lineOf(id: BreakId): { main: readonly LinePoint[]; other: readonly LinePoint[] };
  /** He has been carried: what he was in and is out of now will be told again. Where he still is, he knows. What he picked on the map (`to`) is told at once, whatever he knows. */
  moved(r: Rider, to?: BreakId | null, events?: RideEvent[]): void;
};

export function placeRider(r: Rider, sea: Sea, s: Start, t: number): void {
  putRider(r, sea, s.a, s.b, t, s.fx, s.fz, s.speed);
}

const w0 = makeWater();
const w1 = makeWater();
const side: V3 = [0, 0, 0];

export function createWorldRules(sea: Sea, solids: readonly Solid[]): WorldRules {
  const { world } = sea;
  const P = world.period;
  const arrival = (x: number, z: number): number => readPlane(world.T, world.size, x, z);
  /** How far wave `k` has broken when its crest is at (x, z). Without a wave: the average one. */
  const broken = (x: number, z: number, k: number | null): number =>
    k === null ? readPlane(world.B, world.size, x, z) : sea.state(x, z, arrival(x, z) + k * P, w0).B;

  // ---------------------------------------------------------------- the lines

  /** Slide along the wave's way until it is broken just so far. */
  function settle(x: number, z: number, level: number, k: number | null): { x: number; z: number; off: number } {
    let off = 9;
    for (let i = 0; i < 40; i++) {
      off = level - broken(x, z, k);
      sea.state(x, z, 0, w1);
      const { nx, nz } = w1;
      const rise = (broken(x + nx * 3, z + nz * 3, k) - broken(x - nx * 3, z - nz * 3, k)) / 6;
      const d = Math.max(-6, Math.min(6, off / Math.max(0.012, rise)));
      x += nx * d;
      z += nz * d;
      if (Math.abs(d) < 0.05) break;
    }
    return { x, z, off: Math.abs(off) };
  }

  type Spot = { x: number; z: number; off: number };

  /** Where it stands up first: from where the name was put, along the crest either way, for as long as that is earlier. */
  function source(spot: BreakSpot): Spot {
    const from = settle(spot.peak[0], spot.peak[1], WORLD.meetAt, null);
    let best = from;
    let early = arrival(from.x, from.z);
    for (const way of [1, -1]) {
      let at = from;
      for (let i = 0; i < 60; i++) {
        sea.state(at.x, at.z, 0, w1);
        const next = settle(at.x - w1.nz * 5 * way, at.z + w1.nx * 5 * way, WORLD.meetAt, null);
        const went = Math.hypot(next.x - at.x, next.z - at.z);
        const T = arrival(next.x, next.z);
        if (next.off > 0.1 || went > 25 || went < 1 || T > early + 0.6 || readPlane(world.H, world.size, next.x, next.z) < 1.3) break;
        at = next;
        if (T < early) {
          early = T;
          best = next;
        }
      }
    }
    return best;
  }

  /** Follow a break from there, to the one side or the other, for as long as it is a wave. */
  function trace(from: Spot, way: 1 | -1): LinePoint[] {
    const pts: LinePoint[] = [];
    let at = from;
    let latest = -Infinity;
    for (let i = 0; i < 400; i++) {
      const T = arrival(at.x, at.z);
      const H = readPlane(world.H, world.size, at.x, at.z);
      latest = Math.max(latest, T);
      if (T < latest - 1.5 || H < 1.3) break;
      sea.state(at.x, at.z, 0, w1);
      const { nx, nz } = w1;
      pts.push({ x: at.x, z: at.z, T, H, nx, nz, left: 0, rush: 0 });
      const next = settle(at.x - nz * 5 * way, at.z + nx * 5 * way, WORLD.meetAt, null);
      const went = Math.hypot(next.x - at.x, next.z - at.z);
      if (next.off > 0.1 || went > 25 || went < 1) break;
      at = next;
    }
    const end = pts.length > 0 ? pts[pts.length - 1].T : 0;
    // How far the lip has run along the crest by each of them. A board makes about a sixth more than the wave's own speed, once it is up on it.
    let ran = 0;
    const by = pts.map((p, i) => {
      if (i > 0) {
        const dx = p.x - pts[i - 1].x;
        const dz = p.z - pts[i - 1].z;
        const fwd = dx * p.nx + dz * p.nz;
        ran += Math.sqrt(Math.max(0, dx * dx + dz * dz - fwd * fwd));
      }
      return ran;
    });
    for (const [i, p] of pts.entries()) {
      p.left = Math.max(0, end - p.T);
      sea.state(p.x, p.z, 0, w1);
      for (let j = i; j < pts.length && pts[j].T < p.T + 12; j++) p.rush = Math.max(p.rush, by[j] - by[i] - 1.16 * w1.c * Math.max(0, pts[j].T - p.T - 1.5));
    }
    return pts;
  }

  const lines = {} as Record<BreakId, { main: LinePoint[]; other: LinePoint[] }>;
  for (const b of BREAKS) {
    const way = b.hand === "right" ? 1 : -1;
    const from = source(b);
    lines[b.id] = { main: trace(from, way), other: trace(from, -way as 1 | -1) };
  }

  // ---------------------------------------------------------------- where to begin

  const clearOf = (x: number, z: number, room: number): boolean => {
    for (const s of solids) if (Math.hypot(x - s.x, z - s.z) < s.r + room) return false;
    return Math.hypot(x, z) < WORLD.edge - 20;
  };

  /** On a face for this much of the first seconds after it has come, s: the wave has him. */
  const HAD = 4.5;
  /** And this long without a break, s: he has been lifted. What becomes of it is another thing. */
  const TAKEN = 0.6;
  const spare: RideEvent[] = [];
  /**
   * Put somebody there who does nothing, or somebody who only leans
   * forward, and see for how long the wave has him, up to HAD. A start is
   * only good if it is good for both: those are the two things a new player
   * does. `best` is what a caller who cannot wait is given meanwhile.
   */
  function* carries(s: Start, t: number, lean: number, best: Start | null): Generator<Start | null, number, undefined> {
    const dt = 1 / 60;
    const scout = makeRider();
    placeRider(scout, sea, s, t);
    const wait = patience();
    const hands: Controls = { steer: 0, lean, crouch: false };
    let face = 0;
    const most = (s.wave?.seconds ?? 0) + 5.5;
    for (let i = 0; i < most * 60 && face < HAD; i++) {
      if (i % 15 === 14) yield best;
      spare.length = 0;
      stepRider(scout, wait(scout, hands, t + i * dt, dt), sea, t + i * dt, dt, spare);
      if (scout.mode === "fall") break;
      if (scout.onFace > 0.5) face += dt;
      if (face < 0.6 && i * dt > most - 2.7) return 0;
    }
    return face;
  }

  /**
   * One acts at once, one reads a line in a second, and one in three. It is true when it is true for all of them. By the time
   * it is said he was looked at up to a second ago, so it is counted from there. Of whom it is least true is whoever is quick:
   * where nobody makes him wait yet (`waitFor`) he runs away from the wave.
   */
  const READS = [0.5, 2, 3.7] as const;
  const copied = (r: Rider): Rider => ({ ...r, p: [...r.p], v: [...r.v], f: [...r.f], n: [...r.n] });
  function* lifts(r: Rider, t: number, seconds: number, lean: number): Generator<undefined, boolean, undefined> {
    const dt = 1 / 60;
    // While one after the other is tried he goes on. They all begin where he is now.
    const from = copied(r);
    for (const read of READS) {
      const scout = copied(from);
      const wait = patience();
      const hands: Controls = { steer: 0, lean, crouch: false };
      let had = 0;
      for (let i = 0; had < TAKEN; i++) {
        const now = t + i * dt;
        if (i * dt > seconds + 5) return false;
        if (i % 15 === 14) yield;
        if (i * dt > read) {
          sea.state(scout.a, scout.b, now, w1);
          const off = scout.f[0] * w1.nz - scout.f[2] * w1.nx;
          const to = scout.f[0] * w1.nx + scout.f[2] * w1.nz;
          hands.steer = to > 0 && Math.abs(off) < 0.15 ? 0 : off > 0 ? 1 : -1;
          hands.lean = 1;
        }
        spare.length = 0;
        stepRider(scout, wait(scout, hands, now, dt), sea, now, dt, spare);
        if (scout.mode !== "ride" || sea.depth(scout.p[0], scout.p[2]) + scout.p[1] < 0.5) return false;
        had = scout.onFace > 0.5 ? had + dt : Math.max(0, had - 2 * dt);
      }
    }
    return true;
  }

  /**
   * How long before the crest he is put down, s. Four seconds is a look round; but three waves out of four pass the best
   * of a short reef in between, and a big one that is worth it may take somewhat longer to come than a tail end does.
   */
  const LEADS = [4.3, 5.4, 6.5, 7.5] as const;
  /**
   * How much sooner than that, if it must be, and how far he looks away from the wave's own way, towards the open side,
   * rad. With the wall coming up beside him it lifts him to its top, and the first thing that happens is the way down.
   * Looking at the beach it only pushes him along in front of it.
   */
  const TRIES: readonly [number, number][] = [
    [0, 1],
    [0, 0.8],
    [0.1, 1.15],
    [0.9, 1.25],
    [1.6, 1.3],
    [2.3, 1.35],
    [-0.3, 0.6],
  ];

  type Chance = { pts: readonly LinePoint[]; at: number; k: number; way: 1 | -1; lead: number; worth: number };

  /** The waves of the train that stand somewhere along a break some seconds from `t`, the one most worth having first. */
  function chances(id: BreakId, t: number, near?: readonly [number, number]): Chance[] {
    const { main, other } = lines[id];
    const hand = breakById(id).hand === "right" ? 1 : -1;
    const all: Chance[] = [];
    for (const pts of [main, other]) {
      for (const lead of LEADS) {
        const here = new Map<number, { at: number; miss: number }>();
        for (const [at, p] of pts.entries()) {
          const k = Math.round((t + lead - p.T) / P);
          const miss = Math.abs(p.T + k * P - t - lead);
          const had = here.get(k);
          if (miss < 1.2 && (!had || miss < had.miss)) here.set(k, { at, miss });
        }
        for (const [k, { at }] of here) {
          const p = pts[at];
          if (p.H * setSize(k) < 1.35 || p.left < 5) continue;
          const far = near ? Math.hypot(p.x - near[0], p.z - near[1]) / 220 : Math.hypot(p.x - pts[0].x, p.z - pts[0].z) / 400;
          const size = (setSize(k) - 0.73) / 0.34;
          // A wave that is about to come down all along its length is no start, however big it is.
          const worth =
            Math.min(1, p.left / 22) + 0.9 * size + 0.5 * (p.H / pts[0].H) - far - (pts === main ? 0 : 1.8) - 4 * smooth01(26, 66, p.rush) - 0.12 * (lead - LEADS[0]);
          all.push({ pts, at, k, way: (pts === main ? hand : -hand) as 1 | -1, lead, worth });
        }
      }
    }
    return all.sort((m, n) => n.worth - m.worth);
  }

  /** Where he has to stand to meet that wave when it is about to let go, or null when there is no such place. */
  function meet(c: Chance, t: number, lead: number, look: number): Start | null {
    // Each wave lets go a little earlier or later than the line says, and over a gentle bottom a little is a
    // long way. So where this one will be then is looked for along the line, not read from it.
    let { at } = c;
    let m = settle(c.pts[at].x, c.pts[at].z, WORLD.meetAt, c.k);
    let seconds = arrival(m.x, m.z) + c.k * P - t;
    for (let i = 0; i < 3 && Math.abs(seconds - lead) > 0.35; i++) {
      const want = c.pts[at].T - (seconds - lead);
      let j = at;
      while (j > 0 && c.pts[j].T > want) j--;
      while (j < c.pts.length - 1 && c.pts[j].T < want) j++;
      if (j === at) break;
      const next = settle(c.pts[j].x, c.pts[j].z, WORLD.meetAt, c.k);
      const then = arrival(next.x, next.z) + c.k * P - t;
      if (Math.abs(then - lead) > Math.abs(seconds - lead)) break;
      at = j;
      m = next;
      seconds = then;
    }
    if (seconds < 0.8 || seconds > 8 || Math.hypot(m.x - c.pts[at].x, m.z - c.pts[at].z) > 40) return null;
    sea.state(m.x, m.z, arrival(m.x, m.z) + c.k * P, w1);
    const { nx, nz } = w1;
    const cs = Math.cos(look);
    const sn = Math.sin(look) * c.way;
    // A slow wave never reaches somebody who glides on ahead of it.
    if (w1.c - TUNE.idleSpeed * cs < 2) return null;
    const fx = nx * cs - nz * sn;
    const fz = nz * cs + nx * sn;
    const back = TUNE.idleSpeed * seconds;
    const s: Start = { a: m.x - fx * back, b: m.z - fz * back, fx, fz, speed: TUNE.idleSpeed, wave: { k: c.k, seconds, height: w1.H } };
    if (!clearOf(s.a, s.b, 6) || !clearOf(m.x, m.z, 6)) return null;
    // Whoever turns to the beach instead has to get it too. Off the tip of a reef it stands up beside him and fades in front of him.
    sea.state(s.a, s.b, t, w1);
    for (let d = 0; d <= 36; d += 12) {
      const x = s.a + w1.nx * d;
      const z = s.b + w1.nz * d;
      sea.state(x, z, arrival(x, z) + c.k * P, w0);
      if (w0.B > WORLD.meetAt && w0.H >= WORLD.worth && w0.depth >= 1) return s;
    }
    return null;
  }

  function* seek(id: BreakId, t: number, near?: readonly [number, number]): Search {
    let kept: Start | null = null;
    let had = -1;
    const waves = chances(id, t, near);
    // The best one, looked at every way there is; and if none of that will do, the two after it, and then whatever else is there.
    for (const [from, to, enough] of [[0, 1, 3.6 * HAD], [1, 3, 6], [3, 12, 99]]) {
      for (const [sooner, look] of TRIES) {
        for (const c of waves.slice(from, to)) {
          const s = meet(c, t, c.lead - sooner, look);
          if (!s) continue;
          // The one who does nothing counts for more: he is not going to do anything about it.
          const idle = yield* carries(s, t, 0, kept);
          if (3 * idle + HAD <= had) continue;
          const good = 3 * idle + (yield* carries(s, t, 1, kept));
          if (good <= had) continue;
          had = good;
          kept = s;
          if (good >= 4 * HAD) return s;
        }
      }
      if (had > enough) break;
    }
    // Nothing would take both of them: the best of what there was, or the peak itself.
    return kept ?? placeCalm(breakById(id).peak[0], breakById(id).peak[1]);
  }

  const placeAt = (id: BreakId, t: number, near?: readonly [number, number]): Start => finish(seek(id, t, near));

  /** Deep enough, and nothing that passes here breaks. */
  const calm = (x: number, z: number): boolean => sea.depth(x, z) > 2.6 && readPlane(world.B, world.size, x, z) < -0.62 && clearOf(x, z, 9);

  function placeCalm(x: number, z: number, fx = 0, fz = -1): Start {
    let a = x;
    let b = z;
    search: for (let ring = 0; ring <= 60; ring++) {
      const n = ring === 0 ? 1 : 16;
      for (let i = 0; i < n; i++) {
        const cx = x + Math.cos((TAU * i) / n) * ring * 12;
        const cz = z + Math.sin((TAU * i) / n) * ring * 12;
        if (calm(cx, cz) && calm(cx + 12, cz) && calm(cx - 12, cz) && calm(cx, cz + 12) && calm(cx, cz - 12)) {
          a = cx;
          b = cz;
          break search;
        }
      }
    }
    // Look the way he looked, unless there is something in it: then turn until there is not.
    const from = Math.atan2(fz, fx);
    let look = from;
    let open = -1;
    for (let i = 0; i < 12; i++) {
      const turn = (i % 2 === 0 ? 1 : -1) * Math.ceil(i / 2) * (TAU / 12);
      let free = 0;
      while (free < 90 && calm(a + Math.cos(from + turn) * free, b + Math.sin(from + turn) * free)) free += 10;
      if (free > open + 5) {
        open = free;
        look = from + turn;
      }
      if (open >= 90) break;
    }
    return { a, b, fx: Math.cos(look), fz: Math.sin(look), speed: TUNE.idleSpeed, wave: null };
  }

  function* seekAfter(x: number, z: number, t: number, fx?: number, fz?: number): Search {
    const id = breakAt(x, z);
    if (id) {
      const s = yield* seek(id, t, [x, z]);
      if (s.wave) return s;
    }
    return placeCalm(x, z, fx, fz);
  }
  const placeAfter = (x: number, z: number, t: number, fx?: number, fz?: number): Start => finish(seekAfter(x, z, t, fx, fz));

  // ---------------------------------------------------------------- every step

  const found = new Set<number>();
  const seen = new Set<string>();
  const spots = [
    ...BREAKS.map((b) => ({ id: b.id as string, name: b.name, x: b.x, z: b.z, r: b.r, wave: true })),
    ...PLACES.map((p) => ({ id: p.id, name: p.name, x: p.x, z: p.z, r: p.r, wave: false })),
  ];
  /** Where he is, and whether it has been told. */
  const inside = new Map<string, boolean>();
  let sinceSplash = 9;
  let look = 0;

  /** Turn the nose towards (hx, hz), at most `rate` rad/s. */
  function turnTo(r: Rider, hx: number, hz: number, rate: number, dt: number): void {
    cross(r.f, r.n, side);
    const off = Math.atan2(hx * side[0] + hz * side[2], hx * r.f[0] + hz * r.f[2]);
    const ang = Math.max(-1, Math.min(1, off * 2)) * rate * dt;
    const c = Math.cos(ang);
    const s = Math.sin(ang);
    for (let i = 0; i < 3; i++) r.f[i] = r.f[i] * c + side[i] * s;
    norm(r.f);
  }

  /** Slide him over the water, and his place on it with him. */
  function shove(r: Rider, dx: number, dz: number): void {
    r.p[0] += dx;
    r.p[2] += dz;
    r.a += dx;
    r.b += dz;
  }

  function bump(r: Rider, dt: number, events: RideEvent[]): void {
    sinceSplash += dt;
    for (const s of solids) {
      const dx = r.p[0] - s.x;
      const dz = r.p[2] - s.z;
      const room = s.r + WORLD.girth;
      if (dx > room || dx < -room || dz > room || dz < -room) continue;
      const d = Math.hypot(dx, dz);
      if (d >= room || r.p[1] > s.top + 0.3) continue;
      const nx = d > 1e-6 ? dx / d : 1;
      const nz = d > 1e-6 ? dz / d : 0;
      shove(r, nx * (room - d), nz * (room - d));
      const into = -(r.v[0] * nx + r.v[2] * nz);
      if (into <= 0 || r.mode === "fall") continue;
      // What was going into it comes back a little, and the nose is turned along it: nobody stands with his board against a pile.
      r.v[0] += nx * into * 1.3;
      r.v[2] += nz * into * 1.3;
      const along = r.f[0] * -nz + r.f[2] * nx >= 0 ? 1 : -1;
      turnTo(r, -nz * along + nx * 0.35, nx * along + nz * 0.35, 9, dt);
      const hurt = smooth01(WORLD.knock, WORLD.crash, into);
      if (hurt > 0) {
        r.balance -= hurt >= 1 ? 2 : hurt * 0.8;
        r.shock = Math.max(r.shock, into * 0.4);
      }
      if (into > 1.5 && sinceSplash > 0.3) {
        sinceSplash = 0;
        events.push({ k: "splash", size: Math.min(1, into / 12) });
      }
    }
  }

  function edge(r: Rider, dt: number): void {
    const d = Math.hypot(r.p[0], r.p[2]);
    const over = d - WORLD.edge;
    if (over <= 0) return;
    const hx = -r.p[0] / d;
    const hz = -r.p[2] / d;
    // The nose comes round first, faster than the hands can hold it; then the water itself runs home.
    const k = Math.min(1, over / 60);
    if (r.mode !== "fall") turnTo(r, hx, hz, 0.7 + 3.6 * k, dt);
    const drift = 7 * smooth01(0, 90, over) * dt;
    if (r.mode === "air") {
      r.p[0] += hx * drift;
      r.p[2] += hz * drift;
    } else shove(r, hx * drift, hz * drift);
  }

  const drift = (i: number, t: number): [number, number] => [1.7 * Math.sin(t * 0.067 + i * 1.7), 1.7 * Math.cos(t * 0.051 + i * 2.3)];

  function floatAt(i: number, t: number, out: V3): V3 {
    const f = FLOATS[i];
    if (f.hang !== undefined) {
      // On a line from something that stands: it swings, it does not float.
      out[0] = f.x + 0.16 * Math.sin(t * 0.9 + i);
      out[1] = f.hang;
      out[2] = f.z + 0.12 * Math.cos(t * 0.7 + i * 2);
      return out;
    }
    const [dx, dz] = drift(i, t);
    sea.at(f.x + dx, f.z + dz, t, w0);
    out[0] = w0.x;
    out[1] = w0.y + 0.08;
    out[2] = w0.z;
    return out;
  }

  const fp: V3 = [0, 0, 0];
  function gather(r: Rider, t: number, events: RideEvent[]): void {
    if (r.mode === "fall") return;
    for (let i = 0; i < FLOATS.length; i++) {
      const f = FLOATS[i];
      // A wave carries what floats on it, and the board, a wave's height or two from where they rest.
      if (Math.abs(f.x - r.a) > 34 || Math.abs(f.z - r.b) > 34 || found.has(i)) continue;
      floatAt(i, t, fp);
      const dx = fp[0] - (r.p[0] + r.n[0] * 0.8);
      const dy = fp[1] - (r.p[1] + r.n[1] * 0.8);
      const dz = fp[2] - (r.p[2] + r.n[2] * 0.8);
      if (dx * dx + dy * dy + dz * dz > WORLD.reach * WORLD.reach) continue;
      found.add(i);
      events.push({ k: "float", index: i, found: found.size, total: FLOATS.length });
    }
  }

  function name(s: (typeof spots)[number], events: RideEvent[]): void {
    inside.set(s.id, true);
    events.push({ k: "place", id: s.id, name: s.name, first: !seen.has(s.id) });
    seen.add(s.id);
  }

  function greet(r: Rider, dt: number, busy: boolean | "ashore", events: RideEvent[]): void {
    look -= dt;
    if (look > 0) return;
    look = 0.25;
    for (const s of spots) {
      const d = Math.hypot(r.p[0] - s.x, r.p[2] - s.z);
      if (d < s.r) {
        if (!inside.has(s.id)) inside.set(s.id, false);
        // A wave reaches far in over the land. Its name is still news when he comes out to it.
        if (busy === "ashore" && !s.wave) inside.set(s.id, true);
      } else if (d > s.r * 1.2 + 10) inside.delete(s.id);
      // A name waits until he has time for it, and where he is no longer by then he has not been.
      if (!busy && inside.get(s.id) === false) name(s, events);
    }
  }

  // ---------------------------------------------------------------- the next one

  /** Round the rider and ahead of him, m: where a wave could stand up and still be his. */
  const ROUND: readonly [number, number][] = [[0, 0], [16, 0], [34, 0], [0, 26], [0, -26], [22, 24], [22, -24], [0, 55], [0, -55], [30, 50], [30, -50]];

  const due = (r: Rider, k: number, t: number): number => arrival(r.a, r.b) + k * P - t;

  /**
   * It is one crest that is followed, the next that has not gone by under him, and only whether anything comes of it is
   * asked of the water round him: a clock that jumped from one place to another as he moved would be no clock.
   */
  function nextWave(r: Rider, t: number): Incoming | null {
    sea.state(r.a, r.b, t, w1);
    const { nx, nz } = w1;
    const next = Math.ceil(-due(r, 0, t) / P);
    for (const k of [next, next + 1]) {
      let height = 0;
      for (const [fwd, across] of ROUND) {
        const x = r.a + nx * fwd - nz * across;
        const z = r.b + nz * fwd + nx * across;
        sea.state(x, z, arrival(x, z) + k * P, w0);
        // It stands up here: steep, and not yet spent.
        if (w0.B > -0.5 && w0.B < 1.1 && w0.H >= WORLD.worth && w0.depth >= 1) height = Math.max(height, w0.H);
      }
      if (height > 0) return { k, seconds: due(r, k, t), height };
    }
    return null;
  }

  /** How fast he may go the way he looks, m/s, and still be there when the next wave stands up. Infinity: nothing to wait for. */
  function waitFor(r: Rider, t: number, lean: number): number {
    const flat = Math.hypot(r.f[0], r.f[2]);
    if (r.mode !== "ride" || flat < 0.3) return Infinity;
    const hx = r.f[0] / flat;
    const hz = r.f[2] / flat;
    sea.state(r.a, r.b, t, w1);
    // Out to sea, or along the beach: he will meet it soon enough.
    const to = hx * w1.nx + hz * w1.nz;
    if (to < 0.3) return Infinity;
    const { c } = w1;
    const k = Math.ceil(-due(r, 0, t) / P);
    const left = due(r, k, t);
    if (left > WORLD.waitFor) return Infinity;
    sea.state(r.a, r.b, t + left, w0);
    if (w0.H < WORLD.worth || w0.B > WORLD.waitTo || w0.depth < 1) return Infinity;
    // Hands off and looking along it he only glides, and that is no hurry.
    const glide = TUNE.idleSpeed * (1 - smooth01(0.05, 0.4, lean)) * (1 - smooth01(0.5, 0.8, to));
    const going = Math.max(glide, left < WORLD.paddle ? WORLD.paddleAt * c * (1 - smooth01(WORLD.still, WORLD.still + 0.6, w0.B)) : 0);
    if (w0.B > WORLD.waitFrom) return going;
    // Not here, but further in: as fast as takes him there when it is.
    let was = w0.B;
    for (let d = 5; d <= 110; d += 5) {
      const x = r.a + hx * d;
      const z = r.b + hz * d;
      const then = arrival(x, z) + k * P;
      sea.state(x, z, then, w0);
      if (w0.B > WORLD.waitFrom) {
        if (w0.H < WORLD.worth) return Infinity;
        const at = d - 5 * Math.min(1, (w0.B - WORLD.waitFrom) / Math.max(0.01, w0.B - was));
        return Math.max(going, at / Math.max(0.3, then - t));
      }
      was = w0.B;
    }
    return Infinity;
  }

  function patience(): (r: Rider, c: Controls, t: number, dt: number) => Controls {
    const held: Controls = { steer: 0, lean: 0, crouch: false };
    let most = Infinity;
    let since = 0;
    let waits = false;
    let had = 0;
    return (r, c, t, dt) => {
      since -= dt;
      const speed = Math.hypot(r.v[0], r.v[2]);
      had = r.carried > WORLD.free ? had + dt : 0;
      // Who sits back himself knows what he is doing. And who has been on it for a while is at the bottom of a turn when it lets go of him.
      if (c.lean < -0.05 || had > WORLD.taken) waits = false;
      if (c.lean < -0.05 || had > 0) return c;
      if (since <= 0) {
        since = 0.05;
        most = waitFor(r, t, c.lean);
        // Somebody who comes by at speed is on his way somewhere.
        if (most === Infinity) waits = false;
        else if (speed < WORLD.brisk) waits = true;
      }
      if (!waits) return c;
      const lean = Math.max(-0.5, Math.min(1, (most - speed) * 0.35));
      held.steer = c.steer;
      held.crouch = c.crouch;
      // The more it has him, the more his hands are his own again.
      held.lean = Math.min(c.lean, lean + (1 - lean) * smooth01(WORLD.loose, WORLD.free, r.carried));
      return held;
    };
  }

  return {
    sea,
    solids,
    found,
    seen,
    patience,
    step(r, t, dt, busy, events) {
      bump(r, dt, events);
      edge(r, dt);
      gather(r, t, events);
      greet(r, dt, busy, events);
    },
    floatAt,
    nextWave,
    due,
    lifts,
    placeAt,
    seek,
    placeCalm,
    seekAfter,
    placeAfter,
    lineOf: (id) => lines[id],
    moved(r, to = null, events = []) {
      for (const s of spots) {
        // The next good one may stand up at the very edge of what is called so, or a few metres outside of it.
        if (s.id === to) name(s, events);
        else if (Math.hypot(r.p[0] - s.x, r.p[2] - s.z) > s.r) inside.delete(s.id);
      }
      look = 0;
    },
  };
}
