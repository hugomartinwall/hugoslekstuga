import type { Metadata, Viewport } from "next";
import Link from "next/link";
import { MEMORY_HALL } from "@/lib/archive";
import { SITE_HEAD, SITE_NAME } from "@/lib/site";
import "./(house)/house.css";

/**
 * The 404 for an address nobody has. It is a whole document: with two root
 * layouts there is no one layout for it to stand in, so Next renders this
 * file by itself. It wears the new site's stylesheet. An address under
 * /tools or /games that leads nowhere gets the archive's own 404 instead
 * (app/(archive)/not-found.tsx).
 */
export const metadata: Metadata = {
  ...SITE_HEAD,
  title: `Not found — ${SITE_NAME}`,
};

export const viewport: Viewport = { colorScheme: "dark" };

export default function GlobalNotFound() {
  return (
    <html lang="en">
      <body>
        <main>
          <h1>There is nothing here</h1>
          <ul>
            <li>
              <Link href="/">Home</Link>
            </li>
            <li>
              <Link href={MEMORY_HALL}>The memory hall</Link>
            </li>
          </ul>
        </main>
      </body>
    </html>
  );
}
