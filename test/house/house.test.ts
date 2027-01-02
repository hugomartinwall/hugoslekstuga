import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { MEMORY_HALL } from "@/lib/archive";
import { isGameSlug } from "@/lib/clusters";
import { MODELS, STAMPS } from "@/lib/house/models";
import { ROOM_NAMES } from "@/lib/house/names";
import { INSIDES, OPENINGS, STOPS } from "@/lib/house/places";
import { WORKS } from "@/lib/house/rooms";
import { tools } from "@/lib/tools";

const ROOT = process.cwd();
const read = (file: string) => readFileSync(join(ROOT, file), "utf8");
const rooms = OPENINGS.map((o) => o.room);

describe("what is in the house", () => {
  it("has a room the camera knows, one each", () => {
    for (const w of WORKS) expect(STOPS[w.room], w.slug).toBeDefined();
    expect(new Set(WORKS.map((w) => w.slug)).size).toBe(WORKS.length);
  });

  it("does not offer a key to a page that is not there", () => {
    for (const w of WORKS) {
      const page = join(ROOT, `app/(house)${w.href}/page.tsx`);
      if (w.ready) expect(existsSync(page), page).toBe(true);
    }
  });

  it("does not take a name the archive has", () => {
    const old = new Set(tools.map((t) => t.slug));
    for (const w of WORKS) expect(old.has(w.slug), w.slug).toBe(false);
  });

  it("knows every room by name, inside and out", () => {
    for (const r of rooms) {
      expect(ROOM_NAMES[r], r).toBeDefined();
      expect(INSIDES[r], r).toBeDefined();
      expect(STOPS[r], r).toBeDefined();
    }
  });
});

describe("the pages and the stage agree", () => {
  const pages = ["app/(house)/page.tsx", "app/(house)/about/page.tsx", "app/(house)/memory-hall/page.tsx"];

  it("every page says where to look, and marks its words", () => {
    for (const p of pages) {
      const text = read(p);
      expect(text, p).toMatch(/data-stop=/);
      expect(text, p).toMatch(/data-caption/);
      for (const [, stop] of text.matchAll(/data-stop="([a-z]+)"/g)) expect(Object.keys(STOPS), p).toContain(stop);
      for (const [, room] of text.matchAll(/data-(?:wake|enter)="room:([a-z]+)"/g)) expect(rooms, p).toContain(room);
    }
  });

  it("the front page goes through every storey", () => {
    const text = read(pages[0]);
    for (const stop of ["house", "workshop", "cellar", "attic"]) expect(text).toContain(`data-stop="${stop}"`);
    expect(text).toContain("WORKS.map");
    expect(text).toContain(`href="${MEMORY_HALL}"`);
  });

  it("somebody has every class and attribute the stylesheet draws", () => {
    const within = (dir: string): string[] => readdirSync(join(ROOT, dir), { withFileTypes: true }).flatMap((f) => (f.isDirectory() ? within(`${dir}/${f.name}`) : [`${dir}/${f.name}`]));
    const all = ["app/(house)", "components/house"].flatMap(within).concat("app/global-not-found.tsx").filter((f) => f.endsWith(".tsx")).map(read).join("\n");
    const css = read("app/(house)/house.css").replace(/\/\*[\s\S]*?\*\//g, "");
    const rules = [...css.matchAll(/([^{};]+)\{/g)].map(([, s]) => s).filter((s) => !s.trim().startsWith("@"));
    const names = new Set(rules.flatMap((s) => [...s.matchAll(/\.([a-z][\w-]*)|\[(data-[\w-]+)/g)].map(([, c, a]) => c ?? a)));
    expect(names.size).toBeGreaterThan(30);
    expect([...names].filter((n) => !new RegExp(`(?<![\\w-])${n}(?![\\w-])`).test(all))).toEqual([]);
  });

  it("borrows nothing from the archive's look", () => {
    const files = [...pages, "app/(house)/layout.tsx", ...readdirSync(join(ROOT, "components/house")).map((f) => `components/house/${f}`)];
    for (const f of files) expect(read(f), f).not.toMatch(/globals\.css|components\/ui\/|PixelIcon|BrandDot|chunk|font-pixel/);
  });
});

describe("what the workshop delivered", () => {
  const dir = join(ROOT, "public/house");
  const weigh = (file: string) => statSync(join(dir, file)).size;
  const models = Object.values(MODELS);

  it("is listed, and every file it names is there", () => {
    const described = readdirSync(join(ROOT, "lib/house/models")).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -5));
    expect(models.map((m) => m.name).sort()).toEqual(described.sort());
    for (const m of models) {
      expect(existsSync(join(dir, `${m.name}.glb.gz`)), m.name).toBe(true);
      for (const [name, s] of Object.entries(m.materials))
        for (const f of [s.c, s.n]) if (f) expect(existsSync(join(dir, "tex", `${f}.webp`)), `${m.name}: ${name} wants ${f}`).toBe(true);
      for (const light of Object.keys(m.maps ?? {})) for (const f of [`${m.name}_${light}.webp`, `${m.name}_${light}.s.webp`]) expect(existsSync(join(dir, f)), f).toBe(true);
    }
  });

  it("was indexed after the last bake: every file is what its address says", () => {
    // A browser keeps these for ever, so a file that changed under its old
    // stamp would never be seen. Mend: node scripts/house/index.mjs
    for (const [file, stamp] of Object.entries(STAMPS)) {
      const now = createHash("sha256").update(readFileSync(join(dir, file))).digest("hex").slice(0, 8);
      expect(now, file).toBe(stamp);
    }
    for (const m of models) expect(STAMPS, m.name).toHaveProperty([`${m.name}.glb.gz`]);
  });

  it("has all the old games and tools on show", () => {
    const cellar = MODELS.cellar;
    expect(cellar, "the cellar is built").toBeDefined();
    for (const t of tools) expect(cellar.anchors[`exhibit:${t.slug}`], t.slug).toBeDefined();
    for (const t of tools.filter((x) => isGameSlug(x.slug))) expect(cellar.parts, t.slug).toHaveProperty([`screen:${t.slug}`]);
  });

  it("is light enough for a phone", () => {
    // what a phone fetches before the whole house stands: the models, where the
    // grass stands, the half-size light, and the surfaces, at half size where there is one
    const sum = (files: string[]) => files.reduce((n, f) => n + weigh(f), 0);
    const tex = readdirSync(join(dir, "tex")).filter((f) => f.endsWith(".webp"));
    const surfaces = tex.filter((f) => f.endsWith(".s.webp") || !tex.includes(f.replace(".webp", ".s.webp")));
    const phone = sum([...models.map((m) => `${m.name}.glb.gz`), "meadow.bin.gz"]) + sum(readdirSync(dir).filter((f) => f.endsWith(".s.webp"))) + sum(surfaces.map((f) => `tex/${f}`));
    expect(phone / 1e6).toBeLessThan(16);
  });
});
