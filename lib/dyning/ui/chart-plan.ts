/**
 * Where everything on the chart goes, for a page of any size: which part of
 * the sea is on it, how a name bends with the water, and which small words
 * there is room for. Arithmetic only, in CSS px; chart.tsx draws it.
 */
import { BREAKS, type BreakSpot } from "../content/breaks";
import { MAP } from "../content/copy";
import { PLACES } from "../content/places";
import { readPlane, type World } from "../sea/field";
import type { BreakId } from "../types";
import type { ChartView } from "./map";

export type Shape = "wide" | "tall" | "low";
export type Box = { x: number; y: number; w: number; h: number };
/** A line for words to stand on, and how it lies in the middle. */
export type Curve = { d: string; angle: number };
/** `pale`: it stands on sand or in shallow water, and wants dark ink. */
export type SmallWord = { text: string; x: number; y: number; anchor: "start" | "middle" | "end"; dot: [number, number]; pale: boolean };

/** One of the two doors on land: where it is, its name beside it, and the line that says which it belongs to. */
export type DoorId = "home" | "shop";
export type DoorSpot = { id: DoorId; x: number; z: number };
export type DoorWord = { id: DoorId; at: [number, number]; text: string; x: number; y: number; line: string; box: Box; pale: boolean };

export type Plan = {
  shape: Shape;
  w: number;
  h: number;
  view: ChartView;
  /** The printed frame. */
  frame: Box;
  breaks: { id: BreakId; spot: BreakSpot; peak: [number, number]; at: [number, number]; size: number; curve: Curve; box: Box; pale: boolean }[];
  /** Water that has a name and nothing else. */
  waters: { text: string; size: number; curve: Curve }[];
  places: SmallWord[];
  /** On a small chart they are only marks: their names are in the list. */
  doors: DoorWord[];
  unknown: [number, number][];
  depths: { x: number; y: number; m: number }[];
  /** How long the scale is, m, and px. */
  scale: { metres: number; px: number };
};

export const toPage = (v: ChartView, w: number, h: number, x: number, z: number): [number, number] => [w / 2 + (x - v.x) * v.scale, h / 2 + (z - v.z) * v.scale];

/**
 * Where somebody on land is, for whoever hears the chart instead of seeing
 * it: the smallest place with a name that he stands in, or else the one
 * whose edge is nearest.
 */
export function placeOf<T extends { x: number; z: number; r: number }>(named: readonly T[], x: number, z: number): { place: T; far: boolean } | null {
  let place: T | null = null;
  let least = Infinity;
  let far = true;
  for (const n of named) {
    const off = Math.hypot(x - n.x, z - n.z) - n.r;
    if (off > 0 ? !far || off >= least : !far && n.r >= least) continue;
    place = n;
    far = off > 0;
    least = far ? off : n.r;
  }
  return place && { place, far };
}

/** The island from the arch in the north to the hill behind Mormor in the south, m. */
const NORTH = -1230;
const SOUTH = 1250;

export function shapeOf(w: number, h: number): Shape {
  // Under this the picture on the right would hang over the island.
  if (w >= 1240 && h >= 560) return "wide";
  return w > h * 1.1 ? "low" : "tall";
}

/** From the outer edge of the one name to that of the other, m: what a big page must have on it from side to side, and what the names themselves add, px. */
const WEST = -1120;
const EAST = 1190;
const LETTERS = 156;
/** The last of the islets on the east side, m: what hangs on the wall hangs beyond it. */
const COAST = 830;

/** Px to a metre, at the least. In the middle of a turn of the phone the list has the whole width yet: then the island is small, and not nothing. */
const LEAST = 0.05;

/**
 * What part of the sea is on the page. `list`: how much of it is taken: by
 * the column on the left of a big page, by the drawer below on an upright
 * one, by the list on the right of a low one. `wall`: how much of a big page
 * the picture takes, on the other side.
 */
export function viewOf(shape: Shape, w: number, h: number, list: number, wall = 0): ChartView {
  if (shape === "wide") {
    const from = Math.max(16, list) + 12;
    const room = w - from - 34;
    const free = w - wall - 10;
    const scale = Math.max(LEAST, Math.min((h - 58) / (SOUTH - NORTH), (room - LETTERS) / (EAST - WEST), (free - from - LETTERS / 2) / (COAST - WEST)));
    // In the middle of what is left, and a little towards the column where there is plenty: what is said about a wave hangs on the other side.
    const spare = room - LETTERS - scale * (EAST - WEST);
    const middle = Math.min(from + room / 2 - spare * 0.06, free - (COAST - (WEST + EAST) / 2) * scale);
    return { x: (WEST + EAST) / 2 - (middle - w / 2) / scale, z: (NORTH + SOUTH) / 2, scale };
  }
  if (shape === "low") {
    const room = Math.max(LEAST * 2260, w - list);
    const scale = Math.max(LEAST, Math.min((h - 26) / (SOUTH - NORTH), room / 2260));
    return { x: (w / 2 - room / 2) / scale + 20, z: (NORTH + SOUTH) / 2, scale };
  }
  const top = 16;
  // The list fades in over the last bit of sea above it.
  const room = Math.max(220, h - list - top - 20);
  const scale = Math.min(room / (SOUTH - NORTH), w / 2300);
  return { x: 20, z: NORTH + (h / 2 - top - (room - scale * (SOUTH - NORTH)) / 2) / scale, scale };
}

/** Where the names stand, m: beside the wave, on the side it comes from. */
const NAMED: Readonly<Record<BreakId, readonly [x: number, z: number]>> = {
  plask: [36, 118],
  langdans: [-1120, 40],
  strupen: [-330, 900],
  mormor: [1190, 860],
};
/** And on a small chart, where only the name is on it. */
const NAMED_SMALL: Readonly<Record<BreakId, readonly [x: number, z: number]>> = {
  plask: [70, 60],
  langdans: [-880, -40],
  strupen: [-330, 820],
  mormor: [900, 990],
};

/** About how wide a word is in this face, in its own size. */
const wide = (text: string, size: number, em = 0.53): number => text.length * em * size;

/**
 * The line of a crest through a place, `long` px of it: the letters of a
 * name lie on the water the way the wave does. Its bend is held to what a
 * word can bear.
 */
export function crestLine(world: World | null, v: ChartView, w: number, h: number, x: number, z: number, long: number): Curve {
  const half = long / 2 / v.scale;
  const ends = [-1, 1].map((side) => {
    let px = x;
    let pz = z;
    if (world) {
      const step = half / 12;
      for (let k = 0; k < 12; k++) {
        const gx = readPlane(world.gx, world.size, px, pz);
        const gz = readPlane(world.gz, world.size, px, pz);
        const g = Math.hypot(gx, gz) || 1;
        // Along the crest, from left to right as it is read.
        const s = (side * step * (gz <= 0 ? 1 : -1)) / g;
        px += -gz * s;
        pz += gx * s;
      }
    } else px += side * half;
    return [px, pz];
  });
  const [mx, my] = toPage(v, w, h, x, z);
  const [ax, ay] = toPage(v, w, h, ends[0][0], ends[0][1]);
  const [bx, by] = toPage(v, w, h, ends[1][0], ends[1][1]);
  const lean = Math.max(-0.42, Math.min(0.42, Math.atan2(by - ay, bx - ax)));
  const dx = (Math.cos(lean) * long) / 2;
  const dy = (Math.sin(lean) * long) / 2;
  const sag = Math.max(-0.11, Math.min(0.11, ((ay + by) / 2 - my) / long)) * long;
  const f = (n: number): string => n.toFixed(1);
  // The middle of a quadratic is halfway between its ends' middle and its handle.
  const nx = -Math.sin(lean) * sag;
  const ny = Math.cos(lean) * sag;
  return { d: `M${f(mx - dx + nx)} ${f(my - dy + ny)}Q${f(mx - nx)} ${f(my - ny)} ${f(mx + dx + nx)} ${f(my + dy + ny)}`, angle: lean };
}

/** Is the paper light under a word? From the middle of the lagoon up to the top of the beach. `half`: half of the word, m. */
const isPale = (world: World | null, x: number, z: number, half: number): boolean =>
  world !== null &&
  [-0.8, 0, 0.8].filter((k) => {
    const h = readPlane(world.height, world.size, x + k * half, z);
    return h > -8 && h < 5;
  }).length > 1;

const hits = (a: Box, b: Box): boolean => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const inside = (a: Box, b: Box): boolean => a.x >= b.x && a.y >= b.y && a.x + a.w <= b.x + b.w && a.y + a.h <= b.y + b.h;

/** Always the same scatter for the same place. */
const chance = (a: number, b: number): number => {
  const s = Math.sin(a * 127.1 + b * 311.7) * 43758.5453;
  return s - Math.floor(s);
};

export type PlanInput = {
  w: number;
  h: number;
  /** The room the page's own words take, px: nothing is printed under them. */
  keep: readonly Box[];
  /** How much of the page the words beside or under the chart take, px (viewOf says of what). */
  list: number;
  /** And the picture on the right of a big one. */
  wall?: number;
  world: World | null;
  seen: readonly string[];
  doors?: readonly DoorSpot[];
};

/** The ways a name can lie from its door, turned from straight up, and how far off, px: up into the green first, where there is nothing to read. */
const WAYS = [0, 32, -32, 62, -62, 90, -90, 125, -125] as const;
const OFF = [30, 46, 64, 84, 108] as const;

export function planChart({ w, h, keep, list, wall, world, seen, doors: spots = [] }: PlanInput): Plan {
  const shape = shapeOf(w, h);
  const view = viewOf(shape, w, h, list, wall);
  const at = (x: number, z: number) => toPage(view, w, h, x, z);
  const margin = shape === "wide" ? 16 : 0;
  const frame: Box = { x: margin, y: margin, w: w - margin * 2, h: h - margin * 2 };
  const taken: Box[] = [...keep];
  const big = shape === "wide";

  const breaks = BREAKS.map((spot) => {
    const size = big ? Math.max(26, Math.min(44, view.scale * (spot.id === "plask" ? 78 : 112))) : 17;
    const long = wide(spot.name, size, 0.56) + 8;
    const bw = Math.max(long, big ? 130 : 48) + 24;
    const [wx, wz] = (big ? NAMED : NAMED_SMALL)[spot.id];
    const [nx, ny] = at(wx, wz);
    // On a page with little sea beside the island a name stays on the page.
    const px = Math.max(frame.x + bw / 2 - 8, Math.min(frame.x + frame.w - bw / 2 + 8, nx));
    const x = view.x + (px - w / 2) / view.scale;
    const curve = crestLine(world, view, w, h, x, wz, long);
    // The name, and under it what it means and the best there: about as big as three lines.
    const below = big ? 52 : 14;
    const tilt = Math.abs(Math.sin(curve.angle)) * long;
    const box: Box = { x: px - bw / 2, y: ny - size - tilt / 2 - 4, w: bw, h: size + tilt + below + 8 };
    return { id: spot.id, spot, peak: at(...spot.peak), at: [px, ny] as [number, number], size, curve, box, pale: isPale(world, x, wz, long / 2 / view.scale) };
  });
  for (const b of breaks) taken.push(b.box, { x: b.peak[0] - 12, y: b.peak[1] - 12, w: 24, h: 24 });

  // ---------- the two doors: a mark where each is, and its name as near as there is room for it ----------
  const marks = spots.map((d) => ({ d, p: at(d.x, d.z) }));
  for (const { p } of marks) taken.push({ x: p[0] - 9, y: p[1] - 9, w: 18, h: 18 });
  const doors: DoorWord[] = marks.map(({ d, p }) => {
    const text = MAP.doors[d.id].name;
    const size = big ? 15 : 12;
    const tw = wide(text, size, 0.55);
    let to: [number, number] = [p[0], p[1] - OFF[0]];
    if (big) {
      const free = OFF.flatMap((r) => WAYS.map((a) => [r, (a * Math.PI) / 180] as const)).find(([r, a]) => {
        const c: [number, number] = [p[0] + Math.sin(a) * (r + (tw / 2) * Math.abs(Math.sin(a))), p[1] - Math.cos(a) * r];
        const b = { x: c[0] - tw / 2 - 5, y: c[1] - size * 0.8, w: tw + 10, h: size * 1.6 };
        if (!inside(b, frame) || taken.some((t) => hits(t, b))) return false;
        to = c;
        return true;
      });
      if (free) taken.push({ x: to[0] - tw / 2 - 5, y: to[1] - size * 0.8, w: tw + 10, h: size * 1.6 });
    }
    // From the mark to the nearest edge of the word, and a little air at both ends.
    const ex = Math.max(to[0] - tw / 2, Math.min(to[0] + tw / 2, p[0]));
    const ey = Math.max(to[1] - size * 0.62, Math.min(to[1] + size * 0.62, p[1]));
    const long = Math.hypot(ex - p[0], ey - p[1]) || 1;
    const a = Math.min(9, long / 2) / long;
    const b = Math.max(a, (long - 3) / long);
    const f = (k: number): string => `${(p[0] + (ex - p[0]) * k).toFixed(1)} ${(p[1] + (ey - p[1]) * k).toFixed(1)}`;
    // A finger wants 44 px of it, and the mark itself is a part of the key.
    const bw = Math.max(44, tw + 16);
    return { id: d.id, at: p, text, x: to[0], y: to[1] + size * 0.34, line: `M${f(a)}L${f(b)}`, box: { x: to[0] - bw / 2, y: to[1] - 22, w: bw, h: 44 }, pale: isPale(world, view.x + (to[0] - w / 2) / view.scale, view.z + (to[1] - h / 2) / view.scale, tw / 2 / view.scale) };
  });

  // ---------- the names of places: beside their dot, on whichever side there is room ----------
  const places: SmallWord[] = [];
  const unknown: [number, number][] = [];
  const small = big ? 14 : 12;
  for (const p of PLACES) {
    const [x, y] = at(p.x, p.z);
    if (!seen.includes(p.id)) {
      if (big && !taken.some((t) => hits(t, { x: x - 7, y: y - 8, w: 14, h: 16 }))) {
        unknown.push([x, y]);
        taken.push({ x: x - 9, y: y - 10, w: 18, h: 20 });
      }
      continue;
    }
    taken.push({ x: x - 4, y: y - 4, w: 8, h: 8 });
    const tw = wide(p.name, small);
    const sides: [number, number, SmallWord["anchor"], number][] = [
      [9, small * 0.34, "start", 0],
      [-9, small * 0.34, "end", -tw],
      [0, small + 7, "middle", -tw / 2],
      [0, -9, "middle", -tw / 2],
    ];
    const free = sides.find(([dx, dy, , left]) => {
      const b = { x: x + dx + left - 2, y: y + dy - small, w: tw + 4, h: small * 1.3 };
      return inside(b, frame) && !taken.some((t) => hits(t, b) && !(t.w === 8 && t.x === x - 4 && t.y === y - 4));
    });
    if (free) taken.push({ x: x + free[0] + free[3] - 2, y: y + free[1] - small, w: tw + 4, h: small * 1.3 });
    // With no room for its name it is still a dot.
    places.push({ text: free ? p.name : "", x: x + (free?.[0] ?? 0), y: y + (free?.[1] ?? 0), anchor: free?.[2] ?? "start", dot: [x, y], pale: isPale(world, p.x + ((free?.[0] ?? 0) + (free?.[3] ?? 0) + tw / 2) / view.scale, p.z + (free?.[1] ?? 0) / view.scale, tw / 2 / view.scale) });
  }

  // ---------- the open sea ----------
  const waters: Plan["waters"] = [];
  const name = (text: string, x: number, z: number, size: number): void => {
    const long = wide(text, size, 0.72) + 8;
    const [px, py] = at(x, z);
    const b = { x: px - long / 2 - 8, y: py - size * 1.5, w: long + 16, h: size * 2.2 };
    if (!inside(b, frame) || taken.some((t) => hits(t, b))) return;
    taken.push(b);
    waters.push({ text, size, curve: crestLine(world, view, w, h, x, z, long) });
  };
  if (big) name(MAP.sea, 1500, -250, 24);

  // ---------- how deep it is ----------
  const depths: Plan["depths"] = [];
  if (world) {
    const cell = big ? 74 : 58;
    const edge = world.size / 2;
    for (let j = 0; j * cell < h; j++) {
      for (let i = 0; i * cell < w; i++) {
        const x = (i + 0.2 + 0.6 * chance(i, j)) * cell;
        const y = (j + 0.2 + 0.6 * chance(j + 40, i)) * cell;
        const mx = view.x + (x - w / 2) / view.scale;
        const mz = view.z + (y - h / 2) / view.scale;
        const m = -readPlane(world.height, world.size, Math.max(-edge, Math.min(edge, mx)), Math.max(-edge, Math.min(edge, mz)));
        const b = { x: x - 10, y: y - 11, w: 20, h: 15 };
        if (m < 1.5 || !inside(b, { x: frame.x + 12, y: frame.y + 12, w: frame.w - 24, h: frame.h - 24 }) || taken.some((t) => hits(t, b))) continue;
        depths.push({ x, y, m: Math.round(m) });
      }
    }
  }

  const metres = [1000, 500, 250, 200, 100].find((m) => m * view.scale < (big ? 190 : 110)) ?? 100;
  return { shape, w, h, view, frame, breaks, waters, places, doors, unknown, depths, scale: { metres, px: metres * view.scale } };
}
