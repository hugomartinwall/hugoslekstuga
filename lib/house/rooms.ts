/**
 * What is in the house: every new thing, and the room it lives in.
 *
 * To add something: build its room (scripts/house/README.md), teach the
 * camera where it is (lib/house/places.ts), and add a line here. The front
 * page makes a scene of it by itself. A big thing deserves a room made for
 * it; a small one can share. Everything from before the house is not here,
 * it is in the memory hall (lib/tools.ts).
 */

import type { StopName } from "./places";

export type Kind = "game" | "tool" | "experiment" | "film" | "music" | "link";

export type Work = {
  slug: string;
  title: string;
  kind: Kind;
  /** One or two plain sentences. */
  line: string;
  href: string;
  /** What its key says. */
  action: string;
  /** Its room, as a place the camera knows. */
  room: StopName;
  /** Its page is there. Until then the room says it is on its way. */
  ready: boolean;
};

export const WORKS: readonly Work[] = [
  {
    slug: "surferdude",
    title: "Surferdude",
    kind: "game",
    line: "There is a wave in the sitting room. On the other side of it is a whole island.",
    href: "/games/surferdude",
    action: "Play Surferdude",
    room: "surf",
    ready: true,
  },
];
