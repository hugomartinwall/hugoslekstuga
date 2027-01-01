/**
 * What the models of the island say besides how they look: what one can
 * stand on, what can be held, where a route runs, where somebody sits.
 *
 * Every district is built by a script in scripts/dyning/blender/ that
 * writes one such file beside its models, in the world's own metres (x
 * east, y up, z south). scripts/dyning/land-pack.ts puts them together as
 * public/dyning/land.v1.bin, and unpackLand reads that. No three and no
 * DOM: the rules, the robots and the tests read it too.
 */
import type { V3 } from "../types";

/** What a face is made of: how it sounds, and what one can do with it. The number in a file is the place in this list. */
export const FABRICS = ["stone", "wood", "metal", "sand", "earth", "cloth", "leaf", "tile", "plaster", "glass"] as const;
export type Fabric = (typeof FABRICS)[number];

/** Added to a face's fabric number. */
export const FACE = {
  /** No edge to hold and no wall to run on: too smooth, or it would look silly. */
  smooth: 16,
  /** Holds all over it (creepers, a net, a cliff with grips): he climbs it anywhere. */
  holds: 32,
  /** Gives, and throws him up again: an awning, a trampoline. */
  bounce: 64,
  /** For him it is not there; for the camera it is not there either. A coin's air, a curtain. */
  through: 128,
} as const;

/** Something long and thin that is held or stood on. */
export type LineKind =
  /** Hang under it and slide to the low end. */
  | "zip"
  /** Walk on it, or hang from it hand over hand. */
  | "rope"
  /** A level bar: swing round it, or balance on it. */
  | "bar"
  /** Upright: climb it, slide down it. */
  | "pole"
  | "ladder"
  /** Hangs from `a`, its loose end at `b`: jump at it and swing. */
  | "swing";
export type Line = { k: LineKind; a: V3; b: V3; /** Which way a ladder is climbed from: the way one looks when one is on it, radians. */ yaw?: number };

/** What a robot (and the ghost) does at a point of a route. */
export type Hint = "run" | "jump" | "far" | "vault" | "climb" | "drop" | "slide" | "wall" | "zip" | "swing" | "hang" | "dive" | "wait";

export type Route = {
  id: string;
  name: string;
  /** One dry line about it. */
  about: string;
  /** 1 a stroll, 5 for those who have nothing else to do. */
  grade: 1 | 2 | 3 | 4 | 5;
  /** Where the post with the flag stands, and which way one sets off, radians (0 looks south, grows towards the east). */
  start: readonly [x: number, y: number, z: number, yaw: number];
  /** To be gone through in this order: a ball of radius r round each. The last one is the bell. */
  gates: readonly (readonly [x: number, y: number, z: number, r: number])[];
  coins: readonly V3[];
  /** One good way to run it, foot by foot. A robot has to get to the end by it. */
  line: readonly { p: V3; do?: Hint }[];
  /** For the moped, and only for it. Whoever gets off, one way or the other, has left it. */
  wheels?: true;
};

export type SpotKind =
  // things to do
  | "board" | "wear" | "sell" | "bell" | "sign" | "radio" | "hammock" | "talk" | "photo" | "door"
  /** Where a board that was sent for stands and waits: at the water's edge. */
  | "rack"
  // things for the people who live here
  | "sit" | "lean" | "stand" | "lie" | "dance" | "fish" | "work" | "play" | "eat";
export type Spot = { id: string; k: SpotKind; p: V3; yaw: number; note?: string };

/**
 * A light that comes on at dusk. What it does to the walls is in the models already; for the glow round it, and for whoever
 * stands under it (render/lamps.ts). `power`: 1 lights a doorway, 3 a small square. Not said: 1.
 */
export type Lamp = { p: V3; colour: V3; size: number; power?: number };

/** A place with a name, for the map and for the words on the screen. */
export type Named = { id: string; name: string; x: number; z: number; r: number; line: string };

export type DistrictFile = {
  name: string;
  /** Corners, x y z by threes; faces, three corners each, seen from outside against the clock; and what each face is. */
  points: number[];
  faces: number[];
  fabric: number[];
  lines: Line[];
  routes: Route[];
  spots: Spot[];
  /** Where people walk: each a string of points on the ground. Where two of them meet within half a metre one can turn off. */
  walks: V3[][];
  lamps: Lamp[];
  named: Named[];
};

export type Land = {
  /** Three corners a face, nine numbers. */
  corners: Float32Array;
  fabric: Uint8Array;
  lines: Line[];
  routes: Route[];
  spots: Spot[];
  walks: V3[][];
  lamps: Lamp[];
  named: Named[];
};

/** An island with nothing on it. */
export const noLand = (): Land => ({ corners: new Float32Array(0), fabric: new Uint8Array(0), lines: [], routes: [], spots: [], walks: [], lamps: [], named: [] });

/** Several districts as one, with nothing packed: for the tools and the tests. */
export function joinLand(parts: readonly DistrictFile[]): Land {
  const out = noLand();
  const faces = parts.reduce((n, p) => n + p.faces.length / 3, 0);
  out.corners = new Float32Array(faces * 9);
  out.fabric = new Uint8Array(faces);
  let at = 0;
  for (const p of parts) {
    for (let f = 0; f < p.faces.length / 3; f++, at++) {
      out.fabric[at] = p.fabric[f];
      for (let c = 0; c < 3; c++) for (let i = 0; i < 3; i++) out.corners[at * 9 + c * 3 + i] = p.points[p.faces[f * 3 + c] * 3 + i];
    }
    out.lines.push(...p.lines);
    out.routes.push(...p.routes);
    out.spots.push(...p.spots);
    out.walks.push(...p.walks);
    out.lamps.push(...p.lamps);
    out.named.push(...p.named);
  }
  return out;
}

// ---------------------------------------------------------------- the file

/** Corners are kept to the centimetre, as steps from the corner before. */
const STEP = 0.01;
const MAGIC = "DYL1";

type Head = Omit<Land, "corners" | "fabric"> & { v: 1; faces: number };

const zig = (v: number): number => (v < 0 ? -2 * v - 1 : 2 * v);
const zag = (v: number): number => (v & 1 ? -(v + 1) / 2 : v / 2);

/** The body is not deflated yet: scripts/dyning/land-pack.ts does that with node's zlib, and puts `head` before it. */
export function packLand(land: Land): { head: Uint8Array; body: Uint8Array } {
  const { corners, fabric, ...rest } = land;
  const head: Head = { v: 1, faces: fabric.length, ...rest };
  const n = corners.length;
  // Two planes of bytes, low and high: near neighbours differ in the low one only, and that packs well.
  const body = new Uint8Array(fabric.length + n * 2 + n);
  body.set(fabric, 0);
  const last = [0, 0, 0];
  for (let i = 0; i < n; i++) {
    const v = Math.round(corners[i] / STEP);
    const d = zig(v - last[i % 3]);
    last[i % 3] = v;
    if (d > 0xffffff) throw new Error("dyning: a corner too far from the one before it");
    body[fabric.length + i] = d & 255;
    body[fabric.length + n + i] = (d >> 8) & 255;
    body[fabric.length + 2 * n + i] = (d >> 16) & 255;
  }
  const json = new TextEncoder().encode(JSON.stringify(head));
  const out = new Uint8Array(8 + json.length);
  out.set(new TextEncoder().encode(MAGIC), 0);
  new DataView(out.buffer).setUint32(4, json.length, true);
  out.set(json, 8);
  return { head: out, body };
}

/** `inflate` undoes what the packer did to the body. */
export async function unpackLand(file: ArrayBuffer, inflate: (b: Uint8Array) => Promise<Uint8Array> = inflateHere): Promise<Land> {
  const bytes = new Uint8Array(file);
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== MAGIC) throw new Error("dyning: not a land file");
  const len = new DataView(file).getUint32(4, true);
  const { v: _v, faces, ...rest } = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + len))) as Head;
  void _v;
  const raw = await inflate(bytes.subarray(8 + len));
  const n = faces * 9;
  const corners = new Float32Array(n);
  const last = [0, 0, 0];
  for (let i = 0; i < n; i++) {
    last[i % 3] += zag(raw[faces + i] | (raw[faces + n + i] << 8) | (raw[faces + 2 * n + i] << 16));
    corners[i] = last[i % 3] * STEP;
  }
  return { corners, fabric: raw.slice(0, faces), ...rest };
}

export async function inflateHere(b: Uint8Array): Promise<Uint8Array> {
  const stream = new Blob([b as BlobPart]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
