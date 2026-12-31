/**
 * The photographer in the channel.
 *
 * Every good wave has one: treading water off the shoulder, looking back
 * into it, and afterwards there is a picture of you that you did not know
 * about. This one works out, once a frame, how much the moment is worth,
 * and says where to stand when it beats the best so far. The picture is
 * then one more frame of the same sea, drawn before the real one and
 * copied off the canvas before anybody sees it (game.ts).
 *
 * A ride gets a handful of tries: one early, so that there is always
 * something, and then only for what is clearly better.
 */
import type { Sea } from "../sea/sea";
import { smooth01 } from "../sea/sea";
import type { Rider } from "../sim/rider";
import { groundAt, makeGround, sheetsAt, topAt, type Sheet } from "../sim/surface";
import type { V3 } from "../types";

/** The print is as wide as three and as high as two. */
export const PRINT = 3 / 2;

/** Where to stand and which way to point. */
export type Snap = { worth: number; pos: V3; forward: V3; fov: number };

export type Photographer = {
  /** Null, or the picture to take now. `slow` asks for more before the shutter is pressed again. */
  watch(o: { rider: Rider; p: V3; sea: Sea; time: number; dt: number; riding: boolean; slow: boolean }): Snap | null;
  /** A new wave: nothing taken yet. */
  reset(): void;
};

/** What this moment would be worth on a wall. 0 is not worth lifting the camera for. */
export function worthOf(r: Rider, o: { H: number; sigma: number; clear: number; seconds: number }): number {
  if (r.mode === "fall") return 0;
  if (r.mode === "air") {
    // At the top of it, where everything hangs still.
    if (Math.abs(r.v[1]) > 1.6 || o.clear < 0.7) return 0;
    return 2.7 + 0.35 * Math.min(4, o.clear) + 0.3 * Math.min(3, Math.abs(r.spin) / Math.PI) + 0.3 * r.grab;
  }
  if (r.onFace < 0.5) return 0;
  const big = Math.min(1, o.H / 13);
  if (r.barrel > 0.5) return 3 + 0.5 * r.barrel + big + (r.barrelTime > 1.7 ? 0.9 : r.barrelTime > 0.55 ? 0.4 : 0);
  // A turn is its spray, and the higher on the wave the better.
  const turn = r.spray * Math.min(1, Math.abs(r.rail) * 1.2) * smooth01(2.4, 0.4, Math.abs(o.sigma));
  if (turn > 0.42) return 1.5 + 1.3 * turn + 0.6 * big;
  // Only standing there, on something that size.
  return o.seconds > 1.1 ? 0.7 + 0.9 * big : 0;
}

/** His chest, his head and his knees: so far over the board, m. */
const PARTS = [1.1, 1.6, 0.5];
const sheets: Sheet[] = [];
/** Is there water between `eye` and the one who stands on `p`, `n` being the way his deck points? In the hollow of a wave there is air. */
function hidden(sea: Sea, eye: V3, p: V3, n: V3, t: number): boolean {
  return PARTS.some((up) => {
    const x = p[0] + n[0] * up;
    const y = p[1] + n[1] * up;
    const z = p[2] + n[2] * up;
    const d: V3 = [eye[0] - x, eye[1] - y, eye[2] - z];
    const steps = Math.ceil(Math.hypot(d[0], d[1], d[2]) / 0.4);
    // From him outwards: what hides him is most often the lip he has just left.
    for (let i = 1; i < steps; i++) {
      const k = i / steps;
      let over = 0;
      for (const s of sheetsAt(sea, x + d[0] * k, z + d[2] * k, t, sheets)) if (s.y > y + d[1] * k) over++;
      if (over % 2 === 1) return true;
    }
    return false;
  });
}

export function createPhotographer(): Photographer {
  const g = makeGround();
  let best = 0;
  let seconds = 0;
  let rest = 0;
  return {
    reset() {
      best = seconds = rest = 0;
    },
    watch({ rider: r, p, sea, time: t, dt, riding, slow }) {
      if (!riding) return null;
      seconds += dt;
      rest -= dt;
      if (rest > 0) return null;
      const w = groundAt(sea, r.a, r.b, t, g).w;
      const top = r.mode === "air" ? topAt(sea, p[0], p[2], t) : p[1];
      const worth = worthOf(r, { H: w.H, sigma: w.sigma, clear: p[1] - top, seconds });
      if (worth < best * (slow ? 1.35 : 1.12) + 0.05) return null;

      // Ahead of him along the wave, out in front of it, and low: half of what makes a wave big is looking up at it.
      const ex = -w.nz * r.line;
      const ez = w.nx * r.line;
      const air = r.mode === "air" ? 1 : 0;
      const tube = r.barrel;
      const ahead = 5.6 + 0.55 * w.H + 2.2 * tube;
      const out = 2.6 + 0.42 * w.H - 1.1 * tube + 1.5 * air;
      let pos: V3 | null = null;
      for (let k = 1; k < 2.2 && !pos; k += 0.3) {
        const x = p[0] + ex * ahead + w.nx * out * k;
        const z = p[2] + ez * ahead + w.nz * out * k;
        const y = topAt(sea, x, z, t);
        // Nobody can stand inside the wave: further out until there is only the trough underfoot, and nothing of the wave before him.
        const eye: V3 = [x, y + 0.5 + 0.05 * w.H, z];
        if (y < p[1] + (k < 2.1 ? 0.35 : 1.2) && !hidden(sea, eye, p, r.n, t)) pos = eye;
      }
      if (!pos) {
        // Not this time. He may come out of there yet.
        rest = 0.1;
        return null;
      }
      // He stands a little to one side: the wave behind him is the other half of the picture.
      const lead = 0.16 * ahead;
      const at: V3 = [p[0] - ex * lead, p[1] + 0.75 + 0.1 * w.H * (1 - air) - 0.3 * air, p[2] - ez * lead];
      const d: V3 = [at[0] - pos[0], at[1] - pos[1], at[2] - pos[2]];
      const l = Math.hypot(d[0], d[1], d[2]) || 1;
      best = worth;
      rest = 0.7;
      return { worth, pos, forward: [d[0] / l, d[1] / l, d[2] / l], fov: 46 + 6 * tube };
    },
  };
}

/** The canvas is wider or taller than the print: how to look so that what is cut out of its middle has the angle asked for. */
export function frameFor(fov: number, w: number, h: number): { fov: number; x: number; y: number; w: number; h: number } {
  const cw = Math.min(w, h * PRINT);
  const ch = cw / PRINT;
  const half = Math.tan((fov * Math.PI) / 360);
  return { fov: (Math.atan((half * h) / ch) * 360) / Math.PI, x: (w - cw) / 2, y: (h - ch) / 2, w: cw, h: ch };
}
