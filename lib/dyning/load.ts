/**
 * Everything the game is made of that is not code: the solved sea, the
 * models, and the island as the district builders left it. All of it comes
 * from this site (public/dyning/), nothing from anywhere else.
 *
 * It comes in two loads. The first is what there has to be before anybody
 * can be let in: the sea, him, his boards, what grows, what one can stand
 * on, and how the island looks from out there. The second (`loadRest`) is
 * how it looks from two metres away, and by the time somebody has ridden a
 * wave and walked up the beach it lies there. A piece of the second that
 * does not come is missed, and that is all: the island does without.
 */
import type { Group } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { BOARDS } from "./content/boards";
import { unpackLand, type Land } from "./land/format";
import { unpackLamplight, type Lamplight } from "./land/lamplight";
import { CELL, unpackMesh, type Decoder, type MeshFile } from "./land/mesh";
import { decode, patient, picturesOf, unpack } from "./render/pictures";
import { unpackWorld, type World } from "./sea/field";
import type { BoardId } from "./types";

export type Model = { scene: Group };
export type Assets = {
  world: World;
  man: Model;
  /** The one he has. The others come with the second load. */
  board: { id: BoardId; gltf: Model };
  moves: ArrayBuffer;
  flora: Model;
  places: Model;
  creatures: Model;
  /** What one can stand on, hold and run. */
  land: Land;
  /** The houses from afar. */
  far: MeshFile;
  /** The picture leaves, signs and nets are cut out of (render/surfaces.ts). Null where the browser cannot read it. */
  cut: ImageBitmap | null;
};

const boardFile = (id: BoardId): string => `/dyning/board-${id}.v1.glb`;
const cutFile = (small: boolean): string => `/dyning/cut-${small ? 1024 : 2048}.v1.avif`;
/** The same picture for a browser that does not know that kind (Safari before the autumn of 2022). Only those ask for it. */
const CUT_PLAIN = "/dyning/cut-1024.v1.webp";

/** Where each lies, and about how heavy it is: what the loading picture is measured against. */
const FILES = {
  world: ["/dyning/world.v1.bin", 1_300_000],
  man: ["/dyning/man.v1.glb", 1_060_000],
  board: [null, 190_000],
  moves: ["/dyning/moves.v1.bin", 290_000],
  flora: ["/dyning/flora.v1.glb", 1_360_000],
  places: ["/dyning/places.v1.glb", 290_000],
  creatures: ["/dyning/creatures.v1.glb", 240_000],
  land: ["/dyning/land.v1.bin", 1_290_000],
  far: ["/dyning/land-far.v1.bin", 1_310_000],
  cut: [null, 530_000],
} as const;
type Name = keyof typeof FILES;

/** The island close up comes in six pieces. */
const DISTRICTS = ["coast", "town_low", "town_high", "forest", "mountain", "headland"] as const;

/** How far it is from somewhere to the nearest thing that stands in a district, m: told by where it has something to show from afar. */
export function districts(far: Pick<MeshFile, "cells">): (name: string, x: number, z: number) => number {
  const by = new Map<string, [number, number][]>();
  for (const { id } of far.cells) {
    const [name, at] = id.split("/");
    const [i, k] = at.split("_").map(Number);
    const all = by.get(name);
    if (all) all.push([i * CELL, k * CELL]);
    else by.set(name, [[i * CELL, k * CELL]]);
  }
  return (name, x, z) => {
    let least = Infinity;
    for (const [a, b] of by.get(name) ?? []) least = Math.min(least, Math.hypot(Math.max(a - x, 0, x - a - CELL), Math.max(b - z, 0, z - b - CELL)));
    return least;
  };
}

/** The server says there is no such file: asking again will not help. */
class Missing extends Error {}

/**
 * What has come to this page once. It lies in the browser's own cache and is taken from there the next time, without asking
 * whether it is still the newest: whoever comes out of a tunnel to a picture that was taken away has no line to ask on.
 */
const had = new Set<string>();

async function fetchBytes(url: string, onBytes: (n: number) => void, signal?: AbortSignal): Promise<ArrayBuffer> {
  const res = await fetch(url, { signal, cache: had.has(url) ? "force-cache" : "default" });
  if (!res.ok) throw new (res.status === 404 ? Missing : Error)(`dyning: ${url} answered ${res.status}`);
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
  had.add(url);
  return all.buffer;
}

/** So long, or until nobody waits any more. */
const sleep = (ms: number, signal?: AbortSignal): Promise<void> =>
  new Promise((on) => {
    if (signal?.aborted) return on();
    const done = (): void => {
      clearTimeout(late);
      signal?.removeEventListener("abort", done);
      on();
    };
    const late = setTimeout(done, ms);
    signal?.addEventListener("abort", done);
  });

/** A phone in a tunnel has no line for a while, and then it has: what did not come is asked for again, each time a little later. */
async function insist<T>(get: () => Promise<T>, tries: number, signal?: AbortSignal): Promise<T> {
  for (let n = 1; ; n++) {
    try {
      return await get();
    } catch (e) {
      if (signal?.aborted || e instanceof Missing || n >= tries) throw e;
      await sleep(500 * 2 ** n, signal);
      signal?.throwIfAborted();
    }
  }
}

const decoder = MeshoptDecoder as unknown as Decoder;
/** Until the next picture has been drawn, or for as long as a slow one of thirty a second takes. */
const frame = (): Promise<unknown> =>
  new Promise((on) => {
    requestAnimationFrame(on);
    setTimeout(on, 40);
  });
const reader = (small: boolean): GLTFLoader => patient(new GLTFLoader().setMeshoptDecoder(MeshoptDecoder), small);

/**
 * `board`: the one he has. `onProgress` gets 0..1 as the bytes come in. `small`: the pictures on the models as a phone has use
 * for them. `tries`: how often a file is asked for before it is given up, and all of it with it: 4 are seven seconds, 7 a minute.
 */
export async function loadAssets(board: BoardId, onProgress: (k: number) => void, signal?: AbortSignal, small = false, tries = 4): Promise<Assets> {
  const names = Object.keys(FILES) as Name[];
  const total = names.reduce((n, k) => n + FILES[k][1], 0);
  const got = Object.fromEntries(names.map((n) => [n, 0])) as Record<Name, number>;
  const tell = () => onProgress(Math.min(1, names.reduce((n, k) => n + Math.min(got[k], FILES[k][1]), 0) / total));
  const loader = reader(small);
  const bytes = async (k: Name): Promise<ArrayBuffer> => {
    const b = await insist(
      () => {
        got[k] = 0;
        return fetchBytes(
          FILES[k][0] ?? (k === "cut" ? cutFile(small) : boardFile(board)),
          (n) => {
            got[k] += n;
            tell();
          },
          signal,
        );
      },
      tries,
      signal,
    );
    got[k] = FILES[k][1];
    tell();
    return b;
  };
  const model = async (k: Name): Promise<Model> => {
    const { scene } = await loader.parseAsync(await bytes(k), "");
    await unpack(picturesOf(scene));
    return { scene };
  };
  const [world, man, gltf, moves, flora, places, creatures, land, far, cut] = await Promise.all([
    bytes("world").then(unpackWorld),
    model("man"),
    model("board"),
    bytes("moves"),
    model("flora"),
    model("places"),
    model("creatures"),
    bytes("land").then((b) => unpackLand(b)),
    bytes("far").then((b) => unpackMesh(b, decoder, undefined, frame)),
    // Whoever can read neither of the two is let in all the same.
    bytes("cut")
      .then((b) => decode(new Blob([b], { type: "image/avif" })))
      .catch(async () => decode(new Blob([await fetchBytes(CUT_PLAIN, () => {}, signal)], { type: "image/webp" })))
      .catch(() => null),
  ]);
  return { world, man, board: { id: board, gltf }, moves, flora, places, creatures, land, far, cut };
}

/** Where the second load goes, piece by piece. The pictures in a model are still packed (render/pictures.ts), and it waits for whoever needs a moment. */
export type Rest = {
  /** Where the light of the lamps falls on the sand and the turf. Small, and who comes in the evening sees at once that it is not there. */
  lamplight(map: Lamplight): void;
  /** The loose things: barrels, chairs, lamps. */
  things(file: MeshFile): void;
  /** One district as it is close up. */
  district(name: string, file: MeshFile): void;
  /** What lies on the ground, close up: shells, tufts, leaves. */
  litter(model: Model): void | Promise<void>;
  /** The rest of his wardrobe. */
  wear(model: Model): void | Promise<void>;
  /** What stands about to be borrowed. */
  mopeds(model: Model): void | Promise<void>;
  /** Whoever lives here. */
  people(model: Model): void | Promise<void>;
  /** What they want carried, and the cat. */
  errands(model: Model): void | Promise<void>;
  /** One of the boards he does not have: for the shop, and for when he has it. */
  board(id: BoardId, model: Model): void | Promise<void>;
  /** The photographs of what walls and ground are made of, as they travel (render/surfaces.ts). */
  surfaces?(file: ArrayBuffer): void | Promise<void>;
};

export type RestOptions = {
  /** Where he is now. */
  at(): { x: number; z: number };
  /** The board he came with: that one is there. */
  his: BoardId;
  /** `districts` of the island as it looks from afar. */
  away: ReturnType<typeof districts>;
  /** A phone is not asked to carry what nobody goes near: a district comes when he is this close to it, m. */
  reach: number;
  /** As for `loadAssets`. */
  small?: boolean;
  /** The file those photographs are in. Without one they are not asked for. */
  surfaces?: string;
};

/** One after the other, so that neither the line nor the machine is choked while he is on a wave. Never throws. */
export async function loadRest({ at, his, away, reach, small = false, surfaces }: RestOptions, rest: Rest, signal: AbortSignal): Promise<void> {
  const none = (): void => {};
  /** What had no line when it was its turn. It is asked for again when the others have had theirs. */
  const owed: (() => Promise<void>)[] = [];
  const bring = async <T>(url: string, read: (b: ArrayBuffer) => Promise<T>, take: (made: T) => void | Promise<void>): Promise<void> => {
    if (signal.aborted) return;
    let bytes: ArrayBuffer;
    try {
      bytes = await insist(() => fetchBytes(url, none, signal), 5, signal);
    } catch (e) {
      if (signal.aborted) return;
      console.warn(String(e));
      if (!(e instanceof Missing)) owed.push(() => bring(url, read, take));
      return;
    }
    try {
      const made = await read(bytes);
      if (!signal.aborted) await take(made);
    } catch (e) {
      // It has come and is of no use: to carry it here once more would not make it better.
      if (!signal.aborted) console.warn(String(e));
    }
  };
  const model = (url: string, take: (m: Model) => void | Promise<void>): Promise<void> => bring(url, async (b) => ({ scene: (await reader(small).parseAsync(b, "")).scene }), take);
  const mesh = (url: string, take: (f: MeshFile) => void): Promise<void> => bring(url, (b) => unpackMesh(b, decoder, undefined, frame), take);
  const left: string[] = [...DISTRICTS];
  /** The one he is nearest to, if it is no further than `most`. Says whether there was one to ask for. */
  const next = async (most: number): Promise<boolean> => {
    const { x, z } = at();
    left.sort((a, b) => away(a, x, z) - away(b, x, z));
    if (left.length === 0 || away(left[0], x, z) > most) return false;
    const name = left.shift()!;
    await mesh(`/dyning/land-${name}.v1.bin`, (f) => rest.district(name, f));
    return true;
  };

  await bring("/dyning/lamplight.v1.bin", (b) => unpackLamplight(b), (map) => rest.lamplight(map));
  await mesh("/dyning/props.v1.bin", (f) => rest.things(f));
  // The street he stands in, and then what its walls are made of: they have the right colour without.
  await next(Infinity);
  if (surfaces) await bring(surfaces, async (b) => b, (b) => rest.surfaces?.(b));
  await model("/dyning/near.v1.glb", (m) => rest.litter(m));
  await model("/dyning/wear.v1.glb", (m) => rest.wear(m));
  // From his porch he may see one in the first minute.
  await model("/dyning/moped.v1.glb", (m) => rest.mopeds(m));
  await model("/dyning/people.v1.glb", (m) => rest.people(m));
  await model("/dyning/errands.v1.glb", (m) => rest.errands(m));
  for (const { id } of BOARDS) if (id !== his) await model(boardFile(id), (m) => rest.board(id, m));
  for (let looks = 1; (left.length > 0 || owed.length > 0) && !signal.aborted; looks++) {
    if (await next(reach)) continue;
    await sleep(400, signal);
    // Every ten seconds, not at once: whoever has no line has none for a while, and a file somebody keeps from him he never gets.
    if (looks % 25 === 0) for (const again of owed.splice(0)) await again();
  }
}
