// Shrinks a .glb from the kit: welds, quantizes and meshopt-compresses it.
// Called by kit.py; node scripts/house/pack.mjs in.glb out.glb
import { NodeIO, PropertyType } from "@gltf-transform/core";
import { ALL_EXTENSIONS } from "@gltf-transform/extensions";
import { dedup, meshopt, prune, weld } from "@gltf-transform/functions";
import { MeshoptEncoder } from "meshoptimizer";
import { statSync } from "node:fs";

const [src, dst] = process.argv.slice(2);
await MeshoptEncoder.ready;
const io = new NodeIO()
  .registerExtensions(ALL_EXTENSIONS)
  .registerDependencies({ "meshopt.encoder": MeshoptEncoder });
const doc = await io.read(src);
for (const mesh of doc.getRoot().listMeshes()) {
  for (const prim of mesh.listPrimitives()) {
    // the kit's tint is opaque; anything else the exporter adds is not ours
    for (const s of prim.listSemantics()) {
      if (/^(COLOR_[1-9]|TANGENT|_)/.test(s)) prim.setAttribute(s, null);
    }
    // Surfaces tile, so their coordinates go past 1, and the packer shortens
    // only what lies between 0 and 1. A thousandth of a tile is finer than any
    // dot in them: so they travel as whole thousandths, in half the room, and
    // the browser divides them again (assets.ts). What is wider than 32 tiles
    // does not fit and stays as it is.
    const uv = prim.getAttribute("TEXCOORD_0");
    const a = uv?.getArray();
    if (!(a instanceof Float32Array)) continue;
    let low = 0;
    let high = 0;
    for (const x of a) {
      low = Math.min(low, x);
      high = Math.max(high, x);
    }
    if (low >= 0 && high <= 1) continue;
    if (Math.max(-low, high) < 31.9) uv.setArray(Int16Array.from(a, (x) => Math.round(x * 1024))).setNormalized(false);
    else uv.setArray(a.map((x) => Math.round(x * 1024) / 1024));
  }
}
// A corner's place is rounded to a share of how wide its mesh is. Fourteen bits
// are two millimetres in a room, but the ground goes on to the hedge: that needs
// two more, or what lies in the earth loses its edges.
const wide = Math.max(
  ...doc
    .getRoot()
    .listMeshes()
    .flatMap((m) => m.listPrimitives())
    .map((p) => {
      const at = p.getAttribute("POSITION");
      const low = at.getMin([]);
      return Math.max(...at.getMax([]).map((x, i) => x - low[i]));
    }),
);
await doc.transform(
  // not materials: they differ by name alone, and the name is what the browser reads
  dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.MESH] }),
  prune({ keepAttributes: true, keepLeaves: true }),
  weld(),
  meshopt({ encoder: MeshoptEncoder, level: "medium", quantizePosition: wide > 40 ? 16 : 14, quantizeTexcoord: 14, quantizeColor: 8, quantizeNormal: 8 }),
);
await io.write(dst, doc);
let tris = 0;
for (const m of doc.getRoot().listMeshes())
  for (const p of m.listPrimitives()) tris += (p.getIndices()?.getCount() ?? 0) / 3;
console.log(`packed ${dst.split("/").pop()}: ${Math.round(statSync(dst).size / 1024)} KB, ${tris} triangles`);
