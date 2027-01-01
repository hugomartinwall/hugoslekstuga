/**
 * What they hold: a cup, a rod, a guitar, last week's paper. Each is made
 * here of a few boxes and tubes, once, and drawn as often as it is needed
 * in one go. Where it is follows from the hands: puppet.ts says where those
 * are and what they are at. By night it has the light of whoever holds it:
 * the lamps nearest to the one who looks do not reach across a street.
 */
import * as THREE from "three";
import type { Busy, Person } from "../../sim/people";
import { litEach } from "../lamps";
import { dress } from "../light";
import { receives } from "../shade";
import { mix, type Frame } from "./bones";
import type { Puppet, State } from "./puppet";

export type Props = {
  begin(): void;
  /** Posed anew: puts into his hands what he has in them, and remembers how. `at`: where the figure stands. */
  /** The ball that is in the air: once for each game. */
  ball(s: State, p: Person, far: number): void;
  hold(s: State, p: Person, puppet: Puppet, f: Frame, at: THREE.Matrix4, far: number): void;
  /** Not posed this time: as it was. */
  again(s: State, p: Person, at: THREE.Matrix4, far: number): void;
  end(): void;
  readonly stats: { triangles: number; calls: number };
  dispose(): void;
};

type Thing = "cup" | "juice" | "bottle" | "rod" | "line" | "guitar" | "book" | "paper" | "tray" | "broom" | "hammer" | "knife" | "brush" | "boule" | "phone" | "glass" | "pad" | "pencil" | "plane" | "wax" | "ball";
/** How far off one still sees it, m; and the most of them at once. */
const FAR: Readonly<Record<Thing, number>> = { cup: 22, juice: 26, bottle: 24, rod: 60, line: 34, guitar: 60, book: 30, paper: 45, tray: 45, broom: 50, hammer: 26, knife: 16, brush: 20, boule: 22, phone: 20, glass: 26, pad: 26, pencil: 10, plane: 26, wax: 14, ball: 90 };
const ROOM = 14;

// ------------------------------------------------------------- how they look

const v = new THREE.Vector3();
class Made {
  p: number[] = [];
  n: number[] = [];
  c: number[] = [];
  i: number[] = [];
  /** Puts a piece in, coloured, where it belongs. */
  add(g: THREE.BufferGeometry, hex: string, x = 0, y = 0, z = 0, rx = 0, ry = 0, rz = 0, sx = 1, sy = 1, sz = 1): this {
    const m = new THREE.Matrix4().compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(rx, ry, rz)), new THREE.Vector3(sx, sy, sz));
    const nm = new THREE.Matrix3().getNormalMatrix(m);
    const c = new THREE.Color(hex);
    const at = this.p.length / 3;
    const { position, normal } = g.attributes;
    for (let k = 0; k < position.count; k++) {
      v.fromBufferAttribute(position, k).applyMatrix4(m);
      this.p.push(v.x, v.y, v.z);
      v.fromBufferAttribute(normal, k).applyMatrix3(nm).normalize();
      this.n.push(v.x, v.y, v.z);
      this.c.push(c.r, c.g, c.b);
    }
    const ix = g.index;
    for (let k = 0; k < (ix ? ix.count : position.count); k++) this.i.push(at + (ix ? ix.getX(k) : k));
    g.dispose();
    return this;
  }
  done(): THREE.BufferGeometry {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.Float32BufferAttribute(this.p, 3));
    g.setAttribute("normal", new THREE.Float32BufferAttribute(this.n, 3));
    g.setAttribute("color", new THREE.Float32BufferAttribute(this.c, 3));
    g.setIndex(this.i);
    return g;
  }
}
const box = (x: number, y: number, z: number): THREE.BufferGeometry => new THREE.BoxGeometry(x, y, z);
const tube = (top: number, foot: number, long: number, sides = 8, open = false): THREE.BufferGeometry => new THREE.CylinderGeometry(top, foot, long, sides, 1, open);
/** Turned on a lathe: radius and height by twos, from the foot up. */
const turned = (q: readonly (readonly [number, number])[], sides = 10): THREE.BufferGeometry => new THREE.LatheGeometry(q.map(([r, y]) => new THREE.Vector2(r, y)), sides);

const cup = (m: Made, x = 0, y = 0, z = 0): Made =>
  m.add(turned([[0.001, 0], [0.026, 0], [0.036, 0.03], [0.039, 0.078], [0.035, 0.078], [0.033, 0.064]]), "#f3ede0", x, y, z).add(new THREE.CircleGeometry(0.034, 10), "#4a2c1a", x, y + 0.066, z, -Math.PI / 2).add(new THREE.TorusGeometry(0.02, 0.005, 5, 8), "#f3ede0", x + 0.05, y + 0.042, z);

/** Which way each lies: said where it is held, below. */
const MAKE: Readonly<Record<Thing, () => THREE.BufferGeometry>> = {
  cup: () => cup(new Made()).done(),
  juice: () => new Made().add(turned([[0.001, 0], [0.028, 0], [0.034, 0.125], [0.031, 0.125], [0.03, 0.11]]), "#e98a2b").add(new THREE.CircleGeometry(0.031, 10), "#f4a93f", 0, 0.112, 0, -Math.PI / 2).add(tube(0.004, 0.004, 0.17, 5), "#e4573d", 0.008, 0.115, 0, 0, 0, -0.22).done(),
  bottle: () => new Made().add(turned([[0.001, 0], [0.03, 0], [0.031, 0.115], [0.026, 0.14], [0.013, 0.17], [0.0125, 0.225], [0.015, 0.228], [0.015, 0.238], [0.009, 0.238]]), "#5a3517").add(turned([[0.0316, 0.035], [0.0316, 0.095]]), "#e9dcb8").done(),
  // Along +z, from the hand that has the reel.
  rod: () => {
    const m = new Made().add(tube(0.013, 0.015, 0.5, 7), "#b98d5c", 0, 0, -0.08, Math.PI / 2).add(tube(0.03, 0.03, 0.03, 9), "#39424a", 0, -0.045, 0.04, 0, 0, Math.PI / 2).add(box(0.012, 0.04, 0.03), "#39424a", 0, -0.02, 0.04);
    // It bends a little under its own weight.
    for (let i = 0; i < 6; i++) {
      const a = 0.17 + i * 0.4;
      const r0 = 0.008 - i * 0.0011;
      const y = (z: number): number => -0.022 * z * z;
      const z1 = a + 0.4;
      m.add(tube(r0 - 0.0011, r0, Math.hypot(0.4, y(z1) - y(a)), 6, true), i % 2 ? "#3d2c22" : "#6b3f26", 0, (y(a) + y(z1)) / 2, (a + z1) / 2, Math.PI / 2 - Math.atan2(y(z1) - y(a), 0.4));
    }
    return m.done();
  },
  // One metre of it, downwards.
  line: () => new Made().add(tube(0.0022, 0.0022, 1, 3, true), "#dfe8ea", 0, -0.5, 0).done(),
  // The neck along +x, its front +z, and the hole where the middle of it is.
  guitar: () => {
    const m = new Made();
    const wood = "#c98a45";
    const side = "#7a4522";
    m.add(tube(0.186, 0.186, 0.092, 20), side, -0.13, 0, 0, Math.PI / 2, 0, 0, 1, 1, 1).add(tube(0.142, 0.142, 0.092, 18), side, 0.12, 0, 0, Math.PI / 2);
    m.add(new THREE.CircleGeometry(0.183, 20), wood, -0.13, 0, 0.0465).add(new THREE.CircleGeometry(0.139, 18), wood, 0.12, 0, 0.0468);
    m.add(new THREE.CircleGeometry(0.046, 14), "#1d120b", 0.045, 0, 0.0478).add(box(0.022, 0.13, 0.01), "#2c1a10", -0.17, 0, 0.05).add(box(0.34, 0.052, 0.022), "#3a2314", 0.4, 0, 0.045).add(box(0.15, 0.07, 0.018), side, 0.64, 0, 0.038, 0, 0.12, 0);
    for (let i = 0; i < 3; i++) for (const s of [-1, 1]) m.add(box(0.014, 0.022, 0.012), "#e8e0cc", 0.6 + i * 0.04, s * 0.045, 0.034);
    m.add(box(0.74, 0.03, 0.002), "#d8d2c0", 0.19, 0, 0.0585);
    return m.done();
  },
  // Open, its back away from him: he looks along -z.
  book: () => {
    const m = new Made();
    for (const s of [-1, 1]) m.add(box(0.148, 0.212, 0.006), "#8f3a2c", s * 0.071, 0, -0.012, 0, s * -0.24, 0).add(box(0.138, 0.2, 0.012), "#f4eede", s * 0.069, 0, -0.002, 0, s * -0.24, 0);
    return m.done();
  },
  paper: () => {
    const m = new Made();
    for (const s of [-1, 1]) {
      const a = s * -0.16;
      m.add(box(0.29, 0.4, 0.002), "#e9e4d6", s * 0.144, 0, 0, 0, a, 0);
      for (const f of [-1, 1]) {
        m.add(box(0.23, 0.035, 0.001), "#3b3a38", s * 0.144, 0.155, f * 0.002 + 0, 0, a, 0);
        for (let i = 0; i < 6; i++) m.add(box(0.105, 0.012, 0.001), "#9b978c", s * 0.144 + (i % 2 ? 0.062 : -0.062), 0.105 - (i >> 1) * 0.026, f * 0.002 + (i % 2 ? 0.062 : -0.062) * Math.sin(-a), 0, a, 0);
        m.add(box(0.21, 0.13, 0.001), f * s > 0 ? "#7d8a92" : "#a89c88", s * 0.144, -0.09, f * 0.002, 0, a, 0);
      }
    }
    return m.done();
  },
  tray: () => {
    const m = new Made().add(turned([[0.001, 0], [0.165, 0], [0.185, 0.014], [0.18, 0.016], [0.16, 0.006], [0.001, 0.006]], 18), "#b9bec2");
    cup(m, -0.06, 0.007, 0.05);
    m.add(turned([[0.001, 0], [0.028, 0], [0.034, 0.125], [0.001, 0.12]]), "#e98a2b", 0.07, 0.007, 0.03).add(turned([[0.001, 0], [0.028, 0], [0.034, 0.125], [0.001, 0.12]]), "#d7e6df", 0.0, 0.007, -0.08);
    return m.done();
  },
  // The stick along +y from the floor up, the head across.
  broom: () => new Made().add(tube(0.012, 0.013, 1.32, 7), "#c49a5e", 0, 0.8, 0).add(box(0.3, 0.045, 0.05), "#a4413a", 0, 0.145, 0).add(box(0.31, 0.12, 0.055), "#d8b45e", 0, 0.065, 0, 0, 0, 0, 1, 1, 1).done(),
  // Handles along +y, out of the fist on the thumb's side; +z is where the knuckles go.
  hammer: () => new Made().add(tube(0.011, 0.014, 0.3, 7), "#b58450", 0, 0.08, 0).add(box(0.026, 0.028, 0.1), "#5c6369", 0, 0.225, 0.008).done(),
  knife: () => new Made().add(box(0.018, 0.12, 0.026), "#3a2a20", 0, 0, 0).add(box(0.003, 0.19, 0.034), "#cfd6d9", 0, 0.15, 0.002).done(),
  brush: () => new Made().add(tube(0.007, 0.01, 0.17, 6), "#c98a4a", 0, 0.05, 0).add(box(0.05, 0.03, 0.016), "#9aa1a5", 0, 0.145, 0).add(box(0.046, 0.05, 0.014), "#2f7c80", 0, 0.183, 0).done(),
  boule: () => new Made().add(new THREE.SphereGeometry(0.038, 12, 9), "#aeb6bb").done(),
  phone: () => new Made().add(box(0.074, 0.15, 0.009), "#22262b").add(box(0.066, 0.138, 0.002), "#7fb4c9", 0, 0, 0.005).done(),
  glass: () => {
    const m = new Made();
    for (const s of [-1, 1]) m.add(tube(0.017, 0.017, 0.06, 9), "#23282c", s * 0.033, 0, 0.0, Math.PI / 2).add(tube(0.027, 0.021, 0.075, 10), "#2d3439", s * 0.036, 0, 0.066, Math.PI / 2).add(new THREE.CircleGeometry(0.023, 10), "#7f9fb0", s * 0.036, 0, 0.1045);
    return m.add(box(0.05, 0.02, 0.03), "#23282c", 0, 0, 0.03).done();
  },
  pad: () => new Made().add(box(0.21, 0.29, 0.008), "#7a5a3a").add(box(0.2, 0.275, 0.004), "#f5f0e2", 0, 0, 0.006).add(box(0.09, 0.05, 0.001), "#5f7f96", -0.02, 0.03, 0.009).add(box(0.13, 0.012, 0.001), "#b86a45", 0.01, -0.03, 0.009).done(),
  ball: () => {
    // White, with a band of yellow and one of blue.
    const m = new Made().add(new THREE.SphereGeometry(0.108, 14, 10), "#f6f2e6");
    return m.add(new THREE.SphereGeometry(0.1095, 14, 4, 0, Math.PI * 2, 1.05, 0.42), "#f0b72f").add(new THREE.SphereGeometry(0.1095, 14, 4, 0, Math.PI * 2, 1.68, 0.42), "#2f77b8").done();
  },
  wax: () => new Made().add(box(0.05, 0.075, 0.03), "#f1ead6").done(),
  pencil: () => new Made().add(tube(0.004, 0.004, 0.15, 5), "#e2b33f", 0, 0.03, 0).done(),
  plane: () => new Made().add(box(0.07, 0.045, 0.31), "#a9733f").add(box(0.026, 0.06, 0.03), "#5d3a20", 0, 0.045, -0.09).add(tube(0.017, 0.014, 0.045, 8), "#5d3a20", 0, 0.043, 0.09).done(),
};

/** What belongs to which work. A guest of the bar has a bottle, and a child never a cup. */
function thingOf(s: State, p: Person): Thing | null {
  const b: Busy | string = s.busy;
  switch (b) {
    case "cup":
      return /baren|skalen/.test(p.id) && p.look !== 4 && p.look !== 5 ? "bottle" : p.look === 4 || p.look === 5 || p.own % 1 < 0.35 ? "juice" : "cup";
    case "rod":
    case "guitar":
    case "book":
    case "paper":
    case "tray":
    case "broom":
    case "hammer":
    case "knife":
    case "brush":
    case "boule":
    case "glass":
    case "plane":
    case "wax":
      return b;
    case "draw":
      return "pad";
    default:
      return p.busy === "phone" && p.does === "stand" ? "phone" : null;
  }
}

export function createProps(group: THREE.Group): Props {
  const mat = receives(litEach(dress(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.62, metalness: 0, side: THREE.DoubleSide }))), true);
  mat.name = "people-things";
  const meshes = new Map<Thing, THREE.InstancedMesh>();
  const stats = { triangles: 0, calls: 0 };
  const m = new THREE.Matrix4();
  const world = new THREE.Matrix4();

  function madeOf(t: Thing): THREE.InstancedMesh {
    let mesh = meshes.get(t);
    if (!mesh) {
      mesh = new THREE.InstancedMesh(MAKE[t](), mat, ROOM);
      mesh.name = `people-${t}`;
      mesh.frustumCulled = false;
      mesh.matrixAutoUpdate = false;
      mesh.castShadow = false;
      mesh.visible = false;
      mesh.count = 0;
      mesh.geometry.setAttribute("aLit", new THREE.InstancedBufferAttribute(new Float32Array(ROOM * 3), 3));
      group.add(mesh);
      meshes.set(t, mesh);
    }
    return mesh;
  }
  // One of them is there from the start: so the stage can have their program made before anybody is seen.
  madeOf("cup");
  function put(t: Thing, w: THREE.Matrix4, { lit }: State): void {
    const mesh = madeOf(t);
    if (mesh.count >= ROOM) return;
    mesh.geometry.attributes.aLit.setXYZ(mesh.count, lit[0], lit[1], lit[2]);
    mesh.setMatrixAt(mesh.count++, w);
  }

  // ---- the hands, in his own axes
  const along = new THREE.Vector3();
  const back = new THREE.Vector3();
  const thumb = new THREE.Vector3();
  const grip = new THREE.Vector3();
  const other = new THREE.Vector3();
  const X = new THREE.Vector3();
  const Y = new THREE.Vector3();
  const Z = new THREE.Vector3();
  const O = new THREE.Vector3();
  function fist(puppet: Puppet, f: Frame, i: 0 | 1, out: THREE.Vector3): void {
    const { bones: b } = puppet;
    const h = f.arms[i].c;
    const q = f.palms[i];
    b.spin(h, q.x[0], q.x[1], q.x[2]);
    along.set(b.x, b.y, b.z);
    b.spin(h, q.y[0], q.y[1], q.y[2]);
    back.set(b.x, b.y, b.z);
    b.spin(h, q.fold[0], q.fold[1], q.fold[2]);
    thumb.set(b.x, b.y, b.z).multiplyScalar(i ? -1 : 1);
    out.set(b.p[h * 3], b.p[h * 3 + 1], b.p[h * 3 + 2]).addScaledVector(along, q.reach * 1.02).addScaledVector(back, -0.026);
  }
  /** Its y along `y`, its z as near to `z` as that lets it. */
  function lay(o: THREE.Vector3, y: THREE.Vector3, z: THREE.Vector3): void {
    Y.copy(y).normalize();
    X.crossVectors(Y, z);
    if (X.lengthSq() < 1e-6) X.set(1, 0, 0);
    X.normalize();
    Z.crossVectors(X, Y);
    m.makeBasis(X, Y, Z).setPosition(o);
  }
  const up = new THREE.Vector3(0, 1, 0);
  const turned1 = new THREE.Euler();
  const a = new THREE.Vector3();
  const c = new THREE.Vector3();

  function where(t: Thing, puppet: Puppet, f: Frame): boolean {
    const { bones: b, work: w } = puppet;
    const { p: P } = b;
    const head = f.kept[2];
    fist(puppet, f, 1, grip);
    switch (t) {
      case "cup":
      case "juice":
      case "bottle": {
        // Upright whatever the hand does, and tipped towards his mouth when it is there.
        const high = t === "cup" ? 0.042 : t === "juice" ? 0.055 : 0.075;
        a.set(0.25 * w.tip, 1, -(t === "bottle" ? 1.5 : 0.85) * w.tip);
        c.set(-0.4, 0, -1);
        O.copy(grip).addScaledVector(a.normalize(), -high);
        lay(O, a, c);
        return true;
      }
      case "rod":
        fist(puppet, f, 0, other);
        Z.subVectors(other, grip);
        Z.normalize();
        X.crossVectors(up, Z).normalize();
        Y.crossVectors(Z, X);
        m.makeBasis(X, Y, Z).setPosition(grip);
        return true;
      case "guitar": {
        fist(puppet, f, 0, other);
        b.spin(f.kept[1], 0, 0, 1);
        c.set(b.x, b.y * 0.5, b.z).normalize();
        O.copy(grip).addScaledVector(c, -0.075);
        O.x += 0.05;
        X.subVectors(other, O);
        X.addScaledVector(c, -X.dot(c)).normalize();
        Z.copy(c).addScaledVector(X, -c.dot(X)).normalize();
        Y.crossVectors(Z, X);
        m.makeBasis(X, Y, Z).setPosition(O);
        return true;
      }
      case "book":
      case "paper":
      case "glass": {
        fist(puppet, f, 0, other);
        O.addVectors(grip, other).multiplyScalar(0.5);
        if (t === "glass") {
          b.spin(head, 0, f.eyes - f.rest[head * 3 + 1], 0.1);
          O.set(P[head * 3] + b.x, P[head * 3 + 1] + b.y, P[head * 3 + 2] + b.z);
          b.spin(head, 0, 0, 1);
          Z.set(b.x, b.y, b.z);
          O.addScaledVector(Z, 0.03);
        } else {
          O.y += t === "paper" ? 0.06 : 0.035;
          // It faces him.
          Z.set(P[head * 3] - O.x, P[head * 3 + 1] + 0.07 - O.y, P[head * 3 + 2] + 0.06 - O.z);
        }
        Z.normalize();
        X.crossVectors(up, Z).normalize();
        Y.crossVectors(Z, X);
        m.makeBasis(X, Y, Z).setPosition(O);
        return true;
      }
      case "tray":
        fist(puppet, f, 0, other);
        O.copy(other).addScaledVector(back, -0.012);
        O.y += 0.012;
        lay(O, up, c.set(0, 0, 1));
        return true;
      case "broom": {
        fist(puppet, f, 0, other);
        // From the hand above through the one below, down to the floor.
        Y.subVectors(grip, other).normalize();
        const long = Math.max(0.6, grip.y / Math.max(0.35, Y.y));
        O.copy(grip).addScaledVector(Y, -long);
        lay(O, Y, c.set(0.2, 0, 1));
        return true;
      }
      case "hammer":
      case "brush":
      case "knife":
        lay(grip, thumb, along);
        return true;
      case "boule":
        m.makeTranslation(grip.x, grip.y, grip.z);
        return true;
      case "wax":
        lay(O.copy(grip).addScaledVector(back, -0.008), along, back);
        return true;
      case "phone": {
        // In the hand that is higher up.
        fist(puppet, f, 0, other);
        if (P[f.arms[1].c * 3 + 1] > P[f.arms[0].c * 3 + 1]) fist(puppet, f, 1, other);
        O.copy(other).addScaledVector(back, -0.012);
        Z.set(P[head * 3] - O.x, P[head * 3 + 1] + 0.07 - O.y, P[head * 3 + 2] - O.z).normalize();
        X.crossVectors(up, Z).normalize();
        Y.crossVectors(Z, X);
        m.makeBasis(X, Y, Z).setPosition(O);
        return true;
      }
      case "pad": {
        fist(puppet, f, 0, other);
        O.set(mix(grip.x, other.x, 0.55), Math.min(grip.y, other.y) - 0.01, mix(grip.z, other.z, 0.5) + 0.03);
        Z.set(-O.x, 1, -0.55).normalize();
        X.crossVectors(c.set(0, 0.5, 1), Z).normalize();
        Y.crossVectors(Z, X);
        m.makeBasis(X, Y, Z).setPosition(O);
        return true;
      }
      case "plane":
        fist(puppet, f, 0, other);
        O.addVectors(grip, other).multiplyScalar(0.5);
        O.y = Math.min(grip.y, other.y) - 0.045;
        lay(O, up, c.subVectors(other, grip).setY(0).add(a.set(0, 0, 0.3)));
        return true;
      default:
        return false;
    }
  }

  function draw(s: State, at: THREE.Matrix4, far: number): void {
    const t = s.thing as Thing | null;
    if (!t || far > FAR[t] || s.busyOn < 0.6) return;
    m.fromArray(s.held);
    world.multiplyMatrices(at, m);
    put(t, world, s);
    if (t === "rod" && far < FAR.line) {
      // From the top of it to the water, or as far down as one can see it.
      v.set(0, -0.145, 2.56).applyMatrix4(world);
      const long = Math.min(v.y > 0.1 ? v.y : 2, 9);
      m.makeScale(1, long, 1).setPosition(v);
      put("line", m, s);
    }
  }

  /** What nobody has in his hands just now: the ball they play with. */
  function loose(s: State, p: Person, far: number): void {
    if (!p.ball || far > FAR.ball) return;
    turned1.set(p.since * 5.1, p.since * 2.3, 0);
    m.makeRotationFromEuler(turned1).setPosition(p.ball[0], p.ball[1], p.ball[2]);
    put("ball", m, s);
  }

  return {
    stats,
    begin() {
      for (const mesh of meshes.values()) mesh.count = 0;
    },
    ball: loose,
    hold(s, p, puppet, f, at, far) {
      const t = thingOf(s, p);
      s.thing = t;
      if (!t || far > FAR[t] || !where(t, puppet, f)) {
        s.thing = null;
        return;
      }
      m.toArray(s.held);
      draw(s, at, far);
    },
    again: (s, _p, at, far) => draw(s, at, far),
    end() {
      stats.triangles = stats.calls = 0;
      for (const mesh of meshes.values()) {
        mesh.visible = mesh.count > 0;
        if (!mesh.count) continue;
        mesh.instanceMatrix.needsUpdate = true;
        mesh.geometry.attributes.aLit.needsUpdate = true;
        stats.calls++;
        stats.triangles += (mesh.count * (mesh.geometry.index?.count ?? 0)) / 3;
      }
    },
    dispose() {
      for (const mesh of meshes.values()) {
        mesh.geometry.dispose();
        mesh.dispose();
      }
      mat.dispose();
    },
  };
}
