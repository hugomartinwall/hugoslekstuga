/**
 * What there is on the island besides the island: the spots that have a
 * name, and where every hut, pile and boat stands. Plain data, no three
 * and no DOM, so the rules can read it as well as the picture.
 *
 * The four waves have a list of their own (breaks.ts). Heights are not
 * written down here: a thing on land stands on the ground under it, a
 * thing in the water has its waterline at 0.
 */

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
  { id: "bryggan", name: "Bryggan", x: -92, z: 34, r: 42, line: "A pier. Sixty metres of nowhere to be." },
  { id: "byn", name: "Byn", x: 478, z: -62, r: 74, line: "The village. Low rent, wet floors." },
  { id: "gungan", name: "Gungan", x: 414, z: 196, r: 26, line: "The swing. Both feet off the ground, please." },
  { id: "storholmen", name: "Storholmen", x: 470, z: 235, r: 78, line: "The big islet. It takes a minute to walk round." },
  { id: "lillholmen", name: "Lillholmen", x: 613, z: 97, r: 62, line: "The small one. It is fine with that." },
  { id: "tre-palmer", name: "Tre palmer", x: 152, z: 335, r: 46, line: "Count them." },
  { id: "vraket", name: "Vraket", x: 318, z: 352, r: 48, line: "The wreck. She was only passing through." },
  { id: "fyren", name: "Fyren", x: -494, z: 20, r: 124, line: "The light. On at dusk, and nobody has asked who does it." },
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

/** What holds a thing up: the ground, piles in the sea bed, nothing but water, or what it is tied to. */
export type Stands = "ground" | "sea" | "afloat" | "hung";

/** One copy of one node of places.v1.glb. */
export type Put = {
  node: string;
  x: number;
  z: number;
  /** Radians. 0 looks south, the way the waves come from; it turns towards the east. */
  yaw: number;
  on: Stands;
  /** Over what it stands on, m. */
  y?: number;
  scale?: number;
  /** How far its front is lifted, radians: a deck that slopes. */
  tilt?: number;
  /** For what is hung between two things: where the other end is. Heights are over the ground at each end. */
  to?: readonly [x: number, z: number];
};

const deg = Math.PI / 180;

/** How high the planks of pier_deck and pier_end are in the model, and how long a piece is, m. */
const PLANKS = 3.6;
const PIECE = 6;

/** Level pieces of pier in a row, from (x, z) and on the way `yaw` looks. `deck`: over the still sea. */
function decks(x: number, z: number, yaw: number, deck: number, n: number): Put[] {
  return Array.from({ length: n }, (_, i) => {
    const d = (i + 0.5) * PIECE;
    // Every other one turned round, so that it is not one plank with a pattern.
    return { node: "pier_deck", x: x + Math.sin(yaw) * d, z: z + Math.cos(yaw) * d, yaw: yaw + (i % 2 ? Math.PI : 0), on: "sea" as const, y: deck - PLANKS };
  });
}

/** Pieces that climb from the sand at (x, z) up to a deck. */
function ramp(x: number, z: number, yaw: number, from: number, to: number, n: number): Put[] {
  const tilt = Math.asin((to - from) / (n * PIECE));
  return Array.from({ length: n }, (_, i) => {
    const d = (i + 0.5) * PIECE * Math.cos(tilt);
    const mid = from + ((to - from) * (i + 0.5)) / n;
    // The model turns about its waterline, far under its planks: put that where the planks end up right.
    const off = d + PLANKS * Math.sin(tilt);
    return { node: "pier_deck", x: x + Math.sin(yaw) * off, z: z + Math.cos(yaw) * off, yaw, on: "sea" as const, y: mid - PLANKS * Math.cos(tilt), tilt };
  });
}

/**
 * The village: a boardwalk from the beach out to a bend of decks, and five
 * huts along the outside of it, each with its porch to the sun and its back
 * to the neighbours.
 */
function village(): Put[] {
  const mx = 474;
  const mz = -150;
  const R = 80;
  const floor = 2.25;
  const step = PIECE / R;
  const out: Put[] = [];
  for (let k = -5; k <= 5; k++) {
    const a = k * step;
    // A hair higher and lower by turns: they overlap a little at the inner rim.
    out.push({ node: "pier_deck", x: mx + Math.sin(a) * R, z: mz + Math.cos(a) * R, yaw: a + Math.PI / 2 + (k & 1 ? Math.PI : 0), on: "sea", y: floor - PLANKS + (k & 1 ? 0.012 : 0) });
  }
  const stem = -4.6 * deg;
  const sx = mx + Math.sin(stem) * R;
  out.push(...ramp(sx, -133.4, 0, 0.85, floor, 2), ...decks(sx, -121.5, 0, floor, 8));
  const huts = ([["hut_a", -20.5, 4], ["hut_b", -10.6, -3], ["hut_a", 0.4, 2], ["hut_b", 11.2, 4], ["hut_a", 21.6, -5]] as const).map(([node, at, loose]) => {
    const a = at * deg;
    const off = R + (node === "hut_a" ? 4.9 : 6.65);
    return { node, x: mx + Math.sin(a) * off, z: mz + Math.cos(a) * off, yaw: a + loose * deg, on: "sea" as const };
  });
  out.push(...huts);
  // Flowers from eave to eave.
  const eave = (h: Put, side: number): [number, number] => [h.x + Math.cos(h.yaw) * 3.25 * side + Math.sin(h.yaw) * 3.3, h.z - Math.sin(h.yaw) * 3.25 * side + Math.cos(h.yaw) * 3.3];
  for (let i = 0; i + 1 < huts.length; i++) {
    const [x, z] = eave(huts[i], 1);
    out.push({ node: "garland_flowers", x, z, to: eave(huts[i + 1], -1), yaw: 0, on: "sea", y: 3.85 });
  }
  return out;
}

export const BUILDINGS: readonly Put[] = [
  ...village(),
  { node: "canoe", x: 455, z: -49, yaw: 74 * deg, on: "afloat" },
  { node: "canoe", x: 503, z: -51, yaw: -36 * deg, on: "afloat" },

  // The pier, up from the sand and out over the lagoon, and the boat that goes with it.
  ...ramp(-92, -24.8, 0, 0.72, 2.9, 2),
  ...decks(-92, -13, 0, 2.9, 7),
  { node: "pier_end", x: -92, z: 32, yaw: 0, on: "sea", y: 2.9 - PLANKS },
  { node: "boat", x: -79, z: 40, yaw: 168 * deg, on: "afloat" },

  // The shack at the top of its beach, and flags from there to the pier.
  { node: "shack", x: -68, z: -45, yaw: 6 * deg, on: "ground" },
  { node: "canoe", x: -118, z: -33, yaw: 152 * deg, on: "ground", y: 0.12 },
  { node: "garland_post", x: -89.2, z: -27.6, yaw: 0, on: "ground" },
  { node: "garland_post", x: -83.6, z: -31.0, yaw: 1, on: "ground" },
  { node: "garland_post", x: -78.0, z: -34.4, yaw: 2, on: "ground" },
  { node: "garland_flags", x: -89.2, z: -27.6, to: [-83.6, -31.0], yaw: 0, on: "hung", y: 2.6 },
  { node: "garland_flags", x: -83.6, z: -31.0, to: [-78.0, -34.4], yaw: 0, on: "hung", y: 2.6 },

  // Facing the lagoon, with the islet behind it.
  { node: "swing", x: 414, z: 196, yaw: -142 * deg, on: "sea" },
  { node: "wreck", x: 318, z: 352, yaw: 118 * deg, on: "sea" },
  { node: "lighthouse", x: -494, z: -4, yaw: 24 * deg, on: "ground", y: -0.4 },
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
  pier_deck: [[-1.42, 0, 0.2, PLANKS], [1.42, 0, 0.2, PLANKS]],
  pier_end: [[-3.55, -0.5, 0.22, PLANKS], [3.55, -0.5, 0.22, PLANKS], [-3.55, 4.9, 0.22, PLANKS], [3.55, 4.9, 0.22, PLANKS], [0, 2.2, 0.22, PLANKS]],
  hut_a: [-2.7, 0, 2.7].flatMap((x) => [-2.5, 0.8, 4.6].map((z) => [x, z, 0.18, 2.25] as const)),
  hut_b: [-3.05, 0, 3.05].flatMap((x) => [-4.35, -1.1, 2.2, 5.15].filter((z) => x !== 0 || z < -4 || z > 5).map((z) => [x, z, 0.18, 2.35] as const)),
  swing: [[-1.85, -1.1, 0.14, 4], [-1.85, 1.1, 0.14, 4], [1.85, -1.1, 0.14, 4], [1.85, 1.1, 0.14, 4]],
  canoe: [[0, -2.3, 0.4, 0.5], [0, 0, 0.45, 0.5], [0, 2.3, 0.4, 0.5], [-1.6, 0, 0.35, 0.3]],
  boat: [[0, -2, 0.85, 0.9], [0, 0, 1, 0.9], [0, 2, 0.7, 1]],
  buoy: [[0, 0, 1, 3]],
  daymark: [[0, 0, 0.55, 4.6]],
  wreck: [[0, -10, 3, 5], [0, -6.4, 3.6, 5.5], [0, -2.6, 3.7, 6], [0, 1.2, 3.6, 6.4], [0, 4.8, 3, 7], [0, 8, 2, 8]],
  sea_arch: [[-15, 0, 4.8, 18], [-11, 1.9, 3.8, 22], [-11, -1.9, 3.8, 22], [12.3, 1.7, 3.9, 22], [12.3, -1.7, 3.9, 22], [15.4, 0, 4.4, 17]],
};

function solidsOf(p: Put): Solid[] {
  if (p.on === "ground" || p.on === "hung") return [];
  const c = Math.cos(p.yaw);
  const s = Math.sin(p.yaw);
  const k = p.scale ?? 1;
  return (HARD[p.node] ?? []).map(([x, z, r, top]) => ({
    x: p.x + k * (c * x + s * z),
    z: p.z + k * (c * z - s * x),
    r: r * k,
    top: top * k + (p.y ?? 0),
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
];
