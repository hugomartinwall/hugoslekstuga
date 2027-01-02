/**
 * What hangs in the house, and what a finger finds in it.
 *
 * The things that hang are pushed by the wind, by the house being turned and
 * by the pointer going by. Everything else that moves is in life.ts, outside.ts
 * and critters.ts. This file also answers the one question the engine has: what
 * is under the pointer, and what happens if it is pressed.
 *
 * Everything is optional: a part that a maker did not build is skipped, so
 * the house also runs half finished.
 */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import { createLife } from "./life";
import { Pendulum, clamp, drift, gust } from "./motion";
import { INSIDES } from "../places";
import { restOf, type Hooks, type LifeContext, type Toy } from "./room";
import type { Knock } from "./touches";

export type Models = Map<string, LoadedModel>;
export type { Hooks, Toy } from "./room";

export type ToyContext = LifeContext & {
  /** Seconds since anybody did anything: nobody points, scrolls or turns. */
  quiet: number;
};

/** Something the pointer can push. `mid`: how far under its hook one takes hold of it. */
type Hanging = { part: THREE.Object3D; room: string; p: Pendulum; mid: number; reach: number; rest: THREE.Euler; twist: number; says: Knock; pitch: number; near: boolean };

/** How long somebody has to stand and look before a thing shows itself, and how long until the next. */
const SHOWS = { after: 4.5, every: 9 } as const;

/** What one cannot see through: two of the rooms with their side walls, and the front walls, which stand open to the sides (from the hinge, and how high). */
const BODY = [INSIDES.surf, INSIDES.workshop].map((b) =>
  new THREE.Box3(new THREE.Vector3().fromArray(b.min), new THREE.Vector3().fromArray(b.max)).expandByVector(new THREE.Vector3(0.2, 0, 0)),
);
const LEAVES = [["surf_l_out", 3.6, 3.86], ["surf_r_out", -3.6, 3.86], ["workshop_l_out", 2.75, 2.5], ["workshop_r_out", -2.75, 2.5]] as const;

const v = new THREE.Vector3();
const near = new THREE.Vector3();
const sight = new THREE.Ray();
const back = new THREE.Matrix4();
const NOTHING: Hooks = { knock() {}, puff() {}, glint() {}, radio() {}, bubbles() {}, blow: () => false };

export function createToys(models: Models, hooks: Hooks = NOTHING) {
  const part = (m: string, p: string) => models.get(m)?.parts.get(p);

  const hanging: Hanging[] = [];
  function hang(model: string, name: string, room: string, length: number, opts: { mid?: number; drag?: number; wind?: number; pull?: number; reach?: number; twist?: number; says?: Knock; pitch?: number } = {}): Hanging | null {
    const o = part(model, name);
    if (!o) return null;
    // the swing is kept on the part: the toys are set up again when more rooms have arrived
    const p = (o.userData.pendulum ??= new Pendulum(length, opts.drag ?? 0.35, opts.wind ?? 0, opts.pull)) as Pendulum;
    const h: Hanging = { part: o, room, p, mid: opts.mid ?? length, reach: opts.reach ?? 0.45, rest: restOf(o).r, twist: opts.twist ?? 0, says: opts.says ?? "lamp", pitch: opts.pitch ?? 0, near: false };
    hanging.push(h);
    return h;
  }
  hang("surf", "lamp", "surf", 1.1, { reach: 0.5 });
  hang("surf", "ship_lamp", "surf", 0.6, { reach: 0.24, drag: 0.4, says: "metal", pitch: 1 });
  hang("workshop", "lamp", "workshop", 0.75, { mid: 0.33, reach: 0.4, drag: 0.5, pitch: 1 });
  hang("attic", "lamp", "attic", 1.5, { reach: 0.3, wind: 0.5, pitch: 3 });
  hang("attic", "plumb", "attic", 1.75, { reach: 0.24, wind: 0.12, drag: 0.09, says: "metal", pitch: 3 });
  hang("attic", "sign", "attic", 0.7, { reach: 0.7, wind: 0.7, drag: 0.5, says: "wood", pitch: 2 });
  hang("attic", "crate", "attic", 2.2, { mid: 1.65, reach: 0.7, wind: 1.1, drag: 0.12, twist: 0.35, says: "wood", pitch: 0 });
  hang("attic", "lantern", "attic", 0.29, { reach: 0.2, wind: 0.25, drag: 0.6, says: "metal", pitch: 1 });
  const long = (m: string, p: string, or: number) => Number(models.get(m)?.info.anchors[p]?.length ?? or);
  hang("yard", "swing", "out", long("yard", "swing", 10), { reach: 0.6, wind: 0.4, drag: 0.12, pull: 26, says: "squeal" });
  for (const p of ["paper_0", "paper_1"]) hang("shell", p, "out", long("shell", p, 0.5), { reach: 0.34, wind: 0.35, drag: 0.4, says: "paper" });
  hang("land", "lantern", "out", 0.32, { reach: 0.3, wind: 0.2, drag: 0.6, says: "metal", pitch: 1 });
  hang("land", "mole_lamp", "out", 0.17, { reach: 0.12, drag: 0.8, says: "metal", pitch: 2 });
  hang("shell", "lantern", "out", 0.29, { reach: 0.26, wind: 0.2, drag: 0.6, says: "metal", pitch: 1 });
  hang("cellar", "sign", "cellar", 1.4, { mid: 0.47, reach: 1.2, drag: 0.9, says: "metal" });
  const written = models.get("letters");
  let note = 0;
  if (written)
    for (const name of [...written.parts.keys()].sort())
      // a wooden chime: a hand drawn along the name plays it from low to high
      if (name !== "static") hang("letters", name, "out", 2.6, { reach: 1.0, wind: 0.16, drag: 0.42, says: /^[ab]\d/.test(name) ? "letter" : "wood", pitch: note++ });

  /** Does a wall of the house stand between the eye and this? What is in a room has only the open front walls before it. */
  function hidden(eye: THREE.Vector3, at: THREE.Vector3, room: string): boolean {
    const far = eye.distanceTo(at) - 0.25;
    sight.origin.copy(eye);
    sight.direction.copy(at).sub(eye).normalize();
    if (room === "out" && BODY.some((b) => sight.intersectBox(b, near) && near.distanceTo(eye) < far)) return true;
    return LEAVES.some(([name, wide, high]) => {
      const leaf = part("leaves", name);
      if (!leaf) return false;
      leaf.updateWorldMatrix(true, false);
      sight.origin.copy(eye);
      sight.direction.copy(at).sub(eye).normalize();
      sight.applyMatrix4(back.copy(leaf.matrixWorld).invert());
      const t = -sight.origin.z / sight.direction.z;
      if (!(t > 0 && t < far)) return false;
      sight.at(t, near);
      return near.x / wide > 0 && near.x / wide < 1 && near.y > 0 && near.y < high;
    });
  }

  const life = createLife(models, hooks, (m, p) => hanging.find((h) => h.part === part(m, p))?.p ?? null);

  // ------------------------------------------------ what shows itself
  let shownIn = "";
  let shown = 0;
  let until: number = SHOWS.after;
  function show(c: ToyContext): void {
    if (c.still) return;
    let room = "out";
    for (const [name, k] of Object.entries(c.here)) if (k > 0.9) room = name;
    if (c.quiet < 1.2 || room !== shownIn) {
      if (room !== shownIn) shown = 0;
      shownIn = room;
      until = SHOWS.after;
      return;
    }
    if ((until -= c.dt) > 0) return;
    until = SHOWS.every;
    const list = life.shows[room];
    if (list?.length) list[shown++ % list.length].press(0.7);
  }

  let on: Toy | null = null;
  let still = false; // a house that holds still is only moved by a press
  return {
    hanging,
    mood: life.mood,
    toys: life.toys,

    step(c: ToyContext): void {
      still = c.still;
      const wind = c.still ? 0 : gust(c.t);
      const windZ = c.still ? 0 : 0.3 * drift(c.t * 0.5, 0.7);
      // turning the house throws everything that hangs in it to the side
      const swing = clamp(-c.spinChange * 0.0011, -0.35, 0.35);
      for (const h of hanging) {
        if (swing) h.p.push(swing * 54 * Math.min(c.dt, 0.1), 0);
        h.p.step(c.dt, wind, windZ);
        if (c.still) {
          // it hangs straight again before a house that holds still stops for good
          const calm = Math.exp(-c.dt * 0.5);
          h.p.vx *= calm;
          h.p.vz *= calm;
        }
        h.part.rotation.set(h.rest.x - h.p.az, h.rest.y + h.twist * h.p.ax * 1.4 + h.twist * (c.still ? 0 : 0.25 * drift(c.t * 0.3, 0.2)), h.rest.z + h.p.ax);
      }
      show(c);
      life.step(c);
    },

    /**
     * The pointer goes by. `ray` in house coordinates, `dx, dy` how far it
     * moved in metres at that depth. A press pushes harder. True when a hand
     * on this room would have moved something.
     */
    brush(ray: THREE.Ray, dx: number, dy: number, press: boolean, open: (room: string) => boolean): boolean {
      let hit = false;
      if (still && !press) return hit;
      for (const h of hanging) {
        h.part.getWorldPosition(v);
        const mid = h.mid * h.part.matrixWorld.getMaxScaleOnAxis(); // (the name is drawn smaller in a narrow window)
        v.set(v.x + Math.sin(h.p.ax) * mid, v.y - mid, v.z + Math.sin(h.p.az) * mid);
        ray.closestPointToPoint(v, near);
        const d = near.distanceTo(v);
        if (d > h.reach || hidden(ray.origin, v, h.room)) {
          h.near = false;
          continue;
        }
        ray.closestPointToPoint(v, near);
        const k = 1 - d / h.reach;
        const f = press ? 1.5 : clamp(Math.hypot(dx, dy) * 3, 0, 0.9);
        const side = press ? Math.sign(v.x - near.x || 1) : Math.sign(dx || 1);
        const give = Math.min(1, h.p.length); // a short thing needs less of a push
        h.p.push(side * f * k * 1.3 * give, press ? -0.8 * k * give : 0);
        if (press || (!h.near && k > 0.3 && f > 0.03)) hooks.knock(h.says, h.pitch, press ? 0.8 : 0.2 + f * 0.6, v);
        if (k > 0.3) h.near = true;
        if (open(h.room)) hit = true;
      }
      return hit;
    },

    /**
     * What is under the pointer? `grain` is how many metres a CSS pixel is
     * out there, so that a small thing far away can still be found by a
     * finger. `open` says which rooms can be reached from here.
     */
    find(ray: THREE.Ray, grain: number, finger: boolean, open: (room: string) => boolean): Toy | null {
      let best: Toy | null = null;
      let bestD = 1;
      for (const toy of life.toys) {
        if (!open(toy.room)) continue;
        ray.closestPointToPoint(toy.at, near);
        const d = near.distanceTo(toy.at) / Math.max(toy.r, grain * (finger ? 24 : 13));
        if (d < bestD && !hidden(ray.origin, toy.at, toy.room)) {
          bestD = d;
          best = toy;
        }
      }
      if (best !== on) {
        on = best;
        if (!still) best?.nudge?.();
      }
      return best;
    },
  };
}

export type Toys = ReturnType<typeof createToys>;
