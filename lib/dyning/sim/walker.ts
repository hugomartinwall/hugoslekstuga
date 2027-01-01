/**
 * He walks, runs, jumps, climbs and swims.
 *
 * One body, one move at a time (types.ts, Move), stepped at 120 a second by
 * whoever owns the clock. Pure: the same hands in the same world give the
 * same run to the last bit. This file keeps what is true in every move, the
 * clocks, the sea, what he remembers, and hands the step to the move he is
 * in; the moves are in sim/walk/.
 *
 * What he can do is told by content/legs.ts, and the island is built by
 * it. What the help he gets is, nobody is told: a jump that comes a tenth
 * of a second late, a direction that is two degrees off.
 */
import { LEGS } from "../content/legs";
import type { Solid } from "../land/solid";
import type { RideEvent, V3, WalkPose } from "../types";
import { makeWalkPose } from "./afoot";
import { airStep } from "./walk/air";
import { BANK, clamp, FEEL, FLOATS, go, near1, speedOf, wrap, type Body } from "./walk/body";
import { climbStep } from "./walk/climb";
import { groundStep, landStep, rollStep, slideStep, tumbleStep } from "./walk/ground";
import { hangStep, mantleStep, vaultStep, wallupStep } from "./walk/hands";
import { balanceStep, createLines, ropeStep, swingStep, zipStep } from "./walk/lines";
import { createNear, makeEdge, makeUnder, makeWall } from "./walk/near";
import { posing } from "./walk/pose";
import { wallrunStep } from "./walk/walls";
import { afloat, bottom, swimStep, underStep } from "./walk/water";

export type WalkWorld = {
  solid: Solid;
  /** The height of the sea there, now, m. */
  water(x: number, z: number): number;
};

/** Where to, in the world, its length 0..1, and what is held. */
export type WalkHands = { x: number; z: number; run: boolean; jump: boolean; down: boolean; act: boolean };

export type Walker = {
  /** His feet, m. In the water they hang there: his hips are 1.1 over them, always. */
  readonly p: V3;
  readonly v: V3;
  /** 0 looks south, grows towards the east. */
  readonly yaw: number;
  readonly pose: WalkPose;
  /** The board is under his arm. Set by the rules. */
  carry: boolean;
  /** The last good, level place he stood on. */
  readonly safe: V3;
  /** Standing about, doing nothing. */
  readonly still: boolean;
  /** He fell too far, or too hard: he lies there until `place` puts him elsewhere. */
  readonly out: boolean;
  /** Moves that flowed into each other, now: nought when nothing does. */
  readonly flow: number;
  /** Which of land.lines he is on or hangs from, -1 none. For a rope that moves with him. */
  readonly line: number;
  /** How deep the water is where he is, m. */
  readonly depth: number;
  /** How tall he makes himself now, m. */
  readonly tall: number;
  /**
   * There is something at his sides, or was a moment ago: a wall, a rock, a
   * pile in the water. Or he slides, and the ground itself is in his way.
   * The real one always says it; legs made for a suite need not.
   */
  readonly rubs?: boolean;
  /**
   * Something knocks his legs away: he goes head over heels with the speed he
   * has, now, or when he comes down if he is in the air. In the water and
   * where he holds on with his hands nothing comes of it. How badly: 12 to 20.
   * The real one always has it; legs made for a suite need not.
   */
  trip?(hard?: number): void;
  place(p: V3, yaw: number, v?: V3): void;
  step(h: WalkHands, dt: number, out: RideEvent[]): void;
};

const DEEP_UNDER = -1000;

export function createWalker(world: WalkWorld): Walker {
  const near = createNear(world.solid);
  const pose = makeWalkPose();
  const idle: WalkHands = { x: 0, z: 0, run: false, jump: false, down: false, act: false };
  const b: Body = {
    world,
    near,
    ahead: createNear(world.solid),
    lines: createLines(world.solid.land),
    p: [0, 0, 0],
    v: [0, 0, 0],
    yaw: 0,
    shown: 0,
    move: "ground",
    begun: false,
    time: 0,
    k: 0,
    carry: false,
    out: false,
    hands: idle,
    dt: 1 / 120,
    tell: [],
    len: 0,
    dx: 0,
    dz: 1,
    asked: 0,
    downFor: 9,
    wasJump: false,
    wasDown: false,
    tall: LEGS.tall,
    under: makeUnder(),
    slope: 0,
    lifts: 0,
    grace: 0,
    from: 0,
    top: 0,
    pace: 0,
    jumped: false,
    off: [0, 0, 0],
    lift: 0,
    straight: 0,
    plant: 0,
    wind: BANK.breath,
    insist: 0,
    trips: 0,
    halt: 0,
    turn: 0,
    wall: makeWall(),
    wallFor: 9,
    rubFor: 9,
    before: [0, 0, 0],
    ran: { x: 0, z: 0, on: false },
    kicked: { x: 0, z: 0, on: false },
    loose: 0,
    lock: 0,
    lockLine: -1,
    lockLineFor: 0,
    edge: makeEdge(),
    a: [0, 0, 0],
    c: [0, 0, 0],
    span: 1,
    arc: 0,
    exit: 0,
    hop: false,
    slip: [0, 0, 0],
    slipV: [0, 0, 0],
    came: [0, 0, 0],
    side: 0,
    line: -1,
    s: 0,
    way: 1,
    pace2: 0,
    angle: 0,
    omega: 0,
    hang: "edge",
    climbs: "ladder",
    tree: -1,
    lean: 0,
    q: [0, 0, 0],
    stuck: 0,
    steepFor: 0,
    stride: 0,
    foot: 0,
    flip: 0,
    spin: 0,
    dive: false,
    over: 0,
    wet: 0,
    puff: 0,
    shock: 0,
    flow: 0,
    flowFor: 9,
    sea: DEEP_UNDER,
    seaWas: DEEP_UNDER,
    depth: 0,
    breath: 0,
    sunk: false,
    safe: [0, 0, 0],
    safeFor: 0,
    still: 0,
  };
  const { p, v } = b;

  function sea(): void {
    b.seaWas = b.sea;
    // Higher up than any wave comes, nobody asks for one.
    b.sea = p[1] < 9 || b.dive ? world.water(p[0], p[2]) : DEEP_UNDER;
    if (!Number.isFinite(b.sea)) b.sea = DEEP_UNDER;
    if (b.seaWas < -900) b.seaWas = b.sea;
  }

  function place(at: V3, yaw: number, going?: V3): void {
    for (let i = 0; i < 3; i++) {
      p[i] = at[i];
      v[i] = going ? going[i] : 0;
      b.slip[i] = b.slipV[i] = 0;
    }
    b.yaw = b.shown = yaw;
    b.out = false;
    b.tall = LEGS.tall;
    b.asked = 0;
    b.grace = 0;
    b.lift = 0;
    b.plant = 0;
    b.wind = BANK.breath;
    b.straight = 0;
    b.insist = 0;
    b.trips = 0;
    b.lifts = 0;
    b.slope = 0;
    b.lock = 0;
    b.lockLineFor = 0;
    b.loose = 0;
    b.wallFor = 9;
    b.rubFor = 9;
    b.ran.on = b.kicked.on = false;
    b.flip = b.spin = b.over = 0;
    b.dive = false;
    b.shock = 0;
    b.flow = 0;
    b.flowFor = 9;
    b.stuck = 0;
    b.steepFor = 0;
    b.breath = 0;
    b.safeFor = 0;
    b.jumped = false;
    b.line = -1;
    b.sea = DEEP_UNDER;
    near.refresh(p);
    b.lines.refresh(p);
    sea();
    b.from = b.top = p[1];
    b.pace = speedOf(b);
    b.under.h = p[1];
    if (near.under(p[0], p[1], p[2], 0.2, 0.45, 0.45, b.under)) {
      p[1] = b.under.h;
      b.from = b.top = p[1];
      b.depth = Math.max(0, b.sea - b.under.h);
      go(b, "ground");
      if (b.depth > LEGS.swimFrom) {
        afloat(b);
        p[1] = Math.max(b.under.h, b.sea - FLOATS);
      }
    } else if (b.sea > p[1]) {
      b.depth = b.sea - bottom(b, b.sea);
      afloat(b);
    } else go(b, "air");
    for (let i = 0; i < 3; i++) b.safe[i] = p[i];
    posing(b, pose, b.shown);
  }

  function remember(dt: number): void {
    if (b.move !== "ground" || b.under.steep > 0.32 || b.depth > 0.3 || b.plant > 0 || b.stuck > 0) {
      b.safeFor = 0;
      return;
    }
    b.safeFor += dt;
    if (b.safeFor < 0.25) return;
    b.safeFor = 0.05;
    const h = b.under.h;
    for (let i = 0; i < 4; i++) {
      const y = near.height(p[0] + (i < 2 ? (i ? 0.6 : -0.6) : 0), h, p[2] + (i > 1 ? (i === 2 ? 0.6 : -0.6) : 0), 0.05, 0.4, 0.4);
      if (y === -Infinity) return;
    }
    b.safe[0] = p[0];
    b.safe[1] = h;
    b.safe[2] = p[2];
  }

  /** One step of whatever he is busy with. */
  function act(): void {
    switch (b.move) {
      case "ground":
        groundStep(b);
        break;
      case "air":
        airStep(b);
        break;
      case "land":
        landStep(b);
        break;
      case "roll":
        rollStep(b);
        break;
      case "slide":
        slideStep(b);
        break;
      case "tumble":
        tumbleStep(b);
        break;
      case "wallrun":
        wallrunStep(b);
        break;
      case "wallup":
        wallupStep(b);
        break;
      case "hang":
        if (b.hang === "edge") hangStep(b);
        else ropeStep(b);
        break;
      case "mantle":
        mantleStep(b);
        break;
      case "vault":
        vaultStep(b);
        break;
      case "climb":
        climbStep(b);
        break;
      case "balance":
        balanceStep(b);
        break;
      case "zip":
        zipStep(b);
        break;
      case "swing":
        swingStep(b);
        break;
      case "swim":
        swimStep(b);
        break;
      case "under":
        underStep(b);
        break;
      default:
        go(b, "ground");
    }
  }

  /** Knocked off his legs: on the ground at once, in the air when he comes down (walk/air.ts). */
  function stumble(): void {
    const m = b.move;
    if (m === "air") return;
    if (m === "ground" || m === "land" || m === "roll" || m === "slide") {
      b.tell.push({ k: "tumble", hard: b.trips });
      b.plant = 0;
      go(b, "tumble");
    }
    b.trips = 0;
  }

  function step(h: WalkHands, dt: number, out: RideEvent[]): void {
    if (!(dt > 0)) return;
    b.dt = dt;
    b.tell = out;
    b.hands = h;
    const len = Math.hypot(h.x, h.z);
    if (len > 0.03 && Number.isFinite(len)) {
      b.len = Math.min(1, len);
      b.dx = h.x / len;
      b.dz = h.z / len;
    } else b.len = 0;
    if (h.jump && !b.wasJump) b.asked = FEEL.patience + dt;
    else b.asked = Math.max(0, b.asked - dt);
    b.downFor = h.down && !b.wasDown ? 0 : b.downFor + dt;
    b.time += dt;
    b.grace = Math.max(0, b.grace - dt);
    b.lock = Math.max(0, b.lock - dt);
    b.lockLineFor = Math.max(0, b.lockLineFor - dt);
    b.loose = Math.max(0, b.loose - dt);
    b.wallFor = Math.min(9, b.wallFor + dt);
    b.rubFor = Math.min(9, b.rubFor + dt);
    if (b.move === "ground") b.stuck = Math.max(0, b.stuck - dt);
    const yaw = b.shown;
    near.refresh(p);
    b.lines.refresh(p);
    sea();

    if (b.trips > 0) stumble();
    const m = b.move;
    if (m === "ground" || m === "slide" || m === "land" || m === "roll" || m === "tumble") {
      b.depth = Math.max(0, b.sea - b.under.h);
      if (b.depth > LEGS.swimFrom && !b.out) afloat(b);
      else if (b.depth > 0.1) b.wet = Math.max(b.wet, clamp(b.depth / 1.2, 0, 1));
    } else if (m !== "swim" && m !== "under") b.depth = 0;
    const x = p[0];
    const y = p[1];
    const z = p[2];
    b.begun = false;
    act();
    // A new move begins now, and not a moment later: he never stands still for a step between two of them.
    if (b.begun && p[0] === x && p[1] === y && p[2] === z) {
      b.time += dt;
      act();
    }
    // It should not be possible. If it is, he stands where he last stood well.
    if (!Number.isFinite(p[0] + p[1] + p[2] + v[0] + v[1] + v[2] + b.yaw)) place(b.safe, 0);
    // One cannot be under the ground. But for the water, where `p` is not his feet, and just out of it.
    const g = near.mesh.ground(p[0], p[2]);
    if (p[1] < g - 0.4 && b.move !== "swim" && b.move !== "under" && b.move !== "mantle") {
      p[1] = Math.min(g - 0.4, p[1] + 3 * dt);
      if (v[1] < 0) v[1] = 0;
    }
    const off = wrap(b.yaw - b.shown);
    // Squeezing along between two things his way changes a little with every step. His shoulders do not.
    const quick = b.move === "air" ? 34 : b.move === "ground" && b.rubFor < 0.1 && Math.abs(off) < 0.5 ? 10 : 14 + 20 * clamp((speedOf(b) - 0.5) / 2.5, 0, 1);
    b.shown = wrap(b.shown + clamp(off * (1 - Math.exp(-quick * dt)), -19 * dt, 19 * dt));

    b.wasJump = h.jump;
    b.wasDown = h.down;
    b.shock = near1(b.shock, 0, 5.5, dt);
    if (b.move !== "swim" && b.move !== "under") b.wet = Math.max(0, b.wet - dt / 45);
    const s = speedOf(b);
    const work = b.move === "under" ? 0 : b.move === "climb" || b.move === "hang" || b.move === "wallrun" ? 0.09 : s > LEGS.run + 0.4 ? 0.075 : s > LEGS.jog + 0.5 ? 0.035 : -0.085;
    b.puff = b.move === "under" ? Math.max(b.puff, 0.1) : clamp(b.puff + work * dt, 0, work > 0 && work < 0.05 ? Math.max(b.puff, 0.55) : 1);
    b.flowFor += dt;
    if (b.flowFor > FEEL.flow && b.move !== "zip" && b.move !== "wallrun" && b.move !== "swing") b.flow = 0;
    b.still = b.move === "ground" && s < 0.06 && b.len === 0 && !h.jump && !h.down ? b.still + dt : 0;
    remember(dt);
    posing(b, pose, yaw);
  }

  return {
    p,
    v,
    get yaw() {
      return b.shown;
    },
    pose,
    get carry() {
      return b.carry;
    },
    set carry(on: boolean) {
      b.carry = on;
    },
    safe: b.safe,
    get still() {
      return b.still > 0.2;
    },
    get out() {
      return b.out;
    },
    get flow() {
      return b.flow;
    },
    get line() {
      const m = b.move;
      return m === "zip" || m === "balance" || m === "swing" || (m === "hang" && b.hang === "line") || (m === "climb" && (b.climbs === "ladder" || b.climbs === "pole")) ? b.line : -1;
    },
    get depth() {
      return b.depth;
    },
    get tall() {
      return b.tall;
    },
    get rubs() {
      return b.rubFor < 0.1 || b.move === "slide";
    },
    trip(hard = 14) {
      b.trips = clamp(hard, 1, 21);
    },
    place,
    step,
  };
}
