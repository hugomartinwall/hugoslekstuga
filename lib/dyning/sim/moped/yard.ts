/**
 * All the mopeds of the island: where they stand, which one he has
 * borrowed, how he gets on it and off it again, what a jump is worth, and
 * what their owners write about it.
 *
 * A guest of the game (Guest in sim/game-state.ts): it offers itself to the
 * action key, carries him when he sits (Seat in sim/roam.ts), and minds the
 * ones nobody sits on. None is ever lost: one that went into the sea stands
 * where he got on it, and one that was left on the mountain is home again in
 * the morning, if nobody is there to see how it got there.
 */
import { makeTouch } from "../../land/solid";
import { HOME, JUMP_POSTS, jumpPay, jumpWords, MACHINE, MOPEDS, SUNK, WORDS, type MopedId, type Parked } from "../../content/moped";
import type { Move, RideEvent, Steps, V3, WalkPose } from "../../types";
import type { Guest, Ways } from "../game-state";
import type { Offer } from "../life/here";
import type { Off, Seat } from "../roam";
import { createNear } from "../walk/near";
import { createMoped, handsOn, onIt, type Moped, type MopedEvent, type MopedHands, type MopedPose } from "./moped";

/** One of them, for whoever draws it and for the ear. */
export type MopedSeen = {
  readonly id: MopedId;
  readonly tint: string;
  readonly p: V3;
  readonly yaw: number;
  /** He sits on it, and it runs. */
  readonly runs: boolean;
  /** A board hangs in its rack. */
  readonly loaded: boolean;
  /** As it is between the last two steps, 0..1. The same object every time. */
  look(k: number): MopedPose;
};

export type Mopeds = Guest & {
  readonly all: readonly MopedSeen[];
  /** The one he sits on. */
  readonly his: MopedSeen | null;
  /** How far between the last two steps the picture is, 0..1; and the highest thing at x, z that is not over h: for the light on the road. */
  between(): number;
  floor(x: number, z: number, h: number): number;
  /** Stands one of them somewhere, for the tests and for the bench. */
  put(id: MopedId, p: V3, yaw: number): void;
  /** Until somebody draws them there is none: nobody borrows, or walks into, what cannot be seen. The picture says when (render/moped.ts). */
  drawn: boolean;
};

const YARD = {
  /** From here he reaches it, m. */
  reach: 1.9,
  wide: 1.65,
  /** Slower than this he steps off, m/s. */
  slow: 1.7,
  /** So near its place it is back, m, and only when it has been this far away. */
  home: 9,
  out: 45,
  /** Left somewhere for so long, s, and he so far from it, m: its owner has noticed. */
  missed: 100,
  far: 60,
  /** Nobody sees it go home from here, m. */
  unseen: 130,
  /** After so far he has understood how it is driven, m. */
  learned: 260,
  /** From this long on somebody writes about a jump, m. */
  seen: 11,
  /** How hard he comes off it: m/s, for his legs (Walker.trip). */
  trip: 15,
  /** He does not walk through one: so far from its line, m, half so long; that much more where the rack is, less when it lies. And how fast he is eased out, m/s. */
  round: { r: 0.43, half: 0.66, rack: 0.17, flat: 0.12, out: 1.5 },
  /** A board that he whistles for keeps so far away from one, and that is for those on the same floor, m. */
  clear: 1.3,
  floor: 1.8,
} as const;

/** With these his feet are on the ground. */
const AFOOT: ReadonlySet<Move> = new Set<Move>(["ground", "land", "roll", "slide", "tumble"]);

/** Beside it, its right side first, where no board hangs: x, z in its own axes. */
const BESIDE = [
  [-0.68, -0.15],
  [-0.68, -0.6],
  [0.86, -0.1],
  [-0.68, 0.45],
  [0.2, -1.35],
  [-0.2, 1.35],
] as const;

const NONE: readonly Offer[] = [];

type One = MopedSeen & {
  at: Parked;
  moped: Moped;
  seat: Seat;
  /** Where he got on it last, which way it stood, and how far it has been from its own place since then. */
  from: V3;
  fromYaw: number;
  away: number;
  /** Since he left it, s, and what its owner knows. */
  left: number;
  news: "home" | "out" | "missing";
  /** He gets on from this side, and wants off. */
  side: -1 | 1;
  wants: boolean;
  /** The stick has been let go of since then: pushed again, he has changed his mind. */
  eased: boolean;
  turn: number;
};

/** `drawn: false`: their picture is still on its way (see `Mopeds.drawn`). */
export function createMopeds(w: Ways, o: { drawn?: boolean } = {}): Mopeds {
  let drawn = o.drawn ?? true;
  const near = createNear(w.solid);
  const touch = makeTouch();
  const stood: Moped[] = [];
  const world = { solid: w.solid, water: w.water, others: stood };
  const hands: MopedHands = { steer: 0, gas: 0, brake: 0, hard: false };
  /** What happened outside a step: told in the next one. */
  let late: MopedEvent[] = [];
  /** This step's own, before they are passed on. */
  const mine: MopedEvent[] = [];
  let his: One | null = null;
  /** The one he sat on last. */
  let had: One | null = null;
  let driven = 0;
  let hour = w.day();
  let words = 0;

  const flat = (a: Readonly<V3>, b: Readonly<V3>): number => Math.hypot(a[0] - b[0], a[2] - b[2]);

  /** A place for his feet beside it: level with it, nothing in the way, and nothing between. */
  function beside(m: Moped): Off {
    const s = Math.sin(m.yaw);
    const c = Math.cos(m.yaw);
    near.refresh(m.p);
    for (const [x, z] of BESIDE) {
      const px = m.p[0] + x * c + z * s;
      const pz = m.p[2] - x * s + z * c;
      const h = near.height(px, m.p[1], pz, 0.16, 0.5, 0.6);
      if (!Number.isFinite(h) || !near.fits(px, h, pz, 1.7)) continue;
      if (!near.open(m.p[0], m.p[1] + 0.95, m.p[2], px, h + 0.95, pz)) continue;
      return { p: [px, h, pz], yaw: m.yaw };
    }
    // Tighter than that it is nowhere he could have driven to; but he always gets off.
    return { p: [m.p[0], m.p[1] + 0.05, m.p[2]], yaw: m.yaw };
  }

  function make(at: Parked): One {
    const moped = createMoped(world);
    stood.push(moped);
    moped.place(at.p, at.yaw);
    const pose = moped.pose;
    const rack: { p: V3; f: V3; n: V3 } = { p: [0, 0, 0], f: [0, 0, 1], n: [1, 0, 0] };
    const tip: V3 = [0, 0, 0];
    const [bx, by, bz] = MACHINE.board;
    const seat: Seat = {
      p: moped.p,
      v: moped.v,
      get yaw() {
        return moped.yaw;
      },
      step: (h, act, dt, out) => drive(one, h, act, dt, out),
      pose(q) {
        shows(q, pose, one);
      },
      look(k, q) {
        shows(q, moped.look(k), one);
      },
      board() {
        onIt(pose, MACHINE.board, rack.p);
        onIt(pose, [bx, by, bz + 1], tip);
        for (let i = 0; i < 3; i++) rack.f[i] = tip[i] - rack.p[i];
        onIt(pose, [bx + 1, by, bz], tip);
        for (let i = 0; i < 3; i++) rack.n[i] = tip[i] - rack.p[i];
        return rack;
      },
      gone() {
        // The map has taken him somewhere: it stays where it is, and not in the air.
        if (pose.air > 0 || moped.state !== "ride") moped.place(moped.safe, moped.yaw);
        else moped.leave({ push: (e) => late.push(e) });
        lets(one);
      },
    };
    const one: One = {
      id: at.id, tint: at.tint, p: moped.p, look: moped.look, at, moped, seat,
      get yaw() {
        return moped.yaw;
      },
      get runs() {
        return moped.state === "ride";
      },
      get loaded() {
        return w.roam.hangs === seat && w.roam.plank.at === "rack";
      },
      from: [...at.p], fromYaw: at.yaw, away: 0, left: 0, news: "home", side: 1, wants: false, eased: false, turn: 0,
    };
    return one;
  }

  /** How he sits: his seat, his hands on the bars, over with it into the bend. */
  function shows(q: WalkPose, m: MopedPose, one: One): void {
    q.move = "moped";
    q.side = one.side;
    q.turn = one.turn;
    q.slope = Math.tan(Math.max(-1.1, Math.min(1.1, m.pitch)));
    q.shock = m.shock;
    q.speed = Math.abs(m.speed);
    q.look = null;
    const [l, r] = m.hold.hands;
    q.grip = [[l[0], l[1], l[2]], [r[0], r[1], r[2]]];
  }

  const all = MOPEDS.map(make);

  /** Nobody sits on it any more. */
  function lets(one: One): void {
    one.wants = false;
    one.left = 0;
    if (his === one) his = null;
  }

  // ---------------------------------------------------------------- with him on it

  function mount(one: One): void {
    const m = one.moped;
    const x = (w.roam.p[0] - m.p[0]) * Math.cos(m.yaw) - (w.roam.p[2] - m.p[2]) * Math.sin(m.yaw);
    if (!w.roam.sit(one.seat)) return;
    his = had = one;
    one.side = x > 0.12 ? -1 : 1;
    one.wants = false;
    one.turn = 0;
    for (let i = 0; i < 3; i++) one.from[i] = m.p[i];
    one.fromYaw = m.yaw;
    m.mount({ push: (e) => late.push(e) });
    w.hint("moped");
    if (one.news === "home") {
      one.news = "out";
      one.away = 0;
      w.write(WORDS[one.id].who, WORDS[one.id].borrowed);
    } else if (one.news === "missing") one.news = "out";
  }

  function drive(one: One, h: Steps, act: boolean, dt: number, out: RideEvent[]): Off | null {
    const m = one.moped;
    handsOn(h, hands);
    if (act) {
      one.wants = true;
      one.eased = h.y < 0.2;
    }
    if (one.wants) {
      if (h.y < 0.2) one.eased = true;
      else if (one.eased && h.y > 0.5) one.wants = false;
    }
    if (one.wants) {
      // First it has to stand.
      hands.gas = 0;
      hands.brake = m.pose.speed > 0.2 ? 1 : 0;
      hands.hard = false;
    }
    const yaw = m.yaw;
    const x = m.p[0];
    const z = m.p[2];
    mine.length = 0;
    m.step(hands, dt, { push: (e) => mine.push(e) });
    let round = m.yaw - yaw;
    round -= Math.PI * 2 * Math.round(round / (Math.PI * 2));
    one.turn += (round / dt - one.turn) * Math.min(1, 14 * dt);
    one.away = Math.max(one.away, flat(m.p, one.at.p));
    if (driven < YARD.learned) {
      driven += Math.hypot(m.p[0] - x, m.p[2] - z);
      if (driven >= YARD.learned) w.learn("moped");
    }
    let off: Off | null = null;
    for (const e of mine) {
      out.push(e);
      if (e.did === "jump") jumped(e, out);
      else if (e.did === "crash") {
        // Over the handlebars, and his legs do the rest.
        off = { p: [m.p[0], m.p[1] + 0.35, m.p[2]], yaw: m.yaw, v: [...e.v], hard: YARD.trip };
      } else if (e.did === "gone") off = { p: [m.p[0], m.p[1] + 0.3, m.p[2]], yaw: m.yaw, v: [m.v[0] * 0.3, 0.5, m.v[2] * 0.3] };
    }
    if (off) {
      if (m.p[1] < w.solid.ground(m.p[0], m.p[2]) - 2) {
        // Under the world: up again with both of them.
        m.place(one.from, one.fromYaw);
        off = beside(m);
      }
      lets(one);
      return off;
    }
    if (one.wants && Math.abs(m.pose.speed) < YARD.slow && m.pose.air === 0) {
      m.leave(out);
      const to = beside(m);
      parks(one);
      lets(one);
      return to;
    }
    return null;
  }

  function jumped(e: MopedEvent, out: RideEvent[]): void {
    const sum = jumpPay(e.length, e.height);
    if (sum <= 0) return;
    // The same edge once more is not news.
    const share = w.purse.again("jump", `${Math.round(e.pos[0] / 30)},${Math.round(e.pos[2] / 30)}`);
    w.purse.earn(sum * share, `${jumpWords(e.length)}${share < 0.99 ? " Again." : ""}`, out);
    w.purse.stir(0.03 + 0.012 * Math.min(12, e.length - 5), 1, out);
    if (e.length < YARD.seen || share < 0.99) return;
    const q = JUMP_POSTS[words++ % JUMP_POSTS.length];
    w.write(q.who, q.text.replace("{length}", String(Math.round(e.length))));
  }

  /** He has got off it: at home, or somewhere. */
  function parks(one: One): void {
    if (one.news !== "home" && one.away > YARD.out && flat(one.moped.p, one.at.p) < YARD.home) {
      one.news = "home";
      w.write(WORDS[one.id].who, WORDS[one.id].back);
    }
  }

  // ---------------------------------------------------------------- without him

  function alone(one: One, dt: number, out: RideEvent[]): void {
    const m = one.moped;
    if (!m.still) {
      mine.length = 0;
      m.step(REST, dt, { push: (e) => mine.push(e) });
      out.push(...mine);
    }
    const sunk = m.state === "down" && m.pose.wet > 0.9;
    if (sunk || m.p[1] < -20) {
      if (m.still || m.p[1] < -20) {
        m.place(one.from, one.fromYaw);
        const q = SUNK[words++ % SUNK.length];
        w.write(q.who, q.text);
      }
      return;
    }
    if (one.news === "home") return;
    one.left += dt;
    if (one.news === "out" && one.left > YARD.missed && flat(m.p, one.at.p) > YARD.home && flat(w.roam.p, m.p) > YARD.far) {
      one.news = "missing";
      w.write(WORDS[one.id].who, WORDS[one.id].away);
    }
  }

  /** On his feet he goes round one, or over it with a jump. What he wanted into it is taken from him, as a wall takes it. */
  function round(dt: number): void {
    const { man } = w.roam;
    if (!drawn || !man || w.roam.mode !== "foot" || w.roam.seated || w.roam.busy || !AFOOT.has(w.roam.move)) return;
    for (const m of stood) {
      const dx = man.p[0] - m.p[0];
      const dz = man.p[2] - m.p[2];
      if (Math.abs(dx) > 1.5 || Math.abs(dz) > 1.5 || Math.abs(man.p[1] - m.p[1]) > 0.6) continue;
      const s = Math.sin(m.yaw);
      const c = Math.cos(m.yaw);
      const { r, half, rack, flat, out } = YARD.round;
      const along = Math.max(-half, Math.min(half, dx * s + dz * c));
      const need = m.state === "down" ? r - flat : r + (dx * c - dz * s > 0 ? rack : 0);
      let nx = dx - s * along;
      let nz = dz - c * along;
      const d = Math.hypot(nx, nz);
      if (d >= need) continue;
      nx = d > 1e-3 ? nx / d : -c;
      nz = d > 1e-3 ? nz / d : s;
      const by = Math.min(need - d, out * dt);
      const into = Math.min(0, man.v[0] * nx + man.v[2] * nz);
      man.p[0] += nx * (by - into * dt);
      man.p[2] += nz * (by - into * dt);
      man.v[0] -= nx * into;
      man.v[2] -= nz * into;
    }
  }

  function morning(): void {
    for (const one of all) {
      // One that was driven into and lies at its own door is set up again as well.
      if (one === his || one.loaded || (one.moped.state !== "down" && flat(one.moped.p, one.at.p) < YARD.home)) continue;
      if (flat(w.roam.p, one.moped.p) < YARD.unseen || flat(w.roam.p, one.at.p) < YARD.unseen) continue;
      one.moped.place(one.at.p, one.at.yaw);
      if (one.news === "missing") w.write(HOME.who, HOME.text);
      one.news = "home";
    }
  }

  const list: Offer[] = [];
  const offerOf = new Map<One, { get: Offer; lift: Offer }>();
  for (const one of all) {
    const m = one.moped;
    const both = { at: m.p, reach: YARD.reach, wide: YARD.wide };
    offerOf.set(one, {
      get: { id: `moped:${one.id}`, key: "borrow", name: one.at.name, ...both, use: () => mount(one) },
      lift: { id: `moped-up:${one.id}`, key: "lift", name: "", ...both, use: () => w.roam.gesture("pick", 0.7, 0.4, () => m.lift()) },
    });
  }

  return {
    all,
    get his() {
      return his;
    },
    offers(p) {
      list.length = 0;
      if (his || !drawn) return NONE;
      for (const one of all) {
        const q = one.moped.p;
        if (Math.abs(q[0] - p[0]) > 4 || Math.abs(q[2] - p[2]) > 4 || Math.abs(q[1] - p[1]) > 3) continue;
        const o = offerOf.get(one);
        if (o) list.push(one.moped.state === "down" ? o.lift : o.get);
      }
      return list;
    },
    step(dt, out) {
      if (late.length) {
        out.push(...late);
        late = [];
      }
      for (const one of all) if (one !== his) alone(one, dt, out);
      round(dt);
      const day = w.day();
      // Whether he has watched the sun come up or slept through it. A sun put back a little by hand is not a new day.
      const went = turn1(day - hour);
      const until = turn1(DAWN - hour);
      if (until > 0 && until <= went && went < 0.75) morning();
      hour = day;
    },
    // Wherever it lies: it was dark for a moment, and nobody has seen how it got there.
    again(p, yaw) {
      if (!had) return;
      had.moped.place(p, yaw);
      mount(had);
    },
    stands: (q) => drawn && stood.some((m) => flat(q, m.p) < YARD.clear && Math.abs(q[1] - m.p[1]) < YARD.floor),
    between: w.between,
    floor: (x, z, h) => (w.solid.floor(x, h, z, 6, touch) ? touch.p[1] : NaN),
    put(id, p, yaw) {
      const one = all.find((o) => o.id === id);
      if (one && one !== his) one.moped.place(p, yaw);
    },
    get drawn() {
      return drawn;
    },
    set drawn(on) {
      drawn = on;
    },
  };
}

/** Nobody's hands. */
const REST: MopedHands = { steer: 0, gas: 0, brake: 0, hard: false };
/** The hour at which everything is in its place again. */
const DAWN = 0.25;
/** From one hour of the day on to another, 0..1. */
const turn1 = (d: number): number => ((d % 1) + 1) % 1;
