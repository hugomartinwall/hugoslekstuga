/**
 * The camera behind him on land.
 *
 * It hangs on an arm: from a point over his right shoulder, back along the
 * way one looks. The hand on the mouse, the glass or the stick turns that
 * arm at once, and while a hand is on it nothing else does. Left alone for
 * a second it swings round behind him by itself, as surely as he goes, so
 * that somebody with nothing but keys can run a whole route.
 *
 * What follows him has weight: a soft chase that neither starts nor stops.
 * What one turns has none. And the arm is as long as there is air: five
 * rays go back from his shoulder, one for each corner of the lens and one
 * for its middle, and the first of them to meet something says how far.
 * It comes in at once and goes out in its own time.
 */
import type { Fabric } from "../land/format";
import { smooth01, type Sea } from "../sea/sea";
import { sheetsAt, type Sheet } from "../sim/surface";
import type { Frame, Move, V3 } from "../types";

/** What a ray found. The same as land/solid.ts says it. */
export type Hit = { d: number; p: V3; n: V3; fabric: Fabric; hold: number };

/** What the camera asks of the land: a part of land/solid.ts. */
export type Sight = {
  ground(x: number, z: number): number;
  ray(from: V3, dir: V3, far: number, out: Hit, eye?: boolean): boolean;
  floor(x: number, y: number, z: number, drop: number, out: Hit): boolean;
};

const DEG = Math.PI / 180;
const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
const clamp = (v: number, a: number, b: number): number => (v < a ? a : v > b ? b : v);
export const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));
/** The same angle, between half a turn to the one side and half a turn to the other. */
export const wrap = (a: number): number => Math.atan2(Math.sin(a), Math.cos(a));

/** A number that is sent somewhere and gets there without a start or a stop one could feel: `k` per second. Exact for any step. */
export class Glide {
  v = 0;
  constructor(public x: number) {}
  to(goal: number, k: number, dt: number): void {
    const e = Math.exp(-k * dt);
    const d = this.x - goal;
    const c = this.v + k * d;
    this.x = goal + (d + c * dt) * e;
    this.v = (this.v - c * k * dt) * e;
  }
  /** There at once, and still. */
  set(x: number): void {
    this.x = x;
    this.v = 0;
  }
}

/** The same behind something that moves: at a steady pace it stays `lag` seconds back, and no more. Exact for any step. */
class Chase {
  x = 0;
  v = 0;
  private was = 0;
  to(goal: number, k: number, lag: number, dt: number): void {
    if (dt <= 0) return;
    const u = (goal - this.was) / dt;
    const c = -lag * u;
    const e = Math.exp(-k * dt);
    const z = this.x - this.was - c;
    const w = this.v - u;
    const b = w + k * z;
    this.x = goal + c + (z + b * dt) * e;
    this.v = u + (w - k * b * dt) * e;
    this.was = goal;
  }
  set(x: number, v = 0): void {
    this.x = this.was = x;
    this.v = v;
  }
}

export const FOLLOW = {
  /** How far behind him, m: on a wide picture, and on a phone that stands up. */
  back: 3.3,
  backTall: 4.35,
  /** Over his right shoulder, m. */
  side: 0.4,
  sideTall: 0.26,
  /** Upright, degrees. */
  fov: 60,
  fovTall: 68,
  /** How far down and up one can look, degrees. */
  low: -65,
  high: 70,
  /** The view is his own again so long after the last hand on it, s. */
  patience: 1,
  /** How near the ground, the water and a wall it comes, m. */
  ground: 0.24,
  water: 0.3,
  skin: 0.12,
  /** Where the lens begins (render/stage.ts), m. */
  near: 0.2,
  /** Something thin may stand between them for so long, s. */
  post: 0.55,
  /** Where there is no room round him at all it waits so long outside, before it goes in to his neck, s. */
  blind: 1.4,
  /** How far round him it steps aside for a wall or a corner without turning the picture, degrees; on a narrow picture less, as he has to stay in it. */
  aside: 22,
  /** Nearer than this he begins to fade, and nearer than that he is gone, m. */
  fade: 0.8,
  gone: 0.42,
} as const;

/**
 * The water that matters to somebody at the height `y`: the highest there
 * is, but not a lip that hangs over him with air in between.
 */
export function waterAt(sheets: readonly Sheet[], y: number): Sheet {
  let k = 0;
  for (let i = 2; i < sheets.length; i += 2) if (y > sheets[i - 1].y) k = i;
  return sheets[k];
}

/** Where it stands in each thing he does: how high over his feet the arm begins, how much longer it is, on his shoulder or behind his back, wider by, and how far down it likes to look (degrees). */
type Stand = { up: number; back: number; side: number; fov: number; pitch: number };
const at = (up: number, back: number, side: number, fov: number, pitch: number): Stand => ({ up, back, side, fov, pitch });
const STAND: Readonly<Record<Move | "moped", Stand>> = {
  ground: at(1.55, 0, 1, 0, -8),
  air: at(1.55, 0.25, 1, 2, -11),
  land: at(1.45, 0, 1, 0, -10),
  roll: at(1.15, 0.2, 1, 3, -9),
  // Under what he slides under.
  slide: at(0.72, -0.8, 0.7, 6, -1),
  wallrun: at(1.5, 0.35, 1, 5, -5),
  wallup: at(1.6, 0.4, 1, 2, 10),
  hang: at(1.72, 0.35, 1, 0, -3),
  mantle: at(1.6, 0.15, 1, 0, -7),
  vault: at(1.45, 0.1, 1, 2, -8),
  climb: at(1.55, 0.55, 1, 0, 0),
  balance: at(1.55, 0.35, 0.5, 0, -15),
  zip: at(1.6, 1.3, 1, 4, -13),
  swing: at(1.5, 1.2, 1, 5, -8),
  swim: at(1.85, 0.5, 1, 0, -13),
  under: at(1.05, 0.2, 1, 4, -4),
  tumble: at(1, 0.8, 1, 0, -15),
  mount: at(1.55, 0.7, 1, 0, -10),
  rest: at(1.3, 0.3, 1, 0, -7),
  // On two wheels: further off, more behind him than beside him, and more of the road ahead (see `fly`).
  moped: at(1.7, 1.2, 0.55, 2, -9),
};

/** How surely it swings round behind him, rad/s, by how fast he goes, m/s. */
const SURE: readonly (readonly [number, number])[] = [
  [0.5, 0],
  [1.7, 0.55],
  [4.2, 1.7],
  [6.4, 2.35],
  [8.2, 2.6],
  [15, 3],
];
function sure(speed: number): number {
  for (let i = 1; i < SURE.length; i++) {
    const [a, x] = SURE[i - 1];
    const [b, y] = SURE[i];
    if (speed <= b) return speed <= a ? x : mix(x, y, (speed - a) / (b - a));
  }
  return SURE[SURE.length - 1][1];
}

/**
 * Of the way round to his back, by how far it is: quick where it is small,
 * and nothing at all when he comes running at the lens. `all` the way round
 * where he has a wall before him: there is nothing to be seen from its far side.
 */
export function swingBy(d: number, all = false): number {
  const a = Math.abs(d);
  const k = all || a < Math.PI / 2 ? Math.sin(Math.min(Math.PI / 2, a * 1.45)) : smooth01(2.95, 1.95, a);
  return Math.sign(d) * k || 0;
}

export type FollowInput = {
  man: Frame["man"];
  solid: Sight | null;
  look: { x: number; y: number };
  sea: Sea;
  time: number;
  dt: number;
  aspect: number;
  calm: boolean;
  rumble: number;
};

export type Follow = {
  readonly pos: V3;
  readonly forward: V3;
  /** Which way it looks: 0 south, growing towards the east; and up. Radians. */
  yaw: number;
  /** The same of the picture itself: where the arm is bent far round him, the picture turns to keep him in it, and "forward" for the stick waits. */
  gaze: number;
  pitch: number;
  roll: number;
  fov: number;
  under: number;
  fade: number;
  readonly eye: [number, number];
  /** Begin behind him; or looking the way somebody already looks. */
  start(from?: { yaw: number; pitch: number }): void;
  update(o: FollowInput): void;
  /** Bring a point that somebody else has chosen to where one can see him from it. */
  guard(p: V3, o: FollowInput): void;
};

/** Where it looks for room to stand: so many ways to the left and to the right of straight behind him, eight degrees apart. */
const FAN = 17;
const MID = 8;
const RIB = 8 * DEG;
/** How long it takes to swing round to a better place, s, by how far that is, radians. */
const swing = (far: number): number => clamp(0.045 + 0.22 * far, 0.05, 0.22);
/** A step of more than this is not taken from one frame to the next, radians. */
const STEP = 0.035;
/** And so much higher or lower, m at the far end. */
const HOPS = [0, 0.55, -0.55, 1.1, -1.1, -1.8, -2.5] as const;
/** How surely the view itself follows the arm there, when nobody has a hand on it, 1/s. */
const NUDGE = 3.5;

const MOVING: ReadonlySet<Move | "moped"> = new Set<Move | "moped">(["ground", "slide", "roll", "balance", "land", "moped"]);
/** With a wall before him. */
const FACING: ReadonlySet<Move> = new Set<Move>(["climb", "hang", "mantle", "wallup"]);
const drives = (move: string): boolean => move === "moped";

export function createFollow(): Follow {
  const pos: V3 = [0, 2, 0];
  const forward: V3 = [0, 0, 1];
  const eye: [number, number] = [0, 0];
  const cx = new Chase();
  const cy = new Chase();
  const cz = new Chase();
  const up = new Glide(1.55);
  const back = new Glide(3.3);
  const side = new Glide(0.4);
  const wide = new Glide(60);
  const lift = new Glide(0);
  const close = new Glide(0);
  const roll = new Glide(0);
  /** How much shorter than it wants to be the arm is, for want of air, m. */
  const cut = new Glide(0);
  /** How far round him the arm is bent from where the view would have it, radians: to the right is more. */
  const bent = new Glide(0);
  /** And how much higher or lower its far end is, m. */
  const hoist = new Glide(0);
  /** A better place to stand: how far bent, how much higher, how long an arm. */
  const place = { b: 0, h: 0, l: 0 };
  /** On its way there, 0..1, and so much more every second: from where, to where, how the picture is turned meanwhile, and how much further up it looks then. */
  const whip = { on: false, k: 0, pace: 1, b0: 0, h0: 0, l0: 0, b1: 0, h1: 0, l1: 0, off: 0, tip: 0 };
  /** So far the picture is turned away from the view, to keep him in it, radians. */
  let off = 0;
  /** How long it has been cramped, s, and how long it has waited for him to come out again. */
  let tight = 0;
  let blind = 0;
  const fan = new Float64Array(FAN).fill(1);
  let turnOf = 0;
  /** How much more round him there is room, than the arm is bent; and how narrow it is behind him, 0..1. */
  let yonder = 0;
  let narrow = 0;
  let yaw = 0;
  let pitch = STAND.ground.pitch * DEG;
  /** How fast it turns by itself, rad/s: round, and up. */
  const spin = new Glide(0);
  const nod = new Glide(0);
  /** The part of it that is for a corner: that cannot wait. */
  const dodge = new Glide(0);
  /** Since the last hand on the view, s. */
  let idle = 9;
  /** Since he slid or crept last, s. */
  let rose = 9;
  /** The height he left the ground at: a jump is seen, not followed. So far the camera stays behind his, m. */
  let base = 0;
  const float = new Glide(0);
  /** How far down it goes ahead of him, m, and how much of a room this is. */
  let deep = 0;
  let roof = 0;
  /** How high over his feet there is room for his head, m. */
  let head = 1.5;
  /** How long something thin has stood in between, and how long there has been air again, s. */
  let behind = 0;
  let air = 9;
  let dip = 0;
  let dipV = 0;
  let kick = 0;
  let shock = 0;
  /** 0 above the water, 1 below it: how far the surface may be crossed. */
  let soak = 0;
  let beat = 0;
  let fresh = true;
  let asked: { yaw: number; pitch: number } | null = null;
  const hit: Hit = { d: 0, p: [0, 0, 0], n: [0, 1, 0], fabric: "stone", hold: 0 };
  const P: V3 = [0, 0, 0];
  const H: V3 = [0, 0, 0];
  /** The arm as the view would have it, from his shoulder to its far end. */
  const A: V3 = [0, 0, -1];
  /** How far he will get in a moment. */
  const Q: V3 = [0, 0, 0];
  const E: V3 = [0, 0, -1];
  const from: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, 0];
  const end: V3 = [0, 0, 0];
  /** So far something close by holds it from where the arm would have it, m. */
  const shove: V3 = [0, 0, 0];
  const sheets: Sheet[] = [];
  /** What the sea said last, and how many frames that will do. */
  let last = -1e3;
  let dry = 0;

  /** From `a` along `e`: how far a lens as big as rx by ry gets, up to `far`. (sx, sz) is the way to the right. */
  function room(s: Sight, a: V3, e: V3, far: number, rx: number, ry: number, sx: number, sz: number): number {
    // Up, as the lens sees it.
    const ux = -sz * e[1];
    const uy = sz * e[0] - sx * e[2];
    const uz = sx * e[1];
    let free = far;
    for (let i = 0; i < 5; i++) {
      const a1 = i === 0 ? 0 : i & 1 ? rx : -rx;
      const b1 = i === 0 ? 0 : i < 3 ? ry : -ry;
      from[0] = a[0] + sx * a1 + ux * b1;
      from[1] = a[1] + uy * b1;
      from[2] = a[2] + sz * a1 + uz * b1;
      if (!s.ray(from, e, far + FOLLOW.skin, hit, true)) continue;
      free = Math.min(free, hit.d - FOLLOW.skin);
    }
    return Math.max(0, free);
  }

  /** How far there is air from `a`, straight back and to both sides of that. Half of it is asked in one frame, half in the next. */
  function feel(s: Sight, a: V3, e: V3, far: number, all: boolean): void {
    turnOf ^= 1;
    const flat = Math.hypot(e[0], e[2]);
    const back = Math.atan2(e[0], e[2]);
    for (let i = 0; i < FAN; i++) {
      if (!all && (i & 1) !== turnOf) continue;
      const y = back + (i - MID) * RIB;
      dir[0] = Math.sin(y) * flat;
      dir[1] = e[1];
      dir[2] = Math.cos(y) * flat;
      fan[i] = s.ray(a, dir, far + 0.35, hit, true) ? Math.max(0, hit.d - 0.35) / far : 1;
    }
  }

  /** The arm, bent by `b` and with its far end `h` higher: which way, in E, and how long it is. */
  function swung(b: number, h: number): number {
    const c = Math.cos(b);
    const n = Math.sin(b);
    const x = A[0] * c + A[2] * n;
    const y = A[1] + h;
    const z = A[2] * c - A[0] * n;
    const l = Math.hypot(x, y, z) || 1;
    E[0] = x / l;
    E[1] = y / l;
    E[2] = z / l;
    return l;
  }

  /** How much of an arm along E there is air for: the lens from his shoulder, and the eye from his head. */
  function reach(s: Sight, l: number, sx: number, sz: number): number {
    const free = room(s, P, E, l, lens.x, lens.y, sx, sz);
    const x = P[0] + E[0] * l - H[0];
    const y = P[1] + E[1] * l - H[1];
    const z = P[2] + E[2] * l - H[2];
    const d = Math.hypot(x, y, z) || 1;
    return open(s, H, x / d, y / d, z / d, d) ? free : Math.min(free, Math.max(0, (l * hit.d) / d - FOLLOW.skin));
  }

  /**
   * The arm would have to come in from `had`. The smallest step to a side, up
   * or down that clears what is in the way, as one leans out past a corner:
   * leaves it in `place`, and says how far it is, radians. -1: there is none.
   */
  function lean(s: Sight, had: number, most: number, sx: number, sz: number): number {
    const b0 = bent.x;
    const h0 = hoist.x;
    const long = Math.hypot(A[0], A[1], A[2]);
    const free = (k: number, b: number, h: number): number => {
      const l = swung(b0 + b * k, h0 + h * k);
      const f = reach(s, l, sx, sz);
      return f < Math.min(l, had) - 0.04 ? -1 : f;
    };
    for (const g of [0.026, 0.065, 0.13]) {
      for (let i = 0; i < 4; i++) {
        const b = i === 0 ? g : i === 1 ? -g : 0;
        const h = i === 2 ? g * had : i === 3 ? -g * had : 0;
        if (Math.abs(b0 + b) > most + g || h0 + h > 0.45 * long || h0 + h < -0.7 * long || free(1, b, h) < 0) continue;
        // So far at the most. How little will do?
        let no = 0;
        let yes = 1;
        for (let k = 0; k < 6; k++) {
          const m = (no + yes) / 2;
          if (free(m, b, h) < 0) no = m;
          else yes = m;
        }
        place.l = free(yes, b, h);
        place.b = b0 + b * yes;
        place.h = h0 + h * yes;
        return g * yes;
      }
    }
    swung(b0, h0);
    return -1;
  }

  /**
   * Before one runs up to his neck: is there any other place round him from
   * which he is to be seen, now and in a moment? `now` is how long the arm
   * will be if there is none, `far` how long it may be. Leaves the place in
   * `place`.
   */
  function elsewhere(s: Sight, now: number, far: number, most: number, sx: number, sz: number): boolean {
    const price = (moved: number, l: number, b: number): number => 0.4 * moved + 1.4 * Math.max(0, 2.2 - l) + 0.25 * Math.abs(b);
    const shift = (k: number): void => {
      for (let i = 0; i < 3; i++) {
        P[i] += Q[i] * k;
        H[i] += Q[i] * k;
      }
    };
    let least = price(Math.hypot(P[0] + E[0] * now - pos[0], P[1] + E[1] * now - pos[1], P[2] + E[2] * now - pos[2]), now, bent.x) - 0.3;
    let found = false;
    for (let i = -MID; i <= MID; i++) {
      const b = i * RIB;
      if (Math.abs(b) > most + 0.01) continue;
      for (const h of HOPS) {
        const l = Math.min(far, swung(b, h));
        const cost = (r: number): number => price(Math.hypot(P[0] + E[0] * r - pos[0], P[1] + E[1] * r - pos[1], P[2] + E[2] * r - pos[2]), r, b);
        // One ray first: most places are no better.
        let r = open(s, P, E[0], E[1], E[2], l + 0.3) ? l : Math.max(0, hit.d - 0.3);
        if (cost(r) >= least) continue;
        r = Math.min(r, reach(s, l, sx, sz));
        if (cost(r) >= least) continue;
        shift(1);
        r = Math.min(r, reach(s, l, sx, sz));
        shift(-1);
        const c = cost(r);
        if (c >= least) continue;
        least = c;
        found = true;
        place.b = b;
        place.h = h;
        place.l = r;
      }
    }
    swung(bent.x, hoist.x);
    return found;
  }

  /** Is there air from `a` to there? */
  function way(s: Sight, a: V3, x: number, y: number, z: number): boolean {
    const l = Math.hypot(x - a[0], y - a[1], z - a[2]);
    return l < 1e-3 || open(s, a, (x - a[0]) / l, (y - a[1]) / l, (z - a[2]) / l, l + 0.15);
  }

  /** The way there is most air, as near to straight behind him as may be, and to where it is already. */
  function roomiest(most: number): number {
    let best = -9;
    for (let i = 0; i < FAN; i++) {
      const by = (i - MID) * RIB;
      if (Math.abs(by) > most + RIB) continue;
      best = Math.max(best, worth(i, by));
    }
    let sum = 0;
    let all = 0;
    for (let i = 0; i < FAN; i++) {
      const by = (i - MID) * RIB;
      if (Math.abs(by) > most + RIB) continue;
      const w = Math.exp((worth(i, by) - best) / 0.05);
      sum += w * by;
      all += w;
    }
    return clamp(sum / all, -most, most);
  }
  function worth(i: number, by: number): number {
    const l = fan[Math.max(0, i - 1)];
    const r = fan[Math.min(FAN - 1, i + 1)];
    return Math.min(fan[i], (l + fan[i] + r) / 3 + 0.08) - 0.55 * Math.abs(by) - 0.25 * Math.abs(by - bent.x);
  }

  /** Over it, or in under it? How much higher or lower the far end has to be for him to be seen past what is in the way. */
  function pass(s: Sight, a: V3, e: V3, far: number, floor: number): number {
    const mid = fan[MID + Math.round(clamp(bent.x / RIB, -MID, MID))];
    if (mid > 0.97) return 0;
    let best = mid + 0.12;
    let by = 0;
    const y = a[1] + e[1] * far;
    for (const h of [0.55, 1.1, Math.min(-0.3, floor + 0.62 - y), hoist.x < -0.6 ? hoist.x : -1.4]) {
      const x = e[0] * far;
      const u = e[1] * far + h;
      const z = e[2] * far;
      const l = Math.hypot(x, u, z);
      const v = (open(s, a, x / l, u / l, z / l, l + 0.3) ? 1 : Math.max(0, hit.d - 0.3) / l) - 0.1 * Math.abs(h);
      if (v > best) {
        best = v;
        by = h;
      }
    }
    return by;
  }

  /** Is there air from `a` along `dir`, for so far? */
  const open = (s: Sight, a: V3, x: number, y: number, z: number, far: number): boolean => {
    dir[0] = x;
    dir[1] = y;
    dir[2] = z;
    return !s.ray(a, dir, far, hit, true);
  };

  /**
   * Something stands between him and the far end of the arm. Is it thin and
   * alone, with air on both sides of it, and is the far end itself in the
   * open? Then it is only passing.
   */
  function post(s: Sight, far: number, sx: number, sz: number): boolean {
    for (let i = 0; i < 3; i++) end[i] = P[i] + E[i] * far;
    const x = end[0] - H[0];
    const y = end[1] - H[1];
    const z = end[2] - H[2];
    const l = Math.hypot(x, y, z) || 1;
    if (!open(s, H, x / l, y / l, z / l, l)) {
      const near = hit.d;
      const back = open(s, end, -x / l, -y / l, -z / l, l) ? l : hit.d;
      if (back < 0.45 || l - near - back > 0.5) return false;
    }
    for (const k of [0.55, -0.55]) {
      const x1 = x + sx * k;
      const z1 = z + sz * k;
      const l1 = Math.hypot(x1, y, z1);
      if (!open(s, H, x1 / l1, y / l1, z1 / l1, l1)) return false;
    }
    return open(s, end, sx, 0, sz, 0.4) && open(s, end, -sx, 0, -sz, 0.4) && open(s, end, 0, 1, 0, 0.3) && open(s, end, 0, -1, 0, 0.3) && open(s, end, E[0], E[1], E[2], 0.2);
  }

  /** How high the sea stands over a point, and where the water there rests. Far below, on land. */
  function sheet(sea: Sea, x: number, z: number, t: number, land: number, y: number): number {
    // Where it was dry a moment ago, nobody has to ask again in every frame: that is the dearest question here.
    if (land > 1 && dry > 0) dry--;
    else if (land > 7) {
      eye[0] = x;
      eye[1] = z;
      last = -1e3;
      dry = 5;
    } else {
      sheetsAt(sea, x, z, t, sheets);
      const top = waterAt(sheets, y);
      eye[0] = top.a;
      eye[1] = top.b;
      last = top.y;
      dry = top.y < land - 0.5 ? 9 : 0;
    }
    return last;
  }

  /** Air for the lens on both sides of `p`, and over it: moves it there. */
  function clear(s: Sight, p: V3, rx: number, ry: number, sx: number, sz: number): void {
    for (const k of [1, -1]) {
      dir[0] = sx * k;
      dir[1] = 0;
      dir[2] = sz * k;
      const r = rx + 0.03;
      if (!s.ray(p, dir, r, hit, true)) continue;
      p[0] -= dir[0] * (r - hit.d);
      p[2] -= dir[2] * (r - hit.d);
    }
    dir[0] = dir[2] = 0;
    dir[1] = 1;
    const r = ry + 0.06;
    if (s.ray(p, dir, r, hit, true)) p[1] -= r - hit.d;
    dir[1] = -1;
    if (s.ray(p, dir, r, hit, true)) p[1] += (r - hit.d) / 2;
  }

  /** From his head to `p`, as far as there is air: his head is always in the open. */
  function out(s: Sight, p: V3, rx: number): void {
    dir[0] = p[0] - H[0];
    dir[1] = p[1] - H[1];
    dir[2] = p[2] - H[2];
    const l = Math.hypot(dir[0], dir[1], dir[2]);
    if (l < 1e-4) return;
    for (let i = 0; i < 3; i++) dir[i] /= l;
    if (!s.ray(H, dir, l + rx, hit, true)) return;
    const k = Math.max(0, hit.d - rx);
    if (k < l) for (let i = 0; i < 3; i++) p[i] = H[i] + dir[i] * k;
  }

  const lensOf = (fov: number, aspect: number, o: { x: number; y: number }): void => {
    const h = FOLLOW.near * Math.tan((fov * DEG) / 2);
    o.x = Math.min(0.34, h * aspect + 0.05);
    o.y = h + 0.05;
  };
  const lens = { x: 0.25, y: 0.16 };

  const rig: Follow = {
    pos,
    forward,
    yaw: 0,
    gaze: 0,
    pitch: 0,
    roll: 0,
    fov: 60,
    under: 0,
    fade: 0,
    eye,
    start(f) {
      fresh = true;
      asked = f ? { ...f } : null;
    },
    update({ man, solid, look, sea, time, dt, aspect, calm, rumble }) {
      const { pos: m, vel, pose } = man;
      const snap = fresh;
      fresh = false;
      const flat = Math.hypot(vel[0], vel[2]);
      const speed = Math.hypot(flat, vel[1]);
      const tall = smooth01(1.15, 0.6, aspect);
      const lively = !calm;
      if (snap) {
        yaw = asked ? asked.yaw : man.yaw;
        pitch = clamp(asked ? asked.pitch : STAND[pose.move].pitch * DEG, FOLLOW.low * DEG, FOLLOW.high * DEG);
        spin.set(0);
        nod.set(0);
        dodge.set(0);
        dip = dipV = kick = behind = deep = tight = blind = 0;
        whip.on = false;
        // Who has been put somewhere sees his own back; who comes ashore looks on where he looked.
        idle = asked ? 0 : 9;
        air = 9;
        dry = 0;
        shock = pose.shock;
        base = m[1];
        float.set(0);
        soak = pose.move === "under" ? 1 : 0;
      }

      // ---------- the hand ----------
      yaw -= look.x;
      pitch = clamp(pitch + look.y, FOLLOW.low * DEG, FOLLOW.high * DEG);
      const held = look.x !== 0 || look.y !== 0;
      idle = held ? 0 : idle + dt;

      // ---------- by itself ----------
      const st = STAND[pose.move];
      const goes = pose.move === "climb" || pose.move === "hang" || pose.move === "swim" || pose.move === "under" ? speed * 1.6 : pose.move === "zip" ? speed : flat;
      const help = smooth01(FOLLOW.patience, FOLLOW.patience + 0.7, idle) * smooth01(0.5, 1.4, goes);
      if (held) {
        // The hand has it: what was under way dies in a frame or three.
        spin.to(0, 45, dt);
        nod.to(0, 45, dt);
        dodge.to(0, 45, dt);
      }
      const lead = clamp(pose.turn * 0.12, -0.2, 0.2);
      let turn = help * sure(goes) * swingBy(wrap(man.yaw + lead - yaw), FACING.has(pose.move));
      let step = help * NUDGE * yonder;

      // What is ahead of him: a drop wants to be seen before it is run off.
      let down = 0;
      if (solid && help > 0 && flat > 1.8 && MOVING.has(pose.move)) {
        const far = 0.8 + 0.4 * flat;
        dir[0] = vel[0] / flat;
        dir[1] = 0;
        dir[2] = vel[2] / flat;
        from[0] = m[0];
        from[1] = m[1] + 0.95;
        from[2] = m[2];
        if (!solid.ray(from, dir, far, hit)) {
          const x = m[0] + (vel[0] / flat) * far;
          const z = m[2] + (vel[2] / flat) * far;
          let y = Math.max(0, solid.ground(x, z));
          if (solid.floor(x, m[1] + 0.95, z, 14, hit)) y = Math.max(y, hit.p[1]);
          down = clamp(m[1] - y, 0, 12);
        }
      }
      deep = ease(deep, down, down > deep ? 7 : 2.5, dt);

      let likes = st.pitch;
      if (pose.move === "climb" || pose.move === "wallup") likes += clamp(pose.rise * 11, -22, 12);
      else if (pose.move === "air") likes -= clamp((-vel[1] - 3.5) * 2.4, 0, 28);
      else if (pose.move === "under") likes += clamp(pose.rise * 9, -20, 20);
      else likes += clamp(Math.atan(pose.slope) * 28, -15, 13);
      likes -= 17 * smooth01(1.3, 7, deep);
      // The arm stands higher or lower than the view would have it: he should be in the picture all the same.
      likes -= 8 * clamp(hoist.x, -2, 1.5);
      let tip = help * clamp((likes * DEG - pitch) * (1 + 0.55 * sure(goes)), -1.1, 1.1);
      if (calm) {
        // Nobody who asked for calm is turned faster than this.
        const most = 60 * DEG;
        const q = Math.hypot(turn + step, tip);
        if (q > most) {
          turn *= most / q;
          step *= most / q;
          tip *= most / q;
        }
      }
      if (!held) {
        spin.to(turn, 11, dt);
        dodge.to(step, 18, dt);
        nod.to(tip, 12, dt);
        yaw += (spin.x + dodge.x) * dt;
        // The view comes round to where the arm is already: the arm stays there.
        bent.x -= dodge.x * dt;
        pitch = clamp(pitch + nod.x * dt, FOLLOW.low * DEG, FOLLOW.high * DEG);
      }
      yaw = wrap(yaw);

      // ---------- where the arm begins and how long it is ----------
      const wheels = drives(pose.move);
      const run = wheels ? 0 : smooth01(4.4, 6.6, flat);
      const rush = wheels ? 0 : smooth01(6.4, 8.2, flat);
      const fly = pose.move === "zip" ? smooth01(3, 13, speed) : wheels ? smooth01(5, 14, flat) : pose.move === "air" ? smooth01(7, 14, -vel[1]) : 0;
      const wall = pose.move === "wallrun" && pose.side !== 0;
      let wantUp = st.up - (pose.move === "ground" ? 0.45 * pose.crouch : 0);
      // Where there is no room for his head he is about to duck, and the arm may not begin inside what he ducks under.
      head = 1.5;
      if (solid) {
        from[0] = m[0];
        from[1] = m[1] + 0.45;
        from[2] = m[2];
        if (!open(solid, from, 0, 1, 0, 1.4)) {
          const over = 0.45 + hit.d;
          // The top of the wall he is going over is not a ceiling.
          if (!solid.floor(m[0], m[1] + 1.5, m[2], 1.05, hit) || Math.abs(hit.p[1] - m[1] - over) > 0.04) {
            head = Math.min(1.5, over - 0.2);
            wantUp = Math.min(wantUp, over - 0.3);
          }
        }
      }
      rose = pose.move === "slide" || pose.crouch > 0.6 ? 0 : rose + dt;
      if (solid && rose < 0.9 && up.x < wantUp - 0.1) {
        // He is up again on the far side of a beam, and the camera is still on the near one: it stays down till it is through.
        const y = pos[1] - m[1] - wantUp;
        const x = pos[0] - m[0];
        const z = pos[2] - m[2];
        const l = Math.hypot(x, y, z) || 1;
        from[0] = m[0];
        from[1] = m[1] + wantUp;
        from[2] = m[2];
        if (!open(solid, from, x / l, y / l, z / l, l)) wantUp = up.x;
      }
      const wantBack = mix(FOLLOW.back, FOLLOW.backTall, tall) * (1 - 0.24 * roof) * (1 - mix(0.2, 0.34, tall) * narrow) + st.back + 0.2 * run + 0.45 * rush + 0.4 * fly;
      let wantSide = mix(FOLLOW.side, FOLLOW.sideTall, tall) * (wall ? -pose.side : st.side);
      if (solid && !wall) {
        // A wall close on his right: over the other shoulder there is more to see.
        from[0] = m[0];
        from[1] = m[1] + Math.min(1.4, up.x);
        from[2] = m[2];
        if (!open(solid, from, -Math.cos(yaw), 0, Math.sin(yaw), 0.85)) wantSide = Math.min(wantSide, mix(-0.24, wantSide, smooth01(0.4, 0.85, hit.d)));
      }
      const wantFov = mix(FOLLOW.fov, FOLLOW.fovTall, tall) + (lively ? st.fov + 2 * run + 6 * rush + 7 * fly + 5 * roof + 4 * narrow + 9 * close.x : 0);
      const wantRoll = wall && lively ? -pose.side * 5 * DEG : 0;
      if (snap) {
        up.set(wantUp);
        back.set(wantBack);
        side.set(wantSide);
        wide.set(wantFov);
        roll.set(wantRoll);
        lift.set(0);
        close.set(0);
        cx.set(m[0], vel[0]);
        cy.set(m[1], 0);
        cz.set(m[2], vel[2]);
      } else {
        up.to(wantUp, pose.move === "slide" ? 11 : 8, dt);
        back.to(wantBack, 5.5, dt);
        side.to(wantSide, 6, dt);
        wide.to(wantFov, 4.5, dt);
        roll.to(wantRoll, 9, dt);
        cx.to(m[0], 17, 0.045, dt);
        cz.to(m[2], 17, 0.045, dt);
        // Off the ground it follows him half: the rest of the jump is there to be seen.
        const off = pose.move === "air";
        if (!off) base = m[1];
        float.to(off ? -0.8 * Math.tanh((m[1] - base) / 1.3) : 0, off ? 13 : 7, dt);
        cy.to(m[1], off ? 14 : 12, 0.05, dt);
      }

      // Down hard: the knees of whoever holds the camera give as well.
      if (pose.shock > shock + 1.2 && lively && !snap) kick += clamp((pose.shock - 4.5) * 0.36, 0, 3);
      shock = pose.shock;
      for (let left = dt; left > 1e-6; left -= 1 / 120) {
        const h = Math.min(left, 1 / 120);
        dipV += (-190 * dip - 15 * dipV - 26 * kick) * h;
        kick *= Math.exp(-26 * h);
        dip += dipV * h;
      }

      const sy = Math.sin(yaw);
      const cyw = Math.cos(yaw);
      const cp = Math.cos(pitch);
      const sx = -cyw;
      const sz = sy;
      H[0] = m[0];
      H[1] = m[1] + Math.min(head, up.x);
      H[2] = m[2];
      P[0] = cx.x + sx * side.x;
      P[1] = cy.x + float.x + up.x + dip + 0.16 * close.x;
      P[2] = cz.x + sz * side.x;
      lensOf(wide.x, aspect, lens);
      if (solid) {
        // The way out to his shoulder may be shut, and there may be a wall beside it.
        out(solid, P, lens.x);
        clear(solid, P, lens.x, lens.y, sx, sz);
        const y = P[1];
        P[1] = Math.max(y, solid.ground(P[0], P[2]) + 0.35);
      }

      // ---------- what lies under the far end ----------
      const far0 = back.x;
      const ex = P[0] - sy * cp * far0;
      let ey = P[1] - Math.sin(pitch) * far0;
      const ez = P[2] - cyw * cp * far0;
      soak = ease(soak, pose.move === "under" ? 1 : 0, pose.move === "under" ? 9 : 6, dt);
      const land = solid ? solid.ground(ex, ez) : -sea.depth(ex, ez);
      const top = sheet(sea, ex, ez, time, land, snap ? 1e3 : pos[1]);
      const wet = top + FOLLOW.water - soak * 9;
      let low = land;
      if (solid && solid.floor(ex, Math.max(ey, P[1]) + 0.1, ez, Math.max(0, P[1] - ey) + 1.2, hit)) low = Math.max(low, hit.p[1]);
      // It slides up a slope or a flight of steps rather than bumping along it; and over water it stays, whatever the water does.
      let rise = clamp(low + 0.6 - ey, 0, 0.6);
      if (wet > ey + rise) rise = wet - ey;
      if (snap) lift.set(rise);
      else lift.to(rise, rise > lift.x ? 11 : 5, dt);
      ey += lift.x;
      A[0] = ex - P[0];
      A[1] = ey - P[1];
      A[2] = ez - P[2];
      let far = swung(0, 0);
      // How far it may be bent: as far as he stays in the picture, while a hand is on the view; without one the picture turns with it.
      const across = Math.atan(Math.tan((wide.x * DEG) / 2) * aspect);
      const seen = Math.min(FOLLOW.aside * DEG, 0.52 * across);
      const most = mix(seen, MID * RIB, smooth01(FOLLOW.patience, FOLLOW.patience + 0.7, idle));
      const turned = (b: number): number => b - clamp(b, -seen, seen);
      if (solid) {
        // A corner comes in from the side, or a wall runs along: one step round him and there is air again. The view
        // does not turn for it. It is felt for where he will be in a moment: a corner is on him sooner than one thinks.
        const soon = !snap && speed > 1 && open(solid, P, vel[0] / speed, vel[1] / speed, vel[2] / speed, speed * 0.2 + 0.35) ? 0.2 : 0;
        for (let i = 0; i < 3; i++) {
          Q[i] = vel[i] * soon;
          from[i] = P[i] + Q[i];
        }
        feel(solid, from, E, far, snap);
        const to = roomiest(MID * RIB);
        const by = clamp(to, -most, most);
        yonder = snap ? 0 : ease(yonder, to, 10, dt);
        const hop = pass(solid, from, E, far, low);
        if (whip.on) {
          const was = smooth01(0, 1, whip.k);
          whip.k = Math.min(1, whip.k + dt * whip.pace);
          const e = smooth01(0, 1, whip.k);
          bent.set(mix(whip.b0, whip.b1, e));
          hoist.set(mix(whip.h0, whip.h1, e));
          off = mix(whip.off, turned(whip.b1), e);
          if (!held) pitch = clamp(pitch + whip.tip * (e - was), FOLLOW.low * DEG, FOLLOW.high * DEG);
        } else if (snap) {
          bent.set(by);
          hoist.set(hop);
        } else {
          bent.to(by, 8, dt);
          hoist.to(hop, 8, dt);
        }
        let sum = 0;
        for (const i of [2, 3, 4]) sum += (fan[MID - i] + fan[MID + i]) / 6;
        // On a phone that stands up the arm is long and the picture slim: there a lane is narrow sooner.
        const slim = smooth01(mix(0.95, 0.985, tall), mix(0.5, 0.74, tall), sum);
        narrow = snap ? slim : ease(narrow, slim, mix(1.6, 2.4, tall), dt);
        far = swung(bent.x, hoist.x);
      }

      // ---------- how much of it there is air for ----------
      let free = far;
      let thin = false;
      if (solid) {
        free = reach(solid, far, sx, sz);
        if (whip.on) {
          // Round the corner, past what hides him: only the camera itself must not go through it.
          const l = Math.min(far, mix(whip.l0, whip.l1, smooth01(0, 1, whip.k)));
          if (whip.k < 1 && way(solid, pos, P[0] + E[0] * l, P[1] + E[1] * l, P[2] + E[2] * l)) {
            thin = true;
            free = l;
          } else {
            whip.on = false;
            bent.set(whip.b1);
            hoist.set(whip.h1);
            far = swung(bent.x, hoist.x);
            free = reach(solid, far, sx, sz);
          }
          cut.set(Math.max(0, far - l));
        }
        if (!whip.on) {
          let better = false;
          if (free >= far - 1e-3) behind = Math.max(0, behind > 1 ? 0 : behind - 2 * dt);
          else if (!snap && behind < FOLLOW.post && post(solid, far, sx, sz)) {
            // A post goes by, or the end of a board: nobody runs up to a man because of that. A wall is another thing.
            thin = true;
            behind += dt;
            free = far;
          } else {
            behind = 9;
            const had = far - cut.x;
            if (!snap && had - free > 0.03) {
              const step = lean(solid, had, most, sx, sz);
              if (step > STEP) better = true;
              else if (step >= 0) {
                // What was carrying it into the thing is over.
                if (bent.v * (place.b - bent.x) < 0) bent.v = 0;
                if (hoist.v * (place.h - hoist.x) < 0) hoist.v = 0;
                bent.x = place.b;
                hoist.x = place.h;
                far = swung(bent.x, hoist.x);
                free = place.l;
              } else if (had - free > 0.5) better = elsewhere(solid, free, had, most, sx, sz);
            }
          }
          // Up against his back for longer than a moment: somewhere there will be more room.
          tight = snap || thin || Math.min(free, far - cut.x) > 1.2 ? 0 : tight + dt;
          if (tight > 0.14 && !better) {
            tight -= 0.1;
            better = elsewhere(solid, free, Math.min(far, 3), most, sx, sz);
          }
          // Nowhere round him is there room for it: a hatch, a crawl under a deck. In his neck he would be out of the
          // picture as well, and the picture would leap: so it goes on beside him where there is air, until he is through.
          const had = far - cut.x;
          if (free > 1.2) blind = Math.max(0, blind - 2 * dt);
          else if (!snap && !thin && had > FOLLOW.fade && (better ? place.l : free) < FOLLOW.fade && blind < FOLLOW.blind && way(solid, pos, P[0] + E[0] * had, P[1] + E[1] * had, P[2] + E[2] * had)) {
            better = false;
            thin = true;
            free = had;
            blind += dt;
          }
          if (better) {
            const was = Math.asin(E[1]);
            far = swung(place.b, place.h);
            // Much higher or lower: the view goes with it, or he would be out of the picture.
            const tip = held ? 0 : -0.7 * (Math.asin(E[1]) - was);
            if (way(solid, pos, P[0] + E[0] * place.l, P[1] + E[1] * place.l, P[2] + E[2] * place.l)) {
              // Not in a leap but in a swing, as there is air all the way there. He is behind the corner for that long.
              const x = pos[0] - P[0];
              const y = pos[1] - P[1];
              const z = pos[2] - P[2];
              const d = Math.hypot(x, z);
              const out = Math.hypot(A[0], A[2]);
              const near = d < 0.35 || out < 0.35;
              const b0 = near ? place.b : wrap(Math.atan2(x, z) - Math.atan2(A[0], A[2]));
              const h0 = near ? place.h : (y / d) * out - A[1];
              const l0 = Math.hypot(d, y);
              const pace = 1 / swing(Math.abs(place.b - b0) + Math.abs(place.h - h0) * 0.28 + Math.abs(place.l - l0) * 0.2);
              Object.assign(whip, { on: true, k: 0, pace, b0, h0, l0, b1: place.b, h1: place.h, l1: place.l, off, tip });
              bent.set(b0);
              hoist.set(h0);
              far = swung(b0, h0);
              free = Math.min(far, l0);
              cut.set(far - free);
              thin = true;
            } else {
              bent.set(place.b);
              hoist.set(place.h);
              pitch = clamp(pitch + tip, FOLLOW.low * DEG, FOLLOW.high * DEG);
              free = Math.min(far, place.l);
              cut.set(far - free);
            }
          }
        }
        // The ground itself is no wall: it is asked along the way.
        let was = 0;
        for (let i = 1; i <= 6; i++) {
          const s = (free * i) / 6;
          const y = P[1] + E[1] * s - solid.ground(P[0] + E[0] * s, P[2] + E[2] * s);
          if (y < FOLLOW.ground) {
            let a = was;
            let b = s;
            for (let k = 0; k < 6; k++) {
              const c = (a + b) / 2;
              if (P[1] + E[1] * c - solid.ground(P[0] + E[0] * c, P[2] + E[2] * c) < FOLLOW.ground) b = c;
              else a = c;
            }
            free = a;
            break;
          }
          was = s;
        }
        // Something over his head is a room, or near enough.
        dir[0] = dir[2] = 0;
        dir[1] = 1;
        roof = snap ? 0 : ease(roof, solid.ray(H, dir, 2.6, hit, true) ? 1 : 0, 2.2, dt);
      }
      const lack = Math.max(0, far - free);
      if (snap) cut.set(lack);
      else if (lack > cut.x) {
        // In at once, but for the last few centimetres: those are what its skin is for.
        cut.set(lack - Math.min(0.05, (lack - cut.x) * Math.exp(-28 * dt)));
        if (lack > 0.3) air = 0;
      } else {
        air += dt;
        if (air > 0.18) cut.to(lack, 3.4, dt);
        else cut.v = 0;
      }
      const arm = Math.max(0, far - cut.x);
      const near = smooth01(0.8, 0.3, arm / far);
      if (snap) close.set(near);
      else close.to(near, 6, dt);
      for (let i = 0; i < 3; i++) pos[i] = P[i] + E[i] * arm;
      if (solid) {
        for (let i = 0; i < 3; i++) end[i] = pos[i];
        if (!thin) {
          // The edge of something may have come in between two rays; and whatever happened on the way, he is seen from here.
          clear(solid, pos, lens.x, lens.y, sx, sz);
          out(solid, pos, Math.max(0.12, lens.y));
        }
        // Pushed aside at once, and back again in its own time.
        const now = Math.hypot(pos[0] - end[0], pos[1] - end[1], pos[2] - end[2]);
        const was = Math.hypot(shove[0], shove[1], shove[2]);
        const k = Math.exp(-11 * dt);
        if (!snap && was > now + 1e-3 && was < 0.8 && way(solid, pos, mix(pos[0], end[0] + shove[0], k), mix(pos[1], end[1] + shove[1], k), mix(pos[2], end[2] + shove[2], k))) {
          for (let i = 0; i < 3; i++) pos[i] = mix(pos[i], end[i] + shove[i], k);
        }
        for (let i = 0; i < 3; i++) shove[i] = pos[i] - end[i];
      }
      if (cut.x > 0.05) {
        // Not at the far end after all: the water has to be asked again where it stands.
        const g = solid ? solid.ground(pos[0], pos[2]) : -10;
        const t2 = sheet(sea, pos[0], pos[2], time, g, pos[1]) + FOLLOW.water - soak * 9;
        if (pos[1] < t2) pos[1] = t2;
        rig.under = clamp((t2 - FOLLOW.water + soak * 9 - pos[1]) / 0.3 + 0.5, 0, 1);
      } else {
        if (pos[1] < wet) pos[1] = wet;
        rig.under = clamp((top - pos[1]) / 0.3 + 0.5, 0, 1);
      }

      // ---------- the feel of it ----------
      if (lively && !snap && rumble > 0) {
        beat += dt;
        const s = Math.min(1, rumble) * 0.03;
        pos[0] += s * Math.sin(beat * 41) * 0.6;
        pos[1] += s * Math.sin(beat * 53 + 1.3);
      }
      // How near he is: his whole length, not only his head.
      const dy = pos[1] - clamp(pos[1], m[1] + 0.2, m[1] + 1.75);
      rig.fade = 1 - smooth01(FOLLOW.gone, FOLLOW.fade, Math.hypot(pos[0] - m[0], dy, pos[2] - m[2]));
      if (!whip.on) off = turned(bent.x);
      const gaze = yaw + off;
      forward[0] = Math.sin(gaze) * Math.cos(pitch);
      forward[1] = Math.sin(pitch);
      forward[2] = Math.cos(gaze) * Math.cos(pitch);
      rig.gaze = wrap(gaze);
      rig.yaw = yaw;
      rig.pitch = pitch;
      rig.roll = roll.x;
      rig.fov = clamp(wide.x, 30, 110);
      asked = null;
    },
    guard(p, { solid, man, aspect }) {
      if (!solid) return;
      const m = man.pos;
      H[0] = m[0];
      H[1] = m[1] + Math.min(head, up.x);
      H[2] = m[2];
      const l = Math.hypot(p[0] - H[0], p[1] - H[1], p[2] - H[2]);
      if (l < 1e-3) return;
      for (let i = 0; i < 3; i++) E[i] = (p[i] - H[i]) / l;
      lensOf(rig.fov, aspect, lens);
      const q = Math.hypot(E[0], E[2]) || 1;
      const free = room(solid, H, E, l, lens.x * 0.8, lens.y, -E[2] / q, E[0] / q);
      if (free < l) for (let i = 0; i < 3; i++) p[i] = H[i] + E[i] * free;
      p[1] = Math.max(p[1], solid.ground(p[0], p[2]) + FOLLOW.ground);
    },
  };
  return rig;
}
