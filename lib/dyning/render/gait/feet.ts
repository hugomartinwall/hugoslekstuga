/**
 * His feet, and what is under them.
 *
 * The clips say how a foot moves over a floor that is flat and goes past at an
 * even speed. The island is neither. So a foot that comes down is nailed to the
 * place in the world where it came down, and what the clip says is only how it
 * rolls there: over the heel, flat, over the ball. When it is let go it flies to
 * where the ground will be when it comes down again, up early for a step up and
 * down late for a step down. Standing, both are nailed, and one is lifted and set
 * down again when the rest of him has turned or drifted too far away from it.
 */
import * as THREE from "three";
import { makeTouch, type Touch } from "../../land/solid";
import { Follow } from "./soft";
import { Going, Number1 } from "./settle";
import { SIDES, Y, clamp, mix, smooth, type Rig } from "./rig";

/** The highest thing one can stand on at x, z, from y down to y - drop. */
export type Ground = (x: number, y: number, z: number, drop: number, out: Touch) => boolean;

/** `stride`: by the clock of his strides. `stand`: both stay where they are. `glide`: he slides on them, flat on whatever is there. `free`: as the clip has them. */
export type Footing = "stride" | "stand" | "glide" | "free";

export type Step = {
  how: Footing;
  /** Where the figure's own nought is in the world, and which way he faces. */
  origin: THREE.Vector3;
  yaw: number;
  turn: number;
  /** Which way he goes, how fast, how far a whole stride takes him, and where in it he is. */
  way: THREE.Vector3;
  speed: number;
  metres: number;
  phase: number;
  duty: number;
  /** Where the left ball comes down, in his own space (the right one is its mirror image). */
  touch: THREE.Vector3;
  /** Rise over run of the ground the way he goes: for when there is nobody to ask. */
  slope: number;
  /** Not through the floor, even when free. */
  floor: boolean;
  /** Nor through this, when it lies on something that is no floor: how high in the world. */
  deck: number | null;
};

/** Nearer than this, m, a foot goes to its new place by itself; from further off the whole leg swings there. */
const NEAR = 0.3;

const touch = makeTouch();
const v0 = new THREE.Vector3();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();
const q0 = new THREE.Quaternion();
const q1 = new THREE.Quaternion();
const n0 = new THREE.Vector3();

class Foot {
  /** What comes out: the ankle in the world, and how foot and toes are turned. */
  readonly at = new THREE.Vector3();
  readonly q = new THREE.Quaternion();
  readonly toe = new THREE.Quaternion();
  planted = false;
  /** The place under the ball where it stands, and which way it points. */
  readonly base = new THREE.Vector3();
  yaw = 0;
  /** It was let go too early: it stays up until its time comes round again. */
  skipped = false;
  /** 0..1 through a step that no stride asked for, or -1. */
  stepping = -1;
  stepFor = 0.24;
  readonly from = new THREE.Vector3();
  fromYaw = 0;
  /** The level it left, and how far over the slope he runs on it is on its way to the next. */
  left = 0;
  readonly level = new Follow();
  /** The height of that slope where the foot is. */
  plane = 0;
  readonly raise = new Follow();
  readonly nx = new Follow();
  readonly nz = new Follow();
  readonly go = new Going(0.12, 160);
  readonly spin = new Number1(true, 0.4, 300);
  how: Footing | null = null;
  /** From this frame on it is somewhere else altogether: that is for the joints of the leg to settle, not for a foot flying through the room. */
  taken = false;
  /** The leg could not reach it any longer: from the next step on it is in the air. */
  loosed = false;
  /** 0..1: it is down and turns all the same. */
  pivot = 0;
  /** What it must not go under while it is in the air, or -Infinity. */
  floor = -Infinity;
  readonly hop = new Follow();
  constructor(
    readonly heel: THREE.Vector3,
    readonly ball: THREE.Vector3,
    readonly ahead: THREE.Vector3,
    readonly long: number,
  ) {}
}

export type Feet = {
  readonly foot: readonly [Foot, Foot];
  /** The rig's thighs, shins, feet and toes stand as the clip has them (and the lean has not yet moved them). Works out where the feet really go. */
  step(s: Step, dt: number): void;
  /** Where the ankle of a foot that is free ended up, in the world: from there it goes on when it is needed. */
  seen(i: number, ankle: THREE.Vector3, dt: number): void;
  /** It cannot be reached any longer: it is let go, a little before its time. */
  release(i: number): void;
  /** How much lower than the figure's nought the lowest foot is that carries him, m (0 or less). */
  readonly low: number;
  /** His feet are here now, as somebody else had them. */
  from(rig: Rig, origin: THREE.Vector3): void;
  forget(): void;
};

export function createFeet(rig: Rig, ground: () => Ground | null, lift: () => number): Feet {
  const { at, restP, Q, P } = rig;
  const foot = SIDES.map((s) => {
    const ankle = restP[at[`foot_${s}`]];
    const toe = restP[at[`toe_${s}`]];
    const heel = new THREE.Vector3(0, -ankle.y, -0.045);
    const ball = new THREE.Vector3(toe.x - ankle.x, -ankle.y, toe.z - ankle.z);
    const ahead = ball.clone().sub(heel).setY(0);
    const long = ahead.length();
    return new Foot(heel, ball, ahead.normalize(), long);
  }) as unknown as readonly [Foot, Foot];
  let low = 0;
  const soleAt = { v: 0 };

  /** The height there: asked, or else the plane he walks on. */
  function level(s: Step, x: number, z: number, y: number, n: THREE.Vector3 | null): number {
    const g = ground();
    if (g && g(x, y + 0.5, z, 1.25, touch)) {
      n?.set(touch.n[0], touch.n[1], touch.n[2]);
      return touch.p[1];
    }
    if (n) {
      n.set(-s.slope * s.way.x, 1, -s.slope * s.way.z).normalize();
    }
    // Nothing there: a foot over the edge hangs about where the other one stands.
    return g ? s.origin.y - 0.04 : s.origin.y + s.slope * ((x - s.origin.x) * s.way.x + (z - s.origin.z) * s.way.z);
  }

  /** The ankle for a foot that is turned like q and stands at `base` on its ball, or on its heel when the toes are up. */
  function over(f: Foot, base: THREE.Vector3, q: THREE.Quaternion, out: THREE.Vector3): THREE.Vector3 {
    v2.copy(f.ahead).applyQuaternion(q);
    const flat = Math.hypot(v2.x, v2.z) || 1;
    const tip = Math.atan2(-v2.y, flat);
    // Seen against the ground it lies on, not against the horizon.
    const lean = Math.atan2(-(n0.x * v2.x + n0.z * v2.z) / flat, n0.y);
    if (tip + lean >= -0.02) return out.copy(f.ball).applyQuaternion(q).negate().add(base).addScaledVector(n0, soleAt.v);
    out.copy(f.heel).applyQuaternion(q).negate().add(base);
    out.x -= (v2.x / flat) * f.long * Math.cos(lean);
    out.z -= (v2.z / flat) * f.long * Math.cos(lean);
    out.y -= Math.sin(lean) * f.long;
    return out.addScaledVector(n0, soleAt.v);
  }

  /** The place under the ball of a foot that is turned like q and has its ankle at `ankle`; on its heel, where the ball will come down. Writes over `ankle`. */
  function under(f: Foot, q: THREE.Quaternion, ankle: THREE.Vector3): THREE.Vector3 {
    v2.copy(f.ahead).applyQuaternion(q);
    const flat = Math.hypot(v2.x, v2.z) || 1;
    if (Math.atan2(-v2.y, flat) >= -0.03) return ankle.add(v2.copy(f.ball).applyQuaternion(q));
    const x = (v2.x / flat) * f.long;
    const z = (v2.z / flat) * f.long;
    ankle.add(v2.copy(f.heel).applyQuaternion(q));
    ankle.x += x;
    ankle.z += z;
    return ankle;
  }

  function step(s: Step, dt: number): void {
    soleAt.v = lift();
    low = 0;
    for (let i = 0; i < 2; i++) {
      const f = foot[i];
      const side = SIDES[i];
      const a = P[at[`foot_${side}`]];
      const qa = Q[at[`foot_${side}`]];
      const other = foot[1 - i];
      const fresh = f.how === null;
      let cut = (f.how !== s.how && !fresh) || f.loosed;
      f.loosed = false;
      const was = f.how;
      f.how = s.how;
      f.taken = false;
      v0.copy(f.ahead).applyQuaternion(qa);
      const yawA = Math.atan2(v0.x, v0.z);
      const r = s.phase - 0.5 * i - Math.floor(s.phase - 0.5 * i);
      /** Under the ball (or as it would be, were the heel's toes down), in the world: as the clip has it. */
      const spot = under(f, qa, v1.copy(a).add(s.origin));
      const sx = spot.x;
      const sz = spot.z;
      let dyaw = 0;
      let land = false;
      f.pivot = 0;
      if (s.how === "stand") {
        f.skipped = false;
        const off = f.planted ? Math.hypot(sx - f.base.x, sz - f.base.z) : 1;
        const round = f.planted ? Math.abs(near(yawA - f.yaw)) : 0;
        if (f.stepping < 0) {
          if (!f.planted && was === "free" && far(f, qa, sx, level(s, sx, sz, s.origin.y, n0), sz)) {
            // Out of a roll, off a wall: it is nowhere near.
            f.base.set(sx, level(s, sx, sz, s.origin.y, n0), sz);
            f.yaw = yawA;
            f.planted = land = f.taken = true;
          } else if (!f.planted) {
            // He has come to a stop on the other foot.
            f.stepping = 0;
            f.stepFor = was === "free" ? 0.12 : 0.2;
            f.from.copy(f.ball).applyQuaternion(f.q).add(f.at);
            f.fromYaw = yawA + f.spin.out;
            if (fresh) f.stepping = 2;
            cut = true;
          } else if ((off > 0.1 || round > 0.5) && other.planted && other.stepping < 0) {
            // The one that is further from where it belongs goes first.
            if (round + off * 4 >= Math.abs(near(other.yaw - s.yaw)) - 0.45) {
              f.stepping = 0;
              f.stepFor = clamp(0.3 - 0.05 * Math.abs(s.turn) - 0.1 * off, 0.13, 0.3);
              f.from.copy(f.base);
              f.fromYaw = f.yaw;
              f.planted = false;
            }
          }
        }
        if (f.stepping >= 0) {
          f.stepping += dt / f.stepFor;
          const t = Math.min(1, f.stepping);
          // Where it will have to be when it is there: he goes on turning.
          const ahead = clamp(s.turn * f.stepFor * (1 - t) * 0.6, -0.7, 0.7);
          const c = Math.cos(ahead);
          const n = Math.sin(ahead);
          const dx = sx - s.origin.x;
          const dz = sz - s.origin.z;
          const tx = s.origin.x + dx * c + dz * n;
          const tz = s.origin.z + dz * c - dx * n;
          const e = smooth(0, 1, t);
          const g = level(s, tx, tz, s.origin.y, n0);
          f.floor = Math.min(g, f.from.y);
          f.nx.to(n0.x, 20, dt);
          f.nz.to(n0.z, 20, dt);
          if (t >= 1) {
            f.stepping = -1;
            f.planted = true;
            f.base.set(tx, g, tz);
            f.yaw = yawA + near(ahead);
            land = true;
          } else {
            const dist = Math.hypot(tx - f.from.x, tz - f.from.z);
            const y = mix(f.from.y, g, e) + (0.035 + 0.12 * Math.min(0.5, dist)) * 4 * t * (1 - t);
            f.base.set(mix(f.from.x, tx, e), y, mix(f.from.z, tz, e));
            f.yaw = f.fromYaw + near(yawA + ahead - f.fromYaw) * e;
          }
        }
        if (f.planted) {
          // The other one is still in the air and he is round already: it turns with him.
          const t = near(f.yaw - yawA);
          f.pivot = smooth(0.5, 0.8, Math.abs(t));
          f.yaw = yawA + clamp(t, -0.9, 0.9);
        }
        dyaw = near(f.yaw - yawA);
      } else if (s.how === "stride") {
        const on = r < s.duty;
        f.stepping = -1;
        f.plane = s.origin.y + s.slope * ((sx - s.origin.x) * s.way.x + (sz - s.origin.z) * s.way.z);
        if (was !== "stride") {
          // Out of the air or off a wall: where it left the ground last is long ago.
          f.left = f.plane;
          f.level.x = f.level.v = 0;
        }
        if (!on) f.skipped = false;
        if (on && !f.planted && !f.skipped) {
          f.planted = true;
          land = !fresh;
          cut = true;
          // It stops where it is seen to be, and half a frame further on: nothing slides into place.
          f.taken = was === "free" && far(f, qa, sx, level(s, sx, sz, s.origin.y, n0), sz);
          if (fresh || f.taken) f.base.set(sx, 0, sz);
          else f.base.copy(under(f, f.q, v1.copy(f.go.out).addScaledVector(f.go.v, dt * 0.5)));
          f.base.y = level(s, f.base.x, f.base.z, s.origin.y, n0);
          f.yaw = yawA + (fresh || f.taken ? 0 : f.spin.out);
          f.left = f.base.y;
        }
        if (f.planted) {
          const dx = f.base.x - sx;
          const dz = f.base.z - sz;
          const d = Math.hypot(dx, dz);
          // Down a steep hill he takes it up sooner: what is behind him there is as high as his knees.
          const most = (0.26 + 0.02 * s.speed) * (1 - 0.45 * smooth(0.3, 0.9, -s.slope));
          if (!on || (d > most && r > 0.3 * s.duty) || d > 0.5) {
            f.planted = false;
            f.skipped = on;
            f.left = f.base.y;
            f.level.x = f.base.y - f.plane;
            f.level.v = 0;
            cut = true;
          } else {
            // Round a bend he turns on the ball of it.
            const t = near(f.yaw - yawA);
            f.pivot = smooth(0.45, 0.7, Math.abs(t));
            f.yaw = yawA + clamp(t, -0.75, 0.75);
            dyaw = near(f.yaw - yawA);
          }
        }
        if (!f.planted) {
          const rest = f.skipped ? 0.35 : (1 - r) / Math.max(0.2, 1 - s.duty);
          const go = (1 - r) * s.metres;
          const c = Math.cos(s.yaw);
          const n = Math.sin(s.yaw);
          const lx = (i ? -1 : 1) * s.touch.x;
          const x = s.origin.x + s.way.x * go + lx * c + s.touch.z * n;
          const z = s.origin.z + s.way.z * go + s.touch.z * c - lx * n;
          const g = f.skipped ? level(s, sx, sz, s.origin.y, n0) : level(s, x, z, s.origin.y + s.slope * go, n0);
          const k = g > f.left ? 1 - smooth(0.45, 1, rest) : 1 - smooth(0, 0.6, rest);
          // Never far from the slope he is on, whatever it left and wherever it is going: he goes down with it, and so does his foot.
          f.level.to(clamp(mix(f.left, g, k) - f.plane, -0.25, 0.25), 45, dt);
          f.nx.to(n0.x, 12, dt);
          f.nz.to(n0.z, 12, dt);
        }
      } else if (s.how === "glide") {
        f.stepping = -1;
        f.skipped = false;
        const y = level(s, sx, sz, s.origin.y + s.slope * ((sx - s.origin.x) * s.way.x + (sz - s.origin.z) * s.way.z), n0);
        f.taken = was === "free" && far(f, qa, sx, y, sz);
        f.planted = true;
        f.base.set(sx, y, sz);
        f.yaw = yawA;
        plantN[i].copy(n0);
      } else {
        f.planted = false;
        f.skipped = false;
        f.stepping = -1;
        f.nx.x = f.nx.v = f.nz.x = f.nz.v = 0;
        f.taken = cut;
      }
      if (f.planted) {
        // It lies on what it came down on.
        const most = s.how === "glide" ? 1.3 : 0.6;
        f.nx.to(clamp(plantN[i].x / Math.max(0.5, plantN[i].y), -most, most), 26, dt);
        f.nz.to(clamp(plantN[i].z / Math.max(0.5, plantN[i].y), -most, most), 26, dt);
        if (land || fresh) plantN[i].copy(n0);
        if (s.how !== "glide") low = Math.min(low, f.base.y - s.origin.y);
      }
      // ---- how it is turned
      if (f.taken || land || s.how === "free") f.spin.from(dyaw);
      const turned = f.spin.to(dyaw, dt, s.how === "stride" ? 0.16 : 0.12, cut && !f.taken);
      q0.setFromAxisAngle(Y, turned);
      n0.set(f.nx.x, 1, f.nz.x).normalize();
      q1.setFromUnitVectors(Y, n0);
      q1.multiply(q0);
      f.q.copy(q1).multiply(qa);
      f.toe.copy(q1).multiply(Q[at[`toe_${side}`]]);
      // ---- and where it is
      if (s.how === "stand" || f.planted) {
        // In a step that is not a stride's: up on the ball first, then down on it.
        if (f.stepping >= 0 && f.stepping < 1) {
          const t = f.stepping;
          v2.set(1, 0, 0).applyAxisAngle(Y, f.yaw);
          f.q.premultiply(q0.setFromAxisAngle(v2, 0.42 * Math.sin(Math.PI * Math.min(1, t * 1.25)) * (1 - t)));
        }
        over(f, f.base, f.q, v0);
      } else if (s.how === "stride") {
        v0.set(a.x + s.origin.x, f.plane + f.level.x + a.y + soleAt.v, a.z + s.origin.z);
        v0.y += 0.05 * f.hop.to(f.skipped ? 1 : 0, 24, dt);
        clear(s, f, v0, dt);
        const steep = smooth(0.25, 0.4, Math.abs(s.slope));
        if (steep > 0) {
          // On a hill his heel would come up behind him to where his hips are: nobody's does.
          const from = P[at.hips].y + s.origin.y - 0.3;
          if (v0.y > from) v0.y = mix(v0.y, from + 0.16 * Math.tanh((v0.y - from) / 0.16), steep);
        }
      } else {
        v0.copy(a).add(s.origin);
        if (s.floor || s.deck !== null) clear(s, f, v0, dt);
        else f.raise.to(0, 20, dt);
        f.at.copy(v0);
        continue;
      }
      if (!f.taken && was === "free" && v0.distanceTo(f.go.out) > NEAR) f.taken = true;
      if (f.taken) {
        f.go.from(v0, null);
        f.at.copy(v0);
        continue;
      }
      if (land && s.how === "stride") {
        // Down is down: along the ground it stands from now on, and what it was still over it goes quickly.
        const over = f.go.out.y + f.go.v.y * dt * 0.5 - v0.y;
        f.go.land(v0, clamp(over, 0, 0.3), 0.06);
        f.raise.x = f.raise.v = 0;
        f.at.copy(f.go.out);
        continue;
      }
      if (f.planted) {
        f.floor = -Infinity;
        // What it was lifted over lies behind it.
        f.raise.x = f.raise.v = 0;
      }
      const seconds = land ? 0.07 : s.how === "stride" ? clamp((0.62 * (1 - s.duty) * s.metres) / Math.max(0.5, s.speed), 0.09, 0.24) : 0.16;
      f.at.copy(f.go.to(v0, dt, seconds, cut || land));
      if (land) f.go.stop();
      else if (!f.planted) {
        // However it hurries: not into the ground.
        const under_ = Math.min(v1.copy(f.ball).applyQuaternion(f.q).y, v2.copy(f.heel).applyQuaternion(f.q).y) - soleAt.v;
        f.at.y += clamp(f.floor - (f.at.y + under_), 0, 0.05);
      }
    }
  }
  /** Is what is under the ball of it further from there than a foot goes by itself? */
  function far(f: Foot, q: THREE.Quaternion, x: number, y: number, z: number): boolean {
    v2.copy(f.ball).applyQuaternion(q).add(f.go.out);
    return Math.hypot(v2.x - x, v2.y - y, v2.z - z) > NEAR;
  }
  const plantN = [new THREE.Vector3(0, 1, 0), new THREE.Vector3(0, 1, 0)];

  /** Up, if something is in the way of it. */
  function clear(s: Step, f: Foot, ankle: THREE.Vector3, dt: number): void {
    v2.copy(f.ball).applyQuaternion(f.q);
    const by = Math.min(v2.y, v1.copy(f.heel).applyQuaternion(f.q).y) - soleAt.v;
    let need = 0;
    const g = s.floor || s.how === "stride" ? ground() : null;
    f.floor = -Infinity;
    if (g && g(ankle.x + v2.x, ankle.y + 0.42, ankle.z + v2.z, 1.1, touch)) {
      f.floor = touch.p[1];
      need = Math.max(0, touch.p[1] + 0.012 - (ankle.y + by));
    }
    if (g && s.how === "stride") {
      // And over what it will be at in a moment: a step of a stair comes at him with ten metres a second.
      const x = ankle.x + v2.x + clamp(f.go.v.x, -14, 14) * 0.055;
      const z = ankle.z + v2.z + clamp(f.go.v.z, -14, 14) * 0.055;
      if (g(x, ankle.y + 0.42, z, 1.1, touch)) need = Math.max(need, touch.p[1] + 0.012 - (ankle.y + by));
    }
    if (s.deck !== null) need = Math.max(need, s.deck - (ankle.y + by));
    f.raise.to(Math.min(0.45, need), need > f.raise.x ? 60 : 16, dt);
    ankle.y += f.raise.x;
  }

  return {
    foot,
    step,
    seen(i, ankle, dt) {
      foot[i].go.follow(ankle, dt);
    },
    release(i) {
      const f = foot[i];
      f.planted = false;
      f.skipped = f.loosed = true;
      f.left = f.base.y;
      f.level.x = f.base.y - f.plane;
      f.level.v = 0;
    },
    get low() {
      return low;
    },
    from(r, origin) {
      SIDES.forEach((s, i) => {
        const f = foot[i];
        f.planted = f.skipped = false;
        f.stepping = -1;
        f.how = "free";
        f.at.copy(r.P[at[`foot_${s}`]]).add(origin);
        f.go.from(f.at, null);
        f.q.copy(r.Q[at[`foot_${s}`]]);
        f.spin.from(0);
        f.nx.x = f.nx.v = f.nz.x = f.nz.v = f.raise.x = f.raise.v = f.hop.x = f.hop.v = 0;
        f.loosed = false;
        f.left = f.plane = origin.y;
        f.level.x = f.level.v = 0;
      });
    },
    forget() {
      for (const f of foot) {
        f.how = null;
        f.planted = f.skipped = false;
        f.stepping = -1;
        f.go.forget();
        f.spin.forget();
        f.nx.x = f.nx.v = f.nz.x = f.nz.v = f.raise.x = f.raise.v = f.hop.x = f.hop.v = 0;
        f.loosed = false;
      }
    },
  };
}

const near = (a: number): number => a - Math.PI * 2 * Math.round(a / (Math.PI * 2));
