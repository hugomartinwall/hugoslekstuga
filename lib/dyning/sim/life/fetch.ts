/**
 * Where his board turns up on land when he has whistled: near him, and where
 * he does not see it come. In a rack, when there is one that near; on his own
 * last steps, which are free ground because he has just walked there; or
 * wherever else he could walk to from where he stands. Up on a roof without
 * room for it that is down on the ground beside the house. It is one look a
 * step, so a whistle costs nothing anybody could feel. When there has been no
 * such place for some seconds, the nearest rack will do.
 */
import type { Spot } from "../../land/format";
import type { V3 } from "../../types";
import { makeTouch, type Solid } from "./contract";

export const FETCH = {
  /** No further from him than this, m, and not at his heels. */
  far: 9,
  near: 2.5,
  /** He remembers a step every so many metres, and so many of them: that is how far back his way is known. */
  every: 0.7,
  steps: 24,
  /** Of the steps he took before he was last off his feet: higher than this over where he is now, m, he has come down from there. */
  up: 1,
  /** And lower than that, m, he has climbed up from there. */
  down: -1.2,
  /** So high over the ground, or over the sea, m, it may be a roof, and he is not on it any more. */
  roof: 1.3,
  deck: 3.2,
  /** Lower over the sea than this it is in it, m. */
  dry: 0.35,
  /** What it is put on is as high as where he stood, m: no table, no wall. And all of it lies on that: so much air under it, m, at the least and at the most. */
  flat: 0.35,
  air: [0.05, 0.3],
  /** His way to here was no steeper than this, rise over run: what stands at the head of a ladder is not near him. */
  steep: 0.8,
  /** When there has been no such place for so long, s, one below will do, where he climbed up or beside the house, no deeper than this, m; or a step of the stairs. And after so long, s, it lies no better than he could lay it himself. */
  enough: 1.5,
  deep: 16,
  well: 3,
  /** Straight out from him, beginning behind the picture, radians; so far a step, and no step higher than that, m. */
  ways: [0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05, 1.4, -1.4, 1.75, -1.75],
  stride: 0.5,
  high: 0.45,
  /** Down from where he stands the ground is looked for so far out, m. */
  rings: [3.5, 5, 7, 9],
  /** A rack this much higher or lower is on another floor, m. And so far off nobody notices a board more in it. */
  floor: 1.5,
  away: 45,
  /** So long he may go on looking at every place there is, s. */
  patience: 6,
} as const;

/** How it is put down somewhere (`place` in board.ts). */
type Put = { p: V3; f: V3; n: V3; y: number };
export type Found = { p: V3; f: V3; n: V3; at: "ground" | "rack" };

export type Fetch = {
  /** One step of his. `afoot`: his feet are on something, and he could put it down here; `off`: they are not. */
  walked(p: V3, yaw: number, afoot: boolean, off: boolean): void;
  /** He is somewhere else now, and has not walked there. */
  clear(): void;
  /** He could walk straight there. */
  clears(p: V3, q: V3): boolean;
  /** One look. `view`: which way the picture looks. Null: not here. */
  look(p: V3, view: number, waited: number, racks: readonly Spot[]): Found | null;
};

export type FetchWays = {
  solid: Solid;
  /** As if he put it down himself, standing at q. */
  place(q: V3, yaw: number): Put | null;
  rack(s: Spot): { p: V3; f: V3; n: V3 };
  /** Would he see it there? */
  sees(q: V3): boolean;
  /** Something stands there that is not part of the land. */
  stands(q: V3): boolean;
};

type Step = { p: V3; yaw: number; leg: number };
const SKY: V3 = [0, 1, 0];

export function createFetch({ solid, place, rack, sees, stands }: FetchWays): Fetch {
  const trail: Step[] = Array.from({ length: FETCH.steps }, () => ({ p: [0, 0, 0], yaw: 0, leg: 0 }));
  /** So many of them are true, and the last one is there. */
  let known = 0;
  let last = 0;
  /** Counts up whenever he is off his feet. */
  let leg = 0;
  let hung = false;
  /** Which of all the places is next. And how long he had waited at the last look: no longer than that now, and he has whistled again. */
  let turn = 0;
  let asked = 0;
  const hit = makeTouch();
  const wall = makeTouch();
  const from: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, 0];
  const at: V3 = [0, 0, 0];

  const free = (p: V3, q: V3, up: number): boolean => {
    const dx = q[0] - p[0];
    const dy = q[1] - p[1];
    const dz = q[2] - p[2];
    const d = Math.hypot(dx, dy, dz);
    if (d < 0.01) return true;
    from[0] = p[0];
    from[1] = p[1] + up;
    from[2] = p[2];
    dir[0] = dx / d;
    dir[1] = dy / d;
    dir[2] = dz / d;
    return !solid.ray(from, dir, d, wall);
  };
  const clears = (p: V3, q: V3): boolean => free(p, q, 0.6) && free(p, q, 1.3);
  /** On the ground or a deck over the water, as far as one can tell, and not on a roof. */
  const low = (q: V3): boolean => {
    const ground = solid.ground(q[0], q[2]);
    return q[1] < (ground < 0.2 ? FETCH.deck : ground + FETCH.roof);
  };

  /** From end to end it lies on what it is put on: no edge of that comes up through it, and nothing low lies in its way. One that stands in the sand has nothing but its tail in it. */
  const lies = ({ p, f }: Put): boolean => {
    if (f[1] > 0.5) return true;
    for (const k of [-1, 1]) {
      for (let i = 0; i < 3; i++) {
        from[i] = p[i];
        dir[i] = f[i] * k;
      }
      from[1] += 0.06;
      if (solid.ray(from, dir, 1, wall)) return false;
    }
    for (const k of [-0.75, -0.35, 0, 0.35, 0.75]) {
      const x = p[0] + f[0] * k;
      const z = p[2] + f[2] * k;
      const y = p[1] + f[1] * k;
      const air = y - Math.max(solid.ground(x, z), solid.floor(x, y + 0.4, z, 0.8, hit) ? hit.p[1] : -Infinity);
      if (air < FETCH.air[0] || air > FETCH.air[1]) return false;
    }
    return true;
  };

  /** It can be put down by whoever stands at q, and nobody sees any of it, from end to end. */
  function put(q: V3, yaw: number, waited: number): Found | null {
    at[0] = q[0];
    at[1] = q[1] + 0.6;
    at[2] = q[2];
    if (sees(at)) return null;
    const how = place(q, yaw);
    if (!how || how.y < FETCH.dry || (waited < FETCH.enough && Math.abs(how.y - q[1]) > FETCH.flat) || (waited < FETCH.well && !lies(how))) return null;
    for (const k of [0, 0.9, -0.9]) {
      for (let i = 0; i < 3; i++) at[i] = how.p[i] + how.f[i] * k;
      if (sees(at) || stands(at)) return null;
    }
    return { p: how.p, f: how.f, n: how.n, at: "ground" };
  }

  function inRack(p: V3, racks: readonly Spot[]): Found | null {
    let best: Spot | null = null;
    let least: number = FETCH.far;
    for (const s of racks) {
      const d = Math.hypot(s.p[0] - p[0], s.p[2] - p[2]);
      if (d >= least || Math.abs(s.p[1] - p[1]) > FETCH.floor || sees([s.p[0], s.p[1] + 1, s.p[2]])) continue;
      // To before it: what it is made of is in the way of the rest.
      const q: V3 = [s.p[0] + Math.sin(s.yaw) * 0.9, s.p[1], s.p[2] + Math.cos(s.yaw) * 0.9];
      if (!clears(p, q)) continue;
      least = d;
      best = s;
    }
    return best ? { ...rack(best), at: "rack" } : null;
  }

  /** May it stand where he stood `back` steps ago? */
  function onHisWay(s: Step, p: V3, waited: number): boolean {
    const d = Math.hypot(s.p[0] - p[0], s.p[2] - p[2]);
    if (d < FETCH.near || d > FETCH.far) return false;
    const h = s.p[1] - p[1];
    // He has walked from there to here.
    if (s.leg === leg) return Math.abs(h) < d * FETCH.steep;
    return low(s.p) && h < FETCH.up && (h > FETCH.down || waited > FETCH.enough);
  }

  /** Straight out from him, as far as he could walk. */
  function outwards(p: V3, an: number, waited: number): Found | null {
    const sx = Math.sin(an);
    const sz = Math.cos(an);
    let h = p[1];
    for (let d: number = FETCH.stride; d <= FETCH.far; d += FETCH.stride) {
      const x = p[0] + sx * d;
      const z = p[2] + sz * d;
      if (!solid.floor(x, h + FETCH.high, z, FETCH.high * 2, hit) || hit.n[1] < 0.75 || hit.p[1] < FETCH.dry) return null;
      h = hit.p[1];
      if (d < FETCH.near || d % 1) continue;
      const q: V3 = [x, h, z];
      if (!clears(p, q)) return null;
      const how = put(q, an, waited);
      if (how) return how;
    }
    return null;
  }

  /** Down there beside what he stands on, under the open sky. */
  function below(p: V3, an: number, waited: number): Found | null {
    for (const d of FETCH.rings) {
      const x = p[0] + Math.sin(an) * d;
      const z = p[2] + Math.cos(an) * d;
      if (!solid.floor(x, p[1] + FETCH.down, z, FETCH.deep, hit) || hit.n[1] < 0.8) continue;
      const q: V3 = [x, hit.p[1], z];
      if (q[1] < FETCH.dry || !low(q) || solid.ray([x, q[1] + 1.6, z], SKY, 40, wall)) continue;
      const how = put(q, an, waited);
      if (how) return how;
    }
    return null;
  }

  function nearest(p: V3, racks: readonly Spot[]): Found | null {
    let best: Spot | null = null;
    let least = Infinity;
    for (const s of racks) {
      const d = Math.hypot(s.p[0] - p[0], s.p[2] - p[2]);
      // One he looks at only when there is no other.
      const cost = d < FETCH.away && sees([s.p[0], s.p[1] + 1, s.p[2]]) ? d + 1000 : d;
      if (cost >= least) continue;
      least = cost;
      best = s;
    }
    return best ? { ...rack(best), at: "rack" } : null;
  }

  return {
    walked(p, yaw, afoot, off) {
      if (off && !hung) leg++;
      hung = off;
      if (!afoot) return;
      const q = trail[last];
      if (known > 0 && q.leg === leg && Math.hypot(q.p[0] - p[0], q.p[1] - p[1], q.p[2] - p[2]) < FETCH.every) return;
      last = (last + 1) % FETCH.steps;
      known = Math.min(FETCH.steps, known + 1);
      const s = trail[last];
      for (let i = 0; i < 3; i++) s.p[i] = p[i];
      s.yaw = yaw;
      s.leg = leg;
    },
    clear() {
      known = 0;
      turn = 0;
    },
    clears,
    look(p, view, waited, racks) {
      // Each whistle begins at the first place: where the last one ended, that was below him perhaps, and here there is room beside him.
      if (waited <= asked) turn = 0;
      asked = waited;
      if (waited > FETCH.patience) return nearest(p, racks);
      const k = turn++;
      if (k === 0) return inRack(p, racks);
      // The nearest of his last steps that will do, and after them whatever there is round him.
      for (let i = k - 1; i < known; i++) {
        const s = trail[(last - i + FETCH.steps) % FETCH.steps];
        if (!onHisWay(s, p, waited)) continue;
        turn = i + 2;
        return put(s.p, s.yaw, waited);
      }
      const way = Math.max(0, k - 1 - known);
      const n = FETCH.ways.length;
      turn = way + 1 < (waited > FETCH.enough ? 2 * n : n) ? way + known + 2 : 0;
      const an = view + Math.PI + FETCH.ways[way % n];
      return way < n ? outwards(p, an, waited) : below(p, an, waited);
    },
  };
}
