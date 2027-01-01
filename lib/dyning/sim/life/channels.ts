/**
 * Where a board can get to by itself: the open water round the island as a
 * coarse net, and the way over it to one point, or to the nearest beach. The
 * net is made a piece at a time while he walks about, or the rest of it at
 * once when somebody whistles before that; a way is found by letting water run
 * backwards from where it is going (a few milliseconds, once a whistle).
 */
import type { Solid as Round } from "../../content/places";
import type { Sea } from "../../sea/sea";

/** m */
const CELL = 12;
const FAR = 65535;
/** Room enough for it between two piles, m: it goes there nose first. */
const SLIM = 0.35;

/** How far it is from everywhere, in cells, to where it is going. */
export type Way = { far: Uint16Array; x: number; z: number };

export type Channels = {
  /** Deep enough for a board and nothing in it. */
  open(x: number, z: number, room?: number): boolean;
  /** The nearest open water to a point, no further off than `most`, m; and `also` whatever else it has to be. */
  nearest(x: number, z: number, most: number, also?: (x: number, z: number) => boolean): { x: number; z: number } | null;
  wayTo(x: number, z: number): Way;
  /** To the nearest beach one can walk up. */
  home(): Way;
  /** A piece more of what the first whistle needs: for whoever has a moment, so that it does not wait for all of it. */
  warm(): void;
  /** Which way to go from here, unit; null when there is no way, or it is there already. */
  next(way: Way, x: number, z: number, out: { x: number; z: number }): boolean;
};

export function createChannels(sea: Sea, rounds: readonly Round[]): Channels {
  const n = Math.ceil(sea.world.size / CELL);
  const at = (v: number): number => Math.max(0, Math.min(n - 1, Math.floor(v / CELL + n / 2)));
  const mid = (i: number): number => (i + 0.5 - n / 2) * CELL;
  const near: Round[] = [];

  const free = (x: number, z: number, room: number, list: readonly Round[]): boolean => {
    if (sea.depth(x, z) < 0.42) return false;
    for (const s of list) {
      const dx = x - s.x;
      const dz = z - s.z;
      if (dx * dx + dz * dz < (s.r + room) * (s.r + room)) return false;
    }
    return true;
  };

  // What the first whistle needs is made in pieces, in this order: the net, the shores, and the way home from everywhere.
  const cells = new Uint8Array(n * n);
  const shores: number[] = [];
  let rows = 0;
  let lines = 0;
  let flow: Flow | null = null;
  let beaches: Way | null = null;
  function piece(): void {
    if (rows < n) {
      const j = rows++;
      for (let i = 0; i < n; i++) if (sea.depth(mid(i), mid(j)) > 0.5) cells[j * n + i] = 1;
      if (rows < n) return;
      for (const s of rounds) {
        // A pile does not close a cell of twelve metres. A hull does.
        if (s.r < 2.5) continue;
        for (let j = at(s.z - s.r); j <= at(s.z + s.r); j++) for (let i = at(s.x - s.r); i <= at(s.x + s.r); i++) if (Math.hypot(mid(i) - s.x, mid(j) - s.z) < s.r + 1) cells[j * n + i] = 0;
      }
    } else if (lines < n) shore(lines++);
    else {
      flow ??= flood(shores, NaN, NaN);
      if (!run(flow, 1500)) return;
      beaches = flow.way;
      flow = null;
    }
  }
  function net(): Uint8Array {
    while (rows < n) piece();
    return cells;
  }
  function home(): Way {
    while (!beaches) piece();
    return beaches;
  }

  function shore(j: number): void {
    if (j < 2 || j >= n - 2) return;
    for (let i = 2; i < n - 2; i++) {
      const o = j * n + i;
      if (!cells[o]) continue;
      for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
        if (cells[o + dx + dz * n]) continue;
        // Low land one and two cells further on: a beach and not the foot of a cliff.
        const y1 = -sea.depth(mid(i + dx), mid(j + dz));
        const y2 = -sea.depth(mid(i + 2 * dx), mid(j + 2 * dz));
        if (y1 > -0.5 && y1 < 2.4 && y2 > 0.4 && y2 < 5) {
          shores.push(o);
          break;
        }
      }
    }
  }

  /** Water that runs backwards from where one is going: there is room for one at a time. */
  type Flow = { way: Way; head: number; tail: number };
  const queue = new Int32Array(n * n);
  function flood(from: readonly number[], x: number, z: number): Flow {
    const far = new Uint16Array(n * n).fill(FAR);
    let tail = 0;
    for (const o of from) {
      far[o] = 0;
      queue[tail++] = o;
    }
    return { way: { far, x, z }, head: 0, tail };
  }
  /** Over so many cells more. True when it has been everywhere. */
  function run(f: Flow, most: number): boolean {
    const { far } = f.way;
    const reach = (o: number, d: number): void => {
      if (far[o] !== FAR || !cells[o]) return;
      far[o] = d;
      queue[f.tail++] = o;
    };
    for (let k = 0; k < most && f.head < f.tail; k++) {
      const o = queue[f.head++];
      const i = o % n;
      const d = far[o] + 1;
      if (i > 0) reach(o - 1, d);
      if (i < n - 1) reach(o + 1, d);
      if (o >= n) reach(o - n, d);
      if (o < n * (n - 1)) reach(o + n, d);
    }
    return f.head >= f.tail;
  }

  function nearest(x: number, z: number, most: number, also: (x: number, z: number) => boolean = () => true): { x: number; z: number } | null {
    if (free(x, z, 0.6, rounds) && also(x, z)) return { x, z };
    for (let r = 3; r <= most; r += r < 24 ? 3 : 6) {
      const k = Math.max(8, Math.round(r * 0.8));
      for (let i = 0; i < k; i++) {
        const a = (i / k) * Math.PI * 2;
        const px = x + Math.sin(a) * r;
        const pz = z + Math.cos(a) * r;
        // Water that leads somewhere: a puddle behind a rock does not.
        if (free(px, pz, 0.6, rounds) && net()[at(pz) * n + at(px)] && also(px, pz)) return { x: px, z: pz };
      }
    }
    return null;
  }

  return {
    open: (x, z, room = 0.6) => free(x, z, room, rounds),
    nearest,
    wayTo(x, z) {
      home();
      const f = flood([at(z) * n + at(x)], x, z);
      run(f, Infinity);
      return f.way;
    },
    home,
    warm() {
      if (!beaches) piece();
    },
    next(way, x, z, out) {
      const { far } = way;
      near.length = 0;
      for (const s of rounds) if (Math.abs(s.x - x) < s.r + 40 && Math.abs(s.z - z) < s.r + 40) near.push(s);
      let least = far[at(z) * n + at(x)];
      let found = false;
      const line = (tx: number, tz: number, sx = x, sz = z, each = 3, room = 0.7): boolean => {
        const d = Math.hypot(tx - sx, tz - sz);
        for (let m = Math.min(2, each); m < d; m += each) if (!free(sx + ((tx - sx) * m) / d, sz + ((tz - sz) * m) / d, room, near)) return false;
        return true;
      };
      // Straight there, when nothing is in between.
      const left = Math.hypot(way.x - x, way.z - z);
      if (left < 40 && line(way.x, way.z)) {
        if (left < 0.3) return false;
        out.x = (way.x - x) / left;
        out.z = (way.z - z) / left;
        return true;
      }
      // Something is: round it, when one corner is enough for that. Among the piles of a pier the net is too coarse to know of any way.
      if (left < 40) {
        let best = Infinity;
        for (const r of [4, 8]) {
          for (let i = 0; i < 16; i++) {
            const a = (i / 16) * Math.PI * 2;
            const tx = x + Math.sin(a) * r;
            const tz = z + Math.cos(a) * r;
            const d = r + Math.hypot(way.x - tx, way.z - tz);
            if (d >= best || !line(tx, tz, x, z, 1, SLIM) || !line(way.x, way.z, tx, tz, 1, SLIM)) continue;
            best = d;
            out.x = Math.sin(a);
            out.z = Math.cos(a);
          }
        }
        if (best < Infinity) return true;
      }
      if (least === 0) return false;
      for (let dj = -3; dj <= 3; dj++) {
        for (let di = -3; di <= 3; di++) {
          const i = at(x) + di;
          const j = at(z) + dj;
          if (i < 0 || j < 0 || i >= n || j >= n) continue;
          const f = far[j * n + i];
          if (f >= least || !line(mid(i), mid(j))) continue;
          least = f;
          found = true;
          const d = Math.hypot(mid(i) - x, mid(j) - z) || 1;
          out.x = (mid(i) - x) / d;
          out.z = (mid(j) - z) / d;
        }
      }
      return found;
    },
  };
}
