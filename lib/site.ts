import type { Metadata, ResolvingMetadata } from "next";
import { pathFor } from "./clusters";
import { findTool } from "./tools";

/**
 * What a page says about itself in its <head>: its address, and the name
 * and description a link preview shows.
 *
 * Next merges a page's metadata into its layout's one level deep: a page
 * that sets `openGraph`, `twitter` or `alternates` replaces the layout's
 * whole object. So a page cannot set its own og:url and inherit the
 * rest; it has to say all of it, and `pageMetadata` is where that is
 * written once. The root layout says only what is true of every page
 * (SITE_HEAD). It used to carry the homepage's canonical address and
 * og:url as well, and every tool page inherited them and called itself
 * the homepage.
 *
 * Share images are not set here. They come from each route's
 * opengraph-image file: Next adds that image to whatever `openGraph` the
 * page in the same folder sets. Whatever has no image file of its own
 * shows the site's (app/opengraph-image.tsx), and has to hand it on: see
 * `withSiteImage`.
 */

/** The site's address, spelled as app/sitemap.ts and app/robots.ts spell it. */
export const SITE_URL = "https://hugoslekstuga.com";

/** The searchable name. The wordmark is the unspaced "hugoslekstuga";
 *  both appear in titles and descriptions so a search matches either. */
export const SITE_NAME = "Hugos Lekstuga";
/** The homepage's title, and the title of a page that sets none. */
export const SITE_TITLE = "Hugos Lekstuga (Hugos Playhouse)";

/** The site in one sentence: its meta description, and the description
 *  in a share preview of any page that has none of its own. The
 *  homepage's hidden intro (components/HomeShell.tsx) opens with it too,
 *  so the voice is the same by search, by preview and on the page. */
export const SITE_TAGLINE =
  "Hugo spends the off-hours on experiments that occasionally turn into something worth sharing.";

/** A page's full title: its own name, then the site's. */
function fullTitle(name: string): string {
  return `${name} — ${SITE_NAME}`;
}

/** The same as the template the root layout gives Next, for the pages
 *  that only set a `title` (the 404, the lab). */
export const TITLE_TEMPLATE = fullTitle("%s");

/** The share fields that are the same on every page. */
const OPEN_GRAPH = {
  siteName: SITE_NAME,
  locale: "en_US",
  type: "website",
} as const;
const TWITTER = { card: "summary_large_image" } as const;

/**
 * The site's own share text. The root layout carries it (SITE_HEAD), so a
 * page that says nothing about itself still previews as the site, and the
 * homepage adds its address (`homeMetadata`).
 */
export const SITE_OPEN_GRAPH = {
  ...OPEN_GRAPH,
  title: SITE_TITLE,
  description: SITE_TAGLINE,
} as const;
export const SITE_TWITTER = {
  ...TWITTER,
  title: SITE_NAME,
  description: SITE_TAGLINE,
} as const;

/**
 * What is true of every page: the root layout says this and nothing else
 * (`export const generateMetadata = withSiteImage(SITE_HEAD)`). No
 * address here: a page inherits whatever its layout says.
 */
export const SITE_HEAD: Metadata = {
  // Brand visual is the unspaced wordmark "hugoslekstuga"; the
  // searchable name is the spaced form "Hugos Lekstuga". Both
  // appear in titles/descriptions so Google matches either query.
  title: {
    default: SITE_TITLE,
    template: TITLE_TEMPLATE,
  },
  description: SITE_TAGLINE,
  metadataBase: new URL(SITE_URL),
  keywords: [
    "Hugos Lekstuga",
    "hugoslekstuga",
    "hugo lekstuga",
    "hugo's playground",
    "browser tools",
    "free online tools",
    "no upload tools",
    "privacy-friendly tools",
    "playhouse",
  ],
  authors: [{ name: "Hugo", url: "https://oogywawa.se" }],
  creator: "Hugo",
  publisher: "Hugo",
  openGraph: SITE_OPEN_GRAPH,
  twitter: SITE_TWITTER,
};

/**
 * `generateMetadata` for whatever has no share image of its own: its
 * head, with the site's image handed on.
 *
 * A layout's or a page's `openGraph` replaces the whole block it
 * inherits, the image with it, and Next only puts one back for a folder
 * that has its own opengraph-image file. The site's (app/opengraph-image)
 * is in the folder above the root layouts, so the layouts hand it on too.
 *
 * The address is made the site's own again on the way: up there no layout
 * has said yet what it is, so Next fills in the machine it runs on. (A
 * build on anything but Vercel warns about that, "metadataBase property
 * in metadata export is not set": harmless, this is the answer to it.)
 */
export function withSiteImage(head: Metadata) {
  return async function generateMetadata(
    _props: unknown,
    parent: ResolvingMetadata,
  ): Promise<Metadata> {
    const inherited = (await parent).openGraph?.images ?? [];
    const images = inherited.map((image) =>
      typeof image === "string" || image instanceof URL
        ? atSiteUrl(image)
        : { ...image, url: atSiteUrl(image.url) },
    );
    return { ...head, openGraph: { ...head.openGraph, images } };
  };
}

function atSiteUrl(address: string | URL): string {
  const { pathname, search } = new URL(address, SITE_URL);
  return `${SITE_URL}${pathname}${search}`;
}

type PageHead = {
  /** The page's own name ("About"); the site's name is added to it. */
  title: string;
  description: string;
  /** Where it lives, from the root: "/about". */
  path: string;
};

/**
 * One page's metadata: the canonical address and og:url are its own, and
 * the title and description are the same text in the <title>, the Open
 * Graph tags and the Twitter tags.
 */
export function pageMetadata({ title, description, path }: PageHead): Metadata {
  const url = `${SITE_URL}${path}`;
  const full = fullTitle(title);
  return {
    title: { absolute: full },
    description,
    alternates: { canonical: url },
    openGraph: { ...OPEN_GRAPH, title: full, description, url },
    twitter: { ...TWITTER, title: full, description },
  };
}

/**
 * The metadata of a tool's or a game's page, from its registry entry:
 * `export const metadata = toolMetadata("<slug>")` is the whole of it.
 */
export function toolMetadata(slug: string): Metadata {
  const tool = findTool(slug);
  if (!tool) throw new Error(`toolMetadata: no "${slug}" in lib/tools.ts`);
  return pageMetadata({
    title: tool.title,
    description: tool.description,
    path: pathFor(slug),
  });
}

/**
 * A homepage's metadata: the site's own title and share text, at the
 * address it lives at. It sets no title and no description, so it has the
 * layout's. Its share block replaces the layout's, so that is the site's
 * again with the address added.
 */
export function homeMetadata(path: string): Metadata {
  const url = path === "/" ? SITE_URL : `${SITE_URL}${path}`;
  return {
    alternates: { canonical: url },
    openGraph: { ...SITE_OPEN_GRAPH, url },
  };
}

/**
 * Structured data — JSON-LD for the WebSite and the Person who runs
 * it. Lets Google attach the entity "Hugos Lekstuga" to its rich-card
 * understanding of the site and disambiguates the brand against the
 * unspaced wordmark. Both root layouts write it into the page.
 */
export const SITE_JSON_LD = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "WebSite",
      "@id": "https://hugoslekstuga.com/#website",
      name: "Hugos Lekstuga",
      alternateName: ["hugoslekstuga", "Hugo's Lekstuga", "Hugo's Playground"],
      url: "https://hugoslekstuga.com",
      description:
        "A small playhouse of useful, playful browser tools. No accounts, no uploads, no analytics.",
      inLanguage: "en",
      publisher: { "@id": "https://hugoslekstuga.com/#person" },
    },
    {
      "@type": "Person",
      "@id": "https://hugoslekstuga.com/#person",
      name: "Hugo",
      url: "https://oogywawa.se",
      sameAs: ["https://oogywawa.se", "https://hugoslekstuga.com"],
    },
  ],
};
