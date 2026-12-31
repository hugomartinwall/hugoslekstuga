import { describe, expect, it } from "vitest";
import { createPace, guessTier, pixelsFor } from "../../lib/dyning/pace";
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
  it("is what the screen has, until that is more than anybody can fill", () => {
    expect(pixelsFor("high", 1, 1280, 720, 2)).toBe(2);
    expect(pixelsFor("high", 1, 1280, 720, 1)).toBe(1);
    for (const tier of ["high", "medium", "low"] as const) {
      const d = pixelsFor(tier, 1, 2560, 1440, 2);
      expect(2560 * 1440 * d * d).toBeLessThan(4.5e6);
    }
    expect(pixelsFor("medium", 1, 390, 844, 3)).toBeCloseTo(1.7);
    // An iPhone on its side, and the largest there is.
    for (const [w, h] of [[844, 390], [956, 440]]) expect(pixelsFor("low", 1, w, h, 3)).toBeCloseTo(1.5);
    expect(pixelsFor("low", 0.55, 3840, 2160, 1)).toBe(0.5);
  });
});
