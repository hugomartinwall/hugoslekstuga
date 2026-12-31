/**
 * What can be seen and met from the water: the spots that have a name out
 * there, what floats or stands alone in the sea, and what a board can run
 * into. Plain data, no three and no DOM, so the rules can read it as well
 * as the picture.
 *
 * The four waves have a list of their own (breaks.ts). What people have
 * built on the island comes with the island (land/format.ts), and so do
 * the names of the places one walks to; a place both lists know has the
 * same id in both, and is found once. Heights are not written down here: a
 * thing in the water has its waterline at 0.
 */
import { PILES } from "./piles";

/** Something round that stands in the water, for a board to bump into. */
export type Solid = {
  x: number;
  z: number;
  /** m */
  r: number;
  /** How high over the still sea it reaches, m: jump that and you are over it. */
  top: number;
};

export type Spot = {
  id: string;
  name: string;
  x: number;
  z: number;
  /** How near counts as there, m. */
  r: number;
  /** One dry line, the first time. */
  line: string;
};

export const PLACES: readonly Spot[] = [
  { id: "saltvik", name: "Saltvik", x: 70, z: -92, r: 105, line: "The town. It has everything, except a hurry." },
  { id: "bryggan", name: "Bryggan", x: -92, z: 14, r: 44, line: "The pier. Boats on the left, opinions on the right." },
  { id: "byn", name: "Byn", x: 476, z: -74, r: 74, line: "The village. Low rent, wet floors." },
  { id: "gungan", name: "Gungan", x: 414, z: 196, r: 26, line: "The swing. Both feet off the ground, please." },
  { id: "storholmen", name: "Storholmen", x: 470, z: 235, r: 78, line: "The big islet. It takes a minute to walk round." },
  { id: "lillholmen", name: "Lillholmen", x: 613, z: 97, r: 62, line: "The small one. It is fine with that." },
  { id: "tre-palmer", name: "Tre palmer", x: 152, z: 335, r: 46, line: "Count them." },
  { id: "vraket", name: "Vraket", x: 318, z: 352, r: 48, line: "M/S Sigrid. She was only passing through." },
  { id: "fyren", name: "Fyren", x: -494, z: -4, r: 124, line: "The light. On at dusk, and nobody has asked who does it." },
  { id: "tummen", name: "Tummen", x: -722, z: -638, r: 46, line: "The thumb. The island approves." },
  { id: "valvet", name: "Valvet", x: -560, z: -905, r: 46, line: "The arch. Mind your head, or do not." },
  { id: "syskonen", name: "Syskonen", x: -224, z: -1100, r: 84, line: "The siblings. They have not spoken since the eruption." },
  { id: "grytan", name: "Grytan", x: 330, z: -800, r: 96, line: "An old crater. Somebody left the door open." },
  { id: "duschen", name: "Duschen", x: 346, z: -694, r: 30, line: "The shower. Cold, and worth it." },
];

/**
 * The shower. A stream comes down the mountain from `top` in one long
 * white thread, goes under the trees, and leaves the rock at (x, z), `lip`
 * metres over the sea; it lands `leap` metres further out, where there is
 * water enough for a board.
 */
export const FALL = { x: 346, z: -690.5, lip: 17.4, leap: 6.4, wide: 3.8, top: { x: 348, z: -457 } } as const;

/** The lamp in the lighthouse (scripts/dyning/blender/headland.py): two beams go round from here after dark. */
export const LIGHT = { x: -494, y: 37.85, z: -4 } as const;

/** What holds a thing up: the sea bed, or nothing but water. */
export type Stands = "sea" | "afloat";

/** One copy of one node of places.v1.glb. */
export type Put = {
  node: string;
  x: number;
  z: number;
  /** Radians. 0 looks south, the way the waves come from; it turns towards the east. */
  yaw: number;
  on: Stands;
  scale?: number;
};

const deg = Math.PI / 180;

export const BUILDINGS: readonly Put[] = [
  { node: "sea_arch", x: -560, z: -905, yaw: 58 * deg, on: "sea" },

  // Marks. The pass: a buoy where it is deep, a board on a pile where the reef begins, and one far out to steer for.
  { node: "buoy", x: -352, z: 330, yaw: 0, on: "afloat" },
  { node: "daymark", x: -225, z: 310, yaw: -16 * deg, on: "sea" },
  { node: "buoy", x: -292, z: 540, yaw: 1, on: "afloat" },
  // Beside Mormor, where she lifts it as high as a house and sets it down again.
  { node: "buoy", x: 600, z: 860, yaw: 2, on: "afloat" },
  { node: "buoy", x: -745, z: -505, yaw: 3, on: "afloat" },
  // Between the islets, and at the crater's door.
  { node: "daymark", x: 538, z: 128, yaw: -50 * deg, on: "sea" },
  { node: "daymark", x: 366, z: -945, yaw: 170 * deg, on: "sea" },
];

/** What of a model a board can hit: x, z and r in its own frame, and how high it goes, m. */
const HARD: Readonly<Record<string, readonly (readonly [x: number, z: number, r: number, top: number])[]>> = {
  buoy: [[0, 0, 1, 3]],
  daymark: [[0, 0, 0.55, 4.6]],
  sea_arch: [[-15, 0, 4.8, 18], [-11, 1.9, 3.8, 22], [-11, -1.9, 3.8, 22], [12.3, 1.7, 3.9, 22], [12.3, -1.7, 3.9, 22], [15.4, 0, 4.4, 17]],
};

function solidsOf(p: Put): Solid[] {
  const c = Math.cos(p.yaw);
  const s = Math.sin(p.yaw);
  const k = p.scale ?? 1;
  return (HARD[p.node] ?? []).map(([x, z, r, top]) => ({
    x: p.x + k * (c * x + s * z),
    z: p.z + k * (c * z - s * x),
    r: r * k,
    top: top * k,
  }));
}

/** Round things a rider bumps into. */
export const SOLIDS: readonly Solid[] = [
  // The stacks are part of the ground: these follow terrain.py.
  { x: -250, z: -1080, r: 27, top: 46 },
  { x: -190, z: -1130, r: 18, top: 30 },
  { x: 560, z: -1010, r: 23, top: 40 },
  { x: 760, z: -620, r: 21, top: 34 },
  { x: 800, z: -560, r: 15, top: 22 },
  { x: -722, z: -639, r: 14, top: 20 },
  // The rock behind the shower.
  ...[-9.5, 0, 9.5].map((x) => ({ x: FALL.x + x, z: FALL.z + 1.8, r: 6.2, top: FALL.lip })),
  ...BUILDINGS.flatMap(solidsOf),
  // The headland inside Långdans (blender/headland.py): its face to the sea, the landing, the arch's foot and the needle.
  ...[-527, -519, -511, -503, -495, -488.5].map((x) => ({ x, z: 78, r: 6, top: 9 })),
  { x: -528, z: 66, r: 6, top: 8 },
  { x: -531, z: 56, r: 5, top: 7 },
  { x: -478, z: 82.5, r: 5, top: 1.2 },
  { x: -470, z: 82.5, r: 5, top: 1.2 },
  { x: -502, z: 92.5, r: 3, top: 9 },
  { x: -502, z: 103.5, r: 4.4, top: 11 },
  // The pier, the boats, the village's stilts, the wreck, the breakwater.
  ...PILES,
];
