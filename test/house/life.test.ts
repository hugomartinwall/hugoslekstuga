import * as THREE from "three";
import { describe, expect, it } from "vitest";
import type { LoadedModel } from "@/lib/house/engine/assets";
import { createToys, type ToyContext } from "@/lib/house/engine/toys";
import type { Hooks } from "@/lib/house/engine/life";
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
  let radio = 0;
  const hooks: Hooks = {
    knock: (what, _pitch, force, at) => heard.push({ what, force, at: at.clone() }),
    puff: (at, size) => {
      expect(at.toArray().every(Number.isFinite)).toBe(true);
      expect(size).toBeGreaterThan(0);
    },
    glint: (at) => expect(at.toArray().every(Number.isFinite)).toBe(true),
    radio: () => radio++,
  };
  return { heard, hooks, radio: () => radio };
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
  sea: 1,
  heard: false,
  still: false,
  quiet: 0,
  ...more,
});

const each = (models: Map<string, LoadedModel>, fn: (o: THREE.Object3D, name: string) => void) => {
  for (const [m, model] of models) for (const [p, o] of model.parts) fn(o, `${m}/${p}`);
};

describe("the small things", () => {
  it("are many, and every one can be pressed", () => {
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
        const pointer = new THREE.Vector3(Math.sin(t) * 3, 2 + Math.sin(t * 0.7) * 4, 1.6);
        toys.step(context(t, room, { pointer, spin: 30 * Math.sin(t), spinChange: 60 * Math.cos(t) }));
        if (i % 20) continue;
        each(models, (o, name) => {
          const all = [...o.position.toArray(), ...o.quaternion.toArray(), ...o.scale.toArray()];
          expect(all.every(Number.isFinite), name).toBe(true);
          expect(Math.max(...o.scale.toArray().map(Math.abs)), `${name} grew`).toBeLessThan(2);
          const at = o.getWorldPosition(new THREE.Vector3());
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
      if (/fish_|tide/.test(name)) return;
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
    let t = 0;
    for (const room of ROOMS) {
      const things = [...models.get(room)!.parts.values()];
      const watch = (seconds: number, pointing: boolean) => {
        for (let i = 0; i < 60 * seconds; i++, t += DT) {
          const pointer = pointing ? things[Math.floor(i / 8) % things.length].getWorldPosition(new THREE.Vector3()) : null;
          toys.step(context(t, room, { still: true, quiet: t, pointer }));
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

  it("still answer in a house that holds still", () => {
    // two houses, and in one of them somebody presses something
    const house = () => {
      const models = build();
      let seen = 0; // a glint is an answer, and so is the radio. (Steam is not: the train whistles, and has to go too.)
      const toys = createToys(models, { knock() {}, puff() {}, glint: () => seen++, radio: () => seen++ });
      return {
        toys: toys.toys,
        /** A tenth of a second later. */
        later() {
          for (let i = 0; i < 6; i++) toys.step(context(0, "surf", { still: true }));
          const out: number[] = [seen, toys.mood.cellarLamp, toys.mood.cellarAux];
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
