/**
 * What every small thing in the house is made of: a place in a room, a way of
 * being alive, and an answer to a finger. life.ts has the things in the rooms,
 * outside.ts those in the garden.
 *
 * The makers left every moving thing as a part of its own, with an anchor
 * that says how it moves (scripts/house/modules). A part that was not built
 * is skipped, so the house also runs half finished.
 *
 * Nothing in here knows about the page. A thing that is touched moves, and
 * tells the hooks what it sounded like.
 */

import * as THREE from "three";
import type { Anchor, LoadedModel } from "./assets";
import { clamp, Spring } from "./motion";
import type { Knock } from "./touches";

export type Hooks = {
  /** What it sounds like: which thing, which note, how hard, where. */
  knock(what: Knock, pitch: number, force: number, at: THREE.Vector3): void;
  /** A small cloud: steam from the whistle, pollen from under the hare. */
  puff(at: THREE.Vector3, size: number): void;
  /** Something in the ground catches the light. */
  glint(at: THREE.Vector3): void;
  /** Somebody pressed the radio. */
  radio(): void;
  /** Somebody blew into the soap: n bubbles leave from there. */
  bubbles(at: THREE.Vector3, n: number): void;
  /** Somebody blew at dandelion clock number n. False while it is bare. */
  blow(n: number): boolean;
};

export type LifeContext = {
  t: number;
  dt: number;
  /** How fast the house is turning, degrees per second, and its change. */
  spin: number;
  spinChange: number;
  /** Which rooms are awake, 0..1. */
  wake: Record<string, number>;
  /** Which room the camera is at, 0..1. */
  here: Record<string, number>;
  /** The exhibit under the pointer. */
  exhibit: string | null;
  /** Where the pointer is, in the plane it touches. */
  pointer: THREE.Vector3 | null;
  /** The same hand, as the line it points along: for what flies nearer or farther away than that. */
  ray: THREE.Ray | null;
  /** The sea in the sitting room: 0 calm, 1 awake. */
  sea: number;
  /** Is the sound on? The radio's dial shows it. */
  heard: boolean;
  /** The visitor asked for less motion. */
  still: boolean;
};

/** Something a finger can find. */
export type Toy = {
  name: string;
  /** The room it is in, or "out" for what stands in the garden. */
  room: string;
  /** Where it is now, and how near is near enough. */
  at: THREE.Vector3;
  r: number;
  /** A find in the ground says what it is. */
  find?: string;
  press(force: number): void;
  /** The pointer has just come to rest on it. */
  nudge?(): void;
};

/** What the small things do to the light, and what they hum. */
export type Mood = {
  cellarLamp: number;
  cellarAux: number;
  /** The lantern in the tent, 0..1. */
  tent: number;
  /** A bumblebee on the wing: how near, 0..1, and where. */
  bee: number;
  beeAt: THREE.Vector3;
};

export const RAD = Math.PI / 180;
export const UP = new THREE.Vector3(0, 1, 0);
const q1 = new THREE.Quaternion();
const v1 = new THREE.Vector3();

export type Rest = { p: THREE.Vector3; q: THREE.Quaternion; r: THREE.Euler };
/** Where a part stands when nobody has touched it. It is written on the part,
 *  because the toys are set up again when more rooms have arrived. */
export function restOf(o: THREE.Object3D): Rest {
  return (o.userData.rest ??= { p: o.position.clone(), q: o.quaternion.clone(), r: o.rotation.clone() }) as Rest;
}

/** The part's own glow, turned up or down. */
export function glow(o: THREE.Object3D, k: number): void {
  o.traverse((c) => {
    const e = ((c as THREE.Mesh).material as THREE.RawShaderMaterial | undefined)?.uniforms?.uEmit;
    if (e) (e.value as THREE.Color).copy((c.userData.emit ??= (e.value as THREE.Color).clone()) as THREE.Color).multiplyScalar(k);
  });
}

/** How light a part is, whatever the rest of its material does: what leaves its
 *  shelf and flies through the lamplight is not lit as it was baked down there. */
export function lighten(o: THREE.Object3D, k: number): void {
  o.traverse((c) => {
    const mesh = c as THREE.Mesh;
    if (!mesh.isMesh) return;
    let m = mesh.material as THREE.RawShaderMaterial;
    if (!m.uniforms?.uColor) return;
    if (!c.userData.colour) {
      // the same knobs as everybody else's, and one of its own
      const own = new THREE.RawShaderMaterial({
        name: m.name,
        glslVersion: THREE.GLSL3,
        vertexShader: m.vertexShader,
        fragmentShader: m.fragmentShader,
        defines: m.defines,
        uniforms: { ...m.uniforms, uColor: { value: (m.uniforms.uColor.value as THREE.Color).clone() } },
      });
      c.userData.colour = (m.uniforms.uColor.value as THREE.Color).clone();
      mesh.material = m = own;
    }
    (m.uniforms.uColor.value as THREE.Color).copy(c.userData.colour as THREE.Color).multiplyScalar(k);
  });
}

/** One room's things. */
export class Room {
  steps: ((c: LifeContext) => void)[] = [];
  toys: Toy[] = [];
  /** What it shows by itself when somebody stands and looks for a while. */
  shows: Toy[] = [];
  constructor(
    readonly name: string,
    private model: LoadedModel,
    readonly hooks: Hooks,
  ) {}
  part(name: string): THREE.Object3D | undefined {
    return this.model.parts.get(name);
  }
  anchor(name: string): Anchor | undefined {
    return this.model.info.anchors[name];
  }
  anchors(prefix: string): [string, Anchor][] {
    return Object.entries(this.model.info.anchors)
      .filter(([n]) => n.startsWith(prefix))
      .map(([n, a]) => [n.slice(prefix.length), a]);
  }
  /** If that part was built, give it its ways. */
  give(name: string, ways: (o: THREE.Object3D, rest: Rest, a: Anchor | undefined) => void): void {
    const o = this.part(name);
    if (o) ways(o, restOf(o), this.anchor(name));
  }
  each(fn: (c: LifeContext) => void): void {
    this.steps.push(fn);
  }
  toy(name: string, at: THREE.Vector3 | number[], r: number, press: (force: number) => void, nudge?: () => void): Toy {
    const t: Toy = { name, room: this.name, at: Array.isArray(at) ? new THREE.Vector3().fromArray(at) : at, r, press, nudge };
    this.toys.push(t);
    return t;
  }
}

/** Which way a limb points, seen from its own joint. */
export function pointing(o: THREE.Object3D): THREE.Vector3 {
  return (o.userData.points ??= new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()).sub(o.getWorldPosition(new THREE.Vector3())).normalize()) as THREE.Vector3;
}

/** One part rides on another from now on. */
export function ride(on: THREE.Object3D | undefined, rider: THREE.Object3D | undefined): void {
  if (!on || !rider || rider.parent === on) return;
  on.attach(rider);
  delete rider.userData.rest;
}
/** Rocks about a line through its own origin, and is slow to stop. */
export function rocker(r: Room, name: string, speed: number, damping: number, reach: number, lift: number, says: Knock): void {
  r.give(name, (o, rest, a) => {
    if (!a?.axis) return;
    const axis = new THREE.Vector3().fromArray(a.axis as number[]).normalize();
    const most = Number(a.degrees ?? 4) * RAD;
    const rock = new Spring(0, speed, damping);
    const kick = most * speed * Math.PI * 2;
    r.each((c) => {
      o.quaternion.setFromAxisAngle(axis, clamp(rock.step(c.dt), -most * 1.8, most * 1.8) + (c.still ? 0 : most * 0.12 * Math.sin(c.t * 1.25))).multiply(rest.q);
    });
    const at = rest.p.clone();
    at.y -= lift;
    r.shows.push(
      r.toy(
        name,
        at,
        reach,
        (f) => {
          rock.v += kick * 1.5 * f * (rock.v < 0 ? -1 : 1);
          r.hooks.knock(says, 0, 0.5 * f, at);
        },
        () => (rock.v += kick * 0.25),
      ),
    );
  });
}

/** Up and down again between two moments. */
export const hump = (t: number, a: number, b: number): number => (t <= a || t >= b ? 0 : Math.sin(((t - a) / (b - a)) * Math.PI));

/** A carved head looks somewhere: turned about the way it was made to face. */
export function face(o: THREE.Object3D, rest: Rest, faces: number, yaw: number, pitch: number): void {
  const a = faces + yaw;
  o.quaternion.setFromAxisAngle(UP, yaw);
  o.quaternion.premultiply(q1.setFromAxisAngle(v1.set(Math.cos(a), 0, -Math.sin(a)), pitch)).multiply(rest.q);
}
/** How far that head has to turn to see `at`, and how far down. */
export function sees(from: THREE.Vector3, at: THREE.Vector3, faces: number): [number, number] {
  const [x, y, z] = [at.x - from.x, at.y - from.y, at.z - from.z];
  const a = Math.atan2(x, z) - faces;
  return [Math.atan2(Math.sin(a), Math.cos(a)), -Math.atan2(y, Math.hypot(x, z))];
}
