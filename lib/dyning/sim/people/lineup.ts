/**
 * Where one waits for a wave: beyond the break and beside it, in the water
 * where nobody rides. Even the big ones of a set only lift whoever sits
 * there.
 */
import { breakById } from "../../content/breaks";
import { readPlane } from "../../sea/field";
import { makeWater, type Sea } from "../../sea/sea";
import type { BreakId } from "../../types";

export type Wait = {
  /** Where the water he sits on rests; and the way out to sea, as a yaw. */
  a: number;
  b: number;
  yaw: number;
};

/** `along`: how far from the take-off, m, on the side he does not ride to. Null when there is no such water. */
export function waitAt(sea: Sea, id: BreakId, along: number, out = 0): Wait | null {
  const { world } = sea;
  const spot = breakById(id);
  const w = makeWater();
  let [a, b] = spot.peak;
  sea.state(a, b, 0, w);
  const way = spot.hand === "right" ? 1 : -1;
  a += w.nz * way * along;
  b -= w.nx * way * along;
  for (let i = 0; i < 60; i++) {
    sea.state(a, b, 0, w);
    if (sea.depth(a, b) > 3 && readPlane(world.B, world.size, a, b) < -0.72) {
      a -= w.nx * out;
      b -= w.nz * out;
      return { a, b, yaw: Math.atan2(-w.nx, -w.nz) };
    }
    a -= w.nx * 4;
    b -= w.nz * 4;
  }
  return null;
}
