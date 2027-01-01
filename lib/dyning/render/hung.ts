/**
 * Clothes with nobody in them.
 *
 * In public/dyning/wear.v1.glb every piece stands in the air with its arms
 * out, as it was cut for him. On a hanger cloth lies flat instead, front on
 * back, half as wide as it measured round him, and sleeves and legs hang down.
 * `hungWork` works that out, once for each piece and a little at a time:
 *
 *   const shape = await inPieces(hungWork(piece, how), frame);   // the hook, the stand or the shelf is at its zero
 *
 * It is not a play of threads and weights. A tube of cloth is cut through at
 * many heights, and every point is laid on a flat ellipse as far from the
 * middle of the front, going round, as it was from there on him. So nothing is
 * stretched, or the sun on a chest would be an egg; a pocket goes on standing
 * off the cloth it is sewn to; and the picture lies on it as it lay.
 *
 * What is not cloth stays as it is, and is only set down: a hat level on its
 * stand, two shoes beside each other, glasses on a peg.
 */
import * as THREE from "three";
import type { Work } from "../land/noise";

type P3 = [number, number, number];
const { smoothstep, lerp, clamp } = THREE.MathUtils;
const TURN = Math.PI * 2;

export type Cloth = {
  /** Which height in the file comes to the hook, m. */
  readonly top: number;
  /** How much of its depth is left. */
  readonly flat: number;
  /** How the sleeves end up hanging, radians from straight down, and how far before the body, m. */
  readonly sleeve?: number;
  readonly before?: number;
  readonly trousers?: boolean;
};
/** A hat stands on a head of wood: how far that goes up into it, m. */
export type Hat = { readonly inside: number };
/** Shoes: how thick the sole is, and how far each is from the middle when they stand side by side, m. */
export type Shoes = { readonly sole: number; readonly aside: number };
/** Glasses: where the underside of the bridge is, up and out, m in the file. */
export type Glasses = { readonly bridge: readonly [number, number] };
export type How = Cloth | Hat | Shoes | Glasses;

/** A thing as it lies in the file. */
export type Piece = {
  readonly geometry: THREE.BufferGeometry;
  readonly position: THREE.BufferAttribute | THREE.InterleavedBufferAttribute;
  readonly index: THREE.BufferAttribute;
  readonly skeleton: THREE.Skeleton;
};

// ------------------------------------------------------------ rows of numbers --

/** What is missing (NaN) becomes something between what is on either side, or the same as the nearest. */
function mend(a: Float32Array, start: number, stride: number, n: number): void {
  let last = -1;
  for (let i = 0; i <= n; i++) {
    if (i < n && Number.isNaN(a[start + i * stride])) continue;
    for (let j = last + 1; j < i; j++) {
      const p = a[start + (last < 0 ? i : last) * stride];
      a[start + j * stride] = last < 0 || i === n ? p : lerp(p, a[start + i * stride], (j - last) / (i - last));
    }
    last = i;
  }
}

/** Each a little more like the ones beside it. The first and the last stay, unless they are one and it goes round (`ring`). */
function soften(a: Float32Array, start: number, stride: number, n: number, times: number, ring = false): void {
  for (; times > 0; times--) {
    let was = a[start + (ring ? n - 2 : 0) * stride];
    for (let i = ring ? 0 : 1; i < n - 1; i++) {
      const now = a[start + i * stride];
      a[start + i * stride] = (was + 2 * now + a[start + (i + 1) * stride]) / 4;
      was = now;
    }
    if (ring) a[start + (n - 1) * stride] = a[start];
  }
}

/** Whatever stands out of the row and is narrower than five of them goes. */
function plain(a: Float32Array, start: number, stride: number, n: number, low: Float32Array): void {
  for (let i = 0; i < n; i++) {
    const w = Math.min(2, i, n - 1 - i);
    low[i] = Infinity;
    for (let k = i - w; k <= i + w; k++) low[i] = Math.min(low[i], a[start + k * stride]);
  }
  for (let i = 0; i < n; i++) {
    const w = Math.min(2, i, n - 1 - i);
    let high = -Infinity;
    for (let k = i - w; k <= i + w; k++) high = Math.max(high, low[k]);
    a[start + i * stride] = high;
  }
}

// ------------------------------------------------------------ a tube of cloth --

/** Heights a tube is cut through at, and directions its outline is measured in. */
const ROWS = 56;
const WAYS = 96;
const LINE = WAYS + 1;

/**
 * A tube of cloth: a sleeve, or one half of a body with the leg that goes with it. For every height there is a cut through it.
 * That begins at the middle of the front and goes round the outside to the middle of the back; where it is a leg, or a sleeve,
 * all the way round from the inside. And there are two ways it can lie when nobody is in it: as a leg, folded on both sides,
 * and as half of a body.
 */
type Tube = {
  readonly from: number;
  readonly step: number;
  /** Below this it is a leg. */
  readonly fork: number;
  /** For every height: the middle, across and in depth; the first direction and the last; and once it is flat half its depth, half its width as a leg, and as a body. */
  readonly rows: Float32Array;
  /** For every height and direction: how far out the cloth is, */
  readonly out: Float32Array;
  /** and the angle at which that lies on the ellipse, as a leg and as half of a body. */
  readonly leg: Float32Array;
  readonly body: Float32Array;
};
const PER = 7;

/** The half axis of an ellipse that is so long round and has this one for the other. */
function wideFor(round: number, b: number): number {
  let lo = 0;
  let hi = round / 4;
  for (let i = 0; i < 24; i++) {
    const a = (lo + hi) / 2;
    if (Math.PI * (3 * (a + b) - Math.sqrt((3 * a + b) * (a + 3 * b))) < round) lo = a;
    else hi = a;
  }
  return lo;
}

/** For lengths along the cloth the angles that are as far along the ellipse, from `first` to `last`. */
const steps = new Float32Array(161);
function spread(far: Float32Array, a: number, b: number, first: number, last: number, to: Float32Array, at: number): void {
  const n = steps.length - 1;
  for (let i = 1; i <= n; i++) {
    const v = lerp(first, last, (i - 0.5) / n);
    steps[i] = steps[i - 1] + Math.hypot(a * Math.cos(v), b * Math.sin(v));
  }
  for (let j = 0, i = 0; j < LINE; j++) {
    const want = (far[j] / far[WAYS]) * steps[n];
    while (i < n - 1 && steps[i + 1] < want) i++;
    to[at + j] = lerp(first, last, (i + clamp((want - steps[i]) / (steps[i + 1] - steps[i]), 0, 1)) / n);
  }
}

/** The direction of a point from the middle, between the first and the last one: what lies in the gap belongs to the nearer of them. */
function way(x: number, z: number, first: number, last: number): number {
  const lo = (first + last - TURN) / 2;
  const a = Math.atan2(x, z);
  return a < lo ? a + TURN : a >= lo + TURN ? a - TURN : a;
}

/**
 * `at`: along, across and deep, for every point; `mine`: which of them are the tube's own. `flat`: how much of its depth is left.
 * Of a body and of trousers there is one for either side. `neck`: it ends in one, not in a hem.
 */
function* tubeWork(at: Float32Array, index: THREE.BufferAttribute, mine: (i: number) => boolean, flat: number, kind: "body" | "trousers" | "sleeve", neck: boolean): Work<Tube> {
  const half = kind !== "sleeve";
  let from = Infinity;
  let to = -Infinity;
  for (let i = 0; i < at.length / 3; i++) {
    if (!mine(i)) continue;
    from = Math.min(from, at[i * 3]);
    to = Math.max(to, at[i * 3]);
  }
  from += 0.002;
  const step = (to - 0.002 - from) / (ROWS - 1);

  // The cuts: a line, two points, for every triangle that is cut through.
  const cuts: number[][] = Array.from({ length: ROWS }, () => []);
  for (let t = 0; t < index.count; t += 3) {
    if (t % 1536 === 1533) yield;
    const [a, b, c] = [index.getX(t), index.getX(t + 1), index.getX(t + 2)];
    if (!mine(a) || !mine(b) || !mine(c)) continue;
    const top = Math.max(at[a * 3], at[b * 3], at[c * 3]);
    for (let k = Math.max(0, Math.ceil((Math.min(at[a * 3], at[b * 3], at[c * 3]) - from) / step)); k < ROWS && from + k * step <= top; k++) {
      const h = from + k * step;
      const p: number[] = [];
      for (const [e, g] of [[a, b], [b, c], [c, a]]) {
        const [y0, y1] = [at[e * 3], at[g * 3]];
        if (y0 < h === y1 < h) continue;
        const f = (h - y0) / (y1 - y0);
        p.push(lerp(at[e * 3 + 1], at[g * 3 + 1], f), lerp(at[e * 3 + 2], at[g * 3 + 2], f));
      }
      if (p.length < 4 || (half && p[0] <= 0 && p[2] <= 0)) continue;
      if (half && p[0] < 0) [p[0], p[1]] = [0, lerp(p[1], p[3], p[0] / (p[0] - p[2]))];
      if (half && p[2] < 0) [p[2], p[3]] = [0, lerp(p[3], p[1], p[2] / (p[2] - p[0]))];
      cuts[k].push(p[0], p[1], p[2], p[3]);
    }
  }
  yield;

  // The middle of each, and where it begins and ends: at the middle of him, or where the cloth comes nearest to that.
  const rows = new Float32Array(ROWS * PER).fill(NaN);
  const ends = new Float32Array(ROWS * 2).fill(NaN);
  const joined = new Uint8Array(ROWS);
  cuts.forEach((l, k) => {
    if (!l.length) return;
    const [lo, hi] = [[Infinity, Infinity], [-Infinity, -Infinity]];
    for (let i = 0; i < l.length; i++) {
      lo[i % 2] = Math.min(lo[i % 2], l[i]);
      hi[i % 2] = Math.max(hi[i % 2], l[i]);
    }
    const deep = (lo[1] + hi[1]) / 2;
    rows.set([(lo[0] + hi[0]) / 2, deep, NaN, NaN, ((hi[1] - lo[1]) / 2) * flat, hi[0] - lo[0]], k * PER);
    const near = [Infinity, Infinity];
    for (let i = 0; i < l.length; i += 2) {
      const e = l[i + 1] > deep ? 0 : 1;
      const further = !(Math.abs(l[i + 1] - deep) < Math.abs(ends[k * 2 + e] - deep));
      if (l[i] > near[e] + 1e-3 || (l[i] > near[e] - 1e-3 && !further)) continue;
      near[e] = Math.min(near[e], l[i]);
      ends[k * 2 + e] = l[i + 1];
    }
    joined[k] = Math.min(near[0], near[1]) < 1e-3 ? 1 : 0;
  });
  // A hem is not level. What is cut there is a part of it, and the middle of that is not the middle of the whole.
  for (const [end, inwards] of neck ? [[0, 1]] : [[0, 1], [ROWS - 1, -1]])
    for (let i = 7, part = false; i >= 0; i--) {
      const [now, inside] = [end + i * inwards, end + (i + 1) * inwards];
      part ||= !(rows[now * PER + 4] > rows[inside * PER + 4] * 0.93 && rows[now * PER + 5] > rows[inside * PER + 5] * 0.93);
      if (part) rows[now * PER] = rows[now * PER + 1] = rows[now * PER + 4] = ends[now * 2] = ends[now * 2 + 1] = NaN;
    }
  for (const c of [0, 1, 4]) {
    mend(rows, c, PER, ROWS);
    soften(rows, c, PER, ROWS, 4);
  }
  // Below the lowest that still reaches the middle, trousers are two legs.
  let fork = half ? 0 : ROWS;
  if (kind === "trousers") for (fork = ROWS; fork > 0 && joined[fork - 1]; fork--);
  for (const e of fork < ROWS ? [0, 1] : []) {
    mend(ends, fork * 2 + e, 2, ROWS - fork);
    soften(ends, fork * 2 + e, 2, ROWS - fork, 3);
  }
  yield;

  const out = new Float32Array(ROWS * LINE).fill(NaN);
  for (let k = 0; k < ROWS; k++) {
    const [row, o, l] = [k * PER, k * LINE, cuts[k]];
    const [mx, mz] = [rows[row], rows[row + 1]];
    const first = (rows[row + 2] = k < fork ? -TURN / 4 : Math.atan2(-mx, ends[k * 2] - mz));
    const last = (rows[row + 3] = k < fork ? (TURN * 3) / 4 : Math.atan2(-mx, ends[k * 2 + 1] - mz) + TURN);
    const wide = (last - first) / WAYS;
    for (let i = 0; i < l.length; i += 4) {
      const [ax, az, dx, dz] = [l[i] - mx, l[i + 1] - mz, l[i + 2] - l[i], l[i + 3] - l[i + 1]];
      let [u, w] = [way(ax, az, first, last), way(ax + dx, az + dz, first, last)];
      if (Math.abs(u - w) > Math.PI) [u, w] = [Math.max(u, w), Math.min(u, w) + TURN];
      for (let j = Math.max(0, Math.ceil((Math.min(u, w) - first) / wide)); j <= Math.floor((Math.max(u, w) - first) / wide); j++) {
        const cross = Math.sin(first + j * wide) * dz - Math.cos(first + j * wide) * dx;
        const far = (ax * dz - az * dx) / cross;
        const c = o + (j > WAYS ? j - WAYS : j);
        // Of two layers it is the outer one.
        if (Math.abs(cross) > 1e-9 && !(far < out[c])) out[c] = far;
      }
    }
    if (k < fork) out[o] = out[o + WAYS] = Number.isNaN(out[o]) ? out[o + WAYS] : out[o];
    else {
      out[o] = Math.hypot(mx, ends[k * 2] - mz);
      out[o + WAYS] = Math.hypot(mx, ends[k * 2 + 1] - mz);
    }
  }
  yield;
  // Where there is no cloth, under a hem, in a neck or where a sleeve begins, it is as it is above and below, or else beside.
  for (let j = 0; j < LINE; j++) mend(out, j, LINE, ROWS);
  const far = new Float32Array(LINE);
  for (let k = 0; k < ROWS; k++) {
    mend(out, k * LINE, 1, LINE);
    // A string or a button is not the shape of him.
    plain(out, k * LINE, 1, LINE, far);
  }
  yield;
  for (let j = 0; j < LINE; j++) soften(out, j, LINE, ROWS, 3);
  for (let k = 0; k < ROWS; k++) soften(out, k * LINE, 1, LINE, 3, k < fork);
  yield;

  const leg = new Float32Array(ROWS * LINE);
  const body = new Float32Array(ROWS * LINE).fill(NaN);
  for (let k = 0; k < ROWS; k++) {
    if (k % 12 === 11) yield;
    const [row, o] = [k * PER, k * LINE];
    const [first, wide, b] = [rows[row + 2], (rows[row + 3] - rows[row + 2]) / WAYS, rows[row + 4]];
    let [x0, z0] = [0, 0];
    for (let j = 0; j < LINE; j++) {
      const [x1, z1] = [out[o + j] * Math.sin(first + j * wide), out[o + j] * Math.cos(first + j * wide)];
      far[j] = j ? far[j - 1] + Math.hypot(x1 - x0, z1 - z0) : 0;
      [x0, z0] = [x1, z1];
    }
    rows[row + 5] = wideFor(far[WAYS], b);
    rows[row + 6] = wideFor(far[WAYS] * 2, b);
    spread(far, rows[row + 5], b, -TURN / 4, (TURN * 3) / 4, leg, o);
    if (k >= fork) spread(far, rows[row + 6], b, 0, TURN / 2, body, o);
  }
  if (half) for (let j = 0; j < LINE; j++) mend(body, j, LINE, ROWS);
  // Where two legs become one body there is more cloth than fits on a table: for a hand's breadth it gives a little.
  if (kind === "trousers") for (const c of [5, 6]) soften(rows, c, PER, ROWS, 40);
  return { from, step, fork: from + (fork - 0.5) * step, rows, out, leg, body };
}

/** What `lay` says: across and deep, once it is flat; half the width of the tube there; and where its middle was, across. */
const laid = { across: 0, deep: 0, wide: 0, middle: 0 };
/** Where a point of the tube comes to lie, as a leg or as half of a body. */
function lay(t: Tube, height: number, across: number, deep: number, leg: boolean): typeof laid {
  const { rows, out } = t;
  const h = clamp((height - t.from) / t.step, 0, ROWS - 1.001);
  const k = Math.floor(h);
  const f = h - k;
  const r = k * PER;
  const s = r + PER;
  const middle = lerp(rows[r], rows[s], f);
  const x = across - middle;
  const z = deep - lerp(rows[r + 1], rows[s + 1], f);
  const first = lerp(rows[r + 2], rows[s + 2], f);
  const last = lerp(rows[r + 3], rows[s + 3], f);
  const B = lerp(rows[r + 4], rows[s + 4], f);
  const A = leg ? lerp(rows[r + 5], rows[s + 5], f) : lerp(rows[r + 6], rows[s + 6], f);
  const q = clamp(((way(x, z, first, last) - first) / (last - first)) * WAYS, 0, WAYS - 1e-3);
  const j = Math.floor(q);
  const g = q - j;
  const o = k * LINE + j;
  const p = o + LINE;
  const turned = leg ? t.leg : t.body;
  const v = lerp(lerp(turned[o], turned[o + 1], g), lerp(turned[p], turned[p + 1], g), f);
  const cloth = lerp(lerp(out[o], out[o + 1], g), lerp(out[p], out[p + 1], g), f);
  // Off the cloth, not off the middle: where that runs aslant it is less.
  const slant = (lerp(out[o + 1] - out[o], out[p + 1] - out[p], f) * WAYS) / (last - first) / cloth;
  const off = Math.max(-0.7 * B, (Math.hypot(x, z) - cloth) / Math.hypot(1, slant));
  const sin = Math.sin(v);
  const cos = Math.cos(v);
  const l = Math.hypot(sin / A, cos / B);
  laid.across = A * sin + (off * sin) / A / l;
  laid.deep = B * cos + (off * cos) / B / l;
  laid.wide = A;
  laid.middle = middle;
  return laid;
}

// ------------------------------------------------------------ how each is hung up --

/** Where a point goes. `i`: which one, for what hangs on its bones. */
type Hang = (i: number, p: Readonly<P3>, out: P3) => void;
type Goes = (x: number, y: number, z: number, out: P3) => void;

/** The bones that carry a sleeve. The one in between turns half as far, and counts for half. */
const ARM = /^(upperarm|armtwist|elbow|forearm|twist|hand|fingers|fingertips|thumb|pinky)_/;
const SHOULDER = /^shoulder_/;
/** How much of each point is a sleeve on that side. Null: it has none. */
function sleeved(p: Piece, side: "L" | "R"): Float32Array | null {
  const share = p.skeleton.bones.map((b) => (!b.name.endsWith(`_${side}`) ? 0 : ARM.test(b.name) ? 1 : SHOULDER.test(b.name) ? 0.5 : 0));
  const [bone, part] = [p.geometry.getAttribute("skinIndex"), p.geometry.getAttribute("skinWeight")];
  const w = new Float32Array(p.position.count);
  for (let i = 0; i < w.length; i++) for (let c = 0; c < 4; c++) w[i] += share[bone.getComponent(i, c)] * part.getComponent(i, c);
  return w.some((k) => k > 0.5) ? w : null;
}

/** A sleeve begins to be one this many hundredths of a metre before the shoulder, and turns down over this many after it. */
const BEFORE = 20;
const BEND = 12;
/**
 * The line a sleeve hangs along. At the shoulder it goes as he holds his arm, and further on it goes down. For every centimetre
 * of it: how far across, how high, and which way it goes, radians from straight down.
 */
function fall(across: number, up: number, was: number, then: number): Float32Array {
  const line = new Float32Array(91 * 3);
  const goes = (i: number): number => lerp(was, then, smoothstep(i - BEFORE, -2, BEND));
  line.set([across, up, goes(BEFORE)], BEFORE * 3);
  for (const on of [1, -1])
    for (let i = BEFORE + on; i >= 0 && i <= 90; i += on) {
      const a = goes(i - on / 2);
      line.set([line[(i - on) * 3] + Math.sin(a) * 0.01 * on, line[(i - on) * 3 + 1] - Math.cos(a) * 0.01 * on, goes(i)], i * 3);
    }
  return line;
}

function* clothWork(p: Piece, how: Cloth): Work<Hang> {
  const n = p.position.count;
  const joint = (name: string): THREE.Vector3 => new THREE.Vector3().setFromMatrixPosition(p.skeleton.boneInverses[p.skeleton.bones.findIndex((b) => b.name === name)].clone().invert());
  const all = (f: (x: number, y: number, z: number) => P3): Float32Array => {
    const out = new Float32Array(n * 3);
    for (let i = 0; i < n; i++) out.set(f(p.position.getX(i), p.position.getY(i), p.position.getZ(i)), i * 3);
    return out;
  };
  // Trousers are higher in front than behind; a hanger with clips holds them level.
  const level = (y: number, z: number): number => (how.sleeve === undefined ? y - 0.2 * (z - 0.03) * smoothstep(y, 0.9, 1.04) : y);
  const halves: { arm: Float32Array | null; lies: Goes; falls: Goes }[] = [];
  for (const side of [1, -1] as const) {
    const arm = sleeved(p, side > 0 ? "L" : "R");
    const half = yield* tubeWork(all((x, y, z) => [level(y, z), side * x, z]), p.index, (i) => !arm || arm[i] < 0.5, how.flat, how.trousers ? "trousers" : "body", how.sleeve !== undefined);
    const hip = lay(half, half.fork, 0.1, 0, true).wide;
    const lies: Goes = (x, y, z, out) => {
      const up = level(y, z);
      const leg = how.trousers ? 1 - smoothstep(up, half.fork, half.fork + 0.1) : 0;
      let [across, deep] = [0, 0];
      if (leg > 0) {
        // A leg that gets narrower goes on hanging from the middle of itself.
        const l = lay(half, up, side * x, z, true);
        across = (l.across + (l.wide + hip) / 2 + 0.003) * leg;
        deep = l.deep * leg;
      }
      if (leg < 1) {
        const l = lay(half, up, side * x, z, false);
        across += l.across * (1 - leg);
        deep += l.deep * (1 - leg);
      }
      out[0] = side * across;
      out[1] = up;
      out[2] = deep;
    };
    if (!arm) {
      halves.push({ arm, lies, falls: lies });
      continue;
    }
    const from = joint(side > 0 ? "upperarm_L" : "upperarm_R");
    const to = joint(side > 0 ? "forearm_L" : "forearm_R");
    const l = Math.hypot(to.x - from.x, to.y - from.y);
    const [cx, cy] = [(side * (to.x - from.x)) / l, (to.y - from.y) / l];
    const along = (x: number, y: number): number => side * (x - from.x) * cx + (y - from.y) * cy;
    const over = (x: number, y: number): number => (y - from.y) * cx - side * (x - from.x) * cy;
    const sleeve = yield* tubeWork(all((x, y, z) => [along(x, y), over(x, y), z]), p.index, (i) => arm[i] > 0.6, how.flat, "sleeve", false);
    const line = fall(lay(half, from.y, side * from.x, from.z, false).across, from.y, Math.atan2(cx, -cy), how.sleeve ?? 0);
    const falls: Goes = (x, y, z, out) => {
      const t = along(x, y);
      const { across, deep, middle } = lay(sleeve, t, over(x, y), z, true);
      const q = clamp(t * 100 + BEFORE, 0, 89.999);
      const j = Math.floor(q);
      const [a, f] = [j * 3, q - j];
      const goes = lerp(line[a + 2], line[a + 5], f);
      out[0] = side * (lerp(line[a], line[a + 3], f) + Math.cos(goes) * (across + middle));
      out[1] = lerp(line[a + 1], line[a + 4], f) + Math.sin(goes) * (across + middle);
      out[2] = deep + (how.before ?? 0) * smoothstep(t, 0.04, 0.2);
    };
    halves.push({ arm, lies, falls });
  }
  const one: P3 = [0, 0, 0];
  return (i, [x, y, z], out) => {
    const { arm, lies, falls } = halves[x >= 0 ? 0 : 1];
    const w = arm ? Math.min(1, arm[i]) : 0;
    if (w < 1) lies(x, y, z, out);
    if (w > 0) {
      falls(x, y, z, one);
      for (let c = 0; c < 3; c++) out[c] = w < 1 ? lerp(out[c], one[c], w) : one[c];
    }
    out[1] -= how.top;
  };
}

/** The middle of the ring of a hat on his head, up and out, m in the file, and how far it leans back there. */
const RING = { up: 1.7135, out: 0.0235, leans: 0.21 };
/** The middle of a foot, aside and out, m in the file, and how far his toes are turned out. */
const FOOT = { aside: 0.161, out: 0.06, turned: 0.04 };

function* hangWork(p: Piece, how: How): Work<Hang> {
  if ("top" in how) return yield* clothWork(p, how);
  if ("inside" in how) {
    const [s, c] = [Math.sin(RING.leans), Math.cos(RING.leans)];
    return (_, [x, y, z], out) => {
      out[0] = x;
      out[1] = (y - RING.up) * c - (z - RING.out) * s - how.inside;
      out[2] = (y - RING.up) * s + (z - RING.out) * c;
    };
  }
  if ("sole" in how) {
    const [s, c] = [Math.sin(FOOT.turned), Math.cos(FOOT.turned)];
    return (_, [x, y, z], out) => {
      const side = x >= 0 ? 1 : -1;
      const [a, b] = [side * x - FOOT.aside, z - FOOT.out];
      out[0] = side * (how.aside + a * c - b * s);
      out[1] = y + how.sole;
      out[2] = a * s + b * c;
    };
  }
  return (_, [x, y, z], out) => {
    out[0] = x;
    out[1] = y - how.bridge[0];
    out[2] = z - how.bridge[1];
  };
}

/** The shape once every point has gone where it hangs, and what faces out goes on facing out. Colours and pictures are the piece's own. */
export function* hungWork(p: Piece, how: How): Work<THREE.BufferGeometry> {
  const hang = yield* hangWork(p, how);
  const faces = p.geometry.getAttribute("normal");
  const n = p.position.count;
  const place = new Float32Array(n * 3);
  const face = new Int8Array(n * 4);
  const [at, step, a, b, c] = [0, 0, 0, 0, 0].map((): P3 => [0, 0, 0]);
  const [N, U, V] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  for (let i = 0; i < n; i++) {
    if (i % 128 === 127) yield;
    N.fromBufferAttribute(p.position, i).toArray(at);
    hang(i, at, a);
    place.set(a, i * 3);
    // Two small steps along the cloth, before and after: what stood across both does so still.
    N.fromBufferAttribute(faces, i).normalize();
    U.set(Math.abs(N.x) < 0.7 ? 1 : 0, Math.abs(N.x) < 0.7 ? 0 : 1, 0).cross(N).normalize();
    V.crossVectors(N, U);
    for (const [to, by] of [[b, U], [c, V]] as const) {
      for (let k = 0; k < 3; k++) step[k] = at[k] + by.getComponent(k) * 0.003;
      hang(i, step, to);
    }
    U.set(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    V.set(c[0] - a[0], c[1] - a[1], c[2] - a[2]);
    N.crossVectors(U, V);
    // In a fold both may come to the same place. There it faces as it did: a point that faces nowhere is a black hole in the picture.
    if (N.length() < 1e-8) N.fromBufferAttribute(faces, i);
    N.normalize().multiplyScalar(127);
    for (let k = 0; k < 3; k++) face[i * 4 + k] = Math.round(N.getComponent(k));
  }
  const normal = new THREE.BufferAttribute(face, 4, true);
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(place, 3));
  g.setAttribute("normal", normal);
  g.setAttribute("uv", p.geometry.getAttribute("uv"));
  g.setAttribute("color", p.geometry.getAttribute("color"));
  g.setIndex("top" in how ? yield* turnedWork(p, faces, g.getAttribute("position"), normal) : p.index);
  return g;
}

type Attribute = Piece["position"];
/** Where cloth is folded over itself some little faces come to lie with their back to the front, and the light would fall on them from behind. They are turned over. */
function* turnedWork(p: Piece, faces: Attribute, place: Attribute, normal: Attribute): Work<THREE.BufferAttribute> {
  const index = p.index.clone();
  const [a, b, c, n] = [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()];
  const front = (at: Attribute, says: Attribute, t: number): boolean => {
    a.fromBufferAttribute(at, index.getX(t));
    b.fromBufferAttribute(at, index.getX(t + 1)).sub(a);
    c.fromBufferAttribute(at, index.getX(t + 2)).sub(a);
    b.cross(c);
    let sum = 0;
    for (let k = 0; k < 3; k++) sum += n.fromBufferAttribute(says, index.getX(t + k)).dot(b);
    return sum > 0;
  };
  for (let t = 0; t < index.count; t += 3) {
    if (t % 1536 === 1533) yield;
    if (front(p.position, faces, t) === front(place, normal, t)) continue;
    const second = index.getX(t + 1);
    index.setX(t + 1, index.getX(t + 2));
    index.setX(t + 2, second);
  }
  return index;
}
