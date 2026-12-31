import HomeShell from "@/components/HomeShell";
import { OLD_HOME } from "@/lib/archive";
import { homeMetadata, withSiteImage } from "@/lib/site";

/** What was the homepage before the site started over, title and all. */
export const generateMetadata = withSiteImage(homeMetadata(OLD_HOME));

export default function Home() {
  return <HomeShell />;
}
