import type { Metadata, Viewport } from "next";
import Bar from "@/components/house/Bar";
import Stage from "@/components/house/Stage";
import { MEMORY_HALL } from "@/lib/archive";
import { SITE_HEAD, SITE_NAME } from "@/lib/site";
import { fonts } from "./(house)/fonts";
import "./(house)/house.css";

/**
 * The 404 for an address nobody has: the attic, where the next room is
 * being built. It is a whole document: with two root layouts there is no
 * one layout for it to stand in, so Next renders this file by itself. An
 * address under /tools or /games that leads nowhere gets the archive's own
 * 404 instead (app/(archive)/not-found.tsx).
 */
export const metadata: Metadata = {
  ...SITE_HEAD,
  title: `Not built yet — ${SITE_NAME}`,
};

export const viewport: Viewport = { themeColor: "#0b1226", colorScheme: "dark", viewportFit: "cover" };

export default function GlobalNotFound() {
  return (
    <html lang="en" className={fonts}>
      <body>
        <Stage lost />
        <Bar at="lost" />
        <main className="page">
          <section className="about" data-stop="attic">
            <div className="caption" data-caption="left">
              <h1 className="name">Not built yet</h1>
              <p>There is no room at this address. Maybe one day.</p>
              <div className="keys">
                {/* eslint-disable-next-line @next/next/no-html-link-for-pages -- another document, on purpose */}
                <a className="plank" href="/">
                  Back to the house
                </a>
                <a className="quiet" href={MEMORY_HALL}>
                  Memory hall
                </a>
              </div>
            </div>
          </section>
        </main>
      </body>
    </html>
  );
}
