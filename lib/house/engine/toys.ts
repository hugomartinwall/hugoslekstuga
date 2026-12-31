/**
 * What hangs in the house, and what a finger finds in it.
 *
 * The things that hang are pushed by the wind, by the house being turned and
 * by the pointer going by. Everything else that moves is in life.ts. This
 * file also answers the one question the engine has: what is under the
 * pointer, and what happens if it is pressed.
 *
 * Everything is optional: a part that a maker did not build is skipped, so
 * the house also runs half finished.
 */

import * as THREE from "three";
import type { LoadedModel } from "./assets";
import { createLife, restOf, type Hooks, type LifeContext, type Toy } from "./life";
import { Pendulum, clamp, drift, gust } from "./motion";
import type { Knock } from "./sound";

export type Models = Map<string, LoadedModel>;
export type { Hooks, Toy } from "./life";

export type ToyContext = LifeContext & {
  /** Seconds since anybody did anything: nobody points, scrolls or turns. */
  quiet: number;
};

/** Something the pointer can push. */
type Hanging = { part: THREE.Object3D; room: string; p: Pendulum; reach: number; rest: THREE.Euler; twist: number; says: Knock; pitch: number; near: boolean };

/** How long somebody has to stand and look before a thing shows itself, and how long until the next. */
const SHOWS = { after: 4.5, every: 9 } as const;

const v = new THREE.Vector3();
const near = new THREE.Vector3();
const NOTHING: Hooks = { knock() {}, puff() {}, glint() {}, radio() {} };

export function createToys(models: Models, hooks: Hooks = NOTHING) {
  const part = (m: string, p: string) => models.get(m)?.parts.get(p);

  const hanging: Hanging[] = [];
  function hang(model: string, name: string, room: string, length: number, opts: { drag?: number; wind?: number; reach?: number; twist?: number; says?: Knock; pitch?: number } = {}): Hanging | null {
    const o = part(model, name);
    if (!o) return null;
    // the swing is kept on the part: the toys are set up again when more rooms have arrived
    const p = (o.userData.pendulum ??= new Pendulum(length, opts.drag ?? 0.35, opts.wind ?? 0)) as Pendulum;
    const h: Hanging = { part: o, room, p, reach: opts.reach ?? 0.45, rest: restOf(o).r, twist: opts.twist ?? 0, says: opts.says ?? "lamp", pitch: opts.pitch ?? 0, near: false };
    hanging.push(h);
    return h;
  }
  hang("surf", "lamp", "surf", 1.1, { reach: 0.5 });
  hang("surf", "ship_lamp", "surf", 0.6, { reach: 0.24, drag: 0.4, says: "metal", pitch: 1 });
  hang("workshop", "lamp", "workshop", 0.75, { reach: 0.4, drag: 0.5, pitch: 1 });
  hang("attic", "lamp", "attic", 1.5, { reach: 0.3, wind: 0.5, pitch: 3 });
  hang("attic", "plumb", "attic", 1.75, { reach: 0.24, wind: 0.12, drag: 0.09, says: "metal", pitch: 3 });
  hang("attic", "sign", "attic", 0.7, { reach: 0.7, wind: 0.7, drag: 0.5, says: "wood", pitch: 2 });
  hang("attic", "crate", "attic", 2.2, { reach: 0.7, wind: 1.1, drag: 0.12, twist: 0.35, says: "wood", pitch: 0 });
  hang("attic", "lantern", "attic", 0.29, { reach: 0.2, wind: 0.25, drag: 0.6, says: "metal", pitch: 1 });
  hang("land", "swing", "out", 1.9, { reach: 0.6, wind: 0.5, drag: 0.16, says: "creak", pitch: 1 });
  hang("land", "lantern", "out", 0.32, { reach: 0.3, wind: 0.2, drag: 0.6, says: "metal", pitch: 1 });
  hang("land", "mole_lamp", "out", 0.17, { reach: 0.12, drag: 0.8, says: "metal", pitch: 2 });
  hang("shell", "lantern", "out", 0.29, { reach: 0.26, wind: 0.2, drag: 0.6, says: "metal", pitch: 1 });
  hang("cellar", "sign", "cellar", 1.4, { reach: 1.2, drag: 0.9, says: "metal" });
  const written = models.get("letters");
  let note = 0;
  if (written)
    for (const name of [...written.parts.keys()].sort())
      // a wooden chime: a hand drawn along the name plays it from low to high
      if (name !== "static") hang("letters", name, "out", 2.6, { reach: 1.0, wind: 0.16, drag: 0.42, says: /^[ab]\d/.test(name) ? "letter" : "wood", pitch: note++ });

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
  return {
    hanging,
    mood: life.mood,
    toys: life.toys,

    step(c: ToyContext): void {
      const wind = c.still ? 0 : gust(c.t);
      const windZ = c.still ? 0 : 0.3 * drift(c.t * 0.5, 0.7);
      // turning the house throws everything that hangs in it to the side
      const swing = clamp(-c.spinChange * 0.0011, -0.35, 0.35);
      for (const h of hanging) {
        if (swing) h.p.push(swing * 54 * Math.min(c.dt, 0.1), 0);
        h.p.step(c.dt, wind, windZ);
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
        if (d < bestD) {
          bestD = d;
          best = toy;
        }
      }
      if (best !== on) {
        on = best;
        best?.nudge?.();
      }
      return best;
    },
  };
}

export type Toys = ReturnType<typeof createToys>;
