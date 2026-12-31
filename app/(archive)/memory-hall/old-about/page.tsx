import { OLD_ABOUT } from "@/lib/archive";
import { pageMetadata, withSiteImage } from "@/lib/site";
import Client from "./Client";

/**
 * What was /about before the site started over. It has no share image of
 * its own: it shows the site's. (A tool or a game has its own file and
 * exports a plain `metadata`.)
 */
export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "About",
    description: "lekstuga (n., Swedish). Potentially useful.",
    path: OLD_ABOUT,
  }),
);

export default function AboutPage() {
  return <Client />;
}
