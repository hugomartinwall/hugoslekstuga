/**
 * Straight up: ladders, poles, palms, and walls that are nothing but holds.
 * The stick towards it is up, away from it is down, sideways goes round a
 * pole or across a net; `down` slides, jump leaves.
 */
import { LEGS } from "../../content/legs";
import { FACE } from "../../land/format";
import type { V3 } from "../../types";
import { leave } from "./ground";
import { drop, offWall, pullUp, settleOn, slipFrom } from "./hands";
import { along, clamp, face, go, near1, speedOf, type Body } from "./body";
import { makeEdge, makeWall, type Wall } from "./near";

const rim = makeEdge();
const wall = makeWall();
const axis = { x: 0, z: 0, low: 0, high: 0, r: 0 };

/** What is lower than this over his feet is beside him, and no roof, m: a rail has its upper edge at his elbow. */
const OVER = 1.25;
/** Off the lower end by pushing on, m: so deep he is in the water there, or so far over the ground. */
const WET = 0.5;
const STEP = 0.6;
/** How far his chest is from what he climbs. */
const GAP = { ladder: 0.36, pole: 0.3, trunk: 0.24, holds: 0.36 } as const;

/** The middle line of what he is on, at a height. */
function middle(b: Body, y: number): void {
  if (b.climbs === "trunk") {
    const t = b.near.mesh.trunk;
    const o = b.tree * 5;
    axis.x = t[o];
    axis.z = t[o + 2];
    axis.low = t[o + 1] - 0.3;
    axis.high = t[o + 1] + t[o + 4];
    axis.r = Math.abs(t[o + 3]);
  } else {
    b.lines.axis(b.line, y, axis);
    axis.r = 0;
  }
}

function begin(b: Body, kind: Body["climbs"]): void {
  const s = Math.hypot(b.v[0], b.v[1], b.v[2]);
  b.climbs = kind;
  go(b, "climb");
  b.pace2 = clamp(b.v[1], -4, 2);
  b.v[0] = b.v[1] = b.v[2] = 0;
  b.lift = 0;
  b.plant = 0;
  b.dive = false;
  b.ran.on = false;
  b.kicked.on = false;
  b.asked = 0;
  b.edge.fabric = kind === "trunk" ? "wood" : kind === "ladder" ? "wood" : "metal";
  if (kind === "ladder" || kind === "pole") b.tell.push({ k: "line-on", line: kind });
  else b.tell.push({ k: "hand", on: kind === "trunk" ? "wood" : b.wall.fabric, hard: clamp(s, 1, 9) });
}

/** On to a ladder or a pole, his face turned this way. */
export function climbLine(b: Body, line: number, kind: "ladder" | "pole", yaw: number): void {
  b.line = line;
  b.climbs = kind;
  middle(b, b.p[1] + 1);
  const x = axis.x - Math.sin(yaw) * GAP[kind];
  const z = axis.z - Math.cos(yaw) * GAP[kind];
  slipFrom(b, x, b.p[1], z);
  b.yaw = yaw;
  begin(b, kind);
}

export function climbTree(b: Body, tree: number): void {
  b.tree = tree;
  b.climbs = "trunk";
  middle(b, b.p[1]);
  const yaw = Math.atan2(axis.x - b.p[0], axis.z - b.p[2]);
  slipFrom(b, axis.x - Math.sin(yaw) * (axis.r + GAP.trunk), b.p[1], axis.z - Math.cos(yaw) * (axis.r + GAP.trunk));
  b.yaw = yaw;
  begin(b, "trunk");
}

/** A wall with holds, a net, a creeper: `w` is what a ray from his chest met. */
export function clingTo(b: Body, w: Wall): void {
  if (w.t < -1) {
    climbTree(b, -2 - w.t);
    return;
  }
  b.a[0] = w.n[0];
  b.a[1] = w.n[1];
  b.a[2] = w.n[2];
  b.wall.fabric = w.fabric;
  slipFrom(b, b.p[0], b.p[1], b.p[2]);
  begin(b, "holds");
  b.edge.fabric = w.fabric;
}

export function climbStep(b: Body): void {
  if (b.climbs === "holds") {
    holdsStep(b);
    return;
  }
  const { near, p, v, dt } = b;
  const was: V3 = [p[0], p[1], p[2]];
  const fx = Math.sin(b.yaw);
  const fz = Math.cos(b.yaw);
  const up = along(b, fx, fz);
  const side = along(b, -fz, fx);
  if (b.asked > 0 && b.time > 0.08) {
    b.asked = 0;
    leaveIt(b);
    // From the top of a pole or a palm he can leap on past it; anywhere else it is in the way.
    middle(b, p[1] + 1);
    if (b.climbs !== "ladder" && up > 0.55 && p[1] > axis.high - (b.climbs === "trunk" ? 1.7 : 1.3) - 0.35) past(b);
    else offWall(b, -fx, -fz);
    return;
  }
  let want = Math.abs(up) > 0.25 ? up * LEGS.climb * (b.hands.run ? 1.3 : 1) : 0;
  if (b.hands.down) want = b.climbs === "ladder" ? -3.6 : -5.2;
  b.pace2 = near1(b.pace2, want, 12, dt);
  let y = p[1] - b.slip[1] + b.pace2 * dt;
  middle(b, y + 1);
  const gap = b.climbs === "trunk" ? axis.r + GAP.trunk : GAP[b.climbs];
  if (b.climbs !== "ladder" && Math.abs(side) > 0.4 && Math.abs(up) < 0.8) b.yaw += side * 1.9 * dt;

  // Up: is there somewhere to get off? He reaches round what he is on.
  if (b.pace2 > 0.05 || (up > 0.3 && b.time > 0.1)) {
    const high = axis.high - (b.climbs === "trunk" ? 1.7 : 1.3);
    // Off a ladder half way up only on to what it stands close to, and never on to what it stands on: whoever climbs one wants to where it ends.
    const ladder = b.climbs === "ladder";
    const arm = !ladder ? 1.28 : y > high - 0.5 ? 0.98 : 0.6;
    const least = ladder ? Math.max(0.12, axis.low + 0.4 - p[1]) : 0.12;
    const roof = near.roof(p[0], p[1], p[2], 0.18, 2, OVER);
    near.self.tree = b.climbs === "trunk" ? b.tree : -1;
    let off = getsOff(b, fx, fz, least, 1.32, arm);
    // With the last rung in his hands, or a roof over his head: whatever his hands can reach from there.
    if (!off && ladder && (y >= high - 0.02 || roof < 1.85)) off = getsOff(b, fx, fz, least, 2.1, arm);
    if (!off && y >= high - 0.02) off = near.edge(p[0], p[1], p[2], -fz, fx, 0.02, 1.5, arm, 1, rim, 0.3) || near.edge(p[0], p[1], p[2], fz, -fx, 0.02, 1.5, arm, 1, rim, 0.3) || near.edge(p[0], p[1], p[2], -fx, -fz, 0.02, 1.5, 1.05, 1, rim, 0.3);
    near.self.tree = -1;
    if (off) {
      leaveIt(b);
      pullUp(b, rim, false);
      return;
    }
    if (y > high) {
      y = Math.max(high, Math.min(y, p[1] - b.slip[1]));
      b.pace2 = Math.min(0, b.pace2);
    }
    if (roof < 1.8) {
      y = Math.min(y, p[1] - b.slip[1]);
      b.pace2 = Math.min(0, b.pace2);
    }
  }
  if (b.pace2 < 0 || b.time < 0.02) {
    if (near.under(p[0], p[1], p[2], 0.18, 0.12, 0.03, b.under) && b.time > 0.05) {
      leaveIt(b);
      p[1] = Math.max(p[1], b.under.h - 0.1);
      b.lifts = 0;
      b.from = b.under.h;
      b.shock = Math.max(b.shock, -b.pace2);
      if (b.pace2 < -2) b.tell.push({ k: "touch-down", on: b.under.fabric, hard: -b.pace2, rolled: false });
      go(b, "ground");
      return;
    }
    if (y < axis.low - 0.1) {
      // The lower end of it. Who pushes on is off it where the ground is only a step further down, or the water has him. Where there is nothing under it he holds on.
      if ((b.hands.down && b.pace2 < -3) || (want < 0 && (b.sea - p[1] > WET || near.under(p[0], p[1], p[2], 0.18, 0.12, STEP, b.under)))) {
        leaveIt(b);
        drop(b);
        return;
      }
      y = Math.max(y, Math.min(axis.low - 0.1, p[1] - b.slip[1]));
      b.pace2 = Math.max(0, b.pace2);
    }
  }
  middle(b, y + 1);
  settleOn(b, axis.x - Math.sin(b.yaw) * gap, y, axis.z - Math.cos(b.yaw) * gap, 14);
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  b.from = p[1];
  b.top = p[1];
  hand(b, b.pace2 * dt);
}

/** A rim before him to get off at. Where a ladder goes on, only one that he can stand behind: the top of a wall, or of a rail, is a place to fall off. */
function getsOff(b: Body, fx: number, fz: number, from: number, to: number, arm: number): boolean {
  const { near, p } = b;
  for (let lo = from; near.edge(p[0], p[1], p[2], fx, fz, lo, to, arm, 1, rim, 0.45); lo = rim.p[1] - p[1] + 0.05) {
    if (b.climbs !== "ladder" || rim.p[1] > axis.high - 0.5 || Math.hypot(rim.at[0] - rim.p[0], rim.at[2] - rim.p[2]) > 0.3) return true;
  }
  return false;
}

/** Off the top of it and on, the way he was looking. */
function past(b: Body): void {
  const { v } = b;
  b.under.h = b.p[1];
  b.lifts = 0;
  leave(b);
  b.grace = 0;
  b.jumped = false;
  v[0] = b.dx * 4.6;
  v[1] = 6.1;
  v[2] = b.dz * 4.6;
  b.pace = 4.8;
  b.lift = b.hands.jump ? 0.05 : 0;
  b.lock = 0.2;
  face(b, v[0], v[2]);
  b.tell.push({ k: "leap", on: b.edge.fabric, wall: false });
}

/** Hand over hand: a stride is two of them. */
function hand(b: Body, metres: number): void {
  if (b.pace2 > -3) b.stride += metres / 0.6;
  const half = Math.floor(b.stride * 2);
  if (half === b.foot) return;
  b.foot = half;
  if (b.pace2 > -3) b.tell.push({ k: "hand", on: b.edge.fabric, hard: 0.8 });
}

function leaveIt(b: Body): void {
  if (b.climbs !== "holds" && b.climbs !== "trunk") {
    b.lockLine = b.line;
    b.lockLineFor = 0.45;
    b.tell.push({ k: "line-off", speed: speedOf(b) });
  } else b.lock = Math.max(b.lock, 0.3);
}

function holdsStep(b: Body): void {
  const { near, p, v, a, dt } = b;
  const was: V3 = [p[0], p[1], p[2]];
  const l = Math.hypot(a[0], a[2]) || 1;
  const fx = -a[0] / l;
  const fz = -a[2] / l;
  if (b.asked > 0 && b.time > 0.08) {
    b.asked = 0;
    offWall(b, -fx, -fz);
    return;
  }
  if (b.hands.down && !b.wasDown) {
    drop(b);
    return;
  }
  const up = along(b, fx, fz);
  const side = along(b, -fz, fx);
  const speed = LEGS.climb * (b.hands.run ? 1.3 : 1);
  b.pace2 = near1(b.pace2, Math.abs(up) > 0.25 ? up * speed : 0, 12, dt);
  b.omega = near1(b.omega, Math.abs(side) > 0.35 ? side * speed * 0.8 : 0, 12, dt);
  // Up along the surface itself, whichever way it leans.
  const w = Math.sqrt(Math.max(0.05, 1 - a[1] * a[1]));
  let x = p[0] + ((-a[0] * a[1]) / w) * b.pace2 * dt - fz * b.omega * dt;
  let y = p[1] + w * b.pace2 * dt;
  let z = p[2] + ((-a[2] * a[1]) / w) * b.pace2 * dt + fx * b.omega * dt;
  const grab = (px: number, py: number, pz: number, h: number): boolean => near.cast(px, py + h, pz, -a[0], -a[1], -a[2], 1, wall) && (wall.hold & FACE.holds) !== 0 && wall.t >= -1;
  let h = 1.15;
  let has = grab(x, y, z, h);
  if (!has && b.pace2 >= 0) {
    h = 0.35;
    has = grab(x, y, z, h);
    if (b.pace2 > 0 && near.edge(p[0], p[1], p[2], fx, fz, 0.1, 1.7, 1, 1, rim, 0.4)) {
      pullUp(b, rim, false);
      return;
    }
  }
  if (!has) {
    // No more of it that way.
    x = p[0];
    y = p[1];
    z = p[2];
    b.pace2 = Math.min(0, b.pace2);
    b.omega = 0;
    h = 1.15;
    has = grab(x, y, z, h) || grab(x, y, z, (h = 0.35));
    if (!has) {
      drop(b);
      return;
    }
  }
  if (b.pace2 > 0 && (near.roof(x, y, z, 0.15, 2) < 1.75 || near.edge(p[0], p[1], p[2], fx, fz, 0.1, 1.15, 0.95, 1, rim, 0.45))) {
    if (near.edge(p[0], p[1], p[2], fx, fz, 0.1, 1.15, 0.95, 1, rim, 0.45)) {
      pullUp(b, rim, false);
      return;
    }
    y = Math.min(y, p[1]);
    b.pace2 = 0;
  }
  const by = clamp(GAP.holds - wall.d, -3 * dt, 3 * dt);
  for (let i = 0; i < 3; i++) a[i] = near1(a[i], wall.n[i], 14, dt);
  const q = Math.hypot(a[0], a[1], a[2]) || 1;
  for (let i = 0; i < 3; i++) a[i] /= q;
  p[0] = x + a[0] * by;
  p[1] = y + a[1] * by;
  p[2] = z + a[2] * by;
  face(b, -a[0], -a[2], 10);
  if (b.pace2 < 0 && near.under(p[0], p[1], p[2], 0.18, 0.1, 0.03, b.under)) {
    b.lifts = 0;
    b.from = b.under.h;
    go(b, "ground");
    return;
  }
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  b.from = p[1];
  b.top = p[1];
  hand(b, Math.hypot(b.pace2, b.omega) * dt * (b.pace2 < 0 ? -1 : 1));
}

/** In the air or at its foot: is there a palm he could hug? */
export function treeNear(b: Body, x: number, z: number, reach: number, straight = 0.55): number {
  const { near, p } = b;
  const t = near.mesh.trunk;
  for (let i = 0; i < near.trees.n; i++) {
    const o = near.trees.a[i] * 5;
    if (t[o + 3] >= 0 || p[1] + 1 < t[o + 1] || p[1] + 1.7 > t[o + 1] + t[o + 4]) continue;
    const dx = t[o] - p[0];
    const dz = t[o + 2] - p[2];
    const d = Math.hypot(dx, dz);
    if (d < reach - t[o + 3] && (d < 0.05 || (dx * x + dz * z) / d > straight)) return near.trees.a[i];
  }
  return -1;
}
