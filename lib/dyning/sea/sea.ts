/**
 * The surface of the sea, for the board: where every bit of water is now.
 *
 * Water is named by where it rests (a, b): its place on a flat sea. At
 * time t it stands at a point of the world, and `at` says which. The board
 * is always on some bit of water, so its place is an (a, b) too, and it
 * can ride up a face, along the inside of a falling lip and out again
 * without the surface ever being asked for "the height at x, z", which in
 * a barrel has three answers.
 *
 * lib/dyning/sea/glsl.ts is this file for the GPU, line for line. Change
 * one, change the other: test/dyning/parity.test.ts holds the parts that
 * can be held without a GPU, and scripts/dyning/parity.mjs reads the real
 * shader back.
 */
import { readPlane, type World } from "./field";
import { profiles, readProfile, SIGMA_MAX } from "./profile";

export const TAU = Math.PI * 2;

/** The small seas that run under the big swell: [wavelength m, height m (half), heading degrees from north, clockwise]. */
export const CROSS_SEAS: readonly [number, number, number][] = [
  [94, 0.34, 24],
  [57, 0.2, -31],
  [35, 0.12, 48],
];

/** How each wave of the train compares to the full one. Sets of seven, never flat, never quite the same. */
export function setSize(k: number): number {
  const inSet = 0.5 + 0.5 * Math.cos((TAU * k) / 7);
  return 0.8 + 0.2 * inSet + 0.045 * Math.sin(k * 2.399) + 0.03 * Math.sin(k * 1.113 + 0.6);
}

/** Every wave breaks a little earlier or later along its length than the one before. */
export function breakWobble(k: number, x: number, z: number): number {
  return (
    0.16 * Math.sin(x * 0.021 + z * 0.013 + k * 2.1) + 0.1 * Math.sin(x * -0.037 + z * 0.044 + k * 4.7) + 0.06 * Math.sin(k * 3.3)
  );
}

export function smooth01(a: number, b: number, x: number): number {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
}

/** What `at` fills in. One object, reused: this runs thousands of times a frame. */
export type Water = {
  /** Where the water is, m. */
  x: number;
  y: number;
  z: number;
  /** Which wave of the train this water is nearest to. */
  k: number;
  /** Its place on that wave: >0 ahead of the crest, 0 the lip's tip, <0 behind. In widths W. */
  sigma: number;
  /** Metres ahead of the crest, at rest. */
  s: number;
  /** The wave's state here: see scripts/dyning/swell.py. */
  B: number;
  H: number;
  K: number;
  F: number;
  W: number;
  /** The way the wave runs, unit, and how fast, m/s. */
  nx: number;
  nz: number;
  c: number;
  depth: number;
  /** White water at this bit of the wave's own shape, 0..1. */
  foam: number;
};

export function makeWater(): Water {
  return { x: 0, y: 0, z: 0, k: 0, sigma: 0, s: 0, B: -1, H: 0, K: 0, F: 0, W: 1, nx: 0, nz: -1, c: 10, depth: 60, foam: 0 };
}

export type Sea = {
  readonly world: World;
  /** The water that rests at (a, b), at time t. */
  at(a: number, b: number, t: number, out: Water): Water;
  /** The wave's state at a place, without its shape: cheap, for steering, sound and spray. */
  state(a: number, b: number, t: number, out: Water): Water;
  /** One bit of a given wave's shape: its reach and height in shares of H. */
  shape(sigma: number, B: number, K: number, out: Float64Array): void;
  /** Water depth at rest, m (negative on land). */
  depth(x: number, z: number): number;
};

/** W, the width sigma is measured in: broad for a swell, the wave's own height where it breaks. */
export function widthOf(B: number, H: number, c: number, period: number): number {
  const swell = 0.145 * c * period;
  const steep = Math.max(0.9, H * 1.02);
  const t = B < 3 ? smooth01(-1, -0.12, B) : 1 - smooth01(3, 5, B);
  // A wave that has stood up is never wider than it was as a swell.
  return swell + (Math.min(swell, steep) - swell) * t;
}

/** 1 at the lip, 0 out on the face and the back: how far a bit of water goes by the crest's clock instead of its own. */
export function lipShare(s: number, H: number): number {
  return 1 - smooth01(0.4, 1.15, Math.abs(s) / Math.max(0.9, H * 1.02));
}

/** How hollow, once the wave is small: a knee-high lip throws nothing. */
export function hollowOf(K: number, H: number): number {
  return smooth01(0.28, 0.62, K) * smooth01(1.1, 2.4, H);
}

export function createSea(world: World): Sea {
  const { size, period } = world;
  const edge = size / 2;
  const tabs = profiles();
  const p0 = new Float64Array(4);
  const p1 = new Float64Array(4);
  const cross = CROSS_SEAS.map(([len, amp, deg]) => {
    const k = TAU / len;
    const r = (deg * Math.PI) / 180;
    return { k, amp, w: Math.sqrt(9.81 * k), dx: Math.sin(r), dz: -Math.cos(r) };
  });

  const shape = (sigma: number, B: number, K: number, out: Float64Array): void => {
    readProfile(tabs.plunge, sigma, B, p0);
    readProfile(tabs.spill, sigma, B, p1);
    for (let i = 0; i < 4; i++) out[i] = p1[i] + (p0[i] - p1[i]) * K;
  };

  const state = (a: number, b: number, t: number, out: Water): Water => {
    const T = readPlane(world.T, size, a, b);
    const gx = readPlane(world.gx, size, a, b);
    const gz = readPlane(world.gz, size, a, b);
    const g = Math.hypot(gx, gz) + 1e-6;
    out.nx = gx / g;
    out.nz = gz / g;
    out.c = g * 25;
    // Past the edge of the map the swell runs on, straight, at the edge's own speed.
    const ox = a - Math.min(edge, Math.max(-edge, a));
    const oz = b - Math.min(edge, Math.max(-edge, b));
    const tau = (t - T - (ox * out.nx + oz * out.nz) / out.c) / period;
    out.k = Math.floor(tau + 0.5);
    out.s = -(tau - out.k) * period * out.c;
    out.H = readPlane(world.H, size, a, b) * setSize(out.k);
    // A lip is one thing: all of it must be at the same moment of its fall,
    // or its inside passes through its outside. So near the crest the state
    // is read where the crest is, not where this bit of water rests.
    const lip = lipShare(out.s, out.H);
    const la = a - out.nx * out.s * lip;
    const lb = b - out.nz * out.s * lip;
    const B = readPlane(world.B, size, la, lb);
    // The wobble only moves a wave that is about to break or breaking.
    out.B = Math.min(5, Math.max(-1, B + breakWobble(out.k, la, lb) * smooth01(-0.75, -0.2, B) * (1 - smooth01(1.6, 3, B))));
    out.K = hollowOf(readPlane(world.K, size, a, b), out.H);
    out.F = readPlane(world.F, size, a, b);
    out.W = widthOf(out.B, out.H, out.c, period);
    out.sigma = out.s / out.W;
    out.depth = -readPlane(world.height, size, a, b);
    return out;
  };

  const sh = new Float64Array(4);
  const at = (a: number, b: number, t: number, out: Water): Water => {
    state(a, b, t, out);
    const sig = Math.max(-SIGMA_MAX, Math.min(SIGMA_MAX, out.sigma));
    shape(sig, out.B, out.K, sh);
    // Far from the crest the train is flat: ease out before the next wave's half begins.
    const reach = sh[0] * out.H;
    let x = a + out.nx * reach;
    let z = b + out.nz * reach;
    let y = sh[1] * out.H;
    // The cross seas die in the shallows and are ironed out on a standing face.
    const open = smooth01(1.5, 14, out.depth) * (1 - 0.65 * smooth01(-0.7, 0, out.B) * smooth01(3, 1.2, Math.abs(out.sigma)));
    if (open > 0.001) {
      for (const q of cross) {
        const ph = q.k * (q.dx * a + q.dz * b) - q.w * t;
        const A = q.amp * open;
        y += A * Math.cos(ph);
        const sn = A * Math.sin(ph);
        x -= q.dx * sn;
        z -= q.dz * sn;
      }
    }
    out.x = x;
    out.y = y;
    out.z = z;
    out.foam = sh[3];
    return out;
  };

  return { world, at, state, shape, depth: (x, z) => -readPlane(world.height, size, x, z) };
}
