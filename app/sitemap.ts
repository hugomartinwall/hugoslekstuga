import type { MetadataRoute } from "next";
import { MEMORY_HALL, OLD_ABOUT, OLD_HOME } from "@/lib/archive";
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
  const toolRoutes = tools.map((t) => ({
    url: `${BASE}${pathFor(t.slug)}`,
    lastModified: now,
    changeFrequency: "monthly" as const,
    priority: 0.8,
  }));
  return [...roots, ...toolRoutes];
}
