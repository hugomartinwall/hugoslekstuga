import type { NextConfig } from "next";
import { OLD_HOME } from "./lib/archive";

// Tools retired in the 2026 curation cull. Bookmarks land on the old
// homepage with ?retired=<slug> so Hugo can acknowledge the loss.
const RETIRED_TOOLS = [
  "case",
  "cleantext",
  "convert",
  "diff",
  "pdf",
  "qr",
  "read",
  "typing",
  "stretch",
];

// The multiplayer games, shut down 2026-08 along with their WebSocket
// server. Same landing treatment, different URL prefix.
const RETIRED_GAMES = ["munch", "noodle"];

const nextConfig: NextConfig = {
  experimental: {
    // The site has two root layouts, so an address nobody has belongs to
    // neither: app/global-not-found.tsx answers it.
    globalNotFound: true,
  },
  async headers() {
    return [
      {
        // The house's models and light. Their addresses carry a stamp of
        // what is in them (scripts/house/index.mjs), so a visitor who comes
        // back has them already.
        source: "/house/:path*",
        has: [{ type: "query", key: "v" }],
        headers: [{ key: "Cache-Control", value: "public, max-age=31536000, immutable" }],
      },
    ];
  },
  async redirects() {
    return [
      // The surfing game was called Dyning on its first day. The address has
      // been shared, so it leads to the game for as long as there is one.
      {
        source: "/games/dyning",
        destination: "/games/surferdude",
        permanent: true,
      },
      {
        source: "/games/dyning/opengraph-image.jpg",
        destination: "/games/surferdude/opengraph-image-3dveel.jpg",
        permanent: false,
      },
      // Picker was folded into Roll (which now has a "remove winners as
      // they spin" mode). Anyone with a /tools/picker bookmark lands on
      // the wheel instead.
      {
        source: "/tools/picker",
        destination: "/tools/roll",
        permanent: true,
      },
      ...RETIRED_TOOLS.map((slug) => ({
        source: `/tools/${slug}`,
        destination: `${OLD_HOME}?retired=${slug}`,
        permanent: true,
      })),
      ...RETIRED_GAMES.map((slug) => ({
        source: `/games/${slug}`,
        destination: `${OLD_HOME}?retired=${slug}`,
        permanent: true,
      })),
      // These used to go to /?retired=<slug>, when the old homepage was at
      // "/", and they were permanent then too: a browser that followed one
      // remembers it, and asks for that address without asking for the
      // toy's again. So it is sent on as well.
      {
        source: "/",
        has: [
          {
            type: "query",
            key: "retired",
            value: `(?<slug>${[...RETIRED_TOOLS, ...RETIRED_GAMES].join("|")})`,
          },
        ],
        destination: `${OLD_HOME}?retired=:slug`,
        permanent: true,
      },
      // The site's share image used to be drawn, at this address. Links that
      // were shared then still ask for it.
      {
        source: "/opengraph-image",
        destination: "/opengraph-image.jpg",
        permanent: false,
      },
      // So was its home screen icon.
      {
        source: "/apple-icon",
        destination: "/apple-icon.png",
        permanent: false,
      },
    ];
  },
};

export default nextConfig;
