/**
 * What he does with his hands: takes an edge, hangs from it, goes along
 * it, pulls himself up on it, goes over low things with one hand on them,
 * and runs two steps up a wall to get at a high one.
 *
 * An edge is found once, and then the way up is a drawn line and not a
 * struggle: nothing he can bump into on it, because it was looked at
 * first. What a leg and an arm can do is in content/legs.ts.
 */
import { LEGS } from "../../content/legs";
import { FACE } from "../../land/format";
import type { V3 } from "../../types";
import { leap } from "./air";
import { clingTo } from "./climb";
import { aim, leave } from "./ground";
import { kickOff } from "./walls";
import { AIR_LOW, along, clamp, face, flowed, go, HANG, mix, near1, shove, smooth, speedOf, topOf, wrap, type Body } from "./body";
import { BODY, makeEdge, makePush, makeWall, type Edge } from "./near";

const way = { x: 0, z: 0 };
const rim = makeEdge();
const wall = makeWall();
const tight = makePush();

function keep(b: Body, e: Edge): void {
  const o = b.edge;
  for (let i = 0; i < 3; i++) {
    o.p[i] = e.p[i];
    o.at[i] = e.at[i];
  }
  o.nx = e.nx;
  o.nz = e.nz;
  o.d = e.d;
  o.room = e.room;
  o.fabric = e.fabric;
}

/**
 * Where he is, less where the move wants him, and how fast he is going, less
 * how fast it wants him to: that dies away, so he never jumps and never
 * stops dead. Said before his speed is taken from him.
 */
export function slipFrom(b: Body, x: number, y: number, z: number, vx = 0, vy = 0, vz = 0): void {
  b.slip[0] = b.p[0] - x;
  b.slip[1] = b.p[1] - y;
  b.slip[2] = b.p[2] - z;
  b.slipV[0] = clamp(b.v[0] - vx, -7, 7);
  b.slipV[1] = clamp(b.v[1] - vy, -8, 6);
  b.slipV[2] = clamp(b.v[2] - vz, -7, 7);
}

// ---------------------------------------------------------------- over low things

const beyond = { deep: 0, h: 0, x: 0, z: 0 };
/** Could he go over this without setting foot on it? Then how deep it is, and what is behind it. -Infinity: a hole. */
function over(b: Body, e: Edge, dx: number, dz: number): boolean {
  const { ahead } = b;
  const at = b.under.h;
  const ex = e.p[0] + dx * 2.6;
  const ez = e.p[2] + dz * 2.6;
  ahead.look(Math.min(e.p[0], ex) - 0.8, Math.min(at, e.p[1]) - 3.6, Math.min(e.p[2], ez) - 0.8, Math.max(e.p[0], ex) + 0.8, e.p[1] + 2.2, Math.max(e.p[2], ez) + 0.8);
  let deep = 0;
  for (let x = 0.06; x <= LEGS.vaultDeep + 0.16; x += 0.1) {
    if (ahead.height(e.p[0] + dx * x, e.p[1], e.p[2] + dz * x, 0.04, 0.16, 0.16) === -Infinity) break;
    deep = x;
  }
  if (deep > LEGS.vaultDeep) return false;
  if (!ahead.fits(e.p[0] + dx * deep * 0.5, e.p[1], e.p[2] + dz * deep * 0.5, 1.15, 0.14, 0.26)) return false;
  beyond.deep = deep;
  beyond.x = e.p[0] + dx * (deep + 0.46);
  beyond.z = e.p[2] + dz * (deep + 0.46);
  beyond.h = ahead.height(beyond.x, e.p[1] + 0.25, beyond.z, 0.18, 0, 3.7);
  if (beyond.h > e.p[1] - 0.3) return false;
  return ahead.fits(beyond.x, Math.max(beyond.h, at - 0.5), beyond.z, 1.7);
}

function vault(b: Body, e: Edge, dx: number, dz: number, s: number): void {
  keep(b, e);
  const { p } = b;
  const at = b.move === "air" ? p[1] : b.under.h;
  for (let i = 0; i < 3; i++) b.a[i] = p[i];
  // Out of a fall: the arm has to stop that first.
  b.came[1] = b.move === "air" ? clamp(b.v[1], -7, 0) : 0;
  b.c[0] = beyond.x;
  b.c[1] = Math.max(beyond.h, at - 0.45);
  b.c[2] = beyond.z;
  const l = Math.hypot(b.c[0] - p[0], b.c[2] - p[2]);
  b.exit = s * 0.97;
  b.span = Math.max(0.24, l / Math.max(3.4, b.exit));
  // His hips clear it by half a metre.
  const m = clamp((e.d + beyond.deep * 0.5) / l, 0.25, 0.75);
  b.arc = Math.max(0.12, (e.p[1] - 0.46 - mix(p[1], b.c[1], m)) / (4 * m * (1 - m)));
  b.span = Math.max(b.span, (b.c[1] - p[1] + 4 * b.arc) / 8);
  b.hop = beyond.h > b.c[1] - 0.05;
  const foot = b.foot;
  go(b, "vault");
  b.side = foot % 2 ? -1 : 1;
  b.pace = s;
  b.plant = 0;
  b.s = m;
  // The hand goes down a little inside the near edge.
  const inside = Math.min(0.22, beyond.deep * 0.5);
  b.q[0] = e.p[0] + dx * inside - b.side * dz * 0.2;
  b.q[1] = e.p[1];
  b.q[2] = e.p[2] + dz * inside + b.side * dx * 0.2;
  b.tell.push({ k: "hand", on: e.fabric, hard: s * 0.3 });
  flowed(b);
}

export function vaultStep(b: Body): void {
  const { p, v, a, c, dt } = b;
  const was: V3 = [p[0], p[1], p[2]];
  b.k = clamp(b.time / b.span, 0, 1);
  const k = b.k;
  p[0] = mix(a[0], c[0], k);
  p[2] = mix(a[2], c[2], k);
  p[1] = mix(a[1], c[1], k) + b.arc * 4 * k * (1 - k);
  if (b.came[1] < 0) p[1] += (b.came[1] - (c[1] - a[1] + 4 * b.arc) / b.span) * b.time * Math.exp(-22 * b.time) * (1 - k);
  v[0] = (p[0] - was[0]) / dt;
  v[1] = (p[1] - was[1]) / dt;
  v[2] = (p[2] - was[2]) / dt;
  face(b, c[0] - a[0], c[2] - a[2], 12);
  b.tall = 1.5;
  if (k < 1) return;
  const l = Math.hypot(c[0] - a[0], c[2] - a[2]) || 1;
  v[0] = ((c[0] - a[0]) / l) * b.exit;
  v[2] = ((c[2] - a[2]) / l) * b.exit;
  if (b.hop && b.near.under(p[0], c[1], p[2], BODY.foot, 0.45, 0.45, b.under)) {
    b.shock = Math.max(b.shock, 3.2);
    v[1] = 0;
    b.from = b.under.h;
    b.lifts = 0;
    b.tell.push({ k: "touch-down", on: b.under.fabric, hard: 3.2, rolled: false });
    go(b, "ground");
    return;
  }
  b.under.h = c[1];
  b.lifts = 0;
  leave(b);
  b.grace = 0;
  v[1] = -1.6;
}

// ---------------------------------------------------------------- up on to something

/** Hands on the edge, and up. `keen`: he was running at it, and goes on running. */
export function pullUp(b: Body, e: Edge, keen: boolean, then = false): void {
  keep(b, e);
  const { p } = b;
  for (let i = 0; i < 3; i++) {
    b.a[i] = p[i];
    b.c[i] = e.at[i];
    b.came[i] = clamp(b.v[i], -7, 7);
  }
  // Out of a fall his arms give, by a third of a metre at the most. Not through a floor that is close under him.
  if (b.v[1] < 0) {
    const floor = b.near.height(p[0], p[1], p[2], 0.2, 0.05, 0.42);
    b.came[1] = Math.max(b.v[1], -16, floor > -Infinity ? Math.min(0, floor - p[1]) * 40 : -16);
  }
  const s = speedOf(b);
  const rise = Math.max(0, e.at[1] - p[1]);
  const low = rise < 1.35;
  let span = low ? 0.17 + 0.17 * rise : 0.2 + 0.27 * rise;
  if (!keen && b.move !== "hang") span *= low ? 1.35 : 1.15;
  if (e.room === 1) span *= 1.2;
  if (b.v[1] < -6) span *= 1 + (Math.min(-b.v[1], 16) - 6) * 0.08;
  b.exit = keen ? Math.min(Math.max(s, b.pace), low ? 8 : 4.8) * (low ? 0.95 : 1) : b.len > 0.1 ? 1.5 : 0;
  b.span = span;
  b.hop = then;
  const flow = keen || b.move === "wallrun" || b.move === "wallup" || b.move === "air";
  go(b, "mantle");
  b.side = b.foot % 2 ? 1 : -1;
  b.plant = 0;
  b.lift = 0;
  if (keen) b.pace = Math.max(b.pace, b.exit);
  b.tell.push({ k: "hand", on: e.fabric, hard: clamp(s * 0.4 + 1, 1, 6) });
  if (flow && !low) flowed(b);
}

export function mantleStep(b: Body): void {
  const { p, v, a, c, dt } = b;
  const e = b.edge;
  b.k = clamp(b.time / b.span, 0, 1);
  const k = b.k;
  if (b.hands.down && !b.wasDown && k < 0.4 && !b.hop) {
    drop(b);
    return;
  }
  const was: V3 = [p[0], p[1], p[2]];
  // To the wall, up along it, and over: three things that run into each other.
  const hx = e.p[0] + e.nx * 0.33;
  const hz = e.p[2] + e.nz * 0.33;
  const out = (a[0] - e.p[0]) * e.nx + (a[2] - e.p[2]) * e.nz;
  const hug = out > 0.33 ? smooth(clamp(k / 0.4, 0, 1)) : 0;
  const x = mix(a[0], hx, hug);
  const z = mix(a[2], hz, hug);
  const low = c[1] - a[1] < 1.35;
  const from = low ? 0.18 : 0.46;
  const u = clamp((k - from) / (1 - from), 0, 1);
  const far = Math.hypot(c[0] - x, c[2] - z);
  // He is over it with the speed he goes on with, as far as that is not more than the way there gives.
  const last = far > 1e-3 ? Math.min(2.4, (b.exit * b.span * (1 - from)) / far) : 0;
  const on = u * u * (3 - 2 * u) + last * u * u * (u - 1);
  p[0] = mix(x, c[0], on);
  p[2] = mix(z, c[2], on);
  p[1] = mix(a[1], c[1], smooth(clamp(k / (low ? 0.7 : 0.78), 0, 1)));
  // What is left of how he came: out of it in a tenth of a second, and never into the wall.
  const rest = b.time * Math.exp(-15 * b.time) * (1 - k) * (1 - k);
  const into = Math.max(0, -(b.came[0] * e.nx + b.came[2] * e.nz));
  const by = into * rest;
  const room = Math.max(0, (p[0] - e.p[0]) * e.nx + (p[2] - e.p[2]) * e.nz - 0.31);
  p[0] += (b.came[0] + e.nx * into) * rest - e.nx * Math.min(by, room);
  p[2] += (b.came[2] + e.nz * into) * rest - e.nz * Math.min(by, room);
  p[1] += b.came[1] * rest;
  v[0] = (p[0] - was[0]) / dt;
  v[1] = (p[1] - was[1]) / dt;
  v[2] = (p[2] - was[2]) / dt;
  face(b, -e.nx, -e.nz, 11);
  b.tall = e.room === 1 ? LEGS.crouched : 1.4;
  if (k < 1 && !(b.asked > 0 && k > 0.78)) return;
  aim(b, way);
  if (b.len < 0.05 || way.x * -e.nx + way.z * -e.nz < 0.3) {
    way.x = -e.nx;
    way.z = -e.nz;
  }
  const s = b.len > 0.05 ? b.exit : Math.min(b.exit, 1);
  // On the way he came over it, bent a little towards where he wants to go: the rest his legs do.
  const over = speedOf(b) > 0.4 ? Math.atan2(v[0], v[2]) : Math.atan2(-e.nx, -e.nz);
  const turn = over + clamp(wrap(Math.atan2(way.x, way.z) - over), -0.3, 0.3);
  v[0] = Math.sin(turn) * s;
  v[1] = 0;
  v[2] = Math.cos(turn) * s;
  b.lifts = 0;
  if (!b.near.under(p[0], c[1], p[2], BODY.foot, 0.4, 0.45, b.under)) {
    b.under.h = c[1];
    leave(b);
    return;
  }
  b.from = b.under.h;
  const go_on = b.asked > 0 || (b.hop && b.hands.jump);
  go(b, "ground");
  if (go_on) {
    b.asked = 0;
    leap(b);
  }
}

/** Lets go. */
export function drop(b: Body): void {
  b.under.h = b.p[1];
  b.lifts = 0;
  const line = b.hang === "line" && b.move === "hang" ? b.line : -1;
  leave(b);
  b.v[0] = b.v[1] = b.v[2] = 0;
  b.grace = 0;
  b.lock = 0.3;
  if (line >= 0) {
    b.lockLine = line;
    b.lockLineFor = 0.6;
  }
}

/** What stands before it is only a step lower: then it is one of some stairs, or the top of a ramp, and for his feet. */
const stepwise = (b: Body, e: Edge): boolean => b.near.height(e.p[0] + e.nx * 0.16, e.p[1], e.p[2] + e.nz * 0.16, 0.07, 0.02, LEGS.step + 0.02) > -Infinity;

/** Is there an edge the way he wants to go, that he can take from the ground? Then he does. Somebody pressed jump. */
export function goUp(b: Body): boolean {
  const { near, p } = b;
  if (b.lines.climbOn(b, true)) return true;
  const at = b.move === "air" ? p[1] : b.under.h;
  aim(b, way);
  const s = speedOf(b);
  const running = s > 5.2 || (b.hands.run && s > 4);
  if (near.edge(p[0], at, p[2], way.x, way.z, LEGS.step + 0.03, (running ? LEGS.reachRunning : LEGS.reach) + 0.03, LEGS.grabNear + 0.07 * s, 1, rim, 0.6) && !stepwise(b, rim)) {
    const rise = rim.p[1] - at;
    if (rise <= LEGS.vaultTo + 0.05) {
      if (rim.d < LEGS.grabNear + 0.045 * s) {
        if (s > 3 && rise >= LEGS.vaultFrom - 0.03) {
          const l = s || 1;
          const dx = b.v[0] / l;
          const dz = b.v[2] / l;
          if (over(b, rim, dx, dz)) {
            // A hole behind it: then this is what he jumps from.
            if (beyond.h > at - 3.4) vault(b, rim, dx, dz, s);
            else pullUp(b, rim, true, true);
            b.asked = 0;
            return true;
          }
        }
        pullUp(b, rim, s > 2.6, false);
        b.asked = 0;
        return true;
      }
    } else if (rise <= LEGS.reach + 0.04 && (rise < 2.35 || !running)) {
      pullUp(b, rim, s > 2.6);
      b.asked = 0;
      return true;
    } else if (rim.d < 0.95) {
      runUp(b, rim);
      b.asked = 0;
      return true;
    }
  }
  if (near.cast(p[0], at + 1.15, p[2], way.x, 0, way.z, 0.8 + 0.05 * s, wall) && Math.abs(wall.n[1]) < 0.75) {
    if (wall.hold & FACE.holds && wall.t >= -1) {
      clingTo(b, wall);
      b.asked = 0;
      return true;
    }
    // Straight at a wall with nothing on top of it that he could reach: two steps up it all the same, and off again.
    if (s > 4.2 && !(wall.hold & FACE.smooth) && Math.abs(wall.n[1]) < 0.25 && way.x * wall.n[0] + way.z * wall.n[2] < -0.86 && near.cast(p[0], at + 1.9, p[2], way.x, 0, way.z, 1.1, wall)) {
      b.edge.nx = wall.n[0];
      b.edge.nz = wall.n[2];
      b.edge.fabric = wall.fabric;
      b.edge.p[0] = p[0] + way.x * wall.d;
      b.edge.p[1] = 1e6;
      b.edge.p[2] = p[2] + way.z * wall.d;
      startUp(b);
      b.asked = 0;
      return true;
    }
  }
  return false;
}

/** The wall is before the whole of him, and not only before one shoulder: beside a door he goes through the door. */
function broad(b: Body, e: Edge, dx: number, dz: number, at: number): boolean {
  const far = e.d + 0.5;
  for (const s of [-0.27, 0.27]) if (!b.near.cast(b.p[0] - dz * s, at + Math.min(1.1, (e.p[1] - at) * 0.7), b.p[2] + dx * s, dx, 0, dz, far, wall)) return false;
  return true;
}

/** Running at something: low, and he is over it; high, and he is up. Nobody pressed anything. */
export function climbOver(b: Body): boolean {
  const { near, p, v } = b;
  const at = b.under.h;
  const s = speedOf(b);
  const dx = v[0] / s;
  const dz = v[2] / s;
  if (along(b, dx, dz) < 0.72 * Math.min(1, b.len * 1.4)) return false;
  const high = b.hands.run && s > 4;
  if (!near.edge(p[0], at, p[2], dx, dz, LEGS.step + 0.03, high ? LEGS.reachRunning + 0.03 : LEGS.vaultTo + 0.05, 0.44 + 0.085 * s, 1, rim, 0.72)) return false;
  if (-(dx * rim.nx + dz * rim.nz) < 0.5 || stepwise(b, rim)) return false;
  const rise = rim.p[1] - at;
  if (rise <= LEGS.vaultTo + 0.05) {
    if (over(b, rim, dx, dz)) {
      // A hole behind it: a wall is there to stop people. It does. Unless he asks for it.
      if (beyond.h < at - 3.4 && !(b.sea > at - 12 && b.near.mesh.ground(beyond.x, beyond.z) < b.sea - LEGS.deep)) return false;
      if (rise >= LEGS.vaultFrom - 0.03) {
        vault(b, rim, dx, dz, s);
        return true;
      }
    }
    pullUp(b, rim, true);
    return true;
  }
  // Nobody asked: so only when he runs straight at it.
  if (-(dx * rim.nx + dz * rim.nz) < 0.78 || along(b, -rim.nx, -rim.nz) < 0.7 * Math.min(1, b.len * 1.4) || !broad(b, rim, dx, dz, at)) return false;
  if (rise < 2.2) {
    if (rim.d > 0.7) return false;
    pullUp(b, rim, true);
    return true;
  }
  runUp(b, rim);
  return true;
}

// ---------------------------------------------------------------- two steps up a wall

function runUp(b: Body, e: Edge): void {
  keep(b, e);
  startUp(b);
}

function startUp(b: Body): void {
  b.pace = Math.max(b.pace, speedOf(b));
  go(b, "wallup");
  b.plant = 0;
  b.wall.n[0] = b.edge.nx;
  b.wall.n[1] = 0;
  b.wall.n[2] = b.edge.nz;
  b.wall.fabric = b.edge.fabric;
  b.wall.hold = 0;
  b.wallFor = 0;
  b.from = b.under.h;
  b.v[1] = 5.7;
  b.tell.push({ k: "leap", on: b.under.fabric, wall: true });
}

export function wallupStep(b: Body): void {
  const { p, v, dt } = b;
  const e = b.edge;
  b.k = clamp(b.time / 0.44, 0, 1);
  v[1] = 5.7 - 11.5 * b.time;
  const x = e.p[0] + e.nx * 0.34;
  const z = e.p[2] + e.nz * 0.34;
  // Only in and out: along the wall he stays where he came to it.
  const off = (x - p[0]) * e.nx + (z - p[2]) * e.nz;
  const go_in = near1(v[0] * e.nx + v[2] * e.nz, clamp(off * 14, -7, 7), 24, dt);
  v[0] = go_in * e.nx;
  v[2] = go_in * e.nz;
  p[1] += v[1] * dt;
  const before = p[1];
  shove(b, v[0] * dt, v[2] * dt, p[1], 0.5, 1.7, true);
  face(b, -e.nx, -e.nz, 14);
  b.wallFor = 0;
  if (Math.floor(b.time / 0.15) !== Math.floor((b.time - dt) / 0.15) && b.time < 0.4) b.tell.push({ k: "step", on: e.fabric, foot: b.time < 0.2 ? -1 : 1, hard: 0.8 });
  if (e.p[1] - p[1] < 2.22 && b.time > 0.1) {
    pullUp(b, e, true);
    return;
  }
  if (b.asked > 0 && b.time > 0.12 && kickOff(b)) return;
  if (b.k < 1 && p[1] >= before - 0.001) return;
  // Nothing up there: back down.
  b.under.h = b.from;
  const from = b.from;
  b.lifts = 0;
  leave(b);
  b.from = from;
  b.grace = 0;
  v[0] = e.nx * 0.9;
  v[1] = Math.min(0, v[1]);
  v[2] = e.nz * 0.9;
  b.wallFor = 0;
}

// ---------------------------------------------------------------- in the air

/** In the air, near an edge: over it, up on it, or hanging from it. */
export function catchEdge(b: Body, dx: number, dz: number): boolean {
  const { near, p, v } = b;
  if (v[1] < -16) return false;
  let hi = 2.3;
  if (b.jumped) hi = Math.min(hi, b.from + (b.pace > 5 ? LEGS.reachRunning : LEGS.reach) + 0.04 - p[1]);
  if (hi < AIR_LOW) return false;
  const s = v[0] * dx + v[2] * dz;
  if (s < -1.5) return false;
  if (!near.edge(p[0], p[1], p[2], dx, dz, AIR_LOW - 0.03, hi, clamp(0.44 + 0.05 * Math.max(0, s), 0.5, LEGS.grabNear), 0, rim, 0.45)) return false;
  if (stepwise(b, rim)) return false;
  const rise = rim.p[1] - p[1];
  if (v[1] > 0) {
    // On his way over it by himself: hands off.
    const top = topOf(b);
    if (top > rim.p[1] - 0.04 && s > 1 && rim.d > 0.2) return false;
  }
  const keen = along(b, -rim.nx, -rim.nz);
  if (keen < -0.2) return false;
  if (rise < LEGS.vaultTo && rise > 0.3 && v[1] > -1.8 && s > 3.4 && keen > 0.3 && over(b, rim, dx, dz) && beyond.h > b.from - 3.4) {
    vault(b, rim, dx, dz, speedOf(b));
    return true;
  }
  const into = -(v[0] * rim.nx + v[2] * rim.nz);
  if (rim.room > 0 && (keen > 0.25 || (b.len < 0.05 && into > 1))) {
    pullUp(b, rim, b.pace > 3 && keen > 0.4);
    return true;
  }
  if (rise < 1.3) return false;
  return hangFrom(b, rim);
}

/** Hangs from an edge, if his body has the room for it. */
function hangFrom(b: Body, e: Edge): boolean {
  const { near } = b;
  const x = e.p[0] + e.nx * 0.32;
  const y = e.p[1] - HANG;
  const z = e.p[2] + e.nz * 0.32;
  if (near.push(x, y, z, 0.7, 1.75, 0.27, tight) && tight.depth > 0.08) return false;
  // His feet would be on the floor: then he stands, and does not hang.
  if (near.height(x, y, z, 0.12, 0.75, 0.02) > -Infinity) return false;
  keep(b, e);
  const s = Math.hypot(b.v[0], b.v[1], b.v[2]);
  slipFrom(b, x, y, z);
  b.hang = "edge";
  b.halt = 0;
  go(b, "hang");
  b.lean = clamp(speedOf(b) * 0.1, 0, 0.5);
  b.v[0] = b.v[1] = b.v[2] = 0;
  b.lift = 0;
  b.dive = false;
  b.ran.on = false;
  b.kicked.on = false;
  b.tell.push({ k: "hand", on: e.fabric, hard: clamp(s, 1, 14) });
  return true;
}

/** Standing at a brink with `down` held: he turns round and lets himself down over it. */
export function letDown(b: Body): boolean {
  const { near, p } = b;
  aim(b, way);
  const at = b.under.h;
  if (!near.edge(p[0] + way.x * 0.5, at - HANG, p[2] + way.z * 0.5, -way.x, -way.z, HANG - 0.14, HANG + 0.14, 0.85, 0, rim, 0.35)) return false;
  if (!hangFrom(b, rim)) return false;
  b.lock = 0;
  return true;
}

/** Hanging from an edge. Up, along, off. */
export function hangStep(b: Body): void {
  const { near, p, v, dt } = b;
  const e = b.edge;
  const fx = -e.nx;
  const fz = -e.nz;
  const up = along(b, fx, fz);
  const was: V3 = [p[0], p[1], p[2]];
  if (b.time > 0.05) {
    if (b.hands.down && !b.wasDown) {
      drop(b);
      return;
    }
    if (b.asked > 0) {
      b.asked = 0;
      if (up < -0.25) {
        offWall(b, e.nx, e.nz);
        return;
      }
      if (e.room > 0) {
        pullUp(b, e, false);
        return;
      }
    }
    if (up > 0.45 && e.room > 0 && b.time > 0.16) {
      pullUp(b, e, false);
      return;
    }
  }
  // Hand over hand. His right, as he hangs there with his face to the wall.
  const rx = -fz;
  const rz = fx;
  const side = b.time > 0.12 ? along(b, rx, rz) : 0;
  let went = 0;
  // Where it goes no further he does not try again at once: his hands would tremble.
  b.halt = Math.abs(b.halt) < dt ? 0 : b.halt - Math.sign(b.halt) * dt;
  if (Math.abs(side) > 0.35 && Math.abs(up) < 0.85 && b.halt * side <= 0) {
    const by = Math.sign(side) * Math.min(1, Math.abs(side)) * LEGS.shimmy * dt;
    const x = e.p[0] + e.nx * 0.32 + rx * by;
    const z = e.p[2] + e.nz * 0.32 + rz * by;
    const y = e.p[1] - HANG;
    // The nearest place of the rim from where his body will be: at a corner that goes round it by itself.
    if (near.edge(x, y, z, fx, fz, HANG - 0.22, HANG + 0.22, 0.62, 0, rim, 0.1) || near.edge(x, y, z, fx - rx * Math.sign(side), fz - rz * Math.sign(side), HANG - 0.22, HANG + 0.22, 0.62, 0, rim, 0.1)) {
      const l = Math.hypot(x - rim.p[0], z - rim.p[2]) || 1;
      const ox = (x - rim.p[0]) / l;
      const oz = (z - rim.p[2]) / l;
      const hx = rim.p[0] + ox * 0.32;
      const hz = rim.p[2] + oz * 0.32;
      const on = ((hx - e.p[0] - e.nx * 0.32) * rx + (hz - e.p[2] - e.nz * 0.32) * rz) * Math.sign(side);
      if (on > 0.25 * Math.abs(by) && Math.hypot(hx - x, hz - z) < 0.2 && !(near.push(hx, rim.p[1] - HANG, hz, 0.7, 1.75, 0.26, tight) && tight.depth > 0.06)) {
        went = by;
        const fromX = e.p[0] + e.nx * 0.32 + rx * by;
        const fromY = e.p[1];
        const fromZ = e.p[2] + e.nz * 0.32 + rz * by;
        keep(b, rim);
        e.nx = ox;
        e.nz = oz;
        b.slip[0] += fromX - (e.p[0] + ox * 0.32);
        b.slip[1] += fromY - e.p[1];
        b.slip[2] += fromZ - (e.p[2] + oz * 0.32);
      }
    }
    b.side = side > 0 ? 1 : -1;
    if (!went) b.halt = Math.sign(side) * 0.3;
  } else b.side = 0;
  if (went) b.stride += Math.abs(went) / 0.62;
  const half = Math.floor(b.stride * 2);
  if (went && half !== b.foot) {
    b.foot = half;
    b.tell.push({ k: "hand", on: e.fabric, hard: 1 });
  }
  settleOn(b, e.p[0] + e.nx * 0.32, e.p[1] - HANG, e.p[2] + e.nz * 0.32, 13);
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  // Along it to where there is a floor for his feet: he stands on that.
  if (went && b.time > 0.3 && near.under(p[0], p[1], p[2], 0.15, 0.3, 0.02, b.under)) {
    b.lifts = 0;
    b.from = b.under.h;
    b.lock = 0.3;
    v[1] = 0;
    go(b, "ground");
    return;
  }
  b.lean = near1(b.lean, 0, 3, dt);
  face(b, -e.nx, -e.nz, 12);
  b.from = p[1];
  b.top = p[1];
}

/** Puts him where the move wants him, but for what is left of where he came from: a spring that does not swing. */
export function settleOn(b: Body, x: number, y: number, z: number, rate: number): void {
  const { slip, slipV, dt, p } = b;
  const w = rate * 1.55;
  const e = Math.exp(-w * dt);
  for (let i = 0; i < 3; i++) {
    const j = (slipV[i] + w * slip[i]) * dt;
    slip[i] = (slip[i] + j) * e;
    slipV[i] = (slipV[i] - w * j) * e;
  }
  p[0] = x + slip[0];
  p[1] = y + slip[1];
  p[2] = z + slip[2];
}

/** Away from something he held on to, feet against it. */
export function offWall(b: Body, nx: number, nz: number): void {
  const { v } = b;
  b.under.h = b.p[1];
  b.lifts = 0;
  leave(b);
  b.grace = 0;
  b.jumped = false;
  aim(b, way);
  let x = nx * 0.75;
  let z = nz * 0.75;
  if (b.len > 0.1 && way.x * nx + way.z * nz > -0.2) {
    x += way.x;
    z += way.z;
  }
  const l = Math.hypot(x, z) || 1;
  v[0] = (x / l) * 4.7;
  v[1] = 5.9;
  v[2] = (z / l) * 4.7;
  b.pace = 4.9;
  b.lift = b.hands.jump ? 0.05 : 0;
  b.lock = 0.22;
  b.kicked.on = true;
  b.kicked.x = nx;
  b.kicked.z = nz;
  b.loose = 0.3;
  face(b, v[0], v[2]);
  b.tell.push({ k: "leap", on: b.edge.fabric, wall: true });
}
