import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import type { Texture } from "three";
import type { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { afterEach, describe, expect, it, vi } from "vitest";
import { atOnce } from "@/lib/dyning/land/noise";
import { fillHoles, halved, holed, patient, sizeOf, unpack } from "@/lib/dyning/render/pictures";

/**
 * The pictures in the models' files stay packed until somebody wants to see
 * them. There is no browser here to unpack them, so a stand-in says what it
 * was asked for; and that their size is read right off the packed ones, for
 * all that reckons with it before they are there, is tried on the real files.
 */

const FILES = ["man", "wear", "flora", "places", "creatures", "near", "moped", "errands", "board-gamla", "board-guldfisken"];

type Words = { images?: { name?: string; bufferView: number; mimeType: string }[]; bufferViews: { byteOffset?: number; byteLength: number }[] };

/** The pictures of a model's file: what each is called, and its bytes. */
function picturesIn(path: string): { name: string; type: string; bytes: Uint8Array }[] {
  const file = readFileSync(path);
  const long = file.readUInt32LE(12);
  const words = JSON.parse(file.toString("utf8", 20, 20 + long)) as Words;
  const from = 20 + long + 8;
  return (words.images ?? []).map(({ name, bufferView, mimeType }) => {
    const { byteOffset = 0, byteLength } = words.bufferViews[bufferView];
    return { name: name ?? "", type: mimeType, bytes: new Uint8Array(file.subarray(from + byteOffset, from + byteOffset + byteLength)) };
  });
}

describe("the pictures in the models", () => {
  for (const name of FILES) {
    const path = join(process.cwd(), "public", "dyning", `${name}.v1.glb`);
    it.skipIf(!existsSync(path))(`${name}: every one says how large it is, and can be made half as large`, () => {
      for (const p of picturesIn(path)) {
        // The very small ones may be of another kind: three unpacks those by itself.
        if (p.type !== "image/webp") {
          expect(p.bytes.length, p.name).toBeLessThan(4000);
          continue;
        }
        const [wide, high] = sizeOf(p.bytes);
        for (const side of [wide, high]) {
          expect(side, p.name).toBeGreaterThanOrEqual(64);
          expect(side, p.name).toBeLessThanOrEqual(2048);
          expect(side % 2, p.name).toBe(0);
        }
      }
    });
  }

  it("are half as wide on a phone, but for his face and what is small already", () => {
    expect(halved("hood_c", 1024)).toBe(512);
    expect(halved("cap", 256)).toBe(0);
    expect(halved("skin", 1024)).toBe(0);
  });

  it("and what is something else has no size", () => {
    expect(sizeOf(new Uint8Array(4))).toEqual([0, 0]);
    expect(sizeOf(new Uint8Array(64))).toEqual([0, 0]);
  });
});

describe("the holes in a picture", () => {
  const glb = (name: string): string => join(process.cwd(), "public", "dyning", `${name}.v1.glb`);
  it.skipIf(!existsSync(glb("man")) || !existsSync(glb("near")))("are known of before it is unpacked: hair and leaves have some, skin has none", () => {
    const man = new Map(picturesIn(glb("man")).map((p) => [p.name, holed(p.bytes)]));
    expect(man.get("strands")).toBe(true);
    expect([...man].filter(([, holes]) => holes)).toHaveLength(1);
    expect(picturesIn(glb("near")).map((p) => holed(p.bytes))).toEqual([true, false]);
    expect(holed(new Uint8Array(64))).toBe(false);
  });

  it("get the colour of what is nearest, and stay holes", () => {
    const [wide, high] = [40, 40];
    const px = new Uint8ClampedArray(wide * high * 4);
    const put = (x: number, y: number, rgba: number[]): void => px.set(rgba, (y * wide + x) * 4);
    // A green leaf on the left, a red flower low down on the right, and something at the leaf's edge that is hardly there.
    for (let y = 0; y < high; y++) for (let x = 0; x < 6; x++) put(x, y, [20, 160, 30, 255]);
    for (let y = 30; y < 34; y++) for (let x = 30; x < 34; x++) put(x, y, [200, 20, 40, 255]);
    for (let y = 0; y < high; y++) put(6, y, [0, 0, 0, 9]);
    const before = px.slice();
    atOnce(fillHoles(px, wide, high));
    const at = (x: number, y: number): number[] => [...px.subarray((y * wide + x) * 4, (y * wide + x) * 4 + 4)];
    expect(at(6, 20)).toEqual([20, 160, 30, 9]);
    expect(at(12, 3)).toEqual([20, 160, 30, 0]);
    // On all four sides of the flower, which is how one sees that it goes there and back.
    for (const [x, y] of [[26, 32], [38, 32], [32, 26], [32, 39], [39, 39], [27, 27]]) expect(at(x, y), `${x} ${y}`).toEqual([200, 20, 40, 0]);
    // What was there is as it was, and there is not one hole more or less.
    for (let i = 0; i < px.length; i += 4) {
      expect(px[i + 3]).toBe(before[i + 3]);
      if (before[i + 3] === 255) expect([...px.subarray(i, i + 3)]).toEqual([...before.subarray(i, i + 3)]);
      else expect(px[i] + px[i + 1]).toBeGreaterThan(100);
    }
  });

  it("stay as they are when there is nothing else", () => {
    const px = new Uint8ClampedArray(16 * 4);
    atOnce(fillHoles(px, 4, 4));
    expect([...px]).toEqual(Array(64).fill(0));
  });
});

describe("unpacking one", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  /** One picture of 1024 by 512 in a file, as the loader meets it. */
  async function picture(small: boolean): Promise<Texture> {
    const bytes = new Uint8Array(40);
    bytes.set([..."RIFF"].map((c) => c.charCodeAt(0)), 0);
    bytes.set([..."WEBPVP8X"].map((c) => c.charCodeAt(0)), 8);
    bytes.set([0xff, 0x03, 0], 24);
    bytes.set([0xff, 0x01, 0], 27);
    const json = { textures: [{ extensions: { EXT_texture_webp: { source: 0 } } }], images: [{ name: "hood", bufferView: 0, mimeType: "image/webp" }], samplers: [] };
    let part: { loadTexture(i: number): Promise<Texture> | null } | null = null;
    patient({ register: (make: (parser: unknown) => typeof part) => (part = make({ json, getDependency: async () => bytes.buffer })) } as unknown as GLTFLoader, small);
    return (await part!.loadTexture(0))!;
  }
  type Asked = { resizeWidth?: number; resizeHeight?: number } | undefined;
  const bitmap = (o: Asked): { width: number; height: number; close(): void; shut: boolean } => ({ width: o?.resizeWidth ?? 1024, height: o?.resizeHeight ?? 512, shut: false, close() { this.shut = true; } });

  it("takes half of it on a phone, once, and lets go of it when the card has it", async () => {
    const asked: Asked[] = [];
    vi.stubGlobal("createImageBitmap", async (_: Blob, o?: Asked) => (asked.push(o), bitmap(o)));
    const t = await picture(true);
    expect(asked).toEqual([]);
    expect(t.image).toEqual({ width: 512, height: 256 });
    expect(t.version).toBe(0);
    // Two who want it at the same time wait for the same one.
    await Promise.all([unpack([t]), unpack([t])]);
    expect(asked).toHaveLength(1);
    expect(asked[0]).toMatchObject({ resizeWidth: 512, resizeHeight: 256 });
    expect(t.version).toBe(1);
    const b = t.image as ReturnType<typeof bitmap>;
    t.onUpdate!();
    expect(b.shut).toBe(true);
    expect(t.image).toEqual({ width: 512, height: 256 });
    expect(unpack([t])).toBeNull();
  });

  it("takes it as it is where the browser does not know how to make it smaller, and does without one it cannot read", async () => {
    vi.stubGlobal("createImageBitmap", async (_: Blob, o?: Asked) => {
      if (o) throw new TypeError("no such wish");
      return bitmap(o);
    });
    const t = await picture(true);
    await unpack([t]);
    expect(t.image).toMatchObject({ width: 1024, height: 512 });
    expect(t.version).toBe(1);

    const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
    vi.stubGlobal("createImageBitmap", () => Promise.reject(new Error("not a picture")));
    const broken = await picture(false);
    await expect(unpack([broken])).resolves.toBeDefined();
    expect(broken.version).toBe(0);
    expect(warn).toHaveBeenCalledTimes(1);
    warn.mockRestore();
  });
});
