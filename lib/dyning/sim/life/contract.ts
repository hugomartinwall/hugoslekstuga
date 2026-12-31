/** What the rules need of the land and of his legs, in one place. The suites hand in smaller ones of their own. */
import type { Walker, WalkWorld } from "../walker";

export { makeTouch, type Solid, type Touch } from "../../land/solid";
export type { Walker, WalkHands, WalkWorld } from "../walker";
export type MakeWalker = (world: WalkWorld) => Walker;
