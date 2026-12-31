/**
 * Writes the land as it is walked on and drawn (after the rain, the shelf
 * under the shower, and everything in content/grading.ts), for the Blender
 * scripts to build against:
 *
 *   npx tsx scripts/dyning/land-dump.ts OUT_DIR
 *
 * land.f32: 1024 by 1024 heights in metres, three metres apart, row by row
 * from the north-west corner. scripts/dyning/blender/ground.py reads it and
 * runs this by itself when it is not there or older than the grading.
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";

async function main(): Promise<void> {
  const out = process.argv[2];
  if (!out) throw new Error("say where to: npx tsx scripts/dyning/land-dump.ts OUT_DIR");
  mkdirSync(out, { recursive: true });
  const world = await unpackWorld(Uint8Array.from(readFileSync(join(__dirname, "..", "..", "public", "dyning", "world.v1.bin"))).buffer);
  const land = surveyOf(world);
  writeFileSync(join(out, "land.f32"), Buffer.from(land.height.buffer, land.height.byteOffset, land.height.byteLength));
  console.log(`land.f32: ${land.n} by ${land.n}, ${land.cell} m apart`);
}

void main();
