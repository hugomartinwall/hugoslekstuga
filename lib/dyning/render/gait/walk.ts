/**
 * How he moves on land and in the water, from what the walker says about him
 * (types.ts, WalkPose) and nothing else.
 *
 * Once a frame, in this order:
 *   what he does    a mix of clips (clips.ts), played by how far he got and not
 *                   by a clock, so that his legs never run away from him
 *   settle          a change of mind is a difference that dies away (settle.ts)
 *   what is alive   he leans into what pulls at him, goes down in his knees when
 *                   he lands, breathes, looks at things
 *   feet            nailed to what is under them (feet.ts); the hips come down as
 *                   far as the lower one needs
 *   hands           where they hold on (WalkPose.grip), or where the clip has them
 *
 * Space: the figure's nought is where his feet are said to be, `origin` in the
 * world; its axes are the world's. So rig.Q and rig.P are the world but for
 * that one shift.
 */
import * as THREE from "three";
import { strideAt } from "../../content/legs";
import type { LooseBoard, V3, WalkPose } from "../../types";
import { JOINTS, KEPT, Mix, UP, maskOf, type Clip, type Moves } from "./clips";
import { createFeet, type Feet, type Footing, type Ground, type Step } from "./feet";
import { Follow } from "./soft";
import { Going, Number1, Turning } from "./settle";
import { DEG, SIDES, TURN, X, Y, Z, clamp, makeSmall, mix, num, smooth, turnTo, type Limb, type Rig, type Side } from "./rig";

export type Man = { pos: V3; vel: V3; yaw: number; pose: WalkPose };

/** What an arm is asked to do by somebody else: hold a board. */
export type Reach = { wrist: THREE.Vector3; hand: THREE.Quaternion; elbow: THREE.Vector3; share: number; curl: number };

export type Walk = {
  /** Where the group belongs: rig.P is told from here. */
  readonly origin: THREE.Vector3;
  readonly yaw: number;
  readonly feet: Feet;
  /**
   * Turns and places of every bone that is his own (what hangs on him comes after
   * that). `hold`: asked once his trunk stands where it stands, for each hand.
   * `board`: where it is, for when he gets on it or off.
   */
  update(dt: number, man: Man, hold: ((side: Side) => Reach | null) | null, board: LooseBoard | null): void;
  /** He was somebody else's until now, and stood like this (rig.Q and rig.P round `origin`): goes on from there. */
  from(origin: THREE.Vector3, yaw: number, spin: ((name: string) => THREE.Vector3) | null): void;
  /** Forget everything: the next frame is the first. */
  forget(): void;
};

/** How the water lies to his feet when he swims: sim/walk/water.ts hangs him this far under it. */
export const FLOATS = 1.25;
/** Up to so high he steps up on to a thing, m; over that he pulls himself up. */
const LOW = 1.35;
/** As low as his hips go over the ground on his own two feet, m. */
const SITS = 0.36;
/** The deck over the board's own nought, m, where he stands on it. */
const DECK = 0.06;
/** The quickest any joint of an arm or a leg turns, radians a second: a sprinter's knee does 1300 degrees. */
const QUICK = 1440 * DEG;
const QUICK_ARM = 1150 * DEG;
/** And his trunk and his head. */
const TURNS = 1150 * DEG;

/** The ways on to the board and off it (sim/roam.ts carries him over). */
type Passing = "run" | "climb" | "sand" | "deep" | "up" | "";

type Air = { clip: Clip; v0: number; mirror: boolean };

const vA = new THREE.Vector3();
const vB = new THREE.Vector3();
const vC = new THREE.Vector3();
const vD = new THREE.Vector3();
const qA = new THREE.Quaternion();
const qB = new THREE.Quaternion();
const qC = new THREE.Quaternion();
const qD = new THREE.Quaternion();

export function createWalk(rig: Rig, moves: Moves, opts: { calm: () => boolean; ground: () => Ground | null; lift: () => number }): Walk {
  const { at, restP, Q, P, place, half, reach, untilt, legs, arms, hands, armLength } = rig;
  const size = rig.legLength / moves.leg;
  const feet = createFeet(rig, opts.ground, opts.lift);
  const ids = KEPT.map((n) => at[n]);
  const clip = (n: string): Clip => moves.get(n);

  const joint = KEPT.map(() => new Turning());
  /**
   * Arms and legs settle once more, at the very end: what they hold on to and
   * stand on is not in the clips, and changes its mind on its own.
   */
  const chains = SIDES.map((s) => ({
    arm: [`clavicle_${s}`, `upperarm_${s}`, `forearm_${s}`, `hand_${s}`].map((n) => at[n]),
    leg: ["hips", `thigh_${s}`, `shin_${s}`, `foot_${s}`, `toe_${s}`].map((n) => at[n]),
    // The middle joint is a hinge and is told as one number: it cannot give way to the side, nor backwards.
    armTurns: [new Turning(), new Turning(), new Turning()],
    armFold: new Number1(false, 0.4, 520),
    legTurns: [new Turning(), new Turning(), new Turning(), new Turning()],
    legFold: new Number1(false, 0.4, 520),
    /** How each of them was shown last. */
    armWas: [0, 1, 2].map(() => new THREE.Quaternion()),
    legWas: [0, 1, 2, 3].map(() => new THREE.Quaternion()),
    known: false,
  }));
  const raws = [new THREE.Quaternion(), new THREE.Quaternion(), new THREE.Quaternion(), new THREE.Quaternion()];
  /** How far a limb is folded in the rest pose, radians: that far the other way it is straight. */
  const bentArm = arms.L.d1.angleTo(arms.L.d2);
  const bentLeg = legs.L.d1.angleTo(legs.L.d2);
  const foldOf = (l: Limb, q: THREE.Quaternion): number => 2 * Math.atan2((q.w < 0 ? -1 : 1) * (q.x * l.h.x + q.y * l.h.y + q.z * l.h.z), Math.abs(q.w));
  const local = KEPT.map(() => new THREE.Quaternion());
  const hip = new Going(0.1, 160);
  const spot = new Going(0.16, 260);
  const facing = new Number1(true, 0.22, 320);
  const base = new Mix();
  const other = new Mix();
  const h = new THREE.Vector3();
  const small = makeSmall();
  const origin = new THREE.Vector3();
  const step: Step = { how: "stand", origin, yaw: 0, turn: 0, way: new THREE.Vector3(0, 0, 1), speed: 0, metres: 1, phase: 0, duty: 1, touch: new THREE.Vector3(0.1, 0, 0.3), slope: 0, floor: false, deck: null };

  // ---- the gaits, and where in each the left ball comes down
  const GAITS = ["stroll", "walk", "brisk", "jog", "run", "fast", "sprint"].map((n) => clip(n));
  const down = GAITS.map((c) => {
    base.clear();
    base.add(c, 0, 1);
    base.end();
    lay(base, 0);
    skeleton();
    const q = Q[at.foot_L];
    const heel = new THREE.Vector3(0, -restP[at.foot_L].y, -0.045).applyQuaternion(q);
    const toe = restP[at.toe_L];
    const ahead = vA.set(toe.x - restP[at.foot_L].x, 0, toe.z - restP[at.foot_L].z).applyQuaternion(q).setY(0).normalize();
    const long = Math.hypot(toe.x - restP[at.foot_L].x, toe.z - restP[at.foot_L].z + 0.045);
    return heel.add(P[at.foot_L]).addScaledVector(ahead, long);
  });

  let alive = false;
  let kind = "";
  let clock = 0;
  let stood = 0;
  let since = 0;
  let air: Air | null = null;
  let rise0 = 0;
  let wasPhase = 0;
  const pace = new Follow();
  const lags = new THREE.Vector3();
  const leanX = new Follow();
  const leanZ = new Follow();
  const dip = { x: 0, v: 0, shock: 0 };
  const sag = new Follow();
  const crouch = new Follow();
  const fours = new Follow();
  const weary = new Follow();
  const lookA = new Follow();
  const lookE = new Follow();
  const lookOn = new Follow();
  const breath = { at: 0, rate: 0.27 };
  const sideways = new Follow();
  const pitch = new Follow();
  const hangX = new Follow();
  const hangZ = new Follow();
  const curl = [new Follow(), new Follow()];
  const thumb = [new Follow(), new Follow()];
  const grip = [new Going(0.12, 200), new Going(0.12, 200)];
  const holds = [0, 0];
  const letGo = [false, false];
  const busy = new Follow();
  let lastGesture = "";
  let stroke = "tread";
  let blinkAt = 2;
  let moveWas = "";
  let kWas = 0;
  let passing: Passing = "";
  /** How much of his weight is on his hands, flat on the board, and where they are. */
  let pressing = 0;
  const pressed = SIDES.map((): Reach => ({ wrist: new THREE.Vector3(), hand: new THREE.Quaternion(), elbow: new THREE.Vector3(), share: 0, curl: 4 }));
  const boardP = new THREE.Vector3();
  const boardX = new THREE.Vector3();
  const boardZ = new THREE.Vector3();
  let towards = 0;
  const idleMix = [1, 0, 0];

  // ------------------------------------------------------------- bones

  /** The mix as it is, without anything settling: for reading things off a clip. */
  function lay(m: Mix, yaw: number): void {
    qA.setFromAxisAngle(Y, yaw);
    for (let j = 0; j < JOINTS; j++) {
      const o = j * 4;
      qB.set(m.q[o], m.q[o + 1], m.q[o + 2], m.q[o + 3]);
      Q[ids[j]].copy(UP[j] < 0 ? qA : Q[ids[UP[j]]]).multiply(qB);
    }
    P[at.hips].set(m.h[0] * size, m.h[1] * size, m.h[2] * size).applyQuaternion(qA);
  }
  /** Every joint where its bone carries it. */
  function skeleton(): void {
    half("spine", "hips", "chest", 0.52);
    half("neck", "chest", "head", 0.46);
    place(at.spine);
    place(at.chest);
    place(at.neck);
    place(at.head);
    for (const s of SIDES) {
      for (const b of ["clavicle", "upperarm", "forearm", "hand", "thigh", "shin", "foot", "toe"]) place(at[`${b}_${s}`]);
    }
  }

  /**
   * The bones of a limb, from the one it hangs on, each on its way to where it has
   * just been put. `watch`: whether a joint may think for itself that this is a change of mind.
   */
  function last(l: Limb, chain: readonly number[], turns: readonly Turning[], hinge: Number1, was: readonly THREE.Quaternion[] | null, straight: number, dt: number, seconds: number, cut: boolean, watch: boolean, top: number): void {
    for (let n = 0; n < turns.length; n++) raws[n].copy(Q[chain[n]]).invert().multiply(Q[chain[n + 1]]);
    let moved = false;
    for (let n = 0; n < turns.length; n++) {
      let out: THREE.Quaternion;
      if (n === 1) {
        const fold = foldOf(l, raws[1]);
        hinge.to(fold, dt, seconds, cut, watch);
        // The bones were not modelled quite in one plane: what is no folding stays as it is.
        out = qB.setFromAxisAngle(l.h, -fold).multiply(raws[1]).premultiply(qA.setFromAxisAngle(l.h, hinge.within(-straight, 156 * DEG - straight)));
        out = raws[1].copy(out);
        moved ||= hinge.left > 1e-4;
      } else {
        out = turns[n].to(raws[n], dt, seconds, cut, watch);
        moved ||= turns[n].left > 1e-4;
      }
      if (was) {
        // Nobody's limbs are quicker than this. A leg that is nearly straight would be: its knee has far to go for a finger's breadth.
        const a = was[n].angleTo(out);
        if (a > top * dt) {
          out = qB.copy(was[n]).slerp(out, (top * dt) / a);
          moved = true;
        }
      }
      if (!moved) continue;
      place(chain[n + 1]);
      Q[chain[n + 1]].copy(Q[chain[n]]).multiply(out);
    }
  }

  const keep = (chain: readonly number[], was: readonly THREE.Quaternion[]): void => was.forEach((q, n) => q.copy(Q[chain[n]]).invert().multiply(Q[chain[n + 1]]));

  // ------------------------------------------------------------- what he does

  /** Which gaits a speed lies between: the lower one, and how far to the next. */
  function gait(v: number): { i: number; k: number } {
    let i = 0;
    while (i < GAITS.length - 2 && v > GAITS[i + 1].speed) i++;
    return { i, k: clamp((v - GAITS[i].speed) / (GAITS[i + 1].speed - GAITS[i].speed), 0, 1) };
  }

  /** Standing about. `share` of the whole. */
  function standing(m: Mix, share: number, p: WalkPose, dt: number): void {
    // Now and then he shifts his weight, or has a look round. The clock decides: the same visit, the same man.
    const turn = Math.floor(stood / 7.3);
    const pick = stood < 5 ? 0 : [1, 0, 2, 0, 1, 2, 0][turn % 7];
    let all = 0;
    for (let i = 0; i < 3; i++) {
      idleMix[i] += ((i === pick ? 1 : 0) - idleMix[i]) * (1 - Math.exp(-2.2 * dt));
      all += idleMix[i];
    }
    const tired = weary.to(p.puff > 0.62 && stood > 0.5 ? 1 : p.puff < 0.4 || stood < 0.3 ? 0 : weary.x > 0.5 ? 1 : 0, 3.4, dt);
    const names = ["idle", "idle_b", "idle_look"];
    for (let i = 0; i < 3; i++) {
      const c = clip(names[i]);
      m.add(c, clock / c.seconds + i * 0.37, (share * (1 - tired) * idleMix[i]) / all);
    }
    const c = clip("idle_tired");
    m.add(c, breath.at, share * tired);
  }

  /** Walking to sprinting, into `m`. Gives how far a stride of it goes, m, on his legs. */
  function going(m: Mix, v: number, phase: number, share: number): void {
    const { i, k } = gait(v);
    const e = k * k * (3 - 2 * k);
    m.add(GAITS[i], phase, share * (1 - e));
    m.add(GAITS[i + 1], phase, share * e);
    step.metres = mix(GAITS[i].metres, GAITS[i + 1].metres, e) * size;
    step.duty = mix(GAITS[i].duty, GAITS[i + 1].duty, e);
    step.touch.lerpVectors(down[i], down[i + 1], e);
  }

  /** What the move needs besides the clip. */
  const root = new THREE.Quaternion();
  const shift = new THREE.Vector3();
  let clearing = false;
  let onRope = false;
  /** Down a steep bank faster than anybody's legs: he goes down it on his feet, side on, this one ahead. */
  let skidding: "L" | "R" | "" = "";
  function skids(p: WalkPose, v: number, phase: number): boolean {
    const s = num(p.slope, -3, 3);
    const on = skidding !== "";
    if (s > (on ? -0.52 : -0.74) || v < (on ? 2.6 : 3.6)) skidding = "";
    else if (!on) {
      // A stair is as steep, and one runs down it: there the ground itself is level.
      const g = opts.ground();
      if (g && g(origin.x, origin.y + 0.4, origin.z, 1.1, seen) && Math.hypot(seen.n[0], seen.n[2]) > 0.5 * seen.n[1]) skidding = phase < 0.25 || phase > 0.75 ? "L" : "R";
    }
    return skidding !== "";
  }

  type Now = { name: string; settle: number; how: Footing };

  function choose(man: Man, dt: number, board: LooseBoard | null): Now {
    const p = man.pose;
    const v = pace.to(Math.abs(num(p.speed, -40, 40)), 22, dt);
    const phase = num(p.stride, -1e9, 1e9) - Math.floor(num(p.stride, -1e9, 1e9));
    const k = num(p.k, -9, 9);
    root.identity();
    shift.set(0, 0, 0);
    clearing = false;
    step.deck = null;
    pressing = 0;
    step.phase = phase;
    step.speed = v;
    base.clear();
    if (p.move !== "air") air = null;
    if (p.move !== "ground") {
      stood = 0;
      skidding = "";
    }
    switch (p.move) {
      case "ground":
      case "balance": {
        if (p.move === "ground" && skids(p, v, phase)) {
          const c = clip("skid");
          base.add(c, clock / c.seconds, 1, skidding === "R");
          base.end();
          stood = 0;
          wasPhase = phase;
          rise0 = 0;
          // Tipped half as much as the bank: his legs do the rest, and his back stays nearly upright.
          root.setFromAxisAngle(X, 0.5 * Math.atan(-num(p.slope, -2, 0)));
          return { name: "skid", settle: 0.2, how: "glide" };
        }
        const still = 1 - smooth(0.12, 0.62, v);
        stood = v < 0.12 ? stood + dt : 0;
        if (still > 0) standing(base, still, p, dt);
        else weary.to(0, 5, dt);
        going(base, v, phase, 1 - still);
        base.end();
        const on = p.move === "balance";
        if (on) {
          const c = clip("balance");
          other.clear();
          other.add(c, clock / c.seconds, 1);
          other.end();
          base.over(other, 1, ARMS_OUT, 0);
          root.setFromAxisAngle(Z, num(p.side, -1, 1) * clamp(k, 0, 1) * 0.55);
          step.metres = Math.min(step.metres, 1.5);
        }
        wasPhase = phase;
        rise0 = 0;
        return { name: on ? "balance" : "ground", settle: kind === "air" ? 0.13 : kind === "hang" || kind === "climb" ? 0.22 : 0.18, how: v < 0.12 ? "stand" : "stride" };
      }
      case "land": {
        base.add(clip("land"), 0.06 + 0.9 * clamp(k, 0, 1), 1);
        base.end();
        return { name: "land", settle: 0.1, how: "stand" };
      }
      case "roll":
        base.add(clip("roll"), clamp(k, 0, 1), 1, p.side < 0);
        base.end();
        clearing = true;
        return { name: "roll", settle: 0.12, how: "free" };
      case "slide":
        base.add(clip("slide"), clamp(k, 0, 1), 1);
        base.end();
        clearing = true;
        root.setFromAxisAngle(X, -Math.atan(clamp(num(p.slope, -2, 2), -1.2, 0.4)));
        return { name: "slide", settle: 0.16, how: "free" };
      case "tumble":
        base.add(clip("tumble"), clamp(k, 0, 1), 1);
        base.end();
        clearing = true;
        return { name: "tumble", settle: 0.14, how: "free" };
      case "vault":
        base.add(clip("vault"), clamp(k, 0, 1), 1, p.side > 0);
        base.end();
        return { name: "vault", settle: 0.13, how: "free" };
      case "mantle": {
        if (kind !== "mantle_low" && kind !== "mantle_high") rise0 = num(p.ledge, 0, 4);
        const low = rise0 < LOW;
        base.add(clip(low ? "up_low" : "up_high"), clamp(k, 0, 1), 1, p.side < 0);
        base.end();
        clearing = k > 0.8;
        return { name: low ? "mantle_low" : "mantle_high", settle: 0.14, how: "free" };
      }
      case "wallup":
        base.add(clip("wall_up"), clamp(k, 0, 1), 1);
        base.end();
        return { name: "wallup", settle: 0.12, how: "free" };
      case "wallrun": {
        going(base, Math.max(5.6, v), phase, 1);
        base.end();
        const s = p.side < 0 ? -1 : 1;
        // His feet on the wall, the rest of him away from it.
        root.setFromAxisAngle(Z, -s * 0.44);
        shift.set(s * 0.13, 0.02, 0);
        return { name: "wallrun", settle: 0.14, how: "free" };
      }
      case "hang": {
        const w = sideways.to(p.side !== 0 || Math.abs(num(p.speed, -9, 9)) > 0.2 ? 1 : 0, 9, dt);
        const c = clip("hang");
        base.add(c, clock / c.seconds, 1 - w);
        base.add(clip("shimmy"), phase, w, p.side < 0);
        base.end();
        return { name: "hang", settle: kind === "air" ? 0.2 : 0.16, how: "free" };
      }
      case "climb":
        base.add(clip("climb"), phase, 1);
        base.end();
        return { name: "climb", settle: 0.18, how: "free" };
      case "zip": {
        const c = clip("zip");
        base.add(c, clock / c.seconds, 1);
        base.end();
        return { name: "zip", settle: 0.2, how: "free" };
      }
      case "swing": {
        // Where in the swing he is, from how his hands are over his feet and which way that goes.
        const f = pitch.x;
        const w = pitch.v;
        const most = Math.max(0.35, Math.hypot(f, w / 3.6));
        const a = Math.atan2(clamp(f / most, -1, 1), w / 3.6 / most);
        // On a bar both hands are as far up; on a rope one is over the other.
        const [g, r] = p.grip;
        if (g && r && Number.isFinite(g[1] + r[1])) onRope = Math.abs(Math.hypot(g[0] - origin.x, g[1] - origin.y, g[2] - origin.z) - Math.hypot(r[0] - origin.x, r[1] - origin.y, r[2] - origin.z)) > 0.15;
        base.add(clip(onRope ? "rope" : "swing"), 0.25 + a / TURN, 1);
        base.end();
        return { name: onRope ? "rope" : "swing", settle: 0.2, how: "free" };
      }
      case "swim": {
        // Three things, and not a mixture of them: arms that do two strokes at once do neither.
        stroke = v > (stroke === "crawl" ? 1.95 : 2.2) ? "crawl" : v > (stroke === "tread" ? 0.5 : 0.32) ? "breast" : "tread";
        const c = clip(stroke);
        base.add(c, stroke === "tread" ? clock / c.seconds : phase, 1);
        base.end();
        shift.set(0, FLOATS, 0);
        clearing = true;
        return { name: stroke, settle: 0.36, how: "free" };
      }
      case "under": {
        const flat = Math.max(0, num(p.speed, -40, 40));
        const up = num(p.rise, -40, 40);
        const s = Math.hypot(flat, up);
        const on = s > (stroke === "under" ? 0.35 : 0.55);
        stroke = on ? "under" : "tread";
        const c = clip(stroke);
        base.add(c, on ? phase : clock / c.seconds, 1);
        base.end();
        // Along the way he goes, up as well as down.
        const a = pitch.to(on ? Math.atan2(up, Math.max(0.35, flat)) : 0, 6, dt);
        root.setFromAxisAngle(X, -clamp(a, -1.45, 1.35));
        shift.set(0, on ? 1.1 : 1.62, 0);
        clearing = true;
        return { name: `${stroke} below`, settle: 0.34, how: "free" };
      }
      case "rest": {
        const c = clip("hammock");
        base.add(c, clock / c.seconds, 1);
        base.end();
        return { name: "rest", settle: 0.4, how: "free" };
      }
      case "moped": {
        const on = clamp(k, 0, 1);
        const slow = 1 - smooth(0.6, 2, v);
        if (on < 0.999) base.add(clip("moped_on"), on, 1, p.side < 0);
        else {
          for (const [n, share] of [["moped", 1 - slow], ["moped_still", slow]] as const) {
            const c = clip(n);
            base.add(c, clock / c.seconds, share);
          }
        }
        base.end();
        astride(p, smooth(0.45, 1, on));
        return { name: on < 0.999 ? "on it" : "astride", settle: 0.2, how: "free" };
      }
      case "mount":
        return mounting(p, board, k, phase, v, dt);
      default:
        return flying(p, k, v, dt);
    }
  }

  /**
   * On two wheels he goes over with them. How far, the handlebars tell: they are over the ground his feet are
   * said to be on (WalkPose.grip), and `slope` is how its nose points. All of him turns about where the wheels stand.
   */
  function astride(p: WalkPose, share: number): void {
    const [g, r] = p.grip;
    let over = 0;
    if (g && r && Number.isFinite(g[0] + g[1] + g[2] + r[0] + r[1] + r[2])) {
      vA.set((g[0] + r[0]) / 2 - origin.x, (g[1] + r[1]) / 2 - origin.y, (g[2] + r[2]) / 2 - origin.z).applyAxisAngle(Y, -facing.out);
      if (vA.y > 0.3) over = clamp(Math.atan2(vA.x, vA.y), -0.95, 0.95);
    }
    root.setFromAxisAngle(X, -Math.atan(clamp(num(p.slope, -2, 2), -1.2, 1.2)) * share).multiply(qA.setFromAxisAngle(Z, -over * share));
    // The seat is as high as it is, however long his legs are.
    vA.set(base.h[0], base.h[1], base.h[2]);
    shift.copy(vA).applyQuaternion(root).addScaledVector(vA, -size);
  }

  /** Which of the ways it is shows in what it begins with; between the last two only the first tenth decides. */
  function mounting(p: WalkPose, board: LooseBoard | null, k: number, phase: number, v: number, dt: number): Now {
    if (moveWas !== "mount" || k < kWas - 0.2) passing = p.carry ? "run" : num(p.wet, 0, 1) > 0.5 ? "climb" : board?.at === "feet" ? "sand" : "";
    if (passing === "" && k > 0.1) passing = p.rise > 0.95 ? "up" : "deep";
    if (passing === "run") {
      const t = (k - 0.3) / 0.7;
      if (t < 0) {
        const still = 1 - smooth(0.12, 0.62, v);
        if (still > 0) standing(base, still, p, dt);
        going(base, v, phase, 1 - still);
        base.end();
        // His arms are on their way already.
        other.clear();
        other.add(clip("hop_on"), 0, 1);
        other.end();
        base.over(other, 0.85 * smooth(0, 0.3, k), BOTH, 0);
        return { name: "ground", settle: 0.18, how: v < 0.12 ? "stand" : "stride" };
      }
      base.add(clip("hop_on"), t, 1);
      base.end();
      shift.y = DECK * smooth(0.3, 0.9, t);
      return { name: "hop on", settle: 0.14, how: "free" };
    }
    if (passing === "climb") {
      base.add(clip("climb_on"), k, 1);
      base.end();
      // The clip is told from the deck, he is still beside it and lower.
      shift.y = (board ? clamp(num(board.pos[1], -1e6, 1e6) - origin.y, -0.4, 1.8) : FLOATS * (1 - smooth(0, 0.62, k))) + DECK;
      if (board && beside(board)) {
        // At first he faces it, and comes round to its nose as he slides on to it.
        const dx = boardP.x - origin.x;
        const dz = boardP.z - origin.z;
        if (moveWas !== "mount" || dx * dx + dz * dz > 0.16) towards = Math.atan2(dx, dz);
        const round = towards - facing.out;
        root.setFromAxisAngle(Y, (round - TURN * Math.round(round / TURN)) * (1 - smooth(0.24, 0.62, k)));
        pressing = smooth(0, 0.28, k) * (1 - smooth(0.68, 0.94, k));
        if (k > 0.6) step.deck = boardP.y + DECK;
      }
      return { name: "climb on", settle: 0.24, how: "free" };
    }
    if (passing === "sand") {
      // Down from it, bent for it, and up with it under his arm.
      const b = smooth(0.18, 0.5, k);
      base.add(clip("hop_off"), k * 0.5, 1 - b);
      base.add(clip("land"), 0.22 + 0.78 * smooth(0.3, 1, k), b);
      base.end();
      shift.y = DECK * (1 - smooth(0, 0.3, k));
      clearing = true;
      return { name: "off on sand", settle: 0.16, how: "free" };
    }
    if (passing === "up") {
      base.add(clip("up_low"), k, 1, p.side < 0);
      base.end();
      shift.y = DECK * (1 - smooth(0, 0.3, k));
      return { name: "off and up", settle: 0.14, how: "free" };
    }
    base.add(clip("hop_off"), k, 1);
    base.end();
    shift.y = DECK * (1 - smooth(0, 0.3, k));
    return { name: "off into it", settle: 0.16, how: "free" };
  }

  /** The board's axes, along the water. */
  function beside(b: LooseBoard): boolean {
    boardP.set(b.pos[0], b.pos[1], b.pos[2]);
    boardZ.set(b.forward[0], b.forward[1], b.forward[2]);
    boardX.set(b.up[0], b.up[1], b.up[2]).cross(boardZ);
    if (!(boardZ.lengthSq() > 0.1) || !(boardX.lengthSq() > 0.1) || !Number.isFinite(boardP.x + boardP.y + boardP.z)) return false;
    boardZ.normalize();
    boardX.normalize();
    return true;
  }

  /** A palm flat on the deck, the fingers the way he looks: where the hand of side i goes for it. */
  function press(i: number, p: WalkPose): Reach {
    const s = SIDES[i];
    const o = i ? -1 : 1;
    const near_ = p.side > 0 ? i === 1 : i === 0;
    const hd = hands[s];
    const r = pressed[i];
    vA.set(0, 0, 1).applyQuaternion(Q[at.hips]).setY(0);
    if (vA.lengthSq() < 0.02) vA.set(Math.sin(facing.out), 0, Math.cos(facing.out));
    vA.normalize();
    vB.crossVectors(Y, vA);
    // Fingers a little in.
    vC.copy(vA).addScaledVector(vB, -0.35 * o).normalize();
    turnTo(r.hand, hd.x, hd.y, vC, Y);
    r.wrist.copy(boardP).addScaledVector(boardX, o * (near_ ? 0.12 : 0.15)).addScaledVector(boardZ, near_ ? 0.34 : 0.06).sub(origin);
    r.wrist.y += DECK + 0.022;
    r.wrist.sub(vC.copy(hd.palm).multiplyScalar(0.98).addScaledVector(hd.y, -0.022).applyQuaternion(r.hand));
    r.elbow.copy(vB).multiplyScalar(o * 0.8).addScaledVector(vA, -0.7);
    r.elbow.y += 0.35;
    r.elbow.normalize();
    r.share = pressing;
    return r;
  }

  function flying(p: WalkPose, k: number, v: number, dt: number): Now {
    const up = num(p.rise, -60, 60);
    if (!air) {
      const left = wasPhase < 0.5;
      const quick = v > 2.6;
      air = { clip: clip(quick ? "leap" : up > 2 ? "jump" : "leap"), v0: up > 2 ? up : 0, mirror: quick || up <= 2 ? !left : false };
      since = 0;
    }
    since += dt;
    air.v0 = Math.max(air.v0, up > 2 ? up : 0);
    const v0 = Math.max(4.6, air.v0);
    // Through the jump by how much of it is spent: half of it at the top.
    let t = air.v0 > 0 ? clamp((v0 - up) / (2 * v0), 0, 1) : clamp(0.55 + -up / (2 * v0), 0, 1);
    t = Math.max(t, Math.min(0.14, since * 1.4));
    const turned = num(p.flip, -99, 99);
    const flips = Math.abs(turned) > 0.02 || k > 0.02;
    let fall = smooth(6.2, 10, -up);
    // Something is coming up: legs out for it.
    if (up < -2 && !flips) {
      const g = opts.ground();
      if (g && g(origin.x, origin.y + 0.3, origin.z, 6, seen)) {
        const soon = Math.max(0, origin.y - seen.p[1]) / -up;
        const ready = 1 - smooth(0.1, 0.34, soon);
        fall *= 1 - ready;
        t = mix(t, 0.9, ready);
      }
    }
    const f = clip("fall");
    base.add(air.clip, t, 1 - fall, air.mirror);
    base.add(f, clock / f.seconds, fall);
    base.end();
    if (flips) {
      const tuck = clamp(k, 0, 1);
      const round = turned - TURN * Math.round(turned / TURN);
      // Head first he makes himself long.
      const open = smooth(1.2, 2.3, Math.abs(round)) * smooth(0.1, 0.4, Math.abs(turned));
      other.clear();
      other.add(clip("dive"), 0, (1 - tuck) * open);
      other.add(clip("tuck"), 0, tuck);
      other.end();
      base.over(other, Math.min(1, tuck + open));
      root.setFromAxisAngle(Y, num(p.spin, -99, 99)).multiply(qA.setFromAxisAngle(X, turned));
      // Round the middle of him, which is where a body turns about.
      vA.set(base.h[0], base.h[1], base.h[2]);
      vB.set(0, 0.98, 0.05).sub(vA);
      vC.copy(vB).applyQuaternion(root);
      shift.set(vB.x - vC.x, vB.y - vC.y, vB.z - vC.z);
    }
    clearing = !flips;
    return { name: "air", settle: 0.11, how: "free" };
  }

  // ------------------------------------------------------------- what is alive

  const LEAN = new THREE.Quaternion();
  const lean3 = new THREE.Vector3();

  /** One that stands is set down, and taken again, from half as deep as one that lies. */
  const deep = new Follow();
  function gestures(p: WalkPose, v: number, dt: number, board: LooseBoard | null): void {
    const g = p.gesture;
    const want = g && p.move !== "tumble" && p.move !== "roll" ? 1 : 0;
    const k = busy.to(want, want ? 22 : 14, dt);
    if (g) lastGesture = g.name === "put" ? "pick" : g.name;
    if (g && (g.name === "put" || g.name === "pick")) {
      // Before he has let go of it, it is the sand that says whether it will stand.
      let up = board ? Math.abs(board.forward[1]) > 0.6 : false;
      if (g.name === "put" && board?.at === "arm") {
        const ground = opts.ground();
        up = !!ground && ground(origin.x, origin.y + 0.3, origin.z, 1, seen) && seen.fabric === "sand";
      }
      if (k < 0.05) deep.x = up ? STANDS : 1;
      else if (board?.at !== "arm" || g.name === "put") deep.to(up ? STANDS : 1, 9, dt);
    } else if (g || k < 0.004) deep.x = 1;
    if (k < 0.004 || !lastGesture) return;
    const c = moves.all.get(lastGesture);
    if (!c) return;
    const t = g ? clamp(num(g.k, 0, 1), 0, 1) : 1;
    other.clear();
    other.add(c, c.loop ? clock / c.seconds : t, 1);
    other.end();
    const edge = c.loop ? 1 : smooth(0, 0.12, t) * (1 - smooth(0.86, 1, t));
    const still = 1 - smooth(0.2, 0.9, v);
    const w = k * edge * deep.x;
    const m = c.arms === "R" ? RIGHT : c.arms === "L" ? LEFT : BOTH;
    base.over(other, w, m, 0);
    if (c.whole && still > 0) base.over(other, w * still, null);
    fists(c.fist, w);
    whistles = lastGesture === "whistle" ? w * smooth(0.04, 0.26, t) * (1 - smooth(0.74, 0.96, t)) : 0;
  }
  /** Two fingers in his mouth, and how far they are there. */
  let whistles = 0;
  const atLips: Reach = { wrist: new THREE.Vector3(), hand: new THREE.Quaternion(), elbow: new THREE.Vector3(), share: 0, curl: 16 };
  function lips(): Reach {
    const h = hands.R;
    const q = Q[at.head];
    // From the right, from below and from before him; the back of the hand to whoever he whistles at.
    vA.set(0.75, 0.55, -0.36).normalize().applyQuaternion(q);
    vB.set(-0.1, 0.45, 0.88).applyQuaternion(q);
    turnTo(atLips.hand, h.x, h.y, vA, vB);
    const r = atLips;
    // The tips on the lips; the wrist a hand further back.
    r.wrist.copy(LIPS).multiplyScalar(size).applyQuaternion(q).add(P[at.head]);
    r.wrist.sub(vC.copy(h.x).multiplyScalar(0.192 * size).addScaledVector(h.y, -0.034 * size).applyQuaternion(r.hand));
    r.elbow.set(-Math.cos(facing.out), -0.7, Math.sin(facing.out)).normalize();
    r.share = whistles;
    return r;
  }
  const STANDS = 0.6;
  /** From the joint of the head, as he is at rest, m. */
  const LIPS = new THREE.Vector3(0.016, 0.012, 0.106);
  let fist = "";
  let fistFor = 0;
  function fists(name: string, w: number): void {
    fist = name;
    fistFor = w;
  }

  /** Where he looks: his eyes first, his head after them, his neck and his chest a little. */
  function looking(p: WalkPose, dt: number, fast: number): void {
    const free = p.move === "ground" || p.move === "balance" || p.move === "swim" || p.move === "rest" || p.move === "zip" || p.move === "hang" || p.move === "climb" || p.move === "moped";
    let a = clamp(num(p.turn, -20, 20) * 0.11, -0.55, 0.55);
    let e = 0;
    let on = 0;
    if (p.look && free) {
      vA.set(p.look[0] - origin.x, p.look[1] - origin.y, p.look[2] - origin.z).sub(P[at.head]);
      if (Number.isFinite(vA.x + vA.y + vA.z) && vA.lengthSq() > 0.05) {
        const to = Math.atan2(vA.x, vA.z) - facing.out;
        const round = to - TURN * Math.round(to / TURN);
        // Behind him: he does not break his neck for it.
        if (Math.abs(round) < 1.9) {
          a = clamp(round, -1.15, 1.15);
          e = clamp(Math.atan2(vA.y, Math.hypot(vA.x, vA.z)), -0.75, 0.7);
          on = 1;
        }
      }
    }
    const share = lookOn.to(on, 7, dt);
    const h1 = lookA.to(a, fast > 3 ? 11 : 7.5, dt);
    const h2 = lookE.to(e, 7.5, dt);
    small.eyeX = clamp((a - h1) / DEG, -26, 26) + 0.12 * (h1 / DEG);
    small.eyeY = clamp((e - h2) / DEG, -18, 18);
    if (Math.abs(h1) + Math.abs(h2) + share < 1e-3) return;
    // The head's own wandering gives way when there is something to look at.
    vA.set(0, 0, 1).applyQuaternion(Q[at.head]);
    const nowE = Math.asin(clamp(vA.y, -1, 1));
    const nowA = Math.atan2(vA.x, vA.z) - facing.out;
    const na = nowA - TURN * Math.round(nowA / TURN);
    const lying = Math.abs(vB.set(0, 1, 0).applyQuaternion(Q[at.chest]).y) < 0.5;
    const da = h1 - na * share * (lying ? 0 : 1);
    const de = lying ? 0 : (h2 - nowE) * share;
    qA.setFromAxisAngle(Y, da * 0.86);
    vA.set(1, 0, 0).applyAxisAngle(Y, facing.out + h1);
    qB.setFromAxisAngle(vA, -de * 0.9);
    Q[at.head].premultiply(qA).premultiply(qB);
    qA.setFromAxisAngle(Y, da * 0.16);
    for (const n of TRUNK) Q[at[n]].premultiply(qA);
  }

  const seen = { d: 0, p: [0, 0, 0] as V3, n: [0, 1, 0] as V3, fabric: "earth" as const, hold: 0 } as Parameters<Ground>[4];

  function update(dt0: number, man: Man, hold: ((side: Side) => Reach | null) | null, board: LooseBoard | null): void {
    const dt = clamp(num(dt0, 0, 1), 0, 0.1);
    const p = man.pose;
    const px = num(man.pos[0], -1e6, 1e6);
    const py = num(man.pos[1], -1e6, 1e6);
    const pz = num(man.pos[2], -1e6, 1e6);
    vA.set(px, py, pz);
    // Carried somewhere else, he does not fly there.
    if (alive && vA.distanceTo(spot.out) > 2.6 + 40 * dt) forget();
    const first = !alive;
    if (first) {
      alive = true;
      pace.x = Math.abs(num(p.speed, -40, 40));
      pace.v = 0;
      lags.set(num(man.vel[0], -60, 60), 0, num(man.vel[2], -60, 60));
      kind = "";
    }
    clock += dt;
    const yaw = facing.to(num(man.yaw, -1e6, 1e6), dt, 0.18);
    origin.copy(spot.to(vA, dt, 0.16, false));
    const onFeet = p.move === "ground" || p.move === "balance" || p.move === "land";
    // How hard he works, he breathes.
    breath.rate += (mix(0.26, 0.82, clamp(num(p.puff, 0, 1), 0, 1)) - breath.rate) * (1 - Math.exp(-0.8 * dt));
    breath.at += breath.rate * dt;
    // The swing of a hanging man: seen from the side.
    hanging(man, dt, yaw);

    const now = choose(man, dt, board);
    moveWas = p.move;
    kWas = num(p.k, -9, 9);
    const v = step.speed;
    gestures(p, v, dt, board);
    const cut = now.name !== kind && !first;
    kind = now.name;

    // ---- settle
    qC.setFromAxisAngle(Y, yaw);
    for (let j = 0; j < JOINTS; j++) {
      const o = j * 4;
      qB.set(base.q[o], base.q[o + 1], base.q[o + 2], base.q[o + 3]);
      if (j === 0) qB.premultiply(root);
      local[j].copy(joint[j].to(qB, dt, now.settle, cut, true, j < 3 ? TURNS : 99));
      Q[ids[j]].copy(UP[j] < 0 ? qC : Q[ids[UP[j]]]).multiply(local[j]);
    }
    h.set(base.h[0] * size + shift.x, base.h[1] * size + shift.y, base.h[2] * size + shift.z);
    P[at.hips].copy(hip.to(h, dt, now.settle, cut)).applyQuaternion(qC);
    skeleton();

    // ---- where his feet want to be, before the rest of him leans
    const w2 = Math.hypot(num(man.vel[0], -60, 60), num(man.vel[2], -60, 60));
    step.how = now.how;
    step.yaw = yaw;
    step.turn = clamp(num(p.turn, -20, 20), -14, 14);
    step.slope = clamp(num(p.slope, -3, 3), -1.4, 1.4);
    step.floor = clearing;
    if (w2 > 0.2) step.way.set(man.vel[0] / w2, 0, man.vel[2] / w2);
    else step.way.set(Math.sin(yaw), 0, Math.cos(yaw));
    if (now.how === "stride") {
      const real = p.move === "balance" ? 1.5 : strideAt(v);
      const stretch = clamp(real / Math.max(0.3, step.metres), 0.5, 1.6);
      // Down a steep hill a leg does not swing far out behind: the hill is there.
      const back = stretch * (1 - 0.45 * smooth(0.3, 0.9, -step.slope));
      for (const s of SIDES) {
        const a = P[at[`foot_${s}`]];
        const f = a.x * step.way.x + a.z * step.way.z;
        a.addScaledVector(step.way, f * ((f < 0 ? back : stretch) - 1));
      }
      step.metres = real;
      step.touch.z *= stretch;
      if (p.move === "balance") {
        // One foot before the other.
        const c = Math.cos(yaw);
        const n = Math.sin(yaw);
        for (const s of SIDES) {
          const a = P[at[`foot_${s}`]];
          const x = a.x * c - a.z * n;
          a.x -= c * x * 0.85;
          a.z += n * x * 0.85;
        }
        step.touch.x *= 0.15;
      }
    }
    if (now.how === "glide") {
      // The steeper it is, the nearer his feet are to each other: or he would sit on the one behind.
      const less = 0.45 * smooth(0.5, 1.2, -step.slope);
      for (const s of SIDES) {
        const a = P[at[`foot_${s}`]];
        a.addScaledVector(step.way, -less * (a.x * step.way.x + a.z * step.way.z));
      }
    }
    feet.step(step, dt);

    // ---- he leans into what pulls at him
    lean(man, dt, onFeet, v);
    // ---- goes down in his knees
    let sink = 0;
    const low = crouch.to(p.move === "ground" ? clamp(num(p.crouch, 0, 1), 0, 1) : 0, 13, dt);
    if (low > 0.002) {
      sink += (now.how === "glide" ? 0.12 : 0.4) * low * size;
      bow(low * 17 * DEG, low * 36 * DEG, low * 8 * DEG);
    }
    // On all fours up a bank he bends over it, and looks where he is going.
    const four = fours.to(p.move === "ground" && p.grip[0] && p.grip[1] ? 1 : 0, 9, dt);
    if (four > 0.002) bow(four * 12 * DEG, four * 24 * DEG, four * -6 * DEG);
    const shock = clamp(num(p.shock, 0, 60), 0, 24);
    if (shock > dip.shock + 0.8 && onFeet) dip.v += (shock - dip.shock) * (p.move === "land" ? 0.12 : 0.4);
    dip.shock = shock;
    // Knees are a spring that hardly swings back.
    {
      const w = 15;
      const z = 0.72;
      const steps = Math.max(1, Math.ceil(dt * 240));
      for (let i = 0; i < steps; i++) {
        dip.v += (-w * w * dip.x - 2 * z * w * dip.v) * (dt / steps);
        dip.x += dip.v * (dt / steps);
      }
      dip.x = clamp(dip.x, -0.02, 0.4);
    }
    if (onFeet || dip.x > 0.004) {
      sink += dip.x;
      bow(dip.x * 0.5, dip.x * 1.1, dip.x * 0.3);
    }
    if (onFeet) sag.to(Math.min(0, feet.low) * 0.55, 13, dt);
    else sag.to(0, 13, dt);
    // However hard he comes down and however steep it is there: he does not sit down in the ground.
    const stood_ = P[at.hips].y;
    P[at.hips].y = stood_ + sag.x - sink;
    if (onFeet) P[at.hips].y = Math.max(P[at.hips].y, Math.min(stood_, SITS * size));
    P[at.hips].y += onFeet ? opts.lift() : 0;
    // ---- breathes
    const deep = 0.7 + 2.6 * clamp(num(p.puff, 0, 1), 0, 1);
    const air_ = Math.sin(breath.at * TURN);
    if (p.move !== "under") {
      vA.set(1, 0, 0).applyQuaternion(Q[at.chest]);
      qA.setFromAxisAngle(vA, -air_ * deep * 0.55 * DEG);
      for (const n of TRUNK) Q[at[n]].premultiply(qA);
      for (const s of SIDES) {
        vA.set(0, 0, s === "L" ? 1 : -1).applyQuaternion(Q[at.chest]);
        Q[at[`clavicle_${s}`]].premultiply(qA.setFromAxisAngle(vA, air_ * deep * 0.8 * DEG));
      }
    }
    skeleton();
    looking(p, dt, v);
    skeleton();
    pull(p, dt);
    legsTo(now.how, dt);
    armsTo(p, dt, hold);
    rest(p, dt);
  }

  /** Pelvis, chest and head bow forward by so much. */
  function bow(pel: number, che: number, hea: number): void {
    vD.set(1, 0, 0).applyAxisAngle(Y, facing.out);
    Q[at.hips].premultiply(qA.setFromAxisAngle(vD, pel));
    qA.setFromAxisAngle(vD, che);
    Q[at.chest].premultiply(qA);
    for (const s of SIDES) for (const b of ["clavicle", "upperarm", "forearm", "hand"]) Q[at[`${b}_${s}`]].premultiply(qB.setFromAxisAngle(vD, b === "clavicle" ? che : che * 0.35));
    Q[at.head].premultiply(qA.setFromAxisAngle(vD, hea));
  }

  function lean(man: Man, dt: number, onFeet: boolean, v: number): void {
    const p = man.pose;
    vA.set(num(man.vel[0], -60, 60), 0, num(man.vel[2], -60, 60));
    // How his speed changes, seen through a tenth of a second.
    vB.subVectors(vA, lags);
    lags.addScaledVector(vB, 1 - Math.exp(-10 * dt));
    let ax = 0;
    let az = 0;
    if (onFeet || p.move === "slide") {
      const g = 10 / 18;
      ax = vB.x * g * 0.62;
      az = vB.z * g * 0.62;
      // Up a hill he leans into it, down one he holds back.
      const s = clamp(num(p.slope, -3, 3), -1, 1);
      const f = (s > 0 ? 0.2 : 0.11) * s * smooth(0.2, 1.5, v) + (s > 0 ? 0.05 : 0.02) * s;
      ax += Math.sin(facing.out) * f;
      az += Math.cos(facing.out) * f;
      // The board pulls him over to its side; he pulls back.
      if (p.carry) {
        ax += Math.cos(facing.out) * 0.05;
        az -= Math.sin(facing.out) * 0.05;
      }
    }
    const l = Math.hypot(ax, az);
    const most = 0.36;
    const k = l > 1e-6 ? (most * Math.tanh(l / most)) / l : 0;
    leanX.to(ax * k, 13, dt);
    leanZ.to(az * k, 13, dt);
    lean3.set(leanZ.x, 0, -leanX.x);
    const a = lean3.length();
    if (a < 1e-4) return;
    lean3.multiplyScalar(1 / a);
    LEAN.setFromAxisAngle(lean3, a);
    P[at.hips].applyQuaternion(LEAN);
    Q[at.hips].premultiply(LEAN);
    for (const n of TRUNK) Q[at[n]].premultiply(LEAN);
    // His head stays upright, or nearly.
    Q[at.head].premultiply(qA.setFromAxisAngle(lean3, a * 0.35));
  }

  /** On a wire, a rope, a bar: which way his hands are from his feet is how he hangs. */
  function hanging(man: Man, dt: number, yaw: number): void {
    const p = man.pose;
    const on = p.move === "zip" || p.move === "swing";
    let x = 0;
    let z = 0;
    const a = p.grip[0];
    const b = p.grip[1];
    if (on && (a || b)) {
      const g = a ?? b;
      const f = b ?? a;
      if (g && f) {
        vA.set((g[0] + f[0]) / 2 - origin.x, (g[1] + f[1]) / 2 - origin.y, (g[2] + f[2]) / 2 - origin.z);
        const l = vA.length();
        if (l > 0.5 && Number.isFinite(l)) {
          x = clamp(vA.x / l, -0.96, 0.96);
          z = clamp(vA.z / l, -0.96, 0.96);
        }
      }
    }
    hangX.to(x, on ? 26 : 9, dt);
    hangZ.to(z, on ? 26 : 9, dt);
    // How far his feet are ahead of his hands.
    if (p.move !== "under") pitch.to(on ? -(hangX.x * Math.sin(yaw) + hangZ.x * Math.cos(yaw)) : 0, 24, dt);
  }

  /** Hangs him under his hands: turned as he swings, and near enough for his arms. */
  const tugX = new Follow();
  const tugY = new Follow();
  const tugZ = new Follow();
  function pull(p: WalkPose, dt: number): void {
    const s = Math.hypot(hangX.x, hangZ.x);
    if (s > 1e-3) {
      vA.set(hangZ.x / s, 0, -hangX.x / s);
      const a = Math.asin(clamp(s, 0, 0.97));
      qA.setFromAxisAngle(vA, a);
      P[at.hips].applyQuaternion(qA);
      for (const i of ids) Q[i].premultiply(qA);
      skeleton();
    }
    // Whatever his arms are too short for, the rest of him makes up.
    const hx = P[at.hips].x;
    const hy = P[at.hips].y;
    const hz = P[at.hips].z;
    const free = p.move === "ground" || p.move === "air";
    for (let n = 0; n < 3 && !free; n++) {
      vC.set(0, 0, 0);
      let far = 0;
      for (let i = 0; i < 2; i++) {
        if (holds[i] < 0.5 || letGo[i]) continue;
        wristFor(i, vD.copy(grip[i].out).sub(origin), vA);
        vA.sub(P[at[`upperarm_${SIDES[i]}`]]);
        const over = vA.length() - armLength * 0.985;
        if (over > 0) {
          vC.addScaledVector(vA.normalize(), over);
          far++;
        }
      }
      if (!far) break;
      vC.multiplyScalar(1 / far);
      if (p.move === "mantle" || p.move === "vault" || p.move === "moped") vC.clampLength(0, 0.1);
      P[at.hips].add(vC);
      skeleton();
    }
    // The moment he takes hold of something is no reason for a jerk.
    const want = vC.set(P[at.hips].x - hx, P[at.hips].y - hy, P[at.hips].z - hz);
    if (want.lengthSq() + tugX.x * tugX.x + tugY.x * tugY.x + tugZ.x * tugZ.x < 1e-8) return;
    const quick = Math.min(34, 16 / Math.max(0.1, Math.hypot(want.x - tugX.x, want.y - tugY.x, want.z - tugZ.x)));
    P[at.hips].set(hx + tugX.to(want.x, quick, dt), hy + tugY.to(want.y, quick, dt), hz + tugZ.to(want.z, quick, dt));
    skeleton();
  }

  /** The wrist of a hand that holds on at `g` (in the figure's space), turned as it is turned now. */
  function wristFor(i: number, g: THREE.Vector3, out: THREE.Vector3): THREE.Vector3 {
    const s = SIDES[i];
    const hd = hands[s];
    // What is held lies in the crook of the fingers.
    out.copy(hd.palm).multiplyScalar(0.98).addScaledVector(hd.y, -0.022).applyQuaternion(Q[at[`hand_${s}`]]);
    return out.negate().add(g);
  }

  let hipsKnown = false;
  /** How far his hips are down for it, m. */
  const down_ = new Follow();
  /** How far each heel is up for it, radians; and how much of a leg in the air each is. */
  const heel = [new Follow(), new Follow()];
  const loose = [0, 0];
  const ankle = [new THREE.Vector3(), new THREE.Vector3()];
  const HEEL = 42 * DEG;
  const TIPPED = 58 * DEG;

  /** Where the ankle of foot i is with its heel up by a, turning on the ball: into ankle[i], in the figure's space. */
  function onBall(i: number, a: number): THREE.Vector3 {
    const f = feet.foot[i];
    const out = ankle[i].copy(f.at).sub(origin);
    if (a < 1e-4) return out;
    vA.copy(f.ball).applyQuaternion(f.q);
    out.add(vA);
    return out.sub(vA.applyAxisAngle(across(f), a));
  }
  /** How far through its time on the ground a foot is, 0..1. */
  const past = (i: number): number => {
    const r = step.phase - 0.5 * i - Math.floor(step.phase - 0.5 * i);
    return r / Math.max(0.05, step.duty);
  };
  /** From right to left through a foot: about that a heel comes up. */
  function across(f: { ahead: THREE.Vector3; q: THREE.Quaternion }): THREE.Vector3 {
    vB.copy(f.ahead).applyQuaternion(f.q).setY(0);
    return vB.set(vB.z, 0, -vB.x).normalize();
  }

  function legsTo(how: Footing, dt: number): void {
    // A leg that is never quite straight never snaps.
    const long = rig.legLength * 0.99;
    let need = 0;
    SIDES.forEach((s, i) => {
      const f = feet.foot[i];
      const h = heel[i];
      const a = P[at[`thigh_${s}`]];
      let up = 0;
      if (f.planted && how === "stride") {
        // One that stays behind comes up on its ball: that is as good as a longer leg.
        let over = onBall(i, 0).distanceTo(a) - long;
        const behind = (ankle[i].x - a.x) * step.way.x + (ankle[i].z - a.z) * step.way.z;
        if (over > 0 && behind < 0) {
          // No further than an ankle gives: the clip has it up a good deal already.
          const tip = Math.asin(clamp(-vB.copy(f.ahead).applyQuaternion(f.q).y, -1, 1));
          let lo = 0;
          let hi = clamp(TIPPED - tip, 0, HEEL) * smooth(0, 0.12, -behind);
          let at_ = onBall(i, hi).distanceTo(a) - long;
          if (at_ >= 0) {
            up = hi;
            // The end of a stride: rather than go down for it he lets it go.
            if (at_ > 0.004 && step.speed > 2.6 && f.how === "stride" && past(i) > 0.7) feet.release(i);
          } else {
            for (let n = 0; n < 5; n++) {
              up = lo + ((hi - lo) * over) / (over - at_);
              const d = onBall(i, up).distanceTo(a) - long;
              if (d > 0) {
                lo = up;
                over = d;
              } else {
                hi = up;
                at_ = d;
              }
            }
          }
        }
      }
      // Who turns on a foot turns on the ball of it.
      if (f.planted) up = Math.max(up, h.x + (f.pivot * 12 * DEG - h.x) * (1 - Math.exp(-22 * dt)));
      h.x = Math.max(up, h.to(up, 24, dt));
      if (h.x < 1e-4) h.x = 0;
      const p = onBall(i, h.x);
      if (!f.planted || how === "free") return;
      // And if that is not enough he goes down for it.
      const dx = p.x - a.x;
      const dz = p.z - a.z;
      need = Math.max(need, a.y - p.y - Math.sqrt(Math.max(0.01, long * long - dx * dx - dz * dz)));
    });
    if (how !== "free") {
      // As far as it takes, but no quicker than one goes down; and up again as one comes up.
      const was = down_.x;
      need = Math.min(need, 0.7, Math.max(0, P[at.hips].y - 0.24 * size));
      down_.to(need, 15, dt);
      if (down_.x < need) down_.x = hipsKnown ? Math.min(need, was + 2.6 * dt) : need;
      if (down_.x > 1e-5) {
        P[at.hips].y -= down_.x;
        skeleton();
      }
      hipsKnown = true;
    } else down_.x = down_.v = 0;
    SIDES.forEach((s, i) => {
      const f = feet.foot[i];
      const l = legs[s];
      vA.copy(ankle[i]);
      // In the air it need not be quite where the clip has it.
      loose[i] = f.planted ? 0 : loose[i] + (1 - loose[i]) * (1 - Math.exp(-30 * dt));
      if (loose[i] > 0) {
        vA.sub(P[l.a]);
        const d = vA.length() / rig.legLength;
        if (d > 0.93) vA.multiplyScalar(mix(d, 0.93 + 0.055 * Math.tanh((d - 0.93) / 0.055), loose[i]) / d);
        vA.add(P[l.a]);
      }
      const foot_ = Q[l.c];
      const turned = qD.copy(f.q);
      if (heel[i].x > 0) turned.premultiply(qA.setFromAxisAngle(across(f), heel[i].x));
      // The knee goes on pointing where the clip had it.
      knee.copy(l.h).applyQuaternion(Q[l.a]);
      ball.copy(f.ball).applyQuaternion(turned).add(vA);
      for (let n = 0; ; n++) {
        vC.subVectors(vA, P[l.a]).normalize().cross(knee);
        reach(l, vA, vC);
        foot_.copy(turned);
        // An ankle that gives way must not take the foot off its place.
        if (!ankleIn(l.b, l.c) || !f.planted || n > 3) break;
        vA.copy(f.ball).applyQuaternion(foot_).negate().add(ball);
      }
      Q[at[`toe_${s}`]].copy(f.toe);
      toesIn(l.c, at[`toe_${s}`]);
      const c = chains[i];
      last(l, c.leg, c.legTurns, c.legFold, c.known ? c.legWas : null, bentLeg, dt, 0.17, f.taken, how === "free", QUICK);
      // On its way it keeps to what an ankle does, too, and the toes go with it.
      qD.copy(Q[l.c]).invert().multiply(Q[at[`toe_${s}`]]);
      if (ankleIn(l.b, l.c)) Q[at[`toe_${s}`]].copy(Q[l.c]).multiply(qD);
      toesIn(l.c, at[`toe_${s}`]);
      // At the end of a stride a leg may not get round quickly enough to keep it there: then it is off the ground already.
      if (f.planted && how === "stride" && vC.copy(f.ball).applyQuaternion(Q[l.c]).add(P[l.c]).distanceTo(ball) > (past(i) > 0.6 ? 0.006 : 0.012)) feet.release(i);
      keep(c.leg, c.legWas);
      place(at[`toe_${s}`]);
      if (how === "free") feet.seen(i, vA.copy(P[l.c]).add(origin), dt);
    });
  }

  function armsTo(p: WalkPose, dt: number, hold: ((side: Side) => Reach | null) | null): void {
    SIDES.forEach((s, i) => {
      const l = arms[s];
      const g = p.grip[i];
      const has = !!g && Number.isFinite(g[0] + g[1] + g[2]);
      const wrist = vA;
      const had = holds[i] > 0.5;
      if (has && g) {
        vB.set(g[0], g[1], g[2]).sub(origin);
        if (!had) letGo[i] = false;
        // Too far behind him by now: he has let go of it.
        if ((p.move === "mantle" || p.move === "vault") && num(p.k, 0, 1) > 0.5 && vB.distanceTo(P[l.a]) > armLength * 1.12) letGo[i] = true;
      }
      const on = has && !letGo[i];
      const holdOn = on ? null : pressing > 0.003 ? press(i, p) : ((hold ? hold(s) : null) ?? (whistles > 0.003 && s === "R" ? lips() : null));
      holds[i] = on ? 1 : 0;
      const far = P[l.c];
      if (on && g) {
        // Kept in the world: what he holds on to does not move with him. The first time the whole arm goes for it.
        vB.set(g[0], g[1], g[2]);
        if (had) grip[i].to(vB, dt, 0.13, false);
        else grip[i].from(vB, null);
        vB.copy(grip[i].out).sub(origin);
        wristFor(i, vB, wrist);
        curl[i].to(76, 22, dt);
        thumb[i].to(0.9, 18, dt);
      } else {
        // The same point of the hand, wherever the clip has it.
        const hd = hands[s];
        vC.copy(hd.palm).multiplyScalar(0.98).addScaledVector(hd.y, -0.022).applyQuaternion(Q[l.c]).add(far);
        if (holdOn && holdOn.share > 0) {
          vD.copy(hd.palm).multiplyScalar(0.98).addScaledVector(hd.y, -0.022).applyQuaternion(holdOn.hand).add(holdOn.wrist);
          vC.lerp(vD, holdOn.share);
          Q[l.c].slerp(holdOn.hand, holdOn.share);
        }
        vB.copy(vC).add(origin);
        grip[i].follow(vB, dt);
        vB.copy(grip[i].out).sub(origin);
        wristFor(i, vB, wrist);
        const f = fistFor > 0.02 && (s === "R" || fist === "grip") ? fist : "";
        const slack = 32 + 18 * smooth(4.5, 7.5, step.speed) + (p.move === "swim" || p.move === "under" ? -26 : 0);
        const c = f === "grip" || f === "phone" ? 62 : f === "shaka" ? 78 : f === "point" ? 58 : slack;
        curl[i].to(holdOn ? mix(slack, holdOn.curl, holdOn.share) : mix(slack, c, f ? fistFor : 0), 16, dt);
        thumb[i].to(f === "shaka" ? -0.7 : f === "grip" || f === "phone" ? 0.8 : holdOn ? 0.1 : 0.3 + 0.35 * smooth(5, 8, step.speed), 14, dt);
        small.pinky[i] = f === "shaka" ? fistFor : 0;
      }
      // The elbow where the clip had it.
      hinge.copy(l.h).applyQuaternion(Q[l.a]);
      qC.copy(Q[l.c]);
      for (let n = 0; ; n++) {
        vC.subVectors(wrist, P[l.a]).normalize().cross(hinge);
        if (holdOn && holdOn.share > 0) vC.normalize().lerp(holdOn.elbow, holdOn.share);
        reach(l, wrist, vC);
        Q[l.c].copy(qC);
        // No wrist bends further than a wrist. When it has to give way, what is held must not: the arm goes there once more.
        if (!wristIn(l) || n > 5 || !on) break;
        vB.copy(grip[i].out).sub(origin);
        wristFor(i, vB, wrist);
      }
      const c = chains[i];
      last(l, c.arm, c.armTurns, c.armFold, c.known ? c.armWas : null, bentArm, dt, 0.17, on !== had, true, QUICK_ARM);
      wristIn(l);
      if (c.known) {
        qB.copy(Q[l.b]).multiply(c.armWas[2]);
        const a = qB.angleTo(Q[l.c]);
        if (a > QUICK_ARM * dt) Q[l.c].copy(qB.slerp(Q[l.c], (QUICK_ARM * dt) / a));
      }
      keep(c.arm, c.armWas);
      c.known = true;
      small.thumb[i] = thumb[i].x;
    });
  }

  /** A hand turns about the forearm by so much, and bends against it by so much. */
  const TWIST = 95 * DEG;
  const BEND = 62 * DEG;
  const hinge = new THREE.Vector3();
  /** Whether it had to be bent back. */
  function wristIn(l: Limb): boolean {
    qA.copy(Q[l.b]).invert().multiply(Q[l.c]);
    if (qA.w < 0) qA.set(-qA.x, -qA.y, -qA.z, -qA.w);
    // First about the forearm, then the bend: qA = bend * twist.
    const d = qA.x * l.d2.x + qA.y * l.d2.y + qA.z * l.d2.z;
    const twist = 2 * Math.atan2(d, qA.w);
    qB.setFromAxisAngle(l.d2, twist);
    qA.multiply(qB.invert());
    const bend = 2 * Math.acos(clamp(Math.abs(qA.w), 0, 1));
    if (Math.abs(twist) <= TWIST && bend <= BEND) return false;
    if (bend > BEND) qA.slerp(NONE, 1 - BEND / bend);
    Q[l.c].copy(Q[l.b]).multiply(qA).multiply(qB.setFromAxisAngle(l.d2, clamp(twist, -TWIST, TWIST)));
    return true;
  }
  /** Nor an ankle: rather a heel in the air. */
  const ANKLE = 62 * DEG;
  const knee = new THREE.Vector3();
  const ball = new THREE.Vector3();
  function ankleIn(shin: number, foot: number): boolean {
    qA.copy(Q[shin]).invert().multiply(Q[foot]);
    const a = 2 * Math.acos(clamp(Math.abs(qA.w), 0, 1));
    if (a <= ANKLE) return false;
    Q[foot].copy(Q[shin]).slerp(qC.copy(Q[shin]).multiply(qA), ANKLE / a);
    return true;
  }

  /** Toes bend up by so much; then they come up with the rest of the foot. */
  const TOES = 66 * DEG;
  function toesIn(foot: number, toe: number): void {
    qA.copy(Q[foot]).invert().multiply(Q[toe]);
    const a = 2 * Math.acos(clamp(Math.abs(qA.w), 0, 1));
    if (a > TOES) Q[toe].copy(Q[foot]).slerp(qC.copy(Q[foot]).multiply(qA), TOES / a);
  }

  /** The bones in between, and the fingers. */
  function rest(p: WalkPose, dt: number): void {
    half("spine", "hips", "chest", 0.52);
    half("neck", "chest", "head", 0.46);
    SIDES.forEach((s, i) => {
      const l = arms[s];
      half(`twist_${s}`, `forearm_${s}`, `hand_${s}`, 0.5);
      untilt(Q[at[`twist_${s}`]], Q[l.b], l.d2);
      half(`shoulder_${s}`, `clavicle_${s}`, `upperarm_${s}`);
      half(`elbow_${s}`, `upperarm_${s}`, `forearm_${s}`);
      half(`seat_${s}`, "hips", `thigh_${s}`);
      half(`knee_${s}`, `thigh_${s}`, `shin_${s}`);
      Q[at[`cuff_${s}`]].copy(Q[legs[s].a]);
      const hd = hands[s];
      vA.crossVectors(hd.x, hd.y);
      Q[at[`fingers_${s}`]].copy(Q[l.c]).multiply(qA.setFromAxisAngle(vA, -curl[i].x * DEG));
      for (const b of ["shoulder", "elbow", "twist", "fingers", "seat", "knee", "cuff"]) place(at[`${b}_${s}`]);
    });
    // Blinks: a tenth of a second, every few.
    blinkAt -= dt;
    if (blinkAt < -0.13) blinkAt = 2.2 + 2.3 * (0.5 + 0.5 * Math.sin(clock * 12.9898));
    const lid = blinkAt < 0 ? Math.sin((Math.PI * -blinkAt) / 0.13) : 0;
    small.shut = Math.max(lid, p.move === "tumble" && p.k > 0.05 && p.k < 0.36 ? 1 : 0, p.move === "rest" ? smooth(1.2, 2.4, p.time) : 0);
    small.jaw = (p.puff > 0.35 ? 5 * (0.6 + 0.4 * Math.sin(breath.at * TURN)) * smooth(0.35, 0.8, p.puff) : 0) + (p.gesture?.name === "talk" ? 5 + 5 * Math.sin(clock * 17) * Math.sin(clock * 5.3) : p.gesture?.name === "cheer" ? 12 : 0);
    rig.small(small);
  }

  function forget(): void {
    alive = false;
    for (const j of joint) j.forget();
    hip.forget();
    spot.forget();
    facing.forget();
    for (const g of grip) g.forget();
    feet.forget();
    holds[0] = holds[1] = 0;
    letGo[0] = letGo[1] = false;
    for (const c of chains) {
      for (const t of [...c.armTurns, ...c.legTurns, c.armFold, c.legFold]) t.forget();
      c.known = false;
    }
    for (const f of [leanX, leanZ, sag, crouch, fours, weary, lookA, lookE, lookOn, sideways, pitch, hangX, hangZ, busy, tugX, tugY, tugZ]) f.x = f.v = 0;
    dip.x = dip.v = dip.shock = 0;
    for (const f of [down_, ...heel]) f.x = f.v = 0;
    loose[0] = loose[1] = 0;
    hipsKnown = false;
    moveWas = passing = skidding = "";
    air = null;
    stood = 0;
  }

  return {
    origin,
    get yaw() {
      return facing.out;
    },
    feet,
    update,
    from(o, yaw, spin) {
      forget();
      alive = true;
      origin.copy(o);
      spot.from(o, null);
      facing.from(yaw);
      qC.setFromAxisAngle(Y, yaw).invert();
      for (let j = 0; j < JOINTS; j++) {
        qA.copy(UP[j] < 0 ? qC : qB.copy(Q[ids[UP[j]]]).invert()).multiply(Q[ids[j]]);
        joint[j].from(qA, spin ? spin(KEPT[j]) : null);
      }
      for (const c of chains) {
        c.armTurns.forEach((t, n) => t.from(qA.copy(Q[c.arm[n]]).invert().multiply(Q[c.arm[n + 1]]), null));
        c.legTurns.forEach((t, n) => t.from(qA.copy(Q[c.leg[n]]).invert().multiply(Q[c.leg[n + 1]]), null));
      }
      SIDES.forEach((s, i) => {
        chains[i].armFold.from(foldOf(arms[s], qA.copy(Q[arms[s].a]).invert().multiply(Q[arms[s].b])));
        chains[i].legFold.from(foldOf(legs[s], qA.copy(Q[legs[s].a]).invert().multiply(Q[legs[s].b])));
      });
      hip.from(vA.copy(P[at.hips]).applyQuaternion(qC), null);
      feet.from(rig, o);
      SIDES.forEach((s, i) => {
        const hd = hands[s];
        vC.copy(hd.palm).multiplyScalar(0.98).addScaledVector(hd.y, -0.022).applyQuaternion(Q[at[`hand_${s}`]]).add(P[at[`hand_${s}`]]).add(o);
        grip[i].from(vC, null);
      });
      kind = "another";
      pace.x = pace.v = 0;
      lags.set(0, 0, 0);
    },
    forget,
  };
}

const NONE = new THREE.Quaternion();
/** What moves with the chest. */
const TRUNK: readonly string[] = ["chest", ...SIDES.flatMap((s) => ["clavicle", "upperarm", "forearm", "hand"].map((b) => `${b}_${s}`))];
const ARMS_OUT = maskOf({ chest: 0.5, L: 1, R: 1 });
const RIGHT = maskOf({ chest: 0.7, head: 0.8, R: 1 });
const LEFT = maskOf({ chest: 0.7, head: 0.8, L: 1 });
const BOTH = maskOf({ chest: 0.8, head: 0.8, L: 1, R: 1 });
