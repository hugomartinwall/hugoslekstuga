/**
 * What somebody new on land is told, one thing at a time and each of them
 * once: the keys that are different here, and what there is to do. Whatever
 * he finds out by himself is never said.
 *
 * The keys of these hints, for content/copy.ts:
 *
 *   look     the view is his to turn (learned when he turns it)
 *   walk     he has come ashore and stands there
 *   jump     he walks, and has not jumped yet
 *   run      he has walked for a while, and never ran
 *   hands    he tries to climb with the board under his arm
 *   put      he has carried it about for a good while
 *   whistle  it is far away, or out on the water
 *   water    he stands by the water with it: run in
 *   flag     the post of a route is near
 *   shop     he can pay for a board now (at sea as well: sim/game-state.ts)
 *   dive     he stands high over deep water
 *   ashore   at sea: there is a town, and one can go there
 *   lost     washed up where nobody lives, a kilometre from the next door
 *   map      he has been on land for a good while and never had it open (at sea as well: one thing to learn)
 */
import type { LooseBoard, Move, RideEvent, V3 } from "../../types";
import { makeTouch, type Solid } from "./contract";

export type LandHint = "look" | "walk" | "jump" | "run" | "hands" | "put" | "whistle" | "water" | "flag" | "shop" | "dive" | "ashore" | "lost" | "map";

/** What there is to know at a step. */
export type LandMoment = {
  speed: number;
  move: Move;
  /** Where his board is, and how far off, m. */
  board: LooseBoard["at"];
  gap: number;
  /** The sea is a few steps away. */
  shore: boolean;
  /** Something he could buy. */
  rich: boolean;
  flag: boolean;
  /** High over deep water, at the edge of it. */
  high: boolean;
  /** Nobody and nothing within a good walk. */
  far: boolean;
  jump: boolean;
  /** He wants up on something that takes two hands. */
  wants: boolean;
};

export type Lessons = {
  step(m: LandMoment, dt: number, fresh: readonly RideEvent[]): void;
  /** The most pressing of them that `can` be said. */
  next(can: (key: LandHint, when: boolean) => LandHint | null): LandHint | null;
  /** What it was about is over. */
  over(key: LandHint): boolean;
};

export function createTeacher(learn: (key: LandHint) => void): Lessons {
  const been = { ashore: 0, still: 0, walking: 0, running: 0, carrying: 0, apart: 0, shore: 0, high: 0 };
  let walked = 0;
  let jumps = 0;
  let wasJump = false;
  let wants = 0;
  let now: LandMoment | null = null;
  const for_ = (is: boolean, was: number, dt: number): number => (is ? was + dt : 0);

  return {
    step(m, dt, fresh) {
      now = m;
      been.ashore += dt;
      been.still = for_(m.move === "ground" && m.speed < 0.3, been.still, dt);
      been.walking += m.move === "ground" && m.speed > 1 ? dt : 0;
      been.running = for_(m.speed > 5.4, been.running, dt);
      been.carrying = for_(m.board === "arm", been.carrying, dt);
      been.apart = for_(m.board !== "arm" && m.board !== "feet" && m.gap > 25, been.apart, dt);
      been.shore = for_(m.board === "arm" && m.shore, been.shore, dt);
      been.high = for_(m.high && m.speed < 1.5, been.high, dt);
      walked += m.speed * dt;
      if (m.jump && !wasJump) jumps++;
      wasJump = m.jump;
      wants = m.wants ? 1.5 : Math.max(0, wants - dt);
      if (walked > 5) learn("walk");
      if (jumps >= 2) learn("jump");
      if (been.running > 1.5) learn("run");
      for (const e of fresh) {
        if (e.k === "board" && e.did === "put") {
          learn("put");
          learn("hands");
        } else if (e.k === "board" && e.did === "whistle") learn("whistle");
        else if (e.k === "board" && e.did === "on") learn("water");
        else if (e.k === "bought") learn("shop");
      }
    },
    next(can) {
      const hands = can("hands", wants > 0);
      // That names the key for the board. Nobody has to read it again right after, in other words.
      if (hands) been.carrying = 0;
      return (
        hands ??
        can("walk", been.still > 2.2 && walked < 3 && been.ashore > 2) ??
        can("lost", now?.far === true && been.ashore > 6) ??
        can("look", been.ashore > 5) ??
        can("jump", been.walking > 5) ??
        can("run", been.walking > 14) ??
        // How one walks is said first, and that takes a moment to find out.
        can("flag", now?.flag === true && been.ashore > 2.5) ??
        can("dive", been.high > 0.8) ??
        can("whistle", been.apart > 14) ??
        can("water", been.shore > 1.2 && been.ashore > 25) ??
        can("shop", now?.rich === true && been.ashore > 18) ??
        can("put", been.carrying > 32 && now?.shore === false) ??
        // Whoever stays on land would never hear of it otherwise.
        can("map", been.ashore > 40)
      );
    },
    over(k) {
      if (k === "flag") return now?.flag !== true;
      if (k === "dive") return now?.high !== true;
      if (k === "lost") return now?.far !== true;
      if (k === "water") return now?.board !== "arm";
      if (k === "whistle") return now !== null && now.gap < 10;
      return false;
    },
  };
}

const wall = makeTouch();
const top = makeTouch();

/** Is there something before him that he would climb, if he had his hands free? */
export function wantsHands(solid: Solid, p: V3, yaw: number): boolean {
  const s = Math.sin(yaw);
  const c = Math.cos(yaw);
  if (solid.ray([p[0], p[1] + 0.95, p[2]], [s, 0, c], 1, wall) && Math.abs(wall.n[1]) < 0.4 && solid.floor(wall.p[0] + s * 0.25, p[1] + 3.4, wall.p[2] + c * 0.25, 2.1, top)) return true;
  for (const l of solid.land.lines) {
    if (l.k !== "ladder" && l.k !== "pole" && l.k !== "swing") continue;
    const low = l.a[1] < l.b[1] ? l.a : l.b;
    const dx = low[0] - p[0];
    const dz = low[2] - p[2];
    if (dx * dx + dz * dz < 1.3 && low[1] < p[1] + 2.6 && Math.max(l.a[1], l.b[1]) > p[1] + 1) return true;
  }
  return false;
}

/** Does he see the top of a post from where he stands, or is there a wall between? In the shop one is eight metres from a flag and knows nothing of it. */
export function sees(solid: Solid, p: V3, post: readonly number[]): boolean {
  const eye: V3 = [p[0], p[1] + 1.6, p[2]];
  const to: V3 = [post[0] - eye[0], post[1] + 2 - eye[1], post[2] - eye[2]];
  const far = Math.hypot(to[0], to[1], to[2]);
  return far < 1.5 || !solid.ray(eye, [to[0] / far, to[1] / far, to[2] / far], far - 0.7, wall, true);
}

/** Is the edge he stands at high over water that takes a dive? */
export function overDeep(solid: Solid, depth: (x: number, z: number) => number, p: V3, yaw: number): boolean {
  if (p[1] < 4) return false;
  const x = p[0] + Math.sin(yaw) * 3.2;
  const z = p[2] + Math.cos(yaw) * 3.2;
  if (depth(x, z) < 2.2) return false;
  return !solid.floor(x, p[1] + 1, z, p[1] - 0.2, top);
}
