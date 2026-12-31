import HomeShell from "@/components/HomeShell";
import { OLD_HOME } from "@/lib/archive";
import { pageMetadata, withSiteImage } from "@/lib/site";

/**
 * What was the homepage before the site started over, with the description
 * it had. The title says that it is the old one: "/" has the site's name now.
 * The picture is the one beside the folder, the old site's.
 */
export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "The old playhouse",
    description:
      "Hugo spends the off-hours on experiments that occasionally turn into something worth sharing.",
    path: OLD_HOME,
  }),
);

export default function Home() {
  return <HomeShell />;
}
