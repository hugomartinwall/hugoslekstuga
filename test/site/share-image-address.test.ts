import { readFileSync } from "node:fs";
import { join } from "node:path";
import sharp from "sharp";
import { describe, expect, it, vi } from "vitest";
import nextConfig from "../../next.config";
import { pathFor } from "../../lib/clusters";
import { OG_SIZE, renderToolOG } from "../../lib/og";
import { SITE_NAME } from "../../lib/site";
import { tools } from "../../lib/tools";
import { fingerprint, recorded } from "./drawn";

/**
 * The address of a share image is `…/opengraph-image?<hash>`, and the
 * hash is of the route file's bytes and nothing else. The fourteen cards
 * are drawn in lib/og.tsx from the registry, so a new design, tagline,
 * colour or icon changes a picture and leaves its address where it was,
 * and whatever keeps pictures by their address (link previews do) goes
 * on showing the old one. The cards kept their old addresses through
 * the 2026-11 redesign that way.
 *
 * So an image route's file says the fingerprint of its picture in its
 * first line, `// Picture 1a2b3c4d: …`. This suite draws each picture
 * and holds its file to it: a picture that changes fails here until its
 * file says the new fingerprint, and saying it changes the file, and
 * with it the address.
 */

vi.mock("next/og", async () => ({
  ImageResponse: (await import("./drawn")).RecordedImage,
}));

const ROOT = join(__dirname, "..", "..");
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");

/** The old site's own picture, on its two pages in the memory hall. The new
 *  site's is a photograph (see the last test). */
const OLD_SITE_IMAGE = "app/(archive)/memory-hall/opengraph-image.tsx";
const cardFile = (slug: string) => `app/(archive)${pathFor(slug)}/opengraph-image.tsx`;

type ImageRoute = {
  default: () => unknown;
  alt: string;
  size: unknown;
  contentType: string;
};
const load = (file: string): Promise<ImageRoute> => import(file);

const HOW_TO_MEND = `
A picture and its file's first line have parted ways. If the picture was meant to change, its
address has to change with it: make the first line of each file below start with the
fingerprint shown as expected, "// Picture 1a2b3c4d: " (a neighbour has the rest of the line).
`;

describe("a share image's address follows its picture", () => {
  it("each card's route draws its own card, at the cards' size, under its own title", async () => {
    for (const tool of tools) {
      const file = cardFile(tool.slug);
      const route = await load(`../../${file}`);
      expect(
        { alt: route.alt, size: route.size, contentType: route.contentType },
        file,
      ).toEqual({
        alt: `${tool.title} — ${SITE_NAME}`,
        size: OG_SIZE,
        contentType: "image/png",
      });
      expect(fingerprint(recorded(route.default())), file).toBe(
        fingerprint(recorded(renderToolOG(tool.slug))),
      );
    }
  });

  it("a card is still at the address it had before the archive", async () => {
    // Next adds a suffix to an image file's address inside a route group.
    // Links shared before the move ask for the address without it.
    for (const family of ["tools", "games"]) {
      const file = `../../app/(archive)/${family}/[slug]/opengraph-image/route`;
      const old: {
        dynamicParams: boolean;
        generateStaticParams: () => { slug: string }[];
        GET: (request: null, context: { params: Promise<{ slug: string }> }) => Promise<unknown>;
      } = await import(file);
      const slugs = old.generateStaticParams().map(({ slug }) => slug);
      expect(slugs).toEqual(
        tools.map((tool) => tool.slug).filter((slug) => pathFor(slug) === `/${family}/${slug}`),
      );
      expect(old.dynamicParams).toBe(false);
      for (const slug of slugs) {
        const image = await old.GET(null, { params: Promise.resolve({ slug }) });
        expect(fingerprint(recorded(image)), slug).toBe(
          fingerprint(recorded(renderToolOG(slug))),
        );
      }
    }
  });

  it("the old site's image is the cards' size", async () => {
    const route = await load(`../../${OLD_SITE_IMAGE}`);
    expect({ size: route.size, contentType: route.contentType }).toEqual({
      size: OG_SIZE,
      contentType: "image/png",
    });
    expect(recorded(await route.default()).options).toEqual(OG_SIZE);
  });

  it("every image route's file says the fingerprint of the picture it draws", async () => {
    const says: Record<string, string | undefined> = {};
    const draws: Record<string, string> = {};
    for (const file of [OLD_SITE_IMAGE, ...tools.map((tool) => cardFile(tool.slug))]) {
      says[file] = read(file).match(/^\/\/ Picture ([0-9a-f]{8}): /)?.[1];
      draws[file] = fingerprint(recorded(await (await load(`../../${file}`)).default()));
    }
    expect(says, HOW_TO_MEND).toEqual(draws);
  });

  it("the new site's is a photograph with a caption, and its old address leads to it", async () => {
    // Next hashes a picture's own bytes into its address: nothing to keep up.
    const { width, height, format } = await sharp(join(ROOT, "app/opengraph-image.jpg")).metadata();
    expect({ width, height, format }).toEqual({ ...OG_SIZE, format: "jpeg" });
    expect(read("app/opengraph-image.alt.txt").trim().length).toBeGreaterThan(20);
    // Links shared before the house was built ask for the drawn one's address.
    expect(await nextConfig.redirects?.()).toContainEqual({
      source: "/opengraph-image",
      destination: "/opengraph-image.jpg",
      permanent: false,
    });
  });
});
