/**
 * Two rooms ashore, as echoes: a lane between plastered walls, and a
 * hall: the arch over the street, the cave behind the shower, an empty
 * pool. How much of either there is belongs to the walls round him
 * (ashore.ts); this is only what they sound like.
 */
import type { Rand, Tape } from "./textures";

const RATE = 24000;
const floats = (n: number): Float32Array<ArrayBuffer> => new Float32Array(n);

/** As much sound comes back as `share` of what went in, from both sides together. */
function strong(ch: readonly Float32Array[], share: number): void {
  let e = 0;
  for (const d of ch) for (let i = 0; i < d.length; i++) e += d[i] * d[i];
  const k = Math.sqrt((share * ch.length) / (e + 1e-12));
  for (const d of ch) for (let i = 0; i < d.length; i++) d[i] *= k;
}

/** Two walls four metres apart: the same knock back and forth between them, each time a little duller, and a short blur from doors and sills. */
export function* makeLane(rand: Rand, seconds = 0.5): Generator<void, Tape> {
  const n = Math.floor(seconds * RATE);
  const ch = [floats(n), floats(n)];
  for (let c = 0; c < 2; c++) {
    const d = ch[c];
    // Each ear is nearer to one of the walls.
    let at = (c === 0 ? 0.0085 : 0.0132) * RATE;
    let g = 0.9;
    for (let k = 0; at < n - 40; k++) {
      const w = 1 + k * 1.6;
      for (let i = -Math.ceil(w * 2); i <= Math.ceil(w * 2); i++) {
        const j = Math.floor(at) + i;
        if (j >= 0 && j < n) d[j] += ((k % 2 ? -1 : 1) * g * Math.exp(-0.5 * (i / w) ** 2)) / w;
      }
      at += (k % 2 === c ? 0.0151 : 0.0083) * RATE * (0.94 + 0.12 * rand());
      g *= 0.8;
    }
    let lp = 0;
    for (let i = Math.floor(0.012 * RATE); i < n; i++) {
      const u = i / n;
      lp += (rand() * 2 - 1 - lp) * (0.5 * Math.exp(-3 * u) + 0.06);
      d[i] += 0.16 * lp * Math.min(1, (i / RATE - 0.012) / 0.02) * Math.exp(-7 * u);
      if (i % 3000 === 0) yield;
    }
    const off = Math.floor(RATE * 0.03);
    for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
  }
  yield;
  strong(ch, 0.2);
  return { rate: RATE, ch };
}

/** A room of stone: it thickens for an instant, then rings on for more than a second, the top going first. */
export function* makeHall(rand: Rand, seconds = 1.5): Generator<void, Tape> {
  const n = Math.floor(seconds * RATE);
  const ch = [floats(n), floats(n)];
  for (let c = 0; c < 2; c++) {
    const d = ch[c];
    let lp = 0;
    let lp2 = 0;
    const wait = Math.floor((0.006 + 0.0025 * c) * RATE);
    for (let i = wait; i < n; i++) {
      const u = (i - wait) / (n - wait);
      const k = 0.55 * Math.exp(-3.4 * u) + 0.05;
      const x = rand() * 2 - 1;
      lp += (x - lp) * k;
      // Rock keeps no bass to itself, but a small room has none to give.
      lp2 += (lp - lp2) * 0.03;
      d[i] = ((lp - lp2) / Math.sqrt(k)) * Math.min(1, (i - wait) / (0.012 * RATE)) * Math.exp(-6.6 * u);
      if (i % 3000 === 0) yield;
    }
    for (let q = 0; q < 9; q++) d[wait + Math.floor(rand() * 0.055 * RATE)] += (rand() < 0.5 ? -1 : 1) * (1.6 - 0.14 * q);
    const off = Math.floor(RATE * 0.05);
    for (let i = 0; i < off; i++) d[n - 1 - i] *= i / off;
  }
  yield;
  strong(ch, 0.42);
  return { rate: RATE, ch };
}
