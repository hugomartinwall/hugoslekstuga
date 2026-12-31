/**
 * Ropes, bars, wires, poles and ladders: everything that is a line and not
 * a surface (land/format.ts, Line). He balances on what he comes down on,
 * hangs from what is over him, slides down a wire, swings round a bar and
 * on a rope that hangs.
 *
 * Lines that end where another of their kind begins are one line to him,
 * so a wire that sags can be a string of straight pieces.
 */
import { LEGS } from "../../content/legs";
import type { Land, LineKind } from "../../land/format";
import type { V3 } from "../../types";
import { leap } from "./air";
import { climbLine, climbTree, treeNear } from "./climb";
import { leave } from "./ground";
import { drop, pullUp, settleOn, slipFrom } from "./hands";
import { along, clamp, face, flowed, go, HANG, near1, ramp, speedOf, toward, wrap, type Body } from "./body";
import { makeEdge, makePush } from "./near";

type One = {
  k: LineKind;
  a: V3;
  b: V3;
  /** b - a, how long, and how long seen from above. */
  d: V3;
  long: number;
  flat: number;
  yaw: number;
  /** What it goes on as, past a and past b: another line's number and whether that one is met at its b. -1 nothing. */
  next: [number, number];
  turned: [boolean, boolean];
  /** Lines that hang together have the same one. */
  chain: number;
};

/** How far round him lines are kept in mind, m. */
const ROUND = 11;
const JOINT = 0.35;

const rim = makeEdge();
const tight = makePush();

export type Lines = ReturnType<typeof createLines>;

export function createLines(land: Land) {
  const all: One[] = land.lines.map((l) => {
    const d: V3 = [l.b[0] - l.a[0], l.b[1] - l.a[1], l.b[2] - l.a[2]];
    return { k: l.k, a: l.a, b: l.b, d, long: Math.max(1e-3, Math.hypot(d[0], d[1], d[2])), flat: Math.hypot(d[0], d[2]), yaw: l.yaw ?? NaN, next: [-1, -1], turned: [false, false], chain: -1 };
  });
  const family = (k: LineKind) => (k === "bar" ? "rope" : k);
  const close = (p: V3, q: V3) => Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]) < JOINT;
  all.forEach((l, i) => {
    if (l.k !== "zip" && l.k !== "rope" && l.k !== "bar") return;
    for (let end = 0; end < 2; end++) {
      const p = end ? l.b : l.a;
      all.forEach((o, j) => {
        if (j === i || l.next[end] >= 0 || family(o.k) !== family(l.k)) return;
        // Going on, not turning back: less than a right angle.
        const way = end ? 1 : -1;
        const turn = (d: number) => way * d * (l.d[0] * o.d[0] + l.d[1] * o.d[1] + l.d[2] * o.d[2]) > 0;
        if (close(p, o.a) && turn(1)) {
          l.next[end] = j;
          l.turned[end] = false;
        } else if (close(p, o.b) && turn(-1)) {
          l.next[end] = j;
          l.turned[end] = true;
        }
      });
    }
  });
  let chains = 0;
  all.forEach((l, i) => {
    if (l.chain >= 0) return;
    const stack = [i];
    l.chain = chains;
    while (stack.length) {
      const o = all[stack.pop()!];
      for (const n of o.next)
        if (n >= 0 && all[n].chain < 0) {
          all[n].chain = chains;
          stack.push(n);
        }
    }
    chains++;
  });

  const round: number[] = [];
  let cx = 1e9;
  let cy = 1e9;
  let cz = 1e9;
  function refresh(p: V3): void {
    if (Math.abs(p[0] - cx) + Math.abs(p[1] - cy) + Math.abs(p[2] - cz) < 2) return;
    cx = p[0];
    cy = p[1];
    cz = p[2];
    round.length = 0;
    all.forEach((l, i) => {
      // One that lies more than it stands is nobody's ladder.
      if ((l.k === "pole" || l.k === "ladder") && l.flat > Math.abs(l.d[1])) return;
      if (Math.min(l.a[0], l.b[0]) > cx + ROUND || Math.max(l.a[0], l.b[0]) < cx - ROUND || Math.min(l.a[2], l.b[2]) > cz + ROUND || Math.max(l.a[2], l.b[2]) < cz - ROUND) return;
      if (Math.min(l.a[1], l.b[1]) > cy + 9 || Math.max(l.a[1], l.b[1]) < cy - 7) return;
      round.push(i);
    });
  }

  const at = { u: 0, x: 0, y: 0, z: 0, d: 0 };
  /** The place on a line that is nearest to x, z, seen from above. */
  function nearest(l: One, x: number, z: number): typeof at {
    const f2 = l.flat * l.flat;
    at.u = f2 > 1e-6 ? clamp(((x - l.a[0]) * l.d[0] + (z - l.a[2]) * l.d[2]) / f2, 0, 1) : 0;
    at.x = l.a[0] + l.d[0] * at.u;
    at.y = l.a[1] + l.d[1] * at.u;
    at.z = l.a[2] + l.d[2] * at.u;
    at.d = Math.hypot(at.x - x, at.z - z);
    return at;
  }

  function axisOf(i: number, y: number, out: { x: number; z: number; low: number; high: number }): void {
    const l = all[i];
    const k = Math.abs(l.d[1]) > 1e-3 ? clamp((y - l.a[1]) / l.d[1], 0, 1) : 0;
    out.x = l.a[0] + l.d[0] * k;
    out.z = l.a[2] + l.d[2] * k;
    out.low = Math.min(l.a[1], l.b[1]);
    out.high = Math.max(l.a[1], l.b[1]);
  }

  const locked = (b: Body, i: number): boolean => b.lockLineFor > 0 && b.lockLine >= 0 && all[b.lockLine].chain === all[i].chain;

  /** Would his feet or his hands meet a line if he were there? For the help in a jump. */
  function meets(b: Body, x: number, y: number, z: number): boolean {
    for (const i of round) {
      const l = all[i];
      if (locked(b, i)) continue;
      if (l.k === "zip" || l.k === "rope" || l.k === "bar") {
        const q = nearest(l, x, z);
        const up = q.y - y;
        if ((q.d < 0.4 && up > 0.7 && up < 2.35) || (l.k !== "zip" && q.d < 0.22 && up > -0.3 && up < 0.2)) return true;
      } else if (l.k === "swing") {
        const h = clamp((y + 1.75 - l.a[1]) / (l.d[1] || -1), 0.3, 1);
        if (Math.hypot(l.a[0] + l.d[0] * h - x, l.a[1] + l.d[1] * h - y - 1.75, l.a[2] + l.d[2] * h - z) < 0.5) return true;
      } else {
        axisOf(i, y + 1, ax);
        if (Math.hypot(ax.x - x, ax.z - z) < 0.45 && y + 1.2 > ax.low && y + 1.2 < ax.high) return true;
      }
    }
    return false;
  }
  const ax = { x: 0, z: 0, low: 0, high: 0 };

  return {
    all,
    round,
    refresh,
    nearest,
    meets,
    axis: axisOf,
    /** How many are anywhere near, trees that can be climbed not counted. */
    count: () => round.length,

    /** Is there something to walk on where his feet would be? */
    under(b: Body, x: number, y: number, z: number): boolean {
      for (const i of round) {
        const l = all[i];
        if (l.k !== "rope" && l.k !== "bar") continue;
        const q = nearest(l, x, z);
        if (q.d < 0.35 && Math.abs(q.y - y) < 0.4) return true;
      }
      return false;
    },

    /** From the ground: a ladder he walks into, or over whose top he steps; with `asked`, a pole or a palm too. */
    climbOn(b: Body, asked = false): boolean {
      const { p } = b;
      const y = b.under.h;
      for (const i of round) {
        const l = all[i];
        if (l.k !== "ladder" && !(asked && l.k === "pole")) continue;
        if (locked(b, i)) continue;
        axisOf(i, y + 1, ax);
        const dx = ax.x - p[0];
        const dz = ax.z - p[2];
        const d = Math.hypot(dx, dz);
        if (l.k === "ladder") {
          const yaw = Number.isNaN(l.yaw) ? Math.atan2(dx, dz) : l.yaw;
          const fx = Math.sin(yaw);
          const fz = Math.cos(yaw);
          const to = b.len > 0.1 ? along(b, fx, fz) : asked ? Math.cos(wrap(yaw - b.yaw)) : 0;
          if (d < 0.68 && to > (asked ? 0.3 : 0.6) && ax.high > y + 1.3 && ax.low < y + 1.3 && dx * fx + dz * fz > -0.15) {
            climbLine(b, i, "ladder", yaw);
            return true;
          }
          // Over the top of it, backwards.
          axisOf(i, y - 0.6, ax);
          const ex = ax.x - p[0];
          const ez = ax.z - p[2];
          if (!asked && !b.hands.run && to < -0.6 && ax.high > y - 0.45 && ax.high < y + 1.4 && ax.low < y - 1.1 && Math.hypot(ex, ez) < 0.75 && ex * fx + ez * fz < 0.1) {
            // The rung his feet will be on; he is still up here.
            climbLine(b, i, "ladder", yaw);
            b.slip[1] = p[1] - Math.min(p[1], Math.max(ax.low, Math.min(ax.high - 1.35, y - 0.35)));
            return true;
          }
        } else if (d < 0.85 && ax.high > y + 1.5 && ax.low < y + 1.2) {
          const to = b.len > 0.1 ? (dx * b.dx + dz * b.dz) / Math.max(d, 1e-3) : (dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw)) / Math.max(d, 1e-3);
          if (to > 0.55 || d < 0.2) {
            climbLine(b, i, "pole", d > 0.05 ? Math.atan2(dx, dz) : b.yaw);
            return true;
          }
        }
      }
      if (asked && b.near.trees.n) {
        const t = treeNear(b, b.len > 0.1 ? b.dx : Math.sin(b.yaw), b.len > 0.1 ? b.dz : Math.cos(b.yaw), 0.75);
        if (t >= 0) {
          climbTree(b, t);
          return true;
        }
      }
      return false;
    },

    /** In the air: whatever is in reach of his feet or his hands. */
    grab(b: Body): boolean {
      const { p, v } = b;
      if (b.hands.down) return false;
      const s = speedOf(b);
      // He is still coming nearer, and will still be in reach of it then: no snatching at it from afar.
      const waits = (x: number, z: number, d: number, up: number, lo: number, hi: number): boolean => {
        const closing = d > 0.12 ? (v[0] * x + v[2] * z) / d : 0;
        if (closing < 1.2) return false;
        const t = Math.min(0.12, (d - 0.12) / closing);
        const then = up - v[1] * t + 0.5 * LEGS.gravity * t * t;
        return then > lo && then < hi;
      };
      const keen = (x: number, z: number, d: number): number => (d < 0.06 ? 1 : b.len > 0.1 ? along(b, x / d, z / d) : s > 0.8 ? (v[0] * x + v[2] * z) / (d * s) : 0);
      for (const i of round) {
        const l = all[i];
        if (locked(b, i)) continue;
        if (l.k === "zip" || l.k === "rope" || l.k === "bar") {
          if (l.flat < 0.2) continue;
          const q = nearest(l, p[0], p[2]);
          if (q.d > 0.9) continue;
          const up = q.y - p[1];
          if (l.k !== "zip" && v[1] < 0.8 && up < 0.3 && up > -0.12 + v[1] * b.dt * 1.6 && q.d < 0.36) {
            stepOn(b, i, q.u);
            return true;
          }
          // Best over his head, but he takes it before his chest too.
          if (up < 0.45 || up > 2.42) continue;
          const to = keen(q.x - p[0], q.z - p[2], q.d);
          if (q.d > (to > 0.3 ? 0.82 : 0.42) || (to < -0.35 && q.d > 0.15)) continue;
          if (waits(q.x - p[0], q.z - p[2], q.d, up, Math.min(up - 0.02, 1.5), 2.32)) continue;
          // With the floor close under it there is nothing to hang there for.
          if (b.near.height(q.x, q.y - 0.3, q.z, 0.12, 0, (l.k === "zip" ? 1.35 : 1.9) - 0.3) > -Infinity) continue;
          if (l.k === "zip") {
            hookOn(b, i, q.u);
            return true;
          }
          if (l.k === "bar" && l.flat > 0.3) {
            barOn(b, i, q.u);
            return true;
          }
          ropeOn(b, i, q.u);
          return true;
        }
        if (l.k === "swing") {
          const h = clamp((p[1] + 1.75 - l.a[1]) / (l.d[1] || -1), 0.32, 1);
          const x = l.a[0] + l.d[0] * h - p[0];
          const y = l.a[1] + l.d[1] * h - p[1] - 1.75;
          const z = l.a[2] + l.d[2] * h - p[2];
          const d = Math.hypot(x, z);
          if (d > 0.95 || y > 0.55 || y < -0.9) continue;
          const to = keen(x, z, d);
          if (d > (to > 0.2 ? 0.95 : 0.5) || waits(x, z, d, 1.75, 0, 9)) continue;
          swingOn(b, i, h);
          return true;
        }
        axisOf(i, p[1] + 1, ax);
        const dx = ax.x - p[0];
        const dz = ax.z - p[2];
        const d = Math.hypot(dx, dz);
        if (d > 0.9 || p[1] + 1.35 < ax.low || p[1] + 0.9 > ax.high) continue;
        const to = keen(dx, dz, d);
        if (d > (to > 0.3 ? 0.88 : 0.45) || to < -0.4 || (d > 0.5 && waits(dx, dz, d, p[1], ax.low - 1.3, ax.high - 0.95))) continue;
        if (l.k === "ladder") {
          const yaw = Number.isNaN(l.yaw) ? Math.atan2(dx, dz) : l.yaw;
          // From behind there is no getting on to it.
          if (dx * Math.sin(yaw) + dz * Math.cos(yaw) < -0.12) continue;
          climbLine(b, i, "ladder", yaw);
        } else climbLine(b, i, "pole", d > 0.05 ? Math.atan2(dx, dz) : b.yaw);
        return true;
      }
      if (b.near.trees.n && b.lock <= 0) {
        // Only one he would run into: past the others he goes by.
        const x = b.len > 0.1 ? b.dx : s > 1 ? v[0] / s : Math.sin(b.yaw);
        const z = b.len > 0.1 ? b.dz : s > 1 ? v[2] / s : Math.cos(b.yaw);
        const t = treeNear(b, x, z, 0.52, 0.86);
        if (t >= 0) {
          climbTree(b, t);
          return true;
        }
      }
      return false;
    },
  };
}

const lineOf = (b: Body): One => b.lines.all[b.line];
const fabricOf = (l: One) => (l.k === "rope" || l.k === "swing" ? ("cloth" as const) : ("metal" as const));

function quiet(b: Body): void {
  b.v[0] = b.v[1] = b.v[2] = 0;
  b.lift = 0;
  b.plant = 0;
  b.dive = false;
  b.ran.on = false;
  b.kicked.on = false;
}

/** Off a line, going like this. */
function off(b: Body, x: number, y: number, z: number, lock = 0.5): void {
  const line = b.line;
  b.under.h = b.p[1];
  b.lifts = 0;
  const at = b.p[1];
  leave(b);
  b.from = at;
  b.top = at;
  b.grace = 0;
  b.v[0] = x;
  b.v[1] = y;
  b.v[2] = z;
  b.pace = Math.hypot(x, z);
  b.lockLine = line;
  b.lockLineFor = lock;
  b.asked = 0;
  b.tell.push({ k: "line-off", speed: Math.hypot(x, y, z) });
}

/** Past an end of it: on to the next piece, or false. `b.s` is metres along from a. */
function goOn(b: Body, l: One): boolean {
  const end = b.s < 0 ? 0 : 1;
  const n = l.next[end];
  if (n < 0) return false;
  const past = end ? b.s - l.long : -b.s;
  const o = b.lines.all[n];
  b.line = n;
  if (l.turned[end]) {
    b.s = o.long - past;
    if (end === 1) {
      b.way = -b.way;
      b.pace2 = -b.pace2;
    }
  } else {
    b.s = past;
    if (end === 0) {
      b.way = -b.way;
      b.pace2 = -b.pace2;
    }
  }
  return true;
}

// ---------------------------------------------------------------- on it

function stepOn(b: Body, i: number, u: number): void {
  const l = b.lines.all[i];
  const f = l.flat || 1;
  const fx = l.d[0] / f;
  const fz = l.d[2] / f;
  const s = b.v[0] * fx + b.v[2] * fz;
  const hard = Math.max(0, -b.v[1]);
  b.line = i;
  b.s = u * l.long;
  b.pace2 = clamp(s, -LEGS.balance, LEGS.balance);
  // Coming at it from the side, he has some way to go before he is still.
  b.lean = clamp((b.v[0] * -fz + b.v[2] * fx) * 0.08, -0.45, 0.45);
  slipFrom(b, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u, l.a[2] + l.d[2] * u, fx * b.pace2, 0, fz * b.pace2);
  quiet(b);
  b.under.fabric = fabricOf(l);
  b.under.hold = 0;
  b.shock = Math.max(b.shock, hard);
  go(b, "balance");
  b.tell.push({ k: "line-on", line: l.k === "rope" ? "rope" : "bar" });
}

export function balanceStep(b: Body): void {
  const { p, v, dt } = b;
  let l = lineOf(b);
  const f = l.flat || 1;
  const fx = l.d[0] / f;
  const fz = l.d[2] / f;
  const was: V3 = [p[0], p[1], p[2]];
  const on = along(b, fx, fz);
  const across = along(b, -fz, fx);
  b.under.h = p[1];
  if (b.asked > 0) {
    const i = b.line;
    v[0] = fx * b.pace2;
    v[2] = fz * b.pace2;
    b.lifts = 0;
    leap(b);
    b.lockLine = i;
    b.lockLineFor = 0.35;
    return;
  }
  if (b.hands.down && !b.wasDown && !b.carry) {
    // Down under it, by his hands.
    if (b.near.height(p[0], p[1] - HANG, p[2], 0.15, HANG - 0.1, 0.05) === -Infinity) ropeOn(b, b.line, b.s / l.long);
    else off(b, fx * b.pace2, 0, fz * b.pace2);
    return;
  }
  const top = LEGS.balance * Math.min(1, b.len * 1.3) * (b.carry ? LEGS.carrying : 1);
  b.pace2 = toward(b.pace2, Math.abs(on) > 0.3 ? Math.sign(on) * top : 0, 15 * dt);
  b.s += b.pace2 * dt;
  // Pushed sideways for too long he goes over that way. Otherwise he finds the middle again.
  if (Math.abs(across) > 0.72 && Math.abs(on) < 0.62) b.lean += Math.sign(across) * dt * 1.75;
  else b.lean = toward(b.lean, 0, 1.4 * dt);
  b.k = Math.min(1, Math.abs(b.lean));
  b.side = b.lean > 0.02 ? 1 : b.lean < -0.02 ? -1 : 0;
  if (Math.abs(b.lean) >= 1) {
    const s = Math.sign(b.lean);
    off(b, -fz * s * 1.5 + fx * b.pace2, 0.4, fx * s * 1.5 + fz * b.pace2, 0.7);
    return;
  }
  if (b.s < 0 || b.s > l.long) {
    if (!goOn(b, l)) {
      const way = b.s < 0 ? -1 : 1;
      const x = (way < 0 ? l.a[0] : l.b[0]) + fx * way * 0.22;
      const y = way < 0 ? l.a[1] : l.b[1];
      const z = (way < 0 ? l.a[2] : l.b[2]) + fz * way * 0.22;
      if (b.near.under(x, y, z, 0.3, 0.55, 0.6, b.under)) {
        const s = Math.abs(b.pace2);
        v[0] = fx * way * s;
        v[2] = fz * way * s;
        v[1] = 0;
        b.lifts = 0;
        b.tell.push({ k: "line-off", speed: s });
        go(b, "ground");
        return;
      }
      // It ends in the air. He stops there, unless he means it.
      b.s = clamp(b.s, 0, l.long);
      b.insist += dt;
      if (b.insist > 0.35 && on * way > 0.5) {
        b.insist = 0;
        off(b, fx * way * 2.4, 0, fz * way * 2.4);
        return;
      }
      b.pace2 = 0;
    } else l = lineOf(b);
  } else b.insist = Math.max(0, b.insist - dt * 0.3);
  const u = b.s / l.long;
  settleOn(b, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u, l.a[2] + l.d[2] * u, 12);
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  b.slope = near1(b.slope, (l.d[1] / (l.flat || 1)) * (b.pace2 < 0 ? -1 : 1), 8, dt);
  if (Math.abs(b.pace2) > 0.3) face(b, fx * Math.sign(b.pace2), fz * Math.sign(b.pace2), 9);
  else if (Math.abs(Math.sin(b.yaw) * fx + Math.cos(b.yaw) * fz) < 0.95) face(b, fx * (Math.sin(b.yaw) * fx + Math.cos(b.yaw) * fz < 0 ? -1 : 1), fz * (Math.sin(b.yaw) * fx + Math.cos(b.yaw) * fz < 0 ? -1 : 1), 5);
  b.from = p[1];
  b.top = p[1];
  b.stride += (Math.abs(b.pace2) * dt) / 1.5;
  const half = Math.floor(b.stride * 2);
  if (half !== b.foot) {
    b.foot = half;
    b.tell.push({ k: "step", on: b.under.fabric, foot: half % 2 === 0 ? -1 : 1, hard: 0.3 });
  }
}

// ---------------------------------------------------------------- under it, by the hands

function ropeOn(b: Body, i: number, u: number): void {
  const l = b.lines.all[i];
  const s = b.v[0] * (l.d[0] / (l.flat || 1)) + b.v[2] * (l.d[2] / (l.flat || 1));
  const hard = Math.hypot(b.v[0], b.v[1], b.v[2]);
  b.line = i;
  b.s = clamp(u, 0, 1) * l.long;
  slipFrom(b, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u - HANG, l.a[2] + l.d[2] * u);
  b.hang = "line";
  quiet(b);
  b.pace2 = clamp(s * 0.4, -2, 2);
  b.lean = clamp(hard * 0.06, 0, 0.5);
  b.insist = 0;
  b.halt = 0;
  go(b, "hang");
  b.asked = 0;
  b.edge.fabric = fabricOf(l);
  b.tell.push({ k: "line-on", line: "rope" });
}

export function ropeStep(b: Body): void {
  const { p, v, dt, near } = b;
  let l = lineOf(b);
  const f = l.flat || 1;
  const fx = l.d[0] / f;
  const fz = l.d[2] / f;
  const was: V3 = [p[0], p[1], p[2]];
  const on = along(b, fx, fz);
  const across = along(b, -fz, fx);
  if (b.time > 0.06) {
    if (b.hands.down && !b.wasDown) {
      drop(b);
      return;
    }
    if (b.asked > 0) {
      b.asked = 0;
      if (Math.abs(across) > 0.5 && Math.abs(across) > Math.abs(on)) {
        const s = Math.sign(across);
        off(b, -fz * s * 3.6, 5, fx * s * 3.6);
        b.tell.push({ k: "leap", on: b.edge.fabric, wall: false });
        return;
      }
      // Up on top of it.
      const y = l.a[1] + (l.d[1] * b.s) / l.long;
      if (near.fits(p[0], y + 0.05, p[2], 1.6, 0.5, 0.25)) {
        rim.p[0] = p[0];
        rim.p[1] = y;
        rim.p[2] = p[2];
        rim.at[0] = p[0];
        rim.at[1] = y + 0.06;
        rim.at[2] = p[2];
        rim.nx = -Math.sin(b.yaw);
        rim.nz = -Math.cos(b.yaw);
        rim.room = 2;
        rim.fabric = b.edge.fabric;
        b.lockLineFor = 0;
        pullUp(b, rim, false);
        return;
      }
    }
  }
  const top = LEGS.shimmy * (b.hands.run ? 1.35 : 1);
  b.halt = Math.abs(b.halt) < dt ? 0 : b.halt - Math.sign(b.halt) * dt;
  b.pace2 = near1(b.pace2, Math.abs(on) > 0.3 && b.halt * on <= 0 ? Math.sign(on) * top * Math.min(1, b.len * 1.2) : 0, 9, dt);
  b.s += b.pace2 * dt;
  if (b.s < 0.1 || b.s > l.long - 0.1) {
    const way = b.s < 0.1 ? -1 : 1;
    if (l.next[way < 0 ? 0 : 1] < 0) {
      b.s = clamp(b.s, 0.1, Math.max(0.1, l.long - 0.1));
      b.pace2 = 0;
      // The platform it is tied to.
      if (on * way > 0.4 && near.edge(p[0], p[1], p[2], fx * way, fz * way, 1.2, 2.75, 0.95, 1, rim, 0.45)) {
        b.lockLine = b.line;
        b.lockLineFor = 0.5;
        pullUp(b, rim, false);
        return;
      }
      // Nothing to pull himself up on, but a floor not far below: he lets go of the end, going on.
      b.insist = on * way > 0.5 ? b.insist + dt : 0;
      if (b.insist > 0.2 && near.height(p[0] + fx * way * 0.6, p[1], p[2] + fz * way * 0.6, 0.12, 0.2, 2.6) > -Infinity) {
        off(b, fx * way * 2.6, 0, fz * way * 2.6, 0.6);
        return;
      }
    } else if (b.s < 0 || b.s > l.long) {
      goOn(b, l);
      l = lineOf(b);
    }
  }
  const u = b.s / l.long;
  settleOn(b, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u - HANG, l.a[2] + l.d[2] * u, 12);
  if (near.push(p[0], p[1], p[2], 0.7, 1.6, 0.24, tight) && tight.depth > 0.05) {
    // Something in the way of his body: no further.
    b.s -= b.pace2 * dt;
    b.halt = Math.sign(b.pace2) * 0.4;
    b.pace2 = 0;
  }
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  if (Math.abs(b.pace2) > 0.2) face(b, fx * Math.sign(b.pace2), fz * Math.sign(b.pace2), 7);
  b.lean = near1(b.lean, 0, 1.6, dt);
  if (near.under(p[0], p[1], p[2], 0.15, 0.24, 0.02, b.under)) {
    b.lifts = 0;
    b.from = b.under.h;
    b.lockLine = b.line;
    b.lockLineFor = 0.5;
    go(b, "ground");
    return;
  }
  b.from = p[1];
  b.top = p[1];
  b.stride += (Math.abs(b.pace2) * dt) / 0.9;
  const half = Math.floor(b.stride * 2);
  if (half !== b.foot) {
    b.foot = half;
    b.tell.push({ k: "hand", on: b.edge.fabric, hard: 0.8 });
  }
}

// ---------------------------------------------------------------- a wire down

function hookOn(b: Body, i: number, u: number): void {
  const l = b.lines.all[i];
  const s = (b.v[0] * l.d[0] + b.v[1] * l.d[1] + b.v[2] * l.d[2]) / l.long;
  b.line = i;
  b.s = u * l.long;
  // Down, always; on a level one, the way he came.
  b.way = Math.abs(l.d[1]) > 0.02 * l.long ? (l.d[1] < 0 ? 1 : -1) : s < 0 ? -1 : 1;
  const keep = Math.max(2.6, s * b.way);
  const f = (keep * b.way) / l.long;
  slipFrom(b, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u - HANG, l.a[2] + l.d[2] * u, l.d[0] * f, l.d[1] * f, l.d[2] * f);
  quiet(b);
  b.pace2 = keep;
  b.angle = 0;
  b.hop = false;
  go(b, "zip");
  b.asked = 0;
  b.edge.fabric = "metal";
  b.tell.push({ k: "line-on", line: "zip" });
  flowed(b);
}

export function zipStep(b: Body): void {
  const { p, v, dt, near } = b;
  let l = lineOf(b);
  const fall = (-l.d[1] * b.way) / l.long;
  b.pace2 = clamp(b.pace2 + (13 * fall + 0.7 - 0.0205 * b.pace2 * b.pace2) * dt, 1.2, LEGS.zipTop);
  let vx = ((l.d[0] * b.way) / l.long) * b.pace2;
  let vy = ((l.d[1] * b.way) / l.long) * b.pace2;
  let vz = ((l.d[2] * b.way) / l.long) * b.pace2;
  if (b.time > 0.12) {
    if (b.asked > 0) {
      off(b, vx, Math.max(vy, -1) + 5.4, vz, 0.8);
      b.tell.push({ k: "leap", on: "metal", wall: false });
      return;
    }
    if (b.hands.down && !b.wasDown) {
      off(b, vx, Math.max(vy, -3), vz, 0.8);
      return;
    }
  }
  b.s += b.way * b.pace2 * dt;
  if (b.s < 0 || b.s > l.long) {
    if (goOn(b, l)) {
      b.pace2 = Math.abs(b.pace2);
      l = lineOf(b);
    } else {
      // The end of it. On to his feet, running.
      const s = Math.min(1, 9 / b.pace2);
      off(b, vx * s, 1.2, vz * s, 1.2);
      return;
    }
  }
  vx = ((l.d[0] * b.way) / l.long) * b.pace2;
  vy = ((l.d[1] * b.way) / l.long) * b.pace2;
  vz = ((l.d[2] * b.way) / l.long) * b.pace2;
  // His legs trail the faster he goes, and swing a little.
  b.angle = near1(b.angle, 0.1 + 0.03 * b.pace2, 2.5, dt);
  const f = l.flat || 1;
  const back = Math.sin(b.angle) * HANG;
  const down = Math.cos(b.angle) * HANG;
  const u = b.s / l.long;
  settleOn(b, l.a[0] + l.d[0] * u - ((l.d[0] * b.way) / f) * back, l.a[1] + l.d[1] * u - down, l.a[2] + l.d[2] * u - ((l.d[2] * b.way) / f) * back, 11);
  v[0] = vx;
  v[1] = vy;
  v[2] = vz;
  face(b, l.d[0] * b.way, l.d[2] * b.way, 10);
  b.slope = near1(b.slope, (l.d[1] * b.way) / f, 6, dt);
  b.from = p[1];
  b.top = p[1];
  b.flowFor = 0;
  // His feet come down on something: only once he has had nothing under them. Over the floor he set out from, and its rail, he lifts his knees.
  const floor = near.height(p[0], p[1], p[2], 0.22, 1.1, b.hop ? 0.02 - Math.min(0, vy) * dt : 0.5);
  if (!b.hop && floor === -Infinity) b.hop = true;
  const hand = l.a[1] + l.d[1] * u;
  if (floor > p[1] && !b.hop && hand - floor > 1.3) {
    p[1] = Math.min(floor, p[1] + 5 * dt);
    b.slip[1] = p[1] - (hand - down);
    b.slipV[1] = 0;
  } else if (floor > -Infinity && (b.hop || hand - floor <= 1.3) && near.under(p[0], p[1], p[2], 0.22, Math.max(0.02, floor - p[1] + 0.01), 0.03 - Math.min(0, vy) * dt, b.under)) {
    const s = Math.min(1, 9 / Math.max(1, b.pace2));
    b.tell.push({ k: "line-off", speed: b.pace2 });
    b.lockLine = b.line;
    b.lockLineFor = 1.2;
    v[0] = vx * s;
    v[2] = vz * s;
    v[1] = 0;
    b.lifts = 0;
    b.from = b.under.h;
    b.shock = Math.max(b.shock, 4);
    b.tell.push({ k: "touch-down", on: b.under.fabric, hard: 4, rolled: false });
    go(b, "ground");
    return;
  }
  // Something in the way that would take him off it. The rail of the place he set out from is not that: he has his knees up.
  if (b.time > 0.5 && near.push(p[0], p[1], p[2], 0.95, 1.6, 0.22, tight) && tight.depth > 0.12 && vx * tight.n[0] + vz * tight.n[2] < -0.5 * b.pace2) {
    const into = Math.min(0, vx * tight.n[0] + vz * tight.n[2]);
    off(b, (vx - tight.n[0] * into) * 0.5 + tight.n[0] * 1.2, Math.min(vy, 0), (vz - tight.n[2] * into) * 0.5 + tight.n[2] * 1.2, 1);
  }
}

// ---------------------------------------------------------------- round a bar

/** From his hands to the middle of him: what a pendulum of him is long. */
const PENDULUM = 1.2;

function barOn(b: Body, i: number, u: number): void {
  const l = b.lines.all[i];
  const nx = -l.d[2] / (l.flat || 1);
  const nz = l.d[0] / (l.flat || 1);
  let s = b.v[0] * nx + b.v[2] * nz;
  const want = along(b, nx, nz);
  // On the way he is going, whatever the stick says by then; it only counts when he drops on to it.
  b.way = Math.abs(s) > 1.2 ? Math.sign(s) : Math.abs(want) > 0.3 ? Math.sign(want) : s < 0 ? -1 : 1;
  s *= b.way;
  b.line = i;
  b.s = clamp(u * l.long, Math.min(0.25, l.long / 2), Math.max(l.long - 0.25, l.long / 2));
  const x = l.a[0] + (l.d[0] * b.s) / l.long;
  const y = l.a[1] + (l.d[1] * b.s) / l.long;
  const z = l.a[2] + (l.d[2] * b.s) / l.long;
  // Where his feet are now says how far he is swung already.
  const ahead = ((b.p[0] - x) * nx + (b.p[2] - z) * nz) * b.way;
  b.angle = clamp(Math.asin(clamp(ahead / HANG, -0.9, 0.9)), -0.9, 0.9);
  b.omega = clamp(s / 1.6 + Math.max(0, -b.v[1]) * 0.12, -1, 5);
  const hard = Math.hypot(b.v[0], b.v[1], b.v[2]);
  b.hang = "line";
  b.hop = true;
  const f = b.omega * HANG;
  slipFrom(b, x + nx * b.way * Math.sin(b.angle) * HANG, y - Math.cos(b.angle) * HANG, z + nz * b.way * Math.sin(b.angle) * HANG, nx * b.way * Math.cos(b.angle) * f, Math.sin(b.angle) * f, nz * b.way * Math.cos(b.angle) * f);
  quiet(b);
  go(b, "swing");
  b.asked = 0;
  b.edge.fabric = "metal";
  b.tell.push({ k: "hand", on: "metal", hard: clamp(hard, 1, 9) }, { k: "line-on", line: "bar" });
  flowed(b);
}

// ---------------------------------------------------------------- on a rope that hangs

function swingOn(b: Body, i: number, h: number): void {
  const l = b.lines.all[i];
  // Not at the very end of it: his feet want some too.
  const r = clamp(h * l.long, Math.min(1, l.long * 0.35), Math.max(l.long - 0.35, l.long * 0.5));
  b.line = i;
  b.s = r;
  for (let k = 0; k < 3; k++) {
    b.q[k] = l.a[k] + (l.d[k] / l.long) * r;
    b.a[k] = b.v[k];
  }
  // The rope takes the part of his way that is not across it.
  const into = (b.a[0] * l.d[0] + b.a[1] * l.d[1] + b.a[2] * l.d[2]) / l.long;
  // It is the middle of him that keeps its speed: nearer to where it hangs, his hands go slower.
  const mine = r / (r + MIDDLE);
  for (let k = 0; k < 3; k++) b.a[k] = (b.a[k] - (l.d[k] / l.long) * into) * mine;
  const more = (r + GRIP) / r;
  slipFrom(b, b.q[0] + (l.d[0] / l.long) * GRIP, b.q[1] + (l.d[1] / l.long) * GRIP, b.q[2] + (l.d[2] / l.long) * GRIP, b.a[0] * more, b.a[1] * more, b.a[2] * more);
  const hard = Math.hypot(b.v[0], b.v[1], b.v[2]);
  b.hang = "line";
  b.hop = false;
  quiet(b);
  go(b, "swing");
  b.asked = 0;
  b.edge.fabric = "cloth";
  b.tell.push({ k: "hand", on: "cloth", hard: clamp(hard, 1, 9) }, { k: "line-on", line: "swing" });
  flowed(b);
}
/** From his hands down to where his feet are, on a hanging rope: he holds it before his chest. And to the middle of him. */
const GRIP = 1.72;
const MIDDLE = 0.8;

export function swingStep(b: Body): void {
  if (b.hop) barStep(b);
  else hangingStep(b);
}

function barStep(b: Body): void {
  const { p, v, dt, near } = b;
  const l = lineOf(b);
  const nx = (-l.d[2] / (l.flat || 1)) * b.way;
  const nz = (l.d[0] / (l.flat || 1)) * b.way;
  const was: V3 = [p[0], p[1], p[2]];
  const to = along(b, nx, nz);
  b.omega -= (LEGS.gravity / PENDULUM) * Math.sin(b.angle) * dt;
  // A body that wants to swing swings: legs forward on the way up, back on the way back.
  if (to > 0.25 && b.omega > 0 && b.angle < 0.9) b.omega += 4.2 * dt;
  else if (to < -0.25 && b.omega < 0 && b.angle > -0.9) b.omega -= 4.2 * dt;
  else if (Math.abs(to) < 0.2) b.omega *= Math.exp(-1.1 * dt);
  b.omega *= Math.exp(-0.18 * dt);
  b.angle += b.omega * dt;
  if (Math.abs(b.angle) > 1.35) {
    b.angle = Math.sign(b.angle) * 1.35;
    b.omega *= -0.1;
  }
  const s = b.omega * 1.7;
  if (b.time > 0.1) {
    if (b.asked > 0) {
      // Let go on the way up and it throws him; at the bottom, or on the way back, it hardly does.
      const back = b.angle < -0.25 && b.omega < 0 && to < -0.2;
      const way = back ? -1 : 1;
      const good = ramp(0.08, 0.5, b.angle * way) * ramp(1.3, 1.05, b.angle * way) * ramp(-0.4, 1.4, b.omega * way);
      const f = 3.1 + 2.5 * good;
      off(b, nx * way * f, 4.3 + 2.1 * good, nz * way * f, 0.7);
      b.yaw = Math.atan2(nx * way, nz * way);
      b.tell.push({ k: "leap", on: "metal", wall: false });
      return;
    }
    if (b.hands.down && !b.wasDown) {
      off(b, nx * Math.cos(b.angle) * s, Math.sin(b.angle) * s, nz * Math.cos(b.angle) * s, 0.7);
      return;
    }
  }
  const u = b.s / l.long;
  const x = l.a[0] + l.d[0] * u + nx * Math.sin(b.angle) * HANG;
  const y = l.a[1] + l.d[1] * u - Math.cos(b.angle) * HANG;
  const z = l.a[2] + l.d[2] * u + nz * Math.sin(b.angle) * HANG;
  settleOn(b, x, y, z, 11);
  const mx = p[0] - nx * Math.sin(b.angle) * HANG * 0.5;
  const mz = p[2] - nz * Math.sin(b.angle) * HANG * 0.5;
  if (near.push(mx, p[1] + HANG * 0.5 * (Math.cos(b.angle) - 1), mz, 0.55, 1.5, 0.24, tight) && tight.depth > 0.06 && (tight.n[0] * nx + tight.n[2] * nz) * b.omega < 0) {
    b.omega *= -0.3;
    b.angle += b.omega * dt * 2;
  }
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  b.k = b.angle;
  face(b, nx, nz, 11);
  if (near.under(p[0], p[1], p[2], 0.15, 0.24, 0.02, b.under) && b.time > 0.05) {
    v[1] = 0;
    b.lifts = 0;
    b.from = b.under.h;
    b.lockLine = b.line;
    b.lockLineFor = 0.5;
    b.tell.push({ k: "line-off", speed: Math.abs(s) });
    go(b, "ground");
    return;
  }
  b.from = p[1];
  b.top = p[1];
  b.flowFor = Math.min(b.flowFor, 0.6);
}

function hangingStep(b: Body): void {
  const { p, v, q, a: u, dt, near } = b;
  const l = lineOf(b);
  const was: V3 = [p[0], p[1], p[2]];
  const r = b.s;
  u[1] -= 13.5 * dt;
  if (b.len > 0.2) {
    // Pulling and pushing with the whole body: enough to get it going, not enough to go round.
    const low = ramp(0.75, 0.35, 1 - (l.a[1] - q[1]) / r);
    const with_ = b.dx * u[0] + b.dz * u[2] > -0.2;
    const push = (with_ ? 5 : 2.6) * low * b.len;
    u[0] += b.dx * push * dt;
    u[2] += b.dz * push * dt;
  }
  const slow = Math.exp(-0.1 * dt);
  let x = q[0] + u[0] * dt - l.a[0];
  let y = q[1] + u[1] * dt - l.a[1];
  let z = q[2] + u[2] * dt - l.a[2];
  const d = Math.hypot(x, y, z) || 1;
  x /= d;
  y /= d;
  z /= d;
  q[0] = l.a[0] + x * r;
  q[1] = l.a[1] + y * r;
  q[2] = l.a[2] + z * r;
  const into = u[0] * x + u[1] * y + u[2] * z;
  u[0] = (u[0] - x * into) * slow;
  u[1] = (u[1] - y * into) * slow;
  u[2] = (u[2] - z * into) * slow;
  const more = (r + MIDDLE) / r;
  const s = Math.hypot(u[0], u[2]) * more;
  if (b.time > 0.12) {
    if (b.asked > 0) {
      let wx = b.len > 0.2 ? b.dx : s > 0.5 ? (u[0] * more) / s : Math.sin(b.yaw);
      let wz = b.len > 0.2 ? b.dz : s > 0.5 ? (u[2] * more) / s : Math.cos(b.yaw);
      const on = s > 0.5 ? ((wx * u[0] + wz * u[2]) * more) / s : 1;
      if (on < 0) {
        wx *= 0.5;
        wz *= 0.5;
      }
      off(b, u[0] * more + wx * 1.2, Math.max(u[1], 0) * more * 0.8 + 4.4, u[2] * more + wz * 1.2, 0.9);
      face(b, b.v[0], b.v[2]);
      b.tell.push({ k: "leap", on: "cloth", wall: false });
      return;
    }
    if (b.hands.down && !b.wasDown) {
      off(b, u[0] * more, u[1] * more, u[2] * more, 0.9);
      return;
    }
  }
  settleOn(b, q[0] + x * GRIP, q[1] + y * GRIP, q[2] + z * GRIP, 11);
  if (near.push(p[0], p[1], p[2], 0.5, 1.6, 0.26, tight) && tight.depth > 0.03) {
    const n = tight.n;
    const w = u[0] * n[0] + u[1] * n[1] + u[2] * n[2];
    if (w < 0) for (let i = 0; i < 3; i++) u[i] -= n[i] * w * 1.3;
    for (let i = 0; i < 3; i++) q[i] += n[i] * Math.min(tight.depth, 0.08);
  }
  for (let i = 0; i < 3; i++) v[i] = (p[i] - was[i]) / dt;
  // How far it is swung out, along the way he faces.
  b.angle = Math.asin(clamp(x * Math.sin(b.yaw) + z * Math.cos(b.yaw), -1, 1));
  b.k = b.angle;
  if (b.len > 0.3) face(b, b.dx, b.dz, 5);
  if (near.under(p[0], p[1], p[2], 0.15, 0.3, 0.02, b.under) && b.time > 0.12) {
    b.v[1] = 0;
    b.lifts = 0;
    b.from = b.under.h;
    b.lockLine = b.line;
    b.lockLineFor = 0.6;
    b.tell.push({ k: "line-off", speed: s });
    go(b, "ground");
    return;
  }
  b.from = p[1];
  b.top = p[1];
  b.flowFor = Math.min(b.flowFor, 0.6);
}
