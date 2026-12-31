/**
 * What hands do all day. Each is a small sum of the clock: where the two
 * wrists are, which way the fingers point and the back of the hand lies, how
 * far he bends for it, and what he looks at.
 *
 * In his own axes, metres: +z before him, his left is +x, the floor under
 * his feet is 0. `desk` is what the place has in front of him (0: nothing).
 */
import type { Busy } from "../../sim/people";

type V = readonly [number, number, number];
export type Arm = {
  /** How much of this counts, 0..1; where the wrist is. */
  on: number;
  x: number;
  y: number;
  z: number;
  /** The hand itself, when `turn` says how much: where the fingers point, and which way its back faces. */
  turn: number;
  way: V;
  back: V;
  curl: number;
  /** Where the elbow points; null: down and out. */
  pole: V | null;
  /** How quickly it gets there, 1/s; 0 is as usual. */
  quick: number;
};
const makeArm = (): Arm => ({ on: 0, x: 0, y: 0, z: 0, turn: 0, way: [0, 0, 1], back: [0, 1, 0], curl: 20, pole: null, quick: 0 });
export const ARMS: readonly [Arm, Arm] = [makeArm(), makeArm()];
export function resetArms(): void {
  for (const a of ARMS) {
    a.on = a.turn = a.quick = 0;
    a.curl = 20;
    a.pole = null;
  }
}

export type Work = {
  t: number;
  own: number;
  /** 1 for a man of 1.8 m. */
  size: number;
  desk: number;
  at: number;
  /** Heights of his: hips, chest, shoulders, the root of the head, the eyes; and how far his head is before his heels. */
  hips: number;
  chest: number;
  shoulder: number;
  head: number;
  headZ: number;
  eyes: number;
  seated: boolean;
  low: boolean;
  /** What comes of it for the rest of him: how far he bends, radians; how much his chest turns; how much he goes down, m. */
  bow: number;
  twist: number;
  dip: number;
  look: V | null;
  /** How far the cup is tipped; how near the ball is to his hands, 0..1. */
  tip: number;
  hit: number;
  arms: readonly [Arm, Arm];
  /** For him who lies or leans back: a place on his belly and one behind his neck, and which way his front faces. */
  belly: [number, number, number];
  nape: [number, number, number];
  front: [number, number, number];
};

const TURN = Math.PI * 2;
const DOWN: V = [0, 1, 0];
/** 0 to 1 and back within `long` s of every `every` s, with soft ends; `off` is his own. */
function now(t: number, every: number, long: number, off: number, soft = 0.45): number {
  const x = t / every + off;
  const s = (x - Math.floor(x)) * every;
  if (s > long) return 0;
  const a = Math.min(1, s / soft, (long - s) / soft);
  return a * a * (3 - 2 * a);
}

function set(a: Arm, x: number, y: number, z: number, curl: number, way?: V, back?: V, turn = 0.9): void {
  a.on = 1;
  a.x = x;
  a.y = y;
  a.z = z;
  a.curl = curl;
  if (way && back) {
    a.way = way;
    a.back = back;
    a.turn = turn;
  }
}
const OUT_L: V = [1, -0.15, -0.55];
const OUT_R: V = [-1, -0.15, -0.55];

/** More than the places ask for: what somebody does who has nothing to do. */
export type Idle = "behind" | "clasp" | "knees" | "thighs" | "belly" | "nape" | "one" | "sides" | "pillow" | "deck";

export function handsFor(busy: Busy | Idle, w: Work): void {
  const [L, R] = w.arms;
  const { t, own, size: s, shoulder } = w;
  const desk = w.desk > 0 ? w.desk : w.seated ? w.hips + 0.2 * s : 0.94 * s;
  // The near edge of it, and a hand's breadth in.
  const z = Math.max(0.27 * s, (w.at || 0.34) + 0.02);
  const S = Math.sin;
  const C = Math.cos;
  switch (busy) {
    case "counter": {
      // Wipes for a while, then stands with both hands on it.
      const wipe = now(t, 11, 4.6, own);
      const a = t * 4.4;
      set(L, 0.21 * s, desk + 0.045, z + 0.02, 14, [-0.25, -0.05, 1], DOWN);
      set(R, (-0.2 + wipe * (0.1 + 0.13 * C(a))) * s, desk + 0.045, z + 0.02 + wipe * (0.09 + 0.06 * S(a)), 12, [0.3, -0.05, 1], DOWN);
      w.bow = 0.14 + 0.1 * wipe;
      if (wipe > 0.3) w.look = [-0.05, desk, z + 0.15];
      break;
    }
    case "wax": {
      // The board stands before him: round and round, up and down it, and now and then he steps back and looks at it.
      const go = 1 - now(t, 14, 2.4, own, 0.6);
      const a = t * TURN * 1.2;
      const y = (1.06 + 0.2 * S(t * 0.5)) * s;
      const far = Math.max(0.36, w.at || 0.46) - 0.05;
      set(R, (-0.03 + 0.09 * C(a)) * s, y + 0.085 * S(a), far - 0.1 * (1 - go), 34, [0.25, 0.9, 0.25], [0, 0.15, -1]);
      set(L, 0.2 * s, 1.02 * s, far - 0.03, 46, [-0.35, 0.75, 0.45], [0.8, 0.1, -0.6]);
      w.bow = 0.1 * go;
      w.look = [0, go > 0.5 ? y : 0.8 * s, far + 0.1];
      break;
    }
    case "knead": {
      const a = t * TURN * 0.8;
      const push = 0.5 + 0.5 * S(a);
      set(L, 0.085 * s, desk + 0.09 - 0.03 * push, z + 0.05 + 0.11 * push, 48, [-0.35, -0.45, 1], DOWN);
      set(R, -0.085 * s, desk + 0.09 - 0.03 * push, z + 0.03 + 0.11 * push, 48, [0.35, -0.45, 1], DOWN);
      w.bow = 0.24 + 0.09 * push;
      w.look = [0, desk, z + 0.2];
      break;
    }
    case "drum": {
      // One hand and then the other, the strong one on the beat. What is low is the bass: half as fast, and bent over it.
      const top = w.desk > 0 ? w.desk : 0.62 * s;
      const deep = top < 0.72 * s;
      const a = t * TURN * (deep ? 0.91 : 1.82);
      const r = Math.max(0, S(a)) ** 0.7;
      const l = Math.max(0, -S(a)) ** 0.7 * (0.65 + 0.35 * S(a / 4 + own));
      set(R, -0.12 * s, top + 0.035 + 0.2 * r, z + 0.12, 22, [0.2, 0.5 * r - 0.1, 1], DOWN);
      set(L, 0.12 * s, top + 0.035 + 0.2 * l, z + 0.12, 22, [-0.2, 0.5 * l - 0.1, 1], DOWN);
      L.quick = R.quick = 40;
      w.bow = (deep ? 0.42 : 0.16) + 0.05 * S(a / 2);
      w.twist = 0.07 * S(a / 2);
      w.dip = 0.014 * (1 + S(a * 2));
      if (now(t, 11, 6, own) < 0.5) w.look = [0, top, z + 0.25];
      break;
    }
    case "knife": {
      const go = 1 - now(t, 9, 2.4, own);
      const a = t * TURN * 1.9;
      const along = 0.05 * S(t * 0.9);
      set(L, (0.11 + along) * s, desk + 0.05, z + 0.12, 42, [-0.8, -0.15, 0.7], DOWN);
      set(R, (-0.07 + along) * s, desk + 0.075 + 0.035 * Math.abs(S(a)) * go, z + 0.05, 74, [0.25, -0.25, 1], [-0.7, 0.7, 0]);
      R.quick = 30;
      w.bow = 0.24;
      w.look = [0, desk, z + 0.15];
      break;
    }
    case "plane": {
      const a = t * TURN * 0.52;
      const go = 0.5 + 0.5 * S(a);
      set(L, 0.05 * s, desk + 0.11, z + 0.1 + 0.27 * go, 68, [-0.4, -0.2, 1], DOWN);
      set(R, -0.07 * s, desk + 0.12, z - 0.02 + 0.27 * go, 72, [0.2, -0.3, 1], [-0.5, 0.8, 0]);
      w.bow = 0.26 + 0.2 * go;
      w.twist = 0.12 * go;
      w.look = [0, desk, z + 0.35];
      break;
    }
    case "wheel": {
      const a = 0.012 * S(t * 1.3);
      const up = 0.05 + 0.05 * S(t * 0.42);
      set(L, (0.1 + a) * s, desk + 0.07 + up, z + 0.12, 34, [-0.35, -0.35, 1], [1, 0.25, 0]);
      set(R, (-0.1 - a) * s, desk + 0.07 + up, z + 0.12, 34, [0.35, -0.35, 1], [-1, 0.25, 0]);
      w.bow = 0.34;
      w.look = [0, desk + 0.05, z + 0.15];
      break;
    }
    case "records": {
      const ear = now(t, 13, 5.5, own, 0.7);
      const beat = S(t * TURN * 0.909 * 2);
      set(L, (0.2 - 0.09 * ear) * s, desk + 0.05 + (w.head + 0.02 - desk - 0.05) * ear, (z + 0.07) * (1 - ear) + (w.headZ + 0.03) * ear, 28);
      set(R, (-0.16 + 0.025 * S(t * 2.1)) * s, desk + 0.05, z + 0.08 + 0.02 * C(t * 2.1), 16, [0.1, -0.1, 1], DOWN);
      w.bow = 0.14 + 0.03 * beat;
      w.dip = 0.012 * (1 + beat);
      if (ear < 0.5) w.look = [-0.05, desk, z + 0.2];
      break;
    }
    case "cup": {
      const sip = now(t, 13 + 5 * (own % 1), 2.6, own, 0.8);
      const mouth = w.head - 0.015 * s;
      const rest = w.desk > 0 ? desk + 0.055 : shoulder - 0.3 * s;
      const rz = w.desk > 0 ? z + 0.05 : 0.27 * s;
      set(R, (-0.17 + 0.11 * sip) * s, rest + (mouth - rest) * sip, rz + (w.headZ + 0.17 * s - rz) * sip, 58, [0.75, 0.05 + 0.3 * sip, 0.85], [-0.75, 0.15, 0.6]);
      if (w.desk > 0) set(L, 0.19 * s, desk + 0.045, z + 0.02, 20, [-0.8, -0.05, 0.75], DOWN);
      w.bow = w.desk > 0 ? 0.14 - 0.12 * sip : 0;
      w.tip = sip > 0.75 ? (sip - 0.75) * 4 : 0;
      break;
    }
    case "chess": {
      const move = now(t, 17, 2.2, own, 0.7);
      set(L, 0.055 * s, w.head - 0.05 * s, w.headZ + 0.1 * s, 62, [-0.4, 0.8, 0.1], [0.5, 0.1, 0.8]);
      set(R, (-0.18 + 0.14 * move) * s, desk + 0.045 + 0.05 * move, z + 0.02 + 0.2 * move, 24 + 22 * move, [0.55, -0.1, 0.8], DOWN);
      w.bow = 0.32 + 0.08 * move;
      w.look = [0, desk, z + 0.28];
      break;
    }
    case "draw": {
      const y = w.hips + 0.24 * s;
      const a = t * 7;
      const go = 1 - now(t, 8, 2.6, own);
      set(L, 0.16 * s, y - 0.02, 0.33 * s, 52, [-0.8, 0.1, 0.6], [0.3, -0.9, 0.3]);
      set(R, (-0.05 + 0.03 * S(a) * go + 0.03 * S(t * 0.7)) * s, y + 0.05 + 0.015 * C(a * 1.3) * go, 0.3 * s, 55, [0.5, -0.3, 0.8], [-0.6, 0.7, 0]);
      w.bow = 0.24;
      if (go > 0.5) w.look = [0, y, 0.38];
      break;
    }
    case "rod": {
      const bob = 0.012 * S(t * 0.9) + 0.07 * now(t, 21, 0.9, own, 0.25);
      set(R, -0.13 * s, w.hips + 0.1 * s, 0.22 * s, 78, [0.35, 0.05, 1], [-0.8, 0.5, 0]);
      set(L, 0.06 * s, w.hips + 0.24 * s + bob, 0.4 * s, 78, [-0.5, 0.15, 1], [0.7, -0.6, 0]);
      w.look = [0.1, -1.5, 9];
      break;
    }
    case "broom": {
      const a = S(t * TURN * 0.42);
      set(R, (-0.06 + 0.05 * a) * s, shoulder - 0.13 * s, 0.27 * s, 76, [0.7, 0.2, 0.6], [-0.5, 0.2, 0.8]);
      set(L, (0.1 + 0.13 * a) * s, w.hips + 0.05 * s, 0.36 * s, 76, [-0.7, 0, 0.6], [0.5, 0.2, 0.8]);
      w.bow = 0.16;
      w.twist = 0.16 * a;
      w.look = [0.1 + 0.3 * a, 0, 0.9];
      break;
    }
    case "brush": {
      const a = S(t * TURN * 0.46);
      const along = 0.13 * S(t * 0.37);
      set(R, (-0.1 + along) * s, shoulder - 0.02 + 0.17 * a * s, 0.4 * s, 62, [0.1, 0.35 - 0.5 * a, 1], [-0.7, 0.5, 0]);
      set(L, 0.21 * s, w.hips - 0.02, 0.12 * s, 70);
      w.look = [-0.1 + along, shoulder + 0.15 * a, 0.7];
      break;
    }
    case "guitar": {
      // Four strokes and a rest in it, and the left hand somewhere else every bar or two.
      const bar = Math.floor(t / 2.2);
      const n = Math.abs(S(bar * 91.7 + own * 13)) * 0.12;
      const beat = t * TURN * 1.82;
      const stroke = S(beat) * (0.5 + 0.5 * S(beat / 4 + 0.6));
      const y = w.seated ? w.hips + 0.22 * s : w.hips + 0.2 * s;
      set(R, -0.1 * s, y + 0.035 * stroke, 0.23 * s, 34, [0.85, -0.45, 0.35], [-0.2, 0.3, 1]);
      set(L, (0.44 - n) * s, y + (0.2 - n * 0.4) * s, (0.25 + n * 0.2) * s, 66, [-0.35, 0.75, 0.3], [0.35, -0.2, -0.9]);
      R.quick = 30;
      R.pole = [-1, -0.1, -0.3];
      w.bow = 0.1 + 0.03 * S(beat / 2);
      w.twist = 0.03 * S(beat / 4);
      if (now(t, 9, 5, own) > 0.5) w.look = [0.4, y + 0.2, 0.3];
      break;
    }
    case "paper":
      set(L, 0.2 * s, shoulder - 0.17 * s, 0.33 * s, 60, [-0.35, 0.65, 0.6], [0.6, -0.3, 0.7]);
      set(R, -0.2 * s, shoulder - 0.17 * s, 0.33 * s, 60, [0.35, 0.65, 0.6], [-0.6, -0.3, 0.7]);
      w.look = [0.12 * S(t * 0.8), shoulder - 0.12, 0.42];
      break;
    case "book": {
      const page = now(t, 16, 1, own, 0.4);
      const y = w.seated ? w.hips + 0.27 * s : shoulder - 0.25 * s;
      set(L, 0.115 * s, y, 0.29 * s, 46, [-0.5, 0.35, 0.8], [0.35, -0.9, 0.2]);
      set(R, (-0.115 + 0.12 * page) * s, y + 0.06 * page, 0.29 * s, 46, [0.5, 0.35, 0.8], [-0.35, -0.9, 0.2]);
      w.bow = 0.1;
      w.look = [0, y, 0.36];
      break;
    }
    case "glass":
      set(L, 0.1 * s, w.eyes - 0.05 * s, w.headZ + 0.2 * s, 60, [-0.35, 0.3, 0.9], [0.9, 0.2, 0]);
      set(R, -0.1 * s, w.eyes - 0.05 * s, w.headZ + 0.2 * s, 60, [0.35, 0.3, 0.9], [-0.9, 0.2, 0]);
      w.bow = 0.1;
      w.look = [2 * S(t * 0.23), w.eyes - 0.4, 9];
      break;
    case "tray":
      set(L, 0.25 * s, shoulder - 0.02, 0.21 * s, 4, [-0.15, 0.1, 1], [0, -1, 0.1]);
      break;
    case "hammer": {
      // Four blows, and then he looks at what he has done.
      const go = 1 - now(t, 5.2, 2.2, own);
      const x = (t * 1.55) % 1;
      const up = go * (x < 0.62 ? Math.sin((x / 0.62) * Math.PI * 0.5) : Math.cos(((x - 0.62) / 0.38) * Math.PI * 0.5) ** 0.6);
      set(L, 0.1 * s, desk + 0.05, z + 0.12, 52, [-0.7, -0.15, 0.7], DOWN);
      set(R, -0.1 * s, desk + 0.1 + 0.25 * up, z + 0.05 - 0.1 * up, 84, [0.1, 0.75 * up - 0.1, 1 - 0.5 * up], [-0.85, 0.4, 0]);
      R.quick = 40;
      w.bow = 0.26;
      w.look = [0, desk, z + 0.15];
      break;
    }
    case "wrench": {
      const a = 0.6 * S(t * 2.3) * (1 - now(t, 7, 2, own));
      const d = w.desk > 0 ? desk : 0.72 * s;
      set(L, 0.12 * s, d + 0.05, z + 0.12, 60, [-0.6, -0.2, 0.8], DOWN);
      set(R, (-0.08 + 0.05 * S(a)) * s, d + 0.08 + 0.06 * C(a * 2), z + 0.1, 82, [0.5, 0.4 * S(a), 0.9], [-0.7, 0.6, 0]);
      w.bow = 0.42;
      w.look = [0, d, z + 0.2];
      break;
    }
    case "net": {
      const a = t * TURN * 0.55;
      const y = shoulder - 0.29 * s;
      set(L, 0.14 * s, y + 0.02, 0.35 * s, 54, [-0.6, 0.1, 0.7], [0.5, 0.5, 0.4]);
      set(R, (-0.06 + 0.1 * S(a)) * s, y + 0.05 * C(a), (0.33 + 0.05 * S(a + 1)) * s, 58, [0.5, 0.1, 0.8], [-0.6, 0.6, 0]);
      w.bow = 0.22;
      w.look = [0, y, 0.42];
      break;
    }
    case "ball": {
      // Ready for it, and up when it comes.
      const hit = w.hit * w.hit * (3 - 2 * w.hit);
      set(L, 0.15 * s, shoulder - 0.13 * s + 0.62 * hit * s, 0.34 * s - 0.1 * hit, 10, [-0.1, 0.3 + hit, 1 - 0.5 * hit], [0.3, 0.2 - hit, 0.9]);
      set(R, -0.15 * s, shoulder - 0.13 * s + 0.62 * hit * s, 0.34 * s - 0.1 * hit, 10, [0.1, 0.3 + hit, 1 - 0.5 * hit], [-0.3, 0.2 - hit, 0.9]);
      w.bow = 0.26 * (1 - hit);
      w.dip = 0.07 * (1 - hit);
      L.quick = R.quick = 26;
      break;
    }
    case "boule": {
      const toss = now(t, 19, 1.5, own, 0.4);
      const up = now(t, 19, 0.8, own + 0.03, 0.25);
      set(R, -0.2 * s, w.hips - 0.12 * s + 0.4 * up, (0.06 - 0.35 * toss + 0.75 * up) * s, 70);
      set(L, 0.05 * s, w.hips + 0.1 * s, -0.14 * s, 40, [-0.9, -0.2, 0], [0, 0.2, 1]);
      L.pole = [1, 0, -0.7];
      w.bow = 0.3 * toss;
      w.dip = 0.05 * toss;
      w.look = [0, 0, 5];
      break;
    }
    case "line": {
      // Up with a sheet, two pegs, and down to the basket for the next.
      const down = now(t, 6.4, 1.9, own, 0.7);
      const a = 0.03 * S(t * 5);
      const y = shoulder + 0.33 * s;
      set(L, 0.17 * s, y + (0.46 * s - y) * down, (0.27 + 0.2 * down) * s, 56, [-0.3, 1 - 1.6 * down, 0.4], [0.4, -0.2, -0.8]);
      set(R, (-0.12 + a) * s, y + a * 0.5 + (0.46 * s - y) * down, (0.27 + 0.2 * down) * s, 56, [0.3, 1 - 1.6 * down, 0.4], [-0.4, -0.2, -0.8]);
      w.bow = 1.15 * down;
      w.look = down > 0.4 ? [0, 0.2, 0.6] : [0, y + 0.1, 0.35];
      break;
    }
    case "wash": {
      const d = w.desk > 0 ? w.desk : 0.68 * s;
      const a = S(t * TURN * 0.9);
      set(L, 0.1 * s, d + 0.04 + 0.02 * a, z + 0.12 + 0.07 * a, 58, [-0.4, -0.5, 0.9], DOWN);
      set(R, -0.1 * s, d + 0.04 - 0.02 * a, z + 0.12 - 0.07 * a, 58, [0.4, -0.5, 0.9], DOWN);
      w.bow = 0.5 + 0.03 * a;
      w.look = [0, d, z + 0.2];
      break;
    }
    case "plants": {
      const a = t * 1.7;
      const y = w.hips > 0.6 * s ? 0.62 * s : 0.3 * s;
      set(L, (0.12 + 0.03 * S(a)) * s, y + 0.03 * C(a * 1.3), 0.46 * s, 44, [-0.3, -0.6, 0.8], [0.4, 0.8, 0.2]);
      set(R, (-0.1 + 0.05 * S(a * 0.8)) * s, y + 0.04 * S(a), 0.48 * s, 50, [0.3, -0.6, 0.8], [-0.4, 0.8, 0.2]);
      w.bow = w.hips > 0.6 * s ? 0.75 : 0.3;
      w.look = [0, y - 0.1, 0.55];
      break;
    }
    case "seed": {
      const a = now(t, 2.9, 1, own, 0.35);
      set(L, 0.12 * s, w.hips + 0.2 * s, 0.24 * s, 58, [-0.8, 0.1, 0.5], [0, -0.7, 0.7]);
      set(R, (-0.04 - 0.3 * a) * s, w.hips + (0.24 + 0.08 * a) * s, (0.25 + 0.2 * a) * s, 48 - 44 * a, [0.2 - 0.8 * a, 0, 0.9], [0, 0.6 - 1.2 * a, 0.5]);
      w.bow = 0.16;
      w.look = [-0.4, 0, 1.4];
      break;
    }
    case "sand": {
      const a = S(t * TURN * 0.8);
      const c = S(t * 0.6);
      set(L, (0.13 + 0.03 * c) * s, 0.2 + 0.04 * Math.max(0, a), 0.48 * s, 26, [-0.4, -0.45, 0.8], [0.4, 0.8, 0]);
      set(R, (-0.13 + 0.03 * c) * s, 0.2 + 0.04 * Math.max(0, -a), 0.48 * s, 26, [0.4, -0.45, 0.8], [-0.4, 0.8, 0]);
      w.bow = 0.45;
      w.look = [0, 0.1, 0.6];
      break;
    }
    case "swing":
      // Where the ropes are, whatever his size.
      set(L, 0.225, w.hips + 0.46 * s, 0.03, 86, [0, 1, 0.2], [1, 0, 0]);
      set(R, -0.225, w.hips + 0.5 * s, 0.03, 86, [0, 1, 0.2], [-1, 0, 0]);
      break;
    case "shower": {
      const a = t * 5.2;
      set(L, (0.1 + 0.02 * S(a)) * s, w.head + 0.15 * s, w.headZ - 0.03 + 0.05 * C(a), 32, [-0.8, 0.5, -0.1], [0.3, 0.9, 0]);
      set(R, (-0.1 + 0.02 * S(a)) * s, w.head + 0.15 * s, w.headZ - 0.03 - 0.05 * C(a), 32, [0.8, 0.5, -0.1], [-0.3, 0.9, 0]);
      L.pole = [1, 0.1, 0.4];
      R.pole = [-1, 0.1, 0.4];
      w.bow = -0.06;
      break;
    }
    case "hips": {
      set(L, 0.185 * s, w.hips + 0.075 * s, -0.045 * s, 34, [-0.35, -0.55, 0.75], OUT_L);
      set(R, -0.185 * s, w.hips + 0.075 * s, -0.045 * s, 34, [0.35, -0.55, 0.75], OUT_R);
      L.pole = [1, 0.05, -0.75];
      R.pole = [-1, 0.05, -0.75];
      break;
    }
    case "crossed":
      set(L, -0.12 * s, w.chest + 0.05 * s, 0.2 * s, 30, [-1, 0.1, 0.05], [0.1, 0.25, 1]);
      set(R, 0.11 * s, w.chest + 0.01 * s, 0.235 * s, 30, [1, 0.12, -0.05], [-0.1, 0.3, 1]);
      L.pole = [0.85, -0.6, 0.35];
      R.pole = [-0.85, -0.6, 0.35];
      break;
    case "behind":
      set(L, 0.03 * s, w.hips + 0.055 * s, -0.17 * s, 36, [-0.9, -0.3, 0], [0.1, 0.2, 1]);
      set(R, -0.04 * s, w.hips + 0.035 * s, -0.185 * s, 48, [0.9, -0.3, 0], [-0.1, 0.2, 1]);
      L.pole = [0.9, -0.1, -0.6];
      R.pole = [-0.9, -0.1, -0.6];
      break;
    case "clasp":
      // Forward on his knees, hands together between them.
      set(L, 0.035 * s, w.hips + 0.1 * s, 0.4 * s, 44, [-0.65, -0.35, 0.8], [0.6, 0.7, 0.3]);
      set(R, -0.035 * s, w.hips + 0.1 * s, 0.4 * s, 44, [0.65, -0.35, 0.8], [-0.6, 0.7, 0.3]);
      L.pole = [0.9, -0.4, 0.2];
      R.pole = [-0.9, -0.4, 0.2];
      w.bow = 0.5;
      break;
    case "knees":
      set(L, 0.02 * s, w.hips + 0.3 * s, 0.36 * s, 40, [-1, 0, 0.1], [0, 0.3, 1]);
      set(R, -0.03 * s, w.hips + 0.33 * s, 0.38 * s, 40, [1, 0, 0.1], [0, 0.3, 1]);
      L.pole = [1, 0, 0.3];
      R.pole = [-1, 0, 0.3];
      w.bow = 0.3;
      break;
    case "deck":
      // On the board before him, one a little ahead of the other.
      set(L, 0.11 * s, w.hips + 0.0 * s, 0.4 * s, 14, [-0.35, -0.1, 1], DOWN);
      set(R, -0.12 * s, w.hips + 0.0 * s, 0.34 * s, 14, [0.35, -0.1, 1], DOWN);
      w.bow = 0.16;
      break;
    case "thighs":
      set(L, 0.13 * s, w.hips + 0.095 * s, 0.27 * s, 22, [-0.25, -0.12, 1], DOWN);
      set(R, -0.14 * s, w.hips + 0.095 * s, 0.24 * s, 22, [0.2, -0.12, 1], DOWN);
      L.pole = [0.8, -0.3, -0.5];
      R.pole = [-0.8, -0.3, -0.5];
      break;
    case "belly":
    case "nape":
    case "one": {
      const { belly, nape, front } = w;
      const far: V = [-front[0], -front[1], -front[2]];
      for (const i of [0, 1] as const) {
        const a = i ? R : L;
        const sign = i ? -1 : 1;
        if (busy === "belly" || (busy === "one" && i === (own % 2 < 1 ? 0 : 1))) {
          set(a, belly[0] + sign * 0.085 * s, belly[1] + (i ? 0.02 : 0) * front[1], belly[2] + (i ? 0.02 : 0) * front[2], 24, [-sign, 0.02, 0.05], front);
          a.pole = [sign, -0.5 * front[1], -0.5 * front[2]];
        } else {
          set(a, nape[0] + sign * 0.075 * s, nape[1], nape[2], 26, [-sign, 0.35, -0.1], far);
          a.pole = [sign, 0.25 * front[1], 0.25 * front[2]];
        }
      }
      break;
    }
    case "sides":
      set(L, 0.29 * s, w.hips - 0.07 * s, 0.1 * s + w.belly[2], 30, [-0.05, 0, 1], [0.35, 1, 0]);
      set(R, -0.3 * s, w.hips - 0.07 * s, 0.07 * s + w.belly[2], 30, [0.05, 0, 1], [-0.35, 1, 0]);
      L.pole = [1, 0.1, -0.3];
      R.pole = [-1, 0.1, -0.3];
      break;
    case "pillow":
      // On his belly: his cheek on the backs of his hands.
      set(L, 0.12 * s, 0.05, w.headZ - 0.06 * s, 10, [-1, 0, -0.25], DOWN);
      set(R, -0.12 * s, 0.03, w.headZ - 0.03 * s, 10, [1, 0, -0.25], DOWN);
      L.pole = [1, 0.1, -0.2];
      R.pole = [-1, 0.1, -0.2];
      break;
    default:
  }
}
