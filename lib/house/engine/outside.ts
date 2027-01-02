/**
 * The small things in the garden, each with its own way of being alive, and
 * what each one does when somebody touches it. Who flies and crawls there is in
 * critters.ts, and the things in the rooms are in life.ts.
 */

import * as THREE from "three";
import type { Anchor } from "./assets";
import { clamp, drift, gust, mix, smooth, Spring, type Pendulum } from "./motion";
import { RAD, restOf, ride, UP, type LifeContext, type Mood, type Rest, type Room } from "./room";
import type { Knock } from "./touches";

const q1 = new THREE.Quaternion();
const v1 = new THREE.Vector3();
const v2 = new THREE.Vector3();

const vec = (a: unknown, or: readonly number[]): THREE.Vector3 => new THREE.Vector3().fromArray((a as number[] | undefined) ?? (or as number[]));
/** The line a part turns about, and how far. */
const hinge = (a: Anchor | undefined, degrees: number): [THREE.Vector3, number] => [vec(a?.axis, [0, 0, 1]).normalize(), Number(a?.degrees ?? degrees) * RAD];
/** Is the visitor in the garden, where it can be heard what goes on by itself? */
const outdoors = (c: LifeContext): boolean => (c.here.surf ?? 0) + (c.here.workshop ?? 0) + (c.here.attic ?? 0) + (c.here.cellar ?? 0) < 0.5;
/** The middle of a part, or its pivot where there is nothing to see. */
function middle(o: THREE.Object3D): THREE.Vector3 {
  const box = new THREE.Box3().setFromObject(o);
  return box.isEmpty() ? o.getWorldPosition(new THREE.Vector3()) : box.getCenter(new THREE.Vector3());
}

// -------------------------------------------------------------------- the land

/** What a find sounds like when it is tapped. */
const RINGS: Record<string, [Knock, number]> = {
  sandal: ["soft", 0],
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

export function land(r: Room): void {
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
      if (c.still && keen <= 0) {
        o.rotation.copy(rest.r);
        return;
      }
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
  // (what grows in front of it hides the gate from everywhere: there is nothing to press)
  r.give("gate", (o, rest) => r.each((c) => (o.rotation.y = rest.r.y + (c.still ? 0 : 0.035 * gust(c.t + 2)))));

  // the water from the sitting room has a job to do before it may go
  r.give("wheel", (o, rest, a) => {
    const [axis] = hinge(a, 0);
    const size = Number(a?.r ?? 0.4);
    const falls = r.anchor("splash")?.at[0] ?? rest.p.x + 1;
    const way = falls >= rest.p.x ? -1 : 1; // it is pushed down on the side where the water lands
    let angle = 0;
    let v = 0;
    let held = 0;
    r.each((c) => {
      held = Math.max(0, held - c.dt);
      const want = c.still || held > 0 ? 0 : 0.5 + 1.5 * clamp(c.sea, 0, 1);
      v += (want - v) * (1 - Math.exp(-c.dt * (held > 0 ? 9 : 1.4)));
      angle = (angle + v * c.dt) % (2 * Math.PI);
      o.quaternion.setFromAxisAngle(axis, way * angle).multiply(rest.q);
    });
    r.toy("wheel", rest.p.clone(), size, (f) => {
      // a finger stops it, or sets it going if it stood
      if (v > 0.2) held = 1.2;
      else v = 2.6 * f;
      hooks.knock("drip", 1, 0.7 * f, rest.p);
    });
  });
  r.give("duck", (o, rest, a) => {
    const bob = new Spring(0, 1.3, 0.15);
    const room = Number(a?.r ?? 0.12);
    r.each((c) => {
      const t = c.still ? 0 : c.t;
      const b = bob.step(c.dt);
      o.position.set(rest.p.x + room * 0.8 * drift(t * 0.24, 0.3), rest.p.y + 0.007 * Math.sin(t * 2.1) + 0.05 * b, rest.p.z + room * 0.6 * drift(t * 0.19, 0.8));
      o.rotation.set(rest.r.x + 0.05 * Math.sin(t * 1.7) + 0.3 * b, rest.r.y + 0.9 * drift(t * 0.17, 0.55), rest.r.z + 0.05 * Math.sin(t * 1.3 + 1) - 0.24 * b);
    });
    r.shows.push(
      r.toy("duck", o.position, 0.2, (f) => {
        bob.v -= 9 * f;
        hooks.knock("quack", 0, 0.7 * f, rest.p);
      }, () => (bob.v -= 2)),
    );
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

// -------------------------------------------------------------------- the yard

export function yard(r: Room, mood: Mood): void {
  scarecrow(r);
  harvest(r);
  cattle(r);
  tent(r, mood);
  soapbox(r);
  const { hooks } = r;

  // a dress, two trousers, a shirt and two socks: all the wind they need
  r.give("washing", (o, rest, a) => {
    const [axis, most] = hinge(a, 9);
    const flap = new Spring(0, 0.75, 0.16);
    r.each((c) => {
      const wind = c.still ? 0 : 0.7 * gust(c.t + 0.6) + 0.16 * Math.sin(c.t * 2.3);
      o.quaternion.setFromAxisAngle(axis, -most * clamp(wind + flap.step(c.dt), -1.6, 1.6)).multiply(rest.q);
    });
    r.toy("washing", middle(o), 0.55, (f) => {
      flap.v += 7 * f;
      hooks.knock("cloth", 0, 0.5 * f, rest.p);
    }, () => (flap.v += 1.6));
  });

  // a pod is as good a boat as any
  r.give("pea_child", (o, rest, a) => {
    const hide = new Spring(0, 1.8, 0.6);
    const deep = Number(a?.rise ?? -0.15);
    let shy = 0;
    r.each((c) => {
      shy = Math.max(0, shy - c.dt);
      hide.target = shy > 0 ? 1 : 0;
      const k = clamp(hide.step(c.dt), -0.15, 1.1);
      o.position.y = rest.p.y + deep * k;
      o.rotation.set(rest.r.x, rest.r.y + (c.still ? 0 : 0.35 * drift(c.t * 0.5, 0.66) * (1 - k)), rest.r.z + (c.still ? 0 : 0.03 * Math.sin(c.t * 1.3)));
    });
    r.toy("pea_child", middle(o), 0.2, (f) => {
      shy = 1.5;
      hooks.knock("squeak", 1, 0.45 * f, rest.p);
    });
  });

  // whoever moved into the apple, and looks out to see who else is coming
  r.give("worm", (o, rest, a) => {
    const out = vec(a?.toward, [0, 0, 1]).normalize();
    const long = Number(a?.rise ?? 0.15);
    const side = new THREE.Vector3().crossVectors(UP, out).normalize();
    const peek = new Spring(1, 0.6, 0.6);
    const bow = new Spring(0, 1.1, 0.5);
    let shy = 0;
    r.each((c) => {
      shy = Math.max(0, shy - c.dt);
      peek.target = shy > 0 ? 0 : 1;
      peek.speed = shy > 0 ? 2.6 : 0.6;
      const k = clamp(peek.step(c.dt), 0, 1.12);
      o.position.copy(rest.p).addScaledVector(out, long * (k - 1));
      // it looks about, and it bows
      o.quaternion.setFromAxisAngle(UP, c.still ? 0 : 0.16 * drift(c.t * 0.5, 0.18) * k);
      o.quaternion.premultiply(q1.setFromAxisAngle(side, 0.22 * bow.step(c.dt) + (c.still ? 0 : 0.05 * Math.sin(c.t * 0.9)) * k)).multiply(rest.q);
    });
    r.shows.push(
      r.toy("worm", middle(o), 0.24, (f) => {
        shy = 1.7;
        hooks.knock("squeak", 2, 0.5 * f, rest.p);
      }, () => (bow.v += 5)),
    );
  });

  // the swing hangs in toys.ts. Here is who keeps it going
  r.give("swing", (o, rest, a) => {
    const way = vec(a?.toward, [-0.77, 0, 0.64]).setY(0).normalize();
    const reach = Number(a?.reach ?? 0.05);
    let was = 0;
    r.each((c) => {
      const p = o.userData.pendulum as Pendulum | undefined;
      if (!p || c.still) return;
      const v = p.vx * way.x + p.vz * way.z;
      const at = p.ax * way.x + p.az * way.z;
      const high = Math.hypot(at, v / Math.sqrt(p.pull / p.length));
      if (high < reach) p.push(way.x * 0.5 * Math.sign(v || 1) * c.dt, way.z * 0.5 * Math.sign(v || 1) * c.dt);
      // the rope complains when it is worked harder than usual
      if (was > 0 !== v > 0 && high > reach * 1.3 && outdoors(c)) hooks.knock("squeal", 0, clamp(high * 2, 0.1, 0.4), rest.p);
      was = v;
    });
  });
}

/** Somebody lives under the hat. */
function scarecrow(r: Room): void {
  const { hooks } = r;
  r.give("hat", (o, rest) => {
    const mouse = r.part("hat_mouse");
    const home = mouse && restOf(mouse);
    const rise = Number(r.anchor("hat_mouse")?.rise ?? 0.13);
    const lift = new Spring(0, 1.2, 0.5);
    const up = new Spring(0, 1.5, 0.6);
    const look = new Spring(0, 1.5, 0.8);
    let held = 0;
    let high = 1;
    let next = 8;
    r.each((c) => {
      held = Math.max(0, held - c.dt);
      if (!c.still && held === 0 && (next -= c.dt) < 0) {
        // nobody looks? Then it is safe to have a look
        next = 15 + 5 * drift(c.t, 0.4);
        held = 1.9;
        high = 0.5;
      }
      lift.target = held > 0.2 ? high : 0;
      const l = Math.max(0, lift.step(c.dt));
      o.position.set(rest.p.x - 0.09 * l, rest.p.y + 0.3 * l, rest.p.z + 0.02 * l);
      o.rotation.set(rest.r.x - 0.1 * l, rest.r.y, rest.r.z + 0.42 * l);
      if (!mouse || !home) return;
      up.target = held > 0.45 ? Math.min(1, high * 1.25) : 0;
      look.target = held > 0.45 ? 0.75 * Math.sin(held * 3.1) : 0;
      mouse.position.y = home.p.y + rise * clamp(up.step(c.dt), 0, 1.1);
      mouse.rotation.y = home.r.y + look.step(c.dt);
    });
    r.shows.push(
      r.toy("scarecrow", v1.copy(rest.p).add(v2.set(0, 0.06, 0)).clone(), 0.42, (f) => {
        held = 2.6;
        high = 1;
        next = 14;
        hooks.knock("squeak", 1, 0.5 * f, rest.p);
      }, () => {
        held = Math.max(held, 0.5);
        high = Math.max(0.25, lift.x);
      }),
    );
  });
}

/** Three of them, one rope, and a carrot. It has not moved since this morning. */
function harvest(r: Room): void {
  const { hooks } = r;
  r.give("carrot", (o, rest, a) => {
    const rise = Number(a?.rise ?? 0.1);
    const crew = [0, 1, 2].flatMap((i) => {
      const p = r.part(`puller_${i}`);
      if (!p) return [];
      const [axis, most] = hinge(r.anchor(`puller_${i}`), 9);
      return [{ o: p, rest: restOf(p), axis, most, s: new Spring(0, 1.7 - 0.2 * i, 0.5) }];
    });
    const rope = r.part("rope");
    const knot = rope && restOf(rope);
    const end = vec(r.anchor("rope")?.to, [0, 0, 0]);
    const along = knot ? end.clone().sub(knot.p).normalize() : UP;
    const strain = new Spring(0.15, 0.95, 0.4);
    let pulls = 0; // how many are left of this heave
    let beat = 0;
    let hope = 0; // after a few tries in a row they begin to believe in it
    let pause = 4;
    let loud = 0;
    const heave = (n: number, force: number) => {
      if (pulls === 0) beat = 0;
      pulls = Math.max(pulls, n);
      loud = force;
    };
    r.each((c) => {
      hope = Math.max(0, hope - c.dt * 0.09);
      if (pulls === 0) {
        strain.target = 0.15;
        if (!c.still && (pause -= c.dt) < 0) heave(3, 0);
      } else {
        // hup, and hold, and hup
        beat += c.dt;
        if (beat - c.dt <= 0.12 && beat > 0.12 && (loud > 0 || outdoors(c))) hooks.knock("hup", pulls % 3, loud > 0 ? 0.6 * loud : 0.16, rest.p);
        strain.target = beat < 0.12 ? 0.05 : beat < 0.75 ? 0.62 + 0.55 * hope : 0.34 + 0.4 * hope;
        if (beat > 1.15) {
          beat = 0;
          if (--pulls === 0) {
            // and back it goes
            pause = 7 + 3 * drift(c.t, 0.77);
            strain.v -= 5;
            loud = 0;
          }
        }
      }
      const k = clamp(strain.step(c.dt), -0.25, 1.3);
      o.position.y = rest.p.y + rise * Math.max(0, k);
      // it turns a little when it gives
      o.rotation.y = rest.r.y + (c.still ? 0 : 0.05 * k * Math.sin(c.t * 1.1));
      for (const p of crew) {
        p.s.target = k;
        p.o.quaternion.setFromAxisAngle(p.axis, p.most * clamp(p.s.step(c.dt), -0.35, 1.3)).multiply(p.rest.q);
      }
      const last = crew[crew.length - 1];
      if (!rope || !knot || !last) return;
      // from the carrot, wherever it is, to the last pair of hands
      rope.position.copy(knot.p).y += rise * Math.max(0, k);
      v1.copy(end).sub(last.rest.p).applyQuaternion(q1.copy(last.o.quaternion).multiply(last.rest.q)).add(last.rest.p).sub(rope.position).normalize();
      rope.quaternion.setFromUnitVectors(along, v1).multiply(knot.q);
    });
    r.shows.unshift(
      r.toy("carrot", v1.copy(rest.p).add(v2.set(0, 0.15, 0)).clone(), 0.5, (f) => {
        hope = Math.min(1, hope + 0.34);
        heave(2, f);
      }, () => heave(1, 0.3)),
    );
    for (const [i, p] of crew.entries())
      r.toy(`puller_${i}`, middle(p.o), 0.3, (f) => {
        hope = Math.min(1, hope + 0.34);
        heave(1, f);
      });
  });
}

/** Cones with four legs each. They take their time. */
function cattle(r: Room): void {
  const { hooks } = r;
  for (const [i, name] of ["cow_a_head", "cow_b_head"].entries())
    r.give(name, (o, rest, a) => {
      const [axis, most] = hinge(a, 50);
      const nod = new Spring(i, 0.42, 0.8);
      let up = 0;
      let was = i;
      r.each((c) => {
        up = Math.max(0, up - c.dt);
        const hungry = c.still ? i === 1 : drift(c.t * 0.19, 0.3 + i * 0.37) > -0.2;
        nod.target = up > 0 ? -0.1 : hungry ? 1 : 0;
        const n = nod.step(c.dt);
        // the bell says when a head comes up
        if (was > 0.5 && n <= 0.5 && outdoors(c)) hooks.knock("clonk", i, up > 0 ? 0.4 : 0.14, rest.p);
        was = n;
        const low = smooth(0.7, 1, n);
        const tug = c.still ? 0 : 0.045 * low * Math.max(0, Math.sin(c.t * 2.4 + i * 2)) ** 3;
        const chew = c.still ? 0 : 0.05 * (1 - low) * Math.sin(c.t * 5.2 + i) * smooth(-0.3, 0.3, Math.sin(c.t * 0.6 + i));
        o.quaternion.setFromAxisAngle(axis, most * (n - tug));
        o.quaternion.premultiply(q1.setFromAxisAngle(UP, chew)).multiply(rest.q);
      });
      r.shows.push(
        r.toy(name.slice(0, 5), middle(o), 0.34, (f) => {
          up = 2.8;
          hooks.knock("moo", i, 0.7 * f, rest.p);
        }, () => (up = Math.max(up, 1))),
      );
    });
  r.give("calf", (o, rest) => {
    const turn = new Spring(0, 1.1, 0.7);
    const squash = new Spring(0, 3, 0.35);
    let hops = 0;
    let air = 0;
    let next = 6;
    r.each((c) => {
      if (hops === 0 && !c.still && (next -= c.dt) < 0) {
        // the grass is green and the fence is far away
        next = 11 + 4 * drift(c.t, 0.9);
        hops = 3;
      }
      let y = 0;
      if (hops > 0) {
        air += c.dt;
        y = Math.max(0, 1.5 * air - 4.905 * air * air);
        if (air > 0.05 && y <= 0) {
          air = 0;
          squash.v += 4;
          turn.target = --hops === 0 ? 0 : turn.target > 0 ? -0.45 : 0.45;
        }
      }
      const s = squash.step(c.dt);
      o.position.y = rest.p.y + y;
      o.scale.set(1 + 0.06 * s, 1 - 0.12 * s, 1 + 0.06 * s);
      o.rotation.set(rest.r.x, rest.r.y + turn.step(c.dt), rest.r.z + 0.25 * (air > 0 ? 0.3 - air : 0));
    });
    r.toy("calf", middle(o), 0.28, (f) => {
      if (hops === 0) air = 0;
      hops = 2;
      hooks.knock("moo", 2, 0.5 * f, rest.p);
    }, () => (squash.v += 1.6));
  });
}

/** One more chapter. */
function tent(r: Room, mood: Mood): void {
  const { hooks } = r;
  const light = new Spring(1, 1.5, 0.9);
  let since = 99; // seconds since somebody was caught reading
  let tickled = 0;
  const lamp = r.anchor("tent");
  const at = vec(lamp?.at, [0, 0, 0]);
  if (lamp) {
    r.each((c) => {
      const was = since;
      since += c.dt;
      // the light goes out, somebody breathes very evenly, and it comes on again
      light.speed = since < 1.6 ? 2.4 : 1;
      light.target = since < 1.6 ? 0.05 : 1;
      mood.tent = clamp(light.step(c.dt), 0, 1.1);
      if (was < 1.9 && since >= 1.9) hooks.knock("page", 0, 0.45, at);
    });
    r.shows.push(
      r.toy("tent", at, Number(lamp.r ?? 0.5), (f) => {
        since = 0;
        hooks.knock("click", 0, 0.5 * f, at);
      }),
    );
  }
  r.give("tent_feet", (o, rest, a) => {
    const [axis, most] = hinge(a, 12);
    const draw = new Spring(0, 1.6, 0.7);
    r.each((c) => {
      tickled = Math.max(0, tickled - c.dt);
      draw.target = since < 1.8 ? 1 : 0;
      const d = clamp(draw.step(c.dt), 0, 1);
      // in time with something only the reader hears
      const beat = c.still ? 0 : 0.35 * Math.sin(c.t * 1.1) + 0.6 * smooth(0.1, 0.5, drift(c.t * 0.5, 0.35)) * Math.sin(c.t * 6.3);
      o.quaternion.setFromAxisAngle(axis, most * (beat * (1 - d) + tickled * Math.sin(tickled * 24))).multiply(rest.q);
    });
    r.toy("tent_feet", middle(o), 0.2, (f) => {
      tickled = 1.1;
      hooks.knock("squeak", 0, 0.5 * f, rest.p);
    }, () => (tickled = Math.max(tickled, 0.35)));
  });
  r.give("tent_flap", (o, rest, a) => {
    const [axis, most] = hinge(a, 14);
    const puff = new Spring(0, 0.8, 0.25);
    r.each((c) => {
      const wind = c.still ? 0 : 0.5 * gust(c.t + 1) + 0.12 * Math.sin(c.t * 1.9);
      o.quaternion.setFromAxisAngle(axis, most * clamp(wind + puff.step(c.dt), -1, 1)).multiply(rest.q);
    });
    r.toy("tent_flap", middle(o), 0.3, (f) => {
      puff.v += 5 * f;
      hooks.knock("cloth", 0, 0.5 * f, rest.p);
    }, () => (puff.v += 1));
  });
}

/** Down the ruler, and stop at the handkerchief. Then back, and once more. */
function soapbox(r: Room): void {
  const { hooks } = r;
  r.give("car", (o, rest, a) => {
    const path = a?.path as number[][] | undefined;
    if (!path || path.length < 2) return;
    const [back, front] = [vec(path[0], [0, 0, 0]), vec(path[path.length - 1], [0, 0, 0])];
    const way = front.clone().sub(back);
    const long = way.length();
    way.normalize();
    const home = clamp(v1.copy(rest.p).sub(back).dot(way), 0, long);
    const wheels = ["car_wheel_a", "car_wheel_b"].flatMap((n) => {
      const w = r.part(n);
      if (!w) return [];
      const [axis] = hinge(r.anchor(n), 0);
      ride(o, w);
      return [{ o: w, rest: restOf(w) as Rest, axis, r: Number(r.anchor(n)?.r ?? 0.25) }];
    });
    const side = new THREE.Vector3().crossVectors(UP, way).normalize();
    const nose = new Spring(0, 2.2, 0.25); // it dips when he brakes
    const at = v1.copy(rest.p).add(v2.set(0, 0.35, 0)).clone();
    let act: "waits" | "rolls" | "stands" | "backs" | "comes" = "waits";
    let s = home;
    let v = 0;
    let t = 0;
    let keen = 0;
    r.each((c) => {
      t += c.dt;
      keen = Math.max(0, keen - c.dt);
      if (act === "rolls") {
        v += 1.5 * c.dt;
        s += v * c.dt;
        if (s >= long) {
          s = long;
          nose.v += 9 * Math.min(1, v);
          v = 0;
          act = "stands";
          t = 0;
          hooks.knock("squeal", 1, 0.5, at);
        }
      } else if (act === "stands" && t > 1.3) act = "backs";
      else if (act === "backs" || act === "comes") {
        // backwards with the heels, a bit at a time
        const to = act === "backs" ? 0 : home;
        const step = Math.max(0, Math.sin(t * 5)) * 0.3 * c.dt;
        s = act === "backs" ? Math.max(to, s - step) : Math.min(to, s + step);
        if (s === to) act = act === "backs" ? "comes" : "waits";
      }
      const rev = act !== "waits" ? 0 : (c.still ? 0 : smooth(0.35, 0.6, drift(c.t * 0.4, 0.61))) + (keen > 0 ? 1 : 0);
      const shake = rev * 0.012 * Math.sin(c.t * 23);
      o.position.lerpVectors(back, front, (s + shake) / long);
      o.quaternion.setFromAxisAngle(side, 0.035 * nose.step(c.dt) + shake * 0.5).multiply(rest.q);
      for (const w of wheels) w.o.quaternion.setFromAxisAngle(w.axis, (s + shake - home) / w.r).multiply(w.rest.q);
    });
    r.shows.push(
      r.toy("car", at, 0.5, (f) => {
        if (act !== "waits") return;
        act = "rolls";
        v = 0.25;
        t = 0;
        hooks.knock("wood", 2, 0.5 * f, at);
      }, () => (keen = 0.5)),
    );
  });
}

// ------------------------------------------------------------------- the shell

export function shell(r: Room): void {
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

  // the roof is the best place for it: one breath, and they sail off over the garden
  r.give("blower", (o, rest, a) => {
    const ring = r.anchor("wand")?.at;
    const [axis, most] = hinge(a, 5);
    const lean = new Spring(0, 1, 0.7);
    const wand = new THREE.Vector3();
    let breath = -1; // seconds into it
    let many = 0;
    let sent = 0;
    let long = 1;
    let next = 2.5;
    const blow = (n: number, seconds: number) => {
      breath = 0;
      many = n;
      sent = 0;
      long = seconds;
    };
    r.each((c) => {
      if (breath < 0) {
        lean.target = 0;
        if (!c.still && (next -= c.dt) < 0) blow(5, 1.1);
      } else {
        breath += c.dt;
        const out = (breath - 0.7) / long;
        lean.target = out < 0 ? -0.8 : out < 1 ? 1 : 0;
        const due = Math.round(many * clamp(out, 0, 1));
        if (due > sent && ring) {
          wand.fromArray(ring).sub(rest.p).applyAxisAngle(axis, most * lean.x).add(rest.p);
          hooks.bubbles(wand, due - sent);
          sent = due;
        }
        if (out > 1.25) {
          breath = -1;
          next = 5 + 2.5 * drift(c.t, 0.22);
        }
      }
      o.quaternion.setFromAxisAngle(axis, most * clamp(lean.step(c.dt), -1.2, 1.3)).multiply(rest.q);
    });
    r.shows.push(
      r.toy("blower", middle(o), 0.5, (f) => {
        blow(20, 2.2);
        hooks.knock("whoosh", 1, 0.45 * f, rest.p);
      }),
    );
  });

  // little flags from one end of something to the other. They are never quite still
  r.give("bunting", (o, rest, a) => {
    const along = vec(a?.to, [rest.p.x + 1, rest.p.y, rest.p.z]).sub(rest.p);
    const at = v1.copy(rest.p).addScaledVector(along, 0.5).add(v2.set(0, -0.15, 0)).clone();
    along.normalize();
    const flap = new Spring(0, 1.1, 0.1);
    r.each((c) => {
      const wind = c.still ? 0 : 0.32 * gust(c.t + 0.4) + 0.05 * Math.sin(c.t * 2.3) + 0.03 * Math.sin(c.t * 5.1);
      o.quaternion.setFromAxisAngle(along, clamp(wind + 0.4 * flap.step(c.dt), -1, 1)).multiply(rest.q);
    });
    r.toy("bunting", at, 0.5, (f) => {
      flap.v += 7 * f;
      hooks.knock("cloth", 0, 0.5 * f, at);
    }, () => (flap.v += 1.4));
  });
}

// ------------------------------------------------------------------ the meadow

/** The dandelion clocks: a press blows at one, and so does a hand that goes by fast. */
export function meadow(r: Room): void {
  const { hooks } = r;
  const clocks = r.anchors("clock:").map(([n, a]) => ({ n: Number(n), at: new THREE.Vector3().fromArray(a.at), r: Number(a.r ?? 0.4) }));
  const puff = (k: (typeof clocks)[number], f: number) => {
    if (hooks.blow(k.n)) hooks.knock("whoosh", 0, 0.55 * f, k.at);
  };
  for (const k of clocks) r.toy(`clock:${k.n}`, k.at, k.r, (f) => puff(k, f));
  const was = new THREE.Ray();
  let seen = false;
  r.each((c) => {
    if (c.still || !c.ray) {
      seen = false;
      return;
    }
    if (seen)
      for (const k of clocks) {
        // where the hand was and where it is, as far out as the clock stands
        const a = (k.at.z - was.origin.z) / was.direction.z;
        const b = (k.at.z - c.ray.origin.z) / c.ray.direction.z;
        v1.copy(was.direction).multiplyScalar(a).add(was.origin);
        v2.copy(c.ray.direction).multiplyScalar(b).add(c.ray.origin);
        const [dx, dy] = [v2.x - v1.x, v2.y - v1.y];
        const long = Math.hypot(dx, dy);
        if (long / Math.max(c.dt, 1 / 240) < 7) continue;
        const u = clamp(((k.at.x - v1.x) * dx + (k.at.y - v1.y) * dy) / (long * long), 0, 1);
        if (Math.hypot(k.at.x - v1.x - dx * u, k.at.y - v1.y - dy * u) < k.r * 0.8) puff(k, 0.7);
      }
    was.copy(c.ray);
    seen = true;
  });
}

