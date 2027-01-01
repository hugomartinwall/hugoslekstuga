/**
 * How the island's houses travel and how they are laid out: what kit.py
 * writes, what land-pack.ts makes of it, what land/mesh.ts reads and what
 * render/land.ts hands to the renderer. And that the list of surfaces is
 * the same list wherever it is written down.
 */
import { existsSync, mkdtempSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { inflateRawSync } from "node:zlib";
import { MeshoptDecoder } from "meshoptimizer/decoder";
import * as THREE from "three";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import { unpackLand } from "@/lib/dyning/land/format";
import { CARD, CELL, DRESSED, LAMP_MOST, SURFACES, UV_STEP, unpackMesh, type Decoder, type MeshFile, type MeshPart } from "@/lib/dyning/land/mesh";
import { createLand } from "@/lib/dyning/render/land";
import { setHour } from "@/lib/dyning/render/light";
import { MEAN, readSurfaces } from "@/lib/dyning/render/surfaces";
import type { V3 } from "@/lib/dyning/types";
import { packIsland } from "@/scripts/dyning/land-pack";

const root = join(__dirname, "..", "..");
const inflate = async (b: Uint8Array) => new Uint8Array(inflateRawSync(b));
const open = (path: string) => {
  const b = readFileSync(path);
  return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength) as ArrayBuffer;
};

/** Four corners, seen from the front against the clock. */
type Quad = { at: [V3, V3, V3, V3]; n: V3; tint?: V3; layer?: number; mat?: 0 | 1 | 2; uv?: number[]; lamp?: V3; sky?: number; small?: boolean; group?: number };

/** What kit.py's `finish` writes, for a handful of quads. */
function raw(name: string, quads: Quad[], props: unknown[] = [], only: string[] | null = null): Buffer {
  const n = quads.length * 4;
  const p = new Float32Array(n * 3);
  const nor = new Int8Array(n * 3);
  const uv = new Float32Array(n * 2);
  const c = new Uint8Array(n * 4);
  const l = new Uint8Array(n * 4);
  const g = new Uint8Array(n * 4);
  const t = new Uint32Array(quads.length * 6);
  const m = new Uint8Array(quads.length * 2);
  const s = new Uint8Array(quads.length * 2);
  const k = new Uint16Array(quads.length * 2);
  quads.forEach((q, i) => {
    q.at.forEach((v, j) => {
      const o = i * 4 + j;
      p.set(v, o * 3);
      nor.set(q.n.map((x) => Math.round(x * 127)), o * 3);
      uv.set(q.uv ? q.uv.slice(j * 2, j * 2 + 2) : [v[0] + v[2], v[1]], o * 2);
      c.set([...(q.tint ?? [1, 1, 1]).map((x) => Math.round(Math.sqrt(x) * 255)), Math.round((q.sky ?? 1) * 255)], o * 4);
      l.set([q.layer ?? 0, 0, 0, 0], o * 4);
      g.set([...(q.lamp ?? [0, 0, 0]).map((x) => Math.round(Math.sqrt(x / LAMP_MOST) * 255)), 0], o * 4);
    });
    t.set([0, 1, 2, 0, 2, 3].map((x) => x + i * 4), i * 6);
    m.fill(q.mat ?? 0, i * 2, i * 2 + 2);
    s.fill(q.small ? 1 : 0, i * 2, i * 2 + 2);
    k.fill(q.group ?? 0, i * 2, i * 2 + 2);
  });
  const arrays: [string, string, number[], number][] = [];
  const parts: Buffer[] = [];
  let at = 0;
  for (const [id, kind, shape, a] of [["p", "f4", [n, 3], p], ["n", "i1", [n, 3], nor], ["uv", "f4", [n, 2], uv], ["c", "u1", [n, 4], c], ["l", "u1", [n, 4], l], ["g", "u1", [n, 4], g], ["t", "u4", [t.length / 3, 3], t], ["m", "u1", [m.length], m], ["s", "u1", [s.length], s], ["k", "u2", [k.length], k]] as const) {
    arrays.push([id, kind, [...shape], at]);
    parts.push(Buffer.from(a.buffer, a.byteOffset, a.byteLength));
    at += a.byteLength;
  }
  const head = Buffer.from(JSON.stringify({ name, only, props, arrays }));
  const start = Buffer.alloc(8);
  start.write("DYR1", 0, "latin1");
  start.writeUInt32LE(head.length, 4);
  return Buffer.concat([start, head, ...parts]);
}
const hard = (name: string, more: object = {}) =>
  JSON.stringify({ name, points: [0, 0, 0, 4, 0, 0, 4, 0, 4], faces: [0, 2, 1], fabric: [0], lines: [], routes: [], spots: [], walks: [], lamps: [{ p: [10, 5, 10], colour: [1, 0.5, 0.2], size: 0.3 }], named: [], ...more });

/** A dome of many small faces, four metres wide: something to make plainer. */
function bent(x: number, z: number): Quad[] {
  const on = (i: number, j: number): V3 => {
    const [a, e] = [(i / 24) * Math.PI * 2, (j / 12) * Math.PI * 0.5];
    return [x + 2 * Math.cos(a) * Math.cos(e), 2 * Math.sin(e), z - 2 * Math.sin(a) * Math.cos(e)];
  };
  return Array.from({ length: 24 * 11 }, (_, k) => {
    const [i, j] = [k % 24, Math.floor(k / 24)];
    const m = on(i + 0.5, j + 0.5);
    return { at: [on(i, j), on(i + 1, j), on(i + 1, j + 1), on(i, j + 1)], n: [(m[0] - x) / 2, m[1] / 2, (m[2] - z) / 2], layer: 0 };
  });
}

const wall = (x: number, z: number, more: Partial<Quad> = {}): Quad => ({ at: [[x, 0, z], [x + 6, 0, z], [x + 6, 3, z], [x, 3, z]], n: [0, 0, 1], ...more });

describe("what is packed is what comes out", () => {
  const dir = mkdtempSync(join(tmpdir(), "land-"));
  let near: MeshFile;
  let far: MeshFile;
  let props: MeshFile;
  beforeAll(async () => {
    writeFileSync(
      join(dir, "byn.raw"),
      raw(
        "byn",
        [
          wall(10, 10, { layer: 2, tint: [0.5, 0.25, 1], sky: 0.6, lamp: [2, 1, 0.5] }),
          wall(100, 10, { layer: 0 }),
          wall(12, 12, { mat: 1, layer: 13, uv: [0.25, 0.5, 0.5, 0.5, 0.5, 0.75, 0.25, 0.75], small: true }),
          wall(14, 14, { mat: 2, layer: 12 }),
          // A knob on a door: nothing one sees from across the street.
          { at: [[17, 1, 17], [17.1, 1, 17], [17.1, 1.1, 17], [17, 1.1, 17]], n: [0, 0, 1], layer: 12 },
          // Two walls that kit.py found dark: one by a shutter in front of it, one by the house a metre away.
          { at: [[100, 0, 50], [106, 0, 50], [106, 6, 50], [100, 6, 50]], n: [0, 0, 1], layer: 0, sky: 0.2 },
          { at: [[102, 2, 50.2], [104, 2, 50.2], [104, 4, 50.2], [102, 4, 50.2]], n: [0, 0, 1], layer: 7, sky: 0.68 },
          { at: [[130, 0, 50], [136, 0, 50], [136, 6, 50], [130, 6, 50]], n: [0, 0, 1], layer: 0, sky: 0.2 },
          { at: [[110, 0, 51.2], [156, 0, 51.2], [156, 16, 51.2], [110, 16, 51.2]], n: [0, 0, -1], layer: 0, sky: 0.68 },
          ...bent(200, 10),
        ],
        [["tunna", 20, 1, 20, 0.5, 1.2, [0.9, 0.5, 0.4], 0.8, [1, 0.6, 0.2]], ["tunna", 26, 1, 20, 0, 1, null, 1, [0, 0, 0]], ["finns_inte", 0, 0, 0, 0, 1, null, 1, [0, 0, 0]], ["window_a", 12, 1, 10, 0, 1, null, 0.7, [0, 0, 0]]],
      ),
    );
    writeFileSync(join(dir, "byn.json"), hard("byn"));
    writeFileSync(join(dir, "props.raw"), raw("props", [wall(-1, 0, { layer: 8 }), wall(-1, 1.2, { layer: 8 }), { at: [[-0.5, 0, 0], [0.5, 0, 0], [0.5, 1.4, 0], [-0.5, 1.4, 0]], n: [0, 0, 1], layer: 7, group: 1 }], [], ["tunna", "window_a"]));
    writeFileSync(join(dir, "props.json"), JSON.stringify({ name: "props", points: [], faces: [], fabric: [], things: { tunna: { points: [0, 0, 0, 1, 0, 0, 1, 1, 0], faces: [0, 1, 2], fabric: [1] } } }));
    const said: string[] = [];
    await packIsland(dir, dir, (line) => said.push(line));
    expect(said.join("\n")).toMatch(/not in props\.py: finns_inte/);
    const read = (f: string) => unpackMesh(open(join(dir, f)), MeshoptDecoder as unknown as Decoder, inflate);
    [near, far, props] = await Promise.all([read("land-byn.v1.bin"), read("land-far.v1.bin"), read("props.v1.bin")]);
  });
  afterAll(() => rmSync(dir, { recursive: true, force: true }));

  const corner = (p: MeshPart, i: number): V3 => [0, 1, 2].map((a) => p.base[a] + p.step * p.place[i * 4 + a]) as V3;

  it("puts everything in the cell it stands in, close up and from afar", () => {
    const cell = (x: number, z: number) => `${Math.floor(x / CELL)}_${Math.floor(z / CELL)}`;
    const all = [cell(13, 10), cell(103, 10), cell(103, 50), cell(133, 50), cell(199, 9), cell(201, 9)];
    for (const id of all) expect(near.cells.map((c) => c.id)).toContain(id);
    // The far ones carry the district's name. A sign may be there (it is large), a pane is a plain dark face.
    for (const id of all) expect(far.cells.map((c) => c.id)).toContain(`byn/${id}`);
    expect(far.cells.every((c) => c.far && c.parts.every((p) => p.look < 2))).toBe(true);
    expect([...new Set(near.cells.find((c) => c.id === "0_0")!.parts.map((p) => p.look))].sort()).toEqual([0, 1, 2]);
  });

  it("keeps what is small by itself, and has a plainer version of what is round", () => {
    const at = (id: string, when: number) => near.cells.filter((c) => c.id === id).flatMap((c) => c.parts.filter((p) => p.look === 0 && p.when === when));
    const knob = at("0_0", 1);
    expect(knob).toHaveLength(1);
    expect(knob[0].index.length).toBe(6);
    // The walls are as plain as can be already: there is one of them for every distance.
    expect(at("0_0", 2)).toHaveLength(0);
    expect(at("0_0", 3)).toHaveLength(1);
    const faces = (when: number) => ["6_0", "6_-1", "5_0", "5_-1"].flatMap((id) => at(id, when)).reduce((n, p) => n + p.index.length / 3, 0);
    expect(faces(2)).toBeGreaterThan(20);
    expect(faces(2)).toBeLessThan(faces(0) * 0.75);
    // And one that is nothing but a shape, for the shadows.
    expect(faces(4)).toBeGreaterThan(10);
    expect(faces(4)).toBeLessThan(faces(0) * 0.5);
    // From afar the knob is gone.
    expect(far.cells.filter((c) => c.id === "byn/0_0").flatMap((c) => c.parts).every((p) => p.hi[0] - p.lo[0] > 0.9)).toBe(true);
  });

  it("lets a house darken a wall, and a shutter not", () => {
    const sky = (x: number) => {
      const all: number[] = [];
      for (const p of near.cells.flatMap((c) => c.parts.filter((q) => q.look === 0 && q.layer[0] === 0)))
        for (let i = 0; i < p.place.length / 4; i++) {
          const v = corner(p, i);
          if (v[0] >= x - 0.01 && v[0] <= x + 6.01 && Math.abs(v[2] - 50) < 0.01) all.push(p.tint[i * 4 + 3] / 255);
        }
      return all;
    };
    expect(sky(100).length).toBeGreaterThanOrEqual(4);
    expect(Math.min(...sky(100))).toBeGreaterThan(0.6);
    // Even so close to another it is not black: that one sends light back.
    expect(sky(130).length).toBeGreaterThanOrEqual(4);
    expect(Math.min(...sky(130))).toBeLessThan(0.45);
    expect(Math.min(...sky(130))).toBeGreaterThan(0.25);
  });

  it("hangs a picture of a window where the window is, for whoever looks from the sea", () => {
    expect(far.cards!.names).toEqual(["window_a"]);
    expect(far.cards!.rgba.length).toBe(far.cards!.wide * far.cards!.high * 4);
    const hung = far.cells.flatMap((c) => c.parts.filter((p) => p.layer[0] === CARD));
    expect(hung).toHaveLength(1);
    expect(hung[0].index.length).toBe(6);
    const x = Array.from({ length: 4 }, (_, i) => corner(hung[0], i)[0]);
    expect(Math.min(...x)).toBeCloseTo(11.5, 1);
    expect(Math.max(...x)).toBeCloseTo(12.5, 1);
    // Its colour is in the upper half: painted wood, as light as that surface is.
    const px = Array.from({ length: far.cards!.wide * far.cards!.high }, (_, i) => far.cards!.rgba.subarray(i * 4, i * 4 + 4)).filter((c) => c[3] === 255 && c[0] > 60);
    expect(px.length).toBeGreaterThan(300);
  });

  it("keeps places, colours, light and the way things face", () => {
    const p = near.cells.find((c) => c.id === "0_0")!.parts.find((q) => q.look === 0)!;
    const seen = Array.from({ length: p.place.length / 4 }, (_, i) => corner(p, i));
    for (const want of [[10, 0, 10], [16, 0, 10], [16, 3, 10], [10, 3, 10]]) expect(Math.min(...seen.map((v) => Math.hypot(v[0] - want[0], v[1] - want[1], v[2] - want[2])))).toBeLessThan(0.002);
    expect(p.layer[0]).toBe(2);
    expect((p.tint[0] / 255) ** 2).toBeCloseTo(0.5, 1);
    // An open wall sees two thirds of the sky, whatever stood in the way of the one ray that was sent before.
    expect(p.tint[3] / 255).toBeGreaterThan(0.6);
    expect(p.tint[3] / 255).toBeLessThan(0.72);
    expect((p.lamp[0] / 255) ** 2 * LAMP_MOST).toBeCloseTo(2, 1);
    expect([p.normal[0], p.normal[1], p.normal[2]]).toEqual([0, 0, 126]);
    // Metres along the surface, but for whole repeats taken off.
    const u = seen.map((v, i) => p.uv[i * 2] * UV_STEP - (v[0] + v[2]));
    for (const d of u) expect(Math.abs(d - Math.round(d / 48) * 48)).toBeLessThan(0.004);
  });

  it("keeps the place in the picture for what is cut out", () => {
    const p = near.cells.find((c) => c.id === "0_0")!.parts.find((q) => q.look === 1)!;
    const u = Array.from(p.uv, (v) => v / 32767);
    expect(Math.min(...u)).toBeCloseTo(0.25, 3);
    expect(Math.max(...u)).toBeCloseTo(0.75, 3);
  });

  it("gives every corner of a piece the same number, and other pieces others", () => {
    const own = near.cells.flatMap((c) => c.parts.map((p) => new Set(Array.from({ length: p.normal.length / 4 }, (_, i) => p.normal[i * 4 + 3]))));
    // One part may hold several pieces, but no more numbers than that.
    for (const s of own) expect(s.size).toBeLessThanOrEqual(5);
    expect(new Set(own.flatMap((s) => [...s])).size).toBeGreaterThan(2);
  });

  it("sets down what loose things are made of where they stand", async () => {
    const land = await unpackLand(open(join(dir, "land.v1.bin")), inflate);
    expect(land.fabric.length).toBe(3);
    // The second barrel, unturned, has its corner a metre east of where it stands.
    const all = Array.from({ length: land.corners.length / 3 }, (_, i) => [...land.corners.subarray(i * 3, i * 3 + 3)]);
    expect(all.some((v) => Math.hypot(v[0] - 27, v[1] - 1, v[2] - 20) < 0.02)).toBe(true);
    expect(land.lamps).toHaveLength(1);
  });

  it("is laid out bit by bit, and loose things may come before or after the place they stand in", () => {
    const eye: V3 = [15, 2, 30];
    const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 500);
    camera.position.set(...eye);
    camera.lookAt(15, 1, 0);
    camera.updateMatrixWorld();
    const night = setHour(0.95);
    const look = (order: ("near" | "things")[]) => {
      const land = createLand({ far, lamps: [{ p: [10, 5, 10], colour: [1, 0.5, 0.2], size: 0.3 }] }, null, "medium");
      const see = () => {
        land.update(eye, night, 1);
        land.group.traverse((o) => o.onBeforeRender(null as never, null as never, camera, null as never, null as never, null as never));
        return { ...land.stats };
      };
      const before = see();
      for (const k of order) if (k === "near") land.near("byn", near); else land.things(props);
      for (let i = 0; i < 50 && land.stats.waiting; i++) see();
      see();
      const after = see();
      const lit = land.lampAt([10, 4, 10], [0, 0, 0]);
      land.dispose();
      return { before, after, lit };
    };
    const a = look(["near", "things"]);
    const b = look(["things", "near"]);
    expect(a.before.triangles).toBeGreaterThan(0);
    expect(a.after.waiting).toBe(0);
    expect(a.after.loose).toBeGreaterThanOrEqual(2);
    expect(b.after).toEqual(a.after);
    expect(a.lit[0]).toBeGreaterThan(0.5);
    expect(a.lit[0]).toBeGreaterThan(a.lit[2]);
  });

  it("does not keep the corners of a plainer version twice", () => {
    const plainer = near.cells.flatMap((c) => c.parts.filter((p) => p.of).map((p) => ({ p, c })));
    // Only the dome has any: one to be seen, one that throws its shadow.
    expect(plainer.map(({ p }) => p.when)).toEqual([2, 4]);
    for (const { p, c } of plainer) {
      expect(c.parts).toContain(p.of);
      expect(p.place).toBe(p.of!.place);
      expect(Math.max(...p.index)).toBeLessThan(p.place.length / 4);
    }
  });

  it("comes to rest when it has changed its looks, and at once for one who was carried there", () => {
    const noon = setHour(0.5);
    const land = createLand({ far }, null, "medium");
    const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 500);
    const see = (eye: V3): number => {
      camera.position.set(...eye);
      camera.lookAt(202, 1, 10);
      camera.updateMatrixWorld();
      land.update(eye, noon, 1 / 60);
      land.group.traverse((o) => o.onBeforeRender(null as never, null as never, camera, null as never, null as never, null as never));
      return land.stats.triangles;
    };
    const across: V3 = [202, 2, 60];
    const close: V3 = [202, 2, 20];
    expect(land.ready(across)).toBe(false);
    land.near("byn", near);
    land.things(props);
    for (let i = 0; i < 90; i++) see(across);
    const plain = see(across);
    for (let i = 0; i < 60; i++) see(close);
    const full = see(close);
    expect(full).toBeGreaterThan(plain);
    // It used to tremble for ever between nearly all of it and all of it: dots all over a street.
    const casts = land.group.userData.casts;
    for (let i = 0; i < 9; i++) expect(see(close)).toBe(full);
    expect(land.group.userData.casts).toBe(casts);
    expect(land.ready(close)).toBe(true);
    land.cut();
    expect(see(across)).toBe(plain);
    land.cut();
    expect(see(close)).toBe(full);
    expect(land.ready(close)).toBe(true);
    land.dispose();
  });
});

describe("the surfaces are the same list everywhere", () => {
  const kit = readFileSync(join(root, "scripts", "dyning", "blender", "kit.py"), "utf8");

  it("in kit.py, in the same order and as wide", () => {
    const table = kit.slice(kit.indexOf("LAYERS = {"), kit.indexOf("LAYER = {"));
    const listed = [...table.matchAll(/^ {4}"(\w+)": \(([\d.]+),/gm)].map((m) => [m[1], +m[2]]);
    expect(listed).toEqual(SURFACES.map((s) => [...s]));
    expect(MEAN).toHaveLength(SURFACES.length);
  });

  it("and what is lighter than its picture is told in kit.py as the page takes it", () => {
    const told = [...kit.slice(kit.indexOf("LIGHTER = {"), kit.indexOf("LAYER.update(")).matchAll(/"\w+": \("(\w+)", ([\d.]+)\)/g)];
    expect(told.length).toBeGreaterThan(0);
    for (const [, of, light] of told) {
      expect(SURFACES.map((s) => s[0] as string)).toContain(of);
      expect(+light).toBe(DRESSED.light);
    }
    expect(kit).toContain(`LAYER.update({k: ${DRESSED.mark} + LAYER[of]`);
    // The mark goes on top of every number there is, a card's as well, and stays within a byte.
    expect(CARD).toBeLessThan(DRESSED.mark);
    expect(DRESSED.mark + CARD).toBeLessThan(256);
  });

  it("and what is cut out lies inside the picture", () => {
    const table = kit.slice(kit.indexOf("# CUT begins"), kit.indexOf("# CUT ends"));
    const listed = [...table.matchAll(/"(\w+)": \(([-\d., ]+)\)/g)].map((m) => m[2].split(",").map(Number));
    expect(listed.length).toBeGreaterThan(50);
    const tall = Math.max(1, ...listed.map((q) => 1 - q[1]));
    expect(tall).toBeLessThanOrEqual(1.25);
    for (const [u0, v0, u1, v1, w, h] of listed) {
      // The picture grew downwards once, and what was in it already kept its place: so v goes below nought.
      expect(0 <= u0 && u0 < u1 && u1 <= 1 && 1 - tall <= v0 && v0 < v1 && v1 <= 1).toBe(true);
      // As wide in the world as it is in the picture, or letters would be stretched.
      expect((u1 - u0) / (v1 - v0) / (w / h)).toBeGreaterThan(0.93);
      expect((u1 - u0) / (v1 - v0) / (w / h)).toBeLessThan(1.07);
    }
  });

  for (const [size, most] of [[2048, 600_000], [1024, 230_000]] as const) {
    const path = join(root, "public", "dyning", `cut-${size}.v1.avif`);
    it.skipIf(!existsSync(path))(`and they are in the picture of ${size}, which everybody waits for at the door`, () => {
      const file = readFileSync(path);
      expect(file.length).toBeLessThan(most);
      expect(file.toString("latin1", 4, 12)).toMatch(/^ftypavif|^ftypavis|^ftypmif1/);
      // "ispe": the box that says how wide and how high it is.
      const says = file.indexOf("ispe") + 8;
      expect([file.readUInt32BE(says), file.readUInt32BE(says + 4)]).toEqual([size, size * 1.25]);
    });
  }

  it("and once more for a browser that cannot read those, as wide and as high for its width", () => {
    const file = readFileSync(join(root, "public", "dyning", "cut-1024.v1.webp"));
    expect(file.length).toBeLessThan(360_000);
    expect(file.toString("latin1", 8, 16)).toBe("WEBPVP8X");
    // It has an alpha, or nothing would be cut out of anything.
    expect(file[20] & 0x10).toBe(0x10);
    expect([file.readUIntLE(24, 3) + 1, file.readUIntLE(27, 3) + 1]).toEqual([1024, 1280]);
  });

  for (const [size, most] of [[1024, 7_000_000], [512, 2_300_000]] as const) {
    const path = join(root, "public", "dyning", `surfaces-${size}.v3.bin`);
    it.skipIf(!existsSync(path))(`and in the file for ${size}, which is small enough to send`, () => {
      const file = open(path);
      const { head, from } = readSurfaces(file);
      expect(head.size).toBe(size);
      expect(head.layers.map((l) => [l.name, l.repeat])).toEqual(SURFACES.map((s) => [...s]));
      expect(statSync(path).size).toBeLessThan(most);
      for (const [at, bytes] of head.layers.flatMap((l) => [l.colour, l.relief])) {
        expect(from + at + bytes).toBeLessThanOrEqual(file.byteLength);
        expect(String.fromCharCode(...new Uint8Array(file, from + at + 4, 8))).toMatch(/^ftypavif|^ftypavis|^ftypmif1/);
      }
      // What a wall looks like before the pictures are there, and after, is the same from across the bay.
      head.layers.forEach((l, i) => l.mean.forEach((v, k) => expect(Math.abs(v - MEAN[i][k])).toBeLessThan(0.035)));
    });
  }
});

describe("the old aqueduct", () => {
  /** How many corners wear what, between the top of the steps and the far end of the arches. */
  const worn = async (name: string): Promise<Map<number, number>> => {
    const file = await unpackMesh(open(join(root, "public", "dyning", name)), MeshoptDecoder as unknown as Decoder, inflate);
    const of = new Map<number, number>();
    for (const q of file.cells.flatMap((c) => c.parts).filter((p) => p.look !== 1))
      for (let o = 0; o < q.place.length; o += 4) {
        const [x, z] = [q.base[0] + q.step * q.place[o], q.base[2] + q.step * q.place[o + 2]];
        if (x > 96 && x < 192 && z > -352 && z < -176) of.set(q.layer[o], (of.get(q.layer[o]) ?? 0) + 1);
      }
    return of;
  };
  const number = (name: string): number => SURFACES.findIndex((s) => s[0] === name);

  // It wore cast concrete once, which has the marks of its boards: close up it was built of planks.
  // (The file for afar has every district in it, and somebody has cast a few things up there.)
  for (const [name, most, cast] of [["land-forest.v1.bin", 20_000, 0], ["land-far.v1.bin", 400, 60]] as const)
    it(`is built of the island's rock in ${name}`, async () => {
      const of = await worn(name);
      expect(of.get(DRESSED.mark + number("rock")) ?? 0).toBeGreaterThan(most);
      expect(of.get(number("concrete")) ?? 0).toBeLessThanOrEqual(cast);
      for (const what of of.keys()) expect(what % DRESSED.mark).toBeLessThanOrEqual(CARD);
    });
});
