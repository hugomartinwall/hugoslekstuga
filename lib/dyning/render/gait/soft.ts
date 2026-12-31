/**
 * What gives: springs that are solved exactly for the step they are given, and
 * the things that hang on him and swing: hair, trouser legs, a shirt, the leash.
 */
import * as THREE from "three";
import { SIDES, TURN, clamp, smooth, type Rig } from "./rig";

/** A spring, solved exactly for the step it is given, so 30 and 144 frames a second move alike. */
export class Springs {
  readonly x: Float64Array;
  readonly v: Float64Array;
  constructor(
    n: number,
    readonly rate: (i: number) => number,
    readonly damp: (i: number) => number,
  ) {
    this.x = new Float64Array(n);
    this.v = new Float64Array(n);
  }
  step(to: ArrayLike<number>, dt: number): void {
    const { x, v } = this;
    for (let i = 0; i < x.length; i++) {
      const w = this.rate(i);
      const z = this.damp(i);
      const y = x[i] - to[i];
      const e = Math.exp(-z * w * dt);
      if (z >= 1) {
        const k = (v[i] + w * y) * dt;
        x[i] = to[i] + (y + k) * e;
        v[i] = (v[i] - w * k) * e;
      } else {
        const wd = w * Math.sqrt(1 - z * z);
        const b = (v[i] + z * w * y) / wd;
        const c = Math.cos(wd * dt);
        const s = Math.sin(wd * dt);
        x[i] = to[i] + e * (y * c + b * s);
        v[i] = e * (v[i] * c - (z * w * b + wd * y) * s);
      }
    }
  }
  jump(to: ArrayLike<number>): void {
    for (let i = 0; i < this.x.length; i++) this.x[i] = to[i];
    this.v.fill(0);
  }
}

/** One number that goes where it is sent without a jolt and without swinging past: `k` per second. Exact for any step. */
export class Follow {
  x = 0;
  v = 0;
  to(goal: number, k: number, dt: number): number {
    const e = Math.exp(-k * dt);
    const d = this.x - goal;
    const c = this.v + k * d;
    this.x = goal + (d + c * dt) * e;
    this.v = (this.v - c * k * dt) * e;
    return this.x;
  }
}

/**
 * How an arm is turned about itself. An elbow wants to hang and a palm wants
 * to lie on the air, but for an arm that points straight up or straight down
 * those wishes point nowhere, and swing right round from one frame to the
 * next. So each turn is kept as an angle from how the arm was at rest,
 * within what the joint can do, and follows its wish on a spring; the less
 * the wish has to say, the slower.
 */
export class Turn {
  private readonly now = new Follow();
  private fresh = true;
  constructor(
    private readonly least: number,
    private readonly most: number,
  ) {}
  /** Radians. `held` takes over as `hold` goes to 1. */
  to(wish: number, held: number, hold: number, sure: number, dt: number): number {
    // The way round that is nearest to where it is.
    if (!this.fresh) wish += TURN * Math.round((this.now.x - wish) / TURN);
    wish = clamp(wish, this.least, this.most);
    wish += (held - wish) * hold;
    if (this.fresh) this.now.x = wish;
    this.fresh = false;
    return this.now.to(wish, 17 * smooth(0.04, 0.4, Math.max(sure, hold)), dt);
  }
}
// ----------------------------------------------------------- what hangs on --

/**
 * Something soft hung from something hard: the hair, the legs of the shorts.
 * A few points on a string, kept in a space that turns with the world and
 * travels with the board, so a snap of the head or the board throws them.
 */
export class Strand {
  readonly p: THREE.Vector3[];
  readonly v: THREE.Vector3[];
  private fresh = true;
  constructor(
    /** The bones, root first, and the way each points at rest with its length. */
    readonly bones: number[],
    readonly rest: THREE.Vector3[],
    /** How hard it is drawn back to its rest, per s2; what gravity and wind do to it; how it is slowed, per s. */
    readonly stiff: number,
    readonly weight: number,
    readonly sail: number,
    readonly slow: number,
    /** The furthest each piece may bend from where it is rooted, radians. */
    readonly most: number,
  ) {
    this.p = bones.map(() => new THREE.Vector3());
    this.v = bones.map(() => new THREE.Vector3());
  }
  /**
   * root: where it hangs; hold: the way its root is turned; both in that
   * travelling space. Gives each piece's direction there, in `p` minus the one before.
   */
  step(root: THREE.Vector3, hold: THREE.Quaternion, down: THREE.Vector3, wind: THREE.Vector3, dt: number): void {
    const n = this.bones.length;
    if (this.fresh || dt <= 0) {
      if (this.fresh) {
        sa.copy(root);
        for (let i = 0; i < n; i++) this.p[i].copy(sa.add(sb.copy(this.rest[i]).applyQuaternion(hold)));
        this.fresh = false;
      }
      return;
    }
    const steps = Math.min(8, Math.ceil(dt * 90));
    const h = dt / steps;
    for (let k = 0; k < steps; k++) {
      sa.copy(root);
      sc.copy(root);
      for (let i = 0; i < n; i++) {
        const len = this.rest[i].length();
        sb.copy(this.rest[i]).applyQuaternion(hold);
        sa.add(sb); // where it would rest
        const p = this.p[i];
        const v = this.v[i];
        const give = 1 / (1 + 0.55 * i);
        v.addScaledVector(sd.subVectors(sa, p), this.stiff * give * h);
        v.addScaledVector(down, this.weight * h);
        v.addScaledVector(wind, this.sail * h);
        v.multiplyScalar(Math.exp(-this.slow * h));
        sd.copy(p); // where it was
        p.addScaledVector(v, h);
        // Bent no further than it bends, and never longer than it is.
        const d = se.subVectors(p, sc);
        if (d.lengthSq() < 1e-10) d.copy(sb);
        d.normalize();
        sb.normalize();
        const a = Math.acos(clamp(d.dot(sb), -1, 1));
        const lim = this.most * (1 + 0.35 * i);
        if (a > lim) d.lerp(sb, 1 - lim / a).normalize();
        p.copy(sc).addScaledVector(d, len);
        // What the string would not allow was not a movement.
        v.copy(p).sub(sd).multiplyScalar(1 / h);
        if (v.lengthSq() > 400) v.setLength(20);
        sc.copy(p);
      }
    }
  }
  /** Hang as if it had always hung here. */
  reset(): void {
    this.fresh = true;
    for (const v of this.v) v.set(0, 0, 0);
  }
}
const sa = new THREE.Vector3();
const sb = new THREE.Vector3();
const sc = new THREE.Vector3();
const sd = new THREE.Vector3();
const se = new THREE.Vector3();

/**
 * The leash: a cord from the ankle to the tail, long enough to trail behind
 * the board on the water and to hold it when he falls. Points joined by
 * rods, in the same travelling space as the hair.
 */
const CORD = 1.02;
const BEADS = 15;
const ROUND = 6;
export class Leash {
  readonly mesh: THREE.Mesh;
  private readonly p = Array.from({ length: BEADS }, () => new THREE.Vector3());
  private readonly v = Array.from({ length: BEADS }, () => new THREE.Vector3());
  private readonly o = Array.from({ length: BEADS }, () => new THREE.Vector3());
  private readonly rings = (BEADS - 1) * 2 + 1;
  private fresh = true;
  constructor(
    private deck: (x: number, z: number) => number,
    private half: (z: number) => number,
  ) {
    const g = new THREE.BufferGeometry();
    const n = this.rings * ROUND;
    g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    g.setAttribute("normal", new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    const ix: number[] = [];
    for (let i = 0; i < this.rings - 1; i++)
      for (let j = 0; j < ROUND; j++) {
        const a = i * ROUND + j;
        const b = i * ROUND + ((j + 1) % ROUND);
        ix.push(a, b, a + ROUND, b, b + ROUND, a + ROUND);
      }
    g.setIndex(ix);
    // Clear plastic, near enough: from where one mostly sees it, it should be hard to see.
    const m = new THREE.MeshStandardMaterial({ color: 0x6d959d, roughness: 0.34 });
    m.name = "leash";
    this.mesh = new THREE.Mesh(g, m);
    this.mesh.name = "leash";
    this.mesh.frustumCulled = false;
    this.mesh.castShadow = true;
  }
  /**
   * a, b: ankle and plug. `flow`: how the water and the air go past. `board`,
   * `at`: how the board is turned and where it is, all in the travelling
   * space. `back` turns that space into the group's own, where it is drawn.
   */
  step(a: THREE.Vector3, b: THREE.Vector3, flow: THREE.Vector3, board: THREE.Quaternion, at: THREE.Vector3, back: THREE.Quaternion, under: boolean, dt: number): void {
    const { p, v, o } = this;
    // It stretches when the board is torn away from him.
    const rod = (CORD * (under ? 1.3 : 1)) / (BEADS - 1);
    if (this.fresh) {
      this.fresh = false;
      sd.set(0, 0, -1).applyQuaternion(board);
      for (let i = 0; i < BEADS; i++) {
        const k = i / (BEADS - 1);
        p[i].lerpVectors(a, b, k).addScaledVector(sd, 0.7 * Math.sin(Math.PI * k));
        v[i].set(0, 0, 0);
      }
    }
    const steps = dt > 0 ? Math.min(12, Math.ceil(dt * 120)) : 0;
    const h = steps ? dt / steps : 0;
    sa.copy(p[0]);
    sb.copy(p[BEADS - 1]);
    se.set(0, 1, 0).applyQuaternion(board);
    q2.copy(board).invert();
    for (let s = 1; s <= steps; s++) {
      for (let i = 0; i < BEADS; i++) o[i].copy(p[i]);
      p[0].lerpVectors(sa, a, s / steps);
      p[BEADS - 1].lerpVectors(sb, b, s / steps);
      for (let i = 1; i < BEADS - 1; i++) {
        const wet = under || sc.subVectors(p[i], at).dot(se) < 0.04;
        v[i].y -= (under ? -0.3 : wet ? 2 : 9.81) * h;
        v[i].addScaledVector(sc.copy(flow).multiplyScalar(under ? 0 : wet ? 0.8 : 1).sub(v[i]), 1 - Math.exp(-(under ? 3 : wet ? 7 : 0.35) * h));
        // Thick rubber: it swings once and is quiet, it does not crack like a whip.
        if (!under && !wet) v[i].multiplyScalar(Math.exp(-2.2 * h));
        p[i].addScaledVector(v[i], h);
      }
      for (let k = 0; k < 7; k++) {
        for (let i = 0; i < BEADS - 1; i++) {
          sc.subVectors(p[i + 1], p[i]);
          const l = sc.length();
          if (l < 1e-6) continue;
          const e = (l - rod) / l;
          const w0 = i === 0 ? 0 : i + 1 === BEADS - 1 ? 1 : 0.5;
          const w1 = i + 1 === BEADS - 1 ? 0 : i === 0 ? 1 : 0.5;
          p[i].addScaledVector(sc, e * w0);
          p[i + 1].addScaledVector(sc, -e * w1);
        }
        // Stiff enough to run in wide curves: every other bead keeps its distance.
        for (let i = 0; i < BEADS - 2; i++) {
          sc.subVectors(p[i + 2], p[i]);
          const l = sc.length();
          const e = 1.66 * rod - l;
          if (e <= 0 || l < 1e-6) continue;
          sc.multiplyScalar((0.2 * e) / l);
          if (i > 0) p[i].sub(sc);
          if (i + 2 < BEADS - 1) p[i + 2].add(sc);
        }
        if (under) continue;
        // On the deck, or on the water beside it, but not through either.
        for (let i = 1; i < BEADS - 1; i++) {
          sc.subVectors(p[i], at).applyQuaternion(q2);
          const on = Math.abs(sc.z) < 1 && Math.abs(sc.x) < this.half(sc.z);
          const floor = on ? this.deck(sc.x, sc.z) + 0.006 : -0.05;
          if (sc.y < floor) p[i].addScaledVector(se, floor - sc.y);
        }
      }
      for (let i = 1; i < BEADS - 1; i++) {
        v[i].subVectors(p[i], o[i]).divideScalar(h);
        if (v[i].lengthSq() > 900) v[i].setLength(30);
      }
    }
    p[0].copy(a);
    p[BEADS - 1].copy(b);
    this.draw(back);
  }
  /** Lie as if it had always lain here. */
  reset(): void {
    this.fresh = true;
  }
  setDeck(top: (x: number, z: number) => number, half: (z: number) => number): void {
    this.deck = top;
    this.half = half;
    this.fresh = true;
  }
  private draw(back: THREE.Quaternion): void {
    const { p } = this;
    const pos = this.mesh.geometry.attributes.position as THREE.BufferAttribute;
    const nor = this.mesh.geometry.attributes.normal as THREE.BufferAttribute;
    sd.set(0.31, 0.9, 0.29);
    for (let r = 0; r < this.rings; r++) {
      const i = r >> 1;
      const next = p[Math.min(BEADS - 1, i + 1)];
      const prev = p[Math.max(0, r & 1 ? i : i - 1)];
      sa.copy(p[i]);
      if (r & 1) {
        // Halfway between two beads, on the curve through four.
        const far0 = p[Math.max(0, i - 1)];
        const far1 = p[Math.min(BEADS - 1, i + 2)];
        sa.addVectors(p[i], next).multiplyScalar(0.5625).addScaledVector(far0, -0.0625).addScaledVector(far1, -0.0625);
      }
      sb.subVectors(next, prev);
      if (sb.lengthSq() < 1e-10) sb.set(0, 0, 1);
      sb.normalize().applyQuaternion(back);
      sa.applyQuaternion(back);
      // Carry the ring's own "up" along the cord, so it does not twist.
      sd.addScaledVector(sb, -sd.dot(sb));
      if (sd.lengthSq() < 1e-6) sd.set(sb.y, sb.z, sb.x).addScaledVector(sb, -(sb.y * sb.x + sb.z * sb.y + sb.x * sb.z));
      sd.normalize();
      se.crossVectors(sb, sd);
      for (let j = 0; j < ROUND; j++) {
        const an = (j / ROUND) * Math.PI * 2;
        const c = Math.cos(an);
        const s = Math.sin(an);
        const k = r * ROUND + j;
        const nx = sd.x * c + se.x * s;
        const ny = sd.y * c + se.y * s;
        const nz = sd.z * c + se.z * s;
        nor.setXYZ(k, nx, ny, nz);
        pos.setXYZ(k, sa.x + nx * 0.0036, sa.y + ny * 0.0036, sa.z + nz * 0.0036);
      }
    }
    pos.needsUpdate = true;
    nor.needsUpdate = true;
  }
}
const q2 = new THREE.Quaternion();

// ------------------------------------------------------- hair, hems, a shirt --

export type Hangers = {
  /**
   * After the head and the thighs are where they are: lets everything soft hang
   * from them and turns its bones. `turn` brings the figure's space into one that
   * is turned like the world and goes along with him; `down` and `wind` are in that one.
   */
  step(turn: THREE.Quaternion, down: THREE.Vector3, wind: THREE.Vector3, dt: number): void;
  reset(): void;
};

export function createHangers(rig: Rig): Hangers {
  const { at, restP, Q, P, place } = rig;
  const tail = (from: string, to: THREE.Vector3): THREE.Vector3 => to.clone().sub(restP[at[from]]);
  const hairEnd = restP[at.hair_3].clone().add(restP[at.hair_3]).sub(restP[at.hair_2]).add(new THREE.Vector3(0, -0.006, -0.006));
  const hair = new Strand(
    [at.hair_1, at.hair_2, at.hair_3],
    [tail("hair_1", restP[at.hair_2]), tail("hair_2", restP[at.hair_3]), tail("hair_3", hairEnd)],
    150, 7, 0.95, 5.2, 0.62,
  );
  const hung: { strand: Strand; from: number }[] = SIDES.map((s) => ({
    strand: new Strand([at[`cuff_${s}`]], [restP[at[`shin_${s}`]].clone().sub(restP[at[`thigh_${s}`]]).normalize().multiplyScalar(0.17)], 420, 9, 0.5, 9, 0.24),
    from: at[`thigh_${s}`],
  }));
  // The tails of an open shirt: light, and quick to fly.
  for (const h of ["hem_F", "hem_B"]) {
    if (at[h] !== undefined) hung.push({ strand: new Strand([at[h]], [new THREE.Vector3(0, -0.2, 0)], 130, 8, 0.9, 6, 0.5), from: at.chest });
  }
  const root = new THREE.Vector3();
  const held = new THREE.Quaternion();
  const back = new THREE.Quaternion();
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const v2 = new THREE.Vector3();
  /** Turn a strand's bones so that they lie along its points. */
  function bendTo(st: Strand, base: number): void {
    v0.copy(root);
    st.bones.forEach((b, i) => {
      v1.subVectors(st.p[i], v0).applyQuaternion(back).normalize();
      v2.copy(st.rest[i]).applyQuaternion(Q[base]).normalize();
      Q[b].setFromUnitVectors(v2, v1).multiply(Q[base]);
      v0.copy(st.p[i]);
    });
  }
  return {
    step(turn, down, wind, dt) {
      back.copy(turn).invert();
      for (const h of hair.bones) {
        Q[h].copy(Q[at.head]);
        place(h);
      }
      root.copy(P[at.hair_1]).applyQuaternion(turn);
      held.copy(turn).multiply(Q[at.head]);
      hair.step(root, held, down, wind, dt);
      bendTo(hair, at.head);
      for (const { strand, from } of hung) {
        const b = strand.bones[0];
        place(b);
        root.copy(P[b]).applyQuaternion(turn);
        held.copy(turn).multiply(Q[from]);
        strand.step(root, held, down, wind, dt);
        bendTo(strand, from);
      }
    },
    reset() {
      hair.reset();
      for (const h of hung) h.strand.reset();
    },
  };
}
