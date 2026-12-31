/**
 * Fourteen oranges and a street that goes down.
 *
 *   const fruit = createOranges(solid);
 *   fruit.spill(at, yaw, seed);          the crate gives up
 *   fruit.step(dt, him, reach)           how many he has got hold of in this step
 *   fruit.list                           where they are: {p, state}
 *
 * They are balls: they fall, bounce, roll down what slopes and off what
 * ends, and turn away from walls. Nothing leads them. A street of stairs
 * does the rest: each step is a fall of its own, so they get no faster than
 * somebody who runs, and a good deal faster than somebody who walks. One
 * that has come to rest lies there until he takes it. One that has reached
 * the sea belongs to the sea.
 */
import { makeTouch } from "../../land/solid";
import type { Solid } from "../../land/solid";
import type { V3 } from "../../types";
import { dice } from "../life/dice";

export type Orange = { p: V3; v: V3; state: "rolls" | "lies" | "sea" | "his" };

const BALL = {
  count: 14,
  /** How big, m, and how much of its fall it gives back: off stone, and off a wall. */
  r: 0.04,
  up: 0.42,
  wall: 0.5,
  gravity: 9.81,
  /** Rolling costs this much, m/s². A bounce costs a little of its speed along, and the edge of the step it comes off gives it a push: this share of how hard it came down. */
  drag: 0.42,
  knock: 0.97,
  push: 0.13,
  /** No faster than this along the ground, m/s: somebody who runs is. */
  most: 5.6,
  /** Slower than this for so long, m/s and s, it lies. */
  still: 0.09,
  rest: 0.7,
} as const;

export type Oranges = {
  readonly list: readonly Orange[];
  /** Some are still on their way. */
  readonly busy: boolean;
  spill(at: V3, yaw: number, seed: number): void;
  /** What he has got hold of now: where each was. */
  step(dt: number, him: V3 | null, reach: number): readonly V3[];
  clear(): void;
};

export function createOranges(solid: Solid, water: (x: number, z: number) => number): Oranges {
  const list: (Orange & { wait: number; slow: number })[] = [];
  const t = makeTouch();
  const taken: V3[] = [];
  let busy = false;

  function roll(o: (typeof list)[number], dt: number): void {
    const { p, v } = o;
    v[1] -= BALL.gravity * dt;
    const flat = Math.hypot(v[0], v[2]);
    if (flat > BALL.most) {
      v[0] *= BALL.most / flat;
      v[2] *= BALL.most / flat;
    }
    // A wall, or the front of a step above it: it turns away.
    if (flat > 1e-3) {
      const dx = v[0] / flat;
      const dz = v[2] / flat;
      if (solid.ray([p[0], p[1] + 0.012, p[2]], [dx, 0, dz], flat * dt + BALL.r, t) && Math.abs(t.n[1]) < 0.6) {
        const l = Math.hypot(t.n[0], t.n[2]) || 1;
        const side = t.n[0] * dx + t.n[2] * dz > 0 ? -1 : 1;
        const nx = (t.n[0] / l) * side;
        const nz = (t.n[2] / l) * side;
        const into = v[0] * nx + v[2] * nz;
        if (into < 0) {
          v[0] -= nx * into * (1 + BALL.wall);
          v[2] -= nz * into * (1 + BALL.wall);
        }
      }
    }
    p[0] += v[0] * dt;
    p[1] += v[1] * dt;
    p[2] += v[2] * dt;
    // The floor under it, from a little over its middle: what is higher than that is a wall.
    let y = -Infinity;
    let n: V3 = [0, 1, 0];
    if (solid.floor(p[0], p[1] + 0.06, p[2], 1.2, t)) {
      y = t.p[1];
      n = [t.n[0], t.n[1], t.n[2]];
    } else y = solid.ground(p[0], p[2]);
    if (p[1] - BALL.r < y) {
      p[1] = y + BALL.r;
      if (n[1] < 0.3) n = [0, 1, 0];
      const into = v[0] * n[0] + v[1] * n[1] + v[2] * n[2];
      if (into < 0) {
        // A fall comes back as a bounce, a small one only as rolling.
        const back = into < -0.75 ? BALL.up : 0;
        v[0] -= n[0] * into * (1 + back);
        v[1] -= n[1] * into * (1 + back);
        v[2] -= n[2] * into * (1 + back);
        const along = Math.hypot(v[0], v[2]);
        if (back > 0 && along > 0.05) {
          const k = BALL.knock - (BALL.push * into) / along;
          v[0] *= k;
          v[2] *= k;
        }
      }
      const s = Math.hypot(v[0], v[1], v[2]);
      const k = s > 1e-6 ? Math.max(0, 1 - (BALL.drag * dt) / s) : 0;
      v[0] *= k;
      v[1] *= k;
      v[2] *= k;
      o.slow = s < BALL.still ? o.slow + dt : 0;
      if (o.slow > BALL.rest) {
        o.state = "lies";
        v[0] = v[1] = v[2] = 0;
      }
    }
    if (p[1] < water(p[0], p[2]) - 0.01) o.state = "sea";
  }

  return {
    list,
    get busy() {
      return busy;
    },
    spill(at, yaw, seed) {
      list.length = 0;
      for (let i = 0; i < BALL.count; i++) {
        const side = dice(seed, i, 5) - 0.5;
        const a = yaw + side * 0.9;
        const fast = 0.7 + dice(seed, i, 6) * 1.3;
        list.push({
          // Out of the crate one after the other, as they lay.
          p: [at[0] + Math.cos(yaw) * side * 0.34, at[1] + 0.10 + (i % 3) * 0.075, at[2] - Math.sin(yaw) * side * 0.34],
          v: [Math.sin(a) * fast, 0.2, Math.cos(a) * fast],
          state: "rolls", wait: i * 0.11 + dice(seed, i, 7) * 0.1, slow: 0,
        });
      }
      busy = true;
    },
    step(dt, him, reach) {
      taken.length = 0;
      if (list.length === 0) return taken;
      busy = false;
      for (const o of list) {
        if (o.state === "rolls") {
          o.wait -= dt;
          if (o.wait <= 0) roll(o, dt);
          busy = true;
        }
        if (him && (o.state === "rolls" || o.state === "lies") && o.wait <= 0) {
          const dx = o.p[0] - him[0];
          const dz = o.p[2] - him[2];
          if (dx * dx + dz * dz < reach * reach && o.p[1] > him[1] - 0.5 && o.p[1] < him[1] + 1.4) {
            o.state = "his";
            taken.push([o.p[0], o.p[1], o.p[2]]);
          }
        }
      }
      return taken;
    },
    clear() {
      list.length = 0;
      busy = false;
    },
  };
}
