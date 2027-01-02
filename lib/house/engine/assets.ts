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

/** So long without a single byte, milliseconds, and the line is dead. */
const QUIET = 25_000;

export function createLoader({ base, stamps = {}, small, anisotropy, onStep }: LoaderOptions) {
  const at = (file: string) => `${base}${file}${stamps[file] ? `?v=${stamps[file]}` : ""}`;
  /** Whoever leaves while the house is still arriving takes the line along: the next page has files of its own. */
  const stop = new AbortController();
  /**
   * A phone goes from one network to another, and what was on its way may hang
   * there for ever. As long as anything at all comes in, the line is only slow.
   * When nothing has for a long while, all that is open is let go, and asked
   * for again.
   */
  const open = new Set<AbortController>();
  let heard = 0;
  let watch = 0;
  const listen = () => {
    if (performance.now() - heard < QUIET) return;
    heard = performance.now();
    for (const one of open) one.abort();
  };
  async function once<T>(url: string, read: (file: Blob) => Promise<T>): Promise<T> {
    const own = new AbortController();
    const end = () => own.abort();
    stop.signal.addEventListener("abort", end);
    if (!open.size) {
      heard = performance.now();
      watch = window.setInterval(listen, 4000);
    }
    open.add(own);
    try {
      const res = await fetch(url, { signal: own.signal });
      heard = performance.now();
      if (!res.ok) throw Object.assign(new Error(`${url}: ${res.status}`), { sure: res.status < 500 });
      const from = res.body!.getReader();
      const parts: BlobPart[] = [];
      for (;;) {
        const { done, value } = await from.read();
        heard = performance.now();
        if (done) break;
        parts.push(value);
      }
      return await read(new Blob(parts, { type: res.headers.get("content-type") ?? "" }));
    } finally {
      stop.signal.removeEventListener("abort", end);
      open.delete(own);
      if (!open.size) window.clearInterval(watch);
    }
  }
  /** Where there is no line at all it is no use asking: until there is one again. */
  const line = () =>
    new Promise<void>((go) => {
      if (navigator.onLine !== false) return go();
      const end = () => {
        window.removeEventListener("online", end);
        stop.signal.removeEventListener("abort", end);
        go();
      };
      window.addEventListener("online", end);
      stop.signal.addEventListener("abort", end);
    });
  /** A phone goes through a tunnel, or up in a lift: four more tries, in nine seconds or so, before something is missing. */
  async function get<T>(url: string, read: (file: Blob) => Promise<T>): Promise<T> {
    for (let again = 1; ; again++) {
      if (stop.signal.aborted) throw new DOMException("the visitor went on", "AbortError");
      try {
        return await once(url, read);
      } catch (e) {
        if (stop.signal.aborted || again > 4 || (e as { sure?: boolean }).sure) throw e;
        await new Promise((r) => setTimeout(r, 900 * again));
        await line();
      }
    }
  }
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
    const bmp = await get(url, (file) => createImageBitmap(file, { premultiplyAlpha: "none", colorSpaceConversion: "none" }));
    const t = new THREE.Texture(bmp as unknown as HTMLImageElement);
    // once the graphics card has it, the copy here is only in the way: 60 MB of them on a phone
    t.onUpdate = () => {
      bmp.close();
      t.onUpdate = null as unknown as () => void;
    };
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
    const raw = await get(url, (file) => file.arrayBuffer());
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
    const [{ scene: root }] = await Promise.all([scene, ...needs]);
    root.traverse((o) => {
      const g = (o as THREE.Mesh).geometry as THREE.BufferGeometry | undefined;
      const uv = g?.attributes.uv;
      // they travel as whole thousandths of a tile (scripts/house/pack.mjs)
      if (uv?.array instanceof Int16Array && !uv.normalized) g!.setAttribute("uv", new THREE.BufferAttribute(Float32Array.from(uv.array, (x) => x / 1024), 2));
    });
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
    /** `far`: false for a picture that is only ever seen larger than it is. */
    async extra(file: string, kind: "color" | "data", far = true) {
      const t = await count(image(at(small && stamps[`tex/${file}.s.webp`] ? `tex/${file}.s.webp` : `tex/${file}.webp`), kind, true));
      if (!far) {
        t.generateMipmaps = false;
        t.minFilter = THREE.LinearFilter;
      }
      return t;
    },
    /** A file of plain numbers, zipped. */
    numbers: (file: string) => count(unzipped(at(file))),
    /** Nothing more is fetched. What is here stays. */
    halt() {
      stop.abort();
    },
    dispose() {
      stop.abort();
      for (const t of surfaces.values()) t.dispose();
    },
  };
}
