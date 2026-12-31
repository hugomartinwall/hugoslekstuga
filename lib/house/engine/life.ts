/**
 * The small things in the house, each with its own way of being alive, and
 * what each one does when somebody touches it.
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
import { clamp, drift, gust, mix, smooth, Spring } from "./motion";
import type { Knock } from "./sound";
import { waterAt } from "./wave-shape";

export type Hooks = {
  /** What it sounds like: which thing, which note, how hard, where. */
  knock(what: Knock, pitch: number, force: number, at: THREE.Vector3): void;
  /** A small cloud: steam from the whistle, snow under the hare. */
  puff(at: THREE.Vector3, size: number): void;
  /** Something in the ground catches the light. */
  glint(at: THREE.Vector3): void;
  /** Somebody pressed the radio. */
  radio(): void;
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
  /** The room it is in, or "out" for what stands in the snow. */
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

/** What the small things do to the light. */
export type Mood = { cellarLamp: number; cellarAux: number };

const RAD = Math.PI / 180;
const UP = new THREE.Vector3(0, 1, 0);
const FRONT = new THREE.Vector3(0, 0, 1);
const q1 = new THREE.Quaternion();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();

type Rest = { p: THREE.Vector3; q: THREE.Quaternion; r: THREE.Euler };
/** Where a part stands when nobody has touched it. It is written on the part,
 *  because the toys are set up again when more rooms have arrived. */
export function restOf(o: THREE.Object3D): Rest {
  return (o.userData.rest ??= { p: o.position.clone(), q: o.quaternion.clone(), r: o.rotation.clone() }) as Rest;
}

/** The part's own glow, turned up or down. */
function glow(o: THREE.Object3D, k: number): void {
  o.traverse((c) => {
    const e = ((c as THREE.Mesh).material as THREE.RawShaderMaterial | undefined)?.uniforms?.uEmit;
    if (e) (e.value as THREE.Color).copy((c.userData.emit ??= (e.value as THREE.Color).clone()) as THREE.Color).multiplyScalar(k);
  });
}

/** How light a part is, whatever the rest of its material does: what leaves its
 *  shelf and flies through the lamplight is not lit as it was baked down there. */
function lighten(o: THREE.Object3D, k: number): void {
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
class Room {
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
function pointing(o: THREE.Object3D): THREE.Vector3 {
  return (o.userData.points ??= new THREE.Box3().setFromObject(o).getCenter(new THREE.Vector3()).sub(o.getWorldPosition(new THREE.Vector3())).normalize()) as THREE.Vector3;
}

/** One part rides on another from now on. */
function ride(on: THREE.Object3D | undefined, rider: THREE.Object3D | undefined): void {
  if (!on || !rider || rider.parent === on) return;
  on.attach(rider);
  delete rider.userData.rest;
}

/**
 * The light in the cellar, `s` seconds after somebody pressed what they should
 * not have: a flare, the dark, two tries, and back. The room fills the window,
 * so it must never flash more than three times in a second: that is what can
 * bring on a seizure (test/house/life.test.ts counts).
 */
export function blownFuse(s: number): number {
  if (s < 0.09) return 1.7;
  if (s < 1.15) return 0.02;
  if (s < 1.32) return 0.85;
  if (s < 1.66) return 0.05;
  if (s < 1.76) return 0.5;
  return mix(0.12, 1, smooth(1.9, 2.5, s));
}

/** Rocks about a line through its own origin, and is slow to stop. */
function rocker(r: Room, name: string, speed: number, damping: number, reach: number, lift: number, says: Knock): void {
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

// ---------------------------------------------------------------- the workshop

function workshop(r: Room): void {
  const { hooks } = r;
  ride(r.part("chair"), r.part("cat"));
  for (const w of ["gull_wing_a", "gull_wing_b"]) ride(r.part("gull"), r.part(w));

  // the cat first: it lies in the chair, and is the smaller of the two
  r.give("cat", (o, rest, a) => {
    const stretch = new Spring(0, 0.8, 0.6);
    r.each((c) => {
      stretch.step(c.dt);
      const b = c.still ? 0 : Math.sin(c.t * 1.25);
      o.scale.set(1 + 0.006 * b, 1 + 0.018 * b + 0.05 * stretch.x, 1 + 0.006 * b);
    });
    const at = new THREE.Vector3().fromArray(a?.at ?? rest.p.toArray());
    r.toy("cat", at, 0.16, (f) => {
      stretch.v = 4 * f;
      hooks.knock("cat", 0, 0.8 * f, at);
    });
  });
  rocker(r, "chair", 0.42, 0.045, 0.3, 0.5, "creak");
  rocker(r, "moose", 0.62, 0.05, 0.32, 0.25, "wood");

  // the maker: busy, until somebody looks in; then they look back, and wave the brush
  const greet = new Spring(0, 1.1, 0.55);
  let greeting = 0;
  r.give("maker_head", (o, rest) => {
    const y = new Spring(0, 0.8, 0.8);
    const x = new Spring(0, 0.8, 0.8);
    r.each((c) => {
      const looks = !c.still && (c.wake.workshop ?? 0) > 0.8 && c.pointer;
      y.target = greeting > 0 ? 0.62 : looks && c.pointer ? clamp((c.pointer.x - rest.p.x) * 0.5, -0.7, 0.7) : c.still ? 0 : 0.12 * drift(c.t * 0.4, 0.9);
      x.target = greeting > 0 ? -0.05 : looks && c.pointer ? clamp(-(c.pointer.y - rest.p.y) * 0.4, -0.35, 0.35) : c.still ? 0 : 0.06 * Math.sin(c.t * 2.3) * smooth(-0.2, 0.5, Math.sin(c.t * 0.42));
      o.rotation.set(rest.r.x + x.step(c.dt), rest.r.y + y.step(c.dt), rest.r.z);
    });
    r.shows.push(
      r.toy(
        "maker",
        rest.p.clone(),
        0.3,
        (f) => {
          greeting = 2.4;
          hooks.knock("wood", 2, 0.4 * f, rest.p);
        },
        () => (greeting = Math.max(greeting, 0.5)),
      ),
    );
  });
  r.give("maker_arm", (o, rest, a) => {
    // how far a stroke of the brush goes, and where the arm points when it waves: the room knows what is in the way
    const [tx, ty, tz] = (a?.turn as number[]) ?? [0.12, 0.142, 0];
    const wave = new THREE.Vector3().fromArray((a?.wave as number[]) ?? [0.62, 0.73, 0.28]).normalize();
    const up = new THREE.Quaternion().setFromUnitVectors(pointing(o), wave);
    r.each((c) => {
      greeting = Math.max(0, greeting - c.dt);
      greet.target = greeting > 0.4 ? 1 : 0;
      const g = clamp(greet.step(c.dt), -0.1, 1.15);
      const stroke = c.still ? 0 : Math.sin(c.t * 2.3) * smooth(-0.2, 0.5, Math.sin(c.t * 0.42)) * (1 - g);
      o.rotation.set(rest.r.x + tx * stroke, rest.r.y + ty * stroke, rest.r.z + tz * stroke);
      if (g < 0.001 && g > -0.001) return;
      o.quaternion.premultiply(q1.identity().slerp(up, g));
      o.quaternion.premultiply(q1.setFromAxisAngle(FRONT, g * 0.2 * Math.sin(c.t * 9)));
    });
  });

  r.give("fire", (o, rest) => {
    r.each((c) => {
      if (c.still) return;
      const f = 0.5 * Math.sin(c.t * 9.1) * Math.sin(c.t * 5.3 + 1) + 0.4 * Math.sin(c.t * 17.3 + Math.sin(c.t * 3.1) * 2);
      o.scale.set(1, 1 + 0.05 * f, 1);
      glow(o, 1 + 0.28 * f);
    });
    r.toy("fire", rest.p.clone(), 0.18, (f) => hooks.knock("crack", 0, 0.7 * f, rest.p));
  });

  // the radio is the sound's own key: pressing it is pressing the one on the page
  r.give("radio_dial", (o, rest) => {
    const on = new Spring(0.12, 1.4, 1);
    r.each((c) => {
      on.target = c.heard ? 1.15 : 0.12;
      glow(o, on.step(c.dt) * (c.still || !c.heard ? 1 : 1 + 0.05 * Math.sin(c.t * 13) * Math.sin(c.t * 3.7)));
    });
    r.toy("radio", v1.copy(rest.p).add(v2.set(-0.1, 0, 0.05)).clone(), 0.17, () => hooks.radio());
  });

  r.give("yarn", (o, rest) => {
    const way = new THREE.Vector3(0.78, 0, 0.62);
    const axis = new THREE.Vector3().crossVectors(UP, way);
    const roll = new Spring(0, 0.45, 0.16);
    const size = 0.06;
    r.each((c) => {
      const s = roll.step(c.dt);
      o.position.copy(rest.p).addScaledVector(way, s);
      // it was lit where it lies, so it only half turns: its dark side stays down
      o.quaternion.setFromAxisAngle(axis, clamp((s / size) * 0.3, -0.9, 0.9)).multiply(rest.q);
    });
    r.toy("yarn", o.position, 0.1, (f) => {
      roll.v += 0.75 * f;
      hooks.knock("soft", 0, 0.4 * f, rest.p);
    }, () => (roll.v += 0.12));
  });

  r.give("pendulum", (o, rest) => r.each((c) => (o.rotation.z = rest.r.z + (c.still ? 0 : 0.11 * Math.sin((c.t * 2 * Math.PI) / 1.15)))));

  marble(r);
  train(r);
  plane(r);

  r.give("gull", (o, rest, a) => {
    const axis = new THREE.Vector3().fromArray((a?.axis as number[]) ?? [1, 0, 0]).normalize();
    const wings = [r.part("gull_wing_a"), r.part("gull_wing_b")];
    const most = Number(a?.degrees ?? 20) * RAD;
    let flaps = 0;
    let beat = 0;
    r.each((c) => {
      if (c.still && flaps < 0.01) return;
      flaps *= Math.exp(-c.dt * 0.42);
      const k = clamp(flaps, 0, 1);
      beat += c.dt * (1.1 + 5.4 * k);
      const s = Math.sin(beat) * (0.1 + 0.9 * k);
      wings.forEach((w, i) => w && w.quaternion.setFromAxisAngle(axis, s * most * (i ? -1 : 1)).multiply(restOf(w).q));
      o.position.y = rest.p.y - 0.05 * Math.sin(beat - 0.5) * (0.12 + 0.88 * k);
      o.position.x = rest.p.x + 0.03 * drift(c.t * 0.4, 0.6);
    });
    r.shows.push(
      r.toy("gull", o.position, 0.24, (f) => {
        flaps = Math.max(flaps, f);
        hooks.knock("gull", 0, 0.7 * f, rest.p);
      }, () => (flaps = Math.max(flaps, 0.25))),
    );
  });

  // the mouse in the wall is as curious as you are, and quicker
  r.give("mouse", (o, rest, a) => {
    const out = Number(a?.out ?? 0.05);
    const axis = new THREE.Vector3().fromArray((a?.axis as number[]) ?? [1, 0, 0]);
    const peek = new Spring(0, 0.5, 0.9);
    let shy = 2;
    r.each((c) => {
      if (c.pointer && Math.hypot(c.pointer.x - rest.p.x, c.pointer.y - rest.p.y) < 0.55 && c.here.workshop > 0.5) shy = 2.6;
      shy = Math.max(0, shy - c.dt);
      peek.target = shy > 0 || c.still ? 0 : 0.55 + 0.45 * drift(c.t * 0.5, 0.21);
      peek.speed = shy > 0 ? 2.6 : 0.5;
      const p = clamp(peek.step(c.dt), 0, 1.1);
      o.position.copy(rest.p).addScaledVector(axis, out * p);
      o.rotation.set(rest.r.x, rest.r.y + (c.still ? 0 : 0.35 * drift(c.t * 0.9, 0.44) * p), rest.r.z);
    });
    r.toy("mouse", rest.p.clone(), 0.1, (f) => {
      shy = 4;
      hooks.knock("squeak", 0, 0.5 * f, rest.p);
    });
  });

  // the sea leaks through the ceiling, one drop at a time, into the bucket
  const wet = r.anchor("bucket")?.at;
  const splash = new Spring(0, 1.5, 0.14);
  r.give("boat", (o, rest) => {
    r.each((c) => {
      const s = splash.step(c.dt);
      const t = c.still ? 0 : c.t;
      o.position.y = rest.p.y + 0.0025 * Math.sin(t * 1.9) + 0.012 * s;
      o.position.x = rest.p.x + 0.006 * Math.sin(t * 0.37);
      o.rotation.set(rest.r.x + 0.05 * Math.sin(t * 1.3) + 0.25 * s, rest.r.y + 0.5 * drift(t * 0.13, 0.5), rest.r.z + 0.05 * Math.sin(t * 1.7 + 1) - 0.18 * s);
    });
    r.toy("boat", rest.p.clone(), 0.13, (f) => {
      splash.v += 9 * f;
      hooks.knock("drip", 1, 0.7 * f, rest.p);
    });
  });
  r.give("drip", (o, rest) => {
    const every = 3.1;
    const hang = 0.68;
    const fall = Math.sqrt((2 * Math.max(0.1, rest.p.y - (wet?.[1] ?? 0.6))) / 9.81);
    let landed = -1;
    r.each((c) => {
      const n = Math.floor(c.t / every);
      const age = c.t - n * every;
      const T = age - hang * every;
      if (T < 0 || c.still) {
        const k = c.still ? 0.8 : smooth(0, hang * every, age);
        o.visible = true;
        o.position.copy(rest.p);
        o.scale.set(0.35 + 0.65 * k, 0.12 + 0.88 * k * k, 0.35 + 0.65 * k);
        return;
      }
      o.visible = T < fall;
      o.position.y = rest.p.y - 4.905 * Math.min(T, fall) ** 2;
      o.scale.set(0.8, 1 + T * 0.8, 0.8);
      if (T >= fall && landed !== n) {
        if (landed >= 0) {
          splash.v += 3.4;
          if (c.here.workshop > 0.5) hooks.knock("drip", 1, 0.35, rest.p);
        }
        landed = n;
      }
    });
  });
}

/** The marble run along the wall. It was timed with a real one (workshop.py). */
function marble(r: Room): void {
  r.give("marble", (o, rest, a) => {
    const path = a?.path as unknown as number[][] | undefined;
    if (!path || path.length < 2) return;
    const end = path[path.length - 1][3];
    const ring = Number(a?.bell ?? -1);
    // where it drops from one rail to the next, it can be heard
    const drops: number[] = [];
    for (let i = 1; i < path.length - 1; i++) {
      const v = (k: number) => (path[k][1] - path[k - 1][1]) / Math.max(0.01, path[k][3] - path[k - 1][3]);
      if (v(i) < -0.45 && v(i + 1) > v(i) * 0.35) drops.push(path[i][3]);
    }
    const back = new Spring(1, 2.4, 0.5);
    let t = -1;
    let i = 1;
    let force = 1;
    r.each((c) => {
      o.scale.setScalar(Math.max(0.001, back.step(c.dt)));
      if (t < 0) return;
      const was = t;
      t += c.dt;
      const met = (at: number) => at >= was && at < t;
      if (met(ring)) r.hooks.knock("bell", 0, 0.8 * force, o.position);
      for (const d of drops) if (met(d)) r.hooks.knock("wood", 4, 0.22 * force, o.position);
      if (t <= end) {
        while (i < path.length - 1 && path[i][3] < t) i++;
        const [p, n] = [path[i - 1], path[i]];
        const k = clamp((t - p[3]) / Math.max(1e-3, n[3] - p[3]), 0, 1);
        o.position.set(mix(p[0], n[0], k), mix(p[1], n[1], k), mix(p[2], n[2], k));
      } else if (t > end + 2.2) {
        // somebody small has carried it up again
        o.visible = true;
        o.position.copy(rest.p);
        back.x = 0;
        t = -1;
      } else if (t > end + 1.4) o.visible = false;
    });
    r.shows.unshift(
      r.toy("marble", o.position, 0.2, (f) => {
        if (t >= 0) return;
        t = 0;
        i = 1;
        force = f;
        r.hooks.knock("wood", 5, 0.3 * f, rest.p);
      }),
    );
  });
}

/** A railway round a bucket. It keeps a timetable, and answers to a finger. */
function train(r: Room): void {
  r.give("train", (o, rest) => {
    const whistle = r.anchor("whistle")?.at;
    const from = whistle ? new THREE.Vector3().fromArray(whistle).sub(rest.p) : new THREE.Vector3(0, 0.05, 0.28);
    const stack = new THREE.Vector3();
    let angle = 0;
    let goal = 0;
    let v = 0;
    let top = 0.8;
    let wait = 3;
    let chuff = 0;
    const leave = (laps: number, speed: number, f: number) => {
      goal = Math.max(goal, Math.ceil(angle / (2 * Math.PI) - 1e-6) * 2 * Math.PI) + laps * 2 * Math.PI;
      top = speed;
      r.hooks.knock("whistle", 0, 0.6 * f, rest.p);
      r.hooks.puff(stack, 0.07);
    };
    r.each((c) => {
      const left = goal - angle;
      if (left > 1e-3) {
        const brake = 0.35;
        const most = Math.min(top, Math.sqrt(2 * brake * left) + 0.01);
        v = v < most ? Math.min(most, v + c.dt * 0.5) : most;
        angle += v * c.dt;
        chuff += v * c.dt;
        if (chuff > 0.9 && c.here.workshop > 0.4) {
          chuff = 0;
          r.hooks.puff(stack, 0.045);
        }
        if (goal - angle < 1e-3) {
          angle = goal = 0;
          v = 0;
          wait = 7;
        }
      } else if (!c.still && c.here.workshop > 0.4 && (wait -= c.dt) < 0) leave(3, 0.8, 0.4);
      o.quaternion.setFromAxisAngle(UP, angle).multiply(rest.q);
      stack.copy(from).applyAxisAngle(UP, angle).add(rest.p);
    });
    r.toy("train", rest.p.clone(), 0.33, (f) => leave(2, 1.7, f));
  });
}

/** The good paper plane. It knows one trick: twice round the lamp, and home. */
function plane(r: Room): void {
  r.give("plane", (o, rest, a) => {
    if (!a?.nose || !a.around) return;
    const nose = new THREE.Vector3().fromArray(a.nose as number[]).normalize();
    const mid = new THREE.Vector3().fromArray(a.around as number[]);
    const R = Number(a.radius ?? 1);
    const p: THREE.Vector3[] = [rest.p.clone(), rest.p.clone().addScaledVector(nose, 0.4).add(v1.set(0, 0.1, 0)), rest.p.clone().addScaledVector(nose, 1.05).add(v1.set(0, 0.62, 0))];
    for (let deg = 112; deg <= 1096; deg += 30) {
      const k = (deg - 112) / 984;
      const h = mid.y - 0.14 + 0.08 * Math.sin(k * 14) - 0.26 * smooth(0.86, 1, k) - 0.3 * (1 - smooth(0, 0.12, k));
      p.push(new THREE.Vector3(mid.x + R * Math.cos(deg * RAD), h, mid.z + R * Math.sin(deg * RAD)));
    }
    // it comes in over the visitor's shoulder, and slides the last bit
    p.push(new THREE.Vector3(1.55, 1.42, 1.75), new THREE.Vector3(2.05, 1.05, 2.42), rest.p.clone().addScaledVector(nose, -0.62).add(v1.set(0, 0.24, 0)), rest.p.clone().addScaledVector(nose, -0.22).add(v1.set(0, 0.035, 0)), rest.p.clone());
    const way = new THREE.CatmullRomCurve3(p, false, "centripetal");
    way.arcLengthDivisions = 600;
    const long = way.getLength();
    let s = -1;
    let v = 0;
    let bank = 0;
    const ahead = new THREE.Vector3();
    const was = nose.clone();
    r.each((c) => {
      if (s < 0) return;
      const left = long - s;
      // thrown, then gliding, then braking on the floor
      const want = s < 1.2 ? 2.6 : left < 0.5 ? 0.25 + left * 2.6 : 1.75 + 0.35 * Math.sin(s * 1.1);
      v += (want - v) * (1 - Math.exp(-c.dt * 5));
      s = Math.min(long, s + v * c.dt);
      if (long - s < 0.004) {
        s = -1;
        o.position.copy(rest.p);
        o.quaternion.copy(rest.q);
        lighten(o, 1);
        return;
      }
      const u = s / long;
      way.getPointAt(u, o.position);
      way.getTangentAt(u, ahead);
      const turning = v1.crossVectors(was, ahead).y / Math.max(c.dt, 1e-3);
      was.copy(ahead);
      const air = smooth(0, 0.5, s) * smooth(0, 0.7, left);
      lighten(o, 1 + 3.2 * smooth(0.1, 1.4, s) * smooth(0.1, 1.2, left));
      bank += (clamp(turning * 0.42, -0.95, 0.95) * air - bank) * (1 - Math.exp(-c.dt * 6));
      o.quaternion.copy(rest.q);
      o.quaternion.premultiply(q1.setFromUnitVectors(nose, ahead));
      o.quaternion.premultiply(q1.setFromAxisAngle(ahead, -bank));
    });
    r.shows.splice(1, 0, r.toy("plane", o.position, 0.2, (f) => {
      if (s >= 0) return;
      s = 0;
      v = 3;
      bank = 0;
      was.copy(nose);
      r.hooks.knock("paper", 0, 0.7 * f, rest.p);
    }));
  });
}

// ------------------------------------------------------------------- the attic

function attic(r: Room, hung: (name: string) => { ax: number } | null): void {
  const { hooks } = r;
  // a bird that walked in with the snow, and has seen the bun
  r.give("bird", (o, rest) => {
    const hop = new Spring(0, 3.2, 0.32);
    let look = 0;
    let y = 0;
    r.each((c) => {
      if (!c.still && Math.floor(c.t * 0.9) % 5 === 0) look = Math.sin(Math.floor(c.t * 0.9) * 2.4) * 0.8;
      const h = Math.max(0, hop.step(c.dt));
      y = mix(y, look, 1 - Math.exp(-c.dt * 12));
      o.position.y = rest.p.y + h * 0.2;
      o.rotation.set(rest.r.x, rest.r.y + y, rest.r.z + h * 0.5);
    });
    r.shows.push(
      r.toy("bird", v1.copy(rest.p).add(v2.set(0, 0.07, 0)).clone(), 0.13, (f) => {
        hop.v = 9 * f;
        hooks.knock("bird", 0, 0.8 * f, rest.p);
      }, () => (hop.v = 4)),
    );
  });
  // the other builder, 6 cm tall: he counts the matches
  r.give("mouse", (o, rest) => {
    const hop = new Spring(0, 4, 0.3);
    r.each((c) => {
      const n = c.still ? 0 : smooth(0.55, 0.75, drift(c.t * 0.7, 0.13));
      o.position.y = rest.p.y + Math.max(0, hop.step(c.dt)) * 0.05 + (c.still ? 0 : 0.0025 * Math.abs(Math.sin(c.t * 7)) * n);
      o.rotation.y = rest.r.y + (c.still ? 0 : 0.5 * drift(c.t * 0.45, 0.7));
    });
    r.toy("mouse", v1.copy(rest.p).add(v2.set(0, 0.05, 0)).clone(), 0.09, (f) => {
      hop.v = 14 * f;
      hooks.knock("squeak", 1, 0.5 * f, rest.p);
    });
  });
  // the builder on the little roof waves the crate in; and you, if you like
  r.give("builder", (o, rest) => {
    ride(o, r.part("builder_arm"));
    const face = new Spring(0, 0.5, 0.9);
    let hello = 0;
    r.each((c) => {
      hello = Math.max(0, hello - c.dt);
      const crate = hung("crate")?.ax ?? 0;
      face.target = hello > 0 ? -0.34 : crate * 1.2;
      o.rotation.y = rest.r.y + face.step(c.dt);
    });
    r.give("builder_arm", (arm, own) => {
      const wave = new Spring(0, 0.8, 0.6);
      r.each((c) => {
        wave.target = hello > 0.3 ? 1 : 0;
        const w = wave.step(c.dt);
        const beat = c.still ? 0 : Math.sin(c.t * (2.6 + 5.5 * clamp(w, 0, 1)));
        arm.rotation.set(own.r.x, own.r.y, own.r.z + (0.1 + 0.2 * w) * beat);
      });
    });
    const at = v1.copy(rest.p).add(v2.set(0, 0.55, 0.05)).clone();
    r.shows.unshift(
      r.toy("builder", at, 0.32, (f) => {
        hello = 2.8;
        hooks.knock("wood", 3, 0.4 * f, at);
      }, () => (hello = Math.max(hello, 0.9))),
    );
  });
  r.give("winch", (o, rest) => r.each((c) => (o.rotation.z = rest.r.z + (c.still ? 0 : 0.06 * Math.sin(c.t * 0.7)) + (hung("crate")?.ax ?? 0) * 0.6)));
  r.give("tarp", (o, rest) => {
    const tug = new Spring(0, 1.6, 0.18);
    r.each((c) => {
      const wind = c.still ? 0 : gust(c.t);
      o.rotation.z = rest.r.z + wind * 0.055 + (c.still ? 0 : 0.012 * Math.sin(c.t * 5.3) * (0.3 + wind)) + tug.step(c.dt) * 0.05;
    });
    r.toy("tarp", v1.copy(rest.p).add(v2.set(0.9, -0.75, 0.4)).clone(), 0.42, (f) => {
      tug.v += 8 * f;
      hooks.knock("cloth", 0, 0.6 * f, rest.p);
    });
  });
}

// ------------------------------------------------------------------ the cellar

function cellar(r: Room, mood: Mood, sign: () => void): void {
  const { hooks } = r;
  let jolt = 0; // somebody pressed the one key they were told not to press

  // the exhibits: they turn, and rise a little when they are looked at
  let n = 0;
  for (const [slug] of r.anchors("exhibit:")) {
    r.give(`relic:${slug}`, (o, rest) => {
      const lift = new Spring(0, 1.1, 0.7);
      const own = n++ * 0.7;
      let a = own;
      r.each((c) => {
        lift.target = c.exhibit === slug ? 1 : 0;
        if (jolt === 1) lift.v += 6;
        const k = lift.step(c.dt);
        a += c.dt * (c.still ? 0 : 0.35 + 2.4 * k);
        o.rotation.y = a;
        o.position.y = rest.p.y + (c.still ? 0 : 0.006 * Math.sin(c.t * 0.9 + a)) + 0.03 * k;
      });
    });
    // and the machines play by themselves, as they always did
    r.give(`stick:${slug}`, (o, rest) => {
      const x = new Spring(0, 5, 0.6);
      const z = new Spring(0, 5, 0.6);
      const seed = n++ * 1.7;
      r.each((c) => {
        const played = c.exhibit === slug || jolt > 0;
        const beat = Math.floor(c.t * (played ? 6 : 1.4) + seed);
        const go = !c.still && (played || beat % 5 === 0);
        x.target = go ? 0.3 * Math.sign(Math.sin(beat * 12.9898) + 0.2) : 0;
        z.target = go ? 0.3 * Math.sign(Math.sin(beat * 78.233)) : 0;
        o.rotation.set(rest.r.x + x.step(c.dt), rest.r.y, rest.r.z + z.step(c.dt));
      });
    });
  }

  // the night watch. He was awake, he says
  r.give("guard_head", (o, rest) => {
    const up = new Spring(0, 0.7, 0.6);
    let awake = 0;
    r.each((c) => {
      if (c.exhibit || jolt > 0) awake = Math.max(awake, 1.6);
      awake = Math.max(0, awake - c.dt);
      up.target = awake > 0 ? 1 : 0;
      const w = clamp(up.step(c.dt), 0, 1);
      // asleep: the head sinks, and comes up with a start
      const nod = (c.t * 0.17) % 1;
      const sink = c.still ? 0.2 : 0.34 * smooth(0, 0.8, nod) * (1 - smooth(0.86, 0.9, nod));
      o.rotation.set(rest.r.x + mix(sink, -0.05, w), rest.r.y + 0.25 * w, rest.r.z + (c.still ? 0 : 0.05 * Math.sin(c.t * 0.5)));
    });
    r.toy("guard", v1.copy(rest.p).add(v2.set(0, 0.06, 0)).clone(), 0.2, (f) => {
      awake = 4;
      hooks.knock("wood", 1, 0.5 * f, rest.p);
    }, () => (awake = Math.max(awake, 1)));
  });

  // who takes the pixels home
  r.give("mouse", (o, rest) => {
    const door = r.anchor("mouse_door")?.at ?? [rest.p.x, rest.p.y, rest.p.z - 1.6];
    const faces = Math.atan2(-0.848, -0.53);
    const dx = door[0] - rest.p.x;
    const dz = door[2] + 0.02 - rest.p.z;
    const long = Math.hypot(dx, dz);
    const turn = new Spring(0, 2.4, 0.8);
    let s = 0; // metres on the way to the door
    let way = 0; // 1 running home, -1 coming back
    let hidden = 0;
    const run = () => {
      if (way > 0 || hidden > 0) return;
      way = 1;
      hooks.knock("squeak", 2, 0.5, rest.p);
    };
    r.each((c) => {
      if (jolt === 1) run();
      if (hidden > 0) {
        hidden -= c.dt;
        if (hidden <= 0) way = -1;
      }
      const yaw = way > 0 ? Math.atan2(dx, dz) - faces : way < 0 ? Math.atan2(-dx, -dz) - faces : 0;
      turn.target = Math.atan2(Math.sin(yaw), Math.cos(yaw));
      if (way) {
        s = clamp(s + way * c.dt * (way > 0 ? 1.9 : 0.5), 0, long);
        if (way > 0 && s >= long) {
          way = 0;
          hidden = 6;
        } else if (way < 0 && s <= 0) way = 0;
      }
      o.visible = hidden <= 0;
      const k = s / long;
      const hop = way ? Math.abs(Math.sin(s * 24)) * 0.014 : 0;
      o.position.set(rest.p.x + dx * k, rest.p.y + hop, rest.p.z + dz * k);
      o.rotation.y = rest.r.y + turn.step(c.dt) + (way || c.still ? 0 : 0.12 * drift(c.t * 0.8, 0.3));
    });
    r.shows.push(r.toy("mouse", o.position, 0.12, run));
  });

  // the old front page's own mascot. It sleeps; it has earned it
  r.give("dot", (o, rest) => {
    const jump = new Spring(0, 2.6, 0.24);
    r.each((c) => {
      if (jolt === 1) jump.v += 9;
      const b = c.still ? 0 : Math.sin(c.t * 1.1);
      const j = jump.step(c.dt);
      o.scale.set(1 + 0.012 * b - 0.10 * j, 1 - 0.022 * b + 0.16 * j, 1);
      o.position.y = rest.p.y + Math.max(0, j) * 0.03;
    });
    r.give("dot_z", (z, own) => {
      r.each((c) => {
        // it was drawn in steps, so it floats in steps
        const step = c.still ? 0 : Math.floor(c.t * 1.6) % 4;
        z.position.copy(own.p).add(v1.set(0, step * 0.008, 0));
        z.visible = Math.abs(jump.x) < 0.25 && step !== 3;
      });
    });
    r.toy("dot", rest.p.clone(), 0.2, (f) => {
      jump.v += 11 * f;
      hooks.knock("blip", 0, 0.5 * f, rest.p);
    }, () => (jump.v += 3));
  });

  // the light switch: off, and the hall is lit by the things in it
  let lightsOn = true;
  const light = new Spring(1, 1.6, 0.9);
  r.give("switch", (o, rest) => {
    const lever = new Spring(0, 5, 0.6);
    r.each((c) => {
      lever.target = lightsOn ? 0 : 1.32;
      o.rotation.x = rest.r.x + lever.step(c.dt);
    });
    r.toy("switch", v1.copy(rest.p).add(v2.set(0, 0.02, 0.05)).clone(), 0.13, (f) => {
      lightsOn = !lightsOn;
      hooks.knock("click", lightsOn ? 1 : 0, 0.7 * f, rest.p);
    });
  });
  // and the forbidden one
  let since = -1;
  r.give("button", (o, rest) => {
    const down = new Spring(0, 4, 0.5);
    r.each((c) => {
      down.target = since >= 0 && since < 0.25 ? 1 : 0;
      o.position.z = rest.p.z - 0.016 * down.step(c.dt);
    });
    r.shows.push(
      r.toy("button", v1.copy(rest.p).add(v2.set(0, 0, 0.04)).clone(), 0.12, (f) => {
        if (since >= 0) return;
        since = 0;
        hooks.knock("click", 2, 0.9 * f, rest.p);
        sign();
      }),
    );
  });
  r.each((c) => {
    if (since >= 0) {
      jolt = jolt === 0 ? 1 : 2; // 1 for one frame: everybody jumps once
      since += c.dt;
      if (since > 2.6) {
        since = -1;
        jolt = 0;
      }
    }
    light.target = lightsOn ? 1 : 0.03;
    const l = clamp(light.step(c.dt), 0, 1.2);
    const fuse = since < 0 || c.still ? 1 : blownFuse(since);
    mood.cellarAux = l * fuse;
    mood.cellarLamp = fuse > 1 ? 1.6 : mix(1, fuse, 0.72);
  });
}

// -------------------------------------------------------------------- the land

/** What a find sounds like when it is tapped. */
const RINGS: Record<string, [Knock, number]> = {
  mitten: ["soft", 0],
  marble: ["glass", 1],
  car: ["metal", 1],
  key: ["metal", 2],
  horse: ["wood", 1],
  bottle: ["glass", 0],
  pipe: ["wood", 5],
  comb: ["wood", 4],
  geode: ["glass", 2],
  mascot: ["blip", 1],
  swimmer: ["wood", 0],
  ammonite: ["wood", 2],
};

function land(r: Room): void {
  const { hooks } = r;

  // the mole has the paper. He reads every line, and looks up if he must
  r.give("mole_head", (o, rest) => {
    const y = new Spring(0, 1.2, 0.8);
    const x = new Spring(0, 1.2, 0.7);
    let up = 0;
    r.each((c) => {
      up = Math.max(0, up - c.dt);
      const line = (c.t * 0.34) % 1;
      const reads = c.still ? 0 : mix(-0.16, 0.16, smooth(0, 0.86, line)) * (1 - smooth(0.9, 1, line) * 2);
      y.target = up > 0 ? clamp(((c.pointer?.x ?? rest.p.x) - rest.p.x) * 0.5, -0.6, 0.6) : reads;
      x.target = up > 0 ? -0.55 : c.still ? 0 : 0.03 * Math.sin(line * 6.28);
      o.rotation.set(rest.r.x + x.step(c.dt), rest.r.y + y.step(c.dt), rest.r.z);
    });
    r.toy("mole", v1.copy(rest.p).add(v2.set(0, 0.04, 0.03)).clone(), 0.17, (f) => {
      up = 2.6;
      hooks.knock("squeak", 3, 0.5 * f, rest.p);
    }, () => (up = Math.max(up, 1.1)));
  });
  r.give("dormouse", (o, rest) => {
    const roll = new Spring(0, 0.9, 0.22);
    r.each((c) => {
      const b = c.still ? 0 : Math.sin(c.t * 0.9);
      o.scale.set(1 + 0.01 * b, 1 + 0.022 * b, 1 + 0.022 * b);
      o.rotation.z = rest.r.z + 0.22 * roll.step(c.dt);
    });
    r.toy("dormouse", v1.copy(rest.p).add(v2.set(0, 0.09, 0)).clone(), 0.16, (f) => {
      roll.v += 4 * f;
      hooks.knock("squeak", 4, 0.3 * f, rest.p);
    });
  });
  // somebody with a small brush, and all the time in the world
  r.give("digger_arm", (o, rest) => {
    let keen = 0;
    let beat = 0;
    r.each((c) => {
      if (c.still && keen <= 0) return;
      keen = Math.max(0, keen - c.dt);
      beat += c.dt * (keen > 0 ? 17 : 7);
      const k = keen > 0 ? 1.4 : smooth(-0.3, 0.2, Math.sin(c.t * 0.5));
      o.rotation.set(rest.r.x + 0.05 * k * Math.sin(beat * 0.5), rest.r.y + 0.09 * k * Math.sin(beat), rest.r.z + 0.05 * k * Math.cos(beat));
    });
    r.toy("digger", v1.copy(rest.p).add(v2.set(0.1, 0.05, 0)).clone(), 0.32, (f) => {
      keen = 2.2;
      hooks.knock("brush", 0, 0.6 * f, rest.p);
      hooks.puff(v1.copy(rest.p).add(v2.set(-0.34, 0.02, 0.22)), 0.1);
    });
  });
  // one lifts one's hat
  r.give("snowman_hat", (o, rest) => {
    const lift = new Spring(0, 1.5, 0.42);
    let held = 0;
    let was = 0;
    r.each((c) => {
      held = Math.max(0, held - c.dt);
      lift.target = held > 0 ? 1 : 0;
      const l = lift.step(c.dt);
      if (was > 0.05 && l <= 0.05 && lift.v < -1.5) hooks.puff(rest.p, 0.09);
      was = l;
      const k = Math.max(0, l);
      o.position.set(rest.p.x - 0.05 * k, rest.p.y + 0.24 * k, rest.p.z + 0.03 * k);
      o.rotation.set(rest.r.x - 0.1 * k, rest.r.y, rest.r.z + 0.34 * k);
    });
    const at = v1.copy(rest.p).add(v2.set(0, 0.04, 0.02)).clone();
    r.shows.push(
      r.toy("snowman", at, 0.3, (f) => {
        held = 0.75;
        hooks.knock("soft", 1, 0.6 * f, at);
      }, () => (held = Math.max(held, 0.12))),
    );
  });
  r.give("bird", (o, rest) => {
    const hop = new Spring(0, 3.2, 0.3);
    let turn = 0;
    let peck = 0;
    r.each((c) => {
      const h = Math.max(0, hop.step(c.dt));
      const beat = Math.floor(c.t * 0.7);
      const eats = !c.still && beat % 3 !== 0;
      peck = mix(peck, eats && Math.sin(c.t * 9) > 0.2 ? 1 : 0, 1 - Math.exp(-c.dt * 18));
      turn = mix(turn, c.still ? 0 : 0.5 * Math.sin(beat * 2.4), 1 - Math.exp(-c.dt * 9));
      o.position.y = rest.p.y + 0.14 * h;
      q1.setFromAxisAngle(UP, turn);
      o.quaternion.copy(rest.q).premultiply(q1);
      // it was carved facing +x and then turned: its beak goes down about its own z
      o.quaternion.multiply(q1.setFromAxisAngle(v1.set(0.342, 0, -0.94), 0.32 * peck * (1 - h)));
    });
    r.toy("bird", v1.copy(rest.p).add(v2.set(0, 0.06, 0)).clone(), 0.2, (f) => {
      hop.v = 9 * f;
      hooks.knock("bird", 1, 0.7 * f, rest.p);
    }, () => (hop.v = 3.5));
  });
  // it has found the molehill, and is waiting for an explanation
  r.give("hare", (o, rest) => {
    const flat = new Spring(0, 3, 0.35);
    let air = -1;
    r.each((c) => {
      const f = flat.step(c.dt);
      let y = 0;
      if (air >= 0) {
        air += c.dt;
        y = Math.max(0, 2.75 * air - 4.905 * air * air);
        if (air > 0.1 && y <= 0) {
          air = -1;
          flat.v += 7;
          hooks.puff(rest.p, 0.16);
          hooks.knock("soft", 1, 0.5, rest.p);
        }
      }
      const sniff = c.still ? 0 : smooth(0.4, 0.6, drift(c.t * 0.6, 0.87)) * Math.sin(c.t * 21) * 0.012;
      const k = y > 0 ? 0.12 : -0.16 * f;
      o.position.y = rest.p.y + y;
      o.scale.set(1 - k * 0.5, 1 + k + sniff, 1 - k * 0.5);
      o.rotation.z = rest.r.z + (y > 0 ? 0.12 : 0) + sniff;
    });
    r.shows.push(
      r.toy("hare", v1.copy(rest.p).add(v2.set(0, 0.2, 0)).clone(), 0.28, (f) => {
        if (air >= 0) return;
        air = 0;
        hooks.puff(rest.p, 0.1);
        hooks.knock("soft", 0, 0.5 * f, rest.p);
      }, () => (flat.v += 1.6)),
    );
  });
  r.give("gate", (o, rest) => {
    const swing = new Spring(0, 0.32, 0.12);
    r.each((c) => (o.rotation.y = rest.r.y + swing.step(c.dt) * 0.5 + (c.still ? 0 : 0.035 * gust(c.t + 2))));
    r.toy("gate", v1.copy(rest.p).add(v2.set(0.3, 0, 0.35)).clone(), 0.55, (f) => {
      swing.v += 1.6 * f;
      hooks.knock("creak", 1, 0.6 * f, rest.p);
    });
  });

  // twelve small things that somebody dropped, long before the house
  const finds = r.anchors("find:");
  for (const [name, a] of finds) {
    const at = new THREE.Vector3().fromArray(a.at);
    const near = at.clone();
    near.z += 0.06;
    const t = r.toy(`find:${name}`, at, Math.min(0.5, Number(a.r ?? 0.2)), (f) => {
      const [what, pitch] = RINGS[name] ?? ["wood", 1];
      hooks.knock(what, pitch, 0.6 * f, at);
      hooks.glint(near);
    }, () => hooks.glint(near));
    t.find = name;
  }
  if (finds.length) {
    let next = 5;
    let i = 0;
    r.each((c) => {
      if (c.still || (next -= c.dt) > 0) return;
      next = 4.2;
      i = (i + 5) % finds.length;
      hooks.glint(v1.fromArray(finds[i][1].at).add(v2.set(0, 0, 0.06)));
    });
  }
}

// ------------------------------------------------------------------- the shell

function shell(r: Room): void {
  const { hooks } = r;
  r.give("vane", (o, rest) => {
    const turn = new Spring(0, 0.35, 0.35);
    r.each((c) => {
      if (!c.still) turn.target += c.dt * 0.72 * drift(c.t * 0.21, 0.5);
      o.rotation.y = rest.r.y + turn.step(c.dt) + (c.still ? 0 : gust(c.t) * 0.5);
    });
    const at = v1.copy(rest.p).add(v2.set(0, 0.25, 0)).clone();
    r.shows.push(
      r.toy("vane", at, 0.42, (f) => {
        turn.v += 14 * f;
        hooks.knock("metal", 0, 0.5 * f, at);
      }, () => (turn.v += 2.5)),
    );
  });
  // the fish on the outside wall says how high the sea stands indoors
  r.give("tide", (o, rest) => {
    r.each((c) => {
      const t = c.still ? 0 : c.t;
      o.position.y = rest.p.y - 1.05 * (1 - clamp(c.sea, 0, 1)) + 0.035 * Math.sin(t * 1.3) + 0.02 * Math.sin(t * 2.9 + 1);
      o.rotation.x = rest.r.x + 0.07 * Math.sin(t * 1.3 + 0.8);
    });
    r.toy("tide", o.position, 0.2, (f) => hooks.knock("drip", 1, 0.6 * f, rest.p));
  });
  r.give("bulbs", (o, rest) => r.each((c) => o.rotation.set(rest.r.x + (c.still ? 0 : 0.012 * Math.sin(c.t * 1.1) + 0.02 * gust(c.t)), rest.r.y, rest.r.z)));
}

// ------------------------------------------------------------ the sitting room

/** The calm sea in the sitting room (surf.py says the same). */
const CALM_SEA = 3.37;
/** How far into the room something stands: 0 the cut, 1 the back wall. */
const deep = (z: number) => clamp((2.2 - z) / 4.4, 0, 1);

/** How high the water stands at `x`: on the back of the wave when you come from
 *  the left, on the flat water in front of it when you come from the right. */
function level(x: number, z: number, t: number, sea: number, fromRight: boolean): { y: number; slope: number } {
  const v = deep(z);
  const n = 26;
  let was = waterAt(fromRight ? 1 : 0, v, t, sea);
  for (let i = 1; i <= n; i++) {
    const now = waterAt(fromRight ? 1 - i / n : i / n, v, t, sea);
    if (fromRight ? now.x <= x : now.x >= x) {
      const k = clamp((x - was.x) / (now.x - was.x || 1), 0, 1);
      return { y: mix(was.y, now.y, k), slope: mix(was.slope, now.slope, k) };
    }
    was = now;
  }
  return { y: was.y, slope: 0 };
}

/** A carved head looks somewhere: turned about the way it was made to face. */
function face(o: THREE.Object3D, rest: Rest, faces: number, yaw: number, pitch: number): void {
  const a = faces + yaw;
  o.quaternion.setFromAxisAngle(UP, yaw);
  o.quaternion.premultiply(q1.setFromAxisAngle(v1.set(Math.cos(a), 0, -Math.sin(a)), pitch)).multiply(rest.q);
}
/** How far that head has to turn to see `at`, and how far down. */
function sees(from: THREE.Vector3, at: THREE.Vector3, faces: number): [number, number] {
  const [x, y, z] = [at.x - from.x, at.y - from.y, at.z - from.z];
  const a = Math.atan2(x, z) - faces;
  return [Math.atan2(Math.sin(a), Math.cos(a)), -Math.atan2(y, Math.hypot(x, z))];
}

function surf(r: Room): void {
  const { hooks } = r;
  // whatever was not nailed down when the sea came in
  let n = 0;
  for (const [name] of r.anchors("float:")) {
    r.give(name, (o, rest) => {
      const seed = n++;
      const bob = new Spring(0, 1.1, 0.16);
      const right = rest.p.x > 0.5;
      r.each((c) => {
        const t = c.still ? 0 : c.t;
        const a = t * (0.7 + 0.11 * seed) + seed * 2.1;
        const slope = clamp(-c.spin * 0.0016, -0.12, 0.12);
        const b = bob.step(c.dt);
        const w = level(rest.p.x, rest.p.z, t, c.sea, right);
        const y = CALM_SEA + clamp(w.y - CALM_SEA, -0.05, 0.3) * 0.8;
        o.position.set(rest.p.x + 0.05 * Math.sin(a * 0.43), y + 0.01 * Math.sin(a * 2.1) + (rest.p.x - 0.55) * slope * 0.5 + 0.05 * b, rest.p.z + 0.04 * Math.cos(a * 0.37));
        o.rotation.set(rest.r.x + 0.07 * Math.sin(a * 1.7) + 0.3 * b, rest.r.y + 0.22 * Math.sin(a * 0.31), rest.r.z + 0.08 * Math.sin(a * 1.3 + 1) + slope + w.slope * 0.5);
      });
      r.toy(name, o.position, 0.2, (f) => {
        bob.v -= 7 * f;
        hooks.knock("drip", 1, 0.7 * f, o.position);
      }, () => (bob.v -= 1.5));
    });
  }

  const jumper = diver(r);

  // the founder has noticed that his chair floats. He says nothing
  ride(r.part("armchair"), r.part("founder_head"));
  r.give("armchair", (o, rest) => {
    const bob = new Spring(0, 0.55, 0.14);
    let hello = 0;
    r.each((c) => {
      const t = c.still ? 0 : c.t;
      hello = Math.max(0, hello - c.dt);
      const b = bob.step(c.dt);
      o.position.y = rest.p.y + 0.012 * Math.sin(t * 0.8) + 0.03 * b;
      o.rotation.set(rest.r.x + 0.008 * Math.sin(t * 0.63 + 1) + 0.05 * b, rest.r.y + 0.012 * Math.sin(t * 0.21), rest.r.z + 0.014 * Math.sin(t * 0.8 + 0.9) - 0.04 * b);
    });
    const eyes = new THREE.Vector3();
    r.give("founder_head", (head, own) => {
      const faces = 33 * RAD;
      const y = new Spring(0, 0.6, 0.85);
      const x = new Spring(0, 0.6, 0.85);
      head.getWorldPosition(eyes);
      eyes.y += 0.1;
      r.each((c) => {
        const diving = jumper?.air;
        let [a, b] = [0.1 * drift(c.t * 0.3, 0.2), 0.05 * drift(c.t * 0.4, 0.6)];
        if (hello > 0) [a, b] = [-faces, -0.03 + 0.13 * hump(hello, 1.5, 2.2)]; // a short nod: evening
        else if (diving) [a, b] = sees(eyes, diving, faces);
        else if ((c.here.surf ?? 0) > 0.6 && c.pointer) [a, b] = sees(eyes, v2.copy(c.pointer).setZ(1.9), faces);
        y.target = c.still && hello <= 0 ? 0 : clamp(a, -1.1, 0.95);
        x.target = c.still && hello <= 0 ? 0 : clamp(b, -0.5, 0.45);
        face(head, own, faces, y.step(c.dt), x.step(c.dt));
      });
    });
    r.shows.push(
      r.toy("founder", eyes, 0.26, (f) => {
        hello = 2.6;
        bob.v -= 1.6 * f;
        hooks.knock("wood", 1, 0.4 * f, eyes);
      }, () => (hello = Math.max(hello, 0.7))),
    );
  });

  // the cat went up the bookcase when the sea came in, and is not coming down
  r.give("cat_head", (o, rest, a) => {
    const faces = 62 * RAD;
    const eyes = new THREE.Vector3().fromArray(r.anchor("cat")?.at ?? a?.at ?? rest.p.toArray());
    const y = new Spring(0, 1.3, 0.8);
    const x = new Spring(0, 1.3, 0.8);
    let cross = 0;
    r.each((c) => {
      cross = Math.max(0, cross - c.dt);
      // it looks at whatever moves, and at nothing in particular
      const step = Math.floor(c.t * 0.35);
      let [a, b] = [0.5 * Math.sin(step * 2.4), 0.3 + 0.25 * Math.sin(step * 1.7)];
      if (jumper?.air) [a, b] = sees(eyes, jumper.air, faces);
      else if ((c.here.surf ?? 0) > 0.6 && c.pointer) [a, b] = sees(eyes, v2.copy(c.pointer).setZ(1.6), faces);
      y.target = c.still ? 0 : clamp(a, -0.95, 1.05);
      x.target = c.still ? 0 : clamp(b, -0.35, 0.62);
      face(o, rest, faces, y.step(c.dt), x.step(c.dt));
    });
    r.give("cat_tail", (tail, own) => {
      let k = 0.3;
      let beat = 0;
      r.each((c) => {
        if (c.still) return;
        k += ((cross > 0 || jumper?.air ? 1 : 0.32) - k) * (1 - Math.exp(-c.dt * 2));
        beat += c.dt * (1.1 + 3.4 * k);
        const s = Math.sin(beat) + 0.35 * Math.sin(beat * 2.3);
        tail.rotation.set(own.r.x + 0.3 * k * s, own.r.y, own.r.z + 0.05 * k * Math.sin(beat * 0.7));
      });
    });
    r.shows.push(
      r.toy("cat", eyes, 0.2, (f) => {
        cross = 3;
        x.v += 1.4;
        hooks.knock("cat", 0, 0.8 * f, eyes);
      }, () => (cross = Math.max(cross, 0.8))),
    );
  });

  // two pictures nobody can hang straight. You can; it lasts for a while
  for (const [name, off, reach] of [["portrait", -5.2, 0.3], ["winter", 2.2, 0.26]] as const)
    r.give(name, (o, rest, a) => {
      const hangs = new Spring(0, 0.85, 0.09);
      let straight = 0;
      r.each((c) => {
        straight = Math.max(0, straight - c.dt);
        hangs.target = straight > 0 ? -off * RAD : 0;
        hangs.damping = straight > 0 ? 0.32 : 0.09;
        hangs.v -= clamp(c.spinChange * 0.0006, -0.2, 0.2) * 60 * Math.min(c.dt, 0.1);
        o.rotation.z = rest.r.z + hangs.step(c.dt);
      });
      const at = new THREE.Vector3().fromArray(a?.at ?? [rest.p.x, rest.p.y - 0.36, rest.p.z]);
      const toy = r.toy(name, at, reach, (f) => {
        straight = 2.6;
        hooks.knock("wood", 3, 0.35 * f, at);
      }, () => (hangs.v += 0.12));
      if (name === "portrait") r.shows.push(toy);
    });

  // the clock on the mantelpiece is right: it asks the visitor's own
  const turned = new THREE.Vector3(Math.sin(7 * RAD), 0, Math.cos(7 * RAD));
  let told = -1;
  r.each((c) => {
    const s = Math.floor(c.t);
    if (s === told) return;
    told = s;
    const now = new Date();
    const m = now.getMinutes() + now.getSeconds() / 60;
    r.give("clock_hour", (o, rest) => o.quaternion.setFromAxisAngle(turned, -((now.getHours() % 12) + m / 60) * 30 * RAD).multiply(rest.q));
    r.give("clock_minute", (o, rest) => o.quaternion.setFromAxisAngle(turned, -m * 6 * RAD).multiply(rest.q));
  });
  const clock = r.anchor("clock")?.at;
  if (clock) r.toy("clock", clock, 0.13, (f) => hooks.knock("bell", 0, 0.4 * f, v1.fromArray(clock)));

  // it stands on the edge of its own foot
  r.give("floor_lamp", (o, rest) => {
    const x = new Spring(0, 0.5, 0.07);
    const z = new Spring(0, 0.44, 0.07);
    r.each((c) => {
      const t = c.still ? 0 : c.t;
      z.v -= clamp(c.spinChange * 0.0006, -0.2, 0.2) * 60 * Math.min(c.dt, 0.1);
      o.rotation.set(rest.r.x + 0.045 * x.step(c.dt) + 0.006 * Math.sin(t * 0.7), rest.r.y, rest.r.z + 0.05 * z.step(c.dt) + 0.008 * Math.sin(t * 0.9 + 1));
    });
    const at = v1.copy(rest.p).add(v2.set(0.2, 1.76, 0.08)).clone();
    r.toy("floor_lamp", at, 0.28, (f) => {
      z.v += 3.4 * f;
      x.v += 1.6 * f;
      hooks.knock("lamp", 2, 0.5 * f, at);
    }, () => (z.v += 0.5));
  });

  // the life ring on its peg: against the wall it can only swing one way
  r.give("lifering", (o, rest) => {
    const p = new Spring(0, 0.95, 0.07);
    r.each((c) => (o.rotation.x = rest.r.x + clamp(p.step(c.dt), -1.4, 1.4) * 0.22 + (c.still ? 0 : 0.012 * Math.sin(c.t * 1.1))));
    r.toy("lifering", v1.copy(rest.p).add(v2.set(0, -0.26, 0)).clone(), 0.26, (f) => {
      p.v += 5.5 * f;
      hooks.knock("soft", 0, 0.6 * f, rest.p);
    }, () => (p.v += 0.9));
  });

  // a warm wind comes in from the other side of the glass
  for (const [name, side] of [["curtain_l", 1], ["curtain_r", -1]] as const)
    r.give(name, (o, rest) => {
      const puff = new Spring(0, 0.8, 0.3);
      r.each((c) => {
        const wind = c.still ? 0 : drift(c.t * 0.6, side > 0 ? 0.4 : 0.55);
        o.rotation.y = rest.r.y - side * (0.1 * wind + 0.12 * puff.step(c.dt));
        o.rotation.x = rest.r.x - 0.035 * wind - 0.03 * puff.x;
        o.scale.x = 1 + (c.still ? 0 : 0.012 * Math.sin(c.t * 1.7 + side));
      });
      const at = v1.copy(rest.p).add(v2.set(side * 0.36, -0.75, 0.2)).clone();
      r.toy(name, at, 0.42, (f) => {
        puff.v += 5 * f;
        hooks.knock("cloth", 0, 0.6 * f, at);
      }, () => (puff.v += 0.8));
    });

  // in the bowl on the table: a small sea, and somebody who looks at the big one
  r.give("goldfish", (o, rest) => {
    let hurry = 0;
    let a = 0;
    r.each((c) => {
      if (c.still && hurry < 0.01) return;
      hurry *= Math.exp(-c.dt * 0.8);
      a += c.dt * (0.55 + 0.5 * Math.max(0, drift(c.t * 0.5, 0.33)) + 5 * hurry);
      o.rotation.y = rest.r.y - a;
      o.position.y = rest.p.y + 0.012 * Math.sin(c.t * 0.7) - 0.004;
    });
    r.toy("goldfish", rest.p.clone(), 0.13, (f) => {
      hurry = f;
      hooks.knock("glass", 2, 0.35 * f, rest.p);
    }, () => (hurry = Math.max(hurry, 0.4)));
  });

  // under the wave, close to the glass: they live here now
  for (const [i, [name, faces, long]] of ([["fish_a", 90, 0.5], ["fish_b", -70, 0.36], ["fish_c", 80, 0.42], ["fish_d", 95, 0.42]] as const).entries())
    r.give(name, (o, rest) => {
      const wide = 0.13;
      const way = faces > 0 ? 1 : -1;
      let a = [0, -0.9, 2.6, 2.25][i];
      let fright = 0;
      const start = a;
      const from = faces * RAD;
      r.each((c) => {
        if (c.still && fright < 0.01) return;
        if (!c.still && c.pointer && fright < 0.3 && (c.here.surf ?? 0) > 0.6 && Math.hypot(c.pointer.x - o.position.x, c.pointer.y - o.position.y) < 0.24) fright = 1;
        fright *= Math.exp(-c.dt * 0.9);
        a += c.dt * ((i < 2 ? 0.34 : 0.3) * (1 + 0.4 * Math.sin(c.t * 0.8 + i)) + 2.2 * fright);
        // a long, flat oval, nose first
        const [x, z] = [long * (Math.sin(a) - Math.sin(start)), wide * (Math.cos(a) - Math.cos(start))];
        o.position.set(rest.p.x + way * x, rest.p.y + 0.035 * Math.sin(c.t * 0.6 + i * 2), rest.p.z + z - 0.08);
        const yaw = Math.atan2(way * long * Math.cos(a), -wide * Math.sin(a)) - from;
        o.quaternion.setFromAxisAngle(UP, yaw + 0.16 * Math.sin(c.t * (5 + 9 * fright) + i)).multiply(rest.q);
      });
      r.toy(name, o.position, 0.12, (f) => {
        fright = f * 1.4;
        hooks.knock("drip", 2, 0.5 * f, o.position);
      });
    });

  // somebody has found the sun
  r.give("moth", (o, rest) => {
    let a = 0;
    r.each((c) => {
      if (c.still) return;
      a += c.dt * (1.5 + 0.9 * drift(c.t * 0.9, 0.31));
      const k = 1 + 0.16 * Math.sin(c.t * 2.3) + 0.08 * Math.sin(c.t * 7.1);
      o.scale.set(k, 1, k);
      o.rotation.set(0.22 * Math.sin(c.t * 0.6), rest.r.y + a, 0.22 * Math.cos(c.t * 0.47));
      o.position.y = rest.p.y + 0.05 * Math.sin(c.t * 3.1) + 0.03 * Math.sin(c.t * 8.3);
    });
  });

  // gulls on a wire, over the crest: they turn with the wind the wave makes
  r.give("gulls", (o, rest) => {
    let a = 0;
    let v = 0;
    r.each((c) => {
      if (c.still && v < 0.001) return;
      const wind = c.still ? 0 : 0.12 + 0.16 * clamp(c.sea, 0, 1) + 0.1 * drift(c.t * 0.3, 0.9);
      v += (wind - v) * (1 - Math.exp(-c.dt * 0.5));
      a += v * c.dt;
      o.rotation.set(rest.r.x + 0.02 * Math.sin(c.t * 1.2), rest.r.y - a, rest.r.z + 0.02 * Math.cos(c.t * 0.9));
    });
    r.shows.push(
      r.toy("gulls", v1.copy(rest.p).add(v2.set(0, -0.5, 0)).clone(), 0.42, (f) => {
        v += 2.6 * f;
        hooks.knock("gull", 0, 0.6 * f, rest.p);
      }, () => (v += 0.35)),
    );
  });

  const globe = r.anchor("snowglobe")?.at;
  if (globe) {
    const at = new THREE.Vector3().fromArray(globe);
    r.toy("snowglobe", at, 0.1, (f) => {
      hooks.glint(v1.copy(at).add(v2.set(0, 0.02, 0.06)));
      hooks.knock("glass", 1, 0.5 * f, at);
    });
  }
}

/** Up and down again between two moments. */
const hump = (t: number, a: number, b: number): number => (t <= a || t >= b ? 0 : Math.sin(((t - a) / (b - a)) * Math.PI));

/**
 * The sign says no diving in the sitting room. The grandchild jumps off the
 * springboard into the back of the wave, floats on a rubber duck for a while,
 * and is thrown back up where he came from. `air` is where he is while he is
 * worth looking at.
 */
function diver(r: Room): { air: THREE.Vector3 | null } | null {
  const o = r.part("jumper");
  const board = r.part("springboard");
  if (!o || !board) return null;
  const { hooks } = r;
  const rest = restOf(o);
  const plank = restOf(board);
  const long = rest.p.x - plank.p.x;
  const out: { air: THREE.Vector3 | null } = { air: null };
  const flex = new Spring(0, 2.6, 0.1);
  const G = 6; // a toy falls a little slower, so that it can be seen
  const AFLOAT = 0.06; // how deep he sits in his duck
  const from = new THREE.Vector3();
  const to = new THREE.Vector3();
  const axis = new THREE.Vector3(0, 0, 1);
  let act: "stands" | "bends" | "falls" | "floats" | "returns" = "stands";
  let t = 0;
  let T = 1;
  let vy = 0;
  let dip = 0;
  /** As high as the ceiling lets him, and then as long as it takes. */
  const throwUp = () => {
    vy = Math.sqrt(2 * G * Math.max(0.05, rest.p.y + 0.2 - from.y));
    T = (vy + Math.sqrt(Math.max(0, vy * vy - 2 * G * (to.y - from.y)))) / G;
  };
  const fly = (spin: number) => {
    const k = clamp(t / T, 0, 1);
    o.position.set(mix(from.x, to.x, k), from.y + vy * t - (G / 2) * t * t, mix(from.z, to.z, k));
    // he tucks, turns, and opens again
    const turn = spin * 2 * Math.PI * smooth(0.06, 0.94, k);
    o.quaternion.setFromAxisAngle(axis, turn).multiply(rest.q);
    // it turns about his middle, not about his feet
    v1.set(0, 0.17, 0).applyQuaternion(q1.setFromAxisAngle(axis, turn)).sub(v2.set(0, 0.17, 0));
    o.position.sub(v1);
    const tuck = 1 - 0.16 * hump(k, 0.12, 0.88);
    o.scale.set(1 / Math.sqrt(tuck), tuck, 1 / Math.sqrt(tuck));
  };
  r.each((c) => {
    const f = flex.step(c.dt);
    board.rotation.z = plank.r.z + f * 0.06;
    const top = v2.set(rest.p.x, rest.p.y + Math.sin(f * 0.06) * long, rest.p.z).clone();
    t += c.dt;
    out.air = act === "stands" || act === "bends" ? null : o.position;
    if (act === "stands") {
      // he looks down, bounces a little, and thinks it over
      const nerves = c.still ? 0 : smooth(0.3, 0.7, drift(c.t * 0.5, 0.52));
      if (!c.still) flex.v += 20 * nerves * Math.sin(c.t * 2.6 * 2 * Math.PI) * c.dt;
      o.position.copy(top);
      o.scale.setScalar(1);
      o.quaternion.setFromAxisAngle(axis, -0.05 * nerves + f * 0.06).multiply(rest.q);
    } else if (act === "bends") {
      flex.target = -2.4 * hump(t, 0, 0.62);
      o.position.copy(top);
      o.scale.set(1.05, 1 - 0.14 * hump(t, 0, 0.5), 1.05);
      if (t > 0.5) {
        flex.target = 0;
        flex.v += 34;
        from.copy(top);
        const x = rest.p.x + 0.52;
        to.set(x, level(x, rest.p.z + 0.1, c.t + 1.2, c.sea, false).y - AFLOAT, rest.p.z + 0.1);
        throwUp();
        act = "falls";
        t = 0;
        hooks.knock("wood", 2, 0.7, from);
      }
    } else if (act === "falls") {
      fly(-1);
      if (t >= T) {
        act = "floats";
        t = 0;
        dip = -0.02;
        vy = -2.1;
        hooks.puff(v1.copy(to).setY(to.y + 0.14), 0.2);
        hooks.knock("splash", 0, 0.9, to);
      }
    } else if (act === "floats") {
      // under he goes; the duck will not have it
      vy += (-(dip * 34) - vy * 2.6) * c.dt;
      dip += vy * c.dt;
      const w = level(to.x, to.z, c.t, c.sea, false);
      o.position.set(to.x + 0.03 * Math.sin(c.t * 0.9), w.y - AFLOAT + dip, to.z);
      o.scale.setScalar(1);
      o.quaternion.setFromAxisAngle(axis, w.slope * 0.35 + 0.08 * Math.sin(c.t * 2.1)).multiply(rest.q);
      if (t > 5) {
        from.copy(o.position);
        to.copy(rest.p);
        throwUp();
        act = "returns";
        t = 0;
        hooks.puff(v1.copy(from).setY(from.y + 0.16), 0.14);
        hooks.knock("splash", 1, 0.6, from);
      }
    } else {
      fly(1);
      if (t >= T) {
        act = "stands";
        flex.v -= 26;
        hooks.knock("wood", 1, 0.6, rest.p);
      }
    }
  });
  const at = new THREE.Vector3().fromArray(r.anchor("jumper")?.at ?? rest.p.toArray());
  r.shows.unshift(
    r.toy("jumper", at, 0.24, () => {
      if (act !== "stands") return;
      act = "bends";
      t = 0;
      hooks.knock("creak", 0, 0.35, rest.p);
    }, () => (flex.v -= 5)),
  );
  return out;
}

export type Life = {
  mood: Mood;
  toys: Toy[];
  /** By room: what it shows when nobody touches anything. */
  shows: Record<string, Toy[]>;
  step(c: LifeContext): void;
};

/**
 * `hung` finds something that swings (toys.ts). This is called again when more
 * rooms have arrived: a room that was here already goes on with its life, so
 * it is kept with its model. Nobody lands, and no lamp comes on, because the
 * neighbours moved in.
 */
export function createLife(models: Map<string, LoadedModel>, hooks: Hooks, hung: (model: string, part: string) => { ax: number; push(x: number, z: number): void } | null): Life {
  const down = models.get("cellar")?.root.userData;
  const mood: Mood = down?.mood ?? { cellarLamp: 1, cellarAux: 1 };
  if (down) down.mood = mood;
  const rooms: Room[] = [];
  const make = (model: string, name: string, fn: (r: Room) => void) => {
    const m = models.get(model);
    if (!m) return;
    let r = m.root.userData.life as Room | undefined;
    if (!r) {
      r = m.root.userData.life = new Room(name, m, hooks);
      fn(r);
    }
    rooms.push(r);
  };
  make("workshop", "workshop", workshop);
  make("attic", "attic", (r) => attic(r, (p) => hung("attic", p)));
  make("cellar", "cellar", (r) => cellar(r, mood, () => hung("cellar", "sign")?.push(1.6, 0.9)));
  make("surf", "surf", surf);
  make("land", "out", land);
  make("shell", "out", shell);
  const shows: Record<string, Toy[]> = {};
  for (const r of rooms) (shows[r.name] ??= []).push(...r.shows);
  return {
    mood,
    toys: rooms.flatMap((r) => r.toys),
    shows,
    step(c) {
      for (const r of rooms) for (const s of r.steps) s(c);
    },
  };
}
