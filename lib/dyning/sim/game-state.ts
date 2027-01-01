/**
 * The game without its picture: one rider, one sea, the island behind it,
 * the rules around them, and what the screen needs to know about it all.
 *
 * He is in one of two modes. On the board everything is as it was before
 * there was any land to stand on, to the last bit: the rider's step, the
 * rules of the water and the judge come first and know nothing of the rest
 * (test/dyning/rules.test.ts holds them to it). On his feet it is
 * sim/roam.ts that carries him, and sim/life/ that knows what there is to
 * do there. Money, stoke and what people write belong to both.
 *
 * It is stepped with whatever time the browser gives and walks in steps of
 * its own (TUNE.hz), so a slow phone and a fast screen play the same game,
 * and a robot in Node plays it too. What is left over between two steps is
 * how far the picture stands between them: `time` and `look()` belong to
 * that moment, and the sea has to be drawn at the same one, or the board
 * would shiver on it.
 */
import { BOARDS, boardOf } from "../content/boards";
import { BREAKS, breakAt, breakById } from "../content/breaks";
import type { Facts, Who } from "../content/feed";
import { FLOATS } from "../content/floats";
import type { Solid as Round } from "../content/places";
import { garmentOf, kr, needed, NEWS, PAY, RESTED, ridePay, STOKE } from "../content/shop";
import { TUNE } from "../content/tune";
import type { Route, Spot } from "../land/format";
import type { Store } from "../save";
import { makeWater, setSize, smooth01, type Sea } from "../sea/sea";
import type { Back, BoardId, BreakId, Controls, DyningSave, Frame, Hands, HudState, Life, Look, LooseBoard, Mode, Page, Post, RideEvent, RiderPose, RideResult, Steps, V3 } from "../types";
import { aboard } from "./afoot";
import type { MakeWalker, Solid } from "./life/contract";
import type { Offer } from "./life/here";
import type { Coin } from "./life/coins";
import { doorOf, postOf, yardOf, type Stand } from "./life/doors";
import { createGossip, type Forecast } from "./life/gossip";
import { createIsland, homeRacks, type Island, type Racked } from "./life/island";
import { createPurse, type Purse } from "./life/purse";
import { createTeacher, overDeep, sees, wantsHands, type Lessons } from "./life/teach";
import type { Ghost } from "./life/track";
import { createRoam, ROAM, type Exit, type Roam } from "./roam";
import { fallLength, makeRider, stepRider, type Rider } from "./rider";
import { createScorer, type Scorer } from "./score";
import { cross, norm } from "./surface";
import { createWalker } from "./walker";
import { createWorldRules, finish, placeRider, WORLD, type Incoming, type Search, type Start, type WorldRules } from "./world";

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
  /** The least and the most a hint stands there to be read, and how long before it says the same again, s. */
  hintLeast: 2.4,
  hintMost: 9,
  hintRest: 24,
  /** And how long it waits for something else to be out of its place, s: after that it has been overtaken by events. */
  hintWait: 12,
  /** The same for what he gets on without: he has read it. */
  hintAgain: 50,
  /** What was offered to him on his board is still what he means by the key, s, when he has glided on meanwhile. */
  read: 0.5,
  /** On a hollow wave: below this state of it, B, the lip is seconds away, and above it he has his hands full. */
  calm: -0.08,
  /** Between two of those that are no key but an invitation (the map, the shop, the town, the water): nobody wants to be asked ashore twice in a minute. */
  inviteRest: 90,
  /** They want a quiet moment: so long after a ride, and no wave that is nearer than this, s. */
  quiet: 1.2,
  soon: 3.4,
  /** A wave that will lift him is told of from so long before it, and until so long before it, s: two lines are to be read, and then to be done. */
  liftFrom: 9,
  liftTo: 4.5,
  /** Held for so long it was meant, s. */
  crouched: 0.25,
  /** What a place is called is said when it can be seen: so long after he was set down there, and after a door has opened on it, s. */
  light: 0.5,
  opens: 1.2,
  /** Until the game says what time it is: 0..1. */
  day: 0.69,
  /** The hour at which everything is new again. */
  dawn: 0.25,
  /** How near a route's post has to be to be told about, m. */
  flag: 14,
  /** Nobody to talk to and nowhere to sleep within this, m: a shore for seals. And higher over the sea than this, m, nobody is washed up. */
  desert: 170,
  washed: 10,
  /** So near the boards on their hooks he is in the shop, m. */
  shop: 25,
  /** Whoever sits on a moped that has stood still for so long, s, may want to be told how he gets off. */
  seatTold: 3,
} as const;

/** Something that has a life of its own on the island and gets on with it by itself: the mopeds, people who want something. */
export type Guest = {
  /** What the action key does with it where he stands, in the words of the island's own things. Asked thirty times a second while he walks. */
  offers?(p: V3): readonly Offer[];
  /** He speaks to whoever stands at this spot (its id; `who` is a name of CHATS or ""): what comes back, or null for what they always say. */
  talk?(spot: string, who: string): string | null;
  /** Every step, at sea as well, last of all: `out` is what has happened in it, to read and to add to. */
  step(dt: number, out: RideEvent[]): void;
  /** He has been put back to the post of a route for wheels: whoever has carried him there carries him again, from here. */
  again?(p: V3, yaw: number): void;
  /** Something of its own stands here: a board that he whistles for does not turn up in it. */
  stands?(q: V3): boolean;
};
/** What a guest may use. */
export type Ways = {
  readonly solid: Solid;
  /** Where he is, `sit(seat)`, what his hands do (`gesture`), where his board is. */
  readonly roam: Roam;
  /** Money and stoke: `earn(sum, word, out)`, `stir`, `cool`, `once`, `again`. */
  readonly purse: Purse;
  /** The height of the sea over a place, now. */
  water(x: number, z: number): number;
  /** The sea's clock, s, and the hour, 0..1. */
  now(): number;
  day(): number;
  /** For the picture: how far it stands between the last two steps, 0..1. */
  between(): number;
  /** Somebody writes this on the phone, in a moment. With `done` it is a promise, and `done` is called when it stands there (life/gossip.ts). */
  write(by: Who, text: string, done?: () => void): void;
  /** A hint of its own, a key of copy.ts: shown when nothing else is, a few times at most, until it is learned. */
  hint(key: string): void;
  learn(key: string): void;
};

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
  /**
   * `view`: which way the camera looks (0 south, growing towards the east), for the stick on land. Without it, and with
   * the board's own hands, he stays on the board: that is how the robots and the benches of the water call it.
   */
  step(hands: Hands, view: number, dt: number): void;
  step(hands: Controls, dt: number): void;

  /** On the board or on his feet. Until there is land he is on the board. */
  readonly mode: Mode;
  /** The island has arrived: from now on he can get off. */
  land(solid: Solid): void;
  readonly solid: Solid | null;
  /** Frame["man"] and Frame["board"], for this moment between two steps. */
  man(): Frame["man"];
  board(): LooseBoard;
  /** His money, his things and his routes. Never written into: another object when anything in it is new. */
  readonly life: Life;
  /** What people write, the newest first. Another list when there is a new one. */
  readonly feed: Post[];
  /** What he has on this moment, with what he is trying on in the shop. Another object when it is something else. */
  readonly outfit: Look;
  /**
   * Put on something he owns, or take it off (null). False when he cannot. The colour of his hair is his own business, and
   * so is how it is cut: there is no barber on the island, so a new cut is paid for here, when he has the money.
   */
  wear(part: keyof Look, id: string | null): boolean;
  /** Ride another of his own boards from now on. False when it is not his. */
  ride(id: BoardId): boolean;
  /** What lies about, and a number that changes when any of it was taken or has come back. */
  readonly coins: readonly Coin[];
  readonly coinsTurn: number;
  /** His best run beside this one, when he is on a route he has done before. */
  readonly ghost: Ghost | null;
  /** His other boards, in the rack at home. */
  readonly racked: readonly Racked[];
  readonly party: boolean;
  /** How much they talk about him, 0..5. */
  readonly stoke: number;
  /** What the prompt is about, in the world: for a mark on it. */
  readonly promptAt: V3 | null;
  /** The next big set at each wave: when the first of the good ones is there, s, and how high it stands up, m. */
  forecast(): Forecast[];
  /** The hour, 0..1. The game writes it before every step. */
  day: number;
  /** The hour he has slept to, for one step: the game moves the sun there. */
  readonly slept: number | null;
  /** How many people see him at a place. The game sets it, when there are any. */
  eyes: (p: V3) => number;
  /** Is somebody standing at this spot (its id), to be talked to? The game sets it, when there are people. Until then nobody is offered a talk with nobody. */
  somebody: (spot: string) => boolean;
  /** Where the picture is taken from, and which way: what is not in it nobody sees come. The game sets it, when there is a picture. Until then it is taken from behind him. */
  camera: { p: V3; dir: V3 } | null;
  /** Write down what has not been yet: when the page is hidden, left or closed. */
  keep(): void;
  /** And when it is seen again: what he has bought and paid in another tab meanwhile is so in this one as well. */
  meet(): void;
  /** Frame["rider"], for this moment between two steps. */
  look(): Frame["rider"];
  pose(): RiderPose;
  frameWave(): Frame["wave"];
  hud(): HudState;
  /** For the map: where he is, and which way he looks: 0 north, clockwise. */
  here(): { x: number; z: number; heading: number };
  /** Carry him to a break's line-up, or to one of two places on land: before his own shack, and before the door of the board shop. With none: back to the wave he is at, or was at last. */
  goTo(id: BreakId | "home" | "shop" | null): void;
  /** Before anybody has come in: let it begin on land, before one of the two doors. No step is taken for it, so nothing has happened yet: it is all told once he is there. */
  begin(id: "home" | "shop"): void;
  /** What of it there was to read in the last picture. The page writes it. Null: nobody looks, and all of it counts as read. */
  page: Page | null;
  /** One key, and what it means where he is: on a route, or just after one, its flag again (`hud().again` says so before); on the board and swimming, `goTo(null)`. On dry feet with nothing behind him, nothing, and false. `way`: only that one of the two, or nothing. */
  back(way?: Back): boolean;
  /** Stand him somewhere on land, on his feet, with the board where it is: for benches. Nothing before there is an island. */
  put(p: V3, yaw: number): void;
  /** Something the game can teach has been done outside the water (the map was opened, the view was turned). */
  learn(key: string): void;
  /** Somebody or something new on the island, made when there is one: at once, or when `land` is called. There can be several. */
  invite(make: (ways: Ways) => Guest): void;
};

export type StateOptions = { time?: number; at?: BreakId; /** Other legs than sim/walker.ts, for a suite. */ walker?: MakeWalker };

/** What of the rider is drawn between two steps. */
type Still = { p: V3; v: V3; f: V3; n: V3; a: number; b: number; jet: number; spray: number };

const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
const mix3 = (a: V3, b: V3, k: number): V3 => [mix(a[0], b[0], k), mix(a[1], b[1], k), mix(a[2], b[2], k)];
const ease = (from: number, to: number, rate: number, dt: number): number => from + (to - from) * (1 - Math.exp(-rate * dt));
const clamp1 = (v: number): number => Math.max(-1, Math.min(1, v));

/** Where to listen for a falling lip: round the rider, and further out more thinly. [m, how many] */
const EARS: readonly [number, number][] = [[0, 1], [35, 6], [80, 8], [150, 10], [260, 12], [420, 12]];

const NONE: readonly never[] = [];

/** The hints that are invitations: where one could go, and not how a thing is done. */
const INVITES: ReadonlySet<string> = new Set(["map", "shop", "ashore", "water"]);
/** And those without which he does not get on: they come as often as he stands there and does not. */
const NEEDS: ReadonlySet<string> = new Set(["steer", "go", "catch", "back", "walk", "water", "whistle", "lost", "moped"]);
/** And what he may be told while the clock of a route runs: only what helps him along it. */
const ALONG: ReadonlySet<string> = new Set(["hands", "walk", "look", "jump", "run", "dive"]);
/** How somebody stands on a board who is not on one. */
const NO_POSE: RiderPose = { mode: "off", modeTime: 0, crouch: 0, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 0, spin: 0, grab: 0, joy: 0, shock: 0 };
/** Hands that do nothing on land. */
const STILL: Steps = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false };
const isSolid = (v: Solid | StateOptions | null): v is Solid => v !== null && typeof (v as Solid).ground === "function";

/** `solid`: the island he can walk on, or null when it has not come yet (`land` brings it). Without it all is water. */
export function createGameState(sea: Sea, solids: readonly Round[], store: Store, solid: Solid | StateOptions | null = null, more: StateOptions = {}): GameState {
  const opts = solid === null || isSolid(solid) ? more : solid;
  const h = 1 / TUNE.hz;
  const start = opts.time ?? STATE.opening;
  const rules = createWorldRules(sea, solids);
  const wait = rules.patience();
  const scorer = createScorer();
  const purse = createPurse(store);
  const rider = makeRider(purse.life.board);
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
  let carry: { time: number; search: Search; best: Start | null; done: boolean; /** Not to a wave: here. */ land: Stand | null; /** To run this once more. */ again: Route | null; /** The wave he picked on the map. */ to: BreakId | null } | null = null;
  let veil = 0;
  let downAt: [number, number] = [0, 0];
  let stranded = 0;
  const strandedAt: [number, number] = [0, 0];

  const pose: RiderPose = { ...NO_POSE, mode: "ride" };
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
    carry = { time: wait, best: null, done: false, search: to ? rules.seek(to, then) : rules.seekAfter(downAt[0], downAt[1], then, rider.f[0], rider.f[2]), land: null, again: null, to: null };
  }

  function putDown(s: Start, fresh: RideEvent[]): void {
    if (roam.mode === "foot") {
      // Carried off the land: his board has come along.
      roam.settle(fresh);
      island?.gone(fresh);
      fresh.push({ k: "board", did: "on" }, { k: "mode", mode: "surf" });
    // He has gone there, and not only come up again where he fell: what he was on before is behind him.
    } else if (leaves()) island?.gone(fresh);
    roam.aboard();
    placeRider(rider, sea, s, clock());
    hold();
    rules.moved(rider, carry?.to ?? null, fresh);
    stranded = 0;
    ahead = null;
    sincePut = 0;
    lookAhead = 0;
    cuts++;
  }

  // ---------------------------------------------------------------- what to teach

  let sincePut = 0;
  let page: Page | null = null;
  let hint: string | null = null;
  /** How long it has stood there to be read, and how long it has waited for its place, s. */
  let hintFor = 0;
  let hintWaits = 0;
  /** Was it thought of on a wave? */
  let hintRode = false;
  /** When there was last one to read. */
  let hintAt = -Infinity;
  const said = new Map<string, { at: number; times: number }>();
  /** When he was last invited somewhere. */
  let asked = -Infinity;
  const taught = new Set<string>(save.taught);
  // An older game took a board's leap over the lip for the key. Who has held it has "crouch" written down as well.
  if (!taught.has("crouch")) taught.delete("spring");
  /** How long each of these has been going on, s. */
  const been = { afloat: 0, steering: 0, jetting: 0, still: 0, handsOn: 0, handsOff: 0, fast: 0, ride: 0, inside: 0, passed: 0, crouched: 0 };
  let turned = 0;
  let ahead: Incoming | null = null;
  let lookAhead = 0;
  let missing = 0;
  /** Would the wave that comes lift him (`rules.lifts`)? Asked again and again while it comes, for he moves; and of which wave it was so last, and when. */
  let asks: ReturnType<WorldRules["lifts"]> | null = null;
  const lifts = { k: NaN, at: -Infinity };
  /** The wave he was waiting for a moment ago. */
  let waited = NaN;

  function learn(key: string): void {
    // Whoever has had the map open knows his way home.
    if (key === "map") learn("lost");
    if (taught.has(key)) return;
    taught.add(key);
    save = store.learned(key);
    if (hint === key && hintFor > STATE.hintLeast) hush();
  }

  /** It stood there long enough to be read: once more, in however many visits. */
  function read(key: string): void {
    const mark = NEEDS.has(key) || taught.has(key) ? null : [1, 2, 3].map((n) => `${key}:${n}`).find((m) => !taught.has(m));
    if (mark) learn(mark);
  }

  /** The one that is up goes. What nobody had the time to read has not been said, and may come at the next good moment; what waited in vain rests first. */
  function hush(): void {
    if (!hint) return;
    const key = hint;
    hint = null;
    const was = hintFor > STATE.hintLeast;
    if (was || hintWaits > STATE.hintWait) said.set(key, { at: clock(), times: (said.get(key)?.times ?? 0) + (was ? 1 : 0) });
    if (!was) return;
    // The water asks him nowhere, he stands beside it: whoever does not want to go in may be told of the map right after.
    if (INVITES.has(key) && key !== "water") asked = clock();
    read(key);
  }

  /** Can this be said now? */
  const can = <K extends string>(k: K, when: boolean): K | null => {
    // Told three times and still not done: he knows it, and does not want to.
    if (!when || taught.has(k) || taught.has(`${k}:3`)) return null;
    const s = said.get(k);
    if (INVITES.has(k) && clock() - asked < STATE.inviteRest) return null;
    // Three times today are enough, also of what he needs.
    return !s || (s.times < 3 && clock() - s.at > (NEEDS.has(k) ? STATE.hintRest : STATE.hintAgain)) ? k : null;
  };

  /** Has he the money for a board that is not his? */
  const affords = (): boolean => purse.life.money >= (BOARDS.find((b) => !purse.hasBoard(b.id))?.price ?? Infinity);

  /** He is on his way to somewhere, and not only up from under the water: where else he could go is no matter now. */
  const leaves = (): boolean => carry !== null && (rider.mode !== "fall" || carry.to !== null || carry.land !== null);

  const waveNear = (): boolean => ahead !== null && ahead.seconds < STATE.soon;

  /** Where he could go. It is asked when the ride is over and the next wave not here yet: under water with the result before him is as quiet as it gets. */
  function invitation(): string | null {
    const { idle } = scorer;
    if (leaves() || idle < STATE.quiet || idle > 40 || waveNear()) return null;
    return (
      // Whoever never goes ashore would never hear of it: what he has earned is worth something, and where.
      can("shop", roam.landed && affords() && idle < 30) ??
      can("map", save.rides > 0 && idle < 30) ??
      can("ashore", roam.landed && save.rides > 1 && !purse.did("ashore"))
    );
  }

  const willLift = (): boolean => ahead !== null && ahead.k === lifts.k && clock() - lifts.at < 1.5;

  /** Only for somebody who has to be told how it is done: whoever has been lifted once knows what to look for. */
  function foresee(c: Controls): void {
    if (scorer.riding || rider.mode !== "ride" || taught.has("catch")) {
      asks = null;
      waited = NaN;
      been.passed = 0;
      return;
    }
    // Put down somewhere else he waits for another wave. What went by before that went by where he was.
    if (sincePut === 0) {
      waited = NaN;
      been.passed = 0;
    }
    if (!ahead) return;
    if (ahead.k !== waited) {
      // One has gone by under somebody who lay there, and there was no saying that it would take him.
      if (ahead.k > waited) been.passed = waited === lifts.k || Math.hypot(rider.v[0], rider.v[2]) > WORLD.brisk ? 0 : been.passed + 1;
      waited = ahead.k;
      asks = null;
    }
    if (ahead.seconds < STATE.liftTo || ahead.seconds > STATE.liftFrom + 1) return;
    asks ??= rules.lifts(rider, clock(), ahead.seconds, c.lean);
    const next = asks.next();
    if (!next.done) return;
    asks = null;
    // What was so a moment ago and is no longer is not said any more.
    lifts.at = next.value ? clock() : -Infinity;
    if (next.value) lifts.k = ahead.k;
  }

  /** The things that can be taught now, the most pressing first. */
  function lesson(): string | null {
    const riding = scorer.riding && rider.mode === "ride";
    if (rider.mode === "fall") return invitation();
    if (veil > 0.4) return null;
    if (riding) {
      // In a tube its clock has the place, and he has something else to look at.
      if (rider.barrelTime > 0) return null;
      return (
        // To let go is for somebody who holds on, at this very moment, and who has the time to read it: not where the lip is about to come down over him.
        can("line", been.ride > 0.4 && been.handsOn > 0.5 && been.handsOff === 0 && (w.K < 0.5 || w.B < STATE.calm)) ??
        can("carve", been.ride > 5 && turned === 0 && rider.barrel < 0.2) ??
        can("stall", taught.has("carve") && been.ride > 4 && w.K > 0.55 && w.H > 2.4 && w.B < -0.12 && w.B > -0.6 && rider.barrel < 0.1) ??
        can("spring", (taught.has("carve") || turned > 0) && been.ride > 9 && been.fast > 1 && w.sigma < 1) ??
        can("out", been.ride > 14 && (w.B < -0.62 || w.H < 1.7 || been.ride > 34) && w.sigma > 0)
      );
    }
    // In the air it is still the same ride, and he looks where he comes down.
    if (scorer.riding) return null;
    return (
      // In his first minute on the water: he may have been about in town for an hour before that.
      can("steer", sincePut > 1.2 && been.afloat < 60) ??
      can("catch", willLift() && ahead!.seconds > STATE.liftTo && ahead!.seconds < STATE.liftFrom && sincePut > 9) ??
      can("go", been.still > 4 && rider.onFace < 0.2) ??
      // For as long as that key is the flag's, nobody is told that it takes him back out.
      can("back", !island?.runs.again && (been.inside > 5 || been.passed > 1)) ??
      invitation() ??
      // The flat water between two waves is where one can try it. First things first: how one gets onto them. Who has been on a
      // few has found that out, whether he waited for them or was put down before them.
      can("spring", !waveNear() && (been.fast > 5 || ((taught.has("catch") || save.rides > 4) && been.still > 3)))
    );
  }

  function teach(c: Controls, dt: number, fresh: readonly RideEvent[]): void {
    const r = rider;
    sincePut += dt;
    been.afloat += dt;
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
      if (e.k === "wave-on" && sincePut > 12) learn("catch");
      if (e.k === "ride-over" && e.ride.made && e.ride.seconds > 8 && w.sigma < -0.5) learn("out");
    }
    if (been.steering > 0.7) learn("steer");
    if (been.jetting > 1.5) learn("go");
    // Never having had them on is not a thing that was learned: he has to have been told, or to have let go.
    if (been.handsOff > 2.5 && taught.has("steer")) learn("line");
    if (turned >= 3) learn("carve");
    // A board leaves the water by itself as well, over the lip. The key is known to whoever has held it for a moment, and let go.
    if (r.pop === 1 && been.crouched > STATE.crouched) {
      learn("spring");
      learn("crouch");
    }
    been.crouched = c.crouch ? been.crouched + dt : 0;
    if (r.barrelTime > 1.2) learn("stall");
    // Where he could go is no matter for somebody who is on his way, on a wave or through the dark. What a key does is none for somebody under water.
    // And one that has waited for its place has to be as true by then, and as early, as when it was thought of.
    const late = hintFor === 0 && (hint === "catch" ? !(willLift() && ahead!.seconds > STATE.liftTo) : hint === "spring" && !hintRode && (waveNear() || scorer.riding));
    const gone = hint !== null && INVITES.has(hint) ? scorer.riding || leaves() || (hintFor === 0 && waveNear()) : r.mode === "fall" || veil > 0.4 || late;
    show(dt, gone, lessonOver, lesson);
  }

  /** The one that is up, or the next one. */
  function show(dt: number, gone: boolean, over: (k: string) => boolean, next: () => string | null): void {
    if (hint) {
      // Its time runs only while it can be read. Behind a card it waits.
      const seen = !page || page.hint;
      if (seen) {
        hintFor += dt;
        hintWaits = 0;
        hintAt = clock();
      } else hintWaits += dt;
      const done = taught.has(hint) || over(hint);
      if (gone || hintFor > STATE.hintMost || hintWaits > STATE.hintWait || (done && (!seen || hintFor > STATE.hintLeast))) hush();
      return;
    }
    const key = next();
    // A breath between two of them.
    if (!key || clock() - hintAt < 1.6) return;
    hint = key;
    hintFor = hintWaits = 0;
    hintRode = scorer.riding;
  }

  /** What a hint was about has passed: the wave went by, or the ride ended. */
  function lessonOver(k: string): boolean {
    if (k === "line" && been.handsOff > 0) return true;
    if (k === "line" || k === "carve" || k === "stall" || k === "out") return !scorer.riding;
    // The wave it was said of has him, or has gone by.
    if (k === "catch") return scorer.riding || ahead?.k !== lifts.k;
    if (k === "go" || k === "back") return scorer.riding;
    // It was for the flat water.
    if (k === "spring") return scorer.riding && !hintRode;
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
    if (r.mode === "off") {
      Object.assign(pose, NO_POSE);
      pose.modeTime = r.modeTime;
      return;
    }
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

  /** What is written down about something that happened, and what he is paid for it. Each thing once. */
  function book(fresh: RideEvent[], from: number): number {
    for (let i = from; i < fresh.length; i++) {
      const e = fresh[i];
      if (e.k === "fall") {
        downAt = [rider.p[0], rider.p[2]];
        // Somewhere to come up is looked for while he is under. Unless he was on his way somewhere already.
        if (!carry) lift(null, fallLength(rider));
      } else if (e.k === "float") save = store.floatFound(e.index);
      else if (e.k === "place" && e.first) save = store.placeSeen(e.id);
      else if (e.k === "ride-over") {
        const kept = store.rideEnded(e.ride);
        e.ride.best = kept.best;
        save = kept.save;
      }
    }
    return fresh.length;
  }

  function tick(c: Controls, foot: Steps): void {
    const fresh: RideEvent[] = [];
    const r = rider;
    hold();
    const t = clock();
    stepRider(r, wait(r, c, t, h), sea, t, h, fresh);
    ticks++;
    const now = clock();
    rules.step(r, now, h, scorer.riding || carry !== null || page?.name === false, fresh);
    if (!Number.isFinite(r.p[0] + r.p[1] + r.p[2] + r.v[0] + r.v[1] + r.v[2] + r.a + r.b + r.f[0])) {
      // It should not be possible. If it is, the sea is still there and so is he.
      scorer.stop(fresh);
      putDown(rules.placeAt(home, now), fresh);
    }
    sea.state(r.a, r.b, now, w);
    const at = breakAt(r.p[0], r.p[2]);
    if (at) home = at;
    scorer.step(r, w, h, at, fresh);
    let told = book(fresh, 0);
    island?.runs.sea(h, scorer.riding);

    // ---------- carried ----------
    const nowhere = r.mode === "ride" && !scorer.riding && w.depth + r.p[1] < STATE.shoal && Math.hypot(r.p[0] - strandedAt[0], r.p[2] - strandedAt[1]) < STATE.astray;
    if (nowhere) stranded += h;
    else {
      stranded = 0;
      strandedAt[0] = r.p[0];
      strandedAt[1] = r.p[2];
    }
    // Where there is land he need not be carried: he gets off.
    if (!carry && stranded > STATE.stranded && !getOff(now, true, fresh)) lift(home, STATE.veilUp + STATE.veilDark);
    carrying(fresh);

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
    foresee(c);
    teach(c, h, fresh);
    posing(h, fresh);

    // ---------- and what the land makes of it ----------
    told = book(fresh, told);
    if (roam.landed && roam.mode === "surf" && !carry) {
      roam.afloat(h);
      const asks = pressed(foot);
      if (roam.beached(r, c.lean) || (asks && (exit !== null || Math.hypot(r.v[0], r.v[2]) < ROAM.slow))) getOff(now, false, fresh);
      offers(now);
    } else pressed(foot);
    book(fresh, told);
    lived(fresh);
    for (const e of fresh) events.push(e);
  }

  /** The dark comes, he is put down, it goes. */
  function carrying(fresh: RideEvent[]): void {
    const r = rider;
    if (carry) {
      carry.time -= h;
      const looks = carry.time < STATE.late ? STATE.looksLate : STATE.looks;
      for (let i = 0; i < looks && !carry.done && !carry.land; i++) {
        const next = carry.search.next();
        carry.best = next.value;
        carry.done = next.done === true;
      }
      veil = Math.max(veil, r.mode === "fall" ? 0.4 * smooth01(0.15, 0.7, r.modeTime) : 0, Math.min(1, 1 - (carry.time - STATE.veilDark) / STATE.veilUp));
      if (carry.time <= 1e-9) {
        scorer.stop(fresh);
        if (r.mode === "fall") fresh.push({ k: "up" });
        if (carry.land) setAshore(carry.land, carry.again, fresh);
        else putDown(carry.best ?? finish(carry.search), fresh);
        carry = null;
      }
    } else veil = Math.max(0, veil - h / STATE.veilDown);
  }

  // ---------------------------------------------------------------- on land

  const roam: Roam = createRoam(sea, solids, purse.life.board, opts.walker ?? createWalker, () => {
    cuts++;
  });
  let island: Island | null = null;
  /** What is his is read again: the game may be open in another tab as well. */
  const meet = (): void => (island ? island.meet() : purse.meet());
  let there: Solid | null = null;
  const guests: Guest[] = [];
  roam.stands = (q) => guests.some((g) => g.stands?.(q) ?? false);
  const invited: ((ways: Ways) => Guest)[] = [];
  const offered: Offer[] = [];
  /** A hint the guest would like to give, and until when it is worth giving. */
  let theirs: { key: string; until: number } | null = null;
  let sat = false;
  /** How long he has been sitting on something that stands still, s. */
  let stood = 0;
  let day: number = STATE.day;
  let dayWas: number = STATE.day;
  /** When things were news the last time: when he came, or the last morning that counted. */
  let rose = start;
  let slept: number | null = null;
  /** Which way the camera looked when it was last told. */
  let looks = 0;
  let eyes: (p: V3) => number = () => 0;
  let somebody: (spot: string) => boolean = () => false;
  const seen = (): number => Math.max(0, eyes(roam.mode === "foot" ? roam.p : rider.p) || 0);
  /** His keys: one that was down when he changed over counts only when it has been up. */
  const keys = { act: true, board: true, used: false };
  let exit: Exit | null = null;
  let exitLook = 0;
  /** So long ago it was offered last, s. */
  let sinceExit = Infinity;
  /** Seen from the water, as somebody who only swims by: for the floats and the names of places. */
  const swimmer = makeRider();
  let waits: RideEvent[] = [];
  let lesson2 = 0;
  let nearWater = false;
  let nearFlag = false;
  let desert = false;
  /** Where somebody lives, sells something or sleeps. */
  let hearths: readonly Spot[] = [];
  /** The boards on their hooks, and whether he stands among them: there nobody has to be told where the shop is. */
  let shelves: readonly Spot[] = [];
  let inShop = false;
  let overWater = false;

  /** The action key or the board key has just gone down. */
  function pressed(foot: Steps): boolean {
    const act = foot.act && !keys.act;
    const board = foot.board && !keys.board;
    keys.act = foot.act;
    keys.board = foot.board;
    return act || board;
  }

  function getOff(now: number, any: boolean, fresh: RideEvent[]): boolean {
    if (!roam.landed || rider.mode !== "ride") return false;
    const anew = roam.exit(rider, now);
    // What he is offered holds: it is looked for five times a second, and until he presses he has glided on, or a wave has pushed him.
    const holds = exit !== null && Math.hypot(exit.p[0] - rider.p[0], exit.p[2] - rider.p[2]) < ROAM.far + 0.8;
    const to = holds && (!anew || anew.k === "deep") ? exit : anew;
    if (!to || (any && to.k === "deep")) return false;
    // He read a moment ago that he can climb up there, and has glided past it. That was no wish to be in the water.
    if (to.k === "deep" && sinceExit < STATE.read) return false;
    // The wave has done what it could for him.
    if (scorer.riding) scorer.stop(fresh);
    if (!roam.leave(rider, to, now, fresh)) return false;
    keys.act = keys.board = true;
    exit = null;
    ahead = null;
    hush();
    Object.assign(rider, makeRider(rider.board));
    shadow(now);
    hold();
    return true;
  }

  /**
   * Put down on land, out of the dark or behind a door: on his feet, with the board under his arm. To run a route once more it stays
   * where it is, and he is not told again what the place is called. `then`: how long until he sees where he is, s.
   */
  function setAshore(to: Stand, again: Route | null, fresh: RideEvent[], then: number = STATE.light): void {
    roam.settle(fresh);
    if (!again) island?.gone(fresh);
    roam.arrive(to.p, to.yaw, fresh, again !== null);
    if (again) island?.back(again, fresh);
    else island?.arrived(to.p, then);
    if (again?.wheels) for (const g of guests) g.again?.(to.p, to.yaw);
    keys.act = keys.board = true;
    exit = null;
    ahead = null;
    hush();
    stranded = 0;
    Object.assign(rider, makeRider(rider.board));
    shadow(clock());
    hold();
  }

  /** The two places of the map that are on land. Looked for once: the island does not change. */
  const doors = new Map<string, Stand | null>();
  function doorTo(id: "home" | "shop"): Stand | null {
    if (!there) return null;
    if (!doors.has(id)) {
      const { spots } = there.land;
      const { home: racks, bed } = homeRacks(spots);
      doors.set(id, id === "shop" ? doorOf(there, spots.filter((s) => s.k === "board")) : yardOf(there, racks, bed));
    }
    return doors.get(id) ?? null;
  }

  /** At sea there is one thing to do with that key: on to something he lies beside. */
  function offers(now: number): void {
    sinceExit = exit ? 0 : sinceExit + h;
    exitLook -= h;
    if (exitLook > 0) return;
    exitLook = 0.2;
    const slow = Math.hypot(rider.v[0], rider.v[2]) < ROAM.slow - (exit ? 0 : 0.5);
    const to = slow && !scorer.riding && roam.mode === "surf" ? roam.exit(rider, now) : null;
    exit = to?.k === "deep" ? null : to;
  }

  /** On foot the rider is only where he stands: everybody who asks him gets a true answer. */
  function shadow(now: number): void {
    const r = rider;
    r.mode = "off";
    r.modeTime += h;
    for (let i = 0; i < 3; i++) {
      r.p[i] = roam.p[i];
      r.v[i] = roam.v[i];
    }
    r.f[0] = Math.sin(roam.yaw);
    r.f[1] = 0;
    r.f[2] = Math.cos(roam.yaw);
    r.n[0] = r.n[2] = 0;
    r.n[1] = 1;
    r.a = r.p[0];
    r.b = r.p[2];
    r.speed = Math.hypot(r.v[0], r.v[2]);
    sea.state(r.a, r.b, now, w);
  }

  function footTick(foot: Steps, view: number): void {
    const fresh: RideEvent[] = [];
    hold();
    ticks++;
    const now = clock();
    const busy = carry !== null;
    const act = foot.act && !keys.act;
    const board = foot.board && !keys.board;
    keys.act = foot.act;
    keys.board = foot.board;
    if (!foot.act) keys.used = false;
    if (island?.hands(act && !busy, h, fresh)) keys.used = true;
    if (board && !busy) {
      const did = roam.board(now, fresh);
      if (did === "whistle") learn("whistle");
    }
    const n = fresh.length;
    const up = roam.step(busy ? STILL : foot, view, foot.act && !keys.used, now, h, fresh);
    if (up && !carry) {
      placeRider(rider, sea, { a: up.a, b: up.b, fx: up.fx, fz: up.fz, speed: up.speed, wave: null }, now);
      island?.afloat(fresh);
      stranded = 0;
      ahead = null;
      sincePut = 0;
      lookAhead = 0;
      hush();
      keys.act = keys.board = true;
      sea.state(rider.a, rider.b, now, w);
      hold();
    } else {
      shadow(now);
      island?.after(n, h, fresh);
      if (island && island.slept !== null) {
        slept = island.slept;
        island.slept = null;
        dayWas = slept;
        purse.cool(STOKE.slept, fresh);
        gossip.cue("slept", { hour: slept * 24 });
      }
    }
    // Floats and names: he need not be on a board for them.
    for (let i = 0; i < 3; i++) swimmer.p[i] = roam.p[i];
    swimmer.p[1] += 0.3;
    swimmer.mode = "ride";
    swimmer.a = roam.p[0];
    swimmer.b = roam.p[2];
    rules.step(swimmer, now, h, "ashore", fresh);
    const told = book(fresh, 0);
    carrying(fresh);
    book(fresh, told);
    if (roam.mode === "foot") teachLand(foot, fresh);
    posing(h, fresh);
    lived(fresh);
    for (const e of fresh) events.push(e);
  }

  const lessons: Lessons = createTeacher(learn);
  function teachLand(foot: Steps, fresh: readonly RideEvent[]): void {
    const { p, plank } = roam;
    lesson2 -= h;
    if (lesson2 <= 0 && there) {
      // What is dear to ask is asked four times a second.
      lesson2 = 0.25;
      const post = island && !island.runs.on ? island.runs.near(p, STATE.flag) : null;
      nearFlag = post !== null && sees(there, p, post.start);
      overWater = overDeep(there, sea.depth, p, roam.yaw);
      // Whoever has climbed up there, or stands by the flag of a route, wants to be where he is.
      desert = hearths.length > 0 && p[1] < STATE.washed && !island?.runs.on && !island?.runs.near(p, STATE.desert / 2) && !hearths.some((s) => Math.hypot(s.p[0] - p[0], s.p[2] - p[2]) < STATE.desert);
      inShop = shelves.some((s) => Math.hypot(s.p[0] - p[0], s.p[2] - p[2]) < STATE.shop);
      nearWater = false;
      for (let i = 0; i < 8 && !nearWater; i++) nearWater = sea.depth(p[0] + Math.sin((i / 8) * Math.PI * 2) * 11, p[2] + Math.cos((i / 8) * Math.PI * 2) * 11) > 0.3;
    }
    const jumps = foot.jump && !lastJump;
    lastJump = foot.jump;
    lessons.step(
      {
        speed: Math.hypot(roam.v[0], roam.v[2]), move: roam.move, board: plank.at, gap: Math.hypot(plank.p[0] - p[0], plank.p[2] - p[2]),
        shore: nearWater, rich: affords() && !inShop, flag: nearFlag, high: overWater, far: desert, jump: foot.jump,
        wants: jumps && plank.at === "arm" && there !== null && wantsHands(there, p, roam.yaw),
      },
      h,
      fresh,
    );
    // What was good to know on his feet is not up there, and the other way round.
    const now = clock();
    if (roam.seated !== sat) {
      sat = roam.seated;
      hush();
    }
    stood = sat && Math.hypot(roam.v[0], roam.v[2]) < 0.3 ? stood + h : 0;
    const dark = veil > 0.4 || roam.dark > 0.4;
    show(h, dark, (k) => lessons.over(k as never), () => {
      // Where he is comes before what he could do there.
      if (dark || island?.arrives) return null;
      const k = theirs && now < theirs.until ? can(theirs.key, true) : null;
      if (k || roam.busy || roam.seated) return k;
      return lessons.next(island?.runs.on ? (key, when) => can(key, when && ALONG.has(key)) : can);
    });
  }
  let lastJump = false;

  // ---------------------------------------------------------------- what the island makes of it all

  function lived(fresh: RideEvent[]): void {
    for (const e of waits) fresh.push(e);
    if (waits.length > 0) waits = [];
    for (const g of guests) g.step(h, fresh);
    const { length } = fresh;
    for (let i = 0; i < length; i++) {
      const e = fresh[i];
      if (e.k === "ride-over") pay(e.ride, fresh);
      else if (e.k === "trick") purse.stir(STOKE.trick * e.points, seen(), fresh);
      else if (e.k === "barrel-out") purse.stir(STOKE.barrel * Math.min(STOKE.barrelMost, e.seconds), seen(), fresh);
      else if (e.k === "fall") purse.cool(STOKE.wipe, fresh);
      else if (e.k === "float") {
        if (purse.once(`float:${e.index}`)) purse.earn(PAY.float, "a glass float", fresh);
        purse.stir(STOKE.float, seen(), fresh);
      } else if (e.k === "place" && e.first) {
        purse.earn(PAY.place, e.name, fresh);
        purse.stir(STOKE.first, 0, fresh);
      } else if (e.k === "mode" && e.mode === "foot") landfall(fresh);
    }
    purse.step(h, fresh);
    // A new day, by the clock on the wall and not by his hammock.
    if (dayWas < STATE.dawn && day >= STATE.dawn && day - dayWas < 0.2) sunrise();
    dayWas = day;
    island?.idle(fresh);
    for (const e of fresh) gossip.hear(e);
    gossip.step(h);
    purse.keep();
  }

  /** A new day: everything is news again, unless the last one was only some minutes ago. Nobody sleeps himself rich. */
  function sunrise(): void {
    if (clock() - rose < RESTED) return;
    rose = clock();
    purse.morning();
    island?.morning();
  }

  function pay(r: RideResult, fresh: RideEvent[]): void {
    const name = r.break ? breakById(r.break).name : "Open sea";
    // Everybody has seen the small ones before.
    const share = r.score < NEWS && r.score >= PAY.rideFrom ? purse.again("ride", r.break ?? "sea") : 1;
    purse.earn(ridePay(r.score, r.height) * share, `${name} ${r.score.toFixed(1)}${share < 0.99 ? ", again" : ""}`, fresh);
    const long = STOKE.long * Math.max(0, Math.min(STOKE.longMost, r.seconds) - STOKE.longFrom);
    purse.stir((STOKE.ride * (r.score / 10) ** 2 + long) * share, seen(), fresh);
    if (share < 0.75) gossip.cue("again", { wave: name, at: r.break });
  }

  /** On his feet. Out of the sea for the first time, that is, and not only out of his door, they have something to say about it. And somebody wants the old glass, too. */
  function landfall(fresh: RideEvent[]): void {
    learn("ashore");
    if ((save.rides > 0 || been.afloat > 1) && purse.once("ashore")) {
      gossip.cue("ashore");
      purse.stir(STOKE.ashore, 0, fresh);
    }
    let n = 0;
    for (const i of save.floats) if (i < FLOATS.length && purse.once(`float:${i}`)) n++;
    if (n > 0) purse.earn(PAY.float * n, n === 1 ? "an old glass float" : `${n} old glass floats`, fresh);
  }

  /** When the good ones of a set get to each wave: every seventh is a big one, and the two before it are not small. */
  function forecast(): Forecast[] {
    const now = clock();
    const P = sea.world.period;
    return BREAKS.map((b) => {
      const { main } = rules.lineOf(b.id);
      const spot = main[Math.min(main.length - 1, 2)];
      if (!spot) return { break: b.id, seconds: Infinity, height: 0 };
      let k = Math.ceil((now - spot.T) / P);
      while (setSize(k) < 0.985 && k < 1e7) {
        k++;
        if (setSize(k) >= 0.985 || (((k % 7) + 7) % 7 === 0)) break;
      }
      sea.state(spot.x, spot.z, spot.T + k * P, w1);
      return { break: b.id, seconds: spot.T + k * P - now, height: w1.H };
    });
  }

  function facts(): Facts {
    const { life } = purse;
    const lost = FLOATS.findIndex((_, i) => !rules.found.has((i + Math.floor(day * 24)) % FLOATS.length));
    return {
      board: boardOf(life.board).name,
      money: kr(life.money),
      where: lost < 0 ? undefined : FLOATS[(lost + Math.floor(day * 24)) % FLOATS.length].where,
      hour: (((day % 1) + 1) % 1) * 24,
      rides: save.rides,
      level: purse.level,
      kronor: life.money,
      landed: roam.landed,
      watched: seen() > 0,
      shod: life.wears.feet !== null,
      has(what) {
        if (!there) return false;
        const [k, id] = what.split(":");
        const { land } = there;
        if (k === "route") return land.routes.some((r) => r.id === id);
        if (k === "place") return land.named.some((q) => q.id === id);
        if (k === "board") return land.spots.some((s) => s.k === "board" && s.note === id);
        return land.spots.some((s) => s.k === id);
      },
      did(what) {
        const [k, id] = what.split(":");
        return k === "route" ? (life.routes[id]?.runs ?? 0) > 0 : k === "board" ? life.boards.includes(id as BoardId) : k === "place" ? save.places.includes(id) : purse.did(what);
      },
    };
  }

  function welcome(make: (ways: Ways) => Guest, to: Solid): void {
    guests.push(
      make({
        solid: to, roam, purse, water: roam.level, now: clock, day: () => day, between, write: (by, text, done) => gossip.write(by, text, done), learn,
        hint(key) {
          theirs = { key, until: clock() + 12 };
        },
      }),
    );
  }

  function arrive(s: Solid): void {
    there = s;
    hearths = s.land.spots.filter((q) => q.k === "talk" || q.k === "sell" || q.k === "hammock");
    shelves = s.land.spots.filter((q) => q.k === "board");
    doors.clear();
    roam.land(s);
    island = createIsland({
      solid: s,
      purse,
      roam,
      ghosts: { read: store.readGhost, write: store.writeGhost },
      racks: { read: store.readRacks, write: store.writeRacks },
      seen,
      somebody: (id) => somebody(id),
      day: () => day,
      greeted: (id) => !rules.seen.has(id) && (rules.seen.add(id), true),
      known: (id) => rules.seen.has(id),
      room: (comes) => carry === null && roam.dark < 0.5 && (comes || page?.name !== false),
      learn,
      board: (id) => {
        rider.board = id;
      },
      sunrise,
      more(p) {
        offered.length = 0;
        for (const g of guests) for (const o of g.offers?.(p) ?? NONE) offered.push(o);
        return offered;
      },
      answer(spot, who) {
        for (const g of guests) {
          const text = g.talk?.(spot, who);
          if (text) return text;
        }
        return null;
      },
    });
    guests.length = 0;
    for (const make of invited) welcome(make, s);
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

  const gossip = createGossip(facts, () => forecast().filter((f) => f.seconds > 30 && f.seconds < 210).sort((a, b) => b.height - a.height)[0] ?? null, 1 + save.rides + save.floats.length * 31 + save.places.length * 7);
  if (isSolid(solid)) arrive(solid);

  // He is on the water before anybody looks.
  placeRider(rider, sea, rules.placeAt(home, start), start);
  hold();
  sea.state(rider.a, rider.b, start, w);
  listen(start);

  const state: GameState = {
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
    step(first: Hands | Controls, a: number, b?: number) {
      const both = "surf" in first ? first : null;
      const c = both ? both.surf : (first as Controls);
      const foot = both ? both.foot : STILL;
      if (b !== undefined && Number.isFinite(a)) looks = a;
      const view = looks;
      const dt = b === undefined ? a : b;
      slept = null;
      if (events.length > 0) events = [];
      left += Math.max(0, Math.min(STATE.maxDt, Number.isFinite(dt) ? dt : 0));
      // A hair of slack: ten steps of 1/60 must be twenty of these, whatever the last bit says.
      while (left > h - 1e-7) {
        left = Math.max(0, left - h);
        if (roam.mode === "foot") footTick(foot, view);
        else tick(c, foot);
      }
    },
    get mode() {
      return roam.mode;
    },
    land: arrive,
    get solid() {
      return there;
    },
    man() {
      if (roam.mode === "foot") return roam.look(between()).man;
      const k = between();
      return aboard({ pos: mix3(was.p, rider.p, k), vel: mix3(was.v, rider.v, k), forward: norm(mix3(was.f, rider.f, k)), up: [0, 1, 0] }).man;
    },
    board() {
      const k = between();
      if (roam.mode === "foot") return roam.look(k).board;
      return { id: rider.under, at: "feet", pos: mix3(was.p, rider.p, k), forward: norm(mix3(was.f, rider.f, k)), up: norm(mix3(was.n, rider.n, k)) };
    },
    get life() {
      return purse.life;
    },
    get feed() {
      return gossip.feed;
    },
    get outfit() {
      return island?.outfit ?? purse.life.wears;
    },
    wear(part, id) {
      if (id === null) {
        if (needed(part)) return false;
      } else if (part === "dye") {
        if (!/^#[0-9a-f]{6}$/i.test(id)) return false;
      } else {
        const g = garmentOf(id);
        if (g?.part !== part) return false;
        if (!purse.has(g)) {
          if (part !== "hair") return false;
          // In another tab he may have had it cut like that already.
          meet();
        }
        if (!purse.has(g)) {
          if (!purse.spend(g.price)) return false;
          purse.change({ owns: [...purse.life.owns, id] });
          purse.keep(true);
          waits.push({ k: "bought", what: id, price: g.price });
        }
      }
      if (purse.life.wears[part] === id) return true;
      purse.wear(part, id);
      island?.changed();
      if (id !== null && part !== "dye") waits.push({ k: "wore", what: id });
      return true;
    },
    ride(id) {
      if (!purse.hasBoard(id)) return false;
      purse.change({ board: id });
      rider.board = id;
      roam.plank.id = id;
      island?.changed();
      return true;
    },
    get coins() {
      return island?.coins.list ?? NONE;
    },
    get coinsTurn() {
      return island?.coins.turn ?? 0;
    },
    get ghost() {
      return island?.runs.ghost() ?? null;
    },
    get racked() {
      return island?.racked ?? NONE;
    },
    get party() {
      return purse.party;
    },
    get stoke() {
      return purse.level;
    },
    get promptAt() {
      return roam.mode === "foot" ? (island?.at ?? null) : (exit?.p ?? null);
    },
    forecast,
    get day() {
      return day;
    },
    set day(v) {
      if (Number.isFinite(v)) day = ((v % 1) + 1) % 1;
    },
    get slept() {
      return slept;
    },
    get eyes() {
      return eyes;
    },
    set eyes(f) {
      eyes = f;
    },
    get somebody() {
      return somebody;
    },
    set somebody(f) {
      somebody = f;
    },
    get camera() {
      return roam.camera;
    },
    set camera(c) {
      roam.camera = c;
    },
    keep: () => purse.keep(true),
    meet,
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
        riding: r.mode !== "fall" && r.mode !== "off" && (scorer.riding || r.onFace > 0.5),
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
        invite: hint !== null && INVITES.has(hint),
        incoming: ahead && ahead.seconds > 0 ? { seconds: ahead.seconds, height: ahead.height } : null,
        floats: { found: rules.found.size, total: FLOATS.length },
        mode: roam.mode,
        money: purse.life.money,
        stoke: purse.level,
        times: purse.times,
        prompt: roam.mode !== "foot" ? (exit ? { key: "off", name: exit.k } : null)
          // Whoever has a keyboard is told once how he gets off. A thumb has only the key that lies there, and it was gone.
          : roam.seated ? { key: "off", name: "seat", quiet: stood < STATE.seatTold } : (island?.prompt ?? null),
        ware: island?.ware ?? null,
        route: island?.runs.hud() ?? null,
        again: leaves() ? null : (island?.runs.again?.name ?? null),
        flow: roam.mode === "foot" ? (island?.flow ?? 0) : 0,
        board: roam.mode === "foot" && roam.plank.at !== "arm" && roam.plank.at !== "feet" ? { x: roam.plank.p[0], z: roam.plank.p[2] } : null,
        veil: Math.max(veil, roam.dark),
      };
    },
    here: () => ({ x: rider.p[0], z: rider.p[2], heading: (Math.atan2(rider.f[0], -rider.f[2]) + Math.PI * 2) % (Math.PI * 2) }),
    goTo(id) {
      // Already in the dark: then it is there that he comes out of it.
      const wait = STATE.veilUp + STATE.veilDark;
      const soon = carry ? Math.min(wait, Math.max(STATE.veilDark, carry.time)) : wait;
      if (id === "home" || id === "shop") {
        const to = doorTo(id);
        if (!to) return;
        lift(null, soon);
        carry!.land = to;
        return;
      }
      const to = id ?? (roam.mode === "surf" ? breakAt(rider.p[0], rider.p[2]) : null) ?? home;
      if (!id) learn("back");
      if (!BREAKS.some((b) => b.id === to)) return;
      lift(to, soon);
      carry!.to = id;
    },
    begin(id) {
      const to = doorTo(id);
      if (to) setAshore(to, null, waits, STATE.opens);
    },
    get page() {
      return page;
    },
    set page(p) {
      page = p;
    },
    back(way) {
      const r = way === "line-up" ? null : island?.runs.again;
      if (r && there) {
        // Somebody who presses twice in a hurry does not wait twice.
        if (carry?.again === r) return false;
        lift(null, STATE.veilUp + STATE.veilDark);
        carry!.land = postOf(there, r);
        carry!.again = r;
        return true;
      }
      if (way === "flag" || (roam.mode === "foot" && roam.move !== "swim" && roam.move !== "under")) return false;
      state.goTo(null);
      return true;
    },
    put(p, yaw) {
      if (roam.landed) roam.stand(p, yaw);
    },
    learn,
    invite(make) {
      invited.push(make);
      if (there) welcome(make, there);
    },
  };
  return state;
}
