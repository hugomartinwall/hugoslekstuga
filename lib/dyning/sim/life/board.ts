/**
 * The board when he is not standing on it: under his arm, dug into the
 * sand, on its back on the stones, in a rack, or out on the water, where it
 * goes with the waves and, when nobody comes for it, slowly home to the
 * nearest beach. It has a motor, so it comes when he whistles: over the
 * water to whoever is in it, and on land it is beside him when he turns
 * round (fetch.ts). It cannot be lost.
 *
 * Its place is always that of the model's own origin, under the middle of
 * it, with the nose along `f` and the deck facing `n`, whether it lies or
 * stands: whoever draws it asks no questions.
 */
import { boardOf } from "../../content/boards";
import { LEGS } from "../../content/legs";
import type { Sea } from "../../sea/sea";
import type { BoardId, LooseBoard, RideEvent, V3 } from "../../types";
import type { Left } from "../people";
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
  /** Coming by itself, m/s, and where it then comes to lie: so far to his side, m, its middle level with him. So often it looks where he is, s. */
  motor: 7,
  beside: 1.1,
  looks: 0.35,
  /** Left alone, m/s. */
  drift: 0.55,
  /** Put down in the water it waits so long before it goes home, s. */
  patience: 45,
  /** This far inland water is looked for, m: where it is set afloat, and where he may have gone while it was coming. */
  inland: 60,
  /** Over the water it comes to whoever is no further than this from where it floats, m: he stands on the wet sand then, or not much higher. Further up it is beside him instead. */
  shore: 24,
  /** Set afloat for him it is no further off than this, m, and already out there it is no further than that: otherwise it sets out on one of these rings round him, where he does not see it do so. Nobody waits a minute for it. */
  out: 80,
  far: 150,
  rings: [45, 60, 30, 75, 20],
  /** First he has whistled, s: it is put down after the last note, and heard. */
  hears: 0.65,
  /** On a rock at sea there is no place for it: then it comes swimming after so long, s. And so long it waits to be looked away from. */
  swims: 1.8,
  shy: 3,
  /** It stands still on its way for so long, s: there is something in it. */
  stuck: 2.5,
  /** As near to him as this, m, and he could walk straight to it, it only answers: so long a hop, s, and so high, m. */
  by: 10,
  hop: 0.3,
  high: 0.16,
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

/** What it is to whoever is out walking (`round` in sim/people): a long thing where it lies, a short one where it stands on its tail, and nothing at all when he has it, or a rack, or the sea. */
export function wayside(b: LooseBoard, into: Partial<Left> = {}): Left {
  const { nose, tail, long, wide } = boardOf(b.id).size;
  const lies = Math.hypot(b.forward[0], b.forward[2]) > 0.5;
  // From the model's own origin to the middle of it, or down to where it stands.
  const to = lies ? (nose + tail) / 2 : tail;
  return Object.assign(into, {
    p: [b.pos[0] + b.forward[0] * to, b.pos[1] + b.forward[1] * to, b.pos[2] + b.forward[2] * to] as V3,
    yaw: Math.atan2(b.forward[0], b.forward[2]),
    runs: b.at !== "ground",
    half: (lies ? long : wide) / 2,
    thick: wide / 2,
  });
}

export type Plank = {
  id: BoardId;
  at: LooseBoard["at"];
  readonly p: V3;
  readonly f: V3;
  readonly n: V3;
  /** On its way to him, or looking for one. */
  readonly coming: boolean;
  /** Under his feet or his arm, or on something that carries him, at this place. */
  held(at: "feet" | "arm" | "rack", p: V3, f: V3, n: V3): void;
  /** On the water, at rest place (x, z), pointing along `yaw`, going so fast. */
  float(x: number, z: number, t: number, yaw: number, speed: number): void;
  /** Put down on something: standing or lying as told. */
  set(how: { p: V3; f: V3; n: V3 }, at: "ground" | "rack"): void;
  /** Looks for a way to put it down in front of him: `y` is what it is put on. Null when there is no place for it: he keeps it. */
  place(solid: Solid, p: V3, yaw: number, t: number): { p: V3; f: V3; n: V3; y: number; sand: boolean } | null;
  /** He whistled. `near`: he could walk straight to it, and sees it. */
  call(t: number, man: V3, him: Whistler, near: boolean): void;
  /** `him` only matters when he has whistled. Null: just now he has other things to do. */
  step(t: number, dt: number, man: V3, him: Whistler | null, out: RideEvent[]): void;
  /** Between the last two steps: 0..1. */
  look(k: number): LooseBoard;
  /** On the water: where that rests, and which way the nose looks. */
  rest(): { a: number; b: number; yaw: number };
};

/** What it knows of whoever whistles. */
export type Whistler = {
  /** In the water, over his knees at least. */
  readonly wet: boolean;
  /** Nothing but the sky over the water there, and room for it under that. */
  bare(x: number, z: number): boolean;
  /** Would he see it there? */
  sees(q: V3): boolean;
  /** One look for a place near him on land, so many seconds after the whistle. Null: not here, not yet. */
  find(waited: number): { p: V3; f: V3; n: V3; at: "ground" | "rack" } | null;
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
  /** And which side of him it is going to, m from him; and where he was when it last looked. */
  const by = { x: 0, z: 0 };
  const seen = { x: 0, z: 0 };
  let look = 0;
  let alone = 0;
  let way: Way | null = null;
  let coming = false;
  /** It has come, and keeps to the side of whoever is in the water with it, until he has taken it or gone. To him on the pier it is enough that it stays there. */
  let keeps = false;
  /** He has whistled, and it has no way yet: so long ago, and so long until it looks at the water again, s. */
  let come: { wait: number; next: number } | null = null;
  /** So long it has stood still on its way, and so long until it has hopped, s. */
  let still = 0;
  let hops = 0;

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

  /** Set afloat where he does not see it: in the water nearest to it, or, when that is far from him or before his eyes, somewhere out there, as near to that side of him as can be. */
  function launch(t: number, w: Way, man: V3, him: Whistler, any: boolean): boolean {
    const d = { x: 0, z: 0 };
    const from = (x: number, z: number): boolean => {
      if (!channels.open(x, z) || (!any && him.sees([x, 0.5, z])) || !channels.next(w, x, z, d)) return false;
      self.float(x, z, t, Math.atan2(d.x, d.z), 0);
      return true;
    };
    const s = channels.nearest(p[0], p[2], PLANK.inland);
    if (s && Math.hypot(s.x - man[0], s.z - man[2]) < PLANK.out && from(s.x, s.z)) return true;
    const side = Math.atan2(p[0] - man[0], p[2] - man[2]);
    for (const r of PLANK.rings) {
      for (let i = 0; i < 16; i++) {
        const an = side + ((i % 2 ? 1 : -1) * Math.ceil(i / 2) * Math.PI) / 8;
        if (from(man[0] + Math.sin(an) * r, man[2] + Math.cos(an) * r)) return true;
      }
    }
    return false;
  }
  /** Over the water, when he is in it or near its edge. */
  function over(t: number, man: V3, him: Whistler, wait: number): boolean {
    if (at !== "water" && !him.wet && wait < PLANK.swims) return false;
    by.x = by.z = 0;
    seen.x = man[0];
    seen.z = man[2];
    const here = goal(man, him, PLANK.shore);
    if (!here) return false;
    const w = channels.wayTo(here.x, here.z);
    const far = Math.hypot(here.x - p[0], here.z - p[2]);
    let goes = at === "water" && (far < 3 || channels.next(w, a, b, to));
    // It floats before his eyes: when it can get to him from there it does, and when it cannot it is not elsewhere at once, for he may look away.
    const shown = at === "water" && him.sees(p);
    if (goes ? far > PLANK.far && !shown : !shown || wait > PLANK.shy) goes = launch(t, w, man, him, wait > PLANK.shy) || goes;
    if (!goes) return false;
    way = w;
    coming = true;
    come = null;
    still = 0;
    look = 0;
    return true;
  }
  /** Where it goes. Past the shoulder of whoever swims, and not through him, on that side on which there is room for it. To whoever stands on something, beside that: under the boards of a pier he would not find it. */
  function goal(man: V3, him: Whistler, most: number): { x: number; z: number } | null {
    const dx = man[0] - seen.x;
    const dz = man[2] - seen.z;
    seen.x = man[0];
    seen.z = man[2];
    if (!him.wet) {
      by.x = by.z = 0;
      return channels.nearest(man[0], man[2], most, him.bare);
    }
    let x = man[0] - p[0];
    let z = man[2] - p[2];
    const gap = Math.hypot(x, z);
    // He swims: along with him, on the side on which it is, and never where his arms go. He lies still: once it is near him the side stays.
    const swims = Math.hypot(dx, dz) > PLANK.looks * 0.6;
    if (swims) {
      const side = dx * z > dz * x ? 1 : -1;
      x = dx * side;
      z = dz * side;
    }
    if (swims || gap > 4 || (by.x === 0 && by.z === 0)) {
      const s = PLANK.beside / Math.max(0.01, Math.hypot(x, z));
      for (const k of [s, -s, 0]) {
        by.x = z * k;
        by.z = -x * k;
        if (channels.open(man[0] + by.x, man[2] + by.z)) break;
      }
    }
    return channels.nearest(man[0] + by.x, man[2] + by.z, most);
  }
  /** As far as the water goes. Whoever has gone further up the beach meanwhile finds it beside him all the same. */
  function there(gap: number, out: RideEvent[]): void {
    coming = false;
    alone = 0;
    if (gap > PLANK.shore + 3) come = { wait: 0, next: 0 };
    else {
      keeps = true;
      out.push({ k: "board", did: "come" });
    }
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
      return coming || come !== null || hops > 0;
    },
    held(where, q, nose, up) {
      at = where;
      coming = keeps = false;
      come = null;
      // On something that carries it, it can answer all the same.
      if (where !== "rack") hops = 0;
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
      coming = keeps = false;
      come = null;
      settle(t);
      hold();
    },
    set(how, where) {
      put(how);
      at = where;
      coming = keeps = false;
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
            return { ...standing(self.id, x, y, z, an + Math.PI, PLANK.dug), y, sand: true };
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
            return { p: [cx, (ends[0] + ends[1]) / 2 + PLANK.fins, cz], f: nose, n: deck, y, sand: false };
          }
        }
      }
      void t;
      return null;
    },
    call(t, man, him, near) {
      alone = 0;
      keeps = false;
      if (near && at !== "water") {
        hops = PLANK.hears + PLANK.hop;
        return;
      }
      if (!over(t, man, him, 0)) come = { wait: 0, next: 0.5 };
    },
    step(t, dt, man, him, out) {
      if (hops > 0) {
        hops -= dt;
        if (hops <= 0) out.push({ k: "board", did: "here", pos: [p[0], p[1], p[2]] });
      }
      if (come && him) {
        const wait = (come.wait += dt);
        if ((come.next -= dt) <= 0) {
          come.next = 0.5;
          if (over(t, man, him, wait)) return;
        }
        const how = wait > PLANK.hears && (!him.wet || wait > PLANK.shy * 2) ? him.find(wait) : null;
        if (how) {
          come = null;
          // There is nothing but racks, and it is nearer to him than any of them: it stays, and says so.
          if (how.at === "rack" && Math.hypot(how.p[0] - man[0], how.p[2] - man[2]) > Math.max(PLANK.by, Math.hypot(p[0] - man[0], p[2] - man[2]))) {
            hops = PLANK.hop;
            return;
          }
          put(how);
          at = how.at;
          out.push({ k: "board", did: "come", pos: [p[0], p[1], p[2]] });
          return;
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
      if ((coming || keeps) && way) {
        const gap = Math.hypot(man[0] - p[0], man[2] - p[2]);
        // He has moved on: a new way there. Once it has come it goes after nobody but who is in the water with it.
        if (look <= 0) {
          look = PLANK.looks;
          const here = him && (coming || him.wet) ? goal(man, him, PLANK.inland) : null;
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
        // The motor is off in time: when it is there it lies still, and does not glide on out of his reach.
        want = Math.min(PLANK.motor, left * (keeps ? 2.6 : 1.3));
        const speed = Math.hypot(v.x, v.z);
        still = speed < 0.5 ? still + dt : 0;
        if (keeps) keeps = alone < PLANK.patience && !(him?.wet && gap > PLANK.shore);
        else if (speed < 0.25 && (left < 0.6 || (him?.wet && gap < PLANK.swimReach * 0.8))) {
          want = 0;
          there(gap, out);
        } else if (still > PLANK.stuck) {
          coming = false;
          come = { wait: 0, next: 0 };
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
        if (coming) there(Math.hypot(man[0] - p[0], man[2] - p[2]), out);
        else if (!keeps && alone > 3 && washUp()) return;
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
      const pos = m(was.p, p);
      const air = Math.min(1, hops / PLANK.hop);
      if (air > 0) pos[1] += PLANK.high * 4 * air * (1 - air);
      return { id: self.id, at, pos, forward: norm(m(was.f, f)), up: norm(m(was.n, n)) };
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
