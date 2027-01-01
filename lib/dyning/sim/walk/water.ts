/**
 * Wet: how he goes in, how he keeps afloat while the sea goes up and down
 * under him, how he dives, and how he gets out again.
 *
 * Swimming, `p` hangs FLOATS under the surface, as if he stood there with
 * his chin just out of it; his hips are HIPS over `p`, wading or swimming,
 * so nothing jumps when his feet leave the bottom.
 */
import { LEGS } from "../../content/legs";
import { makeTouch } from "../../land/solid";
import { judge } from "./air";
import { pullUp } from "./hands";
import { clamp, face, FLOATS, go, near1, speedOf, type Body } from "./body";
import { makeEdge, makePush } from "./near";

const rim = makeEdge();
const touch = makeTouch();

/** The bottom under him, m: a floor somebody laid, or the sea's own. */
export function bottom(b: Body, from: number, x = b.p[0], z = b.p[2]): number {
  const g = b.near.mesh.ground(x, z);
  if (g > from) return g;
  const h = b.near.height(x, from, z, 0.2, 0, 1.6);
  return Math.max(g, h);
}

const tight = makePush();
/** In the water he has no up and down: out of whatever he is in, the shortest way. */
function drift(b: Body): void {
  const { near, p, v, dt } = b;
  let x = p[0] + v[0] * dt;
  let y = p[1];
  let z = p[2] + v[2] * dt;
  for (let i = 0; i < 4 && near.push(x, y, z, 0.72, 1.42, 0.3, tight); i++) {
    const { n, depth } = tight;
    b.rubFor = 0;
    const by = Math.min(depth + 1e-4, 0.05);
    x += n[0] * by;
    y += n[1] * by;
    z += n[2] * by;
    const into = v[0] * n[0] + v[1] * n[1] + v[2] * n[2];
    if (into < 0) for (let k = 0; k < 3; k++) v[k] -= n[k] * into;
  }
  p[0] = x;
  p[1] = y;
  p[2] = z;
}

/** Through the surface, from above. False when there is too little of it to matter. */
export function splash(b: Body): boolean {
  const { p, v } = b;
  if (b.near.mesh.ground(p[0], p[2]) >= b.sea) return false;
  const floor = b.world.solid.floor(p[0], b.sea, p[2], 4, touch) ? touch.p[1] : b.sea - 4;
  const deep = b.sea - floor;
  b.depth = Math.max(0, deep);
  if (deep < LEGS.swimFrom + 0.08) {
    // It takes some of it. His feet find the bottom in a moment.
    if (b.wet < 0.5) b.tell.push({ k: "splash", size: clamp(-v[1] / 14, 0.1, 1) });
    b.wet = Math.max(b.wet, 0.6);
    v[1] *= Math.exp(-3 * b.dt);
    return false;
  }
  const height = Math.max(0, b.top - b.sea);
  const hard = Math.max(0, -v[1]);
  const { score, flips } = judge(b, height);
  const dive = b.dive;
  if (height > 0.9 || dive) b.tell.push({ k: "plunge", height, score, flips });
  else b.tell.push({ k: "touch-down", on: "water", hard, rolled: false });
  b.wet = 1;
  b.flip = 0;
  b.spin = 0;
  b.dive = false;
  b.ran.on = false;
  b.kicked.on = false;
  b.breath = 0;
  b.lifts = 0;
  b.shock = Math.max(b.shock, hard * 0.5);
  if (hard > 5.2 && deep > LEGS.deep - 0.1) {
    go(b, "under");
    b.sunk = false;
    // Flat, he stays on top of it. Straight, he goes down like a nail.
    v[1] = score === 1 && dive ? -1.4 : -clamp(hard * 0.55, 2.6, 11);
    v[0] *= 0.55;
    v[2] *= 0.55;
  } else {
    go(b, "swim");
    v[1] *= 0.4;
    v[0] *= 0.6;
    v[2] *= 0.6;
  }
  return true;
}

/** His feet have left the bottom. */
export function afloat(b: Body): void {
  go(b, "swim");
  b.wet = 1;
  b.breath = 0;
  b.plant = 0;
  b.v[1] = 0;
}

function paddle(b: Body, top: number, push: number, drag: number): void {
  const { v, dt } = b;
  const wx = b.dx * b.len * top;
  const wz = b.dz * b.len * top;
  const ax = (b.len > 0.05 ? wx : 0) - v[0];
  const az = (b.len > 0.05 ? wz : 0) - v[2];
  const l = Math.hypot(ax, az);
  if (l < 1e-6) return;
  // What is over his own speed the water takes away by itself, and quickly.
  const by = Math.min(l, (b.len > 0.05 ? push : drag) * dt + l * 0.9 * dt);
  v[0] += (ax / l) * by;
  v[2] += (az / l) * by;
}

/** On his feet again, or up over an edge, or on a ladder. True when he is out of it. */
function ashore(b: Body, floor: number): boolean {
  const { near, p } = b;
  if (b.sea - floor < LEGS.swimFrom - 0.13 && floor - p[1] < 0.5) {
    b.under.h = floor;
    b.lifts = 0;
    near.under(p[0], floor + 0.05, p[2], 0.2, 0.1, 0.2, b.under);
    b.v[1] = 0;
    b.from = b.under.h;
    b.puff = Math.max(b.puff, clamp(b.breath / 20, 0, 1));
    b.breath = 0;
    go(b, "ground");
    return true;
  }
  if (b.carry || b.len < 0.25) return false;
  b.under.h = p[1];
  if (b.lines.count() > 0 && b.lines.climbOn(b)) return true;
  if (near.edge(p[0], p[1], p[2], b.dx, b.dz, 0.45, FLOATS + 1.04, 0.82, 1, rim, 0.6)) {
    pullUp(b, rim, false);
    return true;
  }
  return false;
}

export function swimStep(b: Body): void {
  const { p, v, dt } = b;
  const floor = bottom(b, b.sea);
  b.depth = b.sea - floor;
  b.wet = 1;
  if (b.time > 0.05 && ashore(b, floor)) return;
  if (b.hands.down && !b.wasDown && !b.carry && b.depth > LEGS.deep - 0.2) {
    go(b, "under");
    b.sunk = true;
    b.breath = 0;
    v[1] = -2.3;
    return;
  }
  const fast = b.hands.run && !b.carry;
  paddle(b, (fast ? LEGS.crawl : LEGS.swim) * (b.carry ? 0.7 : 1), fast ? 5 : 4, 1.8);
  // Up and down with the sea: what it does he does, and a soft spring brings him to where he floats.
  const want = b.sea - FLOATS;
  const rise = clamp((b.sea - b.seaWas) / dt, -9, 9);
  v[1] = rise + (v[1] - rise) * Math.exp(-7 * dt) + (want - p[1]) * 34 * dt;
  p[1] += v[1] * dt;
  if (Math.abs(p[1] - want) > 1.2) p[1] = want + Math.sign(p[1] - want) * 1.2;
  const x = p[0];
  const z = p[2];
  drift(b);
  if (b.len > 0.05) face(b, b.dx, b.dz, 4.2);
  const got = Math.hypot(p[0] - x, p[2] - z);
  b.stride += got / (fast ? 2.3 : 1.55);
  const half = Math.floor(b.stride * (fast ? 2 : 1));
  if (half !== b.foot) {
    b.foot = half;
    if (speedOf(b) > 0.4) b.tell.push({ k: "stroke", under: false });
  }
  b.from = p[1];
  b.top = p[1];
}

export function underStep(b: Body): void {
  const { p, v, dt } = b;
  const floor = bottom(b, p[1] + 0.8);
  b.depth = b.sea - floor;
  b.wet = 1;
  b.breath += dt;
  const spent = b.breath > 25;
  if (b.time > 0.25 && b.depth < LEGS.swimFrom - 0.05) {
    if (ashore(b, floor)) return;
  }
  if (b.hands.down) b.sunk = true;
  const up = b.hands.jump || spent || !b.sunk;
  // Swimming he keeps the depth he has taken. Close under the surface, where it is shallow, or when nobody asks anything of him, he floats up as a body does.
  const floats = b.len < 0.05 || b.sea - FLOATS - p[1] < 0.8 || b.depth < 2.3;
  const want = b.hands.down && !spent ? -1.8 : up ? 2.1 : floats ? 1 : 0.14;
  // Going down like a stone, the water stops him first, and only then does it lift him; what is his own he keeps.
  const falls = !b.sunk && !b.hands.jump && b.time < 0.7;
  const drag = Math.abs(v[1]) > 2.4 ? 2.6 : 3.4;
  v[1] = near1(v[1], falls ? 0 : want, drag, dt);
  paddle(b, b.hands.run ? 2.5 : 1.9, 4.5, 1.6);
  p[1] += v[1] * dt;
  const x = p[0];
  const z = p[2];
  drift(b);
  if (p[1] < floor - 0.72) {
    p[1] = Math.min(floor - 0.72, p[1] + (3 + 2 * speedOf(b)) * dt);
    v[1] = Math.max(0, v[1]);
  }
  if (p[1] < b.sea - 14) v[1] = Math.max(v[1], 1);
  if (b.len > 0.05) face(b, b.dx, b.dz, 3.6);
  const got = Math.hypot(p[0] - x, p[2] - z) + Math.abs(v[1]) * dt * 0.6;
  b.stride += got / 1.7;
  const half = Math.floor(b.stride);
  if (half !== b.foot) {
    b.foot = half;
    if (b.len > 0.05 || b.hands.down || b.hands.jump) b.tell.push({ k: "stroke", under: true });
  }
  b.k = clamp(b.breath / 25, 0, 1);
  b.from = p[1];
  b.top = p[1];
  if (p[1] >= b.sea - FLOATS - 0.03 && v[1] > -0.2) {
    b.puff = Math.max(b.puff, clamp(b.breath / 18, 0, 1));
    b.breath = 0;
    go(b, "swim");
    v[1] = Math.min(v[1], 1.4);
  }
}
