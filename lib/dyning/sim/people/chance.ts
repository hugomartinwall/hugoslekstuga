/** Chance without memory: the same numbers in, the same number out. */
import type { Hours } from "../../content/people";

/** 0..1 out of two or three whole numbers. */
export function roll(a: number, b: number, c = 0): number {
  let h = Math.imul(a | 0, 0x27d4eb2d) ^ Math.imul((b | 0) + 0x165667b1, 0x9e3779b1) ^ Math.imul((c | 0) + 0x3c6ef372, 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 15), 0x2c1b3c6d);
  h = Math.imul(h ^ (h >>> 12), 0x297a2d39);
  return ((h ^ (h >>> 15)) >>> 0) / 4294967296;
}

/** A name as a number. */
export function code(name: string): number {
  let h = 2166136261;
  for (let i = 0; i < name.length; i++) h = Math.imul(h ^ name.charCodeAt(i), 16777619);
  return h | 0;
}

/** What a table of hours says at this one: straight from point to point, and from the last back to the first. */
export function share(hours: Hours, day: number): number {
  const d = day - Math.floor(day);
  const n = hours.length;
  let b = 0;
  while (b < n && hours[b][0] <= d) b++;
  const from = hours[(b + n - 1) % n];
  const to = hours[b % n];
  const long = to[0] - from[0] + (to[0] <= from[0] ? 1 : 0);
  const gone = d - from[0] + (d < from[0] ? 1 : 0);
  return from[1] + (to[1] - from[1]) * (long > 0 ? gone / long : 1);
}

export const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);
/** The short way from one bearing to another. */
export const turnOf = (from: number, to: number): number => {
  const d = (to - from) % (Math.PI * 2);
  return d > Math.PI ? d - Math.PI * 2 : d < -Math.PI ? d + Math.PI * 2 : d;
};
