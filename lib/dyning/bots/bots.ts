/**
 * Eight surfers made of rules of thumb. They are here to show that the game
 * can be played: that doing nothing is a ride, that doing it badly is not a
 * punishment, that the good things can be done on purpose, and what each of
 * the four waves is worth to whom. scripts/dyning-balance.ts sends them out
 * and writes down what came back.
 */
import { FLOATS } from "../content/floats";
import type { Controls } from "../types";
import { bearing, hold, race, type Bot, type Sight } from "./see";

const nothing: Controls = { steer: 0, lean: 0, crouch: false };

/** Hands in his lap. */
export function idle(): Bot {
  return { name: "idle", hands: () => nothing };
}

/** Holds forward, always. Looks up twice a second, and does something about what he saw then, too much of it. */
export function beginner(): Bot {
  let next = 0;
  let steer = 0;
  return {
    name: "beginner",
    hands(s) {
      if (s.t >= next) {
        next = s.t + 0.45;
        steer = 0;
        if (s.onFace) {
          const { w } = s;
          if (w.sigma < 0.6) steer = -0.8 * s.way;
          else if (w.B > 0.2 && s.phi < -0.75) steer = 0.8 * s.way;
          else if (s.phi < -1.1) steer = 0.6 * s.way;
        }
      }
      return { steer, lean: 1, crouch: false };
    },
  };
}

/**
 * The wave has come down ahead of him as well: there is no light at the end
 * of this one. Up it and out over the back, while there is a face to go up.
 */
function kickOut(s: Sight): Controls | null {
  if (!s.onFace || s.w.B > 0 || s.g.rider.barrel > 0.2) return null;
  return s.ahead(20) > 0.05 && s.ahead(45) > 0.05 ? { steer: hold(s, 1.25), lean: 0, crouch: false } : null;
}

/** Lets the board find its line, leans forward in good time to stay out in the light, and leaves before it all comes down. */
export function trimmer(): Bot {
  return {
    name: "trimmer",
    hands(s) {
      const over = kickOut(s);
      if (over) return over;
      if (!s.onFace || s.w.B < -0.3) return nothing;
      return { steer: race(s), lean: 1, crouch: false };
    },
  };
}

/** Down to the bottom and up to the lip and down again: wide when there is time for it, tight when the lip is near. */
export function carver(): Bot {
  let up = false;
  let cutting = 0;
  let lastCut = -99;
  let going = false;
  return {
    name: "carver",
    hands(s) {
      if (!s.onFace) {
        up = false;
        if (!s.g.scorer.riding) going = false;
        return nothing;
      }
      const { w } = s;
      // First down it, for speed: whoever turns up the face at a walking pace is left on top of it.
      const quick = Math.min(9.5, 1.25 * w.c);
      going ||= s.g.rider.speed > quick;
      if (!going) return { steer: hold(s, -0.8, 2.5), lean: 0, crouch: false };
      const room = -w.B;
      // It has caught up: no more playing, straight for the light.
      if (room < -0.12) {
        up = false;
        cutting = 0;
        return { steer: race(s), lean: 1, crouch: false };
      }
      const over = kickOut(s);
      if (over) return over;
      const wide = Math.max(0, Math.min(1, (room - 0.12) / 0.3));
      if (up && w.sigma < 0.95 - 0.12 * wide) up = false;
      else if (!up && w.sigma > 1.03 + 0.12 * wide) up = true;
      // Far out on the shoulder there is time to go back for more.
      if (cutting === 0 && room > 0.52 && w.H > 1.8 && s.t - lastCut > 6 && s.g.rider.speed > quick) cutting = s.t;
      if (cutting > 0) {
        if (room < 0.36 || s.t - cutting > 2.6) {
          cutting = 0;
          lastCut = s.t;
          up = true;
        } else return { steer: hold(s, -2.5, 3), lean: 0, crouch: false };
      }
      return { steer: hold(s, up ? 0.02 : -0.72 - 0.25 * wide, 3), lean: 0, crouch: false };
    },
  };
}

/** A carver who has learned to let go at the top: up along the face with bent knees, off the lip, and down on the same wave. */
export function flyer(): Bot {
  const carve = carver();
  let low = false;
  let up = false;
  let last = -99;
  return {
    name: "flyer",
    hands(s) {
      const { w } = s;
      if (!s.onFace) {
        up = false;
        return carve.hands(s);
      }
      low ||= w.sigma > 1.04;
      const room = -w.B;
      up ||= low && s.t - last > 14 && w.sigma > 0.9 && s.g.rider.speed > 1.3 * w.c && room > 0.1 && room < 0.45;
      if (!up) return carve.hands(s);
      if (w.sigma < 0.55 || room < 0) {
        up = low = false;
        last = s.t;
        return nothing;
      }
      // Along the face and not up it, the water does that: whoever goes straight up comes down behind the wave.
      return { steer: hold(s, 0, 4), lean: 0, crouch: w.sigma < 1 };
    },
  };
}

/** Stands on the tail until the lip comes over, has his three seconds in there, and then goes for the light as fast as it goes. */
export function hunter(): Bot {
  let leave = false;
  let going = false;
  return {
    name: "hunter",
    hands(s) {
      const { rider } = s.g;
      if (!s.onFace && rider.barrel < 0.3) {
        if (!s.g.scorer.riding) going = false;
        return nothing;
      }
      const { w } = s;
      // Whoever stands on the tail before the wave has him is left on top of it.
      going ||= rider.speed > 1.1 * w.c;
      if (!going && w.B < 0) return { steer: hold(s, -0.8, 2.5), lean: 0, crouch: false };
      const inside = rider.barrelTime;
      // Long enough, or the back wall is near, or the roof is: whoever waits for more than that stays in there.
      if (inside > 3 || w.B > 0.5 || (inside > 0 && rider.roof < 1.2)) leave = true;
      else if (inside === 0 && w.B < 0.1) leave = false;
      if (leave) return { steer: race(s), lean: 1, crouch: false };
      if (w.B > 0.1) return { steer: hold(s, -0.6, 2), lean: 0.2, crouch: false };
      // Ahead of it: wait until it catches up.
      if (w.B > -0.6) return { steer: hold(s, -0.75, 2), lean: -0.55, crouch: false };
      return nothing;
    },
  };
}

/** Straight down the biggest one, round at the bottom, and as fast as it goes from there. */
export function charger(): Bot {
  let bottom = false;
  let since = 0;
  return {
    name: "charger",
    hands(s) {
      if (!s.onFace) {
        bottom = false;
        since = 0;
        return nothing;
      }
      if (since === 0) since = s.t;
      const { w } = s;
      if (!bottom && (w.sigma > 1.25 || s.t - since > 3) && s.t - since > 0.6) bottom = true;
      if (!bottom) return { steer: hold(s, -1.15, 3), lean: 1, crouch: false };
      const high = w.B > 0.1 ? -0.3 : -0.5;
      return { steer: hold(s, w.sigma < 0.72 ? -0.85 : high, 3), lean: 1, crouch: false };
    },
  };
}

/** A coarse chart of the water with the way to one point drawn in: which cell to make for next, from any other. */
function chart(s: Sight, tx: number, tz: number): (x: number, z: number) => [number, number] | null {
  const cell = 24;
  const n = 124;
  const at = (v: number): number => Math.floor(v / cell + n / 2);
  const mid = (i: number): number => (i + 0.5 - n / 2) * cell;
  const deep = (x: number, z: number): boolean => s.g.sea.depth(x, z) > 1.2 && s.g.rules.solids.every((o) => Math.hypot(o.x - x, o.z - z) > o.r + 3);
  const free = Array.from({ length: n * n }, (_, i) => {
    const x = mid(i % n);
    const z = mid(Math.floor(i / n));
    return Math.hypot(x, z) < 1420 && deep(x, z) && deep(x - 9, z) && deep(x + 9, z) && deep(x, z - 9) && deep(x, z + 9);
  });
  const far = new Float64Array(n * n).fill(Infinity);
  const goal = at(tz) * n + at(tx);
  far[goal] = 0;
  const queue = [goal];
  for (let q = 0; q < queue.length; q++) {
    const c = queue[q];
    for (const [dx, dz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) {
      const x = (c % n) + dx;
      const z = Math.floor(c / n) + dz;
      const to = z * n + x;
      if (x < 0 || z < 0 || x >= n || z >= n || far[to] < Infinity || !free[to]) continue;
      far[to] = far[c] + 1;
      queue.push(to);
    }
  }
  return (x, z) => {
    let best: [number, number] | null = null;
    let least = Infinity;
    // The furthest on that can be gone to in a straight line.
    for (let dz = -4; dz <= 4; dz++) {
      for (let dx = -4; dx <= 4; dx++) {
        const i = at(x) + dx;
        const j = at(z) + dz;
        if (i < 0 || j < 0 || i >= n || j >= n || far[j * n + i] >= least) continue;
        let open = true;
        const d = Math.hypot(mid(i) - x, mid(j) - z);
        for (let m = 8; m < d && open; m += 8) open = deep(x + ((mid(i) - x) * m) / d, z + ((mid(j) - z) * m) / d);
        if (!open) continue;
        least = far[j * n + i];
        best = least === 0 ? [tx, tz] : [mid(i), mid(j)];
      }
    }
    return best;
  };
}

/** Goes and looks at everything: from float to float by the shortest way over the water, keeps off the rocks, and rides what picks him up. */
export function cruiser(): Bot {
  const trim = trimmer();
  const given = new Set<number>();
  let goal = -1;
  let way: ReturnType<typeof chart> | null = null;
  let next: [number, number] | null = null;
  let since = 0;
  let look = 0;
  return {
    name: "cruiser",
    roams: true,
    hands(s) {
      if (s.g.scorer.riding && s.onFace) {
        // As long as it goes: this is not a detour.
        since += 1 / 120;
        return trim.hands(s);
      }
      const { rider: r, rules } = s.g;
      if (goal < 0 || rules.found.has(goal) || s.t - since > 150) {
        if (goal >= 0) given.add(goal);
        let near = Infinity;
        goal = -1;
        for (const [i, f] of FLOATS.entries()) {
          const d = Math.hypot(f.x - r.p[0], f.z - r.p[2]);
          if (d < near && !given.has(i) && !rules.found.has(i)) {
            near = d;
            goal = i;
          }
        }
        since = s.t;
        way = goal < 0 ? null : chart(s, FLOATS[goal].x, FLOATS[goal].z);
        next = null;
      }
      if (!way) return nothing;
      if (s.t >= look) {
        look = s.t + 0.4;
        next = way(r.p[0], r.p[2]);
      }
      const to = next ?? [FLOATS[goal].x, FLOATS[goal].z];
      // The last bit slowly, straight at where the water has it now.
      const f = rules.floatAt(goal, s.t, [0, 0, 0]);
      const close = Math.hypot(f[0] - r.p[0], f[2] - r.p[2]);
      const off = close < 40 ? bearing(s, f[0], f[2]) : bearing(s, to[0], to[1]);
      return { steer: Math.max(-1, Math.min(1, off * 1.8)), lean: close < 25 && Math.abs(off) > 0.5 ? 0 : 1, crouch: FLOATS[goal].hang !== undefined && close < 14 && close > 7 };
    },
  };
}

export const BOTS: readonly (() => Bot)[] = [idle, beginner, trimmer, carver, flyer, hunter, charger, cruiser];
