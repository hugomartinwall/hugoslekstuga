/**
 * Where the camera stands.
 *
 * A page has stops: "the whole house", "the surfing room". A stop says what
 * must be in the picture, not where the camera is; the camera is worked out
 * from the window's shape and from how much of the window the words need. A
 * long lens (about 22 degrees) keeps the house looking like a miniature, and
 * the picture is moved beside the words by shifting the lens, never by
 * turning the camera, so walls stay upright.
 *
 * Pure numbers, so the tests can hold the framing.
 */

import { clamp, mix } from "./motion";

const RAD = Math.PI / 180;

/** Fractions of the window that something else covers. */
export type Pads = { l: number; r: number; t: number; b: number };
export const NO_PADS: Pads = { l: 0, r: 0, t: 0, b: 0 };

export type Stop = {
  /** Left, right, bottom, top of what must be seen, in the plane z. */
  box: readonly [number, number, number, number];
  z: number;
  /** Degrees: from the right, and from above. */
  az: number;
  el: number;
  fov: number;
  /** How far a visitor may turn the house from here, degrees each way. */
  turn: number;
  /** Fill the free part of the window (true) or fit inside it. */
  fill?: boolean;
  /** Half the depth that stays sharp, metres. */
  sharp: number;
  /** How much softer it gets outside that, per metre. */
  soft: number;
  /** The same stop for a window that is taller than wide. */
  tall?: Partial<Omit<Stop, "tall">>;
};

export type Pose = {
  /** What it looks at. */
  x: number;
  y: number;
  z: number;
  /** Logarithm of the distance: halving feels the same near and far. */
  far: number;
  az: number;
  el: number;
  fov: number;
  /** Lens shift, in half-windows: right, up. */
  sx: number;
  sy: number;
  sharp: number;
  soft: number;
  turn: number;
};

export const POSE_KEYS = ["x", "y", "z", "far", "az", "el", "fov", "sx", "sy", "sharp", "soft", "turn"] as const;

export function stopFor(stop: Stop, aspect: number): Stop {
  return aspect < 1 && stop.tall ? { ...stop, ...stop.tall } : stop;
}

/** The camera for one stop in a window of this shape. */
export function frame(from: Stop, aspect: number, pads: Pads = NO_PADS): Pose {
  const s = stopFor(from, aspect);
  const [x0, x1, y0, y1] = s.box;
  const tan = Math.tan((s.fov * RAD) / 2);
  const freeW = clamp(1 - pads.l - pads.r, 0.2, 1);
  const freeH = clamp(1 - pads.t - pads.b, 0.2, 1);
  const byHeight = (y1 - y0) / (2 * tan * freeH);
  const byWidth = (x1 - x0) / (2 * tan * aspect * freeW);
  const dist = s.fill ? Math.min(byHeight, byWidth) : Math.max(byHeight, byWidth);
  return {
    x: (x0 + x1) / 2,
    y: (y0 + y1) / 2,
    z: s.z,
    far: Math.log(dist),
    az: s.az,
    el: s.el,
    fov: s.fov,
    sx: pads.l - pads.r,
    sy: pads.b - pads.t,
    sharp: s.sharp,
    soft: s.soft,
    turn: s.turn,
  };
}

/** A still picture of a stop: the window it was taken in (its shape, and its
 *  height in CSS pixels), and the room it leaves for the words. */
export type Still = { stop: string; aspect: number; height: number; pads: Pads };

/**
 * The camera that sees what is left of a picture when a window of another
 * shape cuts it, the way `object-fit: cover` does. `at` is its `object-position`.
 */
export function cut(p: Pose, was: number, aspect: number, at: readonly [number, number]): Pose {
  const w = Math.min(1, aspect / was); // so much of its width is seen, and of its height
  const h = Math.min(1, was / aspect);
  return {
    ...p,
    fov: (2 * Math.atan(Math.tan((p.fov * RAD) / 2) * h)) / RAD,
    sx: (p.sx - (1 - w) * (2 * at[0] - 1)) / w,
    sy: (p.sy + (1 - h) * (2 * at[1] - 1)) / h,
  };
}

/**
 * Between two stops. The way from the cellar to the attic is long: step back
 * on the way there, so the house is seen going by.
 */
export function between(a: Pose, b: Pose, t: number): Pose {
  if (t <= 0) return a;
  if (t >= 1) return b;
  const out = {} as Pose;
  for (const k of POSE_KEYS) out[k] = mix(a[k], b[k], t);
  const apart = Math.hypot(a.x - b.x, a.y - b.y) / Math.exp(Math.max(a.far, b.far));
  out.far += Math.sin(t * Math.PI) * clamp(apart - 0.18, 0, 1) * 0.55;
  return out;
}

/** Hold still around a stop, move in between. */
export function dwell(t: number): number {
  const x = clamp((t - 0.16) / 0.68, 0, 1);
  return x * x * x * (x * (x * 6 - 15) + 10);
}

/** Camera position for a pose turned by the visitor. Degrees in, metres out. */
export function eye(p: Pose, yaw: number, pitch: number): [number, number, number] {
  const d = Math.exp(p.far);
  const az = (p.az + yaw) * RAD;
  const el = clamp(p.el + pitch, -12, 60) * RAD;
  return [p.x + Math.sin(az) * Math.cos(el) * d, p.y + Math.sin(el) * d, p.z + Math.cos(az) * Math.cos(el) * d];
}

/**
 * How far the house has turned for how far it was dragged: free in the
 * middle, heavier and heavier toward the limit, never past it.
 */
export function resist(raw: number, limit: number): number {
  if (limit <= 0) return 0;
  return limit * Math.tanh(raw / limit);
}
