import type { Metadata, ResolvingMetadata } from "next";
import Bar from "@/components/house/Bar";
import { pageMetadata } from "@/lib/site";

const head = pageMetadata({
  title: "About",
  description: "I'm Hugo. I make games and other small things, for fun.",
  path: "/about",
});

/** This page shows the site's share image; see lib/site.ts for why it has
 *  to hand it on. */
export async function generateMetadata(_props: unknown, parent: ResolvingMetadata): Promise<Metadata> {
  const images = (await parent).openGraph?.images;
  return { ...head, openGraph: { ...head.openGraph, images } };
}

/** Short on purpose: who, and why. The room behind it says the rest. */
export default function About() {
  return (
    <>
      <Bar at="about" />
      <main className="page">
        <section className="about" data-stop="about">
          <div className="caption" data-caption="left">
            <h1 className="name">For fun</h1>
            <p>I&rsquo;m Hugo. I make games and other small things, and I do it for fun.</p>
            <p>This house is where they live. When something new is finished it gets a room, and the house grows.</p>
          </div>
        </section>
      </main>
    </>
  );
}
