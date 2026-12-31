/**
 * Where somebody can be: the spots of the districts, looked at once.
 *
 * A spot says who would be there and which way he looks. What it does not
 * say is measured here, the first time anybody comes near: how high the
 * seat is over the floor, whether there is a wall to lean on or a rail,
 * what lies in front of his hands, and whether he would be in somebody's
 * way. Nobody stands where a route runs, in a wall, in a counter or in the
 * sea: such a place is moved a step aside, or it stays empty.
 */
import { LINEUP, NAMED, PEOPLE, SVEN, wayOf, type Doing, type Named, type Way as Life, type Wears } from "../../content/people";
import type { Land, Spot } from "../../land/format";
import { makeTouch, type Solid } from "../../land/solid";
import type { Sea } from "../../sea/sea";
import type { BoardId, V3 } from "../../types";
import { code, roll } from "./chance";
import { waitAt } from "./lineup";

export type Place = {
  /** Its number: what chance knows it by. */
  n: number;
  id: string;
  spot: Spot;
  /** The spots he answers for: there one can talk to him. */
  talks: string[];
  who: string | null;
  /** Which of the twelve: -1 for any the way of life allows. */
  look: number;
  wears: Wears | null;
  way: Life;
  does: Doing;
  /** His feet, or the middle of what he sits or lies on. */
  p: V3;
  yaw: number;
  /** How high he sits over the floor his feet are on, m; 0 when he stands. */
  seat: number;
  /** How far ahead of the seat his feet are down. */
  feet: number;
  /** What lies before him: how high over the same floor, and how far ahead it begins. 0 is nothing. */
  desk: number;
  deskAt: number;
  /** What his back lies against, radians: how far he leans back in his chair; or, lying, how high his bed holds his shoulders. 0: nothing. */
  back: number;
  /** Lying: how much the ground falls towards his feet, radians. */
  slope: number;
  /** He with whom he talks or sits: a number, or -1. */
  pair: number;
  /** Those who throw a ball to each other: the number of the first of them, or -1. */
  team: number;
  /** Only when there is a party. */
  party: boolean;
  /** The hour at which others take over differs from place to place. */
  off: number;
  /** Measured already; and somebody can be here. */
  known: boolean;
  ok: boolean;
  /** One sees the open sea from here. */
  sea: boolean;
  /** He sits on this board, and the sea carries him: `p` is where the water under him rests. */
  board: BoardId | null;
};

/** The lines the routes run along, as pieces: six numbers each, and which route it is. */
export type Lanes = { a: Float32Array; of: Int16Array; ids: string[]; n: number };

export function lanesOf(land: Land): Lanes {
  let n = 0;
  for (const r of land.routes) n += Math.max(0, r.line.length - 1);
  const a = new Float32Array(n * 6);
  const of = new Int16Array(n);
  let i = 0;
  land.routes.forEach((r, k) => {
    for (let m = 1; m < r.line.length; m++, i++) {
      a.set(r.line[m - 1].p, i * 6);
      a.set(r.line[m].p, i * 6 + 3);
      of[i] = k;
    }
  });
  return { a, of, ids: land.routes.map((r) => r.id), n };
}

/** How near a lane comes to somebody whose feet are at x, y, z, m, and in `out` where. Lanes over his head and far under him do not count. */
export function laneBy(l: Lanes, x: number, y: number, z: number, only: number, out: V3 | null): number {
  let best = 1e9;
  const { a } = l;
  for (let i = 0; i < l.n; i++) {
    if (only >= 0 && l.of[i] !== only) continue;
    const o = i * 6;
    const dx = a[o + 3] - a[o];
    const dz = a[o + 5] - a[o + 2];
    let k = ((x - a[o]) * dx + (z - a[o + 2]) * dz) / (dx * dx + dz * dz || 1);
    k = k < 0 ? 0 : k > 1 ? 1 : k;
    const ex = a[o] + dx * k;
    const ez = a[o + 2] + dz * k;
    const d = (x - ex) * (x - ex) + (z - ez) * (z - ez);
    if (d >= best) continue;
    const ly = a[o + 1] + (a[o + 4] - a[o + 1]) * k;
    if (ly > y + 2.1 || ly < y - 1.9) continue;
    best = d;
    if (out) {
      out[0] = ex;
      out[1] = ly;
      out[2] = ez;
    }
  }
  return Math.sqrt(best);
}

const flat = (a: V3, b: V3): number => Math.hypot(a[0] - b[0], a[2] - b[2]);

export function placesOf(land: Land, seed: number, sea: Sea | null = null): Place[] {
  const out: Place[] = [];
  const spots = land.spots.filter((s) => s.p.every(Number.isFinite));
  const used = new Set<Spot>();
  const make = (spot: Spot, way: Life, over: Partial<Place> = {}): Place => {
    const n = (code(spot.id) ^ Math.imul(Math.round(spot.p[0] * 10), 7919) ^ Math.round(spot.p[2] * 10) ^ seed) | 0;
    const place: Place = {
      n, id: spot.id, spot, talks: spot.k === "talk" || spot.k === "sell" ? [spot.id] : [], who: null, look: way.one ? way.looks[0] : -1, wears: null, way,
      does: way.does ?? (spot.k === "sit" || spot.k === "eat" ? "sit" : spot.k === "lie" ? "lie" : spot.k === "lean" ? "lean" : spot.k === "dance" ? "dance" : "stand"),
      p: [spot.p[0], spot.p[1], spot.p[2]], yaw: spot.yaw, seat: 0, feet: 0.42, desk: 0, deskAt: 0, back: 0, slope: 0, pair: -1, team: -1, party: false, off: roll(n, 77), known: false, ok: true, sea: false, board: null, ...over,
    };
    out.push(place);
    used.add(spot);
    return place;
  };

  // ---- those with a name first: their places are theirs, whoever else would fit there
  for (const who of NAMED) {
    const own = spots.filter((s) => who.at.test(s.id));
    const spot = own.find((s) => s.k !== "talk") ?? own[0] ?? spots.find((s) => s.k === "talk" && !!s.note?.startsWith(who.who));
    const way = spot && !used.has(spot) ? wayOf(spot.k, spot.id, spot.note) : null;
    if (!spot || !way) continue;
    const put = (n: Named, over: Partial<Place>): Place => make(spot, { ...way, busy: n.busy, hours: n.hours, looks: [n.look] }, { who: n.who, look: n.look, wears: n.wears, ...over });
    const place = put(who, { talks: [] });
    for (const s of spots) {
      if (s.k !== "talk" && s.k !== "sell") continue;
      if (who.talks.test(s.id) || (s.note?.startsWith(who.who) && flat(s.p, spot.p) < 6)) {
        place.talks.push(s.id);
        used.add(s);
      }
    }
    if (who.who === SVEN.who) {
      // The two of them on one bench: he on her left.
      const c = Math.cos(spot.yaw) * 0.34;
      const s = -Math.sin(spot.yaw) * 0.34;
      place.p = [spot.p[0] - c, spot.p[1], spot.p[2] - s];
      const sven = put(SVEN, { talks: [], n: place.n + 1, p: [spot.p[0] + c, spot.p[1], spot.p[2] + s], off: place.off });
      place.pair = out.indexOf(sven);
      sven.pair = out.indexOf(place);
    }
  }

  // ---- everybody else. Two spots at one place are one man, and who works beside a counter speaks for it.
  for (const s of spots) {
    if (used.has(s)) continue;
    const way = wayOf(s.k, s.id, s.note);
    if (!way) continue;
    const talks = s.k === "talk" || s.k === "sell";
    const same = out.find((o) => Math.abs(o.spot.p[1] - s.p[1]) < 0.8 && flat(o.spot.p, s.p) < 0.45);
    if (same) {
      if (talks) same.talks.push(s.id);
      used.add(s);
      continue;
    }
    if (talks) {
      const by = out.find((o) => o.spot.k === "work" && Math.abs(o.p[1] - s.p[1]) < 0.8 && flat(o.p, s.p) < 2.1) ?? null;
      const w = by ? null : spots.find((o) => o.k === "work" && !used.has(o) && Math.abs(o.p[1] - s.p[1]) < 0.8 && flat(o.p, s.p) < 2.1);
      const wWay = w ? wayOf(w.k, w.id, w.note) : null;
      const behind = by ?? (w && wWay ? make(w, wWay) : null);
      if (behind) {
        behind.talks.push(s.id);
        used.add(s);
        continue;
      }
    }
    make(s, way);
  }

  // ---- who belongs together: two who talk, two at a table, two on a bench. They come and go as one.
  const pairs = (a: Place, far: number, fits: (b: Place) => boolean): void => {
    if (a.pair >= 0) return;
    let best = far;
    let at = -1;
    out.forEach((b, j) => {
      if (b === a || b.pair >= 0 || b.who || Math.abs(b.p[1] - a.p[1]) > 0.7) return;
      const d = flat(a.p, b.p);
      if (d < best && fits(b)) {
        best = d;
        at = j;
      }
    });
    if (at < 0) return;
    a.pair = at;
    out[at].pair = out.indexOf(a);
    out[at].off = a.off;
  };
  for (const a of out) if (a.spot.k === "talk" && !a.who && a.way.busy !== "ball") pairs(a, 1.8, (b) => b.spot.k === "talk" || b.spot.k === "stand" || b.spot.k === "eat");
  for (const a of out) if ((a.spot.k === "eat" || a.spot.k === "sit") && !a.who) pairs(a, 1.9, (b) => b.spot.k === "eat" || b.spot.k === "sit" || b.spot.k === "talk");

  // ---- who plays ball with whom: all of them are there, or none
  out.forEach((a, i) => {
    if (a.way.busy !== "ball" || a.team >= 0) return;
    for (const b of out) {
      if (b.way.busy !== "ball" || b.team >= 0 || flat(a.p, b.p) > 9 || Math.abs(a.p[1] - b.p[1]) > 1) continue;
      b.team = i;
      b.pair = -1;
      b.off = a.off;
    }
  });

  // ---- and the party: round the fire on the beach
  const fire = out.filter((o) => /^elden/.test(o.id));
  if (fire.length >= 3) {
    const x = fire.reduce((v, o) => v + o.p[0], 0) / fire.length;
    const z = fire.reduce((v, o) => v + o.p[2], 0) / fire.length;
    for (let i = 0; i < PEOPLE.party; i++) {
      const a = i * 2.39996 + 0.7;
      const r = 3.1 + 0.95 * Math.sqrt(i);
      const p: V3 = [x + Math.sin(a) * r, fire[0].p[1], z + Math.cos(a) * r];
      if (fire.some((o) => flat(o.p, p) < 0.9)) continue;
      const way = wayOf("dance", "party", undefined);
      if (way) make({ id: `party-${i}`, k: "dance", p, yaw: a + Math.PI + (roll(seed, i, 5) - 0.5) * 1.6 }, way, { party: true, talks: [] });
    }
  }

  // ---- and out there, those who wait for a wave
  if (sea) {
    for (const s of LINEUP) {
      const at = waitAt(sea, s.at, s.along, s.out);
      if (!at) continue;
      const over: Partial<Place> = { who: s.who, look: s.who ? s.looks[0] : -1, does: "straddle", known: true, sea: true, board: s.board, talks: [] };
      make({ id: s.id, k: "sit", p: [at.a, 0, at.b], yaw: at.yaw }, { busy: null, hours: s.hours, looks: s.looks, calm: true }, over);
    }
  }
  return out;
}

const up: V3 = [0, 1, 0];

/** Looks at a place as it is built. `solid` may be missing: then the spot is believed as it stands. */
export function measure(q: Place, solid: Solid | null, ground: (x: number, z: number) => number, lanes: Lanes): void {
  if (q.known) return;
  q.known = true;
  const [sx, sy, sz] = q.p;
  // One sees the sea from where the ground falls away under it within a stone's throw or two.
  for (let i = 0; i < 24 && !q.sea; i++) {
    const a = (i % 8) * (Math.PI / 4);
    const r = 18 + 20 * (i >> 3);
    q.sea = ground(sx + Math.sin(a) * r, sz + Math.cos(a) * r) < -0.5;
  }
  const seated = q.does === "sit" || q.does === "edge" || q.does === "lie";
  if (!solid) {
    if (q.does === "sit") q.seat = 0.45;
    q.ok = laneBy(lanes, sx, seated ? sy - 0.4 : sy, sz, -1, null) >= PEOPLE.clear;
    return;
  }
  const t = makeTouch();
  const from: V3 = [0, 0, 0];
  const fx = Math.sin(q.yaw);
  const fz = Math.cos(q.yaw);
  /** The floor at a place, from y down; NaN when there is none. */
  const floor = (x: number, y: number, z: number, drop: number): number => (solid.floor(x, y, z, drop, t) ? t.p[1] : NaN);
  const free = (x: number, y: number, z: number, dir: V3, far: number): number => {
    from[0] = x;
    from[1] = y;
    from[2] = z;
    return solid.ray(from, dir, far, t) ? t.d : Infinity;
  };
  const ahead: V3 = [fx, 0, fz];
  const back: V3 = [-fx, 0, -fz];

  // ---- "lie" in a chair whose back is steeper than any bed's: then he sits in it, leaning back
  if (q.does === "lie") {
    const at = [0.22, 0.42].map((d) => floor(sx - fx * d, sy + 1, sz - fz * d, 1.7) - sy);
    if (at[0] > 0.12 && at[1] > at[0] + 0.12 && at[1] < 0.75) q.does = "sit";
  }

  // ---- a spot that says "stand" may lie on a stool, a wall, a sledge: then he sits on it
  if (!seated && q.does !== "lean" && q.spot.k !== "dance" && q.does !== "kneel") {
    let low = 0;
    let deep = 0;
    let least = 9;
    for (let i = 0; i < 8; i++) {
      const a = q.yaw + (i * Math.PI) / 4;
      const y = floor(sx + Math.sin(a) * 0.5, sy + 0.2, sz + Math.cos(a) * 0.5, 2.2);
      const d = sy - y;
      if (Number.isNaN(y) || d > 0.95) deep++;
      else if (d > 0.24) {
        low++;
        least = Math.min(least, d);
      }
    }
    const y = floor(sx, sy + 0.15, sz, 0.9);
    if (low + deep >= 5 && low >= 1 && !Number.isNaN(y)) {
      q.does = "sit";
      q.p[1] = Math.max(sy, y);
    } else if (!Number.isNaN(y) && sy - y > 0.24) q.does = "sit";
  }

  if (q.does === "sit" || q.does === "edge") {
    // On what is there: on a stair the tread may begin a hand further back than the spot says.
    let on1 = floor(q.p[0], q.p[1] + 0.14, q.p[2], 0.7);
    if (q.way.busy !== "swing" && !(q.p[1] - on1 < 0.07)) {
      for (const d of [0.1, 0.18, 0.26, 0.34]) {
        const y = floor(q.p[0] - fx * d, q.p[1] + 0.14, q.p[2] - fz * d, 0.3);
        if (Number.isNaN(y) || Math.abs(y - q.p[1]) > 0.1) continue;
        q.p[0] -= fx * d;
        q.p[2] -= fz * d;
        on1 = y;
        break;
      }
      // Or the tread is higher than the spot has it.
      if (Number.isNaN(on1)) on1 = floor(q.p[0], q.p[1] + 0.5, q.p[2], 0.4);
      if (Number.isNaN(on1)) {
        q.ok = false;
        return;
      }
      q.p[1] = on1;
    }
    // Where his feet come down: the first floor ahead that is well under the seat.
    let seat = NaN;
    let at = 0.42;
    for (const d of [0.4, 0.52, 0.66, 0.82, 1.0]) {
      const y = floor(q.p[0] + fx * d, q.p[1] - 0.06, q.p[2] + fz * d, 1.6);
      if (Number.isNaN(y)) {
        // Nothing there at all: over the edge.
        seat = 9;
        break;
      }
      const s = q.p[1] - y;
      if (s > 0.2 && (Number.isNaN(seat) || s > seat + 0.1)) {
        seat = s;
        at = d;
        if (d > 0.45) break;
      }
      if (s > 0.2 && d < 0.45) break;
    }
    if (Number.isNaN(seat)) {
      // Level all round: he sits on the floor itself.
      q.seat = 0.02;
      q.feet = 0.62;
    } else if (seat > 0.92) {
      q.does = "edge";
      q.seat = Math.min(seat, 1.4);
    } else {
      q.seat = seat;
      q.feet = Math.max(0.34, Math.min(0.62, 0.42 + Math.max(0, at - 0.52) + Math.max(0, 0.45 - seat) * 0.5));
    }
    const y0 = q.p[1] - Math.min(q.seat, 0.9);
    // A table: what is before him between his knees and his chest.
    if (q.does === "sit") {
      for (const d of [0.36, 0.48, 0.6]) {
        const y = floor(q.p[0] + fx * d, q.p[1] + 0.62, q.p[2] + fz * d, 0.62 - 0.12);
        if (Number.isNaN(y)) continue;
        q.desk = y - y0;
        q.deskAt = d;
        break;
      }
    }
    // The cloth of a deck chair, rising behind him: he lies back in it.
    if (q.does === "sit" && q.way.busy !== "swing") {
      const at = [0.22, 0.32, 0.42].map((d) => floor(q.p[0] - fx * d, q.p[1] + 0.95, q.p[2] - fz * d, 1.6) - q.p[1]);
      if (at[0] > 0.1 && at[1] > at[0] + 0.05 && at[2] > at[1] + 0.05 && at[2] < 0.7) {
        q.back = Math.PI / 2 - Math.atan2(at[2] - at[0], 0.2);
        q.feet = Math.max(q.feet, 0.62);
      }
    }
    q.ok = laneBy(lanes, q.p[0], y0, q.p[2], -1, null) >= PEOPLE.clear && q.p[1] > 0.2;
    // Room for a head and a back.
    if (free(q.p[0], q.p[1] + 0.12, q.p[2], up, 0.62) < 0.6) q.ok = false;
    return;
  }
  if (q.does === "lie") {
    const y = floor(q.p[0], q.p[1] + 0.35, q.p[2], 0.9);
    if (!Number.isNaN(y)) q.p[1] = y;
    /** How high it is at so many metres behind his middle, over where that is. */
    const at = (d: number): number => {
      const h = floor(q.p[0] - Math.sin(q.yaw) * d, q.p[1] + 1, q.p[2] - Math.cos(q.yaw) * d, 1.7);
      return Number.isNaN(h) ? -9 : h - q.p[1];
    };
    // His head and his calves have to lie on something too: if they do not, the bed stands the other way.
    const held = (): boolean => at(0.6) > -0.35 && at(-0.7) > -0.35;
    if (!held()) {
      q.yaw += Math.PI / 2;
      if (!held()) {
        q.ok = false;
        return;
      }
    }
    const a = at(0.4);
    const b = at(0.7);
    if (b > 0.24 && b < 0.75 && b - a > 0.12) q.back = Math.atan2(b - a, 0.3);
    else {
      const head = at(0.7);
      const legs = at(-0.8);
      if (Math.abs(head) < 0.5 && Math.abs(legs) < 0.5) q.slope = Math.atan2(head - legs, 1.5);
    }
    q.ok = laneBy(lanes, q.p[0], q.p[1], q.p[2], -1, null) >= PEOPLE.clear && q.p[1] > 0.12;
    return;
  }

  // ---- on his feet
  const level = floor(sx, sy + 0.12, sz, 0.6);
  const y0 = Number.isNaN(level) ? floor(sx, sy + 0.5, sz, 1.4) : level;
  if (Number.isNaN(y0) || y0 < 0.02) {
    q.ok = false;
    return;
  }
  q.p[1] = y0;
  const roomy = (x: number, y: number, z: number): boolean => free(x, y + 0.25, z, up, 1.55) > 1.53;
  const walled = (x: number, y: number, z: number): boolean => {
    let n = 0;
    for (let i = 0; i < 4; i++) {
      const a = q.yaw + (i * Math.PI) / 2;
      if (free(x, y + 1.05, z, [Math.sin(a), 0, Math.cos(a)], 0.24) < 0.2) n++;
    }
    return n >= 2;
  };
  if (q.does === "lean") {
    const high = free(sx, y0 + 1.25, sz, back, 0.75);
    if (high < 0.75) {
      // The back against it: the clip has the wall so far behind his feet.
      const move = high - BACK;
      q.p[0] -= fx * move;
      q.p[2] -= fz * move;
    } else {
      let rail = Infinity;
      for (const h of [1.0, 0.85, 0.7]) rail = Math.min(rail, free(sx, y0 + h, sz, ahead, 0.9));
      if (rail < 0.9) {
        const top = floor(sx + fx * (rail + 0.04), y0 + 1.35, sz + fz * (rail + 0.04), 0.8);
        q.does = "rail";
        q.desk = Number.isNaN(top) ? 1.0 : top - y0;
        const move = rail - RAIL;
        q.p[0] += fx * move;
        q.p[2] += fz * move;
        q.deskAt = RAIL;
        if (q.desk < 0.72 || q.desk > 1.3) q.does = "stand";
      } else q.does = "stand";
    }
  } else if (!roomy(sx, y0, sz) || walled(sx, y0, sz)) {
    // In the counter itself: a step back, until he has room.
    let ok = false;
    for (const [d, s] of STEPS) {
      const x = sx - fx * d + fz * s;
      const z = sz - fz * d - fx * s;
      const y = floor(x, y0 + 0.2, z, 0.4);
      if (Number.isNaN(y) || Math.abs(y - y0) > 0.16 || !roomy(x, y, z) || walled(x, y, z)) continue;
      q.p = [x, y, z];
      ok = true;
      break;
    }
    // Behind a counter the builder knows best: one sees no more of him than what is above it.
    if (!ok && q.spot.k !== "work" && q.spot.k !== "sell" && !q.who) {
      q.ok = false;
      return;
    }
  }
  // The board he waxes stands before him: near enough for his hands.
  if (q.way.busy === "wax") {
    const board = free(q.p[0], q.p[1] + 1.1, q.p[2], ahead, 1.4);
    if (board < 1.4) {
      q.p[0] += fx * (board - 0.5);
      q.p[2] += fz * (board - 0.5);
      q.deskAt = 0.5;
    }
  }
  // Out of the way of whoever runs here.
  if (laneBy(lanes, q.p[0], q.p[1], q.p[2], -1, null) < PEOPLE.clear + 0.05) {
    let ok = false;
    if (q.does !== "lean" && q.does !== "rail") {
      for (let r = 0.3; r <= 1.51 && !ok; r += 0.3) {
        for (let i = 0; i < 12 && !ok; i++) {
          const a = q.yaw + Math.PI + (i % 2 ? -1 : 1) * ((i + 1) >> 1) * (Math.PI / 6);
          const x = q.p[0] + Math.sin(a) * r;
          const z = q.p[2] + Math.cos(a) * r;
          if (laneBy(lanes, x, q.p[1], z, -1, null) < PEOPLE.clear + 0.05) continue;
          const y = floor(x, q.p[1] + 0.2, z, 0.4);
          if (Number.isNaN(y) || Math.abs(y - q.p[1]) > 0.16 || !roomy(x, y, z) || walled(x, y, z)) continue;
          if (free(q.p[0], q.p[1] + 1, q.p[2], [Math.sin(a), 0, Math.cos(a)], r + 0.2) < r + 0.2) continue;
          q.p = [x, y, z];
          ok = true;
        }
      }
    }
    if (!ok) {
      q.ok = false;
      return;
    }
  }
  if (q.p[1] < 0.02) q.ok = false;
  // What lies before his hands: a counter, a bench, a wash tub.
  if (q.does !== "rail" && q.way.busy !== "wax") {
    for (const d of [0.34, 0.46, 0.6]) {
      const y = floor(q.p[0] + fx * d, q.p[1] + 1.32, q.p[2] + fz * d, 0.86);
      if (Number.isNaN(y)) continue;
      q.desk = y - q.p[1];
      q.deskAt = d;
      break;
    }
    // Nobody kneels before a bed that is as high as a table.
    if (q.does === "kneel" && q.desk > 0.5) q.does = "stand";
  }
}

/** How far behind his heels the wall is when he leans on it, and how far before his toes the rail. */
const BACK = 0.3;
const RAIL = 0.42;
/** Back and to the side: where a man in a counter tries to stand instead. */
const STEPS: readonly (readonly [number, number])[] = [[0.3, 0], [0.45, 0], [0.6, 0], [0.8, 0], [0.45, 0.4], [0.45, -0.4], [1.0, 0], [0.7, 0.6], [0.7, -0.6], [1.2, 0], [0, 0.6], [0, -0.6], [-0.6, 0], [0, 1], [0, -1]];
