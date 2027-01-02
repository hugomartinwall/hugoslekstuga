/** Small physics for things that hang, follow and settle. No three.js here. */

const MAX_STEP = 1 / 120;

/** A value that is pulled toward a target and may overshoot a little. */
export class Spring {
  x: number;
  v = 0;
  target: number;
  constructor(
    value: number,
    /** How fast it answers, in turns per second (roughly). */
    public speed = 1,
    /** 1 settles without overshoot, below 1 it bounces. */
    public damping = 1,
  ) {
    this.x = value;
    this.target = value;
  }
  step(dt: number): number {
    const w = this.speed * Math.PI * 2;
    let left = Math.min(dt, 0.1);
    while (left > 1e-6) {
      const h = Math.min(left, MAX_STEP);
      this.v += (-w * w * (this.x - this.target) - 2 * this.damping * w * this.v) * h;
      this.x += this.v * h;
      left -= h;
    }
    return this.x;
  }
  /** Be there now. */
  set(value: number): void {
    this.x = this.target = value;
    this.v = 0;
  }
}

/** Something hanging from a point, free to swing two ways. */
export class Pendulum {
  /** Lean toward +x and toward +z, radians. */
  ax = 0;
  az = 0;
  vx = 0;
  vz = 0;
  constructor(
    /** Metres from the hook to the weight. */
    public length: number,
    /** How soon it comes to rest: per second. */
    public drag = 0.35,
    /** How much of the wind it feels. */
    public wind = 0,
    /** How hard the earth pulls. More of it makes a long thing swing like a small one. */
    public pull = 9.81,
  ) {}
  push(x: number, z: number): void {
    this.vx += x / this.length;
    this.vz += z / this.length;
  }
  step(dt: number, windX: number, windZ: number): void {
    const g = this.pull / this.length;
    let left = Math.min(dt, 0.1);
    while (left > 1e-6) {
      const h = Math.min(left, MAX_STEP);
      this.vx += (-g * Math.sin(this.ax) - this.drag * this.vx + (windX * this.wind) / this.length) * h;
      this.vz += (-g * Math.sin(this.az) - this.drag * this.vz + (windZ * this.wind) / this.length) * h;
      this.ax += this.vx * h;
      this.az += this.vz * h;
      left -= h;
    }
    // nothing in this house ever goes over the top
    const top = 1.1;
    if (Math.abs(this.ax) > top) {
      this.ax = Math.sign(this.ax) * top;
      this.vx *= -0.3;
    }
    if (Math.abs(this.az) > top) {
      this.az = Math.sign(this.az) * top;
      this.vz *= -0.3;
    }
  }
}

/** Slow, smooth, never repeating within a visit. -1..1 */
export function drift(t: number, seed: number): number {
  return (Math.sin(t * 1.0 + seed * 12.9) + Math.sin(t * 0.61 + seed * 78.2) * 0.8 + Math.sin(t * 1.73 + seed * 37.7) * 0.4) / 2.2;
}

/** A gust every now and then over a light breeze. -0.3..1 */
export function gust(t: number): number {
  const slow = Math.max(0, Math.sin(t * 0.23) * Math.sin(t * 0.091 + 1.3));
  return 0.25 * drift(t * 0.7, 0.3) + slow * slow * 0.9;
}

/**
 * How far the breeze takes a plant, at `h` metres above its root. Stiff at the
 * foot, loose at the top. The meadow's shader has the same lines (SWAY in
 * glsl.ts), so that what sits on a flower moves with it.
 */
export function sway(x: number, z: number, h: number, t: number, out: { x: number; z: number }): void {
  const k = (h * h) / (h + 2.5);
  const roll = Math.sin(t * 0.8 - x * 0.22 + z * 0.31); // one wave after the other through all of it
  const own = Math.sin(t * 1.9 + x * 1.7 + z * 2.3); // and each a little by itself
  out.x = k * (0.022 * roll + 0.011 * own);
  out.z = k * 0.010 * Math.sin(t * 1.3 + x * 0.9 - z * 1.1);
}

export const clamp = (x: number, a: number, b: number): number => (x < a ? a : x > b ? b : x);
export const mix = (a: number, b: number, t: number): number => a + (b - a) * t;
export const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
