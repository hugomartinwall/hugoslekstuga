import Bar from "@/components/house/Bar";
import { MEMORY_HALL, OLD_ABOUT, OLD_HOME } from "@/lib/archive";
import { isGameSlug, pathFor } from "@/lib/clusters";
import { pageMetadata, withSiteImage } from "@/lib/site";
import { tools } from "@/lib/tools";

export const generateMetadata = withSiteImage(
  pageMetadata({
    title: "Memory hall",
    description: "Every game and tool from before the house was built. They all still work.",
    path: MEMORY_HALL,
  }),
);

const games = tools.filter((t) => isGameSlug(t.slug));
const small = tools.filter((t) => !isGameSlug(t.slug));

// The old things are another site with a layout of its own, so the way there is a
// whole new page whatever one does. Plain links, then: Next's would ask for the page
// twice, and after a load that was called off it does not ask for that page again.
function Shelf({ list }: { list: typeof tools }) {
  return (
    <ul className="shelf">
      {list.map((t) => (
        <li key={t.slug}>
          <a href={pathFor(t.slug)} data-wake={`exhibit:${t.slug}`} data-enter={`exhibit:${t.slug}`}>
            <b>{t.title}</b>
            <small>{t.tagline}</small>
          </a>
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
          <div className="caption" data-caption="left" data-follow>
            <div className="over" data-through aria-hidden="true" />
            <h1 className="name">Memory hall</h1>
            <p>Everything from before the house was built. It all still works.</p>
            <h2>Games</h2>
            <Shelf list={games} />
            <h2>Tools</h2>
            <Shelf list={small} />
            <h2>The old site</h2>
            <ul className="shelf">
              <li>
                <a href={OLD_HOME}>
                  <b>The old playhouse</b>
                  <small>The front page, as it was.</small>
                </a>
              </li>
              <li>
                <a href={OLD_ABOUT}>
                  <b>The old About page</b>
                  <small>With everything that was not there.</small>
                </a>
              </li>
            </ul>
          </div>
        </section>
      </main>
    </>
  );
}
