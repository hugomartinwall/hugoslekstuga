/**
 * Walls as something to run on. He meets one at a slant, off the ground
 * and with some speed, and runs along it until his weight wins; he kicks
 * off it; and between two of them he goes up from one to the other.
 */
import { LEGS } from "../../content/legs";
import { touchDown } from "./air";
import { drop, pullUp } from "./hands";
import { leave } from "./ground";
import { AIR_LOW, along, clamp, face, flowed, go, grippy, near1, shove, speedOf, type Body } from "./body";
import { BODY, makeEdge, makeWall } from "./near";

const found = makeWall();
const rim = makeEdge();

const same = (o: { x: number; z: number; on: boolean }, x: number, z: number): boolean => o.on && o.x * x + o.z * z > 0.75;

/** Is there a wall within a hand's breadth that he could kick off? Then it is in b.wall. */
export function nearWall(b: Body): boolean {
  if (b.wallFor < 0.13) return grippy(b.wall.hold);
  const { near, p, v } = b;
  const s = speedOf(b);
  for (let i = 0; i < 4; i++) {
    let x = b.dx;
    let z = b.dz;
    if (i > 0) {
      if (s < 0.5) return false;
      x = v[0] / s;
      z = v[2] / s;
      if (i > 1) {
        const q = x;
        x = i === 2 ? -z : z;
        z = i === 2 ? q : -q;
      }
    } else if (b.len < 0.2) continue;
    if (!near.cast(p[0], p[1] + 0.95, p[2], x, 0, z, BODY.r + 0.3, found) || Math.abs(found.n[1]) > 0.3 || !grippy(found.hold)) continue;
    const l = Math.hypot(found.n[0], found.n[2]);
    b.wall.n[0] = found.n[0] / l;
    b.wall.n[1] = 0;
    b.wall.n[2] = found.n[2] / l;
    b.wall.fabric = found.fabric;
    b.wall.hold = found.hold;
    b.wall.t = found.t;
    b.wallFor = 0;
    return true;
  }
  return false;
}

/** Off the wall, up and away. One wall gives this once, until he has been on another or on the ground. */
export function kickOff(b: Body): boolean {
  const { v } = b;
  const nx = b.wall.n[0];
  const nz = b.wall.n[2];
  if (same(b.kicked, nx, nz)) return false;
  const run = b.move === "wallrun";
  const into = v[0] * nx + v[2] * nz;
  // What he had along the wall he keeps, a wall run most of all.
  let x = (v[0] - nx * into) * 0.92;
  let z = (v[2] - nz * into) * 0.92;
  const away = run ? 4.3 : 4.75;
  x += nx * away;
  z += nz * away;
  if (b.len > 0.2) {
    const f = b.dx * nx + b.dz * nz;
    // The stick bends it, but not into the wall.
    x += (b.dx - nx * Math.min(0, f)) * 1.3 * b.len;
    z += (b.dz - nz * Math.min(0, f)) * 1.3 * b.len;
  }
  b.under.h = b.p[1];
  b.lifts = 0;
  const p = b.p[1];
  leave(b);
  b.from = p;
  b.top = p;
  b.grace = 0;
  v[0] = x;
  v[1] = run ? 6.5 : 6.75;
  v[2] = z;
  b.pace = speedOf(b);
  b.lift = 0.04;
  b.asked = 0;
  b.kicked.on = true;
  b.kicked.x = nx;
  b.kicked.z = nz;
  b.loose = 0.34;
  b.lock = 0.1;
  b.wallFor = 1;
  if (!run) face(b, x, z);
  b.tell.push({ k: "leap", on: b.wall.fabric, wall: true });
  flowed(b);
  return true;
}

/** He has just run into a wall in the air: on along it? */
export function catchWall(b: Body): boolean {
  if (b.wallFor > 0 || !grippy(b.wall.hold) || b.lock > 0) return false;
  const { near, p, before } = b;
  const nx = b.wall.n[0];
  const nz = b.wall.n[2];
  const s = Math.hypot(before[0], before[2]);
  if (s < LEGS.wallSpeed || before[1] < -6 || same(b.ran, nx, nz) || same(b.kicked, nx, nz)) return false;
  const into = -(before[0] * nx + before[2] * nz) / s;
  if (into > 0.84 || into < 0) return false;
  let ax = before[0] + nx * into * s;
  let az = before[2] + nz * into * s;
  const l = Math.hypot(ax, az);
  if (l < 0.5) return false;
  ax /= l;
  az /= l;
  if (b.len < 0.2 || b.dx * ax + b.dz * az < 0.2) return false;
  if (near.height(p[0], p[1], p[2], 0.15, 0, 0.35) > -Infinity) return false;
  // A wall, and not a post or a windowsill: at his knees and at his shoulders, here and half a metre on.
  for (let i = 0; i < 4; i++) if (!near.cast(p[0] + ax * (i & 1 ? 0.55 : 0), p[1] + (i & 2 ? 1.3 : 0.45), p[2] + az * (i & 1 ? 0.55 : 0), -nx, 0, -nz, BODY.r + 0.3, found) || Math.abs(found.n[1]) > 0.3) return false;
  b.a[0] = ax;
  b.a[1] = 0;
  b.a[2] = az;
  b.exit = Math.min(LEGS.sprint, Math.max(s * 0.96, 5.6));
  b.arc = clamp(before[1] * 0.45 + 1.1, 0.7, 2.5);
  const side = -(nx * -az + nz * ax) > 0 ? 1 : -1;
  go(b, "wallrun");
  b.side = side;
  b.lift = 0;
  b.stride = Math.ceil(b.stride * 2) / 2;
  b.tell.push({ k: "step", on: b.wall.fabric, foot: side, hard: 0.9 });
  flowed(b);
  return true;
}

function fallOff(b: Body, up: number): void {
  const { v, a } = b;
  const nx = b.wall.n[0];
  const nz = b.wall.n[2];
  b.under.h = b.p[1];
  b.lifts = 0;
  leave(b);
  b.grace = 0;
  v[0] = a[0] * b.exit * 0.95 + nx * 0.6;
  v[1] = up;
  v[2] = a[2] * b.exit * 0.95 + nz * 0.6;
  b.pace = b.exit;
  b.ran.on = true;
  b.ran.x = nx;
  b.ran.z = nz;
  // Late by a tenth of a second is in time here too.
  b.wallFor = 0;
  b.lock = 0.05;
}

export function wallrunStep(b: Body): void {
  const { near, p, v, a, dt } = b;
  b.k = clamp(b.time / LEGS.wallTime, 0, 1);
  if (b.asked > 0) {
    b.ran.on = true;
    b.ran.x = b.wall.n[0];
    b.ran.z = b.wall.n[2];
    b.kicked.on = false;
    v[0] = a[0] * b.exit;
    v[2] = a[2] * b.exit;
    if (kickOff(b)) return;
  }
  if (b.hands.down && !b.wasDown) {
    drop(b);
    return;
  }
  let nx = b.wall.n[0];
  let nz = b.wall.n[2];
  const up = b.arc - (b.arc + 2.5) * b.k;
  if (!near.cast(p[0], p[1] + 1.15, p[2], -nx, 0, -nz, BODY.r + 0.42, found) && !near.cast(p[0], p[1] + 0.55, p[2], -nx, 0, -nz, BODY.r + 0.42, found)) {
    fallOff(b, Math.max(up, 0.4));
    return;
  }
  const l = Math.hypot(found.n[0], found.n[2]);
  if (l < 0.9 || !grippy(found.hold) || (found.n[0] * nx + found.n[2] * nz) / l < 0.7) {
    fallOff(b, up);
    return;
  }
  nx = b.wall.n[0] = found.n[0] / l;
  nz = b.wall.n[2] = found.n[2] / l;
  b.wall.fabric = found.fabric;
  b.wall.hold = found.hold;
  const into = a[0] * nx + a[2] * nz;
  let ax = a[0] - nx * into;
  let az = a[2] - nz * into;
  const q = Math.hypot(ax, az) || 1;
  a[0] = ax /= q;
  a[2] = az /= q;
  b.exit = near1(b.exit, Math.max(5.6, b.hands.run ? 6.8 : 5.8), 2, dt);
  const off = clamp((0.31 - found.d) * 12, -3, 3);
  v[0] = ax * b.exit + nx * off;
  v[1] = up;
  v[2] = az * b.exit + nz * off;
  const x = p[0];
  const z = p[2];
  p[1] += up * dt;
  shove(b, v[0] * dt, v[2] * dt, p[1], AIR_LOW, 1.72, true);
  b.wallFor = 0;
  b.wall.n[0] = nx;
  b.wall.n[2] = nz;
  const got = (p[0] - x) * ax + (p[2] - z) * az;
  face(b, ax, az, 14);
  b.top = Math.max(b.top, p[1]);
  if (got < b.exit * dt * 0.35) {
    // Something sticks out of it.
    fallOff(b, up);
    b.v[0] *= 0.2;
    b.v[2] *= 0.2;
    return;
  }
  b.stride += got / 2.1;
  const half = Math.floor(b.stride * 2);
  if (half !== b.foot) {
    b.foot = half;
    b.tell.push({ k: "step", on: b.wall.fabric, foot: half % 2 === 0 ? -1 : 1, hard: 0.8 });
  }
  if ((up < 0 || near.mesh.ground(p[0], p[2]) > p[1]) && near.under(p[0], p[1], p[2], BODY.foot, 0.3, 0.02, b.under)) {
    v[1] = up;
    touchDown(b);
    return;
  }
  // The stick into the wall, and an edge over him: up.
  if (along(b, -nx, -nz) > 0.45 && b.time > 0.15 && near.edge(p[0], p[1], p[2], -nx, -nz, 0.8, 2.3, 0.62, 1, rim, 0.6)) {
    pullUp(b, rim, true);
    return;
  }
  if (b.k >= 1) fallOff(b, up);
}
