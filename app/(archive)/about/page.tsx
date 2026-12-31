import { pageMetadata, withSiteImage } from "@/lib/site";
import Client from "./Client";

/**
 * /about has no share image of its own: it shows the site's. (A tool or
 * a game has its own file and exports a plain `metadata`.)
 */
export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "About",
    description: "lekstuga (n., Swedish). Potentially useful.",
    path: "/about",
  }),
);

export default function AboutPage() {
  return <Client />;
}
