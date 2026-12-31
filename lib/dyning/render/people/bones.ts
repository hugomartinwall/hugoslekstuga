/**
 * Forty people at once: their bones as plain numbers.
 *
 * The same sums as render/gait/rig.ts (turns are told away from the rest
 * pose, in the figure's own axes, +Z ahead, +Y up, his left is +X), but in
 * two flat lists that everybody uses one after the other, with no object
 * made and no three.js in between. What comes out are the sixteen numbers a
 * bone is on the graphics card.
 */
import { KEPT, UP } from "../gait/clips";

export const DEG = Math.PI / 180;
export const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);
export const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
export const ease = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};

export type Three = readonly [number, number, number];
type Four = [number, number, number, number];

/** Two bones and the fold between them. */
export type Limb = { a: number; b: number; c: number; l1: number; l2: number; /** The rest pose of each, undone. */ u1: Four; u2: Four; d2: Three };
export type Palm = { /** Along the fingers and out of the back of the hand, at rest, undone; the way the fingers fold; from the wrist to the knuckles. */ u: Four; fold: Three; reach: number; x: Three; y: Three };

/** What one of the twelve is like: read off the file once. */
export type Frame = {
  n: number;
  at: Readonly<Record<string, number>>;
  up: Int16Array;
  /** Bones in such an order that what one hangs from comes first. */
  order: Int16Array;
  rest: Float64Array;
  off: Float64Array;
  kept: Int16Array;
  arms: readonly [Limb, Limb];
  legs: readonly [Limb, Limb];
  palms: readonly [Palm, Palm];
  thumbs: readonly (Three | null)[];
  /** The leg from hip to ankle, m; the ankle over the ground; the top of the head; between the eyes. */
  leg: number;
  ankle: number;
  tall: number;
  eyes: number;
  shut: number;
  /** How bare a bone's skin is: 1 for the head, the hands and the feet, over which no cloth lies, 0 for what is dressed. */
  bare: Float32Array;
  /** Bones only some of them have, in pairs left and right; -1 when missing. */
  has(name: string): number;
};

const cross = (a: Three, b: Three): [number, number, number] => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
const unit = (a: Three): [number, number, number] => {
  const l = Math.hypot(a[0], a[1], a[2]) || 1;
  return [a[0] / l, a[1] / l, a[2] / l];
};
const less = (a: Three, b: Three): [number, number, number] => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const dot = (a: Three, b: Three): number => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

const four: Four = [0, 0, 0, 1];
/** The turn that brings x to d and y as near to h as it goes, into `four`. */
function basis(dx: number, dy: number, dz: number, hx: number, hy: number, hz: number): void {
  let l = Math.hypot(dx, dy, dz) || 1;
  const ax = dx / l;
  const ay = dy / l;
  const az = dz / l;
  let d = hx * ax + hy * ay + hz * az;
  let bx = hx - ax * d;
  let by = hy - ay * d;
  let bz = hz - az * d;
  l = Math.hypot(bx, by, bz);
  if (l < 1e-5) {
    // The two are one: any way across will do.
    d = ay * ax + az * ay + ax * az;
    bx = ay - ax * d;
    by = az - ay * d;
    bz = ax - az * d;
    l = Math.hypot(bx, by, bz) || 1;
  }
  bx /= l;
  by /= l;
  bz /= l;
  const cx = ay * bz - az * by;
  const cy = az * bx - ax * bz;
  const cz = ax * by - ay * bx;
  // Columns a, b, c as a turn.
  const t = ax + by + cz;
  if (t > 0) {
    const s = Math.sqrt(t + 1) * 2;
    four[3] = s / 4;
    four[0] = (bz - cy) / s;
    four[1] = (cx - az) / s;
    four[2] = (ay - bx) / s;
  } else if (ax > by && ax > cz) {
    const s = Math.sqrt(1 + ax - by - cz) * 2;
    four[3] = (bz - cy) / s;
    four[0] = s / 4;
    four[1] = (bx + ay) / s;
    four[2] = (cx + az) / s;
  } else if (by > cz) {
    const s = Math.sqrt(1 + by - ax - cz) * 2;
    four[3] = (cx - az) / s;
    four[0] = (bx + ay) / s;
    four[1] = s / 4;
    four[2] = (cy + bz) / s;
  } else {
    const s = Math.sqrt(1 + cz - ax - by) * 2;
    four[3] = (ay - bx) / s;
    four[0] = (cx + az) / s;
    four[1] = (cy + bz) / s;
    four[2] = s / 4;
  }
}
const undone = (d: Three, h: Three): Four => {
  basis(d[0], d[1], d[2], h[0], h[1], h[2]);
  return [-four[0], -four[1], -four[2], four[3]];
};

/** `names`, what each hangs from (-1), and where each is at rest. */
export function frameOf(names: readonly string[], up: readonly number[], rest: Float64Array, shut = 30): Frame {
  const n = names.length;
  const at: Record<string, number> = {};
  names.forEach((b, i) => (at[b] ??= i));
  const has = (b: string): number => at[b] ?? -1;
  const need = (b: string): number => {
    const i = has(b);
    if (i < 0) throw new Error(`dyning: one of the people has no bone ${b}`);
    return i;
  };
  const p = (b: string): Three => {
    const i = need(b) * 3;
    return [rest[i], rest[i + 1], rest[i + 2]];
  };
  const deep = names.map((_, i) => {
    let d = 0;
    for (let k = i; up[k] >= 0 && d < 40; k = up[k]) d++;
    return d;
  });
  const off = new Float64Array(n * 3);
  for (let i = 0; i < n; i++) if (up[i] >= 0) for (let c = 0; c < 3; c++) off[i * 3 + c] = rest[i * 3 + c] - rest[up[i] * 3 + c];
  const limb = (a: string, b: string, c: string, pole: Three): Limb => {
    const d1 = less(p(b), p(a));
    const d2 = less(p(c), p(b));
    const whole = unit(less(p(c), p(a)));
    const k = dot(pole, whole);
    const side = unit([pole[0] - whole[0] * k, pole[1] - whole[1] * k, pole[2] - whole[2] * k]);
    const h = cross(side, whole);
    return { a: need(a), b: need(b), c: need(c), l1: Math.hypot(...d1), l2: Math.hypot(...d2), u1: undone(d1, h), u2: undone(d2, h), d2: unit(d2) };
  };
  const palm = (s: string): Palm => {
    const way = less(p(`fingers_${s}`), p(`hand_${s}`));
    const x = unit(way);
    const thumb = unit([-x[0] * x[2], -x[1] * x[2], 1 - x[2] * x[2]]);
    let y = unit(cross(thumb, x));
    if (y[1] < 0) y = [-y[0], -y[1], -y[2]];
    return { u: undone(x, y), fold: unit(cross(x, y)), reach: Math.hypot(...way), x, y };
  };
  const palms = [palm("L"), palm("R")] as const;
  const thumbs = (["L", "R"] as const).map((s, k) => {
    if (has(`thumb_${s}`) < 0) return null;
    const along = unit(less(p(`thumb_${s}`), p(`hand_${s}`)));
    const { y, fold } = palms[k];
    return unit(cross(along, [-y[0] + fold[0] * 0.35, -y[1] + fold[1] * 0.35, -y[2] + fold[2] * 0.35]));
  });
  const legs = [limb("thigh_L", "shin_L", "foot_L", [0, 0, 1]), limb("thigh_R", "shin_R", "foot_R", [0, 0, 1])] as const;
  const head = p("head");
  const bare = Float32Array.from(names, (_, i) => {
    for (let k = i; k >= 0; k = up[k]) {
      if (k === at.head || k === at.hand_L || k === at.hand_R || k === at.foot_L || k === at.foot_R) return 1;
      if (k === at.forearm_L || k === at.forearm_R) return 0.5;
    }
    return 0;
  });
  return {
    n, at, up: Int16Array.from(up), order: Int16Array.from(names.map((_, i) => i).sort((a, b) => deep[a] - deep[b] || a - b)), rest, off,
    kept: Int16Array.from(KEPT.map(need)), arms: [limb("upperarm_L", "forearm_L", "hand_L", [0, 0, -1]), limb("upperarm_R", "forearm_R", "hand_R", [0, 0, -1])], legs, palms, thumbs,
    leg: legs[0].l1 + legs[0].l2, ankle: p("foot_L")[1], tall: head[1] + 0.2 * (head[1] / 1.62), eyes: has("eye_L") >= 0 ? p("eye_L")[1] : head[1] + 0.07, shut, bare, has,
  };
}

/** The most bones anybody has. One of these is enough for all of them, one after the other. */
export const ROOM = 63;

export class Bones {
  /** Each bone's turn away from rest, and where its joint is. */
  readonly q = new Float64Array(ROOM * 4);
  readonly p = new Float64Array(ROOM * 3);
  f!: Frame;
  /** What the last `spin` came to. */
  x = 0;
  y = 0;
  z = 0;

  /** q[i] = q[a] * b[o]. */
  from(i: number, a: number, b: Float64Array | readonly number[], o: number): void {
    const { q } = this;
    const j = a * 4;
    const ax = q[j];
    const ay = q[j + 1];
    const az = q[j + 2];
    const aw = q[j + 3];
    const bx = b[o];
    const by = b[o + 1];
    const bz = b[o + 2];
    const bw = b[o + 3];
    const k = i * 4;
    q[k] = aw * bx + ax * bw + ay * bz - az * by;
    q[k + 1] = aw * by - ax * bz + ay * bw + az * bx;
    q[k + 2] = aw * bz + ax * by - ay * bx + az * bw;
    q[k + 3] = aw * bw - ax * bx - ay * by - az * bz;
  }
  copy(i: number, a: number): void {
    const { q } = this;
    for (let c = 0; c < 4; c++) q[i * 4 + c] = q[a * 4 + c];
  }
  /** Turns bone i by so much about an axis of the figure (length one). */
  turn(i: number, x: number, y: number, z: number, a: number): void {
    const s = Math.sin(a / 2);
    const aw = Math.cos(a / 2);
    const ax = x * s;
    const ay = y * s;
    const az = z * s;
    const { q } = this;
    const k = i * 4;
    const bx = q[k];
    const by = q[k + 1];
    const bz = q[k + 2];
    const bw = q[k + 3];
    q[k] = aw * bx + ax * bw + ay * bz - az * by;
    q[k + 1] = aw * by - ax * bz + ay * bw + az * bx;
    q[k + 2] = aw * bz + ax * by - ay * bx + az * bw;
    q[k + 3] = aw * bw - ax * bx - ay * by - az * bz;
  }
  /** The same about an axis of its own, as that lies at rest. */
  bend(i: number, a: Three, r: number): void {
    const s = Math.sin(r / 2);
    four[0] = a[0] * s;
    four[1] = a[1] * s;
    four[2] = a[2] * s;
    four[3] = Math.cos(r / 2);
    this.from(i, i, four, 0);
  }
  /** Something that hangs on bone i, turned with it: into x, y, z. */
  spin(i: number, vx: number, vy: number, vz: number): void {
    const { q } = this;
    const k = i * 4;
    const ax = q[k];
    const ay = q[k + 1];
    const az = q[k + 2];
    const w = q[k + 3];
    const tx = 2 * (ay * vz - az * vy);
    const ty = 2 * (az * vx - ax * vz);
    const tz = 2 * (ax * vy - ay * vx);
    this.x = vx + w * tx + ay * tz - az * ty;
    this.y = vy + w * ty + az * tx - ax * tz;
    this.z = vz + w * tz + ax * ty - ay * tx;
  }
  /** Joint i goes where the bone it hangs from carries it. */
  place(i: number): void {
    const { off, up } = this.f;
    const u = up[i];
    if (u < 0) return;
    const o = i * 3;
    this.spin(u, off[o], off[o + 1], off[o + 2]);
    const { p } = this;
    p[o] = p[u * 3] + this.x;
    p[o + 1] = p[u * 3 + 1] + this.y;
    p[o + 2] = p[u * 3 + 2] + this.z;
  }
  /** Bone m between a and b. */
  half(m: number, a: number, b: number, k: number): void {
    if (m < 0) return;
    const { q } = this;
    const i = a * 4;
    const j = b * 4;
    let d = 0;
    for (let c = 0; c < 4; c++) d += q[i + c] * q[j + c];
    const s = d < 0 ? -k : k;
    let l = 0;
    for (let c = 0; c < 4; c++) {
      const v = q[i + c] * (1 - k) + q[j + c] * s;
      q[m * 4 + c] = v;
      l += v * v;
    }
    l = Math.sqrt(l) || 1;
    for (let c = 0; c < 4; c++) q[m * 4 + c] /= l;
  }
  /** Bone i towards what `was` holds: the share of the way that is not yet gone. */
  private onto(i: number, u: Four, k: number): void {
    // four * u, and then so much of it.
    const [ax, ay, az, aw] = four;
    const [bx, by, bz, bw] = u;
    let x = aw * bx + ax * bw + ay * bz - az * by;
    let y = aw * by - ax * bz + ay * bw + az * bx;
    let z = aw * bz + ax * by - ay * bx + az * bw;
    let w = aw * bw - ax * bx - ay * by - az * bz;
    const { q } = this;
    const o = i * 4;
    if (k < 1) {
      const s = q[o] * x + q[o + 1] * y + q[o + 2] * z + q[o + 3] * w < 0 ? -k : k;
      x = q[o] * (1 - k) + x * s;
      y = q[o + 1] * (1 - k) + y * s;
      z = q[o + 2] * (1 - k) + z * s;
      w = q[o + 3] * (1 - k) + w * s;
      const l = Math.hypot(x, y, z, w) || 1;
      x /= l;
      y /= l;
      z /= l;
      w /= l;
    }
    q[o] = x;
    q[o + 1] = y;
    q[o + 2] = z;
    q[o + 3] = w;
  }

  /** Bends a limb so that it ends at e, its middle joint towards the pole. */
  reach(l: Limb, ex: number, ey: number, ez: number, px: number, py: number, pz: number): void {
    const { p } = this;
    const a = l.a * 3;
    let vx = ex - p[a];
    let vy = ey - p[a + 1];
    let vz = ez - p[a + 2];
    const v = Math.hypot(vx, vy, vz);
    const far = l.l1 + l.l2;
    const d = clamp(v, Math.abs(l.l1 - l.l2) + 1e-4, far * 0.9995);
    if (v < 1e-5) {
      vx = 0;
      vy = -1;
      vz = 0;
    } else {
      vx /= v;
      vy /= v;
      vz /= v;
    }
    let k = px * vx + py * vy + pz * vz;
    let qx = px - vx * k;
    let qy = py - vy * k;
    let qz = pz - vz * k;
    let m = Math.hypot(qx, qy, qz);
    if (m < 1e-3) {
      k = vy * vx + vz * vy + vx * vz;
      qx = vy - vx * k;
      qy = vz - vy * k;
      qz = vx - vz * k;
      m = Math.hypot(qx, qy, qz) || 1;
    }
    qx /= m;
    qy /= m;
    qz /= m;
    const along = (l.l1 * l.l1 - l.l2 * l.l2 + d * d) / (2 * d);
    const out = Math.sqrt(Math.max(0, l.l1 * l.l1 - along * along));
    const hx = qy * vz - qz * vy;
    const hy = qz * vx - qx * vz;
    const hz = qx * vy - qy * vx;
    const mx = vx * along + qx * out;
    const my = vy * along + qy * out;
    const mz = vz * along + qz * out;
    basis(mx, my, mz, hx, hy, hz);
    this.onto(l.a, l.u1, 1);
    const b = l.b * 3;
    p[b] = p[a] + mx;
    p[b + 1] = p[a + 1] + my;
    p[b + 2] = p[a + 2] + mz;
    const nx = vx * d - mx;
    const ny = vy * d - my;
    const nz = vz * d - mz;
    basis(nx, ny, nz, hx, hy, hz);
    this.onto(l.b, l.u2, 1);
    const s = l.l2 / (Math.hypot(nx, ny, nz) || 1);
    const c = l.c * 3;
    p[c] = p[b] + nx * s;
    p[c + 1] = p[b + 1] + ny * s;
    p[c + 2] = p[b + 2] + nz * s;
  }

  /** The hand: fingers along d, its back towards h, so much of the way. */
  hand(side: 0 | 1, dx: number, dy: number, dz: number, hx: number, hy: number, hz: number, k: number): void {
    basis(dx, dy, dz, hx, hy, hz);
    this.onto(this.f.arms[side].c, this.f.palms[side].u, k);
  }

  /** All bones as the graphics card wants them: sixteen numbers each, away from rest. The fourth, which no turn needs, says how bare the bone is. */
  write(out: Float32Array): void {
    const { q, p } = this;
    const { n, rest, bare } = this.f;
    for (let i = 0; i < n; i++) {
      const k = i * 4;
      const x = q[k];
      const y = q[k + 1];
      const z = q[k + 2];
      const w = q[k + 3];
      const x2 = x + x;
      const y2 = y + y;
      const z2 = z + z;
      const xx = x * x2;
      const xy = x * y2;
      const xz = x * z2;
      const yy = y * y2;
      const yz = y * z2;
      const zz = z * z2;
      const wx = w * x2;
      const wy = w * y2;
      const wz = w * z2;
      const o = i * 16;
      const r = i * 3;
      const a = rest[r];
      const b = rest[r + 1];
      const c = rest[r + 2];
      const m0 = 1 - yy - zz;
      const m1 = xy + wz;
      const m2 = xz - wy;
      const m4 = xy - wz;
      const m5 = 1 - xx - zz;
      const m6 = yz + wx;
      const m8 = xz + wy;
      const m9 = yz - wx;
      const m10 = 1 - xx - yy;
      out[o] = m0;
      out[o + 1] = m1;
      out[o + 2] = m2;
      out[o + 3] = bare[i];
      out[o + 4] = m4;
      out[o + 5] = m5;
      out[o + 6] = m6;
      out[o + 7] = 0;
      out[o + 8] = m8;
      out[o + 9] = m9;
      out[o + 10] = m10;
      out[o + 11] = 0;
      out[o + 12] = p[r] - m0 * a - m4 * b - m8 * c;
      out[o + 13] = p[r + 1] - m1 * a - m5 * b - m9 * c;
      out[o + 14] = p[r + 2] - m2 * a - m6 * b - m10 * c;
      out[o + 15] = 1;
    }
  }
}

/** For each of the nineteen of the library: the one of them it hangs from. */
export const HANGS: readonly number[] = UP;
