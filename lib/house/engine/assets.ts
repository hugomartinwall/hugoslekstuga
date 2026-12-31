/** Everything the house loads: its own models, surfaces and light maps. */

import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import type { LightMaps, MaterialSpec } from "./baked";

/** A place in a model with a name, and whatever its maker had to say about it. */
export type Anchor = { at: number[]; [k: string]: unknown };

export type ModelInfo = {
  name: string;
  maps: Record<string, number>;
  anchors: Record<string, Anchor>;
  parts: Record<string, { baked: boolean; at: number[] }>;
  materials: Record<string, MaterialSpec>;
};

export type LoadedModel = {
  info: ModelInfo;
  root: THREE.Group;
  parts: Map<string, THREE.Object3D>;
  maps: LightMaps | null;
};

export type LoaderOptions = {
  /** Where the files are: "/house/". */
  base: string;
  /** What is in each file: part of its address, so that a browser may keep it. */
  stamps?: Record<string, string>;
  /** A phone: light maps and surfaces at half the size. */
  small: boolean;
  anisotropy: number;
  onStep: (done: number, total: number) => void;
};

export function createLoader({ base, stamps = {}, small, anisotropy, onStep }: LoaderOptions) {
  const at = (file: string) => `${base}${file}${stamps[file] ? `?v=${stamps[file]}` : ""}`;
  const bitmaps = new THREE.ImageBitmapLoader();
  bitmaps.setOptions({ imageOrientation: "none", premultiplyAlpha: "none", colorSpaceConversion: "none" });
  const gltf = new GLTFLoader();
  gltf.setMeshoptDecoder(MeshoptDecoder);
  const surfaces = new Map<string, THREE.Texture>();
  const pending = new Map<string, Promise<unknown>>();
  let done = 0;
  let total = 0;
  const count = <T,>(p: Promise<T>): Promise<T> => {
    total++;
    onStep(done, total);
    return p.then((v) => {
      done++;
      onStep(done, total);
      return v;
    });
  };

  async function image(url: string, kind: "color" | "data" | "grey", wrap: boolean): Promise<THREE.Texture> {
    const bmp = await bitmaps.loadAsync(url);
    const t = new THREE.Texture(bmp as unknown as HTMLImageElement);
    t.flipY = false;
    t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    if (kind === "color") t.colorSpace = THREE.SRGBColorSpace;
    if (kind === "grey") {
      t.format = THREE.RedFormat;
      t.unpackAlignment = 1;
    }
    if (wrap) t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = wrap ? anisotropy : 2;
    t.needsUpdate = true;
    return t;
  }

  function surface(file: string, kind: "color" | "data"): Promise<unknown> {
    let p = pending.get(file);
    if (!p) {
      p = count(
        image(at(small && stamps[`tex/${file}.s.webp`] ? `tex/${file}.s.webp` : `tex/${file}.webp`), kind, true).then(
          (t) => surfaces.set(file, t),
          () => undefined, // a surface without its own relief: the material goes without
        ),
      );
      pending.set(file, p);
    }
    return p;
  }

  /** Models are stored zipped; a server that unzipped one already is fine too. */
  async function unzipped(url: string): Promise<ArrayBuffer> {
    const res = await fetch(url);
    if (!res.ok) throw new Error(`${url}: ${res.status}`);
    const raw = await res.arrayBuffer();
    const head = new Uint8Array(raw, 0, 2);
    if (head[0] !== 0x1f || head[1] !== 0x8b) return raw;
    return new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
  }

  async function model(info: ModelInfo): Promise<LoadedModel> {
    const needs: Promise<unknown>[] = [];
    for (const s of Object.values(info.materials)) {
      if (s.c) needs.push(surface(s.c, "color"));
      if (s.n) needs.push(surface(s.n, "data"));
    }
    const maps: LightMaps = { peaks: info.maps };
    for (const g of ["lamp", "aux", "sky", "key"] as const)
      if (info.maps[g] !== undefined)
        needs.push(count(image(at(`${info.name}_${g}${small ? ".s" : ""}.webp`), g === "lamp" ? "color" : "grey", false).then((t) => (maps[g] = t))));
    const scene = count(unzipped(at(`${info.name}.glb.gz`)).then((b) => gltf.parseAsync(b, "")));
    await Promise.all(needs);
    const root = (await scene).scene;
    root.name = ""; // named last: a part may carry the module's own name
    const parts = new Map<string, THREE.Object3D>();
    for (const n of Object.keys(info.parts)) {
      // GLTFLoader cleans names for its animation paths; look for both
      const o = root.getObjectByName(n) ?? root.getObjectByName(THREE.PropertyBinding.sanitizeNodeName(n));
      if (!o) continue;
      if (n === "static") {
        parts.set(n, o);
        continue;
      }
      // packing moved the node to the middle of its mesh; hang it back on
      // the pivot its maker gave it
      const pivot = new THREE.Group();
      pivot.name = n;
      pivot.position.fromArray(info.parts[n].at);
      root.add(pivot);
      pivot.add(o);
      o.position.sub(pivot.position);
      parts.set(n, pivot);
    }
    root.name = info.name;
    return { info, root, parts, maps: Object.keys(info.maps).length ? maps : null };
  }

  return {
    model,
    surfaces,
    async extra(file: string, kind: "color" | "data") {
      const t = await count(image(at(`tex/${file}.webp`), kind, true));
      return t;
    },
    dispose() {
      for (const t of surfaces.values()) t.dispose();
    },
  };
}
