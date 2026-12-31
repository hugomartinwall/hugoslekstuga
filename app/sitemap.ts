import type { MetadataRoute } from "next";
import { MEMORY_HALL, OLD_ABOUT, OLD_HOME } from "@/lib/archive";
import { WORKS } from "@/lib/house/rooms";
import { tools } from "@/lib/tools";
import { pathFor } from "@/lib/clusters";

const BASE = "https://hugoslekstuga.com";

export default function sitemap(): MetadataRoute.Sitemap {
  const now = new Date();
  const roots: MetadataRoute.Sitemap = [
    {
      url: `${BASE}/`,
      lastModified: now,
      changeFrequency: "weekly",
      priority: 1.0,
    },
    {
      url: `${BASE}/about`,
      lastModified: now,
      changeFrequency: "monthly",
      priority: 0.6,
    },
    {
      url: `${BASE}${MEMORY_HALL}`,
      lastModified: now,
      changeFrequency: "monthly",
      priority: 0.6,
    },
    // The two old pages that moved into it.
    ...[OLD_HOME, OLD_ABOUT].map((path) => ({
      url: `${BASE}${path}`,
      lastModified: now,
      changeFrequency: "monthly" as const,
      priority: 0.4,
    })),
  ];
  // What is in the house, once its page is there.
  const works = WORKS.filter((w) => w.ready).map((w) => ({
    url: `${BASE}${w.href}`,
    lastModified: now,
    changeFrequency: "weekly" as const,
    priority: 0.9,
  }));
  const toolRoutes = tools.map((t) => ({
    url: `${BASE}${pathFor(t.slug)}`,
    lastModified: now,
    changeFrequency: "monthly" as const,
    priority: 0.5,
  }));
  return [...roots, ...works, ...toolRoutes];
}
