/**
 * The library of movements (public/dyning/moves.v1.bin, made by
 * scripts/dyning/moves.py from motion capture and by hand) and how several of
 * them are laid over each other.
 *
 * A picture is nineteen turns, each told against the bone it hangs from and
 * away from the rest pose, and where the hips are over the ground between the
 * feet. The bones in between are not in the file: walk.ts gives them their
 * half. Nothing in here knows about three.js or about time.
 */
import { SIDES } from "./rig";

/** The bones that are in the file, in its order: what they hang from comes first. */
export const KEPT: readonly string[] = [
  "hips", "chest", "head",
  ...SIDES.flatMap((s) => ["clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"].map((b) => `${b}_${s}`)),
];
export const K = Object.fromEntries(KEPT.map((n, i) => [n, i])) as Record<string, number>;
const hangs = (n: string): string | null => {
  const s = n.slice(-2);
  const up: Record<string, string> = { chest: "hips", head: "chest", clavicle: "chest", upperarm: "clavicle", forearm: "upperarm", hand: "forearm", thigh: "hips", shin: "thigh", foot: "shin", toe: "foot" };
  const b = s === "_L" || s === "_R" ? n.slice(0, -2) : n;
  const u = up[b];
  if (!u) return null;
  return u === "hips" || u === "chest" ? u : u + s;
};
/** -1 for the hips. */
export const UP: readonly number[] = KEPT.map((n) => {
  const u = hangs(n);
  return u === null ? -1 : K[u];
});
/** The same bone on the other side. */
const TWIN: readonly number[] = KEPT.map((n) => (n.endsWith("_L") ? K[`${n.slice(0, -1)}R`] : n.endsWith("_R") ? K[`${n.slice(0, -1)}L`] : K[n]));
export const JOINTS = KEPT.length;

export type Clip = {
  name: string;
  /** Pictures. A loop goes from the last one back to the first. */
  n: number;
  loop: boolean;
  /** How long it takes when nothing else sets its pace. */
  seconds: number;
  /** For a stride: the speed it is for, m/s, how far it goes, m, and for how much of it each foot is down. */
  speed: number;
  metres: number;
  duty: number;
  /** Which arms a gesture needs ("L", "R", "LR"), whether it takes the whole of him, and what the hand is doing. */
  arms: string;
  whole: boolean;
  fist: string;
  /** n * 19 * 4, n * 3, and n flags: 1 the left foot is down, 2 the right. */
  q: Float32Array;
  h: Float32Array;
  down: Uint8Array;
};

export type Moves = {
  /** The leg he had, m: hips are told for that one. */
  leg: number;
  all: ReadonlyMap<string, Clip>;
  /** Throws when the library has no such move: a slip of the pen, not something that happens to a visitor. */
  get(name: string): Clip;
};

type Told = { name: string; at: number; n: number; loop?: number; seconds?: number; speed?: number; metres?: number; duty?: number; arms?: string; whole?: number; fist?: string };

const ROW = JOINTS * 3 + 4;

export function unpackMoves(file: ArrayBuffer): Moves {
  const v = new DataView(file);
  if (v.getUint32(0, true) !== 0x314d5944) throw new Error("dyning: that is no library of moves");
  const long = v.getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(file, 8, long))) as { v: number; bones: string[]; leg: number; clips: Told[] };
  if (head.v !== 1 || head.bones.join() !== KEPT.join()) throw new Error("dyning: moves.v1.bin is from another time");
  const raw = new Int16Array(file.slice(8 + long));
  const all = new Map<string, Clip>();
  for (const c of head.clips) {
    const q = new Float32Array(c.n * JOINTS * 4);
    const h = new Float32Array(c.n * 3);
    const down = new Uint8Array(c.n);
    for (let t = 0; t < c.n; t++) {
      const r = (c.at + t) * ROW;
      for (let j = 0; j < JOINTS; j++) {
        const a = raw[r + j * 3];
        const b = raw[r + j * 3 + 1];
        const x = ((a >> 1) / 16383) * Math.SQRT1_2;
        const y = ((b >> 1) / 16383) * Math.SQRT1_2;
        const z = ((raw[r + j * 3 + 2] >> 1) / 16383) * Math.SQRT1_2;
        const w = Math.sqrt(Math.max(0, 1 - x * x - y * y - z * z));
        const big = (a & 1) + 2 * (b & 1);
        const o = (t * JOINTS + j) * 4;
        // The one that was left out is the biggest, and was made positive.
        let k = 0;
        for (let i = 0; i < 4; i++) q[o + i] = i === big ? w : [x, y, z][k++];
      }
      for (let i = 0; i < 3; i++) h[t * 3 + i] = raw[r + JOINTS * 3 + i] / 1e4;
      down[t] = raw[r + JOINTS * 3 + 3];
    }
    all.set(c.name, {
      name: c.name, n: c.n, loop: !!c.loop, seconds: c.seconds ?? Math.max(0.01, (c.n - 1) / 30), speed: c.speed ?? 0, metres: c.metres ?? 0, duty: c.duty ?? 1,
      arms: c.arms ?? "", whole: !!c.whole, fist: c.fist ?? "", q, h, down,
    });
  }
  return {
    leg: head.leg,
    all,
    get(name) {
      const c = all.get(name);
      if (!c) throw new Error(`dyning: moves.v1.bin has no ${name}`);
      return c;
    },
  };
}

/** Which bones a layer is for: all, or what one does with an arm. */
export type Mask = Float32Array;
const ARM = ["clavicle", "upperarm", "forearm", "hand"];
export const maskOf = (parts: Partial<Record<"legs" | "chest" | "head" | "L" | "R", number>>): Mask => {
  const m = new Float32Array(JOINTS);
  KEPT.forEach((n, i) => {
    const s = n.slice(-1) as "L" | "R";
    if (n === "chest") m[i] = parts.chest ?? 0;
    else if (n === "head") m[i] = parts.head ?? 0;
    else if (n !== "hips" && ARM.includes(n.slice(0, -2))) m[i] = parts[s] ?? 0;
    else m[i] = parts.legs ?? 0;
  });
  return m;
};

const four = new Float64Array(4);

/** Several clips at once, each with its share. */
export class Mix {
  /** Turns against the bone above, xyzw. */
  readonly q = new Float64Array(JOINTS * 4);
  readonly h = new Float64Array(3);
  /** How much of what is in here has the left foot on the ground, and the right. */
  readonly down: [number, number] = [0, 0];
  private readonly w = new Float64Array(JOINTS);
  private hw = 0;

  clear(): void {
    this.q.fill(0);
    this.h.fill(0);
    this.w.fill(0);
    this.hw = this.down[0] = this.down[1] = 0;
  }

  /**
   * `t`: 0..1 through it (round and round for a loop). `share`: any size,
   * `end` divides. `mirror`: the other way round.
   */
  add(c: Clip, t: number, share: number, mirror = false): void {
    if (share <= 1e-4) return;
    const { n } = c;
    const x = c.loop ? (t - Math.floor(t)) * n : Math.min(1, Math.max(0, t)) * (n - 1);
    const i = Math.min(n - 1, Math.floor(x));
    const k = x - i;
    const at = (d: number): number => (c.loop ? (i + d + n) % n : Math.min(n - 1, Math.max(0, i + d)));
    const a = at(-1);
    const b = i;
    const e = at(1);
    const f = at(2);
    // Through four pictures (Catmull and Rom): thirty a second look like as many as the screen has.
    const k2 = k * k;
    const k3 = k2 * k;
    const wa = -0.5 * k3 + k2 - 0.5 * k;
    const wb = 1.5 * k3 - 2.5 * k2 + 1;
    const we = -1.5 * k3 + 2 * k2 + 0.5 * k;
    const wf = 0.5 * k3 - 0.5 * k2;
    const Q = c.q;
    for (let j = 0; j < JOINTS; j++) {
      const s = (mirror ? TWIN[j] : j) * 4;
      const ob = b * JOINTS * 4 + s;
      const oa = a * JOINTS * 4 + s;
      const oe = e * JOINTS * 4 + s;
      const of = f * JOINTS * 4 + s;
      let da = 0;
      let de = 0;
      let df = 0;
      for (let m = 0; m < 4; m++) {
        da += Q[oa + m] * Q[ob + m];
        de += Q[oe + m] * Q[ob + m];
        df += Q[of + m] * Q[ob + m];
      }
      const sa = da < 0 ? -wa : wa;
      const se = de < 0 ? -we : we;
      const sf = df < 0 ? -wf : wf;
      let l = 0;
      for (let m = 0; m < 4; m++) {
        four[m] = Q[oa + m] * sa + Q[ob + m] * wb + Q[oe + m] * se + Q[of + m] * sf;
        l += four[m] * four[m];
      }
      if (mirror) {
        four[1] = -four[1];
        four[2] = -four[2];
      }
      this.lay(j, share / Math.sqrt(l));
    }
    const o = b * 3;
    const hx = c.h[a * 3] * wa + c.h[o] * wb + c.h[e * 3] * we + c.h[f * 3] * wf;
    this.h[0] += (mirror ? -hx : hx) * share;
    this.h[1] += (c.h[a * 3 + 1] * wa + c.h[o + 1] * wb + c.h[e * 3 + 1] * we + c.h[f * 3 + 1] * wf) * share;
    this.h[2] += (c.h[a * 3 + 2] * wa + c.h[o + 2] * wb + c.h[e * 3 + 2] * we + c.h[f * 3 + 2] * wf) * share;
    this.hw += share;
    const d = c.down[k < 0.5 ? b : e];
    this.down[mirror ? 1 : 0] += d & 1 ? share : 0;
    this.down[mirror ? 0 : 1] += d & 2 ? share : 0;
  }

  /** `four` on top of what joint j has, with this share. */
  private lay(j: number, share: number): void {
    const o = j * 4;
    const { q } = this;
    const d = q[o] * four[0] + q[o + 1] * four[1] + q[o + 2] * four[2] + q[o + 3] * four[3];
    const s = d < 0 ? -share : share;
    for (let m = 0; m < 4; m++) q[o + m] += four[m] * s;
    this.w[j] += share;
  }

  /** Makes turns of the sums again. */
  end(): void {
    const { q, h } = this;
    for (let j = 0; j < JOINTS; j++) {
      const o = j * 4;
      const l = Math.hypot(q[o], q[o + 1], q[o + 2], q[o + 3]);
      if (l < 1e-9) {
        q[o] = q[o + 1] = q[o + 2] = 0;
        q[o + 3] = 1;
      } else for (let m = 0; m < 4; m++) q[o + m] /= l;
    }
    if (this.hw > 0) {
      for (let i = 0; i < 3; i++) h[i] /= this.hw;
      this.down[0] /= this.hw;
      this.down[1] /= this.hw;
    }
  }

  /** Another one over this, bone by bone. Both have been ended. `hips`: how much of its hips. */
  over(o: Mix, share: number, mask: Mask | null = null, hips = share): void {
    if (share <= 1e-4) return;
    const { q } = this;
    for (let j = 0; j < JOINTS; j++) {
      const k = share * (mask ? mask[j] : 1);
      if (k <= 1e-5) continue;
      const i = j * 4;
      const d = q[i] * o.q[i] + q[i + 1] * o.q[i + 1] + q[i + 2] * o.q[i + 2] + q[i + 3] * o.q[i + 3];
      const s = d < 0 ? -k : k;
      let l = 0;
      for (let m = 0; m < 4; m++) {
        q[i + m] = q[i + m] * (1 - k) + o.q[i + m] * s;
        l += q[i + m] * q[i + m];
      }
      l = Math.sqrt(l) || 1;
      for (let m = 0; m < 4; m++) q[i + m] /= l;
    }
    for (let i = 0; i < 3; i++) this.h[i] += (o.h[i] - this.h[i]) * hips;
    this.down[0] += (o.down[0] - this.down[0]) * hips;
    this.down[1] += (o.down[1] - this.down[1]) * hips;
  }
}
