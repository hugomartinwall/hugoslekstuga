/**
 * The way somebody went, ten times a second, small enough to keep: a minute
 * of running is about three thousand letters. The best run of each route is
 * kept like this, and runs beside the next one.
 */
import { strideAt } from "../../content/legs";
import type { Move, V3, WalkPose } from "../../types";
import { makeWalkPose } from "../afoot";

/** Seconds between two points. */
export const TICK = 0.1;
/** So many of them at most: ten minutes. */
export const MOST = 6000;
/** The order is the file's: only ever add to its end. */
const MOVES: readonly Move[] = ["ground", "air", "land", "roll", "slide", "wallrun", "wallup", "hang", "mantle", "vault", "climb", "balance", "zip", "swing", "swim", "under", "tumble", "mount", "rest"];
const DIGITS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_";

export type Point = { p: V3; yaw: number; move: Move; speed: number };
export type Track = Point[];

/** Small numbers in one letter, bigger ones in more: five bits each, and one that says whether there is more. */
function write(v: number, out: string[]): void {
  let u = v < 0 ? -2 * v - 1 : 2 * v;
  do {
    const low = u & 31;
    u = Math.floor(u / 32);
    out.push(DIGITS[low | (u > 0 ? 32 : 0)]);
  } while (u > 0);
}

export function packTrack(track: Track): string {
  const out: string[] = ["1"];
  const last = [0, 0, 0];
  const pace = [0, 0, 0];
  let yaw = 0;
  let move = 0;
  for (const q of track) {
    for (let i = 0; i < 3; i++) {
      const c = Math.round(q.p[i] * 20);
      const step = c - last[i];
      // He goes on as he went: only the change is told.
      write(step - pace[i], out);
      last[i] = c;
      pace[i] = step;
    }
    const y = Math.round((q.yaw / (Math.PI * 2)) * 64);
    let turn = (((y - yaw) % 64) + 64) % 64;
    if (turn > 32) turn -= 64;
    write(turn, out);
    yaw = y;
    const m = Math.max(0, MOVES.indexOf(q.move));
    write(m - move, out);
    move = m;
  }
  return out.join("");
}

/** What packTrack wrote, or null when it is anything else. */
export function unpackTrack(text: string | null): Track | null {
  if (!text || text[0] !== "1") return null;
  let at = 1;
  let broken = false;
  const read = (): number => {
    let u = 0;
    let k = 1;
    for (;;) {
      const d = DIGITS.indexOf(text[at++] ?? "");
      if (d < 0 || k > 1e9) {
        broken = true;
        return 0;
      }
      u += (d & 31) * k;
      k *= 32;
      if (d < 32) break;
    }
    return u % 2 ? -(u + 1) / 2 : u / 2;
  };
  const out: Track = [];
  const last = [0, 0, 0];
  const pace = [0, 0, 0];
  let yaw = 0;
  let move = 0;
  while (at < text.length && !broken && out.length < MOST) {
    for (let i = 0; i < 3; i++) {
      pace[i] += read();
      last[i] += pace[i];
    }
    yaw += read();
    move += read();
    if (broken || !MOVES[move]) return null;
    const p: V3 = [last[0] / 20, last[1] / 20, last[2] / 20];
    const before = out[out.length - 1];
    out.push({ p, yaw: (yaw / 64) * Math.PI * 2, move: MOVES[move], speed: before ? Math.hypot(p[0] - before.p[0], p[2] - before.p[2]) / TICK : 0 });
  }
  return broken || out.length < 2 ? null : out;
}

/** Him as he was then: his feet, which way he faces, and what he does (move and speed are the pose's own, once more). */
export type Ghost = { p: V3; yaw: number; move: Move; speed: number; pose: WalkPose };

/** Plays a track: where he was so many seconds after he set out. */
export function createGhost(track: Track): (seconds: number) => Ghost | null {
  const strides = [0];
  for (let i = 1; i < track.length; i++) strides.push(strides[i - 1] + (track[i].speed * TICK) / strideAt(track[i].speed));
  let since = 0;
  let doing: Move | null = null;
  return (seconds) => {
    const at = seconds / TICK;
    const i = Math.floor(at);
    if (i < 0 || i >= track.length - 1) return null;
    const k = at - i;
    const a = track[i];
    const b = track[i + 1];
    const turn = Math.atan2(Math.sin(b.yaw - a.yaw), Math.cos(b.yaw - a.yaw));
    if (a.move !== doing) {
      doing = a.move;
      since = seconds;
    }
    const mix = (x: number, y: number): number => x + (y - x) * k;
    const pose = makeWalkPose();
    pose.move = a.move;
    pose.time = Math.max(0, seconds - since);
    pose.k = Math.min(1, pose.time / 0.6);
    pose.speed = mix(a.speed, b.speed);
    pose.rise = (b.p[1] - a.p[1]) / TICK;
    pose.stride = mix(strides[i], strides[i + 1]);
    return { p: [mix(a.p[0], b.p[0]), mix(a.p[1], b.p[1]), mix(a.p[2], b.p[2])], yaw: a.yaw + turn * k, move: pose.move, speed: pose.speed, pose };
  };
}
