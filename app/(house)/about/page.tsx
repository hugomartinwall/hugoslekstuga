import Bar from "@/components/house/Bar";
import { pageMetadata, withSiteImage } from "@/lib/site";

export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "About",
    description: "I'm Hugo. I make games and other small things, for fun.",
    path: "/about",
  }),
);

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
