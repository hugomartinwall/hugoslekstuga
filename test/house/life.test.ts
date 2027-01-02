import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { LoadedModel } from "@/lib/house/engine/assets";
import { createToys, type ToyContext } from "@/lib/house/engine/toys";
import { throughHouse, topOf } from "@/lib/house/engine/critters";
import type { Hooks } from "@/lib/house/engine/room";
import { MODELS } from "@/lib/house/models";
import { FIND_NAMES } from "@/lib/house/names";
import { INSIDES } from "@/lib/house/places";

/*
 * The small things, without their pictures: every moving part of every model
 * stands where its maker put it, is left alone for a while, is pressed, and is
 * watched. What can go wrong here is a thing that leaves its room, never
 * comes home, or turns into not-a-number.
 */

/** The house as its makers described it: the parts, and nothing to draw. */
function build(): Map<string, LoadedModel> {
  const models = new Map<string, LoadedModel>();
  for (const [name, info] of Object.entries(MODELS)) {
    const root = new THREE.Group();
    const parts = new Map<string, THREE.Object3D>();
    for (const [part, p] of Object.entries(info.parts)) {
      const o = new THREE.Object3D();
      o.position.fromArray(p.at);
      root.add(o);
      parts.set(part, o);
    }
    root.updateMatrixWorld(true);
    models.set(name, { info, root, parts, maps: null });
  }
  return models;
}

type Heard = { what: string; force: number; at: THREE.Vector3 };
function listen() {
  const heard: Heard[] = [];
  const blown: number[] = [];
  let radio = 0;
  let bubbles = 0;
  const hooks: Hooks = {
    knock: (what, _pitch, force, at) => heard.push({ what, force, at: at.clone() }),
    puff: (at, size) => {
      expect(at.toArray().every(Number.isFinite)).toBe(true);
      expect(size).toBeGreaterThan(0);
    },
    glint: (at) => expect(at.toArray().every(Number.isFinite)).toBe(true),
    radio: () => radio++,
    bubbles: (at, n) => {
      expect(at.toArray().every(Number.isFinite)).toBe(true);
      expect(n).toBeGreaterThan(0);
      bubbles += n;
    },
    blow: (n) => {
      blown.push(n);
      return true;
    },
  };
  return { heard, hooks, blown, radio: () => radio, bubbles: () => bubbles };
}

const ROOMS = ["surf", "workshop", "attic", "cellar"] as const;
const DT = 1 / 60;
const context = (t: number, room: string | null, more: Partial<ToyContext> = {}): ToyContext => ({
  t,
  dt: DT,
  spin: 0,
  spinChange: 0,
  wake: Object.fromEntries(ROOMS.map((r) => [r, r === room ? 1 : 0])),
  here: Object.fromEntries(ROOMS.map((r) => [r, r === room ? 1 : 0])),
  exhibit: null,
  pointer: null,
  ray: null,
  sea: 1,
  heard: false,
  still: false,
  quiet: 0,
  ...more,
});

/** Somebody who looks at the house from the front, and points at that. */
const pointAt = (p: THREE.Vector3) => {
  const eye = new THREE.Vector3(0.6, 5, 50);
  return new THREE.Ray(eye, p.clone().sub(eye).normalize());
};
/** What flies and crawls has no place of its own. */
const ROAMS = /^critters\//;

const each = (models: Map<string, LoadedModel>, fn: (o: THREE.Object3D, name: string) => void) => {
  for (const [m, model] of models) for (const [p, o] of model.parts) fn(o, `${m}/${p}`);
};

describe("the small things", () => {
  it("are many, and no two share a name", () => {
    const toys = createToys(build());
    expect(toys.toys.length).toBeGreaterThan(40);
    for (const room of ["out", ...ROOMS]) expect(toys.toys.filter((t) => t.room === room).length, room).toBeGreaterThan(3);
    // one name is one thing in one room
    const names = toys.toys.map((t) => `${t.room}/${t.name}`);
    expect(names.filter((n, i) => names.indexOf(n) !== i)).toEqual([]);
  });

  it("stay in the house and stay numbers, whoever presses them", () => {
    const models = build();
    const { heard, hooks, radio } = listen();
    const toys = createToys(models, hooks);
    const homes = new Map<string, THREE.Vector3>();
    each(models, (o, n) => homes.set(n, o.getWorldPosition(new THREE.Vector3())));
    let t = 3;
    let k = 0;
    for (const room of [null, ...ROOMS]) {
      const mine = toys.toys.filter((x) => x.room === (room ?? "out"));
      for (let i = 0; i < 60 * 40; i++, t += DT) {
        // one thing after another, and the pointer wanders past
        if (i % 45 === 0) mine[k++ % mine.length]?.press(1);
        const pointer = new THREE.Vector3(Math.sin(t) * 9, 2 + Math.sin(t * 0.7) * 4, 1.6);
        toys.step(context(t, room, { pointer, ray: pointAt(pointer), spin: 30 * Math.sin(t), spinChange: 60 * Math.cos(t) }));
        if (i % 20) continue;
        each(models, (o, name) => {
          const all = [...o.position.toArray(), ...o.quaternion.toArray(), ...o.scale.toArray()];
          expect(all.every(Number.isFinite), name).toBe(true);
          expect(Math.max(...o.scale.toArray().map(Math.abs)), `${name} grew`).toBeLessThan(2);
          const at = o.getWorldPosition(new THREE.Vector3());
          if (ROAMS.test(name)) {
            expect(Math.abs(at.x) < 20 && at.y > -0.6 && at.y < 14 && at.z > -7 && at.z < 9, `${name} left the garden`).toBe(true);
            return;
          }
          expect(at.distanceTo(homes.get(name)!), `${name} went astray`).toBeLessThan(4.6);
        });
      }
    }
    expect(heard.length).toBeGreaterThan(100);
    for (const h of heard) {
      expect(h.at.toArray().every(Number.isFinite), h.what).toBe(true);
      expect(h.force, h.what).toBeGreaterThan(0);
      expect(h.force, h.what).toBeLessThanOrEqual(1.2);
    }
    if (models.get("workshop")?.parts.has("radio_dial")) expect(radio()).toBeGreaterThan(0);
  });

  it("lean no further than to what stands beside them, however often they are pressed", () => {
    const models = build();
    const toys = createToys(models);
    const lamp = models.get("surf")!.parts.get("floor_lamp")!;
    const press = toys.toys.find((x) => x.name === "floor_lamp")!.press;
    const upright = lamp.rotation.clone();
    for (let i = 0; i < 60 * 5; i++) {
      if (i < 90 && i % 7 === 0) press(1);
      toys.step(context(3 + i * DT, "surf"));
      // the bookcase is close by: some six degrees, and the shade would be in among the books
      expect(lamp.rotation.z - upright.z).toBeLessThan(0.1);
      expect(lamp.rotation.z - upright.z).toBeGreaterThan(-0.17);
      expect(Math.abs(lamp.rotation.x - upright.x)).toBeLessThan(0.1);
    }
  });

  it("are not found through a wall of the house", () => {
    const models = build();
    const toys = createToys(models);
    const from = (degrees: number, name: string) => {
      const toy = toys.toys.find((x) => x.room === "out" && x.name === name)!;
      const a = (degrees * Math.PI) / 180;
      const eye = new THREE.Vector3(0.5 + 46 * Math.sin(a), 6.3, 46 * Math.cos(a));
      return toys.find(new THREE.Ray(eye, toy.at.clone().sub(eye).normalize()), 0.02, false, () => true)?.name;
    };
    // the duck in the tub stands behind the workshop's wall while that is open
    expect(from(0, "duck")).toBe("duck");
    models.get("leaves")!.parts.get("workshop_r_out")!.rotation.y = (138 * Math.PI) / 180;
    expect(from(0, "duck")).toBeUndefined();
    expect(from(35, "duck")).toBe("duck");
    // and the tide gauge is on the side of the house, whether its front is open or not
    expect(from(0, "tide")).toBeUndefined();
    models.get("leaves")!.parts.get("surf_l_out")!.rotation.y = (-132 * Math.PI) / 180;
    models.get("leaves")!.parts.get("surf_r_out")!.rotation.y = (138 * Math.PI) / 180;
    expect(from(0, "tide")).toBeUndefined();
    expect(from(60, "tide")).toBe("tide");
    // but what stands in the open is always there
    for (const name of ["tent", "cow_a", "vane", "bunting", "blower", "hare"]) expect(from(0, name), name).toBe(name);
  });

  it("are not found behind a front wall that stands open, and do not ring there", () => {
    const models = build();
    const { heard, hooks } = listen();
    const toys = createToys(models, hooks);
    for (const leaf of ["surf_r_out", "workshop_r_out"]) models.get("leaves")!.parts.get(leaf)!.rotation.y = (138 * Math.PI) / 180;
    const ray = (eye: THREE.Vector3, at: THREE.Vector3) => new THREE.Ray(eye, at.clone().sub(eye).normalize());
    // the stool in the sitting room: one looks at it past the wall, or at the wall
    const stool = toys.toys.find((x) => x.name === "stool")!;
    const found = (...eye: [number, number, number]) => toys.find(ray(new THREE.Vector3(...eye), stool.at), 0.01, false, (room) => room === "surf")?.name;
    expect(found(1.8, 5.1, 14.9)).toBe("stool");
    expect(found(10.1, 5.7, 11.1)).toBeUndefined();
    // the lantern on the corner of the house
    const lantern = toys.hanging.find((h) => h.part === models.get("shell")!.parts.get("lantern"))!;
    const at = lantern.part.getWorldPosition(new THREE.Vector3());
    at.y -= lantern.mid;
    const rings = (...eye: [number, number, number]) => {
      heard.length = 0;
      toys.brush(ray(new THREE.Vector3(...eye), at), 0.1, 0, false, () => true);
      lantern.near = false;
      return heard.some((h) => h.at.distanceTo(at) < 0.01);
    };
    expect(rings(0.5, 6.3, 46)).toBe(false);
    expect(rings(26, 6.3, 38)).toBe(true);
  });

  it("go home when nobody asks for anything", () => {
    const models = build();
    const toys = createToys(models);
    const homes = new Map<string, THREE.Vector3>();
    each(models, (o, n) => homes.set(n, o.getWorldPosition(new THREE.Vector3())));
    for (const toy of toys.toys) toy.press(1);
    let t = 0;
    for (let i = 0; i < 60 * 45; i++, t += DT) toys.step(context(t, null));
    each(models, (o, name) => {
      // the fish swim, and the fish on the wall outside follows the sea
      if (/fish_|tide/.test(name) || ROAMS.test(name)) return;
      expect(o.getWorldPosition(new THREE.Vector3()).distanceTo(homes.get(name)!), name).toBeLessThan(0.36);
    });
  });

  it("keep still for whoever asked for less motion", () => {
    const models = build();
    const toys = createToys(models);
    const pose = () => {
      const out = new Map<string, number[]>();
      each(models, (o, n) => out.set(n, [...o.position.toArray(), ...o.quaternion.toArray(), ...o.scale.toArray()]));
      return out;
    };
    for (const room of [...ROOMS, "land", "yard", "shell", "critters"]) {
      const things = [...models.get(room)!.parts.values()];
      const relics = [...models.get(room)!.parts.keys()].filter((n) => n.startsWith("relic:")).map((n) => n.slice(6));
      const watch = (seconds: number, pointing: boolean) => {
        for (let i = 0; i < 60 * seconds; i++) {
          const pointer = pointing ? things[Math.floor(i / 8) % things.length].getWorldPosition(new THREE.Vector3()) : null;
          const ray = pointer && pointAt(pointer);
          // (the house's own time stands)
          const exhibit = (pointing && relics[Math.floor(i / 40) % relics.length]) || null;
          toys.step(context(0, room, { still: true, quiet: i * DT, pointer, ray, exhibit }));
          if (!ray) continue;
          toys.brush(ray, 0.1, 0.02, false, () => true);
          toys.find(ray, 0.02, false, () => true);
        }
      };
      // settle first: some of them lean as they please
      watch(12, false);
      const before = pose();
      watch(14, true); // and somebody points at one after another
      const after = pose();
      // time does not stand still for anybody: the clock may go on
      const moved = [...before].filter(([name, was]) => !/clock_/.test(name) && was.some((x, i) => Math.abs(after.get(name)![i] - x) > 2e-3));
      expect(moved.map(([name]) => name), room).toEqual([]);
    }
  }, 20_000);

  it("come home again in a house that holds still", () => {
    const models = build();
    const toys = createToys(models);
    const run = (seconds: number) => {
      for (let i = 0; i < 60 * seconds; i++) toys.step(context(0, "surf", { still: true }));
    };
    const poses = () => {
      const out = new Map<string, number[]>();
      each(models, (o, n) => out.set(n, [...o.position.toArray(), ...o.quaternion.toArray(), ...o.scale.toArray()]));
      return out;
    };
    run(12);
    const before = poses();
    for (const toy of toys.toys) toy.press(1);
    for (const h of toys.hanging) h.p.push(1.95 * Math.min(1, h.p.length), -0.8 * Math.min(1, h.p.length)); // as hard as a press
    run(29); // after half a minute nothing is drawn any more (`loop` in house.ts)
    const after = poses();
    // (fish and gulls have gone on a bit, the wheel and the switch stay as they were put, and a ladybird sits down where it likes)
    const away = [...before].filter(([name, was]) => !/clock_|fish|gulls|wheel|switch|^critters/.test(name) && was.some((x, i) => Math.abs(after.get(name)![i] - x) > 4e-3));
    expect(away.map(([name]) => name)).toEqual([]);
  }, 20_000);

  it("still answer in a house that holds still", () => {
    // two houses, and in one of them somebody presses something
    const house = () => {
      const models = build();
      let seen = 0; // a glint is an answer, and so is the radio. (Steam is not: the train whistles, and has to go too.)
      const toys = createToys(models, { knock() {}, puff() {}, glint: () => seen++, radio: () => seen++, bubbles() {}, blow: () => !!++seen });
      return {
        toys: toys.toys,
        /** A tenth of a second later. */
        later() {
          for (let i = 0; i < 6; i++) toys.step(context(0, "surf", { still: true }));
          const out: number[] = [seen, toys.mood.cellarLamp, toys.mood.cellarAux, toys.mood.tent];
          each(models, (o) => out.push(...o.position.toArray(), ...o.quaternion.toArray(), ...o.scale.toArray()));
          return out;
        },
      };
    };
    const left = house();
    left.later();
    const poses = Array.from({ length: 8 }, () => left.later());
    const mute = left.toys.filter((_, i) => {
      const touched = house();
      touched.later();
      touched.toys[i].press(1);
      return !poses.some((pose) => touched.later().some((x, k) => Math.abs(x - pose[k]) > 2e-3));
    });
    // these are only heard (the mouse in the wall has not come out)
    expect(mute.map((t) => `${t.room}/${t.name}`).sort()).toEqual(["out/tide", "surf/clock", "workshop/fire", "workshop/mouse"]);
  }, 20_000);

  it("go on with what they are doing when more rooms arrive", () => {
    const models = build();
    const toys = createToys(models);
    const press = (name: string) => toys.toys.find((x) => x.name === name)?.press(1);
    let t = 20;
    const run = (seconds: number, now = toys) => {
      for (let i = 0; i < seconds / DT; i++, t += DT) now.step(context(t, "cellar"));
    };
    press("switch"); // off
    press("jumper"); // and off he goes
    run(1.4);
    const dark = toys.mood.cellarAux;
    const jumper = models.get("surf")!.parts.get("jumper")!;
    const air = jumper.position.clone();
    expect(dark).toBeLessThan(0.1);
    const more = createToys(models);
    run(DT, more);
    expect(more.mood.cellarAux).toBeCloseTo(dark, 1);
    expect(jumper.position.distanceTo(air)).toBeLessThan(0.2);
    expect(more.toys.map((x) => x.name)).toEqual(toys.toys.map((x) => x.name));
  });

  it("know what they are called when they are found in the ground", () => {
    const finds = Object.keys(MODELS.land?.anchors ?? {}).filter((a) => a.startsWith("find:")).map((a) => a.slice(5));
    expect(finds.length).toBeGreaterThan(6);
    for (const f of finds) expect(FIND_NAMES[f], f).toBeDefined();
  });
});

/** When the light turns from rising to falling or back, by a tenth or more: two of them are a flash. */
function turns(light: number[]): number[] {
  const at: number[] = [];
  let way = 0;
  let from = light[0];
  light.forEach((x, i) => {
    if (way > 0 ? x > from : way < 0 ? x < from : false) from = x;
    else if (Math.abs(x - from) >= 0.1) {
      way = Math.sign(x - from);
      from = x;
      at.push(i * DT);
    }
  });
  return at;
}

describe("the button in the cellar that nobody should press", () => {
  it("puts the light out, and never flashes more than three times in a second", () => {
    const toys = createToys(build());
    const button = toys.toys.find((x) => x.name === "button");
    if (!button) return;
    const light: number[] = [];
    let t = 5;
    const watch = (seconds: number) => {
      for (let i = 0; i < seconds / DT; i++, t += DT) {
        toys.step(context(t, "cellar"));
        light.push(toys.mood.cellarAux);
      }
    };
    watch(3);
    const lit = light.at(-1)!;
    // somebody who will not leave it alone
    for (let i = 0; i < 40; i++) {
      button.press(1);
      watch(0.2);
    }
    watch(4);
    expect(Math.min(...light)).toBeLessThan(0.1);
    expect(light.at(-1)).toBeCloseTo(lit, 2);
    const all = turns(light);
    expect(all.length).toBeGreaterThan(5);
    for (const start of all) expect(all.filter((x) => x >= start && x < start + 1).length, `from ${start.toFixed(2)} s`).toBeLessThanOrEqual(6);
  });
});

describe("the grandchild on the springboard", () => {
  it("jumps, floats, and comes back, without touching the ceiling", () => {
    const models = build();
    const { heard, hooks } = listen();
    const toys = createToys(models, hooks);
    const jumper = models.get("surf")!.parts.get("jumper");
    const toy = toys.toys.find((x) => x.name === "jumper");
    if (!jumper || !toy) return;
    const home = jumper.position.clone();
    toy.press(1);
    let lowest = 99;
    let highest = -99;
    let t = 40;
    for (let i = 0; i < 60 * 12; i++, t += DT) {
      toys.step(context(t, "surf"));
      lowest = Math.min(lowest, jumper.position.y);
      highest = Math.max(highest, jumper.position.y);
    }
    expect(lowest).toBeLessThan(home.y - 1.8);
    expect(lowest).toBeGreaterThan(INSIDES.surf.min[1]);
    expect(highest).toBeLessThan(INSIDES.surf.max[1] - 0.3);
    expect(jumper.position.distanceTo(home)).toBeLessThan(0.05);
    expect(heard.filter((h) => h.what === "splash")).toHaveLength(2);
  });
});

describe("the garden", () => {
  const watch = (seconds: number, more: (t: number) => Partial<ToyContext> = () => ({})) => {
    const models = build();
    const ears = listen();
    const toys = createToys(models, ears.hooks);
    const run = (s: number, each: (t: number) => void = () => {}) => {
      for (let i = 0; i < s / DT; i++, now += DT) {
        toys.step(context(now, null, more(now)));
        each(now);
      }
    };
    let now = 4;
    run(seconds);
    return { models, toys, run, ...ears, part: (m: string, p: string) => models.get(m)?.parts.get(p), toy: (n: string) => toys.toys.find((x) => x.name === n) };
  };

  it("has butterflies that go from flower to flower, and never through the house", () => {
    const g = watch(1);
    for (const name of ["butterfly_a", "butterfly_b", "butterfly_c", "bee"]) {
      const o = g.part("critters", name)!;
      const was = o.position.clone();
      const sat: THREE.Vector3[] = [];
      let quiet = 0;
      g.run(60 * 4, () => {
        // (they like the name too, but it has no picture here to sit on)
        expect(throughHouse(o.position, o.position, 0.6), `${name} at ${o.position.toArray().map((x) => x.toFixed(1))}`).toBe(false);
        quiet = o.position.distanceTo(was) < 0.02 ? quiet + DT : 0;
        was.copy(o.position);
        if (quiet > 1.5 && !sat.some((p) => p.distanceTo(o.position) < 1)) sat.push(o.position.clone());
      });
      expect(sat.length, `${name} sat in ${sat.length} places`).toBeGreaterThan(3);
      for (const p of sat) {
        const flowers = [...Object.entries(MODELS.meadow.anchors), ...Object.entries(MODELS.critters.anchors)].filter(([n]) => n.startsWith("perch:"));
        expect(Math.min(...flowers.map(([, a]) => p.distanceTo(new THREE.Vector3().fromArray(a.at))))).toBeLessThan(0.9);
      }
    }
  }, 30_000);

  it("has letters to sit on, and not the cords they hang in", () => {
    const hung = new THREE.Group();
    hung.position.set(-10, 12, 1);
    hung.rotation.set(0.02, 0, -0.06); // the wind has it
    const letter = new THREE.Mesh(new THREE.BoxGeometry(1, 1.2, 0.4));
    letter.position.y = -4;
    const cord = new THREE.Mesh(new THREE.BoxGeometry(0.7, 9, 0.02));
    cord.position.y = 1.1;
    hung.add(cord, letter);
    const at = topOf(hung);
    expect(at?.x).toBeCloseTo(0, 5);
    expect(at?.y).toBeCloseTo(-3.4, 5);
    expect(topOf(new THREE.Group())).toBeNull();
  });

  it("has butterflies that leave when a hand comes near", () => {
    const g = watch(0.5);
    const o = g.part("critters", "butterfly_a")!;
    const was = o.position.clone();
    let near = false;
    const toys = g.toys;
    for (let i = 0; i < 90; i++) toys.step(context(5 + i * DT, null, { ray: pointAt(o.position), pointer: o.position.clone() }));
    near = o.position.distanceTo(was) < 0.5;
    expect(near).toBe(false);
    expect(g.heard.some((h) => h.what === "flutter")).toBe(true);
  });

  it("has a carrot that comes up further for whoever goes on, and then goes back", () => {
    const g = watch(1);
    const carrot = g.part("yard", "carrot")!;
    const home = carrot.position.y;
    const pull = (n: number) => {
      let top = 0;
      for (let i = 0; i < n; i++) {
        g.toy("carrot")!.press(1);
        g.run(1.1, () => (top = Math.max(top, carrot.position.y - home)));
      }
      g.run(14);
      return top;
    };
    const once = pull(1);
    const often = pull(5);
    expect(once).toBeGreaterThan(0.03);
    expect(often).toBeGreaterThan(once * 1.25);
    expect(g.heard.filter((h) => h.what === "hup").length).toBeGreaterThan(4);
    expect(Math.abs(carrot.position.y - home)).toBeLessThan(0.13);
  });

  it("has dandelion clocks: a press blows at one, a quick hand too, a slow one does not", () => {
    const at = new THREE.Vector3().fromArray(MODELS.meadow.anchors["clock:3"].at);
    const sweep = (speed: number) => {
      const g = watch(0.2);
      for (let i = -30; i < 30; i++) {
        const p = at.clone().add(new THREE.Vector3(i * DT * speed, 0.1, 0));
        g.toys.step(context(5 + i * DT, null, { ray: pointAt(p), pointer: p }));
      }
      return g.blown;
    };
    expect(sweep(1.5)).toEqual([]);
    expect(sweep(16)).toContain(3);
    const g = watch(0.2);
    g.toy("clock:3")!.press(1);
    expect(g.blown).toEqual([3]);
  });

  it("has somebody on the roof who blows bubbles now and then, and many when asked", () => {
    const g = watch(20);
    if (!g.part("shell", "blower")) return;
    const alone = g.bubbles();
    expect(alone).toBeGreaterThan(5);
    g.toy("blower")!.press(1);
    g.run(4);
    expect(g.bubbles() - alone).toBeGreaterThanOrEqual(20);
  });
});
