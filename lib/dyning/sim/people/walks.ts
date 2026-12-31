/**
 * Where people stroll. The districts give strings of points on the ground;
 * here they become one net, and everybody who is out walking gets a way of
 * his own through it: so far, and back again.
 */
import type { V3 } from "../../types";
import { roll } from "./chance";

/** A way: points by threes, and how far along each of them is, m. */
export type Way = { xyz: Float32Array; at: Float32Array; long: number };

type String1 = { p: readonly V3[]; at: number[]; long: number; /** How many like it: its length, and more where there is much to see. */ many: number; /** Where one can turn off: how far along, on to which one, and how far along that is. */ doors: { s: number; to: number; at: number }[] };

/** Two strings meet where they are this near, m. */
const MEET = 0.6;

export type Net = { strings: String1[]; long: number; many: number };

/** `crowd`: how much more people like to walk at a place than elsewhere, 1 as usual. */
export function netOf(walks: readonly (readonly V3[])[], crowd: (p: V3) => number = () => 1): Net {
  const strings: String1[] = [];
  for (const w of walks) {
    const p = w.filter((q) => q.every(Number.isFinite));
    if (p.length < 2) continue;
    const at = [0];
    for (let i = 1; i < p.length; i++) at.push(at[i - 1] + Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1], p[i][2] - p[i - 1][2]));
    const long = at[at.length - 1];
    if (long > 1) strings.push({ p, at, long, many: (long * p.reduce((n, q) => n + crowd(q), 0)) / p.length, doors: [] });
  }
  // Every point of one against every stretch of the others. A few hundred of each: once, at the start.
  const box = strings.map((s) => {
    const x = s.p.map((q) => q[0]);
    const z = s.p.map((q) => q[2]);
    return [Math.min(...x) - MEET, Math.min(...z) - MEET, Math.max(...x) + MEET, Math.max(...z) + MEET];
  });
  strings.forEach((a, i) => {
    a.p.forEach((q, n) => {
      strings.forEach((b, j) => {
        if (i === j || q[0] < box[j][0] || q[2] < box[j][1] || q[0] > box[j][2] || q[2] > box[j][3]) return;
        let best = MEET;
        let s = -1;
        for (let m = 1; m < b.p.length; m++) {
          const u = b.p[m - 1];
          const v = b.p[m];
          const dx = v[0] - u[0];
          const dz = v[2] - u[2];
          const k = Math.min(1, Math.max(0, ((q[0] - u[0]) * dx + (q[2] - u[2]) * dz) / (dx * dx + dz * dz || 1)));
          const d = Math.hypot(q[0] - u[0] - dx * k, q[2] - u[2] - dz * k);
          if (d < best && Math.abs(u[1] + (v[1] - u[1]) * k - q[1]) < 0.8) {
            best = d;
            s = b.at[m - 1] + (b.at[m] - b.at[m - 1]) * k;
          }
        }
        if (s < 0) return;
        a.doors.push({ s: a.at[n], to: j, at: s });
        b.doors.push({ s, to: i, at: a.at[n] });
      });
    });
  });
  for (const s of strings) s.doors.sort((a, b) => a.s - b.s);
  return { strings, long: strings.reduce((n, s) => n + s.long, 0), many: strings.reduce((n, s) => n + s.many, 0) };
}

/** Somebody's way: from a string he likes, on to others where they meet, until he has gone far enough. */
export function wayThrough(net: Net, seed: number, far: number): Way {
  const pts: number[] = [];
  const push = (q: readonly number[]): void => {
    const n = pts.length;
    if (n && Math.hypot(q[0] - pts[n - 3], q[2] - pts[n - 1]) < 0.15) return;
    pts.push(q[0], q[1], q[2]);
  };
  // Long strings are more often somebody's than short ones, and those in the thick of it more often than those in the woods.
  let left = roll(seed, 1) * net.many;
  let i = 0;
  while (i < net.strings.length - 1 && left > net.strings[i].many) left -= net.strings[i++].many;
  let s = net.strings[i];
  let at = roll(seed, 2) < 0.5 ? 0 : s.long;
  let dir = at === 0 ? 1 : -1;
  let gone = 0;
  const point = (w: String1, d: number): V3 => {
    let m = 1;
    while (m < w.p.length - 1 && w.at[m] < d) m++;
    const k = (d - w.at[m - 1]) / (w.at[m] - w.at[m - 1] || 1);
    return [0, 1, 2].map((c) => w.p[m - 1][c] + (w.p[m][c] - w.p[m - 1][c]) * k) as V3;
  };
  push(point(s, at));
  for (let hop = 0; hop < 40 && gone < far; hop++) {
    // The next door on the way that he feels like, or the end.
    const end = dir > 0 ? s.long : 0;
    let door: { s: number; to: number; at: number } | null = null;
    const doors = dir > 0 ? s.doors : [...s.doors].reverse();
    for (const d of doors) {
      if ((d.s - at) * dir < 1.5) continue;
      const last = Math.abs(d.s - end) < 1.2;
      if (last || roll(seed, 10 + hop, Math.round(d.s * 10)) < 0.35) {
        door = d;
        break;
      }
    }
    const to = door ? door.s : end;
    // The corners between here and there.
    for (let i = 0; i < s.p.length; i++) {
      const m = dir > 0 ? i : s.p.length - 1 - i;
      if (dir > 0 ? s.at[m] > at && s.at[m] < to : s.at[m] < at && s.at[m] > to) push(s.p[m]);
    }
    push(point(s, to));
    gone += Math.abs(to - at);
    if (!door) break;
    s = net.strings[door.to];
    at = door.at;
    push(point(s, at));
    dir = s.long - at < 2 ? -1 : at < 2 ? 1 : roll(seed, 60 + hop) < 0.5 ? 1 : -1;
  }
  const n = pts.length / 3;
  const along = new Float32Array(n);
  for (let k = 1; k < n; k++) along[k] = along[k - 1] + Math.hypot(pts[k * 3] - pts[k * 3 - 3], pts[k * 3 + 1] - pts[k * 3 - 2], pts[k * 3 + 2] - pts[k * 3 - 1]);
  return { xyz: Float32Array.from(pts), at: along, long: along[n - 1] || 0 };
}

/** Where one is, s metres along. */
export function on(w: Way, s: number, out: V3): V3 {
  const n = w.at.length;
  if (n < 2) {
    out[0] = w.xyz[0] || 0;
    out[1] = w.xyz[1] || 0;
    out[2] = w.xyz[2] || 0;
    return out;
  }
  const d = s < 0 ? 0 : s > w.long ? w.long : s;
  let lo = 1;
  let hi = n - 1;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (w.at[m] < d) lo = m + 1;
    else hi = m;
  }
  const k = (d - w.at[lo - 1]) / (w.at[lo] - w.at[lo - 1] || 1);
  const a = (lo - 1) * 3;
  for (let c = 0; c < 3; c++) out[c] = w.xyz[a + c] + (w.xyz[a + 3 + c] - w.xyz[a + c]) * k;
  return out;
}
