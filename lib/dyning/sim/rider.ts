/**
 * The board and the one who stands on it.
 *
 * There is no "surfing" in here. The board is a weight on a moving
 * surface: gravity pulls it down whatever slope is under it, the water
 * drags on it along the board and grips it across, and the surface carries
 * it. On a wave the water climbs the face as the wave passes under it, so
 * a board pointed across and a little down can fall for as long as the
 * wave stands: that is the ride, and it comes out of the sum. What the
 * hands do is turn the board, move the weight, and spring.
 *
 * Help is given in two places and nowhere else: with the stick at rest the
 * board looks for the line that keeps its height on the wave, and the rail
 * turns most of a skid into speed instead of losing it.
 *
 * Which board it is changes the numbers and never the sum: `feel` is a row
 * of factors (content/boards.ts), and on the old one they are all one.
 */
import { boardOf, type Feel } from "../content/boards";
import { TUNE } from "../content/tune";
import type { Sea } from "../sea/sea";
import { smooth01 } from "../sea/sea";
import type { BoardId, Controls, RideEvent, RiderMode, V3 } from "../types";
import { cross, dot, groundAt, len, makeGround, norm, sheetsAt, type Ground, type Sheet } from "./surface";

export type Rider = {
  /**
   * Which board he is to have under him. Set it at any time: it is changed for him the next time he is put on the water,
   * or as soon as no wave has him and he stands on the flat.
   */
  board: BoardId;
  /** The one he has under him now, and how it rides. Kept by this file. */
  under: BoardId;
  feel: Feel;
  mode: RiderMode;
  modeTime: number;
  /** Where the water under the board rests. */
  a: number;
  b: number;
  p: V3;
  /** Over the ground, m/s. */
  v: V3;
  /** The nose, and the deck's way up. */
  f: V3;
  n: V3;
  /** Over the water, m/s. */
  speed: number;
  /** Eased hands. */
  rail: number;
  turn: number;
  weight: number;
  crouch: number;
  /** What the crouch has stored, 0..1. */
  load: number;
  /** 0..1 just after a spring. */
  pop: number;
  jet: number;
  /** 1 steady, 0 gone. */
  balance: number;
  /** 0..1 under the lip, and how long. */
  barrel: number;
  barrelTime: number;
  /** Clear height to the water above, m (99 for open sky). */
  roof: number;
  wall: -1 | 0 | 1;
  /** 0..1: standing on a wave's face. */
  onFace: number;
  shock: number;
  spray: number;
  spraySide: -1 | 1;
  spin: number;
  grab: number;
  /** Which way along the crest the ride goes: 1 along (-nz, nx), -1 the other. */
  line: -1 | 1;
  /** 0..1: carried by a wave now or a moment ago. The jet keeps quiet. */
  carried: number;
  /** White water under the board, 0..1. */
  foam: number;
  aground: number;
  /** He has come down on the beach and not on the water: from there he does not ride on. */
  ashore: boolean;
  /** Time spent leaving the water: the surface lets go for real only after a moment. */
  loose: number;
  /** The lip has been on his back and he is still up, s: so long yet what roars round him is white water and no tube. */
  doused: number;
  fallSize: number;
};

export function makeRider(board: BoardId = "gamla"): Rider {
  return {
    board, under: board, feel: boardOf(board).feel,
    mode: "ride", modeTime: 0, a: 0, b: 0, p: [0, 0, 0], v: [0, 0, 0], f: [0, 0, -1], n: [0, 1, 0], speed: 0,
    rail: 0, turn: 0, weight: 0, crouch: 0, load: 0, pop: 0, jet: 0, balance: 1, barrel: 0, barrelTime: 0, roof: 99, wall: 0,
    onFace: 0, shock: 0, spray: 0, spraySide: 1, spin: 0, grab: 0, line: 1, carried: 0, foam: 0, aground: 0, ashore: false, loose: 0, doused: 0, fallSize: 0,
  };
}

const g0: Ground = makeGround();
const g1: Ground = makeGround();
const right: V3 = [1, 0, 0];
const tmp: V3 = [0, 0, 0];
const u: V3 = [0, 0, 0];
const sheets: Sheet[] = [];
const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));

/** Lay a direction down on the surface with this normal. */
function layFlat(f: V3, n: V3): V3 {
  const d = dot(f, n);
  f[0] -= n[0] * d;
  f[1] -= n[1] * d;
  f[2] -= n[2] * d;
  return norm(f);
}

/** Turn `f` about `n` by `ang` (positive to the rider's right). */
function yaw(f: V3, n: V3, ang: number): void {
  cross(f, n, right);
  const c = Math.cos(ang);
  const s = Math.sin(ang);
  f[0] = f[0] * c + right[0] * s;
  f[1] = f[1] * c + right[1] * s;
  f[2] = f[2] * c + right[2] * s;
  norm(f);
}

/** Put the rider on the water at (a, b), facing (fx, fz), at a speed over it. */
export function putRider(r: Rider, sea: Sea, a: number, b: number, t: number, fx: number, fz: number, speed: number): void {
  Object.assign(r, makeRider(r.board));
  groundAt(sea, a, b, t, g0);
  r.a = a;
  r.b = b;
  r.f = [fx, 0, fz];
  r.n = [...g0.n];
  layFlat(r.f, r.n);
  r.p = [...g0.p];
  r.v = [g0.vel[0] + r.f[0] * speed, g0.vel[1] + r.f[1] * speed, g0.vel[2] + r.f[2] * speed];
  r.speed = speed;
}

function goDown(r: Rider, size: number, events: RideEvent[]): void {
  r.mode = "fall";
  r.modeTime = 0;
  r.fallSize = size;
  r.balance = 1;
  r.barrel = 0;
  r.barrelTime = 0;
  r.crouch = 0;
  r.load = 0;
  r.jet = 0;
  events.push({ k: "fall", size });
}

export function fallLength(r: Rider): number {
  return TUNE.fallMin + TUNE.fallPerMetre * Math.min(14, r.fallSize);
}

/** Nobody changes boards on a wave, in the air or under water. */
function mayChange(r: Rider): boolean {
  return r.mode === "off" || (r.mode === "ride" && r.carried < 0.1 && r.barrel < 0.1);
}

/** One step of 1/hz s. `t` is the sea's time at the start of it. */
export function stepRider(r: Rider, c: Controls, sea: Sea, t: number, dt: number, events: RideEvent[]): void {
  // He eases towards what the hands say, a little every step: what is no number would stay in him for good.
  if (!Number.isFinite(c.steer + c.lean)) c = { steer: 0, lean: 0, crouch: c.crouch };
  if (r.under !== r.board && mayChange(r)) {
    r.under = r.board;
    r.feel = boardOf(r.board).feel;
  }
  r.modeTime += dt;
  r.pop = Math.max(0, r.pop - dt * 3.2);
  r.weight = ease(r.weight, c.lean, 7, dt);
  r.rail = ease(r.rail, c.steer, TUNE.railRate * r.feel.rail, dt);
  if (r.mode === "ride") rideStep(r, c, sea, t, dt, events);
  else if (r.mode === "air") airStep(r, c, sea, t, dt, events);
  else fallStep(r, sea, t, dt);
}

function rideStep(r: Rider, c: Controls, sea: Sea, t: number, dt: number, events: RideEvent[]): void {
  const { feel } = r;
  const g = groundAt(sea, r.a, r.b, t, g0);
  const w = g.w;
  layFlat(r.f, g.n);
  r.ashore = false;

  // Speed over the water. What is across the surface belongs to the surface.
  u[0] = r.v[0] - g.vel[0];
  u[1] = r.v[1] - g.vel[1];
  u[2] = r.v[2] - g.vel[2];
  const un = dot(u, g.n);
  u[0] -= g.n[0] * un;
  u[1] -= g.n[1] * un;
  u[2] -= g.n[2] * un;
  let speed = len(u);

  const slope = Math.sqrt(Math.max(0, 1 - g.n[1] * g.n[1]));
  const face = smooth01(0.16, 0.42, slope) * smooth01(0.8, 1.6, w.H) * smooth01(-0.45, 0.05, w.sigma) * smooth01(2.7, 2.1, w.sigma);
  r.onFace = ease(r.onFace, face, 10, dt);
  r.carried = ease(r.carried, face, face > r.carried ? 6 : 0.5, dt);

  // ---------- turning ----------
  const quick = Math.min(1, speed / 2.5);
  const slowly = TUNE.turnSlow * feel.slow;
  let rate = slowly + (TUNE.turnFast * feel.fast - slowly) * Math.min(1, speed / TUNE.turnFastAt);
  // Faster than it was made for, a board that is laid over lets go of the water: it comes round late, and sideways.
  const skates = feel.holds < Infinity ? smooth01(feel.holds, feel.holds + TUNE.skateOver, speed) * Math.min(1, Math.abs(r.rail) * 1.6) : 0;
  rate *= 1 - TUNE.skateTurn * skates;
  if (r.weight < 0) rate *= 1 - r.weight * (TUNE.turnTail - 1);
  if (r.weight > 0) rate *= 1 - r.weight * 0.22;
  rate *= 1 + 0.22 * r.crouch;
  let turn = r.rail * rate * quick;

  // ---------- the line ----------
  // Hands off on a face, the board finds the heading that keeps its place on
  // the wave: enough across-and-down to fall as fast as the water climbs.
  const free = 1 - smooth01(0.08, 0.35, Math.abs(c.steer));
  let waits = 0;
  if (r.onFace > 0.05 && free > 0) {
    const nLen = len(g.tn);
    const eLen = len(g.te);
    const alongE = dot(r.f, g.te) / eLen;
    if (Math.abs(alongE) > 0.25) r.line = alongE > 0 ? 1 : -1;
    else if (Math.abs(alongE) < 0.12 && r.modeTime > 0.3) {
      // Pointing straight down it: take the side that is still open.
      const d = 7 + w.H;
      const left = sea.state(r.a - -w.nz * d, r.b - w.nx * d, t, g1.w).B;
      const open = sea.state(r.a + -w.nz * d, r.b + w.nx * d, t, g1.w).B;
      if (Math.abs(left - open) > 0.05) r.line = open < left ? 1 : -1;
    }
    // Aim a touch below where it is when high, above when low: the pocket's middle.
    const want = 1.06;
    const nudge = Math.max(-0.3, Math.min(0.3, (want - w.sigma) * 0.35));
    const down = Math.min(speed * 0.985, w.c * nLen * (1 + nudge));
    const alongSpeed = Math.sqrt(Math.max(0, speed * speed - down * down));
    tmp[0] = (g.tn[0] / nLen) * down + (g.te[0] / eLen) * alongSpeed * r.line;
    tmp[1] = (g.tn[1] / nLen) * down + (g.te[1] / eLen) * alongSpeed * r.line;
    tmp[2] = (g.tn[2] / nLen) * down + (g.te[2] / eLen) * alongSpeed * r.line;
    layFlat(tmp, g.n);
    cross(r.f, g.n, right);
    const err = Math.atan2(dot(tmp, right), dot(tmp, r.f));
    turn += Math.max(-1, Math.min(1, err * 2.6)) * TUNE.trimRate * free * r.onFace * quick;
    // And it waits for the wave: out on the shoulder, where the face lies down, it lets some of its speed go.
    waits = free * smooth01(TUNE.waitFrom, TUNE.waitTo, w.B) * smooth01(1.12, 1.35, speed / w.c);
  }
  yaw(r.f, g.n, turn * dt);
  r.turn = ease(r.turn, turn / TUNE.turnSlow, 12, dt);
  cross(r.f, g.n, right);

  // ---------- forces along the water ----------
  let uf = dot(u, r.f);
  let ur = dot(u, right);
  const slip = Math.abs(ur);
  const keep = Math.exp(-(TUNE.grip * feel.grip) * (r.weight < -0.4 ? 0.62 * feel.tail : 1) * (1 - TUNE.skateGrip * skates) * dt);
  const before = Math.hypot(uf, ur);
  ur *= keep;
  const straight = Math.sqrt(Math.max(0, before * before - ur * ur));
  const sign = uf < 0 ? -1 : 1;
  uf = uf + (sign * straight - uf) * Math.min(1, TUNE.gripKeep * feel.keep) * (1 - TUNE.skateKeep * skates);

  const trim = Math.max(0, r.weight);
  const little = 1 - smooth01(2.6, 3.3, w.H);
  // On its tail every board is as slow as the old one, and so it is in the tube and under the lip of a wave that is worth it, until
  // he leans on the front foot: that is where one waits, and nobody pays to wait worse. A fast one shows it on the way out.
  const pocket = smooth01(-0.05, 0.3, w.B) * smooth01(1.3, 0.9, w.B) * r.onFace;
  const inside = Math.max(r.barrel, pocket) * (1 - little) * (1 - smooth01(0.3, 0.8, r.weight));
  const waiting = Math.max(Math.min(1, 1.8 * Math.max(0, -r.weight)), inside);
  const flat = TUNE.drag * (feel.drag + (1 - feel.drag) * waiting);
  let cd: number = flat + (TUNE.dragTrim * (feel.trim + (1 - feel.trim) * inside) - flat) * trim;
  if (r.weight < 0) cd += TUNE.stallDrag * -r.weight;
  // White water is half air: it holds nothing and tears at the board.
  cd += 0.02 * feel.foam * r.foam;
  let push = -cd * uf * Math.abs(uf) - TUNE.dragSlow * (feel.glide + (1 - feel.glide) * waiting) * uf - TUNE.waitBrake * waits;
  // A board is as long as a small wave is wide: it bridges the steepest of it and is pulled by what is left.
  const bridge = 1 / (1 + ((TUNE.boardLength * feel.small) / Math.max(w.W, 0.5)) ** 2);
  push += TUNE.pull * r.f[1] * (1 - bridge) * r.carried;
  if (r.weight < 0) push -= TUNE.stallBrake * -r.weight * Math.sign(uf) * Math.min(1, Math.abs(uf) / 3);

  // The jet: all of it on the flat, little on a face. The wave is the engine there.
  let wantSpeed = c.lean > 0.05 ? TUNE.jetSpeed * feel.jet * (0.55 + 0.45 * c.lean) : c.lean < -0.05 ? 0 : TUNE.idleSpeed;
  // There it only helps up to the pace of the wave itself: it gets you out of trouble, not away from a slow one.
  // A small one is soon run away from, so there that holds for as long as it is right behind you, and not only while it carries.
  const most = (TUNE.jetOnWave + (TUNE.jetOnSmall - TUNE.jetOnWave) * little) * w.c;
  const behind = smooth01(3.2, 2, w.sigma) * smooth01(-0.2, 0.2, w.sigma) * smooth01(-0.75, -0.5, w.B) * smooth01(-0.2, 0.2, r.f[0] * w.nx + r.f[2] * w.nz);
  wantSpeed = Math.min(wantSpeed, wantSpeed + (most - wantSpeed) * Math.max(r.carried, little * behind));
  const need = Math.max(0, Math.min(1, (wantSpeed - uf) / 3));
  const jet = need * (1 - 0.8 * r.carried) * (1 - r.aground);
  r.jet = ease(r.jet, jet, 6, dt);
  push += r.jet * (TUNE.jetPush * feel.jet);

  r.v[0] = g.vel[0] + r.f[0] * uf + right[0] * ur;
  r.v[1] = g.vel[1] + r.f[1] * uf + right[1] * ur;
  r.v[2] = g.vel[2] + r.f[2] * uf + right[2] * ur;

  // ---------- the spring ----------
  if (c.crouch) {
    r.crouch = Math.min(1, r.crouch + TUNE.crouchRate * dt);
    r.load = Math.min(1, r.load + dt * (1.1 + 1.4 * Math.min(1.5, Math.abs(r.shock))));
  } else {
    if (r.load > 0.04 && r.crouch > 0.15) {
      const k = r.load;
      const lip = 1 - smooth01(0.5, 1.15, w.sigma) * r.onFace;
      const jump = (TUNE.popMin + (TUNE.popMax - TUNE.popMin) * k) * (0.18 + 0.82 * lip) * feel.pop;
      const room = Math.max(0, 1 - uf / TUNE.pumpTop);
      // The spring pays best where the water is turning you upwards.
      const pump = (TUNE.pumpMin + (TUNE.pumpMax - TUNE.pumpMin) * k) * room * (0.55 + 0.45 * Math.min(1, Math.abs(r.shock))) * feel.pump;
      r.v[0] += g.n[0] * jump + r.f[0] * pump;
      r.v[1] += g.n[1] * jump + r.f[1] * pump;
      r.v[2] += g.n[2] * jump + r.f[2] * pump;
      r.pop = 1;
    }
    r.load = 0;
    r.crouch = Math.max(0, r.crouch - TUNE.crouchRate * 1.6 * dt);
  }

  // Gravity in full; the water takes back what it can hold.
  r.v[0] += r.f[0] * push * dt;
  r.v[1] += r.f[1] * push * dt - TUNE.pull * dt;
  r.v[2] += r.f[2] * push * dt;

  // ---------- move ----------
  u[0] = r.v[0] - g.vel[0];
  u[1] = r.v[1] - g.vel[1];
  u[2] = r.v[2] - g.vel[2];
  const nn = dot(g.tn, g.tn);
  const ee = dot(g.te, g.te);
  const ne = dot(g.tn, g.te);
  const bn = dot(u, g.tn);
  const be = dot(u, g.te);
  const det = Math.max(1e-4, nn * ee - ne * ne);
  const dn = (bn * ee - be * ne) / det;
  const de = (be * nn - bn * ne) / det;
  const px = r.p[0];
  const py = r.p[1];
  const pz = r.p[2];
  r.a += (w.nx * dn - w.nz * de) * dt;
  r.b += (w.nz * dn + w.nx * de) * dt;

  const h = groundAt(sea, r.a, r.b, t + dt, g1);
  // Away from the water, or into it?
  const away = (r.v[0] - h.vel[0]) * h.n[0] + (r.v[1] - h.vel[1]) * h.n[1] + (r.v[2] - h.vel[2]) * h.n[2];
  const felt = -away / dt / 9.81;
  r.shock = ease(r.shock, Math.max(-1, Math.min(4, felt - g.n[1])), 14, dt);
  if (away > TUNE.stick * dt) r.loose += away;
  else r.loose = Math.max(0, r.loose - 4 * dt);
  if (r.loose > 0.5 || r.pop > 0.95) {
    if (away > 0) {
      // Off it goes, from where it was.
      r.mode = "air";
      r.modeTime = 0;
      r.spin = 0;
      r.grab = 0;
      r.loose = 0;
      r.p[0] = px + r.v[0] * dt;
      r.p[1] = py + r.v[1] * dt;
      r.p[2] = pz + r.v[2] * dt;
      r.barrel = 0;
      if (len(r.v) > 5 && r.v[1] > 1.5) events.push({ k: "take-off", speed: len(r.v) });
      return;
    }
  }
  r.v[0] -= h.n[0] * away;
  r.v[1] -= h.n[1] * away;
  r.v[2] -= h.n[2] * away;
  r.p[0] = h.p[0];
  r.p[1] = h.p[1];
  r.p[2] = h.p[2];
  for (let i = 0; i < 3; i++) r.n[i] = ease(r.n[i], h.n[i], 26, dt);
  norm(r.n);

  u[0] = r.v[0] - h.vel[0];
  u[1] = r.v[1] - h.vel[1];
  u[2] = r.v[2] - h.vel[2];
  speed = len(u);
  r.speed = speed;

  const spray = Math.min(1, (slip * 0.16 + Math.abs(r.turn) * speed * 0.055) * smooth01(3, 9, speed));
  r.spray = ease(r.spray, spray, 16, dt);
  if (Math.abs(r.turn) > 0.1) r.spraySide = r.turn > 0 ? 1 : -1;

  // ---------- what is above ----------
  const hw = h.w;
  if (r.onFace > 0.35) r.wall = dot(h.te, r.f) > 0 ? 1 : -1;
  else if (r.barrel < 0.2) r.wall = 0;
  r.roof = 99;
  if (hw.B > -0.1 && hw.B < 3.1 && hw.K > 0.02 && hw.sigma > -0.4 && hw.sigma < 2.8) {
    sheetsAt(sea, r.p[0], r.p[2], t + dt, sheets);
    for (const s of sheets) {
      const gap = s.y - r.p[1];
      if (gap > 0.25 && gap < r.roof) r.roof = gap;
    }
    // On the roof itself, or folded into it.
    if (h.n[1] < -0.15) r.roof = 0;
  }
  const under = r.roof < 40 && hw.sigma > 0.1;
  r.doused = Math.max(0, r.doused - dt);
  const covered = under && r.doused === 0;
  r.barrel = ease(r.barrel, covered ? feel.deep : 0, 7, dt);
  if (covered) {
    if (r.barrelTime === 0) events.push({ k: "barrel-in" });
    r.barrelTime += dt;
  } else if (r.barrelTime > 0) {
    // A gap in the curtain is not the way out.
    if (r.barrel < 0.35) {
      events.push({ k: "barrel-out", seconds: r.barrelTime });
      r.barrelTime = 0;
    }
  }
  if (under && r.roof < TUNE.headroom && hw.H > 1.6) {
    // On most boards that was it.
    if (hw.H > feel.lip || h.n[1] < -0.15) {
      events.push({ k: "lip-hit", size: hw.H });
      goDown(r, hw.H, events);
      return;
    }
    // A forgiving one takes a small lip on its back. The tube is over, and it was nothing to tell of: he ducks, is washed out
    // in front of the wave, and has to find his feet again.
    if (r.barrelTime > 0) events.push({ k: "barrel-out", seconds: Math.min(0.5, r.barrelTime) });
    if (r.doused < TUNE.lipFor * 0.5) events.push({ k: "splash", size: Math.min(1, 0.3 + 0.15 * hw.H) });
    r.doused = TUNE.lipFor;
    r.barrelTime = 0;
    r.shock = Math.max(r.shock, 2);
    r.crouch = Math.max(r.crouch, 1 - r.roof / TUNE.headroom);
    r.balance -= (TUNE.lipShakes * dt) / feel.steady;
    r.v[0] += hw.nx * TUNE.lipShoves * dt;
    r.v[2] += hw.nz * TUNE.lipShoves * dt;
  }

  // ---------- white water ----------
  const churn = Math.max(hw.foam * smooth01(0.6, 1.1, hw.B) * smooth01(-1.2, -0.3, hw.sigma) * smooth01(3.4, 2.4, hw.sigma), 0);
  r.foam = ease(r.foam, churn, 9, dt);
  const beating = r.foam * smooth01(1.4, 6.5, hw.H) * 0.95;
  r.balance = Math.min(1, r.balance + (0.45 * feel.steady - (beating * 1.9) / feel.steady - TUNE.skateFalls * skates) * dt);
  if (r.balance < 0) {
    goDown(r, hw.H, events);
    return;
  }

  // ---------- the bottom ----------
  const deep = sea.depth(r.p[0], r.p[2]) + r.p[1];
  const dry = 1 - smooth01(0.05, 0.55, deep);
  r.aground = ease(r.aground, dry, 12, dt);
  if (dry > 0) {
    // Sand slows it and turns it back towards deeper water.
    const e = 5;
    const dx = sea.depth(r.p[0] + e, r.p[2]) - sea.depth(r.p[0] - e, r.p[2]);
    const dz = sea.depth(r.p[0], r.p[2] + e) - sea.depth(r.p[0], r.p[2] - e);
    const l = Math.hypot(dx, dz) || 1;
    const brake = Math.exp(-dry * 5 * dt);
    r.v[0] = r.v[0] * brake + (dx / l) * dry * 9 * dt;
    r.v[2] = r.v[2] * brake + (dz / l) * dry * 9 * dt;
    cross(r.f, h.n, right);
    const off = Math.atan2((dx / l) * right[0] + (dz / l) * right[2], (dx / l) * r.f[0] + (dz / l) * r.f[2]);
    yaw(r.f, h.n, Math.max(-1, Math.min(1, off * 2)) * 2.4 * dry * dt);
  }
}

/** Out of the air on to dry sand. It takes most of what speed he had, and both of them stay on top of it. */
function onSand(r: Rider, sea: Sea, sand: number, events: RideEvent[]): void {
  const e = 0.5;
  const [x, , z] = r.p;
  const flat = Math.hypot(r.v[0], r.v[2]);
  const into = -r.v[1];
  const along = flat > 1.5 ? Math.abs(r.v[0] * r.f[0] + r.v[2] * r.f[2]) / flat : 1;
  const keeps = Math.min(TUNE.sandKeeps, TUNE.sandMost / Math.max(0.1, flat));
  if (r.modeTime > 0.25) events.push({ k: "land", clean: smooth01(0.1, 0.8, along), airtime: r.modeTime });
  events.push({ k: "touch-down", on: "sand", hard: into, rolled: false });
  r.p[1] = sand;
  r.v = [r.v[0] * keeps, 0, r.v[2] * keeps];
  r.speed = flat * keeps;
  r.n = norm([(sea.depth(x + e, z) - sea.depth(x - e, z)) / (2 * e), 1, (sea.depth(x, z + e) - sea.depth(x, z - e)) / (2 * e)]);
  layFlat(r.f, r.n);
  r.mode = "ride";
  r.modeTime = 0;
  r.loose = 0;
  r.shock = Math.min(4, into * 0.35);
  r.crouch = Math.max(r.crouch, Math.min(1, into * 0.1));
  r.grab = 0;
  r.jet = 0;
  r.aground = 1;
  r.ashore = true;
}

function airStep(r: Rider, c: Controls, sea: Sea, t: number, dt: number, events: RideEvent[]): void {
  r.v[1] -= TUNE.airGravity * dt;
  for (let i = 0; i < 3; i++) r.p[i] += r.v[i] * dt;
  r.roof = 99;
  r.barrel = ease(r.barrel, 0, 6, dt);
  r.foam = ease(r.foam, 0, 6, dt);
  r.jet = ease(r.jet, 0, 8, dt);
  r.spray = ease(r.spray, 0, 9, dt);
  r.onFace = ease(r.onFace, 0, 2.5, dt);
  r.shock = ease(r.shock, -1, 8, dt);
  r.crouch = ease(r.crouch, c.crouch ? 1 : 0.35, 8, dt);
  r.grab = ease(r.grab, c.crouch && r.modeTime > 0.12 ? 1 : 0, 8, dt);
  r.load = 0;

  // The board levels out along its flight; the hands spin it.
  const ang = r.rail * (TUNE.spinRate * r.feel.spin) * dt;
  r.spin += ang;
  yaw(r.f, r.n, ang);
  r.turn = ease(r.turn, r.rail, 10, dt);
  const up: V3 = [r.n[0], r.n[1], r.n[2]];
  const flat = Math.hypot(r.v[0], r.v[2]) + 0.1;
  tmp[0] = (-r.v[0] * r.v[1] * 0.5) / flat / 9;
  tmp[1] = 1;
  tmp[2] = (-r.v[2] * r.v[1] * 0.5) / flat / 9;
  norm(tmp);
  for (let i = 0; i < 3; i++) up[i] = ease(up[i], tmp[i], 3.2, dt);
  norm(up);
  r.n = up;
  layFlat(r.f, r.n);

  // ---------- down again ----------
  sheetsAt(sea, r.p[0], r.p[2], t + dt, sheets);
  let hit: Sheet | null = null;
  const was = r.p[1] - r.v[1] * dt;
  for (let i = sheets.length - 1; i >= 0; i--) {
    const s = sheets[i];
    // Sheets come in turns: water's top, then a lip's underside, then its top. Only tops can be landed on.
    if (i % 2 === 0 && s.y >= r.p[1] && s.y - was < 1.4) hit = s;
  }
  r.a = r.p[0];
  r.b = r.p[2];
  // Up on the beach the sea goes on under the sand, and that is nowhere to come down.
  const sand = -sea.depth(r.p[0], r.p[2]);
  if (r.p[1] < sand && (hit ?? sheets[0]).y < sand) {
    onSand(r, sea, sand, events);
    return;
  }
  if (!hit && r.p[1] < sheets[0].y) {
    // Metres under the only water there is: he flew into the wall from inside the tube, and it has him. It does not put him on its roof.
    if (sheets[0].y - was > 1.4) {
      goDown(r, sea.state(r.a, r.b, t + dt, g0.w).H, events);
      return;
    }
    hit = sheets[0];
  }
  if (!hit) {
    if (r.modeTime > 0.25 && sheets.length > 2 && r.p[1] > sheets[0].y && r.p[1] < sheets[1].y) r.barrel = ease(r.barrel, 1, 12, dt);
    return;
  }
  const g = groundAt(sea, hit.a, hit.b, t + dt, g0);
  const into = -((r.v[0] - g.vel[0]) * g.n[0] + (r.v[1] - g.vel[1]) * g.n[1] + (r.v[2] - g.vel[2]) * g.n[2]);
  if (into < 0 && r.modeTime < 0.1) return;
  r.a = hit.a;
  r.b = hit.b;
  r.p[0] = g.p[0];
  r.p[1] = g.p[1];
  r.p[2] = g.p[2];
  r.v[0] += g.n[0] * into;
  r.v[1] += g.n[1] * into;
  r.v[2] += g.n[2] * into;
  layFlat(r.f, g.n);
  u[0] = r.v[0] - g.vel[0];
  u[1] = r.v[1] - g.vel[1];
  u[2] = r.v[2] - g.vel[2];
  const speed = len(u);
  let along = speed > 1.5 ? dot(u, r.f) / speed : 1;
  if (along < -0.35) {
    // Tail first: it is ridden out backwards and swung round.
    r.f[0] = -r.f[0];
    r.f[1] = -r.f[1];
    r.f[2] = -r.f[2];
    along = -along;
  }
  const airtime = r.modeTime;
  const hard = smooth01(5.5, 14, into);
  const clean = Math.max(0, Math.min(1, smooth01(0.1, 0.8, along) * (1 - 0.6 * hard)));
  r.balance -= ((1 - clean) * 0.75) / r.feel.steady;
  r.mode = "ride";
  r.modeTime = 0;
  r.loose = 0;
  r.n = [...g.n];
  r.shock = Math.min(4, into * 0.35);
  r.crouch = Math.max(r.crouch, Math.min(1, into * 0.1));
  r.grab = 0;
  if (airtime > 0.25) events.push({ k: "land", clean, airtime });
  if (into > 2) events.push({ k: "splash", size: Math.min(1, into / 10) });
  if (r.balance < 0.02) goDown(r, Math.max(2, g.w.H), events);
}

function fallStep(r: Rider, sea: Sea, t: number, dt: number): void {
  // Held under and carried a little way with the wave.
  const g = groundAt(sea, r.a, r.b, t, g0);
  const w = g.w;
  const churn = Math.max(0, 1 - Math.abs(w.sigma) / 2.5) * smooth01(-0.2, 0.8, w.B);
  r.a += w.nx * w.c * 0.55 * churn * dt;
  r.b += w.nz * w.c * 0.55 * churn * dt;
  const deep = Math.max(0.3, sea.depth(r.a, r.b));
  const k = Math.min(1, r.modeTime / fallLength(r));
  const under = Math.min(deep * 0.7, 0.9 + r.fallSize * 0.22) * Math.sin(Math.PI * Math.min(1, k * 1.02)) ** 0.6;
  // Under water, and never under the sand.
  const want: V3 = [g.p[0], Math.max(g.p[1] - under, TUNE.fallLies - sea.depth(r.a, r.b)), g.p[2]];
  for (let i = 0; i < 3; i++) {
    const was = r.p[i];
    r.p[i] = ease(r.p[i], want[i], 5, dt);
    r.v[i] = (r.p[i] - was) / dt;
  }
  r.speed = 0;
  r.barrel = 0;
  r.onFace = 0;
  r.foam = churn;
  r.shock = churn * 2 * Math.sin(r.modeTime * 17);
  r.spray = 0;
  r.turn = Math.sin(r.modeTime * 5.1);
  r.n = [Math.sin(r.modeTime * 2.7) * churn, 1, Math.cos(r.modeTime * 3.3) * churn];
  norm(r.n);
  layFlat(r.f, r.n);
}
