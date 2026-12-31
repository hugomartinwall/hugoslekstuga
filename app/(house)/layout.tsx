import type { Viewport } from "next";
import Stage from "@/components/house/Stage";
import { SITE_HEAD, SITE_JSON_LD, withSiteImage } from "@/lib/site";
import { fonts } from "./fonts";
import "./house.css";

/**
 * The new site's root layout. It shares nothing with the archive's
 * (app/(archive)/layout.tsx): not its stylesheet, its fonts, its mascot,
 * its search or its footer. Going from one to the other is a full page
 * load, because each has an <html> of its own.
 *
 * The house itself stands here, behind the pages, so that going from one
 * to another is a camera move and not a new picture.
 */
export const generateMetadata = withSiteImage(SITE_HEAD);

export const viewport: Viewport = {
  themeColor: "#0b1226",
  colorScheme: "dark",
  viewportFit: "cover",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en" className={fonts}>
      <body>
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: JSON.stringify(SITE_JSON_LD) }} />
        <Stage />
        {children}
      </body>
    </html>
  );
}
