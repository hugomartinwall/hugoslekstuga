/**
 * How Pelle runs: the robot's own way over the four routes where he stands
 * with his "race you", ten times a second, packed as a ghost's is.
 *
 *   npx tsx scripts/dyning/pelle.ts [--built DIR]     writes lib/dyning/content/pelle.ts
 *
 * Run it whenever the island has been packed again: he runs where there was
 * something to run on. A route the robot cannot do is left out, and Pelle
 * does not stand there. How much slower than a robot he is, is a matter for
 * sim/errands/pelle.ts.
 */
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { runRoute, type RunFrame } from "../../lib/dyning/bots/runner";
import { joinLand, unpackLand, type DistrictFile, type Land } from "../../lib/dyning/land/format";
import { createSolid, groundFabric } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { packTrack, TICK, unpackTrack, type Track } from "../../lib/dyning/sim/life/track";

const ROOT = join(__dirname, "..", "..");
const HIS = ["trapporna", "bryggan", "taken", "fyren"];

type Things = Record<string, { points: number[]; faces: number[]; fabric: number[] }>;
type Put = [name: string, x: number, y: number, z: number, yaw: number, scale: number, ...rest: unknown[]];

/** The districts of a folder as one, as run-routes.ts reads them. */
function readBuilt(dir: string): Land {
  const things: Things = existsSync(join(dir, "props.json")) ? ((JSON.parse(readFileSync(join(dir, "props.json"), "utf8")) as { things?: Things }).things ?? {}) : {};
  const parts: DistrictFile[] = [];
  for (const f of readdirSync(dir).filter((n) => n.endsWith(".json") && n !== "props.json")) {
    const part = JSON.parse(readFileSync(join(dir, f), "utf8")) as DistrictFile;
    if (!Array.isArray(part.points) || !Array.isArray(part.faces)) continue;
    const raw = join(dir, f.replace(/\.json$/, ".raw"));
    if (existsSync(raw)) {
      const b = readFileSync(raw);
      const head = JSON.parse(b.toString("utf8", 8, 8 + b.readUInt32LE(4))) as { props?: Put[] };
      for (const [name, x, y, z, yaw, scale] of head.props ?? []) {
        const t = things[name];
        if (!t?.faces?.length) continue;
        const at = part.points.length / 3;
        const c = Math.cos(yaw) * scale;
        const s = Math.sin(yaw) * scale;
        for (let i = 0; i < t.points.length; i += 3) part.points.push(x + c * t.points[i] + s * t.points[i + 2], y + scale * t.points[i + 1], z - s * t.points[i] + c * t.points[i + 2]);
        for (const q of t.faces) part.faces.push(q + at);
        part.fabric.push(...t.fabric);
      }
    }
    parts.push(part);
  }
  return joinLand(parts);
}

async function main(): Promise<void> {
  const i = process.argv.indexOf("--built");
  const file = join(ROOT, "public", "dyning", "land.v1.bin");
  if (i < 0 && !existsSync(file)) throw new Error("there is no public/dyning/land.v1.bin yet: say --built DIR");
  const land = i < 0 ? await unpackLand(Uint8Array.from(readFileSync(file)).buffer) : readBuilt(process.argv[i + 1]);
  const survey = surveyOf(await unpackWorld(Uint8Array.from(readFileSync(join(ROOT, "public", "dyning", "world.v1.bin"))).buffer));
  const solid = createSolid(land, survey.groundAt, groundFabric(survey));
  const lines: string[] = [];
  for (const id of HIS) {
    const route = land.routes.find((r) => r.id === id);
    if (!route) {
      console.log(`${id}: there is no such route`);
      continue;
    }
    const track: Track = [];
    const run = runRoute(route, solid, {
      rate: 1 / TICK,
      each(f: RunFrame) {
        track.push({ p: [...f.p], yaw: f.yaw, move: f.pose.move, speed: Math.hypot(f.v[0], f.v[2]) });
      },
    });
    if (!run.ok) {
      console.log(`${id}: the robot did not get there (${JSON.stringify(run.lost)}): Pelle stays away`);
      continue;
    }
    const text = packTrack(track);
    const back = unpackTrack(text);
    if (!back || back.length !== track.length) throw new Error(`${id}: what was packed does not come out again`);
    lines.push(`  ${id}: {\n    seconds: ${(Math.round(run.seconds * 100) / 100).toFixed(2)},\n    track: "${text}",\n  },`);
    console.log(`${id}: ${run.seconds.toFixed(1)} s, ${track.length} points, ${text.length} letters`);
  }
  if (!lines.length) throw new Error("not one of his routes can be run");
  writeFileSync(
    join(ROOT, "lib", "dyning", "content", "pelle.ts"),
    `/**\n * Written by scripts/dyning/pelle.ts: how the robot ran the routes where Pelle\n * stands, s and ten points to each (sim/life/track.ts). Do not mend it by hand.\n */\nexport const LAPS: Readonly<Record<string, { seconds: number; track: string }>> = {\n${lines.join("\n")}\n};\n`,
  );
}

void main().catch((e) => {
  console.error(String(e));
  process.exitCode = 1;
});
