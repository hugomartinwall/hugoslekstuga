/**
 * Nothing pops.
 *
 * Whoever says how he should be this frame (a clip, the surfing, a jump) may
 * change his mind between one frame and the next. When that happens every joint
 * goes on exactly as it was going, from where it was, and the difference to what
 * is wanted now dies away on a spring that does not swing past. No second pose is
 * kept and faded: only what is left of the difference. It does not have to be
 * told: a joint that is asked to be somewhere it cannot have got to in one frame
 * is a change of mind too.
 */
import * as THREE from "three";
import { clamp } from "./rig";

const qa = new THREE.Quaternion();
const qb = new THREE.Quaternion();
const qc = new THREE.Quaternion();
const va = new THREE.Vector3();

/** A turn as the axis times the angle, radians: the short way round. */
export function logQ(q: THREE.Quaternion, out: THREE.Vector3): THREE.Vector3 {
  const s = q.w < 0 ? -1 : 1;
  const n = Math.hypot(q.x, q.y, q.z);
  if (n < 1e-9) return out.set(0, 0, 0);
  const k = (s * 2 * Math.atan2(n, Math.abs(q.w))) / n;
  return out.set(q.x * k, q.y * k, q.z * k);
}
export function expQ(v: THREE.Vector3, out: THREE.Quaternion): THREE.Quaternion {
  const a = v.length();
  if (a < 1e-9) return out.set(0, 0, 0, 1);
  const k = Math.sin(a / 2) / a;
  return out.set(v.x * k, v.y * k, v.z * k, Math.cos(a / 2));
}

/** The difference dies away: exact for any step, `k` a second, 2 % left after 5.8 / k. */
function fade(x: THREE.Vector3, v: THREE.Vector3, k: number, dt: number): void {
  const e = Math.exp(-k * dt);
  const cx = v.x + k * x.x;
  const cy = v.y + k * x.y;
  const cz = v.z + k * x.z;
  x.set((x.x + cx * dt) * e, (x.y + cy * dt) * e, (x.z + cz * dt) * e);
  v.set((v.x - k * cx * dt) * e, (v.y - k * cy * dt) * e, (v.z - k * cz * dt) * e);
}

/** One turn that settles. */
export class Turning {
  readonly out = new THREE.Quaternion();
  /** How it goes, radians a second. */
  readonly w = new THREE.Vector3();
  private readonly raw = new THREE.Quaternion();
  private readonly rw = new THREE.Vector3();
  private readonly off = new THREE.Vector3();
  private readonly ov = new THREE.Vector3();
  private k = 30;
  private fresh = false;
  private alive = false;

  /**
   * `seconds`: how long the difference may take, when there is one. `cut`: there is one now, whatever it looks like.
   * `watch`: whether it has to find out by itself. Whoever knows says no: a sprinter's knee looks like a change of mind.
   * `top`: no quicker than this, radians a second; what is still to do then is a difference like any other.
   */
  to(want: THREE.Quaternion, dt: number, seconds: number, cut: boolean, watch = true, top = 99): THREE.Quaternion {
    if (!this.alive) {
      this.alive = true;
      this.raw.copy(want);
      this.w.set(0, 0, 0);
      this.rw.set(0, 0, 0);
      this.off.set(0, 0, 0);
      this.ov.set(0, 0, 0);
      this.fresh = false;
      return this.out.copy(want);
    }
    if (dt <= 0) return this.out;
    // How far it is from where it would have been, had nobody changed anything.
    logQ(qa.copy(want).multiply(qb.copy(this.raw).invert()), va);
    const jx = va.x - this.rw.x * dt;
    const jy = va.y - this.rw.y * dt;
    const jz = va.z - this.rw.z * dt;
    const jump = Math.hypot(jx, jy, jz);
    // Just after a change nobody knows yet how fast it goes there: then only a leap counts.
    if (cut || (watch && jump > (0.24 + 520 * Math.min(dt, 0.05) ** 2) * (this.fresh ? 2.2 : 1))) {
      expQ(va.copy(this.w).multiplyScalar(dt * 0.9), qc).multiply(this.out);
      logQ(qa.copy(qc).multiply(qb.copy(want).invert()), this.off);
      // Half a turn cannot be over as soon as a tenth of one: no arm is that quick.
      this.k = Math.min(5.8 / Math.max(0.05, seconds), 46 / Math.max(0.1, this.off.length()));
      this.fresh = true;
      this.raw.copy(want);
      this.rw.set(0, 0, 0);
      this.w.multiplyScalar(0.9);
      this.out.copy(qc);
      return this.out;
    }
    this.rw.copy(va).multiplyScalar(1 / dt);
    this.raw.copy(want);
    if (this.fresh) {
      this.fresh = false;
      this.ov.subVectors(this.w, this.rw).clampLength(0, 14);
    }
    fade(this.off, this.ov, this.k, dt);
    qb.copy(this.out).invert();
    expQ(this.off, this.out).multiply(want);
    logQ(qa.copy(this.out).multiply(qb), this.w).multiplyScalar(1 / dt);
    const quick = this.w.length();
    if (quick > top) {
      this.w.multiplyScalar(top / quick);
      expQ(va.copy(this.w).multiplyScalar(dt), this.out).multiply(qb.invert());
      logQ(qa.copy(this.out).multiply(qb.copy(want).invert()), this.off);
      this.ov.set(0, 0, 0);
    }
    this.w.clampLength(0, 22);
    return this.out;
  }

  /** From here on it goes on from there, and has been going like that. */
  from(q: THREE.Quaternion, w: THREE.Vector3 | null): void {
    this.alive = true;
    this.fresh = false;
    this.out.copy(q);
    this.raw.copy(q);
    this.rw.set(0, 0, 0);
    this.off.set(0, 0, 0);
    this.ov.set(0, 0, 0);
    if (w) this.w.copy(w).clampLength(0, 22);
    else this.w.set(0, 0, 0);
  }
  forget(): void {
    this.alive = false;
  }
  /** What is left of the difference, radians. */
  get left(): number {
    return this.off.length();
  }
}

/** One place that settles. The same thing in metres. */
export class Going {
  readonly out = new THREE.Vector3();
  readonly v = new THREE.Vector3();
  private readonly raw = new THREE.Vector3();
  private readonly rv = new THREE.Vector3();
  readonly off = new THREE.Vector3();
  private readonly ov = new THREE.Vector3();
  private k = 30;
  private fresh = false;
  private alive = false;

  constructor(
    /** Further than this off its way in one frame, m, is a change of mind; and what a second of a second may add. */
    private readonly most = 0.08,
    private readonly gain = 60,
  ) {}

  to(want: THREE.Vector3, dt: number, seconds: number, cut: boolean): THREE.Vector3 {
    if (!this.alive) {
      this.from(want, null);
      return this.out;
    }
    if (dt <= 0) return this.out;
    va.subVectors(want, this.raw);
    const jump = Math.hypot(va.x - this.rv.x * dt, va.y - this.rv.y * dt, va.z - this.rv.z * dt);
    if (cut || jump > (this.most + this.gain * Math.min(dt, 0.05) ** 2) * (this.fresh ? 2.2 : 1)) {
      this.out.addScaledVector(this.v, dt * 0.9);
      this.off.subVectors(this.out, want);
      this.k = Math.min(5.8 / Math.max(0.05, seconds), 24 / Math.max(0.1, this.off.length()));
      this.fresh = true;
      this.raw.copy(want);
      this.rv.set(0, 0, 0);
      return this.out;
    }
    this.rv.copy(va).multiplyScalar(1 / dt);
    this.raw.copy(want);
    if (this.fresh) {
      this.fresh = false;
      this.ov.subVectors(this.v, this.rv).clampLength(0, 9);
    }
    fade(this.off, this.ov, this.k, dt);
    va.copy(this.out);
    this.out.addVectors(want, this.off);
    this.v.subVectors(this.out, va).multiplyScalar(1 / dt);
    return this.out;
  }

  from(p: THREE.Vector3, v: THREE.Vector3 | null): void {
    this.alive = true;
    this.fresh = false;
    this.out.copy(p);
    this.raw.copy(p);
    this.rv.set(0, 0, 0);
    this.off.set(0, 0, 0);
    this.ov.set(0, 0, 0);
    if (v) this.v.copy(v);
    else this.v.set(0, 0, 0);
  }
  /** It is there now and stands still; only so far over it, m, and that dies away in `seconds`. */
  land(p: THREE.Vector3, over: number, seconds: number): void {
    this.from(p, null);
    this.k = 5.8 / Math.max(0.05, seconds);
    this.off.y = over;
    this.out.y += over;
  }
  /** It is where it is told to be. Only how fast is kept, for when somebody takes it from there. */
  follow(p: THREE.Vector3, dt: number): void {
    if (this.alive && dt > 0) this.v.subVectors(p, this.out).multiplyScalar(1 / dt);
    else this.v.set(0, 0, 0);
    this.alive = true;
    this.fresh = false;
    this.out.copy(p);
    this.raw.copy(p);
    this.rv.copy(this.v);
    this.off.set(0, 0, 0);
    this.ov.set(0, 0, 0);
  }
  /** Stop here: what is left of its way is let go. */
  stop(): void {
    this.v.set(0, 0, 0);
    this.ov.set(0, 0, 0);
  }
  forget(): void {
    this.alive = false;
  }
}

/** One number that settles: an angle when `round`. */
export class Number1 {
  out = 0;
  v = 0;
  private raw = 0;
  private rv = 0;
  private off = 0;
  private ov = 0;
  private k = 30;
  private fresh = false;
  private alive = false;
  constructor(
    private readonly round: boolean,
    private readonly most: number,
    private readonly gain: number,
  ) {}
  private near(a: number): number {
    return this.round ? a - Math.PI * 2 * Math.round(a / (Math.PI * 2)) : a;
  }
  to(want: number, dt: number, seconds: number, cut = false, watch = true): number {
    if (!this.alive) {
      this.from(want);
      return want;
    }
    if (dt <= 0) return this.out;
    const d = this.near(want - this.raw);
    if (cut || (watch && Math.abs(d - this.rv * dt) > (this.most + this.gain * Math.min(dt, 0.05) ** 2) * (this.fresh ? 2.2 : 1))) {
      this.out += this.v * dt * 0.9;
      this.off = this.near(this.out - want);
      this.k = Math.min(5.8 / Math.max(0.05, seconds), 46 / Math.max(0.1, Math.abs(this.off)));
      this.fresh = true;
      this.raw = want;
      this.rv = 0;
      this.out = want + this.off;
      return this.out;
    }
    this.rv = d / dt;
    this.raw = want;
    if (this.fresh) {
      this.fresh = false;
      this.ov = clamp(this.v - this.rv, -14, 14);
    }
    const e = Math.exp(-this.k * dt);
    const c = this.ov + this.k * this.off;
    this.off = (this.off + c * dt) * e;
    this.ov = (this.ov - this.k * c * dt) * e;
    const was = this.out;
    this.out = want + this.off;
    this.v = this.near(this.out - was) / dt;
    return this.out;
  }
  from(x: number, v = 0): void {
    this.alive = true;
    this.fresh = false;
    this.out = this.raw = x;
    this.v = v;
    this.rv = this.off = this.ov = 0;
  }
  forget(): void {
    this.alive = false;
  }
  /** No further than this; what would go on past it stops there. */
  within(lo: number, hi: number): number {
    if (this.out < lo || this.out > hi) {
      const to = clamp(this.out, lo, hi);
      this.off += to - this.out;
      this.out = to;
      this.ov = this.v = 0;
    }
    return this.out;
  }
  get left(): number {
    return Math.abs(this.off);
  }
}
