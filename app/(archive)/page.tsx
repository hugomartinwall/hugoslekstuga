import HomeShell from "@/components/HomeShell";
import { homeMetadata, withSiteImage } from "@/lib/site";

export const generateMetadata = withSiteImage(homeMetadata("/"));

export default function Home() {
  return <HomeShell />;
}
