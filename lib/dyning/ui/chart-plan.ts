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

/** A post with a flag: where it stands, m. And on the page: where that is, and where the foot of its flag is drawn, px. */
export type FlagSpot = { id: string; x: number; z: number };
export type FlagMark = { id: string; post: [number, number]; at: [number, number] };
/** A flag is this wide and this high, px, and on a small chart so much of that. It goes this far from its post for a place of its own, px: on an upright phone that is from the one end of the town to the other. */
export const FLAG = { w: 7, h: 10, small: 0.8, aside: 18 } as const;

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
  /** Every post with a flag, each to be told from the others. Or none: there is no room for all of them, and it is the small map that has them. */
  flags: FlagMark[];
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

const around = ([x, y]: readonly [number, number], r: number): Box => ({ x: x - r, y: y - r, w: r * 2, h: r * 2 });

/** What the small words of a chart take of it: the names of places, a question mark for each that is still to be found, and on a big one the names of the two doors. */
function written({ shape, places, unknown, doors }: Pick<Plan, "shape" | "places" | "unknown" | "doors">): Box[] {
  const big = shape === "wide";
  const small = big ? 14 : 12;
  const word = (text: string, x: number, y: number, size: number): Box => ({ x, y: y - size, w: wide(text, size), h: size * 1.3 });
  return [
    ...places.filter((p) => p.text).map((p) => word(p.text, p.x - (p.anchor === "start" ? 0 : wide(p.text, small) / (p.anchor === "end" ? 1 : 2)), p.y, small)),
    ...unknown.map(([x, y]) => ({ x: x - 9, y: y - 10, w: 18, h: 20 })),
    ...(big ? doors.map((d) => word(d.text, d.x - wide(d.text, 15) / 2, d.y, 15)) : []),
  ];
}

/** What a flag takes of the page, with a hair of air round it: its pole, and the cloth at the top of that. Beside a pole there is room for the cloth of the next one. `k`: how much of it is drawn. */
const flagBits = ([x, y]: readonly [number, number], k: number): readonly Box[] => {
  const top = y - FLAG.h * k - 0.5;
  return [
    { x: x - 1, y: top, w: 2, h: FLAG.h * k + 1 },
    { x: x - 1, y: top, w: FLAG.w * k + 2, h: FLAG.h * k * 0.5 + 1 },
  ];
};

/** As near to its post as a flag has a place of its own. Null: there is none within `most` px. */
function planted(post: readonly [number, number], k: number, most: number, frame: Box, free: (b: readonly Box[]) => boolean): [number, number] | null {
  for (let r = 0; r <= most; r++)
    for (let i = 0; i < (r > 0 ? 16 : 1); i++) {
      const at: [number, number] = [post[0] + r * Math.cos((i * Math.PI) / 8), post[1] + r * Math.sin((i * Math.PI) / 8)];
      const bits = flagBits(at, k);
      if (bits.every((b) => inside(b, frame)) && free(bits)) return at;
    }
  return null;
}

/** Three of them stand under one mast, and five in the town: on the page they would be one flag. So each goes as far aside as it has to, and where one of them finds no place there is none of them. */
function flagsOf(posts: readonly { id: string; post: [number, number] }[], k: number, full: readonly Box[], frame: Box): FlagMark[] {
  const crowd = ({ post: [x, y] }: { post: readonly [number, number] }): number => posts.filter(({ post: [a, b] }) => Math.hypot(a - x, b - y) < FLAG.w * 2).length;
  const taken = [...full];
  const flags: FlagMark[] = [];
  // Whoever stands alone stays where he is, and the others go round him.
  for (const q of [...posts].sort((a, b) => crowd(a) - crowd(b))) {
    const at = planted(q.post, k, FLAG.aside, frame, (bits) => !taken.some((t) => bits.some((b) => hits(t, b))));
    if (!at) return [];
    taken.push(...flagBits(at, k));
    flags.push({ ...q, at });
  }
  return flags;
}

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
  flags?: readonly FlagSpot[];
};

/** The ways a name can lie from its door, turned from straight up, and how far off, px: up into the green first, where there is nothing to read. */
const WAYS = [0, 32, -32, 62, -62, 90, -90, 125, -125] as const;
const OFF = [30, 46, 64, 84, 108] as const;

export function planChart({ w, h, keep, list, wall, world, seen, doors: spots = [], flags: posts = [] }: PlanInput): Plan {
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

  // ---------- the posts with a flag: each where it stands, or as near to that as nothing is written (on the dot of a place it may stand: there it is) ----------
  const k = big ? 1 : FLAG.small;
  const flags = flagsOf(
    posts.map((q) => ({ id: q.id, post: at(q.x, q.z) })),
    k,
    [
      ...keep,
      ...breaks.flatMap((b) => [...bitsOf(b), ...(big ? saidOf(b) : []), around(b.peak, 6)]),
      ...written({ shape, places, unknown, doors }),
      ...marks.map(({ p }) => around(p, 6)),
    ],
    frame,
  );
  const poles = flags.flatMap((f) => flagBits(f.at, k));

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
        if (m < 1.5 || !inside(b, { x: frame.x + 12, y: frame.y + 12, w: frame.w - 24, h: frame.h - 24 }) || taken.some((t) => hits(t, b)) || poles.some((t) => hits(t, b))) continue;
        depths.push({ x, y, m: Math.round(m) });
      }
    }
  }

  const metres = [1000, 500, 250, 200, 100].find((m) => m * view.scale < (big ? 190 : 110)) ?? 100;
  return { shape, w, h, view, frame, breaks, waters, places, doors, flags, unknown, depths, scale: { metres, px: metres * view.scale } };
}

// ---------------------------------------------------------------- what stands on the names

/** Something that is drawn over them: he himself, or where somebody waits. Its middle and how far it reaches from there, px. */
export type Mark = readonly [x: number, y: number, r: number];
/** How far his arrow reaches from its middle, whichever way he looks, and the dot where somebody waits, with a little air round them, px. */
export const REACH = { him: 18, wanted: 10 } as const;
type By = readonly [dx: number, dy: number];
export type Way = { readonly by: Readonly<Record<BreakId, By>>; readonly depths: Plan["depths"]; readonly flags: Plan["flags"] };

/** Which way a name can go, degrees: up and down first, for it is longer than it is high. */
const TURNS = [-90, 90, -60, -120, 60, 120, -30, -150, 30, 150, 0, 180] as const;
/** A bit of a name this long is as good as straight, px. */
const BIT = 14;

/** A name lies aslant on its line, so it is taken bit by bit: boxes that lie straight, one after the other along the line. */
function bitsOf({ size, curve }: Plan["breaks"][number]): Box[] {
  const [x0, y0, hx, hy, x1, y1] = curve.d.match(/-?[\d.]+/g)!.map(Number);
  const on = (t: number, a: number, b: number, c: number): number => (1 - t) * (1 - t) * a + 2 * t * (1 - t) * b + t * t * c;
  const n = Math.ceil((x1 - x0) / BIT);
  return Array.from({ length: n }, (_, i) => {
    const [x, y, to, yy] = [on(i / n, x0, hx, x1), on(i / n, y0, hy, y1), on((i + 1) / n, x0, hx, x1), on((i + 1) / n, y0, hy, y1)];
    // From the ring of an å down to the foot of a p.
    return { x, y: Math.min(y, yy) - size * 0.8, w: to - x, h: Math.abs(yy - y) + size * 1.04 };
  });
}
/** And on a big chart what it means and the best there stand under it. */
const saidOf = ({ at: [x, y], curve }: Plan["breaks"][number]): Box[] => {
  const [c, s] = [Math.cos(curve.angle), Math.sin(curve.angle)];
  return [-44, 0, 44].map((u) => ({ x: x + u * c - 33 * s - 22, y: y + u * s + 33 * c - 24, w: 44, h: 46 }));
};

/**
 * He is on the chart as well, and so are the two doors, and on a small one
 * each of them is as large as a name. A name that would lie under one of
 * them goes out of its way, as little as it can and to where nothing else
 * is written: for each of the four how far, px. And so does a flag under
 * him or where somebody waits, or where a name has gone. `keep` is what the
 * page's own words take.
 */
export function makeWay(plan: Plan, marks: readonly Mark[], keep: readonly Box[] = []): Way {
  const big = plan.shape === "wide";
  const over: Mark[] = [...marks, ...plan.doors.map((d): Mark => [...d.at, 7])];
  const clear = (own: readonly Box[], [dx, dy]: By, all: readonly Mark[]): boolean =>
    all.every(([x, y, r]) => own.every((b) => Math.hypot(Math.max(b.x + dx - x, 0, x - b.x - dx - b.w), Math.max(b.y + dy - y, 0, y - b.y - dy - b.h)) >= r));

  const names = plan.breaks.map((b) => {
    const bits = bitsOf(b);
    return { id: b.id, bits, all: big ? [...bits, ...saidOf(b)] : bits, by: [0, 0] as By };
  });
  const small = written(plan);
  const words: Box[] = [...small, ...plan.places.map((p) => around(p.dot, 4))];
  const peaks = plan.breaks.map((b): Mark => [...b.peak, 6]);
  const k = big ? 1 : FLAG.small;
  const poles = plan.flags.map((f) => flagBits(f.at, k));

  for (const n of names) {
    if (clear(n.bits, n.by, over)) continue;
    const others = names.flatMap((q) => (q === n ? [] : q.all.map((b) => ({ ...b, x: b.x + q.by[0], y: b.y + q.by[1] }))));
    const goes = (taken: readonly Box[], free = n.all): By | null => {
      for (let r = 2; r <= (big ? 150 : 60); r += 2)
        for (const a of TURNS) {
          const by: By = [r * Math.cos((a * Math.PI) / 180), r * Math.sin((a * Math.PI) / 180)];
          if (!clear(free, by, over) || !clear(free, by, peaks)) continue;
          if (n.all.every((b) => inside({ ...b, x: b.x + by[0], y: b.y + by[1] }, plan.frame) && !taken.some((t) => hits(t, { ...b, x: b.x + by[0], y: b.y + by[1] })))) return by;
        }
      return null;
    };
    // At a pinch on one of the small words; and if there is no room at all for what it means, he may stand on that.
    n.by = goes([...others, ...keep, ...words, ...poles.flat()]) ?? goes([...others, ...keep]) ?? goes([...others, ...keep], n.bits) ?? n.by;
  }
  const lain = names.flatMap((n) => n.all.map((b) => ({ ...b, x: b.x + n.by[0], y: b.y + n.by[1] })));
  const full = [...keep, ...lain, ...small, ...plan.doors.map((d) => around(d.at, 6)), ...plan.breaks.map((b) => around(b.peak, 6))];
  const stands = (bits: readonly Box[]): boolean => !full.some((t) => bits.some((b) => hits(t, b))) && clear(bits, [0, 0], marks);
  const flags: FlagMark[] = plan.flags.map((f) => ({ ...f }));
  flags.forEach((f, i) => {
    if (stands(poles[i])) return;
    // He is broad: whoever stood under him has to go round him.
    f.at = planted(f.post, k, FLAG.aside * 2, plan.frame, (bits) => stands(bits) && !poles.some((of, j) => j !== i && of.some((t) => bits.some((b) => hits(t, b))))) ?? f.at;
    poles[i] = flagBits(f.at, k);
  });
  // How deep it is under a name is not said, here as little as where they always stand.
  const depths = plan.depths.filter((d) => ![...lain, ...poles.flat()].some((b) => hits(b, { x: d.x - 10, y: d.y - 11, w: 20, h: 15 })));
  return { by: Object.fromEntries(names.map((n) => [n.id, n.by])) as Record<BreakId, By>, depths, flags };
}
