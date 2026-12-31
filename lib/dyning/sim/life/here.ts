/**
 * What the action key does where he stands: one thing at a time, the
 * nearest that he looks at. Everything that can be used says for itself
 * whether it can be used now and how far off it is; this keeps the words on
 * the screen still. What is offered stays offered until he has clearly
 * turned to something else, and nothing is offered to somebody who only
 * runs past.
 */
import type { Spot } from "../../land/format";
import type { V3 } from "../../types";

/** Keys of copy.ts, PROMPTS. */
export type PromptKey = "buy" | "ride" | "wear" | "sleep" | "ring" | "pick" | "put" | "mount" | "off" | "talk" | "photo" | "radio" | "read" | "knock" | "borrow" | "lift" | "do";

export type Offer = {
  /** Two offers with the same one are the same offer. */
  id: string;
  /** Null: it is only looked at, there is nothing to press. */
  key: PromptKey | null;
  /** What it is about, in the prompt. */
  name: string;
  /** The spot it is, when it is one. */
  spot?: Spot;
  at: V3;
  /** As far as this he can use it, m, and this far off his nose it may be, radians. */
  reach: number;
  wide: number;
  /** Nearer things win. This many metres are taken off for something that matters more. */
  pull?: number;
  use(): void;
};

const HERE = {
  /** What is offered now is still offered this much further off, and to this side. */
  slackReach: 0.45,
  slackWide: 0.45,
  /** And wins over a better one unless that is better by so much, m. */
  loyal: 0.4,
  /** A new one has to be the best for so long, and an old one gone for so long, s. */
  come: 0.1,
  go: 0.14,
  /** What has come up stays at least so long, also when he has run by: a word that only blinks is worse than none. */
  stay: 0.36,
  /** Faster than this he runs past things: only what lies on his way, and near, is offered. */
  fast: 3.4,
  ahead: 0.42,
} as const;

export type Here = {
  readonly now: Offer | null;
  step(offers: readonly Offer[], p: V3, v: V3, yaw: number, dt: number): void;
  clear(): void;
};

export function createHere(): Here {
  let now: Offer | null = null;
  let next: Offer | null = null;
  let waits = 0;
  let gone = 0;
  let shown = 0;

  /** How good an offer it is for somebody who stands so: metres, less is better, Infinity is none. */
  function worth(o: Offer, p: V3, v: V3, yaw: number, had: boolean): number {
    const dx = o.at[0] - p[0];
    const dz = o.at[2] - p[2];
    const d = Math.hypot(dx, dz);
    if (d > o.reach + (had ? HERE.slackReach : 0)) return Infinity;
    if (o.at[1] < p[1] - 1.6 || o.at[1] > p[1] + 2.6) return Infinity;
    const to = Math.atan2(dx, dz);
    const off = d < 0.35 ? 0 : Math.abs(Math.atan2(Math.sin(to - yaw), Math.cos(to - yaw)));
    if (off > o.wide + (had ? HERE.slackWide : 0)) return Infinity;
    const fast = Math.hypot(v[0], v[2]);
    if (fast > HERE.fast && !had) {
      const way = Math.atan2(v[0], v[2]);
      if (d > 0.5 && Math.abs(Math.atan2(Math.sin(to - way), Math.cos(to - way))) > HERE.ahead) return Infinity;
    }
    return d + off * 0.6 - (o.pull ?? 0) - (had ? HERE.loyal : 0);
  }

  return {
    get now() {
      return now;
    },
    step(offers, p, v, yaw, dt) {
      let best: Offer | null = null;
      let least = Infinity;
      let still: Offer | null = null;
      shown += dt;
      for (const o of offers) {
        const same = now !== null && o.id === now.id;
        const w = worth(o, p, v, yaw, same);
        if (same && w < Infinity) still = o;
        if (w < least) {
          least = w;
          best = o;
        }
      }
      if (still) {
        // What it says may have changed: the price has been paid.
        now = still;
        gone = 0;
      } else if (now && (gone += dt) >= HERE.go && shown >= HERE.stay) now = null;
      if (!best || (now && best.id === now.id)) {
        next = null;
        waits = 0;
        return;
      }
      if (next?.id !== best.id) waits = 0;
      next = best;
      waits += dt;
      if (waits >= HERE.come && (!now || shown >= HERE.stay)) {
        now = best;
        next = null;
        waits = 0;
        gone = 0;
        shown = 0;
      }
    },
    clear() {
      now = next = null;
      waits = gone = 0;
    },
  };
}
