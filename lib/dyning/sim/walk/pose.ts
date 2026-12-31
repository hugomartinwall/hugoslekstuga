/**
 * What the body has to know to look like what the walker does: one
 * WalkPose, filled in after every step, everything in it eased.
 *
 * Hands that go along something (a rope, an edge, a ladder) do it as hands
 * do: each stays where it holds for the greater part of a stride and then
 * goes past the other. That follows from `stride` and nothing else, so it
 * runs backwards when he does.
 */
import { LEGS } from "../../content/legs";
import type { V3, WalkPose } from "../../types";
import { clamp, near1, smooth, wrap, type Body } from "./body";

/** Where a hand is on the way it goes, from the middle of him: `off` is nought for one hand and a half for the other, `reach` what one stride covers. */
function along(stride: number, off: number, reach: number): number {
  const w = stride + off;
  const n = Math.floor(w);
  return (n + smooth(clamp((w - n - 0.62) / 0.38, 0, 1)) - w + 0.31) * reach;
}

export function posing(b: Body, pose: WalkPose, wasYaw: number): void {
  const { v, dt } = b;
  const fx = Math.sin(b.yaw);
  const fz = Math.cos(b.yaw);
  pose.move = b.move;
  pose.time = b.time;
  pose.k = b.k;
  const m = b.move;
  const onFeet = m === "ground" || m === "slide" || m === "land" || m === "roll" || m === "tumble";
  const speed = m === "zip" ? b.pace2 : m === "climb" ? 0 : m === "balance" ? Math.abs(b.pace2) : v[0] * fx + v[2] * fz;
  pose.speed = onFeet || m === "zip" || m === "balance" ? speed : near1(pose.speed, speed, 30, dt);
  pose.rise = onFeet ? b.lifts : m === "climb" ? b.pace2 : v[1];
  pose.turn = near1(pose.turn, clamp(wrap(b.shown - wasYaw) / dt, -16, 16), 16, dt);
  pose.slope = b.slope;
  pose.stride = b.stride;
  pose.side = b.side;
  pose.flip = b.flip;
  pose.spin = b.spin;
  const low = clamp((LEGS.tall - b.tall) / (LEGS.tall - LEGS.crouched), 0, 1);
  pose.crouch = m === "ground" ? low : near1(pose.crouch, m === "slide" || m === "roll" ? 1 : m === "land" ? low : 0, 12, dt);
  pose.shock = b.shock;
  pose.carry = b.carry;
  pose.wet = b.wet;
  pose.puff = b.puff;
  grips(b, pose, fx, fz);
}

/** The two places are the pose's own and are written over: whoever keeps one copies it. */
const kept = new WeakMap<WalkPose, [V3, V3]>();
function hold(pose: WalkPose, hand: 0 | 1, x: number, y: number, z: number): void {
  let two = kept.get(pose);
  if (!two) kept.set(pose, (two = [[0, 0, 0], [0, 0, 0]]));
  const g = two[hand];
  g[0] = x;
  g[1] = y;
  g[2] = z;
  pose.grip[hand] = g;
}

function grips(b: Body, pose: WalkPose, fx: number, fz: number): void {
  const { p } = b;
  pose.grip[0] = pose.grip[1] = null;
  pose.ledge = 0;
  // His right, level.
  const rx = -fz;
  const rz = fx;
  const e = b.edge;
  switch (b.move) {
    case "ground": {
      // Up a bank on all fours: his hands are on it before him.
      if (b.under.steep <= LEGS.steep || b.slope < 0.6) return;
      for (const h of [0, 1] as const) {
        const f = 0.5 + 0.5 * along(b.stride, h ? 0.5 : 0, 0.8);
        const s = h ? 0.24 : -0.24;
        const x = p[0] + fx * f + rx * s;
        const z = p[2] + fz * f + rz * s;
        const y = b.near.height(x, b.under.h + b.slope * f, z, 0.05, 0.6, 0.8);
        if (y > -Infinity) hold(pose, h, x, y + 0.03, z);
      }
      return;
    }
    case "vault": {
      pose.ledge = e.p[1] - p[1];
      const near = b.k > 0.08 && b.k < b.s + 0.24;
      if (near) hold(pose, b.side < 0 ? 0 : 1, b.q[0], b.q[1], b.q[2]);
      return;
    }
    case "wallup":
      if (e.p[1] > 1e5) return;
      pose.ledge = e.p[1] - p[1];
      return;
    case "mantle": {
      pose.ledge = e.p[1] - p[1];
      if (b.k > 0.9) return;
      const tx = -e.nz;
      const tz = e.nx;
      // Seen from in front of it, left and right of where he goes over.
      const s = tx * rx + tz * rz < 0 ? -1 : 1;
      const wide = 0.25 * s;
      const x = e.p[0] - e.nx * 0.05;
      const z = e.p[2] - e.nz * 0.05;
      hold(pose, 0, x - tx * wide, e.p[1], z - tz * wide);
      hold(pose, 1, x + tx * wide, e.p[1], z + tz * wide);
      return;
    }
    case "hang": {
      if (b.hang === "line") {
        const l = b.lines.all[b.line];
        const way = (l.d[0] * fx + l.d[2] * fz) * 1 < 0 ? -1 : 1;
        const going = b.pace2 * way < -0.05 ? -1 : 1;
        for (const h of [0, 1] as const) {
          const u = clamp(b.s + way * (h ? 0.2 : -0.2) + way * going * along(b.stride, h ? 0.5 : 0, 0.9), 0, l.long) / l.long;
          hold(pose, h, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u, l.a[2] + l.d[2] * u);
        }
        pose.ledge = l.a[1] + (l.d[1] * b.s) / l.long - p[1];
        return;
      }
      pose.ledge = e.p[1] - p[1];
      const tx = e.nz;
      const tz = -e.nx;
      const s = tx * rx + tz * rz < 0 ? -1 : 1;
      const way = b.side < 0 ? -1 : 1;
      for (const h of [0, 1] as const) {
        const o = (h ? 0.25 : -0.25) + way * along(b.stride, h ? 0.5 : 0, 0.62);
        hold(pose, h, e.p[0] - e.nx * 0.04 + tx * s * o, e.p[1], e.p[2] - e.nz * 0.04 + tz * s * o);
      }
      return;
    }
    case "climb": {
      const reach = b.climbs === "holds" ? 0.36 : b.climbs === "ladder" ? 0.36 : b.climbs === "trunk" ? 0.24 : 0.3;
      const wide = b.climbs === "ladder" ? 0.2 : b.climbs === "holds" ? 0.27 : b.climbs === "trunk" ? 0.12 : 0.02;
      for (const h of [0, 1] as const) {
        const s = h ? wide : -wide;
        hold(pose, h, p[0] + fx * reach + rx * s, p[1] + 1.52 + along(b.stride, h ? 0.5 : 0, 0.6), p[2] + fz * reach + rz * s);
      }
      return;
    }
    case "zip": {
      const l = b.lines.all[b.line];
      for (const h of [0, 1] as const) {
        const u = clamp(b.s + b.way * (h ? 0.16 : -0.1), 0, l.long) / l.long;
        hold(pose, h, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u, l.a[2] + l.d[2] * u);
      }
      pose.ledge = pose.grip[0]![1] - p[1];
      return;
    }
    case "swing": {
      const l = b.lines.all[b.line];
      if (b.hop) {
        const s = l.d[0] * rx + l.d[2] * rz < 0 ? -1 : 1;
        for (const h of [0, 1] as const) {
          const u = clamp(b.s + s * (h ? 0.24 : -0.24), 0, l.long) / l.long;
          hold(pose, h, l.a[0] + l.d[0] * u, l.a[1] + l.d[1] * u, l.a[2] + l.d[2] * u);
        }
      } else {
        const r = b.s || 1;
        for (const h of [0, 1] as const) {
          const u = (r - (h ? 0.3 : 0)) / r;
          hold(pose, h, l.a[0] + (b.q[0] - l.a[0]) * u, l.a[1] + (b.q[1] - l.a[1]) * u, l.a[2] + (b.q[2] - l.a[2]) * u);
        }
      }
      pose.ledge = pose.grip[0]![1] - p[1];
      return;
    }
    default:
  }
}
