/**
 * Sends the robot over the island's routes and says how it went.
 *
 *   npx tsx scripts/dyning/run-routes.ts [--built DIR] [--only ID[,ID]] [--trace OUT.json] [--rate 30] [--why]
 *
 * With --built it reads the districts as the Blender scripts left them
 * (NAME.json, the loose things of NAME.raw and props.json), so a route can
 * be tried before anything is packed; without it, the game's own file,
 * public/dyning/land.v1.bin. The ground is the real one, the sea is calm.
 *
 * One line a route: whether he got to the bell or what became of him, how
 * long, how many gates and coins, what he did, and what the medals should
 * be. --trace writes where he was and how he held himself (`rate` times a
 * second), --why everything that happened, second by second. The exit code
 * is 1 when a route cannot be run.
 */
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { medalsFrom, runRoute, type RunFrame } from "../../lib/dyning/bots/runner";
import { joinLand, unpackLand, type DistrictFile, type Land } from "../../lib/dyning/land/format";
import { createSolid, groundFabric } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { unpackWorld } from "../../lib/dyning/sea/field";

const ROOT = join(__dirname, "..", "..");
const args = process.argv.slice(2);
const flag = (name: string): string | undefined => {
  const i = args.indexOf(`--${name}`);
  return i < 0 ? undefined : (args[i + 1] ?? "");
};

type Things = Record<string, { points: number[]; faces: number[]; fabric: number[] }>;
type Put = [name: string, x: number, y: number, z: number, yaw: number, scale: number, ...rest: unknown[]];

/** The districts of a folder as one, with the solid parts of the loose things where they stand. */
function readBuilt(dir: string): Land {
  const names = readdirSync(dir).filter((f) => f.endsWith(".json") && f !== "props.json");
  const things: Things = existsSync(join(dir, "props.json")) ? ((JSON.parse(readFileSync(join(dir, "props.json"), "utf8")) as { things?: Things }).things ?? {}) : {};
  const parts: DistrictFile[] = [];
  for (const f of names) {
    const part = JSON.parse(readFileSync(join(dir, f), "utf8")) as DistrictFile;
    if (!Array.isArray(part.points) || !Array.isArray(part.faces)) continue;
    const raw = join(dir, f.replace(/\.json$/, ".raw"));
    if (existsSync(raw)) {
      const b = readFileSync(raw);
      const head = JSON.parse(b.toString("utf8", 8, 8 + b.readUInt32LE(4))) as { props?: Put[] };
      for (const [name, x, y, z, yaw, scale] of head.props ?? []) {
        const t = things[name];
        if (!t || !t.faces?.length) continue;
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
  const built = flag("built");
  const only = flag("only")?.split(",");
  const trace = flag("trace");
  const why = args.includes("--why");
  let land: Land;
  if (built) land = readBuilt(built);
  else {
    const file = join(ROOT, "public", "dyning", "land.v1.bin");
    if (!existsSync(file)) {
      console.log("there is no public/dyning/land.v1.bin yet: say --built DIR");
      process.exitCode = 1;
      return;
    }
    land = await unpackLand(Uint8Array.from(readFileSync(file)).buffer);
  }
  // The one for wheels is the moped's (test/dyning/moped.test.ts): these are legs.
  const routes = land.routes.filter((r) => (only ? only.includes(r.id) : !r.wheels));
  if (!routes.length) {
    console.log(`no such route${only ? ` (${only.join(", ")})` : ""}. There are: ${land.routes.map((r) => r.id).join(", ") || "none"}`);
    process.exitCode = 1;
    return;
  }
  const survey = surveyOf(await unpackWorld(Uint8Array.from(readFileSync(join(ROOT, "public", "dyning", "world.v1.bin"))).buffer));
  const solid = createSolid(land, survey.groundAt, groundFabric(survey));
  const num = (v: number): string => v.toFixed(1);
  const spot = (p: readonly number[]): string => `(${p.map((v) => v.toFixed(1)).join(", ")})`;
  const tracks: object[] = [];
  let bad = 0;
  for (const r of routes) {
    // What a builder gets wrong most: a point, a gate or a post that hangs in the air or stands in something.
    const loose = r.line.flatMap((q, k) => (solid.floor(q.p[0], q.p[1] + 0.35, q.p[2], 1.2, { d: 0, p: [0, 0, 0], n: [0, 1, 0], fabric: "stone", hold: 0 }) || q.do ? [] : [k]));
    const frames: object[] = [];
    const events: string[] = [];
    const cut = (v: number): number => Math.round(v * 1000) / 1000;
    const each = (f: RunFrame): void => {
      const q = f.pose;
      frames.push({ t: cut(f.t), at: f.at, p: f.p.map(cut), v: f.v.map(cut), yaw: cut(f.yaw), pose: { ...q, ...Object.fromEntries(Object.entries(q).flatMap(([k, v]) => (typeof v === "number" ? [[k, cut(v)]] : []))), grip: q.grip.map((g) => (g ? g.map(cut) : null)), look: q.look ? q.look.map(cut) : null } });
    };
    const res = runRoute(r, solid, {
      rate: Number(flag("rate") ?? 30),
      ...(trace !== undefined ? { each } : {}),
      hear: (e, t) => {
        if (e.k !== "step" && e.k !== "stroke") events.push(`${num(t)} ${e.k}${"line" in e ? ` ${e.line}` : ""}${"on" in e && typeof e.on === "string" ? ` ${e.on}` : ""}${"rolled" in e && e.rolled ? " rolled" : ""}${"score" in e ? ` ${e.score}` : ""}`);
      },
    });
    const did = Object.entries(res.moves)
      .filter(([k]) => k !== "ground")
      .sort((a, b) => b[1] - a[1])
      .map(([k, n]) => `${k} ${n}`)
      .join(", ");
    const got = `gates ${res.gates}/${r.gates.length}  coins ${res.coins}/${r.coins.length}`;
    if (res.ok) {
      const m = medalsFrom(res.seconds);
      console.log(`${r.id.padEnd(13)} ok    ${num(res.seconds).padStart(6)} s  ${got}  gold ${num(m.gold)} silver ${num(m.silver)} bronze ${num(m.bronze)}  flow ${res.flow}  ${did}`);
    } else {
      bad++;
      const l = res.lost!;
      const q = r.line[l.point];
      const n = r.line[l.point + 1];
      console.log(`${r.id.padEnd(13)} FAILS ${num(res.seconds).padStart(6)} s  ${got}  he ${l.why}. Last point ${l.point}${q ? ` ${spot(q.p)}${q.do ? ` "${q.do}"` : ""}` : ""}, on his way to ${n ? `${l.point + 1} ${spot(n.p)}` : "the end"}; left the ground at ${spot(l.from)}; is now at ${spot(l.p)} (${l.move})  ${did}`);
    }
    const sunk = r.line.flatMap((q, k) => (solid.ground(q.p[0], q.p[2]) > q.p[1] + 0.3 && q.do !== "dive" && q.p[1] > -0.5 ? [k] : []));
    if (sunk.length) console.log(`              points under the ground: ${sunk.map((k) => `${k} ${spot(r.line[k].p)}, the ground there is at ${num(solid.ground(r.line[k].p[0], r.line[k].p[2]))}`).join("  ")}`);
    if (loose.length) console.log(`              points with nothing to stand on under them: ${loose.map((k) => `${k} ${spot(r.line[k].p)}`).join("  ")}`);
    if (why) console.log(`              ${events.join("; ")}`);
    if (trace !== undefined) tracks.push({ id: r.id, ok: res.ok, seconds: res.seconds, frames });
  }
  if (trace) writeFileSync(trace, JSON.stringify({ routes: tracks }));
  process.exitCode = bad ? 1 : 0;
}

void main();
