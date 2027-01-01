import { readFileSync } from "node:fs";
import { join } from "node:path";
import { beforeAll, describe, expect, it } from "vitest";
import { beginner, carver, flyer, hunter, idle, trimmer } from "../../lib/dyning/bots/bots";
import { sendOut, stayOut } from "../../lib/dyning/bots/play";
import { makeSight, type Bot } from "../../lib/dyning/bots/see";
import { BREAKS, breakAt } from "../../lib/dyning/content/breaks";
import { rideLine } from "../../lib/dyning/content/copy";
import { FLOATS } from "../../lib/dyning/content/floats";
import { PLACES, SOLIDS, type Solid } from "../../lib/dyning/content/places";
import { TUNE } from "../../lib/dyning/content/tune";
import { joinLand } from "../../lib/dyning/land/format";
import { createSolid } from "../../lib/dyning/land/solid";
import { surveyOf } from "../../lib/dyning/land/survey";
import { createStore } from "../../lib/dyning/save";
import { readPlane, unpackWorld } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea, type Water } from "../../lib/dyning/sea/sea";
import { createGameState } from "../../lib/dyning/sim/game-state";
import { makeRider, putRider, stepRider, type Rider } from "../../lib/dyning/sim/rider";
import { createScorer, headingOnFace, JUDGE, scoreOf } from "../../lib/dyning/sim/score";
import { createWorldRules, placeRider, WORLD, type WorldRules } from "../../lib/dyning/sim/world";
import type { BreakId, Controls, RideEvent, RideResult, TrickName, V3 } from "../../lib/dyning/types";

/**
 * The rules round the ride. The first half shows the judge a drawn film: a
 * board on a plane of water at a slope, moved by hand, so each manoeuvre is
 * the motion it is named for and nothing else. The second half sends robots
 * out on the real sea (lib/dyning/bots) and holds what the judge says about
 * them, where they are put down, and what the world does to them.
 */

const DT = 1 / 120;

/** One moment of the film. What is left out stays as it was. */
type Shot = Partial<{ phi: number; sigma: number; B: number; H: number; speed: number; onFace: number; barrel: number; air: boolean; spin: number; drop: number }>;

/** A judge, a board, and a wave that runs north along a crest that lies east and west. */
function film() {
  const judge = createScorer();
  const r: Rider = makeRider();
  const w: Water = makeWater();
  Object.assign(w, { nx: 0, nz: -1, c: 9, H: 5, B: -0.2, K: 1, W: 5, sigma: 1, k: 3, depth: 6 });
  const now = { phi: -0.7, sigma: 1, B: -0.2, H: 5, speed: 13, onFace: 1, barrel: 0, air: false, spin: 0, drop: 0 };
  const events: RideEvent[] = [];
  const slope = (55 * Math.PI) / 180;
  let airFor = 0;
  let barrelFor = 0;

  function step(): void {
    const fresh: RideEvent[] = [];
    const cs = Math.cos(slope);
    const sn = Math.sin(slope);
    r.n = [0, cs, -sn];
    // Along the crest to the east, and down the face to the north.
    r.f = [Math.cos(now.phi), Math.sin(now.phi) * sn, Math.sin(now.phi) * cs];
    r.v = [now.speed * Math.cos(now.phi), 0, -9 - 3 * Math.abs(Math.sin(now.phi))];
    r.speed = now.speed;
    r.onFace = now.onFace;
    r.barrel = now.barrel;
    r.p[1] = (1 - now.sigma) * now.H * 0.5 - now.drop;
    w.sigma = now.sigma;
    w.B = now.B;
    w.H = now.H;
    if (now.air) {
      r.mode = "air";
      airFor += DT;
      r.spin = now.spin;
    } else {
      if (r.mode === "air") fresh.push({ k: "land", clean: 1, airtime: airFor });
      if (r.mode !== "fall") r.mode = "ride";
      airFor = 0;
    }
    // A board that is in the air for a moment counts nothing, and has not come out either.
    if (!now.air) {
      if (now.barrel > 0.35) barrelFor += DT;
      else if (barrelFor > 0) {
        fresh.push({ k: "barrel-out", seconds: barrelFor });
        barrelFor = 0;
      }
    }
    r.barrelTime = barrelFor;
    judge.step(r, w, DT, "langdans", fresh);
    events.push(...fresh);
  }

  /** Move to this shot over so many seconds, evenly. */
  function to(shot: Shot, seconds: number): void {
    const from = { ...now };
    const n = Math.max(1, Math.round(seconds / DT));
    if (shot.air !== undefined) now.air = shot.air;
    for (let i = 1; i <= n; i++) {
      for (const key of Object.keys(shot) as (keyof Shot)[]) {
        if (key === "air") continue;
        now[key] = from[key] + ((shot[key] as number) - from[key]) * (i / n);
      }
      step();
    }
  }
  const tricks = (): string[] => events.flatMap((e) => (e.k === "trick" ? [e.name] : []));
  const over = (): RideResult | null => {
    for (const e of events) if (e.k === "ride-over") return e.ride;
    return null;
  };
  /** On the wave, going along it: a ride, with nothing done on it yet. */
  const ride = (): void => to({}, 1.2);
  const fall = (): void => {
    r.mode = "fall";
    step();
  };
  return { judge, r, w, now, events, to, tricks, over, ride, fall };
}

describe("the judge: when a ride is a ride", () => {
  it("knows which way the nose points on a face", () => {
    const f = film();
    f.to({ phi: 0.4 }, DT);
    expect(headingOnFace(f.r, f.w, 1)).toBeCloseTo(0.4, 5);
    // The same board, on a ride that goes the other way, points back.
    expect(Math.abs(headingOnFace(f.r, f.w, -1))).toBeCloseTo(Math.PI - 0.4, 5);
  });

  it("begins after a moment on a real face, and not on a ripple", () => {
    const f = film();
    f.to({}, JUDGE.begin - 0.05);
    expect(f.judge.riding).toBe(false);
    f.to({}, 0.1);
    expect(f.judge.riding).toBe(true);
    expect(f.events).toEqual([{ k: "wave-on", break: "langdans", height: 5 }]);

    const flat = film();
    flat.now.H = 0.7;
    flat.to({}, 4);
    expect(flat.judge.riding).toBe(false);
  });

  it("ends over the back, soon", () => {
    const f = film();
    f.ride();
    f.to({}, 4);
    f.to({ sigma: -1.2, onFace: 0 }, 0.5);
    f.to({}, 0.5);
    expect(f.over()?.made).toBe(true);
    // The time it took to be sure is not counted.
    expect(f.over()!.seconds).toBeGreaterThan(5);
    expect(f.over()!.seconds).toBeLessThan(5.9);
  });

  it("ends out on the shoulder, after a while, and not at the first flat bit", () => {
    const f = film();
    f.now.B = -0.7;
    f.ride();
    f.to({}, 4);
    f.to({ onFace: 0 }, 0.1);
    f.to({}, JUDGE.fade - 0.4);
    expect(f.judge.riding).toBe(true);
    f.to({ onFace: 1 }, 0.1);
    f.to({}, 1);
    expect(f.judge.riding).toBe(true);
    f.to({ onFace: 0 }, 0.1);
    f.to({}, JUDGE.fade + 0.2);
    expect(f.judge.riding).toBe(false);
    expect(f.over()?.made).toBe(true);
  });

  it("waits longer in front of a wave that is still standing up: it will have him again", () => {
    const f = film();
    f.ride();
    f.to({}, 2);
    f.to({ onFace: 0, sigma: 2.4, B: -0.3 }, 0.2);
    f.to({}, JUDGE.fade + 0.5);
    f.to({ onFace: 1, sigma: 1.1, B: 0.2 }, 0.4);
    f.to({}, 2);
    expect(f.judge.riding).toBe(true);
    expect(f.events.filter((e) => e.k === "wave-on")).toHaveLength(1);
    // But not for ever, and not in front of white water.
    f.to({ onFace: 0, sigma: 3, B: 3 }, 0.2);
    f.to({}, JUDGE.fade + 0.1);
    expect(f.judge.riding).toBe(false);
  });

  it("ends in a fall, and keeps most of the score", () => {
    const one = film();
    const two = film();
    for (const f of [one, two]) {
      f.ride();
      f.to({ B: 0 }, 9);
    }
    one.to({ sigma: -1.2, onFace: 0 }, 0.1);
    one.to({}, 0.6);
    two.fall();
    expect(two.over()?.made).toBe(false);
    const share = two.over()!.score / one.over()!.score;
    expect(share).toBeGreaterThan(JUDGE.fell - 0.03);
    expect(share).toBeLessThan(JUDGE.fell + 0.03);
  });

  it("does not hand out a card for two seconds of nothing", () => {
    const f = film();
    f.ride();
    f.to({ sigma: -1.2, onFace: 0 }, 0.1);
    f.to({}, 0.6);
    expect(f.judge.riding).toBe(false);
    expect(f.over()).toBeNull();
  });

  it("ends when he is carried off", () => {
    const f = film();
    f.ride();
    f.to({}, 3);
    const last: RideEvent[] = [];
    f.judge.stop(last);
    expect(last.map((e) => e.k)).toEqual(["ride-over"]);
    expect(f.judge.live()).toBeNull();
    f.judge.stop(last);
    expect(last).toHaveLength(1);
  });

  it("says what stood in the corner when it came to less than that, and what took the rest", () => {
    /** On a wave for a good while, in the tube at the end of it or not: what he can read by then, and how the ride ended. */
    const ends = (inside: boolean, end: "fall" | "leave" | "kick out"): { corner: number; ride: RideResult } => {
      const f = film();
      f.ride();
      f.to({ B: 0 }, 9);
      if (inside) f.to({ B: 1.2, barrel: 1 }, 14);
      const corner = f.judge.live()!.score;
      if (end === "fall") f.fall();
      else if (end === "leave") f.judge.stop(f.events);
      else {
        f.to({ sigma: -1.2, onFace: 0, barrel: 0 }, 0.1);
        f.to({}, 0.6);
      }
      return { corner, ride: f.over()! };
    };
    for (const [inside, end, by] of [[false, "fall", "fell"], [true, "fall", "shut"], [true, "leave", "left"]] as const) {
      const { corner, ride } = ends(inside, end);
      expect(ride.cut, by).toEqual({ from: corner, by });
      expect(ride.score, by).toBeLessThan(corner - 0.1);
    }
    // What was ridden to its end is worth what it said, and so is what he left with the sky over him.
    for (const [inside, end] of [[false, "kick out"], [true, "kick out"], [false, "leave"]] as const) expect(ends(inside, end).ride, `${end} ${inside}`).not.toHaveProperty("cut");
  });
});

describe("the judge: what is done on it", () => {
  /** What he sees in this film, once the ride has begun. */
  const seen = (act: (f: ReturnType<typeof film>) => void): string[] => {
    const f = film();
    f.ride();
    act(f);
    return f.tricks();
  };

  it("sees nothing in a line held still", () => {
    expect(seen((f) => f.to({}, 12))).toEqual([]);
    // Nor in a hand that shakes.
    expect(
      seen((f) => {
        for (let i = 0; i < 12; i++) f.to({ phi: i % 2 ? -0.6 : -0.8, sigma: 0.95 }, 0.25);
      }),
    ).toEqual([]);
  });

  it("a bottom turn: low on the face, from down it to up it", () => {
    const low = (f: ReturnType<typeof film>): void => {
      f.to({ phi: -1.1, sigma: 1.2 }, 0.8);
      f.to({ phi: 0.1, sigma: 1.1 }, 0.6);
      f.to({ sigma: 0.9 }, 0.3);
    };
    expect(seen(low)).toEqual(["bottom turn"]);
    // The same turn half way up is only a change of mind.
    expect(
      seen((f) => {
        f.to({ phi: -1.1, sigma: 0.6 }, 0.8);
        f.to({ phi: 0.1, sigma: 0.55 }, 0.6);
        f.to({}, 0.3);
      }),
    ).not.toContain("bottom turn");
  });

  it("a top turn: high on it, from up it to down it", () => {
    expect(
      seen((f) => {
        f.to({ sigma: 0.8 }, 0.3);
        f.to({ phi: 0 }, 0.5);
        f.to({ phi: -0.95, sigma: 0.7 }, 0.75);
        f.to({ sigma: 1 }, 0.4);
      }),
    ).toEqual(["top turn"]);
  });

  it("a snap: the same, near the lip, and fast", () => {
    expect(
      seen((f) => {
        f.to({ sigma: 0.75 }, 0.3);
        f.to({ phi: 0.35, sigma: 0.5 }, 0.8);
        f.to({ phi: -1.1, sigma: 0.45 }, 0.45);
        f.to({ sigma: 1 }, 0.4);
      }),
    ).toEqual(["snap"]);
  });

  it("a cutback: back at the white water and round again, and only when it has come round", () => {
    const f = film();
    f.ride();
    f.to({ B: -0.5, sigma: 0.7 }, 0.5);
    f.to({ phi: -2.7, sigma: 0.9 }, 1.2);
    expect(f.tricks()).toEqual([]);
    f.to({ phi: 0, B: -0.1 }, 1.2);
    expect(f.tricks()).toContain("cutback");
    expect(f.tricks()).not.toContain("snap");
    expect(f.tricks()).not.toContain("top turn");
  });

  it("turned round for good is no cutback: the ride goes the other way from there", () => {
    const f = film();
    f.ride();
    f.to({ phi: -2.5 }, 1);
    f.to({}, 5);
    expect(f.tricks()).toEqual([]);
    expect(f.judge.riding).toBe(true);
  });

  it("a floater: along the top of a lip that is going, and down in front of it", () => {
    expect(
      seen((f) => {
        f.to({ phi: -0.2, sigma: 0.05, B: 0.6 }, 0.7);
        f.to({ sigma: -0.1 }, 0.8);
        f.to({ phi: -0.7, sigma: 0.7 }, 0.3);
        f.to({}, 0.2);
      }),
    ).toEqual(["floater"]);
  });

  it("airs by their half turns", () => {
    const fly = (spin: number) =>
      seen((f) => {
        f.to({ sigma: 0.3 }, 0.3);
        f.to({ air: true, spin }, 0.9);
        f.to({ air: false }, 0.3);
      });
    expect(fly(0.4)).toEqual(["air"]);
    expect(fly(Math.PI)).toEqual(["air 180"]);
    expect(fly(-2 * Math.PI)).toEqual(["air 360"]);
    expect(fly(3 * Math.PI)).toEqual(["air 540"]);
  });

  it("a hop is not an air", () => {
    expect(
      seen((f) => {
        f.to({ air: true }, 0.3);
        f.to({ air: false }, 0.3);
      }),
    ).toEqual([]);
  });

  it("a barrel by its seconds and a deep one by how deep, and neither before he is out of it", () => {
    const tube = (seconds: number, B: number) => {
      const f = film();
      f.ride();
      f.to({ B, barrel: 1 }, 0.2);
      f.to({}, seconds);
      const inside = f.tricks();
      f.to({ B: 0, barrel: 0 }, 0.2);
      return { inside, after: f.tricks(), ride: f.judge.live()! };
    };
    const short = tube(1.2, 0.8);
    expect(short.inside).toEqual([]);
    expect(short.after).toEqual(["barrel"]);
    const long = tube(4, 1.6);
    expect(long.after).toEqual(["deep barrel"]);
    expect(long.ride.barrel).toBeGreaterThan(3.9);
    expect(long.ride.score).toBeGreaterThan(2 * short.ride.score);
    expect(tube(0.3, 0.8).after).toEqual([]);
  });

  it("a second in there is a second on every board: that one lies further out on a wide one is in the points, and not in what he is told", () => {
    const tube = (deep: number) => {
      const f = film();
      f.ride();
      f.to({ B: 1.2, barrel: deep }, DT);
      f.to({}, 5);
      f.to({ B: 0, barrel: 0 }, DT);
      const clock = f.events.flatMap((e) => (e.k === "barrel-out" ? [e.seconds] : []));
      return { ride: f.judge.live()!, clock };
    };
    const [slim, wide] = [tube(1), tube(0.45)];
    for (const { ride, clock } of [slim, wide]) {
      expect(clock).toHaveLength(1);
      expect(Math.abs(ride.barrel - clock[0])).toBeLessThan(0.05);
    }
    expect(wide.ride.score).toBeLessThan(slim.ride.score - 0.5);
  });

  it("a tube that came down on his back has no other end, also when his board took it", () => {
    const said = (...lips: boolean[]): string => {
      const f = film();
      f.ride();
      for (const [i, lip] of lips.entries()) {
        f.r.doused = 0;
        f.to({ B: 1.2, barrel: 1 }, 0.1);
        f.to({}, 4 - 2 * i);
        if (lip) f.r.doused = 0.8;
        f.to({ B: 0, barrel: 0 }, DT);
        f.to({}, 1);
      }
      f.to({ sigma: -1.2, onFace: 0 }, 0.1);
      f.to({}, 0.6);
      expect(f.over()!.made).toBe(true);
      return rideLine(f.over()!);
    };
    expect(said(false)).toMatch(/out the other/);
    expect(said(true)).toMatch(/shut on you/);
    // It is the longest one that is spoken of.
    expect(said(false, true)).toMatch(/out the other/);
    expect(said(true, false)).toMatch(/shut on you/);
  });

  it("nor has the one he was carried out of, by the map or back to the start, however little it took from him", () => {
    const left = (...tubes: number[]): RideResult => {
      const f = film();
      f.ride();
      for (const [i, seconds] of tubes.entries()) {
        if (i > 0) f.to({ B: 0, barrel: 0 }, DT);
        f.to({}, 1);
        // Out by its mouth, where a second is worth next to nothing: the figure he leaves with is the one he had.
        f.to({ B: 0.5, barrel: 0.5 }, DT);
        f.to({}, seconds);
      }
      f.judge.stop(f.events);
      expect(f.over()).toMatchObject({ made: true });
      expect(f.over()!.cut).toBeUndefined();
      expect(f.over()!.barrel).toBeGreaterThan(3);
      return f.over()!;
    };
    expect(rideLine(left(3.5))).not.toMatch(/out the other/);
    // Out of this one he had come by then.
    expect(rideLine(left(3.5, 0.5))).toMatch(/out the other/);
  });

  it("a hop in there is not the end of it: what is said is said of the whole of it", () => {
    const said = (ends: (f: ReturnType<typeof film>) => void): string => {
      const f = film();
      f.ride();
      f.to({ B: 0.5, barrel: 0.5 }, DT);
      f.to({}, 3.5);
      f.to({ air: true }, 0.3);
      f.to({ air: false }, 0.5);
      ends(f);
      expect(f.over()).toMatchObject({ made: true });
      expect(f.over()!.barrel).toBeCloseTo(4, 1);
      return rideLine(f.over()!);
    };
    const rideOut = (f: ReturnType<typeof film>): void => {
      f.to({ B: 0, barrel: 0 }, DT);
      f.to({}, 1);
      f.to({ sigma: -1.2, onFace: 0 }, 0.1);
      f.to({}, 0.6);
    };
    expect(said((f) => f.judge.stop(f.events))).not.toMatch(/out the other/);
    expect(
      said((f) => {
        f.r.doused = 0.8;
        rideOut(f);
      }),
    ).toMatch(/shut on you/);
    expect(said(rideOut)).toMatch(/out the other/);
  });

  it("a tube he was in already when the ride began is counted from where the tube began", () => {
    const f = film();
    f.to({}, 0.2);
    f.to({ B: 1.2, barrel: 1 }, DT);
    expect(f.judge.riding).toBe(false);
    f.to({}, 2);
    f.to({ B: 0, barrel: 0 }, DT);
    const [clock] = f.events.flatMap((e) => (e.k === "barrel-out" ? [e.seconds] : []));
    expect(clock).toBeCloseTo(2, 1);
    expect(f.judge.live()!.barrel).toBeCloseTo(clock, 6);
  });

  it("a drop, when it was a long way down", () => {
    const f = film();
    f.now.H = 11;
    f.now.sigma = 0.4;
    f.ride();
    f.to({ sigma: 1.3, phi: -1.3 }, 1.2);
    f.to({ phi: -0.7 }, 0.6);
    expect(f.tricks()).toContain("drop");
  });
});

describe("the judge: what it is worth", () => {
  /** One top turn, from half way up the face and back to it. */
  const turn = (f: ReturnType<typeof film>): void => {
    f.to({ sigma: 0.8 }, 0.3);
    f.to({ phi: 0, sigma: 0.7 }, 0.5);
    f.to({ phi: -0.95, sigma: 0.6 }, 0.6);
    f.to({ sigma: 0.8 }, 0.5);
    f.to({ phi: -0.7 }, 0.4);
  };

  it("lies between nothing and ten, and never goes down for doing more", () => {
    expect(scoreOf(0)).toBe(0);
    expect(scoreOf(1e9)).toBe(10);
    let last = 0;
    for (let c = 0; c < 8; c += 0.05) {
      expect(scoreOf(c)).toBeGreaterThanOrEqual(last);
      last = scoreOf(c);
    }
    // The last tenth is a long way.
    expect(scoreOf(3)).toBeLessThan(9.7);
  });

  it("grows while he rides", () => {
    const f = film();
    f.ride();
    let last = 0;
    for (let i = 0; i < 20; i++) {
      if (i % 4 === 3) turn(f);
      else f.to({}, 0.7);
      const { score } = f.judge.live()!;
      expect(score).toBeGreaterThanOrEqual(last);
      last = score;
    }
    expect(last).toBeLessThan(10);
  });

  it("likes the same thing a little less each time, and another thing more", () => {
    const f = film();
    f.ride();
    f.to({}, 3);
    for (let i = 0; i < 5; i++) {
      turn(f);
      f.to({}, 4);
    }
    const points = f.events.flatMap((e) => (e.k === "trick" ? [e.points] : []));
    expect(points).toHaveLength(5);
    for (let i = 1; i < 5; i++) expect(points[i]).toBeLessThan(points[i - 1]);
    expect(f.judge.live()!.chain).toEqual([{ name: "top turn", points: expect.closeTo(points.reduce((a, b) => a + b, 0), 6), count: 5 }]);
  });

  it("likes a big wave more than a small one, and the pocket more than the shoulder", () => {
    const score = (H: number, B: number): number => {
      const f = film();
      Object.assign(f.now, { H, B });
      f.ride();
      f.to({}, 8);
      return f.judge.live()!.score;
    };
    expect(score(6, 0)).toBeGreaterThan(1.3 * score(2, 0));
    expect(score(6, 0)).toBeGreaterThan(1.25 * score(6, -0.5));
  });

  it("takes nothing back from whoever stays on while the wave gets lower under him", () => {
    const f = film();
    f.ride();
    f.to({}, 12);
    let was = f.judge.live()!.score;
    for (let H = 5; H > 1.4; H -= 0.1) {
      f.to({ H }, 1);
      const now = f.judge.live()!.score;
      expect(now, `${H.toFixed(1)} m`).toBeGreaterThanOrEqual(was);
      was = now;
    }
  });

  it("gives little for a tube nobody came out of", () => {
    const tube = (end: "out" | "fall" | "lifted"): number => {
      const f = film();
      f.ride();
      f.to({ B: 1.5, barrel: 1 }, 0.2);
      f.to({}, 5);
      if (end === "out") {
        f.to({ B: 0, barrel: 0 }, 0.2);
        f.to({ sigma: -1.2, onFace: 0 }, 0.1);
        f.to({}, 0.6);
      } else if (end === "fall") f.fall();
      else f.judge.stop(f.events);
      return f.over()!.score;
    };
    // A good one and no more: for a nine he has to do something else on the same wave.
    expect(tube("out")).toBeGreaterThan(4.5);
    expect(tube("out")).toBeLessThan(7);
    expect(tube("fall")).toBeLessThan(0.6 * tube("out"));
    // Asking to be carried back is no way out of one either.
    expect(tube("lifted")).toBeLessThan(0.75 * tube("out"));
  });

  it("writes down what was done", () => {
    const f = film();
    f.ride();
    turn(f);
    f.to({}, 1);
    turn(f);
    f.to({ H: 7 }, 1);
    f.fall();
    const ride = f.over()!;
    const names: { name: TrickName; count: number }[] = [{ name: "top turn", count: 2 }];
    expect(ride.tricks).toEqual(names);
    expect(ride.height).toBeCloseTo(7, 5);
    expect(ride.break).toBe("langdans");
    expect(ride.topSpeed).toBeGreaterThan(12);
    expect(ride.metres / ride.seconds).toBeGreaterThan(8);
    expect(ride.best).toEqual([]);
  });
});

// ---------------------------------------------------------------- the real sea

let sea: Sea;
beforeAll(async () => {
  const bin = readFileSync(join(__dirname, "../../public/dyning/world.v1.bin"));
  sea = createSea(await unpackWorld(bin.buffer.slice(bin.byteOffset, bin.byteOffset + bin.byteLength) as ArrayBuffer));
});

/** A rider and the world round him, without the judge: put somewhere, pointed somewhere. */
function out(rules: WorldRules, x: number, z: number, fx: number, fz: number, speed: number, t0 = 40) {
  const r = makeRider();
  putRider(r, sea, x, z, t0, fx, fz, speed);
  const events: RideEvent[] = [];
  let t = t0;
  return {
    r,
    events,
    go(c: Partial<Controls>, seconds: number, each?: (t: number) => void, busy = false): void {
      for (let i = 0; i < seconds * TUNE.hz; i++) {
        stepRider(r, { steer: 0, lean: 0, crouch: false, ...c }, sea, t, DT, events);
        t += DT;
        rules.step(r, t, DT, busy, events);
        each?.(t);
      }
    },
  };
}

describe("what is written down about the place", () => {
  it("twenty-four floats, each in water that carries it, all of them inside the world", () => {
    expect(FLOATS).toHaveLength(24);
    expect(new Set(FLOATS.map((f) => f.where)).size).toBe(24);
    const rules = createWorldRules(sea, SOLIDS);
    const p: V3 = [0, 0, 0];
    for (const [i, f] of FLOATS.entries()) {
      expect(sea.depth(f.x, f.z), f.where).toBeGreaterThan(0.8);
      expect(Math.hypot(f.x, f.z), f.where).toBeLessThan(WORLD.edge - 40);
      for (const s of SOLIDS) expect(Math.hypot(f.x - s.x, f.z - s.z), f.where).toBeGreaterThan(s.r + 1);
      for (let t = 0; t < 26; t += 1.3) {
        rules.floatAt(i, t, p);
        expect(p.every(Number.isFinite)).toBe(true);
        // A wave takes it along, and gives it back.
        expect(Math.hypot(p[0] - f.x, p[2] - f.z), f.where).toBeLessThan(30);
      }
    }
  });

  it("every float can be got to over water from where the game opens", () => {
    // A chart in squares of eight metres, filled from the first line-up like a bath.
    const n = 360;
    const cell = (v: number): number => Math.floor(v / 8 + n / 2);
    const wet = new Uint8Array(n * n);
    const start = createWorldRules(sea, SOLIDS).placeAt("langdans", 78);
    const queue = [cell(start.b) * n + cell(start.a)];
    wet[queue[0]] = 1;
    while (queue.length > 0) {
      const c = queue.pop()!;
      for (const d of [1, -1, n, -n]) {
        const x = (((c + d) % n) + 0.5 - n / 2) * 8;
        const z = (Math.floor((c + d) / n) + 0.5 - n / 2) * 8;
        if (wet[c + d] || Math.hypot(x, z) > WORLD.edge || sea.depth(x, z) < 1) continue;
        wet[c + d] = 1;
        queue.push(c + d);
      }
    }
    for (const f of FLOATS) expect(wet[cell(f.z) * n + cell(f.x)], f.where).toBe(1);
  });

  it("the one on a line is out of reach from the water, and not from a jump", () => {
    const hung = FLOATS.filter((f) => f.hang !== undefined);
    expect(hung).toHaveLength(1);
    const w = makeWater();
    let high = -9;
    for (let t = 0; t < 91; t += 0.5) high = Math.max(high, sea.at(hung[0].x, hung[0].z, t, w).y);
    const spring = TUNE.popMax ** 2 / (2 * TUNE.airGravity);
    expect(hung[0].hang!).toBeGreaterThan(high + 0.8 + WORLD.reach - 0.6);
    expect(hung[0].hang!).toBeLessThan(high + 0.8 + WORLD.reach + spring - 0.4);
  });

  it("no two things have the same name", () => {
    const ids = [...BREAKS.map((b) => b.id as string), ...PLACES.map((q) => q.id)];
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("each break is a line of falling water that lasts, near where the map says it is", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const least: Record<BreakId, [seconds: number, metres: number]> = { plask: [6, 1.4], langdans: [50, 4], strupen: [15, 4], mormor: [20, 8] };
    for (const b of BREAKS) {
      const { main } = rules.lineOf(b.id);
      const [seconds, metres] = least[b.id];
      expect(main[main.length - 1].T - main[0].T, b.name).toBeGreaterThan(seconds);
      expect(Math.max(...main.map((q) => q.H)), b.name).toBeGreaterThan(metres);
      expect(Math.hypot(main[0].x - b.peak[0], main[0].z - b.peak[1]), b.name).toBeLessThan(90);
      expect(breakAt(main[0].x, main[0].z), b.name).toBe(b.id);
      // It goes the way its name says: left and right as the surfer sees it, his back to the sea.
      const a = main[0];
      const z = main[Math.min(main.length - 1, 12)];
      const across = (z.x - a.x) * -a.nz + (z.z - a.z) * a.nx;
      expect(across > 0 ? "right" : "left", b.name).toBe(b.hand);
    }
    expect(breakAt(-1300, 0)).toBeNull();
  });
});

describe("where to begin", () => {
  /** When that crest of the train is at (x, z). */
  const arrival = (x: number, z: number, k: number): number => readPlane(sea.world.T, sea.world.size, x, z) + k * sea.world.period;

  it("a wave is on its way to wherever he is put, at every break, whatever the clock", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const w = makeWater();
    for (const b of BREAKS) {
      for (let i = 0; i < 9; i++) {
        const t = 2 + i * 10.3;
        const s = rules.placeAt(b.id, t);
        const name = `${b.name} at ${t.toFixed(1)}`;
        expect(s.wave, name).not.toBeNull();
        const { seconds, height } = s.wave!;
        expect(seconds, name).toBeGreaterThan(0.8);
        expect(seconds, name).toBeLessThan(8);
        expect(height, name).toBeGreaterThan(WORLD.worth);
        expect(sea.depth(s.a, s.b), name).toBeGreaterThan(1);
        // Gliding slowly the way he looks, he meets the crest just before it lets go.
        const x = s.a + s.fx * TUNE.idleSpeed * seconds;
        const z = s.b + s.fz * TUNE.idleSpeed * seconds;
        sea.state(x, z, t + seconds, w);
        expect(Math.abs(w.s), name).toBeLessThan(1.5);
        expect(w.B, name).toBeGreaterThan(-0.6);
        expect(w.B, name).toBeLessThan(-0.1);
        // With the wave, not against it.
        expect(s.fx * w.nx + s.fz * w.nz, name).toBeGreaterThan(0.1);
        // And were he to turn to the beach, it would stand up in front of him there as well.
        const n = sea.state(s.a, s.b, t, w);
        const [nx, nz] = [n.nx, n.nz];
        const ahead = [0, 9, 18, 27, 36].map((d) => sea.state(s.a + nx * d, s.b + nz * d, arrival(s.a + nx * d, s.b + nz * d, s.wave!.k), w).B);
        expect(Math.max(...ahead), name).toBeGreaterThan(-0.45);
        // Asked again, the same answer.
        if (i === 0) expect(rules.placeAt(b.id, t)).toEqual(s);
      }
    }
  });

  it("it takes him, too: hands off, at all four", () => {
    for (const b of BREAKS) {
      for (const t of [12, 38.6, 71]) {
        const o = sendOut(sea, SOLIDS, b.id, t, idle(), 12);
        expect(o.wait, `${b.name} at ${t}`).not.toBeNull();
        expect(o.wait!, `${b.name} at ${t}`).toBeLessThan(8.5);
      }
    }
  });

  it("where nothing breaks he is put down in calm water, close by", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const w = makeWater();
    for (const [x, z] of [[-1150, 300], [250, -1100], [40, 200], [0, 1200], [-722, -639], [100, -500]]) {
      const s = rules.placeCalm(x, z, 1, 0);
      expect(s.wave).toBeNull();
      expect(sea.depth(s.a, s.b)).toBeGreaterThan(2.5);
      for (let t = 30; t < 43; t += 0.5) expect(sea.state(s.a, s.b, t, w).B).toBeLessThan(-0.4);
      if (sea.depth(x, z) > 0) expect(Math.hypot(s.a - x, s.b - z)).toBeLessThan(170);
      for (const q of SOLIDS) expect(Math.hypot(s.a - q.x, s.b - q.z)).toBeGreaterThan(q.r + 5);
    }
  });
});

describe("waiting for it", () => {
  const T0 = 40;
  const ask: Controls = { steer: 0.3, lean: 1, crouch: true };
  /** Put down for a wave at Långdans and turned straight to the beach, at this speed. */
  const waiting = (speed: number, turn = 0) => {
    const rules = createWorldRules(sea, SOLIDS);
    const r = makeRider();
    const s = rules.placeAt("langdans", T0);
    const { nx, nz } = sea.state(s.a, s.b, T0, makeWater());
    const [cs, sn] = [Math.cos(turn), Math.sin(turn)];
    placeRider(r, sea, { ...s, fx: nx * cs - nz * sn, fz: nz * cs + nx * sn, speed }, T0);
    return { r, hands: rules.patience() };
  };

  it("holds back whoever points at the beach where one is about to stand up, and touches nothing else", () => {
    const { r, hands } = waiting(TUNE.idleSpeed);
    const got = hands(r, ask, T0, DT);
    expect(got.lean).toBeLessThan(0);
    expect(got.steer).toBe(ask.steer);
    expect(got.crouch).toBe(ask.crouch);
  });

  it("never gives him more than he asks for", () => {
    for (const speed of [0, 2, 5.5, 8, 12]) {
      for (const lean of [0, 0.2, 0.6, 1]) {
        for (const carried of [0, 0.3, 0.7, 1]) {
          const { r, hands } = waiting(speed);
          r.carried = carried;
          expect(hands(r, { ...ask, lean }, T0, DT).lean).toBeLessThanOrEqual(lean);
        }
      }
    }
  });

  it("lets go when it has him, when he sits back, when he looks elsewhere or comes by at speed, and where nothing breaks", () => {
    const on = waiting(TUNE.idleSpeed);
    on.r.carried = 1;
    expect(on.hands(on.r, ask, T0, DT)).toBe(ask);
    const back = waiting(TUNE.idleSpeed);
    const slow = { ...ask, lean: -0.4 };
    expect(back.hands(back.r, slow, T0, DT)).toBe(slow);
    for (const turn of [Math.PI / 2, Math.PI, -Math.PI / 2]) {
      const away = waiting(TUNE.idleSpeed, turn);
      expect(away.hands(away.r, ask, T0, DT)).toBe(ask);
    }
    const past = waiting(TUNE.jetSpeed);
    expect(past.hands(past.r, ask, T0, DT)).toBe(ask);
    const off = waiting(TUNE.idleSpeed);
    putRider(off.r, sea, -1150, 300, T0, 0, -1, TUNE.idleSpeed);
    expect(off.hands(off.r, ask, T0, DT)).toBe(ask);
  });
});

describe("round things in the water", () => {
  // A buoy, say, in the middle of the lagoon.
  const thing: Solid = { x: 60, z: 160, r: 4, top: 9 };
  const at = (rules: WorldRules, off: number, c: Partial<Controls>, seconds: number, speed: number) => {
    const o = out(rules, thing.x + off, thing.z + 34, 0, -1, speed);
    let near = 99;
    o.go(c, seconds, () => {
      if (o.r.mode !== "fall") near = Math.min(near, Math.hypot(o.r.p[0] - thing.x, o.r.p[2] - thing.z));
    });
    return { near, fell: o.events.some((e) => e.k === "fall"), r: o.r, splash: o.events.some((e) => e.k === "splash") };
  };

  it("cannot be gone through, and throw off whoever hits them hard", () => {
    const rules = createWorldRules(sea, [thing]);
    for (const off of [0, 0.7, -2.2]) {
      const fast = at(rules, off, { lean: 1 }, 5, 14);
      expect(fast.near).toBeGreaterThan(thing.r + WORLD.girth - 0.01);
      expect(fast.fell).toBe(true);
    }
  });

  it("a slow bump turns him along it and lets him go on", () => {
    const rules = createWorldRules(sea, [thing]);
    for (const off of [0, 1.5, -3]) {
      const slow = at(rules, off, {}, 16, 4);
      expect(slow.near).toBeGreaterThan(thing.r + WORLD.girth - 0.01);
      expect(slow.near).toBeLessThan(thing.r + 6);
      expect(slow.fell).toBe(false);
      // Past it, not stuck in front of it.
      expect(slow.r.p[2]).toBeLessThan(thing.z + 2);
    }
  });

  it("a graze at speed is a graze", () => {
    const rules = createWorldRules(sea, [thing]);
    const graze = at(rules, 4.2, { lean: 1 }, 5, 14);
    expect(graze.near).toBeGreaterThan(thing.r + WORLD.girth - 0.01);
    expect(graze.fell).toBe(false);
    expect(graze.r.speed).toBeGreaterThan(8);
  });

  it("low ones can be jumped", () => {
    const rules = createWorldRules(sea, [{ ...thing, top: -1.5 }]);
    const over = at(rules, 0, { lean: 1 }, 5, 14);
    expect(over.near).toBeLessThan(1);
    expect(over.fell).toBe(false);
  });
});

describe("the end of the world", () => {
  it("turns the board home, softly, however hard it is steered", () => {
    const rules = createWorldRules(sea, SOLIDS);
    for (let i = 0; i < 8; i++) {
      const an = (i / 8) * Math.PI * 2;
      for (const steer of [0, 0.8]) {
        const o = out(rules, Math.cos(an) * 1390, Math.sin(an) * 1390, Math.cos(an), Math.sin(an), 13);
        let far = 0;
        o.go({ lean: 1, steer }, 24, () => {
          far = Math.max(far, Math.hypot(o.r.p[0], o.r.p[2]));
        });
        expect(far).toBeLessThan(WORLD.edge + 60);
        if (steer === 0) {
          // He has been over it, and is on his way in.
          expect(far).toBeGreaterThan(WORLD.edge);
          expect(Math.hypot(o.r.p[0], o.r.p[2])).toBeLessThan(WORLD.edge);
          expect(o.r.v[0] * Math.cos(an) + o.r.v[2] * Math.sin(an)).toBeLessThan(0);
        }
        expect(o.events.some((e) => e.k === "fall")).toBe(false);
      }
    }
  });
});

describe("glass floats", () => {
  it("are picked up by coming near, once", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const i = FLOATS.findIndex((f) => f.where === "the middle of the lagoon");
    const p = rules.floatAt(i, 40, [0, 0, 0]);
    // Two and a half metres to the side of it is near enough.
    const o = out(rules, p[0] + 2.5, p[2] + 20, 0, -1, 9);
    o.go({ lean: 0.4 }, 5);
    const got = o.events.filter((e) => e.k === "float");
    expect(got).toEqual([{ k: "float", index: i, found: 1, total: 24 }]);
    expect([...rules.found]).toEqual([i]);
    const again = out(rules, p[0], p[2] + 20, 0, -1, 9);
    again.go({ lean: 0.4 }, 5);
    expect(again.events.some((e) => e.k === "float")).toBe(false);
  });

  it("not from ten metres off, and not by somebody under water", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const i = FLOATS.findIndex((f) => f.where === "the middle of the lagoon");
    const p = rules.floatAt(i, 40, [0, 0, 0]);
    out(rules, p[0] + 10, p[2] + 20, 0, -1, 9).go({ lean: 0.4 }, 5);
    const down = out(rules, p[0], p[2], 0, -1, 0);
    down.r.mode = "fall";
    down.go({}, 0.5);
    expect(rules.found.size).toBe(0);
  });
});

describe("names of places", () => {
  it("are said on the way in, the first time as something new, and wait for the ride to end", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const spot = PLACES.find((q) => q.id === "grytan")!;
    const names = (e: RideEvent[]): unknown[] => e.filter((x) => x.k === "place");
    const first = out(rules, spot.x, spot.z, 0, -1, 0);
    first.go({ lean: -1 }, 1, undefined, true);
    expect(names(first.events)).toEqual([]);
    first.go({ lean: -1 }, 1);
    expect(names(first.events)).toEqual([{ k: "place", id: "grytan", name: "Grytan", first: true }]);
    first.go({ lean: -1 }, 2);
    expect(names(first.events)).toHaveLength(1);
    // Carried away and back again: told again, and not as news.
    const away = out(rules, -1150, 300, 0, -1, 0);
    away.go({}, 1);
    rules.moved(away.r);
    const back = out(rules, spot.x, spot.z, 0, -1, 0);
    back.go({ lean: -1 }, 1);
    expect(names(back.events)).toEqual([{ k: "place", id: "grytan", name: "Grytan", first: false }]);
  });

  it("a place he only rode through is not told afterwards, and is still new when he comes back to it", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const spot = PLACES.find((q) => q.id === "grytan")!;
    const names = (e: RideEvent[]): unknown[] => e.filter((x) => x.k === "place" && x.id === "grytan");
    const by = out(rules, spot.x, spot.z, 0, -1, 0);
    by.go({ lean: -1 }, 1, undefined, true);
    putRider(by.r, sea, -1150, 300, 41, 0, -1, 0);
    by.go({ lean: -1 }, 1, undefined, true);
    by.go({ lean: -1 }, 1);
    expect(names(by.events)).toEqual([]);
    const back = out(rules, spot.x, spot.z, 0, -1, 0);
    back.go({ lean: -1 }, 1);
    expect(names(back.events)).toEqual([{ k: "place", id: "grytan", name: "Grytan", first: true }]);
  });

  it("of the wave he has picked on the map is told wherever he is put down for it, also a few metres outside of what is called so, and once", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const spot = BREAKS.find((b) => b.id === "strupen")!;
    for (const [first, x] of [[true, spot.x + 60], [false, spot.x + 60]] as const) {
      const o = out(rules, x, spot.z + spot.r, 0, -1, 0);
      expect(Math.hypot(o.r.p[0] - spot.x, o.r.p[2] - spot.z)).toBeGreaterThan(spot.r);
      rules.moved(o.r, "strupen", o.events);
      o.go({ lean: -1 }, 4);
      expect(o.events.filter((e) => e.k === "place")).toEqual([{ k: "place", id: "strupen", name: "Strupen", first }]);
    }
  });
});

describe("the next wave", () => {
  it("is announced where one will stand up, about when it does, and nowhere else", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const r = makeRider();
    for (const b of BREAKS) {
      for (const t of [15, 47.7, 80]) {
        const s = rules.placeAt(b.id, t);
        placeRider(r, sea, s, t);
        const next = rules.nextWave(r, t);
        expect(next, b.name).not.toBeNull();
        expect(next!.seconds).toBeGreaterThan(0);
        expect(next!.seconds).toBeLessThan(13);
        expect(Math.abs(next!.seconds - s.wave!.seconds), `${b.name} at ${t}`).toBeLessThan(4);
        expect(next!.height).toBeGreaterThan(WORLD.worth);
      }
    }
    // Out here they only pass.
    putRider(r, sea, -1150, 300, 40, 0, -1, 0);
    expect(rules.nextWave(r, 40)).toBeNull();
  });

  it("is one crest and stays that one, wherever he goes while it comes", () => {
    const rules = createWorldRules(sea, SOLIDS);
    const r = makeRider();
    const s = rules.placeAt("langdans", 40);
    placeRider(r, sea, s, 40);
    const { k, seconds } = rules.nextWave(r, 40)!;
    expect(rules.due(r, k, 40)).toBe(seconds);
    // For somebody who stays where he is it is a clock like any other.
    expect(rules.due(r, k, 41.5)).toBeCloseTo(seconds - 1.5, 9);
    // The one after it is a period later.
    expect(rules.due(r, k + 1, 40)).toBeCloseTo(seconds + sea.world.period, 9);
    // Ten metres further out it is there sooner, and still the same one.
    const { nx, nz } = sea.state(r.a, r.b, 40, makeWater());
    putRider(r, sea, r.a - nx * 10, r.b - nz * 10, 40, nx, nz, 5);
    expect(rules.nextWave(r, 40)!.k).toBe(k);
    expect(rules.due(r, k, 40)).toBeLessThan(seconds);
    expect(rules.due(r, k, 40)).toBeGreaterThan(seconds - 3);
  });
});

describe("robots on the four waves", () => {
  const clocks = [21, 46.4, 84];
  // Each of them goes out once, however often he is asked about it.
  const been = new Map<string, RideResult[]>();
  const rides = (at: BreakId, make: () => Bot): RideResult[] => {
    const key = `${at} ${make().name}`;
    const had = been.get(key) ?? clocks.flatMap((t) => sendOut(sea, SOLIDS, at, t, make()).ride ?? []);
    been.set(key, had);
    return had;
  };
  const mid = (v: number[]): number => [...v].sort((a, b) => a - b)[v.length >> 1];
  const count = (r: RideResult, names: RegExp): number => r.tricks.reduce((n, t) => n + (names.test(t.name) ? t.count : 0), 0);

  it("doing nothing at Långdans is a ride, and not much of one", () => {
    const r = rides("langdans", idle);
    expect(r).toHaveLength(3);
    expect(mid(r.map((q) => q.seconds))).toBeGreaterThan(12);
    expect(mid(r.map((q) => q.score))).toBeGreaterThan(1.5);
    expect(Math.max(...r.map((q) => q.score))).toBeLessThan(9);
  });

  it("holding forward gets a beginner on to one", () => {
    expect(rides("langdans", beginner).length + rides("mormor", beginner).length).toBeGreaterThanOrEqual(5);
  });

  it("Långdans is a long dance for whoever stays with it", () => {
    const r = rides("langdans", trimmer);
    expect(mid(r.map((q) => q.seconds))).toBeGreaterThan(28);
    expect(Math.max(...r.map((q) => q.metres))).toBeGreaterThan(400);
  });

  it("turning is worth more than standing there", () => {
    for (const at of ["langdans", "mormor"] as const) {
      const turned = rides(at, carver);
      const stood = rides(at, trimmer);
      expect(mid(turned.map((q) => q.score)), at).toBeGreaterThan(mid(stood.map((q) => q.score)));
      expect(mid(turned.map((q) => count(q, /turn|snap|cutback/))), at).toBeGreaterThanOrEqual(3);
      expect(mid(turned.map((q) => q.score)), at).toBeGreaterThan(4.5);
    }
  });

  it("whoever waits for the lip at Strupen gets a barrel", () => {
    const r = rides("strupen", hunter);
    expect(mid(r.map((q) => q.barrel))).toBeGreaterThan(2);
  });

  it("Mormor is the big one", () => {
    const r = rides("mormor", trimmer);
    expect(mid(r.map((q) => q.height))).toBeGreaterThan(8);
    const small = rides("plask", idle);
    for (const q of small) expect(q.height).toBeLessThan(3.5);
  });

  it("whoever stays out has one wave after another", () => {
    // Each of them lasts more than a minute.
    const { rides: all, state } = stayOut(sea, SOLIDS, "langdans", 50, trimmer(), 260);
    expect(all.length).toBeGreaterThanOrEqual(2);
    expect(state.save.rides).toBe(all.length);
    expect(state.save.breaks.langdans!.score).toBe(Math.max(...all.filter((r) => r.break === "langdans").map((r) => r.score)));
  });
});

/**
 * On the board the state is these three and nothing else: the hands as the patience of the board leaves them, the
 * rider's step, and the rules and the judge after it. That he can walk ashore as well must not move him by a bit.
 */
describe("the state on the board", () => {
  const cases: readonly (readonly [BreakId, number, () => Bot])[] = [["langdans", 98, carver], ["plask", 40, idle], ["strupen", 60, hunter], ["mormor", 71, flyer]];

  it.each(cases)("%s from %d s on: the same steps taken by hand give the same ride to the last bit, with an island behind him or none", (at, time, make) => {
    const ground = surveyOf(sea.world).groundAt;
    const [alone, landed] = [null, createSolid(joinLand([]), ground)].map((land) => createGameState(sea, SOLIDS, createStore(null), land, { time, at }));
    const rules = createWorldRules(sea, SOLIDS);
    const wait = rules.patience();
    const judge = createScorer();
    const w = makeWater();
    const r = makeRider();
    placeRider(r, sea, rules.placeAt(at, time), time);
    const bot = make();
    const sight = makeSight(alone);
    let told = 0;
    let steps = 0;
    // Until he falls: from there on it is about where he is put down, and that is looked for a little at a time.
    for (let i = 0; i < 45 * TUNE.hz && r.mode !== "fall"; i++) {
      const hands = { ...bot.hands(sight.look()) };
      const t = time + i * DT;
      const fresh: RideEvent[] = [];
      stepRider(r, wait(r, hands, t, DT), sea, t, DT, fresh);
      const now = time + (i + 1) * DT;
      rules.step(r, now, DT, judge.riding, fresh);
      sea.state(r.a, r.b, now, w);
      judge.step(r, w, DT, breakAt(r.p[0], r.p[2]), fresh);
      told += fresh.length;
      steps++;
      for (const s of [alone, landed]) {
        // Gliding on to the beach is getting off it, where there is a beach: from there on they are two stories.
        if (s === landed && landed.mode !== "surf") continue;
        s.step({ surf: hands, foot: { x: 1, y: 1, lookX: 0, lookY: 0, run: true, jump: true, down: false, act: false, board: false } }, 1.3, DT);
        if (s === landed && landed.mode !== "surf") continue;
        // Only what differs is worth writing out.
        if (JSON.stringify(s.rider) !== JSON.stringify(r)) expect(s.rider).toEqual(r);
        const own = s.events.filter((e) => e.k !== "money" && e.k !== "stoke" && e.k !== "party");
        // Which records it broke is for the save to say.
        const plain = (e: RideEvent): RideEvent => (e.k === "ride-over" ? { ...e, ride: { ...e.ride, best: [] } } : e);
        if (own.length > 0 || fresh.length > 0) expect(own.map(plain)).toEqual(fresh.map(plain));
      }
    }
    expect(alone.mode).toBe("surf");
    expect(steps).toBeGreaterThan(8 * TUNE.hz);
    expect(told).toBeGreaterThan(2);
  });
});
