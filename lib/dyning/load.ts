/**
 * Everything the game is made of that is not code: the solved sea and the
 * models. All of it comes from this site (public/dyning/), nothing from
 * anywhere else.
 */
import type { Group } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { unpackWorld, type World } from "./sea/field";

export type Model = { scene: Group };
export type Assets = { world: World; surfer: Model; flora: Model; places: Model; creatures: Model };

/** Where each lies, and about how heavy it is: what the loading picture is measured against when the server does not say. */
const FILES = {
  world: ["/dyning/world.v1.bin", 1_300_000],
  surfer: ["/dyning/surfer.v1.glb", 1_300_000],
  flora: ["/dyning/flora.v1.glb", 1_450_000],
  places: ["/dyning/places.v1.glb", 1_200_000],
  creatures: ["/dyning/creatures.v1.glb", 700_000],
} as const;
type Name = keyof typeof FILES;

async function fetchBytes(url: string, onBytes: (n: number) => void, signal?: AbortSignal): Promise<ArrayBuffer> {
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`dyning: ${url} answered ${res.status}`);
  const reader = res.body?.getReader();
  if (!reader) return res.arrayBuffer();
  const parts: Uint8Array[] = [];
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    parts.push(value);
    size += value.byteLength;
    onBytes(value.byteLength);
  }
  const all = new Uint8Array(size);
  let at = 0;
  for (const p of parts) {
    all.set(p, at);
    at += p.byteLength;
  }
  return all.buffer;
}

/** `onProgress` gets 0..1 as the bytes come in. */
export async function loadAssets(onProgress: (k: number) => void, signal?: AbortSignal): Promise<Assets> {
  const names = Object.keys(FILES) as Name[];
  const total = names.reduce((n, k) => n + FILES[k][1], 0);
  const got = { world: 0, surfer: 0, flora: 0, places: 0, creatures: 0 } as Record<Name, number>;
  const tell = () => onProgress(Math.min(1, names.reduce((n, k) => n + Math.min(got[k], FILES[k][1]), 0) / total));
  const loader = new GLTFLoader();
  const bytes = async (k: Name): Promise<ArrayBuffer> => {
    const b = await fetchBytes(
      FILES[k][0],
      (n) => {
        got[k] += n;
        tell();
      },
      signal,
    );
    got[k] = FILES[k][1];
    tell();
    return b;
  };
  const model = async (k: Name): Promise<Model> => ({ scene: (await loader.parseAsync(await bytes(k), "")).scene });
  const [world, surfer, flora, places, creatures] = await Promise.all([
    bytes("world").then(unpackWorld),
    model("surfer"),
    model("flora"),
    model("places"),
    model("creatures"),
  ]);
  return { world, surfer, flora, places, creatures };
}
