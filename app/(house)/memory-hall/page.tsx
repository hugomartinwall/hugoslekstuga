import Link from "next/link";
import { MEMORY_HALL, OLD_ABOUT, OLD_HOME } from "@/lib/archive";
import { pathFor } from "@/lib/clusters";
import { pageMetadata, withSiteImage } from "@/lib/site";
import { tools } from "@/lib/tools";

export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "The memory hall",
    description: "Everything built here before, kept as it was.",
    path: MEMORY_HALL,
  }),
);

const ARCHIVE = [
  { href: OLD_HOME, name: "The old playhouse" },
  { href: OLD_ABOUT, name: "The old About page" },
  ...tools.map((tool) => ({ href: pathFor(tool.slug), name: tool.title })),
];

/**
 * A placeholder. The links are plain <a>s on purpose: the archive has a
 * root layout of its own, so each is a full page load, and a <Link> would
 * fetch sixteen pages in the background that it then could not use.
 */
export default function MemoryHall() {
  return (
    <main>
      <h1>The memory hall</h1>
      <ul>
        {ARCHIVE.map(({ href, name }) => (
          <li key={href}>
            <a href={href}>{name}</a>
          </li>
        ))}
      </ul>
      <p>
        <Link href="/">Home</Link>
      </p>
    </main>
  );
}
