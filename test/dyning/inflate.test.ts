/**
 * The sea, the island, its houses and the light of its lamps are packed, and
 * the browser unpacks them: one that knows how by itself, one that has never
 * heard of it (Firefox before 113), and one that knows the word but not this
 * kind (Chrome before 103). All of them can play, and what comes out is the
 * same to the last byte.
 */
import { readdirSync, readFileSync } from "node:fs";
import { inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import { afterEach, beforeAll, describe, expect, it, vi } from "vitest";
import { unpackLand } from "../../lib/dyning/land/format";
import { unpackLamplight } from "../../lib/dyning/land/lamplight";
import { unpackMesh } from "../../lib/dyning/land/mesh";
import { unpackWorld } from "../../lib/dyning/sea/field";

const DIR = "public/dyning";
const open = (name: string): ArrayBuffer => Uint8Array.from(readFileSync(`${DIR}/${name}`)).buffer;
/** Every number of it in one row, whatever it is made of. */
const bytes = (v: unknown): Buffer[] =>
  ArrayBuffer.isView(v) ? [Buffer.from(v.buffer, v.byteOffset, v.byteLength)] : v && typeof v === "object" ? Object.values(v).flatMap(bytes) : [Buffer.from(String(v))];
const same = (a: unknown, b: unknown): boolean => Buffer.concat(bytes(a)).equals(Buffer.concat(bytes(b)));

const own = Object.getOwnPropertyDescriptor(globalThis, "DecompressionStream")!;
const BROWSERS: Record<string, () => void> = {
  "one that can": () => {},
  "one that has never heard of it": () => void Reflect.deleteProperty(globalThis, "DecompressionStream"),
  "one that knows it, but not this kind": () =>
    vi.stubGlobal(
      "DecompressionStream",
      class {
        constructor(kind: string) {
          throw new TypeError(`Unsupported compression format: '${kind}'`);
        }
      },
    ),
};
afterEach(() => {
  vi.unstubAllGlobals();
  Object.defineProperty(globalThis, "DecompressionStream", own);
});

describe("what the game is packed in", () => {
  const all = async (): Promise<unknown[]> => [
    await unpackWorld(open("world.v1.bin")),
    await unpackLand(open("land.v1.bin")),
    await unpackMesh(open("land-far.v1.bin"), MeshoptDecoder),
    await unpackLamplight(open("lamplight.v1.bin")),
  ];
  let here: unknown[];
  beforeAll(async () => void (here = await all()));

  for (const [which, become] of Object.entries(BROWSERS))
    it(`comes out the same in ${which}`, async () => {
      become();
      const there = await all();
      expect(there.map((v, i) => same(v, here[i]))).toEqual([true, true, true, true]);
    });

  it("is the same to the last byte in every file, and the unpacker that comes with three is fetched by nobody who has one", async () => {
    // How often that one has been asked for.
    let lent = 0;
    vi.resetModules();
    vi.doMock("three/examples/jsm/libs/fflate.module.js", (real) => (lent++, real()));
    const { inflateHere } = await import("../../lib/dyning/inflate");
    // The sea, the ground one stands on, the houses and the loose things, the lamps.
    const packed = readdirSync(DIR).filter((f) => /^(world|land|land-\w+|props|lamplight)\.v\d+\.bin$/.test(f));
    expect(packed.length).toBeGreaterThan(9);
    for (const become of [BROWSERS["one that can"], BROWSERS["one that has never heard of it"]]) {
      expect(lent).toBe(0);
      become();
      for (const name of packed) {
        const file = new Uint8Array(open(name));
        const body = file.subarray(8 + new DataView(file.buffer).getUint32(4, true));
        const out = await inflateHere(body);
        expect(inflateRawSync(body).equals(out), name).toBe(true);
      }
    }
    expect(lent).toBe(1);
    vi.doUnmock("three/examples/jsm/libs/fflate.module.js");
  }, 60_000);
});
