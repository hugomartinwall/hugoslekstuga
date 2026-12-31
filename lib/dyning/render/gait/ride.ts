/**
 * How a body stands on a moving board.
 *
 * There are no clips. Every frame the rider's state (types.ts, RiderPose)
 * is turned into a stance: where the hips are over the deck, which way the
 * pelvis, chest and eyes face, where each hand wants to be. The stance is
 * mixed from a handful of key poses, the way a coach would name them (trim,
 * bottom turn, top turn, stall, tuck ...), and every number in it chases
 * its target on its own spring: eyes first, then shoulders, then hips, arms
 * last. That order is most of what makes a turn look surfed.
 *
 * Then the skeleton is solved from the deck up. The feet are where the feet
 * are: planted, whatever the rest does. Legs are two bones and a knee that
 * goes over the toes. The body leans into what it feels as "down", so on a
 * steep face it stands up from the wave and not out from the wall.
 *
 * The sea is rougher with the board than with him. Chop rattles it, and a
 * landing lays it flat between one frame and the next. He stays where he was
 * in the world while the deck tips under him, and his legs take the
 * difference: see `steady` and `slap`.
 *
 * Space: the board's own. +Z the nose, +Y out of the deck, so the rider's
 * right is -X. He stands regular: left foot forward, toes to the right rail.
 * "Toe side" is that rail, "heel side" the other.
 */
import * as THREE from "three";
import type { RiderPose } from "../../types";
import { DEG, SIDES, Y, Z, clamp, drift, num, smooth, turnTo, type Limb, type Rig, type Side } from "./rig";
import { Follow, Springs, Turn, type Hangers, type Leash } from "./soft";

// ------------------------------------------------------------- the stance --

/** Where the feet stand: across (heel side +), along, and how far each foot is turned from the nose, degrees. */
const STANCE = {
  front: { x: 0.066, z: 0.29, yaw: 66 },
  back: { x: 0.07, z: -0.48, yaw: 88 },
} as const;

/**
 * One stance, in numbers a person could pose by hand. Metres over the deck,
 * degrees. Facings count from the nose (0) towards the toe side (90);
 * leans are away from straight up: T towards the toe side, N towards the nose.
 * An arm is a direction (A round, E up), a reach (1 is straight) and P, how
 * far the elbow is lifted out from hanging. W bends the wrist up, C curls
 * the fingers.
 */
const NAMES = [
  "hipT", "hipY", "hipN", "pelA", "pelT", "pelN", "cheA", "cheT", "cheN", "lookA", "lookE", "cock",
  "lA", "lE", "lR", "lP", "lW", "lC", "rA", "rE", "rR", "rP", "rW", "rC", "kneeF", "kneeB",
] as const;
type Name = (typeof NAMES)[number];
type Stance = Record<Name, number>;
const I = Object.fromEntries(NAMES.map((n, i) => [n, i])) as Record<Name, number>;
const N = NAMES.length;

const TRIM: Stance = {
  hipT: -0.02, hipY: 0.655, hipN: 0.0, pelA: 58, pelT: 15, pelN: 2, cheA: 42, cheT: 22, cheN: 5, lookA: 0, lookE: -3, cock: 0,
  lA: 2, lE: -22, lR: 0.88, lP: 24, lW: 12, lC: 0,
  rA: 138, rE: -14, rR: 0.8, rP: 36, rW: 14, rC: 4,
  kneeF: 4, kneeB: 16,
};

const from = (over: Partial<Stance>, base: Stance = TRIM): Float64Array => {
  const s = { ...base, ...over };
  return Float64Array.from(NAMES, (n) => s[n]);
};

/** The key poses. Each is the whole of one moment; what you see is always between several. */
const KEY = {
  trim: from({}),
  /** Slow, on flat water: taller, hands low, nothing to prove. */
  cruise: from({ hipY: 0.725, pelT: 9, cheT: 11, cheN: 2, cheA: 46, lA: 10, lE: -44, lR: 0.86, rA: 138, rE: -42, rR: 0.82, rP: 26 }),
  /** Flat out: low and narrow, hands ahead. */
  fast: from({ hipY: 0.575, hipT: -0.03, pelT: 22, cheT: 31, cheN: 10, cheA: 40, lookE: 2, lA: -4, lE: -18, lR: 0.88, rA: 140, rE: -2, rR: 0.78, rP: 48, kneeB: 24 }),
  /** Down the line with the wall in front of him: low, open to it, the front hand pointing the way. */
  lineFront: from({ hipT: -0.02, hipY: 0.505, hipN: -0.03, pelA: 58, pelT: 24, pelN: 3, cheA: 40, cheT: 31, cheN: 11, lookA: 5, lookE: 1, lA: -8, lE: -16, lR: 0.92, lP: 30, lW: 14, rA: 126, rE: 8, rR: 0.82, rP: 50, rW: 18, kneeF: 8, kneeB: 30 }),
  /** Down the line with his back to it: sat into the wall, chest turned to the nose, the back arm out over the drop. */
  lineBack: from({ hipT: -0.075, hipY: 0.5, hipN: -0.03, pelA: 48, pelT: 28, pelN: 3, cheA: 26, cheT: 36, cheN: 12, lookA: -5, lookE: 1, cock: -2, lA: -44, lE: -12, lR: 0.92, lP: 34, lW: 14, rA: 136, rE: 8, rR: 0.82, rP: 50, rW: 18, kneeF: 12, kneeB: 28 }),
  /** Weight on the front foot. */
  nose: from({ hipN: 0.085, hipY: 0.6, pelN: 9, cheN: 17, cheT: 28, cheA: 36, lA: 6, lE: -30, lR: 0.8, rA: 166, rE: 2, rR: 0.82, rP: 44, kneeF: 10 }),
  /** Weight on the back foot, the front leg long, a hand out to slow down with. */
  stall: from({ hipN: -0.17, hipY: 0.575, pelN: -11, cheN: -12, pelT: 18, cheT: 22, cheA: 34, lookE: 4, lA: 6, lE: 10, lR: 0.88, lP: 34, rA: 138, rE: -34, rR: 0.9, rP: 30, kneeB: 26 }),
  /** Toe-side carve on open water. */
  toe: from({ hipT: 0.02, hipY: 0.5, hipN: -0.03, pelA: 62, pelT: 14, cheA: 56, cheT: 12, cheN: 7, lookA: 36, lookE: 4, cock: 6, lA: 34, lE: -4, lR: 0.9, lP: 30, rA: 126, rE: -26, rR: 0.88, rP: 34, kneeB: 28 }),
  /** Heel-side carve: sit into it, chest over the knees to pay for it. */
  heel: from({ hipT: -0.085, hipY: 0.5, hipN: -0.03, pelA: 46, pelT: 17, cheA: 18, cheT: 15, cheN: 6, lookA: -40, lookE: 2, cock: -5, lA: -36, lE: 0, lR: 0.92, lP: 34, rA: 78, rE: -10, rR: 0.8, rP: 40, kneeF: 12, kneeB: 12 }),
  /** Bottom turn, facing the wave: low over the front knee, back hand feeling for the water, eyes up at the lip. */
  bottomFront: from({ hipT: 0.035, hipY: 0.42, hipN: -0.045, pelA: 58, pelT: 16, pelN: 5, cheA: 50, cheT: 13, cheN: 13, lookA: 42, lookE: 22, cock: 8, lA: 24, lE: 12, lR: 0.94, lP: 30, lW: 18, rA: 120, rE: -38, rR: 0.95, rP: 24, rW: 26, kneeF: 6, kneeB: 36 }),
  /** Bottom turn, back to the wave: sat right down, front arm opening the way up. */
  bottomBack: from({ hipT: -0.12, hipY: 0.415, hipN: -0.04, pelA: 42, pelT: 14, pelN: 4, cheA: 6, cheT: 6, cheN: 9, lookA: -56, lookE: 24, cock: -8, lA: -46, lE: 18, lR: 0.95, lP: 40, lW: 16, rA: 66, rE: -14, rR: 0.86, rP: 42, rW: 10, kneeF: 16, kneeB: 14 }),
  /** Top turn, facing the wave: the front arm thrown down and round, the back leg pushing the tail through. */
  topFront: from({ hipT: -0.06, hipY: 0.535, hipN: -0.105, pelA: 40, pelT: 14, pelN: -5, cheA: -10, cheT: 18, cheN: 3, lookA: -72, lookE: -16, cock: -10, lA: -84, lE: -22, lR: 0.93, lP: 40, lW: 14, rA: 42, rE: 32, rR: 0.92, rP: 50, rW: 16, kneeF: 20, kneeB: 10 }),
  /** Top turn, back to the wave: thrown over the front shoulder, the back arm high behind. */
  topBack: from({ hipT: 0.015, hipY: 0.53, hipN: -0.09, pelA: 74, pelT: 10, pelN: -4, cheA: 94, cheT: 6, cheN: 6, lookA: 74, lookE: -14, cock: 10, lA: 84, lE: -10, lR: 0.92, lP: 34, lW: 14, rA: 208, rE: 30, rR: 0.92, rP: 44, rW: 16, kneeF: -4, kneeB: 30 }),
  /** Loaded. Everything folded, hands down by the knees. */
  crouch: from({ hipT: -0.055, hipY: 0.4, pelT: 34, pelN: 3, cheA: 46, cheT: 50, cheN: 10, lookE: 7, lA: 10, lE: -36, lR: 0.8, lP: 40, rA: 150, rE: -22, rR: 0.76, rP: 54, kneeF: 6, kneeB: 26 }),
  /** And let go. */
  pop: from({ hipT: 0.0, hipY: 0.8, pelT: 5, pelN: 0, cheT: 3, cheN: 0, lookE: 7, lA: 18, lE: 34, lR: 0.92, lP: 42, rA: 158, rE: 36, rR: 0.9, rP: 50, lW: -6, rW: -6, kneeB: 8 }),
  /** Covered up, facing the wall: small, the back hand trailing in it, eyes on the way out. */
  tubeFront: from({ hipT: -0.045, hipY: 0.335, hipN: -0.05, pelA: 54, pelT: 42, pelN: 6, cheA: 34, cheT: 54, cheN: 24, lookA: 4, lookE: 6, cock: 3, lA: 12, lE: -20, lR: 0.74, lP: 38, rA: 118, rE: 4, rR: 0.93, rP: 28, rW: 26, kneeF: 10, kneeB: 40 }),
  /** Covered up, back to the wall: the outside rail held, the back knee dropped, chest open to the light. */
  tubeBack: from({ hipT: -0.07, hipY: 0.345, hipN: -0.055, pelA: 46, pelT: 40, pelN: 8, cheA: 24, cheT: 52, cheN: 26, lookA: -4, lookE: 6, cock: -3, lA: -62, lE: 4, lR: 0.92, lP: 30, lW: 26, rA: 100, rE: -60, rR: 0.95, rP: 24, rC: 46, kneeF: 14, kneeB: 52 }),
  /** Off the water: knees up under him, arms wide for balance. */
  air: from({ hipT: -0.045, hipY: 0.455, pelT: 26, cheA: 40, cheT: 31, cheN: 5, lookE: -10, lA: 4, lE: 14, lR: 0.94, lP: 40, rA: 172, rE: 26, rR: 0.92, rP: 44, kneeF: 10, kneeB: 28 }),
  /** Rail held between the feet, the front arm thrown up for the picture. */
  grab: from({ hipT: -0.075, hipY: 0.365, hipN: -0.03, pelA: 56, pelT: 40, pelN: -2, cheA: 40, cheT: 60, cheN: -4, lookA: 4, lookE: -4, lA: -8, lE: 56, lR: 0.97, lP: 40, lW: -4, rA: 108, rE: -66, rR: 0.96, rP: 20, rC: 52, kneeF: 16, kneeB: 34 }),
  /** Losing it. */
  wobble: from({ hipT: -0.05, hipY: 0.53, pelT: 8, cheT: 10, cheA: 34, lookE: -14, lA: 6, lE: 26, lR: 0.94, lP: 50, rA: 168, rE: 30, rR: 0.94, rP: 50, kneeF: 10, kneeB: 6 }),
  /** After a good one. */
  joy: from({ hipT: -0.01, hipY: 0.68, pelT: 7, cheA: 34, cheT: 0, cheN: -3, lookE: 14, lA: -2, lE: 62, lR: 0.95, lP: 46, lW: 4, rA: 168, rE: 56, rR: 0.93, rP: 50, rW: 4, kneeB: 14 }),
} as const;

/** Which numbers belong to the arms: some moments ask for the arms and leave the legs alone. */
const ARMS = Float64Array.from(NAMES, (n) => (/^[lr][AERPWC]$/.test(n) ? 1 : 0));

/** How fast each number answers, per second, and how much it swings past. */
const RATE = Float64Array.from(NAMES, (n) => {
  if (n.startsWith("look") || n === "cock") return 15;
  if (n.startsWith("che")) return 12.5;
  if (n.startsWith("hip")) return 15;
  if (n.startsWith("pel")) return 11.5;
  if (n.startsWith("knee")) return 12;
  if (/^[lr][WC]$/.test(n)) return 9;
  return n.startsWith("l") ? 9.6 : 8.4;
});
const DAMP = Float64Array.from(NAMES, (n) => (ARMS[I[n]] ? 0.72 : 1));
/** How fast the board goes round when a pose's `turn` says 1, rad/s. */
const FULL_TURN = 2.35;
const STRAIGHT = new THREE.Quaternion();

/** A direction from two angles: round from the nose towards the toe side, and up. */
const aim = (out: THREE.Vector3, round: number, up: number): THREE.Vector3 => {
  const c = Math.cos(up * DEG);
  return out.set(-Math.sin(round * DEG) * c, Math.sin(up * DEG), Math.cos(round * DEG) * c);
};

/** What is read off the board he stands on. */
export type Deck = {
  /** The height of whatever is on top, at (x, z), and half the width at z. */
  top(x: number, z: number): number;
  half(z: number): number;
  /** Where the leash is tied, behind the middle. */
  plug: number;
};

export type Ride = {
  /** Turns the rider's state into a pose (rig.Q, rig.P) in the space of `ride`, and moves `ride` and `board`. Does not write the bones. `last` may still change them, before the hair and the leash follow. */
  update(dt: number, pose: RiderPose, time: number, last?: () => void): void;
  /** He comes from somewhere else: stand at once as the next pose says. */
  begin(): void;
  setDeck(d: Deck): void;
};

/**
 * `group` lies on the water as the board does. `ride` hangs in it: board and
 * body together, what the rail rolls, what still turns after a landing, and
 * what slides home after a fall.
 */
export function createRide(
  rig: Rig,
  stage: { group: THREE.Object3D; ride: THREE.Object3D; board: THREE.Object3D; hangers: Hangers; leash: Leash },
  first: Deck,
  opts: { calm: () => boolean; bank: number },
): Ride {
  const { bone, at, restP, Q, P, place, legs, arms, armLength, hands, half, reach, untilt } = rig;
  const { group, ride, board, hangers, leash } = stage;
  const { calm, bank } = opts;
  let deck = first.top;
  let widthAt = first.half;

  const feet = SIDES.map((s) => {
    const ankle = restP[at[`foot_${s}`]];
    const ahead = restP[at[`toe_${s}`]].clone().sub(ankle).setY(0).normalize();
    return { ankle, ahead, up: ankle.y };
  });
  /** Where the leash is tied: behind the ankle, and to a plug by the tail. */
  const cuffAt = restP[at.foot_R].clone().add(new THREE.Vector3(-0.036, 0.052, -0.048)).sub(restP[at.shin_R]);
  const plugAt = new THREE.Vector3(0, deck(0, first.plug) + 0.006, first.plug);

  // ---- state ------------------------------------------------------------
  const want = new Float64Array(N);
  const now = new Springs(
    N,
    (i) => RATE[i],
    (i) => DAMP[i],
  );
  /** Eased inputs: wall side, contact of each hand, the lean the slope asks for. */
  const soft = { wall: 0, holdR: new Follow(), leanX: new Follow(), leanZ: new Follow(), nose: new Follow() };
  let started = false;
  let mode: RiderPose["mode"] = "ride";
  let whirl = 0;
  let clock = 0;

  /** What the body looked like when it fell, or got up again, and how much of that is left to see. */
  const wasQ = bone.map(() => new THREE.Quaternion());
  const wasP = new THREE.Vector3();
  let linger = 0;
  let lingerFor = 0.3;
  /** How the group is turned, and how it was a frame ago. */
  const wasWorld = new THREE.Quaternion();
  /**
   * When he lands, the board is laid flat on the water between one frame and
   * the next. To the eye it slaps down: this is what is left of the way it
   * was turned, an angle about `slapAxis` on its way to nothing.
   */
  const slap = new Follow();
  const slapAxis = new THREE.Vector3(0, 1, 0);
  const slapQ = new THREE.Quaternion();
  let slapRate = 0;
  let slapFor = 0;
  /** The deck as it is seen, without its roll on the rail: now, and a frame ago. */
  const shown = new THREE.Quaternion();
  const wasShown = new THREE.Quaternion();
  /** Getting up: the board comes to him, not he to the board. */
  const slide = new THREE.Vector3();
  const boardP = new THREE.Vector3();
  const boardQ = new THREE.Quaternion();

  /** Under water: how the whole of him turns, and four loose limbs. */
  const tumble = {
    q: new THREE.Quaternion(),
    p: new THREE.Vector3(),
    spin: new THREE.Vector3(),
    side: 1,
    seed: 0,
    ends: SIDES.flatMap(() => [new THREE.Vector3(), new THREE.Vector3()]),
    drag: [new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3(), new THREE.Vector3()],
    /** The way he was going, in the world: what the board drifts by. */
    ahead: new THREE.Vector3(0, 0, 1),
    boardQ: new THREE.Quaternion(),
  };

  // Scratch, so a frame allocates nothing.
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();
  const v3 = new THREE.Vector3();
  const v4 = new THREE.Vector3();
  const up = new THREE.Vector3(0, 1, 0);
  const down = new THREE.Vector3();
  const face = new THREE.Vector3();
  const look = new THREE.Vector3();
  const chestUp = new THREE.Vector3();
  const pelvisUp = new THREE.Vector3();
  const headUp = new THREE.Vector3();
  const q0 = new THREE.Quaternion();
  const q1 = new THREE.Quaternion();
  const world = new THREE.Quaternion();
  const ankleL = new THREE.Vector3();
  const ankleR = new THREE.Vector3();
  const poleL = new THREE.Vector3();
  const poleR = new THREE.Vector3();
  const footQ = [new THREE.Quaternion(), new THREE.Quaternion()];
  const wind = new THREE.Vector3();
  const fall = new THREE.Vector3();
  const root = new THREE.Vector3();
  const turnQ = new THREE.Quaternion();
  const inv = new THREE.Quaternion();

  /** Pull the stance towards a key pose. */
  const mix = (key: Float64Array, w: number, arms = w): void => {
    for (let i = 0; i < N; i++) want[i] += (key[i] - want[i]) * (ARMS[i] ? arms : w);
  };

  /** An upright thing from a lean and a facing: the pelvis, the ribcage, the skull. */
  const stand = (out: THREE.Quaternion, upward: THREE.Vector3, facing: THREE.Vector3): THREE.Quaternion => turnTo(out, Y, Z, upward, facing);

  // ---- from the rider's state to a stance --------------------------------
  function choose(p: RiderPose, t: number, dt: number): void {
    const speed = num(p.speed, 0, 40);
    const crouch = num(p.crouch, 0, 1);
    const barrel = smooth(0, 1, num(p.barrel, 0, 1));
    const weight = num(p.weight, -1, 1);
    const wobble = num(p.wobble, 0, 1);
    const joy = smooth(0, 1, num(p.joy, 0, 1));
    const pop = num(p.pop, 0, 1);
    const shock = num(p.shock, -1.5, 4);
    const grab = num(p.grab, 0, 1);
    const edge = clamp(num(p.rail, -1, 1) * 0.5 + num(p.turn, -1, 1) * 0.72, -1, 1);
    const wall = num(p.wall, -1, 1);
    soft.wall += (wall - soft.wall) * (1 - Math.exp(-7 * dt));

    want.set(KEY.cruise);
    mix(KEY.trim, smooth(2.5, 8, speed));
    mix(KEY.fast, smooth(9, 19, speed) * 0.85);
    const near = Math.abs(soft.wall);
    const facingIt = soft.wall > 0;
    mix(facingIt ? KEY.lineFront : KEY.lineBack, near * smooth(4, 10, speed) * 0.9);
    if (weight > 0) mix(KEY.nose, weight * 0.85);
    else mix(KEY.stall, -weight * 0.95);

    // A turn towards the wall is a bottom turn, away from it a top turn; on flat water it is just a carve.
    const hard = smooth(0.06, 0.92, Math.abs(edge));
    if (edge > 0) {
      mix(KEY.toe, hard * (1 - near));
      mix(facingIt ? KEY.bottomFront : KEY.topBack, hard * near);
    } else {
      mix(KEY.heel, hard * (1 - near));
      mix(facingIt ? KEY.topFront : KEY.bottomBack, hard * near);
    }

    // The crouch folds the legs all the way and only tidies the arms if they are busy turning.
    const fold = smooth(0, 1, crouch);
    mix(KEY.crouch, fold * (1 - 0.45 * hard), fold * (1 - 0.75 * hard));
    want[I.hipY] = Math.min(want[I.hipY], TRIM.hipY + (KEY.crouch[I.hipY] - TRIM.hipY) * fold);

    if (barrel > 0) mix(soft.wall < 0 ? KEY.tubeBack : KEY.tubeFront, barrel * (0.55 + 0.45 * near));
    if (p.mode === "air") {
      const up_ = smooth(0, 0.22, num(p.modeTime, 0, 60));
      mix(KEY.air, up_ * 0.92);
      mix(KEY.grab, up_ * smooth(0, 0.8, grab));
      // The eyes find the landing first, the shoulders wind after them, the board comes last.
      const wind = clamp(num(p.turn, -1, 1), -1, 1) * up_ * (1 - 0.4 * grab);
      want[I.lookA] += 46 * wind;
      want[I.cheA] += 26 * wind;
      want[I.lA] += 24 * wind;
      want[I.rA] += 30 * wind;
    }
    if (pop > 0) mix(KEY.pop, smooth(0, 0.8, pop) * (p.mode === "air" ? 0.35 : 0.9));
    if (joy > 0) {
      const free = joy * (1 - barrel) * (1 - 0.6 * hard);
      mix(KEY.joy, free * 0.75, free);
    }

    // The faster and the steeper, the lower: down a face the legs fold, the
    // chest goes to the knees and the arms come out to the sides and up.
    const riding = p.mode === "ride" ? 1 - barrel : 0;
    const drop = riding * smooth(0.08, 0.42, -soft.leanZ.x);
    const steep = Math.max(drop, riding * smooth(0.2, 0.68, Math.abs(soft.leanX.x)));
    want[I.hipY] -= 0.045 * smooth(12, 21, speed) + 0.095 * steep * smooth(0.4, 0.56, want[I.hipY]);
    want[I.pelT] += 5 * steep;
    want[I.cheT] += 8 * steep;
    want[I.cheN] += 3 * steep;
    want[I.lE] += 6 * steep * (1 - hard);
    want[I.rE] += 6 * steep * (1 - hard);
    // With his back to the wall he drops in along the board: one hand over the nose, the other thrown out behind.
    const over = drop * Math.max(0, -soft.wall) * (1 - hard);
    want[I.cheA] += 12 * over;
    want[I.lA] += 28 * over;
    want[I.rA] += 34 * over;
    want[I.rR] += 0.06 * over;
    // Covered up and still going down: what folds him towards the nose on the level would throw him over it here.
    const dive = barrel * smooth(0.1, 0.5, -soft.leanZ.x);
    want[I.cheN] -= 24 * dive;
    want[I.pelN] -= 9 * dive;
    want[I.hipN] -= 0.05 * dive;
    want[I.cheT] -= 10 * dive;
    // Knees take the bumps: a hard one folds them, a drop lets them hang.
    want[I.hipY] -= clamp(shock, -0.9, 2.6) * (shock > 0 ? 0.062 : 0.05);
    want[I.cheT] += Math.max(0, shock) * 5;
    want[I.lE] -= shock * 5;
    want[I.rE] -= shock * 6;

    // Never quite still: breath, and the small answers a board asks for all the time.
    const still = calm() ? 0.35 : 1;
    const busy = (0.55 + 0.045 * speed) * still * (1 - 0.7 * barrel);
    want[I.hipT] += 0.007 * busy * drift(t, 1);
    want[I.hipY] += 0.008 * busy * drift(t * 1.2, 2) + 0.003 * Math.sin(t * 1.5) * still;
    want[I.cheA] += 2.4 * busy * drift(t, 3);
    want[I.cheT] += 1.4 * busy * drift(t * 1.1, 4) + 0.7 * Math.sin(t * 1.5) * still;
    want[I.lookA] += 3.2 * drift(t * 0.7, 5) * still * (1 - hard);
    want[I.lE] += 4.4 * busy * drift(t * 1.15, 6);
    want[I.lA] += 3.2 * busy * drift(t, 7);
    want[I.rE] += 5.0 * busy * drift(t * 1.1, 8);
    want[I.rA] += 3.8 * busy * drift(t * 0.95, 9);
    want[I.rR] += 0.03 * busy * drift(t * 0.8, 10);

    if (wobble > 0.01) {
      const w = smooth(0.05, 0.85, wobble);
      mix(KEY.wobble, w * (p.mode === "air" ? 0.4 : 0.8) * (1 - 0.6 * barrel));
      whirl += dt * (calm() ? 3.2 : 7.4 + 3.4 * wobble);
      const big = w * (calm() ? 0.45 : 1);
      // Arms go round against each other; the hips are always a beat late.
      want[I.lE] += 44 * big * Math.sin(whirl);
      want[I.lA] += 30 * big * Math.cos(whirl);
      want[I.rE] += 44 * big * Math.sin(whirl + 2.4);
      want[I.rA] += 32 * big * Math.cos(whirl + 2.4);
      want[I.hipT] += 0.055 * big * Math.sin(whirl * 0.52);
      want[I.hipN] += 0.05 * big * Math.sin(whirl * 0.37 + 1);
      want[I.cheT] += 13 * big * Math.sin(whirl * 0.52 + 2.6);
      want[I.cheN] += 11 * big * Math.sin(whirl * 0.37 + 3.4);
    }

    // Hands that hold on to something: the outside rail.
    const holds = Math.max(p.mode === "air" ? smooth(0.15, 0.85, grab) : 0, soft.wall < 0 ? smooth(0.35, 0.9, barrel) * near : 0);
    // An air is short, so the hand is quick there; in the barrel it has time.
    soft.holdR.to(holds, p.mode === "air" ? 16 : 11, dt);
  }

  // ---- from a stance to a skeleton ---------------------------------------

  /** A knee may lie on the deck, not in it: the leg is turned about the line from hip to ankle until it does. */
  const KNEE = 0.054;
  function kneel(l: Limb, end: THREE.Vector3, pole: THREE.Vector3): void {
    const a = P[l.a];
    v0.subVectors(end, a);
    const d = clamp(v0.length(), Math.abs(l.l1 - l.l2) + 1e-4, l.l1 + l.l2 - 1e-6);
    v0.normalize();
    v1.copy(pole).addScaledVector(v0, -pole.dot(v0)).normalize();
    v2.crossVectors(v0, v1);
    const x = (l.l1 * l.l1 - l.l2 * l.l2 + d * d) / (2 * d);
    const h = Math.sqrt(Math.max(0, l.l1 * l.l1 - x * x));
    const most = Math.hypot(v1.y, v2.y);
    if (h < 1e-3 || most < 1e-3) return;
    const need = (deck(0, a.z + v0.z * x + v1.z * h) + KNEE - a.y - v0.y * x) / h;
    if (v1.y >= need) return;
    const top = Math.atan2(v2.y, v1.y);
    const turn = top - Math.sign(top) * Math.acos(clamp(need / most, -1, 1));
    pole.copy(v1).multiplyScalar(Math.cos(turn)).addScaledVector(v2, Math.sin(turn));
  }

  /** Feet first: flat on the deck where they stand, whatever is above them. */
  function plant(): void {
    SIDES.forEach((s, i) => {
      const st = s === "L" ? STANCE.front : STANCE.back;
      const f = feet[i];
      aim(v0, st.yaw, 0);
      // The deck under heel and ball gives the sole its slope.
      const hx = st.x - v0.x * 0.045;
      const hz = st.z - v0.z * 0.045;
      const bx = st.x + v0.x * 0.13;
      const bz = st.z + v0.z * 0.13;
      const yh = deck(hx, hz);
      const yb = deck(bx, bz);
      v1.set(bx - hx, yb - yh, bz - hz).normalize();
      // Across the foot: half of the slope from rail to rail is taken by the toes.
      const sx = v0.z * 0.035;
      const sz = -v0.x * 0.035;
      const mx = (hx + bx) / 2;
      const mz = (hz + bz) / 2;
      v2.set(2 * sx, deck(mx + sx, mz + sz) - deck(mx - sx, mz - sz), 2 * sz);
      v3.crossVectors(v1, v2).normalize();
      if (v3.y < 0) v3.negate();
      turnTo(footQ[i], f.ahead, Y, v1, v3);
      const k = 0.045 / 0.175;
      const out = s === "L" ? ankleL : ankleR;
      out.set(st.x, yh + (yb - yh) * k, st.z).addScaledVector(v3, f.up);
    });
  }
  /** How far the hips may go: both legs must reach, and no knee folds shut. */
  const REACH = (legs.L.l1 + legs.L.l2) * 0.994;
  const TIGHT = Math.sqrt(legs.L.l1 ** 2 + legs.L.l2 ** 2 - 2 * legs.L.l1 * legs.L.l2 * Math.cos(33 * DEG));
  const hipOff = [restP[at.thigh_L].clone().sub(restP[at.hips]), restP[at.thigh_R].clone().sub(restP[at.hips])];
  const safeP = new THREE.Vector3(0, 0.6, -0.1);
  const tryP = new THREE.Vector3();
  function withinReach(p: THREE.Vector3, q: THREE.Quaternion): boolean {
    for (let i = 0; i < 2; i++) {
      v0.copy(hipOff[i]).applyQuaternion(q).add(p);
      if (v0.distanceTo(i ? ankleR : ankleL) > REACH) return false;
    }
    return true;
  }
  function settleHips(p: THREE.Vector3, q: THREE.Quaternion): void {
    for (let round = 0; round < 5; round++) {
      let moved = 0;
      for (let i = 0; i < 2; i++) {
        const ankle = i ? ankleR : ankleL;
        v0.copy(hipOff[i]).applyQuaternion(q).add(p).sub(ankle);
        const d = v0.length();
        const ok = clamp(d, TIGHT, REACH - 0.001);
        if (d > 1e-6 && ok !== d) {
          p.addScaledVector(v0, ok / d - 1);
          moved += Math.abs(ok - d);
        }
      }
      if (moved < 1e-5) break;
    }
    if (withinReach(p, q)) return;
    // Two spheres that will not both be pleased: walk back towards a stance that always works.
    q0.copy(q);
    tryP.copy(p);
    stand(q1, Y, aim(v1, 58, 0));
    for (let k = 0.875; k > 0; k -= 0.125) {
      p.lerpVectors(safeP, tryP, k);
      q.slerpQuaternions(q1, q0, k);
      if (withinReach(p, q)) return;
    }
    p.copy(safeP);
    q.copy(q1);
  }

  const joints = {
    L: { elbow: new Turn(-105 * DEG, 60 * DEG), palm: new Turn(-100 * DEG, 100 * DEG) },
    R: { elbow: new Turn(-105 * DEG, 60 * DEG), palm: new Turn(-100 * DEG, 100 * DEG) },
  };
  const HOLD_ELBOW = 12 * DEG;

  /** One arm: a direction and a reach from the shoulder, or something to hold. */
  function arm(s: Side, round: number, rise: number, len: number, lift: number, wrist: number, curl: number, hold: number, held: THREE.Vector3, dt: number): void {
    const l = arms[s];
    const out = s === "L" ? 1 : -1;
    const clav = at[`clavicle_${s}`];
    const chest = Q[at.chest];
    aim(v4, round, rise).applyQuaternion(armsUp);
    // The shoulder goes a little way with the arm: up when it is raised, forward when it reaches across.
    q0.copy(chest).invert();
    v0.copy(v4).applyQuaternion(q0);
    const raise = clamp((v0.y + 0.35) * 21, -7 - 8 * hold, 24) * DEG * out;
    const forward = clamp(v0.z * 17, -14, 20) * DEG * -out;
    place(clav);
    q1.setFromAxisAngle(Z, raise);
    q0.setFromAxisAngle(Y, forward);
    Q[clav].copy(chest).multiply(q0).multiply(q1);
    place(l.a);
    const end = v3.copy(P[l.a]).addScaledVector(v4, clamp(len, 0.25, 0.995) * armLength);
    if (hold > 0.001) {
      // What it wants to hold may still be too far down. Then the arm goes
      // towards it and stays a little bent: one that locks straight does so
      // from one frame to the next.
      v1.subVectors(held, P[l.a]);
      const d = v1.length() / armLength;
      const most = d < 0.88 ? d : 0.98 - 0.1 * Math.exp((0.88 - d) / 0.1);
      end.lerp(v1.multiplyScalar(most / Math.max(d, 1e-6)).add(P[l.a]), hold);
    }
    const target = tryP.copy(end);
    // The elbow hangs, a little behind; `lift` swings it out from there.
    v0.subVectors(target, P[l.a]).normalize();
    v1.set(0, 0, -0.45).applyQuaternion(chest).addScaledVector(down, 1);
    v1.addScaledVector(v0, -v1.dot(v0));
    const sure = v1.length();
    v1.normalize();
    v2.crossVectors(v0, v1);
    face.copy(v1).multiplyScalar(Math.cos(lift * DEG)).addScaledVector(v2, Math.sin(lift * DEG) * out);
    // Where it pointed at rest, carried along with the arm: the elbow's angle is counted from there.
    q0.setFromUnitVectors(l.whole, v1.copy(v0).applyQuaternion(q1.copy(chest).invert()));
    v1.copy(l.pole).applyQuaternion(q0).applyQuaternion(chest);
    const joint = joints[s];
    turnBy(face, v1, v0, joint.elbow.to(angleOf(v1, face, v0) * out, HOLD_ELBOW, hold, sure, dt) * out);
    reach(l, target, face);

    // The hand goes on from the forearm, palm to the water, wrist a little broken.
    const h = hands[s];
    v0.subVectors(P[l.c], P[l.b]).normalize();
    // Raised hands open forwards; low ones lie flat.
    const high = smooth(0.35, 0.95, v0.y);
    v1.copy(down).negate().multiplyScalar(1 - high);
    v1.addScaledVector(look, -0.9 * high);
    v2.set(out * 0.55, 0, 0).applyQuaternion(chest);
    v1.addScaledVector(v2, 0.55 * (1 - high));
    v1.addScaledVector(v0, -v1.dot(v0));
    // Round the rail the back of the hand is to the sea.
    if (hold > 0.001) v1.normalize().lerp(v2.copy(GRIP_BACK).addScaledVector(v0, -GRIP_BACK.dot(v0)).normalize(), hold);
    const clear = v1.length();
    // A forearm turns so far and no further, counted from how it hangs on the elbow.
    v2.copy(h.y).addScaledVector(l.d2, -h.y.dot(l.d2)).applyQuaternion(Q[l.b]).normalize();
    turnBy(v1, v2, v0, joint.palm.to(angleOf(v2, v1, v0) * out, 0, 0, clear, dt) * out);
    const wr = wrist * DEG;
    v2.copy(v0).multiplyScalar(Math.cos(wr)).addScaledVector(v1, Math.sin(wr));
    if (hold > 0.001) {
      // Fingers down past it and curled in under: any further round and they come up through the deck.
      v2.lerp(GRIP, hold).normalize();
      curl += (42 - curl) * hold;
    }
    turnTo(Q[l.c], h.x, h.y, v2, v1);
    // The forearm shares the turn, so the skin at the wrist does not wring.
    half(`twist_${s}`, `forearm_${s}`, `hand_${s}`, 0.5);
    untilt(Q[at[`twist_${s}`]], Q[l.b], l.d2);
    half(`shoulder_${s}`, `clavicle_${s}`, `upperarm_${s}`);
    half(`elbow_${s}`, `upperarm_${s}`, `forearm_${s}`);
    q0.setFromAxisAngle(v2.crossVectors(h.x, h.y).normalize(), -curl * DEG);
    Q[at[`fingers_${s}`]].copy(Q[l.c]).multiply(q0);
  }

  /** From `a` to `b`, about `axis`, all square to each other: an angle with a sign. */
  const angleOf = (a: THREE.Vector3, b: THREE.Vector3, axis: THREE.Vector3): number =>
    Math.atan2((a.y * b.z - a.z * b.y) * axis.x + (a.z * b.x - a.x * b.z) * axis.y + (a.x * b.y - a.y * b.x) * axis.z, a.dot(b));
  /** `a`, square to `axis`, turned about it. */
  function turnBy(into: THREE.Vector3, a: THREE.Vector3, axis: THREE.Vector3, angle: number): void {
    into.crossVectors(axis, a).multiplyScalar(Math.sin(angle)).addScaledVector(a, Math.cos(angle));
  }
  /**
   * Which way is up, to somebody standing there: the world's up, and in a
   * turn also the water's push towards the inside of it. That is the line a
   * body stays on, so it is what every lean in a stance is measured from.
   * Seen from the deck, and no further from the deck's own up than ankles go.
   */
  function feel(p: RiderPose, dt: number): void {
    turnQ.copy(world).multiply(ride.quaternion);
    up.copy(Y).applyQuaternion(inv.copy(turnQ).invert());
    v0.set(-1, 0, 0).applyQuaternion(inv.copy(ride.quaternion).invert());
    const push = p.mode === "ride" ? num(p.turn, -1, 1) * num(p.speed, 0, 40) * FULL_TURN * 0.8 : 0;
    v1.copy(up).multiplyScalar(9.81).addScaledVector(v0, push);
    const l = v1.length();
    if (l > 1e-3) v1.divideScalar(l);
    else v1.copy(Y);
    const trust = (p.mode === "ride" ? 0.88 : 0.6) * smooth(-0.1, 0.5, v1.y);
    // Nothing in the air pulls him upright out of a lean: he takes it with him, and loses it slowly.
    const k = p.mode === "air" ? 9 : 18;
    soft.leanX.to((v1.x / Math.max(0.35, v1.y)) * trust, k, dt);
    // Along the board it is less: it slides that way, and somebody sliding down a slope stands square to it.
    soft.leanZ.to((v1.z / Math.max(0.35, v1.y)) * trust * 0.55, k, dt);
  }
  /**
   * The sea tips the board, not him. When the deck rocks, his lean stays what
   * it was in the world and the legs take the difference; feel() then brings
   * him to the new balance in his own time. A change of heading is no tipping.
   *
   * It has an end. A lean is a slope here, and past the level a slope has no
   * number: without the end, a board that turned right over under him made
   * every next tip two or three times the last one, until he stood bent double
   * on a calm sea and then was no numbers at all, and gone.
   */
  const FURTHEST = 2.5;
  function steady(): void {
    q0.copy(wasShown).invert().multiply(shown);
    q1.set(0, q0.y, 0, q0.w);
    if (q1.lengthSq() < 1e-6) return;
    q0.multiply(q1.normalize().invert());
    v0.set(soft.leanX.x, 1, soft.leanZ.x).applyQuaternion(q0.invert());
    const y = Math.max(0.35, v0.y, Math.hypot(v0.x, v0.z) / FURTHEST);
    soft.leanX.x = v0.x / y;
    soft.leanZ.x = v0.z / y;
  }
  /** That lean, as far as one part of the body can follow it: hips stop at the ankles' limit, the back goes on, the head stays level. */
  const lean = new THREE.Vector2();
  function leanTo(most: number): THREE.Vector2 {
    lean.set(soft.leanX.x, soft.leanZ.x);
    const far = lean.length();
    // No wall at the end of it: the nearer a body is to its limit, the less it gives.
    const lim = Math.tan(most * DEG);
    const free = 0.6 * lim;
    return far > free ? lean.multiplyScalar((lim - (lim - free) * Math.exp((free - far) / (lim - free))) / far) : lean;
  }

  /** Arms are held half by the deck and half by what is level. */
  const armsUp = new THREE.Quaternion();
  /** Where the back hand takes hold of the toe-side rail, in the air and in a barrel with his back to the wall. */
  const holdAt = (z: number): THREE.Vector3 => {
    const x = widthAt(z);
    return new THREE.Vector3(-x - 0.027, deck(-x + 0.012, z) + 0.034, z);
  };
  const railAir = holdAt(-0.12);
  const railTube = holdAt(-0.02);
  const GRIP = new THREE.Vector3(0.24, -0.96, 0.1).normalize();
  const GRIP_BACK = new THREE.Vector3(-0.96, -0.24, 0).normalize();
  const still = new THREE.Vector3();

  function pose(p: RiderPose, dt: number): void {
    const x = now.x;
    leanTo(65);
    down.set(-lean.x, -1, -lean.y).normalize();
    leanTo(52);
    const cT = Math.tan(clamp(x[I.cheT], -60, 70) * DEG);
    const cN = Math.tan(clamp(x[I.cheN], -45, 45) * DEG);
    chestUp.set(-cT + lean.x, 1, cN + lean.y).normalize();
    leanTo(42);
    const lx = lean.x;
    const lz = lean.y;
    const tT = Math.tan(clamp(x[I.pelT], -60, 66) * DEG);
    const tN = Math.tan(clamp(x[I.pelN], -45, 45) * DEG);
    pelvisUp.set(-tT + lx, 1, tN + lz).normalize();

    // ---- pelvis over the feet
    stand(Q[at.hips], pelvisUp, aim(v1, x[I.pelA], 0));
    const y = clamp(x[I.hipY], 0.28, 0.86);
    // He can sit a long way out over his heels, but not over his toes: an ankle folds so far.
    const hips = P[at.hips].set(-x[I.hipT] + lx * y * (0.77 + 0.15 * Math.tanh(6 * lx)), y + deck(0, -0.1), (STANCE.front.z + STANCE.back.z) / 2 + x[I.hipN] + lz * y * 0.66);
    if (linger > 0) Q[at.hips].slerp(wasQ[at.hips], linger);
    settleHips(hips, Q[at.hips]);

    // ---- spine: the ribcage turns against the pelvis, the back shares it out
    stand(Q[at.chest], chestUp, aim(v1, x[I.cheA], 0));
    half("spine", "hips", "chest", 0.52);
    place(at.spine);
    place(at.chest);
    place(at.neck);

    // ---- head: held level with the world, eyes where the board is going
    gaze(x, dt);
    place(at.head);
    for (const h of ["hair_1", "hair_2", "hair_3"]) {
      Q[at[h]].copy(Q[at.head]);
      place(at[h]);
    }

    // ---- legs
    for (const s of SIDES) {
      const l = legs[s];
      place(l.a);
      const st = s === "L" ? STANCE.front : STANCE.back;
      const inwards = s === "L" ? x[I.kneeF] : x[I.kneeB];
      const pole = aim(s === "L" ? poleL : poleR, st.yaw - inwards, 6);
      kneel(l, s === "L" ? ankleL : ankleR, pole);
      reach(l, s === "L" ? ankleL : ankleR, pole);
      Q[l.c].copy(footQ[s === "L" ? 0 : 1]);
      P[l.c].copy(s === "L" ? ankleL : ankleR);
      Q[at[`toe_${s}`]].copy(Q[l.c]);
      half(`seat_${s}`, "hips", `thigh_${s}`);
      half(`knee_${s}`, `thigh_${s}`, `shin_${s}`);
      Q[at[`cuff_${s}`]].copy(Q[l.a]);
    }

    // ---- arms
    leanTo(40);
    armsUp.setFromUnitVectors(Y, v0.set(lean.x * 0.5, 1, lean.y * 0.5).normalize());
    arm("L", x[I.lA], x[I.lE], x[I.lR], x[I.lP], x[I.lW], x[I.lC], 0, still, dt);
    arm("R", x[I.rA], x[I.rE], x[I.rR], x[I.rP], x[I.rW], x[I.rC], clamp(soft.holdR.x, 0, 1), p.mode === "air" ? railAir : railTube, dt);
  }

  /** The head: turned to look, kept level, never further round than a neck goes. */
  function gaze(x: Float64Array, dt: number): void {
    // Level: straight ahead over the water, not along the deck. A drop or a climb draws the eyes with it, a rattling board does not.
    v0.copy(down).negate();
    v1.set(0, 0, 1).addScaledVector(v0, -v0.z).normalize();
    v2.crossVectors(v1, v0); // to the rider's right
    const a = x[I.lookA] * DEG;
    const e = x[I.lookE] * DEG + 0.45 * soft.nose.to(Math.asin(clamp(v0.z, -1, 1)), 8, dt);
    look.copy(v1).multiplyScalar(Math.cos(a) * Math.cos(e)).addScaledVector(v2, Math.sin(a) * Math.cos(e)).addScaledVector(v0, Math.sin(e));
    // A board on its end has no level way ahead.
    look.lerp(aim(v3, x[I.lookA], x[I.lookE]), smooth(0.6, 0.95, Math.abs(v0.z))).normalize();
    face.set(0, 0, 1).applyQuaternion(Q[at.chest]);
    const turn = Math.acos(clamp(face.dot(look), -1, 1));
    const most = 82 * DEG;
    if (turn > most) look.lerp(face, 1 - most / turn).normalize();
    headUp.copy(v0).multiplyScalar(0.72).addScaledVector(chestUp, 0.28);
    v2.crossVectors(look, headUp).normalize();
    headUp.addScaledVector(v2, Math.sin(x[I.cock] * DEG)).normalize();
    stand(Q[at.head], headUp, look);
    // stand() keeps the lean and gives up the gaze; the eyes matter more, so tip the head after them.
    v1.set(0, 0, 1).applyQuaternion(Q[at.head]);
    q0.setFromUnitVectors(v1, look);
    Q[at.head].premultiply(q0);
    half("neck", "chest", "head", 0.46);
  }

  // ---- under water --------------------------------------------------------

  function beginFall(p: RiderPose): void {
    wasP.copy(P[at.hips]).applyQuaternion(ride.quaternion).add(ride.position);
    wasQ.forEach((q, i) => q.copy(ride.quaternion).multiply(Q[i]));
    linger = 1;
    lingerFor = 0.34;
    slide.set(0, 0, 0);
    const lean = num(p.rail, -1, 1) + num(p.turn, -1, 1);
    tumble.seed += 1.7;
    tumble.side = Math.abs(lean) > 0.05 ? -Math.sign(lean) : tumble.seed % 2 > 1 ? 1 : -1;
    tumble.q.copy(wasQ[at.hips]);
    tumble.p.copy(wasP);
    // Over the rail and a little headlong.
    tumble.spin.set(2.6, 1.6 * tumble.side, 4.6 * tumble.side);
    for (const e of tumble.drag) e.set(0, 0, 0);
    tumble.ahead.set(0, 0, 1).applyQuaternion(world).setY(0);
    if (tumble.ahead.lengthSq() < 1e-4) tumble.ahead.set(0, 0, 1);
    tumble.ahead.normalize();
    tumble.boardQ.copy(wasWorld).multiply(ride.quaternion);
  }

  /** From the moment he falls the sea turns the group its own way. He is not on it: he turns by himself. */
  function letGo(): void {
    turnQ.copy(world).invert().multiply(wasWorld);
    for (const q of wasQ) q.premultiply(turnQ);
    tumble.q.premultiply(turnQ);
    wasP.applyQuaternion(turnQ);
    tumble.p.applyQuaternion(turnQ);
  }

  function beginRide(): void {
    wasQ.forEach((q, i) => q.copy(Q[i]));
    wasP.copy(P[at.hips]);
    linger = 1;
    lingerFor = 0.38;
    // He comes up folded on the deck, and stands from there.
    for (const n of ["hipT", "hipY", "hipN", "pelA", "pelT", "pelN", "cheA", "cheT", "cheN", "kneeF", "kneeB"] as const) {
      now.x[I[n]] = KEY.crouch[I[n]];
      now.v[I[n]] = 0;
    }
    slide.set(wasP.x, clamp(wasP.y - 0.45, -0.4, 0.3), clamp(wasP.z + 0.1, -0.5, 0.5));
    boardP.copy(board.position);
    boardQ.copy(board.quaternion);
  }

  /** Washing machine first, then a swim for the surface. */
  function drown(p: RiderPose, t: number, dt: number): void {
    const age = num(p.modeTime, 0, 60);
    const quiet = calm() ? 0.4 : 1;
    const s = t + tumble.seed * 7;
    // The water lets go of him slowly, and what is left is him swimming up.
    const swim = smooth(1.15, 2.1, age);
    const churn = (1 - 0.8 * swim) * quiet;
    const w = tumble.spin;
    const wantX = (1.5 + 2.4 * drift(s * 1.3, 1)) * churn;
    const wantY = (1.2 * tumble.side + 2.2 * drift(s * 1.1, 2)) * churn;
    const wantZ = (2.1 * tumble.side + 2.6 * drift(s * 1.2, 3)) * churn;
    const k = 1 - Math.exp(-1.9 * dt);
    w.x += (wantX - w.x) * k;
    w.y += (wantY - w.y) * k;
    w.z += (wantZ - w.z) * k;
    const rate = w.length();
    if (rate > 1e-5) tumble.q.multiply(q0.setFromAxisAngle(v0.copy(w).divideScalar(rate), rate * dt)).normalize();
    // Up is up, also for a drowned man.
    if (swim > 0) {
      v0.copy(up).addScaledVector(v1.set(0, 0, 1).applyQuaternion(tumble.q).addScaledVector(up, -up.z), 0.35).normalize();
      v1.set(0, 0, 1).applyQuaternion(tumble.q);
      stand(q1, v0, v1);
      tumble.q.slerp(q1, 1 - Math.exp(-3.4 * swim * dt));
    }
    // Off the board to one side while it shoots out to the other; then he hangs about where the camera looks.
    const thrown = 1 - smooth(0.45, 1.3, age);
    v0.set(0.16 * drift(s, 4) + 0.62 * tumble.side * thrown, 0.06 + 0.14 * drift(s, 5) + 0.42 * (1 - smooth(0.2, 0.75, age)), -0.05 + 0.16 * drift(s, 6));
    tumble.p.lerp(v0, 1 - Math.exp(-(3.2 + 5 * thrown) * dt));

    P[at.hips].copy(tumble.p);
    Q[at.hips].copy(tumble.q);
    // A back with nothing to hold it: it follows, late.
    const bend = 1 - 0.6 * swim;
    q1.setFromEuler(eul.set((0.3 + 0.42 * drift(s * 1.4, 7) - 0.05 * w.x) * bend, (0.5 * drift(s * 1.2, 8) - 0.05 * w.y) * bend, (0.4 * drift(s * 1.3, 9) - 0.04 * w.z) * bend));
    Q[at.chest].copy(tumble.q).multiply(q1);
    half("spine", "hips", "chest", 0.5);
    place(at.spine);
    place(at.chest);
    place(at.neck);
    q1.setFromEuler(eul.set(0.22 - 0.5 * swim + 0.3 * drift(s * 1.5, 10), 0.5 * drift(s * 1.1, 11), 0.25 * drift(s * 1.2, 12)));
    Q[at.head].copy(Q[at.chest]).multiply(q1);
    half("neck", "chest", "head");
    place(at.head);
    look.set(0, 0, 1).applyQuaternion(Q[at.head]);
    down.set(0, -1, 0).applyQuaternion(Q[at.chest]);

    // Limbs: where the water has them, and left behind by every turn he makes.
    armsUp.identity();
    const kick = t * (calm() ? 3.2 : 6.2);
    SIDES.forEach((side, i) => {
      const o = side === "L" ? 1 : -1;
      const leg = legs[side];
      place(leg.a);
      const e = tumble.ends[i * 2];
      e.set(
        o * (0.2 + 0.13 * drift(s * 1.2, 20 + i)),
        -0.56 + 0.17 * drift(s * 1.1, 22 + i) + 0.05 * swim,
        0.16 + 0.3 * drift(s * 1.35, 24 + i) * (1 - swim) + 0.17 * Math.sin(kick + i * Math.PI) * swim - 0.12 * swim,
      );
      trail(tumble.drag[i * 2], e, w, dt);
      e.add(tumble.drag[i * 2]);
      v0.copy(e).applyQuaternion(tumble.q).add(P[leg.a]);
      ankleL.copy(v0);
      reach(leg, ankleL, v1.set(o * 0.32, 0.12, 1).applyQuaternion(tumble.q));
      // Feet hang from the shins, toes long.
      q1.setFromAxisAngle(v1.set(1, 0, 0), 0.75 + 0.25 * drift(s, 26 + i));
      Q[leg.c].copy(Q[leg.b]).multiply(q1);
      q1.setFromAxisAngle(v1, 0.2);
      Q[at[`toe_${side}`]].copy(Q[leg.c]).multiply(q1);
      half(`seat_${side}`, "hips", `thigh_${side}`);
      half(`knee_${side}`, `thigh_${side}`, `shin_${side}`);
      Q[at[`cuff_${side}`]].copy(Q[leg.a]);

      const a = tumble.ends[i * 2 + 1];
      const pull = Math.sin(kick * 0.5 + i * Math.PI);
      a.set(
        o * (0.42 + 0.12 * drift(s * 1.25, 30 + i) - 0.16 * swim),
        0.1 + 0.36 * drift(s * 1.15, 32 + i) * (1 - swim) + (0.16 + 0.3 * pull) * swim,
        0.16 + 0.3 * drift(s * 1.3, 34 + i) * (1 - swim) + 0.2 * swim,
      );
      trail(tumble.drag[i * 2 + 1], a, w, dt);
      a.add(tumble.drag[i * 2 + 1]);
      // The same arm as above the water, given its direction instead of a stance.
      v0.copy(a).applyQuaternion(Q[at.chest]);
      const len = v0.length();
      v0.divideScalar(Math.max(1e-6, len));
      const rise = Math.asin(clamp(v0.y, -1, 1)) / DEG;
      const round = Math.atan2(-v0.x, v0.z) / DEG;
      arm(side, round, rise, clamp(len / armLength, 0.4, 0.97), 42, -6 + 16 * drift(s * 1.6, 36 + i), 6, 0, still, dt);
    });

    // The board goes out from under him, then up: it floats, and the leash holds it there.
    v1.set(-tumble.ahead.z, 0, tumble.ahead.x);
    root.copy(v1).multiplyScalar(1.05 * tumble.side * (1 - Math.exp(-6 * age)));
    root.addScaledVector(tumble.ahead, -0.35 * smooth(0, 0.8, age));
    root.y += (1.15 + 0.08 * Math.sin(t * 2.3)) * smooth(0.12, 1.1, age);
    inv.copy(world).invert();
    board.position.copy(root).applyQuaternion(inv);
    q1.setFromAxisAngle(tumble.ahead, tumble.side * (2.7 * smooth(0, 0.8, age) * (1 - smooth(1.2, 2.3, age)) * (0.5 + 0.5 * quiet) + 0.28 * drift(s, 40) * smooth(0, 0.5, age)));
    q1.multiply(q0.setFromAxisAngle(Y, (0.55 * tumble.side + 0.2 * drift(s, 41)) * smooth(0, 1, age)));
    board.quaternion.copy(inv).multiply(q1).multiply(tumble.boardQ);
  }
  const eul = new THREE.Euler();

  /** Water holds a limb back: against the way the turning would carry it. */
  function trail(d: THREE.Vector3, r: THREE.Vector3, w: THREE.Vector3, dt: number): void {
    v0.crossVectors(w, r).multiplyScalar(-0.13);
    if (v0.lengthSq() > 0.09) v0.setLength(0.3);
    d.lerp(v0, 1 - Math.exp(-6 * dt));
  }

  // ---- hair and hems ------------------------------------------------------

  function hang(p: RiderPose, t: number, dt: number): void {
    const under = p.mode === "fall";
    // Into the travelling space: turned like the world, carried by the board.
    turnQ.copy(world).multiply(ride.quaternion);
    inv.copy(turnQ).invert();
    fall.set(0, under ? 0.12 : -1, 0);
    const speed = under ? 0 : num(p.speed, 0, 40) * (p.mode === "air" ? 1.1 : 1);
    wind.set(0, 0, -speed * (1 - 0.35 * num(p.barrel, 0, 1))).applyQuaternion(turnQ);
    const gust = calm() ? 0.25 : 1;
    const flap = speed * gust;
    wind.x += flap * (0.34 * Math.sin(t * 13.1) + 0.24 * Math.sin(t * 21.7 + 1.1));
    wind.y += flap * (0.16 + 0.26 * Math.sin(t * 16.3 + 0.4) + 0.16 * Math.sin(t * 27.1));

    hangers.step(turnQ, fall, wind, dt);

    // The cord, from the ankle to the board, wherever each has got to.
    v0.copy(cuffAt).applyQuaternion(Q[at.shin_R]).add(P[at.shin_R]).applyQuaternion(ride.quaternion).add(ride.position).applyQuaternion(world);
    q0.copy(turnQ).multiply(board.quaternion);
    v2.copy(board.position).applyQuaternion(ride.quaternion).add(ride.position).applyQuaternion(world);
    v1.copy(plugAt).applyQuaternion(q0).add(v2);
    leash.step(v0, v1, wind, q0, v2, q1.copy(world).invert(), under, dt);
  }

  const LOWER = new Set(Object.keys(at).flatMap((n) => (/^(hips|seat|thigh|knee|shin|foot|toe|cuff)/.test(n) ? [at[n]] : [])));

  function update(dt: number, p: RiderPose, time: number, last?: () => void): void {
    dt = num(dt, 0, 0.1);
    clock = Number.isFinite(time) ? time : clock + dt;
    group.getWorldQuaternion(world);
    if (!Number.isFinite(world.x + world.y + world.z + world.w) || world.lengthSq() < 0.5) world.identity();
    up.copy(Y).applyQuaternion(inv.copy(world).invert());

    choose(p, clock, dt);
    if (!started) {
      started = true;
      now.jump(want);
    }
    if (mode === "air" && p.mode === "ride") slapFor = 0.05 + dt;
    if (p.mode === "fall") slapFor = slap.x = 0;
    if (slapFor > 0) {
      // Still turned the way it was, seen from the way it is now.
      slapFor -= dt;
      q0.copy(world).invert().multiply(wasWorld).multiply(slapQ).normalize();
      if (q0.w < 0) q0.set(-q0.x, -q0.y, -q0.z, -q0.w);
      slap.x = 2 * Math.acos(Math.min(1, q0.w));
      slapAxis.set(q0.x, q0.y, q0.z);
      if (slapAxis.lengthSq() > 1e-10) slapAxis.normalize();
      else slapAxis.set(0, 1, 0);
      // Down flat in a tenth of a second. Tail first it has to swing all the way round, and that takes longer.
      slapRate = 30 / (1 + 0.5 * slap.x);
    }
    slapQ.setFromAxisAngle(slapAxis, slap.to(0, slapRate, dt));
    shown.copy(world).multiply(slapQ);
    // No board turns this far in a frame: he has been put down somewhere
    // else, and what trails behind him must not whip round to follow.
    if (p.mode !== "fall" && wasShown.angleTo(shown) > 1.2) {
      hangers.reset();
      leash.reset();
    } else steady();
    if (p.mode === "fall") {
      if (mode !== "fall") beginFall(p);
      letGo();
    } else if (mode === "fall") beginRide();
    mode = p.mode;
    wasWorld.copy(world);
    wasShown.copy(shown);
    now.step(want, dt);
    linger = Math.max(0, linger - dt / lingerFor);
    if (mode === "fall") ride.quaternion.identity();
    else ride.quaternion.copy(slapQ).multiply(q0.setFromAxisAngle(Z, bank * num(p.rail, -1, 1)));

    feel(p, dt);

    const left = linger * linger * (3 - 2 * linger);
    const tl = linger;
    linger = left;
    if (mode === "fall") {
      ride.position.set(0, 0, 0);
      drown(p, clock, dt);
      if (left > 0) {
        P[at.hips].lerp(wasP, left);
        for (let i = 0; i < Q.length; i++) Q[i].slerp(wasQ[i], left);
      }
    } else {
      ride.position.copy(slide).multiplyScalar(left);
      board.position.copy(boardP).multiplyScalar(left);
      board.quaternion.slerpQuaternions(STRAIGHT, boardQ, left);
      plant();
      pose(p, dt);
      if (left > 0) for (let i = 0; i < Q.length; i++) if (!LOWER.has(i)) Q[i].slerp(wasQ[i], left);
    }
    linger = tl;
    // The head has moved since its bones were placed.
    for (let i = 1; i <= at.head; i++) place(i);
    last?.();
    hang(p, clock, dt);
  }

  return {
    update,
    begin() {
      started = false;
      mode = "ride";
      linger = 0;
      slapFor = slap.x = slap.v = 0;
      slapQ.identity();
      for (const f of [soft.holdR, soft.leanX, soft.leanZ, soft.nose]) f.x = f.v = 0;
      ride.position.set(0, 0, 0);
      ride.quaternion.identity();
      group.getWorldQuaternion(wasWorld);
      wasShown.copy(wasWorld);
      leash.reset();
    },
    setDeck(d) {
      deck = d.top;
      widthAt = d.half;
      plugAt.set(0, d.top(0, d.plug) + 0.006, d.plug);
      railAir.copy(holdAt(-0.12));
      railTube.copy(holdAt(-0.02));
      leash.setDeck(d.top, d.half);
    },
  };
}
