/**
 * Where the lamps' light falls on the sand and the turf (lib/dyning/land/lamplight.ts).
 *
 *   npx tsx scripts/dyning/lamplight.ts
 *
 * Reads the island as it is packed, and writes public/dyning/lamplight.v1.bin. To
 * be done again after land-pack.ts, when a lamp or a wall has moved.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { constants, deflateRawSync } from "node:zlib";
import { unpackLand } from "../../lib/dyning/land/format";
import { lamplightOf, packLamplight } from "../../lib/dyning/land/lamplight";
import { createSolid, groundFabric } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";

async function main(): Promise<void> {
  const dir = join(process.cwd(), "public", "dyning");
  const open = (name: string): ArrayBuffer => Uint8Array.from(readFileSync(join(dir, name))).buffer;
  const survey = surveyOf(await unpackWorld(open("world.v1.bin")));
  const land = await unpackLand(open("land.v1.bin"));
  const start = Date.now();
  const map = lamplightOf(land.lamps, createSolid(land, survey.groundAt, groundFabric(survey)));
  const { head, body } = packLamplight(map);
  const file = Buffer.concat([head, deflateRawSync(body, { level: 9, strategy: constants.Z_DEFAULT_STRATEGY })]);
  writeFileSync(join(dir, "lamplight.v1.bin"), file);
  let lit = 0;
  for (let i = 0; i < map.light.length; i += 4) if (Math.max(map.light[i], map.light[i + 1], map.light[i + 2]) > 12) lit++;
  console.log(
    `lamplight.v1.bin: ${(file.length / 1e3).toFixed(0)} kB, ${map.nx} x ${map.nz} m, light on ${lit} m²; ${map.out.length} lamps, ${map.out.filter((o) => o < 0.2).length} of them indoors (${((Date.now() - start) / 1000).toFixed(1)} s)`,
  );
}

void main();
