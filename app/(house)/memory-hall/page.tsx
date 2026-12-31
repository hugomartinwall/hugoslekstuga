import type { Metadata, ResolvingMetadata } from "next";
import Link from "next/link";
import Bar from "@/components/house/Bar";
import { OLD_ABOUT, OLD_HOME } from "@/lib/archive";
import { isGameSlug, pathFor } from "@/lib/clusters";
import { pageMetadata } from "@/lib/site";
import { tools } from "@/lib/tools";

const head = pageMetadata({
  title: "Memory hall",
  description: "Every game and tool from before the house was built. They all still work.",
  path: "/memory-hall",
});

export async function generateMetadata(_props: unknown, parent: ResolvingMetadata): Promise<Metadata> {
  const images = (await parent).openGraph?.images;
  return { ...head, openGraph: { ...head.openGraph, images } };
}

const games = tools.filter((t) => isGameSlug(t.slug));
const small = tools.filter((t) => !isGameSlug(t.slug));

function Shelf({ list }: { list: typeof tools }) {
  return (
    <ul className="shelf">
      {list.map((t) => (
        <li key={t.slug}>
          <Link href={pathFor(t.slug)} prefetch={false} data-wake={`exhibit:${t.slug}`} data-enter={`exhibit:${t.slug}`}>
            <b>{t.title}</b>
            <small>{t.tagline}</small>
          </Link>
        </li>
      ))}
    </ul>
  );
}

/** The cellar: the whole site as it was, still switched on. */
export default function MemoryHall() {
  return (
    <>
      <Bar at="hall" />
      <main className="page">
        <section className="hall" data-stop="hall">
          <div className="caption" data-caption="left">
            <h1 className="name">Memory hall</h1>
            <p>Everything from before the house was built. It all still works.</p>
            <h2>Games</h2>
            <Shelf list={games} />
            <h2>Tools</h2>
            <Shelf list={small} />
            <h2>The old site</h2>
            <ul className="shelf">
              <li>
                <Link href={OLD_HOME} prefetch={false}>
                  <b>The old playhouse</b>
                  <small>The front page, as it was.</small>
                </Link>
              </li>
              <li>
                <Link href={OLD_ABOUT} prefetch={false}>
                  <b>The old About page</b>
                  <small>With everything that was not there.</small>
                </Link>
              </li>
            </ul>
          </div>
        </section>
      </main>
    </>
  );
}
