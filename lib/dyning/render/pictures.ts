/**
 * The pictures inside the models' files.
 *
 * Three unpacks every picture in a file the moment it reads the file, and
 * goes on holding it beside the copy the graphics card gets. That is nothing
 * for one surfer. A whole wardrobe, nine boards and the leaves of an island
 * came to two hundred megabytes that nobody was looking at, and a phone
 * closes a page for less.
 *
 * So here a picture stays packed, as it came, until somebody wants to see
 * it; it is unpacked beside the game, in the size this machine has use for;
 * and once the graphics card has it, it is let go of. (A page that loses its
 * graphics fetches all of it anew, so nobody comes back for it.)
 *
 * A leaf or a strand of hair is a picture with holes in it, and has a colour
 * in the holes as well: that of the nearest leaf. Nobody sees it there, but
 * every edge and every smaller copy is a mean of what is there and what is
 * not. Safari unpacks a picture onto a canvas, which holds colours times
 * their alpha, so in the holes there is nothing but black, and from a few
 * metres a fair head is a dark one. Where that is so (`probe`), the holes
 * are filled again (`fillHoles`).
 */
import * as THREE from "three";
import type { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { inPieces, type Work } from "../land/noise";

type Size = readonly [wide: number, high: number];
type Packed = { picture: Blob; /** The size to unpack it in, px; null: as it is. */ to: Size | null; holes: boolean; opening: Promise<void> | null };
const packed = new WeakMap<THREE.Texture, Packed>();

/** How wide and how high a WebP is, read off its first bytes. 0 when it is something else. */
export function sizeOf(bytes: Uint8Array): readonly [wide: number, high: number] {
  const say = (from: number): string => String.fromCharCode(...bytes.subarray(from, from + 4));
  if (bytes.length < 30 || say(0) !== "RIFF" || say(8) !== "WEBP") return [0, 0];
  const two = (at: number): number => bytes[at] | (bytes[at + 1] << 8);
  const kind = say(12);
  if (kind === "VP8X") return [1 + two(24) + (bytes[26] << 16), 1 + two(27) + (bytes[29] << 16)];
  if (kind === "VP8L") return [1 + (two(21) & 0x3fff), 1 + (((two(22) >> 6) | (bytes[24] << 10)) & 0x3fff)];
  return kind === "VP8 " ? [two(26) & 0x3fff, two(28) & 0x3fff] : [0, 0];
}

/** Whether a WebP has places where there is less than all of it. */
export function holed(bytes: Uint8Array): boolean {
  if (!sizeOf(bytes)[0]) return false;
  const kind = String.fromCharCode(...bytes.subarray(12, 16));
  return kind === "VP8X" ? (bytes[20] & 0x10) > 0 : kind === "VP8L" && (bytes[24] & 0x10) > 0;
}

/** What a small screen gets of each: half as wide. But for his skin (one looks him in the face), and for what is small already. */
export const halved = (name: string, wide: number): number => (name === "skin" || wide <= 256 ? 0 : wide >> 1);

const FILTERS: Readonly<Record<number, THREE.TextureFilter>> = {
  9728: THREE.NearestFilter,
  9729: THREE.LinearFilter,
  9984: THREE.NearestMipmapNearestFilter,
  9985: THREE.LinearMipmapNearestFilter,
  9986: THREE.NearestMipmapLinearFilter,
  9987: THREE.LinearMipmapLinearFilter,
};
const WRAPS: Readonly<Record<number, THREE.Wrapping>> = { 33071: THREE.ClampToEdgeWrapping, 33648: THREE.MirroredRepeatWrapping, 10497: THREE.RepeatWrapping };

type Words = {
  textures?: { name?: string; sampler?: number; extensions?: { EXT_texture_webp?: { source: number } } }[];
  images?: { name?: string; bufferView?: number; mimeType?: string }[];
  samplers?: { magFilter?: number; minFilter?: number; wrapS?: number; wrapT?: number }[];
};

/** Teaches a loader to leave the pictures packed. `small`: for a screen that has no use for more than half of each. Whoever shows them calls `unpack` first. */
export function patient(loader: GLTFLoader, small: boolean): GLTFLoader {
  // Under the name of three's own part for this: it then takes its place.
  return loader.register((parser) => ({
    name: "EXT_texture_webp",
    loadTexture(index) {
      const json = parser.json as Words;
      const def = json.textures?.[index];
      const from = def?.extensions?.EXT_texture_webp?.source;
      const image = from === undefined ? undefined : json.images?.[from];
      if (!def || image?.bufferView === undefined) return null;
      return (parser.getDependency("bufferView", image.bufferView) as Promise<ArrayBuffer>).then((bytes) => {
        const t = new THREE.Texture();
        t.name = def.name || image.name || "";
        t.flipY = false;
        const s = json.samplers?.[def.sampler ?? -1] ?? {};
        t.magFilter = (FILTERS[s.magFilter ?? 0] ?? THREE.LinearFilter) as THREE.MagnificationTextureFilter;
        t.minFilter = (FILTERS[s.minFilter ?? 0] ?? THREE.LinearMipmapLinearFilter) as THREE.MinificationTextureFilter;
        t.wrapS = WRAPS[s.wrapS ?? 0] ?? THREE.RepeatWrapping;
        t.wrapT = WRAPS[s.wrapT ?? 0] ?? THREE.RepeatWrapping;
        const [wide, high] = sizeOf(new Uint8Array(bytes));
        const half = small ? halved(t.name, wide) : 0;
        const to = half ? ([half, Math.max(1, Math.round((high * half) / wide))] as const) : null;
        packed.set(t, { picture: new Blob([bytes], { type: image.mimeType ?? "image/webp" }), to, holes: holed(new Uint8Array(bytes)), opening: null });
        // How large it is going to be, for those who reckon with it.
        t.image = { width: to?.[0] ?? wide, height: to?.[1] ?? high };
        return t;
      });
    },
  }));
}

const AS_IT_IS = { premultiplyAlpha: "none", colorSpaceConversion: "none" } as const;

/**
 * A picture out of a file, unpacked beside the game. A browser that knows none of these wishes unpacks it as it is, larger
 * than wanted perhaps: better than a man without a face. And what cannot be unpacked like this at all may still be a picture
 * that a page can show (an AVIF, in one browser or another): then it goes by way of one.
 */
export async function decode(file: Blob, to: Size | null = null): Promise<ImageBitmap> {
  try {
    return await createImageBitmap(file, { ...AS_IT_IS, ...(to ? { resizeWidth: to[0], resizeHeight: to[1], resizeQuality: "medium" as const } : null) });
  } catch {
    return createImageBitmap(file).catch(async (e: unknown) => {
      if (typeof Image !== "function") throw e;
      const url = URL.createObjectURL(file);
      try {
        const shown = new Image();
        shown.src = url;
        await shown.decode();
        return await createImageBitmap(shown);
      } finally {
        URL.revokeObjectURL(url);
      }
    });
  }
}

/** One dot, red, and not there. */
const DOT = "UklGRhoAAABXRUJQVlA4TA4AAAAvAAAAEAcQ/Y8IRET/Aw==";
/** Whether what lies under nothing is lost here on the way to the graphics card. */
let blackens = false;

/** Asks the browser which kind it is, once a page, before the first picture is unpacked. `gl`: of a canvas that nobody draws on. */
export async function probe(gl: WebGL2RenderingContext): Promise<boolean> {
  try {
    const b = await createImageBitmap(new Blob([Uint8Array.from(atob(DOT), (c) => c.charCodeAt(0))], { type: "image/webp" }), AS_IT_IS);
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, b);
    b.close();
    gl.bindFramebuffer(gl.FRAMEBUFFER, gl.createFramebuffer());
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    const dot = new Uint8Array(4).fill(255);
    gl.readPixels(0, 0, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, dot);
    blackens = dot[0] < 128;
  } catch {
    // One that cannot do this has larger worries.
  }
  return blackens;
}

/** Less of it than this, of 255, and its colour is not to be trusted: it has been divided by next to nothing. */
const SURE = 40;
/** Everywhere it is hardly there, the colour of the nearest place where it is. How much of it is there stays as it was. */
export function* fillHoles(px: Uint8ClampedArray, wide: number, high: number): Work<void> {
  const all = new Uint32Array(px.buffer, px.byteOffset, wide * high);
  // How far each is from there: five to the side, seven to the corner.
  const far = new Uint16Array(wide * high);
  for (let i = 0; i < far.length; i++) far[i] = px[i * 4 + 3] < SURE ? 65535 : 0;
  yield;
  const take = (i: number, from: number, step: number): void => {
    const d = far[from] + step;
    if (d >= far[i]) return;
    far[i] = d;
    all[i] = (all[i] & 0xff000000) | (all[from] & 0xffffff);
  };
  // From above and from the left, and then all the way back.
  for (const way of [1, -1]) {
    const row = way * wide;
    for (let k = 0; k < high; k++) {
      const y = way > 0 ? k : high - 1 - k;
      for (let n = 0; n < wide; n++) {
        const i = y * wide + (way > 0 ? n : wide - 1 - n);
        if (far[i] === 0) continue;
        if (n > 0) take(i, i - way, 5);
        if (k === 0) continue;
        take(i, i - row, 5);
        if (n > 0) take(i, i - row - way, 7);
        if (n < wide - 1) take(i, i - row + way, 7);
      }
      if (k % 16 === 15) yield;
    }
  }
}

const breath = (): Promise<void> => new Promise((r) => setTimeout(r, 0));
async function filled(b: ImageBitmap): Promise<ImageData | ImageBitmap> {
  const c = document.createElement("canvas");
  c.width = b.width;
  c.height = b.height;
  const g = c.getContext("2d", { willReadFrequently: true });
  if (!g) return b;
  g.drawImage(b, 0, 0);
  b.close();
  const d = g.getImageData(0, 0, c.width, c.height);
  c.width = c.height = 0;
  await inPieces(fillHoles(d.data, d.width, d.height), breath);
  return d;
}

async function open(t: THREE.Texture, p: Packed): Promise<void> {
  const plain = await decode(p.picture, p.to);
  const b = p.holes && blackens ? await filled(plain) : plain;
  packed.delete(t);
  t.image = b;
  t.needsUpdate = true;
  t.onUpdate = () => {
    t.onUpdate = null as unknown as () => void;
    (t.source as { data: unknown }).data = { width: b.width, height: b.height };
    if ("close" in b) b.close();
  };
}

/**
 * For a picture that was worked out here, once, and that only the graphics card looks at from now on: when the card has it our
 * own copy goes. The sea, the ground and the clouds together kept fifty megabytes of them. (See above for a page that loses
 * its graphics.)
 */
export function handOver(t: THREE.Texture): void {
  t.onUpdate = () => {
    t.onUpdate = null as unknown as () => void;
    const { width, height, depth } = t.image as { width: number; height: number; depth?: number };
    (t.source as { data: unknown }).data = { width, height, depth };
  };
}

/** The pictures of what stands under `root`: of all of it, or of what is seen of it. */
export function picturesOf(root: THREE.Object3D, all = true): Set<THREE.Texture> {
  const found = new Set<THREE.Texture>();
  const look = (o: THREE.Object3D): void => {
    const { material } = o as THREE.Mesh;
    if (!material) return;
    for (const m of Array.isArray(material) ? material : [material])
      for (const v of Object.values(m) as unknown[]) if ((v as THREE.Texture | null)?.isTexture) found.add(v as THREE.Texture);
  };
  if (all) root.traverse(look);
  else root.traverseVisible(look);
  return found;
}

/** Unpacks those that still are packed. Null when there is nothing to wait for. One that cannot be read is done without. */
export function unpack(pictures: Iterable<THREE.Texture>): Promise<unknown> | null {
  const on: Promise<void>[] = [];
  for (const t of pictures) {
    const p = packed.get(t);
    if (p) on.push((p.opening ??= open(t, p).catch((e: unknown) => console.warn(String(e)))));
  }
  return on.length ? Promise.all(on) : null;
}
