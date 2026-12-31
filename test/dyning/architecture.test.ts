import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * What keeps the ride a sum and not a mood: the sea, the rules and the
 * robots are plain arithmetic over a clock they are handed. The same hands
 * at the same moment give the same ride, on every machine, drawn or not.
 */

const LIB = join(__dirname, "../../lib/dyning");
const files = readdirSync(LIB, { recursive: true, encoding: "utf8" }).filter((f) => /\.tsx?$/.test(f)).sort();
/** The source without its comments, so that prose may say "window". */
const code = (f: string) => readFileSync(join(LIB, f), "utf8").replace(/\/\*[^]*?\*\//g, " ").replace(/(^|[^:"'`])\/\/.*$/gm, "$1");
const pure = files.filter((f) => /^(sim|content|bots|sea)\//.test(f) && f !== "sea/glsl.ts");
const imports = (f: string) => [...code(f).matchAll(/(?:from|import)\s*\(?\s*"([^"]+)"/g)].map((m) => m[1]);

describe("the part that is only arithmetic", () => {
  it("is all there", () => {
    expect(pure.length).toBeGreaterThan(12);
  });

  it("draws nothing, plays nothing and knows no page", () => {
    for (const f of pure) {
      for (const from of imports(f)) expect(from, f).not.toMatch(/^three|react|\/(render|ui|audio|input)\//);
      expect(code(f), f).not.toMatch(/\b(window|document|navigator|requestAnimationFrame|HTMLElement)\b/);
    }
  });

  it("asks no clock and rolls no dice", () => {
    for (const f of pure) expect(code(f), f).not.toMatch(/Math\.random|Date\.now|new Date|performance\.|crypto\./);
  });
});

describe("what is kept, and where", () => {
  it("is kept by save.ts and nobody else, under the site's own name", () => {
    for (const f of files) if (f !== "save.ts") expect(code(f), f).not.toMatch(/\b(local|session)Storage\b|indexedDB|document\.cookie/);
    const keys = [...code("save.ts").matchAll(/"(hugoslekstuga:[^"]*)"/g)].map((m) => m[1]);
    expect(keys.length).toBeGreaterThan(0);
    for (const k of keys) expect(k).toMatch(/^hugoslekstuga:dyning:/);
  });
});

describe("the shell", () => {
  it("can be imported where there is no page, and does nothing until it is asked", async () => {
    expect(typeof window).toBe("undefined");
    const { createDyning } = await import("../../lib/dyning/game");
    expect(typeof createDyning).toBe("function");
  });

  it("takes down every listener it puts up", () => {
    // Whoever adds one by hand takes it away by hand, in the same file.
    for (const f of files) {
      const c = code(f);
      const put = c.match(/addEventListener/g)?.length ?? 0;
      if (put > 0) expect(c.match(/removeEventListener|\bsignal\b|\{ once: true/g)?.length ?? 0, f).toBeGreaterThan(0);
    }
  });
});
