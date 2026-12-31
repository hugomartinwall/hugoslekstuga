/**
 * The arithmetic of hands: how a key becomes a push, how a thumb on glass
 * becomes a turn, and how three pairs of hands become one. No browser in
 * here, so the suite can hold every number still and look at it.
 */
import type { Controls } from "../types";

const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);

/** How fast a key is taken up, let go of, and changed from one side to the other, per second. */
export const RAMP = { take: 14, drop: 24, turn: 34 } as const;

/**
 * A key is on or off; a stick never is. This is the stick a key would push:
 * quick to start, slower into the corner, quicker to let go than to take
 * hold, and quickest of all when the hand changes its mind. It arrives: a
 * push that is let go of is nothing at all a moment later, because the
 * board finds its own line only with no hands on it.
 */
export function ramp(v: number, want: number, dt: number): number {
  const rate = v * want < 0 ? RAMP.turn : Math.abs(want) < Math.abs(v) ? RAMP.drop : RAMP.take;
  const next = want + (v - want) * Math.exp(-rate * Math.max(0, dt));
  return Math.abs(next - want) < 0.02 ? want : next;
}

/** The floating stick, CSS px. */
export const STICK = {
  /** From where the thumb came down to a full turn. */
  reach: 54,
  /** This much is a thumb lying still. */
  still: 7,
  /** Up and down has to be meant: a thumb that sweeps sideways draws an arc, and an arc goes up and down as well. */
  lean: 22,
  slant: 0.38,
  leanReach: 44,
  /** Further than this and the stick comes along, so the way back is never long. */
  leash: 70,
} as const;

/** How far the thumb could still go each way before the glass ends, px. */
export type Room = { left: number; right: number; up: number; down: number };
const OPEN: Room = { left: Infinity, right: Infinity, up: Infinity, down: Infinity };

/** Where the thumb is from where it came down (px, y down) as steering and weight. */
export function thumb(dx: number, dy: number, room: Room = OPEN): { steer: number; lean: number } {
  // Near an edge the whole turn has to fit in what is left of the glass.
  const across = Math.max(STICK.still * 3, Math.min(STICK.reach, (dx < 0 ? room.left : room.right) - 6));
  const turned = clamp01((Math.abs(dx) - STICK.still) / (across - STICK.still));
  const along = Math.max(12, Math.min(STICK.leanReach, (dy < 0 ? room.up : room.down) - 6 - STICK.lean));
  const leaned = clamp01((Math.abs(dy) - STICK.lean - STICK.slant * Math.abs(dx)) / along);
  return { steer: Math.sign(dx) * turned ** 1.25 || 0, lean: -Math.sign(dy) * leaned || 0 };
}

/** A worn stick never quite rests: this much of it is nothing, and what is left is the whole range. */
export const PAD = { rest: 0.17, full: 0.95, lean: 0.34 } as const;

export function padStick(x: number, y: number): { steer: number; lean: number } {
  const m = Math.hypot(x, y);
  if (!(m > PAD.rest)) return { steer: 0, lean: 0 };
  const k = clamp01((m - PAD.rest) / (PAD.full - PAD.rest)) / m;
  // Nobody pushes a stick straight sideways either.
  const up = clamp01((Math.abs(y * k) - PAD.lean) / (1 - PAD.lean));
  return { steer: Math.max(-1, Math.min(1, x * k)), lean: -Math.sign(y) * up || 0 };
}

/** Several pairs of hands: on each axis the one that means it most, and anybody can crouch. */
export function fold(out: Controls, from: readonly Controls[]): Controls {
  out.steer = 0;
  out.lean = 0;
  out.crouch = false;
  for (const c of from) {
    if (Math.abs(c.steer) > Math.abs(out.steer)) out.steer = Math.max(-1, Math.min(1, c.steer));
    if (Math.abs(c.lean) > Math.abs(out.lean)) out.lean = Math.max(-1, Math.min(1, c.lean));
    if (c.crouch) out.crouch = true;
  }
  return out;
}
