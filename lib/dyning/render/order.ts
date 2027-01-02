/**
 * Who is painted before whom.
 *
 * What is covered afterwards was painted for nothing, and two things are
 * dear: the sea and the ground. Most graphics cards only leave out what lies
 * behind something that is there already, so what covers much goes first:
 * houses, people and boards (at nought, with everything that says nothing),
 * then what grows, then the ground all of it stands on. Leaves are full of
 * holes, and even a card that sorts by itself, as Apple's do, has to paint
 * whatever it has behind them by then: so they go before the ground too.
 *
 * The sea goes two ways. Out on it the land is small and far off, and it
 * covers its own bottom, which is ground as well: there it is the first. On
 * land it lies behind the houses and under the ground he walks on, for the
 * sea is one sheet and goes on under the island: there it waits for them all.
 *
 * None of it changes the picture: whoever is in front stays in front.
 */
import type { Object3D } from "three";
import type { Frame } from "../types";

export const TURN = { plants: 0.3, ground: 0.5, sky: 1000 } as const;

const AFLOAT = -1;
const ASHORE = 0.7;

/**
 * Gives the sea its turn, once before each picture. `laid` is painted on the water (the shade and the foam of animals, and
 * those who swim under it), so it keeps its place right after the sea wherever that goes.
 */
export function seaTurns(sea: Object3D, laid: readonly Object3D[]): (frame: Pick<Frame, "mode" | "man">) => void {
  const after = laid.map((o) => o.renderOrder - sea.renderOrder);
  return ({ mode, man }) => {
    const { move } = man.pose;
    sea.renderOrder = mode === "foot" && move !== "swim" && move !== "under" ? ASHORE : AFLOAT;
    laid.forEach((o, i) => {
      o.renderOrder = sea.renderOrder + after[i];
    });
  };
}
