import { describe, expect, it } from "vitest";
import { TOUCHES, crackle, struck } from "@/lib/house/engine/sound";
import { BEAT, CHIME, hertz, tune } from "@/lib/house/engine/tune";
import { listening } from "@/lib/house/listening";

/*
 * Nobody listens in here, but what can be measured is: nothing is louder
 * than it may be, nothing clicks, and the waltz is in time.
 */

const peak = (a: Float32Array) => a.reduce((m, x) => Math.max(m, Math.abs(x)), 0);

describe("the waltz on the radio", () => {
  const { strokes, length } = tune();

  it("is thirty-two bars of three", () => {
    expect(length).toBeCloseTo(32 * 3 * BEAT, 6);
    // a bass note on every first beat, two answers after it
    const bass = strokes.filter((s) => s.pitch <= 53 && s.force > 0.4);
    expect(bass).toHaveLength(32);
    bass.forEach((s, i) => expect(s.at).toBeCloseTo(i * 3 * BEAT, 1));
  });

  it("stays in D minor, with the one raised note that leads home", () => {
    const scale = new Set([2, 4, 5, 7, 9, 10, 0, 1]);
    for (const s of strokes) expect(scale.has(s.pitch % 12), `note ${s.pitch}`).toBe(true);
  });

  it("is played by a hand: in order, never too hard, never before it begins", () => {
    let was = 0;
    for (const s of strokes) {
      expect(s.at).toBeGreaterThanOrEqual(was);
      expect(s.at).toBeLessThan(length);
      expect(s.force).toBeGreaterThan(0.1);
      expect(s.force).toBeLessThan(1);
      was = s.at;
    }
  });

  it("is the same every time", () => {
    expect(tune()).toEqual({ strokes, length });
  });

  it("gives the letters a chime of their own, low to high", () => {
    expect(CHIME).toHaveLength(13);
    for (let i = 1; i < CHIME.length; i++) expect(CHIME[i]).toBeGreaterThan(CHIME[i - 1]);
    expect(hertz(69)).toBe(440);
  });
});

describe("struck things", () => {
  it("begin and end at nothing, so they do not click", () => {
    const a = struck(44100, 294, [[1, 0.8, 0.5], [3.93, 0.26, 0.16]], 0.1);
    expect(Math.abs(a[0])).toBeLessThan(0.02);
    expect(Math.abs(a[a.length - 1])).toBeLessThan(0.001);
    expect(peak(a)).toBeLessThan(1.2);
    expect(peak(a.slice(0, 4410))).toBeGreaterThan(0.4);
  });

  it("leave out what the machine cannot play", () => {
    const a = struck(22050, 9000, [[1, 0.5, 0.2], [2, 0.5, 0.2]], 0);
    expect(a.every(Number.isFinite)).toBe(true);
    expect(peak(a)).toBeLessThan(0.51);
  });
});

describe("the fire", () => {
  it("crackles without a seam and without a bang", () => {
    const rate = 22050;
    const a = crackle(rate * 6, rate, 1234);
    expect(a.every(Number.isFinite)).toBe(true);
    expect(peak(a)).toBeLessThan(0.9);
    // mostly silence between the cracks
    const quiet = a.filter((x) => Math.abs(x) < 0.01).length / a.length;
    expect(quiet).toBeGreaterThan(0.6);
    expect(quiet).toBeLessThan(0.995);
  });
});

describe("what the small things sound like", () => {
  const all = Object.entries(TOUCHES).flatMap(([name, t]) => [0, 1, 2, 3, 4].map((pitch) => ({ name: `${name} ${pitch}`, level: t.level, a: t.make(22050, pitch) })));

  it("begins and ends at nothing", () => {
    for (const { name, a } of all) {
      expect(a.every(Number.isFinite), name).toBe(true);
      expect(Math.abs(a[0]), name).toBeLessThan(0.02);
      expect(Math.abs(a[a.length - 1]), name).toBeLessThan(0.01);
    }
  });

  it("is never louder than a hand on wood, and never so soft that nobody hears it", () => {
    for (const { name, level, a } of all) {
      expect(peak(a) * level, name).toBeLessThan(0.55);
      expect(peak(a) * level, name).toBeGreaterThan(0.015);
    }
  });

  it("is short: a touch, not a tune", () => {
    for (const { name, a } of all) expect(a.length / 22050, name).toBeLessThan(1.6);
  });
});

describe("the switch", () => {
  it("is off until somebody turns it on, and says so once", () => {
    let told = 0;
    const stop = listening.subscribe(() => told++);
    expect(listening.get()).toBe(false);
    expect(listening.never()).toBe(false);
    listening.set(true);
    listening.set(true);
    expect(listening.get()).toBe(true);
    expect(told).toBe(1);
    listening.set(false);
    stop();
    listening.set(true);
    expect(told).toBe(2);
    listening.set(false);
  });
});
