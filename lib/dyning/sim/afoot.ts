/**
 * The three things a Frame says about life on land, for somebody who is on
 * his board: the game before he has stepped off it, the benches, the tests.
 */
import type { Frame, Life, V3, WalkPose } from "../types";

/** Standing about, holding nothing. */
export const makeWalkPose = (): WalkPose => ({
  move: "ground",
  time: 0,
  k: 0,
  speed: 0,
  rise: 0,
  turn: 0,
  slope: 0,
  stride: 0,
  side: 0,
  grip: [null, null],
  ledge: 0,
  flip: 0,
  spin: 0,
  crouch: 0,
  shock: 0,
  carry: false,
  wet: 0,
  puff: 0,
  look: null,
  gesture: null,
});

export function aboard(rider: { pos: V3; vel: V3; forward: V3; up: V3 }): Pick<Frame, "mode" | "man" | "board"> {
  return {
    mode: "surf",
    man: { pos: rider.pos, vel: rider.vel, yaw: Math.atan2(rider.forward[0], rider.forward[2]), pose: makeWalkPose() },
    board: { id: "gamla", at: "feet", pos: rider.pos, forward: rider.forward, up: rider.up },
  };
}

/** Somebody who has just come: one old board, a pair of shorts, nothing in the pockets. */
export const newLife = (): Life => ({
  money: 0,
  earned: 0,
  boards: ["gamla"],
  board: "gamla",
  owns: ["shorts", "linne"],
  wears: { hair: "surf", dye: "#c79a5a", top: "linne", legs: "shorts", feet: null, head: null, eyes: null },
  routes: {},
  done: [],
});
