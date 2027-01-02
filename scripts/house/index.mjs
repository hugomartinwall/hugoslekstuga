/**
 * The last step after a bake: node scripts/house/index.mjs
 *
 * Looks up which files every material really uses (a surface is a pair,
 * wood_c and wood_n; a picture is a single file) and writes them into the
 * module's description, so the browser never asks for a file that is not
 * there. Zips the models, which halves them (the browser unzips them itself,
 * so it does not matter what the server thinks of a .glb). Makes the phone's
 * half-size copy of every large surface (wood_c.s.webp). Then lists all
 * modules in lib/house/models/index.ts, with a stamp of every file they use:
 * the stamp is part of the address, so a browser may keep a file for ever and
 * still gets the new one after the next bake (next.config.ts says the first
 * half of that).
 */
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, rmSync, statSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";
import sharp from "sharp";

const root = join(dirname(fileURLToPath(import.meta.url)), "../..");
const models = join(root, "lib/house/models");
const tex = join(root, "public/house/tex");
const there = (f) => existsSync(join(tex, `${f}.webp`));

/** A phone has a small screen and little graphics memory: half the size will do. */
async function halve(f) {
  const from = join(tex, `${f}.webp`);
  const to = join(tex, `${f}.s.webp`);
  const { width, height } = await sharp(from).metadata();
  if (Math.max(width, height) <= 512) return false;
  if (existsSync(to) && statSync(to).mtimeMs > statSync(from).mtimeMs) return true;
  await sharp(from).resize(Math.round(width / 2), Math.round(height / 2), { fit: "fill" }).webp({ quality: 84, effort: 6, smartSubsample: true }).toFile(to);
  return true;
}

const names = readdirSync(models)
  .filter((f) => f.endsWith(".json"))
  .map((f) => f.slice(0, -5))
  .sort();
for (const n of names) {
  const path = join(models, `${n}.json`);
  const info = JSON.parse(readFileSync(path, "utf8"));
  for (const [name, m] of Object.entries(info.materials))
    for (const k of ["c", "n"]) {
      if (!m[k] || there(m[k])) continue;
      if (there(`${m[k]}_${k}`)) m[k] = `${m[k]}_${k}`;
      else {
        console.warn(`${n}: ${name} asks for ${m[k]} (${k}), which does not exist`);
        delete m[k];
      }
    }
  writeFileSync(path, JSON.stringify(info));
  const glb = join(root, "public/house", `${n}.glb`);
  if (existsSync(glb)) {
    writeFileSync(`${glb}.gz`, gzipSync(readFileSync(glb), { level: 9 }));
    rmSync(glb);
  }
}

/** Every file a visitor may ask for, and what is in it. */
const files = new Set(["tex/foam.webp", "tex/ripple.webp", "tex/garden.webp", "tex/garden.s.webp", "meadow.bin.gz"]);
const surfaces = new Set();
for (const n of names) {
  const info = JSON.parse(readFileSync(join(models, `${n}.json`), "utf8"));
  files.add(`${n}.glb.gz`);
  for (const g of ["lamp", "aux", "sky", "key"]) if (info.maps[g] !== undefined) files.add(`${n}_${g}.webp`).add(`${n}_${g}.s.webp`);
  for (const m of Object.values(info.materials)) for (const k of ["c", "n"]) if (m[k]) surfaces.add(m[k]);
}
for (const f of surfaces) {
  files.add(`tex/${f}.webp`);
  if (await halve(f)) files.add(`tex/${f}.s.webp`);
}
const stamps = {};
for (const f of [...files].sort()) {
  const path = join(root, "public/house", f);
  if (existsSync(path)) stamps[f] = createHash("sha256").update(readFileSync(path)).digest("hex").slice(0, 8);
  else console.warn(`missing: public/house/${f}`);
}

const id = (n) => n.replace(/[^a-z0-9]/gi, "_");
writeFileSync(
  join(models, "index.ts"),
  `/** Written by scripts/house/index.mjs. Do not edit by hand. */\n\nimport type { ModelInfo } from "../engine/assets";\n${names.map((n) => `import ${id(n)} from "./${n}.json";`).join("\n")}\n\nexport const MODELS = { ${names.map(id).join(", ")} } as unknown as Record<string, ModelInfo>;\n\n/** What is in every file, for its address. */\nexport const STAMPS: Record<string, string> = ${JSON.stringify(stamps, null, 2)};\n`,
);
console.log(names.join(" "));
