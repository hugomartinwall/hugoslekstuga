/**
 * Him and his clothes as they stand in their files, unpacked: what the straps
 * of the sack are laid on (blender/errands.py, which runs this by itself).
 *
 *   node scripts/dyning/errands-rest.mjs DIR
 *
 * One pair of files for each mesh of man.v1.glb and wear.v1.glb: NAME.v, its
 * points (float32, three to each, m), and NAME.f, its triangles (uint32).
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MeshoptDecoder } from "meshoptimizer/decoder";

const PUBLIC = join(dirname(fileURLToPath(import.meta.url)), "..", "..", "public", "dyning");
const WIDE = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4 };
/** How a number is read, how many bytes it is, and what 1 is when it says so. */
const KIND = {
  5120: ["getInt8", 1, 127],
  5121: ["getUint8", 1, 255],
  5122: ["getInt16", 2, 32767],
  5123: ["getUint16", 2, 65535],
  5125: ["getUint32", 4, 1],
  5126: ["getFloat32", 4, 1],
};

const [out] = process.argv.slice(2);
if (!out) throw new Error("node errands-rest.mjs DIR");
mkdirSync(out, { recursive: true });
await MeshoptDecoder.ready;

for (const file of ["man", "wear"]) {
  const b = readFileSync(join(PUBLIC, `${file}.v1.glb`));
  const words = b.readUInt32LE(12);
  const j = JSON.parse(b.toString("utf8", 20, 20 + words));
  const bin = b.subarray(20 + words + 8);
  const views = new Map();
  /** The bytes of a view, unpacked. */
  const view = (i) => {
    if (views.has(i)) return views.get(i);
    const v = j.bufferViews[i];
    const e = v.extensions?.EXT_meshopt_compression;
    let bytes;
    if (e) {
      bytes = new Uint8Array(e.count * e.byteStride);
      MeshoptDecoder.decodeGltfBuffer(bytes, e.count, e.byteStride, Uint8Array.from(bin.subarray(e.byteOffset ?? 0, (e.byteOffset ?? 0) + e.byteLength)), e.mode, e.filter);
    } else bytes = Uint8Array.from(bin.subarray(v.byteOffset ?? 0, (v.byteOffset ?? 0) + v.byteLength));
    views.set(i, bytes);
    return bytes;
  };
  const read = (i) => {
    const a = j.accessors[i];
    const v = j.bufferViews[a.bufferView];
    const wide = WIDE[a.type];
    const [get, size, one] = KIND[a.componentType];
    const bytes = view(a.bufferView);
    const step = v.byteStride ?? v.extensions?.EXT_meshopt_compression?.byteStride ?? wide * size;
    const d = new DataView(bytes.buffer, bytes.byteOffset);
    const all = new Float64Array(a.count * wide);
    for (let q = 0; q < a.count; q++) for (let c = 0; c < wide; c++) all[q * wide + c] = d[get]((a.byteOffset ?? 0) + q * step + c * size, true) / (a.normalized ? one : 1);
    return all;
  };
  for (const node of j.nodes) {
    if (node.mesh === undefined) continue;
    const [part] = j.meshes[node.mesh].primitives;
    const points = read(part.attributes.POSITION);
    const [s, t] = [node.scale ?? [1, 1, 1], node.translation ?? [0, 0, 0]];
    writeFileSync(join(out, `${file}-${node.name}.v`), Buffer.from(Float32Array.from(points, (v, i) => v * s[i % 3] + t[i % 3]).buffer));
    writeFileSync(join(out, `${file}-${node.name}.f`), Buffer.from(Uint32Array.from(read(part.indices)).buffer));
  }
}
