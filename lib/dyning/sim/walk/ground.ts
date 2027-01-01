/**
 * On his feet: from standing to sprinting, on his knees, sliding, and
 * getting over a bad landing.
 *
 * Where his feet are is b.under.h, exact; `p` glides over it, so a flight
 * of stairs is a slope to everybody who looks at him and only his feet
 * take the steps.
 */
import { LEGS, strideAt } from "../../content/legs";
import { climbOver, letDown } from "./hands";
import { jump } from "./air";
import { BANK, BODY_LOW, clamp, face, FEEL, flowed, go, mix, near1, ramp, shove, smooth, sole, speedOf, striding, toward, wrap, type Body } from "./body";
import { BODY, makePush, makeUnder } from "./near";

const next = makeUnder();
const shins = makePush();

/** Makes himself as low as he wants to be, or has to be. */
function stoop(b: Body, at: number): void {
  const { near, p, dt } = b;
  const over = near.roof(p[0], at, p[2], 0.26, 1.95);
  const soon = b.len > 0.05 ? near.roof(p[0] + b.dx * 0.42, at, p[2] + b.dz * 0.42, 0.22, 1.95) : Infinity;
  let want: number = b.hands.down ? LEGS.crouched : b.under.steep > LEGS.steep ? 1.4 : LEGS.tall;
  // A lintel at the height of his forehead: he ducks by himself. Under a table he only gets when he means to.
  if (soon < LEGS.tall + 0.06 && soon > 1.28) want = Math.min(want, soon - 0.05);
  if (over < LEGS.tall + 0.05) want = Math.min(want, Math.max(LEGS.crouched, over - 0.05));
  b.tall = toward(b.tall, want, (want < b.tall ? 7.5 : 5) * dt);
  if (over < b.tall + 0.02) b.tall = Math.max(LEGS.crouched, Math.min(b.tall, over - 0.02));
}

/** He goes up this on all fours. */
const crawls = (b: Body, steep: number): boolean => b.wind > 0 && b.len > 0.3 && steep < BANK.most;

/** How fast he would like to be going, m/s. */
function wish(b: Body): number {
  const { len } = b;
  let top: number;
  if (b.hands.run && b.tall > 1.6) top = mix(LEGS.run, LEGS.sprint, smooth(ramp(FEEL.windUp, FEEL.windUp + 0.45, b.straight))) * Math.max(0.72, len);
  else top = len < 0.55 ? Math.max(0.45, (len / 0.55) * LEGS.walk) : mix(LEGS.walk, LEGS.jog, (len - 0.55) / 0.45);
  // Up is slower, down is no faster than he can run.
  top *= 1 - 0.3 * clamp(b.slope, 0, 1) + 0.05 * clamp(-b.slope, 0, 0.6);
  const low = ramp(1.7, LEGS.crouched + 0.1, b.tall);
  if (low > 0) top = mix(top, Math.min(top, 1.55), low);
  top *= 1 - 0.62 * ramp(0.3, 1.15, b.depth);
  if (b.carry) top *= LEGS.carrying;
  // Up a bank with hands and feet: so fast along it, whichever way one looks at it.
  if (b.under.steep > LEGS.steep && b.slope > 0.5) top = Math.min(top, BANK.pace / Math.hypot(1, b.under.steep));
  return top;
}

/** The legs' own part of a step: changes his speed and which way he faces. */
function legs(b: Body): void {
  const { v, dt } = b;
  const was = speedOf(b);
  if (b.plant > 0) {
    // One foot set down hard, the body swings round over it.
    b.plant -= dt;
    b.k = clamp(1 - b.plant / 0.26, 0, 1);
    const s = Math.max(0, was - 40 * dt);
    if (was > 1e-4) {
      v[0] *= s / was;
      v[2] *= s / was;
    }
    if (b.len > 0.04) face(b, b.dx, b.dz, 14.5);
    if (b.plant <= 0) {
      b.k = 0;
      if (b.len > 0.04) {
        v[0] = Math.sin(b.yaw) * 2.6;
        v[2] = Math.cos(b.yaw) * 2.6;
      }
    }
    return;
  }
  if (b.len < 0.04) {
    const s = Math.max(0, was - FEEL.brake * dt);
    if (was > 1e-6) {
      v[0] *= s / was;
      v[2] *= s / was;
    }
    b.straight = s < 1 ? 0 : b.straight;
    return;
  }
  let way = was > 0.35 ? Math.atan2(v[0], v[2]) : b.yaw;
  const off = wrap(Math.atan2(b.dx, b.dz) - way);
  if (Math.abs(off) > 2.25 && was > 5) {
    b.plant = 0.26;
    b.straight = 0;
    return;
  }
  const rate = was < LEGS.walk ? FEEL.spin : was < LEGS.jog ? mix(FEEL.spin, FEEL.bendJog, ramp(LEGS.walk, LEGS.jog, was)) : was < LEGS.run ? mix(FEEL.bendJog, FEEL.bendRun, ramp(LEGS.jog, LEGS.run, was)) : mix(FEEL.bendRun, FEEL.bendSprint, ramp(LEGS.run, LEGS.sprint, was));
  const turned = clamp(off, -rate * dt, rate * dt);
  way += turned;
  const rest = Math.abs(off - turned);
  let want = wish(b);
  if (was < LEGS.walk) want *= rest > 1.2 ? 0.12 : 1 - 0.8 * ramp(0.15, 1.2, rest);
  else want *= 1 - 0.45 * ramp(0.3, 1.6, rest);
  let s = was;
  if (s < want) {
    const a = s < LEGS.jog ? FEEL.push : s < LEGS.run ? FEEL.pushRun : FEEL.pushSprint;
    s = Math.min(want, s + a * (1 - 0.5 * ramp(0.4, 1.1, b.depth)) * dt);
  } else s = Math.max(want, s - (b.under.steep > LEGS.steep ? 19 : b.hands.run ? 8 : 10) * dt);
  v[0] = Math.sin(way) * s;
  v[2] = Math.cos(way) * s;
  b.yaw = wrap(way);
  if (!b.hands.run) b.straight = 0;
  else if (s > LEGS.run * 0.82 && Math.abs(turned) < 1.6 * dt) b.straight += dt;
  else b.straight = Math.max(0, b.straight - 1.5 * dt);
}

/**
 * Over a rim or out of the air he may have come to stand closer to something
 * than he could have walked: no higher than a step, and no room on top of it.
 * From there he goes away from it or along it, on the floor he is on, or he
 * would be held there. False when it is not that.
 */
function pastIt(b: Body, at: number, down: number, low: number, least: number, ox: number, oz: number): boolean {
  const { near, p, v } = b;
  if (!near.push(ox, at, oz, 0.06, LEGS.step + 0.03, BODY.foot, shins)) return false;
  const { depth } = shins;
  const l = Math.hypot(shins.n[0], shins.n[2]) || 1;
  const nx = shins.n[0] / l;
  const nz = shins.n[2] / l;
  const into = Math.min(0, (p[0] - ox) * nx + (p[2] - oz) * nz);
  const fast = Math.min(0, v[0] * nx + v[2] * nz);
  p[0] -= nx * into;
  p[2] -= nz * into;
  v[0] -= nx * fast;
  v[2] -= nz * fast;
  // Where there is one on two sides of him: along the one is not into the other.
  if (near.push(p[0], at, p[2], 0.06, LEGS.step + 0.03, BODY.foot, shins) && shins.depth > depth + 1e-6) return false;
  return near.under(p[0], at, p[2], BODY.foot, 0.06, down, b.under) && near.roof(p[0], b.under.h, p[2], 0.24, 1.2, low) >= least;
}

/**
 * Where his feet are after he has been moved: on what is there, or in the
 * air. True while there is something to stand on.
 */
function settle(b: Body, at: number, down: number, rate: number, ox: number, oz: number): boolean {
  const { near, p, v, dt } = b;
  if (!near.under(p[0], at, p[2], BODY.foot, LEGS.step + 0.03, down, b.under)) {
    leave(b);
    return false;
  }
  // On into where there is no room for him, not even on his knees: he does not go. Out of it he may. What he could step
  // on or come down from is no ceiling: else he would never get down from a box again that he sits on under an awning. Rolling or sliding, he cannot step.
  if (b.under.h > at + 0.06 || b.tall < 1.4) {
    const low = b.move === "ground" ? Math.max(LEGS.step, down) + 0.04 : 0.3;
    const room = near.roof(p[0], b.under.h, p[2], 0.24, 1.2, low);
    const least = room < LEGS.crouched - 0.02 ? Math.min(LEGS.crouched - 0.02, near.roof(ox, at, oz, 0.24, 1.2, low) - 1e-4) : 0;
    if (room < least && near.under(ox, at, oz, BODY.foot, 0.06, down, next) && !pastIt(b, at, down, low, least, ox, oz)) {
      p[0] = ox;
      p[2] = oz;
      v[0] = v[2] = 0;
      near.under(ox, at, oz, BODY.foot, 0.06, down, b.under);
    }
  }
  const h = b.under.h;
  const s = speedOf(b);
  let want = h;
  let slope = 0;
  if (s > 0.35) {
    const ux = v[0] / s;
    const uz = v[2] / s;
    let sum = h;
    let n = 1;
    let a = h;
    let z = h;
    let la = 0;
    let lz = 0;
    for (let k = -2; k <= 2; k++) {
      if (!k) continue;
      const y = near.height(p[0] + ux * k * 0.15, h, p[2] + uz * k * 0.15, 0.1, 0.5, 0.5);
      if (y === -Infinity) continue;
      sum += y;
      n++;
      if (k < 0 && !lz) {
        z = y;
        lz = k * 0.15;
      }
      if (k > 0) {
        a = y;
        la = k * 0.15;
      }
    }
    want = sum / n;
    slope = la - lz > 0.1 ? (a - z) / (la - lz) : 0;
  } else {
    const n = b.under.n;
    slope = clamp(-(n[0] * Math.sin(b.yaw) + n[2] * Math.cos(b.yaw)) / Math.max(0.3, n[1]), -2, 2);
  }
  b.slope = near1(b.slope, clamp(slope, -2.5, 2.5), 11, dt);
  // A spring that does not swing, about the way the ground itself goes up under him.
  const was = p[1];
  const w = rate * 1.25;
  const e = Math.exp(-w * dt);
  const run = b.slope * s;
  const j = (b.lifts - run + w * (was - want)) * dt;
  p[1] = want + (was - want + j) * e + run * dt * (1 - e);
  b.lifts = run + (b.lifts - run - w * j) * e;
  // Never so far from it that his legs could not reach.
  const off = p[1] - h;
  if (off < -0.34) p[1] = Math.max(p[1], Math.min(h - 0.34, was + 4 * dt));
  else if (off > 0.34) p[1] = Math.min(p[1], Math.max(h + 0.34, was - 7 * dt));
  v[1] = 0;
  b.from = h;
  b.top = p[1];
  return true;
}

/** There is nothing under him any more. */
export function leave(b: Body): void {
  b.grace = FEEL.grace;
  b.from = b.under.h;
  b.top = b.p[1];
  for (let i = 0; i < 3; i++) b.off[i] = b.p[i];
  b.pace = speedOf(b);
  b.jumped = false;
  b.lift = 0;
  b.v[1] = clamp(b.lifts, -4, 5.5);
  b.insist = 0;
  b.plant = 0;
  b.dive = false;
  b.over = 0;
  go(b, "air");
}

/** A bank too steep to walk up is a wall that begins at his feet: takes the part of his speed that goes into it. */
function bank(b: Body, at: number): boolean {
  const { near, p, v, dt } = b;
  let any = false;
  for (let i = 0; i < 2; i++) {
    const x = p[0] + v[0] * dt;
    const z = p[2] + v[2] * dt;
    if (!near.under(x, at, z, BODY.foot, LEGS.step + 0.03, 0.5, next) || next.steep <= LEGS.steep || next.h <= at + 1e-3) break;
    const l = Math.hypot(next.n[0], next.n[2]) || 1;
    const nx = next.n[0] / l;
    const nz = next.n[2] / l;
    if (near.height(p[0] - nx * 0.35, at, p[2] - nz * 0.35, 0.05, 1.4, 0.2) - at < LEGS.step + 0.02) break;
    const into = i ? -1 : v[0] * nx + v[2] * nz;
    if (into >= 0) break;
    any = true;
    if (b.move === "ground" && crawls(b, next.steep)) {
      // With hands and feet, then: only as fast as they take him up.
      const over = into + (BANK.pace * 1.5) / Math.hypot(1, next.steep);
      if (over < 0) {
        v[0] -= nx * over;
        v[2] -= nz * over;
      }
      break;
    }
    if (i) v[0] = v[2] = 0;
    else {
      v[0] -= nx * into;
      v[2] -= nz * into;
    }
  }
  return any;
}

export function groundStep(b: Body): void {
  const { near, p, v, dt } = b;
  const at = b.under.h;
  stoop(b, at);
  if (b.asked > 0 && jump(b)) return;
  const fast = speedOf(b);
  if (b.hands.down && b.downFor < 0.25 && fast > 4.3 && !b.carry && b.depth < 0.35) {
    slide(b);
    return;
  }
  if (b.len > 0.3 && !b.carry && b.lines.count() > 0 && b.lines.climbOn(b)) return;
  legs(b);
  let s = speedOf(b);
  if (b.len > 0.4 && s > 2.4 && !b.carry && b.plant <= 0 && b.tall > 1.5 && climbOver(b)) return;

  const x = p[0];
  const z = p[2];
  if (s <= 1e-4) shove(b, 0, 0, at, BODY_LOW, b.tall, false);
  else {
    let mx = v[0] * dt;
    let mz = v[2] * dt;
    if (bank(b, at)) {
      mx = v[0] * dt;
      mz = v[2] * dt;
    }
    // At the edge of a roof: strolling he stops, and so he does when nobody holds the stick any more.
    s = speedOf(b);
    if ((s < 2.1 || b.len < 0.04 || b.hands.down) && s < 6 && s > 1e-4) {
      const l = s || 1;
      if (near.height(p[0] + mx + (v[0] / l) * 0.02, at, p[2] + mz + (v[2] / l) * 0.02, BODY.foot, LEGS.step + 0.03, FEEL.brink) === -Infinity && !b.lines.under(b, p[0] + mx, at, p[2] + mz)) {
        b.insist += b.len > 0.04 ? dt : 0;
        if (b.hands.down && b.insist > 0.12 && !b.carry && letDown(b)) return;
        if (b.insist < FEEL.insist || b.hands.down || b.len < 0.04) {
          v[0] = v[2] = 0;
          mx = mz = 0;
        }
      } else b.insist = Math.max(0, b.insist - dt * 0.5);
    }
    shove(b, mx, mz, at, BODY_LOW, b.tall, false);
    // What he really got on, not what he tried: against a wall his feet stand still.
    const got = Math.hypot(p[0] - x, p[2] - z);
    const tried = Math.hypot(mx, mz);
    if (tried > 1e-6 && got < tried * 0.98) {
      const now = Math.min(speedOf(b), got / dt);
      const q = speedOf(b);
      if (q > 1e-6) {
        v[0] *= now / q;
        v[2] *= now / q;
      }
    }
    striding(b, got, strideAt(s), clamp(s / LEGS.sprint, 0.1, 1), sole(b));
  }
  if (!settle(b, at, 0.5, 21, x, z)) return;
  if (b.under.steep > LEGS.steep) {
    const n = b.under.n;
    const up = -(b.dx * n[0] + b.dz * n[2]) / (Math.hypot(n[0], n[2]) || 1);
    if (up > 0.2 && crawls(b, b.under.steep)) b.wind -= dt * (1 + 0.5 * (b.under.steep - LEGS.steep));
    else if (b.stuck <= 0 && (b.steepFor += dt) > 0.09) slip(b);
  } else b.wind = Math.min(BANK.breath, b.wind + 2 * dt);
  if (b.under.steep <= LEGS.steep) b.steepFor = Math.max(0, b.steepFor - 2 * dt);
  // Nothing has flowed for a while, or he stands: that chain is over.
  if (speedOf(b) < 1 && b.time > 0.3) b.flow = 0;
}

// ---------------------------------------------------------------- sliding

/** Down on one hip, on purpose. */
export function slide(b: Body): void {
  const s = speedOf(b);
  const to = Math.max(s, Math.min(s * 1.1, 8.8));
  b.v[0] *= to / s;
  b.v[2] *= to / s;
  go(b, "slide");
  b.hop = false;
  b.plant = 0;
  b.tell.push({ k: "slide", on: b.under.fabric });
  flowed(b);
}

/** Too steep to stand: nobody asked him. */
function slip(b: Body): void {
  go(b, "slide");
  b.hop = true;
  b.tell.push({ k: "slide", on: b.under.fabric });
}

export function slideStep(b: Body): void {
  const { v, p, dt, near } = b;
  const at = b.under.h;
  if (b.asked > 0 && b.time > 0.08 && jump(b)) return;
  const over = near.roof(p[0], at, p[2], 0.24, 1.95);
  b.tall = toward(b.tall, b.hop ? 1.5 : LEGS.crouched, 8 * dt);
  if (over < b.tall + 0.03) b.tall = Math.max(LEGS.crouched, over - 0.03);
  const n = b.under.n;
  const c = Math.max(0.35, n[1]);
  // Down the slope with the world's pull, held back by the seat of his trousers.
  v[0] += LEGS.gravity * n[0] * c * dt;
  v[2] += LEGS.gravity * n[2] * c * dt;
  let s = speedOf(b);
  if (s > 1e-5) {
    const rub = Math.min(s, (b.hop ? 0.34 : 0.3) * LEGS.gravity * c * c * dt);
    v[0] -= (v[0] / s) * rub;
    v[2] -= (v[2] / s) * rub;
    // A shoulder into it: across, never back.
    s = speedOf(b);
    if (b.len > 0.1 && s > 0.5) {
      const rx = -v[2] / s;
      const rz = v[0] / s;
      const by = clamp(b.dx * rx + b.dz * rz, -1, 1) * b.len * 9.5 * dt;
      v[0] += rx * by;
      v[2] += rz * by;
    }
    s = speedOf(b);
    if (s > 13) {
      v[0] *= 13 / s;
      v[2] *= 13 / s;
    }
    if (s > 0.6) face(b, v[0], v[2], 12);
  }
  const x = p[0];
  const z = p[2];
  bank(b, at);
  shove(b, v[0] * dt, v[2] * dt, at, BODY_LOW, b.tall, false);
  b.stride += Math.hypot(p[0] - x, p[2] - z) / 3.3;
  if (!settle(b, at, 0.5 + s * dt * 2.5, 30, x, z)) return;
  s = speedOf(b);
  b.k = b.hop ? 0 : clamp(b.time / 0.9, 0, 1);
  if (b.hop) {
    // Where it is flat enough again he gets up. Wedged between two banks he may try to walk.
    if (b.under.steep < LEGS.steep * 0.92 && b.time > 0.05) go(b, "ground");
    else if (s < 0.4 && b.time > 0.3) {
      b.stuck = 0.8;
      go(b, "ground");
    }
    return;
  }
  const down = b.slope < -0.18;
  if (b.under.steep > LEGS.steep) b.hop = true;
  else if (s < 2 || (b.time > 0.9 && !down) || (b.time > 0.3 && !b.hands.down && over > LEGS.tall)) go(b, "ground");
}

// ---------------------------------------------------------------- coming down too hard

/** Down on both feet with nowhere to go. */
export function landStep(b: Body): void {
  const { v, dt } = b;
  const at = b.under.h;
  b.k = clamp(b.time / 0.45, 0, 1);
  const s = speedOf(b);
  if (s > 0) {
    const to = Math.max(0, s - 26 * dt) / s;
    v[0] *= to;
    v[2] *= to;
  }
  b.tall = toward(b.tall, b.k < 0.35 ? 1.2 : LEGS.tall, 5 * dt);
  const x = b.p[0];
  const z = b.p[2];
  bank(b, at);
  shove(b, v[0] * dt, v[2] * dt, at, BODY_LOW, b.tall, false);
  if (!settle(b, at, 0.5, 26, x, z)) return;
  if (b.k >= 1) go(b, "ground");
}

export const ROLL = 0.58;
/** Down and over the shoulder, and on. */
export function rollStep(b: Body): void {
  const { v, dt } = b;
  const at = b.under.h;
  b.k = clamp(b.time / ROLL, 0, 1);
  if (b.k > 0.62 && b.asked > 0 && jump(b)) return;
  let s = speedOf(b);
  const want = clamp(b.pace * 0.92, 3.4, LEGS.sprint);
  if (s < 0.01) {
    v[0] = Math.sin(b.yaw) * 0.02;
    v[2] = Math.cos(b.yaw) * 0.02;
    s = 0.02;
  }
  const to = toward(s, want, 18 * dt) / s;
  v[0] *= to;
  v[2] *= to;
  if (b.len > 0.2) {
    const way = Math.atan2(v[0], v[2]);
    const off = wrap(Math.atan2(b.dx, b.dz) - way);
    if (Math.abs(off) < 2) {
      const a = way + clamp(off, -2.4 * dt, 2.4 * dt);
      const q = speedOf(b);
      v[0] = Math.sin(a) * q;
      v[2] = Math.cos(a) * q;
      b.yaw = wrap(a);
    }
  }
  b.tall = toward(b.tall, b.k < 0.7 ? LEGS.crouched : LEGS.tall, 8 * dt);
  const over = b.near.roof(b.p[0], at, b.p[2], 0.24, 1.95);
  if (over < b.tall + 0.03) b.tall = Math.max(LEGS.crouched, over - 0.03);
  const x = b.p[0];
  const z = b.p[2];
  bank(b, at);
  shove(b, v[0] * dt, v[2] * dt, at, BODY_LOW, b.tall, false);
  if (!settle(b, at, 0.5, 26, x, z)) return;
  if (b.k >= 1) go(b, "ground");
}

export const TUMBLE = 1.75;
/** Everything at once, and then a look at the sky. */
export function tumbleStep(b: Body): void {
  const { v, dt } = b;
  const at = b.under.h;
  b.k = clamp(b.time / TUMBLE, 0, b.out ? 0.6 : 1);
  const s = speedOf(b);
  if (s > 0) {
    const to = Math.max(0, s - 9 * dt) / s;
    v[0] *= to;
    v[2] *= to;
  }
  b.tall = toward(b.tall, b.k < 0.75 ? LEGS.crouched : LEGS.tall, 4 * dt);
  const over = b.near.roof(b.p[0], at, b.p[2], 0.24, 1.95);
  if (over < b.tall + 0.03) b.tall = Math.max(LEGS.crouched, over - 0.03);
  const x = b.p[0];
  const z = b.p[2];
  bank(b, at);
  shove(b, v[0] * dt, v[2] * dt, at, BODY_LOW, b.tall, false);
  if (!settle(b, at, 0.5, 26, x, z)) return;
  if (b.k >= 1) go(b, "ground");
}

/** Which way he would like to go up or over something: the stick, or the way he faces. */
export function aim(b: Body, out: { x: number; z: number }): void {
  if (b.len > 0.1) {
    out.x = b.dx;
    out.z = b.dz;
  } else {
    out.x = Math.sin(b.yaw);
    out.z = Math.cos(b.yaw);
  }
}
