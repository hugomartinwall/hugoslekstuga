/**
 * Chance and long sums, for everything that is worked out from the land:
 * the same seed gives the same island every time, and a sum that takes a
 * second is cut in pieces, so the page can draw in between.
 */

// ---------------------------------------------------------------- long sums

/**
 * Work that can be put down and picked up again: it yields every few
 * milliseconds. There is two or three seconds of it before the island
 * stands (more on a phone), and a loading picture that freezes for that
 * long looks broken.
 */
export type Work<T> = Generator<void, T, void>;

/** All of it now. */
export function atOnce<T>(w: Work<T>): T {
  for (;;) {
    const step = w.next();
    if (step.done) return step.value;
  }
}

/** A few milliseconds of it at a time, and a breath between: whatever lets the page draw. */
export async function inPieces<T>(w: Work<T>, breath: () => Promise<unknown>, ms = 8): Promise<T> {
  let from = performance.now();
  for (;;) {
    const step = w.next();
    if (step.done) return step.value;
    if (performance.now() - from < ms) continue;
    await breath();
    from = performance.now();
  }
}

// ---------------------------------------------------------------- noise

/** A small seeded generator (mulberry32): the island is the same island every time. */
export function dice(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const LATTICE = (() => {
  const r = dice(20261);
  const t = new Float32Array(65536);
  for (let i = 0; i < t.length; i++) t[i] = r() * 2 - 1;
  return t;
})();

/** Value noise, -1..1, smooth, one bump to the unit. `wrap` (a power of two) makes it repeat after that many. */
export function noise(x: number, y: number, wrap = 256): number {
  const xi = Math.floor(x);
  const yi = Math.floor(y);
  let u = x - xi;
  let v = y - yi;
  u = u * u * u * (u * (u * 6 - 15) + 10);
  v = v * v * v * (v * (v * 6 - 15) + 10);
  const m = wrap - 1;
  const x0 = xi & m;
  const x1 = (xi + 1) & m;
  const y0 = (yi & m) << 8;
  const y1 = ((yi + 1) & m) << 8;
  const a = LATTICE[y0 | x0];
  const b = LATTICE[y0 | x1];
  const c = LATTICE[y1 | x0];
  const d = LATTICE[y1 | x1];
  return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
}

/** Octaves of it, each half as big and half as strong. About -1..1, mostly within a half. */
export function fbm(x: number, y: number, octaves: number, wrap = 256): number {
  let s = 0;
  let amp = 0.5;
  let w = wrap;
  for (let o = 0; o < octaves; o++) {
    s += amp * noise(x, y, w);
    // Moved between octaves, or every one of them has a corner at the origin.
    x = x * 2 + 17;
    y = y * 2 + 43;
    w = Math.min(256, w * 2);
    amp *= 0.5;
  }
  return s / (1 - amp * 2) / 0.86;
}

export const ramp = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
