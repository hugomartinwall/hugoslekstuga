import { describe, expect, it } from "vitest";
import { createBeat, createPace, guessTier, pixelsFor } from "../../lib/dyning/pace";
import type { QualityTier } from "../../lib/dyning/types";

/**
 * Machines made of one sum each: what a frame costs in pixels, what it
 * costs besides, and how often the screen asks. The pace has to find each
 * of them a picture that moves.
 */

type Machine = { perPixel: number; besides: number; plainer?: number; screen?: number; tells?: boolean };

const WEIGHT: Record<QualityTier, number> = { high: 1, medium: 0.55, low: 0.25 };

/** Plays for `seconds` and says how it ended, and when the picture last dragged. */
function play(first: QualityTier, m: Machine, seconds: number, fix?: QualityTier) {
  const pace = createPace(first);
  if (fix) pace.fix(fix);
  const beat = m.screen ?? 1000 / 60;
  let t = 0;
  let ms = beat;
  let changes = 0;
  let dragged = 0;
  while (t < seconds * 1000) {
    const work = m.perPixel * pace.scale ** 2 * WEIGHT[pace.tier] + m.besides;
    ms = Math.max(1, Math.ceil(work / beat - 1e-6)) * beat;
    t += ms;
    if (ms > 34) dragged = t;
    if (pace.frame(ms, m.tells ? work : undefined)) changes++;
  }
  return { ms, scale: pace.scale, tier: pace.tier, changes, dragged: dragged / 1000 };
}

describe("a machine with room to spare", () => {
  it("is left alone, at sixty and at a hundred and twenty", () => {
    for (const screen of [1000 / 60, 1000 / 120]) expect(play("high", { perPixel: 5, besides: 2, screen }, 60)).toMatchObject({ changes: 0, scale: 1, tier: "high" });
  });
});

describe("a machine that is a little slow", () => {
  it("loses pixels and keeps its sea", () => {
    const end = play("high", { perPixel: 24, besides: 2 }, 20);
    expect(end.tier).toBe("high");
    expect(end.scale).toBeGreaterThan(0.6);
    expect(end.scale).toBeLessThan(0.85);
    expect(end.ms).toBeLessThan(17);
  });

  it("does not go up and down for ever, and knows better if it is told", () => {
    expect(play("high", { perPixel: 24, besides: 2 }, 600).changes).toBeLessThan(16);
    expect(play("high", { perPixel: 24, besides: 2, tells: true }, 600).changes).toBeLessThan(16);
  });

  it("gets its pixels and its sea back when whatever was slowing it is over", () => {
    const pace = createPace("high");
    for (let i = 0; i < 700; i++) pace.frame(33.4, 30);
    expect(pace.tier).not.toBe("high");
    for (let i = 0; i < 9000; i++) pace.frame(16.7, 4);
    expect(pace).toMatchObject({ scale: 1, tier: "high" });
  });

  it("is not judged by its first moments", () => {
    const pace = createPace("high");
    for (let i = 0; i < 12; i++) expect(pace.frame(110)).toBe(false);
    for (let i = 0; i < 300; i++) expect(pace.frame(16.7)).toBe(false);
  });
});

describe("a machine that is far too slow", () => {
  it("is out of the worst of it within seconds, even where every frame looks like a hitch", () => {
    for (const perPixel of [90, 200, 400]) {
      const end = play("high", { perPixel, besides: 3 }, 25);
      expect(end.tier, `${perPixel}`).not.toBe("high");
      expect(end.ms, `${perPixel}`).toBeLessThan(perPixel / 4);
    }
    // And it does not go back to see whether it was really that bad.
    expect(play("high", { perPixel: 90, besides: 3 }, 120).dragged).toBeLessThan(8);
  });

  it("keeps what was asked for by name, and only draws it smaller", () => {
    expect(play("high", { perPixel: 90, besides: 3 }, 30, "high")).toMatchObject({ tier: "high", scale: 0.55 });
  });
});

describe("a screen that asks for thirty", () => {
  it("is not a slow machine, if it is told how little work there was", () => {
    expect(play("medium", { perPixel: 14, besides: 3, screen: 1000 / 30, tells: true }, 60)).toMatchObject({ changes: 0, tier: "medium", scale: 1 });
  });

  it("still gets help where the work does not fit", () => {
    const end = play("medium", { perPixel: 90, besides: 3, screen: 1000 / 30, tells: true }, 60);
    expect(end.ms).toBeLessThan(34);
  });
});

describe("how often it draws", () => {
  /** A screen that asks `hz` times a second, and says when as this browser says it. Gives the ms between one picture and the next, after the first second. */
  const between = (hz: number, said: (ms: number) => number = (ms) => ms, late: (i: number) => boolean = () => false): number[] => {
    const beat = createBeat();
    const at: number[] = [];
    for (let i = 0; i < hz * 6; i++) {
      const t = (i * 1000) / hz;
      if (!late(i) && beat.due(said(t))) at.push(t);
    }
    return at.filter((t) => t > 1000).map((t, i, all) => t - (all[i - 1] ?? NaN)).slice(1);
  };
  const rate = (gaps: number[]): number => Math.round(1000 / (gaps.reduce((a, b) => a + b, 0) / gaps.length));

  it("is sixty a second, or as near as the screen can: more than that is only heat", () => {
    // A MacBook asks a hundred and twenty times.
    for (const [hz, drawn] of [[120, 60], [240, 60], [144, 72], [165, 55], [180, 60]]) expect(rate(between(hz)), `${hz}`).toBe(drawn);
  });

  it("is every time the screen asks, where that is not too often", () => {
    for (const hz of [30, 48, 50, 60, 75, 90, 100]) expect(rate(between(hz)), `${hz}`).toBe(hz);
  });

  it("is always the same number of turns of the screen, or it would stutter", () => {
    for (const hz of [30, 50, 60, 75, 90, 100, 120, 144, 165, 240]) {
      const gaps = between(hz);
      expect(Math.max(...gaps) - Math.min(...gaps), `${hz}`).toBeLessThan(1e-6);
      // Safari says the time in whole milliseconds, and another browser shakes a little.
      for (const said of [Math.round, Math.floor, (t: number) => t + 0.4 * Math.sin(t * 7)]) {
        const shaken = between(hz, said);
        expect(Math.max(...shaken) - Math.min(...shaken), `${hz} ${said}`).toBeLessThan(1e-6);
      }
    }
  });

  it("makes up for a turn that was missed as soon as it can", () => {
    // Every thirtieth is late: nobody waits for more than one turn longer than it takes.
    const gaps = between(120, undefined, (i) => i % 30 === 7);
    expect(Math.max(...gaps)).toBeLessThan(26);
    expect(rate(gaps)).toBeGreaterThanOrEqual(56);
  });

  it("notices when the page is moved to another screen", () => {
    const beat = createBeat();
    let t = 0;
    const play = (hz: number, seconds: number): number => {
      let n = 0;
      for (let i = 0; i < hz * seconds; i++) if (beat.due((t += 1000 / hz))) n++;
      return n / seconds;
    };
    play(120, 2);
    play(60, 1);
    expect(play(60, 2)).toBe(60);
    play(120, 1);
    expect(play(120, 2)).toBe(60);
  });

  it("holds nothing back after a slow stretch", () => {
    // While a new part of the island comes in, or on a telephone that was saving its battery.
    for (const slow of [15, 20, 30, 45]) {
      const beat = createBeat();
      let t = 0;
      for (let i = 0; i < 60; i++) beat.due((t += 1000 / slow));
      for (let i = 0; i < 60; i++) expect(beat.due((t += 1000 / 60)), `${slow} ${i}`).toBe(true);
    }
  });

  it("does not stutter when a screen gets quicker, as some do under a finger", () => {
    for (const [from, to] of [[60, 120], [30, 60], [30, 120], [60, 144], [72, 144]])
      // Chrome says the time in tenths of a millisecond.
      for (const said of [(t: number) => t, (t: number) => Math.round(t * 10) / 10]) {
        const beat = createBeat();
        const turns: number[] = [];
        let t = 0;
        let since = 0;
        for (let i = 0; i < from + to; i++) {
          t += 1000 / (i < from ? from : to);
          since++;
          if (!beat.due(said(t))) continue;
          if (i >= from) turns.push(since);
          since = 0;
        }
        // Every turn until it has noticed, and then the pace it keeps.
        const changes = turns.filter((n, i) => i > 0 && n !== turns[i - 1]).length;
        expect(changes, `${from} ${to} ${turns.join("")}`).toBeLessThanOrEqual(1);
      }
  });

  it("draws at once after a rest", () => {
    const beat = createBeat();
    for (let i = 0; i < 200; i++) beat.due((i * 1000) / 120);
    expect(beat.due(9000)).toBe(true);
  });
});

describe("a hitch", () => {
  it("says nothing about the machine", () => {
    const pace = createPace("high");
    for (let i = 0; i < 2000; i++) expect(pace.frame(i % 50 === 0 ? 400 : 16.7)).toBe(false);
  });
});

describe("the first guess", () => {
  it("starts where the machine probably is", () => {
    expect(guessTier("ANGLE (Apple, ANGLE Metal Renderer: Apple M2 Ultra, Unspecified Version)", false, 24)).toBe("high");
    expect(guessTier("Apple GPU", false, 10)).toBe("high");
    expect(guessTier("Apple GPU", true, 6)).toBe("medium");
    expect(guessTier("ANGLE (Intel, Intel(R) Iris(R) Xe Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)", false, 8)).toBe("medium");
    expect(guessTier("ANGLE (AMD, AMD Radeon(TM) Graphics Direct3D11 vs_5_0 ps_5_0, D3D11)", false, 12)).toBe("medium");
    expect(guessTier("ANGLE (NVIDIA, NVIDIA GeForce RTX 3060 Direct3D11 vs_5_0 ps_5_0, D3D11)", false, 12)).toBe("high");
    expect(guessTier("Adreno (TM) 730", true, 8)).toBe("medium");
    expect(guessTier("Mali-G52 MC2", true, 8)).toBe("low");
    expect(guessTier("Google SwiftShader", false, 4)).toBe("low");
  });
});

describe("how many pixels", () => {
  it("is what the screen has, until that is more than anybody can see or a card should have to fill", () => {
    expect(pixelsFor("high", 1, 1280, 720, 1)).toBe(1);
    // A MacBook has two to each of the page's. Nobody misses the last of them, and they are a fourth of the work and the heat.
    for (const [w, h] of [[1280, 720], [1512, 830], [1512, 982]]) expect(pixelsFor("high", 1, w, h, 2), `${w}`).toBeGreaterThan(1.54);
    for (const [w, h] of [[1280, 720], [1512, 830], [1512, 982], [1728, 970], [1728, 1117], [1920, 1080], [2560, 1440], [3840, 2160]])
      for (const tier of ["high", "medium", "low"] as const)
        for (const screen of [1, 2]) {
          const d = pixelsFor(tier, 1, w, h, screen);
          expect(d).toBeLessThanOrEqual(1.6);
          expect(w * h * d * d, `${tier} ${w}`).toBeLessThan(3.7e6);
        }
    // Who gets a plainer sea because the card cannot keep up does not get more pixels with it.
    for (const [w, h] of [[900, 600], [1280, 720], [2560, 1440]]) expect(pixelsFor("medium", 1, w, h, 2)).toBeLessThanOrEqual(pixelsFor("high", 1, w, h, 2));
    expect(pixelsFor("medium", 1, 390, 844, 3)).toBeCloseTo(1.6);
    // An iPhone on its side, and the largest there is.
    for (const [w, h] of [[844, 390], [956, 440]]) expect(pixelsFor("low", 1, w, h, 3)).toBeCloseTo(1.5);
    expect(pixelsFor("low", 0.55, 3840, 2160, 1)).toBe(0.5);
  });

  it("is every one of an ordinary screen's: where one can see the dots, a picture with a few fewer is blurred all over", () => {
    for (const [w, h, screen] of [[1280, 720, 1.5], [1536, 864, 1.25], [1920, 1080, 1], [2048, 1152, 1.25], [2560, 1440, 1], [2560, 1600, 1]])
      expect(pixelsFor("high", 1, w, h, screen), `${w}x${h} ${screen}`).toBe(screen);
  });

  it("is as fine for somebody who has made the page larger", () => {
    // The browser's zoom on a MacBook: the page has fewer pixels of its own, and the screen has as many as before.
    const share = (zoom: number): number => pixelsFor("high", 1, 1512 / zoom, 830 / zoom, 2 * zoom) / (2 * zoom);
    for (const zoom of [0.9, 1.1, 1.25]) expect(share(zoom), `${zoom}`).toBeGreaterThan(0.79);
    // But nowhere more than two to each of the page's, for that is a card's work again.
    for (const [w, h] of [[390, 844], [820, 1180], [1008, 553]]) expect(pixelsFor("high", 1, w, h, 3)).toBeLessThanOrEqual(2);
  });
});
