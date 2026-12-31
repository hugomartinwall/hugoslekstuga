import type { Viewport } from "next";
import { pageMetadata } from "@/lib/site";
import Client from "./Client";

/**
 * Dyning is not in the registry (lib/tools.ts): that is the catalogue of
 * the old playhouse, and this belongs to the new one. So the page says
 * what it is itself. Its share picture is a frame of the game, the
 * opengraph-image file beside this one.
 */
export const metadata = pageMetadata({
  title: "Dyning",
  description:
    "A surfing game you can wander off in. Dyning is Swedish for swell: it comes in from the open sea, bends round one tropical island and breaks where the reef makes it. Four waves, from a soft one in the lagoon to a thirteen-metre one outside. Runs entirely in your tab.",
  path: "/games/dyning",
});

/**
 * Page-scoped: only the game goes edge-to-edge. viewport-fit=cover is what
 * makes env(safe-area-inset-*) non-zero on notched iPhones, and those are
 * what keep the words on the water and the touch controls out of the notch
 * and off the home indicator. userScalable off because two thumbs are on
 * the glass for the whole ride (one steers, one springs) and two fingers
 * moving apart would zoom the page; touch-action: none on the game's root
 * is the real guard.
 */
export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  maximumScale: 1,
  userScalable: false,
  viewportFit: "cover",
  themeColor: "#115462",
};

export default function Page() {
  return <Client />;
}
