/**
 * What the island's buildings are made of, close up: twenty-five squares
 * that repeat without a seam, each with its colour and its relief, as two
 * stacks the graphics card reads by number (land/mesh.ts, SURFACES), and
 * the one picture that everything cut out comes from: leaves, signs, nets.
 *
 * They travel as AVIF in one file (scripts/dyning/blender/surfaces.py,
 * `pack`): 512 a side for a phone, 1024 for a desk. The browser takes the
 * pictures apart beside the game, and they are handed to the graphics card
 * one a frame, so nobody notices them coming in. Until then a wall shows
 * the mean of its surface (MEAN), which from across the bay is the same.
 *
 * A leaf has no mean: without its picture it is nothing at all. So that one
 * is a file of its own and comes with the first load (load.ts), before
 * anybody can stand under a palm.
 */
import * as THREE from "three";
import { SURFACES } from "../land/mesh";
import type { QualityTier } from "../types";
import { decode } from "./pictures";

export type Surfaces = {
  /** By number: colour as sRGB. A place on it is metres / repeats[number]; v 0 is the first row. */
  colour: THREE.DataArrayTexture;
  /** The same way round: slope along u and along v (0.5 is flat), roughness, and in a how open it lies (0.5 is flat, less is deeper): read it with RELIEF_GLSL. */
  relief: THREE.DataArrayTexture;
  /** Pixels a side of `colour`. */
  size: number;
  /** Metres one repeat covers. */
  repeats: Float32Array;
  dispose(): void;
};

/** What each surface is on average: linear, and how rough. As `pack` measured them. */
export const MEAN: readonly (readonly [r: number, g: number, b: number, rough: number])[] = [
  [0.822, 0.797, 0.738, 0.9],
  [0.683, 0.617, 0.543, 0.9],
  [0.309, 0.255, 0.189, 0.9],
  [0.261, 0.221, 0.171, 0.74],
  [0.502, 0.435, 0.332, 0.82],
  [0.367, 0.333, 0.28, 0.9],
  [0.247, 0.172, 0.109, 0.78],
  [0.8, 0.777, 0.722, 0.6],
  [0.448, 0.259, 0.117, 0.8],
  [0.326, 0.237, 0.12, 0.95],
  [0.405, 0.128, 0.054, 0.8],
  [0.483, 0.479, 0.463, 0.55],
  [0.8, 0.789, 0.754, 0.42],
  [0.75, 0.729, 0.679, 0.95],
  [0.492, 0.354, 0.17, 0.95],
  [0.165, 0.136, 0.105, 0.9],
  [0.178, 0.19, 0.101, 0.95],
  [0.701, 0.559, 0.339, 0.95],
  [0.138, 0.171, 0.042, 0.95],
  [0.147, 0.09, 0.044, 0.95],
  [0.14, 0.129, 0.113, 0.92],
  [0.614, 0.644, 0.661, 0.2],
  [0.18, 0.118, 0.071, 0.92],
  [0.344, 0.144, 0.092, 0.9],
  [0.414, 0.19, 0.051, 0.35],
];

/**
 * How open it lies travels in the upper half of alpha. Safari lays every picture on a canvas first, which holds colours times
 * their alpha: under little of it slopes and roughness would be lost, and the joints between two stones would glitter.
 */
export const RELIEF_GLSL = /* glsl */ `
#ifndef DY_RELIEF
#define DY_RELIEF
vec4 dyRelief(vec4 q) { return vec4(q.rgb, q.a * 2.0 - 1.0); }
#endif
`;

export const SURFACES_MAGIC = "DYS1";
type At = [from: number, bytes: number];
export type SurfacesHead = {
  v: 1;
  size: number;
  layers: { name: string; repeat: number; mean: [number, number, number]; rough: number; colour: At; relief: At }[];
};

/** The head, and where the pictures begin. */
export function readSurfaces(file: ArrayBuffer): { head: SurfacesHead; from: number } {
  const bytes = new Uint8Array(file);
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== SURFACES_MAGIC) throw new Error("dyning: not a file of surfaces");
  const len = new DataView(file).getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + len))) as SurfacesHead;
  if (head.layers.length !== SURFACES.length) throw new Error("dyning: the surfaces are of another count");
  return { head, from: 8 + len };
}

/** What each kind of machine gets: which file, the reliefs' side, and how far a slanting surface stays sharp. */
const TIERS: Record<QualityTier, { file: 512 | 1024; relief: number; sharp: number }> = {
  high: { file: 1024, relief: 1024, sharp: 8 },
  medium: { file: 1024, relief: 512, sharp: 4 },
  low: { file: 512, relief: 512, sharp: 2 },
};

/** The next frame; or soon, when nobody is looking and there are none. */
const frame = () =>
  new Promise<void>((r) => {
    const done = () => {
      clearTimeout(late);
      cancelAnimationFrame(next);
      r();
    };
    const late = setTimeout(done, 80);
    const next = requestAnimationFrame(done);
  });

function stack(size: number, sharp: number, colour: boolean): THREE.DataArrayTexture {
  const t = new THREE.DataArrayTexture(null, size, size, SURFACES.length);
  t.format = THREE.RGBAFormat;
  t.type = THREE.UnsignedByteType;
  if (colour) t.colorSpace = THREE.SRGBColorSpace;
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = sharp;
  t.generateMipmaps = true;
  return t;
}

/** Pixels out of a picture, by hand: only for those who have no renderer to give us. */
function pixels(b: ImageBitmap): Uint8ClampedArray {
  const c = new OffscreenCanvas(b.width, b.height);
  const g = c.getContext("2d", { willReadFrequently: true });
  if (!g) throw new Error("dyning: no canvas");
  g.drawImage(b, 0, 0);
  return g.getImageData(0, 0, b.width, b.height).data;
}

/**
 * Signs, leaves, nets (CUT in scripts/dyning/blender/kit.py), with what is not there as alpha: `b`, on the graphics card and
 * nowhere else. v 0 is the first row. A place in it is told from the lower edge of its first square: what came later lies
 * below 0, and how high it is for its width says how far.
 */
export function cutPicture(b: ImageBitmap, quality: QualityTier, renderer: THREE.WebGLRenderer): THREE.Texture {
  const cut = new THREE.Texture(b);
  cut.flipY = false;
  cut.colorSpace = THREE.SRGBColorSpace;
  cut.minFilter = THREE.LinearMipmapLinearFilter;
  cut.magFilter = THREE.LinearFilter;
  cut.wrapS = cut.wrapT = THREE.ClampToEdgeWrapping;
  cut.anisotropy = Math.min(4, TIERS[quality].sharp, renderer.capabilities.getMaxAnisotropy());
  cut.needsUpdate = true;
  renderer.initTexture(cut);
  (cut.source as { data: unknown }).data = { width: b.width, height: b.height };
  b.close();
  return cut;
}

/** By hand, for a browser that unpacks a picture in its own size only: there is room for the size that was asked for, and for no other. */
function smaller(b: ImageBitmap, side: number): Promise<ImageBitmap> {
  const c = document.createElement("canvas");
  c.width = c.height = side;
  c.getContext("2d")?.drawImage(b, 0, 0, side, side);
  b.close();
  return createImageBitmap(c);
}

/** A file of them, opened. By itself, so that whoever keeps the pictures does not keep the file with them. */
function album(file: ArrayBuffer): { head: SurfacesHead; open(at: At, side?: number): Promise<ImageBitmap> } {
  const { head, from } = readSurfaces(file);
  return {
    head,
    async open(at, side) {
      const b = await decode(new Blob([new Uint8Array(file, from + at[0], at[1])], { type: "image/avif" }), side ? [side, side] : null);
      return side && b.width !== side ? smaller(b, side) : b;
    },
  };
}

/** Where they lie, for whoever looks this closely. They come with the second load (load.ts). */
export const surfacesFile = (quality: QualityTier): string => `/dyning/surfaces-${TIERS[quality].file}.v3.bin`;

/**
 * Puts them on the graphics card. Give it the renderer: then each picture goes there straight from the decoder, one a
 * frame, and no second copy is kept. Without one they are unpacked in memory and go up all at once.
 */
export async function unpackSurfaces(file: ArrayBuffer, quality: QualityTier, signal?: AbortSignal, renderer?: THREE.WebGLRenderer): Promise<Surfaces> {
  const tier = TIERS[quality];
  const { head, open } = album(file);

  const n = head.layers.length;
  const sharp = renderer ? Math.min(tier.sharp, renderer.capabilities.getMaxAnisotropy()) : tier.sharp;
  const colour = stack(head.size, sharp, true);
  const relief = stack(Math.min(tier.relief, head.size), sharp, false);
  const dispose = () => {
    colour.dispose();
    relief.dispose();
  };
  try {
    for (const t of [colour, relief]) {
      if (renderer) {
        // Room for all of it, and nothing in it yet.
        t.source.dataReady = false;
        t.needsUpdate = true;
        renderer.initTexture(t);
        t.generateMipmaps = false;
      } else (t.image as { data: Uint8Array | null }).data = new Uint8Array(t.image.width * t.image.height * n * 4);
    }
    const lay = (b: ImageBitmap, t: THREE.DataArrayTexture, i: number): void => {
      if (renderer) {
        // The small copies for afar are made of all of them, once the last one lies there.
        t.generateMipmaps = i === n - 1;
        renderer.copyTextureToTexture(new THREE.Texture(b), t, null, new THREE.Vector3(0, 0, i));
      } else (t.image.data as unknown as Uint8Array).set(pixels(b), i * b.width * b.height * 4);
      b.close();
    };
    for (let i = 0; i < n; i++) {
      const l = head.layers[i];
      const small = relief.image.width < head.size ? relief.image.width : undefined;
      const [c, r] = await Promise.all([open(l.colour), open(l.relief, small)]);
      signal?.throwIfAborted();
      lay(c, colour, i);
      await frame();
      signal?.throwIfAborted();
      lay(r, relief, i);
      await frame();
      signal?.throwIfAborted();
    }
    if (!renderer) colour.needsUpdate = relief.needsUpdate = true;
  } catch (e) {
    dispose();
    throw e;
  }
  return { colour, relief, size: head.size, repeats: Float32Array.from(head.layers, (l) => l.repeat), dispose };
}
