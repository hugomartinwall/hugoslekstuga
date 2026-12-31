import { notFound } from "next/navigation";

/**
 * Every address under /tools that is no tool's (and /tools itself) gets
 * the archive's 404, app/(archive)/not-found.tsx. Without this it would
 * get the new site's, which knows nothing of the old tools.
 */
export const dynamic = "force-static";

/** The 404's own title. Said here too, or the browser puts the site's back. */
export { metadata } from "@/app/(archive)/not-found";

export default function Lost() {
  notFound();
}
