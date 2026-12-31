/**
 * What moves by itself, and what answers when it is touched.
 *
 * Everything is optional: a part that a maker did not build is skipped, so
 * the house also runs half finished.
 */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import { Pendulum, Spring, clamp, drift, gust, mix, smooth } from "./motion";
import type { Knock } from "./sound";

export type Models = Map<string, LoadedModel>;

/** Something the pointer can push. */
type Hanging = { part: THREE.Object3D; p: Pendulum; at: THREE.Vector3; reach: number; rest: THREE.Euler; twist: number; says: Knock; pitch: number; near: boolean };

export type ToyContext = {
  t: number;
  dt: number;
  /** How fast the house is turning, degrees per second, and its change. */
  spin: number;
  spinChange: number;
  /** Which things are awake, 0..1, by room. */
  wake: Record<string, number>;
  /** The exhibit under the pointer. */
  exhibit: string | null;
  /** Where the pointer is, in the plane it touches. */
  pointer: THREE.Vector3 | null;
  still: boolean;
};

const v = new THREE.Vector3();
const near = new THREE.Vector3();

/** What a touch sounds like: which thing, which note, how hard, where. */
export type OnKnock = (what: Knock, pitch: number, force: number, at: THREE.Vector3) => void;

export function createToys(models: Models, onKnock: OnKnock = () => {}) {
  const part = (m: string, p: string) => models.get(m)?.parts.get(p);
  const anchor = (m: string, a: string): THREE.Vector3 | null => {
    const at = models.get(m)?.info.anchors[a]?.at;
    return at ? new THREE.Vector3(at[0], at[1], at[2]) : null;
  };

  const hanging: Hanging[] = [];
  function hang(o: THREE.Object3D | undefined, length: number, opts: { drag?: number; wind?: number; reach?: number; twist?: number; says?: Knock; pitch?: number } = {}) {
    if (!o) return null;
    const p = new Pendulum(length, opts.drag ?? 0.35, opts.wind ?? 0);
    const h: Hanging = { part: o, p, at: new THREE.Vector3(o.position.x, o.position.y - length, o.position.z), reach: opts.reach ?? 0.45, rest: o.rotation.clone(), twist: opts.twist ?? 0, says: opts.says ?? "lamp", pitch: opts.pitch ?? 0, near: false };
    hanging.push(h);
    return h;
  }
  hang(part("surf", "lamp"), 1.1, { reach: 0.5 });
  hang(part("workshop", "lamp"), 0.75, { reach: 0.4, drag: 0.5, pitch: 1 });
  hang(part("attic", "lamp"), 0.9, { reach: 0.35, wind: 0.5, pitch: 3 });
  hang(part("attic", "sign"), 0.7, { reach: 0.7, wind: 0.7, drag: 0.5, says: "wood", pitch: 2 });
  hang(part("attic", "crate"), 2.2, { reach: 0.7, wind: 1.1, drag: 0.12, twist: 0.35, says: "wood", pitch: 0 });
  hang(part("land", "swing"), 1.9, { reach: 0.6, wind: 0.5, drag: 0.16, says: "wood", pitch: 1 });
  hang(part("cellar", "sign"), 1.4, { reach: 1.2, drag: 0.9, says: "metal" });
  const letters: Hanging[] = [];
  const written = models.get("letters");
  if (written)
    for (const [name, o] of [...written.parts].sort(([a], [b]) => a.localeCompare(b)))
      if (name !== "static") {
        // a wooden chime: a hand drawn along the name plays it from low to high
        const h = hang(o, 2.6, { reach: 1.0, wind: 0.16, drag: 0.42, says: /^[ab]\d/.test(name) ? "letter" : "wood", pitch: letters.length });
        if (h) letters.push(h);
      }

  // ------------------------------------------------ things with their own ways
  const floats = [...(models.get("surf")?.parts ?? [])].filter(([n]) => models.get("surf")?.info.anchors[`float:${n}`]).map(([, o], i) => ({ o, y: o.position.y, x: o.position.x, z: o.position.z, ry: o.rotation.y, i }));
  const relics = [...(models.get("cellar")?.parts ?? [])]
    .filter(([n]) => n.startsWith("relic:"))
    .map(([n, o], i) => ({ slug: n.slice(6), o, y: o.position.y, a: i * 0.7, lift: new Spring(0, 1.1, 0.7) }));
  const vane = part("shell", "vane");
  const vaneTurn = new Spring(0, 0.35, 0.35);
  const bird = part("attic", "bird");
  const birdHop = new Spring(0, 3.2, 0.32);
  const cat = part("workshop", "cat");
  const catWake = new Spring(0, 0.8, 0.6);
  const maker = part("workshop", "maker_head");
  const makerArm = part("workshop", "maker_arm");
  const headY = new Spring(0, 0.8, 0.8);
  const headX = new Spring(0, 0.8, 0.8);
  const guard = part("cellar", "guard_head");
  const guardWake = new Spring(0, 0.7, 0.6);
  const winch = part("attic", "winch");
  const tarp = part("attic", "tarp");
  const curtainL = part("surf", "curtain_l");
  const curtainR = part("surf", "curtain_r");
  const base = new Map<THREE.Object3D, THREE.Euler>();
  for (const o of [vane, bird, cat, maker, makerArm, guard, winch, tarp, curtainL, curtainR]) if (o) base.set(o, o.rotation.clone());
  const turn = (o: THREE.Object3D | undefined, x: number, y: number, z: number) => {
    if (!o) return;
    const r = base.get(o);
    if (r) o.rotation.set(r.x + x, r.y + y, r.z + z);
  };
  const birdAt = bird ? bird.position.clone() : null;
  const catAt = cat ? cat.position.clone() : null;
  const makerAt = maker ? maker.position.clone() : null;
  const guardAt = guard ? guard.position.clone() : null;
  const vaneAt = vane ? vane.position.clone() : null;
  const birdRest = bird ? bird.position.y : 0;
  let birdLook = 0;

  return {
    letters,
    hanging,
    anchor,
    part,

    step(c: ToyContext): void {
      const { t, dt } = c;
      const wind = c.still ? 0 : gust(t);
      const windZ = c.still ? 0 : 0.3 * drift(t * 0.5, 0.7);
      // turning the house throws everything that hangs in it to the side
      const swing = clamp(-c.spinChange * 0.0011, -0.35, 0.35);
      for (const h of hanging) {
        if (swing) h.p.push(swing * 0.9, 0);
        h.p.step(dt, wind, windZ);
        h.part.rotation.set(h.rest.x - h.p.az, h.rest.y + h.twist * h.p.ax * 1.4 + h.twist * 0.25 * drift(t * 0.3, 0.2), h.rest.z + h.p.ax);
      }
      for (const f of floats) {
        const a = t * (0.7 + 0.11 * f.i) + f.i * 2.1;
        const slope = clamp(-c.spin * 0.0016, -0.12, 0.12);
        f.o.position.y = f.y + 0.016 * Math.sin(a * 2.1) + 0.012 * Math.sin(f.x * 5.2 - t * 2.1) + (f.x - 0.55) * slope * 0.5;
        f.o.position.x = f.x + 0.05 * Math.sin(a * 0.43);
        f.o.position.z = f.z + 0.04 * Math.cos(a * 0.37);
        f.o.rotation.set(0.07 * Math.sin(a * 1.7), f.ry + 0.22 * Math.sin(a * 0.31), 0.08 * Math.sin(a * 1.3 + 1) + slope);
      }
      for (const r of relics) {
        const on = c.exhibit === r.slug;
        r.lift.target = on ? 1 : 0;
        const k = r.lift.step(dt);
        r.a += dt * (c.still ? 0 : 0.35 + 2.4 * k);
        r.o.rotation.y = r.a;
        r.o.position.y = r.y + 0.006 * Math.sin(t * 0.9 + r.a) + 0.03 * k;
      }
      if (vane) {
        vaneTurn.target += dt * 0.12 * drift(t * 0.21, 0.5) * 6;
        turn(vane, 0, vaneTurn.step(dt) + wind * 0.5, 0);
      }
      if (bird && birdAt) {
        if (!c.still && Math.floor(t * 0.9) % 5 === 0) birdLook = Math.sin(Math.floor(t * 0.9) * 2.4) * 0.8;
        const hop = Math.max(0, birdHop.step(dt));
        bird.position.y = birdRest + hop * 0.12;
        turn(bird, 0, mix(bird.rotation.y - (base.get(bird)?.y ?? 0), birdLook, 1 - Math.exp(-dt * 12)), hop * 0.5);
      }
      if (cat) {
        catWake.step(dt);
        const b = 1 + 0.018 * Math.sin(t * 1.25) + 0.05 * catWake.x;
        cat.scale.set(1 + 0.006 * Math.sin(t * 1.25), b, 1 + 0.006 * Math.sin(t * 1.25));
      }
      if (makerArm) {
        const stroke = c.still ? 0 : Math.sin(t * 2.3) * smooth(-0.2, 0.5, Math.sin(t * 0.42));
        turn(makerArm, 0.1 * stroke, 0.06 * Math.sin(t * 1.1), 0.12 * stroke);
      }
      if (maker && makerAt) {
        // busy, until somebody looks in; then they look back
        const awake = c.wake.workshop ?? 0;
        const looks = awake > 0.8 && c.pointer;
        headY.target = looks && c.pointer ? clamp((c.pointer.x - makerAt.x) * 0.5, -0.7, 0.7) : 0.12 * drift(t * 0.4, 0.9);
        headX.target = looks && c.pointer ? clamp(-(c.pointer.y - makerAt.y) * 0.4, -0.35, 0.35) : 0.06 * Math.sin(t * 2.3) * smooth(-0.2, 0.5, Math.sin(t * 0.42));
        turn(maker, headX.step(dt), headY.step(dt), 0);
      }
      if (guard) {
        guardWake.target = c.exhibit ? 1 : Math.max(0, guardWake.target - dt * 0.35);
        const w = guardWake.step(dt);
        // asleep: the head sinks, and comes up with a start
        const n = (t * 0.17) % 1;
        const sink = c.still ? 0.2 : 0.34 * smooth(0, 0.8, n) * (1 - smooth(0.86, 0.9, n));
        turn(guard, mix(sink, -0.05, clamp(w, 0, 1)), 0.25 * clamp(w, 0, 1), 0.05 * Math.sin(t * 0.5));
      }
      if (winch) turn(winch, 0, 0, 0.06 * Math.sin(t * 0.7) + (hanging.find((h) => h.part.name === "crate")?.p.ax ?? 0) * 0.6);
      if (tarp) turn(tarp, 0, 0, wind * 0.055 + 0.012 * Math.sin(t * 5.3) * (0.3 + wind));
      const breeze = c.still ? 0.3 : 0.45 + 0.35 * drift(t * 0.6, 0.4);
      turn(curtainL, 0, breeze * 0.34, 0);
      turn(curtainR, 0, -breeze * 0.30, 0);
    },

    /**
     * The pointer goes by. `ray` in house coordinates, `dx, dy` how far it
     * moved in metres at that depth. A press pushes harder.
     */
    touch(ray: THREE.Ray, dx: number, dy: number, press: boolean): boolean {
      let hit = false;
      for (const h of hanging) {
        h.part.getWorldPosition(v);
        v.set(v.x + Math.sin(h.p.ax) * h.p.length, v.y - h.p.length, v.z + Math.sin(h.p.az) * h.p.length);
        ray.closestPointToPoint(v, near);
        const d = near.distanceTo(v);
        if (d > h.reach) {
          h.near = false;
          continue;
        }
        const k = 1 - d / h.reach;
        const f = press ? 1.5 : clamp(Math.hypot(dx, dy) * 3, 0, 0.9);
        const side = press ? Math.sign(v.x - near.x || 1) : Math.sign(dx || 1);
        h.p.push(side * f * k * 1.3, press ? -0.8 * k : 0);
        if (press || (!h.near && k > 0.3 && f > 0.03)) onKnock(h.says, h.pitch, press ? 0.8 : 0.2 + f * 0.6, v);
        if (k > 0.3) h.near = true;
        hit = true;
      }
      if (!press) return hit;
      const reach = (at: THREE.Vector3 | null, r: number) => {
        if (!at) return false;
        ray.closestPointToPoint(at, near);
        return near.distanceTo(at) < r;
      };
      if (reach(birdAt, 0.3)) {
        birdHop.v = 9;
        onKnock("bird", 0, 0.8, birdAt!);
        hit = true;
      }
      if (reach(catAt, 0.35)) {
        catWake.v = 4;
        onKnock("cat", 0, 0.8, catAt!);
        hit = true;
      }
      if (reach(vaneAt, 0.6)) {
        vaneTurn.v += 14;
        onKnock("metal", 0, 0.5, vaneAt!);
        hit = true;
      }
      if (reach(guardAt, 0.35)) {
        guardWake.target = 1;
        hit = true;
      }
      return hit;
    },
  };
}

export type Toys = ReturnType<typeof createToys>;
