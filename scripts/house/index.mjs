/**
 * The last step after a bake: node scripts/house/index.mjs
 *
 * Looks up which files every material really uses (a surface is a pair,
 * wood_c and wood_n; a picture is a single file) and writes them into the
 * module's description, so the browser never asks for a file that is not
 * there. Zips the models, which halves them (the browser unzips them itself,
 * so it does not matter what the server thinks of a .glb). Then lists all
 * modules in lib/house/models/index.ts.
 */
import { existsSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { gzipSync } from "node:zlib";

const root = join(dirname(fileURLToPath(import.meta.url)), "../..");
const models = join(root, "lib/house/models");
const tex = join(root, "public/house/tex");
const there = (f) => existsSync(join(tex, `${f}.webp`));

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
const id = (n) => n.replace(/[^a-z0-9]/gi, "_");
writeFileSync(
  join(models, "index.ts"),
  `/** Written by scripts/house/index.mjs. Do not edit by hand. */\n\nimport type { ModelInfo } from "../engine/assets";\n${names.map((n) => `import ${id(n)} from "./${n}.json";`).join("\n")}\n\nexport const MODELS = { ${names.map(id).join(", ")} } as unknown as Record<string, ModelInfo>;\n`,
);
console.log(names.join(" "));
