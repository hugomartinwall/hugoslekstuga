import type { Metadata } from "next";
import Link from "next/link";
import Bar from "@/components/house/Bar";
import Lift from "@/components/house/Lift";
import { WORKS } from "@/lib/house/rooms";
import { SITE_OPEN_GRAPH, SITE_URL } from "@/lib/site";
import { tools } from "@/lib/tools";

export const metadata: Metadata = {
  alternates: { canonical: SITE_URL },
  openGraph: { ...SITE_OPEN_GRAPH, url: SITE_URL },
};

/**
 * The front page: one house, seen from the snow, then storey by storey on
 * the way down, and last the attic where the next room is being built. Each
 * section is a place the camera stops at (components/house/Stage.tsx).
 */
export default function Home() {
  const newest = WORKS[0];
  return (
    <>
      <Bar at="home" />
      <main className="page">
        <section className="scene scene-first" data-stop="house" id="house">
          <div className="hold">
            <div className="caption" data-caption="none" data-room="0.2">
              <h1 className="sr">Hugos Lekstuga. Potentially fun.</h1>
              <p>A house that keeps growing. Every new thing gets a room of its own.</p>
              <div className="keys">
                {newest.ready ? (
                  <Link className="plank" href={newest.href} data-wake={`room:${newest.room}`} data-enter={`room:${newest.room}`}>
                    {newest.action}
                  </Link>
                ) : (
                  <a className="plank" href={`#${newest.room}`} data-wake={`room:${newest.room}`} data-go={newest.room}>
                    Look inside
                  </a>
                )}
              </div>
            </div>
          </div>
        </section>

        {WORKS.map((w) => (
          <section className="scene" data-stop={w.room} id={w.room} key={w.slug}>
            <div className="hold">
              <div className="caption" data-caption="left">
                <h2 className="name">{w.title}</h2>
                <p>{w.line}</p>
                {w.ready ? (
                  <div className="keys">
                    <Link className="plank" href={w.href} data-wake={`room:${w.room}`} data-enter={`room:${w.room}`}>
                      {w.action}
                    </Link>
                  </div>
                ) : (
                  <p className="small">The {w.kind} is on its way.</p>
                )}
              </div>
            </div>
          </section>
        ))}

        <section className="scene" data-stop="workshop" id="workshop">
          <div className="hold">
            <div className="caption" data-caption="left">
              <h2 className="name">For fun</h2>
              <p>I&rsquo;m Hugo. I make all of this for fun.</p>
              <div className="keys">
                <Link className="quiet" href="/about" data-next>
                  About
                </Link>
              </div>
            </div>
          </div>
        </section>

        <section className="scene" data-stop="cellar" id="cellar">
          <div className="hold">
            <div className="caption" data-caption="left">
              <h2 className="name">Memory hall</h2>
              <p>The {tools.length} games and tools from before the house. They all still work.</p>
              <div className="keys">
                <Link className="plank" href="/memory-hall" data-wake="room:cellar" data-next>
                  Go down
                </Link>
              </div>
            </div>
          </div>
        </section>

        <section className="scene" data-stop="attic" id="attic">
          <div className="hold">
            <div className="caption" data-caption="left">
              <h2 className="name">Next room</h2>
              <p>The timber has arrived. The rest is on its way.</p>
              <p className="small" style={{ marginTop: "1.4rem" }}>
                No tracking, no accounts. Hugo, {new Date().getFullYear()}.
              </p>
            </div>
          </div>
        </section>
      </main>
      <Lift />
    </>
  );
}
