import { Chivo_Mono, Jersey_15, Silkscreen } from "next/font/google";
import BrandCorner from "@/components/BrandCorner";
import ConditionalFooter from "@/components/ConditionalFooter";
import { SearchPalette, SearchProvider } from "@/components/Search";
import TravelingDot from "@/components/TravelingDot";
import { SITE_HEAD, SITE_JSON_LD, withSiteImage } from "@/lib/site";
import "./globals.css";

/* Nattöppet type: Jersey 15 does the shouting (big display only),
   Silkscreen handles the small print (micro-labels, badges), and
   Chivo Mono carries the body copy — quiet, technical, comfortable
   in the dark. The three never share a line. */
const sans = Chivo_Mono({
  variable: "--font-sans",
  subsets: ["latin"],
});

const display = Jersey_15({
  variable: "--font-display",
  subsets: ["latin"],
  weight: "400",
});

const pixel = Silkscreen({
  variable: "--font-pixel",
  subsets: ["latin"],
  weight: ["400", "700"],
});

/**
 * What is true of every page, and nothing else: the words live in
 * lib/site.ts. A page inherits whatever its layout says, so no address is
 * said here: with the homepage's canonical link and og:url in this block
 * every tool, the 404 and the lab said they were the homepage. A page
 * that describes itself builds its own with `pageMetadata` /
 * `toolMetadata`.
 */
export const generateMetadata = withSiteImage(SITE_HEAD);

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${sans.variable} ${display.variable} ${pixel.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-cream text-ink">
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(SITE_JSON_LD) }}
        />
        <SearchProvider>
          <BrandCorner />
          <div className="flex-1">{children}</div>
          <ConditionalFooter />
          <SearchPalette />
          <TravelingDot />
        </SearchProvider>
      </body>
    </html>
  );
}
