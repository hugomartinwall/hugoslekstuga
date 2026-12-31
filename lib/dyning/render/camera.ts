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

/** A wide picture lies down, a phone stands up: keep enough of the wave in both. */
export function fovFor(base: number, aspect: number): number {
  const lean = aspect < 1.45 ? (1.45 / Math.max(0.3, aspect)) ** 0.5 : 1;
  return (Math.atan(Math.tan((base * Math.PI) / 360) * lean) * 360) / Math.PI;
}

export function createRig(): Rig {
  const pos: V3 = [0, 3, 8];
  const forward: V3 = [0, 0, -1];
  const up: V3 = [0, 1, 0];
  const eye: [number, number] = [0, 0];
  const off: V3 = [0, 3, 8];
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
  let back = 7;
  let out = 2.5;
  let hold = 14;
  let roll = 0;
  let base = 60;
  let fresh = true;
  let arriving = 0;
  let arrived = 0;
  let beat = 0;

  /** Slide (a, b) over the wave until it is as high on it as asked, as far as `k` says. */
  const at: [number, number] = [0, 0];
  function onWave(sea: Sea, a: number, b: number, t: number, sig: number, k: number): void {
    at[0] = a;
    at[1] = b;
    if (k < 0.02) return;
    for (let i = 0; i < 6; i++) {
      const w = sea.state(at[0], at[1], t, g.w);
      const d = Math.max(-3, Math.min(3, (sig - w.sigma) * w.W * k));
      at[0] += w.nx * d;
      at[1] += w.nz * d;
      if (Math.abs(d) < 0.02) break;
    }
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
      back = ease(back, wantBack, wantBack < back ? 7 : 1.6, dt);
      out = ease(out, wantOut, wantOut < out ? 7 : 2.4, dt);

      if (r.mode === "ride") {
        onWave(sea, r.a - hx * back, r.b - hz * back, t, sigma, face);
        groundAt(sea, at[0], at[1], t, g);
        // Straight up on open water, square out from the wall on a wave.
        const k = face * 0.92;
        want[0] = g.p[0] + g.n[0] * out * k;
        want[1] = g.p[1] + mix(1, g.n[1], k) * out;
        want[2] = g.p[2] + g.n[2] * out * k;
        const fwd = mix(15, 14, face);
        onWave(sea, r.a + hx * fwd, r.b + hz * fwd, t, mix(sigR, 1, 0.35), face);
        groundAt(sea, at[0], at[1], t, g);
        const lh = 1.2;
        const m = mix(0.62, 0.74, face);
        look[0] = mix(p[0] + r.n[0], g.p[0] + g.n[0] * lh, m);
        look[1] = mix(p[1] + r.n[1], g.p[1] + g.n[1] * lh, m);
        look[2] = mix(p[2] + r.n[2], g.p[2] + g.n[2] * lh, m);
        hold = ease(hold, 15, 2.5, dt);
      } else if (r.mode === "air") {
        want[0] = p[0] - hx * 7.4;
        want[1] = p[1] + 1.5;
        want[2] = p[2] - hz * 7.4;
        look[0] = p[0] + hx * 6;
        look[1] = p[1] + 0.4 + Math.max(-2.5, Math.min(1.2, r.v[1] * 0.12));
        look[2] = p[2] + hz * 6;
        hold = ease(hold, 3.6, 12, dt);
      } else {
        // Down with him, and up again. With calm motion it waits on the surface.
        const d = calm ? 7 : 3.9;
        want[0] = p[0] - hx * d;
        want[1] = calm ? 2.6 : p[1] + 0.35;
        want[2] = p[2] - hz * d;
        look[0] = p[0];
        look[1] = p[1] + 0.5;
        look[2] = p[2];
        hold = ease(hold, 4.5, 8, dt);
      }
      const k = snap ? 1 : 1 - Math.exp(-hold * dt);
      for (let i = 0; i < 3; i++) {
        off[i] += (want[i] - p[i] - off[i]) * k;
        pos[i] = p[i] + off[i];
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
          pos[1] = roof - floor < 1.1 ? (roof + floor) / 2 : Math.min(roof - 0.45, Math.max(floor + 0.55, pos[1]));
        }
        const land = -sea.depth(pos[0], pos[2]);
        if (land > -0.5) pos[1] = Math.max(pos[1], land + 1.3);
        for (let i = 0; i < 3; i++) off[i] = pos[i] - p[i];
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
      const q = snap ? 1 : 1 - Math.exp(-mix(7, 9, cover) * dt);
      for (let i = 0; i < 3; i++) forward[i] += (dir[i] - forward[i]) * q;
      norm(forward);

      // ---------- arriving: from high over the water, down behind him ----------
      if (arrived < arriving) {
        arrived += Math.min(0.05, dt);
        const x = Math.min(1, arrived / arriving);
        const s = x * x * x * (x * (x * 6 - 15) + 10);
        const far = 1 - s;
        const hy = 26 * far * far + 4 * far;
        pos[0] = mix(pos[0], p[0] - hx * 62 - hz * 26, far);
        pos[2] = mix(pos[2], p[2] - hz * 62 + hx * 26, far);
        pos[1] += hy;
        dir[0] = p[0] + hx * 30 * s - pos[0];
        dir[1] = p[1] + 1 + 5 * far - pos[1];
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
