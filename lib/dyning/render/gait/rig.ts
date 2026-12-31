/**
 * The bones he is moved by, and the few sums everything that moves them needs.
 *
 * A bone is turned by a direction measured against the rest pose, so it does
 * not matter how it was rolled in Blender, nor whether he is the old surfer,
 * the new man or somebody's grandmother: names and rest pose are the same on
 * all of them, lengths are read from the file. `Q` are turns away from rest
 * in the axes of the figure, `P` where each joint is; `write` hands both to
 * the skeleton.
 *
 * Space: +Z ahead, +Y up, so his left is +X.
 */
import * as THREE from "three";

export const SIDES = ["L", "R"] as const;
export type Side = (typeof SIDES)[number];

/** The order matters: a bone comes after the one it hangs from. */
export const BONES: readonly string[] = [
  "hips", "spine", "chest", "neck", "head", "hair_1", "hair_2", "hair_3",
  ...SIDES.flatMap((s) => [
    `clavicle_${s}`, `shoulder_${s}`, `upperarm_${s}`, `elbow_${s}`, `forearm_${s}`, `twist_${s}`, `hand_${s}`, `fingers_${s}`,
    `seat_${s}`, `thigh_${s}`, `cuff_${s}`, `knee_${s}`, `shin_${s}`, `foot_${s}`, `toe_${s}`,
  ]),
];
/** These he has when his body has them. */
const MORE: readonly string[] = ["jaw", "hem_F", "hem_B", ...SIDES.flatMap((s) => [`armtwist_${s}`, `fingertips_${s}`, `thumb_${s}`, `pinky_${s}`, `eye_${s}`, `lid_${s}`, `brow_${s}`, `mouth_${s}`])];

export const DEG = Math.PI / 180;
export const TURN = Math.PI * 2;
export const X = new THREE.Vector3(1, 0, 0);
export const Y = new THREE.Vector3(0, 1, 0);
export const Z = new THREE.Vector3(0, 0, 1);
export const clamp = (v: number, lo: number, hi: number): number => (v < lo ? lo : v > hi ? hi : v);
export const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
export const smooth = (a: number, b: number, x: number): number => {
  const t = clamp((x - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
/** A number from outside, made safe: nothing that is not a number gets into a spring. */
export const num = (v: number, lo: number, hi: number): number => (Number.isFinite(v) ? clamp(v, lo, hi) : 0);

/** Slow, wandering, never repeating in a sitting; -1..1. */
export const drift = (t: number, k: number): number =>
  0.5 * Math.sin(t * 0.83 + k * 2.4) + 0.3 * Math.sin(t * 1.71 + k * 5.1) + 0.2 * Math.sin(t * 3.07 + k * 1.3);

const m0 = new THREE.Matrix4();
const m1 = new THREE.Matrix4();
const fx = new THREE.Vector3();
const fy = new THREE.Vector3();
const fz = new THREE.Vector3();
function basis(m: THREE.Matrix4, d: THREE.Vector3, h: THREE.Vector3): void {
  fx.copy(d).normalize();
  fy.copy(h).addScaledVector(fx, -h.dot(fx));
  if (fy.lengthSq() < 1e-8) fy.set(fx.y, fx.z, fx.x).addScaledVector(fx, -(fx.y * fx.x + fx.z * fx.y + fx.x * fx.z));
  fy.normalize();
  fz.crossVectors(fx, fy);
  m.makeBasis(fx, fy, fz);
}
/** Turn (d0 kept, h0 made square to it) onto (d1, h1): the one rotation that does both. */
export function turnTo(out: THREE.Quaternion, d0: THREE.Vector3, h0: THREE.Vector3, d1: THREE.Vector3, h1: THREE.Vector3): THREE.Quaternion {
  basis(m0, d0, h0);
  basis(m1, d1, h1);
  return out.setFromRotationMatrix(m1.multiply(m0.transpose()));
}

export type Limb = {
  a: number;
  b: number;
  c: number;
  l1: number;
  l2: number;
  /** At rest: the way of each bone, the axis they fold about, from end to end, and where the middle joint points. */
  d1: THREE.Vector3;
  d2: THREE.Vector3;
  h: THREE.Vector3;
  whole: THREE.Vector3;
  pole: THREE.Vector3;
};

export type Hand = {
  /** At rest: along the fingers, and out of its back; from the wrist to the knuckles. */
  x: THREE.Vector3;
  y: THREE.Vector3;
  palm: THREE.Vector3;
};

export type Rig = {
  bone: THREE.Bone[];
  at: Record<string, number>;
  /** -1 for the hips. */
  parent: number[];
  restP: THREE.Vector3[];
  restQ: THREE.Quaternion[];
  Q: THREE.Quaternion[];
  P: THREE.Vector3[];
  legs: Record<Side, Limb>;
  arms: Record<Side, Limb>;
  hands: Record<Side, Hand>;
  armLength: number;
  legLength: number;
  has(name: string): boolean;
  /** Put a joint where its parent carries it. */
  place(i: number): THREE.Vector3;
  /** The bone between two others takes a share of the turn. */
  half(mid: string, a: string, b: string, t?: number): void;
  /** Bend a limb so that it ends at `end`, its middle joint towards `pole`. Sets both turns and all three places. */
  reach(l: Limb, end: THREE.Vector3, pole: THREE.Vector3): void;
  /** Keep only the part of `q` that turns about `axis`, seen from `base`: a twist bone must not bend. */
  untilt(q: THREE.Quaternion, base: THREE.Quaternion, axis: THREE.Vector3): void;
  /** Fingertips, thumbs and whatever else only some bodies have: as they follow from the rest, or as `face` and `grip` say. */
  small(o: Small): void;
  write(): void;
};

/** What the bones that not everybody has are doing. Degrees; 0 is at rest. */
export type Small = {
  /** How far the thumb is closed, left and right: 0 along the hand, 1 over the fingers, below 0 stuck out. */
  thumb: [number, number];
  /** The little finger stays out of the fist: 0..1. */
  pinky: [number, number];
  jaw: number;
  /** Where the eyes go against the head: to his left, and up; and how far shut they are, 0..1. */
  eyeX: number;
  eyeY: number;
  shut: number;
};
export const makeSmall = (): Small => ({ thumb: [0.2, 0.2], pinky: [0, 0], jaw: 0, eyeX: 0, eyeY: 0, shut: 0 });

const v0 = new THREE.Vector3();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();
const v3 = new THREE.Vector3();
const v4 = new THREE.Vector3();
const q0 = new THREE.Quaternion();
const q1 = new THREE.Quaternion();

/** Reads the rig off a model that stands in its rest pose. */
export function createRig(model: THREE.Object3D, what = "the model"): Rig {
  model.updateMatrixWorld(true);
  const byName = new Map<string, THREE.Bone>();
  model.traverse((o) => {
    if ((o as THREE.Bone).isBone && !byName.has(o.name)) byName.set(o.name, o as THREE.Bone);
  });
  const names = [...BONES, ...MORE.filter((n) => byName.has(n))];
  const bone = names.map((n) => {
    const b = byName.get(n);
    if (!b) throw new Error(`dyning: ${what} has no bone ${n}`);
    return b;
  });
  const at = Object.fromEntries(names.map((n, i) => [n, i])) as Record<string, number>;
  const parent = bone.map((b) => bone.indexOf(b.parent as THREE.Bone));
  // The rest pose, in the figure's own space: every turn is measured against it.
  const restQ = bone.map((b) => b.getWorldQuaternion(new THREE.Quaternion()));
  const restP = bone.map((b) => b.getWorldPosition(new THREE.Vector3()));
  const Q = bone.map(() => new THREE.Quaternion());
  const P = restP.map((p) => p.clone());
  const off = bone.map((_, i) => (parent[i] < 0 ? new THREE.Vector3() : restP[i].clone().sub(restP[parent[i]])));
  const place = (i: number): THREE.Vector3 => P[i].copy(off[i]).applyQuaternion(Q[parent[i]]).add(P[parent[i]]);

  /** Two bones and the fold between them. `pole` is where the middle joint points in the rest pose. */
  const limb = (a: string, b: string, c: string, pole: THREE.Vector3): Limb => {
    const d1 = restP[at[b]].clone().sub(restP[at[a]]);
    const d2 = restP[at[c]].clone().sub(restP[at[b]]);
    const l1 = d1.length();
    const l2 = d2.length();
    const whole = restP[at[c]].clone().sub(restP[at[a]]).normalize();
    const p = pole.clone().addScaledVector(whole, -pole.dot(whole)).normalize();
    return { a: at[a], b: at[b], c: at[c], l1, l2, d1: d1.normalize(), d2: d2.normalize(), h: new THREE.Vector3().crossVectors(p, whole), whole, pole: p };
  };
  const legs: Record<Side, Limb> = {
    L: limb("thigh_L", "shin_L", "foot_L", new THREE.Vector3(0, 0, 1)),
    R: limb("thigh_R", "shin_R", "foot_R", new THREE.Vector3(0, 0, 1)),
  };
  const arms: Record<Side, Limb> = {
    L: limb("upperarm_L", "forearm_L", "hand_L", new THREE.Vector3(0, 0, -1)),
    R: limb("upperarm_R", "forearm_R", "hand_R", new THREE.Vector3(0, 0, -1)),
  };
  const handRest = (s: Side): Hand => {
    const x = restP[at[`fingers_${s}`]].clone().sub(restP[at[`hand_${s}`]]).normalize();
    const thumb = new THREE.Vector3(0, 0, 1).addScaledVector(x, -x.z).normalize();
    const y = new THREE.Vector3().crossVectors(thumb, x).normalize();
    // Up and outwards on both sides: the back of the hand, not the palm.
    if (y.y < 0) y.negate();
    return { x, y, palm: restP[at[`fingers_${s}`]].clone().sub(restP[at[`hand_${s}`]]) };
  };
  const hands: Record<Side, Hand> = { L: handRest("L"), R: handRest("R") };

  function reach(l: Limb, end: THREE.Vector3, pole: THREE.Vector3): void {
    const a = P[l.a];
    v0.subVectors(end, a);
    const far = l.l1 + l.l2;
    const d = clamp(v0.length(), Math.abs(l.l1 - l.l2) + 1e-4, far - 1e-6);
    if (v0.lengthSq() < 1e-10) v0.set(0, -1, 0);
    v0.normalize();
    v1.copy(pole).addScaledVector(v0, -pole.dot(v0));
    if (v1.lengthSq() < 1e-6) v1.set(v0.y, v0.z, v0.x).addScaledVector(v0, -(v0.y * v0.x + v0.z * v0.y + v0.x * v0.z));
    v1.normalize();
    const x = (l.l1 * l.l1 - l.l2 * l.l2 + d * d) / (2 * d);
    const h = Math.sqrt(Math.max(0, l.l1 * l.l1 - x * x));
    // The fold's own axis is the same for both bones: they share a plane.
    v2.crossVectors(v1, v0);
    v3.copy(v0).multiplyScalar(x).addScaledVector(v1, h);
    turnTo(Q[l.a], l.d1, l.h, v3, v2);
    P[l.b].copy(a).add(v3);
    v4.copy(v0).multiplyScalar(d).sub(v3);
    turnTo(Q[l.b], l.d2, l.h, v4, v2);
    P[l.c].copy(P[l.b]).addScaledVector(v4.normalize(), l.l2);
  }

  const half = (mid: string, a: string, b: string, t = 0.5): void => {
    Q[at[mid]].slerpQuaternions(Q[at[a]], Q[at[b]], t);
  };

  function untilt(q: THREE.Quaternion, base: THREE.Quaternion, axis: THREE.Vector3): void {
    q1.copy(base).invert().multiply(q);
    const d = q1.x * axis.x + q1.y * axis.y + q1.z * axis.z;
    q1.set(axis.x * d, axis.y * d, axis.z * d, q1.w);
    if (q1.lengthSq() < 1e-8) q1.identity();
    q1.normalize();
    q.copy(base).multiply(q1);
  }

  /** The way fingers fold, for each hand, and the way its thumb does. */
  const fold = SIDES.map((s) => new THREE.Vector3().crossVectors(hands[s].x, hands[s].y).normalize());
  const thumbs = SIDES.map((s) => {
    const i = at[`thumb_${s}`];
    if (i === undefined) return null;
    // Across the palm, towards the root of the little finger.
    const along = restP[i].clone().sub(restP[at[`hand_${s}`]]).normalize();
    const over = hands[s].y.clone().negate().addScaledVector(fold[SIDES.indexOf(s)], 0.35);
    return new THREE.Vector3().crossVectors(along, over).normalize();
  });
  const shutBy = SIDES.map((s) => {
    const i = at[`lid_${s}`];
    const v = i === undefined ? 0 : Number((bone[i].userData as { shut?: number }).shut);
    return Number.isFinite(v) && v !== 0 ? v : 38;
  });
  const extra = names.slice(BONES.length);

  function small(o: Small): void {
    if (!extra.length) return;
    for (const n of extra) {
      const i = at[n];
      Q[i].copy(Q[parent[i]]);
    }
    SIDES.forEach((s, k) => {
      const tips = at[`fingertips_${s}`];
      const fingers = at[`fingers_${s}`];
      const hand = at[`hand_${s}`];
      if (tips !== undefined) {
        // The second joint goes a little further than the first.
        q0.copy(Q[hand]).invert().multiply(Q[fingers]);
        const curl = 2 * Math.atan2(q0.x * fold[k].x + q0.y * fold[k].y + q0.z * fold[k].z, q0.w);
        Q[tips].copy(Q[fingers]).multiply(q0.setFromAxisAngle(fold[k], clamp(curl * 1.15, -95 * DEG, 0)));
      }
      const pinky = at[`pinky_${s}`];
      if (pinky !== undefined) Q[pinky].slerpQuaternions(Q[fingers], Q[hand], clamp(o.pinky[k], 0, 1));
      const th = thumbs[k];
      if (th) Q[at[`thumb_${s}`]].copy(Q[hand]).multiply(q0.setFromAxisAngle(th, o.thumb[k] * 48 * DEG));
      const eye = at[`eye_${s}`];
      if (eye !== undefined) Q[eye].copy(Q[at.head]).multiply(q0.setFromAxisAngle(Y, o.eyeX * DEG)).multiply(q1.setFromAxisAngle(X, -o.eyeY * DEG));
      const lid = at[`lid_${s}`];
      if (lid !== undefined) Q[lid].copy(Q[at.head]).multiply(q0.setFromAxisAngle(X, mix(-o.eyeY * 0.35, shutBy[k], clamp(o.shut, 0, 1)) * DEG));
    });
    if (at.jaw !== undefined) Q[at.jaw].copy(Q[at.head]).multiply(q0.setFromAxisAngle(X, o.jaw * DEG));
  }

  function write(): void {
    for (let i = 0; i < bone.length; i++) {
      const b = bone[i];
      const p = parent[i];
      q1.copy(Q[i]).multiply(restQ[i]);
      if (p < 0) {
        b.quaternion.copy(q1).normalize();
        b.position.copy(P[i]);
      } else {
        q0.copy(Q[p]).multiply(restQ[p]).invert();
        b.quaternion.copy(q0.multiply(q1)).normalize();
      }
    }
  }

  return {
    bone, at, parent, restP, restQ, Q, P, legs, arms, hands,
    armLength: arms.L.l1 + arms.L.l2,
    legLength: legs.L.l1 + legs.L.l2,
    has: (n) => at[n] !== undefined,
    place, half, reach, untilt, small, write,
  };
}
