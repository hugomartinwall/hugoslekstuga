/**
 * Where his own photographs hang: at home first, then in the board shop,
 * then in the bar. Plain walls that the town's builder left bare for them.
 */
import type { V3 } from "../types";

/** The middle of the picture on the wall, which way it faces, and how much of the sky's light reaches it, 0..1. */
export type Wall = { p: V3; yaw: number; sky: number };

export const WALLS: readonly Wall[] = [
  // Over the bed's head.
  { p: [-70.45, 3.61, -48.47], yaw: 0, sky: 0.5 },
  // By the counter in Brädgården, over the yellow cool box.
  { p: [14.71, 6.36, -87.2], yaw: Math.PI / 2, sky: 0.5 },
  // Between the last shelf and the fridge in Sista vågen.
  { p: [127.2, 4.54, -74.14], yaw: 0, sky: 0.6 },
];
