/**
 * The game without its picture: one rider, one sea, the rules around them,
 * and what the screen needs to know about it all.
 *
 * It is stepped with whatever time the browser gives and walks in steps of
 * its own (TUNE.hz), so a slow phone and a fast screen play the same game,
 * and a robot in Node plays it too. What is left over between two steps is
 * how far the picture stands between them: `time` and `look()` belong to
 * that moment, and the sea has to be drawn at the same one, or the board
 * would shiver on it.
 */
import { BREAKS, breakAt } from "../content/breaks";
import type { HintKey } from "../content/copy";
import { FLOATS } from "../content/floats";
import type { Solid } from "../content/places";
import { TUNE } from "../content/tune";
import type { Store } from "../save";
import { makeWater, smooth01, type Sea } from "../sea/sea";
import type { BreakId, Controls, DyningSave, Frame, HudState, RideEvent, RiderPose, V3 } from "../types";
import { fallLength, makeRider, stepRider, type Rider } from "./rider";
import { createScorer, type Scorer } from "./score";
import { cross, norm } from "./surface";
import { createWorldRules, finish, placeRider, type Incoming, type Search, type Start, type WorldRules } from "./world";

export const STATE = {
  /** The most that is caught up in one go, s: a tab that was asleep does not surf on without anybody. */
  maxDt: 0.1,
  /** Where the sea's clock stands when nobody says: a clock at which both he who does nothing and he who only holds forward get a long first ride (scripts/dyning-balance.ts --open). */
  opening: 88,
  opensAt: "langdans" as BreakId,
  /** Into the dark, how long in it, and out again when he is carried somewhere, s. */
  veilUp: 0.3,
  veilDark: 0.15,
  veilDown: 0.55,
  /** Steps of the search for a place to put him down, for each step of the game, a third of a millisecond each: and when there is less than so long left, s, and it is not done. */
  looks: 1,
  looksLate: 5,
  late: 0.25,
  /** In water this shallow, m, and not out of a circle this wide, m, for this long, s: he is carried out. A jet against a beach is not a game. */
  stranded: 6,
  shoal: 0.9,
  astray: 14,
  /** The least and the most a hint stands there, and how long before it says the same again, s. */
  hintLeast: 2.4,
  hintMost: 9,
  hintRest: 24,
} as const;

export type GameState = {
  readonly rider: Rider;
  readonly rules: WorldRules;
  readonly scorer: Scorer;
  readonly sea: Sea;
  /** The sea's clock for the picture, s: between the last two steps. Draw the sea at this. */
  readonly time: number;
  /** The clock of the last whole step, s. */
  readonly simTime: number;
  /** Whole steps taken. */
  readonly ticks: number;
  /** How often he has been put somewhere else. When it changes, nothing may be eased across it: not the camera, not the wake. */
  readonly cuts: number;
  /** What happened in the last `step`. A new list each time there is something in it: it may be kept. */
  readonly events: RideEvent[];
  readonly save: DyningSave;
  step(c: Controls, dt: number): void;
  /** Frame["rider"], for this moment between two steps. */
  look(): Frame["rider"];
  pose(): RiderPose;
  frameWave(): Frame["wave"];
  hud(): HudState;
  /** For the map: where he is, and which way he looks: 0 north, clockwise. */
  here(): { x: number; z: number; heading: number };
  /** Carry him to a break's line-up. With none: back to the one he is at, or was at last. */
  goTo(id: BreakId | null): void;
  /** Something the game can teach has been done outside the water (the map was opened). */
  learn(key: HintKey): void;
};

export type StateOptions = { time?: number; at?: BreakId };

/** What of the rider is drawn between two steps. */
type Still = { p: V3; v: V3; f: V3; n: V3; a: number; b: number; jet: number; spray: number };

const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
const mix3 = (a: V3, b: V3, k: number): V3 => [mix(a[0], b[0], k), mix(a[1], b[1], k), mix(a[2], b[2], k)];
const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));
const clamp1 = (v: number): number => Math.max(-1, Math.min(1, v));

/** Where to listen for a falling lip: round the rider, and further out more thinly. [m, how many] */
const EARS: readonly [number, number][] = [[0, 1], [35, 6], [80, 8], [150, 10], [260, 12], [420, 12]];

export function createGameState(sea: Sea, solids: readonly Solid[], store: Store, opts: StateOptions = {}): GameState {
  const h = 1 / TUNE.hz;
  const start = opts.time ?? STATE.opening;
  const rules = createWorldRules(sea, solids);
  const wait = rules.patience();
  const scorer = createScorer();
  const rider = makeRider();
  const w = makeWater();
  const w1 = makeWater();
  const right: V3 = [1, 0, 0];

  let save = store.readSave();
  for (const i of save.floats) if (i < FLOATS.length) rules.found.add(i);
  for (const id of save.places) rules.seen.add(id);

  let ticks = 0;
  let left = 0;
  let cuts = 0;
  let events: RideEvent[] = [];
  const was: Still = { p: [0, 0, 0], v: [0, 0, 0], f: [0, 0, -1], n: [0, 1, 0], a: 0, b: 0, jet: 0, spray: 0 };
  /** The break he is at, or was at last: what "back to the line-up" means. */
  let home: BreakId = opts.at ?? STATE.opensAt;

  // Being carried: the dark comes, he is put down, it goes.
  let carry: { time: number; search: Search; best: Start | null; done: boolean } | null = null;
  let veil = 0;
  let downAt: [number, number] = [0, 0];
  let stranded = 0;
  const strandedAt: [number, number] = [0, 0];

  const pose: RiderPose = { mode: "ride", modeTime: 0, crouch: 0, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 0, spin: 0, grab: 0, joy: 0, shock: 0 };
  let joyFor = 0;
  let wall: -1 | 0 | 1 = 0;

  const clock = (): number => start + ticks * h;

  /** Remember how he stands: the picture is drawn between this and where the next step takes him. */
  function hold(): void {
    for (let i = 0; i < 3; i++) {
      was.p[i] = rider.p[i];
      was.v[i] = rider.v[i];
      was.f[i] = rider.f[i];
      was.n[i] = rider.n[i];
    }
    was.a = rider.a;
    was.b = rider.b;
    was.jet = rider.jet;
    was.spray = rider.spray;
  }

  /** Begin to carry him, to be put down `wait` seconds from now. The place is looked for on the way there. */
  function lift(to: BreakId | null, wait: number): void {
    const then = clock() + wait;
    carry = { time: wait, best: null, done: false, search: to ? rules.seek(to, then) : rules.seekAfter(downAt[0], downAt[1], then, rider.f[0], rider.f[2]) };
  }

  function putDown(s: Start): void {
    placeRider(rider, sea, s, clock());
    hold();
    rules.moved(rider);
    stranded = 0;
    ahead = null;
    sincePut = 0;
    lookAhead = 0;
    cuts++;
  }

  // ---------------------------------------------------------------- what to teach

  let sincePut = 0;
  let hint: HintKey | null = null;
  let hintFor = 0;
  const said = new Map<HintKey, { at: number; times: number }>();
  const taught = new Set<string>(save.taught);
  /** How long each of these has been going on, s. */
  const been = { steering: 0, jetting: 0, still: 0, handsOn: 0, handsOff: 0, fast: 0, ride: 0, inside: 0 };
  let turned = 0;
  let sprung = false;
  let ahead: Incoming | null = null;
  let lookAhead = 0;
  let missing = 0;

  function learn(key: HintKey): void {
    if (taught.has(key)) return;
    taught.add(key);
    save = store.learned(key);
    if (hint === key && hintFor > STATE.hintLeast) hint = null;
  }

  /** The things that can be taught now, the most pressing first. */
  function lesson(): HintKey | null {
    const riding = scorer.riding && rider.mode === "ride";
    const can = (k: HintKey, when: boolean): HintKey | null => {
      if (!when || taught.has(k)) return null;
      const s = said.get(k);
      // Said three times and still not done: he knows, and does not want to.
      return !s || (s.times < 3 && clock() - s.at > STATE.hintRest) ? k : null;
    };
    if (rider.mode === "fall" || veil > 0.4) return null;
    if (riding) {
      return (
        can("line", been.ride > 0.4 && been.handsOn > 0.5) ??
        can("carve", been.ride > 5 && turned === 0 && rider.barrel < 0.2) ??
        can("stall", taught.has("carve") && been.ride > 4 && w.K > 0.55 && w.H > 2.4 && w.B < -0.12 && w.B > -0.6 && rider.barrel < 0.1) ??
        can("spring", taught.has("carve") && been.ride > 9 && been.fast > 1 && w.sigma < 1) ??
        can("out", been.ride > 14 && (w.B < -0.62 || w.H < 1.7 || been.ride > 34) && w.sigma > 0)
      );
    }
    return (
      can("steer", sincePut > 1.2 && ticks * h < 60) ??
      can("catch", ahead !== null && ahead.seconds > 2 && ahead.seconds < 9 && sincePut > 9) ??
      can("go", been.still > 4 && rider.onFace < 0.2) ??
      can("back", been.inside > 5) ??
      can("map", save.rides > 0 && scorer.idle > 2 && scorer.idle < 30) ??
      can("spring", been.fast > 5)
    );
  }

  function teach(c: Controls, dt: number, fresh: readonly RideEvent[]): void {
    const r = rider;
    sincePut += dt;
    const steers = Math.abs(c.steer) > 0.35;
    been.steering += steers ? dt : 0;
    been.jetting = c.lean > 0.4 ? been.jetting + dt : Math.max(0, been.jetting - dt);
    been.still = r.mode === "ride" && Math.hypot(r.v[0], r.v[2]) < 7 && r.onFace < 0.2 ? been.still + dt : 0;
    been.fast = r.speed > 9 && r.mode === "ride" ? been.fast + dt : 0;
    been.ride = scorer.riding ? been.ride + dt : 0;
    been.handsOn = scorer.riding && steers ? been.handsOn + dt : been.handsOn * (1 - dt * 0.5);
    been.handsOff = scorer.riding && r.mode === "ride" && !steers ? been.handsOff + dt : 0;
    // Nothing to come, neither the next one nor the one after: he is somewhere a wave does not go.
    been.inside = !scorer.riding && scorer.idle > 3 && !ahead ? been.inside + dt : 0;
    if (!scorer.riding) turned = 0;
    for (const e of fresh) {
      if (e.k === "trick" && /turn|snap|cutback/.test(e.name)) turned++;
      if (e.k === "take-off") sprung = true;
      if (e.k === "wave-on" && sincePut > 12) learn("catch");
      if (e.k === "ride-over" && e.ride.made && e.ride.seconds > 8 && w.sigma < -0.5) learn("out");
    }
    if (been.steering > 0.7) learn("steer");
    if (been.jetting > 1.5) learn("go");
    // Never having had them on is not a thing that was learned: he has to have been told, or to have let go.
    if (been.handsOff > 2.5 && taught.has("steer")) learn("line");
    if (turned >= 3) learn("carve");
    if (sprung) learn("spring");
    if (r.barrelTime > 1.2) learn("stall");

    if (hint) {
      hintFor += dt;
      const s = said.get(hint)!;
      s.at = clock();
      const gone = r.mode === "fall" || veil > 0.4;
      if (gone || hintFor > STATE.hintMost || (hintFor > STATE.hintLeast && (taught.has(hint) || lessonOver(hint)))) hint = null;
      return;
    }
    const next = lesson();
    // A breath between two of them.
    if (!next || clock() - lastHint() < 1.6) return;
    hint = next;
    hintFor = 0;
    said.set(next, { at: clock(), times: (said.get(next)?.times ?? 0) + 1 });
  }

  const lastHint = (): number => {
    let at = -Infinity;
    for (const s of said.values()) at = Math.max(at, s.at);
    return at;
  };

  /** What a hint was about has passed: the wave went by, or the ride ended. */
  function lessonOver(k: HintKey): boolean {
    if (k === "line" || k === "carve" || k === "stall" || k === "out") return !scorer.riding;
    if (k === "catch" || k === "go" || k === "back") return scorer.riding;
    return false;
  }

  // ---------------------------------------------------------------- one step

  function posing(dt: number, fresh: readonly RideEvent[]): void {
    const r = rider;
    for (const e of fresh) {
      if (e.k === "ride-over" && e.ride.made && e.ride.score >= 6) joyFor = 1.7;
      if (e.k === "barrel-out" && e.seconds > 1.2) joyFor = 1.3;
      if (e.k === "fall" || e.k === "take-off") joyFor = 0;
    }
    joyFor = Math.max(0, joyFor - dt);
    cross(r.f, r.n, right);
    // The water is higher on one side than on the other: that is the wall. Under the lip it keeps the side it had.
    if (r.n[1] > 0.1 && Math.abs(right[1]) > 0.2 && (r.onFace > 0.3 || r.barrel > 0.3)) wall = right[1] > 0 ? 1 : -1;
    else if (r.onFace < 0.15 && r.barrel < 0.2) wall = 0;
    // A body leans into a turn as far as the turn is hard: how fast it goes round, times how fast it goes.
    const hard = r.mode === "ride" ? (r.turn * TUNE.turnSlow * r.speed) / 21 : r.turn * 0.4;
    pose.mode = r.mode;
    pose.modeTime = r.modeTime;
    pose.crouch = r.crouch;
    pose.rail = ease(pose.rail, clamp1(hard * 0.8 + r.rail * 0.3), 14, dt);
    pose.turn = ease(pose.turn, clamp1(r.turn * 1.15), 14, dt);
    pose.weight = r.weight;
    pose.pop = r.pop;
    pose.barrel = r.barrel;
    pose.wall = wall;
    pose.wobble = ease(pose.wobble, r.mode === "fall" ? 0 : smooth01(0.85, 0.15, r.balance), 9, dt);
    pose.speed = r.speed;
    pose.spin = r.spin;
    pose.grab = r.grab;
    pose.joy = ease(pose.joy, joyFor > 0 && r.mode === "ride" ? 1 - 0.7 * Math.abs(pose.turn) : 0, joyFor > 0 ? 9 : 5, dt);
    pose.shock = Math.max(-1, Math.min(4, r.shock));
  }

  function tick(c: Controls): void {
    const fresh: RideEvent[] = [];
    const r = rider;
    hold();
    const t = clock();
    stepRider(r, wait(r, c, t, h), sea, t, h, fresh);
    ticks++;
    const now = clock();
    rules.step(r, now, h, scorer.riding, fresh);
    if (!Number.isFinite(r.p[0] + r.p[1] + r.p[2] + r.v[0] + r.v[1] + r.v[2] + r.a + r.b + r.f[0])) {
      // It should not be possible. If it is, the sea is still there and so is he.
      scorer.stop(fresh);
      putDown(rules.placeAt(home, now));
    }
    sea.state(r.a, r.b, now, w);
    const at = breakAt(r.p[0], r.p[2]);
    if (at) home = at;
    scorer.step(r, w, h, at, fresh);

    for (const e of fresh) {
      if (e.k === "fall") {
        downAt = [r.p[0], r.p[2]];
        // Somewhere to come up is looked for while he is under. Unless he was on his way somewhere already.
        if (!carry) lift(null, fallLength(r));
      }
      else if (e.k === "float") save = store.floatFound(e.index);
      else if (e.k === "place" && e.first) save = store.placeSeen(e.id);
      else if (e.k === "ride-over") {
        const kept = store.rideEnded(e.ride);
        e.ride.best = kept.best;
        save = kept.save;
      }
    }

    // ---------- carried ----------
    const nowhere = r.mode === "ride" && !scorer.riding && w.depth + r.p[1] < STATE.shoal && Math.hypot(r.p[0] - strandedAt[0], r.p[2] - strandedAt[1]) < STATE.astray;
    if (nowhere) stranded += h;
    else {
      stranded = 0;
      strandedAt[0] = r.p[0];
      strandedAt[1] = r.p[2];
    }
    if (!carry && stranded > STATE.stranded) lift(home, STATE.veilUp + STATE.veilDark);
    if (carry) {
      carry.time -= h;
      const looks = carry.time < STATE.late ? STATE.looksLate : STATE.looks;
      for (let i = 0; i < looks && !carry.done; i++) {
        const next = carry.search.next();
        carry.best = next.value;
        carry.done = next.done === true;
      }
      veil = Math.max(veil, r.mode === "fall" ? 0.4 * smooth01(0.15, 0.7, r.modeTime) : 0, Math.min(1, 1 - (carry.time - STATE.veilDark) / STATE.veilUp));
      if (carry.time <= 1e-9) {
        scorer.stop(fresh);
        if (r.mode === "fall") fresh.push({ k: "up" });
        putDown(carry.best ?? finish(carry.search));
        carry = null;
      }
    } else veil = Math.max(0, veil - h / STATE.veilDown);

    // Which wave it is, is looked for now and then; how long until it is here is true at every moment. In the air there is no
    // water under him to ask, so it runs on by itself.
    lookAhead -= h;
    if (ahead) ahead.seconds = r.mode === "air" ? ahead.seconds - h : rules.due(r, ahead.k, now);
    if (scorer.riding || r.mode === "fall") ahead = null;
    else if (r.mode === "ride" && (lookAhead <= 0 || (ahead && ahead.seconds <= 0))) {
      lookAhead = 0.25;
      const next = rules.nextWave(r, now);
      // At the edge of where it breaks it is there at one look and not at the next: three in a row without it, and it is gone.
      const lost = ahead !== null && ahead.seconds > 0 && (next === null || next.k > ahead.k);
      missing = lost ? missing + 1 : 0;
      if (!lost || missing > 2) {
        ahead = next;
        missing = 0;
      }
    }
    teach(c, h, fresh);
    posing(h, fresh);
    for (const e of fresh) events.push(e);
  }

  // ---------------------------------------------------------------- what is heard

  let lipFar = 0;
  let lipBig = 0;
  let heard = -Infinity;
  function listen(t: number): void {
    const { p } = rider;
    let loud = 0;
    let far = 600;
    let big = 0;
    for (const [d, n] of EARS) {
      for (let i = 0; i < n; i++) {
        const an = ((i + (d % 3) * 0.3) / n) * Math.PI * 2;
        const x = p[0] + Math.cos(an) * d;
        const z = p[2] + Math.sin(an) * d;
        sea.state(x, z, t, w1);
        if (w1.H < 0.8 || Math.abs(w1.s) > 90) continue;
        // Go to its crest, and see whether it is coming down there.
        const cx = x - w1.nx * w1.s;
        const cz = z - w1.nz * w1.s;
        sea.state(cx, cz, t, w1);
        if (w1.depth < 0.2 || w1.B < -0.05 || w1.B > 4) continue;
        const falls = w1.B < 2.6 ? 1 : 0.55;
        const lean = w1.H * 0.6 * smooth01(-0.05, 1, w1.B);
        const gap = Math.max(1, Math.hypot(cx + w1.nx * lean - p[0], cz + w1.nz * lean - p[2]));
        const loudness = (w1.H * falls) / (8 + gap);
        if (loudness > loud) {
          loud = loudness;
          far = gap;
          big = w1.H * falls;
        }
      }
    }
    // The places listened to are few and the lip runs between them: smooth over the steps, by the clock and not by the frame.
    const k = 1 - Math.exp(-13 * (t - heard));
    lipFar += (far - lipFar) * k;
    lipBig += (big - lipBig) * k;
    heard = t;
  }

  const between = (): number => (ticks === 0 ? 1 : Math.min(1, left / h));

  // He is on the water before anybody looks.
  placeRider(rider, sea, rules.placeAt(home, start), start);
  hold();
  sea.state(rider.a, rider.b, start, w);
  listen(start);

  return {
    rider,
    rules,
    scorer,
    sea,
    get time() {
      return ticks === 0 ? start : clock() - h + between() * h;
    },
    get simTime() {
      return clock();
    },
    get ticks() {
      return ticks;
    },
    get cuts() {
      return cuts;
    },
    get events() {
      return events;
    },
    get save() {
      return save;
    },
    step(c, dt) {
      if (events.length > 0) events = [];
      left += Math.max(0, Math.min(STATE.maxDt, Number.isFinite(dt) ? dt : 0));
      // A hair of slack: ten steps of 1/60 must be twenty of these, whatever the last bit says.
      while (left > h - 1e-7) {
        left = Math.max(0, left - h);
        tick(c);
      }
    },
    look() {
      const k = between();
      const f = norm(mix3(was.f, rider.f, k));
      return {
        pos: mix3(was.p, rider.p, k),
        vel: mix3(was.v, rider.v, k),
        forward: f,
        up: norm(mix3(was.n, rider.n, k)),
        pose: { ...pose },
        rest: [mix(was.a, rider.a, k), mix(was.b, rider.b, k)],
        jet: mix(was.jet, rider.jet, k),
        spray: mix(was.spray, rider.spray, k),
        spraySide: rider.spraySide,
      };
    },
    pose: () => ({ ...pose }),
    frameWave() {
      listen(clock());
      const r = rider;
      return {
        riding: r.mode !== "fall" && (scorer.riding || r.onFace > 0.5),
        H: w.H, B: w.B, K: w.K, sigma: w.sigma, nx: w.nx, nz: w.nz, c: w.c,
        lipDistance: lipFar,
        lipSize: lipBig,
        barrel: r.barrel,
      };
    },
    hud() {
      const { v } = rider;
      return {
        ride: scorer.live(),
        speed: Math.hypot(v[0], v[1], v[2]),
        hint,
        incoming: ahead && ahead.seconds > 0 ? { seconds: ahead.seconds, height: ahead.height } : null,
        floats: { found: rules.found.size, total: FLOATS.length },
        veil,
      };
    },
    here: () => ({ x: rider.p[0], z: rider.p[2], heading: (Math.atan2(rider.f[0], -rider.f[2]) + Math.PI * 2) % (Math.PI * 2) }),
    goTo(id) {
      const to = id ?? breakAt(rider.p[0], rider.p[2]) ?? home;
      if (id) learn("map");
      else learn("back");
      if (!BREAKS.some((b) => b.id === to)) return;
      // Already in the dark: then it is there that he comes out of it.
      const wait = STATE.veilUp + STATE.veilDark;
      lift(to, carry ? Math.min(wait, Math.max(STATE.veilDark, carry.time)) : wait);
    },
    learn,
  };
}
