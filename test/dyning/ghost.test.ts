/**
 * He who ran here before him is made of light and has his first clothes on,
 * whatever he himself has bought since. Counted in triangles; nobody looks.
 *
 * Node has no picture decoder, so the files are read without their pictures.
 */
import { readFileSync } from "node:fs";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import type * as THREE from "three";
import { describe, expect, it } from "vitest";
import { FIRST_LOOK, WARDROBE } from "@/lib/dyning/content/wardrobe";
import { createGhost } from "@/lib/dyning/render/ghost";
import { createWardrobe } from "@/lib/dyning/render/skin";
import type { Ghost as Seen } from "@/lib/dyning/sim/life/track";
import type { Frame, Light, Look } from "@/lib/dyning/types";

type Words = { images?: unknown; textures?: unknown; samplers?: unknown; extensionsUsed?: string[]; extensionsRequired?: string[]; materials: { name: string }[] };

/** A file of ours, as the game's loader would give it, but for the pictures. */
async function read(name: string): Promise<{ scene: THREE.Group }> {
  const file = readFileSync(`public/dyning/${name}`);
  const long = file.readUInt32LE(12);
  const words = JSON.parse(file.toString("utf8", 20, 20 + long)) as Words;
  delete words.images;
  delete words.textures;
  delete words.samplers;
  const known = (x: string): boolean => x !== "EXT_texture_webp" && x !== "EXT_texture_avif";
  words.extensionsUsed = words.extensionsUsed?.filter(known);
  words.extensionsRequired = words.extensionsRequired?.filter(known);
  words.materials = words.materials.map(({ name: n }) => ({ name: n }));
  const text = Buffer.from(JSON.stringify(words));
  const head = Buffer.alloc(Math.ceil(text.length / 4) * 4, " ");
  text.copy(head);
  const rest = file.subarray(20 + long);
  const out = Buffer.concat([file.subarray(0, 20), head, rest]);
  out.writeUInt32LE(out.length, 8);
  out.writeUInt32LE(head.length, 12);
  const { scene } = await new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(Uint8Array.from(out).buffer, "");
  return { scene };
}

const moves = Uint8Array.from(readFileSync("public/dyning/moves.v1.bin")).buffer;
const pose = { move: "ground", time: 0, k: 0, speed: 3, rise: 0, turn: 0, slope: 0, stride: 0, side: 0, grip: [null, null], ledge: 0, flip: 0, spin: 0, crouch: 0, shock: 0, carry: false, wet: 0, puff: 0, look: null, gesture: null };
const seen = { p: [0, 0, 5], yaw: 0, move: "ground", speed: 3, pose } as unknown as Seen;
const frame = { mode: "foot", time: 0, dt: 1 / 60, man: { pos: [0, 0, 0], vel: [0, 0, 0], yaw: 0, pose }, board: { id: "gamla", at: "rack", pos: [0, 0, 0], forward: [0, 0, 1], up: [0, 1, 0] } } as unknown as Frame;
const light = { sky: [0.4, 0.5, 0.6], key: [1, 1, 1] } as unknown as Light;

/** Triangles of each of the things somebody is made of that are to be drawn. */
function drawn(root: THREE.Object3D): Record<string, number> {
  const out: Record<string, number> = {};
  root.traverse((o) => {
    const m = o as THREE.SkinnedMesh;
    if (!m.isSkinnedMesh || !m.visible) return;
    const { index, drawRange } = m.geometry;
    out[m.name] = Math.min(index?.count ?? 0, drawRange.count) / 3;
  });
  return out;
}

describe("he who ran here before him", () => {
  it("is whole, and in his first clothes, whatever he himself has on now", async () => {
    const man = await read("man.v1.glb");
    const ghost = createGhost(man, moves);
    const kit = createWardrobe(man);
    kit.wear(FIRST_LOOK);
    const first = drawn(man.scene);
    expect(Object.keys(first).sort()).toEqual(["body", "hair_surf", "linne", "shorts"]);
    // Nothing of him is there twice: what lies under his clothes is left out.
    expect(first.body).toBeLessThan((man.scene.getObjectByName("body") as THREE.SkinnedMesh).geometry.index!.count / 3);

    kit.more(await read("wear.v1.glb"));
    for (const [say, look] of [
      ["trousers and shoes", { ...FIRST_LOOK, legs: "linnebyxor", feet: "sneakers" }],
      ["the suit", { ...FIRST_LOOK, top: "vatdrakt" }],
      ["a shirt, and a hat", { ...FIRST_LOOK, top: "skjorta", head: "keps" }],
      ["no shirt", { ...FIRST_LOOK, top: null }],
      ["what he came in", FIRST_LOOK],
    ] as const) {
      kit.wear(look);
      ghost.update(1 / 60, seen, frame, light);
      expect(drawn(ghost.group), say).toEqual(first);
    }
    ghost.dispose();
  });
});

describe("what he has on", () => {
  it("is always something below, and one thing, whatever is written down about him and whatever has not come yet", async () => {
    const man = await read("man.v1.glb");
    const kit = createWardrobe(man);
    const of = (part: keyof Look): string[] => WARDROBE.filter((i) => i.part === part).map((i) => i.id);
    const trousers = new Set([...of("legs"), "vatdrakt"]);
    const through = (when: string): void => {
      for (const top of [...of("top"), null, "nothing of ours", "jeans"]) {
        for (const legs of [...of("legs"), "nothing of ours", "linne", "body", null as unknown as string]) {
          kit.wear({ ...FIRST_LOOK, top, legs });
          const on = Object.keys(drawn(man.scene));
          expect(on.filter((n) => trousers.has(n)).length, `${when}: ${top}, ${legs}`).toBe(1);
          expect(on, `${when}: ${top}, ${legs}`).toContain("body");
        }
      }
    };
    through("before the rest has come");
    kit.more(await read("wear.v1.glb"));
    through("when it is all there");
    kit.dispose();
  });
});
