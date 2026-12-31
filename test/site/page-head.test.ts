import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import type { ResolvingMetadata } from "next";
import { describe, expect, it, vi } from "vitest";
import sitemap from "../../app/sitemap";
import { MEMORY_HALL, OLD_ABOUT, OLD_HOME } from "../../lib/archive";
import { pathFor } from "../../lib/clusters";
import {
  SITE_HEAD,
  SITE_NAME,
  SITE_OPEN_GRAPH,
  SITE_TAGLINE,
  SITE_TITLE,
  SITE_TWITTER,
  SITE_URL,
  TITLE_TEMPLATE,
  pageMetadata,
  toolMetadata,
  withSiteImage,
} from "../../lib/site";
import { WORKS } from "../../lib/house/rooms";
import { tools } from "../../lib/tools";

/**
 * Every page used to say it was the homepage: the root layout carried
 * the homepage's canonical address and og:url, and a page inherits what
 * its layout says. Now each page says its own (lib/site.ts). This suite
 * holds what keeps that true: what the helper builds, what each page
 * exports (the fourteen from the registry, the homepage and the pages
 * beside it, the new ones and the two old ones), that neither root layout
 * has a say in it, and that nothing under app/ writes an address by hand.
 *
 * What a browser is finally served is Next's doing and is not tested
 * here; it was measured against the running site when this was written.
 */

const ROOT = join(__dirname, "..", "..");
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");

/**
 * What a page module exports, without what it renders: `component`, the
 * client component it imports, is stood in for, so none of the page's UI
 * is loaded.
 */
async function exportsOf(page: string, component: string) {
  vi.doMock(component, () => ({ default: () => null }));
  return (await import(page)) as Record<string, unknown>;
}

/** The site's image as Next has it above the root layouts, where nothing
 *  has said the site's address yet: at the machine it runs on. */
const UP_THERE = {
  url: "http://localhost:3000/opengraph-image?1a2b3c4d",
  width: 1200,
  height: 630,
  alt: "The site's picture",
};
/** And as every layout and page should pass it on. */
const HANDED_ON = {
  ...UP_THERE,
  url: "https://hugoslekstuga.com/opengraph-image?1a2b3c4d",
};

/** What a `generateMetadata` says when `openGraph` is what it inherits. */
function says(generate: unknown, openGraph: unknown = { images: [UP_THERE] }) {
  const parent = Promise.resolve({ openGraph });
  return (
    generate as (props: unknown, parent: ResolvingMetadata) => Promise<unknown>
  )({}, parent as unknown as ResolvingMetadata);
}

describe("what a page says about itself", () => {
  it("a page's address, title and description are its own, in all three places", () => {
    expect(
      pageMetadata({ title: "About", description: "Words.", path: "/about" }),
    ).toEqual({
      title: { absolute: "About — Hugos Lekstuga" },
      description: "Words.",
      alternates: { canonical: "https://hugoslekstuga.com/about" },
      openGraph: {
        title: "About — Hugos Lekstuga",
        description: "Words.",
        url: "https://hugoslekstuga.com/about",
        siteName: "Hugos Lekstuga",
        locale: "en_US",
        type: "website",
      },
      twitter: {
        card: "summary_large_image",
        title: "About — Hugos Lekstuga",
        description: "Words.",
      },
      // Under the icon on a home screen there is room for one word, and it
      // opens in the browser: it is no app of its own.
      appleWebApp: { title: "About", capable: false },
    });
  });

  it("a tool's comes from its registry entry, at the address the sitemap lists", () => {
    const listed = sitemap().map((entry) => entry.url);
    for (const tool of tools) {
      const head = toolMetadata(tool.slug);
      expect(head).toEqual(
        pageMetadata({
          title: tool.title,
          description: tool.description,
          path: pathFor(tool.slug),
        }),
      );
      expect(listed).toContain(head.alternates?.canonical);
    }
    expect(() => toolMetadata("no-such-slug")).toThrow();
  });

  it("each tool's page exports exactly that, and has its image route beside it", async () => {
    for (const tool of tools) {
      const dir = `app/(archive)${pathFor(tool.slug)}`;
      // Both files: a page without its own image file has no share
      // picture at all (its share block replaces the layout's).
      for (const file of ["page.tsx", "opengraph-image.tsx"]) {
        expect(existsSync(join(ROOT, dir, file)), `${dir}/${file} exists`).toBe(true);
      }
      // The helper's block for its own slug, whole: a page copied from
      // its neighbour, or one that swaps a part of the block out, says
      // something else.
      const page = await exportsOf(`../../${dir}/page`, `../../${dir}/Client`);
      expect(page.metadata, `${dir}/page.tsx`).toEqual(toolMetadata(tool.slug));
      expect(page.generateMetadata, `${dir}/page.tsx`).toBeUndefined();
    }
  });

  it("the site's image is handed on, at the site's own address", async () => {
    const own = pageMetadata({ title: "About", description: "Words.", path: "/about" });
    const generate = withSiteImage(own);
    // Whatever the page says is left alone; the image is added to it.
    expect(await says(generate)).toEqual({
      ...own,
      openGraph: { ...own.openGraph, images: [HANDED_ON] },
    });
    // From a layout, which has put the address right already, it is
    // handed on as it is.
    expect(await says(generate, { images: [HANDED_ON] })).toEqual(await says(generate));
    // And with none to hand on there is none, and no error.
    expect(await says(generate, null)).toEqual({
      ...own,
      openGraph: { ...own.openGraph, images: [] },
    });
  });

  it("the homepage says the site's address, with the site's share text and image", async () => {
    const page = await exportsOf("../../app/(house)/page", "../../components/house/Bar");
    // Its share block replaces the layout's, so it is the layout's again
    // with the address added.
    const url = "https://hugoslekstuga.com";
    expect(await says(page.generateMetadata)).toEqual({
      alternates: { canonical: url },
      openGraph: { ...SITE_OPEN_GRAPH, url, images: [HANDED_ON] },
    });
    expect(page.metadata).toBeUndefined();
  });

  it("the two old pages say that they are the old ones, in the words they had", async () => {
    const old = [
      {
        page: await exportsOf(
          "../../app/(archive)/memory-hall/old-playhouse/page",
          "../../components/HomeShell",
        ),
        own: pageMetadata({
          title: "The old playhouse",
          description:
            "Hugo spends the off-hours on experiments that occasionally turn into something worth sharing.",
          path: "/memory-hall/old-playhouse",
        }),
      },
      {
        page: await exportsOf(
          "../../app/(archive)/memory-hall/old-about/page",
          "../../app/(archive)/memory-hall/old-about/Client",
        ),
        // Brand voice (AGENTS.md): not reworded in passing.
        own: pageMetadata({
          title: "The old About page",
          description: "lekstuga (n., Swedish). Potentially useful.",
          path: "/memory-hall/old-about",
        }),
      },
    ];
    for (const { page, own } of old) {
      expect(await says(page.generateMetadata)).toEqual({
        ...own,
        openGraph: { ...own.openGraph, images: [HANDED_ON] },
      });
      expect(page.metadata).toBeUndefined();
    }
    // And the picture above them is the old site's own.
    expect(existsSync(join(ROOT, "app/(archive)/memory-hall/opengraph-image.tsx"))).toBe(true);
  });

  it("so do the new site's own pages, whatever their words are", async () => {
    for (const path of ["/about", MEMORY_HALL]) {
      const dir = `../../app/(house)${path}`;
      const page = await exportsOf(`${dir}/page`, `${dir}/Client`);
      const head = (await says(page.generateMetadata)) as {
        title: { absolute: string };
        description: string;
      };
      // What the helper builds from the page's own words: the same title
      // and description in all three places, at the page's address.
      const [title, site] = head.title.absolute.split(" — ");
      expect(site, path).toBe(SITE_NAME);
      const own = pageMetadata({ title, description: head.description, path });
      expect(head, path).toEqual({
        ...own,
        openGraph: { ...own.openGraph, images: [HANDED_ON] },
      });
      expect(page.metadata, path).toBeUndefined();
    }
  });

  it("the sitemap lists every page once, at the address the page says", () => {
    const listed = sitemap().map((entry) => entry.url);
    expect(listed.toSorted()).toEqual(
      [
        "/",
        "/about",
        MEMORY_HALL,
        OLD_HOME,
        OLD_ABOUT,
        // What is in the house, once its page is there.
        ...WORKS.filter((w) => w.ready).map((w) => w.href),
        ...tools.map((t) => pathFor(t.slug)),
      ]
        .map((path) => `https://hugoslekstuga.com${path}`)
        .toSorted(),
    );
  });

  it("a root layout says what is true of every page, and no address", () => {
    // Read as text: the archive's pulls in the fonts and the whole chrome.
    // It says SITE_HEAD, the image with it, and that is all it says.
    for (const file of ["app/(archive)/layout.tsx", "app/(house)/layout.tsx"]) {
      const layout = read(file);
      expect(layout, file).toContain(
        "\nexport const generateMetadata = withSiteImage(SITE_HEAD);\n",
      );
      expect(layout.match(/\bgenerateMetadata\b|\bmetadata\b/g), file).toHaveLength(1);
    }
    // What a page that says nothing falls back on, and the homepage's
    // own title and description.
    expect(SITE_HEAD).toMatchObject({
      title: { default: SITE_TITLE, template: TITLE_TEMPLATE },
      description: SITE_TAGLINE,
      metadataBase: new URL(SITE_URL),
      openGraph: SITE_OPEN_GRAPH,
      twitter: SITE_TWITTER,
    });
    // No page's address in it: only what names the site as a whole.
    expect(Object.keys(SITE_HEAD).sort()).toEqual([
      "appleWebApp",
      "authors",
      "creator",
      "description",
      "keywords",
      "metadataBase",
      "openGraph",
      "publisher",
      "title",
      "twitter",
    ]);
    // The two blocks every page falls back on: the site's words, no address.
    expect(SITE_OPEN_GRAPH).toEqual({
      siteName: SITE_NAME,
      locale: "en_US",
      type: "website",
      title: SITE_TITLE,
      description: SITE_TAGLINE,
    });
    expect(SITE_TWITTER).toEqual({
      card: "summary_large_image",
      title: SITE_NAME,
      description: SITE_TAGLINE,
    });
    // A page that only sets a title (the 404, the lab) gets the same full
    // title the helper builds.
    expect(TITLE_TEMPLATE).toBe("%s — Hugos Lekstuga");
  });

  it("nothing under app/ writes an address or a share block by hand", () => {
    const files = readdirSync(join(ROOT, "app"), { recursive: true, encoding: "utf8" })
      .filter((file) => /\.tsx?$/.test(file))
      .map((file) => `app/${file}`)
      .sort();
    // The walk sees the pages, the layouts and the files beside them.
    expect(files).toContain("app/(archive)/layout.tsx");
    expect(files).toContain("app/(house)/layout.tsx");
    expect(files).toContain("app/sitemap.ts");
    const naming = (word: RegExp) => files.filter((file) => word.test(read(file)));
    // A canonical link comes from a helper in lib/site.ts, and the 404
    // and the lab have none.
    expect(naming(/\balternates\b|\bcanonical\s*:/)).toEqual([]);
    // So does a share block.
    expect(naming(/\bopenGraph\b/)).toEqual([]);
    expect(naming(/\btwitter\s*:/)).toEqual([]);
  });
});
