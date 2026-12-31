/**
 * What each of the nine boards is like, measured one thing at a time: the
 * rider's own step (lib/dyning/sim/rider.ts) with set hands on flat water,
 * and a few straight runs on the waves. A robot that surfs well hides what
 * his board is like, because he makes the best of it; these hide nothing, and
 * they come out the same every time.
 *
 * Used by scripts/dyning-balance.ts --boards (the last table) and by
 * test/dyning/boards.test.ts, which holds every board to what the shop says
 * about it.
 */
import { hunter } from "../../lib/dyning/bots/bots";
import type { Bot } from "../../lib/dyning/bots/see";
import { boardOf } from "../../lib/dyning/content/boards";
import { TUNE } from "../../lib/dyning/content/tune";
import { makeWater, type Sea } from "../../lib/dyning/sea/sea";
import { makeRider, putRider, stepRider, type Rider } from "../../lib/dyning/sim/rider";
import type { BoardId, BreakId, Controls, RideEvent } from "../../lib/dyning/types";

export type Drill = {
  id: string;
  /** What it says in the table, with its unit. */
  name: string;
  /** Whether more of it is better. */
  more: boolean;
  run(sea: Sea, board: BoardId): number;
};

/**
 * The tube hunter of bots.ts, who knows what he stands on. That one leans
 * forward with all he has as soon as he is deep: on Gamla it takes that to
 * keep up with the lip at all, and on a faster board he is out in the sun a
 * second later. This one leans just as much as keeps him where he is, has his
 * eight seconds in there, and goes. On Gamla the two are the same man.
 */
export function patient(): Bot {
  const plain = hunter();
  return {
    name: "hunter",
    hands(s) {
      const c = plain.hands(s);
      const { rider } = s.g;
      if (c.lean < 1 || rider.barrelTime > 8 || rider.roof < 1.2) return c;
      return { ...c, lean: Math.max(-0.5, Math.min(1, (s.w.B - 0.5) * 4)) };
    },
  };
}

const H = 1 / TUNE.hz;
const still: Controls = { steer: 0, lean: 0, crouch: false };
const mean = (v: number[]): number => v.reduce((a, b) => a + b, 0) / Math.max(1, v.length);

/** Out behind the island, where hardly a swell comes by. */
const POND: readonly [number, number] = [0, 1500];

/** Put him on flat water at a speed, let him find his feet, then go on as long as `hands` says something. */
function onFlat(sea: Sea, board: BoardId, speed: number, hands: (r: Rider, s: number) => Controls | null, t0 = 10): Rider {
  const r = makeRider(board);
  putRider(r, sea, POND[0], POND[1], t0, 0, -1, speed);
  const events: RideEvent[] = [];
  for (let i = 0; i < 20 * TUNE.hz; i++) {
    const c = hands(r, i * H);
    if (!c) break;
    stepRider(r, c, sea, t0 + i * H, H, events);
  }
  return r;
}

/** From laying it over at `speed` until it looks another way: how long it takes, how much of the speed is left, and how far it has slid sideways. */
function round(sea: Sea, board: BoardId, speed: number, quarter = Math.PI / 2): { seconds: number; kept: number; slid: number } {
  let from: [number, number] | null = null;
  let seconds = 9;
  let kept = 0;
  let slid = 0;
  onFlat(sea, board, speed, (r, s) => {
    from ??= [r.f[0], r.f[2]];
    slid += Math.abs(r.v[0] * r.f[2] - r.v[2] * r.f[0]) * H;
    const l = Math.hypot(r.f[0], r.f[2]) || 1;
    if ((r.f[0] * from[0] + r.f[2] * from[1]) / l < Math.cos(quarter) || s > 8) {
      seconds = s;
      kept = r.speed / speed;
      return null;
    }
    return { steer: 1, lean: 0, crouch: false };
  });
  return { seconds, kept, slid };
}

/** A full crouch and off, at 12 m/s: how high, and how far round with the stick hard over. */
function spring(sea: Sea, board: BoardId, steer: number): { high: number; round: number } {
  let high = 0;
  let turned = 0;
  let up = false;
  onFlat(sea, board, 12, (r, s) => {
    if (r.mode === "air") {
      up = true;
      high = Math.max(high, r.p[1]);
      turned = Math.max(turned, Math.abs(r.spin));
      return { steer, lean: 0, crouch: false };
    }
    if (up || s > 4) return null;
    return { steer: 0, lean: 0, crouch: s < 0.9 };
  });
  return { high, round: (turned * 180) / Math.PI };
}

/** The place on a wave of a break, at rest, where it has broken so far (`B`) and is as big as it gets; `sigma`: where on the wave. */
function onWave(sea: Sea, spot: readonly [number, number], t: number, B: number, sigma: number, reach = 224): { a: number; b: number; H: number; nx: number; nz: number } | null {
  const w = makeWater();
  let best: { a: number; b: number; H: number; nx: number; nz: number } | null = null;
  const n = Math.round(reach / 7);
  for (let i = -n; i <= n; i++)
    for (let j = -n; j <= n; j++) {
      const a = spot[0] + i * 7;
      const b = spot[1] + j * 7;
      if (sea.depth(a, b) < 1.5) continue;
      sea.state(a, b, t, w);
      if (Math.abs(w.B - B) > 0.12 || Math.abs(w.sigma - sigma) > 0.6) continue;
      if (!best || w.H > best.H) best = { a, b, H: w.H, nx: w.nx, nz: w.nz };
    }
  if (!best) return null;
  // To the very place on it.
  for (let k = 0; k < 12; k++) {
    sea.state(best.a, best.b, t, w);
    const off = (sigma - w.sigma) * w.W * 0.8;
    best.a += w.nx * off;
    best.b += w.nz * off;
  }
  sea.state(best.a, best.b, t, w);
  return { a: best.a, b: best.b, H: w.H, nx: w.nx, nz: w.nz };
}

export const SPOTS: Readonly<Record<BreakId, readonly [number, number]>> = { plask: [265, 110], langdans: [-560, 230], strupen: [-114, 660], mormor: [620, 1130] };

/** In what is left of a wave once it has all come down, looking at the beach, hands off: how long he stands, and how fast he goes. */
function whiteWater(sea: Sea, board: BoardId, spot: readonly [number, number]): { stood: number; pace: number } {
  const stood: number[] = [];
  const pace: number[] = [];
  for (let k = 0; k < 7; k++) {
    const t0 = 40 + k * 13;
    const at = onWave(sea, spot, t0, 3.2, 1);
    if (!at) continue;
    const r = makeRider(board);
    putRider(r, sea, at.a, at.b, t0, at.nx, at.nz, 3);
    const events: RideEvent[] = [];
    let s = 0;
    let sum = 0;
    let n = 0;
    for (let i = 0; i < 9 * TUNE.hz && r.mode !== "fall"; i++) {
      stepRider(r, still, sea, t0 + i * H, H, events);
      s = i * H;
      if (s > 0.8 && s < 3) {
        sum += r.speed;
        n++;
      }
    }
    stood.push(s);
    pace.push(sum / Math.max(1, n));
  }
  return { stood: mean(stood), pace: mean(pace) };
}

/** Straight along a wave with the weight in front and no hands on the stick, from its shoulder: the fastest he gets, and how far. */
function straight(sea: Sea, board: BoardId, spot: readonly [number, number], lean: number, seconds: number, reach?: number): { top: number; metres: number } {
  const top: number[] = [];
  const metres: number[] = [];
  for (let k = 0; k < 9; k++) {
    const t0 = 40 + k * 10.1;
    const at = onWave(sea, spot, t0, -0.28, 0.55, reach);
    if (!at) continue;
    const r = makeRider(board);
    putRider(r, sea, at.a, at.b, t0, at.nx, at.nz, 7);
    const events: RideEvent[] = [];
    const from = [r.p[0], r.p[2]];
    let fast = 0;
    let far = 0;
    for (let i = 0; i < seconds * TUNE.hz && r.mode !== "fall"; i++) {
      stepRider(r, { steer: 0, lean, crouch: false }, sea, t0 + i * H, H, events);
      if (r.mode === "ride") fast = Math.max(fast, r.speed);
      if (r.onFace > 0.4) far = Math.hypot(r.p[0] - from[0], r.p[2] - from[1]);
    }
    top.push(fast);
    metres.push(far);
  }
  return { top: mean(top), metres: mean(metres) };
}


export const DRILLS: readonly Drill[] = [
  { id: "crawl", name: "comes round at 5 m/s, s", more: false, run: (sea, b) => round(sea, b, 5).seconds },
  { id: "coin", name: "comes round at 12 m/s, s", more: false, run: (sea, b) => round(sea, b, 12).seconds },
  { id: "fast", name: "comes round at 21 m/s, s", more: false, run: (sea, b) => round(sea, b, 21).seconds },
  { id: "drive", name: "speed left after a turn at 14 m/s, %", more: true, run: (sea, b) => 100 * round(sea, b, 14, 2.1).kept },
  { id: "slide", name: "slides in a turn at 14 m/s, m", more: false, run: (sea, b) => round(sea, b, 14).slid },
  { id: "spring", name: "springs, m", more: true, run: (sea, b) => spring(sea, b, 0).high },
  { id: "spin", name: "round in the air, degrees", more: true, run: (sea, b) => spring(sea, b, 1).round },
  {
    id: "glide", name: "glides from 10 m/s to 6, m", more: true,
    run(sea, b) {
      let far = 0;
      onFlat(sea, b, 10, (r) => {
        far = Math.hypot(r.p[0] - POND[0], r.p[2] - POND[1]);
        return r.speed > 6 ? still : null;
      });
      return far;
    },
  },
  {
    id: "jet", name: "the jet gives, m/s", more: true,
    run(sea, b) {
      let top = 0;
      onFlat(sea, b, 5, (r, s) => {
        top = Math.max(top, r.speed);
        return s < 8 ? { steer: 0, lean: 1, crouch: false } : null;
      });
      return top;
    },
  },
  { id: "stands", name: "stands in Mormor's white water, s", more: true, run: (sea, b) => whiteWater(sea, b, SPOTS.mormor).stood },
  { id: "foam", name: "its pace in white water, m/s", more: true, run: (sea, b) => whiteWater(sea, b, SPOTS.langdans).pace },
  { id: "lip", name: "takes a lip on its back, m", more: true, run: (_, b) => boardOf(b).feel.lip },
  { id: "carried", name: "carried at Strupen, m", more: true, run: (sea, b) => straight(sea, b, SPOTS.strupen, 0.3, 30).metres },
  { id: "throat", name: "top speed at Strupen, m/s", more: true, run: (sea, b) => straight(sea, b, SPOTS.strupen, 1, 12).top },
  { id: "brook", name: "top speed at Plask, m/s", more: true, run: (sea, b) => straight(sea, b, SPOTS.plask, 1, 12, 125).top },
  { id: "line", name: "top speed at Langdans, m/s", more: true, run: (sea, b) => straight(sea, b, SPOTS.langdans, 1, 12).top },
  { id: "drop", name: "top speed at Mormor, m/s", more: true, run: (sea, b) => straight(sea, b, SPOTS.mormor, 1, 12).top },
];
