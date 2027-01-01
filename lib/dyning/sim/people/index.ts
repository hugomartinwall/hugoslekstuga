/**
 * The people who live here.
 *
 *   const people = createPeople(land, { ground, solid });
 *   people.step(dt, { day, time, mode, man, speed, yaw, camera, events, stoke, party });   // once a frame, after the state's own step
 *   people.list                    // those near enough to be drawn, nearest first
 *   people.at(spot.id)             // is somebody standing there to be talked to
 *   people.near(p)                 // how many see him there
 *   people.where("Barbro")         // whose mouth it comes from
 *   people.voices                  // what to play this frame
 *
 * Nobody is stored: who sits where is a sum of the place and the clock
 * (places.ts, content/people.ts), so the same hour has the same people. Only
 * the few dozen round him are more than that: they breathe, turn their
 * heads, get out of his way and clap. Whoever is in the picture stays in
 * it: people come and go behind his back, behind a house, or so far off
 * that nobody would notice; or they get up and walk.
 *
 * Pure: no three, no DOM, no clock of its own. Nothing is made while the
 * game runs but when somebody gets up to go.
 */
import { CLOTH, LOOKS, PEOPLE, STROLL, type Busy, type Doing, type Mood, type Wears } from "../../content/people";
import type { Land } from "../../land/format";
import { makeTouch, type Solid } from "../../land/solid";
import { makeWater, type Sea } from "../../sea/sea";
import type { BoardId, Mode, RideEvent, V3 } from "../../types";
import { clamp, code, roll, share, turnOf } from "./chance";
import { laneBy, lanesOf, measure, placesOf, type Place } from "./places";
import { netOf, on, wayThrough, type Way } from "./walks";

export type { Busy, Doing, Mood, Wears } from "../../content/people";

/** The kinds audio/people.ts knows. */
export type VoiceKind = "hey" | "oh" | "mm" | "laugh" | "clap" | "applause" | "cheer";
export type Voice = { p: V3; kind: VoiceKind; who: string };

export type Person = {
  readonly id: string;
  /** What `say` calls him, when he has a name. */
  readonly who: string | null;
  /** Which of the twelve models, 0..11; how he is dressed: as told, or by a number 0..1 (below 0: as the model comes); and how much taller or shorter than it. */
  readonly look: number;
  readonly wears: Wears | null;
  readonly dye: number;
  readonly tall: number;
  /** Where his feet are; or the middle of his seat, the middle of his back. Which way he faces. */
  readonly p: V3;
  readonly yaw: number;
  readonly does: Doing;
  readonly busy: Busy | null;
  /** The seat over the floor under his feet, m, and how far ahead of it they are; what lies before him, how high and how far off (0: nothing). */
  readonly seat: number;
  readonly feet: number;
  readonly desk: number;
  readonly deskAt: number;
  /** Radians: how far he leans back in his chair, or how high his bed holds his shoulders; and how much it slopes to his feet. */
  readonly back: number;
  readonly slope: number;
  /** m/s, and how many metres he has walked: his feet go by that. */
  readonly speed: number;
  readonly stride: number;
  /** How much he looks at `at`, 0..1. */
  readonly heed: number;
  readonly at: V3 | null;
  /** What he shows, and how far through it he is, 0..1. */
  readonly mood: Mood | null;
  readonly k: number;
  /** 0..1: he is saying something. */
  readonly speaks: number;
  /** Seconds since he began what he does; a number of seconds that is his alone, so that no two are in step. */
  readonly since: number;
  readonly own: number;
  /** From the camera, m. */
  readonly far: number;
  /** He sits on this board out at sea: `p` is the deck under him, and this is how the water lies there: which way is up. */
  readonly board: BoardId | null;
  readonly tilt: V3;
  /** Where the ball is: told by one of those who play. And how near it is to this one's hands, 0..1: 1 is now. */
  readonly ball: V3 | null;
  readonly hit: number;
};

export type Now = {
  /** 0..1, and sea time, s. */
  day: number;
  time: number;
  mode: Mode;
  /** His feet, how fast he is, which way he faces. */
  man: V3;
  speed: number;
  yaw: number;
  camera: { p: V3; dir: V3 };
  events: readonly RideEvent[];
  /** How much the island talks about him, 0..5; and whether there is a party. */
  stoke: number;
  party: boolean;
};

export type People = {
  readonly list: readonly Person[];
  readonly voices: readonly Voice[];
  /** At most so many at once. */
  most: number;
  /** Names of those who are somewhere else just now (Pelle, when he races), and the ids of places where something lies: they stay empty. */
  elsewhere: ReadonlySet<string>;
  /** The spot where somebody waits for what he is bringing (the last one, if there are more): he is there, whatever the hour, and no others come for it. */
  awaited: ReadonlySet<string>;
  /** Long things that somebody left about (a moped, his board): whoever is out walking goes round them. One that runs is his, and they make way for him anyway. */
  round: readonly Left[];
  step(dt: number, now: Now): void;
  at(spotId: string): boolean;
  near(p: V3): number;
  /** One of them is there, with all of him or only his toes: nothing else may turn up in that place. */
  stands(q: V3): boolean;
  /** Where that one's mouth is; "" is he who was last spoken to. */
  where(who: string): V3 | null;
  /** How many are up at this hour, on the whole island. */
  awake(day: number): number;
  /** Is somebody at this place at this hour, by the clock alone. */
  due(spotId: string, day: number): boolean;
};

/** Where its middle is, which way it is long, and whether somebody sits on it. */
export type Left = {
  readonly p: V3;
  readonly yaw: number;
  /** It is on its way somewhere, or not there at all just now: nobody has to go round it. */
  readonly runs: boolean;
  /** Half its length and half its breadth, m. Without them it is a moped. */
  readonly half?: number;
  readonly thick?: number;
};

type Writable<T> = { -readonly [K in keyof T]: T[K] };

/** Somebody who is near enough to be somebody. */
type Body = Writable<Person> & {
  n: number;
  soul: number;
  place: Place | null;
  way: Way | null;
  live: boolean;
  aim: V3;
  /** On his way: how far along, which way, how fast he likes to go, and how far to the right of the line. */
  s: number;
  dir: number;
  pace: number;
  side: number;
  sideTo: number;
  halt: number;
  cell: number;
  /** Off his place: going aside, and back. */
  ox: number;
  oz: number;
  tx: number;
  tz: number;
  away: number;
  /** He has seen it from far off and has time. */
  easy: boolean;
  home: V3;
  yaw0: number;
  /** Sitting down and getting up: from here to there, 0..1. */
  from: V3;
  shift: number;
  /** Seconds he goes on looking at him, until he may again, and that he faces him. */
  look1: number;
  rest: number;
  facing: number;
  /** He watches him wherever he is: something is happening. */
  watch: number;
  speech: number;
  greeted: number;
  next: Mood | null;
  nextIn: number;
  nextVoice: VoiceKind | null;
  t: number;
  long: number;
  /** Seen by the camera when that was last asked. */
  seen: boolean;
  ask: number;
  count: number;
  over: number;
  /** So long somebody has been in his way, s. */
  held: number;
};

/** How long each of them takes, s. */
const LONG: Readonly<Record<Mood, number>> = { wave: 1.5, nod: 0.9, clap: 3, cheer: 1.7, point: 1.6, laugh: 2, wince: 1.1, startled: 0.9, shaka: 1.4 };
/** Beyond this from the middle of the picture nobody sees anything: half the picture's corner angle and a little. */
const EDGE = Math.cos((57 * Math.PI) / 180);
const RISE = 0.95;

export function createPeople(land: Land, how: { ground: (x: number, z: number) => number; solid?: Solid | null; /** With it some of them wait for waves. */ sea?: Sea | null; seed?: number }): People {
  const seed = how.seed ?? 7;
  const solid = how.solid ?? null;
  const { ground } = how;
  const sea = how.sea ?? null;
  const places = placesOf(land, seed, sea);
  const lanes = lanesOf(land);
  // The more there is to do somewhere, the more of them walk by.
  const net = netOf(land.walks, (p) => {
    let n = 0;
    for (const q of places) if (Math.abs(q.p[1] - p[1]) < 5 && Math.hypot(q.p[0] - p[0], q.p[2] - p[2]) < 24) n++;
    return clamp(0.3 + n / 12, 0.3, 1.9);
  });
  const answers = new Map<string, number>();
  places.forEach((q, i) => q.talks.forEach((t) => answers.set(t, i)));

  // ---- those who are out walking
  type Stroll = { n: number; way: Way; pace: number; off: number; look0: number };
  const strolls: Stroll[] = [];
  for (let i = 0; i < Math.round(net.many / STROLL.each); i++) {
    const n = code(`walk-${i}`) ^ seed;
    const way = wayThrough(net, n, STROLL.far * (0.6 + 0.8 * roll(n, 3)));
    if (way.long > 12) strolls.push({ n, way, pace: STROLL.speed + (roll(n, 4) - 0.5) * 2 * STROLL.spread, off: roll(n, 5), look0: roll(n, 6) });
  }
  const souls = places.length + strolls.length;
  /** Who of the twelve a place's neighbours are, where that is settled (they have a name, or they make the music): nobody else beside them looks like that. */
  const taken = new Int32Array(souls);
  const named = places.filter((q) => q.look >= 0);
  places.forEach((q, i) => {
    for (const o of named) if (o !== q && Math.hypot(o.p[0] - q.p[0], o.p[2] - q.p[2]) < PEOPLE.apart + 1.5) taken[i] |= 1 << o.look;
  });

  /** Who is near: he, by the number of his soul. */
  const here: (Body | null)[] = new Array<Body | null>(souls).fill(null);
  /** Until when a soul does not come back, in `clock`. */
  const gone = new Float64Array(souls);
  const pool: Body[] = [];
  const active: Body[] = [];
  const list: Person[] = [];
  const voices: Voice[] = [];
  const spare: Voice[] = [];
  const touch = makeTouch();
  const v0: V3 = [0, 0, 0];
  const v1: V3 = [0, 0, 0];
  const v2: V3 = [0, 0, 0];
  const dir: V3 = [0, 0, 0];
  const eye: V3 = [0, 0, 0];
  const look: V3 = [0, 0, 1];
  const him: V3 = [0, 0, 0];
  const was: V3 = [NaN, 0, 0];
  let vx = 0;
  let vz = 0;
  let quick = 0;
  let most: number = PEOPLE.most;
  let clock = 0;
  let turn = 0;
  let first = true;
  let running = -1;
  let last: Body | null = null;
  let arrive = 0;
  /** He has just come out of a door or off the map: somebody near him says hello. */
  let hello = 0;
  let now: Now | null = null;
  let elsewhere: ReadonlySet<string> = new Set();
  let awaited: ReadonlySet<string> = new Set();
  /** The number of that place, or -1. */
  let waits = -1;
  let round: readonly Left[] = [];

  const w0 = makeWater();
  const w1 = makeWater();
  const makeBody = (): Body => ({
    board: null, tilt: [0, 1, 0], ball: null, hit: 0, id: "", who: null, look: 0, wears: null, dye: 0, tall: 1, p: [0, 0, 0], yaw: 0, does: "stand", busy: null, seat: 0, feet: 0.42, desk: 0, deskAt: 0, back: 0, slope: 0, speed: 0, stride: 0,
    heed: 0, at: null, mood: null, k: 0, speaks: 0, since: 0, own: 0, far: 0,
    n: 0, soul: -1, place: null, way: null, live: false, aim: [0, 0, 0], s: 0, dir: 1, pace: 1, side: 0, sideTo: 0, halt: 0, cell: 0, ox: 0, oz: 0, tx: 0, tz: 0, away: 0, easy: false, home: [0, 0, 0], yaw0: 0,
    from: [0, 0, 0], shift: 1, look1: 0, rest: 0, facing: 0, watch: 0, speech: 0, greeted: 0, next: null, nextIn: 0, nextVoice: null, t: 0, long: 1, seen: false, ask: 0, count: 0, over: 0, held: 0,
  });
  /** Chance that is his: each time he asks another number, and in every run the same ones. */
  const luck = (b: Body): number => roll(b.n, 1000 + b.count++);

  function say(b: Body, kind: VoiceKind): void {
    if (voices.length > 5) return;
    const v = spare.pop() ?? { p: [0, 0, 0] as V3, kind, who: "" };
    mouthOf(b, v.p);
    v.kind = kind;
    v.who = b.who ?? b.id;
    voices.push(v);
  }
  function mouthOf(b: Body, out: V3): V3 {
    const tall = LOOKS[b.look].tall * b.tall;
    out[0] = b.p[0];
    out[1] = b.p[1] + (b.does === "sit" || b.does === "edge" || b.does === "straddle" ? tall * 0.42 : b.does === "lie" ? 0.2 : tall * 0.9);
    out[2] = b.p[2];
    return out;
  }

  // ------------------------------------------------------------- the clock

  const slotOf = (off: number, day: number): number => Math.floor(day * PEOPLE.turns + off);
  /** Is anybody up at this place at this hour. Those who belong together are asked as one. */
  function up(i: number, day: number, party: boolean): boolean {
    if (i >= places.length) {
      const w = strolls[i - places.length];
      const slot = slotOf(w.off, day);
      return roll(w.n, slot % PEOPLE.turns, 9) < share(STROLL.hours, (slot + 0.5 - w.off) / PEOPLE.turns);
    }
    const q = places[i];
    if (q.known && !q.ok) return false;
    if (i === waits) return true;
    if (elsewhere.has(q.id)) return false;
    if (q.party) return party;
    if (q.who) return !elsewhere.has(q.who) && share(q.way.hours, day) > 0.5;
    if (party && q.way.busy === null && /^(dans-|elden)/.test(q.id)) return true;
    const lead = q.team >= 0 ? places[q.team] : q.pair >= 0 && q.pair < i ? places[q.pair] : q;
    if (lead.who) return share(lead.way.hours, day) > 0.5 && roll(q.n, slotOf(q.off, day) % PEOPLE.turns) < 0.5;
    const slot = slotOf(q.off, day);
    const s = share(lead.way.hours, (slot + 0.5 - q.off) / PEOPLE.turns);
    if (roll(lead.n, slot % PEOPLE.turns) >= s) return false;
    // He who sits with somebody is there more often than not.
    return q === lead || q.team >= 0 || roll(q.n, slot % PEOPLE.turns, 2) < 0.4 + s;
  }

  /** Where a soul is by the clock alone. */
  function stand(i: number, time: number, out: V3): V3 {
    if (i < places.length) {
      const { p } = places[i];
      out[0] = p[0];
      out[1] = p[1];
      out[2] = p[2];
      return out;
    }
    const w = strolls[i - places.length];
    const s = (time * w.pace + w.look0 * 2 * w.way.long) % (2 * w.way.long);
    return on(w.way, s < w.way.long ? s : 2 * w.way.long - s, out);
  }

  // ------------------------------------------------------------- what the camera sees

  /** Whether anybody would see him there now. */
  function seen(x: number, y: number, z: number): boolean {
    const dx = x - eye[0];
    const dy = y + 1 - eye[1];
    const dz = z - eye[2];
    const d = Math.hypot(dx, dy, dz);
    if (d > PEOPLE.hidden) return false;
    if (d > 2.5 && dx * look[0] + dy * look[1] + dz * look[2] < EDGE * d) return false;
    if (!solid || d < 1) return true;
    // Behind a house: neither his head nor his belt.
    for (const h of HEIGHTS) {
      dir[0] = dx / d;
      dir[1] = (y + h - eye[1]) / d;
      dir[2] = dz / d;
      const l = Math.hypot(dir[0], dir[1], dir[2]);
      for (let c = 0; c < 3; c++) dir[c] /= l;
      if (!solid.ray(eye, dir, d * l - 0.35, touch)) return true;
    }
    return false;
  }

  // ------------------------------------------------------------- coming and going

  function fits(l: number, x: number, z: number, but: Body | null, near: number): boolean {
    for (const b of active) if (b !== but && b.look === l && (b.p[0] - x) * (b.p[0] - x) + (b.p[2] - z) * (b.p[2] - z) < near * near) return false;
    return true;
  }
  /** One of those who may, and whom nobody near by looks like. */
  function choose(looks: readonly number[], n: number, slot: number, x: number, z: number, not: number, near: number): number {
    const from = Math.floor(roll(n, slot, 3) * looks.length);
    for (let i = 0; i < looks.length; i++) {
      const l = looks[(from + i) % looks.length];
      if (!(not & (1 << l)) && fits(l, x, z, null, near)) return l;
    }
    return -1;
  }

  function leave(b: Body, wait: number): void {
    b.live = false;
    here[b.soul] = null;
    gone[b.soul] = clock + wait;
    active.splice(active.indexOf(b), 1);
    pool.push(b);
    if (last === b) last = null;
  }

  /** Somebody comes to life where he is by the clock. False when he cannot. */
  function come(i: number, now: Now): boolean {
    const q = i < places.length ? places[i] : null;
    if (q && !q.known) {
      measure(q, solid, ground, lanes);
      if (!q.ok) return false;
    }
    stand(i, now.time, v0);
    const w = q ? null : strolls[i - places.length];
    const n = q ? q.n : (w as Stroll).n;
    const slot = slotOf(q ? q.off : (w as Stroll).off, now.day) % PEOPLE.turns;
    // At the party all of them are there, and some twice, in other clothes.
    const near = q?.party || (now.party && q !== null && /^(elden|dans-)/.test(q.id)) ? 3.2 : PEOPLE.apart;
    let l = q ? q.look : -1;
    if (l < 0) {
      l = choose(q ? q.way.looks : STROLL.looks, n, slot, v0[0], v0[2], taken[i], near);
      // All who bathe are here already: then it is somebody else who has been asked to wait.
      if (l < 0 && i === waits) l = choose(STROLL.looks, n, slot, v0[0], v0[2], taken[i], near);
    } else if (!fits(l, v0[0], v0[2], null, PEOPLE.apart)) {
      // His place, his face: whoever looks like him goes, if nobody sees it.
      for (const b of active) if (b.look === l && Math.hypot(b.p[0] - v0[0], b.p[2] - v0[2]) < PEOPLE.apart && (first || !seen(b.p[0], b.p[1], b.p[2]))) return leave(b, 20), false;
      return false;
    }
    if (l < 0) return false;
    const b = pool.pop() ?? makeBody();
    const { p, home, aim, from } = b;
    Object.assign(b, BLANK);
    b.p = p;
    b.home = home;
    b.aim = aim;
    b.from = from;
    b.n = (n ^ Math.imul(slot + 1, 0x9e3779b1)) | 0;
    b.soul = i;
    b.live = true;
    b.look = l;
    b.place = q;
    b.id = q ? q.id : `walk-${i - places.length}`;
    b.who = q?.who ?? null;
    b.wears = q?.wears ?? null;
    b.dye = q?.who ? -1 : roll(b.n, 21) * 0.999;
    b.tall = q?.who ? 1 : 0.97 + 0.06 * roll(b.n, 22);
    b.own = roll(b.n, 23) * 600;
    b.since = 30;
    b.rest = 0.4 + 2 * roll(b.n, 24);
    for (let c = 0; c < 3; c++) p[c] = home[c] = v0[c];
    if (q) {
      b.yaw = b.yaw0 = q.yaw;
      settle(b, q);
    } else if (w) {
      const s = (now.time * w.pace + w.look0 * 2 * w.way.long) % (2 * w.way.long);
      b.way = w.way;
      b.dir = s < w.way.long ? 1 : -1;
      b.s = s < w.way.long ? s : 2 * w.way.long - s;
      b.pace = w.pace * (LOOKS[l].age > 65 ? 0.78 : LOOKS[l].age < 15 ? 1.12 : 1);
      b.side = b.sideTo = 0.34;
      b.cell = Math.floor(b.s / 40);
      b.does = "walk";
      on(b.way, b.s + b.dir * 0.4, v1);
      b.yaw = b.yaw0 = Math.atan2(v1[0] - p[0], v1[2] - p[2]);
      walk(b, 0);
    }
    here[i] = b;
    active.push(b);
    return true;
  }
  /** What his place makes of him. */
  function settle(b: Body, q: Place): void {
    b.does = q.does;
    b.busy = q.way.busy;
    b.seat = q.seat;
    b.feet = q.feet;
    b.desk = q.desk;
    b.deskAt = q.deskAt;
    b.back = q.back;
    b.slope = q.slope;
    b.speed = 0;
    b.board = q.board;
    if (q.board && sea) float(b, q, sea, 0, now as Now, 999);
  }

  /** His time is up and he is in the picture: he gets up and goes, if there is a way. */
  function rise(b: Body): boolean {
    const q = b.place;
    if (!q || q.who || q.party || q.board || !net.strings.length || b.mood || b.speech > 0) return false;
    const x = q.p[0] + (q.does === "sit" ? Math.sin(q.yaw) * (q.feet + 0.06) : 0);
    const z = q.p[2] + (q.does === "sit" ? Math.cos(q.yaw) * (q.feet + 0.06) : 0);
    const y = q.p[1] - (q.does === "sit" ? q.seat : 0);
    if (q.does === "lie" || q.does === "edge" || (q.does === "sit" && q.desk > 0)) return false;
    const w = joinAt(x, y, z, 9);
    if (!w) return false;
    b.way = w;
    b.place = null;
    b.s = 0;
    b.dir = 1;
    b.pace = STROLL.speed;
    b.side = b.sideTo = 0;
    b.halt = q.does === "sit" ? RISE : 0.2;
    b.cell = 0;
    b.busy = null;
    b.does = "stand";
    b.since = 0;
    b.shift = q.does === "sit" ? 0 : 1;
    for (let c = 0; c < 3; c++) b.from[c] = b.p[c];
    b.from[1] = b.p[1] = y;
    b.home[0] = x;
    b.home[1] = y;
    b.home[2] = z;
    b.seat = b.desk = b.back = b.slope = 0;
    here[b.soul] = null;
    gone[b.soul] = clock + 40;
    // From now on he is nobody's but his own.
    b.soul = places.length + strolls.length;
    return true;
  }
  /** A way from here to the nearest walk and on along it: only when one can go there straight, with a floor all the way. */
  function joinAt(x: number, y: number, z: number, far: number): Way | null {
    let best = far;
    let at = -1;
    let seg = 0;
    net.strings.forEach((s, i) => {
      for (let m = 0; m < s.p.length; m++) {
        const q = s.p[m];
        const d = Math.hypot(q[0] - x, q[2] - z);
        if (d < best && Math.abs(q[1] - y) < 0.5) {
          best = d;
          at = i;
          seg = m;
        }
      }
    });
    if (at < 0) return null;
    const s = net.strings[at];
    const to = s.p[seg];
    if (solid) {
      const d = Math.hypot(to[0] - x, to[2] - z);
      for (const h of [0.35, 1.1]) {
        v0[0] = x;
        v0[1] = y + h;
        v0[2] = z;
        dir[0] = (to[0] - x) / (d || 1);
        dir[1] = (to[1] - y) / (d || 1);
        dir[2] = (to[2] - z) / (d || 1);
        if (d > 0.3 && solid.ray(v0, dir, d, touch)) return null;
      }
      for (let k = 0.5; k < d; k += 0.5) if (!solid.floor(x + dir[0] * k, y + dir[1] * k + 0.3, z + dir[2] * k, 0.65, touch)) return null;
    }
    const pts: number[] = [x, y, z];
    const step = seg < s.p.length / 2 ? 1 : -1;
    for (let m = seg; m >= 0 && m < s.p.length; m += step) pts.push(...s.p[m]);
    const n = pts.length / 3;
    const along = new Float32Array(n);
    for (let i = 1; i < n; i++) along[i] = along[i - 1] + Math.hypot(pts[i * 3] - pts[i * 3 - 3], pts[i * 3 + 1] - pts[i * 3 - 2], pts[i * 3 + 2] - pts[i * 3 - 1]);
    return along[n - 1] > 3 ? { xyz: Float32Array.from(pts), at: along, long: along[n - 1] } : null;
  }

  // ------------------------------------------------------------- on his feet

  function floorAt(x: number, y: number, z: number, want: number): number {
    if (!solid) return want;
    return solid.floor(x, y + 0.55, z, 1.25, touch) ? touch.p[1] : want;
  }

  /** He turns round on the spot: what was the right of his way is the left of it now, and he crosses over when he walks on. */
  function turns(b: Body): void {
    b.dir = -b.dir;
    b.side = -b.side;
    b.sideTo = -b.sideTo;
  }

  function walk(b: Body, dt: number): void {
    const w = b.way as Way;
    // Whoever runs a route has it to himself: people stand back and watch.
    let back = false;
    if (running >= 0 && laneBy(lanes, b.p[0], b.p[1], b.p[2], running, v2) < PEOPLE.clear + 0.5) back = true;
    if (b.halt > 0) b.halt -= dt;
    let go = b.halt > 0 || back ? 0 : b.pace;
    // Not into the back of somebody, nor into him.
    if (go > 0) {
      const fx = Math.sin(b.yaw);
      const fz = Math.cos(b.yaw);
      let want = 0.34;
      for (let i = -1; i < active.length; i++) {
        const o = i < 0 ? null : active[i];
        if (o === b || (o && o.does === "lie")) continue;
        const q = o ? o.p : him;
        const dx = q[0] - b.p[0];
        const dz = q[2] - b.p[2];
        const ahead = dx * fx + dz * fz;
        if (ahead < -0.2 || ahead > 2.4 || Math.abs(q[1] - b.p[1]) > 1.2) continue;
        const right = dx * -fz + dz * fx;
        if (Math.abs(right) > 0.8) continue;
        // Round him on the side where there is more room.
        want = b.side + (right > 0 ? -1 : 1) * (0.85 - Math.abs(right));
        if (ahead < 0.55 && Math.abs(right) < 0.4) go = 0;
      }
      b.sideTo += (clamp(want, -1.1, 1.1) - b.sideTo) * Math.min(1, 3 * dt);
      // There is no getting past him: after a moment he turns round.
      b.held = go > 0 ? 0 : b.held + dt;
      if (b.held > HELD) {
        b.held = 0;
        turns(b);
      }
    }
    // Nobody meets himself: he turns round first, or stands and has a look at something until the other one is gone.
    if (go > 0 && b.seen) {
      for (const o of active) {
        if (o === b || o.look !== b.look) continue;
        const dx = o.p[0] - b.p[0];
        const dz = o.p[2] - b.p[2];
        const d = Math.hypot(dx, dz);
        if (d < PEOPLE.apart + 1.2 && (dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw)) > 0) {
          if (b.over <= 0) {
            turns(b);
            b.halt = 1.2;
            b.over = 6;
          } else go = 0;
          break;
        }
      }
    }
    b.over -= dt;
    // Now and then he stops: for the sea, for the telephone.
    const cell = Math.floor(b.s / 40);
    if (cell !== b.cell) {
      b.cell = cell;
      const r = roll(b.n, cell, 31);
      if (r < 0.3) {
        b.halt = 4 + 8 * roll(b.n, cell, 32);
        b.busy = r < 0.1 && LOOKS[b.look].age < 60 ? "phone" : r < 0.18 ? "hips" : null;
      }
    }
    if (b.halt <= 0) b.busy = null;
    b.s += b.dir * go * dt;
    if (b.s <= 0 || b.s >= w.long) {
      b.s = clamp(b.s, 0, w.long);
      if (b.halt <= 0) {
        b.halt = 2.5 + 6 * luck(b);
        turns(b);
      }
    }
    b.side += clamp(b.sideTo - b.side, -1.3 * dt, 1.3 * dt);
    // Between a point behind him and one before him: that rounds the corners off.
    on(w, b.s - 0.5, v0);
    on(w, b.s + 0.5, v1);
    let tx = (v1[0] - v0[0]) * b.dir;
    let tz = (v1[2] - v0[2]) * b.dir;
    const l = Math.hypot(tx, tz) || 1;
    tx /= l;
    tz /= l;
    let x = (v0[0] + v1[0]) / 2 - tz * b.side;
    let z = (v0[2] + v1[2]) / 2 + tx * b.side;
    const py = (v0[1] + v1[1]) / 2;
    if (back) {
      // To the side of the line, as far as it takes.
      const ax = b.p[0] - v2[0];
      const az = b.p[2] - v2[2];
      const d = Math.hypot(ax, az) || 1;
      const need = PEOPLE.clear + 0.45 - d;
      if (need > 0 && b.away <= 0) aside(b, (ax / d) * need, (az / d) * need, 1.6);
    }
    x += b.ox;
    z += b.oz;
    if (b.shift < 1) {
      // Up from the seat, over his feet.
      b.shift = Math.min(1, b.shift + dt / RISE);
      const k = b.shift * b.shift * (3 - 2 * b.shift);
      x = b.from[0] + (x - b.from[0]) * k;
      z = b.from[2] + (z - b.from[2]) * k;
    }
    let y = floorAt(x, py, z, py);
    if (Math.abs(y - py) > 0.62) y = py;
    const mx = x - b.p[0];
    const mz = z - b.p[2];
    const moved = Math.hypot(mx, mz);
    if (dt > 0 && moved < 1) {
      b.stride += moved;
      b.speed += (Math.min(moved / dt, 4) - b.speed) * Math.min(1, 9 * dt);
    }
    b.p[0] = x;
    b.p[2] = z;
    b.p[1] = dt > 0 && Math.abs(y - b.p[1]) < 0.7 ? b.p[1] + (y - b.p[1]) * Math.min(1, 12 * dt) : y;
    const to = b.facing > 0 ? Math.atan2(him[0] - x, him[2] - z) : b.halt > 0 && b.halt > 1 && b.away <= 0 ? b.yaw0 : Math.atan2(tx, tz);
    if (b.halt <= 0) b.yaw0 = b.yaw;
    b.yaw += clamp(turnOf(b.yaw, to), -3.4 * dt, 3.4 * dt) * (go > 0 || b.facing > 0 ? 1 : 0.6);
    set(b, b.speed > 0.12 ? "walk" : "stand");
  }

  /** On his board: up and down with every wave, a little to and fro, and round to whoever is riding one. */
  function float(b: Body, q: Place, sea: Sea, dt: number, n: Now, d: number): void {
    const u = q.off * 40;
    const a = q.p[0] + 1.7 * Math.sin(clock * 0.11 + u) + 0.5 * Math.sin(clock * 0.31 + u * 3);
    const c = q.p[2] + 1.7 * Math.sin(clock * 0.087 + u * 1.7);
    sea.at(a, c, n.time, w0);
    const { x, y, z } = w0;
    b.p[0] = x;
    b.p[1] = y + 0.12;
    b.p[2] = z;
    // How the water lies, from a bit of it on either side.
    sea.at(a + 0.7, c, n.time, w1);
    const ax = w1.x - x;
    const ay = w1.y - y;
    const az = w1.z - z;
    sea.at(a, c + 0.7, n.time, w1);
    const bx = w1.x - x;
    const by = w1.y - y;
    const bz = w1.z - z;
    const nx = by * az - bz * ay;
    const ny = bz * ax - bx * az;
    const nz = bx * ay - by * ax;
    const l = Math.hypot(nx, ny, nz) || 1;
    const k = dt > 0 ? Math.min(1, 7 * dt) : 1;
    b.tilt[0] += (nx / l - b.tilt[0]) * k;
    b.tilt[1] += (ny / l - b.tilt[1]) * k;
    b.tilt[2] += (nz / l - b.tilt[2]) * k;
    const rides = n.mode === "surf" && quick > 3.5 && d < 150;
    if (rides) b.look1 = Math.max(b.look1, 1);
    const to = rides || b.facing > 0 ? Math.atan2(him[0] - x, him[2] - z) : q.yaw + 0.5 * Math.sin(clock * 0.07 + u * 2);
    b.yaw += clamp(turnOf(b.yaw, to) * 0.9, -0.6, 0.6) * dt;
  }

  // Those who have a ball. It goes by the sea's clock, so it is where it would be if one had watched all the time.
  type Team = { all: number[]; now: Body[]; ball: V3; on: boolean; beat: number };
  const teams = new Map<number, Team>();
  places.forEach((q, i) => {
    if (q.team < 0) return;
    const t = teams.get(q.team) ?? { all: [], now: [], ball: [0, 0, 0] as V3, on: false, beat: 1 };
    t.all.push(i);
    teams.set(q.team, t);
    // The further apart, the longer it is in the air.
    const { p } = places[q.team];
    t.beat = clamp(0.8 + 0.1 * Math.hypot(q.p[0] - p[0], q.p[2] - p[2]), t.beat, 1.45);
  });
  /** Over the net and back, and not always to the same one. */
  const TURNS = [0, 2, 1, 3, 0, 3, 1, 2] as const;
  const whose = (t: Team, beat: number): Body => t.now[t.now.length === 4 ? TURNS[beat % 8] : beat % t.now.length];
  function play(t: Team, time: number): void {
    t.now.length = 0;
    for (const i of t.all) {
      const b = here[i];
      if (!b) continue;
      b.ball = null;
      b.hit = 0;
      if (b.does === "stand" && b.shift >= 1 && b.speech <= 0 && b.facing <= 0) t.now.push(b);
    }
    t.on = t.now.length > 1;
    if (!t.on) return;
    const beat = Math.floor(time / t.beat);
    const u = time / t.beat - beat;
    const a = whose(t, beat);
    const b = whose(t, beat + 1);
    const ya = a.p[1] + LOOKS[a.look].tall * a.tall * 1.12;
    const yb = b.p[1] + LOOKS[b.look].tall * b.tall * 1.12;
    const xa = a.p[0] + Math.sin(a.yaw) * 0.16;
    const za = a.p[2] + Math.cos(a.yaw) * 0.16;
    t.ball[0] = xa + (b.p[0] + Math.sin(b.yaw) * 0.16 - xa) * u;
    t.ball[1] = ya + (yb - ya) * u + ((9.81 * t.beat * t.beat) / 2) * u * (1 - u);
    t.ball[2] = za + (b.p[2] + Math.cos(b.yaw) * 0.16 - za) * u;
    a.hit = Math.max(0, 1 - (u * t.beat) / 0.3);
    b.hit = Math.max(b.hit, 1 - ((1 - u) * t.beat) / 0.4);
    t.now[0].ball = t.ball;
  }

  function set(b: Body, does: Doing): void {
    if (b.does === does) return;
    b.does = does;
    b.since = 0;
  }

  /** Off to the side, if there is a floor there and no wall before it; else to the other (or not at all). */
  function aside(b: Body, dx: number, dz: number, seconds: number, both = true): boolean {
    for (const s of SIDES) {
      if (s < 0 && !both) break;
      const x = b.p[0] + dx * s;
      const z = b.p[2] + dz * s;
      if (solid) {
        const d = Math.hypot(dx, dz) || 1;
        if (!solid.floor(x, b.p[1] + 0.35, z, 0.7, touch)) continue;
        if (Math.abs(touch.p[1] - b.p[1]) > 0.3) continue;
        v0[0] = b.p[0];
        v0[1] = b.p[1] + 0.9;
        v0[2] = b.p[2];
        dir[0] = (dx * s) / d;
        dir[1] = 0;
        dir[2] = (dz * s) / d;
        if (solid.ray(v0, dir, d + 0.25, touch)) continue;
      }
      b.tx = b.ox + dx * s;
      b.tz = b.oz + dz * s;
      b.away = seconds;
      b.easy = false;
      return true;
    }
    return false;
  }

  /** Round what stands on his way, on the side that is nearer, and back to his line when he is past it. */
  function past(b: Body): void {
    const fx = Math.sin(b.yaw);
    const fz = Math.cos(b.yaw);
    for (const o of round) {
      const dx = o.p[0] - b.p[0];
      const dz = o.p[2] - b.p[2];
      if (o.runs || dx * dx + dz * dz > 14 || Math.abs(o.p[1] - b.p[1]) > 1) continue;
      const long = Math.abs(Math.cos(o.yaw - b.yaw));
      const wide = Math.abs(Math.sin(o.yaw - b.yaw));
      // Whoever stands still only minds what is at his feet.
      const seen = b.halt > 0 ? 0 : LEFT.seen;
      const half = (o.half ?? LEFT.half) + LEFT.shoulder;
      const thick = (o.thick ?? LEFT.thick) + LEFT.shoulder;
      const ahead = dx * fx + dz * fz;
      const reach = half * long + thick * wide;
      if (ahead < -reach || ahead > reach + seen) continue;
      // How far to his right it is, and how far across it reaches.
      const off = dz * fx - dx * fz;
      const need = half * wide + thick * long;
      if (Math.abs(off) >= need) continue;
      const to = off > 0 ? 1 : -1;
      for (const [s, by] of [[to, need - Math.abs(off)], [-to, need + Math.abs(off)]] as const) {
        const go = s * (by + 0.08);
        if (!aside(b, fz * go, -fx * go, 0.7, false)) continue;
        b.easy = true;
        return;
      }
    }
  }

  // ------------------------------------------------------------- what they make of him

  function show(b: Body, mood: Mood, wait: number, voice: VoiceKind | null): void {
    if (b.mood === mood || b.next) return;
    b.next = mood;
    b.nextIn = Math.max(0.01, wait);
    b.nextVoice = voice;
  }

  function live(b: Body, dt: number, n: Now): void {
    b.since += dt;
    const q = b.place;
    const dx = him[0] - b.p[0];
    const dy = him[1] - b.p[1];
    const dz = him[2] - b.p[2];
    const d = Math.hypot(dx, dz);
    const level = dy > -1.6 && dy < 2.2;
    const foot = n.mode === "foot";
    const upright = b.does === "stand" || b.does === "walk" || b.does === "dance";

    // ---- out of his way, in good time. Whoever has gone round something and stops beside it stays there until he walks on
    if (b.away > 0) b.away = Math.max(b.away - dt, b.easy && b.halt > 0 ? LEFT.stays : 0);
    if (foot && level && upright && d < Math.max(9, quick * 1.25) && q?.who !== "Kapten Blom") {
      const v = vx * vx + vz * vz;
      const t = v > 1.4 ? clamp((-dx * vx - dz * vz) / v, 0, PEOPLE.aside.ahead) : 0;
      const cx = dx + vx * t;
      const cz = dz + vz * t;
      const c = Math.hypot(cx, cz);
      // Faster than anybody runs: he sits on a moped, and that has handlebars.
      const need = t > 0 ? PEOPLE.aside.wide + (quick > 7.5 ? 0.25 : 0) : 0.55;
      if (c < need && b.away <= 0.3 && !(q?.way.calm && q.desk > 0)) {
        // Across his path, on the side where he stands already.
        const s = Math.sqrt(v) || 1;
        let ax = t > 0 ? -vz / s : -dx / (d || 1);
        let az = t > 0 ? vx / s : -dz / (d || 1);
        const on1 = -cx * ax - cz * az;
        if (t > 0 && (on1 < 0 || (on1 === 0 && roll(b.n, 41) < 0.5))) {
          ax = -ax;
          az = -az;
        }
        const far = need + 0.12 - Math.abs(t > 0 ? on1 : c);
        const quickly = quick > 4.2;
        if (aside(b, ax * far, az * far, quickly ? 1.5 : 1.1) && quickly) {
          b.look1 = Math.max(b.look1, 1.6);
          if (b.greeted < clock - 2.5) {
            show(b, "startled", 0.02, luck(b) < 0.75 ? "oh" : null);
            b.greeted = clock;
          }
        }
      }
    }
    if (b.way && b.away <= (b.halt > 0 ? 0 : 0.25) && round.length) past(b);
    const back = b.away <= 0 && (d > 1.9 || !level);
    const gx = back ? 0 : b.tx;
    const gz = back ? 0 : b.tz;
    const ex = gx - b.ox;
    const ez = gz - b.oz;
    const e = Math.hypot(ex, ez);
    const pace = back ? 0.85 : b.easy ? 1.05 : PEOPLE.aside.speed;
    const step = Math.min(e, pace * dt);
    const moving = e > 0.02 && (back || b.away > 0);
    if (moving) {
      b.ox += (ex / e) * step;
      b.oz += (ez / e) * step;
    }

    if (b.way) walk(b, dt);
    else if (q?.board && sea) float(b, q, sea, dt, n, d);
    else if (q) {
      // ---- at his place
      if (b.shift < 1) b.shift = Math.min(1, b.shift + dt / RISE);
      const k = b.shift * b.shift * (3 - 2 * b.shift);
      const x = (b.shift < 1 ? b.from[0] + (b.home[0] - b.from[0]) * k : b.home[0]) + b.ox;
      const z = (b.shift < 1 ? b.from[2] + (b.home[2] - b.from[2]) * k : b.home[2]) + b.oz;
      const far = Math.hypot(x - b.p[0], z - b.p[2]);
      b.stride += far;
      b.speed += ((dt > 0 && moving ? step / dt : 0) - b.speed) * Math.min(1, 12 * dt);
      b.p[0] = x;
      b.p[2] = z;
      if (moving && solid) b.p[1] += (floorAt(x, b.home[1], z, b.home[1]) - b.p[1]) * Math.min(1, 14 * dt);
      else if (!moving && Math.hypot(b.ox, b.oz) < 0.03) b.p[1] = b.home[1];
      if (upright) {
        const near = Math.atan2(dx, dz);
        const turned = turnOf(b.yaw0, near);
        let to = b.yaw0;
        if (b.facing > 0) to = near;
        else if (moving && back) to = Math.atan2(ex, ez);
        else if (b.look1 > 0.5 && !q.way.calm && Math.abs(turned) > 1.1 && b.does !== "dance") to = b.yaw0 + clamp(turned, -1.3, 1.3);
        b.yaw += clamp(turnOf(b.yaw, to) * Math.min(1, 7 * dt), -3.2 * dt, 3.2 * dt);
        if (b.speed > 0.3 && back) set(b, "walk");
        else set(b, q.does);
      }
    }

    // ---- his head
    if (b.facing > 0) b.facing -= dt;
    if (b.watch > 0) b.watch -= dt;
    if (b.speech > 0) b.speech -= dt;
    b.rest -= dt;
    const r = PEOPLE.notice.near + PEOPLE.notice.spread * roll(b.n, 51) + (quick > 4 ? PEOPLE.notice.run : 0) + n.stoke * PEOPLE.notice.stoke;
    if (b.look1 > 0) {
      b.look1 -= dt;
      // He is still there: it goes on for a while, and then he has seen him.
      if (d < 2.4 && quick < 0.5 && b.look1 < 0.3 && luck(b) < 0.5) b.look1 += 1.5;
      if (b.look1 <= 0 || d > r * 2) {
        b.look1 = 0;
        b.rest = PEOPLE.heed.rest + (PEOPLE.heed.restMost - PEOPLE.heed.rest) * luck(b);
      }
    } else if (b.rest <= 0 && (foot || q?.board) && d < (q?.board ? 24 : r) && dy > -5 && dy < 7) {
      const front = dx * Math.sin(b.yaw) + dz * Math.cos(b.yaw) > -0.42 * d;
      if (b.does !== "lie" && (front || quick > 4)) {
        b.look1 = PEOPLE.heed.least + (PEOPLE.heed.most - PEOPLE.heed.least) * luck(b);
        greet(b, n, d);
      } else b.rest = 1;
    }
    const mate = q && q.pair >= 0 ? here[q.pair] : null;
    const at = b.look1 > 0 || b.facing > 0 || b.watch > 0 ? 1 : 0;
    let want = 0;
    if (at) {
      want = 1;
      b.aim[0] = him[0];
      b.aim[1] = him[1] + (foot ? 1.6 : 0.8);
      b.aim[2] = him[2];
    } else if (q && q.team >= 0 && teams.get(q.team)?.on) {
      want = 1;
      const { ball } = teams.get(q.team) as Team;
      for (let c = 0; c < 3; c++) b.aim[c] = ball[c];
    } else if (mate && b.does !== "lie") {
      // Two who sit or stand together look at each other more than at anything else; one talks, the other listens.
      const beat = Math.floor((clock + q!.off * 40) / 5.5);
      const mine = roll(Math.min(b.n, mate.n), beat) < 0.5 === b.n < mate.n;
      want = roll(b.n, beat, 1) < 0.72 ? 0.85 : 0;
      mouthOf(mate, b.aim);
      const chatty = q!.way.busy === "talk" || mate.place?.way.busy === "talk" || q!.way.busy === null || q!.way.busy === "cup";
      if (chatty) {
        const talk = mine && roll(b.n, beat, 2) < 0.8;
        b.speaks += ((talk ? 1 : 0) - b.speaks) * Math.min(1, 4 * dt);
        if (q!.way.busy === "talk" || q!.does === "stand") b.busy = talk ? "talk" : "listen";
        if (talk && d < 11 && Math.floor((clock - dt) / 2.6 + q!.off) !== Math.floor(clock / 2.6 + q!.off)) {
          const x = luck(b);
          if (x < 0.32) say(b, x < 0.05 ? "laugh" : "mm");
        }
      }
    }
    b.heed += clamp(want - b.heed, -1.7 * dt, 3 * dt);
    b.at = b.heed > 0.004 ? b.aim : null;
    if (b.speech > 0 || b.facing > 0) {
      b.speaks += ((b.speech > 0 ? 1 : 0) - b.speaks) * Math.min(1, 8 * dt);
      if (b.speech > 0 && upright) b.busy = "talk";
    } else if (!mate || (q && q.team >= 0)) {
      b.speaks = Math.max(0, b.speaks - 3 * dt);
      if (q && b.busy !== q.way.busy && b.does !== "walk") b.busy = q.way.busy === "talk" ? "hips" : q.way.busy;
    }

    // ---- what he shows
    if (b.next) {
      b.nextIn -= dt;
      if (b.nextIn <= 0) {
        b.mood = b.next;
        b.t = 0;
        b.long = LONG[b.next] * (0.9 + 0.25 * luck(b));
        if (b.nextVoice) say(b, b.nextVoice);
        b.next = null;
      }
    }
    if (b.mood) {
      b.t += dt;
      b.k = b.t / b.long;
      if (b.k >= 1) {
        b.mood = null;
        b.k = 0;
      }
    }
  }

  /** The more they talk about him, the more of them say hello. */
  function greet(b: Body, n: Now, d: number): void {
    if (b.greeted > clock - 45 || b.does === "lie" || b.mood || b.next) return;
    const known = b.who ? 0.3 : 0;
    if (luck(b) > 0.05 + known + 0.13 * n.stoke) return;
    b.greeted = clock;
    const x = luck(b);
    const surfer = b.look === 7 || b.look === 8 || b.look === 3;
    show(b, d < 2.5 || x < 0.35 ? "nod" : surfer && x < 0.75 ? "shaka" : "wave", 0.35 + 0.4 * luck(b), luck(b) < 0.55 && d < 9 ? "hey" : null);
  }

  /** The nearest who can see him, and has the hands for it. */
  function welcomeHim(n: Now): void {
    if (n.mode !== "foot") return;
    let near: Body | null = null;
    let best = 17;
    for (const b of active) {
      const d = Math.hypot(b.p[0] - him[0], b.p[2] - him[2]);
      if (d >= best || b.does === "lie" || b.mood || Math.abs(b.p[1] - him[1]) > 4) continue;
      const front = ((him[0] - b.p[0]) * Math.sin(b.yaw) + (him[2] - b.p[2]) * Math.cos(b.yaw)) / (d || 1);
      if (front < -0.3 && !b.way) continue;
      best = d;
      near = b;
    }
    if (!near) return;
    near.look1 = 4.5;
    near.greeted = clock;
    show(near, "wave", 0.35, "hey");
  }

  /** Something happened there. Whoever sees it: does one of these, each a little later than the last. */
  function witness(at: V3, far: number, sea: boolean, moods: readonly (readonly [Mood, number, VoiceKind | null])[], chance: number, watch: number, late = 0.15): void {
    let loud = 0;
    for (const b of active) {
      if (b.does === "lie") continue;
      const d = Math.hypot(b.p[0] - at[0], b.p[2] - at[2]);
      if (d > (sea && b.place?.sea ? PEOPLE.sees.sea : far)) continue;
      if (watch > 0 && luck(b) < 0.9) b.watch = Math.max(b.watch, watch * (0.7 + 0.6 * luck(b)));
      if (luck(b) > chance) continue;
      let x = luck(b);
      for (const [mood, part, voice] of moods) {
        x -= part;
        if (x > 0) continue;
        show(b, mood, late + 0.9 * luck(b) + d * 0.003, voice && loud < 3 && luck(b) < 0.6 ? voice : null);
        if (voice) loud++;
        break;
      }
    }
  }

  function hear(n: Now): void {
    /** He has spoken to somebody just now. Only then are words with no name to them somebody's: else it is a note, or what he makes of it himself. */
    let asked = false;
    for (const e of n.events) {
      switch (e.k) {
        case "use": {
          asked = e.what === "talk";
          if (!asked) break;
          const i = answers.get(e.id);
          const b = i === undefined ? null : here[i];
          last = b;
          if (b) {
            b.facing = 5;
            b.look1 = 5;
            // Two who are one: the other listens.
            const m = b.place && b.place.pair >= 0 && b.who ? here[b.place.pair] : null;
            if (m) m.look1 = 5;
          }
          break;
        }
        case "say": {
          let b: Body | null = null;
          if (e.who) for (const o of active) if (o.who === e.who && (!b || o === last)) b = o;
          b ??= e.who || !asked ? null : last;
          if (!b) break;
          b.speech = clamp(e.seconds, 0.6, 12);
          b.facing = b.speech + 2.4;
          b.look1 = b.facing;
          // From farther off one wants to see who it was.
          if (Math.hypot(b.p[0] - him[0], b.p[2] - him[2]) > 3.5) show(b, "wave", 0.05, null);
          break;
        }
        case "route": {
          const i = lanes.ids.indexOf(e.id);
          if (e.did === "start") running = i;
          else if (e.did === "end" || e.did === "lost" || e.did === "again") running = -1;
          if (e.did === "start") witness(n.man, 16, false, STARTS, 0.25, 2.5);
          else if (e.did === "end" && e.medal) witness(n.man, PEOPLE.sees.land, false, e.medal === "gold" ? GOLD : NICE, e.medal === "gold" ? 0.95 : e.medal === "silver" ? 0.6 : 0.35, 4);
          else if (e.did === "lost") witness(n.man, 14, false, OUCH, 0.25, 1.5);
          break;
        }
        case "plunge":
          if (e.score >= PEOPLE.worth.dive) witness(n.man, PEOPLE.sees.land, false, GOLD, 0.85, 4);
          else if (e.height > 5) witness(n.man, 30, false, OUCH, 0.4, 3);
          break;
        case "trick":
          if (n.mode === "surf") witness(n.man, PEOPLE.sees.land, true, POINTS, e.count > 2 ? 0.3 : 0.12, 5);
          break;
        case "wave-on":
          witness(n.man, PEOPLE.sees.land, true, POINTS, 0.05, 9);
          break;
        case "ride-over":
          if (e.ride.score >= PEOPLE.worth.ride) witness(n.man, PEOPLE.sees.land, true, GOLD, 0.9, 5);
          else if (e.ride.score >= 4) witness(n.man, PEOPLE.sees.land, true, NICE, 0.3, 3);
          break;
        case "fall":
          witness(n.man, PEOPLE.sees.land, true, OUCH, 0.45, 4);
          break;
        case "tumble":
          witness(n.man, 18, false, OUCH, 0.6, 2.5);
          break;
        case "touch-down":
          if (e.hard > 6.5) witness(n.man, 9, false, LANDS, 0.5, 2.2, 0.03);
          break;
        case "board":
          if (e.did === "put") witness(n.man, 7, false, LANDS, 0.35, 1.8, 0.02);
          break;
        default:
      }
    }
  }

  // ------------------------------------------------------------- once a frame

  function step(dt0: number, n: Now): void {
    now = n;
    const dt = Number.isFinite(dt0) ? clamp(dt0, 0, 0.1) : 0;
    clock += dt;
    while (voices.length) spare.push(voices.pop() as Voice);
    const jump = first || Math.hypot(n.camera.p[0] - eye[0], n.camera.p[1] - eye[1], n.camera.p[2] - eye[2]) > 16;
    for (let c = 0; c < 3; c++) {
      eye[c] = n.camera.p[c];
      look[c] = n.camera.dir[c];
      him[c] = n.man[c];
    }
    // How he really moves: his yaw says where he looks.
    const mx = him[0] - was[0];
    const mz = him[2] - was[2];
    if (dt > 0) {
      const ok = Number.isFinite(mx) && Math.hypot(mx, mz) < 22 * dt + 0.2;
      vx += ((ok ? mx / dt : 0) - vx) * Math.min(1, 14 * dt);
      vz += ((ok ? mz / dt : 0) - vz) * Math.min(1, 14 * dt);
    }
    for (let c = 0; c < 3; c++) was[c] = him[c];
    quick = Math.hypot(vx, vz);
    hear(n);

    waits = -1;
    for (const id of awaited) waits = answers.get(id) ?? -1;
    const wide = n.mode === "surf" ? 1.9 : 1;
    const reach = (most < 30 ? 76 : PEOPLE.reach) * wide;
    for (let i = active.length - 1; i >= 0; i--) {
      const b = active[i];
      const far = Math.hypot(b.p[0] - eye[0], b.p[1] - eye[1], b.p[2] - eye[2]);
      b.far = far;
      b.ask -= dt;
      if (jump || b.ask <= 0) {
        b.ask = 0.35 + 0.3 * roll(b.n, 61);
        b.seen = seen(b.p[0], b.p[1], b.p[2]);
        const wake = b.soul >= souls ? false : up(b.soul, n.day, n.party);
        const mine = b.soul === waits ? reach * PEOPLE.waits : reach;
        if (jump && far > mine) {
          leave(b, 0);
          continue;
        }
        if (far > mine + 8 || (!wake && (!b.seen || far > PEOPLE.hidden))) {
          leave(b, 3);
          continue;
        }
        // One who may not be here any longer, in full view: some get up and go.
        if (!wake && b.place && b.shift >= 1 && far < 40 && roll(b.n, Math.floor(clock / 7), 62) < 0.25) rise(b);
        if (!b.seen && b.way && !fits(b.look, b.p[0], b.p[2], b, PEOPLE.apart)) {
          // Nobody sees him: he can as well be somebody else.
          const l = choose(STROLL.looks, b.n, Math.floor(clock), b.p[0], b.p[2], 0, PEOPLE.apart);
          if (l < 0) {
            leave(b, 4);
            continue;
          }
          b.look = l;
        }
      }
    }
    recruit(n, jump, reach);
    if (jump) hello = clock + 1.3;
    if (hello && clock >= hello) {
      hello = 0;
      welcomeHim(n);
    }
    for (const t of teams.values()) play(t, n.time);
    for (const b of active) live(b, dt, n);
    if (clock > arrive) {
      arrive = clock + 3;
      welcome(n);
    }

    // ---- nearest first
    list.length = 0;
    for (const b of active) {
      b.far = Math.hypot(b.p[0] - eye[0], b.p[1] - eye[1], b.p[2] - eye[2]);
      let i = list.length;
      list.push(b);
      while (i > 0 && list[i - 1].far > b.far) {
        list[i] = list[i - 1];
        i--;
      }
      list[i] = b;
    }
    first = false;
  }

  /** Those who ought to be here and are not yet. */
  function recruit(n: Now, jump: boolean, reach: number): void {
    const many = jump ? souls : Math.min(souls, Math.ceil(souls / 7));
    let fresh = 0;
    if (jump) {
      // All at once, and the nearest first.
      const near: { i: number; d: number }[] = [];
      for (let i = 0; i < souls; i++) {
        if (here[i]) continue;
        stand(i, n.time, v0);
        const d = Math.hypot(v0[0] - eye[0], v0[1] - eye[1], v0[2] - eye[2]);
        if (d >= (i === waits ? reach * PEOPLE.waits : reach) || !up(i, n.day, n.party)) continue;
        // Whoever waits for him first; those with a name before all others; those who walk, or everybody would sit; and who is behind the camera last.
        const behind = (v0[0] - eye[0]) * look[0] + (v0[2] - eye[2]) * look[2] < -3;
        near.push({ i, d: i === waits ? 0 : d * (i >= places.length ? 0.6 : places[i].look >= 0 ? 0.4 : 1) * (behind ? 1.4 : 1) });
      }
      near.sort((a, b) => a.d - b.d);
      for (const { i } of near) if (active.length < most) come(i, n);
      return;
    }
    let asked = 0;
    for (let k = 0; k < many && fresh < 2 && asked < 2; k++) {
      const i = turn;
      turn = (turn + 1) % souls;
      if (here[i] || gone[i] > clock) continue;
      stand(i, n.time, v0);
      const x = v0[0];
      const y = v0[1];
      const z = v0[2];
      const d = Math.hypot(x - eye[0], y - eye[1], z - eye[2]);
      if (d > (i === waits ? reach * PEOPLE.waits : reach) || !up(i, n.day, n.party)) continue;
      if (d < PEOPLE.hidden) {
        asked++;
        if (seen(x, y, z)) {
          // In the picture: he is asked again in a while.
          gone[i] = clock + 0.4 + 0.5 * roll(i, Math.floor(clock * 3), 71);
          continue;
        }
      }
      if (active.length >= most) {
        // Somebody nobody looks at makes room, if he is further away than this one, or behind him; for one who waits for him anybody does.
        let worst: Body | null = null;
        let w = i === waits ? 0 : d * (i >= places.length ? 0.8 : places[i].look >= 0 ? 0.6 : 1) + 9;
        for (const b of active) {
          if (b.seen || b.who || b.soul === waits || b.speech > 0 || b.facing > 0) continue;
          const behind = (b.p[0] - eye[0]) * look[0] + (b.p[2] - eye[2]) * look[2] < 0;
          const s = b.far * (behind ? 1.7 : 1);
          if (s > w) {
            w = s;
            worst = b;
          }
        }
        if (!worst) {
          gone[i] = clock + 0.7;
          continue;
        }
        if (seen(worst.p[0], worst.p[1], worst.p[2])) {
          worst.seen = true;
          continue;
        }
        leave(worst, 5);
      }
      if (come(i, n)) fresh++;
      else gone[i] = clock + 4;
    }
  }

  /** A place in the picture whose hour has come, and somebody who walks by: he sits down there. */
  function welcome(n: Now): void {
    for (const b of active) {
      if (!b.way || b.halt > 0 || b.mood || b.far > 50 || !b.seen) continue;
      for (let i = 0; i < places.length; i++) {
        const q = places[i];
        if (here[i] || q.who || q.party || !q.known || !q.ok || q.does === "lie" || q.does === "edge" || q.desk > 0 || gone[i] > clock) continue;
        const x = q.p[0] + (q.does === "sit" ? Math.sin(q.yaw) * (q.feet + 0.06) : 0);
        const z = q.p[2] + (q.does === "sit" ? Math.cos(q.yaw) * (q.feet + 0.06) : 0);
        const y = q.p[1] - (q.does === "sit" ? q.seat : 0);
        const d = Math.hypot(x - b.p[0], z - b.p[2]);
        if (d > 6 || d < 1 || Math.abs(y - b.p[1]) > 0.3 || !up(i, n.day, n.party) || !q.way.looks.includes(b.look) || taken[i] & (1 << b.look)) continue;
        if (!fits(b.look, x, z, b, PEOPLE.apart)) continue;
        if (solid) {
          let clear = true;
          for (const h of [0.35, 1.1]) {
            v0[0] = b.p[0];
            v0[1] = b.p[1] + h;
            v0[2] = b.p[2];
            dir[0] = (x - b.p[0]) / d;
            dir[1] = (y - b.p[1]) / d;
            dir[2] = (z - b.p[2]) / d;
            if (solid.ray(v0, dir, d, touch)) clear = false;
          }
          for (let k = 0.5; k < d && clear; k += 0.5) clear = solid.floor(b.p[0] + dir[0] * k, b.p[1] + 0.3, b.p[2] + dir[2] * k, 0.65, touch);
          if (!clear) continue;
        }
        const long = d;
        b.way = { xyz: Float32Array.from([b.p[0], b.p[1], b.p[2], x, y, z]), at: Float32Array.from([0, long]), long };
        b.s = 0;
        b.dir = 1;
        b.side = b.sideTo = 0;
        b.ox = b.oz = 0;
        goals.push({ b, i });
        return;
      }
    }
  }
  const goals: { b: Body; i: number }[] = [];
  /** Those who have got to the seat they were going to. */
  function sitDown(): void {
    for (let g = goals.length - 1; g >= 0; g--) {
      const { b, i } = goals[g];
      const q = places[i];
      if (!b.live || !b.way || here[i]) {
        goals.splice(g, 1);
        continue;
      }
      if (b.s < b.way.long - 0.05) {
        b.halt = b.held = 0;
        b.dir = 1;
        continue;
      }
      goals.splice(g, 1);
      if (b.soul < souls && here[b.soul] === b) {
        here[b.soul] = null;
        gone[b.soul] = clock + 60;
      }
      b.way = null;
      b.soul = i;
      here[i] = b;
      b.place = q;
      b.n = (q.n ^ Math.imul((slotOf(q.off, now?.day ?? 0) % PEOPLE.turns) + 1, 0x9e3779b1)) | 0;
      for (let c = 0; c < 3; c++) {
        b.from[c] = b.p[c];
        b.home[c] = q.p[c];
      }
      b.shift = q.does === "sit" ? 0 : 1;
      if (q.does === "sit") b.p[1] = q.p[1];
      b.yaw0 = q.yaw;
      b.ox = b.oz = 0;
      settle(b, q);
      b.since = 0;
    }
  }

  return {
    list,
    voices,
    get elsewhere() {
      return elsewhere;
    },
    set elsewhere(v) {
      elsewhere = v;
    },
    get awaited() {
      return awaited;
    },
    set awaited(v) {
      awaited = v;
    },
    get round() {
      return round;
    },
    set round(v) {
      round = v;
    },
    get most() {
      return most;
    },
    set most(v: number) {
      most = Math.max(0, Math.round(v));
      while (active.length > most) leave(active.reduce((a, b) => (b.far > a.far ? b : a)), 5);
    },
    step(dt, n) {
      step(dt, n);
      sitDown();
    },
    at(id) {
      const i = answers.get(id);
      const b = i === undefined ? null : here[i];
      return !!b && b.live && !!b.place && b.shift >= 1;
    },
    near(p) {
      if (!now) return 0;
      const wet = ground(p[0], p[2]) < -0.35 && p[1] < 3;
      let n = 0;
      for (let i = 0; i < souls; i++) {
        stand(i, now.time, v0);
        const d = Math.hypot(v0[0] - p[0], v0[2] - p[2]);
        const far = wet && i < places.length && places[i].sea ? PEOPLE.sees.sea : PEOPLE.sees.land;
        if (d < far && Math.abs(v0[1] - p[1]) < (wet ? 30 : 14) && up(i, now.day, now.party)) n++;
      }
      return n;
    },
    stands(q) {
      for (const b of active) {
        const up = q[1] - b.p[1] + (b.does === "sit" ? b.seat : 0);
        // Whoever lies there is as long as he is tall, and the toes of one who sits are half a metre before him.
        if (up > -0.6 && up < 2 && Math.hypot(q[0] - b.p[0], q[2] - b.p[2]) < (b.does === "lie" ? 1.6 : 1.1)) return true;
      }
      return false;
    },
    where(who) {
      let b: Body | null = who ? null : last;
      if (who) for (const o of active) if (o.who === who && (!b || o === last)) b = o;
      return b ? mouthOf(b, [0, 0, 0]) : null;
    },
    awake(day) {
      let n = 0;
      for (let i = 0; i < souls; i++) if (up(i, day, false)) n++;
      return n;
    },
    due: (id, day) => places.some((q, i) => (q.id === id || q.talks.includes(id)) && up(i, day, false)),
  };
}

const HEIGHTS = [1.5, 0.8] as const;
const SIDES = [1, -1] as const;
/** So long somebody waits before one he cannot get past, s. */
const HELD = 2;
/** What somebody left on their way: half the length and half the breadth of a moped, the room a shoulder takes, and from how far off they begin to go round it, m. And so much of a step aside, s, is always left to whoever stops beside it. */
const LEFT = { half: 0.9, thick: 0.3, shoulder: 0.45, seen: 1.8, stays: 0.1 } as const;
/** What everybody begins with. */
const BLANK = {
  who: null, wears: null, seat: 0, feet: 0.42, desk: 0, deskAt: 0, back: 0, slope: 0, speed: 0, stride: 0, heed: 0, at: null, mood: null, k: 0, speaks: 0, since: 0, busy: null,
  board: null, ball: null, hit: 0, place: null, way: null, s: 0, dir: 1, pace: 1, side: 0, sideTo: 0, halt: 0, cell: 0, ox: 0, oz: 0, tx: 0, tz: 0, away: 0, easy: false, shift: 1, look1: 0, rest: 0, facing: 0, watch: 0, speech: 0, greeted: -99,
  next: null, nextIn: 0, nextVoice: null, t: 0, long: 1, seen: true, ask: 0, count: 0, over: 0, held: 0,
} as const;

type Shows = readonly (readonly [Mood, number, VoiceKind | null])[];
const GOLD: Shows = [["clap", 0.45, null], ["cheer", 0.3, "cheer"], ["wave", 0.12, "hey"], ["shaka", 0.13, "hey"]];
const NICE: Shows = [["clap", 0.4, "clap"], ["nod", 0.35, "mm"], ["wave", 0.25, "hey"]];
const POINTS: Shows = [["point", 0.8, "oh"], ["wave", 0.2, null]];
const OUCH: Shows = [["wince", 0.6, "oh"], ["laugh", 0.4, "laugh"]];
const LANDS: Shows = [["startled", 0.6, "oh"], ["laugh", 0.15, "laugh"], ["nod", 0.25, null]];
const STARTS: Shows = [["nod", 0.6, null], ["wave", 0.4, "hey"]];
void CLOTH;
