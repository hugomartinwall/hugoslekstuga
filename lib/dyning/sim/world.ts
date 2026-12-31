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
import type { BreakId, RideEvent, V3 } from "../types";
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

export type Incoming = { seconds: number; height: number };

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
  /** After each step of the rider. `busy`: he is on a wave, so the names of places wait. */
  step(r: Rider, t: number, dt: number, busy: boolean, events: RideEvent[]): void;
  /** Where float `i` is at time `t`. */
  floatAt(i: number, t: number, out: V3): V3;
  /** Seconds until the next good wave stands up near the rider, and how high it will be. */
  nextWave(r: Rider, t: number): Incoming | null;
  /** Where to begin at a break at time `t`; with `near`, as close to that point as its wave allows. */
  placeAt(id: BreakId, t: number, near?: readonly [number, number]): Start;
  /**
   * The same, a bit at a time: a step of the search is a fraction of a
   * millisecond, so it can be done behind a moving picture, for a moment
   * that has not come yet. The likeliest are looked at first: whoever runs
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
  /** He has been carried: what he was in and is out of now will be told again. Where he still is, he knows. */
  moved(r: Rider): void;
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

  /** On a face for this much of the first ten seconds, s: the wave has him. */
  const HAD = 4.5;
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
    let face = 0;
    for (let i = 0; i < 10 * 60 && face < HAD; i++) {
      if (i % 45 === 44) yield best;
      spare.length = 0;
      stepRider(scout, { steer: 0, lean, crouch: false }, sea, t + i * dt, dt, spare);
      if (scout.mode === "fall") break;
      if (scout.onFace > 0.5) face += dt;
      if (face < 0.6 && i * dt > 7.2) return 0;
    }
    return face;
  }

  /**
   * How long before the crest to put him down, s, and how far he looks away
   * from the wave's own way, towards the open side, rad. Looking at the
   * beach is the postcard, and comes first. But a jet that is faster than
   * the wave leaves it behind from there; looking more along the wave, he
   * runs beside it until it has him.
   */
  const TRIES: readonly [number, number][] = [
    [4.6, 0.6],
    [4.3, 0.9],
    [4.2, 1.15],
    [3.4, 1.25],
    [2.7, 1.3],
    [2, 1.35],
  ];

  type Chance = { pts: readonly LinePoint[]; at: number; k: number; way: 1 | -1; worth: number };

  /** The waves of the train that stand somewhere along a break `lead` seconds from `t`, the one most worth having first. */
  function chances(id: BreakId, t: number, lead: number, near?: readonly [number, number]): Chance[] {
    const { main, other } = lines[id];
    const hand = breakById(id).hand === "right" ? 1 : -1;
    const out: Chance[] = [];
    for (const pts of [main, other]) {
      if (pts.length === 0) continue;
      const best = new Map<number, { at: number; miss: number }>();
      for (const [at, p] of pts.entries()) {
        const k = Math.round((t + lead - p.T) / P);
        const miss = Math.abs(p.T + k * P - t - lead);
        const had = best.get(k);
        if (miss < 1.2 && (!had || miss < had.miss)) best.set(k, { at, miss });
      }
      for (const [k, { at }] of best) {
        const p = pts[at];
        if (p.H * setSize(k) < 1.35) continue;
        const far = near ? Math.hypot(p.x - near[0], p.z - near[1]) / 220 : Math.hypot(p.x - pts[0].x, p.z - pts[0].z) / 400;
        const size = (setSize(k) - 0.73) / 0.34;
        // A wave that is about to come down all along its length is no start, however big it is.
        const worth = Math.min(1, p.left / 22) + 0.9 * size + 0.5 * (p.H / pts[0].H) - far - (pts === main ? 0 : 1.8) - 4 * smooth01(26, 66, p.rush);
        out.push({ pts, at, k, way: (pts === main ? hand : -hand) as 1 | -1, worth });
      }
    }
    return out.sort((m, n) => n.worth - m.worth);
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
    return clearOf(s.a, s.b, 6) && clearOf(m.x, m.z, 6) ? s : null;
  }

  function* seek(id: BreakId, t: number, near?: readonly [number, number]): Search {
    let kept: Start | null = null;
    let had = -1;
    // The two best waves, looked at every way there is; and if none of that will do, whatever else is there.
    for (const [from, to] of [[0, 2], [2, 6]]) {
      for (const [lead, look] of TRIES) {
        for (const c of chances(id, t, lead, near).slice(from, to)) {
          const s = meet(c, t, lead, look);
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
      if (had > 3 * 2) break;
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
    ...BREAKS.map((b) => ({ id: b.id as string, name: b.name, x: b.x, z: b.z, r: b.r })),
    ...PLACES.map((p) => ({ id: p.id, name: p.name, x: p.x, z: p.z, r: p.r })),
  ];
  const inside = new Set<string>();
  /** Names that wait for the ride to end. */
  const waiting: { id: string; name: string; first: boolean }[] = [];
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

  function greet(r: Rider, dt: number, busy: boolean, events: RideEvent[]): void {
    look -= dt;
    if (look <= 0) {
      look = 0.25;
      for (const s of spots) {
        const d = Math.hypot(r.p[0] - s.x, r.p[2] - s.z);
        if (d < s.r) {
          if (inside.has(s.id)) continue;
          inside.add(s.id);
          const first = !seen.has(s.id);
          seen.add(s.id);
          waiting.push({ id: s.id, name: s.name, first });
        } else if (d > s.r * 1.2 + 10) inside.delete(s.id);
      }
    }
    if (busy || waiting.length === 0) return;
    for (const p of waiting) events.push({ k: "place", ...p });
    waiting.length = 0;
  }

  // ---------------------------------------------------------------- the next one

  /** Round the rider and ahead of him, m: where a wave could stand up and still be his. */
  const ROUND: readonly [number, number][] = [[0, 0], [16, 0], [34, 0], [0, 26], [0, -26], [22, 24], [22, -24], [0, 55], [0, -55], [30, 50], [30, -50]];

  function nextWave(r: Rider, t: number): Incoming | null {
    let best: Incoming | null = null;
    sea.state(r.a, r.b, t, w1);
    const { nx, nz } = w1;
    for (const [fwd, across] of ROUND) {
      const x = r.a + nx * fwd - nz * across;
      const z = r.b + nz * fwd + nx * across;
      const T = arrival(x, z);
      // The next crest here that has not come yet.
      const k = Math.ceil((t - T) / P);
      sea.state(x, z, T + k * P, w0);
      // It stands up here: steep, and not yet spent.
      if (w0.B < -0.5 || w0.B > 1.1 || w0.H < WORLD.worth || w0.depth < 1) continue;
      const seconds = T + k * P - t;
      if (!best || seconds < best.seconds - 0.4 || (seconds < best.seconds + 0.4 && w0.H > best.height)) best = { seconds, height: w0.H };
    }
    return best;
  }

  return {
    sea,
    solids,
    found,
    seen,
    step(r, t, dt, busy, events) {
      bump(r, dt, events);
      edge(r, dt);
      gather(r, t, events);
      greet(r, dt, busy, events);
    },
    floatAt,
    nextWave,
    placeAt,
    seek,
    placeCalm,
    seekAfter,
    placeAfter,
    lineOf: (id) => lines[id],
    moved(r) {
      for (const s of spots) if (Math.hypot(r.p[0] - s.x, r.p[2] - s.z) > s.r) inside.delete(s.id);
      waiting.length = 0;
      look = 0;
    },
  };
}
