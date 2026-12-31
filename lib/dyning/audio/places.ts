/**
 * Where things are heard from, read once off the world file.
 *
 * The far surf is not a loop. The swell is a pure function of sea time
 * (sea/sea.ts), and the world file says when a crest reaches every place
 * and how it breaks there. So the ears know every spot where a lip comes
 * down, and when, for every wave of the train: each reef thunders when its
 * own wave lands on it, from its own direction, as late as sound is.
 * Watch the giant fall half a kilometre away and the boom comes a second
 * and a half after.
 *
 * A place nobody can see breaking is never heard breaking, and nobody has
 * to keep a list of breaks here: move a reef, bake again, and this follows.
 */
import { readPlane, type World } from "../sea/field";
import { breakWobble, setSize, smooth01 } from "../sea/sea";

/** m/s, warm air. */
export const SOUND = 345;
/** The line of falling lips is cut into bits this long, m. */
const CELL = 28;
/** The shore, more coarsely. */
const RIM = 48;

export type FarSurf = {
  /** How loud it is, as an amplitude, and where: -1 left to 1 right. */
  loud: number;
  pan: number;
  /** How far off most of it is, m: the further, the duller. */
  away: number;
  /** The way to the nearest water that is breaking now (east, south; unit), and how sure that is, 0..1. */
  toX: number;
  toZ: number;
  sure: number;
  /** The loudest lip that landed since the last look: its height, m (0: none), how far, which way, how hollow. */
  boom: number;
  boomAway: number;
  boomX: number;
  boomZ: number;
  boomHollow: number;
};

export type Shore = {
  /** Nearest dry land, m. */
  away: number;
  /** The way to the most of it (east, south; unit). */
  toX: number;
  toZ: number;
  /** 0 open sea, 1 land on every side: the crater, where everything rings. */
  walled: number;
  /** 0..1: a wave is running up the sand, or draining back off it, as loud as that is from here. */
  wash: number;
};

export type Places = {
  /** How many lips and how many bits of shore there are. */
  readonly lips: number;
  readonly rims: number;
  /** One of the lips, for a test: place, when a crest gets there, height, hollowness. */
  lip(i: number): { x: number; z: number; T: number; H: number; K: number };
  /** The surf of the whole island as heard at (x, z) at sea time t. `east`, `south` is the way the right ear points. */
  surf(t: number, x: number, z: number, east: number, south: number, out: FarSurf): void;
  shore(t: number, x: number, z: number, out: Shore): void;
  /** How far it is to the sea for somebody ashore, m: 0 out on the water. `out` is the way there (east, south; unit). */
  inland(x: number, z: number, out: { x: number; z: number }): number;
};

export const makeFarSurf = (): FarSurf => ({
  loud: 0,
  pan: 0,
  away: 500,
  toX: 0,
  toZ: 1,
  sure: 0,
  boom: 0,
  boomAway: 0,
  boomX: 0,
  boomZ: 0,
  boomHollow: 0,
});
export const makeShore = (): Shore => ({ away: 2000, toX: 0, toZ: -1, walled: 0, wash: 0 });

/** How loud a stretch of surf is, `s` seconds after its lip landed: the blow, the tumble, the long run in. */
function run(s: number): number {
  if (s < 0.3) return Math.max(0, s / 0.3);
  return 0.8 * Math.exp(-s / 1.9) + 0.2 * Math.exp(-s / 6);
}
/** The same for a small wave on sand: up it goes, and hisses back. */
const swash = (s: number): number => (s <= 0 ? 0 : (s / 1.5) * Math.exp(1 - s / 1.5));
const RUN_STEP = 0.1;
const RUN: readonly number[] = Array.from({ length: 200 }, (_, i) => run(i * RUN_STEP));

/** Seconds a lip takes from letting go to landing, as scripts/dyning/swell.py has it. */
const fallTime = (H: number): number => 1.25 * Math.sqrt((2 * 0.95 * Math.max(H, 0.4)) / 9.81);

export function createPlaces(world: World): Places {
  const work = readPlaces(world);
  let step = work.next();
  while (!step.done) step = work.next();
  return step.value;
}

/** The same, a few rows at a time: all at once it is a tenth of a second, and that is six pictures nobody gets to see. */
export function* readPlaces(world: World): Generator<void, Places> {
  const { size, period: P } = world;
  const half = size / 2;

  // ── Every spot where a lip comes down ────────────────────────────────
  // B crosses 1 there, growing along the way the wave runs. One spot is
  // kept for each square of the grid: the one nearest to B = 1.
  const found = new Map<number, { x: number; z: number; off: number }>();
  const across = Math.ceil(size / CELL);
  const nB = world.B.n;
  const dx = size / nB;
  for (let j = 2; j < nB - 2; j += 2) {
    if (j % 16 === 2) yield;
    for (let i = 2; i < nB - 2; i += 2) {
      const b = world.B.data[j * nB + i];
      if (b < 0.7 || b > 1.4) continue;
      const x = (i + 0.5) * dx - half;
      const z = (j + 0.5) * dx - half;
      if (readPlane(world.height, size, x, z) > -0.4) continue;
      const gx = readPlane(world.gx, size, x, z);
      const gz = readPlane(world.gz, size, x, z);
      const g = Math.hypot(gx, gz) + 1e-6;
      const step = 8 / g;
      const ahead = readPlane(world.B, size, x + gx * step, z + gz * step);
      const back = readPlane(world.B, size, x - gx * step, z - gz * step);
      if (ahead <= back) continue;
      const key = Math.floor((z + half) / CELL) * across + Math.floor((x + half) / CELL);
      const off = Math.abs(b - 1);
      const had = found.get(key);
      if (!had || off < had.off) found.set(key, { x, z, off });
    }
  }
  const spots = [...found.values()].filter((s) => readPlane(world.H, size, s.x, s.z) > 0.8);
  const n = spots.length;
  const X = new Float32Array(n);
  const Z = new Float32Array(n);
  const T = new Float32Array(n);
  const H = new Float32Array(n);
  const K = new Float32Array(n);
  /** The wave each one last heard, how big it was, and when it landed. */
  const wave = new Int32Array(n).fill(-1e6);
  const high = new Float32Array(n);
  const landed = new Float64Array(n);
  /** 1 once that landing has been heard. */
  const heard = new Uint8Array(n);
  spots.forEach((s, i) => {
    X[i] = s.x;
    Z[i] = s.z;
    T[i] = readPlane(world.T, size, s.x, s.z);
    H[i] = readPlane(world.H, size, s.x, s.z);
    K[i] = readPlane(world.K, size, s.x, s.z);
  });

  // ── The shore ────────────────────────────────────────────────────────
  const rimX: number[] = [];
  const rimZ: number[] = [];
  /** Where the sand goes under there, when a crest gets to it, s, and how much of it is left by then: 0..1. */
  const sandX: number[] = [];
  const sandZ: number[] = [];
  const sandT: number[] = [];
  const sandH: number[] = [];
  const cells = Math.floor(size / RIM);
  const ground = (x: number, z: number) => readPlane(world.height, size, x, z);
  const land = (i: number, j: number) => ground((i + 0.5) * RIM - half, (j + 0.5) * RIM - half) > 0.8;
  for (let j = 1; j < cells - 1; j++) {
    if (j % 8 === 1) yield;
    for (let i = 1; i < cells - 1; i++) {
      if (!land(i, j)) continue;
      if (land(i - 1, j) && land(i + 1, j) && land(i, j - 1) && land(i, j + 1)) continue;
      const x = (i + 0.5) * RIM - half;
      const z = (j + 0.5) * RIM - half;
      rimX.push(x);
      rimZ.push(z);
      // From dry land down to where it goes under, whichever way that is nearest.
      let least = 13;
      let at: [number, number] | null = null;
      for (const [ox, oz] of [
        [0, 8],
        [8, 0],
        [-8, 0],
        [0, -8],
      ]) {
        for (let q = 1; q < least; q++) {
          if (ground(x + ox * q, z + oz * q) > -0.5) continue;
          least = q;
          at = [x + ox * q, z + oz * q];
        }
      }
      if (!at) continue;
      sandX.push(at[0]);
      sandZ.push(at[1]);
      sandT.push(readPlane(world.T, size, at[0], at[1]));
      sandH.push(Math.min(1, readPlane(world.H, size, at[0], at[1]) / 0.6));
    }
  }

  /** The clock at the last look: a jump in it (a restart) is not thirty lips landing at once. */
  let last = Number.NaN;

  return {
    lips: n,
    rims: rimX.length,
    lip: (i) => ({ x: X[i], z: Z[i], T: T[i], H: H[i], K: K[i] }),

    surf(t, x, z, east, south, out) {
      let all = 0;
      let right = 0;
      let away = 0;
      let nx = 0;
      let nz = 0;
      let nw = 0;
      let best = 0;
      out.boom = 0;
      const fresh = t - last >= 0 && t - last < 1;
      last = t;
      for (let i = 0; i < n; i++) {
        const ex = X[i] - x;
        const ez = Z[i] - z;
        const d2 = ex * ex + ez * ez;
        const d = Math.sqrt(d2) + 1e-3;
        // What reaches the ear now left there a while ago.
        const then = t - d / SOUND;
        const k = Math.floor((then - T[i]) / P + 0.1);
        if (k !== wave[i]) {
          wave[i] = k;
          high[i] = H[i] * setSize(k);
          // The same wobble the water has: a wave that breaks early is heard early.
          landed[i] = T[i] + k * P - breakWobble(k, X[i], Z[i]) * fallTime(high[i]);
        }
        const since = then - landed[i];
        const h = high[i];
        // The last wave is still running in when the next one falls.
        const e = RUN[since < 0 ? Math.min(199, Math.floor((since + P) / RUN_STEP)) : Math.min(199, Math.floor(since / RUN_STEP))];
        const power = Math.pow(h, 2.2) * e * e;
        // The one at your shoulder is the near roar's business (hear.ts), not the far surf's.
        // Beyond a few hundred metres the air takes its share too, so the reef you are at outroars the rest.
        const far = (power * smooth01(35, 120, d) * Math.exp(-d / 420)) / ((d2 + 900) * (1 + d / 150));
        // Added up as it is, a whole coast of waves is one long hose: there is always some reef roaring.
        // An ear does not add, it follows the loudest. So the loud ones count for more than their share.
        const heeded = far * far;
        all += heeded;
        right += (heeded * (ex * east + ez * south)) / d;
        away += heeded * d;
        const near = power / ((d2 + 120) * (d2 + 120));
        nx += (near * ex) / d;
        nz += (near * ez) / d;
        nw += near;
        if (fresh && since >= 0 && since < 0.3 && !heard[i]) {
          const loud = (h * h) / (d + 12);
          if (loud > best) {
            best = loud;
            out.boom = h;
            out.boomAway = d;
            out.boomX = ex / d;
            out.boomZ = ez / d;
            out.boomHollow = K[i];
          }
        }
        heard[i] = since >= 0 ? 1 : 0;
      }
      out.loud = Math.sqrt(Math.sqrt(all));
      out.pan = all > 1e-30 ? right / all : 0;
      out.away = all > 1e-30 ? away / all : 800;
      const m = Math.hypot(nx, nz);
      if (m > 1e-15) {
        out.toX = nx / m;
        out.toZ = nz / m;
      }
      // Surf on both sides at once points nowhere.
      out.sure = nw > 1e-9 ? m / nw : 0;
    },

    shore(t, x, z, out) {
      let wash = 0;
      let near = 1e9;
      let sx = 0;
      let sz = 0;
      let ring = 0;
      for (let i = 0; i < rimX.length; i++) {
        const ex = rimX[i] - x;
        const ez = rimZ[i] - z;
        const d2 = ex * ex + ez * ez;
        if (d2 < near) near = d2;
        const w = 1 / (d2 + 900);
        sx += ex * w * w;
        sz += ez * w * w;
        // Which eighth of the compass it stands in, if it is close enough to answer.
        if (d2 < 240 * 240) ring |= 1 << ((ex > 0 ? 1 : 0) + (ez > 0 ? 2 : 0) + (Math.abs(ex) > Math.abs(ez) ? 4 : 0));
      }
      for (let i = 0; i < sandX.length; i++) {
        const d = Math.hypot(sandX[i] - x, sandZ[i] - z);
        if (d > 200) continue;
        const since = t - sandT[i];
        const s = since - Math.floor(since / P) * P;
        wash = Math.max(wash, (sandH[i] * swash(s)) / (1 + Math.pow(d / 28, 1.4)));
      }
      const m = Math.hypot(sx, sz);
      out.away = Math.max(0, Math.sqrt(near) - RIM / 2);
      if (m > 1e-15) {
        out.toX = sx / m;
        out.toZ = sz / m;
      }
      let sides = 0;
      for (let b = 0; b < 8; b++) if (ring & (1 << b)) sides++;
      out.walled = smooth01(5, 8, sides);
      out.wash = wash;
    },

    inland(x, z, out) {
      let near = 1e12;
      let sx = 0;
      let sz = 0;
      for (let i = 0; i < sandX.length; i++) {
        const ex = sandX[i] - x;
        const ez = sandZ[i] - z;
        const d2 = ex * ex + ez * ez;
        if (d2 < near) near = d2;
        // The nearest water counts for most, but a beach is not one spot.
        const w = 1 / (d2 + 400);
        sx += ex * w * w;
        sz += ez * w * w;
      }
      const m = Math.hypot(sx, sz);
      if (m > 1e-15) {
        out.x = sx / m;
        out.z = sz / m;
      }
      return ground(x, z) < 0.3 ? 0 : Math.sqrt(near);
    },
  };
}
