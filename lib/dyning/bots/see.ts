/**
 * What a robot surfer sees, and how it holds a line.
 *
 * A robot has the same three controls as a visitor and nothing else. It
 * does look at the numbers behind the water instead of at the water, but
 * only at things an eye would tell a surfer: how high on the face he is,
 * how near the lip is to falling on him, which way his nose points, and
 * what the wave is doing a little further along.
 */
import { makeWater, type Water } from "../sea/sea";
import type { Controls } from "../types";
import type { GameState } from "../sim/game-state";
import { headingOnFace } from "../sim/score";

export type Sight = {
  g: GameState;
  t: number;
  /** The water under him. */
  w: Water;
  /** Standing on a face. */
  onFace: boolean;
  /** Which way along the crest he rides: 1 along (-nz, nx), -1 the other. */
  way: 1 | -1;
  /** Where the nose points on the face, rad: 0 along it, up is positive. */
  phi: number;
  /** How far broken the wave is this many metres further along the way he goes. */
  ahead(m: number): number;
};

export type Bot = {
  readonly name: string;
  /** Goes round the island and not from wave to wave: told the way back to the line-up, he stays where he is. */
  readonly roams?: boolean;
  hands(s: Sight): Controls;
};

const clamp1 = (v: number): number => Math.max(-1, Math.min(1, v));

export function makeSight(g: GameState): { look(): Sight } {
  const w = makeWater();
  const w2 = makeWater();
  const s: Sight = {
    g, t: 0, w, onFace: false, way: 1, phi: 0,
    ahead(m) {
      const { rider } = g;
      return g.sea.state(rider.a - w.nz * m * s.way, rider.b + w.nx * m * s.way, s.t, w2).B;
    },
  };
  return {
    look() {
      const { rider } = g;
      s.t = g.simTime;
      g.sea.state(rider.a, rider.b, s.t, w);
      s.onFace = rider.mode === "ride" && rider.onFace > 0.4;
      const along = rider.f[0] * -w.nz + rider.f[2] * w.nx;
      // On a face the way is settled, and in the air it is the way he left it, however often he turns there. Before that, it is where he looks.
      if (!s.onFace && rider.mode !== "air" && Math.abs(along) > 0.15) s.way = along > 0 ? 1 : -1;
      s.phi = headingOnFace(rider, w, s.way);
      return s;
    },
  };
}

/** Turn the nose to `want` on the face. */
export function hold(s: Sight, want: number, gain = 3): number {
  let off = want - s.phi;
  while (off > Math.PI) off -= 2 * Math.PI;
  while (off < -Math.PI) off += 2 * Math.PI;
  return clamp1(off * gain) * s.way;
}

/**
 * The fastest way along a wave: high enough that it is steep, and the nose
 * just so far down that the water carries him up as fast as he falls.
 */
export function race(s: Sight, height = 0.8): number {
  const { w } = s;
  const level = -Math.asin(Math.min(0.95, w.c / Math.max(8, s.g.rider.speed)));
  const off = Math.max(-0.5, Math.min(0.5, (w.sigma - height) * 1.3));
  return hold(s, level + off, 3);
}

/** How far he has to turn to look at a point of the world, rad: to his right is positive. */
export function bearing(s: Sight, x: number, z: number): number {
  const { rider: r } = s.g;
  const hx = x - r.p[0];
  const hz = z - r.p[2];
  return Math.atan2(hx * -r.f[2] + hz * r.f[0], hx * r.f[0] + hz * r.f[2]);
}
