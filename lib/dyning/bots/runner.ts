/**
 * A robot that runs a route as somebody good would: with a stick, two
 * buttons and nothing else. It says whether a route can be run at all, how
 * fast that is (the medals come from its time), and it is the picture in
 * the builder's head: this is the way I meant it.
 *
 * It follows the route's `line`. What is said at a point (`do`) is what he
 * does when he is there, on his way to the next. Much of it need not be
 * said: that there is a gap before him, that the next point lies up a
 * wall, that a bend comes too soon for a sprint, he sees for himself.
 */
import { LEGS } from "../content/legs";
import type { Hint, Route } from "../land/format";
import { makeTouch, type Solid } from "../land/solid";
import type { Move, RideEvent, V3 } from "../types";
import { createWalker, type Walker, type WalkHands } from "../sim/walker";

export type Runner = {
  /** The point of the route's line he is on his way to. */
  readonly at: number;
  /** He has been at the last one. */
  readonly done: boolean;
  hands(w: Walker, dt: number): WalkHands;
};

/** What he has to be right at the place for. */
const LEAPS: ReadonlySet<Hint | undefined> = new Set<Hint | undefined>(["jump", "far", "wall", "zip", "swing", "hang", "dive"]);

type Stop = { p: V3; do?: Hint };

const G = LEGS.gravity;
const flat = (a: V3, b: V3): number => Math.hypot(a[0] - b[0], a[2] - b[2]);

export function createRunner(route: Route, solid: Solid): Runner {
  const start: V3 = [route.start[0], route.start[1], route.start[2]];
  const line: Stop[] = route.line.map((q) => ({ p: q.p, do: q.do }));
  // A line that begins at the post begins where he is.
  const own = !line.length || flat(line[0].p, start) > 1.2 ? 1 : 0;
  if (own) line.unshift({ p: start });
  const bell = route.gates[route.gates.length - 1];
  if (bell && flat(line[line.length - 1].p, [bell[0], bell[1], bell[2]]) > bell[3] + 0.3) line.push({ p: [bell[0], bell[1], bell[2]] });

  let i = 1;
  let press = 0;
  let idle = 0;
  let rest = 0;
  let near = 1e9;
  let since = 0;
  let hold = 0;
  let swung = 0;
  let turned = 0;
  const below = makeTouch();
  const hit = makeTouch();
  const out: WalkHands = { x: 0, z: 0, run: true, jump: false, down: false, act: false };

  /** Could he run there straight, as wide as he is? Looked at from the hips, a few metres far. */
  const open = (p: V3, q: V3): boolean => {
    const dx = q[0] - p[0];
    const dz = q[2] - p[2];
    const l = Math.hypot(dx, dz);
    if (l < 0.4 || Math.abs(q[1] - p[1]) > 0.7) return true;
    for (const s of [-0.29, 0.29]) if (solid.ray([p[0] - (dz / l) * s, p[1] + 0.95, p[2] + (dx / l) * s], [dx / l, 0, dz / l], Math.min(3, l), hit)) return false;
    return true;
  };
  /** Is there anything under him there, not more than so far down? */
  const floor = (x: number, y: number, z: number, down: number): boolean => solid.floor(x, y + 0.5, z, down + 0.5, below) || solid.ground(x, z) > y - down;
  const stick = (x: number, z: number, len = 1): void => {
    const l = Math.hypot(x, z);
    if (l < 1e-6) return;
    out.x = (x / l) * len;
    out.z = (z / l) * len;
  };
  /** The button, for so long. It has to come up before it can go down again. */
  const jump = (seconds: number): boolean => {
    if (press > -0.02) return false;
    press = seconds;
    return true;
  };
  const on = (): void => {
    i++;
    near = 1e9;
    since = 0;
    hold = 0;
    swung = 0;
  };

  function hands(w: Walker, dt: number): WalkHands {
    since += dt;
    press -= dt;
    out.x = out.z = 0;
    out.run = true;
    out.down = false;
    out.act = false;
    const { p, v } = w;
    const m: Move = w.pose.move;
    const speed = Math.hypot(v[0], v[2]);
    const air = m === "air";
    const feet = m === "ground" || m === "land" || m === "roll" || m === "slide" || m === "balance";

    // He may have found a shorter way.
    if (feet && m !== "balance")
      for (let j = Math.min(line.length - 1, i + 4); j > i; j--)
        if (flat(p, line[j].p) < 0.8 && Math.abs(p[1] - line[j].p[1]) < 0.45) {
          i = j - 1;
          on();
          break;
        }
    // Which point, now?
    for (let n = 0; n < 3 && i < line.length - 1; n++) {
      const q = line[i];
      const next = line[i + 1];
      const from = line[i - 1].p;
      const d = flat(p, q.p);
      const up = p[1] - q.p[1];
      const sx = q.p[0] - from[0];
      const sz = q.p[2] - from[2];
      const sl = Math.hypot(sx, sz) || 1;
      const past = ((p[0] - q.p[0]) * sx + (p[2] - q.p[2]) * sz) / sl;
      const aside = Math.abs(((p[0] - q.p[0]) * sz - (p[2] - q.p[2]) * sx) / sl);
      const nx = next.p[0] - q.p[0];
      const nz = next.p[2] - q.p[2];
      const nl = Math.hypot(nx, nz) || 1;
      const level = Math.abs(up) < (m === "climb" || m === "hang" || m === "zip" ? 1.6 : 1.15);
      if (!level) break;
      if (LEAPS.has(q.do) && (feet || air)) break;
      if (q.do === "wait" && rest < 0.35) {
        if (d < 0.7 && speed < 0.4) rest += dt;
        break;
      }
      // Corners are cut by as much as he needs to get round them.
      const bend = Math.acos(Math.max(-1, Math.min(1, (sx * nx + sz * nz) / (sl * nl))));
      const early = !feet ? 0.5 : d > 0.25 && !open(p, next.p) ? 0.25 : Math.min(1.6, (speed / 6.5) * Math.tan(Math.min(1.25, bend / 2))) + 0.35;
      if (d < early || (past > 0 && aside < 2.2) || (past > -0.4 && aside < 0.7)) {
        rest = 0;
        on();
      } else break;
    }

    const to = line[Math.min(i, line.length - 1)];
    const from = line[Math.min(i, line.length - 1) - 1];
    const next = line[i + 1];
    const t = to.p;
    const dx = t[0] - p[0];
    const dz = t[2] - p[2];
    const d = Math.hypot(dx, dz);
    const rise = t[1] - p[1];

    // Is he getting anywhere?
    const left = Math.hypot(dx, rise, dz);
    if (left < near - 0.12) {
      near = left;
      idle = 0;
    } else idle += dt;

    if (m === "zip") ride(w, t, d, rise);
    else if (m === "swing") sway(w, t, dt);
    else if (m === "wallrun") along(w, to, d, rise);
    else if (m === "hang") hang(w, t, dx, dz, rise);
    else if (m === "climb") climb(w, t, dx, dz, d, rise);
    else if (m === "swim" || m === "under") swim(w, dx, dz, d, rise);
    else if (air) fly(w, from, to, next, dx, dz, d, rise);
    else if (m === "vault" || m === "mantle" || m === "wallup") {
      stick(dx, dz);
      if (m === "wallup" && LEAPS.has(from.do) && dx * Math.sin(w.yaw) + dz * Math.cos(w.yaw) < -0.5) jump(0.2);
    } else run(w, from, to, next, dx, dz, d, rise, speed);

    out.jump = press > 0;
    return out;
  }

  /** On his feet. */
  function run(w: Walker, from: Stop, to: Stop, next: Stop | undefined, dx: number, dz: number, d: number, rise: number, speed: number): void {
    const { p, v } = w;
    const t = to.p;
    const leaps = LEAPS.has(to.do) && next !== undefined;
    // The way: along the line between the points, looking a little ahead of himself.
    const sx = t[0] - from.p[0];
    const sz = t[2] - from.p[2];
    const sl = Math.hypot(sx, sz);
    let ax = dx;
    let az = dz;
    if (sl > 0.5 && d > 0.3) {
      const k = Math.max(0, Math.min(sl, ((p[0] - from.p[0]) * sx + (p[2] - from.p[2]) * sz) / sl)) + 0.5 + speed * 0.17;
      if (k < sl) {
        ax = from.p[0] + (sx / sl) * k - p[0];
        az = from.p[2] + (sz / sl) * k - p[2];
      }
    }
    let nx = 0;
    let nz = 0;
    let bend = 0;
    if (next) {
      nx = next.p[0] - t[0];
      nz = next.p[2] - t[2];
      const nl = Math.hypot(nx, nz);
      if (nl > 0.05) {
        nx /= nl;
        nz /= nl;
        bend = d > 0.05 ? Math.acos(Math.max(-1, Math.min(1, (dx * nx + dz * nz) / d))) : 0;
      }
      if (leaps && nl > 0.05) {
        // He turns before the edge, not on it.
        const turn = bend > 2.1 ? 0 : (speed / 6.2) * Math.tan(Math.min(1.2, bend / 2)) + 0.1;
        if (d < turn || (bend < 2.1 && dx * sx + dz * sz < 0 && d < 2)) turned = i;
        if (turned === i && d < 3) {
          ax = nx;
          az = nz;
        }
      }
    }
    stick(ax, az);
    const l = Math.hypot(ax, az) || 1;
    const ux = ax / l;
    const uz = az / l;

    // As fast as the next bend lets him, and as what he runs on is wide.
    let most = 9;
    if (next && bend > 0.45 && d < 6) {
      const wide = floor(t[0] + (dx / (d || 1)) * 1.2, t[1], t[2] + (dz / (d || 1)) * 1.2, 0.8);
      const round = Math.max(wide ? 3.4 : 2.2, (wide ? 8.4 : 6.4) - bend * (wide ? 2.2 : 2.7));
      most = Math.sqrt(round * round + 2 * 7.5 * Math.max(0, d - 0.5));
    }
    if (to.do === "wait") most = Math.min(most, Math.sqrt(2 * 7 * Math.max(0, d - 0.25)));
    // Down on to something close by: not at full speed. A bit too much he can take back in the air.
    if (next && (to.do === "drop" || (!leaps && next.p[1] < t[1] - 1.2 && flat(next.p, t) > 0.3 && !floor(t[0] + nx * 0.7, t[1], t[2] + nz * 0.7, 0.9)))) {
      const fall = Math.sqrt((2 * Math.max(0.2, t[1] - next.p[1])) / G);
      const best = (flat(next.p, t) + 2.2 * fall * fall) / fall;
      most = Math.min(most, Math.sqrt(best * best + 2 * 7.5 * Math.max(0, d - 0.3)));
    }
    // A post, a stone: only as fast as the shortest jump wants, or he is over it and past.
    if (leaps && next && to.do === "jump" && !floor(next.p[0] + nx * 1.3, next.p[1], next.p[2] + nz * 1.3, 0.9)) {
      const best = Math.max(2.2, (flat(next.p, t) + 0.2) / flight(next.p[1] - t[1], LEGS.jumpTap));
      most = Math.min(most, Math.sqrt(best * best + 2 * 7.5 * Math.max(0, d - 0.35)));
    }
    const hx = p[0] + ux * 0.9;
    const hz = p[2] + uz * 0.9;
    const thin = speed > 1 && floor(hx, p[1], hz, 0.7) && !floor(hx - uz * 0.5, p[1], hz + ux * 0.5, 0.7) && !floor(hx + uz * 0.5, p[1], hz - ux * 0.5, 0.7);
    if (thin) most = Math.min(most, 4.2);
    if (most < 6.2) out.run = false;
    if (most < 4) stick(ux, uz, Math.max(0.2, most / 4.2));

    // A slide: `down` from the point where it was said to the next.
    if (from.do === "slide" && hold < 0.95) {
      hold += 1 / 120;
      if (speed > 4.4 || hold > 0.05) out.down = true;
    }
    if (to.do === "wait" && d < 0.45) {
      out.x = out.z = 0;
      return;
    }

    // Now?
    const sees = speed * 0.02 + 0.13;
    const vx = speed > 1 ? v[0] / speed : ux;
    const vz = speed > 1 ? v[2] / speed : uz;
    const edge = !floor(p[0] + vx * sees, p[1], p[2] + vz * sees, 0.85);
    if (leaps && next) {
      const past = (p[0] - t[0]) * (sl > 0.3 ? sx / sl : nx) + (p[2] - t[2]) * (sl > 0.3 ? sz / sl : nz);
      let there = false;
      if (edge && d < 1.6) there = true;
      else if (past > -0.12 && d < 1.3) {
        // At the point itself. If the edge is a step further, one step further.
        let ahead = false;
        for (let k = 0.25; k <= 1.1 && !ahead; k += 0.15) ahead = !floor(p[0] + nx * k, p[1], p[2] + nz * k, 0.85);
        there = !ahead;
      }
      if (there) {
        aim(next.p, p, speed, to.do);
        on();
        stick(next.p[0] - p[0], next.p[2] - p[2]);
        return;
      }
    } else if (w.pose.move === "slide") return;
    else if (edge && speed > 1 && to.do !== "drop" && from.do !== "drop" && from.do !== "slide" && d > 0.5) {
      // Nobody said so, but there is a gap: over it, unless simply running on gets him there.
      const drop = Math.max(0, -rise);
      const far = speed * Math.sqrt((2 * drop) / G);
      if (far < d - 0.5 && drop < 7) aim(t, p, speed, undefined);
    }
    // At the foot of something high: with the hands.
    if (rise > 0.6 && d < 1.6 && since > 0.15 && speed < 2.5 && solid.ray([p[0], p[1] + 0.55, p[2]], [ux, 0, uz], 0.75, hit)) jump(0.3);
    if (from.do === "climb" && rise > 0.6) {
      if (since > 0.25 && speed < 1.2) jump(0.3);
      // A floor up there with nothing under it: he has to jump at its rim before he is beneath it.
      let rim = 0;
      for (let k = 0.1; k < 1.2 && !rim; k += 0.1) if (solid.floor(p[0] + ux * k, t[1] + 0.25, p[2] + uz * k, 0.5, below)) rim = k;
      if (rim > 0.15 && rim < Math.max(0.55, speed * 0.13)) jump(0.3);
    }
    if (idle > 1.1) {
      jump(0.3);
      idle = 0.5;
    }
  }

  /** How long a leap with so much under it is in the air until it comes down so much higher, s; 0 when it does not get there. */
  const flight = (up: number, v: number): number => (up < (v * v) / (2 * G) - 0.06 ? (v + Math.sqrt(v * v - 2 * G * up)) / G : 0.55);

  /** How long to stay on the button: no longer than the jump needs. */
  function aim(t: V3, p: V3, speed: number, what: Hint | undefined): void {
    const far = flat(t, p);
    const up = t[1] - p[1];
    const v = LEGS.jumpTap;
    const top = (v * v) / (2 * G);
    const tap = up < top - 0.12 ? (v + Math.sqrt(v * v - 2 * G * Math.min(up, top))) / G : 0;
    const small = what !== "far" && what !== "wall" && what !== "zip" && what !== "swing" && what !== "hang" && what !== "dive" && tap * Math.max(speed, 3) > far + 0.35;
    jump(small ? 0.012 : 0.4);
  }

  /** In the air: where will this end, and is it the right place? */
  function fly(w: Walker, from: Stop, to: Stop, next: Stop | undefined, dx: number, dz: number, d: number, rise: number): void {
    const { p, v } = w;
    const t = to.p;
    const speed = Math.hypot(v[0], v[2]);
    // From one wall to the other, and on to a bounce: a leap said at a place in the air.
    if (next && LEAPS.has(to.do) && d < 0.75 && Math.abs(rise) < 1.3 && w.pose.time > 0.12) {
      const beside = [
        [1, 0],
        [-1, 0],
        [0, 1],
        [0, -1],
      ].some(([x, z]) => solid.ray([p[0], p[1] + 1, p[2]], [x, 0, z], 0.46, hit));
      if (beside && jump(0.1)) {
        on();
        stick(next.p[0] - p[0], next.p[2] - p[2]);
        return;
      }
    }
    if (from.do === "dive") {
      stick(dx, dz);
      const fall = (v[1] + Math.sqrt(Math.max(0, v[1] * v[1] + 2 * G * Math.max(0, p[1])))) / G;
      const time = w.pose.time;
      if (time > 0.14 && fall > 0.66 + 0.08 * w.pose.flip) hold = 1;
      else if (hold === 1 && fall < 0.6) hold = 2;
      out.down = hold === 1 && fall > 0.5;
      return;
    }
    if (from.do === "wall" && w.pose.time < 0.7) {
      // Towards the wall he wants to run along.
      const l = d || 1;
      const ux = dx / l;
      const uz = dz / l;
      let side = 0;
      let best = 1.9;
      for (const s of [-1, 1])
        if (solid.ray([p[0], p[1] + 1, p[2]], [-uz * s * 0.94 + ux * 0.34, 0, ux * s * 0.94 + uz * 0.34], best, hit)) {
          best = hit.d;
          side = s;
        }
      if (side) {
        stick(ux - uz * side * 0.55, uz + ux * side * 0.55);
        return;
      }
    }
    const s = v[1] * v[1] + 2 * G * -rise;
    const left = s > 0 ? (v[1] + Math.sqrt(s)) / G : 0.25;
    if (from.do === "zip" || from.do === "swing" || from.do === "hang" || rise > 0.4 || left < 0.05) {
      stick(dx, dz);
      return;
    }
    // Somewhat into the place, not on to the rim of it.
    const wx = dx / Math.max(0.1, left);
    const wz = dz / Math.max(0.1, left);
    const want = Math.hypot(wx, wz);
    const ux = speed > 0.3 ? v[0] / speed : wx / (want || 1);
    const uz = speed > 0.3 ? v[2] / speed : wz / (want || 1);
    const over = speed - (wx * ux + wz * uz);
    // Where he comes down if he does nothing: is that as good?
    const lands = (more: number): boolean => floor(p[0] + v[0] * left + ux * more, t[1], p[2] + v[2] * left + uz * more, 0.6);
    const fine = left < 0.12 || (lands(-0.4) && lands(0) && lands(0.3 + left));
    if (over > 0.4 && !fine) {
      const cx = wx - ux * (wx * ux + wz * uz);
      const cz = wz - uz * (wx * ux + wz * uz);
      stick(cx * 1.5 - ux * over, cz * 1.5 - uz * over);
    } else if (want > 0.4) stick(wx, wz);
  }

  function ride(w: Walker, t: V3, d: number, rise: number): void {
    stick(t[0] - w.p[0], t[2] - w.p[2]);
    const s = Math.hypot(w.v[0], w.v[2]);
    const fall = Math.max(0, -rise);
    // Let go where that brings him down at the place, and not from higher than he can roll out of.
    if (w.pose.time > 0.4 && fall < 5 && fall > 0.2 && d < s * (Math.sqrt((w.v[1] * w.v[1] + 2 * G * fall) / (G * G)) + w.v[1] / G) + 0.4) out.down = true;
  }

  function sway(w: Walker, t: V3, dt: number): void {
    swung += dt;
    const dx = t[0] - w.p[0];
    const dz = t[2] - w.p[2];
    const l = Math.hypot(dx, dz) || 1;
    stick(dx, dz);
    const s = (w.v[0] * dx + w.v[2] * dz) / l;
    const k = Math.abs(w.pose.k);
    // On the way up, with the most of it still to come.
    if (s > 1.2 && w.v[1] > 0 && (k > 0.5 || (k > 0.36 && w.v[1] > s * 0.4) || swung > 5)) jump(0.2);
  }

  function along(w: Walker, to: Stop, d: number, rise: number): void {
    const { p, v } = w;
    const dx = to.p[0] - p[0];
    const dz = to.p[2] - p[2];
    const s = Math.hypot(v[0], v[2]) || 1;
    const ahead = (dx * v[0] + dz * v[2]) / s;
    const aside = Math.abs(dx * v[2] - dz * v[0]) / s;
    stick(v[0] + (dx / (d || 1)) * 0.4, v[2] + (dz / (d || 1)) * 0.4);
    if (LEAPS.has(to.do)) {
      if (ahead < 0.25 || w.pose.k > 0.86) {
        const n = line[i + 1];
        if (!jump(0.2)) return;
        on();
        if (n) stick(n.p[0] - p[0], n.p[2] - p[2]);
      }
      return;
    }
    // Off when the leap gets him there: not before, and not when it is too late.
    const up = 5.9;
    const q = up * up - 2 * G * Math.min(rise, 0.9);
    const range = s * 0.95 * ((up + Math.sqrt(Math.max(0, q))) / G);
    if ((aside > 0.9 && ahead < range * 0.8) || (rise > -0.6 && ahead < range * 0.85 && w.pose.k > 0.25) || w.pose.k > 0.86) {
      jump(0.3);
      stick(dx, dz);
    }
  }

  function hang(w: Walker, t: V3, dx: number, dz: number, rise: number): void {
    const fx = Math.sin(w.yaw);
    const fz = Math.cos(w.yaw);
    const side = -dx * fz + dz * fx;
    if (w.line >= 0) {
      // Under a rope: along it, and off where it is over the place.
      stick(dx, dz);
      if (Math.hypot(dx, dz) < 0.35 && rise < -0.1) out.down = true;
      if (idle > 1) {
        jump(0.2);
        idle = 0;
      }
      return;
    }
    if (rise > 1.2) {
      if (Math.abs(side) > 0.55 && idle < 0.9) stick(-fz * side, fx * side);
      else {
        stick(fx, fz);
        if (w.pose.time > 0.35 && idle > 0.4) jump(0.2);
      }
    } else if (Math.abs(side) > 0.6 && Math.abs(dx * fx + dz * fz) < 1.2 && idle < 0.8) stick(-fz * side, fx * side);
    else if (dx * fx + dz * fz < -1) {
      stick(dx, dz);
      if (w.pose.time > 0.25) jump(0.2);
    } else if (w.pose.time > 0.2) out.down = true;
    void t;
  }

  function climb(w: Walker, t: V3, dx: number, dz: number, d: number, rise: number): void {
    const fx = Math.sin(w.yaw);
    const fz = Math.cos(w.yaw);
    const side = -dx * fz + dz * fx;
    const front = dx * fx + dz * fz;
    if (rise > 0.35 || (front > 0.3 && front < 2.6 && rise > -0.9 && !floor(w.p[0], w.p[1], w.p[2], 0.8))) stick(fx + (Math.abs(side) > 0.6 ? -fz * side * 0.4 : 0), fz + (Math.abs(side) > 0.6 ? fx * side * 0.4 : 0));
    else if ((d < 1.7 || front > 0.2 || rise < -4) && (rise < -0.3 || floor(w.p[0], w.p[1], w.p[2], 0.5))) {
      stick(-fx, -fz);
      out.down = true;
    } else {
      stick(dx, dz);
      if (w.pose.time > 0.25) jump(0.25);
    }
    if (idle > 1.4) {
      jump(0.25);
      stick(dx, dz);
      idle = 0;
    }
  }

  function swim(w: Walker, dx: number, dz: number, d: number, rise: number): void {
    stick(dx, dz);
    if (w.pose.move === "under") {
      if (rise > -1) press = 0.05;
      else out.down = true;
      return;
    }
    if (rise > 1 && d < 1.3) jump(0.2);
    if (idle > 1.5) {
      jump(0.2);
      idle = 0.4;
    }
  }

  return {
    get at() {
      return i - own;
    },
    get done() {
      return i >= line.length;
    },
    hands,
  };
}

export type RunFrame = { t: number; p: V3; v: V3; yaw: number; at: number; pose: Walker["pose"] };

export type RunResult = {
  ok: boolean;
  /** To the bell, or until he gave up, s. */
  seconds: number;
  gates: number;
  coins: number;
  /** What he did, and how often. */
  moves: Partial<Record<Move, number>>;
  /** How many moves flowed into one another at the most. */
  flow: number;
  /** When it went wrong: what, after which point of the line, where he is now, and where he left the ground. */
  lost: { why: string; point: number; p: V3; move: Move; from: V3 } | null;
};

/** Rules and robot measure a gate and a coin alike (sim/life/runs.ts, coins.ts). */
const BODY = { gate: 0.45, coin: 1.1, low: 0.2, high: 1.7 } as const;

/** Runs it from the post to the bell. `each` sees him `rate` times a second. */
export function runRoute(route: Route, solid: Solid, opts: { water?: (x: number, z: number) => number; rate?: number; each?: (f: RunFrame) => void; hear?: (e: RideEvent, t: number) => void } = {}): RunResult {
  const w = createWalker({ solid, water: opts.water ?? (() => 0) });
  w.place([route.start[0], route.start[1], route.start[2]], route.start[3]);
  const bot = createRunner(route, solid);
  const dt = 1 / 120;
  const every = Math.max(1, Math.round(120 / (opts.rate ?? 30)));
  const left = new Set(route.coins.map((_, k) => k));
  const moves: RunResult["moves"] = {};
  const events: RideEvent[] = [];
  let gate = 0;
  let flow = 0;
  let was: Move | null = null;
  let point = 0;
  let since = 0;
  let from: V3 = [...w.p] as V3;
  let low = 0;
  const end = (n: number, ok: boolean, why = ""): RunResult => ({
    ok,
    seconds: n * dt,
    gates: gate,
    coins: route.coins.length - left.size,
    moves,
    flow,
    lost: ok ? null : { why, point: Math.min(point, route.line.length) - 1, p: [...w.p] as V3, move: w.pose.move, from },
  });
  const far = route.line.reduce((s, q, k) => s + (k ? Math.hypot(...q.p.map((c, a) => c - route.line[k - 1].p[a])) : 0), 0);
  const most = Math.ceil((30 + far / 1.2) / dt);
  for (let n = 0; n <= most; n++) {
    if (n % every === 0) opts.each?.({ t: n * dt, p: w.p, v: w.v, yaw: w.yaw, at: bot.at, pose: w.pose });
    events.length = 0;
    w.step(bot.hands(w, dt), dt, events);
    for (const e of events) opts.hear?.(e, n * dt);
    const m = w.pose.move;
    if (m !== was) {
      moves[m] = (moves[m] ?? 0) + 1;
      if (m === "air") from = [...w.p] as V3;
      was = m;
    }
    flow = Math.max(flow, w.flow);
    const near = (q: readonly number[]): number => Math.hypot(w.p[0] - q[0], Math.max(w.p[1] + BODY.low, Math.min(w.p[1] + BODY.high, q[1])) - q[1], w.p[2] - q[2]);
    const g = route.gates[gate];
    if (g && near(g) < g[3] + BODY.gate) gate++;
    for (const k of left) if (near(route.coins[k]) < BODY.coin) left.delete(k);
    if (gate >= route.gates.length && route.gates.length) return end(n + 1, true);

    since += dt;
    if (bot.at !== point) {
      point = bot.at;
      since = 0;
      low = 0;
    }
    if (w.out) return end(n, false, "fell too far");
    if (m === "tumble" && w.pose.time > 1) return end(n, false, "fell hard");
    // Well under where he should be, and not on the way back.
    const a = route.line[Math.max(0, Math.min(point, route.line.length) - 1)]?.p ?? from;
    const b = route.line[Math.min(point, route.line.length - 1)]?.p ?? a;
    if (m !== "air" && m !== "under" && w.p[1] < Math.min(a[1], b[1]) - 2.4) low += dt;
    else low = Math.max(0, low - dt);
    if (low > 2.5) return end(n, false, "fell down");
    if (since > 9 + (Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]) / 1.3)) return end(n, false, gate < route.gates.length && point >= route.line.length - 1 ? "missed a gate" : "is stuck");
    if (bot.done && since > 3) return end(n, false, "missed a gate");
  }
  return end(most, false, "took too long");
}

/** What the robot's time makes of the medals, to half a second. */
export const medalsFrom = (seconds: number): { gold: number; silver: number; bronze: number } => {
  const half = (s: number): number => Math.ceil(s * 2) / 2;
  return { gold: half(seconds * 1.12), silver: half(seconds * 1.45), bronze: half(seconds * 2.2) };
};
