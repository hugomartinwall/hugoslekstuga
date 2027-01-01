/**
 * Where the picture is taken from.
 *
 * Two cameras, one for each life. On a wave the camera is a second surfer:
 * it has a place on the same moving water, a few metres down the line
 * behind the board and at about its height on the face, and it stands so
 * and so far out from that water. Eased in those terms it can follow into
 * a barrel and out again without once being told where the roof is. In the
 * air, and going under, it follows through the world instead; what is
 * eased then is how far it is from the rider, so speed never leaves it
 * behind. On land it is somebody a few steps behind him (render/follow.ts).
 *
 * `createRig` holds both and shows the one that goes with the mode. When
 * the mode changes the picture is carried over in about a second: what the
 * old one saw of him, less what the new one sees, is a difference that dies
 * away. It is told as angles round him, so half a turn is a walk round him
 * and never a walk through him.
 */
import type { Sea } from "../sea/sea";
import { smooth01 } from "../sea/sea";
import type { Rider } from "../sim/rider";
import { dot, groundAt, makeGround, norm, sheetsAt, type Ground, type Sheet } from "../sim/surface";
import type { Frame, Mode, V3 } from "../types";
import { createFollow, ease, FOLLOW, Glide, waterAt, wrap, type FollowInput, type Sight } from "./follow";

export type RigInput = {
  rider: Rider;
  /** Where the board is. */
  p: V3;
  sea: Sea;
  time: number;
  dt: number;
  aspect: number;
  calm: boolean;
  rumble: number;
  /** On his board when nothing is said. */
  mode?: Mode;
  /** On his feet: where he is and what he does. */
  man?: Frame["man"];
  /** The land, for what may stand in the way. Without it there is only the ground to stay out of. */
  solid?: Sight | null;
  /** How far the view was turned since the last frame, radians: right, and up (Steps.lookX, lookY). */
  look?: { x: number; y: number };
};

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
  /** Which way is "forward" for the stick: 0 looks south, and it grows towards the east. */
  yaw: number;
  /** 0 he is all there, 1 the camera stands where he does and he is not to be drawn. */
  fade: number;
  update(o: RigInput): void;
  /** He has been carried somewhere: no glide, start afresh; on land, behind him. */
  cut(): void;
  /** Come down to him from high up, over so many seconds. Only at sea. */
  arrive(seconds: number): void;
};

/** The middle of the island, where the first look goes: x east, z south, m. */
const ISLAND = [-90, -330] as const;
const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
/** So far apart it looks for water between him and the camera, m; and a ridge thinner than that is in nobody's way. */
const STEP = 1.1;
const RIPPLE = 0.3;
/** So much air it wants behind it, m. */
const ROOM = 0.4;
/** With less room than that on his side of the water it does not press itself in there, m. */
const CLOSE = 2.6;
/** It is lifted so far to see over a ridge, and so far out of the water it is in, m. Further is no way up: then it comes nearer. */
const LIFT = 3.5;
const DEEP = 1;
/** As fast as it goes round him, rad/s, and how soon it is that fast, rad/s². */
const ROUND_HIM = 2.6;
const SET_OFF = 11;
/** His nose has pointed the other way for so long before a guess about the side is given up, s. */
const PATIENCE = 0.8;

/** A wide picture lies down, a phone stands up: keep enough of the wave in both. */
export function fovFor(base: number, aspect: number): number {
  const lean = aspect < 1.45 ? (1.45 / Math.max(0.3, aspect)) ** 0.5 : 1;
  return (Math.atan(Math.tan((base * Math.PI) / 360) * lean) * 360) / Math.PI;
}

/** The camera at sea. Its yaw and fade are filled in by whoever holds it. */
function createSeaRig(): Rig {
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
  let side: 1 | -1 = 1;
  /** How long his nose has said something else than that, s. */
  let doubt = 0;
  /** How fast it is going round him, rad/s. */
  let swing = 0;
  let face = 0;
  /** How far it goes by the wave he is on: not at all once that has gone on without him. */
  let grip = 0;
  let cover = 0;
  let sigma = 1;
  /** How far he is over the crest, 0..1. */
  let gone = 0;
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
  /** How far round from the way he looks the island lies, rad. Counted on: he may turn his back to it on the way in. */
  let round = 0;
  let beat = 0;
  /** How much of its distance it has: less than all of it after water has come between them. */
  let arm = 1;
  /** Where it is while he is under water. */
  const there: V3 = [0, 0, 0];
  const chest: V3 = [0, 0, 0];
  const full: V3 = [0, 0, 0];
  const column: Sheet[] = [];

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

  /** Not so far along the wave's own way that the wave takes it away from him: where one swell runs up on a ledge that can be thirty metres. */
  function leash(r: Rider, nx: number, nz: number, far: number): void {
    const d = (at[0] - r.a) * nx + (at[1] - r.b) * nz;
    const free = far * 0.6;
    const more = Math.abs(d) - free;
    if (more <= 0) return;
    const to = Math.sign(d) * (free + (far - free) * (1 - Math.exp(-more / (far - free))));
    at[0] += nx * (to - d);
    at[1] += nz * (to - d);
  }

  const away = (): number => Math.hypot(pos[0] - chest[0], pos[1] - chest[1], pos[2] - chest[2]);

  /** The sheets of water over and under the camera: which is the one under it, -1 for none. */
  function sheetUnder(sea: Sea, t: number): number {
    sheetsAt(sea, pos[0], pos[2], t, sheets);
    let below = -1;
    for (let i = 0; i < sheets.length; i++) if (sheets[i].y < pos[1] + 0.05) below = i;
    return below;
  }

  /** Up or down into the air, with a little room on both sides; and which sheet is under it then. */
  function dry(sea: Sea, t: number, waits = false): number {
    let below = sheetUnder(sea, t);
    // Under the lip with him, when he is there and there is room for it: once it had come out on top it would stay there, with
    // the whole wave between them. Only to wait for him up there is the place.
    if (!waits && sheets.length > 2 && below > 0 && over(sea, 0, t) > 1) below = 0;
    else if (below < 0 || (below % 2 === 1 && sheets.length > below + 1)) {
      // In the lip, or under the face: it belongs to the air on the nearer side of it.
      const s = below < 0 ? 0 : sheets[below + 1].y - pos[1] < pos[1] - sheets[below].y ? below + 1 : below;
      below = s % 2 === 0 ? s : s - 1;
    }
    // And from there it is one rule: a tube that shuts has the middle of what is left, however it came in.
    const roof = below + 1 < sheets.length ? sheets[below + 1].y : 1e3;
    const floor = sheets[below].y;
    const half = (roof - floor) / 2;
    pos[1] = Math.min(roof - Math.min(0.45, half), Math.max(floor + Math.min(0.55, half), pos[1]));
    const land = -sea.depth(pos[0], pos[2]);
    if (land > -0.5) pos[1] = Math.max(pos[1], land + 1.3);
    return below;
  }

  /** How high it has to be there to float over the wave that comes, and to be on its way up before it does: what is further off counts for less. */
  function afloat(sea: Sea, x: number, z: number, t: number): number {
    const { nx, nz, H } = sea.state(x, z, t, g.w);
    let high = -Infinity;
    for (let i = 0; i < 14; i++) {
      const d = ((3 * H + 8) * i) / 13 - H / 2;
      const q = sea.at(x - nx * d, z - nz * d, t, g.w);
      high = Math.max(high, q.y - 0.7 * Math.max(0, (x - q.x) * nx + (z - q.z) * nz - 3));
    }
    return high + 0.9;
  }

  /** How many sheets of water lie over the point so much of the way from him to the camera. Odd: it is in the water. */
  function over(sea: Sea, k: number, t: number): number {
    const y = mix(chest[1], pos[1], k);
    sheetsAt(sea, mix(chest[0], pos[0], k), mix(chest[2], pos[2], k), t, column);
    let n = 0;
    for (const s of column) if (s.y > y) n++;
    return n;
  }

  /**
   * How far there is air, from him towards the camera and a little past it, m. It goes in steps, and a lip thinner than a step is
   * not stepped over: there is another number of sheets over the point behind it. Then it is looked at closely, for it may as well
   * have gone out at the open end of the tube.
   */
  function air(sea: Sea, t: number): number {
    const far = away();
    const all = far + ROOM;
    const n = Math.max(3, Math.ceil(all / STEP));
    let was = over(sea, 0, t);
    if (was % 2) return all;
    for (let i = 1; i <= n; i++) {
      let lo = ((i - 1) * all) / n;
      let hi = (i * all) / n;
      const end = over(sea, hi / far, t);
      if (end === was) continue;
      let there = end;
      for (let j = 0; j < 6; j++) {
        const mid = (lo + hi) / 2;
        const c = over(sea, mid / far, t);
        if (c === was) lo = mid;
        else {
          hi = mid;
          there = c;
        }
      }
      if (there % 2 && over(sea, (hi + RIPPLE) / far, t) !== was) return lo;
      if (end % 2) return (i * all) / n;
      was = end;
    }
    return all;
  }

  /** On open water it can look over what is in the way: how high it has to be for that. Where a lip hangs there is no such place. */
  function lookout(sea: Sea, t: number): number {
    const n = Math.max(3, Math.ceil(away() / STEP));
    let high = sheets.length > 1 ? Infinity : pos[1];
    for (let i = 1; i < n && high < Infinity; i++) {
      over(sea, i / n, t);
      if (column.length > 1) return Infinity;
      high = Math.max(high, chest[1] + ((column[column.length - 1].y + RIPPLE - chest[1]) * n) / i);
    }
    return high;
  }

  /** He is always in the picture: look down as far as it takes to have him no lower in it than so much of the way to its edge. */
  function keep(way: V3, p: V3, edge: number): void {
    const flat = Math.hypot(way[0], way[2]);
    const low = Math.atan2(p[1] - pos[1], Math.hypot(p[0] - pos[0], p[2] - pos[2])) + Math.atan(edge * Math.tan((rig.fov * Math.PI) / 360));
    if (flat < 0.05 || Math.atan2(way[1], flat) <= low) return;
    way[0] *= Math.cos(low) / flat;
    way[2] *= Math.cos(low) / flat;
    way[1] = Math.sin(low);
  }

  /** And in it from side to side: turn towards him as little as it takes. An upright phone sees twenty degrees to each side, and he is often further off than that. */
  const him: V3 = [0, 0, -1];
  const turned: V3 = [0, 0, -1];
  function within(way: V3, aspect: number, edge: number): void {
    const y = edge * Math.tan((rig.fov * Math.PI) / 360);
    const x = y * aspect;
    for (let i = 0; i < 3; i++) him[i] = chest[i] - pos[i];
    norm(him);
    const sees = (k: number): boolean => {
      for (let i = 0; i < 3; i++) turned[i] = mix(way[i], him[i], k);
      norm(turned);
      const flat = Math.hypot(turned[0], turned[2]) || 1;
      const deep = dot(him, turned);
      const side = (him[2] * turned[0] - him[0] * turned[2]) / flat;
      const high = (him[1] - deep * turned[1]) / flat;
      return deep > 0.05 && Math.abs(side) <= x * deep && Math.abs(high) <= y * deep;
    };
    if (sees(0)) return;
    let lo = 0;
    let hi = 1;
    for (let i = 0; i < 8; i++) {
      const mid = (lo + hi) / 2;
      if (sees(mid)) hi = mid;
      else lo = mid;
    }
    sees(hi);
    for (let i = 0; i < 3; i++) way[i] = turned[i];
  }

  const rig: Rig = {
    pos,
    forward,
    up,
    fov: 60,
    under: 0,
    eye,
    yaw: 0,
    fade: 0,
    cut() {
      fresh = true;
      arrived = arriving;
    },
    arrive(seconds) {
      fresh = true;
      arriving = seconds;
      arrived = 0;
      round = 0;
    },
    update({ rider: r, p, sea, time: t, dt, aspect, calm, rumble }) {
      const snap = fresh;
      if (snap) dt = 10;
      const w = sea.state(r.a, r.b, t, g.w);
      const { nx, nz, W, c: runs } = w;
      const ex = -nz;
      const ez = nx;
      const H = w.H;
      const K = w.K;
      const sigR = w.sigma;
      const steep = w.B;
      const riding = r.mode === "ride" ? r.onFace : r.mode === "air" ? face * 0.98 : 0;
      face = ease(face, riding, riding > face ? 2.6 : 1.5, dt);
      grip = ease(grip, face * smooth01(-0.55, -0.1, sigR), 8, dt);
      cover = ease(cover, r.mode === "ride" ? r.barrel : 0, 3.2, dt);

      // ---------- which way is ahead ----------
      const fl = Math.hypot(r.f[0], r.f[2]) || 1;
      const fx = r.f[0] / fl;
      const fz = r.f[2] / fl;
      const along = fx * ex + fz * ez;
      // With a wall coming up behind somebody who looks at the beach there is no place behind him any more, only water: from there
      // it would look out over his head, or down on it. So he is seen from the side then, as on any ride, and towards the open one.
      // In the air it is the water under him that counts: he comes down again.
      const level = r.mode === "air" ? Math.min(p[1], sea.at(r.a, r.b, t, g.w).y) : p[1];
      const near = smooth01(0.25, 1.3, sea.at(r.a - ez * 5, r.b + ex * 5, t, g.w).y - level) * smooth01(-0.75, -0.5, steep);
      const wall = near * Math.max(smooth01(0.6, 0.9, fx * ez - fz * ex), smooth01(0.35, 0.7, hx * nx + hz * nz));
      const rear = Math.max(face, near);
      // The line on one wave says nothing about the next.
      line = r.onFace > 0.3 ? ease(line, along, 1.5, dt) : Math.max(face, wall) < 0.05 ? 0 : ease(line, line * 0.6, 0.6, dt);
      // A little to the other side than it thought is no turn yet: as long as he looks at the beach he goes straight on. After a
      // cut it has thought nothing.
      const strays = !snap && line * side < -0.12 && Math.abs(along) < 0.5;
      const set = Math.max(strays ? 0 : face * smooth01(0.12, 0.5, Math.abs(line)), wall);
      if (Math.abs(line) > 0.12 && !strays) {
        side = line > 0 ? 1 : -1;
        doubt = 0;
      } else {
        // The board's own rule (sim/rider.ts): it takes him where his nose points, and when that is the beach to the side that is
        // still open, asked where the wave will have him.
        let way = along;
        if (Math.abs(along) <= 0.25) {
          const d = 7 + H;
          const a = r.a + ez * 12;
          const b = r.b - ex * 12;
          const less = sea.state(a + ex * d, b + ez * d, t, g.w).B - sea.state(a - ex * d, b - ez * d, t, g.w).B;
          way = r.onFace <= 0.05 && Math.abs(less) > 0.05 ? -less : r.line;
        }
        // It is a guess, and another one is a walk round him: with the wave at his back it stays with the first until the wave has
        // him, or until he has had his nose the other way for a while. A little that way has to last twice as long.
        doubt = along * side < (strays ? -0.25 : -0.5) ? doubt + (strays ? dt / 2 : dt) : 0;
        if (set < 0.02 || doubt > PATIENCE) {
          side = way >= 0 ? 1 : -1;
          doubt = 0;
        }
      }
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
        // With a wave at his back it goes round him on the side of the beach, however far that is: on the other one it would have
        // to climb the wave, and look down on his head. Only from right behind him it goes the short way.
        if (rear > 0.3) {
          const wave = wrap(Math.atan2(nz, nx) - now);
          if (wave * d > 0 && Math.abs(wave) > 0.2 && Math.abs(d) > Math.abs(wave) + 0.35) d -= Math.sign(d) * 2 * Math.PI;
        }
        const go = Math.max(-ROUND_HIM, Math.min(ROUND_HIM, d * mix(2.5, 2.1, face)));
        swing = snap ? 0 : swing + Math.max(-SET_OFF * dt, Math.min(SET_OFF * dt, go - swing));
        const a = now + (snap ? d : swing * dt);
        hx = Math.cos(a);
        hz = Math.sin(a);
      }

      // ---------- where it stands ----------
      const pace = Math.min(1, r.speed / 24);
      let wantBack = mix(6.6 + 1.4 * pace, 6.9 + 0.24 * H, face);
      wantBack = mix(wantBack, 5.4, cover);
      let wantOut = mix(2.45, 2.1 + 0.05 * H, face);
      // The climb and the drop of the board are half followed: the other half is seen. But where he goes over the crest it goes all
      // the way with him, and is there in time: else the wave would stand between them.
      const climb = (runs - r.v[0] * nx - r.v[2] * nz) * r.n[1] + (r.n[0] * nx + r.n[2] * nz) * r.v[1];
      if (r.mode === "ride") gone = ease(gone, smooth01(0.15, -0.15, sigR - (Math.max(0, climb) * 0.7) / W) * face * (1 - cover), 10, dt);
      const lead = mix(0.22, 0.07, cover) * (1 - gone);
      sigma = ease(sigma, mix(1, sigR, mix(mix(0.62, 0.92, cover), 1, gone)) + lead, mix(mix(3.2, 6, cover), 9, gone), dt);

      // Where "behind him" is not along the wave but nearer the beach than he is, or further out, there it stands, and is not slid
      // back to his own height: that would put it down over his head, looking away from him. Only not behind the crest. On the side
      // of the beach the sea is asked how far before the wave that is: where a swell runs up on a ledge it is further than W says.
      const front = -(hx * nx + hz * nz);
      const high = (far: number): number => {
        const more = front > 0 ? sea.state(r.a + nx * front * far, r.b + nz * front * far, t, g.w).sigma - sigR : (front * far) / W;
        return Math.max(Math.min(sigma, sigR, 0), sigma + more);
      };
      // And where the lip is going to come down between them it stands close to him, under it as he is.
      wantBack = mix(wantBack, 3.3, K * near * smooth01(0, 0.5, front) * smooth01(0.2, 0.8, steep) * smooth01(2.6, 2.2, steep) * smooth01(2.3, 1.9, sigR));
      const loose = 5 + 0.45 * H;
      if (face > 0.03) {
        // Never so far back that the tube has shut there; and where it is open, low enough to stand in it.
        const room = K * smooth01(-0.1, 0.4, steep);
        for (let i = 0; i < 6 && wantBack > 3.4; i++) {
          onWave(sea, r.a - hx * wantBack, r.b - hz * wantBack, t, high(wantBack), grip);
          const B = sea.state(at[0], at[1], t, g.w).B;
          if (B < mix(2.6, 1.95, Math.max(room * cover, cover)) || room < 0.3) break;
          wantBack *= 0.82;
        }
        onWave(sea, r.a - hx * wantBack, r.b - hz * wantBack, t, high(wantBack), grip);
        const c = sea.state(at[0], at[1], t, g.w);
        const shut = c.K * smooth01(0.3, 0.75, c.B) * smooth01(2.7, 2.2, c.B) * face;
        wantOut = mix(wantOut, Math.min(wantOut, Math.max(0.9, 0.235 * c.H)), shut);
        // Behind him the wave is only white water: over it then, and a little out in front.
        const white = smooth01(1.9, 2.7, c.B) * (1 - cover) * face;
        wantOut += white * (1.1 + 0.16 * H);
      }
      back.to(wantBack, wantBack < back.x ? 12 : 3, dt);
      out.to(wantOut, wantOut < out.x ? 12 : 4.4, dt);
      // Over the crest the view goes with him as well. It would look at the wall he has left, and he would be at the edge of it.
      ahead = ease(ahead, mix(sigR, 1, 0.35 * (1 - gone)), mix(6, 9, gone), dt);
      for (let i = 0; i < 3; i++) nor[i] = ease(nor[i], r.n[i], 8, dt);

      // From one way of following him to the next it goes over softly, and for a skip over the chop it does not go at all:
      // on a rough face the board leaves the water for a moment many times a ride.
      // And a hop under the lip, or just over the face, is none either: what it would follow him through there is the wave.
      const hop = r.mode === "air" && p[1] - sea.at(r.a, r.b, t, g.w).y < 1.3 && flown < 0.5;
      flown = r.mode === "air" && r.modeTime > 0.12 && !hop ? (snap ? 1 : Math.min(1, flown + dt / 0.35)) : snap ? 0 : Math.max(0, flown - dt / 0.45);
      sunk = r.mode === "fall" ? (snap ? 1 : Math.min(1, sunk + dt / 0.3)) : snap ? 0 : Math.max(0, sunk - dt / 0.45);
      const fly = smooth01(0, 1, flown);
      const sink = smooth01(0, 1, sunk);
      drop = ease(drop, r.mode === "air" ? Math.max(-2.5, Math.min(1.2, r.v[1] * 0.12)) : 0, 6, dt);
      if (fly < 1 && sink < 1) {
        onWave(sea, r.a - hx * back.x, r.b - hz * back.x, t, high(back.x), grip);
        leash(r, nx, nz, loose);
        groundAt(sea, at[0], at[1], t, g);
        // Straight up on open water, square out from the wall on a wave.
        const k = face * 0.92;
        for (let i = 0; i < 3; i++) norAt[i] = ease(norAt[i], g.n[i], 9, dt);
        want[0] = g.p[0] + norAt[0] * out.x * k;
        want[1] = g.p[1] + mix(1, norAt[1], k) * out.x;
        want[2] = g.p[2] + norAt[2] * out.x * k;
        // The water before a steep wall has come up close to him with the wave, and it would stand there: it keeps its distance.
        const close = (back.x - (p[0] - want[0]) * hx - (p[2] - want[2]) * hz) * smooth01(0, 0.6, front) * rear;
        if (close > 0) {
          want[0] -= hx * close;
          want[2] -= hz * close;
        }
        // High enough to see him over the edge.
        want[1] = mix(want[1], Math.max(want[1], p[1] + 1.2), gone);
        const fwd = mix(15, 14, face);
        onWave(sea, r.a + hx * fwd, r.b + hz * fwd, t, ahead, grip);
        leash(r, nx, nz, loose * 1.3);
        groundAt(sea, at[0], at[1], t, g);
        for (let i = 0; i < 3; i++) norTo[i] = ease(norTo[i], g.n[i], 9, dt);
        const lh = 1.2;
        const m = mix(0.62, 0.74, face);
        look[0] = mix(p[0] + nor[0], g.p[0] + norTo[0] * lh, m);
        look[1] = mix(p[1] + nor[1], g.p[1] + norTo[1] * lh, m);
        look[2] = mix(p[2] + nor[2], g.p[2] + norTo[2] * lh, m);
        // From the side of the beach it looks at him, and what is beyond him is the wave: a place further on lies behind that, or
        // comes down with the lip.
        const faces = smooth01(0.05, 0.85, front) * rear;
        look[0] = mix(look[0], p[0] + hx * 8, faces);
        look[1] = mix(look[1], p[1] + 1.2, faces);
        look[2] = mix(look[2], p[2] + hz * 8, faces);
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
        // Down with him, and up again. With calm motion it waits on the surface, and the further off the higher the wave takes it.
        let d = 3.9;
        there[1] = p[1] + 0.35;
        if (calm) {
          d = Math.max(7, 1.4 * (afloat(sea, p[0] - hx * 7, p[2] - hz * 7, t) - p[1]));
          there[1] = Math.max(2.6, afloat(sea, p[0] - hx * d, p[2] - hz * d, t));
        }
        there[0] = p[0] - hx * d;
        there[2] = p[2] - hz * d;
        for (let i = 0; i < 3; i++) want[i] = mix(want[i], there[i], sink);
        look[0] = mix(look[0], p[0], sink);
        look[1] = mix(look[1], p[1] + 0.5, sink);
        look[2] = mix(look[2], p[2], sink);
      }
      for (let i = 0; i < 3; i++) {
        chest[i] = p[i] + r.n[i] * 0.95;
        full[i] = want[i];
      }
      arm = snap ? 1 : ease(arm, 1, 1.8, dt);
      for (let i = 0; i < 3; i++) want[i] = mix(chest[i], want[i], arm);
      const holds = mix(mix(15, 3.6, fly), 4.5, sink);
      hold = ease(hold, holds, holds < hold ? 12 : 2.5, dt);
      for (let i = 0; i < 3; i++) {
        if (snap) off[i].set(want[i] - p[i]);
        else off[i].to(want[i] - p[i], 2 * hold, dt);
        pos[i] = p[i] + off[i].x;
      }

      // ---------- keep it out of the water, unless he is in it ----------
      const swim = r.mode === "fall" && !calm;
      let leapt = false;
      let wet = false;
      let below = -1;
      if (!swim) {
        const waits = r.mode === "fall";
        const height = pos[1];
        below = dry(sea, t, waits);
        const deep = Math.abs(pos[1] - height) > DEEP && !snap;
        if (deep && waits) {
          // Out of a tube there may be no way up there but through the water: then it is there at once.
          for (let i = 0; i < 3; i++) {
            pos[i] = there[i];
            look[i] = p[i];
          }
          look[1] += 0.5;
          below = dry(sea, t, true);
          leapt = true;
          sunk = 1;
        }
        // Straight up is no way out of a steep face: back to him then.
        else if (deep) pos[1] = height;
        // And no water between them. On open water it looks over what is there; where a lip hangs it comes as near as it takes, at
        // once, and goes back when it may.
        if (!waits && (deep || steep > -0.7 || arm < 0.99)) {
          const high = deep ? Infinity : lookout(sea, t);
          if (high - pos[1] < LIFT) pos[1] = high;
          else {
            let far = away();
            let room = air(sea, t) - ROOM;
            if (room < CLOSE && room < far) {
              // Hardly any room on his side of it: he has gone through the lip. Then it is over there with him, where it was going to stand.
              for (let i = 0; i < 3; i++) {
                turned[i] = pos[i];
                pos[i] = full[i];
              }
              dry(sea, t);
              const there = air(sea, t) - ROOM;
              if (there > room) {
                leapt = true;
                room = there;
                far = away();
              } else for (let i = 0; i < 3; i++) pos[i] = turned[i];
            }
            if (room < far) {
              const k = Math.max(1.2, room) / far;
              for (let i = 0; i < 3; i++) pos[i] = mix(chest[i], pos[i], k);
              arm = Math.min(1, (k * far) / Math.max(1, Math.hypot(full[0] - chest[0], full[1] - chest[1], full[2] - chest[2])));
            }
          }
          below = dry(sea, t);
        }
        // Held there, and at rest: it does not lean on what holds it and leap when that goes.
        for (let i = 0; i < 3; i++) if (Math.abs(pos[i] - p[i] - off[i].x) > 1e-6) off[i].set(pos[i] - p[i]);
        rig.under = 0;
      } else {
        below = sheetUnder(sea, t);
        wet = below < 0 || (below % 2 === 1 && sheets.length > below + 1);
        // A hollow wave has air under its lip. What counts is the nearest sheet of water, and on which side of it the eye is.
        const over = below + 1 < sheets.length ? sheets[below + 1].y - pos[1] : Infinity;
        const beneath = below < 0 ? Infinity : pos[1] - sheets[below].y;
        const deep = ((wet ? 1 : -1) * Math.min(over, beneath)) / 0.3 + 0.5;
        // Water runs off a lens in a moment, and a splash that is gone in two pictures is none.
        rig.under = ease(rig.under, Math.min(1, Math.max(0, deep)), 25, dt);
      }
      const foot = sheets[Math.max(0, Math.min(sheets.length - 1, below))];
      eye[0] = foot.a;
      eye[1] = foot.b;

      // ---------- which way it looks ----------
      dir[0] = look[0] - pos[0];
      dir[1] = look[1] - pos[1];
      dir[2] = look[2] - pos[2];
      norm(dir);
      // The view has weight and comes after. An upright phone is narrow, and where it goes round him he would be at the edge of it
      // until it has caught up: there it sets out earlier, by half of that.
      const early = (swing / mix(14, 18, cover)) * smooth01(1.3, 0.8, aspect);
      const dx = dir[0];
      dir[0] = dx * Math.cos(early) - dir[2] * Math.sin(early);
      dir[2] = dx * Math.sin(early) + dir[2] * Math.cos(early);
      keep(dir, p, 0.86);
      within(dir, aspect, 0.8);
      for (let i = 0; i < 3; i++) {
        if (snap || leapt) aim[i].set(dir[i]);
        else aim[i].to(dir[i], mix(14, 18, cover), dt);
        forward[i] = aim[i].x;
      }
      norm(forward);
      // And however it comes after: that may not cost him his place in it.
      within(forward, aspect, 0.95);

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
        round += wrap(Math.atan2(ISLAND[1] - p[2], ISLAND[0] - p[0]) - ahead - round);
        const to = ahead + round * (1 - x * x * (3 - 2 * x));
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
        // It is highest over him just before it is there: he stays where he is going to stand in the picture.
        keep(forward, p, mix(0.86, 0.7, Math.min(1, far / 0.1)));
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

/** So long it takes the one camera to become the other, s. */
const OVER = 1.2;
/** So far over the water it already gives way to it, m. */
const SOFT = 0.4;

/**
 * A camera as somebody at `m` sees it, seven numbers: which way it stands
 * from him, how far off along the ground, how high; which way it looks,
 * round and up; its lean; and how wide.
 */
const SEEN = 7;
const ROUND = new Set([0, 3]);

export function createRig(): Rig {
  const sea = createSeaRig();
  const foot = createFollow();
  const pos: V3 = [0, 3, 8];
  const forward: V3 = [0, 0, -1];
  const up: V3 = [0, 1, 0];
  const eye: [number, number] = [0, 0];
  const sheets: Sheet[] = [];
  /** Now, a frame ago, and what the two cameras had between them when the one took over: how much, and how fast it changed. */
  const now = new Float64Array(SEEN);
  const last = new Float64Array(SEEN);
  const gap = new Float64Array(SEEN);
  const pace = new Float64Array(SEEN);
  /** Where it was in the last frame, and in the one before. */
  const one: V3 = [0, 0, 0];
  const two: V3 = [0, 0, 0];
  /** Frames since the last cut. */
  let known = 0;
  let over = 0;
  /** How far it has been lifted out of the water on its way between the two, m, and how fast. */
  let hop = 0;
  let heave = 0;
  let was: Mode | null = null;
  let roll = 0;
  const still = { x: 0, y: 0 };

  const see = (m: V3, yaw: number, pitch: number, lean: number, fov: number): void => {
    const x = pos[0] - m[0];
    const z = pos[2] - m[2];
    now[0] = Math.atan2(x, z);
    now[1] = Math.hypot(x, z);
    now[2] = pos[1] - m[1];
    now[3] = yaw;
    now[4] = pitch;
    now[5] = lean;
    now[6] = fov;
  };
  const apart = (i: number, a: number, b: number): number => (ROUND.has(i) ? wrap(a - b) : a - b);

  const rig: Rig = {
    pos,
    forward,
    up,
    fov: 60,
    under: 0,
    eye,
    yaw: 0,
    fade: 0,
    cut() {
      sea.cut();
      foot.start();
      over = known = 0;
      was = null;
    },
    arrive(seconds) {
      sea.arrive(seconds);
    },
    update(o) {
      const mode: Mode = o.mode === "foot" && o.man ? "foot" : "surf";
      const m: V3 = mode === "foot" && o.man ? o.man.pos : o.p;
      const turned = was !== null && was !== mode;
      if (turned) {
        if (mode === "foot") foot.start({ yaw: last[3], pitch: Math.max(-0.5, Math.min(0.2, last[4])) });
        else sea.cut();
      }
      was = mode;

      if (mode === "foot" && o.man) {
        const f: FollowInput = { man: o.man, solid: o.solid ?? null, look: o.look ?? still, sea: o.sea, time: o.time, dt: o.dt, aspect: o.aspect, calm: o.calm, rumble: o.rumble };
        foot.update(f);
        rig.yaw = foot.yaw;
        rig.fade = foot.fade;
        rig.under = foot.under;
        roll = foot.roll;
        rig.fov = foot.fov;
        for (let i = 0; i < 3; i++) {
          pos[i] = foot.pos[i];
          forward[i] = foot.forward[i];
        }
        eye[0] = foot.eye[0];
        eye[1] = foot.eye[1];
        see(m, foot.gaze, foot.pitch, roll, rig.fov);
        if (turned) begin(m, o.dt);
        if (over > 0) {
          carry(m, o.dt);
          foot.guard(pos, f);
          dry(o, foot.under > 0.5);
        }
        lean();
      } else {
        sea.update(o);
        for (let i = 0; i < 3; i++) {
          pos[i] = sea.pos[i];
          forward[i] = sea.forward[i];
          up[i] = sea.up[i];
        }
        eye[0] = sea.eye[0];
        eye[1] = sea.eye[1];
        rig.fov = sea.fov;
        rig.under = sea.under;
        rig.fade = 0;
        // Its up is leaned by the roll and nothing else: read it back.
        const l = Math.hypot(forward[0], forward[2]) || 1;
        roll = Math.atan2((-up[0] * forward[2] + up[2] * forward[0]) / l, up[1]);
        see(m, Math.atan2(forward[0], forward[2]), Math.asin(Math.max(-1, Math.min(1, forward[1]))), roll, rig.fov);
        if (turned) begin(m, o.dt);
        if (over > 0) {
          carry(m, o.dt);
          dry(o, o.rider.mode === "fall" && !o.calm);
          lean();
        }
        rig.yaw = Math.atan2(forward[0], forward[2]);
      }
      // How it stands to him in this frame, for the next one.
      see(m, Math.atan2(forward[0], forward[2]), Math.asin(Math.max(-1, Math.min(1, forward[1]))), roll, rig.fov);
      for (let i = 0; i < SEEN; i++) {
        if (over <= 0) pace[i] = known > 0 && o.dt > 0 ? apart(i, now[i], last[i]) / o.dt : 0;
        last[i] = now[i];
      }
      for (let i = 0; i < 3; i++) {
        two[i] = known > 0 ? one[i] : pos[i];
        one[i] = pos[i];
      }
      known++;
    },
  };

  /** The other one has gone on for a frame as it went before; so much is between the two now. */
  function begin(m: V3, dt: number): void {
    const x = 2 * one[0] - two[0] - m[0];
    const z = 2 * one[2] - two[2] - m[2];
    last[0] = Math.atan2(x, z) - pace[0] * dt;
    last[1] = Math.hypot(x, z) - pace[1] * dt;
    last[2] = 2 * one[1] - two[1] - m[1] - pace[2] * dt;
    for (let i = 0; i < SEEN; i++) gap[i] = apart(i, last[i], now[i]);
    // Someone who leapt into the water with the camera flying after him does not take that speed along.
    const most = [2, 6, 4, 2, 2, 1, 40];
    for (let i = 0; i < SEEN; i++) pace[i] = Math.max(-most[i], Math.min(most[i], pace[i]));
    over = OVER;
    hop = heave = 0;
  }

  /** What the new one sees, and what is left of the old: it goes as it went, and comes to rest, with no jerk at either end. */
  function carry(m: V3, dt: number): void {
    over = Math.max(0, over - dt);
    const k = 1 - over / OVER;
    const left = 1 - k * k * k * (10 - k * (15 - 6 * k));
    const on = OVER * k * (1 - k * k * (6 - k * (8 - 3 * k)));
    for (let i = 0; i < SEEN; i++) now[i] += gap[i] * left + pace[i] * on;
    const far = Math.max(0.3, now[1]);
    pos[0] = m[0] + Math.sin(now[0]) * far;
    pos[1] = m[1] + now[2];
    pos[2] = m[2] + Math.cos(now[0]) * far;
    const c = Math.cos(now[4]);
    forward[0] = Math.sin(now[3]) * c;
    forward[1] = Math.sin(now[4]);
    forward[2] = Math.cos(now[3]) * c;
    roll = now[5];
    rig.fov = now[6];
  }

  /** On its way from the one to the other it goes over the water, not through it. */
  function dry(o: RigInput, swims: boolean): void {
    if (o.sea.depth(pos[0], pos[2]) < -7) return;
    sheetsAt(o.sea, pos[0], pos[2], o.time, sheets);
    const top = waterAt(sheets, pos[1] + hop);
    eye[0] = top.a;
    eye[1] = top.b;
    if (swims) return;
    // It begins to rise a little before the water is there: then nothing knocks. By the end it stands as the new one does.
    const need = top.y + FOLLOW.water - pos[1];
    const soft = need <= -SOFT ? 0 : need >= SOFT ? need : (need + SOFT) ** 2 / (4 * SOFT);
    const goal = mix(Math.max(0, need), soft, smooth01(0, 0.5, over));
    // And what falls over it lifts it as fast as that falls, not from one frame to the next.
    heave = Math.min(14, Math.max(0, heave) + 90 * o.dt);
    const to = Math.min(goal, hop + heave * o.dt);
    if (o.dt > 0) heave = (to - hop) / o.dt;
    hop = to;
    pos[1] += hop;
    rig.under = 0;
  }

  /** Up is up, leaned by the roll about the line of sight. */
  function lean(): void {
    const l = Math.hypot(forward[0], forward[2]) || 1;
    const s = Math.sin(roll);
    up[0] = (-forward[2] / l) * s;
    up[1] = Math.cos(roll);
    up[2] = (forward[0] / l) * s;
  }

  return rig;
}
