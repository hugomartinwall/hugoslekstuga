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
 */
import * as THREE from "three";
import type { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";

type Packed = { picture: Blob; /** The size to unpack it in, px; null: as it is. */ to: readonly [wide: number, high: number] | null; opening: Promise<void> | null };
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
        packed.set(t, { picture: new Blob([bytes], { type: image.mimeType ?? "image/webp" }), to, opening: null });
        // How large it is going to be, for those who reckon with it.
        t.image = { width: to?.[0] ?? wide, height: to?.[1] ?? high };
        return t;
      });
    },
  }));
}

async function open(t: THREE.Texture, p: Packed): Promise<void> {
  // A browser that knows none of these wishes unpacks it as it is: larger than wanted is better than a man without a face.
  const b = await createImageBitmap(p.picture, {
    premultiplyAlpha: "none",
    colorSpaceConversion: "none",
    ...(p.to ? { resizeWidth: p.to[0], resizeHeight: p.to[1], resizeQuality: "medium" as const } : null),
  }).catch(() => createImageBitmap(p.picture));
  packed.delete(t);
  t.image = b;
  t.needsUpdate = true;
  t.onUpdate = () => {
    t.onUpdate = null as unknown as () => void;
    (t.source as { data: unknown }).data = { width: b.width, height: b.height };
    b.close();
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
