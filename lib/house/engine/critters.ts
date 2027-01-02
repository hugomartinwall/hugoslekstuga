/**
 * Who flies and crawls in the garden: three butterflies, a bumblebee, a ladybird
 * and a snail. They are life size, so to them the house is one more thing to sit
 * on. Nobody steers them from outside: each picks a flower, goes there in its
 * own way, and leaves when it has had enough or when a hand comes near.
 */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import { clamp, drift, mix, smooth, Spring, sway } from "./motion";
import { restOf, UP, type LifeContext, type Mood, type Room } from "./room";

const q1 = new THREE.Quaternion();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();
const AHEAD = new THREE.Vector3(0, 0, 1);

/**
 * Somewhere to sit. `foot` is where its flower grows: it sways with it. What
 * people built does not, and some of it has a wall behind: that is flown to by
 * way of `by`, out in the open.
 */
type Perch = { at: THREE.Vector3; foot?: THREE.Vector3; on?: THREE.Object3D; by?: THREE.Vector3; taken: boolean; /** Who is there when somebody comes. */ first?: string };

/** What is in the way: the house from the ground to the vane, and a good step round it. */
const HOUSE = { x0: -4.6, x1: 5.6, top: 12.4, z0: -3.4, z1: 3.1 };
/** How high it is there: its roof has two sides. */
const roof = (x: number): number => Math.max(8, HOUSE.top - 0.9 * Math.abs(x));
/** Is the house between here and there? `near` is how close to it they may come. */
export function throughHouse(a: THREE.Vector3, b: THREE.Vector3, near = 0): boolean {
  for (let i = 1; i < 16; i++) {
    const k = i / 16;
    const [x, y, z] = [mix(a.x, b.x, k), mix(a.y, b.y, k), mix(a.z, b.z, k)];
    if (x > HOUSE.x0 + near && x < HOUSE.x1 - near && y < roof(x) - near && z > HOUSE.z0 + near && z < HOUSE.z1 - near) return true;
  }
  return false;
}

/** The middle of the top of its widest piece, as the thing itself has it: of a letter, not of the cords it hangs in. */
export function topOf(o: THREE.Object3D): THREE.Vector3 | null {
  const box = new THREE.Box3();
  const piece = new THREE.Box3();
  const way = new THREE.Matrix4();
  o.updateWorldMatrix(true, true);
  const home = o.matrixWorld.clone().invert();
  o.traverse((c) => {
    const g = (c as THREE.Mesh).geometry;
    if (!g) return;
    if (!g.boundingBox) g.computeBoundingBox();
    piece.copy(g.boundingBox as THREE.Box3).applyMatrix4(way.multiplyMatrices(home, c.matrixWorld));
    if (box.isEmpty() || piece.max.x - piece.min.x > box.max.x - box.min.x) box.copy(piece);
  });
  return box.isEmpty() ? null : new THREE.Vector3((box.min.x + box.max.x) / 2, box.max.y, (box.min.z + box.max.z) / 2);
}

/** The flower heads of the meadow and what else there is to sit on, as far as it has arrived. */
function perches(models: Map<string, LoadedModel>, own: Room): Perch[] {
  const out: Perch[] = [];
  for (const [name, a] of Object.entries(models.get("meadow")?.info.anchors ?? {})) {
    if (!name.startsWith("perch:")) continue;
    const at = new THREE.Vector3().fromArray(a.at);
    // one that grows behind an open door is no use to anybody, and one straight behind the house cannot be left again
    const behind = at.z < HOUSE.z0 && at.x > HOUSE.x0 && at.x < HOUSE.x1;
    if (!behind && !throughHouse(at, at)) out.push({ at, foot: new THREE.Vector3().fromArray(a.foot as number[]), taken: false });
  }
  for (const [, a] of own.anchors("perch:")) {
    const at = new THREE.Vector3().fromArray(a.at);
    out.push({ at, by: at.clone().addScaledVector(new THREE.Vector3().fromArray((a.out as number[]) ?? [0, 1, 0]), 1.7), taken: false, first: a.first as string | undefined });
  }
  // and the letters of the name, which hang: round ones and flat ones, no points
  const letters = models.get("letters");
  for (const name of ["a3", "b4", "b1"]) {
    const o = letters?.parts.get(name);
    const at = o && topOf(o);
    if (at) out.push({ at, on: o, taken: false, first: name === "a3" ? "butterfly_a" : undefined });
  }
  return out;
}

/** Where that perch is at this moment. */
function spot(p: Perch, t: number, out: THREE.Vector3): THREE.Vector3 {
  out.copy(p.at);
  if (p.on) return p.on.localToWorld(out);
  if (p.foot) {
    sway(p.foot.x, p.foot.z, p.at.y - p.foot.y, t, breeze);
    out.x += breeze.x;
    out.z += breeze.z;
  }
  return out;
}
const breeze = { x: 0, z: 0 };

/** What butterflies and bumblebees have in common: a place they are at, and one they are going to. */
class Flier {
  at = new THREE.Vector3();
  v = new THREE.Vector3();
  yaw = 0;
  bank = 0;
  /** In the air, or the seconds it means to stay where it is. */
  flying = false;
  stays = 0;
  perch: Perch | null = null;
  private goal = new THREE.Vector3();
  /** Where it passes on the way, the next one last. */
  private stops = [new THREE.Vector3(), new THREE.Vector3()];
  private left = 0;
  constructor(
    readonly seed: number,
    readonly stand: number,
    readonly ways: { speed: number; wander: number; quick: number; answers: number },
  ) {}

  /** Off to somewhere else. `n` chooses where; near ones and far ones alike. */
  leave(all: Perch[], n: number): boolean {
    const free = all.filter((p) => !p.taken);
    if (!free.length) return false;
    const next = free[Math.floor(Math.abs(Math.sin(n * 12.9898 + this.seed * 78.233) * 43758.5453) % free.length)];
    if (this.perch) this.perch.taken = false;
    this.perch = next;
    next.taken = true;
    spot(next, 0, this.goal);
    this.left = 0;
    if (next.by) this.stops[this.left++].copy(next.by);
    // past the front of the house, where it can be seen
    if (throughHouse(this.at, next.by ?? this.goal)) this.stops[this.left++].set(clamp((this.at.x + this.goal.x) / 2, -2, 3), clamp(Math.max(this.at.y, this.goal.y) + 0.6, 4, 9), 5.4);
    this.v.set(0, 1.6, 0.5);
    this.flying = true;
    return true;
  }

  /** One step through the air. True when it is there. */
  fly(t: number, dt: number): boolean {
    if (!this.perch) return false;
    spot(this.perch, t, this.goal).y += this.stand;
    const stop = this.left > 0 ? this.stops[this.left - 1] : this.goal;
    const to = v1.copy(stop).sub(this.at);
    let far = to.length();
    if (this.left > 0) {
      const next = this.left > 1 ? this.stops[this.left - 2] : this.goal;
      if (far < 1 || (this.at.z > HOUSE.z1 && !throughHouse(this.at, next))) this.left--;
      far += 3; // it does not slow down for a corner
    }
    const { speed, wander, quick, answers } = this.ways;
    const loose = wander * smooth(0.25, 2.4, far);
    to.multiplyScalar(Math.min(speed, 0.5 + far * 1.15) / Math.max(1e-4, to.length()));
    // never straight, and up a little more often than down
    to.x += loose * drift(t * quick, this.seed);
    to.y += loose * (0.9 * drift(t * quick * 1.4, this.seed + 0.31) + 0.25);
    to.z += loose * 0.7 * drift(t * quick * 0.9, this.seed + 0.57);
    this.v.lerp(to, 1 - Math.exp(-dt * answers));
    this.at.addScaledVector(this.v, dt);
    // it keeps its distance to the house, in front of it or behind it, until it is there
    if ((this.left > 0 || !this.perch.by) && throughHouse(this.at, this.at)) this.at.z += ((this.at.z < -1.5 ? HOUSE.z0 : HOUSE.z1) - this.at.z) * (1 - Math.exp(-dt * 9));
    const want = Math.atan2(this.v.x, this.v.z) - this.yaw;
    const turn = Math.atan2(Math.sin(want), Math.cos(want)) * (1 - Math.exp(-dt * 5));
    if (Math.hypot(this.v.x, this.v.z) > 0.15) this.yaw += turn;
    this.bank = mix(this.bank, clamp((-turn / Math.max(dt, 1e-3)) * 0.22, -0.7, 0.7), 1 - Math.exp(-dt * 5));
    if (this.left === 0 && this.at.distanceTo(this.goal) < 0.07) {
      this.flying = false;
      return true;
    }
    return false;
  }

  /** On its flower, which moves. */
  sit(t: number, dt: number): void {
    if (!this.perch) return;
    spot(this.perch, t, this.goal).y += this.stand;
    this.at.lerp(this.goal, 1 - Math.exp(-dt * 14));
    this.bank *= Math.exp(-dt * 6);
  }
}

/** Nearer than this a hand moves the flower they sit on. */
const HAND = 0.9;
const close = (c: LifeContext, at: THREE.Vector3, r: number): boolean => !!c.ray && c.ray.distanceSqToPoint(at) < r * r;

/** A wing at each side, lifted by so much. */
function lift(wings: (THREE.Object3D | undefined)[], up: number): void {
  const [l, w] = wings;
  if (l) l.rotation.z = -up;
  if (w) w.rotation.z = up;
}

export function critters(r: Room, models: Map<string, LoadedModel>, mood: Mood): void {
  // the flowers and the name may arrive later than whoever wants to sit on them
  let places: Perch[] = [];
  const find = (): Perch[] => {
    if (places.length === 0 && models.has("meadow") && models.has("letters")) places = perches(models, r);
    return places;
  };

  butterfly(r, find, "butterfly_a", 0, { speed: 2.3, wander: 1.5, quick: 2.1, answers: 3.0 }, 1.25);
  butterfly(r, find, "butterfly_b", 1, { speed: 2.0, wander: 1.7, quick: 2.9, answers: 3.8 }, 1.7);
  butterfly(r, find, "butterfly_c", 2, { speed: 2.6, wander: 1.3, quick: 1.8, answers: 2.6 }, 1.1);
  bumblebee(r, find, mood);
  ladybird(r);
  snail(r);
}

/** Uneven, up and down, a few beats and a glide; then a long time on a flower. */
function butterfly(r: Room, find: () => Perch[], name: string, which: number, ways: Flier["ways"], beats: number): void {
  const { hooks } = r;
  r.give(name, (o) => {
    const wings = ["_wing_l", "_wing_r"].map((w) => r.part(name + w));
    for (const w of wings) if (w) o.attach(w);
    const me = new Flier(which * 0.37 + 0.11, Number(r.anchor(name)?.stand ?? 0.12), ways);
    const open = new Spring(0.5, 1.6, 0.9);
    let begun = false;
    let beat = which;
    let n = which + 1;
    let shy = 0;
    const settle = (at: Perch[]) => {
      // it was here before you came
      const p = at.find((q) => q.first === name && !q.taken) ?? at[(which * 5 + 2) % at.length];
      if (p.taken) return;
      p.taken = true;
      me.perch = p;
      me.yaw = 0.6 - which * 0.8;
      spot(p, 0, me.at).y += me.stand;
      me.stays = 5 + which * 4;
      begun = true;
    };
    r.each((c) => {
      const at = find();
      o.visible = at.length > 0;
      if (!at.length) return;
      if (!begun) settle(at);
      shy = Math.max(0, shy - c.dt);
      if (!me.flying) {
        me.stays -= c.still ? 0 : c.dt;
        const disturbed = !c.still && close(c, me.at, HAND);
        if (disturbed && shy === 0) {
          me.stays = 0;
          shy = 1;
          hooks.knock("flutter", which, 0.3, me.at);
        }
        if (me.stays <= 0 && !c.still) me.leave(at, n++);
      }
      if (me.flying) {
        if (me.fly(c.t, c.dt)) me.stays = 7 + 5 * drift(n * 1.7, me.seed);
        const glide = smooth(0.25, 0.5, drift(c.t * 1.1, me.seed + 0.8)) * smooth(0.5, 1.5, me.v.length());
        beat += c.dt * 2 * Math.PI * beats * mix(3.6, 0.5, glide);
        const s = Math.sin(beat);
        lift(wings, mix(0.3 + 0.95 * s, 0.34 + 0.06 * s, glide));
        o.position.copy(me.at).y += -0.07 * s * (1 - glide);
        open.x = 0.5;
        o.rotation.set(-0.38 - clamp(me.v.y * 0.12, -0.3, 0.3), me.yaw, me.bank, "YXZ");
        return;
      }
      me.sit(c.still ? 0 : c.t, c.dt);
      // on the flower the wings go slowly up and down; most of the time they are together over its back
      open.target = c.still ? 0.62 : 0.84 + 0.58 * Math.cos(c.t * (0.9 + 0.2 * which) + which * 2);
      if (shy > 0 && c.still) open.target = 1.35;
      lift(wings, clamp(open.step(c.dt), 0.05, 1.46));
      o.position.copy(me.at);
      o.rotation.set(-0.12, me.yaw + (c.still ? 0 : 0.25 * drift(c.t * 0.3, me.seed)), me.bank, "YXZ");
    });
    r.toy(name, o.position, 0.42, () => {
      hooks.knock("flutter", which, 0.5, me.at);
      shy = 1;
      me.stays = 0;
    });
  });
}

/** Heavy, loud and in a hurry. It knows every flower here. */
function bumblebee(r: Room, find: () => Perch[], mood: Mood): void {
  const { hooks } = r;
  r.give("bee", (o) => {
    const wings = ["bee_wing_l", "bee_wing_r"].map((w) => r.part(w));
    for (const w of wings) if (w) o.attach(w);
    const me = new Flier(0.71, Number(r.anchor("bee")?.stand ?? 0.16), { speed: 3.1, wander: 1.5, quick: 4.6, answers: 4.2 });
    let begun = false;
    let n = 5;
    let hum = 0;
    let cross = 0;
    r.each((c) => {
      const at = find();
      o.visible = at.length > 0;
      if (!at.length) return;
      if (!begun) {
        const p = at.findLast((q) => !q.taken);
        if (!p) return;
        p.taken = true;
        me.perch = p;
        me.yaw = -0.7;
        spot(p, 0, me.at).y += me.stand;
        me.stays = 3;
        begun = true;
      }
      cross = Math.max(0, cross - c.dt);
      if (!me.flying) {
        me.stays -= c.still ? 0 : c.dt;
        if (!c.still && close(c, me.at, HAND)) me.stays = Math.min(me.stays, 0);
        if (me.stays <= 0 && !c.still) me.leave(at, n++);
      }
      if (me.flying && me.fly(c.t, c.dt)) me.stays = 2.6 + 1.2 * drift(n * 2.3, 0.4);
      if (!me.flying) me.sit(c.still ? 0 : c.t, c.dt);
      const busy = me.flying || cross > 0;
      hum = mix(hum, busy ? 1 : 0, 1 - Math.exp(-c.dt * (busy ? 9 : 5)));
      mood.bee = hum;
      mood.beeAt.copy(me.at);
      // two hundred beats a second cannot be shown: a blur of two positions
      lift(wings, busy ? 0.45 + 0.55 * Math.sin(c.t * 151) : 0.16);
      o.position.copy(me.at);
      const digs = me.flying || c.still ? 0 : Math.sin(c.t * 7) * smooth(0, 0.4, Math.sin(c.t * 1.9));
      o.rotation.set((me.flying ? 0.16 : 0.3) + 0.06 * digs, me.yaw + 0.12 * digs, me.bank + 0.04 * digs + (cross > 0 ? 0.1 * Math.sin(cross * 40) : 0), "YXZ");
    });
    r.toy("bee", o.position, 0.34, (f) => {
      cross = 0.9;
      me.stays = 0;
      hooks.knock("hum", 0, 0.6 * f, me.at);
    });
  });
}

/** A line along which somebody walks: where they are after so many metres, and which way they look. */
class Trail {
  private p: THREE.Vector3[];
  private d = [0];
  readonly long: number;
  constructor(points: number[][]) {
    this.p = points.map((a) => new THREE.Vector3().fromArray(a));
    for (let i = 1; i < this.p.length; i++) this.d.push(this.d[i - 1] + this.p[i].distanceTo(this.p[i - 1]));
    this.long = this.d[this.d.length - 1];
  }
  /** Writes the place into `at`, and the way there into `ahead`. */
  walk(s: number, at: THREE.Vector3, ahead: THREE.Vector3): void {
    let i = 1;
    while (i < this.p.length - 1 && this.d[i] < s) i++;
    const [a, b] = [this.p[i - 1], this.p[i]];
    at.lerpVectors(a, b, clamp((s - this.d[i - 1]) / Math.max(1e-4, this.d[i] - this.d[i - 1]), 0, 1));
    ahead.subVectors(b, a).normalize();
  }
}

const basis = new THREE.Matrix4();
/** Stand there, look ahead, with the ground under the feet whichever way the ground is. */
function stand(ahead: THREE.Vector3, up: THREE.Vector3, out: THREE.Quaternion): void {
  const x = v1.crossVectors(up, ahead).normalize();
  basis.makeBasis(x, up, v2.crossVectors(x, up));
  out.setFromRotationMatrix(basis);
}

/** Up, always up. At the top it opens its back, and begins again from below. */
function ladybird(r: Room): void {
  const { hooks } = r;
  r.give("ladybird", (o, _rest, a) => {
    const path = a?.path as number[][] | undefined;
    if (!path || path.length < 2) {
      o.visible = false;
      for (const w of ["l", "r"]) r.give(`ladybird_case_${w}`, (k) => (k.visible = false));
      return;
    }
    const cases = ["ladybird_case_l", "ladybird_case_r"].map((w) => r.part(w));
    for (const w of cases) if (w) o.attach(w);
    const turned = cases.map((w) => w && restOf(w));
    const trail = new Trail(path);
    const up = new THREE.Vector3().fromArray((a?.up as number[]) ?? [0, 0, 1]).normalize();
    const open = new Spring(0, 2.6, 0.8);
    const ahead = new THREE.Vector3();
    const leftFrom = new THREE.Vector3();
    const start = new THREE.Vector3();
    trail.walk(0, start, ahead);
    const q0 = new THREE.Quaternion();
    let s = trail.long * 0.4;
    let air = -1;
    let ready = 0;
    r.each((c) => {
      if (air < 0) {
        const goes = c.still ? 0 : smooth(-0.35, -0.1, drift(c.t * 0.7, 0.27));
        if (ready === 0) s = Math.min(trail.long, s + 0.16 * goes * c.dt);
        trail.walk(s, o.position, ahead);
        stand(ahead, up, o.quaternion);
        o.quaternion.multiply(q1.setFromAxisAngle(UP, 0.07 * Math.sin(s * 70)));
        if (s >= trail.long || ready > 0) {
          // it thinks about it, lifts its cases, and is off
          ready += c.dt;
          open.target = ready > 0.25 ? 1 : 0;
          if (ready > 0.95) {
            air = 0;
            ready = 0;
            leftFrom.copy(o.position);
            q0.copy(o.quaternion);
          }
        } else open.target = 0;
      } else {
        air += c.dt / 3.6;
        const k = smooth(0, 1, air);
        o.position.lerpVectors(leftFrom, start, k);
        // a bow out over the grass, and down again
        const bow = Math.sin(Math.PI * k);
        o.position.addScaledVector(up, 1.3 * bow);
        o.position.y += 0.9 * bow + 0.06 * Math.sin(c.t * 9) * bow;
        o.position.x += 0.5 * bow * Math.sin(k * 7);
        o.quaternion.copy(q0).slerp(q1.setFromAxisAngle(UP, 0.8 + k * 3), smooth(0, 0.15, k) * (1 - smooth(0.85, 1, k)));
        open.target = air < 0.96 ? 1 : 0;
        if (air >= 1) {
          air = -1;
          s = 0;
        }
      }
      const w = open.step(c.dt);
      cases.forEach((k, i) => {
        const was = turned[i];
        if (k && was) k.quaternion.setFromAxisAngle(AHEAD, (i ? -1 : 1) * 0.5 * w).premultiply(q1.setFromAxisAngle(UP, (i ? 1 : -1) * 0.85 * w)).multiply(was.q);
      });
    });
    r.toy("ladybird", o.position, 0.14, (f) => {
      if (air >= 0 || ready > 0) return;
      ready = 0.01;
      hooks.knock("tick", 0, 0.5 * f, o.position);
    });
  });
}

/** It set off this morning. */
function snail(r: Room): void {
  const { hooks } = r;
  r.give("snail", (o, _rest, a) => {
    const horns = r.part("snail_horns");
    if (horns) o.attach(horns);
    const own = horns && restOf(horns);
    const path = a?.path as number[][] | undefined;
    const trail = path && path.length > 1 ? new Trail(path) : null;
    const inside = new Spring(0, 1.1, 0.8);
    const ahead = new THREE.Vector3(0, 0, 1);
    let s = (trail?.long ?? 0) * 0.35;
    let way = 1;
    let turn = 1; // 1 facing the way it goes, 0 just about to turn round
    let shy = 0;
    r.each((c) => {
      if (!c.still && close(c, o.position, 0.32)) shy = Math.max(shy, 1.6);
      shy = Math.max(0, shy - c.dt);
      inside.target = shy > 0 ? 1 : 0;
      inside.speed = shy > 0 ? 1.8 : 0.35;
      const k = clamp(inside.step(c.dt), 0, 1);
      if (trail) {
        if (turn < 1) turn = Math.min(1, turn + (c.still ? 0 : c.dt / 9));
        else if (!c.still) s += way * 0.055 * (1 - k) * c.dt;
        if (s >= trail.long || s <= 0) {
          if (turn === 1) {
            way *= -1;
            turn = 0;
          }
          s = clamp(s, 1e-3, trail.long - 1e-3);
        }
        trail.walk(s, o.position, ahead);
        const yaw = Math.atan2(ahead.x, ahead.z) + (way > 0 ? 0 : Math.PI) + Math.PI * (1 - smooth(0, 1, turn));
        o.rotation.set(-Math.asin(clamp(ahead.y * way, -0.5, 0.5)), yaw, 0, "YXZ");
      }
      // it goes as a wave goes through it, and is shorter when it is offended
      const wave = c.still ? 0 : 0.03 * Math.sin(c.t * 1.9) * (1 - k);
      o.scale.set(1, 1, 1 + wave - 0.16 * k);
      if (!horns || !own) return;
      horns.scale.set(1, 1 - 0.86 * k, 1 - 0.7 * k);
      horns.rotation.set(own.r.x + (c.still ? 0 : 0.12 * drift(c.t * 0.5, 0.3)), own.r.y + (c.still ? 0 : 0.22 * drift(c.t * 0.37, 0.72)), own.r.z);
    });
    r.toy("snail", o.position, 0.34, (f) => {
      shy = 3.2;
      inside.v += 5;
      hooks.knock("soft", 0, 0.35 * f, o.position);
    });
  });
}
