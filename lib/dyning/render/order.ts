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
 * None of it changes the picture: whoever is in front stays in front. Two
 * things have to be said for that. Far off the depth cannot always tell who is
 * (see `BACK`), and what is laid on the water is drawn on this side of its
 * place (see `ON_WATER`).
 */
import { EqualStencilFunc, ReplaceStencilOp, type Object3D } from "three";
import type { Frame } from "../types";

export const TURN = { plants: 0.3, ground: 0.5, sky: 1000 } as const;

/**
 * The ground and the sea stand back by the least there is. From the mountain's top the depth is good to a hand's breadth, no
 * better, and where it cannot tell the ground from the paving that lies on it whoever is painted last has the spot. That is the
 * ground now. The sea goes with it, or the line where the two meet would move up the beach.
 */
export const BACK = { polygonOffset: true, polygonOffsetUnits: 1 } as const;

/** The sea leaves a mark wherever it shows. */
export const WATER = { stencilWrite: true, stencilRef: 1, stencilZPass: ReplaceStencilOp } as const;
/**
 * And this is painted on that mark only. The sea is rough and an animal's drawing is flat, so it stands a hand's breadth on this
 * side of its place, or the sea would hide it. Without the mark it came out before a pile that it swam behind, and lay like a veil over the
 * dry shell of a turtle that was up for air.
 */
export const ON_WATER = { stencilWrite: true, stencilRef: 1, stencilFunc: EqualStencilFunc } as const;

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
