import type { Viewport } from "next";
import { SITE_HEAD, SITE_JSON_LD, withSiteImage } from "@/lib/site";
import "./house.css";

/**
 * The new site's root layout. It shares nothing with the archive's
 * (app/(archive)/layout.tsx): not its stylesheet, its fonts, its mascot,
 * its search or its footer. Going from one to the other is a full page
 * load, because each has an <html> of its own.
 */
export const generateMetadata = withSiteImage(SITE_HEAD);

// The page is dark, so what the browser draws by itself (a plain link, a
// scrollbar) should be made for a dark page.
export const viewport: Viewport = { colorScheme: "dark" };

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(SITE_JSON_LD) }}
        />
        {children}
      </body>
    </html>
  );
}
