/**
 * The board when he is not standing on it: under his arm, dug into the
 * sand, on its back on the stones, in a rack, or out on the water, where it
 * goes with the waves and, when nobody comes for it, slowly home to the
 * nearest beach. It has a motor, so it comes when he whistles. It cannot be
 * lost.
 *
 * Its place is always that of the model's own origin, under the middle of
 * it, with the nose along `f` and the deck facing `n`, whether it lies or
 * stands: whoever draws it asks no questions.
 */
import { boardOf } from "../../content/boards";
import { LEGS } from "../../content/legs";
import type { Spot } from "../../land/format";
import type { Sea } from "../../sea/sea";
import type { BoardId, LooseBoard, RideEvent, V3 } from "../../types";
import { groundAt, makeGround, norm, sheetsAt, type Sheet } from "../surface";
import type { Channels, Way } from "./channels";
import { makeTouch, type Solid } from "./contract";

export const PLANK = {
  /** How far its fins go down under it, m. */
  fins: 0.115,
  /** Leaning back when it stands, and how deep it is dug in, m. */
  lean: (8 * Math.PI) / 180,
  dug: 0.17,
  /** How near it he has to be to take it, m: by his feet, and in the water. */
  reach: 1.5,
  swimReach: 2,
  /** Coming by itself, m/s. */
  motor: 7,
  /** Left alone, m/s. */
  drift: 0.55,
  /** Put down in the water it waits so long before it goes home, s. */
  patience: 45,
  /** He is further from any water than this: it is brought to a rack instead, m. */
  inland: 60,
} as const;

/** From the middle of a board to its tail, m. */
export const tailOf = (id: BoardId): number => Math.abs(boardOf(id).size.tail);

/** The board stands on its tail at (x, y, z), its deck facing `yaw`, leaning back. */
export function standing(id: BoardId, x: number, y: number, z: number, yaw: number, dug = 0, lean: number = PLANK.lean): { p: V3; f: V3; n: V3 } {
  const tail = tailOf(id);
  const c = Math.cos(lean);
  const s = Math.sin(lean);
  const dx = Math.sin(yaw);
  const dz = Math.cos(yaw);
  const f: V3 = [-dx * s, c, -dz * s];
  return { p: [x + f[0] * tail, y - dug + f[1] * tail, z + f[2] * tail], f, n: [dx * c, s, dz * c] };
}

export type Plank = {
  id: BoardId;
  at: LooseBoard["at"];
  readonly p: V3;
  readonly f: V3;
  readonly n: V3;
  /** On its way to him. */
  readonly coming: boolean;
  /** Under his feet or his arm, or on something that carries him, at this place. */
  held(at: "feet" | "arm" | "rack", p: V3, f: V3, n: V3): void;
  /** On the water, at rest place (x, z), pointing along `yaw`, going so fast. */
  float(x: number, z: number, t: number, yaw: number, speed: number): void;
  /** Put down on something: standing or lying as told. */
  set(how: { p: V3; f: V3; n: V3 }, at: "ground" | "rack"): void;
  /** Looks for a way to put it down in front of him. Null when there is no place for it: he keeps it. */
  place(solid: Solid, p: V3, yaw: number, t: number): { p: V3; f: V3; n: V3; sand: boolean } | null;
  /** He whistled. What it will do about it. */
  call(man: V3, racks: readonly Spot[]): "water" | "rack" | "here";
  step(t: number, dt: number, man: V3, sees: (p: V3) => boolean, out: RideEvent[]): void;
  /** Between the last two steps: 0..1. */
  look(k: number): LooseBoard;
  /** On the water: where that rests, and which way the nose looks. */
  rest(): { a: number; b: number; yaw: number };
};

const g = makeGround();
const sheets: Sheet[] = [];

export function createPlank(sea: Sea, channels: Channels, id: BoardId): Plank {
  let at: LooseBoard["at"] = "feet";
  const p: V3 = [0, 0, 0];
  const f: V3 = [0, 0, 1];
  const n: V3 = [0, 1, 0];
  const was = { p: [0, 0, 0] as V3, f: [0, 0, 1] as V3, n: [0, 1, 0] as V3 };
  // On the water: where that rests, how it goes over it, and which way its nose looks.
  let a = 0;
  let b = 0;
  const v = { x: 0, z: 0 };
  let yaw = 0;
  const to = { x: 0, z: 0 };
  let look = 0;
  let alone = 0;
  let way: Way | null = null;
  let coming = false;
  let come: { racks: readonly Spot[]; wait: number } | null = null;

  const hold = (): void => {
    for (let i = 0; i < 3; i++) {
      was.p[i] = p[i];
      was.f[i] = f[i];
      was.n[i] = n[i];
    }
  };
  const put = (q: { p: V3; f: V3; n: V3 }): void => {
    for (let i = 0; i < 3; i++) {
      p[i] = q.p[i];
      f[i] = q.f[i];
      n[i] = q.n[i];
    }
    hold();
  };
  const settle = (t: number): void => {
    groundAt(sea, a, b, t, g);
    for (let i = 0; i < 3; i++) {
      p[i] = g.p[i];
      n[i] = g.n[i];
    }
    // The inside of a falling lip is no way up for a thing that floats.
    if (n[1] < 0.2) {
      n[1] = 0.2;
      norm(n);
    }
    const d = Math.sin(yaw) * n[0] + Math.cos(yaw) * n[2];
    f[0] = Math.sin(yaw) - n[0] * d;
    f[1] = -n[1] * d;
    f[2] = Math.cos(yaw) - n[2] * d;
    norm(f);
  };

  /** Up on the beach by the last wave: above where the next will reach. */
  function washUp(): boolean {
    for (let r = 1; r < 26; r += 1.5) {
      for (let i = 0; i < 12; i++) {
        const an = (i / 12) * Math.PI * 2;
        const x = p[0] + Math.sin(an) * r;
        const z = p[2] + Math.cos(an) * r;
        const y = -sea.depth(x, z);
        if (y < 0.75 || y > 1.7) continue;
        const e = 0.8;
        const gx = (sea.depth(x - e, z) - sea.depth(x + e, z)) / (2 * e);
        const gz = (sea.depth(x, z - e) - sea.depth(x, z + e)) / (2 * e);
        const up: V3 = norm([-gx, 1, -gz]);
        const side = an + 1.2;
        const d = Math.sin(side) * up[0] + Math.cos(side) * up[2];
        put({ p: [x, y + 0.05, z], f: norm([Math.sin(side) - up[0] * d, -up[1] * d, Math.cos(side) - up[2] * d]), n: up });
        at = "ground";
        return true;
      }
    }
    return false;
  }

  function toRack(man: V3, sees: (p: V3) => boolean, out: RideEvent[], any: boolean): boolean {
    if (!come) return false;
    let best: Spot | null = null;
    let near = Infinity;
    for (const s of come.racks) {
      const d = Math.hypot(s.p[0] - man[0], s.p[2] - man[2]);
      if (d < near && (any || d > 45 || !sees([s.p[0], s.p[1] + 1, s.p[2]]))) {
        near = d;
        best = s;
      }
    }
    if (!best) return false;
    put(standing(self.id, best.p[0], best.p[1], best.p[2], best.yaw));
    at = "rack";
    come = null;
    coming = false;
    out.push({ k: "board", did: "come" });
    return true;
  }

  const self: Plank = {
    id,
    get at() {
      return at;
    },
    set at(v) {
      at = v;
    },
    p,
    f,
    n,
    get coming() {
      return coming || come !== null;
    },
    held(where, q, nose, up) {
      at = where;
      coming = false;
      come = null;
      hold();
      for (let i = 0; i < 3; i++) {
        p[i] = q[i];
        f[i] = nose[i];
        n[i] = up[i];
      }
    },
    float(x, z, t, facing, speed) {
      const s = sheetsAt(sea, x, z, t, sheets);
      const top = s[s.length - 1];
      a = top.a;
      b = top.b;
      yaw = facing;
      v.x = Math.sin(facing) * speed;
      v.z = Math.cos(facing) * speed;
      at = "water";
      alone = 0;
      way = null;
      coming = false;
      come = null;
      settle(t);
      hold();
    },
    set(how, where) {
      put(how);
      at = where;
      coming = false;
      come = null;
    },
    place(solid, q, facing, t) {
      const from: V3 = [q[0], q[1] + 0.9, q[2]];
      const wall = makeTouch();
      const floor = makeTouch();
      const end = makeTouch();
      for (const turn of [-0.35, 0.35, -1.1, 1.1, -2, 2, Math.PI]) {
        const an = facing + turn;
        const dir: V3 = [Math.sin(an), 0, Math.cos(an)];
        for (const far of [0.82, 1, 0.68]) {
          if (solid.ray(from, dir, far + 0.45, wall)) continue;
          const x = q[0] + dir[0] * far;
          const z = q[2] + dir[2] * far;
          // Something to put it on: not further down than he can reach, not higher than his hip.
          const ground = solid.ground(x, z);
          const has = solid.floor(x, q[1] + 1.1, z, 1.9, floor);
          const y = has ? Math.max(floor.p[1], ground > q[1] + 1.1 ? -99 : ground) : ground;
          if (y < q[1] - 0.8 || y > q[1] + 1) continue;
          const onLand = !has || floor.p[1] <= ground + 0.02;
          const up: V3 = onLand ? slopeAt(solid, x, z) : [...floor.n];
          if (up[1] < 0.8) continue;
          const fabric = onLand ? (floor.fabric ?? "sand") : floor.fabric;
          const sand = onLand && (fabric === "sand" || !has);
          // Not where the next wave takes it.
          if (sand && y < 0.55) continue;
          if (sand) {
            // It stands, its deck to him.
            const tall: V3 = [x, y + 0.4, z];
            if (solid.ray(tall, [0, 1, 0], 1.8, wall)) continue;
            return { ...standing(self.id, x, y, z, an + Math.PI, PLANK.dug), sand: true };
          }
          // It lies, across his way and not along it, where both its ends have something under them.
          for (const lie of [-Math.PI / 2, 0, -Math.PI / 4]) {
            const la = an + lie;
            const lx = Math.sin(la);
            const lz = Math.cos(la);
            // Nearer than one that stands: its rail just before his toes, or he could not lay it there with his hand on it.
            const cx = x - dir[0] * 0.1;
            const cz = z - dir[2] * 0.1;
            let good = true;
            const ends: number[] = [];
            for (const side of [-1, 1]) {
              if (solid.ray([cx, y + 0.3, cz], [lx * side, 0, lz * side], tailOf(self.id) + 0.1, wall)) good = false;
              const ex = cx + lx * side * 0.75;
              const ez = cz + lz * side * 0.75;
              const under = solid.ground(ex, ez);
              const ey = solid.floor(ex, y + 0.35, ez, 1, end) ? Math.max(end.p[1], under < y + 0.35 ? under : -99) : under;
              ends.push(ey);
              if (Math.abs(ey - y) > 0.3) good = false;
            }
            if (!good) continue;
            const rise = (ends[1] - ends[0]) / 1.5;
            const nose: V3 = norm([lx, rise, lz]);
            const d = nose[0] * up[0] + nose[1] * up[1] + nose[2] * up[2];
            const deck: V3 = norm([up[0] - nose[0] * d, up[1] - nose[1] * d, up[2] - nose[2] * d]);
            return { p: [cx, (ends[0] + ends[1]) / 2 + PLANK.fins, cz], f: nose, n: deck, sand: false };
          }
        }
      }
      void t;
      return null;
    },
    call(man, racks) {
      alone = 0;
      if (at === "water") {
        const here = channels.nearest(man[0], man[2], PLANK.inland);
        if (here) {
          const w = channels.wayTo(here.x, here.z);
          const d = { x: 0, z: 0 };
          if (Math.hypot(here.x - p[0], here.z - p[2]) < 3 || channels.next(w, a, b, d)) {
            way = w;
            coming = true;
            come = null;
            return "water";
          }
        }
      }
      if (racks.length === 0) return "here";
      come = { racks, wait: 0 };
      return "rack";
    },
    step(t, dt, man, sees, out) {
      if (come) {
        // It is brought while nobody looks. If he stares at the rack, somebody walks up with it in the end.
        come.wait += dt;
        look -= dt;
        if (look <= 0 || come.wait > 5) {
          look = 0.3;
          if (toRack(man, sees, out, come.wait > 5)) return;
        }
      }
      if (at !== "water") {
        hold();
        return;
      }
      hold();
      alone += dt;
      look -= dt;
      let want = 0;
      if (coming && way) {
        const gap = Math.hypot(man[0] - p[0], man[2] - p[2]);
        // He has moved on: a new way there.
        if (look <= 0) {
          look = 0.35;
          const here = channels.nearest(man[0], man[2], PLANK.inland);
          if (here && Math.hypot(here.x - way.x, here.z - way.z) > 8) way = channels.wayTo(here.x, here.z);
          if (here) {
            way.x = here.x;
            way.z = here.z;
          }
          if (!channels.next(way, a, b, to)) {
            to.x = 0;
            to.z = 0;
          }
        }
        const left = Math.hypot(way.x - p[0], way.z - p[2]);
        want = Math.min(PLANK.motor, 0.6 + Math.min(gap - 0.8, left + 0.2) * 1.3);
        if (gap < PLANK.swimReach * 0.8 || left < 1.2) {
          coming = false;
          alone = 0;
          want = 0;
          out.push({ k: "board", did: "come" });
        }
        v.x += (to.x * want - v.x) * (1 - Math.exp(-2.6 * dt));
        v.z += (to.z * want - v.z) * (1 - Math.exp(-2.6 * dt));
      } else {
        if (alone > PLANK.patience) {
          if (look <= 0) {
            look = 1.5;
            if (!channels.next(channels.home(), a, b, to)) {
              to.x = 0;
              to.z = 0;
              if (washUp()) return;
            }
          }
          want = PLANK.drift;
        }
        const k = 1 - Math.exp(-0.9 * dt);
        v.x += (to.x * want - v.x) * k;
        v.z += (to.z * want - v.z) * k;
      }
      const w = g.w;
      // White water carries it in, as it carries him.
      const churn = Math.max(0, 1 - Math.abs(w.sigma) / 2.5) * Math.max(0, Math.min(1, w.B + 0.2));
      const na = a + (v.x + w.nx * w.c * 0.5 * churn) * dt;
      const nb = b + (v.z + w.nz * w.c * 0.5 * churn) * dt;
      if (sea.depth(na, nb) > 0.28) {
        a = na;
        b = nb;
      } else {
        // It has touched the bottom. Coming, it waits there for him; alone, the next waves lift it up the beach.
        v.x *= 0.5;
        v.z *= 0.5;
        if (coming) {
          coming = false;
          alone = 0;
          out.push({ k: "board", did: "come" });
        } else if (alone > 3 && washUp()) return;
      }
      const speed = Math.hypot(v.x, v.z);
      if (speed > 0.4) {
        const off = Math.atan2(Math.sin(Math.atan2(v.x, v.z) - yaw), Math.cos(Math.atan2(v.x, v.z) - yaw));
        yaw += off * (1 - Math.exp(-2.2 * dt));
      }
      settle(t);
    },
    rest: () => ({ a, b, yaw }),
    look(k) {
      const m = (x: V3, y: V3): V3 => [x[0] + (y[0] - x[0]) * k, x[1] + (y[1] - x[1]) * k, x[2] + (y[2] - x[2]) * k];
      return { id: self.id, at, pos: m(was.p, p), forward: norm(m(was.f, f)), up: norm(m(was.n, n)) };
    },
  };
  return self;
}

function slopeAt(solid: Solid, x: number, z: number): V3 {
  const e = 0.4;
  return norm([(solid.ground(x - e, z) - solid.ground(x + e, z)) / (2 * e), 1, (solid.ground(x, z - e) - solid.ground(x, z + e)) / (2 * e)]);
}

/** Where the water reaches to on him when he only just floats, and so how high his feet are then, m over the sea bed's own height or under the surface. */
export const FLOATS_AT = LEGS.swimFrom + 0.05;
