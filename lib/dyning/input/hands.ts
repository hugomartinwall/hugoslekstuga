/**
 * The arithmetic of hands: how a key becomes a push, how a thumb on glass
 * becomes a turn or a stroll, how a flick dies away, and how several pairs
 * of hands become one. No browser in here, so the suite can hold every
 * number still and look at it.
 */
import type { Controls, Hands, Steps } from "../types";

const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);
const smooth = (a: number, b: number, x: number): number => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};

export const noControls = (): Controls => ({ steer: 0, lean: 0, crouch: false });
export const noSteps = (): Steps => ({ x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false });
export const noHands = (): Hands => ({ surf: noControls(), foot: noSteps() });

/** Nothing is held on foot any more. */
export function letGo(s: Steps): Steps {
  s.x = s.y = s.lookX = s.lookY = 0;
  s.run = s.jump = s.down = s.act = s.board = false;
  return s;
}

/** A hand that lies still on the view still says that it is there: so little that nobody sees it, and enough that the view does not turn by itself under it. Radians. */
export const HELD = 1e-9;

// ---------------------------------------------------------------- at sea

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

// ---------------------------------------------------------------- on land

/** The same stick when he is on his feet, CSS px: how far out is how fast. */
export const STROLL = {
  still: 7,
  /** A jog. */
  reach: 50,
  /** Past the rim that is drawn (58) he runs, and goes on running until he stops. */
  run: 67,
  stop: 0.22,
  leash: 86,
} as const;

/** Where the thumb is from where it came down (px, y down) as a way to go and how fast, 0..1; `past` the rim is a run. */
export function stroll(dx: number, dy: number, room: Room = OPEN): { x: number; y: number; past: boolean } {
  const m = Math.hypot(dx, dy);
  if (!(m > STROLL.still)) return { x: 0, y: 0, past: false };
  // How much glass there is that way.
  const ux = dx / m;
  const uy = dy / m;
  const left = Math.min(ux < -0.2 ? room.left / -ux : ux > 0.2 ? room.right / ux : Infinity, uy < -0.2 ? room.up / -uy : uy > 0.2 ? room.down / uy : Infinity) - 6;
  const reach = Math.max(STROLL.still * 3, Math.min(STROLL.reach, left * 0.8));
  const rim = Math.max(reach + 4, Math.min(STROLL.run, left));
  const k = clamp01((m - STROLL.still) / (reach - STROLL.still)) ** 1.15;
  return { x: ux * k, y: -uy * k || 0, past: m >= rim };
}

/** A stick on a pad as a way to go: round, with its worn middle taken out. */
export function padStroll(x: number, y: number): { x: number; y: number } {
  const m = Math.hypot(x, y);
  if (!(m > PAD.rest)) return { x: 0, y: 0 };
  const k = clamp01((m - PAD.rest) / (PAD.full - PAD.rest)) ** 1.2 / m;
  return { x: x * k || 0, y: -y * k || 0 };
}

/** The other stick turns the view, rad/s at its rim: round, up, and round again after it has been held there for a moment. */
export const PADLOOK = { yaw: 3.1, pitch: 1.9, more: 1.6, after: 0.3 } as const;
/** `full` is how long it has been all the way over, s. */
export function padLook(x: number, y: number, full: number): { yaw: number; pitch: number } {
  const m = Math.hypot(x, y);
  if (!(m > PAD.rest)) return { yaw: 0, pitch: 0 };
  // Slow in the middle, where one aims; quick at the rim, where one turns round.
  const k = clamp01((m - PAD.rest) / (PAD.full - PAD.rest)) ** 1.9 / m;
  return { yaw: x * k * (PADLOOK.yaw + PADLOOK.more * smooth(PADLOOK.after, PADLOOK.after + 0.5, full)) || 0, pitch: -y * k * PADLOOK.pitch || 0 };
}

/** How the view is turned by a hand, before what the visitor prefers is multiplied in. */
export const LOOK = {
  /** Radians for each px: a mouse that is held by the page, a mouse that drags, two fingers on a trackpad. */
  mouse: 0.0025,
  drag: 0.0052,
  wheel: 0.0036,
  /** Up and down against round about, under a thumb. */
  steep: 0.62,
  /** After a flick: how soon it has died away, s, and no faster than this, rad/s. */
  glide: 0.15,
  most: 7,
  /** px/s. Slower than this a thumb was put down, not flicked. */
  flick: 260,
} as const;

/** Radians for each px under a thumb on a page this wide, which moves this fast (px/s): half a phone is half a turn, a slow thumb is a careful one. */
export function thumbLook(width: number, speed: number): number {
  const half = Math.min(520, Math.max(215, width / 2));
  return (Math.PI / half) * (0.55 + 0.6 * smooth(40, 850, speed));
}

/** Several pairs of hands on foot: the way to go is his who means it most, every turn of the view counts, and anybody can press a key. */
export function foldSteps(out: Steps, from: readonly Steps[]): Steps {
  letGo(out);
  let most = 0;
  for (const s of from) {
    const m = Math.hypot(s.x, s.y);
    if (m > most) {
      most = m;
      const k = m > 1 ? 1 / m : 1;
      out.x = s.x * k;
      out.y = s.y * k;
    }
    out.lookX += s.lookX;
    out.lookY += s.lookY;
    out.run ||= s.run;
    out.jump ||= s.jump;
    out.down ||= s.down;
    out.act ||= s.act;
    out.board ||= s.board;
  }
  return out;
}
