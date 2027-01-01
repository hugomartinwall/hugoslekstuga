import type { Move, V3 } from "../../types";
import type { WalkHands } from "../walker";

/**
 * On an island with this many corners there is always one he gets into and not
 * out of again. Whoever is in it pushes this way and that and goes nowhere, and
 * that is what is watched for here: every way round is shut. Whoever leans on a
 * wall, turns on the spot or plays with the stick is not stuck. What is done
 * about it is not decided here (sim/roam.ts: it gets dark, and he stands where
 * he last stood well).
 */
export const STUCK = {
  /** As long as he is so near one spot he has not come away from it, m: to the side, and up or down. */
  near: 1.2,
  high: 2.6,
  /** So deep a stick asks for something. A way is shut when he has pushed that way for so long, s, and been slower than this, m/s. */
  deep: 0.35,
  held: 0.3,
  slowly: 0.3,
  /** All round is shut when no two shut ways, one beside the other, are further apart than so many of the sixteen: four keys are enough. */
  gap: 5,
  /** So long he pushes before anything is done, s, and so long if it has not come to him to jump. */
  after: 5,
  slow: 10,
  /** The places he stood well at: so far from one another, m, so many of them; and none nearer than this to where he is stuck. */
  apart: 1.5,
  keep: 8,
  off: 2,
} as const;

/** What he holds on to has keys of its own, and a way off. */
const HOLDS: ReadonlySet<Move> = new Set<Move>(["hang", "climb", "balance", "zip", "swing", "mantle", "vault"]);

type Legs = { readonly p: V3; readonly safe: V3; readonly out: boolean; readonly rubs?: boolean; readonly pose: { readonly move: Move } };
export type Stuck = {
  /** One step, after his legs have made it. True as soon as he is stuck; then it counts from the beginning again. */
  step(legs: Legs, h: WalkHands, dt: number): boolean;
  /** Where he last stood well, if that is not here: a place he came away from. */
  back(from: V3): V3 | null;
  /** He has come from far away without walking: none of those places is one he came away from. */
  forget(): void;
};

const far = (a: V3, b: V3): number => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);

export function createStuck(): Stuck {
  /** The spot he has not come away from, and where he was a step ago. */
  const at: V3 = [NaN, 0, 0];
  const was: V3 = [NaN, 0, 0];
  const good: V3[] = [];
  /** The ways that are shut, a bit each. */
  let shut = 0;
  let pushed = 0;
  let hopped = false;
  /** The way he pushes now, and for how long he has hardly moved that way, s. */
  let wx = 0;
  let wz = 0;
  let slow = 0;
  /** And for how much longer he has hardly moved each of the sixteen ways while he pushed it than he has moved, s: a stick that goes round is never long at one. Only while something is at his sides: in the open he who hammers the keys does not get going either. */
  const tried = new Float64Array(16);

  function begin(p: V3): void {
    for (let i = 0; i < 3; i++) at[i] = p[i];
    shut = pushed = slow = 0;
    tried.fill(0);
    hopped = false;
  }
  function round(): boolean {
    let open = 0;
    // Twice round, so that it does not matter where one begins.
    for (let i = 0; i < 32; i++) {
      open = (shut >> (i & 15)) & 1 ? 0 : open + 1;
      if (open >= STUCK.gap) return false;
    }
    return true;
  }

  return {
    step({ p, safe, out, rubs, pose }, h, dt) {
      const last = good[good.length - 1];
      if (!last || far(last, safe) > STUCK.apart) {
        good.push([safe[0], safe[1], safe[2]]);
        if (good.length > STUCK.keep) good.shift();
      }
      if (!(Math.hypot(p[0] - at[0], p[2] - at[2]) < STUCK.near && Math.abs(p[1] - at[1]) < STUCK.high)) begin(p);
      const [x, z] = [p[0] - was[0], p[2] - was[2]];
      for (let i = 0; i < 3; i++) was[i] = p[i];
      const len = Math.hypot(h.x, h.z);
      if (out || len < STUCK.deep || h.down || HOLDS.has(pose.move)) {
        slow = 0;
        return false;
      }
      pushed += dt;
      if (h.jump) hopped = true;
      const [ux, uz] = [h.x / len, h.z / len];
      // Half a key's width to either side is still the same way.
      if (ux * wx + uz * wz < 0.92) {
        wx = ux;
        wz = uz;
        slow = 0;
      }
      slow = x * wx + z * wz < STUCK.slowly * dt ? slow + dt : 0;
      const way = Math.round((Math.atan2(ux, uz) / Math.PI) * 8) & 15;
      const goes = x * ux + z * uz >= STUCK.slowly * dt;
      if (goes || rubs) tried[way] = Math.max(0, tried[way] + (goes ? -dt : dt));
      if (slow < STUCK.held && tried[way] < STUCK.held) return false;
      shut |= 1 << way;
      if (pushed < (hopped ? STUCK.after : STUCK.slow) || !round()) return false;
      begin(p);
      return true;
    },
    back(from) {
      for (let i = good.length - 1; i >= 0; i--) if (far(good[i], from) > STUCK.off) return [...good[i]];
      return null;
    },
    forget() {
      good.length = 0;
    },
  };
}
