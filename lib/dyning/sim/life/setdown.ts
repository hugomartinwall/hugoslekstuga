/**
 * Where he can put his board down, and how it is there then: leaning on the
 * wall he has before him, on its tail in the sand, or flat on what there is,
 * over a step as well. It is as long and as broad as it is: nothing comes up
 * through it, and no end of it is inside of something.
 */
import { boardOf } from "../../content/boards";
import type { BoardId, V3 } from "../../types";
import { norm } from "../surface";
import { PLANK, standing } from "./board";
import { makeTouch, type Solid, type Touch } from "./contract";

export type Down = {
  p: V3;
  f: V3;
  n: V3;
  /** The height of what it is put on. */
  y: number;
  /** It stands on its tail, and does not lie. */
  stands: boolean;
  /** There is no air under it to speak of: it does not hang over a step. */
  even: boolean;
};

const DOWN = {
  /** Which way from where he looks, and how far from him, m: nearer and further only when there is no room for it there. */
  turns: [-0.35, 0.35, -1.1, 1.1, -2, 2, Math.PI],
  fars: [0.82, 1, 0.68],
  /** One that lies is nearer by so much: its rail just before his toes, or he could not lay it there with his hand on it. */
  nearer: 0.1,
  /** It lies across his way and not along it, if it can. */
  lies: [-Math.PI / 2, 0, -Math.PI / 4, Math.PI / 4],
  /** Not further down than he can reach, and not higher than his hip. Nor where the next wave takes it: in the sand, and on everything else. */
  low: 0.8,
  high: 1,
  dry: 0.55,
  wet: 0.35,
  /** No steeper than this, as the height of what it lies on for every metre along it. */
  steep: 0.4,
  /** How far up and down from there what is under its ends may be: a step or two. */
  over: 0.35,
  under: 0.65,
  /** More air than this under any part of it, m, and it does not lie even. */
  air: 0.18,
  /** The rails, as parts of its width; and where it is looked along it between them, the far ones first: a post is not as broad as his hand. The heights over what it lies on at which something would be in it or right over it; and so far apart it is looked across it, from its middle and out to past both rails, m. */
  rail: 0.44,
  along: [0, -1, 1, -0.5, 0.5, -0.17, 0.17, -0.34, 0.34, -0.67, 0.67, -0.84, 0.84],
  in: [0.05, 0.16],
  across: 0.16,
  wall: {
    /** So near a wall he leans it there, m, on the floor he stands on himself and no bench before it; it leans like this. */
    near: 1.45,
    floor: 0.25,
    lean: (12 * Math.PI) / 180,
    /** Straight before him or a little to the side: not in his own feet, and not further than his arm. */
    sides: [0, 0.5, -0.5, 0.85, -0.85],
    clear: 0.5,
    reach: 1.25,
    /** The wall is a wall from there down to the floor: looked at so often on the way, m; no further back than this anywhere, and no further out. */
    often: 0.13,
    back: 0.05,
    out: 0.02,
  },
} as const;

/** What is under it is asked so often from its middle to either end, and as far out as this, as a part of half its length. Two places next to each other that are this much higher or lower, m, have an edge between them, which is looked for so many times more. */
const LOOKS = { half: 8, to: 0.97, edge: 0.03, closer: 3 } as const;
/** There is nothing there. */
const NONE = -1e3;

const hit: Touch = makeTouch();
const floor: Touch = makeTouch();
const from: V3 = [0, 0, 0];
const side: V3 = [0, 0, 0];
const pane = (t: Touch): boolean => t.fabric === "glass";
/** So many places along it, each so far from its middle, and what is under it there: how high. */
const line = { n: 0, mid: 0, s: new Float64Array(64), h: new Float64Array(64) };

/** Somebody is there. */
type Taken = (q: V3) => boolean;
const nobody: Taken = () => false;

/** Where whoever stands at q and looks along `facing` can put it: null when there is no room for it, and he keeps it. Not in anybody, if it can be helped. */
export function setdown(solid: Solid, id: BoardId, q: V3, facing: number, taken: Taken = nobody): Down | null {
  let met = false;
  const how = place(solid, id, q, facing, (at) => taken(at) && (met = true));
  return how || !met ? how : place(solid, id, q, facing, nobody);
}

function place(solid: Solid, id: BoardId, q: V3, facing: number, taken: Taken): Down | null {
  const { tail, nose } = boardOf(id).size;
  /** Some of it is where somebody is: its middle, its nose or its tail. */
  const meets = ({ p, f }: { p: V3; f: V3 }): boolean => [0, nose, tail].some((k) => taken([p[0] + f[0] * k, p[1] + f[1] * k, p[2] + f[2] * k]));
  const wall = against(solid, id, q, facing);
  if (wall && !meets(wall)) return wall;
  for (const turn of DOWN.turns) {
    const an = facing + turn;
    const dir: V3 = [Math.sin(an), 0, Math.cos(an)];
    for (const far of DOWN.fars) {
      if (solid.ray([q[0], q[1] + 0.9, q[2]], dir, far + 0.45, hit)) continue;
      const x = q[0] + dir[0] * far;
      const z = q[2] + dir[2] * far;
      if (!solid.floor(x, q[1] + 1.1, z, 1.9, floor)) continue;
      const y = floor.p[1];
      if (y < q[1] - DOWN.low || y > q[1] + DOWN.high || y < DOWN.wet || floor.n[1] < 0.8) continue;
      const land = y <= solid.ground(x, z) + 0.02;
      const up: V3 = land ? slopeAt(solid, x, z) : [...floor.n];
      if (up[1] < 0.8) continue;
      if (land && floor.fabric === "sand") {
        if (y < DOWN.dry) continue;
        // It stands, its deck to him.
        const how = standing(id, x, y, z, an + Math.PI, PLANK.dug);
        if (!meets(how) && free(solid, id, how, 0.6, 1, 0.03)) return { ...how, y, stands: true, even: true };
        continue;
      }
      for (const lie of DOWN.lies) {
        const how = flat(solid, id, x - dir[0] * DOWN.nearer, y, z - dir[2] * DOWN.nearer, an + lie, up);
        if (how && !meets(how)) return { ...how, y, stands: false };
      }
    }
  }
  return null;
}

/** Nothing is in the way of it from rail to rail, so high over its underside, m: from so far along it, m from its tail, to that part of its length. */
function free(solid: Solid, id: BoardId, { p, f, n }: { p: V3; f: V3; n: V3 }, begins: number, to: number, lift: number): boolean {
  const { tail, nose, wide } = boardOf(id).size;
  const long = (nose - tail) * to - begins;
  const rail = DOWN.rail * wide;
  const past = wide / 2 + 0.01;
  // Across it.
  side[0] = f[1] * n[2] - f[2] * n[1];
  side[1] = f[2] * n[0] - f[0] * n[2];
  side[2] = f[0] * n[1] - f[1] * n[0];
  const start = (l: number, r: number): V3 => {
    for (let i = 0; i < 3; i++) from[i] = p[i] + f[i] * (tail + begins + l) + side[i] * r + n[i] * lift;
    return from;
  };
  // A look that begins in the hill meets nothing of it. (Where its middle is under the ground as well there is a room, and no hill.)
  const open = solid.ground(p[0], p[2]) <= p[1];
  for (const r of DOWN.along) {
    start(0, rail * r);
    if ((open && solid.ground(from[0], from[2]) > from[1]) || solid.ray(from, f, long, hit)) return false;
  }
  // Along it nobody sees a step that one of its rails is in from one end to the other.
  for (let l = 0; l <= long; l += DOWN.across) {
    start(l, 0);
    for (const turn of [0, 1]) {
      if (solid.ray(from, side, past, hit)) return false;
      if (!turn) for (let i = 0; i < 3; i++) side[i] = -side[i];
    }
  }
  return true;
}

/** On the wall before him, its tail on the floor and its deck to him. */
function against(solid: Solid, id: BoardId, q: V3, facing: number): Down | null {
  const { wall } = DOWN;
  const dir: V3 = [Math.sin(facing), 0, Math.cos(facing)];
  if (!solid.ray([q[0], q[1] + 0.9, q[2]], dir, wall.near, hit)) return null;
  const level = Math.hypot(hit.n[0], hit.n[2]);
  if (Math.abs(hit.n[1]) > 0.1 || level < 0.5 || pane(hit)) return null;
  // Out of the wall, and along it.
  const ox = hit.n[0] / level;
  const oz = hit.n[2] / level;
  if (ox * dir[0] + oz * dir[2] > -0.75) return null;
  const at: V3 = [hit.p[0], hit.p[1], hit.p[2]];
  const { tail, nose, wide, leans } = boardOf(id).size;
  // Where it touches the wall; and the wall may end there, but nothing sticks out of it up to its nose.
  const top = (nose * 0.85 - tail) * Math.cos(wall.lean);
  const tip = (nose - tail) * Math.cos(wall.lean);
  next: for (const side of wall.sides) {
    const x = at[0] + ox * leans[0] - oz * side;
    const z = at[2] + oz * leans[0] + ox * side;
    const gap = Math.hypot(x - q[0], z - q[2]);
    if (gap < wall.clear || gap > wall.reach) continue;
    // In a corner the next wall may be between him and there.
    const sx = x + ox * 0.15 - q[0];
    const sz = z + oz * 0.15 - q[2];
    const sees = Math.hypot(sx, sz);
    if (solid.ray([q[0], q[1] + 0.9, q[2]], [sx / sees, 0, sz / sees], sees, hit)) continue;
    if (!solid.floor(x, q[1] + 0.6, z, 1.1, floor) || Math.abs(floor.p[1] - q[1]) > wall.floor || floor.n[1] < 0.95 || floor.p[1] < (floor.fabric === "sand" ? DOWN.dry : DOWN.wet)) continue;
    const y = floor.p[1];
    for (let h = tip; h > wall.often / 2; h -= wall.often) for (const r of [-DOWN.rail, DOWN.rail]) {
      from[0] = x + ox * 0.5 - oz * r * wide;
      from[1] = y + h;
      from[2] = z + oz * 0.5 + ox * r * wide;
      const met = solid.ray(from, [-ox, 0, -oz], 0.5 + leans[0] + wall.back, hit);
      if (met ? hit.d < 0.5 + leans[0] - wall.out || pane(hit) : h <= top) continue next;
    }
    const how = standing(id, x, y + leans[1], z, Math.atan2(ox, oz), 0, wall.lean);
    // Before its deck, as far as its nose does not touch the wall; and further out all the way up: there may be a roof, or an awning.
    if (free(solid, id, how, 0.1, 0.85, 0.14) && free(solid, id, how, 0.1, 1, 0.25)) return { ...how, y, stands: true, even: true };
  }
  return null;
}

/** Flat on what there is, its middle at x, z and its nose along `an`. */
function flat(solid: Solid, id: BoardId, x: number, y: number, z: number, an: number, up: V3): Omit<Down, "y" | "stands"> | null {
  const { tail, nose, lies } = boardOf(id).size;
  const lx = Math.sin(an);
  const lz = Math.cos(an);
  lookAlong(solid, x, y, z, lx, lz, ((nose - tail) / 2) * LOOKS.to);
  const { n, mid: m, s, h } = line;
  // It comes to rest on the two things that have its middle between them and bear it highest there: whatever lies between them is lower.
  let mid = NONE;
  let rise = 0;
  for (let i = 0; i < m; i++) for (let j = m + 1; j < n; j++) {
    const k = (h[j] - h[i]) / (s[j] - s[i]);
    const here = h[i] - k * s[i];
    if (here > mid) {
      mid = here;
      rise = k;
    }
  }
  if (h[m] > mid) {
    // An edge right under its middle: it tips over it, to the side where there is less to fall.
    let fore = -Infinity;
    let back = Infinity;
    for (let i = 0; i < m; i++) back = Math.min(back, (h[m] - h[i]) / -s[i]);
    for (let j = m + 1; j < n; j++) fore = Math.max(fore, (h[j] - h[m]) / s[j]);
    mid = h[m];
    rise = Math.abs(fore) < Math.abs(back) ? fore : back;
  }
  if (Math.abs(rise) > DOWN.steep || mid < y - DOWN.under) return null;
  // That is the line it lies on, and nothing may come up through that: a kerb beside it, a leg of something, a wall.
  const along = norm([lx, rise, lz]);
  const c = (nose + tail) / 2;
  const on = { p: [x - lx * c, mid - rise * c, z - lz * c] as V3, f: along, n: flatten(up, along) };
  for (const lift of DOWN.in) if (!free(solid, id, on, 0, 1, lift)) return null;
  let even = true;
  for (let i = 0; i < n; i++) if (mid + rise * s[i] - h[i] > DOWN.air) even = false;
  // On a floor it lies on its fins and its belly, its nose down.
  const f = norm([lx, rise - lies[1], lz]);
  return { p: [on.p[0], on.p[1] + lies[0], on.p[2]], f, n: flatten(up, f), even };
}

/** What is under it from end to end, its middle at x, z: and where there is a step, right up to the edge of that. */
function lookAlong(solid: Solid, x: number, y: number, z: number, lx: number, lz: number, half: number): void {
  const high = (s: number): number => (solid.floor(x + lx * s, y + DOWN.over, z + lz * s, DOWN.over + DOWN.under, floor) ? floor.p[1] : NONE);
  const add = (s: number, h: number): void => {
    line.s[line.n] = s;
    line.h[line.n++] = h;
  };
  line.n = 0;
  for (let i = -LOOKS.half; i <= LOOKS.half; i++) {
    const s = (i / LOOKS.half) * half;
    const h = high(s);
    if (line.n && Math.abs(h - line.h[line.n - 1]) > LOOKS.edge) {
      let a = line.s[line.n - 1];
      let b = s;
      const ha = line.h[line.n - 1];
      for (let k = 0; k < LOOKS.closer; k++) {
        const c = (a + b) / 2;
        const hc = high(c);
        if (Math.abs(hc - ha) < Math.abs(hc - h)) a = c;
        else b = c;
      }
      add(ha > h ? a : b, Math.max(ha, h));
    }
    if (!i) line.mid = line.n;
    add(s, h);
  }
}

/** `up`, but square to the way it points. */
function flatten(up: V3, f: V3): V3 {
  const d = f[0] * up[0] + f[1] * up[1] + f[2] * up[2];
  return norm([up[0] - f[0] * d, up[1] - f[1] * d, up[2] - f[2] * d]);
}

function slopeAt(solid: Solid, x: number, z: number): V3 {
  const e = 0.4;
  return norm([(solid.ground(x - e, z) - solid.ground(x + e, z)) / (2 * e), 1, (solid.ground(x, z - e) - solid.ground(x, z + e)) / (2 * e)]);
}
