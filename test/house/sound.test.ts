import { afterEach, describe, expect, it, vi } from "vitest";
import { BEE, blackbird, bumble, CRICKETS, crickets, HALF_RATE, POINTS, STREAM, trickle, type Line } from "@/lib/house/engine/evening";
import { crackle, dice, struck } from "@/lib/house/engine/raw";
import { createSound } from "@/lib/house/engine/sound";
import { TOUCHES } from "@/lib/house/engine/touches";
import { BEAT, CHIME, hertz, tune } from "@/lib/house/engine/tune";
import { listening } from "@/lib/house/listening";

/*
 * Nobody listens in here, but what can be measured is: nothing is louder
 * than it may be, nothing clicks, and the waltz is in time.
 */

const peak = (a: Float32Array) => a.reduce((m, x) => Math.max(m, Math.abs(x)), 0);
const decibel = (x: number) => 20 * Math.log10(x);
/** How loud it is where it is loudest, over a few hundredths of a second. */
function loudest(a: Float32Array, rate: number, seconds = 0.03): number {
  const n = Math.min(a.length, Math.round(rate * seconds));
  let sum = 0;
  let most = 0;
  a.forEach((x, i) => {
    sum += x * x - (i >= n ? a[i - n] ** 2 : 0);
    most = Math.max(most, sum);
  });
  return Math.sqrt(most / n);
}
/** How much of one note there is in something. */
function tone(a: Float32Array, rate: number, f: number): number {
  let re = 0;
  let im = 0;
  a.forEach((x, i) => {
    const soft = x * Math.sin((Math.PI * i) / a.length) ** 2;
    re += soft * Math.cos((2 * Math.PI * f * i) / rate);
    im += soft * Math.sin((2 * Math.PI * f * i) / rate);
  });
  return Math.hypot(re, im) / a.length;
}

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

  it("is as loud on every machine, however finely that cuts its sound", () => {
    for (const [name, t] of Object.entries(TOUCHES))
      for (const pitch of [0, 1, 2]) {
        const [half, whole] = [22050, 48000].map((rate) => ({ rate, a: t.make(rate, pitch) }));
        // the finer one can play higher notes as well, and that is all the difference there is
        expect(Math.abs(decibel(loudest(whole.a, whole.rate) / loudest(half.a, half.rate))), `${name} ${pitch}`).toBeLessThan(2.5);
        expect(peak(whole.a) * t.level, `${name} ${pitch}`).toBeLessThan(0.55);
      }
  });
});

describe("the blackbird", () => {
  const next = blackbird(dice(1958));
  const song: Line[] = Array.from({ length: 60 }, next);
  /** Where it can be heard, and how high it is there. */
  const heard = (l: Line, over = 0.02) => [...l.loud].flatMap((x, i) => (x > over ? [{ i, x, f: l.hertz[i] }] : []));

  it("sings phrases, and takes a breath between them", () => {
    for (const l of song) {
      expect(l.hertz).toHaveLength(l.loud.length);
      expect(l.seconds).toBeCloseTo((l.loud.length - 1) / POINTS, 6);
      expect(l.seconds).toBeGreaterThan(0.5);
      expect(l.seconds).toBeLessThan(4);
      expect([l.loud[0], l.loud[l.loud.length - 1]]).toEqual([0, 0]);
      expect(Math.max(...l.loud)).toBeLessThan(1.35);
      expect([...l.hertz].every((f) => f > 1000 && f < 9000)).toBe(true);
    }
  });

  it("whistles low and slowly, and chuckles high up under its breath", () => {
    const flutes = song.flatMap((l) => heard(l, 0.4));
    const chuckles = song.flatMap((l) => heard(l)).filter(({ f }) => f > 3400);
    expect(flutes.every(({ f }) => f > 1400 && f < 3400)).toBe(true);
    expect(chuckles.length).toBeGreaterThan(200);
    expect(Math.max(...chuckles.map(({ x }) => x))).toBeLessThan(0.35);
  });

  it("slides from note to note and never jumps while it can be heard", () => {
    for (const l of song) {
      const jumps = [...l.hertz].map((f, i) => (i > 0 && Math.min(l.loud[i - 1], l.loud[i]) > 0.3 ? Math.abs(f / l.hertz[i - 1] - 1) : 0));
      expect(Math.max(...jumps)).toBeLessThan(0.06);
    }
  });

  it("does not begin twice in the same way, nor sing one phrase twice", () => {
    // the first note, as high as it is in the middle
    const first = song.map((l) => {
      const all = heard(l, 0.1);
      return all[Math.min(40, all.length - 1)].f;
    });
    expect(new Set(first.map(Math.round)).size).toBeGreaterThan(55);
    expect(new Set(song.map((l) => [...l.hertz].map(Math.round).join())).size).toBe(song.length);
  });
});

describe("the evening", () => {
  const [left, right] = crickets();

  it("goes round without a seam, and never too loud", () => {
    for (const [a, seconds] of [[left, CRICKETS], [right, CRICKETS], [bumble(), BEE], [trickle(), STREAM]] as const) {
      expect(a.length).toBe(Math.floor(HALF_RATE * seconds));
      expect(a.every(Number.isFinite)).toBe(true);
      expect(peak(a)).toBeLessThan(0.9);
      // from the last to the first it is no farther than it is anywhere else
      const steps = a.map((x, i) => Math.abs(x - a[(i || a.length) - 1]));
      expect(steps[0]).toBeLessThanOrEqual(peak(steps.slice(1)));
    }
  });

  it("has a cricket on the right that is a clean note, in threes", () => {
    // five seconds in which the other one is there too, a little higher
    const part = right.subarray(3 * HALF_RATE, 5 * HALF_RATE);
    const at = [3000, 3900, 4690, 6200, 7500].map((f) => tone(part, HALF_RATE, f));
    for (const f of [0, 1, 3, 4]) expect(decibel(at[2] / at[f])).toBeGreaterThan(20);
    // and it is the one that one hears on the right
    expect(decibel(at[2] / tone(left.subarray(3 * HALF_RATE, 5 * HALF_RATE), HALF_RATE, 4690))).toBeGreaterThan(5);
  });

  it("has a bumblebee that is a low note, and water that runs evenly", () => {
    const bee = bumble();
    const around = (f: number) => Math.max(...[-9, -6, -3, 0, 3, 6, 9].map((d) => tone(bee, HALF_RATE, f + d)));
    expect(decibel(around(172) / around(120))).toBeGreaterThan(12);
    const water = trickle();
    const third = water.length / 3;
    for (const k of [0, 1, 2]) expect(Math.abs(decibel(loudest(water.slice(k * third, (k + 1) * third), HALF_RATE, 1) / loudest(water, HALF_RATE, 1)))).toBeLessThan(6);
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

describe("the speaker", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.restoreAllMocks();
  });

  /** As much of a browser as it takes, and one that lets sound begin only inside a press. */
  function browser() {
    const page = Object.assign(new EventTarget(), { hidden: false });
    const session = { type: "auto" };
    vi.stubGlobal("document", page);
    vi.stubGlobal("navigator", { audioSession: session });
    vi.stubGlobal("window", { setTimeout: (f: () => void) => f() });
    vi.spyOn(console, "error").mockImplementation(() => {}); // there is nothing here to play the tune with
    const knob = () => ({ value: 0, cancelScheduledValues() {}, setTargetAtTime() {} });
    const box = () => ({ gain: knob(), threshold: knob(), knee: knob(), ratio: knob(), attack: knob(), release: knob(), connect: (to: unknown) => to });
    const ctx = {
      state: "suspended",
      currentTime: 0,
      sampleRate: 48000,
      destination: {},
      createGain: box,
      createDynamicsCompressor: box,
      pressed: false,
      resume(): Promise<void> {
        if (!this.pressed) return Promise.reject(new Error("not inside a press"));
        this.state = "running";
        return Promise.resolve();
      },
      suspend(): void {
        this.state = "suspended";
      },
      close(): void {
        this.state = "closed";
      },
    };
    const press = () => {
      ctx.pressed = true;
      page.dispatchEvent(new Event("pointerdown"));
      ctx.pressed = false;
    };
    return { ctx, press, session, sound: createSound(ctx as unknown as AudioContext) };
  }

  it("is woken by the next press when it was not allowed to begin", () => {
    const { ctx, press } = browser();
    expect(ctx.state).toBe("suspended");
    press();
    expect(ctx.state).toBe("running");
  });

  it("stays asleep when it is switched off, whatever is pressed", () => {
    const { ctx, press, sound } = browser();
    press();
    sound.set(false);
    expect(ctx.state).toBe("suspended");
    press();
    expect(ctx.state).toBe("suspended");
  });

  it("is heard with the ringer off only while it is on, and lets go of the page when it leaves", () => {
    const { ctx, press, session, sound } = browser();
    expect(session.type).toBe("playback");
    sound.set(false);
    expect(session.type).toBe("auto");
    sound.set(true);
    expect(session.type).toBe("playback");
    sound.destroy();
    expect(session.type).toBe("auto");
    expect(ctx.state).toBe("closed");
    press();
    expect(ctx.state).toBe("closed");
  });
});
