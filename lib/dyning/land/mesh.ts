/**
 * What the districts look like, as scripts/dyning/land-pack.ts packs it:
 * the island's houses, streets, bridges and ruins in cells of 32 m, from
 * close up, from across the square and from afar, and the loose things that stand about in
 * them (a barrel is told once and put up two hundred times).
 *
 * Every number is small: places are steps from a corner, colours are
 * square roots, so what the graphics card is handed is what the file has.
 * No three here: render/land.ts makes geometry of it.
 */
import type { V3 } from "../types";

/** The surfaces, in the order the files count them: scripts/dyning/blender/kit.py, LAYERS. Metres a repeat covers. */
export const SURFACES = [
  ["plaster", 2.4],
  ["plaster_worn", 3],
  ["stone_wall", 2],
  ["cobble", 2],
  ["flag", 3],
  ["concrete", 3],
  ["planks", 2],
  ["painted", 2],
  ["timber", 1.5],
  ["thatch", 2],
  ["rooftile", 2],
  ["tin", 2],
  ["metal", 1.5],
  ["cloth", 1],
  ["rope", 0.5],
  ["rock", 4],
  ["moss", 3],
  ["sand", 3],
  ["grass", 3],
  ["forest", 3],
  ["road", 4],
  ["azulejo", 1.2],
  ["bark", 1.5],
  ["brick", 2],
  ["floor", 2],
] as const;

/**
 * Dressed stone is the island's rock, cut: the same picture, and as light as a mason leaves it. A tint can only make a
 * surface darker, so what is lighter than its picture has this much on top of its surface's number, and is then `light` times as light.
 */
export const DRESSED = { mark: 128, light: 2.15 } as const;

/** How wide a cell is, m. */
export const CELL = 32;
/** A step of the place on the surface, m. */
export const UV_STEP = 1 / 512;
/** Lamp light is kept as the root of an eighth of it. */
export const LAMP_MOST = 8;

/** 0: plain surfaces. 1: cut out of the leaf-and-sign picture. 2: panes. */
export type Look = 0 | 1 | 2;

/**
 * 0: from close up. 1: from closer still, for nothing in it is larger than a hand. 2: instead of 0 from across the square.
 * 3: whenever the cell is not the one for afar. 4: never, but it throws the shadow of 0, 2 and 3 (where there is none, 2 and
 * 3 do so themselves).
 */
export type When = 0 | 1 | 2 | 3 | 4;

export type MeshPart = {
  look: Look;
  /** A corner's place is `base` + `step` times its numbers, m. */
  base: V3;
  step: number;
  /** Four a corner: x, y, z, and nothing. */
  place: Uint16Array;
  /** Four a corner: the way it faces, over 127, and a number that all corners of the same board or pane have (0..127). */
  normal: Int8Array;
  /** Two a corner: metres along the surface, by UV_STEP. In what is cut out: a place in the picture, over 32767. */
  uv: Int16Array;
  /** Four a corner: the roots of the tint, and how much sky it sees. */
  tint: Uint8Array;
  /** Four a corner: which surface (see DRESSED), how wet or varnished, 1 if light comes through it, how far the wind takes it. */
  layer: Uint8Array;
  /** Four a corner: the roots of what the lamps give it after dark (see LAMP_MOST), and how much it glows by itself. */
  lamp: Uint8Array;
  index: Uint16Array | Uint32Array;
  /** Its two corners. */
  lo: V3;
  hi: V3;
  /** When it is shown; see `When`. */
  when: When;
  /** The part of the same cell that it is a plainer version of. All it has of its own is the index: the corners are that one's (the very same arrays). */
  of?: MeshPart;
};

/** Part of the island close up or from afar, or (in the file of loose things) one thing: `id` is then its name. */
export type MeshCell = { id: string; far: boolean; parts: MeshPart[] };

/** A loose thing, standing somewhere: how much sky it has over it, and what the lamps give it. */
export type Put = { name: string; p: V3; yaw: number; scale: number; tint: V3 | null; sky: number; lamp: V3 };

/** What hangs flat on a wall, seen from afar: a picture of each such thing, and beside it (the lower half) of what of it glows after dark. */
export type Cards = { wide: number; high: number; rgba: Uint8Array; names: string[] };

export type MeshFile = { cells: MeshCell[]; puts: Put[]; cards?: Cards };

/** The surface number of a card. */
export const CARD = SURFACES.length;

/** Every loose thing has a number of its own, 0..63, told by where it stands: its lamp goes out when the one on its card does. */
export function ownOfPut(x: number, z: number): number {
  const h = Math.sin(Math.round(x * 20) * 12.9898 + Math.round(z * 20) * 78.233) * 43758.5453;
  return Math.floor((h - Math.floor(h)) * 64);
}

/** `of`: it is made of corners of another part of its cell (that one's number in the list), and has nothing but an index of its own. */
type PartHead = { look: Look; base: V3; step: number; n: number; i: number; lo: V3; hi: V3; at: number[]; when: When; of?: number };
export type MeshHead = { v: 1; cells: { id: string; far: boolean; parts: PartHead[] }[]; puts: [name: string, x: number, y: number, z: number, yaw: number, scale: number, tint: V3 | null, sky: number, lamp: V3][]; cards?: { wide: number; high: number; at: [from: number, to: number]; names: string[] } };

export const MESH_MAGIC = "DYM1";
/** Bytes a corner has in each of the streams: place, normal, uv, tint, layer, lamp. */
export const STREAMS = [8, 4, 4, 4, 4, 4] as const;

/** three/examples/jsm/libs/meshopt_decoder.module.js, or meshoptimizer's own. */
export type Decoder = {
  ready: Promise<void>;
  decodeVertexBuffer(target: Uint8Array, count: number, size: number, source: Uint8Array): void;
  decodeIndexBuffer(target: Uint8Array, count: number, size: number, source: Uint8Array): void;
};

async function inflateHere(b: Uint8Array): Promise<Uint8Array> {
  const stream = new Blob([b as BlobPart]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

/** `breath`: something to wait for between two parts once 4 ms have gone by (the next frame), so that a game that is going on does not stumble. */
export async function unpackMesh(file: ArrayBuffer, decoder: Decoder, inflate: (b: Uint8Array) => Promise<Uint8Array> = inflateHere, breath?: () => Promise<unknown>): Promise<MeshFile> {
  const bytes = new Uint8Array(file);
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== MESH_MAGIC) throw new Error("dyning: not a mesh file");
  const len = new DataView(file).getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + len))) as MeshHead;
  const [body] = await Promise.all([inflate(bytes.subarray(8 + len)), decoder.ready]);
  const indexOf = (p: PartHead, corners: number, k: number): Uint16Array | Uint32Array => {
    const wide = corners > 65535 ? 4 : 2;
    const index = new Uint8Array(p.i * wide);
    decoder.decodeIndexBuffer(index, p.i, wide, body.subarray(p.at[k], p.at[k + 1]));
    return wide === 4 ? new Uint32Array(index.buffer) : new Uint16Array(index.buffer);
  };
  /** A plainer version of a part: it is made of corners of that one, and they are not kept twice. */
  const some = (p: PartHead, whole: MeshPart): MeshPart => ({ ...whole, index: indexOf(p, whole.place.length / 4, 0), lo: p.lo, hi: p.hi, when: p.when, of: whole });
  const open = (p: PartHead): MeshPart => {
    const stream = (k: number): Uint8Array => {
      const out = new Uint8Array(p.n * STREAMS[k]);
      decoder.decodeVertexBuffer(out, p.n, STREAMS[k], body.subarray(p.at[k], p.at[k + 1]));
      return out;
    };
    const [place, normal, uv, tint, layer, lamp] = STREAMS.map((_, k) => stream(k));
    return {
      look: p.look,
      base: p.base,
      step: p.step,
      place: new Uint16Array(place.buffer),
      normal: new Int8Array(normal.buffer),
      uv: new Int16Array(uv.buffer),
      tint,
      layer,
      lamp,
      index: indexOf(p, p.n, 6),
      lo: p.lo,
      hi: p.hi,
      when: p.when,
    };
  };
  const cells: MeshCell[] = [];
  let since = performance.now();
  for (const c of head.cells) {
    const parts: MeshPart[] = [];
    for (const p of c.parts) {
      parts.push(p.of === undefined ? open(p) : some(p, parts[p.of]));
      if (!breath || performance.now() - since < 4) continue;
      await breath();
      since = performance.now();
    }
    cells.push({ id: c.id, far: c.far, parts });
  }
  const made: MeshFile = { cells, puts: head.puts.map(([name, x, y, z, yaw, scale, tint, sky, lamp]) => ({ name, p: [x, y, z], yaw, scale, tint, sky, lamp })) };
  if (head.cards) made.cards = { wide: head.cards.wide, high: head.cards.high, names: head.cards.names, rgba: body.slice(...head.cards.at) };
  return made;
}
