/**
 * The coins: those that show the way along a route, and the ones somebody
 * dropped in a place where nobody goes. The first lie there whether anybody
 * runs the route or not, and come back when it is started, or after a
 * night. The second are put out by a rule, from where people walk and where
 * the ladders end: never on the way itself, always up on something or
 * behind it, and not the same ones every day. A coin that has been taken
 * today and lies there again is worth less each time, and in the end it
 * stays away until the morning.
 */
import { AGAIN, PAY } from "../../content/shop";
import type { V3 } from "../../types";
import { makeTouch, type Solid } from "./contract";
import { dice } from "./dice";

export type Coin = {
  readonly p: V3;
  /** What it is worth now, kr. */
  worth: number;
  /** Taken, or not there today. */
  gone: boolean;
  /** The route it belongs to. */
  readonly route: string | null;
};

const COINS = {
  /** How near his body, m. */
  reach: 1,
  /** Of him, over his feet: from here to here. */
  low: 0.25,
  high: 1.6,
  /** They hang this high over what they lie on, m. */
  over: 0.9,
  /** And that is at least so wide, m from the middle: something to stand on, not the tip of a post. */
  wide: 0.35,
  /** Loose ones: no two nearer each other than this, m, this many at the most, and the share of them that is there on a day. */
  apart: 13,
  most: 150,
  share: 0.6,
  /** Roofs the rule finds and nobody gets up on: (x, z), and nothing within `clear` of there. */
  never: [[-8.6, -115.3]] as readonly (readonly [number, number])[],
  clear: 3,
  /** Steps of the walk they are looked for from, m, and how many of these are looked at in one step of the game. */
  every: 6,
  looks: 8,
} as const;

const CELL = 8;
const key = (x: number, z: number): number => (Math.floor(x / CELL) + 512) * 1024 + Math.floor(z / CELL) + 512;

/** Where the loose ones may lie, all of them: today's are drawn from these. */
export function hidingPlaces(solid: Solid): V3[] {
  const work = hiding(solid);
  for (;;) {
    const at = work.next();
    if (at.done) return at.value;
  }
}

/** The same a little at a time: it is a tenth of a second's work, and he may be on a wave just then. */
function* hiding(solid: Solid): Generator<undefined, V3[]> {
  const { land } = solid;
  const out: V3[] = [];
  const hit = makeTouch();
  const roof = makeTouch();
  const up: V3 = [0, 1, 0];

  const room = (p: V3): boolean =>
    out.length < COINS.most &&
    COINS.never.every(([x, z]) => Math.hypot(x - p[0], z - p[2]) > COINS.clear) &&
    out.every((q) => Math.hypot(q[0] - p[0], q[2] - p[2], (q[1] - p[1]) * 2) > COINS.apart);
  /** Somewhere to stand at (x, z) between those heights, level, with air over it. */
  const ledge = (x: number, from: number, z: number, drop: number): number | null => {
    if (!solid.floor(x, from, z, drop, hit) || hit.n[1] < 0.93 || hit.fabric === "cloth") return null;
    const y = hit.p[1];
    if (y < 0.9 || solid.ray([x, y + 0.25, z], up, 1.9, roof)) return null;
    // Whoever asks at one point only takes the tip of a post for a floor, and a coin over that is a coin nobody gets.
    for (let a = 0; a < 8; a++) {
      const an = (a / 8) * Math.PI * 2;
      const ax = x + Math.sin(an) * COINS.wide;
      const az = z + Math.cos(an) * COINS.wide;
      if (Math.abs(solid.ground(ax, az) - y) < 0.4 || solid.floor(ax, y + 0.4, az, 0.8, hit)) return y;
    }
    return null;
  };

  for (const [i, l] of land.lines.entries()) {
    if (l.k === "swing" || l.k === "zip" || dice(i, 11) > 0.55) continue;
    yield;
    const top = l.a[1] > l.b[1] ? l.a : l.b;
    for (let a = 0; a < 8; a++) {
      const an = ((a + dice(i, 12)) / 8) * Math.PI * 2;
      const x = top[0] + Math.sin(an) * 1.3;
      const z = top[2] + Math.cos(an) * 1.3;
      const y = ledge(x, top[1] + 1.6, z, 2.4);
      if (y === null || y < solid.ground(x, z) + 1.8) continue;
      const p: V3 = [x, y + COINS.over, z];
      if (room(p)) out.push(p);
      break;
    }
  }

  let n = 0;
  for (const w of land.walks) {
    for (let i = 1; i < w.length; i++) {
      const long = Math.hypot(w[i][0] - w[i - 1][0], w[i][2] - w[i - 1][2]);
      for (let d = COINS.every / 2; d < long; d += COINS.every) {
        n++;
        if (dice(n, 21) > 0.5) continue;
        yield;
        const k = d / long;
        const at: V3 = [w[i - 1][0] + (w[i][0] - w[i - 1][0]) * k, w[i - 1][1] + (w[i][1] - w[i - 1][1]) * k, w[i - 1][2] + (w[i][2] - w[i - 1][2]) * k];
        for (let q = 0; q < 3; q++) {
          const an = dice(n, 22, q) * Math.PI * 2;
          const far = 3.5 + dice(n, 23, q) * 6;
          const x = at[0] + Math.sin(an) * far;
          const z = at[2] + Math.cos(an) * far;
          const y = ledge(x, at[1] + 9, z, 10.5);
          if (y === null) continue;
          const p: V3 = [x, y + COINS.over, z];
          // Up on something, or where one does not see it from the way.
          const high = y > at[1] + 1.7;
          const eye: V3 = [at[0], at[1] + 1.6, at[2]];
          const gap = Math.hypot(p[0] - eye[0], p[1] - eye[1], p[2] - eye[2]);
          const hidden = high || solid.ray(eye, [(p[0] - eye[0]) / gap, (p[1] - eye[1]) / gap, (p[2] - eye[2]) / gap], gap - 0.3, roof);
          if (!hidden || !room(p)) continue;
          out.push(p);
          break;
        }
      }
    }
  }
  return out;
}

export type Coins = {
  readonly list: readonly Coin[];
  /** Changes whenever what lies there does. */
  readonly turn: number;
  /** Once a step until all the loose ones have been found: then `list` is another list. */
  look(): void;
  /** The ones he touches, his feet at p. */
  gather(p: V3): readonly Coin[];
  /** All of a route's lie there again. */
  lay(route: string): void;
  /** The so-manyeth morning: all there again, and worth what they were. */
  morning(day: number): void;
};

export function createCoins(solid: Solid): Coins {
  let list: Coin[] = [];
  const cells = new Map<number, Coin[]>();
  /** How many times each has been taken today. */
  const times = new Map<Coin, number>();
  const add = (p: V3, route: string | null): void => {
    const c: Coin = { p, worth: PAY.coin, gone: false, route };
    list.push(c);
    const k = key(p[0], p[2]);
    const had = cells.get(k);
    if (had) had.push(c);
    else cells.set(k, [c]);
  };
  for (const r of solid.land.routes) for (const p of r.coins) add(p, r.id);
  const laid = list.length;
  let looking: Generator<undefined, V3[]> | null = hiding(solid);
  let turn = 1;
  let today = 0;
  const took: Coin[] = [];

  const strew = (from: number): void => {
    for (let i = from; i < list.length; i++) list[i].gone = list[i].route === null && dice(i, today, 31) > COINS.share;
    turn++;
  };
  /** The loose ones are found while he does something else, and all of them are there at once. */
  const look = (): void => {
    for (let i = 0; looking && i < COINS.looks; i++) {
      const at = looking.next();
      if (!at.done) continue;
      looking = null;
      list = [...list];
      for (const p of at.value) add(p, null);
      strew(laid);
    }
  };

  return {
    get list() {
      return list;
    },
    get turn() {
      return turn;
    },
    look,
    gather(p) {
      took.length = 0;
      for (let i = -1; i <= 1; i++) {
        for (let j = -1; j <= 1; j++) {
          const here = cells.get(key(p[0] + i * COINS.reach, p[2] + j * COINS.reach));
          if (!here) continue;
          for (const c of here) {
            if (c.gone) continue;
            const dx = c.p[0] - p[0];
            const dz = c.p[2] - p[2];
            const y = Math.max(p[1] + COINS.low, Math.min(p[1] + COINS.high, c.p[1]));
            const dy = c.p[1] - y;
            if (dx * dx + dy * dy + dz * dz > COINS.reach * COINS.reach) continue;
            c.gone = true;
            times.set(c, (times.get(c) ?? 0) + 1);
            took.push(c);
          }
        }
      }
      if (took.length > 0) turn++;
      return took;
    },
    lay(route) {
      for (const c of list) {
        if (c.route !== route) continue;
        const share = AGAIN.coin[times.get(c) ?? 0];
        c.gone = share === undefined;
        if (share !== undefined) c.worth = Math.max(1, Math.round(PAY.coin * share));
      }
      turn++;
    },
    morning(day) {
      today = day;
      times.clear();
      for (const c of list) c.worth = PAY.coin;
      strew(0);
    },
  };
}
