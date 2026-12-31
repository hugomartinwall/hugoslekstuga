/**
 * What has been built, from straight above: the roofs, the squares, the
 * piers and the road, for the two maps. Nobody has drawn it. It is read off the very
 * faces he walks on (land/format.ts), so a house that is moved in the
 * models has moved on the map.
 *
 *   const town = await createTown(land, world, gone);    some tens of ms of work, a few at a time; null once `gone()`
 *   town.draw(g, x, z, r)      on a canvas whose unit is a metre: all that lies within r of there
 *   town.far(g)                the whole island at once, for a map on which a house is a few points wide
 *
 * It is kept as small square sheets, only where there is something on them,
 * half a metre to the point.
 */
import { ROAD } from "../content/grading";
import type { Land } from "../land/format";
import { FABRICS, FACE } from "../land/format";
import { inPieces, type Work } from "../land/noise";
import { readPlane, type World } from "../sea/field";

export const SHEET = {
  /** One square, m, and one point of it. */
  side: 64,
  point: 0.5,
  /** A point of the one for far away, m. */
  far: 2,
  /** Faces between two breaths. */
  faces: 1500,
} as const;
/** Points along a side. */
const N = SHEET.side / SHEET.point;
/** Each has one more all round, from its neighbours: or there would be a seam. */
const M = N + 2;
/** As far as a shadow reaches, points; and a square with that much of its neighbours round it. */
const REACH = 5;
const EDGE = REACH + 1;
const P = N + EDGE * 2;
/** Further over the ground than this it is a roof, or a deck: something one is under or on. */
const OVER = 1.9;

type Cells = { top: Float32Array; kind: Uint8Array; lit: Uint8Array };
export type Sheet = { i: number; j: number; /** M by M points, RGBA, not multiplied. */ data: Uint8ClampedArray<ArrayBuffer> };

const key = (i: number, j: number): number => (i + 512) * 1024 + (j + 512);

/** As it is painted on a town plan: baked clay, limewash, stone, wood that has seen the sea. By the number of the fabric. */
const PAINT: readonly (readonly [number, number, number])[] = FABRICS.map((f) => {
  switch (f) {
    case "tile":
      return [222, 118, 78];
    case "plaster":
      return [244, 230, 204];
    case "wood":
      return [205, 163, 112];
    case "metal":
      return [150, 172, 178];
    case "cloth":
      return [246, 200, 118];
    case "glass":
      return [150, 214, 208];
    case "sand":
    case "earth":
      return [226, 210, 168];
    default:
      return [214, 204, 184];
  }
});

/** Up on the left, as on every map: and a roof has two sides. */
const LIGHT = [-0.5, 0.74, -0.45] as const;

/** Every face that looks up, laid on the squares: what is on top wins. */
function* lay(land: Land): Work<Map<number, Cells>> {
  const sheets = new Map<number, Cells>();
  let lastKey = -1;
  let last: Cells | null = null;
  const at = (i: number, j: number): Cells => {
    const k = key(i, j);
    if (last && k === lastKey) return last;
    let s = sheets.get(k);
    if (!s) sheets.set(k, (s = { top: new Float32Array(N * N).fill(-Infinity), kind: new Uint8Array(N * N), lit: new Uint8Array(N * N) }));
    lastKey = k;
    last = s;
    return s;
  };
  const c = land.corners;
  const leaf = FABRICS.indexOf("leaf");
  for (let f = 0; f < land.fabric.length; f++) {
    if (f % SHEET.faces === SHEET.faces - 1) yield;
    const what = land.fabric[f];
    if (what & FACE.through || (what & 15) === leaf) continue;
    const o = f * 9;
    const ax = c[o], ay = c[o + 1], az = c[o + 2];
    const ux = c[o + 3] - ax, uy = c[o + 4] - ay, uz = c[o + 5] - az;
    const vx = c[o + 6] - ax, vy = c[o + 7] - ay, vz = c[o + 8] - az;
    const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
    const len = Math.sqrt(nx * nx + ny * ny + nz * nz);
    // Walls have no place on a plan, and what looks down is under something.
    if (!(ny > 0.28 * len)) continue;
    const x0 = Math.ceil((ax + Math.min(0, ux, vx)) / SHEET.point - 0.5), x1 = Math.floor((ax + Math.max(0, ux, vx)) / SHEET.point - 0.5);
    const z0 = Math.ceil((az + Math.min(0, uz, vz)) / SHEET.point - 0.5), z1 = Math.floor((az + Math.max(0, uz, vz)) / SHEET.point - 0.5);
    if (x1 < x0 || z1 < z0) continue;
    const lit = Math.max(0, Math.min(255, Math.round((255 * (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2])) / len)));
    for (let iz = z0; iz <= z1; iz++) {
      const dz = (iz + 0.5) * SHEET.point - az;
      const j = Math.floor(iz / N);
      const row = (iz - j * N) * N;
      for (let ix = x0; ix <= x1; ix++) {
        const dx = (ix + 0.5) * SHEET.point - ax;
        // Where in the face the middle of the point is, as shares of its two sides (ny is twice its area from above).
        const q = (uz * dx - ux * dz) / ny;
        const p = (vx * dz - vz * dx) / ny;
        if (p < -0.001 || q < -0.001 || p + q > 1.001) continue;
        const y = ay + p * uy + q * vy;
        const i = Math.floor(ix / N);
        const s = at(i, j);
        const n = row + ix - i * N;
        if (y > s.top[n]) {
          s.top[n] = y;
          s.kind[n] = what & 15;
          s.lit[n] = lit;
        }
      }
    }
  }
  return sheets;
}

/** The sheets as they look: roofs with their two sides, a dark line where something ends, and its shadow beside it. */
export function* townSheets(land: Land, world: World): Work<Sheet[]> {
  const cells = yield* lay(land);
  const out: Sheet[] = [];
  const top = new Float32Array(P * P);
  const kind = new Uint8Array(P * P);
  const lit = new Uint8Array(P * P);
  for (const k of cells.keys()) {
    const i0 = Math.floor(k / 1024) - 512;
    const j0 = (k % 1024) - 512;
    // It and the edges of its eight neighbours, in one piece: everything below looks round itself a good deal.
    for (let v = -1; v <= 1; v++)
      for (let u = -1; u <= 1; u++) {
        const s = cells.get(key(i0 + u, j0 + v));
        const xa = u < 0 ? 0 : u > 0 ? EDGE + N : EDGE;
        const xb = u < 0 ? EDGE : u > 0 ? P : EDGE + N;
        const za = v < 0 ? 0 : v > 0 ? EDGE + N : EDGE;
        const zb = v < 0 ? EDGE : v > 0 ? P : EDGE + N;
        for (let z = za; z < zb; z++) {
          if (!s) {
            top.fill(-Infinity, z * P + xa, z * P + xb);
            continue;
          }
          const from = (z - EDGE - v * N) * N - EDGE - u * N;
          top.set(s.top.subarray(from + xa, from + xb), z * P + xa);
          kind.set(s.kind.subarray(from + xa, from + xb), z * P + xa);
          lit.set(s.lit.subarray(from + xa, from + xb), z * P + xa);
        }
      }
    yield;
    const data = new Uint8ClampedArray(M * M * 4);
    for (let j = 0; j < M; j++) {
      for (let i = 0; i < M; i++) {
        const n = (j + EDGE - 1) * P + i + EDGE - 1;
        const h = top[n];
        // Nothing here, and nothing near enough to throw a shadow: most of it is that.
        if (h === -Infinity && top[n - P - 1] === -Infinity && top[n - 3 * P - 3] === -Infinity && top[n - REACH * P - REACH] === -Infinity) continue;
        const ground = readPlane(world.height, world.size, (i0 * N + i - 0.5) * SHEET.point, (j0 * N + j - 0.5) * SHEET.point);
        const here = Math.max(h, ground);
        // What stands up on the side the light comes from.
        let shade = 0;
        for (let r = 1; r <= REACH && shade === 0; r++) if (top[n - r * P - r] > here + 0.7 + r * 0.62) shade = 1 - r * 0.09;
        const o = (j * M + i) * 4;
        if (h < ground - 0.4) {
          data[o] = 12;
          data[o + 1] = 52;
          data[o + 2] = 50;
          data[o + 3] = 118 * shade;
          continue;
        }
        const roof = h > ground + OVER;
        const end = roof && (top[n + 1] < h - 1.4 || top[n + P] < h - 1.4 || top[n - 1] < h - 1.4 || top[n - P] < h - 1.4);
        const by = (0.62 + (0.5 * lit[n]) / 255) * (1 - 0.42 * shade) * (end ? 0.62 : 1);
        const [r, g, b] = PAINT[kind[n]];
        data[o] = r * by;
        data[o + 1] = g * by;
        data[o + 2] = b * by;
        data[o + 3] = roof ? 255 : 214;
      }
      if (j % 32 === 31) yield;
    }
    out.push({ i: i0, j: j0, data });
  }
  return out;
}

export type Town = {
  /** `g` has metres for its unit, x to the right and z down. */
  draw(g: CanvasRenderingContext2D, x: number, z: number, r: number): void;
  far(g: CanvasRenderingContext2D): void;
};

/** How wide the road is, m, and what it is made of: gravel, with the dust of the summer on it. */
const GRAVEL = { wide: 5.5, fill: "rgba(238,222,180,.82)", edge: "rgba(20,58,44,.34)" } as const;

export async function createTown(land: Land, world: World, gone: () => boolean): Promise<Town | null> {
  const breath = (): Promise<void> => new Promise((r) => window.setTimeout(r, 14));
  const sheets = await inPieces(townSheets(land, world), async () => {
    await breath();
    // Nobody wants it any more: the rest is never asked for.
    if (gone()) await new Promise(() => {});
  }, 5);
  if (gone() || sheets.length === 0) return null;
  const { side, point, far } = SHEET;
  const i0 = Math.min(...sheets.map((s) => s.i));
  const j0 = Math.min(...sheets.map((s) => s.j));
  const small = side / far;
  const whole = document.createElement("canvas");
  whole.width = (Math.max(...sheets.map((s) => s.i)) - i0 + 1) * small;
  whole.height = (Math.max(...sheets.map((s) => s.j)) - j0 + 1) * small;
  const all = whole.getContext("2d");
  if (!all) return null;
  all.imageSmoothingQuality = "high";
  const own: { x: number; z: number; c: HTMLCanvasElement }[] = [];
  for (const s of sheets) {
    const c = document.createElement("canvas");
    c.width = c.height = M;
    const g = c.getContext("2d");
    if (!g) return null;
    g.putImageData(new ImageData(s.data, M, M), 0, 0);
    all.drawImage(c, 1, 1, N, N, (s.i - i0) * small, (s.j - j0) * small, small, small);
    own.push({ x: s.i * side, z: s.j * side, c });
  }
  const road = new Path2D();
  ROAD.forEach(([x, z], i) => (i ? road.lineTo(x, z) : road.moveTo(x, z)));
  const gravel = (g: CanvasRenderingContext2D, wide: number): void => {
    g.lineJoin = g.lineCap = "round";
    g.lineWidth = wide + 1.6;
    g.strokeStyle = GRAVEL.edge;
    g.stroke(road);
    g.lineWidth = wide;
    g.strokeStyle = GRAVEL.fill;
    g.stroke(road);
  };
  return {
    draw(g, x, z, r) {
      gravel(g, GRAVEL.wide);
      for (const s of own) {
        if (s.x > x + r || s.x + side < x - r || s.z > z + r || s.z + side < z - r) continue;
        g.drawImage(s.c, s.x - point, s.z - point, side + 2 * point, side + 2 * point);
      }
    },
    far(g) {
      gravel(g, GRAVEL.wide + 1.5);
      g.drawImage(whole, i0 * side, j0 * side, whole.width * far, whole.height * far);
    },
  };
}
