import type { Metadata, Viewport } from "next";
import { Familjen_Grotesk, Gasoek_One } from "next/font/google";
import Stage from "@/components/house/Stage";
import { SITE_OPEN_GRAPH, SITE_TAGLINE, SITE_TITLE, SITE_TWITTER, SITE_URL, TITLE_TEMPLATE } from "@/lib/site";
import "./house.css";

/*
 * The new site. It shares nothing with the archive's layout: other type,
 * other stylesheet, no corner mascot. Two voices: Gasoek One, letters like
 * sawn blocks, for names and nothing else (the same letters hang in the
 * sky over the house), and Familjen Grotesk, a Swedish grotesque, for
 * everything that is said.
 */
const block = Gasoek_One({ variable: "--font-block", subsets: ["latin", "latin-ext"], weight: "400" });
const text = Familjen_Grotesk({ variable: "--font-text", subsets: ["latin", "latin-ext"] });

export const metadata: Metadata = {
  title: { default: SITE_TITLE, template: TITLE_TEMPLATE },
  description: SITE_TAGLINE,
  metadataBase: new URL(SITE_URL),
  authors: [{ name: "Hugo", url: "https://oogywawa.se" }],
  creator: "Hugo",
  openGraph: SITE_OPEN_GRAPH,
  twitter: SITE_TWITTER,
};

export const viewport: Viewport = {
  themeColor: "#0b1226",
  colorScheme: "dark",
  viewportFit: "cover",
};

export default function HouseLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${block.variable} ${text.variable}`}>
      <body>
        <Stage />
        {children}
      </body>
    </html>
  );
}
