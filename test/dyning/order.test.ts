/**
 * Who is painted before whom. What is covered afterwards was painted for
 * nothing, and the two dear ones are the sea and the ground: on land they
 * wait for what stands before them, at sea the water goes first.
 */
import { Object3D } from "three";
import { describe, expect, it } from "vitest";
import { seaTurns, TURN } from "../../lib/dyning/render/order";
import type { Frame, Move } from "../../lib/dyning/types";

const at = (mode: Frame["mode"], move: Move = "ground") => ({ mode, man: { pose: { move } } }) as unknown as Frame;

/** The sea with three things laid over it, as water.ts and creatures.ts make them. */
function sea() {
  const [water, shade, ghost, foam] = [-1, -0.9, -0.8, -0.7].map((n) => Object.assign(new Object3D(), { renderOrder: n }));
  const all = [water, shade, ghost, foam];
  return { all, turn: seaTurns(water, [shade, ghost, foam]), orders: () => all.map((o) => o.renderOrder) };
}

describe("who is painted before whom", () => {
  it("on land: houses and people, plants, the ground, the sea, and the sky last", () => {
    const { turn, orders } = sea();
    for (const move of ["ground", "air", "climb", "zip", "hang"] as const) {
      turn(at("foot", move));
      const [water] = orders();
      expect([0, TURN.plants, TURN.ground, water, TURN.sky]).toEqual([0, TURN.plants, TURN.ground, water, TURN.sky].sort((a, b) => a - b));
      expect(new Set([0, TURN.plants, TURN.ground, water, TURN.sky]).size).toBe(5);
    }
  });

  it("out on the water, on the board or swimming, the sea goes before everything", () => {
    const { turn, orders } = sea();
    for (const frame of [at("surf"), at("foot", "swim"), at("foot", "under")]) {
      turn(at("foot"));
      turn(frame);
      expect(Math.max(...orders())).toBeLessThan(0);
    }
  });

  it("what is laid over the sea always comes right after it, in the order it was laid, with nothing in between", () => {
    const { turn, orders } = sea();
    for (const frame of [at("surf"), at("foot"), at("foot", "swim"), at("foot"), at("surf"), at("foot", "climb")]) {
      turn(frame);
      const now = orders();
      expect(now).toEqual([...now].sort((a, b) => a - b));
      expect(new Set(now).size).toBe(4);
      for (const other of [0, ...Object.values(TURN)]) expect(other > now[0] && other < now[3]).toBe(false);
    }
  });
});
