/**
 * Where the picture is taken from.
 *
 * On a wave the camera is a second surfer: it has a place on the same
 * moving water, a few metres down the line behind the board and at about
 * its height on the face, and it stands so and so far out from that water.
 * Eased in those terms it can follow into a barrel and out again without
 * once being told where the roof is. In the air, and going under, it
 * follows through the world instead; what is eased then is how far it is
 * from the rider, so speed never leaves it behind.
 */
import type { Sea } from "../sea/sea";
import { smooth01 } from "../sea/sea";
import type { Rider } from "../sim/rider";
import { groundAt, makeGround, norm, sheetsAt, type Ground, type Sheet } from "../sim/surface";
import type { V3 } from "../types";

export type Rig = {
  readonly pos: V3;
  readonly forward: V3;
  readonly up: V3;
  /** Upright, degrees: what three wants. */
  fov: number;
  /** 0 above the water, 1 below it. */
  under: number;
  /** Where the water under the camera rests: the sea is meshed round it. */
  readonly eye: [number, number];
  update(o: { rider: Rider; p: V3; sea: Sea; time: number; dt: number; aspect: number; calm: boolean; rumble: number }): void;
  /** The rider has been carried somewhere: no glide, start afresh. */
  cut(): void;
  /** Come down to him from high up, over so many seconds. */
  arrive(seconds: number): void;
};

const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));
const mix = (a: number, b: number, k: number): number => a + (b - a) * k;

/** A number that is sent somewhere and gets there without a start or a stop one could feel: `k` per second. Exact for any step. */
class Glide {
  v = 0;
  constructor(public x: number) {}
  to(goal: number, k: number, dt: number): void {
    const e = Math.exp(-k * dt);
    const d = this.x - goal;
    const c = this.v + k * d;
    this.x = goal + (d + c * dt) * e;
    this.v = (this.v - c * k * dt) * e;
  }
  /** There at once, and still. */
  set(x: number): void {
    this.x = x;
    this.v = 0;
  }
}

/** A wide picture lies down, a phone stands up: keep enough of the wave in both. */
export function fovFor(base: number, aspect: number): number {
  const lean = aspect < 1.45 ? (1.45 / Math.max(0.3, aspect)) ** 0.5 : 1;
  return (Math.atan(Math.tan((base * Math.PI) / 360) * lean) * 360) / Math.PI;
}

/** What the first look goes to: the mountain over the town, x and z in m. */
const ISLAND = [-90, -330] as const;

export function createRig(): Rig {
  const pos: V3 = [0, 3, 8];
  const forward: V3 = [0, 0, -1];
  const up: V3 = [0, 1, 0];
  const eye: [number, number] = [0, 0];
  /** From him to the camera, and the way it looks: both have weight. */
  const off = [new Glide(0), new Glide(3), new Glide(8)];
  const aim = [new Glide(0), new Glide(0), new Glide(-1)];
  const g: Ground = makeGround();
  const sheets: Sheet[] = [];
  const want: V3 = [0, 0, 0];
  const look: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, -1];
  // Which way "ahead" is, over the resting sea.
  let hx = 0;
  let hz = -1;
  /** The side of the wave the ride goes to: eased, so a cutback does not turn the picture round. */
  let line = 0;
  let face = 0;
  let cover = 0;
  let sigma = 1;
  const back = new Glide(7);
  const out = new Glide(2.5);
  /** The way the water faces: under him, under the camera, and where it looks. All of them jump, at his landings and at the wave's own small facets. */
  const nor: V3 = [0, 1, 0];
  const norAt: V3 = [0, 1, 0];
  const norTo: V3 = [0, 1, 0];
  /** How high on the wave the place lies that is looked at. */
  let ahead = 1;
  let hold = 14;
  /** How far it has gone over to following him through the air, and down under: 0..1, by the clock. */
  let flown = 0;
  let sunk = 0;
  /** His rise and fall through the air, m/s, eased: it stops dead when he lands. */
  let drop = 0;
  let roll = 0;
  let base = 60;
  let fresh = true;
  let arriving = 0;
  let arrived = 0;
  let beat = 0;

  /** Slide (a, b) over the wave until it is as high on it as asked, and take so much of that way as `k` says. */
  const at: [number, number] = [0, 0];
  function onWave(sea: Sea, a: number, b: number, t: number, sig: number, k: number): void {
    at[0] = a;
    at[1] = b;
    if (k <= 0) return;
    for (let i = 0; i < 8; i++) {
      const w = sea.state(at[0], at[1], t, g.w);
      const d = Math.max(-4, Math.min(4, (sig - w.sigma) * w.W));
      at[0] += w.nx * d;
      at[1] += w.nz * d;
      if (Math.abs(d) < 0.01) break;
    }
    at[0] = mix(a, at[0], k);
    at[1] = mix(b, at[1], k);
  }

  const rig: Rig = {
    pos,
    forward,
    up,
    fov: 60,
    under: 0,
    eye,
    cut() {
      fresh = true;
      // Wherever he is now, the flight that was on its way was to somewhere else.
      arriving = 0;
    },
    arrive(seconds) {
      fresh = true;
      arriving = seconds;
      arrived = 0;
    },
    update({ rider: r, p, sea, time: t, dt, aspect, calm, rumble }) {
      const snap = fresh;
      if (snap) dt = 10;
      const w = sea.state(r.a, r.b, t, g.w);
      const ex = -w.nz;
      const ez = w.nx;
      const H = w.H;
      const K = w.K;
      const sigR = w.sigma;
      const riding = r.mode === "ride" ? r.onFace : r.mode === "air" ? face * 0.98 : 0;
      face = ease(face, riding, riding > face ? 2.6 : 1.5, dt);
      cover = ease(cover, r.mode === "ride" ? r.barrel : 0, 3.2, dt);

      // ---------- which way is ahead ----------
      const fl = Math.hypot(r.f[0], r.f[2]) || 1;
      const fx = r.f[0] / fl;
      const fz = r.f[2] / fl;
      const along = fx * ex + fz * ez;
      line = ease(line, r.onFace > 0.3 ? along : line * 0.6, r.onFace > 0.3 ? 1.5 : 0.6, dt);
      const side = line >= 0 ? 1 : -1;
      const set = face * smooth01(0.12, 0.5, Math.abs(line));
      let tx = mix(fx, ex * side, set);
      let tz = mix(fz, ez * side, set);
      const tl = Math.hypot(tx, tz);
      if (tl > 0.05) {
        tx /= tl;
        tz /= tl;
        // Turned, not blended: half a turn is a walk round him, never a walk through him.
        const now = Math.atan2(hz, hx);
        let d = Math.atan2(tz, tx) - now;
        d = Math.atan2(Math.sin(d), Math.cos(d));
        const a = now + d * (1 - Math.exp(-mix(2.5, 2.1, face) * dt));
        hx = Math.cos(a);
        hz = Math.sin(a);
      }

      // ---------- where it stands ----------
      const pace = Math.min(1, r.speed / 24);
      let wantBack = mix(6.6 + 1.4 * pace, 6.9 + 0.24 * H, face);
      wantBack = mix(wantBack, 5.4, cover);
      let wantOut = mix(2.45, 2.1 + 0.05 * H, face);
      // The climb and the drop of the board are half followed: the other half is seen.
      const lead = mix(0.22, 0.07, cover);
      sigma = ease(sigma, mix(1, sigR, mix(0.62, 0.92, cover)) + lead, mix(3.2, 6, cover), dt);

      if (face > 0.03) {
        // Never so far back that the tube has shut there; and where it is open, low enough to stand in it.
        const room = K * smooth01(-0.1, 0.4, w.B);
        for (let i = 0; i < 6 && wantBack > 3.4; i++) {
          onWave(sea, r.a - hx * wantBack, r.b - hz * wantBack, t, sigma, face);
          const B = sea.state(at[0], at[1], t, g.w).B;
          if (B < mix(2.6, 1.95, Math.max(room * cover, cover)) || room < 0.3) break;
          wantBack *= 0.82;
        }
        onWave(sea, r.a - hx * wantBack, r.b - hz * wantBack, t, sigma, face);
        const c = sea.state(at[0], at[1], t, g.w);
        const shut = c.K * smooth01(0.3, 0.75, c.B) * smooth01(2.7, 2.2, c.B) * face;
        wantOut = mix(wantOut, Math.min(wantOut, Math.max(0.9, 0.235 * c.H)), shut);
        // Behind him the wave is only white water: over it then, and a little out in front.
        const white = smooth01(1.9, 2.7, c.B) * (1 - cover) * face;
        wantOut += white * (1.1 + 0.16 * H);
      }
      back.to(wantBack, wantBack < back.x ? 12 : 3, dt);
      out.to(wantOut, wantOut < out.x ? 12 : 4.4, dt);
      ahead = ease(ahead, mix(sigR, 1, 0.35), 6, dt);
      for (let i = 0; i < 3; i++) nor[i] = ease(nor[i], r.n[i], 8, dt);

      // From one way of following him to the next it goes over softly, and for a skip over the chop it does not go at all:
      // on a rough face the board leaves the water for a moment many times a ride.
      flown = r.mode === "air" && r.modeTime > 0.12 ? (snap ? 1 : Math.min(1, flown + dt / 0.35)) : snap ? 0 : Math.max(0, flown - dt / 0.45);
      sunk = r.mode === "fall" ? (snap ? 1 : Math.min(1, sunk + dt / 0.3)) : snap ? 0 : Math.max(0, sunk - dt / 0.45);
      const fly = smooth01(0, 1, flown);
      const sink = smooth01(0, 1, sunk);
      drop = ease(drop, r.mode === "air" ? Math.max(-2.5, Math.min(1.2, r.v[1] * 0.12)) : 0, 6, dt);
      if (fly < 1 && sink < 1) {
        onWave(sea, r.a - hx * back.x, r.b - hz * back.x, t, sigma, face);
        groundAt(sea, at[0], at[1], t, g);
        // Straight up on open water, square out from the wall on a wave.
        const k = face * 0.92;
        for (let i = 0; i < 3; i++) norAt[i] = ease(norAt[i], g.n[i], 9, dt);
        want[0] = g.p[0] + norAt[0] * out.x * k;
        want[1] = g.p[1] + mix(1, norAt[1], k) * out.x;
        want[2] = g.p[2] + norAt[2] * out.x * k;
        const fwd = mix(15, 14, face);
        onWave(sea, r.a + hx * fwd, r.b + hz * fwd, t, ahead, face);
        groundAt(sea, at[0], at[1], t, g);
        for (let i = 0; i < 3; i++) norTo[i] = ease(norTo[i], g.n[i], 9, dt);
        const lh = 1.2;
        const m = mix(0.62, 0.74, face);
        look[0] = mix(p[0] + nor[0], g.p[0] + norTo[0] * lh, m);
        look[1] = mix(p[1] + nor[1], g.p[1] + norTo[1] * lh, m);
        look[2] = mix(p[2] + nor[2], g.p[2] + norTo[2] * lh, m);
      }
      if (fly > 0) {
        want[0] = mix(want[0], p[0] - hx * 7.4, fly);
        want[1] = mix(want[1], p[1] + 1.5, fly);
        want[2] = mix(want[2], p[2] - hz * 7.4, fly);
        look[0] = mix(look[0], p[0] + hx * 6, fly);
        look[1] = mix(look[1], p[1] + 0.4 + drop, fly);
        look[2] = mix(look[2], p[2] + hz * 6, fly);
      }
      if (sink > 0) {
        // Down with him, and up again. With calm motion it waits on the surface.
        const d = calm ? 7 : 3.9;
        want[0] = mix(want[0], p[0] - hx * d, sink);
        want[1] = mix(want[1], calm ? 2.6 : p[1] + 0.35, sink);
        want[2] = mix(want[2], p[2] - hz * d, sink);
        look[0] = mix(look[0], p[0], sink);
        look[1] = mix(look[1], p[1] + 0.5, sink);
        look[2] = mix(look[2], p[2], sink);
      }
      const holds = mix(mix(15, 3.6, fly), 4.5, sink);
      hold = ease(hold, holds, holds < hold ? 12 : 2.5, dt);
      for (let i = 0; i < 3; i++) {
        if (snap) off[i].set(want[i] - p[i]);
        else off[i].to(want[i] - p[i], 2 * hold, dt);
        pos[i] = p[i] + off[i].x;
      }

      // ---------- keep it out of the water, unless he is in it ----------
      sheetsAt(sea, pos[0], pos[2], t, sheets);
      let below = -1;
      for (let i = 0; i < sheets.length; i++) if (sheets[i].y < pos[1] + 0.05) below = i;
      const wet = below < 0 || (below % 2 === 1 && sheets.length > below + 1);
      const swim = r.mode === "fall" && !calm;
      if (!swim) {
        if (wet) {
          // In the lip, or under the face: back into the air on the nearer side of it.
          const s = below < 0 ? 0 : sheets[below + 1].y - pos[1] < pos[1] - sheets[below].y ? below + 1 : below;
          pos[1] = s % 2 === 0 ? sheets[s].y + 0.5 : sheets[s].y - 0.4;
          below = s % 2 === 0 ? s : s - 1;
        } else {
          const roof = below + 1 < sheets.length ? sheets[below + 1].y : 1e3;
          const floor = sheets[below].y;
          const half = (roof - floor) / 2;
          pos[1] = Math.min(roof - Math.min(0.45, half), Math.max(floor + Math.min(0.55, half), pos[1]));
        }
        const land = -sea.depth(pos[0], pos[2]);
        if (land > -0.5) pos[1] = Math.max(pos[1], land + 1.3);
        // Held there, and at rest: it does not lean on what holds it and leap when that goes.
        if (Math.abs(pos[1] - p[1] - off[1].x) > 1e-6) off[1].set(pos[1] - p[1]);
        rig.under = 0;
      } else {
        const top = sheets[sheets.length - 1].y;
        rig.under = Math.min(1, Math.max(0, (top - pos[1]) / 0.3 + 0.5));
      }
      const foot = sheets[Math.max(0, Math.min(sheets.length - 1, below))];
      eye[0] = foot.a;
      eye[1] = foot.b;

      // ---------- which way it looks ----------
      dir[0] = look[0] - pos[0];
      dir[1] = look[1] - pos[1];
      dir[2] = look[2] - pos[2];
      norm(dir);
      for (let i = 0; i < 3; i++) {
        if (snap) aim[i].set(dir[i]);
        else aim[i].to(dir[i], mix(14, 18, cover), dt);
        forward[i] = aim[i].x;
      }
      norm(forward);

      // ---------- arriving: from high over the water, down behind him ----------
      if (arrived < arriving) {
        arrived += Math.min(0.05, dt);
        const x = Math.min(1, arrived / arriving);
        const s = x * x * x * (x * (x * 6 - 15) + 10);
        const far = 1 - s;
        // Over the wave, however high it is: the last of the way down goes past its crest, and not through it.
        const hy = 26 * far * far + 4 * far + 0.9 * H * (far / 0.2) * Math.exp(1 - far / 0.2);
        // The first thing one sees is the island with him in front of it. From there it swings round to the way he looks.
        const ahead = Math.atan2(hz, hx);
        let turn = Math.atan2(ISLAND[1] - p[2], ISLAND[0] - p[0]) - ahead;
        turn = Math.atan2(Math.sin(turn), Math.cos(turn));
        const to = ahead + turn * (1 - x * x * (3 - 2 * x));
        const vx = Math.cos(to);
        const vz = Math.sin(to);
        pos[0] = mix(pos[0], p[0] - vx * 62 - vz * 14, far);
        pos[2] = mix(pos[2], p[2] - vz * 62 + vx * 14, far);
        pos[1] += hy;
        dir[0] = p[0] + hx * 30 * s - pos[0];
        dir[1] = p[1] + 1 + 5 * far + 15 * far * far - pos[1];
        dir[2] = p[2] + hz * 30 * s - pos[2];
        norm(dir);
        for (let i = 0; i < 3; i++) forward[i] = mix(forward[i], dir[i], far);
        norm(forward);
        if (far > 0.02) {
          eye[0] = pos[0];
          eye[1] = pos[2];
        }
      }

      // ---------- the feel of it ----------
      const lively = calm ? 0 : 1;
      if (lively && !snap) {
        beat += dt;
        const s = Math.min(1, rumble) * 0.05 + Math.min(1, Math.max(0, r.shock - 0.6)) * 0.018;
        pos[0] += s * Math.sin(beat * 41) * 0.6;
        pos[1] += s * Math.sin(beat * 53 + 1.3);
        forward[1] += s * 0.05 * Math.sin(beat * 47 + 0.7);
      }
      roll = ease(roll, lively * (-0.075 * r.turn * (r.mode === "ride" ? 1 : 0.4) + 0.05 * r.wall * cover), 4, dt);
      if (r.mode === "fall" && lively) roll += Math.sin(r.modeTime * 3.1) * 0.35 * Math.max(0, 1 - r.modeTime / 1.6) * dt * 3;
      // Up is up, leaned by the roll about the line of sight.
      const rl = Math.hypot(forward[0], forward[2]) || 1;
      const rx = -forward[2] / rl;
      const rz = forward[0] / rl;
      const c = Math.cos(roll);
      const s = Math.sin(roll);
      up[0] = rx * s;
      up[1] = c;
      up[2] = rz * s;

      base = ease(base, 58 + lively * (11 * smooth01(8, 26, r.speed) + 7 * cover + (r.mode === "air" ? 3 : 0)), 2.2, dt);
      rig.fov = fovFor(base, aspect);
      fresh = false;
    },
  };
  return rig;
}
