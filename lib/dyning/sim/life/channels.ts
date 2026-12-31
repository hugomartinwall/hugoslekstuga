/**
 * Where a board can get to by itself: the open water round the island as a
 * coarse net, and the way over it to one point, or to the nearest beach. The
 * net is made the first time somebody whistles; a way is found by letting
 * water run backwards from where it is going (a few milliseconds, once a
 * whistle).
 */
import type { Solid as Round } from "../../content/places";
import type { Sea } from "../../sea/sea";

/** m */
const CELL = 12;
const FAR = 65535;

/** How far it is from everywhere, in cells, to where it is going. */
export type Way = { far: Uint16Array; x: number; z: number };

export type Channels = {
  /** Deep enough for a board and nothing in it. */
  open(x: number, z: number, room?: number): boolean;
  /** The nearest open water to a point, no further off than `most`, m. */
  nearest(x: number, z: number, most: number): { x: number; z: number } | null;
  wayTo(x: number, z: number): Way;
  /** To the nearest beach one can walk up. */
  home(): Way;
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

  let cells: Uint8Array | null = null;
  function net(): Uint8Array {
    if (cells) return cells;
    cells = new Uint8Array(n * n);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) if (sea.depth(mid(i), mid(j)) > 0.5) cells[j * n + i] = 1;
    for (const s of rounds) {
      // A pile does not close a cell of twelve metres. A hull does.
      if (s.r < 2.5) continue;
      for (let j = at(s.z - s.r); j <= at(s.z + s.r); j++) for (let i = at(s.x - s.r); i <= at(s.x + s.r); i++) if (Math.hypot(mid(i) - s.x, mid(j) - s.z) < s.r + 1) cells[j * n + i] = 0;
    }
    return cells;
  }

  const queue = new Int32Array(n * n);
  function flood(from: readonly number[], x: number, z: number): Way {
    const c = net();
    const far = new Uint16Array(n * n).fill(FAR);
    let head = 0;
    let tail = 0;
    for (const o of from) {
      far[o] = 0;
      queue[tail++] = o;
    }
    const reach = (o: number, d: number): void => {
      if (far[o] !== FAR || !c[o]) return;
      far[o] = d;
      queue[tail++] = o;
    };
    while (head < tail) {
      const o = queue[head++];
      const i = o % n;
      const d = far[o] + 1;
      if (i > 0) reach(o - 1, d);
      if (i < n - 1) reach(o + 1, d);
      if (o >= n) reach(o - n, d);
      if (o < n * (n - 1)) reach(o + n, d);
    }
    return { far, x, z };
  }

  function nearest(x: number, z: number, most: number): { x: number; z: number } | null {
    if (free(x, z, 0.6, rounds)) return { x, z };
    for (let r = 3; r <= most; r += r < 24 ? 3 : 6) {
      const k = Math.max(8, Math.round(r * 0.8));
      for (let i = 0; i < k; i++) {
        const a = (i / k) * Math.PI * 2;
        const px = x + Math.sin(a) * r;
        const pz = z + Math.cos(a) * r;
        // Water that leads somewhere: a puddle behind a rock does not.
        if (free(px, pz, 0.6, rounds) && net()[at(pz) * n + at(px)]) return { x: px, z: pz };
      }
    }
    return null;
  }

  let beaches: Way | null = null;
  return {
    open: (x, z, room = 0.6) => free(x, z, room, rounds),
    nearest,
    wayTo(x, z) {
      return flood([at(z) * n + at(x)], x, z);
    },
    home() {
      if (beaches) return beaches;
      const c = net();
      const from: number[] = [];
      for (let j = 2; j < n - 2; j++) {
        for (let i = 2; i < n - 2; i++) {
          const o = j * n + i;
          if (!c[o]) continue;
          for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]] as const) {
            if (c[o + dx + dz * n]) continue;
            // Low land one and two cells further on: a beach and not the foot of a cliff.
            const y1 = -sea.depth(mid(i + dx), mid(j + dz));
            const y2 = -sea.depth(mid(i + 2 * dx), mid(j + 2 * dz));
            if (y1 > -0.5 && y1 < 2.4 && y2 > 0.4 && y2 < 5) {
              from.push(o);
              break;
            }
          }
        }
      }
      beaches = flood(from, NaN, NaN);
      return beaches;
    },
    next(way, x, z, out) {
      const { far } = way;
      near.length = 0;
      for (const s of rounds) if (Math.abs(s.x - x) < s.r + 40 && Math.abs(s.z - z) < s.r + 40) near.push(s);
      let least = far[at(z) * n + at(x)];
      let found = false;
      const line = (tx: number, tz: number): boolean => {
        const d = Math.hypot(tx - x, tz - z);
        for (let m = 2; m < d; m += 3) if (!free(x + ((tx - x) * m) / d, z + ((tz - z) * m) / d, 0.7, near)) return false;
        return true;
      };
      // Straight there, when nothing is in between.
      if (Number.isFinite(way.x) && Math.hypot(way.x - x, way.z - z) < 40 && line(way.x, way.z)) {
        const d = Math.hypot(way.x - x, way.z - z);
        if (d < 0.3) return false;
        out.x = (way.x - x) / d;
        out.z = (way.z - z) / d;
        return true;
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
