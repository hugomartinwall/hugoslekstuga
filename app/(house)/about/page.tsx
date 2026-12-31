import Link from "next/link";
import { pageMetadata, withSiteImage } from "@/lib/site";

export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "About",
    description: "I'm Hugo. I do this for fun.",
    path: "/about",
  }),
);

/** A placeholder, in Hugo's own words. */
export default function About() {
  return (
    <main>
      <h1>About</h1>
      <p>I&rsquo;m Hugo. I do this for fun.</p>
      <p>
        <Link href="/">Home</Link>
      </p>
    </main>
  );
}
