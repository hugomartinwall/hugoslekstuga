/**
 * Him between the water and the land: off the board, about on his feet with
 * it under his arm or without it, and on to it again. His legs are
 * sim/walker.ts and the board that nobody stands on is sim/life/board.ts;
 * this is what the one has to do with the other, and what happens when it
 * goes wrong.
 *
 * While he rides nothing in here runs. Getting off and getting on belong to
 * the land: from the first moment of the one to the last of the other he is
 * "on foot", and moves by a curve of its own that no wall and no wave can
 * break off.
 */
import { boardOf } from "../content/boards";
import { LEGS } from "../content/legs";
import type { Solid as Round } from "../content/places";
import type { Spot } from "../land/format";
import { makeWater, smooth01, type Sea } from "../sea/sea";
import type { BoardId, Frame, Gesture, LooseBoard, Mode, Move, RideEvent, Steps, V3, WalkPose } from "../types";
import { makeWalkPose } from "./afoot";
import { createPlank, PLANK, standing, type Plank, type Whistler } from "./life/board";
import { createChannels } from "./life/channels";
import { makeTouch, type MakeWalker, type Solid, type WalkHands, type Walker } from "./life/contract";
import { createFetch, type Fetch } from "./life/fetch";
import { setdown } from "./life/setdown";
import type { Rider } from "./rider";
import { createNear, type Near } from "./walk/near";
import { createStuck } from "./walk/stuck";

export const ROAM = {
  /** Slower than this he can step off whenever he wants to, m/s. */
  slow: 3,
  /** In water this shallow, m, and slower than this, m/s, the board has run up on the beach: one step, and he is off it. Not in the first moments on it, s. */
  shallow: 0.5,
  glide: 3.2,
  grace: 1.4,
  /** Over less water than this he steps off on to the bottom with the board under his arm, over more he slides in beside it, m. */
  stand: 0.65,
  /** With the board under his arm, in water this deep, m, he is up on it. */
  wade: 0.7,
  /** How far off the board a pier, a boat or a rock may be, m, and how high over the water, from and to. */
  far: 1.7,
  low: 0.25,
  high: 2.3,
  /** A run-up is a push: so much more than he ran, m/s; and the least and the most he gets going with. */
  push: 0.9,
  least: 3.2,
  most: 9,
  /** Seconds. */
  runOn: 0.42,
  climbOn: 0.95,
  offSand: 0.5,
  offDeep: 0.55,
  /** Into the seat of something that carries him, and out of it. */
  seatOn: 0.5,
  seatOff: 0.42,
  /** Into the dark, how long in it, out of it. */
  darkUp: 0.4,
  darkHold: 0.35,
  darkDown: 0.7,
  /** Lying there before it gets dark, s. */
  lies: 0.8,
  /** Harder than this he does not get up from, m/s: LEGS.far and the ground. */
  tooHard: 22,
  /** Under water for so long, s: somebody has fished him out. */
  breath: 60,
  /** The world ends softly here for a swimmer as well, m from its middle. */
  edge: 1430,
  /** The picture, when nobody has said where it is taken from: so far behind him and so high over his feet, m. */
  lens: 3.4,
  eye: 1.6,
  /** And no more than this to either side of its middle is in it; nor, for a board, what is further off than that, m. What is as near to it as this is in its way. */
  wide: Math.cos((57 * Math.PI) / 180),
  sight: 110,
  blocks: 1.4,
  /** In water over his knees, m, he is in the water. */
  wet: 0.35,
  /** Nothing over the water there, so far up and so far to each side, m: a gap between two decks is no place for a board. */
  sky: 8,
  clear: 1.5,
} as const;

/** Where he comes down when he gets off: up on something, on the bottom, or beside the board. */
export type Exit = { k: "up" | "sand" | "deep"; p: V3 };
/** How the board lies on the water at the moment he is up on it. */
export type Aboard = { a: number; b: number; fx: number; fz: number; speed: number };

type Passage = {
  k: "run-on" | "climb-on" | "off-sand" | "off-deep" | "off-up" | "nap";
  time: number;
  total: number;
  from: V3;
  to: V3;
  yaw: number;
  turn: number;
  /** How high he springs in the middle of it, m. */
  arc: number;
  speed: number;
  side: -1 | 0 | 1;
  /** What his hands hold on the way up. */
  grip: [V3 | null, V3 | null];
  /** The board has changed hands. */
  over: boolean;
};

/**
 * Something that carries him while he sits on it. It gets his hands instead of his legs, and where it goes he goes; when
 * he is off it, and how, it says itself.
 */
export type Seat = {
  /** On the ground under its middle, how it moves, and where its nose points. */
  readonly p: V3;
  readonly v: V3;
  readonly yaw: number;
  /** One step. `act`: the action key has just gone down. Null for as long as he sits on it. */
  step(hands: Steps, act: boolean, dt: number, out: RideEvent[]): Off | null;
  /** How he sits, for the picture: `move`, and what belongs to it. `q.k` is 0 beside it and 1 in the seat: he gets on and off in half a second. */
  pose(q: WalkPose): void;
  /** The same between the last two steps, 0..1: his hands are said in the world, and at 12 m/s that is ten centimetres on in a step. */
  look?(k: number, q: WalkPose): void;
  /** Where his board hangs on it: its middle, its nose, its deck. Null when there is no place for one. */
  board(): { p: V3; f: V3; n: V3 } | null;
  /** He has been carried off: nobody sits on it any more. */
  gone(): void;
};
/**
 * Where he is when he is off it: beside it, or in the air with the speed he
 * had. `hard`, 12 to 20: thrown, so he goes head over heels where he comes
 * down, and gets up again.
 */
export type Off = { p: V3; yaw: number; v?: V3; hard?: number };

type Then = (out: RideEvent[]) => void;
type Doing = { name: Gesture; time: number; total: number; at: number; then: Then | null; must: boolean; up: boolean };

export type Roam = {
  readonly mode: Mode;
  /** There is an island to stand on. */
  readonly landed: boolean;
  readonly man: Walker | null;
  readonly plank: Plank;
  /** His feet, his speed and which way he looks, whether he walks or is on the way on or off. */
  readonly p: V3;
  readonly v: V3;
  readonly yaw: number;
  readonly move: Move;
  /** On the way on to the board or off it, or in the dark. */
  readonly busy: boolean;
  /** Something carries him. */
  readonly seated: boolean;
  /** What his board hangs on: also when he has got off. */
  readonly hangs: Seat | null;
  /** Seconds since he got on, or was put there. */
  readonly aboardFor: number;
  /** 0..1 */
  readonly dark: number;
  /** Where a board that was whistled for turns up when there is no place near him. Set by who knows which of them are free. */
  racks: readonly Spot[];
  /** Where the picture is taken from, and which way: what is not in it nobody sees come. Null: from behind him. */
  camera: { p: V3; dir: V3 } | null;
  /** Something stands there that is not part of the land. Set by who knows. */
  stands: (q: V3) => boolean;
  land(solid: Solid): void;
  /** The height of the sea over a place, now. */
  level(x: number, z: number): number;
  /** Where he would come down if he got off now. */
  exit(r: Rider, t: number): Exit | null;
  /** He gets off. False when there is no way to. */
  leave(r: Rider, to: Exit, t: number, out: RideEvent[]): boolean;
  /** Has the board run up on the beach under him? */
  beached(r: Rider, lean: number): boolean;
  /** One step at sea: only the clock. */
  afloat(dt: number): void;
  /** One step on foot. What comes back is where he is when he has got on the board. */
  step(hands: Steps, view: number, act: boolean, t: number, dt: number, out: RideEvent[]): Aboard | null;
  /** The board key: down with it, up with it, or whistle. */
  board(t: number, out: RideEvent[]): "put" | "pick" | "mount" | "whistle" | "no-room" | null;
  /** On to the board from the water beside it. */
  climb(out: RideEvent[]): boolean;
  /** Within reach of his hand, or of his arm when he swims. */
  readonly near: boolean;
  /** `then` is done `at` so many seconds into it. With `must` it is done whatever comes in between: it has been paid for. */
  gesture(name: Gesture, seconds: number, at?: number, then?: (out: RideEvent[]) => void, must?: boolean): void;
  /** Whatever his hands still had to do is done now. */
  settle(out: RideEvent[]): void;
  /** The picture goes dark, `then` happens, and it comes back. */
  darken(then: (out: RideEvent[]) => void): void;
  /** He is on his board, wherever that is: the rules have put him there. */
  aboard(): void;
  /** Stands him somewhere, with the board where it is. */
  stand(p: V3, yaw: number): void;
  /** Stands him somewhere with the board under his arm, wherever the two of them were: at sea as well. `leave`: unless he has put it down somewhere, then it stays there. */
  arrive(p: V3, yaw: number, out: RideEvent[], leave?: boolean): void;
  /** Another of his boards, in his arm, from this moment. The one he had is at home. */
  take(id: BoardId): void;
  /** He gets on. A board under his arm is hung on it, and stays there until he takes it. False when he cannot just now. */
  sit(on: Seat): boolean;
  /** Lies down in a hammock; `then` when it is dark. He gets up where he stood. */
  nap(at: V3, yaw: number, then: (out: RideEvent[]) => void): boolean;
  look(k: number): { man: Frame["man"]; board: LooseBoard };
};

const mix = (a: number, b: number, k: number): number => a + (b - a) * k;
const wrap = (a: number): number => Math.atan2(Math.sin(a), Math.cos(a));
/** Moves in which his feet are on something and his hands are his own. */
const STANDS: ReadonlySet<Move> = new Set<Move>(["ground", "land", "balance", "rest"]);
const SWIMS: ReadonlySet<Move> = new Set<Move>(["swim", "under"]);
/** What takes both his hands. */
const GRIPS: ReadonlySet<Move> = new Set<Move>(["hang", "climb", "zip", "swing", "mantle", "vault"]);
/** And those on the same ground in which they are not. In all the others he is off it. */
const ROLLS: ReadonlySet<Move> = new Set<Move>(["roll", "slide", "tumble"]);
/** Here, and a step to each side. */
const ROUND: readonly (readonly [number, number])[] = [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]];

export function createRoam(sea: Sea, rounds: readonly Round[], id: BoardId, make: MakeWalker, cut: () => void): Roam {
  const channels = createChannels(sea, rounds);
  const plank = createPlank(sea, channels, id);
  let mode: Mode = "surf";
  let solid: Solid | null = null;
  let man: Walker | null = null;
  /** The sea's clock at the step that is being taken. */
  let now = 0;
  const p: V3 = [0, 0, 0];
  const v: V3 = [0, 0, 0];
  let yaw = 0;
  const was = { p: [0, 0, 0] as V3, v: [0, 0, 0] as V3, yaw: 0 };
  let going: Passage | null = null;
  let seat: Seat | null = null;
  let seatedFor = 0;
  /** Where he stood when he got on, and where he will when he is off. */
  const beside = { p: [0, 0, 0] as V3, yaw: 0 };
  let leaves: { p: V3; yaw: number; time: number } | null = null;
  let hangs: Seat | null = null;
  let pose: WalkPose = makeWalkPose();
  let doing: Doing | null = null;
  /** What has to be done although the gesture for it was broken off. */
  let late: Then[] = [];
  let dark = 0;
  let night: { time: number; then: ((out: RideEvent[]) => void) | null } | null = null;
  let aboardFor = 0;
  let lies = 0;
  let under = 0;
  let fell = -99;
  const stuck = createStuck();
  let view = 0;
  const w = makeWater();
  const hit = makeTouch();
  const wall = makeTouch();
  let fetch: Fetch | null = null;

  // ---------------------------------------------------------------- the sea, for somebody in it

  function raw(x: number, z: number): number {
    // Up on the land the sea has nothing to say.
    if (sea.depth(x, z) < -1) return 0;
    let a = x;
    let b = z;
    for (let i = 0; i < 3; i++) {
      sea.at(a, b, now, w);
      const dx = x - w.x;
      const dz = z - w.z;
      if (Math.abs(dx) + Math.abs(dz) < 0.05) break;
      a += dx;
      b += dz;
    }
    return w.y;
  }
  /** Under a lip there are three heights, and a swimmer who was thrown from one to the other would be no swimmer: he follows. */
  let shown = 0;
  let off = 0;
  const level = (x: number, z: number): number => raw(x, z) + off;
  function follow(dt: number): void {
    const here = raw(p[0], p[2]);
    // Out where they are thirteen metres high it goes over him, and he comes up behind it: quickly, and not at once.
    const most = (5 + 3 * Math.abs(here - shown)) * dt;
    shown += Math.max(-most, Math.min(most, here - shown));
    off = shown - here;
  }

  const hold = (): void => {
    for (let i = 0; i < 3; i++) {
      was.p[i] = p[i];
      was.v[i] = v[i];
    }
    was.yaw = yaw;
  };
  const read = (): void => {
    if (!man) return;
    for (let i = 0; i < 3; i++) {
      p[i] = man.p[i];
      v[i] = man.v[i];
    }
    yaw = man.yaw;
  };
  const place = (q: V3, facing: number, speed: V3 = [0, 0, 0]): void => {
    if (!man) return;
    man.place([q[0], q[1], q[2]], facing, speed);
    man.carry = plank.at === "arm";
    fetch?.clear();
    read();
    shown = raw(p[0], p[2]);
    off = 0;
  };

  /** What his hand said on his way down a ladder, and by which view. `own`: how far he has turned the picture himself since then. */
  const said = { down: false, x: 0, y: 0, view: 0, own: 0 };
  /**
   * The view his hand is read by: the picture's own. Only on his way down a ladder that comes round behind him, and the key
   * that took him over the edge would mean "along it" half way, and "up" a little further down. As long as his hand stays as
   * it is, it goes on saying what it said: also when he is off it at its foot, where the picture still looks at the ladder and
   * the same key would take him up it again, until the picture has come round and says the same. Whoever turns it himself down
   * there says where he wants to: then only as long as it still looks at the ladder.
   */
  function readBy(hands: Steps): number {
    const same = said.down && Math.hypot(hands.x - said.x, hands.y - said.y) < 0.3;
    if (!man || !solid) said.down = false;
    else if (man.pose.move !== "climb" || man.line < 0 || solid.land.lines[man.line].k !== "ladder") {
      said.own += Math.abs(hands.lookX);
      said.down = same && Math.cos(view - said.view) < (said.own > 0.2 ? -0.5 : 0.7);
    } else if (!same) {
      said.own = 0;
      said.x = hands.x;
      said.y = hands.y;
      said.view = view;
      const d = view - man.yaw;
      said.down = Math.cos(d) * hands.y + Math.sin(d) * hands.x < -0.25;
    }
    return said.down ? said.view : view;
  }

  /** Under his right arm, its nose forward and its deck to his side. */
  function underArm(): void {
    const s = Math.sin(yaw);
    const c = Math.cos(yaw);
    plank.held("arm", [p[0] - c * 0.27, p[1] + 1, p[2] + s * 0.27], [s, 0.04, c], [c, 0, -s]);
  }

  // ---------------------------------------------------------------- off

  let about: Near | null = null;
  const DIRS = 16;
  function upFrom(r: Rider): Exit | null {
    if (!solid) return null;
    const [x, y, z] = r.p;
    const sky: V3 = [0, 1, 0];
    const chest: V3 = [x, y + 0.9, z];
    // Room for all of him, and not only over the middle of him. What stands nearer to him than he is wide pushes him away from
    // it: on the rim behind a house he would be back in the water before he had looked up, and in a corner he is held fast.
    const near = (about ??= createNear(solid));
    let looked = false;
    const room = (q: V3): boolean => {
      if (!looked) near.look(x - 2.5, y, z - 2.5, x + 2.5, y + ROAM.high + 2, z + 2.5);
      looked = true;
      return near.fits(q[0], q[1], q[2], LEGS.tall);
    };
    let best: Exit | null = null;
    let least = Infinity;
    for (let i = 0; i < DIRS; i++) {
      const an = (i / DIRS) * Math.PI * 2;
      const dx = Math.sin(an);
      const dz = Math.cos(an);
      for (const d of [0.7, 1.05, 1.4, ROAM.far]) {
        const qx = x + dx * d;
        const qz = z + dz * d;
        if (!solid.floor(qx, y + ROAM.high, qz, ROAM.high - ROAM.low, hit) || hit.n[1] < 0.85) continue;
        const h = hit.p[1] - y;
        // Straight ahead of him is better than behind his back.
        const score = d + h * 0.5 + (1 - (dx * r.f[0] + dz * r.f[2])) * 0.2;
        if (score >= least) continue;
        const q: V3 = [qx, hit.p[1], qz];
        if (solid.ray([q[0], q[1] + 0.2, q[2]], sky, LEGS.tall - 0.25, wall)) continue;
        // Up beside it, and then over the edge.
        if (solid.ray(chest, sky, Math.max(0.3, h + 0.5), wall)) continue;
        if (solid.ray([x, q[1] + 0.45, z], [dx, 0, dz], d, wall)) continue;
        if (!room(q)) continue;
        least = score;
        best = { k: "up", p: q };
      }
    }
    return best;
  }

  function sandFrom(r: Rider): Exit | null {
    if (!solid) return null;
    const [x, y, z] = r.p;
    const e = 2;
    const gx = sea.depth(x - e, z) - sea.depth(x + e, z);
    const gz = sea.depth(x, z - e) - sea.depth(x, z + e);
    const inland = Math.atan2(gx, gz);
    for (const turn of [0.5, -0.5, 1.1, -1.1, 1.8, -1.8, Math.PI]) {
      const an = inland + turn;
      const dir: V3 = [Math.sin(an), 0, Math.cos(an)];
      if (solid.ray([x, y + 0.9, z], dir, 1.5, wall)) continue;
      const qx = x + dir[0] * 1.15;
      const qz = z + dir[2] * 1.15;
      if (!solid.floor(qx, y + 0.8, qz, 2, hit) || hit.n[1] < 0.7) continue;
      return { k: "sand", p: [qx, hit.p[1], qz] };
    }
    return null;
  }

  function besideOf(r: Rider): Exit | null {
    const flat = Math.hypot(r.f[0], r.f[2]) || 1;
    // The way he looks, standing on it: to its right.
    for (const s of [1, -1]) {
      const x = r.p[0] - (r.f[2] / flat) * 0.8 * s;
      const z = r.p[2] + (r.f[0] / flat) * 0.8 * s;
      if (rounds.some((o) => Math.hypot(o.x - x, o.z - z) < o.r + LEGS.radius)) continue;
      return { k: "deep", p: [x, level(x, z) - LEGS.swimFrom, z] };
    }
    return null;
  }

  function exit(r: Rider, t: number): Exit | null {
    if (!solid || !man || mode !== "surf" || r.mode !== "ride" || Math.hypot(r.v[0], r.v[2]) > ROAM.glide) return null;
    now = t;
    const deep = sea.depth(r.p[0], r.p[2]) + r.p[1];
    const up = upFrom(r);
    // A steep beach is nothing to climb: he takes one step on it like on any other, and the board comes with him.
    const beach = up !== null && Math.abs(up.p[1] - solid.ground(up.p[0], up.p[2])) < 0.05;
    return (up && !beach ? up : null) ?? (deep < ROAM.stand ? sandFrom(r) : null) ?? up ?? besideOf(r);
  }

  function leave(r: Rider, to: Exit, t: number, out: RideEvent[]): boolean {
    if (!solid || !man || mode !== "surf") return false;
    now = t;
    mode = "foot";
    for (let i = 0; i < 3; i++) {
      p[i] = r.p[i];
      v[i] = r.v[i];
    }
    yaw = Math.atan2(r.f[0], r.f[2]);
    hold();
    pose = makeWalkPose();
    const h = to.p[1] - p[1];
    const facing = Math.atan2(to.p[0] - p[0], to.p[2] - p[2]);
    const up = to.k === "up";
    going = {
      k: up ? "off-up" : to.k === "sand" ? "off-sand" : "off-deep",
      time: 0,
      total: up ? 0.5 + 0.28 * Math.max(0, h - 0.5) : to.k === "sand" ? ROAM.offSand : ROAM.offDeep,
      from: [...p],
      to: [...to.p],
      yaw,
      // In the water he goes on looking where he looked.
      turn: to.k === "deep" ? yaw : facing,
      arc: up ? 0.12 : to.k === "sand" ? 0.16 : 0.1,
      speed: to.k === "sand" ? Math.min(1.6, 0.5 + Math.hypot(v[0], v[2]) * 0.4) : 0,
      side: sideOf(to.p),
      grip: up ? gripsOn(to.p, facing) : [null, null],
      over: false,
    };
    // On sand it stays under his feet until he has bent down for it. Otherwise it is on its own from now on.
    if (to.k === "sand") plank.held("feet", [...p], [...r.f], [...r.n]);
    else plank.float(p[0], p[2], t, yaw, Math.min(1, Math.hypot(v[0], v[2])) * 0.4);
    stopDoing();
    lies = under = 0;
    out.push({ k: "mode", mode: "foot" }, { k: "board", did: "off" });
    return true;
  }

  const sideOf = (q: V3): -1 | 1 => ((q[0] - p[0]) * -Math.cos(yaw) + (q[2] - p[2]) * Math.sin(yaw) >= 0 ? 1 : -1);

  /** Both hands on the edge of what he climbs on to. */
  function gripsOn(q: V3, facing: number): [V3, V3] {
    const s = Math.sin(facing);
    const c = Math.cos(facing);
    let d = 0;
    // Back from where he will stand, to where it ends.
    while (d < 1.6 && solid && solid.floor(q[0] - s * (d + 0.08), q[1] + 0.1, q[2] - c * (d + 0.08), 0.25, hit)) d += 0.08;
    const x = q[0] - s * d;
    const z = q[2] - c * d;
    return [
      [x + c * 0.22, q[1], z - s * 0.22],
      [x - c * 0.22, q[1], z + s * 0.22],
    ];
  }

  // ---------------------------------------------------------------- on

  function runOn(): void {
    if (!man) return;
    const fast = Math.hypot(v[0], v[2]);
    const way = fast > 0.8 ? Math.atan2(v[0], v[2]) : yaw;
    going = {
      k: "run-on",
      time: 0,
      total: ROAM.runOn,
      from: [...p],
      to: [...p],
      yaw,
      turn: way,
      arc: 0.34,
      speed: Math.max(ROAM.least, Math.min(ROAM.most, fast + ROAM.push)),
      side: 1,
      grip: [null, null],
      over: false,
    };
    stopDoing();
    pose = makeWalkPose();
    pose.carry = true;
  }

  function climb(): boolean {
    if (!man || going || night) return false;
    if (plank.at === "arm") {
      // He fell in with it: it has come up beside him.
      plank.float(p[0] - Math.cos(yaw) * 0.8, p[2] + Math.sin(yaw) * 0.8, now, yaw, 0);
    }
    if (plank.at !== "water") return false;
    const { yaw: nose } = plank.rest();
    const dx = p[0] - plank.p[0];
    const dz = p[2] - plank.p[2];
    going = {
      k: "climb-on",
      time: 0,
      total: ROAM.climbOn,
      from: [...p],
      to: [...plank.p],
      yaw,
      turn: nose,
      arc: 0,
      speed: 0,
      side: dx * -Math.cos(nose) + dz * Math.sin(nose) >= 0 ? 1 : -1,
      grip: [null, null],
      over: false,
    };
    man.carry = false;
    stopDoing();
    pose = makeWalkPose();
    pose.wet = 1;
    return true;
  }

  /** One step of getting on or off. */
  function pass(q: Passage, t: number, dt: number, out: RideEvent[]): Aboard | null {
    q.time += dt;
    const k = Math.min(1, q.time / q.total);
    const before: V3 = [...p];
    yaw = wrap(q.yaw + wrap(q.turn - q.yaw) * smooth01(0, 0.7, k));
    if (q.k === "nap") {
      const m = smooth01(0.05, 0.4, k);
      for (let i = 0; i < 3; i++) p[i] = mix(q.from[i], q.to[i], m);
      if (plank.at === "arm") underArm();
      else plank.step(t, dt, p, null, out);
    } else if (q.k === "run-on") {
      if (k < 0.3) {
        p[0] += v[0] * dt;
        p[2] += v[2] * dt;
        underArm();
      } else {
        if (!q.over) {
          q.over = true;
          q.from = [...p];
          plank.float(p[0] + Math.sin(q.turn) * 1.05, p[2] + Math.cos(q.turn) * 1.05, t, q.turn, q.speed);
          out.push({ k: "splash", size: Math.min(0.5, q.speed / 14) });
        } else plank.step(t, dt, p, null, out);
        const m = (k - 0.3) / 0.7;
        for (let i = 0; i < 3; i++) p[i] = mix(q.from[i], plank.p[i], m);
        p[1] += q.arc * 4 * m * (1 - m);
      }
    } else if (q.k === "climb-on") {
      plank.step(t, dt, p, null, out);
      const flat = smooth01(0.1, 0.75, k);
      const up = smooth01(0, 0.62, k);
      p[0] = mix(q.from[0], plank.p[0], flat);
      p[1] = mix(q.from[1], plank.p[1], up);
      p[2] = mix(q.from[2], plank.p[2], flat);
    } else {
      if (q.k === "off-deep") q.to[1] = level(q.to[0], q.to[2]) - LEGS.swimFrom;
      const up = q.k === "off-up";
      const flat = up ? smooth01(0.35, 1, k) : smooth01(0, 0.85, k);
      const high = up ? smooth01(0, 0.7, k) : q.k === "off-deep" ? smooth01(0.25, 1, k) : k;
      p[0] = mix(q.from[0], q.to[0], flat);
      p[1] = mix(q.from[1], q.to[1], high) + q.arc * 4 * k * (1 - k);
      p[2] = mix(q.from[2], q.to[2], flat);
      if (q.k === "off-sand") {
        if (k >= 0.35) underArm();
        else plank.held("feet", plank.p, plank.f, plank.n);
      } else plank.step(t, dt, p, null, out);
    }
    for (let i = 0; i < 3; i++) v[i] = (p[i] - before[i]) / dt;
    pose.move = q.k === "nap" ? "rest" : q.k === "off-up" && q.to[1] - q.from[1] > 0.9 ? "mantle" : "mount";
    pose.k = k;
    pose.time = q.time;
    pose.side = q.side;
    pose.speed = Math.hypot(v[0], v[2]);
    pose.rise = v[1];
    pose.grip = pose.move === "mantle" ? q.grip : [null, null];
    pose.ledge = pose.move === "mantle" ? q.to[1] - q.from[1] : 0;
    pose.carry = plank.at === "arm";
    if (k < 1) return null;
    going = null;
    if (q.k === "nap") {
      // He stands beside it again, and nobody has seen how: the picture must not glide there.
      place(q.from, q.yaw);
      hold();
      cut();
      return null;
    }
    if (q.k === "run-on" || q.k === "climb-on") {
      const r = plank.rest();
      mode = "surf";
      aboardFor = 0;
      plank.held("feet", [...plank.p], [...plank.f], [...plank.n]);
      out.push({ k: "board", did: "on" }, { k: "mode", mode: "surf" });
      return { a: r.a, b: r.b, fx: Math.sin(q.turn), fz: Math.cos(q.turn), speed: q.speed };
    }
    place(q.to, q.turn, [Math.sin(q.turn) * q.speed, 0, Math.cos(q.turn) * q.speed]);
    // He has come over the sea: where he walked before that is no place to be brought back to.
    stuck.forget();
    return null;
  }

  // ---------------------------------------------------------------- carried by something

  function hang(): void {
    if (!hangs) return;
    const on = plank.at === "rack" ? hangs.board() : null;
    if (on) plank.held("rack", on.p, on.f, on.n);
    else hangs = null;
  }
  function sit(on: Seat): boolean {
    if (!man || mode !== "foot" || going || night || seat || !STANDS.has(man.pose.move)) return false;
    stopDoing();
    seat = on;
    seatedFor = 0;
    leaves = null;
    for (let i = 0; i < 3; i++) beside.p[i] = p[i];
    beside.yaw = yaw;
    if (plank.at === "arm" && on.board()) {
      hangs = on;
      plank.at = "rack";
      man.carry = false;
      hang();
    }
    pose = makeWalkPose();
    lies = under = 0;
    return true;
  }
  /** Nobody asked him: he is somewhere else now. */
  function unseat(): void {
    if (!leaves) seat?.gone();
    seat = null;
    leaves = null;
  }
  function carried(on: Seat, hands: Steps, act: boolean, dt: number, out: RideEvent[]): void {
    seatedFor += dt;
    let off: Off | null = null;
    if (leaves) leaves.time += dt;
    // The press that got him on, and the second one of a double press, do not get him off again. It waits until he sits.
    else off = on.step(seatedFor < ROAM.seatOn ? LAP : hands, act && seatedFor > ROAM.seatOn + 0.1, dt, out);
    const k = leaves ? 1 - Math.min(1, leaves.time / ROAM.seatOff) : Math.min(1, seatedFor / ROAM.seatOn);
    const m = smooth01(0, 1, k);
    const by = leaves ?? beside;
    for (let i = 0; i < 3; i++) {
      p[i] = mix(by.p[i], on.p[i], m);
      v[i] = on.v[i];
    }
    yaw = wrap(by.yaw + wrap(on.yaw - by.yaw) * m);
    pose.k = k;
    pose.time += dt;
    pose.speed = Math.hypot(v[0], v[2]);
    pose.rise = v[1];
    pose.carry = plank.at === "arm";
    on.pose(pose);
    if (off?.v) {
      // Head first.
      seat = null;
      place(off.p, off.yaw, off.v);
      if (off.hard) man?.trip?.(off.hard);
    } else if (off) leaves = { p: [...off.p], yaw: off.yaw, time: 0 };
    else if (leaves && k <= 0) {
      seat = null;
      place(leaves.p, leaves.yaw);
      leaves = null;
    }
    if (plank.at === "arm") underArm();
  }

  // ---------------------------------------------------------------- his hands and the board

  function gesture(name: Gesture, seconds: number, at = 0, then?: Then, must = false): void {
    stopDoing();
    doing = { name, time: 0, total: seconds, at, then: then ?? null, must, up: false };
  }
  function stopDoing(): void {
    if (doing?.then && doing.must) late.push(doing.then);
    doing = null;
  }
  function settle(out: RideEvent[]): void {
    stopDoing();
    const all = late;
    late = [];
    for (const f of all) f(out);
  }

  const close = (): boolean => {
    // Who swims beside one that lies on something cannot bend down for it. For him it is away, and comes when he whistles.
    if (plank.at !== "water" && (!man || SWIMS.has(man.pose.move))) return false;
    const flat = Math.hypot(plank.p[0] - p[0], plank.p[2] - p[2]);
    if (plank.at === "water") return flat < PLANK.swimReach && Math.abs(plank.p[1] - p[1]) < 2.2;
    // It stands on its tail: that is what is by his feet, not the middle of it.
    return (plank.at === "ground" || plank.at === "rack") && flat < PLANK.reach && Math.abs(plank.p[1] - p[1] - 0.6) < 1.7;
  };

  const takes = (): void =>
    gesture("pick", 0.45, 0.2, (out) => {
      if (plank.at !== "ground" && plank.at !== "rack" && plank.at !== "water") return;
      // He has gone up a ladder meanwhile.
      if (man && GRIPS.has(man.pose.move)) return;
      underArm();
      if (man) man.carry = true;
      out.push({ k: "board", did: "pick" });
    });

  function board(t: number, out: RideEvent[]): ReturnType<Roam["board"]> {
    if (!man || !solid || going || night || seat || doing?.then || mode !== "foot") return null;
    now = t;
    const { move } = man.pose;
    if (plank.at === "arm") {
      if (!STANDS.has(move)) return null;
      const how = setdown(solid, plank.id, p, yaw, stands);
      if (!how) {
        gesture("shake", 0.6);
        return "no-room";
      }
      gesture("put", 0.5, 0.24, (o) => {
        if (plank.at !== "arm") return;
        plank.set(how, "ground");
        if (man) man.carry = false;
        o.push({ k: "board", did: "put" });
      });
      doing!.up = how.stands;
      return "put";
    }
    if (close()) {
      if (plank.at === "water" && (SWIMS.has(move) || sea.depth(p[0], p[2]) > ROAM.wade - 0.1)) return climb() ? "mount" : null;
      if (!STANDS.has(move)) return null;
      takes();
      return "pick";
    }
    if (plank.coming) return null;
    gesture("whistle", 0.7);
    out.push({ k: "board", did: "whistle" });
    const { p: q } = plank;
    // It stands on its tail, or lies: by his knees either way.
    const by = Math.hypot(q[0] - p[0], q[2] - p[2]) < PLANK.by && Math.abs(q[1] - p[1] - 0.6) < 1.7 && !him.wet && (fetch?.clears(p, [q[0], p[1], q[2]]) ?? false);
    // Near him already it hangs on where it hangs.
    if (!by) hangs = null;
    plank.call(t, p, him, by);
    return "whistle";
  }

  let racks: readonly Spot[] = [];
  let camera: { p: V3; dir: V3 } | null = null;
  let stands: (q: V3) => boolean = () => false;
  const eye: V3 = [0, 0, 0];
  const line: V3 = [0, 0, 0];
  /** Is it in the picture? Nothing may appear there. */
  const sees = (q: V3): boolean => {
    let dir = camera?.dir;
    if (camera) for (let i = 0; i < 3; i++) eye[i] = camera.p[i];
    else {
      dir = [Math.sin(view), 0, Math.cos(view)];
      eye[0] = p[0];
      eye[1] = p[1] + ROAM.eye;
      eye[2] = p[2];
      // With his back to a wall it is taken from before that.
      const back = solid?.ray(eye, [-dir[0], 0, -dir[2]], ROAM.lens, wall, true) ? Math.max(0, wall.d - 0.2) : ROAM.lens;
      eye[0] -= dir[0] * back;
      eye[2] -= dir[2] * back;
    }
    for (let i = 0; i < 3; i++) line[i] = q[i] - eye[i];
    const d = Math.hypot(line[0], line[1], line[2]);
    if (d < ROAM.blocks) return true;
    if (d > ROAM.sight || line[0] * dir![0] + line[1] * dir![1] + line[2] * dir![2] < ROAM.wide * d) return false;
    for (let i = 0; i < 3; i++) line[i] /= d;
    return !solid?.ray(eye, line, d - 0.35, wall, true);
  };
  const him: Whistler = {
    get wet() {
      return man !== null && (SWIMS.has(man.pose.move) || level(p[0], p[2]) - p[1] > ROAM.wet);
    },
    sees,
    bare: (x, z) => !ROUND.some(([dx, dz]) => solid?.ray([x + dx * ROAM.clear, 0.3, z + dz * ROAM.clear], [0, 1, 0], ROAM.sky, wall)),
    find: (waited) => fetch?.look(p, view, waited, racks) ?? null,
  };

  // ---------------------------------------------------------------- when it goes wrong

  function darken(then: (out: RideEvent[]) => void): void {
    if (!night) night = { time: 0, then };
  }

  /** The nearest place at the water's edge where a board can stand, and he beside it. */
  function toBeach(out: RideEvent[]): void {
    let best: Spot | null = null;
    let near = Infinity;
    for (const s of racks) {
      const d = Math.hypot(s.p[0] - p[0], s.p[2] - p[2]);
      if (d < near) {
        near = d;
        best = s;
      }
    }
    const q: V3 = best ? [best.p[0] + Math.sin(best.yaw) * 1.5, best.p[1], best.p[2] + Math.cos(best.yaw) * 1.5] : [-68, 0, -40];
    if (solid && solid.floor(q[0], (best ? q[1] : 40) + 1.2, q[2], 60, hit)) q[1] = hit.p[1];
    place(q, best ? best.yaw : 0);
    if (plank.at !== "arm" && best) plank.set(racked(plank.id, best), "rack");
    void out;
  }

  /** He stands there again, unless it has just gone wrong from there: twice from the same place is once too often. */
  function again(q: V3 | null, out: RideEvent[]): void {
    if (!man || !solid) return;
    const good = q && Number.isFinite(q[0] + q[1] + q[2]) && now - fell > 25 && solid.floor(q[0], q[1] + 0.6, q[2], 1.4, hit) && level(q[0], q[2]) < q[1] + 0.9;
    fell = now;
    if (good) place([q[0], q[1], q[2]], yaw);
    else toBeach(out);
    lies = under = 0;
    hold();
    cut();
  }
  /** After a fall: the last good place he stood on. */
  const bring = (out: RideEvent[]): void => again(man && man.safe, out);
  /** Out of a corner: the last good place he came away from. Where he stood last may well be the corner itself. */
  const free = (out: RideEvent[]): void => again(man && stuck.back(man.p), out);

  /** It should not be possible. If it is, the beach is still there. */
  function lost(out: RideEvent[]): void {
    if (Number.isFinite(p[0] + p[1] + p[2] + v[0] + v[1] + v[2] + yaw) && p[1] > -70) return;
    unseat();
    for (let i = 0; i < 3; i++) p[i] = Number.isFinite(was.p[i]) ? was.p[i] : 0;
    toBeach(out);
    hold();
    cut();
  }

  return {
    get mode() {
      return mode;
    },
    get landed() {
      return man !== null;
    },
    get man() {
      return man;
    },
    plank,
    p,
    v,
    get yaw() {
      return yaw;
    },
    get move() {
      return going || seat ? pose.move : (man?.pose.move ?? "ground");
    },
    get busy() {
      return going !== null || night !== null;
    },
    get seated() {
      return seat !== null;
    },
    get hangs() {
      return hangs;
    },
    get aboardFor() {
      return aboardFor;
    },
    get dark() {
      return dark;
    },
    get racks() {
      return racks;
    },
    set racks(list) {
      racks = list;
    },
    get camera() {
      return camera;
    },
    set camera(c) {
      camera = c;
    },
    get stands() {
      return stands;
    },
    set stands(f) {
      stands = f;
    },
    land(s) {
      solid = s;
      about = null;
      fetch = createFetch({ solid: s, sees, stands: (q) => stands(q), place: (q, facing) => setdown(s, plank.id, q, facing), ends: () => [boardOf(plank.id).size.tail, boardOf(plank.id).size.nose], rack: (r) => racked(plank.id, r) });
      const had = man;
      man = make({ solid: s, water: level });
      if (had) man.place([...had.p], had.yaw, [...had.v]);
    },
    level,
    exit,
    leave,
    beached(r, lean) {
      if (!man || r.mode !== "ride") return false;
      if (r.ashore) return true;
      if (aboardFor < ROAM.grace) return false;
      if (sea.depth(r.p[0], r.p[2]) + r.p[1] > ROAM.shallow || Math.hypot(r.v[0], r.v[2]) > ROAM.glide) return false;
      // Whoever leans on the jet with the open water before him is on his way out.
      const e = 4;
      const out = (sea.depth(r.p[0] + e, r.p[2]) - sea.depth(r.p[0] - e, r.p[2])) * r.f[0] + (sea.depth(r.p[0], r.p[2] + e) - sea.depth(r.p[0], r.p[2] - e)) * r.f[2];
      return !(lean > 0.3 && out > 0.05);
    },
    afloat(dt) {
      aboardFor += dt;
      dark = Math.max(0, dark - dt / ROAM.darkDown);
    },
    step(hands, seen, act, t, dt, out) {
      if (!man || !solid) return null;
      now = t;
      view = seen;
      hold();
      channels.warm();
      if (late.length > 0) {
        const all = late;
        late = [];
        for (const f of all) f(out);
      }
      if (doing) {
        doing.time += dt;
        if (doing.then && doing.time >= doing.at) {
          const { then } = doing;
          doing.then = null;
          then(out);
        }
        if (doing && doing.time >= doing.total) doing = null;
      }
      const wasDark = night !== null;
      if (night) turnDark(dt, out);
      else dark = Math.max(0, dark - dt / ROAM.darkDown);
      if (going) {
        const up = pass(going, t, dt, out);
        if (going || mode === "surf") return up;
      }
      follow(dt);
      const can = !wasDark && !night;
      if (seat) {
        carried(seat, can ? hands : LAP, can && act, dt, out);
        if (plank.at !== "arm" && !hangs) plank.step(t, dt, p, him, out);
        hang();
        lost(out);
        return null;
      }
      const by = readBy(hands);
      const s = Math.sin(by);
      const c = Math.cos(by);
      let x = can ? s * hands.y - c * hands.x : 0;
      let z = can ? c * hands.y + s * hands.x : 0;
      const l = Math.hypot(x, z);
      if (l > 1) {
        x /= l;
        z /= l;
      }
      const h: WalkHands = { x, z, run: can && hands.run, jump: can && hands.jump, down: can && hands.down, act: can && act };
      const n = out.length;
      man.step(h, dt, out);
      const { move } = man.pose;

      // The sea moves him, as it moves everything in it.
      if (SWIMS.has(move)) {
        sea.state(man.p[0], man.p[2], t, w);
        const churn = move === "under" ? 0 : smooth01(2.6, 0.4, Math.abs(w.sigma)) * smooth01(-0.25, 0.4, w.B) * smooth01(0.4, 1.6, w.H);
        const push = Math.min(3.6, w.c * 0.45) * churn * dt;
        man.p[0] += w.nx * push;
        man.p[2] += w.nz * push;
        const far = Math.hypot(man.p[0], man.p[2]);
        if (far > ROAM.edge) {
          const home = (5 * Math.min(1, (far - ROAM.edge) / 30) * dt) / far;
          man.p[0] -= man.p[0] * home;
          man.p[2] -= man.p[2] * home;
        }
      }
      read();
      fetch?.walked(p, yaw, STANDS.has(move), !STANDS.has(move) && !ROLLS.has(move));

      // ---------- the board ----------
      if (plank.at === "arm") {
        underArm();
        const deep = sea.depth(p[0], p[2]);
        if (!night && (SWIMS.has(move) || (deep > ROAM.wade && p[1] < level(p[0], p[2]) - 0.5))) {
          if (SWIMS.has(move)) climb();
          else {
            const e = 3;
            const way = Math.hypot(v[0], v[2]) > 0.8 ? Math.atan2(v[0], v[2]) : yaw;
            const outward = sea.depth(p[0] + Math.sin(way) * e, p[2] + Math.cos(way) * e) - deep;
            // Not on his way up the beach.
            if (outward > -0.12 || deep > ROAM.wade + 0.35) runOn();
          }
        }
      } else {
        plank.step(t, dt, p, him, out);
        hang();
      }

      // ---------- falls ----------
      for (let i = n; i < out.length; i++) {
        const e = out[i];
        if (e.k === "tumble" && e.hard > ROAM.tooHard) lies = 1e-6;
      }
      if (lies > 0) {
        lies += dt;
        if (lies > ROAM.lies) darken(bring);
      }
      under = move === "under" ? under + dt : 0;
      if (under > ROAM.breath) darken(bring);
      if (stuck.step(man, h, dt)) darken(free);
      lost(out);
      return null;
    },
    board,
    climb: () => climb(),
    get near() {
      // Hanging from an edge or on a ladder he has no hand free for what lies there. What floats at its foot he can get on to.
      return close() && (plank.at === "water" || !man || !GRIPS.has(man.pose.move));
    },
    gesture,
    settle,
    darken,
    aboard() {
      mode = "surf";
      going = null;
      unseat();
      hangs = null;
      // Whatever was to happen to him in the dark on land does not come after him out here.
      night = null;
      stopDoing();
      aboardFor = 0;
      lies = under = 0;
      if (man) man.carry = false;
      plank.held("feet", plank.p, plank.f, plank.n);
    },
    sit,
    take(next) {
      plank.id = next;
      if (!man || mode !== "foot") return;
      hangs = null;
      underArm();
      man.carry = true;
    },
    nap(at, facing, then) {
      if (!man || going || night || seat) return false;
      going = {
        k: "nap", time: 0, total: 1.7, from: [...p], to: [...at], yaw, turn: facing, arc: 0, speed: 0, side: 0, grip: [null, null], over: false,
      };
      pose = makeWalkPose();
      stopDoing();
      // Dark first when he lies down, and up again before it is light.
      night = { time: -0.95, then };
      return true;
    },
    stand(q, facing) {
      mode = "foot";
      going = null;
      unseat();
      place(q, facing);
      hold();
      cut();
    },
    arrive(q, facing, out, leave = false) {
      if (!man) return;
      if (mode === "surf") out.push({ k: "mode", mode: "foot" });
      // Also the one he is just getting on to: it floats beside him, but he has not put it down.
      const his = plank.at === "arm" || plank.at === "feet" || going?.k === "climb-on" || going?.k === "run-on";
      mode = "foot";
      going = null;
      night = null;
      unseat();
      stopDoing();
      lies = under = 0;
      place(q, facing);
      if (!leave || his) {
        hangs = null;
        underArm();
        man.carry = true;
      }
      hold();
      cut();
    },
    look(k) {
      const from = going || seat ? pose : (man?.pose ?? pose);
      const shows = doing ? { name: doing.name, k: Math.min(1, doing.time / doing.total), up: doing.up } : from.gesture;
      const shown: WalkPose = { ...from, carry: plank.at === "arm", gesture: shows };
      seat?.look?.(k, shown);
      return {
        man: {
          pos: [mix(was.p[0], p[0], k), mix(was.p[1], p[1], k), mix(was.p[2], p[2], k)],
          vel: [mix(was.v[0], v[0], k), mix(was.v[1], v[1], k), mix(was.v[2], v[2], k)],
          yaw: wrap(was.yaw + wrap(yaw - was.yaw) * k),
          pose: shown,
        },
        board: plank.look(k),
      };
    },
  };

  function turnDark(dt: number, out: RideEvent[]): void {
    if (!night) return;
    night.time += dt;
    dark = Math.max(0, Math.min(1, Math.max(dark, night.time / ROAM.darkUp)));
    if (night.then && night.time >= ROAM.darkUp) {
      const { then } = night;
      night.then = null;
      then(out);
    }
    if (night.time >= ROAM.darkUp + ROAM.darkHold) night = null;
  }
}
/** Hands that do nothing: it is dark. */
const LAP: Steps = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false };

/** How a board stands in a rack. */
export const racked = (id: BoardId, s: Spot): { p: V3; f: V3; n: V3 } => standing(id, s.p[0], s.p[1], s.p[2], s.yaw);
