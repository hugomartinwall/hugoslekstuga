/**
 * Everything that flies: the veil the trade wind tears off a crest, the
 * drops a lip sheds, the burst where it lands, the tumbling front of the
 * white water, the breath of a closing tube, and what the board throws.
 *
 * Nothing here is told where to be. The wave is a pure function of time and
 * place, so the places that can ever break are found once, when the world
 * loads, and filed under the moment of the swell's period when a crest
 * crosses them. After that "where is a lip landing now?" is a look in a
 * drawer, for the whole map, and costs nothing where the sea is flat.
 *
 * All of it is one draw call: a pool of sprites sorted from far to near.
 * Sizes and speeds are in the wave's own terms, its height H and
 * sqrt(g H), so thirteen metres of water falls like thirteen metres: slowly.
 */
import * as THREE from "three";
import { readPlane } from "../sea/field";
import { makeWater, smooth01, type Sea } from "../sea/sea";
import type { Frame, QualityTier, V3 } from "../types";
import { AIR_GLSL, air } from "./light";
import { dice, noise } from "./seabed";

export type SprayBurst = "splash" | "lip" | "fall" | "float";

export type Spray = {
  readonly group: THREE.Group;
  update(frame: Frame): void;
  /**
   * One moment of spray at a place.
   *   splash  the board comes down, or a foot, a hand, all of him: size 0..1, how hard; dir its velocity, m/s
   *   lip     the lip comes down on someone: size the wave's height, m
   *   fall    someone goes under: size the wave's height, m
   *   float   a glass float is picked up: size 0..1
   */
  burst(kind: SprayBurst, pos: V3, size: number, dir?: V3): void;
  setQuality(q: QualityTier): void;
  dispose(): void;
  /** Sprites in the air now. */
  readonly count: number;
};

/** The most sprites in the air at once. */
export const SPRAY_BUDGET: Record<QualityTier, number> = { high: 6000, medium: 3000, low: 1200 };
const MOST = SPRAY_BUDGET.high;

const G = 9.81;
/** The trade wind, out of the north-east, m/s. */
export const WIND: V3 = [-4.95, 0, 4.95];
const WIND_SPEED = Math.hypot(WIND[0], WIND[2]);

// ---------------------------------------------------------------- the kinds

const VEIL = 0;
const DROP = 1;
const SHEET = 2;
const PUFF = 3;
const MIST = 4;
const BOIL = 5;
/** Mist with the air of a whole tube behind it: it keeps its speed. */
const BREATH = 6;
/** What a wave throws where a board throws a sheet: spikes of drops. */
const SPIKE = 7;
/** Air the wave has beaten into the sea: seen by an eye under water, and by no other. */
const BUBBLES = 8;
/** What pours off the edge of a lip: strands of it, and heavy drops. One stands right under them. Their pictures are those after `LIP`, before `HIGH`. */
const STRAND = 9;
const BEAD = 10;
/** Air in the sea again, but so fine that it is only a paleness in the water. */
const FIZZ = 11;
/** White water on its way up, high over the lumps. */
const PLUME = 12;
const LIP = 15;
const HIGH = 20;

type Kind = {
  /** How fast the air takes over its speed, per s. */
  drag: number;
  /** Share of gravity it feels. */
  fall: number;
  /** Share of the wind it ends up with. */
  wind: number;
  /** How much it is stirred, m/s2. */
  stir: number;
  /** Drawn out along its flight by this many seconds of it, at most so many times its size. */
  streak: number;
  longest: number;
  /** Seconds to appear. */
  rise: number;
  /** How far its edge is eaten away by the end, 0..1. */
  erode: number;
  /** 0 a haze the light goes through, 1 white water. */
  body: number;
  /** How many times its size it gains over its life. */
  swell: number;
  /** Seconds between looks at the water under it. */
  look: number;
  /** Which pictures of the sheet it may wear. */
  cells: readonly number[];
};

const KINDS: readonly Kind[] = [
  { drag: 1.9, fall: 0.08, wind: 1.05, stir: 2.4, streak: 0.16, longest: 1.3, rise: 0.14, erode: 0.35, body: 0.12, swell: 1.9, look: 0.5, cells: [13, 14, 15] },
  { drag: 0.3, fall: 1, wind: 0.3, stir: 0.4, streak: 0.05, longest: 2.2, rise: 0.02, erode: 0.7, body: 0.4, swell: 1.7, look: 0.26, cells: [6, 7, 8] },
  { drag: 0.4, fall: 1, wind: 0.3, stir: 0.6, streak: 0.05, longest: 0.9, rise: 0.04, erode: 0.72, body: 0.7, swell: 1.3, look: 0.26, cells: [9, 10] },
  { drag: 0.55, fall: 0.8, wind: 0.8, stir: 1.4, streak: 0, longest: 0, rise: 0.06, erode: 0.62, body: 1, swell: 1.3, look: 0.32, cells: [0, 1, 2] },
  { drag: 1.3, fall: 0.03, wind: 1, stir: 1.6, streak: 0, longest: 0, rise: 0.25, erode: 0.2, body: 0.15, swell: 1.7, look: 0.6, cells: [3, 4, 5] },
  { drag: 0.4, fall: 0.9, wind: 0.5, stir: 1, streak: 0, longest: 0, rise: 0.06, erode: 0.62, body: 1, swell: 0.8, look: 0.32, cells: [0, 1, 2] },
  { drag: 0.3, fall: 0.03, wind: 1, stir: 2.4, streak: 0.15, longest: 3.2, rise: 0.1, erode: 0.3, body: 0.15, swell: 2.2, look: 0.15, cells: [13, 14, 4, 15] },
  { drag: 0.4, fall: 1, wind: 0.3, stir: 0.6, streak: 0.06, longest: 1.5, rise: 0.04, erode: 0.7, body: 0.7, swell: 1.3, look: 0.26, cells: [11, 12] },
  { drag: 2.4, fall: -0.06, wind: 0, stir: 6, streak: 0, longest: 0, rise: 0.05, erode: 0.7, body: 1, swell: 1.5, look: 0.16, cells: [0, 1, 2] },
  { drag: 0.4, fall: 1, wind: 0.3, stir: 0.6, streak: 0.05, longest: 0.9, rise: 0.04, erode: 0.72, body: 0.7, swell: 1.3, look: 0.26, cells: [16, 17] },
  { drag: 0.3, fall: 1, wind: 0.3, stir: 0.4, streak: 0.05, longest: 2.2, rise: 0.02, erode: 0.7, body: 0.4, swell: 1.7, look: 0.26, cells: [18, 19] },
  { drag: 2.4, fall: -0.04, wind: 0, stir: 6, streak: 0, longest: 0, rise: 0.08, erode: 0.2, body: 0.15, swell: 1.2, look: 0.16, cells: [3, 4, 5] },
  { drag: 0.55, fall: 0.8, wind: 0.8, stir: 1.4, streak: 0, longest: 0, rise: 0.06, erode: 0.7, body: 1, swell: 1.3, look: 0.32, cells: [20, 21, 22, 23, 24] },
];

// ---------------------------------------------------------------- the pictures

const CELL = 128;
const COLS = 5;
const ROWS = 5;

/** One picture: how much water, and how far it stands out towards the eye. */
type Tile = { d: Float32Array; h: Float32Array };
const tile = (): Tile => ({ d: new Float32Array(CELL * CELL), h: new Float32Array(CELL * CELL) });
const step01 = (a: number, b: number, x: number): number => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)));
  return t * t * (3 - 2 * t);
};
/** Pixel to -1..1, and back. */
const unit = (k: number): number => ((k + 0.5) / CELL) * 2 - 1;
const pixel = (x: number): number => Math.min(CELL - 1, Math.max(0, Math.floor(((x + 1) / 2) * CELL)));

/** Puts one billow down: where, how far towards the eye, how big. */
type Heap = (x: number, y: number, z: number, rad: number) => void;
/**
 * White water: billows, small ones on big ones, whose edge is not an edge at
 * all but water coming apart into grains. `pile` says where they lie.
 */
function billows(sx: number, sy: number, pile: (heap: Heap) => void): Tile {
  const out = tile();
  const sum = new Float32Array(CELL * CELL);
  pile((x, y, z, rad) => {
    const wide = rad * 1.5;
    for (let j = pixel(y - wide); j <= pixel(y + wide); j++)
      for (let k = pixel(x - wide); k <= pixel(x + wide); k++) {
        const u = unit(k) - x;
        const v = unit(j) - y;
        const q = (u * u + v * v) / (rad * rad);
        // A soft dome: heaps run into each other instead of touching like balls.
        if (q < 2.2) sum[j * CELL + k] += Math.exp((z + rad * (1 - q)) * 10);
      }
  });
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      const x = unit(k);
      const y = unit(j);
      // Look it up a little to the side, by noise: no billow is round.
      const wx = x + 0.13 * noise(x * 2.6 + sx, y * 2.6 + sy) + 0.05 * noise(x * 7 + sx, y * 7 + sy);
      const wy = y + 0.13 * noise(x * 2.6 + sy, y * 2.6 + sx) + 0.05 * noise(x * 7 + sy, y * 7 + sx);
      const s = sum[pixel(wy) * CELL + pixel(wx)];
      const h = s > 0 ? Math.log(s + 0.02) / 10 : -0.39;
      const fine = 1 - Math.abs(noise(x * 9 + sx, y * 9 + sy)) * 1.3;
      const grain = 0.5 * noise(x * 24 + sy, y * 24 + sx) + 0.65 * noise(x * 58 + sx, y * 58 + sy);
      out.h[i] = Math.max(-0.1, h) + 0.016 * fine + 0.007 * grain;
      const body = step01(-0.2, 0.46, h);
      const edge = 1 - Math.abs(body * 2 - 1);
      out.d[i] = Math.min(1, Math.max(0, body * (0.82 + 0.18 * fine + 0.12 * grain) + edge * grain * 0.75)) * step01(1, 0.8, Math.sqrt(x * x + y * y));
    }
  return out;
}

/** A lump of it, as it lies on the front of the white water. */
function puff(seed: number): Tile {
  const r = dice(seed);
  return billows(r() * 200, r() * 200, (heap) => {
    heap(0, 0, 0, 0.5);
    for (let i = 0; i < 8; i++) {
      const a = ((i + r() * 0.9) / 8) * 6.283;
      const d = 0.24 + 0.2 * r();
      heap(Math.cos(a) * d, Math.sin(a) * d, -0.02 - 0.06 * r(), 0.24 + 0.14 * r());
    }
    for (let i = 0; i < 22; i++) {
      const a = r() * 6.283;
      const d = 0.6 * Math.sqrt(r());
      heap(Math.cos(a) * d, Math.sin(a) * d, 0.24 * (1 - d) - 0.05 + 0.1 * r(), 0.1 + 0.12 * r());
    }
  });
}

/**
 * The same water when it has been thrown: a lump of it in the air is a ball of
 * wool. It is a plume, narrow where it comes from (left) and wide where it is
 * going, and there it comes apart, in fingers, and the fingers in drops.
 */
function plume(seed: number): Tile {
  const r = dice(seed);
  const bend = (r() - 0.5) * 0.6;
  const at = (x: number): number => bend * ((x + 0.5) * (x + 0.5) - 0.3);
  const out = billows(r() * 200, r() * 200, (heap) => {
    for (let i = 0; i < 8; i++) {
      const u = i / 7;
      const x = -0.74 + 0.78 * u;
      heap(x, at(x) + (r() - 0.5) * 0.24 * (0.4 + u), 0.02 * r(), 0.17 + 0.2 * u * (0.7 + 0.6 * r()));
    }
    for (let q = 0; q < 9; q++) {
      const from = -0.35 + 0.45 * r();
      const way = ((q + r()) / 4.5 - 1) * 1.05;
      const long = (0.4 + 0.62 * r()) * (1 - 0.25 * Math.abs(way));
      const thick = 0.11 + 0.08 * r();
      for (let u = 0; u < 1; u += 0.13) heap(from + Math.cos(way) * long * u, at(from) + Math.sin(way) * long * u + 0.06 * noise(u * 4 + q * 9, seed), 0.13 - 0.13 * u, thick * (1 - 0.72 * u));
    }
    for (let i = 0; i < 16; i++) {
      const u = r();
      const x = -0.66 + 0.85 * u;
      heap(x, at(x) + (r() + r() - 1) * (0.12 + 0.24 * u), 0.05 + 0.1 * r(), 0.07 + 0.08 * r());
    }
  });
  for (let q = 0; q < 210; q++) {
    const u = r() ** 0.7;
    const x = -0.7 + 1.6 * u;
    const y = at(Math.min(x, 0.5)) + (r() + r() - 1) * (0.26 + 0.62 * u);
    if (Math.hypot(x, y) < 0.95) bead(out, x, y, 0.005 + 0.017 * r() ** 5, 1.3 + 1.4 * r(), (0.35 + 0.65 * r()) * Math.min(1, 0.4 + u));
  }
  return out;
}

/** What is left hanging: soft, uneven, no edge anywhere. */
function haze(seed: number): Tile {
  const r = dice(seed);
  const out = tile();
  const sx = r() * 200;
  const sy = r() * 200;
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      const x = unit(k);
      const y = unit(j);
      const wx = x + 0.2 * noise(x * 1.8 + sx, y * 1.8 + sy);
      const wy = y + 0.2 * noise(x * 1.8 + sy, y * 1.8 + sx + 9);
      const n = 0.5 + 0.55 * noise(wx * 2.6 + sx, wy * 2.6 + sy) + 0.32 * noise(wx * 5.6 + sx, wy * 5.6 + sy) + 0.17 * noise(wx * 12 + sx, wy * 12 + sy) + 0.12 * noise(wx * 40 + sx, wy * 40 + sy);
      const q = wx * wx + wy * wy;
      out.d[i] = Math.min(1, Math.max(0, Math.exp(-2.8 * q) * step01(1, 0.55, Math.sqrt(x * x + y * y)) * (0.18 + 1.05 * n)));
      out.h[i] = 0.42 * Math.exp(-1.6 * q) + 0.05 * n;
    }
  return out;
}

/** Spindrift: a sheet of fine hairs drawn out along the wind (the picture's x), torn off short here and long there, and all of it grains. */
function silk(seed: number): Tile {
  const r = dice(seed);
  const out = tile();
  const sx = r() * 200;
  for (let q = 0; q < 170; q++) {
    const y0 = (r() * 2 - 1) * 0.84;
    const thick = step01(0.88, 0.3, Math.abs(y0)) * Math.max(0.1, 0.7 + 0.9 * noise(y0 * 3.2 + sx, 4));
    const tilt = y0 * 0.12 + (r() - 0.5) * 0.12;
    const bend = (r() - 0.5) * 0.1;
    const w = 0.009 + 0.016 * r() * r();
    const from = -0.95 + 0.8 * r() * r();
    const to = Math.min(0.95, from + 0.5 + 1.4 * r() * (0.75 + 0.5 * noise(y0 * 2.3 + sx, 9)));
    const a = (0.07 + 0.2 * r() * r()) * thick;
    for (let k = pixel(from); k <= pixel(to); k++) {
      const x = unit(k);
      const e = step01(from, from + 0.22, x) * step01(to, from + 0.2, x) * a * (0.7 + 0.5 * noise(x * 6 + q * 3.1, q * 5.7));
      if (e <= 0) continue;
      const y = y0 + tilt * (x + 0.9) + bend * x * x + 0.025 * noise(x * 3 + sx, q * 1.7);
      for (let j = pixel(y - w * 2.4); j <= pixel(y + w * 2.4); j++) {
        const v = (unit(j) - y) / w;
        out.d[j * CELL + k] += e * Math.exp(-v * v);
      }
    }
  }
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      const x = unit(k);
      const y = unit(j);
      // Its own edges are as torn as it is.
      const u = x + 0.3 * noise(y * 3.1 + sx, 7) + 0.1 * noise(y * 11 + sx, 3);
      const v = Math.abs(y + 0.16 * noise(x * 2.1 + sx, 21));
      const film = 0.62 * step01(-0.95, -0.25, u) * step01(0.95, -0.35, u) * step01(0.88, 0.05, v) * Math.max(0, 0.62 + 0.75 * noise(x * 1.7 + sx, y * 3.6) + 0.4 * noise(x * 3.5 + sx, y * 13) + 0.2 * noise(x * 7 + sx, y * 34));
      // It is drops, however fine. Askew, or the noise shows its squares.
      const grain = Math.max(0, 0.85 + 0.7 * noise(x * 7 + y * 9 + sx, y * 15 - x * 3) + 0.6 * noise(x * 11 - y * 14 + sx, y * 19 + x * 5) + 0.45 * noise(x * 22 + y * 17, y * 26 - x * 9 + sx));
      const s = (out.d[i] + film) * grain;
      out.d[i] = (1 - Math.exp(-s)) * step01(1, 0.8, Math.abs(y)) * step01(1, 0.9, Math.abs(x));
      out.h[i] = 0.3 * (1 - y * y) + 0.04 * s;
    }
  return out;
}

/** One drop, longer than wide: they are always going somewhere. */
function bead(t: Tile, x: number, y: number, rad: number, long: number, much: number): void {
  const w = Math.max(rad, 0.9 / CELL);
  for (let j = pixel(y - w * 1.7); j <= pixel(y + w * 1.7); j++)
    for (let k = pixel(x - w * long * 1.7); k <= pixel(x + w * long * 1.7); k++) {
      const u = (unit(k) - x) / long;
      const v = unit(j) - y;
      const e = Math.sqrt(u * u + v * v) / w;
      const d = step01(1.6, 0.2, e) * much;
      const i = j * CELL + k;
      if (d > t.d[i]) {
        t.d[i] = d;
        t.h[i] = 0.1 + Math.sqrt(Math.max(0, 1 - e * e * 0.5)) * w;
      }
    }
}

/**
 * Fine spray. Water comes apart in strings, and the strings in drops: they
 * hang in rows and swarms with air between them, a few that one could count
 * and very many that are only dust. Spread evenly over a disc they would be
 * confetti. `heavy0`: so many times as big, and as many fewer.
 */
function drops(seed: number, heavy0 = 1): Tile {
  const r = dice(seed);
  const out = tile();
  for (let q = 0; q < 34 / heavy0; q++) {
    // One string: where it hangs, how it bends, how far it has come apart.
    const a = r() * 6.283;
    const d = 0.62 * Math.sqrt(r());
    const x0 = Math.cos(a) * d;
    const y0 = Math.sin(a) * d * 0.9;
    const lean = (r() - 0.5) * 1.1;
    const bend = (r() - 0.5) * 1.4;
    const long = 0.1 + 0.34 * r();
    const loose = 0.015 + 0.11 * r() * r();
    const heavy = r() ** 3;
    for (let b = 0, many = 10 + 46 * r(); b < many; b++) {
      const u = (r() + r() - 1) * long;
      const x = x0 + u;
      const y = y0 + lean * u + bend * u * u + (r() + r() - 1) * loose;
      if (Math.hypot(x, y) < 0.92) bead(out, x, y, (0.005 + (0.008 + 0.018 * heavy) * r() ** 4) * heavy0, 1.2 + 1.3 * r(), 0.35 + 0.65 * r());
    }
  }
  for (let q = 0; q < 620 / heavy0; q++) {
    const a = r() * 6.283;
    const d = 0.9 * r() ** 0.8;
    bead(out, Math.cos(a) * d, Math.sin(a) * d * 0.92, 0.004, 1.4, 0.16 + 0.4 * r() * r());
  }
  return out;
}

/**
 * Water torn as it leaves a rail, seen from close by. It starts as a film
 * (left), the film opens in holes, what is left between the holes is threads,
 * and the threads end in drops. It fans out: it all comes from one place
 * behind it.
 */
function torn(seed: number): Tile {
  const r = dice(seed);
  const out = tile();
  const sx = r() * 200;
  const sy = r() * 200;
  const lean = (r() - 0.5) * 0.3;
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      const x = unit(k);
      const y = unit(j);
      const wx = x + 0.09 * noise(x * 2.1 + sx, y * 2.1 + sy);
      const wy = y + 0.07 * noise(x * 2.1 + sy, y * 2.1 + sx) + 0.018 * noise(x * 8 + sx, y * 8 + sy) - lean * (x + 1) * 0.5;
      const u = Math.min(1, Math.max(0, (wx + 1) / 2));
      // Across the fan, -1..1 where it is whole; it opens as it goes.
      const a = (wy * 2.7) / (wx + 2.2);
      const rag = 0.4 * noise(wx * 2.6 + sx, 3 + a) + 0.2 * noise(wx * 7 + sx, a * 4);
      const reach = u + 0.42 * noise(a * 3.4 + sy, 8) + 0.24 * noise(a * 11 + sy, 2);
      const whole = step01(1, 0.45, Math.abs(a) + rag * 0.7) * step01(0, 0.2, u + 0.12 * rag) * step01(1.05, 0.5, reach) * step01(0.97, 0.72, Math.abs(y)) * step01(0.97, 0.7, Math.abs(x));
      if (whole <= 0) continue;
      // Threads along the flight, finer and further apart as they go; a few still hold hands near the root.
      const along = 1 - Math.abs(noise(a * 6.8 + sx, wx * 0.9 + sy)) * (1.5 + 2.6 * u) - Math.max(0, noise(wx * 5 + sy, a * 9 + sx)) * (0.3 + 1.2 * u);
      const fine = 1 - Math.abs(noise(a * 15 + sy, wx * 1.6 + sx)) * (2.1 + 2.4 * u) - Math.max(0, noise(wx * 7 + sx, a * 14 + sy)) * 1.3 * u;
      const cross = 1 - Math.abs(noise(a * 4.1 + wx * 2.2 + sy, wx * 3.8 - a * 2 + sx)) * (2.6 + 9 * u);
      const net = Math.max(step01(0.15, 0.95, along), 0.7 * step01(0.2, 1, fine), 0.6 * step01(0.3, 1, cross));
      const film = (1 - u) ** 1.4 * (0.62 + 0.7 * noise(wx * 4 + sy, a * 6 + sx));
      const bits = 0.86 + 0.4 * noise(x * 14 + sx, y * 21 + sy) + 0.34 * noise(x * 27 + sy, y * 41 + sx);
      out.d[i] = Math.min(1, Math.max(0, (net * (1 - 0.35 * u) + film * 0.5) * bits)) * whole;
      out.h[i] = 0.1 + 0.02 * net + 0.05 * film;
    }
  for (let q = 0; q < 420; q++) {
    const u = 0.25 + 0.75 * r() ** 0.7;
    const x = u * 2 - 1;
    const y = (((r() + r() - 1) * (x + 2.2)) / 2.7) * 1.1 + lean * u;
    const big = r();
    if (Math.abs(y) < 0.92 && x < 0.95) bead(out, x, y, 0.004 + 0.02 * big ** 9, 1.4 + 1.6 * r(), (0.25 + 0.75 * big * big) * (0.4 + 0.6 * u));
  }
  return out;
}

/**
 * What a wave throws up, seen from further off: spikes of it, each a crowd of
 * drops so thick at its root that it is white, and at its tip so thin that one
 * could count them.
 */
function spikes(seed: number): Tile {
  const r = dice(seed);
  const out = tile();
  const sx = r() * 200;
  const sy = r() * 200;
  const thick = new Float32Array(CELL * CELL);
  for (let q = 0; q < 8; q++) {
    // They fan out of one place behind the picture, a few of them much further than the rest.
    const a = ((q + 0.9 * r()) / 4 - 1) * 0.46;
    const end = r() < 0.45 ? 0.45 + 0.4 * r() : -0.35 + 0.75 * r();
    const w0 = 0.024 + 0.042 * r();
    const bend = (r() - 0.5) * 0.24;
    const at = (x: number): number => a * (x + 2) * 0.75 + bend * (x + 1) * (x + 1) * 0.3;
    const u0 = r() * 40;
    for (let k = 0; k <= pixel(end); k++) {
      const x = unit(k);
      const u = (x + 1) / (end + 1);
      const y = at(x);
      const w = w0 * (1.3 - 0.95 * u) * (1 + 0.7 * noise(x * 6 + u0, 1.7));
      const m = step01(1, 0.45, u) * step01(-1, -0.2, x) * (0.82 + 0.6 * noise(x * 9 + u0, 5.1));
      for (let j = pixel(y - w * 3.6); j <= pixel(y + w * 3.6); j++) {
        const v = (unit(j) - y) / w;
        thick[j * CELL + k] += m * (0.85 * Math.exp(-v * v) + 0.32 * Math.exp(-v * v * 0.25));
      }
    }
    // Drops along it: the further out the fewer, the freer, and now and then a big one.
    for (let b = 0; b < 70; b++) {
      const u = 0.2 + r() ** 0.9;
      const x = -1 + u * (end + 1);
      const y = at(x) + (r() + r() - 1) * (0.03 + 0.17 * u * u);
      if (x < 0.94 && Math.abs(y) < 0.92) bead(out, x, y, 0.0045 + 0.019 * r() ** 9, 1.3 + 1.5 * r(), (0.3 + 0.7 * r()) * Math.min(1, 0.35 + u));
    }
  }
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      // Where many of them run together it is still drops, and not a lump.
      const s = Math.min(0.82, thick[i]);
      if (s <= 0.02) continue;
      const x = unit(k);
      const y = unit(j);
      // The thinner the crowd, the more one sees through it, drop by drop.
      const grain = 0.5 + 0.5 * noise(x * 13 + sx, y * 25 + sy) + 0.42 * noise(x * 29 + sy, y * 52 + sx) + 0.3 * noise(x * 61 + sx, y * 63 + sy);
      const d = step01(-0.05, 0.6, s - 0.8 * Math.max(0, grain)) * step01(0.96, 0.7, Math.abs(y));
      if (d <= out.d[i]) continue;
      out.d[i] = d;
      out.h[i] = 0.1 + 0.05 * s + 0.016 * grain;
    }
  return out;
}

/** Water that pours off an edge: a film at the root (left), fingers reaching out of it, and the drops they break into. */
function strands(seed: number): Tile {
  const r = dice(seed);
  const out = tile();
  const sx = r() * 200;
  const ink = (i: number, d: number, h: number): void => {
    if (d <= out.d[i]) return;
    out.d[i] = d;
    out.h[i] = h;
  };
  for (let q = 0; q < 13; q++) {
    // They all come from one place behind the picture, so they fan.
    const a = (r() + r() - 1) * 0.42;
    const from = -0.95 + 0.5 * r() * r();
    const end = Math.min(0.9, from + 0.5 + 1.3 * r() * r());
    const bend = (r() - 0.5) * 0.34;
    const w0 = 0.012 + 0.05 * r() * r();
    const beat = 14 + 16 * r();
    const ink0 = 0.7 + 0.3 * r();
    const at = (x: number): number => a * (x + 1.9) * 0.62 + bend * (x + 0.9) * (x + 0.9) * 0.3 + 0.035 * noise(x * 4 + sx, q * 3.3);
    for (let k = pixel(from); k <= pixel(end); k++) {
      const x = unit(k);
      const u = (x - from) / (end - from);
      const y = at(x);
      // It necks between the drops it is about to be.
      const w = w0 * (1 - 0.55 * u) * (1 + 0.95 * u * Math.sin(x * beat + q * 2)) + 0.005;
      const m = step01(0, 0.28, u) * step01(1, 0.9, u) * ink0;
      for (let j = pixel(y - w * 1.7); j <= pixel(y + w * 1.7); j++) {
        const v = Math.abs(unit(j) - y) / w;
        ink(j * CELL + k, step01(1.65, 0.25, v) * m, 0.1 + Math.sqrt(Math.max(0, 1 - v * v * 0.4)) * w);
      }
    }
    for (let b = 0; b < 12; b++) {
      const x = end - 0.15 + r() * (1.05 - end);
      const y = at(Math.min(x, 0.95)) + (r() - 0.5) * 0.3 * r();
      if (x < 0.95 && Math.abs(y) < 0.93) bead(out, x, y, 0.006 + 0.02 * r() ** 3, 1.3 + 1.2 * r(), 0.5 + 0.5 * r());
    }
  }
  // Dust of it all around, and the film between the fingers, full of holes.
  for (let q = 0; q < 320; q++) {
    const x = -0.7 + 1.6 * r();
    const y = (r() + r() - 1) * (0.3 + 0.35 * (x + 0.7));
    if (Math.abs(y) < 0.93) bead(out, x, y, 0.007, 1.5, 0.3 + 0.45 * r());
  }
  for (let j = 0, i = 0; j < CELL; j++)
    for (let k = 0; k < CELL; k++, i++) {
      const x = unit(k);
      const y = unit(j);
      const u = (x + 1) / 2;
      const wide = 0.16 + 0.42 * u + 0.12 * noise(x * 5 + sx, y * 3);
      const hole = 1 - Math.abs(noise(x * 2.6 + sx, y * 6 + sx)) * 1.5 - Math.abs(noise(x * 7 + sx, y * 15)) * 0.5;
      const film = step01(wide, wide * 0.3, Math.abs(y)) * step01(0.02, 0.3, u) * step01(0.8, 0.3, u) * step01(u * 1.2 - 0.05, u * 1.2 + 0.5, hole);
      ink(i, film * 0.75, 0.09 + 0.05 * hole);
    }
  return out;
}

/**
 * All the pictures on one sheet: red and green the way the surface faces,
 * blue how open it is (dark in the creases), alpha how much water there is.
 */
export function drawAtlas(): Uint8Array<ArrayBuffer> {
  return (sheet ??= draw());
}
/** Drawn once and kept: it is the same every time, and the page may open the game more than once. */
let sheet: Uint8Array<ArrayBuffer> | null = null;
function draw(): Uint8Array<ArrayBuffer> {
  const tiles = [puff(11), puff(29), puff(63), haze(5), haze(90), haze(37), drops(3), drops(8), drops(21), torn(41), torn(77), spikes(108), spikes(162), silk(23), silk(71), silk(131), strands(41), strands(108), drops(33, 1.8), drops(57, 1.8), plume(5), plume(17), plume(44), plume(68), plume(93)];
  const w = CELL * COLS;
  const data = new Uint8Array(w * CELL * ROWS * 4);
  const soft = new Float32Array(CELL * CELL);
  const row = new Float32Array(CELL * CELL);
  tiles.forEach((t, q) => {
    const { d, h } = t;
    // A blurred copy of the height tells a crease from a bump.
    const R = 7;
    for (let j = 0; j < CELL; j++) {
      let s = 0;
      for (let k = -R; k < CELL; k++) {
        if (k + R < CELL) s += h[j * CELL + k + R];
        if (k - R - 1 >= 0) s -= h[j * CELL + k - R - 1];
        if (k >= 0) row[j * CELL + k] = s / (2 * R + 1);
      }
    }
    for (let k = 0; k < CELL; k++) {
      let s = 0;
      for (let j = -R; j < CELL; j++) {
        if (j + R < CELL) s += row[(j + R) * CELL + k];
        if (j - R - 1 >= 0) s -= row[(j - R - 1) * CELL + k];
        if (j >= 0) soft[j * CELL + k] = s / (2 * R + 1);
      }
    }
    const ox = (q % COLS) * CELL;
    const oy = Math.floor(q / COLS) * CELL;
    for (let j = 0; j < CELL; j++)
      for (let k = 0; k < CELL; k++) {
        const i = j * CELL + k;
        const l = h[k > 0 ? i - 1 : i];
        const e = h[k < CELL - 1 ? i + 1 : i];
        const u = h[j > 0 ? i - CELL : i];
        const n = h[j < CELL - 1 ? i + CELL : i];
        // A little of a ball's own roundness under the bumps, so a heap of these is lit like one thing.
        let nx = ((l - e) * CELL) / 4 + unit(k) * 0.55;
        let ny = ((u - n) * CELL) / 4 + unit(j) * 0.55;
        const m = Math.sqrt(nx * nx + ny * ny + 1.15 * 1.15);
        nx /= m;
        ny /= m;
        const o = ((oy + j) * w + ox + k) * 4;
        data[o] = Math.round((nx * 0.5 + 0.5) * 255);
        data[o + 1] = Math.round((ny * 0.5 + 0.5) * 255);
        data[o + 2] = Math.round(Math.min(1, Math.max(0, 0.62 + (h[i] - soft[i]) * 4.2)) * 255);
        // A clear rim, so the small copies of the sheet never bleed into each other.
        const rim = Math.min(j, k, CELL - 1 - j, CELL - 1 - k);
        data[o + 3] = Math.round(Math.min(1, Math.max(0, d[i])) * Math.min(1, rim / 3) * 255);
      }
  });
  return data;
}

/** So many outlines of each picture, one inside the other. Number q goes round all that is at least STRONG (q / LEVELS)^2 strong. */
const LEVELS = 8;
const STRONG = 0.7;
/**
 * The outline of every picture: eight straight edges round the water in it.
 * More than half of a square round a cloud is air, and near the eye one cloud
 * is as large as the screen: a phone would draw nothing, dozens deep, and have
 * no time left for the wave. And a cloud that is being eaten away gets smaller.
 *
 * A row for each picture, and in it two texels for each level: how far it
 * reaches to the right, up, left and down, and how far in the directions that
 * lie between these, each -1.5..1.5 in half sizes of the picture.
 */
export function drawOutlines(): Uint8Array<ArrayBuffer> {
  return (outlines ??= trace());
}
let outlines: Uint8Array<ArrayBuffer> | null = null;
function trace(): Uint8Array<ArrayBuffer> {
  const pictures = drawAtlas();
  const out = new Uint8Array(COLS * ROWS * LEVELS * 8);
  const reach = new Float32Array(LEVELS * 8);
  // Between two texels the card draws a straight line, so there is something of each as far as the next.
  const next = 2 / CELL;
  for (let q = 0; q < COLS * ROWS; q++) {
    reach.fill(-1.5);
    for (let j = 0; j < CELL; j++) {
      const row = ((Math.floor(q / COLS) * CELL + j) * COLS + (q % COLS)) * CELL * 4 + 3;
      const y = unit(j);
      for (let k = 0; k < CELL; k++) {
        const a = pictures[row + k * 4];
        if (a === 0) continue;
        const x = unit(k);
        const o = Math.min(LEVELS - 1, Math.floor(LEVELS * Math.sqrt(a / 255 / STRONG))) * 8;
        const up = (x + y) * Math.SQRT1_2;
        const down = (x - y) * Math.SQRT1_2;
        if (x > reach[o]) reach[o] = x;
        if (y > reach[o + 1]) reach[o + 1] = y;
        if (-x > reach[o + 2]) reach[o + 2] = -x;
        if (-y > reach[o + 3]) reach[o + 3] = -y;
        if (up > reach[o + 4]) reach[o + 4] = up;
        if (-down > reach[o + 5]) reach[o + 5] = -down;
        if (-up > reach[o + 6]) reach[o + 6] = -up;
        if (down > reach[o + 7]) reach[o + 7] = down;
      }
    }
    // What is strong enough for one level is strong enough for all that ask for less.
    for (let i = LEVELS * 8 - 9; i >= 0; i--) reach[i] = Math.max(reach[i], reach[i + 8]);
    for (let i = 0; i < LEVELS * 8; i++) if (reach[i] > -1.5) out[q * LEVELS * 8 + i] = Math.min(255, Math.ceil(((reach[i] + (i % 8 < 4 ? next : next * Math.SQRT2) + 1.5) / 3) * 255));
  }
  return out;
}

// ---------------------------------------------------------------- where it breaks

/**
 * Every piece of the sea a wave can break on, 3 m square, in order of when
 * in the swell's period a crest comes in over its edge. `first[q]` is where
 * the pieces of the q-th slice of the period begin, so the ones that a
 * crest reached during the last frame are a few neighbours in a list.
 */
type Reef = { at: Uint32Array; enter: Float32Array; first: Uint32Array; slices: number; perSlice: number; dx: number; count: number };

function findReef(sea: Sea): Reef {
  const { world } = sea;
  const { size, period, B, H, height, gx, gz } = world;
  const n = B.n;
  const m = H.n;
  const dx = size / n;
  const perSlice = 1 / 32;
  const slices = Math.ceil(period / perSlice);
  const first = new Uint32Array(slices + 1);
  const most = n * n;
  let at = new Uint32Array(4096);
  let enter = new Float32Array(4096);
  let count = 0;
  for (let i = 0; i < most; i++) {
    const b = B.data[i];
    if (b < -0.75 || b > 4.35 || height.data[i] > -0.25) continue;
    const j = (i / n) | 0;
    const k = i - j * n;
    const h = (((j * m) / n) | 0) * m + (((k * m) / n) | 0);
    if (H.data[h] < 0.55) continue;
    const c = Math.max(2, Math.hypot(gx.data[h], gz.data[h]) * 25);
    const T = readPlane(world.T, size, (k + 0.5) * dx - size / 2, (j + 0.5) * dx - size / 2) - dx / 2 / c;
    if (count === at.length) {
      const wider = new Uint32Array(count * 2);
      wider.set(at);
      at = wider;
      const longer = new Float32Array(count * 2);
      longer.set(enter);
      enter = longer;
    }
    at[count] = i;
    enter[count] = T - Math.floor(T / period) * period;
    first[Math.min(slices - 1, (enter[count] / perSlice) | 0) + 1]++;
    count++;
  }
  for (let q = 0; q < slices; q++) first[q + 1] += first[q];
  const next = first.slice();
  const sortedAt = new Uint32Array(count);
  const sortedEnter = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const o = next[Math.min(slices - 1, (enter[i] / perSlice) | 0)]++;
    sortedAt[o] = at[i];
    sortedEnter[o] = enter[i];
  }
  return { at: sortedAt, enter: sortedEnter, first, slices, perSlice, dx, count };
}

// ---------------------------------------------------------------- the shader

/** How solid each picture is, for the shader. */
const BODIES = Array.from({ length: COLS * ROWS }, (_, q) => KINDS.find((k) => k.cells.includes(q))!.body.toFixed(2)).join(", ");

/** A pixel that would be fainter than this is left out. The one half of the shader does it, the other counts on it and does not ask for them. */
const FAINT = 0.004;

const VERTEX = /* glsl */ `
attribute vec4 iPos;   // middle, half size
attribute vec4 iAxis;  // drawn out along this, m; w the turn of a round one, or the side a long one shows
attribute vec4 iLook;  // how much, how far eaten away, how much sun reaches it (and twice the quarter metres of wave it shines through), picture and (behind the point) how open to the sky
attribute vec4 iMore;  // the water next to it: how far off, m, and two parts of the way its surface faces; night glow, below zero where that surface faces down
uniform vec4 uHim;      // the middle of the rider, and how far what flies before him gives way
uniform vec3 uLie;      // from his feet to his head, 1 long
uniform sampler2D uEdge; // how far the water in each picture reaches (drawOutlines)
const float BODY[${COLS * ROWS}] = float[${COLS * ROWS}](${BODIES});
varying vec4 vUv;      // where on the sheet; how far from the rider on the screen, m where he is
varying vec4 vSunL;    // the way to the sun as the picture sees it, and how much light it has where that is neither here nor there
varying vec3 vUpL;
varying vec3 vSun;
varying vec3 vHaze;
varying vec3 vLow;
varying vec3 vHigh;
varying vec3 vAdd;
varying vec3 vMul;
varying vec4 vMix;     // how much, eaten, body, open
varying vec4 vDry;     // how clear of the water, night glow, how far above the line where the water stands on the glass, how much it gives way
// A corner of the outline of a picture, of what is at least so strong in it, and a little more: a small picture is a blurred one.
vec2 corner(int picture, float least, float more) {
  int level = int(min(${LEVELS}.0 * sqrt(least / ${STRONG}), ${LEVELS - 1}.0));
  vec4 side = min(texelFetch(uEdge, ivec2(2 * level, picture), 0) * 3.0 - 1.5 + more, 1.0);
  vec4 slant = min(texelFetch(uEdge, ivec2(2 * level + 1, picture), 0) * 3.0 - 1.5 + more, (side + side.yzwx) * 0.70711);
  // There is nothing as strong in it.
  if (side.x + side.z <= 0.0) return vec2(0.0);
  // Which of the four sides, and which of the two slants that cut it off: where they meet.
  vec2 on = position.xy;
  vec2 by = vec2(-on.y, on.x) * position.z;
  vec2 to = on + by;
  float s = dot(side, max(vec4(on, -on), 0.0));
  float d = dot(slant, max(vec4(to.x + to.y, to.y - to.x, -to.x - to.y, to.x - to.y) * 0.5, 0.0));
  return on * s + by * (1.41421 * d - s);
}
void main() {
  float r = iPos.w;
  bool sunk = iMore.x > 500.0;
  float hill = floor(iLook.z * 0.5);
  float sunned = iLook.z - 2.0 * hill;
  float cell = floor(iLook.w);
  float open = (iLook.w - cell) / 0.99;
  float body = BODY[int(cell + 0.5)];
  vec4 mv = viewMatrix * vec4(iPos.xyz, 1.0);
  float away = -mv.z;
  vec2 X = vec2(cos(iAxis.w), sin(iAxis.w));
  vec2 h = vec2(r);
  if (dot(iAxis.xyz, iAxis.xyz) > 0.0) {
    // As the eye sees it: what flies straight away from us still runs in towards the middle.
    vec3 way = mat3(viewMatrix) * iAxis.xyz;
    vec2 ax = way.xy + mv.xy * (way.z / max(away, 1.0));
    float l = length(ax);
    X = l > 1e-4 ? ax / l : vec2(1.0, 0.0);
    h = vec2(r + 0.5 * l, sign(iAxis.w) * r / sqrt(1.0 + 0.5 * l / r));
  }

  // Too near the eye to be anything but a smear: water gets thin long before it is there, and haze sooner still, or one cloud of it would be a thing of its own.
  float clear = smoothstep(0.9 + 0.8 * r, mix(4.0 + 5.0 * r, 2.2 + 3.4 * r, body), away);
  // But whoever stands under a lip has its edge pouring down right before him, and that is what he came for.
  if (cell > ${LIP}.5 && cell < ${HIGH - 1}.5) clear = smoothstep(0.5 + 0.5 * r, 1.2 + 2.4 * r, away);
  // And under a wave it is white right up to the eye.
  if (sunk) clear = smoothstep(0.3 + 0.5 * r, 1.0 + 1.6 * r, away);
  vMix = vec4(iLook.x * clear, iLook.y, body, open);
  // The last hundredths of it nobody sees, and they cost as much as the rest: large, faint and dozens deep.
  vMix.x *= smoothstep(0.008, 0.045, vMix.x);
  // Only as much of the picture as there is to see of it.
  float eaten = vMix.y * 0.9;
  vec2 c = corner(int(cell + 0.5), eaten + ${FAINT} * (0.16 + 0.55 * (1.0 - eaten)) / max(vMix.x, ${FAINT}), 0.015 * away / min(h.x, abs(h.y)));

  vec2 Y = vec2(-X.y, X.x);
  vec2 off = X * (c.x * h.x) + Y * (c.y * h.y);
  vec3 right = vec3(viewMatrix[0][0], viewMatrix[1][0], viewMatrix[2][0]);
  vec3 up = vec3(viewMatrix[0][1], viewMatrix[1][1], viewMatrix[2][1]);
  vec3 world = iPos.xyz + right * off.x + up * off.y;

  // Drawn a little nearer than it is, at the same place on the screen: a flat
  // picture then stands clear of the water it is leaving instead of being cut by it.
  float pull = min(r * 0.6 * body * body, away * 0.3);
  vec2 at = (mv.xy + off) / max(away, 1e-3);
  mv.xy = at * (away - pull);
  mv.z += pull;
  gl_Position = projectionMatrix * mv;

  // He must be seen: what flies between him and the eye thins out round him.
  vec3 him = (viewMatrix * vec4(uHim.xyz, 1.0)).xyz;
  vUv.zw = at * -him.z - him.xy;
  // He is longer than he is wide: along him it counts for less.
  vec2 along = (mat3(viewMatrix) * uLie).xy;
  vUv.zw -= along * dot(vUv.zw, along) * 0.42 / max(length(along), 0.05);
  vDry.w = uHim.w * smoothstep(-0.4, 0.6, -him.z - away);

  vUv.xy = (vec2(mod(cell, ${COLS}.0), floor(cell / ${COLS}.0)) + c * 0.5 + 0.5) / vec2(${COLS}.0, ${ROWS}.0);
  // How far this corner stands off the water, which is a slope, a wall or a roof as often as not: it melts into it, lumps late and haze early, before it is there: the sea has ripples nobody measured.
  // The air in the sea melts into it from the other side, or the wall of the wave would cut it off with a straight edge.
  vec3 N = vec3(iMore.y, sqrt(max(0.0, 1.0 - dot(iMore.yz, iMore.yz))) * (iMore.w < 0.0 ? -1.0 : 1.0), iMore.z);
  float out1 = dot(N, world - iPos.xyz);
  vDry.x = sunk ? (iMore.x - 1000.0 - out1) / (0.1 + r * 0.8) : (iMore.x + out1) / (0.1 + r * mix(0.8, 0.3, body));
  // And it frays there. Only fading, it would be a cloth hung up by its edge.
  if (sunk) vMix.y = max(vMix.y, 1.0 - clamp(vDry.x, 0.0, 1.0));
  vDry.y = (iMore.w < 0.0 ? -1.0 - iMore.w : iMore.w) * uNight;
  // None of it is seen through water. With the eye half in, that is what lies below the line on the glass.
  // And the other way round for the air that has been beaten into the sea.
  vDry.z = (sunk ? -1.0 : 1.0) * (uUnder < 0.01 ? 1.0 : uUnder > 0.99 ? -1.0 : dot(world - uCam, uGlass) / max(away, 0.1));

  // The sun and the zenith as the picture itself sees them: cheaper than turning every pixel's normal.
  vec3 s = mat3(viewMatrix) * uSunDir;
  vec3 u = vec3(viewMatrix[1][0], viewMatrix[1][1], viewMatrix[1][2]);
  float side = h.y < 0.0 ? -1.0 : 1.0;
  // The light gets in under the first drops: all the way through a lump the size of a bucket, not through a heap
  // the size of a house, which has a side in the shade as the foam on the water has. What is thrown up is torn, and never as dark as that: it would be a rock.
  float gets = mix(0.55, mix(1.7, cell > ${HIGH - 1}.5 ? 1.1 : 0.6, smoothstep(0.3, 2.2, r)), step(0.9, body));
  vSunL = vec4(vec3(dot(s.xy, X), dot(s.xy, Y) * side, s.z), gets) / (1.0 + gets);
  vUpL = vec3(dot(u.xy, X), dot(u.xy, Y) * side, u.z);

  // Small drops throw most of the light on, a little aside: looking at the sun through spray is looking at a lamp.
  vec3 V = normalize(world - cameraPosition);
  float mu = dot(V, uSunDir);
  float g = 0.72;
  float ahead = 0.25 * (1.0 - g * g) / pow(1.0 + g * g - 2.0 * g * mu, 1.5);
  // As on the foam (water.ts): an evening gilds what the light comes through. What it only falls on stays white, or it is dust.
  // The moon keeps its blue.
  vSun = mix(uSun, vec3(dot(uSun, vec3(0.3, 0.5, 0.2))) * vec3(1.0, 0.985, 0.95), 0.6 - 0.6 * uNight) * sunned;
  vHaze = uSun * sunned * min(ahead, 2.6);
  vec3 sky = dySky(vec3(0.0, 1.0, 0.0), 1.0);
  vec3 rim = dySky(normalize(vec3(-V.x, 0.12, -V.z)), 1.0) * 0.5 + dySky(normalize(vec3(V.x, 0.12, V.z)), 1.0) * 0.5;
  // It is the same white as the foam it came from (water.ts): white to an eye that has got used to the blue, and a little blue itself under a high sun.
  vec3 white = mix(vec3(0.97, 1.0, 1.01), vec3(0.88, 0.955, 1.0), smoothstep(0.45, 0.85, uSunDir.y));
  rim = mix(rim, vec3(dot(rim, vec3(0.3, 0.5, 0.2))) * vec3(0.96, 1.0, 1.05), 0.55) * white;
  sky = mix(sky, vec3(dot(sky, vec3(0.3, 0.5, 0.2))) * vec3(0.96, 1.0, 1.05), 0.38) * white;
  vSun *= white;
  vHigh = mix(rim, sky, 0.5);
  // From below haze is lit by the sea, which has taken the red out; white water mostly by more white water.
  vLow = mix(rim, sky, 0.4) * mix(vec3(0.42, 0.64, 0.68), vec3(0.7, 0.8, 0.84), body);
  // In the shade of a wave with the sun behind it: what comes through the water, as on the foam there (water.ts).
  vec3 green = uSun * exp(vec3(-0.108, -0.021, -0.0145) * hill) * vec3(0.62, 1.0, 0.86) * 0.25;
  vHigh += green;
  vLow += green;

  if (sunk) {
    // White that has the whole sea between it and the day.
    vec3 day = (uSun * 0.45 + sky) * vec3(0.8, 1.05, 1.08);
    vSun = day * 0.6 * sunned;
    vHaze = vec3(0.0);
    vHigh = day;
    vLow = day * 0.4;
  }

  vAdd = dyAir(vec3(0.0), iPos.xyz);
  vMul = dyAir(vec3(1.0), iPos.xyz) - vAdd;
  // What is not there at all is not drawn at all: right before the eye it would fill the picture many times over for nothing.
  if (vMix.x < ${FAINT} || (sunk ? uUnder < 0.01 : uUnder > 0.99)) gl_Position = vec4(0.0, 0.0, 2.0, 1.0);
}
`;

const FRAGMENT = /* glsl */ `
uniform sampler2D uAtlas;
varying vec4 vUv;      // where on the sheet; how far from the rider on the screen, m where he is
varying vec4 vSunL;    // the way to the sun as the picture sees it, and how much light it has where that is neither here nor there
varying vec3 vUpL;
varying vec3 vSun;
varying vec3 vHaze;
varying vec3 vLow;
varying vec3 vHigh;
varying vec3 vAdd;
varying vec3 vMul;
varying vec4 vMix;
varying vec4 vDry;
void main() {
  // Right before the eye the smallest drop is one texel, and straight lines from each texel to the next make a star of it. Bent ones make it round.
  const vec2 SHEET = vec2(${CELL * COLS}.0, ${CELL * ROWS}.0);
  vec2 grid = vUv.xy * SHEET - 0.5;
  vec2 part = fract(grid);
  vec4 t = texture2D(uAtlas, vUv.xy + part * (part * (3.0 - 2.0 * part) - 1.0) * (1.0 - smoothstep(0.35, 0.7, fwidth(grid))) / SHEET);
  // Age eats it from its thin places inwards.
  float e = vMix.y * 0.9;
  // There may be dozens of these before him, and what each of them leaves adds up: near him it has to be next to nothing.
  // What is thin goes first, so that the gap has the edge of torn water and not of a hole punched in it.
  float show = 1.0 - vDry.w * (1.0 - smoothstep(0.2, 1.15, dot(vUv.zw, vUv.zw) + 0.55 * t.a - 0.2));
  float a = clamp((t.a - e) / (0.16 + 0.55 * (1.0 - e)), 0.0, 1.0) * vMix.x * smoothstep(0.12 - 0.12 * vMix.z, 1.0, vDry.x) * smoothstep(-0.01, 0.02, vDry.z) * show * show;
  if (a < ${FAINT}) discard;
  vec3 n = vec3(t.rg * 2.0 - 1.0, 0.0);
  n.z = sqrt(max(0.0, 1.0 - dot(n.xy, n.xy)));
  float body = vMix.z;
  float crease = mix(1.0, 0.7 + 0.36 * t.b, body);
  float lit = clamp(dot(n, vSunL.xyz) + vSunL.w, 0.0, 1.0);
  // What gets through: all of it at a thin edge, little in the thick of it.
  float thin = exp(-2.6 * t.a * body);
  // And it comes out of the thick of it white, for it has been thrown about in there: gold is for the thin places.
  vec3 through = mix(vHaze, vec3(dot(vHaze, vec3(0.3, 0.5, 0.2))) * vec3(0.98, 1.0, 1.0), body * (1.0 - thin));
  vec3 c = vSun * mix(0.6, 0.94 * lit * crease, body) + through * mix(1.0, 0.12 + 0.7 * thin, body);
  c += mix(vLow, vHigh, dot(n, vUpL) * 0.5 + 0.5) * vMix.w * crease;
  // By night what lives in the water lights up where it is stirred the most: in the thick of it, not in the haze.
  c += vec3(0.0, 0.34, 0.42) * vDry.y * (0.12 + 1.5 * t.a * t.a * t.b);
  c = c * vMul + vAdd;
  gl_FragColor = vec4(c, 1.0);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
  gl_FragColor = vec4(gl_FragColor.rgb * a, a);
}
`;

// ---------------------------------------------------------------- the spray

/** What each tier gives up: how many, how much bigger instead, how much denser instead. */
const TIER: Record<QualityTier, { many: number; big: number; dense: number }> = {
  high: { many: 1, big: 1, dense: 1 },
  medium: { many: 0.52, big: 1.25, dense: 1.06 },
  low: { many: 0.22, big: 1.6, dense: 1.16 },
};

/** Kept for what is right in front of the player: the board's own spray and the bursts. */
const RESERVE = 0.22;
/** A wave is looked for out to this many of its own heights. */
const FAR = 105;
const FLOATS = 16;
/** The air is stirred by this many different eddies. */
const EDDIES = 64;
/** Added to how deep it is, m, for what is in the water and not over it: by this the shader knows it. */
const SUNK = 1000;
const inWater = (k: number): boolean => k === BUBBLES || k === FIZZ;
/** Off his board he is told by his feet, standing or swimming: the middle of him is so far over them, m. */
const CHEST = 1.1;

/** What a stretch of crest can throw, each at its own rate. */
const THREADS = 0;
const SMOKE = 1;
const RAGS = 2;
const RAIN = 3;
const HEAPS = 4;
const FINGERS = 5;
const SHOT = 6;
const CLOUD = 7;
const ROLLS = 8;
const LEAPS = 9;
const STEAM = 10;
const RATES = 11;

/** The most stretches of crest that throw at once. */
const LINES = 900;
type Stretch = {
  /** A point of the crest at the moment `mid`, the way it runs, how fast, and which wave of the train it is. */
  a: number;
  b: number;
  nx: number;
  nz: number;
  c: number;
  k: number;
  in: number;
  mid: number;
  out: number;
  B: number;
  H: number;
  K: number;
  W: number;
  /** Sprite size for this distance: of water, and of what hangs in the air, and how much there is to one of those; the most a picture of drops may measure, m. */
  big: number;
  fog: number;
  faint: number;
  grain: number;
  /** Clumps, small and large, 0..1: the sea never bursts evenly along a line. */
  lump: number;
  lumpy: number;
  /** How thin the smoke of the crest is here: 0 a bank of it, 1 a wisp. */
  sparse: number;
  /** How high it is thrown where it lands, in H. */
  tall: number;
  /** The share of jets in what leaps off the front: single drops are lost sooner with distance. */
  jets: number;
  /** The chance of a breath from the tube, per s. */
  gasp: number;
  /** Sprites a second. */
  rate: Float64Array;
};
const makeStretch = (): Stretch => ({
  a: 0, b: 0, nx: 0, nz: 0, c: 0, k: 0, in: 0, mid: 0, out: 0, B: 0, H: 0, K: 0, W: 0, big: 1, fog: 1, faint: 1, grain: 1, lump: 0, lumpy: 0, sparse: 0, tall: 0, jets: 0.4, gasp: 0, rate: new Float64Array(RATES),
});

/** Seconds between the breaths of one tube, about. */
const SPIT_EVERY = 3.4;
/** One breath of a tube: where its mouth is on the crest, which way along the crest it opens, and for how long. `after`: it comes out after the rider, this hard, 0..1. */
type Spit = { k: number; from: number; until: number; a: number; b: number; side: number; H: number; after: number };

export function createSpray(sea: Sea, quality: QualityTier): Spray {
  const { world } = sea;
  const { size: SIZE, period: P } = world;
  const reef = findReef(sea);
  const roll = dice(4711);

  // ---------- the pool: the living are always the first `n` ----------
  // One more than there can be: the last is nobody's, for a look at the water of our own.
  const PROBE = MOST;
  /** Everything a sprite has. What is made by the two below goes along when the last one takes the place of one that is gone. */
  const fields: (Float32Array | Uint8Array)[] = [];
  const f = (): Float32Array => {
    const all = new Float32Array(MOST + 1);
    fields.push(all);
    return all;
  };
  const bytes = (): Uint8Array => {
    const all = new Uint8Array(MOST + 1);
    fields.push(all);
    return all;
  };
  const px = f(), py = f(), pz = f(), vx = f(), vy = f(), vz = f();
  const age = f(), life = f(), size = f(), much = f(), turn = f(), spin = f();
  /** The speed of what it came off, m/s: a streak is drawn along its flight seen from there. */
  const rx = f(), rz = f();
  /** How far off the water is, m, less than nothing inside it; how fast the air is being pushed up here; how much sun gets past the wave. */
  const off = f(), lift = f(), sun = f(), next = f();
  /** Which way that water faces, and how fast it comes, m/s: between two looks the distance is carried on by these. */
  const nX = f(), nY = f(), nZ = f(), comes = f();
  /** How long until the look after the next one, s. */
  const soon = f();
  /** The sun and the climbing air it is on its way to: neither jumps from one look to the next. */
  const shade = f(), loft = f();
  /** Metres of wave the sun has come through to get here, and what that is on its way to. */
  const wave = f(), hill = f();
  /** 0..1: it is in the hollow of a wave, with a roof over it, and what that is on its way to. */
  const cave = f(), den = f();
  const open = f(), glow = f();
  /** Which way a long one lies that does not lie along its flight, and how many times its size longer it is. */
  const lieX = f(), lieY = f(), lieZ = f();
  /** It is gone by this distance from the water, m: haze thins out, water does not. */
  const thins = f();
  /** Seconds until it is all there. */
  const dawn = f();
  const kind = bytes().fill(MIST);
  const cell = bytes();
  /** Which of the eddies it is caught in. */
  const eddy = bytes();
  /** 1: it flies outside the curtain of a falling lip, where nobody under the lip can see it. */
  const outer = bytes();
  let n = 0;
  let tier = TIER[quality];
  let cap = SPRAY_BUDGET[quality];

  const drop = (i: number): void => {
    n--;
    if (i !== n) for (let q = 0; q < fields.length; q++) fields[q][i] = fields[q][n];
  };

  // ---------- what is drawn ----------
  const atlas = new THREE.DataTexture(drawAtlas(), CELL * COLS, CELL * ROWS, THREE.RGBAFormat, THREE.UnsignedByteType);
  atlas.magFilter = THREE.LinearFilter;
  atlas.minFilter = THREE.LinearMipmapLinearFilter;
  atlas.generateMipmaps = true;
  atlas.needsUpdate = true;
  const edge = new THREE.DataTexture(drawOutlines(), LEVELS * 2, COLS * ROWS, THREE.RGBAFormat, THREE.UnsignedByteType);
  edge.needsUpdate = true;

  const inst = new Float32Array(MOST * FLOATS);
  const buffer = new THREE.InstancedInterleavedBuffer(inst, FLOATS, 1);
  buffer.setUsage(THREE.DynamicDrawUsage);
  const geometry = new THREE.InstancedBufferGeometry();
  // Eight corners, two on each side of the outline: which side, and at which end of it.
  geometry.setAttribute("position", new THREE.BufferAttribute(new Float32Array([1, 0, -1, 1, 0, 1, 0, 1, -1, 0, 1, 1, -1, 0, -1, -1, 0, 1, 0, -1, -1, 0, -1, 1]), 3));
  geometry.setIndex([0, 1, 2, 2, 3, 4, 4, 5, 6, 6, 7, 0, 0, 2, 4, 4, 6, 0]);
  geometry.setAttribute("iPos", new THREE.InterleavedBufferAttribute(buffer, 4, 0));
  geometry.setAttribute("iAxis", new THREE.InterleavedBufferAttribute(buffer, 4, 4));
  geometry.setAttribute("iLook", new THREE.InterleavedBufferAttribute(buffer, 4, 8));
  geometry.setAttribute("iMore", new THREE.InterleavedBufferAttribute(buffer, 4, 12));
  geometry.instanceCount = 0;
  const him = new THREE.Vector4();
  const lie = new THREE.Vector3(0, 1, 0);
  const material = new THREE.ShaderMaterial({
    name: "dyning-spray",
    uniforms: { ...air, uAtlas: { value: atlas }, uEdge: { value: edge }, uHim: { value: him }, uLie: { value: lie } },
    vertexShader: AIR_GLSL + VERTEX,
    fragmentShader: FRAGMENT,
    transparent: true,
    premultipliedAlpha: true,
    depthWrite: false,
    side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(geometry, material);
  mesh.name = "spray";
  mesh.frustumCulled = false;
  mesh.matrixAutoUpdate = false;
  // After the water and everything that stands in it.
  mesh.renderOrder = 20;
  const group = new THREE.Group();
  group.name = "spray";
  group.add(mesh);

  // ---------- the eye ----------
  const eye: V3 = [0, 0, 0];
  const gaze: V3 = [0, 0, -1];
  let last = NaN;

  const w0 = makeWater();
  const w1 = makeWater();

  /** Put one sprite in the air. Gives back its place, or -1 when there is no room. */
  const spawn = (k: number, x: number, y: number, z: number, u: number, v: number, w: number, secs: number, half: number, alpha: number, refX: number, refZ: number, room: number): number => {
    if (n >= room) return -1;
    const i = n++;
    const q = KINDS[k];
    px[i] = x;
    py[i] = y;
    pz[i] = z;
    vx[i] = u;
    vy[i] = v;
    vz[i] = w;
    age[i] = 0;
    life[i] = secs;
    size[i] = half;
    much[i] = alpha;
    turn[i] = roll() * 6.283;
    spin[i] = (roll() - 0.5) * 1.6;
    rx[i] = refX;
    rz[i] = refZ;
    off[i] = half;
    lift[i] = loft[i] = 0;
    nX[i] = nZ[i] = comes[i] = 0;
    nY[i] = 1;
    lieX[i] = lieY[i] = lieZ[i] = 0;
    if (k === PLUME) {
      // It points the way it was thrown, more or less, seen from what threw it, and falls back as it stood: it does not turn over.
      const l = 0.4 / (Math.hypot(u - refX, v, w - refZ) + 1e-3);
      lieX[i] = (u - refX) * l + (roll() - 0.5) * 0.3;
      lieY[i] = v * l;
      lieZ[i] = (w - refZ) * l + (roll() - 0.5) * 0.3;
    }
    sun[i] = shade[i] = 1;
    wave[i] = hill[i] = DARK;
    cave[i] = den[i] = 0;
    next[i] = q.look * (0.4 + 0.6 * roll());
    soon[i] = q.look;
    open[i] = 1;
    // Sparks are drops: a lump of foam only shimmers.
    glow[i] = q.body < 0.2 ? 0.1 : q.body > 0.9 ? 0.12 + 0.24 * roll() : 0.15 + 1.1 * roll() ** 2;
    thins[i] = 0;
    dawn[i] = q.rise;
    eddy[i] = roll() * EDDIES;
    outer[i] = 0;
    kind[i] = k;
    cell[i] = q.cells[Math.floor(roll() * q.cells.length)];
    return i;
  };

  /** So much wave, m, that no light comes through it. */
  const DARK = 99;
  /** What `sunAt` found besides: metres of wave the light has come through to a place in its shade, and how much of a roof is over it. */
  let through = DARK;
  let inside = 0;
  /**
   * How much of the sun clears the wave on its way to a place, `ahead` of the
   * crest and `y` high. A big wave between you and a low sun is a hill: the
   * foot of the burst is in its shadow, and only what flies higher than the
   * lip lights up. It is the shadow that lies on the water there (water.ts),
   * and so is the green light that comes through: spray on such a wave would
   * lie on its own foam like dust without it. Under a lip it is a cave,
   * wherever the sun is: spray in full daylight there would be a lamp.
   */
  const sunAt = (y: number, ahead: number, H: number, B: number, K: number, nx: number, nz: number): number => {
    through = DARK;
    inside = 0;
    if (H < 0.4 || B < -0.97) return 1;
    const s = air.uSunDir.value;
    const along = s.x * nx + s.z * nz;
    const x = ahead / H;
    let gets = 1;
    // Only if the sun is on the other side of the crest.
    if (along < -0.02) {
      const front = 0.12 + 0.88 * smooth01(-0.35, 1.3, B);
      const tall = 0.78 - 0.22 * smooth01(0.4, 3, B);
      const clear = y / H + ((x - front) * s.y) / Math.max(-along, 0.04) - tall;
      const before = smooth01(0, 0.3, x - front * (0.4 + 0.6 * smooth01(2.2, 3, B))) * smooth01(-0.95, -0.3, B);
      const shaded = before * (1 - smooth01(-0.1, 0.12 + 0.05 * Math.max(0, x), clear));
      const glows = shaded * smooth01(-0.98, -0.45, B) * (1 - 0.85 * smooth01(2.2, 3.2, B));
      if (glows > 0.01) {
        const back = Math.max(tall + 0.02 - y / H + 0.31 * (x - 0.12 - 0.3 * smooth01(-0.2, 0.7, B)), 0.02) / (Math.max(s.y, 0.02) - 0.31 * along);
        // What is only half in the shade gets half of that light: as if there were more wave before it.
        through = Math.min(DARK, back * H - Math.log(glows) / 0.084);
      }
      // It is never as dark there as the water: what flies has the sky all round it. And white water that boils is lit
      // from all sides, so that in its midst these would be grey balls.
      gets = 1 - shaded * (0.56 - 0.24 * smooth01(0.6, 1.6, B));
    }
    if (K > 0.01 && B > 0.35 && B < 2.95 && x > 0) {
      // How far the lip has come, and how high the underside of it is over this place (measured, in wave heights).
      const over = Math.max(0, x - 0.45) / (Math.min(1.6, 0.58 + 0.95 * B) - 0.45);
      const roof = 0.76 - 0.83 * over * over;
      inside = K * smooth01(0.35, 0.95, B) * (1 - smooth01(2.4, 2.95, B)) * smooth01(0, 0.2, x) * (1 - smooth01(roof - 0.25, roof - 0.05, y / H));
      if (inside > 0.01) {
        gets += (Math.min(gets, 0.42) - gets) * inside;
        // Through the roof it gets the more light the more the sun stands behind the wave.
        through = Math.min(through, 0.17 * H + 12 - 8 * smooth01(0.1, 0.6, -along) - Math.log(inside) / 0.084);
      }
    }
    return gets;
  };

  /** The water that rests at one place: where it is, which way it faces, how fast it goes and how fast its surface comes. What leaves it together shares this. */
  const bed = { x: 0, y: 0, z: 0, nx: 0, ny: 1, nz: 0, u: 0, v: 0, w: 0, comes: 0, sun: 1, through: DARK, inside: 0 };
  const feel = (a: number, b: number, t: number): void => {
    const p = sea.at(a, b, t, w1);
    const { x, y, z, nx, nz, c } = p;
    bed.sun = sunAt(y, p.s + (x - a) * nx + (z - b) * nz, p.H, p.B, p.K, nx, nz);
    bed.through = through;
    bed.inside = inside;
    // Which way it faces: from the water next to it, further along the way the wave runs. The air is on the left, on a wall and under a roof as well.
    const h = 0.04 * p.W + 0.04;
    let q = sea.at(a + nx * h, b + nz * h, t, w1);
    const tx = (q.x - x) * nx + (q.z - z) * nz;
    const ty = q.y - y;
    const l = Math.sqrt(tx * tx + ty * ty) + 1e-9;
    bed.x = x;
    bed.y = y;
    bed.z = z;
    bed.nx = (-ty / l) * nx;
    bed.ny = tx / l;
    bed.nz = (-ty / l) * nz;
    bed.comes = (-ty / l) * c;
    const e = 0.02;
    q = sea.at(a, b, t + e, w1);
    bed.u = Math.max(-20, Math.min(20, (q.x - x) / e));
    bed.v = Math.max(-20, Math.min(20, (q.y - y) / e));
    bed.w = Math.max(-20, Math.min(20, (q.z - z) / e));
  };
  /** Sprite `i` leaves from that water; it starts on the dry side of it. */
  const leave = (i: number): void => {
    let d = (px[i] - bed.x) * bed.nx + (py[i] - bed.y) * bed.ny + (pz[i] - bed.z) * bed.nz;
    if (d < 0.06) {
      px[i] += bed.nx * (0.06 - d);
      py[i] += bed.ny * (0.06 - d);
      pz[i] += bed.nz * (0.06 - d);
      d = 0.06;
    }
    off[i] = d;
    nX[i] = bed.nx;
    nY[i] = bed.ny;
    nZ[i] = bed.nz;
    comes[i] = bed.comes;
    sun[i] = shade[i] = bed.sun;
    wave[i] = hill[i] = bed.through;
    cave[i] = den[i] = bed.inside;
    if (KINDS[kind[i]].fall < 0.5) next[i] = 0;
  };

  // Sigma of eleven points of it, close together where it bends the most: the
  // edge of the lip is at 0. Straight lines between them stray 0.07 H from the
  // real thing at the worst place of a usual wave (measured on 1100 of them).
  // They belong to the shape of this lip: the suite says when it has another.
  const ROUND = [-1, -0.5, -0.2, -0.08, 0, 0.18, 0.46, 0.92, 1.48, 2.24, 2.7] as const;
  /**
   * How far a place over or before a hollow wave is from the nearest piece of
   * its outline, back and lip and roof and all. (a, b) is where the crest rests.
   */
  const outline = (i: number, x: number, y: number, z: number, a: number, b: number, nx: number, nz: number, W: number, c: number, t: number): number => {
    let best = Infinity;
    let far = 0;
    let x0 = 0;
    let y0 = 0;
    for (let q = 0; q < ROUND.length; q++) {
      const sig = ROUND[q] * W;
      const p = sea.at(a + nx * sig, b + nz * sig, t, w0);
      const x1 = (p.x - x) * nx + (p.z - z) * nz;
      const y1 = p.y - y;
      if (q > 0) {
        const tx = x1 - x0;
        const ty = y1 - y0;
        const l = Math.sqrt(tx * tx + ty * ty) + 1e-6;
        const u = Math.min(1, Math.max(0, -(x0 * tx + y0 * ty) / (l * l)));
        const dx = x0 + tx * u;
        const dy = y0 + ty * u;
        const d = dx * dx + dy * dy;
        if (d < best) {
          best = d;
          // Going the way the wave runs, over the lip and back under it, the air is always to the left.
          const fx = -ty / l;
          const fy = tx / l;
          far = dx * fx + dy * fy > 0 ? -Math.sqrt(d) : Math.sqrt(d);
          nX[i] = fx * nx;
          nY[i] = fy;
          nZ[i] = fx * nz;
          comes[i] = fx * c;
        }
      }
      x0 = x1;
      y0 = y1;
    }
    return far;
  };

  /** The air is run over by the wave: it climbs ahead of the crest and sinks behind, m/s. `ahead` of the crest and `above` the water, m. */
  const climb = (ahead: number, above: number, H: number, B: number, c: number, nx: number, nz: number): number => {
    const meet = c - (WIND[0] * nx + WIND[2] * nz);
    const steep = smooth01(-0.9, -0.1, B) * (1 - 0.6 * smooth01(2, 4, B));
    // It leaves the top still climbing, and comes down well behind.
    const over = ahead / (H + 0.01) + 0.5;
    const hill = over > 0 ? (over / 0.95) * Math.exp(1 - over / 0.95) : -0.4 * (-over / 1.5) * Math.exp(1 + over / 1.5);
    return meet * 0.34 * steep * hill * Math.exp(-Math.max(0, above) / (1.1 * H + 0.5));
  };

  /**
   * Look at the water next to a place, and give how far off it is. What else
   * there is to see is kept for sprite `i`: which way that water faces, how
   * fast it comes, the air it pushes up, the sun it hides, how soon to look again.
   */
  const look = (i: number, x: number, y: number, z: number, t: number): number => {
    const w = sea.at(x, z, t, w1);
    const { nx, nz, s, c, B, H } = w;
    const light = KINDS[kind[i]].fall < 0.5;
    const wet = inWater(kind[i]);
    let far: number;
    // What is inside the wave sees its back as well.
    if (light && w.K > 0.25 && B > -0.1 && B < 3.2 && s > (wet ? -w.W : 0.05 * H) && s < 2.1 * H && y < 1.2 * H) far = outline(i, x, y, z, x - nx * s, z - nz * s, nx, nz, w.W, c, t);
    else if (B > -0.95 && Math.abs(s) < 3.2 * H && y - w.y < 3 + 4 * size[i] + 0.5 * H) {
      // Near a wave it takes two looks. Water is named by where it rests, and here it has been carried
      // off: ask as well for the water that has come here instead. Between the two lies the slope.
      // So far on is the one, and so high; then the other.
      let on0 = (w.x - x) * nx + (w.z - z) * nz;
      let up0 = w.y;
      // The wave runs away from under whatever flies, so what matters is the slope behind.
      const h = Math.abs(on0) > 0.25 ? -on0 : -0.12 - 0.06 * H;
      let q = sea.at(x + nx * h, z + nz * h, t, w0);
      let on1 = (q.x - x) * nx + (q.z - z) * nz;
      let up1 = q.y;
      if (on0 * on1 < 0 && Math.abs(on0) > 0.3 * H && Math.abs(on1) > 0.3 * H) {
        // A lip takes its water metres away. What lies between two places so far apart takes a third look, there.
        const m = (h * on0) / (on0 - on1);
        q = sea.at(x + nx * m, z + nz * m, t, w0);
        const on2 = (q.x - x) * nx + (q.z - z) * nz;
        if (Math.abs(on2 - on0) < Math.abs(on2 - on1)) {
          on1 = on2;
          up1 = q.y;
        } else {
          on0 = on2;
          up0 = q.y;
        }
      }
      const tip = Math.max(-2.5, Math.min(2.5, Math.abs(on1 - on0) > 0.02 ? (up1 - up0) / (on1 - on0) : 0));
      // On from the nearer of the two.
      const here = Math.abs(on1) < Math.abs(on0) ? up1 - tip * on1 : up0 - tip * on0;
      const flat = 1 / Math.sqrt(1 + tip * tip);
      far = (y - here) * flat;
      nX[i] = -tip * flat * nx;
      nY[i] = flat;
      nZ[i] = -tip * flat * nz;
      comes[i] = -tip * flat * c;
    } else {
      far = y - w.y;
      nX[i] = nZ[i] = comes[i] = 0;
      nY[i] = 1;
    }
    // For what is in there it had better be too near than too far: a wall it is said to be clear of cuts it off.
    if (wet) far += 0.025 * H;
    loft[i] = wet ? 0 : climb(s, far, H, B, c, nx, nz);
    shade[i] = wet ? 1 : sunAt(y, s, H, B, w.K, nx, nz);
    hill[i] = wet ? DARK : through;
    den[i] = wet ? 0 : inside;
    // Right before a standing wave there is more to see.
    const wall = light && B > -0.6 && B < 2.8 && s > -0.1 * H && s < 1.6 * H && far < 2 * size[i] + 0.15 * H;
    soon[i] = wall ? Math.min(0.15, KINDS[kind[i]].look) : KINDS[kind[i]].look;
    return far;
  };
  /** The first look, where it is born. Right before a wave the next one follows at once. */
  const lookAt = (i: number, t: number): void => {
    off[i] = look(i, px[i], py[i], pz[i], t);
    sun[i] = shade[i];
    wave[i] = hill[i];
    cave[i] = den[i];
    lift[i] = loft[i];
    if (soon[i] < KINDS[kind[i]].look) next[i] = 0;
  };

  // ---------- the wave's own ----------

  /** Whole sprites out of a share of one: right on average at any frame rate. */
  const some = (x: number): number => (x > 0 ? Math.floor(x + roll()) : 0);

  // The stretches of crest that are breaking near enough to be seen, each for the
  // fraction of a second the crest takes to cross its piece of reef.
  const lines: Stretch[] = Array.from({ length: LINES }, makeStretch);
  let busy = 0;
  let seen = NaN;

  /** A crest comes in over a piece of reef: work out once what it will throw there. */
  const begin = (o: number, t: number): void => {
    if (busy >= LINES) return;
    const { dx } = reef;
    const N = world.B.n;
    const m = world.H.n;
    const row = (o / N) | 0;
    const col = o - row * N;
    const a = (col + 0.5) * dx - SIZE / 2;
    const b = (row + 0.5) * dx - SIZE / 2;
    const ex = a - eye[0];
    const ez = b - eye[2];
    const d2 = ex * ex + ez * ez;
    const h0 = world.H.data[(((row * m) / N) | 0) * m + (((col * m) / N) | 0)] * 1.12;
    if (d2 > (FAR * h0) ** 2) return;
    // The crest is over the middle of it a little later; what it is then is what it is here.
    const w = sea.state(a, b, t, w0);
    const cross = dx / Math.max(2, w.c);
    const mid = t + cross / 2;
    sea.state(a, b, mid, w0);
    const { B, H, K, c, nx, nz, k } = w;
    if (B < -0.72 || B > 4.3 || H < 0.45) return;
    const away = Math.sqrt(d2);
    const far = away / H;
    if (far > FAR) return;
    const s = lines[busy];
    s.a = a - nx * w.s;
    s.b = b - nz * w.s;
    s.nx = nx;
    s.nz = nz;
    s.c = c;
    s.k = k;
    s.in = t;
    s.mid = mid;
    s.out = t + cross;
    s.B = B;
    s.H = H;
    s.K = K;
    s.W = w.W;
    // Bigger and fewer with distance, smaller and more close by. From the beach one looks at a wave from fifty times its
    // height, and lumps as high as the wave itself would be cotton wool there, and mist a fire.
    const lod = Math.max(Math.min(1, Math.max(0.58, far / 5)), 0.23 * far ** 0.6);
    s.big = Math.min(lod, 3.2) * tier.big;
    s.fog = Math.min(lod, Math.sqrt(lod)) * tier.big;
    // Of mist there are then more pieces and fainter ones, or each of them would be a ghost over dark water.
    const airy = Math.max(1, lod);
    s.faint = 1 / Math.sqrt(airy);
    // A picture of drops is drawn no bigger than a few of its drops may look.
    s.grain = 0.12 + 0.055 * away;
    let many = (tier.many * (1 - smooth01(FAR * 0.7, FAR, far))) / (lod * lod);
    if (ex * gaze[0] + ez * gaze[2] < -0.25 * away && away > H * 2) many *= 0.4;
    // Sprites a second, per H x H of sea run over.
    const per = ((dx * c) / (H * H)) * many;
    // Single drops are not seen from far away; a jet of them is.
    const fine = per * (1 - smooth01(14, 28, far));
    const spiky = per * (1 - smooth01(50, 95, far));
    const lump = 0.5 + 0.5 * noise(s.a / (0.62 * H) + k * 7.3, s.b / (0.62 * H) - k * 3.1);
    const lumpy = 0.5 + 0.5 * noise(s.a / (1.7 * H) - k * 2.7, s.b / (1.7 * H) + k * 5.9);
    s.lump = lump;
    s.lumpy = lumpy;

    const { rate } = s;
    rate.fill(0);
    // 1. Spindrift: only where the wind blows against the wave.
    const offshore = -(WIND[0] * nx + WIND[2] * nz) / WIND_SPEED;
    // From where it begins to feather: a swell keeps its water to itself.
    const veil = smooth01(-0.36, 0.02, B) * (1 - 0.7 * smooth01(1.1, 1.8, B)) * (1 - smooth01(2.6, 3.8, B)) * smooth01(-0.1, 0.55, offshore) * (0.08 + 0.92 * smooth01(1.2, 5, H));
    // It hangs along the whole crest, thicker here and thinner there: a row of puffs with gaps between them is a row of clouds.
    const thick = veil * (0.4 + 0.3 * lumpy + 0.2 * lump);
    s.sparse = 1 - smooth01(0, 0.7, thick);
    rate[SMOKE] = per * 40 * thick;
    // Single threads are seen before a bank of it. By themselves they are strokes of a brush.
    rate[THREADS] = per * 18 * veil * (0.25 + 1.5 * lumpy) * (1 - s.sparse);

    // 2. The lip sheds.
    const lip = smooth01(-0.05, 0.12, B) * (1 - smooth01(0.95, 1.1, B)) * K;
    rate[RAGS] = fine * 24 * lip * (0.4 + 1.2 * lump);
    rate[RAIN] = fine * 26 * lip;

    // 3. It lands: a burst as it does, a wall of spray while the lip pours on, and the great one when the tube falls in.
    const fall = smooth01(0.8, 0.92, B) * (1 - smooth01(2.5, 3, B)) * K;
    if (fall > 0.01) {
      const blow = smooth01(1.85, 2.15, B) * (1 - smooth01(2.45, 2.9, B));
      s.tall = ((0.5 + 0.95 * lump * lump + 0.4 * lumpy) * smooth01(0.68, 0.98, B) + blow * (0.2 + 0.8 * lumpy)) * (0.92 + 0.42 * smooth01(4, 12, H));
      const lands = fall * (1 - 0.35 * smooth01(1.2, 1.6, B));
      const land = lands * (0.4 + 1.2 * lump);
      const heavy = smooth01(0.9, 1.14, B);
      rate[HEAPS] = per * (2 + 52 * heavy) * land;
      rate[FINGERS] = spiky * (56 - 20 * heavy) * land;
      rate[SHOT] = fine * (44 - 18 * heavy) * land;
      // The mist of all that hangs along the whole of it: a puff by itself is the smoke of a gun.
      rate[CLOUD] = per * (6 + 6 * heavy) * lands * (0.7 + 0.5 * lumpy) * airy;
    }

    // 4. The front of the white water, and the crumbling crest of a soft one.
    const crumble = (1 - K) * smooth01(-0.05, 0.4, B) * (1 - smooth01(1.8, 2.4, B));
    const bore = smooth01(1.7, 2.3, B) * (1 - 0.75 * smooth01(3, 4.2, B)) + crumble * 0.8;
    if (bore > 0.01) {
      const small = 1 - smooth01(1.2, 3, H);
      rate[ROLLS] = per * (84 - 20 * small) * bore;
      rate[LEAPS] = (0.4 * spiky + 0.6 * fine) * (16 + 26 * small) * bore;
      s.jets = (0.4 * spiky) / (0.4 * spiky + 0.6 * fine + 1e-9);
      rate[STEAM] = per * 8 * bore * smooth01(1, 3.5, H) * airy;
    }

    // 5. Where the tube falls in the air has to go somewhere: once in a while it all goes at once.
    if (K > 0.6 && H > 2.2 && B > 2 && B < 2.35) s.gasp = dx / (0.75 * H + 2) / SPIT_EVERY;
    else s.gasp = 0;
    busy++;
  };

  /** Where a point of the wave's shape is, and how fast that point goes. */
  const hit: V3 = [0, 0, 0];
  const run: V3 = [0, 0, 0];
  let foam = 0;
  /**
   * Somewhere on this stretch of crest and in this slice of time, `sig`
   * ahead of the lip. `close` finds the crest again exactly and works out
   * the speed too: the lip is thin, the white water is not.
   */
  const place = (s: Stretch, t: number, dt: number, sig: number, close: boolean): boolean => {
    const r = (roll() - 0.5) * reef.dx;
    const ahead = (t - s.mid - roll() * dt) * s.c;
    let a = s.a + s.nx * ahead - s.nz * r;
    let b = s.b + s.nz * ahead + s.nx * r;
    let { nx, nz, W } = s;
    if (close) {
      const w = sea.state(a, b, t, w1);
      if (w.k !== s.k) return false;
      nx = w.nx;
      nz = w.nz;
      W = w.W;
      a -= nx * w.s;
      b -= nz * w.s;
    }
    a += nx * sig * W;
    b += nz * sig * W;
    const p = sea.at(a, b, t, w1);
    hit[0] = p.x;
    hit[1] = p.y;
    hit[2] = p.z;
    foam = p.foam;
    if (close) {
      const h = 0.03;
      const q = sea.at(a + nx * s.c * h, b + nz * s.c * h, t + h, w1);
      run[0] = (q.x - hit[0]) / h;
      run[1] = (q.y - hit[1]) / h;
      run[2] = (q.z - hit[2]) / h;
    }
    return true;
  };

  // The stretch being worked on, for the helpers below: made once, not once a frame for each.
  let on: Stretch = lines[0];
  let nowT = 0;
  let nowDt = 0;
  let room = 0;

  /** Bookkeeping for a new one: a first look at the water it left, and the height it thins out at. */
  const born = (i: number, thin: number, outside: 0 | 1): number => {
    if (i >= 0) {
      outer[i] = outside;
      thins[i] = thin * on.H;
      const dx = px[i] - eye[0];
      const dz = pz[i] - eye[2];
      if (dx * dx + dz * dz < 80 * 80) lookAt(i, nowT);
      else {
        const { H, B, K, c, nx, nz } = on;
        const ahead = (px[i] - on.a) * nx + (pz[i] - on.b) * nz - (nowT - on.mid) * c;
        off[i] = Math.max(0.02 * H, py[i] - hit[1]);
        sun[i] = shade[i] = sunAt(py[i], ahead, H, B, K, nx, nz);
        wave[i] = hill[i] = through;
        cave[i] = den[i] = inside;
        lift[i] = loft[i] = climb(ahead, off[i], H, B, c, nx, nz);
      }
    }
    return i;
  };

  /** Thrown up at so many m/s, a sheet of water holds until it turns to fall: then it is drops. */
  const sheetLife = (up: number): number => 0.2 + (1.05 * Math.max(0, up)) / G;

  /**
   * Up out of the place the lip comes down, and on with the wave: half of
   * it along the lip's own edge, half off the bank of water the lip has
   * pushed up before it. `low` to `high`: how high it goes, in shares of
   * the wave's own burst here.
   */
  const throwUp = (what: number, count: number, ago: number, secs0: number, half: number, alpha: number, low: number, high: number, reach: number): void => {
    const { H, c, nx, nz, big, fog, grain } = on;
    const T = Math.sqrt(H / G);
    for (let q = some(count); q > 0; q--) {
      const k = Math.sqrt(roll());
      const up = Math.sqrt(2 * G * H * (what === MIST ? 0.3 + 0.6 * on.tall : on.tall) * (low + (high - low) * k));
      let secs = secs0 * T * (0.75 + 0.5 * roll());
      if (what === SPIKE) secs = Math.min(secs, sheetLife(up));
      const edge = roll() < 0.5;
      if (secs < ago || !place(on, nowT, nowDt, edge ? 0 : 1.95 + 0.6 * roll(), false)) continue;
      const out = edge ? (0.03 + 0.2 * roll()) * H : 0;
      hit[1] = edge ? Math.max(hit[1], (-0.12 + 0.1 * roll()) * H) : hit[1] + 0.03 * H;
      const ahead = c * (0.98 + reach * roll());
      const aside = ((on.lumpy - 0.5) * 0.5 + (roll() - 0.5) * 0.4) * up;
      // The big lumps stay low; what flies high is what is small.
      const r = half * H * (0.65 + 0.7 * roll()) * (what === MIST ? fog : (1.3 - 0.65 * k) * big);
      // What hangs there is torn by the wind before it has got anywhere: half of it is in shreds. And no lump flies high: what does is torn.
      const as = what === MIST && roll() < 0.5 ? VEIL : what === PUFF && roll() < 0.2 + 1.3 * (k - 0.2) ? PLUME : what;
      const i = born(spawn(as, hit[0] + nx * out, hit[1], hit[2] + nz * out, nx * ahead - nz * aside, up, nz * ahead + nx * aside, secs, what === DROP ? Math.min(grain, r) : what === SPIKE ? Math.min(grain * 1.6, r) : r, alpha, c * nx, c * nz, room), what === MIST ? 0.04 : 0, 1);
      // The foot of it stands in the shade of the rest; what stands before it does not.
      if (i >= 0) open[i] = edge ? 0.78 + 0.22 * k : 0.9 + 0.1 * k;
    }
  };

  /** A place on the steep front of the white water: thickest at its foot and along its brow. */
  const front = (B: number): number => {
    const u = roll();
    return B < 1.8 ? 0.55 * B - 0.22 + 0.55 * u : 0.1 + (2.35 - 0.3 * Math.max(0, B - 3)) * (u + 0.15 * Math.sin(6.283 * u));
  };

  /** What one stretch of crest throws in `dt` seconds. `ago`: this is being made up for that long ago, so leave out what has come and gone. */
  const throwFrom = (s: Stretch, t: number, dt: number, share: number, ago: number): void => {
    const { rate, H, B, c, nx, nz, lump, big, fog, faint, grain, sparse } = s;
    on = s;
    nowT = t;
    nowDt = dt;
    room = Math.floor(cap * (1 - RESERVE));
    const ex = -nz;
    const ez = nx;
    const V = Math.sqrt(G * H);
    const T = Math.sqrt(H / G);
    const cn = c * nx;
    const cm = c * nz;
    const x = dt * share;

    for (let q = some(x * rate[THREADS]); q > 0; q--) {
      const secs = 0.4 + T * (0.7 + 1.3 * roll());
      if (secs < ago || !place(s, t, dt, -0.02 - 0.16 * roll() * roll(), true)) continue;
      const up = V * (0.18 + 0.66 * roll() * (0.3 + lump));
      born(spawn(VEIL, hit[0], hit[1] + 0.015 * H, hit[2], run[0] * 0.75 + (roll() - 0.5) * 0.14 * V, Math.max(run[1], -0.1 * V) * 0.7 + up, run[2] * 0.75 + (roll() - 0.5) * 0.14 * V,
        secs, H * (0.06 + 0.08 * roll()) * fog, 0.45 + 0.45 * roll(), cn, cm, room), 0.08, 1);
    }
    for (let q = some(x * rate[SMOKE]); q > 0; q--) {
      const secs = T * (1.3 + 1.5 * roll());
      if (secs < ago || !place(s, t, dt, -0.03 - 0.16 * roll(), false)) continue;
      const rise = roll();
      const up = V * (0.26 + 0.86 * rise * rise * (0.4 + lump));
      if (roll() < 0.72 + 0.28 * sparse) {
        // Where there is little of it, it is thin sheets: seen from above, single puffs are dabs of white paint.
        born(spawn(VEIL, hit[0], hit[1] + 0.02 * H, hit[2], cn * 0.85, up * 0.8, cm * 0.85, secs, H * (0.09 + 0.1 * roll()) * fog, 0.8 * (1.1 - 0.75 * rise) * (1 - 0.35 * sparse), cn, cm, room), 0.05, 1);
        continue;
      }
      const i = born(spawn(MIST, hit[0], hit[1] + 0.02 * H, hit[2], cn * 0.85, up, cm * 0.85, secs, H * (0.05 + 0.08 * roll()) * fog * (1 + 0.8 * sparse), 0.72 * (1.15 - 0.6 * rise) * (1 - 0.65 * sparse), cn, cm, room), 0.05, 1);
      if (i < 0) continue;
      // A veil hangs along the whole crest: each piece of it is longer that way, so they join up.
      const way = roll() < 0.5 ? 1.4 : -1.4;
      lieX[i] = ex * way;
      lieZ[i] = ez * way;
    }

    for (let q = some(x * rate[RAGS]); q > 0; q--) {
      const secs = T * (0.5 + 0.7 * roll());
      if (secs < ago || !place(s, t, dt, 0.012 - 0.07 * roll(), true)) continue;
      const loose = 0.1 * V;
      born(spawn(STRAND, hit[0], hit[1], hit[2], run[0] + (roll() - 0.4) * loose * nx, run[1] + (roll() - 0.3) * loose, run[2] + (roll() - 0.4) * loose * nz, secs, Math.min(grain * 1.3, H * (0.04 + 0.05 * roll()) * big), 0.9, cn, cm, room), 0, 0);
    }
    for (let q = some(x * rate[RAIN]); q > 0; q--) {
      const secs = T * (0.8 + 1.2 * roll());
      if (secs < ago || !place(s, t, dt, 0.012 - 0.12 * roll(), true)) continue;
      const loose = 0.18 * V;
      born(spawn(BEAD, hit[0], hit[1], hit[2], run[0] + (roll() - 0.5) * loose, run[1] + (roll() - 0.2) * loose, run[2] + (roll() - 0.5) * loose, secs, Math.min(grain, H * (0.03 + 0.04 * roll()) * big), 0.9, cn, cm, room), 0, 0);
    }

    // Thick and low, torn and high: what flies highest is drops, never a ball of foam.
    throwUp(PUFF, x * rate[HEAPS], ago, 1.7, 0.13, 0.95, 0.06, 0.62, 0.22);
    throwUp(SPIKE, x * rate[FINGERS], ago, 1.7, 0.13, 0.95, 0.25, 0.9, 0.5);
    throwUp(DROP, x * rate[SHOT], ago, 2.3, 0.1, 0.9, 0.4, 1.05, 0.6);
    throwUp(MIST, x * rate[CLOUD], ago, 2.9, 0.22, 0.42 * faint, 0.2, 0.75, 0.2);

    for (let q = some(x * rate[ROLLS]); q > 0; q--) {
      const secs = T * (0.6 + 0.8 * roll());
      if (secs < ago || !place(s, t, dt, front(B), false) || foam < 0.35) continue;
      const up = V * (0.05 + 0.4 * roll() * (0.15 + lump));
      const ahead = c * (0.96 + 0.2 * roll());
      const r = H * (0.05 + 0.075 * roll() * (0.4 + lump)) * big;
      const i = born(spawn(BOIL, hit[0], hit[1] + 0.25 * r, hit[2], nx * ahead + ex * (roll() - 0.5) * 0.25 * V, up, nz * ahead + ez * (roll() - 0.5) * 0.25 * V, secs, r, 0.7 + 0.25 * smooth01(1.2, 3, H), cn, cm, room), 0, 0);
      if (i < 0) continue;
      open[i] = 0.88;
      // Which way it lies: along the crest.
      const way = roll() < 0.5 ? 1 : -1;
      lieX[i] = ex * way * 1.5;
      lieZ[i] = ez * way * 1.5;
      spin[i] = 0;
    }
    for (let q = some(x * rate[LEAPS]); q > 0; q--) {
      const up = V * (0.25 + 0.55 * roll() * (0.4 + lump));
      const what = roll() < s.jets ? SPIKE : DROP;
      const secs = what === SPIKE ? sheetLife(up) : T * (0.9 + 0.8 * roll());
      if (secs < ago || !place(s, t, dt, front(B), false) || foam < 0.3) continue;
      const ahead = c * (0.95 + 0.4 * roll());
      born(spawn(what, hit[0], hit[1], hit[2], nx * ahead + ex * (roll() - 0.5) * 0.5 * V, up, nz * ahead + ez * (roll() - 0.5) * 0.5 * V, secs, Math.min(grain * 1.2, H * (0.05 + 0.05 * roll()) * big), 0.9, cn, cm, room), 0, 1);
    }
    for (let q = some(x * rate[STEAM]); q > 0; q--) {
      // A breath over the white water, and no bank of fog: from land the next wave is seen through it.
      const secs = T * (1.5 + 1.5 * roll());
      if (secs < ago || !place(s, t, dt, -0.4 + 2 * roll(), false)) continue;
      born(spawn(roll() < 0.5 ? VEIL : MIST, hit[0], hit[1], hit[2], cn * 0.8, V * (0.08 + 0.24 * roll()), cm * 0.8, secs, H * (0.11 + 0.1 * roll()) * fog, 0.27 * faint, cn, cm, room), 0.04, 1);
    }
    if (ago === 0 && s.gasp > 0 && roll() < s.gasp * dt) breathe(s.a + nx * (t - s.mid) * c, s.b + nz * (t - s.mid) * c, 0, t);
  };

  /** Every stretch of crest that breaks between t - dt and t, near and far. */
  const waves = (t: number, dt: number, ago: number): void => {
    const { at, enter, first, slices, perSlice } = reef;
    // Which pieces has a crest come in over since the last look? After a jump, the ones it is still on as well.
    let since = t - seen;
    if (!(since >= 0 && since < 1)) {
      busy = 0;
      since = dt + 1.5;
    }
    seen = t;
    const q1 = t / perSlice;
    const q0 = (t - since) / perSlice;
    for (let q = Math.floor(q0); q <= q1; q++) {
      // The period is not a whole number of slices: go by time, slice by slice.
      const at0 = q * perSlice;
      const turnAt = Math.floor(at0 / P) * P;
      const s = Math.min(slices - 1, Math.floor((at0 - turnAt) / perSlice));
      for (let o = first[s]; o < first[s + 1]; o++) {
        const when = turnAt + enter[o];
        if (when > t - since && when <= t) begin(at[o], when);
      }
    }
    // Near the top of the budget it thins out evenly instead of stopping dead.
    const share = 1 - 0.97 * smooth01(0.72, 1, n / (cap * (1 - RESERVE)));
    for (let i = 0; i < busy; i++) {
      const s = lines[i];
      const from = Math.max(s.in, t - dt);
      const to = Math.min(s.out, t);
      if (to > from) throwFrom(s, to, to - from, share, ago);
      if (t >= s.out) {
        lines[i--] = lines[--busy];
        lines[busy] = s;
      }
    }
  };

  // ---------- the breath of the tube ----------

  /** The rider at the last look: where he is, how fast he goes, and where his water rests. */
  const was: V3 = [NaN, 0, 0];
  const going: V3 = [0, 0, 0];
  const rest: [number, number] = [0, 0];

  const spits: Spit[] = [0, 1, 2].map(() => ({ k: NaN, from: -99, until: -99, a: 0, b: 0, side: 1, H: 1, after: 0 }));

  /** From (a, b) on a crest, along it to the mouth of the tube: the place where the lip is just landing. False if there is none near. */
  const mouth: [number, number] = [0, 0];
  const findMouth = (a: number, b: number, side: number, t: number, stride: number, most: number): boolean => {
    let w = sea.state(a, b, t, w1);
    const k = w.k;
    let way = 1;
    for (let q = 0; q < most; q++) {
      a -= w.nx * w.s;
      b -= w.nz * w.s;
      mouth[0] = a;
      mouth[1] = b;
      if (w.B > 0.9 && w.B < 1.04) return true;
      // Too far in, or out past it: turn round, in smaller steps.
      const want = w.B > 1 ? 1 : -1;
      if (want !== way) {
        way = want;
        stride *= 0.5;
      }
      a -= w.nz * side * way * stride;
      b += w.nx * side * way * stride;
      w = sea.state(a, b, t, w1);
      if (w.k !== k || w.depth < 0.5) return false;
    }
    return false;
  };

  /** A tube shuts and the air in it has to go somewhere. `side` 0: find out which way it opens. */
  const breathe = (a: number, b: number, side: number, t: number): void => {
    const w = sea.state(a, b, t, w1);
    const { k, nx, nz, H } = w;
    let free: Spit | null = null;
    for (const s of spits) {
      if (s.k === k && t - s.from < 2.2) return;
      if (s.until < t) free = s;
    }
    if (!free || H < 1.5) return;
    if (side === 0) {
      const one = sea.state(a - nz * H, b + nx * H, t, w1).B;
      const two = sea.state(a + nz * H, b - nx * H, t, w1).B;
      side = one < two ? 1 : -1;
    }
    if (!findMouth(a, b, side, t, 0.45 * H, 26)) return;
    free.k = k;
    free.from = t;
    free.until = t + 0.42 + 0.34 * Math.sqrt(H / G);
    free.a = mouth[0];
    free.b = mouth[1];
    free.side = side;
    free.H = H;
    free.after = 0;
  };

  /** He comes out of a tube, and what he shared it with comes out after him: past him, on both sides. */
  const chase = (s: Spit, t: number, dt: number): void => {
    const { nx, nz, c, H } = sea.state(rest[0], rest[1], t, w0);
    const ex = -nz * s.side;
    const ez = nx * s.side;
    const h = Math.min(6, Math.max(2, H));
    const along = Math.max(6, going[0] * ex + going[2] * ez);
    const blow = Math.sin(Math.PI * Math.min(1, 0.2 + (0.8 * (t - s.from)) / (s.until - s.from)));
    for (let q = some(dt * (440 + 980 * s.after) * blow * tier.many ** 0.75); q > 0; q--) {
      // Round him, never through him: he has to be seen in it. The drops in it are fine rain: so near the eye a bigger picture of them would be a scratch.
      const back = 2.5 + 7 * roll();
      const a = roll() * 6.283;
      const wide = (0.2 + 0.4 * Math.sqrt(roll())) * h;
      // More of it on the open side, and above him: the rest is wave.
      const out = (0.35 + 0.65 * Math.cos(a)) * wide;
      const go = along + 7 + (8 + 10 * s.after) * roll();
      const mist = roll() < 0.55;
      const i = spawn(mist ? BREATH : DROP, was[0] - ex * back + nx * out, was[1] + 0.4 + (0.25 + 0.7 * Math.sin(a)) * wide, was[2] - ez * back + nz * out, ex * go + nx * c * (1 + 0.12 * roll()), (roll() - 0.3) * 2.4, ez * go + nz * c * (1 + 0.12 * roll()),
        mist ? 0.5 + 0.7 * roll() : 0.4 + 0.5 * roll(), (mist ? 0.2 + 0.22 * roll() : 0.035 + 0.075 * roll() ** 2) * tier.big ** 0.7, mist ? 0.22 + 0.12 * s.after : 0.65, going[0], going[2], cap);
      if (i < 0) return;
      lookAt(i, t);
      next[i] = 0;
      // On the side of the wall there is no room for it.
      if (off[i] < 0.1 + (mist ? size[i] : 0)) n--;
    }
  };

  const spitting = (t: number, dt: number): void => {
    for (const s of spits) {
      if (s.until <= t || s.from > t) continue;
      if (s.after > 0) {
        chase(s, t, dt);
        continue;
      }
      let w = sea.state(s.a, s.b, t, w0);
      if (w.k !== s.k) {
        s.until = -99;
        continue;
      }
      s.a -= w.nx * w.s;
      s.b -= w.nz * w.s;
      // The mouth runs along the crest as the wave peels.
      if (findMouth(s.a, s.b, s.side, t, 0.12 * s.H, 6)) {
        s.a = mouth[0];
        s.b = mouth[1];
      }
      w = sea.state(s.a, s.b, t, w0);
      const { nx, nz, c } = w;
      const H = s.H;
      const ex = -nz * s.side;
      const ez = nx * s.side;
      const u = (t - s.from) / (s.until - s.from);
      const blow = Math.sin(Math.PI * Math.min(1, 0.08 + u * 0.92)) ** 0.8;
      const d = Math.hypot(s.a - eye[0], s.b - eye[2]) / H;
      if (d > 40) continue;
      const big = Math.max(1, d * 0.085) * tier.big;
      for (let q = some((dt * 540 * blow * tier.many) / Math.max(1, d * 0.085) ** 2); q > 0; q--) {
        const deep = roll() * 1.1 * H;
        const a = roll() * 6.283;
        const r = Math.sqrt(roll());
        const x = 0.92 * H + Math.cos(a) * r * 0.34 * H;
        const y = 0.17 * H + Math.sin(a) * r * 0.27 * H;
        const go = c * 1.15 + (5 + 11 * roll()) * Math.sqrt(H / 5) * (0.5 + 0.5 * blow);
        const wild = 0.12 * go;
        const kk = roll() < 0.6 ? BREATH : roll() < 0.7 ? DROP : SPIKE;
        const i = spawn(kk, s.a + nx * x - ex * deep, y, s.b + nz * x - ez * deep, ex * go + nx * c * 1.03 + (roll() - 0.5) * wild, (roll() - 0.35) * wild, ez * go + nz * c * 1.03 + (roll() - 0.5) * wild,
          kk === BREATH ? 0.9 + 1.5 * roll() : 0.5 + 0.7 * roll(), H * (kk === BREATH ? 0.06 + 0.08 * roll() : 0.03 + 0.03 * roll()) * big, kk === BREATH ? 0.3 : 0.85, c * nx, c * nz, Math.floor(cap * 0.92));
        if (i < 0) break;
        lookAt(i, t);
        sun[i] = shade[i] = Math.min(sun[i], 0.7);
        next[i] = 0;
      }
    }
  };

  // ---------- the board ----------

  /** The board during this frame: where it was at its start, and is; its axes; how fast it goes; how fast the sea under it goes. */
  const deck = {
    x: 0, y: 0, z: 0, x0: 0, y0: 0, z0: 0,
    rightX: 0, rightY: 0, rightZ: 0, upX: 0, upY: 1, upZ: 0, aheadX: 0, aheadY: 0, aheadZ: -1,
    vx: 0, vy: 0, vz: 0, fx: 0, fy: 0, fz: 0,
    dry: false, big: 1, dt: 0,
  };
  /**
   * From a spot on the board (metres to the right, forward), `when` in the
   * frame, 0 to 1: the water's own speed, a share of what the board has over
   * it, and a throw along the board's axes.
   */
  const fling = (k: number, when: number, right: number, ahead: number, keep0: number, side: number, rise: number, along: number, secs: number, half: number, alpha: number): number => {
    const d = deck;
    const i = spawn(
      k,
      d.x0 + (d.x - d.x0) * when + d.rightX * right + d.aheadX * ahead,
      d.y0 + (d.y - d.y0) * when + d.rightY * right + d.aheadY * ahead + 0.03,
      d.z0 + (d.z - d.z0) * when + d.rightZ * right + d.aheadZ * ahead,
      d.fx + (d.vx - d.fx) * keep0 + d.rightX * side + d.upX * rise + d.aheadX * along,
      d.fy + (d.vy - d.fy) * keep0 + d.rightY * side + d.upY * rise + d.aheadY * along,
      d.fz + (d.vz - d.fz) * keep0 + d.rightZ * side + d.upZ * rise + d.aheadZ * along,
      secs, half * d.big, alpha, d.vx * 0.8, d.vz * 0.8, cap,
    );
    if (i < 0) return i;
    if (!d.dry) leave(i);
    // The step that follows takes everything on by the whole frame, and this one was not there yet when it began.
    const early = when * d.dt;
    age[i] = -early;
    off[i] -= (nX[i] * vx[i] + nY[i] * vy[i] + nZ[i] * vz[i] - comes[i]) * early;
    px[i] -= vx[i] * early;
    py[i] -= vy[i] * early;
    pz[i] -= vz[i] * early;
    return i;
  };

  /**
   * How bright the wing of the board looks from here: it is a sheet, with a
   * side to the sun and a side to the eye. Lit from our side it is white;
   * with the sun behind it, it hangs there dark, and only its thin places glow.
   */
  const wingLight = (outside: number, flat: number, steep: number): number => {
    const d = deck;
    const sunDir = air.uSunDir.value;
    // The side that faces up, and in towards him.
    const x = d.upX * flat - d.rightX * outside * steep;
    const y = d.upY * flat - d.rightY * outside * steep;
    const z = d.upZ * flat - d.rightZ * outside * steep;
    const ex = eye[0] - d.x;
    const ey = eye[1] - d.y;
    const ez = eye[2] - d.z;
    const seen = (x * ex + y * ey + z * ez) / (Math.hypot(ex, ey, ez) + 1e-6);
    const lit = x * sunDir.x + y * sunDir.y + z * sunDir.z;
    return 0.76 + 0.34 * lit * Math.max(-1, Math.min(1, seen * 2.5));
  };

  /** The water he is in, m/s along the sea: the air in it goes with that. */
  let carryX = 0;
  let carryZ = 0;
  /**
   * One cloud of it, so far from a place, in water this wild (m/s). `loose`,
   * 0..1: how little of it there is. A white-out is clouds that have run into
   * one; a cloud by itself would be a ball of wool, so where there is little
   * of it, it is strings of single bubbles in a haze of small ones.
   */
  const bubble = (x: number, y: number, z: number, away: number, wild: number, half: number, loose: number): void => {
    const a = roll() * 6.283;
    const v = roll() * 2 - 1;
    const h = Math.sqrt(1 - v * v);
    const cx = Math.cos(a) * h;
    const cz = Math.sin(a) * h;
    // Clouds of it; and single ones, on their way up. It holds together only in the thick of it, right round him: what is torn off that is haze.
    const single = roll() < 0.45 + 0.25 * loose;
    const fine = !single && roll() < Math.max(3 * loose, 1.5 * smooth01(1.2, 2.6, away));
    const thick = !single && !fine;
    // It is wrung round him, and driven down before it can rise.
    const round = (roll() < 0.5 ? -1 : 1) * wild * (thick ? 0.4 : 1);
    const secs = (0.6 + 1.3 * roll()) * (thick ? 0.6 : 1);
    const r = half * (0.5 + 0.9 * roll()) * (1 - 0.5 * loose) * tier.big ** 0.5;
    const down = -wild * roll() * 0.7;
    // What is thick hangs in a haze of its own: bubbles have no skin round them.
    for (let q = thick ? 1 : 0; q >= 0; q--) {
      const haze = fine || q === 1;
      const i = spawn(haze ? FIZZ : BUBBLES, x + cx * away, y + v * away * 0.75, z + cz * away, carryX - cz * round, down, carryZ + cx * round, secs, r * (haze ? 1.5 : single ? 0.7 : 1), 0.8, 0, 0, cap);
      if (i < 0) return;
      lookAt(i, last);
      open[i] = 0.55 + 0.45 * roll();
      if (single) cell[i] = 6 + Math.floor(roll() * 3);
      if (haze) thins[i] = 0.04;
      glow[i] = 0.5 + 0.9 * roll();
    }
  };
  /** He is on his own feet, or swims: not on the board, and not thrown off it. */
  let afoot = false;
  /** The air he has taken down with him and has not lost yet, 0..1. */
  let gulp = 0;
  /** In the water with him, fallen or swimming, for `since` seconds. `chest`: how high over his feet the middle of him is, m. `seen`: by an eye that is down there too. */
  const drown = (chest: number, seen: boolean, since: number, t: number, dt: number): void => {
    const { x0, y0, z0, x, y, z } = deck;
    const many = dt * tier.many ** 0.75;
    let top = Infinity;
    if (afoot) {
      // A wave that has thrown him takes him along with its water. When he swims, what comes off him stays where it is.
      feel(rest[0], rest[1], t);
      carryX = bed.u;
      carryZ = bed.w;
      top = bed.y - 0.15;
      // He is out of it again.
      if (y > bed.y + 0.5) gulp = 0;
    }
    if (seen) {
      // For as long as the wave is over him, it is white all round.
      const w = sea.state(rest[0], rest[1], t, w0);
      const wild = Math.max(0, 1 - Math.abs(w.sigma) / 2.5) * smooth01(-0.2, 0.8, w.B) * smooth01(0.3, 1, w.H);
      // He takes it down with him, and it grows from him outwards: the first clouds of it, far off, would each hang there by themselves.
      const wide = 2.7 * Math.min(1, 0.25 + since / 0.6);
      for (let q = some(many * 150 * wild * (2 - wild)); q > 0; q--) bubble(x, y + chest, z, 0.5 + wide * roll(), 1 + 3 * wild, 0.3 + 0.03 * w.H, 1 - wild);
    }
    // Who jumps in from a height takes air down with him, and it comes off him in a tail.
    for (let q = some(many * 330 * gulp); q > 0; q--) {
      const back = roll();
      bubble(x + (x0 - x) * back, Math.min(top, y + (y0 - y) * back + chest), z + (z0 - z) * back, 0.1 + 0.5 * roll(), 0.6, 0.22, 1 - 0.6 * gulp);
    }
    // And after that, now and then, a little of his breath.
    gulp = Math.max(gulp * Math.exp(-dt / 0.4), afoot && seen && y + chest < top ? 0.008 : 0);
  };

  /** What the rail, the tail, the jet and the nose throw. Metres and m/s: a board is a board on every wave. */
  const board = (frame: Frame, t: number, dt: number): void => {
    const { pos, vel, forward: fw, up, pose, jet, spray, spraySide } = frame.rider;
    const moved = Math.hypot(pos[0] - was[0], pos[1] - was[1], pos[2] - was[2]);
    const d = deck;
    d.x0 = was[0];
    d.y0 = was[1];
    d.z0 = was[2];
    d.x = was[0] = pos[0];
    d.y = was[1] = pos[1];
    d.z = was[2] = pos[2];
    d.vx = going[0] = vel[0];
    d.vy = going[1] = vel[1];
    d.vz = going[2] = vel[2];
    rest[0] = frame.rider.rest[0];
    rest[1] = frame.rider.rest[1];
    carryX = vel[0];
    carryZ = vel[2];
    afoot = pose.mode === "off";
    const none = pose.mode === "fall" || afoot;
    if (!none || !(moved < 6)) gulp = 0;
    else if (gulp > 0.004 || frame.camera.under > 0.01) drown(afoot ? CHEST : 0, frame.camera.under > 0.01, pose.modeTime, t, dt);
    if (none || !(moved < 6)) return;
    const far = Math.hypot(pos[0] - eye[0], pos[1] - eye[1], pos[2] - eye[2]);
    if (far > 160) return;
    const v = Math.hypot(vel[0], vel[1], vel[2]);
    const fast = pose.speed;
    const many = tier.many ** 0.75 * dt;
    d.big = tier.big ** 0.7;
    d.dt = dt;
    // To the rider's right, along the deck.
    d.rightX = fw[1] * up[2] - fw[2] * up[1];
    d.rightY = fw[2] * up[0] - fw[0] * up[2];
    d.rightZ = fw[0] * up[1] - fw[1] * up[0];
    d.upX = up[0];
    d.upY = up[1];
    d.upZ = up[2];
    d.aheadX = fw[0];
    d.aheadY = fw[1];
    d.aheadZ = fw[2];
    // Whatever leaves the board was sea a moment ago, and the sea is climbing the face.
    feel(rest[0], rest[1], t);
    d.dry = pose.mode === "air";
    d.fx = d.dry ? 0 : bed.u;
    d.fy = d.dry ? 0 : bed.v;
    d.fz = d.dry ? 0 : bed.w;
    if (d.dry) {
      // It drips.
      for (let q = some(many * 60 * Math.max(0, 1 - pose.modeTime / 1.2)); q > 0; q--) fling(DROP, roll(), (roll() - 0.5) * 0.5, (roll() - 0.6) * 1.6, 0.92, (roll() - 0.5) * 0.8, -0.6 * roll(), 0, 0.5 + 0.4 * roll(), 0.05 + 0.06 * roll(), 0.7);
      return;
    }

    // The rail. A board on its edge is a slanted plate, and what runs into a plate leaves along it about as
    // fast as it came, only turned aside: a little where it slips off behind, most of a right angle where the
    // rail digs. So all of it flies in one plane, the board's own, and it hangs together: a wing, not a
    // splash. What is turned the furthest is also taken along the most, so the wing stands beside him.
    const s = spray * spray * (0.55 + 0.45 * spray);
    if (s > 0.004) {
      const outside = -spraySide;
      const force = Math.min(24, fast);
      const tilt = 0.5 + 0.38 * spray;
      const flat = Math.cos(tilt);
      const steep = Math.sin(tilt);
      const light = wingLight(outside, flat, steep);
      const wide = 0.7 + 0.035 * force;
      for (let q = some(many * 680 * s); q > 0; q--) {
        const when = roll();
        const at = t - dt * (1 - when);
        // It comes in surges, and at its rim every surge runs out in fingers.
        const surge = 0.86 + 0.34 * noise(at * 6.3, 3.7) + 0.2 * noise(at * 17, 8.1);
        const k = roll() ** 0.62;
        if (k > 0.55 && roll() < (k - 0.45) * 1.5 * (0.5 - noise(at * 29, 5.3) - 0.5 * noise(at * 61, 1.9))) continue;
        const round = (0.1 + (0.35 + 0.65 * spray) * k * surge) * (0.97 + 0.06 * roll());
        const thrown = force * 0.74 * Math.sin(round);
        const aside = outside * thrown * flat;
        const rise = thrown * steep + (roll() - 0.5) * 0.05 * force;
        const drops = roll() < 0.22 + 0.4 * k;
        const secs = drops ? 0.25 + (2 * rise * (0.75 + 0.4 * roll())) / G : sheetLife(rise) * (0.8 + 0.3 * roll());
        const i = fling(drops ? DROP : roll() < 0.8 * (k - 0.35) ? SPIKE : SHEET, when, spraySide * 0.22 * (1 - k), 0.35 - 1.3 * roll(), 1 - Math.cos(round), aside, rise, 0, secs, (drops ? 0.13 + 0.15 * roll() : 0.13 + 0.2 * k + 0.05 * roll()) * wide, drops ? 0.85 : 0.5 + 0.35 * k);
        if (i < 0) break;
        // It leaves the rail clear as glass, and is white by the time it tears.
        dawn[i] = 0.05 + 0.11 * roll();
        // Thick at the foot, where the light has far to go through it; the rim stands free.
        open[i] = Math.min(1, light * (0.8 + 0.28 * k) * (0.94 + 0.4 * noise(at * 9, k * 2.2)));
      }
      for (let q = some(many * 130 * s); q > 0; q--) {
        // The thin lip of water that runs up the inside rail itself.
        const i = fling(SHEET, roll(), spraySide * 0.27, 0.55 - 0.8 * roll(), 0.8, spraySide * force * (0.05 + 0.08 * roll()), force * (0.05 + 0.08 * roll()), 0, 0.2 + 0.22 * roll(), 0.08 + 0.08 * roll(), 0.6);
        if (i >= 0) open[i] = 0.8;
      }
      for (let q = some(many * 90 * s); q > 0; q--) {
        // The finest of it is not thrown, it is left behind: a breath along the wing.
        const k = 0.3 + 0.6 * roll();
        const i = fling(MIST, roll(), 0, -0.6 - 0.4 * roll(), 0.3 * k, outside * force * 0.42 * k * flat, force * 0.42 * k * steep, 0, 0.6 + 0.7 * roll(), 0.24 + 0.26 * roll(), 0.12);
        if (i >= 0) open[i] = Math.min(1, light + 0.15);
      }
    }

    // The tail: the jet's own stream, and the thin feather any fast board draws.
    const jetting = jet * smooth01(1, 6, v);
    for (let q = some(many * (210 * jetting + 70 * smooth01(7, 16, fast))); q > 0; q--) {
      const own = roll() < (210 * jetting) / (210 * jetting + 70);
      const k = roll() < 0.3 ? SHEET : DROP;
      if (own) fling(k, roll(), (roll() - 0.5) * 0.16, -1.02, 0.45, (roll() - 0.5) * 1.5, (1.2 + 3.4 * roll()) * (0.5 + 0.5 * jet), -2.2 * roll(), 0.25 + 0.45 * roll(), 0.08 + 0.11 * roll(), 0.75);
      else fling(k, roll(), (roll() - 0.5) * 0.3, -0.95, 0.6, (roll() - 0.5) * fast * 0.1, fast * (0.03 + 0.09 * roll()), 0, 0.22 + 0.33 * roll(), 0.06 + 0.09 * roll(), 0.7);
    }

    // The nose and the front of both rails, where it slaps the chop.
    const slap = smooth01(4, 13, fast) * (0.35 + 1.5 * Math.min(1.6, Math.abs(pose.shock)));
    for (let q = some(many * 70 * slap); q > 0; q--) {
      const side = roll() < 0.5 ? -1 : 1;
      fling(roll() < 0.25 ? SHEET : DROP, roll(), side * 0.26, 0.65 * roll() + 0.05, 0.78, side * (0.8 + 2.4 * roll()), 0.5 + 1.8 * roll(), 0, 0.3 + 0.4 * roll(), 0.06 + 0.09 * roll(), 0.75);
    }
  };

  // ---------- time ----------

  const keep = KINDS.map(() => 0);
  /** What carries each kind along: the wind, or the water that has him. */
  const airX = KINDS.map(() => 0);
  const airZ = KINDS.map(() => 0);
  const stirX = new Float32Array(EDDIES);
  const stirY = new Float32Array(EDDIES);
  const stirZ = new Float32Array(EDDIES);
  const step = (dt: number, t: number): void => {
    for (let e = 0; e < EDDIES; e++) {
      stirX[e] = dt * Math.sin(e * 2.399 + t * (1.4 + 0.013 * e));
      stirY[e] = dt * 0.6 * Math.sin(e * 4.171 + t * (2.6 - 0.011 * e));
      stirZ[e] = dt * Math.sin(e * 5.311 + t * (1.1 + 0.017 * e));
    }
    const glide = Math.exp(-10 * dt);
    const gust = 1 + 0.22 * Math.sin(t * 0.7) + 0.14 * Math.sin(t * 1.9 + 1);
    for (let k = 0; k < KINDS.length; k++) {
      keep[k] = Math.exp(-KINDS[k].drag * dt);
      const wet = inWater(k);
      airX[k] = wet ? carryX : WIND[0] * gust * KINDS[k].wind;
      airZ[k] = wet ? carryZ : WIND[2] * gust * KINDS[k].wind;
    }
    for (let i = 0; i < n; i++) {
      const old = age[i] + dt;
      // Said this way round, what has no end that is a number ends now.
      if (!(old < life[i])) {
        drop(i--);
        continue;
      }
      age[i] = old;
      const k = kind[i];
      const q = KINDS[k];
      const heavy = q.fall > 0.5;
      const h = keep[k];
      const e = eddy[i];
      const wx = airX[k];
      const wz = airZ[k];
      next[i] -= dt;
      let wy = lift[i] * (heavy ? 0.25 : 1);
      if (next[i] <= 0) {
        // It looks at the place where it will be by the next look, and until then
        // its distance glides to the one it saw there. A wave is bent and changes
        // as it goes: from what is under it now it could not tell, and it would jump.
        // What is far off is small, and can do with fewer looks.
        const T = Math.max(dt, soon[i] * (1 + Math.min(1.4, Math.hypot(px[i] - eye[0], pz[i] - eye[2]) / 80)));
        const own = (1 - Math.exp(-q.drag * T)) / (q.drag * T);
        const u = wx + (vx[i] - wx) * own;
        const v = wy + (vy[i] - wy) * own - 0.5 * G * q.fall * T;
        const w = wz + (vz[i] - wz) * own;
        const then = look(i, px[i] + u * T, py[i] + v * T, pz[i] + w * T, t + T);
        comes[i] = nX[i] * u + nY[i] * v + nZ[i] * w - (then - off[i]) / T;
        next[i] = T;
      }
      sun[i] = shade[i] + (sun[i] - shade[i]) * glide;
      wave[i] = hill[i] + (wave[i] - hill[i]) * glide;
      cave[i] = den[i] + (cave[i] - den[i]) * glide;
      lift[i] += (loft[i] - lift[i]) * Math.min(1, dt / next[i]);
      wy = lift[i] * (heavy ? 0.25 : 1);
      const u = wx + (vx[i] - wx) * h + q.stir * stirX[e];
      let v = wy + (vy[i] - wy) * h - G * q.fall * dt + q.stir * stirY[e];
      const w = wz + (vz[i] - wz) * h + q.stir * stirZ[e];
      px[i] += u * dt;
      py[i] += v * dt;
      pz[i] += w * dt;
      turn[i] += spin[i] * dt;
      const d = off[i] + (nX[i] * u + nY[i] * v + nZ[i] * w - comes[i]) * dt;
      off[i] = d;
      if (d < 0 && !inWater(k)) {
        if (!heavy) {
          // Mist cannot sink into the sea: it is carried along by it.
          const out = -d * Math.min(1, dt * 6);
          px[i] += nX[i] * out;
          py[i] += nY[i] * out;
          pz[i] += nZ[i] * out;
          off[i] = d + out;
          if (v < 0) v = 0;
        } else if (v < 0 && d < -0.6 * size[i] - 0.1) {
          drop(i--);
          continue;
        }
      }
      vx[i] = u;
      vy[i] = v;
      vz[i] = w;
    }
  };

  // ---------- the eye in the tube ----------

  /** 0..1: the eye is under a lip, and how high that wave is. */
  let tucked = 0;
  let hood = 1;
  const underLip = (t: number): void => {
    const w = sea.state(eye[0], eye[2], t, w0);
    hood = Math.max(1, w.H);
    const x = w.s / hood;
    tucked = w.K * smooth01(0.3, 0.6, w.B) * (1 - smooth01(2.3, 2.8, w.B)) * smooth01(0.1, 0.35, x) * (1 - smooth01(1.3, 1.6, x)) * (1 - smooth01(0.5, 0.68, eye[1] / hood));
  };

  /** He is not lost behind his own spray; only a wave that has him may swallow him. */
  const CLEAR = 0.97;
  /** On the way from him to the eye, so many wave heights along, it is looked whether a wave stands there. */
  const SIGHT = [0.35, 0.7, 1.1, 1.6] as const;
  /** How far he lies over in the turn, radians to his right. */
  let lean = 0;
  const lookFor = (frame: Frame, t: number, dt: number): void => {
    const { pos, up, pose } = frame.rider;
    // His chest: lower when he crouches; and he lies down in a turn, with his head a metre inside the board. He
    // is not there at once, though: this follows the figure on the board (gait/ride.ts) to a hand's breadth.
    const over = pose.mode === "air" ? 0 : 1.07 * Math.max(-1, Math.min(1, 0.5 * pose.rail + 0.72 * pose.turn));
    lean += (over - lean) * (1 - Math.exp(-7.5 * dt));
    // What is carried on from frame to frame gets over a frame that is not a number.
    if (!Number.isFinite(lean)) lean = 0;
    const h = pose.mode === "off" ? CHEST : 0.75 - 0.2 * pose.crouch;
    const c = Math.cos(lean);
    const s = Math.sin(lean);
    lie.set(up[0] * c + deck.rightX * s, up[1] * c + deck.rightY * s, up[2] * c + deck.rightZ * s);
    const x = pos[0] + lie.x * h;
    const y = pos[1] + lie.y * h;
    const z = pos[2] + lie.z * h;
    const far = Math.hypot(eye[0] - x, eye[1] - y, eye[2] - z);
    // From far away it would be a hole in the wave with a little man in it.
    let to = CLEAR * (1 - 0.8 * smooth01(16, 40, far));
    // When it has him it has him. Under water he comes out of the white again, tumbling.
    if (pose.mode === "fall") to = frame.camera.under > 0.5 ? 0.75 : 0;
    // Behind the wave there is nobody to be seen, and a gap in its spray would be a dark spot.
    const { H, B, sigma } = sea.state(rest[0], rest[1], t, w0);
    // On his feet, with no wave about that throws anything as high as he is, there is nothing before him but what his own feet throw up. That is to be seen.
    if (afoot && frame.camera.under < 0.5) to *= smooth01(0.6, 1.4, H) * smooth01(-0.6, -0.2, B) * (1 - smooth01(3, 5, Math.abs(sigma)));
    for (let q = 0; q < SIGHT.length; q++) {
      const k = (SIGHT[q] * H) / far;
      if (to > 0 && k < 0.9 && pose.mode !== "fall" && look(PROBE, x + (eye[0] - x) * k, y + (eye[1] - y) * k, z + (eye[2] - z) * k, t) < -0.5) to = 0;
    }
    const way = him.w + (to - him.w) * (1 - Math.exp(-7 * dt));
    him.set(x, y, z, Number.isFinite(way) ? way : 0);
  };

  // ---------- far to near ----------

  const BINS = 512;
  const bin = new Uint16Array(MOST);
  const heads = new Uint32Array(BINS + 1);
  const order = new Uint16Array(MOST);
  const depth = new Float32Array(MOST);
  const write = (): void => {
    heads.fill(0);
    let shown = 0;
    for (let i = 0; i < n; i++) {
      const d = (px[i] - eye[0]) * gaze[0] + (py[i] - eye[1]) * gaze[1] + (pz[i] - eye[2]) * gaze[2];
      depth[i] = d;
      // Behind the eye; or behind the curtain, when the eye is under the lip: the water is a thin sheet and would be pierced.
      if (d < -size[i] * 2 || (outer[i] === 1 && tucked > 0.98 && d < 4 * hood)) {
        bin[i] = BINS;
        continue;
      }
      // Finer close by, where the eye can tell.
      const b = BINS - 1 - Math.min(BINS - 1, Math.floor(Math.sqrt(Math.max(0, d)) * 13));
      bin[i] = b;
      heads[b + 1]++;
      shown++;
    }
    for (let b = 0; b < BINS; b++) heads[b + 1] += heads[b];
    for (let i = 0; i < n; i++) if (bin[i] < BINS) order[heads[bin[i]]++] = i;
    let o = 0;
    for (let q = 0; q < shown; q++, o += FLOATS) {
      const i = order[q];
      const k = KINDS[kind[i]];
      const u = age[i] / life[i];
      const grown = 1 + k.swell * Math.sqrt(u);
      const r = size[i] * grown;
      inst[o] = px[i];
      inst[o + 1] = py[i];
      inst[o + 2] = pz[i];
      inst[o + 3] = r;
      // Which side of its picture a long one shows, for as long as it lives: one that turns over in the air is a flicker.
      const side = eddy[i] % 2 ? 1 : -1;
      if (k.streak > 0) {
        let ax = (vx[i] - rx[i]) * k.streak;
        // Spindrift is combed by the wind, but no two pieces of it lie the same way.
        let ay = (kind[i] === VEIL ? vy[i] * 0.6 + spin[i] * 3 : vy[i]) * k.streak;
        let az = (vz[i] - rz[i]) * k.streak;
        const l = Math.sqrt(ax * ax + ay * ay + az * az) + 1e-5;
        const m = Math.min(1, (k.longest * r) / l);
        ax *= m;
        ay *= m;
        az *= m;
        inst[o + 4] = ax;
        inst[o + 5] = ay;
        inst[o + 6] = az + 1e-5;
        inst[o + 7] = side;
      } else if (lieX[i] !== 0 || lieY[i] !== 0 || lieZ[i] !== 0) {
        inst[o + 4] = lieX[i] * r;
        inst[o + 5] = lieY[i] * r + 1e-5;
        inst[o + 6] = lieZ[i] * r;
        inst[o + 7] = side;
      } else {
        inst[o + 4] = inst[o + 5] = inst[o + 6] = 0;
        inst[o + 7] = turn[i];
      }
      const dry = inWater(kind[i]) ? SUNK + Math.max(0, -off[i]) : off[i];
      const over = thins[i] > 0 ? Math.min(1, Math.max(0, dry / thins[i])) : 1;
      let fade = Math.min(1, age[i] / dawn[i]) * (1 - u * u) * tier.dense * over;
      // What the wind takes off a wave is all there is of it: as it spreads it gets thin.
      if (thins[i] > 0) fade *= 1.35 / grown;
      if (tucked > 0) {
        if (outer[i] === 1) fade *= 1 - tucked * (1 - smooth01(4 * hood, 9 * hood, depth[i]));
        // The way out must be seen through the breath.
        else if (kind[i] === BREATH) fade *= 1 - 0.6 * tucked;
      }
      inst[o + 8] = Math.min(1, much[i] * fade);
      inst[o + 9] = k.erode * u;
      const lit = open[i] + (1 - open[i]) * u * u;
      // Two in one: the sun, less than 2, on top of twice the quarter metres of wave.
      inst[o + 10] = Math.min(1.99, sun[i] * lit) + 2 * Math.round(4 * wave[i]);
      // Under a roof it sees less of the sky.
      inst[o + 11] = cell[i] + 0.99 * Math.min(1, lit * (1 - 0.36 * cave[i]));
      inst[o + 12] = dry;
      inst[o + 13] = nX[i];
      inst[o + 14] = nZ[i];
      const spark = glow[i] * Math.max(0, 1 - age[i] / 1.1);
      inst[o + 15] = nY[i] < 0 ? -1 - spark : spark;
    }
    geometry.instanceCount = shown;
    // With his back to the sea there is nothing to send, and a range of no length would be taken for all of it.
    if (shown === 0) return;
    buffer.clearUpdateRanges();
    buffer.addUpdateRange(0, shown * FLOATS);
    buffer.needsUpdate = true;
  };

  // ---------- the public side ----------

  const forward = (t: number, dt: number, ago: number): void => {
    waves(t, dt, ago);
    spitting(t, dt);
    step(dt, t);
  };

  const update = (frame: Frame): void => {
    const t = frame.time;
    const cam = frame.camera;
    const jump = Math.hypot(cam.pos[0] - eye[0], cam.pos[2] - eye[2]);
    for (let i = 0; i < 3; i++) {
      eye[i] = cam.pos[i];
      gaze[i] = cam.forward[i];
    }
    let dt = t - last;
    last = t;
    // A hair back is a clock that rounds, and nothing has happened since.
    if (dt < 0 && dt > -0.02) dt = 0;
    if (!(dt >= 0 && dt < 0.6) || jump > 90) {
      // Somewhere or somewhen else: let the last few seconds of spray happen now, so nothing starts from empty air.
      n = 0;
      seen = NaN;
      for (const s of spits) s.k = s.from = s.until = -99;
      for (let q = 40; q > 0; q--) forward(t - q * 0.09, 0.09, q * 0.09);
      dt = 0.09;
    }
    dt = Math.min(dt, 0.1);
    if (dt > 0) {
      board(frame, t, dt);
      forward(t, dt, 0);
    }
    // Out of the barrel, and the barrel after you.
    for (const e of frame.events) {
      if (e.k !== "barrel-out" || e.seconds < 0.6) continue;
      const { nx, nz } = sea.state(rest[0], rest[1], t, w0);
      const s = spits.reduce((x, y) => (y.until < x.until ? y : x));
      s.k = NaN;
      s.from = t;
      s.after = Math.min(1, 0.25 + e.seconds / 5);
      s.until = t + 0.45 + 0.35 * s.after;
      s.side = going[0] * -nz + going[2] * nx > 0 ? 1 : -1;
    }
    lookFor(frame, t, dt);
    underLip(t);
    write();
  };

  // A burst is never round: a few jets of it go further than the rest.
  const JETS = 7;
  const jetX = new Float32Array(JETS);
  const jetZ = new Float32Array(JETS);
  const jetUp = new Float32Array(JETS);
  const burst = (what: SprayBurst, pos: V3, force: number, dir?: V3): void => {
    if (!(force > 0) || !pos.every(Number.isFinite) || !Number.isFinite(last)) return;
    const few = Math.max(0.35, tier.many ** 0.7);
    const big = tier.big ** 0.7;
    // The water it leaps from: the rider's own when it is his splash, or whatever water has come to that place.
    let [a, , b] = pos;
    if (Math.hypot(pos[0] - was[0], pos[1] - was[1], pos[2] - was[2]) < 4) [a, b] = rest;
    else
      for (let q = 0; q < 3; q++) {
        const w = sea.at(a, b, last, w1);
        a += 0.8 * (pos[0] - w.x);
        b += 0.8 * (pos[2] - w.z);
      }
    feel(a, b, last);
    const { u: fx, v: fy, w: fz } = bed;
    const [dx, dy, dz] = dir ?? [fx, fy, fz];
    const s = air.uSunDir.value;
    const flat = Math.hypot(s.x, s.z) + 1e-6;
    for (let j = 0; j < JETS; j++) {
      const a = ((j + 0.8 * roll()) / JETS) * 6.283;
      const far = 0.35 + 0.95 * roll();
      jetX[j] = Math.cos(a) * far;
      jetZ[j] = Math.sin(a) * far;
      jetUp[j] = 0.5 + 0.75 * roll();
    }
    // The nearer the eye the finer it has to be: a picture of drops grows as it flies, and right before the lens those would be scraps of paper.
    const grain = 0.07 + 0.024 * Math.hypot(pos[0] - eye[0], pos[1] - eye[1], pos[2] - eye[2]);
    /** `out` and `up` m/s: how wide and how high it is thrown. `keep0`: the share of `dir` it goes on with. */
    const crown = (k: number, count: number, wide: number, out: number, rise: number, secs: number, size0: number, alpha: number, keep0: number): void => {
      const most = k === SPIKE ? grain * 1.25 : k === SHEET ? grain * 1.35 : k === DROP ? grain * 0.9 : Infinity;
      const half = Math.min(size0, most);
      for (let q = some(count * few * Math.min(2.5, (size0 / half) ** 1.3)); q > 0; q--) {
        const j = Math.floor(roll() * JETS);
        const share = Math.sqrt(roll());
        const loose = roll() * 6.283;
        const stray = 0.42 * Math.sqrt(roll());
        const x = jetX[j] * (0.35 + 0.65 * share) + Math.cos(loose) * stray;
        const z = jetZ[j] * (0.35 + 0.65 * share) + Math.sin(loose) * stray;
        // It comes up out of a patch of water, not out of a point: where it starts says only half of where it goes.
        const side = roll() * 6.283;
        const from = 0.75 * Math.sqrt(roll());
        const sx = (0.5 * x + Math.cos(side) * from) * wide;
        const sz = (0.5 * z + Math.sin(side) * from) * wide;
        const v = rise * (0.18 + 0.82 * share * jetUp[j]) * (0.8 + 0.35 * roll());
        // Lumps stay low, what is small goes far.
        const r = half * (0.6 + 0.8 * roll()) * (k === MIST ? 1 : 1.35 - 0.7 * share) * big;
        const i = spawn(k === PUFF && roll() < share * jetUp[j] ? PLUME : k, pos[0] + sx, pos[1] + 0.05, pos[2] + sz, x * out + fx + (dx - fx) * keep0, v + fy + Math.max(0, dy - fy) * keep0, z * out + fz + (dz - fz) * keep0, k === SHEET || k === SPIKE ? Math.min(secs, sheetLife(v)) : secs * (0.7 + 0.6 * roll()), r, alpha, fx + (dx - fx) * keep0, fz + (dz - fz) * keep0, cap);
        if (i < 0) return;
        leave(i);
        // The side towards the sun is bright; the far side and the foot stand in its shade.
        open[i] = 0.5 + 0.5 * smooth01(-0.7, 0.8, (x * s.x + z * s.z) / flat + 0.9 * (share * jetUp[j] - 0.4));
      }
    };
    if (what === "splash") {
      let f0 = Math.min(1, force);
      if (afoot) {
        // A foot that runs throws more than one that walks. And whoever comes from a height takes air down with him.
        if (f0 < 0.3) f0 = Math.min(0.28, f0 * Math.max(1, 0.4 + 0.07 * (dx * dx + dz * dz)));
        gulp = Math.max(gulp, smooth01(0, 8, -dy));
      }
      // A foot in the shallows or a hand that swims is none of a board coming down: under a third it is less of everything, and has no smoke.
      const s0 = Math.sqrt(Math.min(1, f0 / 0.3));
      const some0 = s0 ** 1.3;
      const half0 = s0 ** 1.4;
      // White where it leaves the water and nowhere else. What stands up out of that is jets of it and torn film, and one sees through them.
      crown(PUFF, 16 * f0 * s0 * s0, 0.3 * s0, (1 + 1.5 * f0) * s0, (0.9 + 1.7 * f0) * s0, 0.4, (0.15 + 0.13 * f0) * half0, 0.75, 0.35);
      crown(SPIKE, (10 + 42 * f0) * some0, 0.4 * s0, (1.9 + 4.2 * f0) * s0, (2.6 + 6.6 * f0) * s0, 0.9, (0.17 + 0.25 * f0) * half0, 0.95, 0.35);
      crown(SHEET, (12 + 16 * f0) * some0, 0.45 * s0, (2.2 + 4.6 * f0) * s0, (2.2 + 5.2 * f0) * s0, 0.8, (0.16 + 0.2 * f0) * half0, 0.9, 0.35);
      crown(DROP, (24 + 60 * f0) * some0, 0.5 * s0, (2.4 + 5 * f0) * s0, (2.8 + 6.6 * f0) * s0, 1.05, (0.14 + 0.16 * f0) * half0, 0.9, 0.35);
      crown(MIST, (4 + 6 * f0) * Math.max(0, 2 * s0 * s0 - 1), 0.9, 1.6 + 1.8 * f0, 1.7 + 2.4 * f0, 1.2, 0.45 + 0.35 * f0, 0.17, 0.3);
    } else if (what === "float") {
      crown(DROP, 46, 0.35, 2.3 * force, 4.8 * force, 0.95, 0.13, 1, 0.1);
      crown(SHEET, 18, 0.3, 1.7 * force, 3.8 * force, 0.8, 0.17, 0.95, 0.1);
      crown(MIST, 5, 0.3, 0.8, 1.4, 1.1, 0.35, 0.22, 0.1);
    } else {
      // Metres of wave. A fall digs a hole and the water comes back out of it; a lip comes down and goes outwards.
      const H = Math.min(15, Math.max(1, force));
      const V = Math.sqrt(G * H);
      const T = Math.sqrt(H / G);
      const down = what === "lip";
      // He takes the air down with him.
      if (!down) for (let q = some(90 * few); q > 0; q--) bubble(pos[0], pos[1] - 0.8, pos[2], 0.3 + 2.4 * roll(), 2 + 0.25 * H, 0.35 + 0.04 * H, 0);
      crown(PUFF, 26, 0.3 * H, V * (down ? 0.5 : 0.26), V * (down ? 0.28 : 0.36), 0.4 + 0.6 * T, 0.26 + 0.04 * H, 0.88, 0.3);
      crown(SPIKE, 64, 0.26 * H, V * (down ? 0.8 : 0.44), V * (down ? 0.72 : 1.1), 0.6 + 0.9 * T, 0.28 + 0.055 * H, 0.95, 0.3);
      crown(DROP, 68, 0.3 * H, V * (down ? 0.9 : 0.54), V * (down ? 0.8 : 1.2), 0.6 + 1.1 * T, 0.2 + 0.03 * H, 0.9, 0.3);
      crown(MIST, 12, 0.5 * H, V * 0.4, V * 0.5, 1.3 + 1.2 * T, 0.6 + 0.07 * H, 0.18, 0.3);
    }
  };

  return {
    group,
    update,
    burst,
    setQuality(q) {
      tier = TIER[q];
      cap = SPRAY_BUDGET[q];
      n = Math.min(n, cap);
    },
    dispose() {
      geometry.dispose();
      material.dispose();
      atlas.dispose();
      edge.dispose();
      group.clear();
      n = 0;
    },
    get count() {
      return n;
    },
  };
}
