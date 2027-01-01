/**
 * Off the ground: how he gets there, what he can still do about it, and
 * how he comes down.
 *
 * A jump begins with the same push every time; holding on lets the legs
 * go on pushing for a quarter of a second more, and that is the difference
 * between a hop and a leap. What nobody is meant to see: before he leaves
 * the ground he looks where this will end, and if two or three degrees or
 * a tenth more speed is the difference between the far roof and the lane,
 * he takes them.
 */
import { LEGS } from "../../content/legs";
import { FACE } from "../../land/format";
import { makeTouch, normalOf } from "../../land/solid";
import type { V3 } from "../../types";
import { aim } from "./ground";
import { catchEdge, goUp } from "./hands";
import { catchWall, kickOff, nearWall } from "./walls";
import { splash } from "./water";
import { AIR_LOW, clamp, face, FEEL, FLOAT, flowed, go, HIPS, LIFT, mix, near1, ramp, shove, sole, speedOf, TAU, toward, type Body } from "./body";
import { BODY, makeEdge } from "./near";

const way = { x: 0, z: 0 };
const below = makeTouch();
const rim = makeEdge();

/** Somebody pressed jump, and he can. Up on to something if there is something, else off the ground. */
export function jump(b: Body): boolean {
  if (!b.carry && goUp(b)) return true;
  // Under a table there is no jumping.
  if (b.near.roof(b.p[0], b.under.h, b.p[2], 0.26, 1.95) < 1.32) {
    b.asked = 0;
    return false;
  }
  leap(b);
  return true;
}

/** Off the ground with both legs. */
export function leap(b: Body): void {
  const { v } = b;
  const k = b.carry ? Math.sqrt(0.8) : 1;
  const s = speedOf(b);
  if (b.len > 0.1 && s < 3.2) {
    // From standing: where the stick says.
    const to = Math.max(s, (b.carry ? 2.6 : 3.2) * Math.min(1, b.len * 1.3));
    v[0] = b.dx * to;
    v[2] = b.dz * to;
    face(b, b.dx, b.dz);
  }
  const on = sole(b);
  v[1] = LEGS.jumpTap * k + clamp(b.lifts, 0, 3.2);
  b.lift = LIFT * k;
  b.from = Math.max(b.under.h, b.p[1] - 0.4);
  b.top = b.p[1];
  for (let i = 0; i < 3; i++) b.off[i] = b.p[i];
  b.pace = speedOf(b);
  b.jumped = true;
  b.asked = 0;
  b.grace = 0;
  b.insist = 0;
  b.plant = 0;
  b.dive = false;
  b.over = 0;
  b.flip = 0;
  b.spin = 0;
  go(b, "air");
  if (!b.carry) bend(b);
  b.tell.push({ k: "leap", on, wall: false });
}

/** Forward speeds and small angles that are tried, the least first. */
const BENDS: readonly (readonly [turn: number, more: number])[] = [
  [0, 1.06], [0.05, 1], [-0.05, 1], [0, 1.12], [0.05, 1.06], [-0.05, 1.06], [0.1, 1.03], [-0.1, 1.03], [0.14, 1.05], [-0.14, 1.05], [0.1, 1.12], [-0.1, 1.12], [0.14, 1.12], [-0.14, 1.12],
];

/** The help nobody sees. */
function bend(b: Body): void {
  const { v, p, ahead } = b;
  const s = speedOf(b);
  if (s < 2.4 || b.len < 0.3) return;
  const ux = v[0] / s;
  const uz = v[2] / s;
  // Only if there is a gap at all: level ground in front needs no help.
  if (b.near.height(p[0] + ux * 1.1, b.from, p[2] + uz * 1.1, 0.15, 0.5, 0.6) > -Infinity && b.lines.count() === 0) return;
  const far = s * 0.95;
  ahead.look(Math.min(p[0], p[0] + ux * far) - 1.2, b.from - 2.6, Math.min(p[2], p[2] + uz * far) - 1.2, Math.max(p[0], p[0] + ux * far) + 1.2, b.from + 4.2, Math.max(p[2], p[2] + uz * far) + 1.2);
  let best = outcome(b, v[0], v[2]);
  if (best >= 2) return;
  let bx = v[0];
  let bz = v[2];
  for (const [turn, more] of BENDS) {
    const c = Math.cos(turn) * more;
    const n = Math.sin(turn) * more;
    const x = v[0] * c + v[2] * n;
    const z = v[2] * c - v[0] * n;
    const w = outcome(b, x, z);
    if (w <= best + 0.2) continue;
    best = w;
    bx = x;
    bz = z;
    if (w >= 2) break;
  }
  v[0] = bx;
  v[2] = bz;
}

/** How good it is to jump like this: 2 lands on something, about 1.5 the hands get there, 0 falls. */
function outcome(b: Body, vx: number, vz: number): number {
  const { p, ahead } = b;
  const dt = 0.05;
  let x = p[0];
  let y = p[1];
  let z = p[2];
  let up = b.v[1];
  let push = b.lift;
  const s = Math.hypot(vx, vz);
  for (let i = 0; i < 20; i++) {
    const was = y;
    const g = push > 0 ? FLOAT : LEGS.gravity;
    y += up * dt - 0.5 * g * dt * dt;
    push -= dt;
    up -= g * dt;
    x += vx * dt;
    z += vz * dt;
    if (i > 1 && b.lines.meets(b, x, y, z)) return 1.8;
    if (up > 0.5) continue;
    const h = ahead.height(x, y, z, BODY.foot - 0.04, 0.3, Math.max(0.02, was - y));
    if (h > -Infinity) return h > b.from - 1.3 ? 2 : 0.2;
    if (!ahead.fits(x, y, z, 1.6, 0.5)) {
      if (ahead.edge(x - (vx / s) * 0.25, y, z - (vz / s) * 0.25, vx / s, vz / s, 0.2, Math.min(2.2, b.from + LEGS.reach - y), 0.95, 1, rim, 0.5)) return 1.5;
      return 0;
    }
  }
  return 0;
}

/** A little steering, never a turn. */
function steer(b: Body): void {
  const { v, dt } = b;
  if (b.len < 0.05) {
    // Hands off: he keeps his line, with hardly anything lost.
    return;
  }
  const most = Math.max(b.pace, 3.4) * Math.min(1, b.len * 1.2);
  let ax = b.dx * most - v[0];
  let az = b.dz * most - v[2];
  const s = speedOf(b);
  if (s > 0.5) {
    // Never faster than he left, and slower only when he pulls back.
    const ux = v[0] / s;
    const uz = v[2] / s;
    const f = ax * ux + az * uz;
    if (f < 0 && b.dx * ux + b.dz * uz > 0.35) {
      ax -= ux * f;
      az -= uz * f;
    }
  }
  if (b.loose > 0) {
    // Off a wall: not back to it yet.
    const into = ax * b.kicked.x + az * b.kicked.z;
    if (into < 0) {
      ax -= b.kicked.x * into;
      az -= b.kicked.z * into;
    }
  }
  const l = Math.hypot(ax, az);
  if (l < 1e-6) return;
  const by = Math.min(l, FEEL.air * dt);
  v[0] += (ax / l) * by;
  v[2] += (az / l) * by;
}

export function airStep(b: Body): void {
  const { near, p, v, dt } = b;
  if (b.asked > 0 && b.grace > 0) {
    // A moment too late, and nobody will ever know. His feet were there a tenth of a second ago.
    b.under.h = Math.max(b.p[1], b.from - 0.12);
    if (jump(b)) return;
  }
  if (b.lift > 0 && b.hands.jump) {
    b.lift -= dt;
    v[1] -= FLOAT * dt;
  } else {
    b.lift = 0;
    v[1] -= LEGS.gravity * dt;
  }
  if (v[1] < -34) v[1] = -34;
  b.tall = toward(b.tall, LEGS.tall, 4 * dt);
  tuck(b);
  steer(b);

  const was = p[1];
  p[1] += v[1] * dt;
  b.top = Math.max(b.top, p[1]);
  shove(b, v[0] * dt, v[2] * dt, p[1], AIR_LOW, b.tall, true);

  // Under water before anything else: it takes him whatever is below.
  if (b.sea > p[1] + keel(b) && splash(b)) return;

  // Feet.
  const ground = near.mesh.ground(p[0], p[2]);
  if (v[1] <= 0.6 || (ground > p[1] && uphill(b))) {
    const up = Math.max(AIR_LOW, was - p[1] + 0.05);
    if (near.under(p[0], p[1], p[2], BODY.foot, up, 0.015, b.under)) {
      touchDown(b);
      return;
    }
  }

  // Hands.
  if (!b.carry && !b.dive && b.lock <= 0 && !b.trips) {
    if ((b.lines.count() > 0 || near.trees.n > 0) && b.lines.grab(b)) return;
    aim(b, way);
    if (catchEdge(b, way.x, way.z)) return;
  }
  // A wall beside him, or right in front.
  if (!b.carry && !b.dive && !b.trips) {
    if (b.asked > 0 && nearWall(b) && kickOff(b)) return;
    if (catchWall(b)) return;
  }
  if (speedOf(b) > 1 && !b.dive) face(b, v[0], v[2], 7);
  wedged(b, was);
}

/** How far over `p` the lowest of him is, m: rolled up, or lying flat on the air, he comes to the water later than his feet would. */
const keel = (b: Body): number => (b.dive ? Math.max(0, HIPS - mix(0.25 + 0.85 * Math.abs(Math.cos(b.flip)), 0.5, clamp(b.k, 0, 1))) : 0);

const lie: V3 = [0, 1, 0];
/** On his way up, but the hill comes up faster. */
function uphill(b: Body): boolean {
  normalOf(b.near.mesh.ground, b.p[0], b.p[2], lie);
  return b.v[0] * lie[0] + b.v[1] * lie[1] + b.v[2] * lie[2] < 0;
}

/** Between two things he does not fit between: he stands on them, for all it matters. */
function wedged(b: Body, was: number): void {
  if (b.v[1] < -1.2 && b.p[1] > was + b.v[1] * b.dt * 0.3) b.stuck += b.dt;
  else if (b.stuck > 0) b.stuck = Math.max(0, b.stuck - b.dt * 2);
  if (b.stuck < 0.06) return;
  b.stuck = 0;
  b.v[1] = 0;
  b.grace = FEEL.grace;
  b.from = b.p[1];
  b.top = b.p[1];
}

/** Down: soft, over the shoulder, or badly. */
export function touchDown(b: Body): void {
  const { v, p } = b;
  const h = b.under.h;
  const hard = Math.max(0, -v[1]);
  // His own jump costs him nothing: what counts is how far down it is from where he left.
  let fall = Math.max(0, Math.min(b.top - h, Math.max(b.from - h, b.top - h - 1.65)));
  if (b.depth > 0.25) fall *= Math.max(0, 1 - b.depth / LEGS.deep);
  const on = sole(b);
  const trips = b.trips;
  b.trips = 0;
  b.ran.on = false;
  b.kicked.on = false;
  b.flip = 0;
  b.spin = 0;
  b.dive = false;
  b.stuck = 0;
  const gone = Math.hypot(p[0] - b.off[0], p[2] - b.off[2]);
  // Down again as soon as he was off: there is a roof close over it, and no room to bounce in. He stands on it, or he would be held there.
  if (b.under.hold & FACE.bounce && b.time > 0.1) {
    const up = clamp(hard * 0.86 + 4.3, 8.4, 13) * (b.hands.jump ? 1.08 : 1);
    v[1] = up;
    p[1] = Math.max(p[1], h);
    b.from = h;
    b.top = h;
    b.pace = Math.max(speedOf(b), b.pace * 0.9);
    b.lift = 0;
    b.asked = 0;
    b.shock = Math.max(b.shock, hard * 0.5);
    b.tell.push({ k: "bounce", hard });
    // Up and down on one spot is no row of moves.
    if (gone > 3) flowed(b);
    for (let i = 0; i < 3; i++) b.off[i] = p[i];
    go(b, "air");
    return;
  }
  if (gone > 3 && b.pace > 3) flowed(b);
  b.shock = Math.max(b.shock, hard);
  v[1] = 0;
  b.lifts = 0;
  if (fall > LEGS.far && b.depth < LEGS.deep) {
    b.out = true;
    b.tell.push({ k: "tumble", hard: Math.max(hard, 23.3) });
    go(b, "tumble");
  } else if (fall > LEGS.hurt || trips) {
    b.tell.push({ k: "tumble", hard: Math.max(trips, Math.min(hard, 21)) });
    go(b, "tumble");
  } else if (fall > LEGS.roll && !b.carry && (speedOf(b) > 2.3 || b.hands.down || b.downFor < 0.35)) {
    b.pace = Math.max(b.pace, speedOf(b), b.len > 0.2 ? 4 : 0);
    b.tell.push({ k: "touch-down", on, hard, rolled: true });
    if (speedOf(b) < 1) {
      aim(b, way);
      v[0] = way.x;
      v[2] = way.z;
    }
    go(b, "roll");
    b.side = b.foot % 2 ? 1 : -1;
    flowed(b);
  } else if (fall > LEGS.roll) {
    b.tell.push({ k: "touch-down", on, hard, rolled: false });
    go(b, "land");
  } else {
    b.tell.push({ k: "touch-down", on, hard, rolled: false });
    go(b, "ground");
  }
}

/** How long until he is this far down, falling as he falls now. */
const untilDown = (v: number, y: number): number => (v + Math.sqrt(Math.max(0, v * v + 2 * LEGS.gravity * Math.max(0, y)))) / LEGS.gravity;

/**
 * Over deep water `down` rolls him up: head over heels while it is held.
 * Let go, he opens and turns slowly on, just fast enough to go in straight
 * if there is still time for that.
 */
function tuck(b: Body): void {
  const { p, v, dt } = b;
  if (b.carry || (!b.dive && (!b.hands.down || b.downFor > 0.5))) return;
  let t = untilDown(v[1], p[1] - Math.max(b.sea, -1));
  if (!b.dive) {
    // Is it deep where he will come down, and nothing in between? From high up the sea has not been asked for yet.
    const x = p[0] + v[0] * t;
    const z = p[2] + v[2] * t;
    const sea = b.world.water(x, z);
    if (!(sea > -900) || p[1] - sea < 0.6 || b.world.solid.floor(x, p[1], z, p[1] - sea + LEGS.deep, below)) return;
    b.sea = sea;
    t = untilDown(v[1], p[1] - sea);
    b.dive = true;
    b.over = 0;
    b.lift = 0;
  }
  if (b.hands.down) {
    b.over = near1(b.over, 10.5, 9, dt);
    b.k = near1(b.k, 1, 12, dt);
  } else {
    // The next time he is upright, on his head or on his feet.
    const half = Math.PI;
    const to = Math.ceil((b.flip - 0.35) / half) * half;
    const need = clamp((to - b.flip) / Math.max(0.12, t), 0, 4.4);
    b.over = near1(b.over, need, 14, dt);
    b.k = near1(b.k, 0, 9, dt);
  }
  b.flip += b.over * dt;
  // The stick sideways turns him round himself.
  if (b.len > 0.4) {
    const s = -b.dx * Math.cos(b.yaw) + b.dz * Math.sin(b.yaw);
    if (Math.abs(s) > 0.6) b.spin += s * b.len * 6.5 * dt;
  }
}

/** Out of ten: straight, high, and how often he went round on the way. */
export function judge(b: Body, height: number): { score: number; flips: number } {
  if (!b.dive || b.flip < 0.35) return { score: 0, flips: 0 };
  const halves = Math.round(b.flip / Math.PI);
  const off = Math.abs(b.flip - halves * Math.PI);
  const flips = halves / 2;
  // Flat on the water. It is heard as far as the town.
  if (off > 0.95) return { score: 1, flips };
  const straight = 1 - ramp(0.1, 0.95, off);
  const twist = Math.min(2, Math.abs(b.spin) / TAU);
  const hard = 0.34 + 0.3 * ramp(1.5, 12, height) + 0.13 * Math.min(4, flips) + 0.07 * twist;
  return { score: clamp(Math.round(10 * Math.min(1, hard) * (0.25 + 0.75 * straight) * 10) / 10, 1.5, 10), flips };
}

