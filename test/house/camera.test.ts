import { existsSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { type Pads, type Pose, type Still, NO_PADS, between, cut, dwell, eye, frame, resist, stopFor } from "@/lib/house/engine/camera";
import { Pendulum, Spring } from "@/lib/house/engine/motion";
import { OPENINGS, STOPS, type StopName } from "@/lib/house/places";
import notes from "@/lib/house/stills.json";

const RAD = Math.PI / 180;
const names = Object.keys(STOPS) as StopName[];
const stills: Record<string, Still> = notes;

/** Where a point lands in the window, -1..1 both ways, with the lens shift. */
function onScreen(name: StopName, aspect: number, pads: Pads, p: [number, number, number]): [number, number] {
  return seen(frame(STOPS[name], aspect, pads), aspect, p);
}

function seen(pose: Pose, aspect: number, p: [number, number, number]): [number, number] {
  const e = eye(pose, 0, 0);
  const f = [pose.x - e[0], pose.y - e[1], pose.z - e[2]];
  const len = Math.hypot(...f);
  const fwd = f.map((v) => v / len);
  const right = [-fwd[2], 0, fwd[0]];
  const rl = Math.hypot(...right);
  right[0] /= rl;
  right[2] /= rl;
  const up = [right[1] * fwd[2] - right[2] * fwd[1], right[2] * fwd[0] - right[0] * fwd[2], right[0] * fwd[1] - right[1] * fwd[0]];
  const d = [p[0] - e[0], p[1] - e[1], p[2] - e[2]];
  const dot = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const depth = dot(d, fwd);
  const tan = Math.tan((pose.fov * RAD) / 2);
  return [dot(d, right) / depth / tan / aspect + pose.sx, dot(d, up) / depth / tan + pose.sy];
}

describe("the framing", () => {
  const windows: [string, number][] = [["phone", 390 / 844], ["tablet", 820 / 1180], ["laptop", 1440 / 900], ["wide", 2560 / 1080]];
  const pads: [string, Pads][] = [["alone", NO_PADS], ["words at the left", { l: 0.36, r: 0, t: 0, b: 0 }], ["words below", { l: 0, r: 0, t: 0, b: 0.4 }]];

  for (const name of names)
    for (const [w, aspect] of windows)
      for (const [says, p] of pads) {
        if (aspect < 1 && p.l) continue;
        it(`keeps the middle of ${name} clear of the words (${w}, ${says})`, () => {
          const s = stopFor(STOPS[name], aspect);
          const [x, y] = onScreen(name, aspect, p, [(s.box[0] + s.box[1]) / 2, (s.box[2] + s.box[3]) / 2, s.z]);
          expect(x).toBeCloseTo(p.l - p.r, 4);
          expect(y).toBeCloseTo(p.b - p.t, 4);
        });
      }

  it("fits the whole house in every window", () => {
    for (const [, aspect] of windows) {
      const s = stopFor(STOPS.house, aspect);
      for (const x of [s.box[0], s.box[1]])
        for (const y of [s.box[2], s.box[3]]) {
          const [sx, sy] = onScreen("house", aspect, NO_PADS, [x, y, s.z]);
          expect(Math.abs(sx)).toBeLessThan(1.03);
          expect(Math.abs(sy)).toBeLessThan(1.03);
        }
    }
  });

  it("never turns so far that it looks behind the cut", () => {
    for (const name of names) expect(Math.abs(STOPS[name].az) + STOPS[name].turn).toBeLessThan(75);
  });
});

describe("the still pictures", () => {
  const pictures = ["house", "open", "about", "hall", "attic"].flatMap((name) => ["wide", "wider", "widest", "wide-light", "widest-light", "tall"].map((shape) => `${name}-${shape}`));

  it("are all there, and the engine knows how each was taken", () => {
    expect(Object.keys(stills).sort()).toEqual([...pictures].sort());
    for (const name of pictures) {
      expect(existsSync(`public/house/poster/${name}.webp`), name).toBe(true);
      expect(STOPS).toHaveProperty(stills[name].stop);
      expect(stills[name].aspect < 1).toBe(name.endsWith("-tall"));
    }
  });

  it("go on as the real thing where a window has cut them", () => {
    for (const { stop, aspect: was, pads } of Object.values(stills)) {
      const name = stop as StopName;
      const whole = frame(STOPS[name], was, pads);
      for (const aspect of was < 1 ? [0.46, 0.58, 0.75, 1] : [1.02, 1.33, 1.6, 1.78, 2.05, 2.6])
        for (const at of [[0.5, 0.5], [0.18, 0.5], [0.5, 0]] as const)
          for (const point of [[0, 0, 2.2], [-3, 5, 0], [4, -2, 1]] as [number, number, number][]) {
            // the browser: as large as it takes to cover the window, and `at` says which part hangs over
            const [x, y] = seen(whole, was, point);
            const [w, h] = [Math.max(aspect, was), Math.max(1, aspect / was)]; // the picture, where the window is `aspect` wide and 1 high
            const left = (aspect - w) * at[0] + ((x + 1) / 2) * w;
            const top = (1 - h) * at[1] + ((1 - y) / 2) * h;
            const [cx, cy] = seen(cut(whole, was, aspect, at), aspect, point);
            expect(((cx + 1) / 2) * aspect).toBeCloseTo(left, 6);
            expect((1 - cy) / 2).toBeCloseTo(top, 6);
          }
    }
  });
});

describe("the way between two stops", () => {
  it("starts at one and ends at the other", () => {
    const a = frame(STOPS.cellar, 1.6);
    const b = frame(STOPS.attic, 1.6);
    expect(between(a, b, 0)).toEqual(a);
    expect(between(a, b, 1)).toEqual(b);
    expect(between(a, b, 0.5).far).toBeGreaterThan(Math.max(a.far, b.far));
  });

  it("holds still near a stop and never goes backwards", () => {
    expect(dwell(0.1)).toBe(0);
    expect(dwell(0.9)).toBe(1);
    let was = 0;
    for (let t = 0; t <= 1; t += 0.01) {
      expect(dwell(t)).toBeGreaterThanOrEqual(was);
      was = dwell(t);
    }
  });

  it("turns less and less near the limit, and never past it", () => {
    expect(resist(1, 40)).toBeCloseTo(1, 2);
    expect(resist(400, 40)).toBeLessThanOrEqual(40);
    expect(resist(-400, 40)).toBeGreaterThanOrEqual(-40);
    expect(resist(10, 0)).toBe(0);
  });
});

describe("things that hang and settle", () => {
  it("comes to rest where it is pulled", () => {
    const s = new Spring(0, 1, 0.7);
    s.target = 1;
    for (let i = 0; i < 600; i++) s.step(1 / 60);
    expect(s.x).toBeCloseTo(1, 3);
  });

  it("does not care about the frame rate", () => {
    const run = (fps: number) => {
      const p = new Pendulum(0.6, 0.35);
      p.push(1.2, 0.4);
      for (let i = 0; i < fps * 2; i++) p.step(1 / fps, 0, 0);
      return [p.ax, p.az];
    };
    const [ax, az] = run(120);
    const [bx, bz] = run(30);
    expect(bx).toBeCloseTo(ax, 2);
    expect(bz).toBeCloseTo(az, 2);
  });

  it("survives a long pause", () => {
    const p = new Pendulum(0.6, 0.35, 1);
    p.push(40, 40);
    for (let i = 0; i < 200; i++) p.step(4, 1, 1);
    expect(Math.abs(p.ax)).toBeLessThanOrEqual(1.1);
    expect(Math.abs(p.az)).toBeLessThanOrEqual(1.1);
  });
});

describe("the openings", () => {
  it("do not overlap, so the pointer is over one room at most", () => {
    for (const a of OPENINGS)
      for (const b of OPENINGS) {
        if (a === b) continue;
        const apart = a.box[1] <= b.box[0] || b.box[1] <= a.box[0] || a.box[3] <= b.box[2] || b.box[3] <= a.box[2];
        expect(apart, `${a.room} and ${b.room}`).toBe(true);
      }
  });
});
