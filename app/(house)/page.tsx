import Link from "next/link";
import { MEMORY_HALL } from "@/lib/archive";
import { SITE_NAME, homeMetadata, withSiteImage } from "@/lib/site";

export const generateMetadata = withSiteImage(homeMetadata("/"));

/** A placeholder: the front page is being built. */
export default function Home() {
  return (
    <main>
      <h1>{SITE_NAME}</h1>
      <ul>
        <li>
          <Link href={MEMORY_HALL}>The memory hall</Link>
        </li>
        <li>
          <Link href="/about">About</Link>
        </li>
      </ul>
    </main>
  );
}
