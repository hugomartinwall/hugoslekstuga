import { describe, expect, it } from "vitest";
import { createGovernor } from "@/lib/house/engine/govern";

/*
 * Machines on paper: each says how long a picture takes at a given scale. The
 * governor should find the most dots a machine can fill, leave alone the one
 * that is slow for another reason, and come to rest.
 */

/** A screen shows a picture at its next beat, never between two. */
const beat = (hz: number) => (ms: number) => (Math.ceil((ms - 0.01) / (1000 / hz)) * 1000) / hz;

function run(machine: (scale: number, second: number) => number, seconds: number) {
  const g = createGovernor();
  const changes: { at: number; scale: number }[] = [];
  let t = 0;
  while (t < seconds) {
    const ms = machine(g.scale, t);
    t += ms / 1000;
    if (g.frame(ms)) changes.push({ at: t, scale: g.scale });
  }
  return { scale: g.scale, changes, hopeless: g.hopeless };
}

describe("the governor", () => {
  it("leaves a quick machine alone", () => {
    expect(run(() => beat(60)(9), 120).changes).toEqual([]);
    expect(run(() => beat(120)(7), 120).changes).toEqual([]);
  });

  it("gives every dot back to a browser that saves its battery", () => {
    const { scale, changes } = run(() => beat(30)(9), 120);
    expect(scale).toBe(1);
    expect(changes.length).toBe(2); // asked once
    expect(changes[1].at - changes[0].at).toBeLessThan(2);
  });

  it("gives them back when the trouble is not the dots", () => {
    expect(run((s) => 44 + 4 * s * s, 60).scale).toBe(1);
  });

  it("finds what a small graphics card can fill, and stays there", () => {
    // 60 % more dots than it can draw in time
    const { scale, changes } = run((s) => beat(60)(26 * s * s), 300);
    expect(scale).toBeLessThan(0.81);
    expect(scale).toBeGreaterThan(0.6);
    expect(changes.filter((c) => c.at > 60).length).toBeLessThan(5); // it tries again now and then, less and less
    // and it did not take long to get there
    expect(changes.filter((c) => c.at < 8).at(-1)!.scale).toBe(scale);
  });

  it("goes as low as it may for a very slow one, and no lower", () => {
    const { scale, changes } = run((s) => 120 * s * s + 4, 60);
    expect(scale).toBe(0.5);
    expect(changes.length).toBeLessThan(4);
  });

  it("helps the slowest machines of all, and soon", () => {
    const { scale, changes } = run((s) => 700 * s * s + 10, 60);
    expect(scale).toBe(0.5);
    expect(changes[0].at).toBeLessThan(6);
    expect(changes.length).toBeLessThan(4);
  });

  it("knows a tired phone that cannot fill the dots for its thirty either", () => {
    const found = [34, 40, 50, 60, 80].map((ms) => run((s) => beat(30)(ms * s * s), 240));
    expect(found.map((f) => f.scale)).toEqual([0.86, 0.86, 0.73, 0.73, 0.61]);
    for (const f of found) expect(f.changes.filter((c) => c.at > 60).length).toBeLessThan(5);
  });

  it("gives up only where there is no hope", () => {
    expect(run((s) => 700 * s * s + 10, 60).hopeless).toBe(true); // five a second, and that is the best of it
    expect(run((s) => 3000 * s * s, 60).hopeless).toBe(true);
    expect(run(() => 4000, 60).hopeless).toBe(true);
    expect(run((s) => 120 * s * s + 4, 60).hopeless).toBe(false); // slow, but it moves
    let n = 0;
    expect(run(() => (++n % 50 === 0 ? 3.6e6 : 16.7), 3.6e4).hopeless).toBe(false); // an hour in another tab
  });

  it("comes back when it was only busy for a while", () => {
    const { scale } = run((s, t) => beat(60)(t < 12 ? 40 * s * s : 9), 240);
    expect(scale).toBe(1);
  });

  it("does not mind a hiccup", () => {
    let n = 0;
    expect(run(() => (++n % 90 === 0 ? 120 : 16.7), 60).changes).toEqual([]);
    expect(run(() => (++n % 70 === 0 ? 900 : 16.7), 60).changes).toEqual([]);
    // an hour in another tab
    expect(run(() => (++n % 50 === 0 ? 3.6e6 : 16.7), 3.6e4).changes).toEqual([]);
  });
});
