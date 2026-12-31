/**
 * What is coming to each of the four waves: the next lines of the train,
 * when they get there and how high they stand. The sea is a pure function
 * of the time (sea/sea.ts), so this is not a guess, and it is the only
 * forecast there is that has never been wrong.
 */
import { BREAKS } from "../content/breaks";
import type { World } from "../sea/field";
import { readPlane } from "../sea/field";
import { createSea, makeWater, setSize } from "../sea/sea";
import type { BreakId } from "../types";

export type Line = { seconds: number; height: number };
export type Coming = {
  id: BreakId;
  /** The next ones, in order. */
  waves: Line[];
  /** The first of them that is one of the big ones of its set. */
  big: Line;
};

/** From this share of a full wave on it is one of the big ones: there are two or three in every seven. */
const BIG = 0.985;

/** What the game itself says about the next big one at each (`DyningHandle.forecast`): the same that people in the feed have heard. */
export type Told = readonly { break: BreakId; seconds: number; height: number }[];

/** `time` is the sea's, s. With what the game says, the train is drawn so that its big one is that one. */
export function comingTo(world: World, time: number, told: Told = [], count = 8): Coming[] {
  const sea = createSea(world);
  const w = makeWater();
  const P = world.period;
  return BREAKS.map((b) => {
    // Where it stands up first: that is the place, and the moment, one wants to be told about.
    const [x, z] = b.peak;
    const T = readPlane(world.T, world.size, x, z);
    const first = Math.ceil((time - T) / P);
    const at = (k: number): Line => ({ seconds: T + k * P - time, height: sea.state(x, z, T + k * P, w).H });
    const waves = Array.from({ length: count }, (_, i) => at(first + i));
    let k = first;
    while (setSize(k) < BIG && k < first + 14) k++;
    const big = at(k);
    const said = told.find((t) => t.break === b.id);
    if (!said || !Number.isFinite(said.seconds) || !(big.height > 0)) return { id: b.id, waves, big };
    // The game looks some way further along the same wave: a few seconds' difference, and a little more or less of it.
    const shift = said.seconds - big.seconds;
    const by = shift - Math.round(shift / P) * P;
    const tall = said.height / big.height;
    return { id: b.id, waves: waves.map((v) => ({ seconds: v.seconds + by, height: v.height * tall })).filter((v) => v.seconds >= 0), big: { seconds: said.seconds, height: said.height } };
  });
}
