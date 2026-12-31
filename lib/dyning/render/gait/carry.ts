/**
 * The board when nobody stands on it: under his right arm, or wherever the
 * game says it lies (types.ts, LooseBoard).
 *
 * While he carries it, it is he who says where it is. It hangs from his
 * shoulder: on edge, the deck away from him, its upper rail in his armpit, the
 * nose a little up, and it sways after him when he turns. His arm goes over it
 * and his hand under it, or, when it is too wide for that, flat against it.
 * It does not leave his hand before it stands, nor come to him before he has
 * hold of it: from his arm to the sand and back his hand is on the same rail.
 * In deep water it lies beside him and his hand on it.
 * From one place to another it goes as everything does here: from where it was,
 * the way it was going.
 */
import * as THREE from "three";
import type { LooseBoard, WalkPose } from "../../types";
import { Follow } from "./soft";
import { Going, Turning } from "./settle";
import { DEG, Y, clamp, num, smooth, type Rig, type Side } from "./rig";
import type { Reach, Walk } from "./walk";

export type Shape = {
  /** Half its width at z, how thick it is, where it ends behind and in front. */
  half(z: number): number;
  thick: number;
};

export type Carry = {
  /** Where the board is shown, in the world. */
  readonly p: THREE.Vector3;
  readonly q: THREE.Quaternion;
  /** What his right arm has to do about it. Asked by the walk once his trunk stands. */
  hold(side: Side): Reach | null;
  /**
   * After the walk: puts the board where it is now. `afloat`: how high the water is over the figure's nought, when he swims.
   * `gesture`: what his hands are at. While he puts it down or picks it up they are at the board.
   */
  update(dt: number, board: LooseBoard | null, held: boolean, afloat: number | null, gesture?: WalkPose["gesture"]): void;
  /** It was here a moment ago. */
  from(p: THREE.Vector3, q: THREE.Quaternion): void;
  setShape(s: Shape): void;
};

const v0 = new THREE.Vector3();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();
const v3 = new THREE.Vector3();
const q0 = new THREE.Quaternion();
const q1 = new THREE.Quaternion();
const m0 = new THREE.Matrix4();

export function createCarry(rig: Rig, walk: Walk, first: Shape): Carry {
  const { at, P, Q, hands } = rig;
  let shape = first;
  const going = new Going(0.3, 400);
  const turning = new Turning();
  const p = new THREE.Vector3();
  const q = new THREE.Quaternion();
  /** Under his arm, in the figure's space. */
  const armP = new THREE.Vector3();
  const armQ = new THREE.Quaternion();
  const share = new Follow();
  /** How much his hand is on it although it is not under his arm: on its way to the sand, or from there. */
  const by = new Follow();
  /** Where it belongs now, in the world, and what is left of its way there. */
  const aim = new THREE.Vector3();
  const aimQ = new THREE.Quaternion();
  const gap = new THREE.Vector3();
  const askew = new THREE.Quaternion();
  let mine = false;
  const sway = new Follow();
  /** How far his seat and his knee hold it off him, m. */
  const push = new Follow();
  const tilt = new Follow();
  let was = "";
  /** What is left of its way between his arm and the sand, 0..1. */
  let way = 0;
  let has = false;
  let floats: number | null = null;
  let stepped = 0;
  const reach: Reach = { wrist: new THREE.Vector3(), hand: new THREE.Quaternion(), elbow: new THREE.Vector3(), share: 0, curl: 30 };

  /** As he bends, his seat and his knee come out past his shoulder. As far as they do and stand as high as the board, it has to give way. */
  function pushed(): number {
    const c = Math.cos(walk.yaw);
    const s = Math.sin(walk.yaw);
    const shoulder = P[at.upperarm_R];
    const low = shoulder.y - 0.1 - 2 * shape.half(0.05);
    let far = 0;
    for (const [bone, round] of BESIDE) {
      const b = P[at[bone]];
      const out = (b.z - shoulder.z) * s - (b.x - shoulder.x) * c;
      far = Math.max(far, (out + round) * smooth(low - 0.14, low, b.y));
    }
    return clamp(far, 0, 0.17);
  }

  /** Where it hangs, now that his shoulders are where they are. */
  function under(): void {
    const wide = shape.half(0.05);
    const yaw = walk.yaw;
    if (floats !== null) {
      armQ.setFromAxisAngle(Y, yaw);
      const to = wide + 0.4;
      armP.set(P[at.chest].x - Math.cos(yaw) * to, floats - 0.03, P[at.chest].z + Math.sin(yaw) * to);
      return;
    }
    const hips = v0.set(0, 0, 1).applyQuaternion(Q[at.hips]);
    // It comes after him, and half of what his hips do it does.
    const a = Math.atan2(hips.x, hips.z) - yaw;
    const round = a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
    sway.to(clamp(round * 0.45, -0.3, 0.3), 14, stepped);
    const nose = 7 * DEG + tilt.x;
    q0.setFromAxisAngle(Y, yaw + sway.x - 3 * DEG);
    // Deck to his right, nose ahead.
    v0.set(-1, 0.07, 0).normalize();
    v1.set(0, Math.sin(nose), Math.cos(nose));
    v2.crossVectors(v0, v1).normalize();
    v0.crossVectors(v1, v2);
    armQ.setFromRotationMatrix(m0.makeBasis(v2, v0, v1)).premultiply(q0);
    const shoulder = P[at.upperarm_R];
    const from = rig.armLength + hands.R.palm.length() * 0.9;
    // As high as his armpit; a narrow one higher, or he would not get his hand under it.
    const low = Math.max(shoulder.y - 0.13 - 2 * wide, shoulder.y - from * 0.985);
    const middle = Math.min(low + wide, shoulder.y - 0.1 - wide);
    v3.set(-0.03, 0, 0.035).applyQuaternion(q0);
    armP.set(shoulder.x + v3.x, middle, shoulder.z + v3.z);
    // Its own nought is on the bottom of it: the half of its thickness further in.
    armP.addScaledVector(v0.set(0, 1, 0).applyQuaternion(armQ), -shape.thick * 0.5);
    armP.x -= Math.cos(yaw) * push.x;
    armP.z += Math.sin(yaw) * push.x;
  }

  return {
    p,
    q,
    hold(side) {
      if (side === "L" || !has || share.x + by.x < 0.003) return null;
      under();
      const wide = shape.half(0.05);
      if (floats !== null) {
        // His palm on the near rail, and the board goes where he goes.
        v2.set(-Math.cos(walk.yaw), 0, Math.sin(walk.yaw));
        reach.hand.copy(handTo(v2, Y));
        reach.wrist.copy(armP).addScaledVector(v2, -wide * 0.62);
        reach.wrist.y += shape.thick + 0.022;
        const h = hands.R;
        reach.wrist.sub(v3.copy(h.palm).multiplyScalar(0.98).addScaledVector(h.y, -0.022).applyQuaternion(reach.hand));
        reach.elbow.set(0, 0.5, 0).addScaledVector(v2, 0.6);
        reach.share = share.x;
        reach.curl = 12;
        return reach;
      }
      // The board as it is seen, not as it will be: it is a quarter of a second on its way.
      if (mine) {
        boardP.copy(armP).add(gap);
        boardQ.copy(askew).multiply(armQ);
      } else {
        boardP.copy(aim).add(gap).sub(walk.origin);
        boardQ.copy(askew).multiply(aimQ);
      }
      const shoulder = P[at.upperarm_R];
      const up = v1.set(1, 0, 0).applyQuaternion(boardQ);
      const out = v0.set(0, 1, 0).applyQuaternion(boardQ);
      const nose = v2.set(0, 0, 1).applyQuaternion(boardQ);
      // Under his arm his fingers go down over the deck and round the rail. When it stands they come from the side of it.
      const stands = smooth(0.35, 0.9, nose.y);
      const far = (rig.armLength * 0.985 + hands.R.palm.length()) * 0.97;
      // Down its outer face to the rail, or as far as he gets.
      v3.copy(boardP).sub(shoulder).addScaledVector(out, (shape.thick + 0.014) * (1 - stands) + shape.thick * 0.5 * stands).addScaledVector(nose, 0.03);
      const b = v3.dot(up);
      const c = v3.lengthSq() - b * b;
      const rail = wide + 0.012 + 0.012 * stands;
      const s = clamp(Math.max(-rail, -b - Math.sqrt(Math.max(0, far * far - c))), -rail, wide);
      const flat = clamp((s + wide) / 0.05, 0, 1);
      const gone = Math.sqrt(c + (b + s) * (b + s)) / far;
      reach.wrist.copy(v3).addScaledVector(up, s);
      // Behind his back he does not grope for it.
      const ahead = (reach.wrist.x * Math.sin(walk.yaw) + reach.wrist.z * Math.cos(walk.yaw)) / Math.max(0.2, Math.hypot(reach.wrist.x, reach.wrist.z));
      reach.wrist.add(shoulder);
      // Fingers down, palm to the board, thumb ahead.
      const a = stands * (1 - flat) * 80 * DEG;
      v3.copy(up).multiplyScalar(-Math.cos(a)).addScaledVector(out, -Math.sin(a));
      out.multiplyScalar(Math.cos(a)).addScaledVector(up, -Math.sin(a));
      reach.hand.copy(handTo(v3, out));
      const h = hands.R;
      reach.wrist.sub(v3.copy(h.palm).multiplyScalar(0.98).addScaledVector(h.y, -0.022).applyQuaternion(reach.hand));
      reach.elbow.copy(out).addScaledVector(v3.set(0, 0, -1).applyAxisAngle(Y, walk.yaw), 0.9);
      reach.elbow.y -= stands * 1.2;
      reach.elbow.normalize();
      reach.share = clamp(share.x * (mine ? 1 : 1 - smooth(1.4, 2, gone)) + by.x * (1 - smooth(1.6, 2.4, gone)) * smooth(-0.1, 0.5, ahead), 0, 1);
      reach.curl = 60 - 44 * flat;
      return reach;
    },
    update(dt, board, held, afloat, gesture = null) {
      stepped = dt;
      floats = held ? afloat : null;
      share.to(held ? 1 : 0, 17, dt);
      if (!held && share.x < 0.003) share.x = share.v = 0;
      const ashore = floats === null && (held || board?.at === "ground" || board?.at === "rack");
      const k = gesture ? num(gesture.k, 0, 1) : 0;
      const hand = !ashore || !gesture ? 0 : gesture.name === "put" ? 1 - smooth(0.66, 0.92, k) : gesture.name === "pick" && !held ? smooth(0.05, 0.3, k) : 0;
      by.to(hand, 20, dt);
      if (hand === 0 && by.x < 0.003) by.x = by.v = 0;
      has = held || share.x > 0.003 || by.x > 0.003;
      tilt.to(clamp(-num(walk.feet.low, -1, 1) * 0.2, 0, 0.1), 8, dt);
      const where = held ? (floats === null ? "arm" : "beside") : (board?.at ?? "none");
      push.to(held && floats === null ? pushed() : 0, 24, dt);
      if (held) {
        under();
        v0.copy(armP).add(walk.origin);
        q1.copy(armQ);
      } else if (board) {
        v1.set(board.forward[0], board.forward[1], board.forward[2]);
        v2.set(board.up[0], board.up[1], board.up[2]);
        if (!(v1.lengthSq() > 1e-6) || !(v2.lengthSq() > 1e-6)) return;
        v3.crossVectors(v2, v1).normalize();
        v2.crossVectors(v1.normalize(), v3);
        q1.setFromRotationMatrix(m0.makeBasis(v3, v2, v1));
        v0.set(num(board.pos[0], -1e6, 1e6), num(board.pos[1], -1e6, 1e6), num(board.pos[2], -1e6, 1e6));
      } else return;
      const cut = where !== was && was !== "";
      // From the other end of the island it does not fly here, nor after him when he is put down somewhere else.
      if (v0.distanceTo(p) > (cut ? 3.2 : 2.6 + 40 * dt)) {
        going.forget();
        turning.forget();
      }
      if (cut && ashore && gesture) way = 1;
      was = where;
      const seconds = held ? 0.24 : where === "water" ? 0.3 : 0.26;
      p.copy(going.to(v0, dt, seconds, cut));
      // Between the sand before him and his side it goes round his knee, not through it.
      way = Math.max(0, way - dt / 0.3);
      const round = ROUND * Math.sin(Math.PI * way);
      p.x -= Math.cos(walk.yaw) * round;
      p.z += Math.sin(walk.yaw) * round;
      q.copy(turning.to(q1, dt, seconds, cut));
      mine = held;
      aim.copy(v0);
      aimQ.copy(q1);
      gap.subVectors(p, v0);
      askew.copy(q).multiply(q1.invert());
    },
    from(at_, turn) {
      going.from(at_, null);
      turning.from(turn, null);
      p.copy(at_);
      q.copy(turn);
      aim.copy(at_);
      aimQ.copy(turn);
      gap.set(0, 0, 0);
      askew.identity();
      mine = false;
      by.x = by.v = 0;
      was = "feet";
    },
    setShape(s) {
      shape = s;
    },
  };

  /** A hand with its fingers along `x` and its back towards `y`. */
  function handTo(x: THREE.Vector3, y: THREE.Vector3): THREE.Quaternion {
    const h = hands.R;
    basisOf(m0, h.x, h.y);
    basisOf(m1, x, y);
    return q0.setFromRotationMatrix(m1.multiply(m0.transpose()));
  }
}
/** What of him the board lies against below his arm: a bone, and how far from it he ends to the side, m. */
const BESIDE = [["thigh_R", 0.105], ["shin_R", 0.085]] as const;
/** How far out it swings on its way from the sand to his side, m. */
const ROUND = 0.1;
const m1 = new THREE.Matrix4();
const boardP = new THREE.Vector3();
const boardQ = new THREE.Quaternion();
const b0 = new THREE.Vector3();
const b1 = new THREE.Vector3();
const b2 = new THREE.Vector3();
function basisOf(m: THREE.Matrix4, x: THREE.Vector3, y: THREE.Vector3): void {
  b0.copy(x).normalize();
  b1.copy(y).addScaledVector(b0, -y.dot(b0)).normalize();
  b2.crossVectors(b0, b1);
  m.makeBasis(b0, b1, b2);
}


