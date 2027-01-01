/**
 * Where he is put down on land when he asks the map for it: before his own
 * shack, and before the door of the board shop. Nobody has written down
 * where that door is, so it is looked for: from among the boards out, every
 * way there is, to where there is sky over him. The widest opening is the
 * front of the shop. And where he is put down to run a route once more.
 */
import { LEGS } from "../../content/legs";
import type { Route, Spot } from "../../land/format";
import type { V3 } from "../../types";
import { createNear, makeUnder } from "../walk/near";
import { makeTouch, type Solid } from "./contract";

export type Stand = { p: V3; yaw: number };

const DOOR = {
  /** Ways out that are tried, and how long a step and the whole of one is, m. */
  ways: 48,
  step: 0.45,
  far: 16,
  /** Under this much air it is a room, m. */
  roof: 14,
  /** And so far out he stands, if it is level there. */
  out: 2.6,
  /** Room round him, m. */
  body: 0.32,
} as const;
const POST = {
  /** So far behind its post he is set down to run a route again, m: room to get going in, and the flag still in the picture. On wheels less will do. */
  back: 3,
  wheels: 2.2,
  /** Looked for in steps of this, m, none of them higher than that, and on nothing steeper, rise over run. */
  step: 0.2,
  high: 0.3,
  steep: 0.75,
  /** Off the straight line, radians. A metre more room is worth so much of that. */
  turns: [0, 0.3, -0.3, 0.6, -0.6, 0.9, -0.9, 1.2, -1.2, 1.5, -1.5],
  room: 0.45,
  /** Nearer than this he would stand on the very place the clock starts at, m. On a stair, where there is no way back at all, it is better to stand beside it. */
  off: 0.35,
  beside: 1,
  /** Where he is set down nothing is in him from here up, m, and there is ground so far round him: one walks past a step and along an edge, but one does not begin in the one or on the other. */
  sole: 0.1,
  edge: 0.25,
  /** He looks at a place so far on from the post, m. */
  on: 1.2,
} as const;
const UP: V3 = [0, 1, 0];

const middle = (spots: readonly Spot[]): V3 => {
  const m: V3 = [0, 0, 0];
  for (const s of spots) for (let i = 0; i < 3; i++) m[i] += s.p[i] / spots.length;
  return m;
};
/** The way most of them look. */
const looks = (spots: readonly Spot[]): number => Math.atan2(spots.reduce((n, s) => n + Math.sin(s.yaw), 0), spots.reduce((n, s) => n + Math.cos(s.yaw), 0));

function feeler(solid: Solid) {
  const hit = makeTouch();
  /** The floor at a place, near this height. Null: there is none, or no room for him on it. */
  const floor = (x: number, y: number, z: number): number | null => {
    if (!solid.floor(x, y + 0.6, z, 1.3, hit) || hit.n[1] < 0.75) return null;
    const at = hit.p[1];
    for (let i = 0; i < 4; i++) {
      const a = (i / 4) * Math.PI * 2 + 0.4;
      if (solid.ray([x, at + 0.9, z], [Math.sin(a), 0, Math.cos(a)], DOOR.body, hit)) return null;
    }
    return at;
  };
  const sky = (x: number, y: number, z: number): boolean => !solid.ray([x, y + 1.9, z], UP, DOOR.roof, hit);
  return { floor, sky };
}

/** From a place in a room, or in the open: before its door, looking in. */
export function doorOf(solid: Solid, wares: readonly Spot[]): Stand | null {
  if (wares.length === 0) return null;
  const { floor, sky } = feeler(solid);
  const m = middle(wares);
  // In the middle there may stand something: then beside it.
  let from: V3 | null = null;
  for (let i = 0; i < 40 && !from; i++) {
    const a = i * 2.4;
    const r = 0.45 * Math.sqrt(i);
    const y = floor(m[0] + Math.sin(a) * r, m[1], m[2] + Math.cos(a) * r);
    if (y !== null) from = [m[0] + Math.sin(a) * r, y, m[2] + Math.cos(a) * r];
  }
  if (!from) return null;
  const at: V3 = from;
  /** Out by this way: how far it is to the open, and where he stands then. */
  const out = (way: number, open: boolean): { d: number; p: V3 } | null => {
    const s = Math.sin(way);
    const c = Math.cos(way);
    let y = at[1];
    let outside = open ? 0 : Infinity;
    /** How high the ground is before the door. */
    let level = y;
    let last: V3 | null = null;
    for (let d = DOOR.step; d < Math.min(DOOR.far, outside + DOOR.out); d += DOOR.step) {
      const x = at[0] + s * d;
      const z = at[2] + c * d;
      const to = floor(x, y, z);
      // Out there it has to be level: nobody is put down on a stair.
      if (to === null || (outside < Infinity && Math.abs(to - level) > 0.15)) break;
      y = to;
      if (outside === Infinity && sky(x, y, z)) {
        outside = d;
        level = y;
      }
      if (outside < Infinity) last = [x, y, z];
    }
    return last ? { d: outside, p: last } : null;
  };
  const stand = (p: V3): Stand => ({ p, yaw: Math.atan2(at[0] - p[0], at[2] - p[2]) });
  // A stall in the open has no door: then it is where the boards look.
  if (sky(at[0], at[1], at[2])) {
    for (let i = 0; i < 12; i++) {
      const to = out(looks(wares) + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 0.35, true);
      if (to) return stand(to.p);
    }
    return null;
  }
  const ways = Array.from({ length: DOOR.ways }, (_, i) => out((i / DOOR.ways) * Math.PI * 2, false));
  const wall = ways.indexOf(null);
  if (wall < 0) return stand(ways[0]!.p);
  let best: Stand | null = null;
  let widest = 0;
  let wide = 0;
  let near: { d: number; p: V3 } | null = null;
  // Once round, beginning at a wall: an opening is as many ways beside each other as lead out.
  for (let i = 1; i <= DOOR.ways; i++) {
    const to = ways[(wall + i) % DOOR.ways];
    if (to) {
      wide += (to.d * Math.PI * 2) / DOOR.ways;
      if (!near || to.d < near.d) near = to;
      if (wide > widest) {
        widest = wide;
        best = stand(near.p);
      }
    } else {
      wide = 0;
      near = null;
    }
  }
  return best;
}

/** The spot from which the island wants a morning at home to be seen, when it has one: where he stands, and which way he looks. */
export const MORNING = "hemma-morgon";

/** At home: where the island says so itself; otherwise before a row of racks (or beside a hammock, when there are none), looking at them. */
export function yardOf(solid: Solid, racks: readonly Spot[], bed: Spot | null): Stand | null {
  const { floor } = feeler(solid);
  const own = solid.land.spots.find((s) => s.id === MORNING);
  const under = own ? (floor(own.p[0], own.p[1], own.p[2]) ?? floor(own.p[0], solid.ground(own.p[0], own.p[2]), own.p[2])) : null;
  if (own && under !== null) return { p: [own.p[0], under, own.p[2]], yaw: own.yaw };
  const row = racks.length > 0 ? racks : bed ? [bed] : [];
  if (row.length === 0) return null;
  const m = middle(row);
  const way = looks(row);
  for (const far of [2.6, 3.2, 2, 1.5]) {
    for (let i = 0; i < 9; i++) {
      const a = way + (i % 2 ? 1 : -1) * Math.ceil(i / 2) * 0.3;
      const x = m[0] + Math.sin(a) * far;
      const z = m[2] + Math.cos(a) * far;
      const y = floor(x, m[1], z);
      if (y !== null) return { p: [x, y, z], yaw: Math.atan2(m[0] - x, m[2] - z) };
    }
  }
  return null;
}

/** To run a route once more: some steps behind its post, the way it goes before him. On a roof or a ledge with less room, nearer, and on a stair beside it. */
export function postOf(solid: Solid, r: Route): Stand {
  const near = createNear(solid);
  const on = makeUnder();
  const [x, y, z, yaw] = r.start;
  const back = r.wheels ? POST.wheels : POST.back;
  const round = back + 1;
  near.look(x - round, y - 2.5, z - round, x + round, y + 4, z + round);
  /** Is this a place to stand, and not only one to get past? */
  const free = (a: number, h: number, b: number): boolean => {
    for (let i = 0; i < 4; i++) {
      const q = (i / 4) * Math.PI * 2;
      if (near.height(a + Math.sin(q) * POST.edge, h, b + Math.cos(q) * POST.edge, 0.05, POST.high, POST.high) === -Infinity) return false;
    }
    return near.fits(a, h, b, LEGS.tall, POST.sole);
  };
  let best: V3 = [x, y, z];
  let least = Infinity;
  for (const turn of POST.turns) {
    const s = Math.sin(yaw + turn);
    const c = Math.cos(yaw + turn);
    let h = y;
    // Backwards from the post, as far as he could walk there: that is the way he will come.
    for (let d = POST.step; d < back + 0.01; d += POST.step) {
      if (!near.under(x - s * d, h, z - c * d, 0.1, POST.high, POST.high, on) || on.steep > POST.steep || !near.fits(x - s * d, on.h, z - c * d, LEGS.tall)) break;
      h = on.h;
      const cost = Math.abs(turn) + (back - d) * POST.room + (d < POST.off ? POST.beside : 0);
      if (cost >= least - 1e-6 || !free(x - s * d, h, z - c * d)) continue;
      least = cost;
      best = [x - s * d, h, z - c * d];
    }
    if (least < 0.01) break;
  }
  return { p: best, yaw: Math.atan2(x + Math.sin(yaw) * POST.on - best[0], z + Math.cos(yaw) * POST.on - best[2]) };
}
