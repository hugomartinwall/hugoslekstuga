import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { BREAKS } from "../../lib/dyning/content/breaks";
import { TAGLINE, TITLE } from "../../lib/dyning/content/copy";
import { readPlane, unpackWorld } from "../../lib/dyning/sea/field";
import { WORKS } from "../../lib/house/rooms";
import { findTool } from "../../lib/tools";

/**
 * Surferdude's place on the site: a page of its own that borrows nothing from
 * the old catalogue, and says about itself only what its sea can show.
 */

const ROOT = join(__dirname, "..", "..");
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");
/** The page's folder, in the house's half of the site. */
const PAGE = "app/(house)/games/surferdude";
/** Every source file of the game. */
const sources = ["lib/dyning", PAGE].flatMap((dir) =>
  readdirSync(join(ROOT, dir), { recursive: true, encoding: "utf8" })
    .filter((f) => /\.(ts|tsx|css)$/.test(f))
    .map((f) => `${dir}/${f}`),
);

async function pageOf() {
  vi.doMock(join(ROOT, PAGE, "Client"), () => ({ default: () => null }));
  return (await import(join(ROOT, PAGE, "page"))) as { metadata: Record<string, unknown> };
}

describe("the page", () => {
  it("says its own name and address", async () => {
    const { metadata } = await pageOf();
    expect(metadata.title).toEqual({ absolute: `${TITLE} — Hugos Lekstuga` });
    expect(metadata.alternates).toEqual({ canonical: "https://hugoslekstuga.com/games/surferdude" });
    // Its first name, for an afternoon. It lives on in the folders and in the keys of the saved games, where nobody sees it.
    expect(JSON.stringify(metadata)).not.toMatch(/dyning/i);
    expect(TAGLINE.length).toBeGreaterThan(10);
  });

  it("is called the same in the house as at its own door", () => {
    const work = WORKS.find((w) => w.room === "surf")!;
    expect(work.title).toBe(TITLE);
    expect(work.action).toBe(`Play ${TITLE}`);
    expect(join(ROOT, `app/(house)${work.href}`)).toBe(join(ROOT, PAGE));
  });

  it("is still found where it was on its first day", async () => {
    const { default: config } = await import("../../next.config");
    expect(await config.redirects!()).toContainEqual({ source: "/games/dyning", destination: "/games/surferdude", permanent: true });
  });

  it("has a share picture beside it, taken from the game", () => {
    for (const f of ["opengraph-image.jpg", "opengraph-image.alt.txt"]) expect(existsSync(join(ROOT, PAGE, f)), f).toBe(true);
  });

  it("is not in the old catalogue", () => {
    expect(findTool("dyning")).toBeUndefined();
    expect(findTool("surferdude")).toBeUndefined();
  });
});

describe("the look", () => {
  it("wears none of the old arcade: no kit, no pixel fonts, no mascot, and nothing else out of its cupboards", () => {
    for (const file of sources) {
      const text = read(file);
      expect(text, file).not.toMatch(/from "(@\/|[./]+)components\//);
      expect(text, file).not.toMatch(/components\/ui|PixelIcon|pixel-icons|cabinet-screens|hugo\/sprite/);
      expect(text, file).not.toMatch(/--font-(pixel|display)|Silkscreen|Jersey|(btn|card|plate|chip)-chunk/);
    }
  });
});

describe("what leaves the device", () => {
  it("nothing: every address in the source is this site's own, or one a reader may follow", () => {
    for (const file of sources) {
      const text = read(file).replace(/\/\*[^]*?\*\/|\/\/ .*$/gm, "");
      for (const [url] of text.matchAll(/https?:\/\/[^\s"'`)]+/g)) expect(url, file).toMatch(/^https?:\/\/(freesound\.org|creativecommons\.org|www\.w3\.org|hugoslekstuga\.com)/);
      expect(text, file).not.toMatch(/XMLHttpRequest|sendBeacon|gtag|analytics/);
    }
  });
});

/**
 * How tall a wave stands where its lip lets go (B is 0 there: see
 * scripts/dyning/swell.py) and how hollow it breaks, for each of the
 * named breaks. The middle value of all the places it does so: a reef
 * that focuses one spot does not make the wave that tall.
 */
async function lips() {
  const file = readFileSync(join(ROOT, "public", "dyning", "world.v1.bin"));
  const world = await unpackWorld(Uint8Array.from(file).buffer);
  const middle = (values: number[]) => values.sort((a, b) => a - b)[values.length >> 1];
  return BREAKS.map((spot) => {
    const tall: number[] = [];
    const hollow: number[] = [];
    for (let z = spot.z - spot.r; z <= spot.z + spot.r; z += 4) {
      for (let x = spot.x - spot.r; x <= spot.x + spot.r; x += 4) {
        const broken = readPlane(world.B, world.size, x, z);
        if (Math.hypot(x - spot.x, z - spot.z) > spot.r || broken < -0.1 || broken > 0.3) continue;
        tall.push(readPlane(world.H, world.size, x, z));
        hollow.push(readPlane(world.K, world.size, x, z));
      }
    }
    return { id: spot.id, tall: middle(tall), hollow: middle(hollow) };
  });
}

describe("the description, against the sea it describes", () => {
  it("has its four waves, the soft one in the lagoon and the thirteen-metre one outside", async () => {
    const waves = (await lips()).sort((a, b) => a.tall - b.tall);
    expect(waves).toHaveLength(4);
    const [soft] = waves;
    const giant = waves[waves.length - 1];
    expect(soft.id).toBe("plask");
    expect(soft.tall).toBeLessThan(3);
    for (const other of waves.slice(1)) expect(other.hollow, other.id).toBeGreaterThan(soft.hollow);
    // If a new swell moves this one, the number in page.tsx moves with it.
    expect(giant.id).toBe("mormor");
    expect(giant.tall).toBeGreaterThan(12);
    expect(giant.tall).toBeLessThan(14);
  });
});
