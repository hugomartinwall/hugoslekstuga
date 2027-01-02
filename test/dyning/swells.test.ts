/**
 * The drawn sea behind the door, with a stand-in for the canvas: it knows
 * whether anything has been painted since it was last emptied, and how
 * many pictures have been.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { bearsWorker } from "../../lib/dyning/ui/swells";
import { runSwells } from "../../lib/dyning/ui/swells-run";

class Sheet {
  painted = false;
  pictures = 0;
  #w: number;
  #h: number;
  constructor(w = 0, h = 0) {
    this.#w = w;
    this.#h = h;
  }
  // As in a browser: a canvas that is given a size is emptied by it, the same size or not.
  get width(): number { return this.#w; }
  set width(v: number) { this.#w = v; this.painted = false; }
  get height(): number { return this.#h; }
  set height(v: number) { this.#h = v; this.painted = false; }
  getContext(): unknown {
    const paint = { addColorStop: () => {}, setTransform: () => {} };
    const made: Record<string, unknown> = {
      createImageData: (w: number, h: number) => ({ width: w, height: h, data: new Uint8ClampedArray(w * h * 4) }),
      fill: () => { this.painted = true; },
      fillRect: () => { this.painted = true; },
      drawImage: () => { this.painted = true; },
      // Each picture begins with it, and nothing else asks for it.
      setTransform: () => { this.pictures++; },
    };
    return new Proxy(made, { get: (t, k) => (k in t ? t[k as string] : () => paint), set: () => true });
  }
}

afterEach(() => vi.unstubAllGlobals());

describe("the drawn sea", () => {
  const frames: ((t: number) => void)[] = [];
  const open = (): { sheet: Sheet; runner: ReturnType<typeof runSwells>; frame: (ms?: number) => void } => {
    frames.length = 0;
    let now = 0;
    vi.stubGlobal("OffscreenCanvas", Sheet);
    vi.stubGlobal("DOMMatrix", class {});
    vi.stubGlobal("requestAnimationFrame", (f: (t: number) => void) => frames.push(f));
    vi.stubGlobal("cancelAnimationFrame", () => { frames.length = 0; });
    const sheet = new Sheet();
    const runner = runSwells(sheet as unknown as OffscreenCanvas, () => {});
    return { sheet, runner, frame: (ms = 1000 / 60) => { now += ms; for (const f of frames.splice(0)) f(now); } };
  };

  it("is there in every picture, also while the window changes its size", () => {
    const { sheet, runner, frame } = open();
    runner.tell({ k: "level", to: 0.4, now: true });
    runner.tell({ k: "size", w: 1280, h: 720, dpr: 2 });
    frame();
    expect(sheet.painted).toBe(true);
    for (const w of [1270, 1180, 960, 720]) {
      runner.tell({ k: "size", w, h: 560, dpr: 2 });
      // What is on the screen now is what somebody sees until the next frame comes, and that may be a while.
      expect(sheet.painted, `${w} wide`).toBe(true);
      frame();
      expect(sheet.painted).toBe(true);
      expect(sheet.width).toBe(w * 2);
    }
  });

  it("is painted once for each frame, however often its size changes before that: it does not fall behind the window", () => {
    const { sheet, runner, frame } = open();
    runner.tell({ k: "size", w: 1280, h: 720, dpr: 2 });
    frame();
    const had = sheet.pictures;
    for (let i = 1; i <= 20; i++) {
      for (const by of [1, 2, 3]) runner.tell({ k: "size", w: 1280 - i * 3 - by, h: 720, dpr: 2 });
      frame();
      expect(sheet.width).toBe((1277 - i * 3) * 2);
    }
    expect(sheet.pictures - had).toBe(20);
  });

  it("is painted no more often than the game is, whatever the screen asks for: nobody's laptop is to be warm before he has come in", () => {
    for (const [hz, most] of [[60, 60], [120, 60], [144, 72], [240, 60]]) {
      const { sheet, runner, frame } = open();
      runner.tell({ k: "size", w: 1280, h: 720, dpr: 2 });
      for (let i = 0; i < hz; i++) frame(1000 / hz);
      const had = sheet.pictures;
      for (let i = 0; i < hz * 2; i++) frame(1000 / hz);
      expect(Math.abs((sheet.pictures - had) / 2 - most), `${hz}`).toBeLessThan(1);
    }
  });

  it("is drawn coarser for a machine that cannot keep up, and not for one whose window is pulled at", () => {
    const { sheet, runner, frame } = open();
    runner.tell({ k: "size", w: 1280, h: 720, dpr: 2 });
    frame();
    // A new size has its own price: its sky is painted afresh. That says nothing of what an ordinary picture takes.
    for (let i = 0; i < 120; i++) {
      runner.tell({ k: "size", w: 1280 - (i % 60), h: 720, dpr: 2 });
      frame(1000 / 30);
    }
    for (let i = 0; i < 80; i++) frame();
    runner.tell({ k: "size", w: 1280, h: 720, dpr: 2 });
    frame();
    expect(sheet.width).toBe(2560);
    for (let i = 0; i < 80; i++) frame(1000 / 30);
    expect(sheet.width).toBeLessThan(2560);
    expect(sheet.painted).toBe(true);
  });

  it("is one still picture for whoever wants no motion, and the same one in the new size", () => {
    const { sheet, runner } = open();
    runner.tell({ k: "still", on: true });
    runner.tell({ k: "size", w: 800, h: 500, dpr: 1 });
    expect(sheet.painted).toBe(true);
    for (const w of [700, 500]) {
      const had = sheet.pictures;
      runner.tell({ k: "size", w, h: 500, dpr: 1 });
      expect([sheet.painted, sheet.width, sheet.pictures - had]).toEqual([true, w, 1]);
    }
    expect(frames).toHaveLength(0);
  });

  it("is drawn by the page itself in the one browser that falls over when a worker draws it", () => {
    const webkit = (on: string, rest: string): string => `Mozilla/5.0 (${on}) AppleWebKit/605.1.15 (KHTML, like Gecko) ${rest}`;
    for (const agent of [webkit("X11; Ubuntu; Linux x86_64", "Version/60.5 Safari/605.1.15"), webkit("X11; Linux aarch64", "Version/26.0 Safari/605.1.15 Epiphany/605.1.15")]) {
      expect(bearsWorker(agent), agent).toBe(false);
    }
    const chrome = (on: string, rest = "Safari/537.36"): string => `Mozilla/5.0 (${on}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 ${rest}`;
    for (const agent of [
      webkit("Macintosh; Intel Mac OS X 10_15_7", "Version/26.1 Safari/605.1.15"),
      webkit("iPhone; CPU iPhone OS 18_7 like Mac OS X", "Version/26.1 Mobile/15E148 Safari/604.1"),
      webkit("iPhone; CPU iPhone OS 18_7 like Mac OS X", "CriOS/143.0.0.0 Mobile/15E148 Safari/604.1"),
      chrome("X11; Linux x86_64"),
      chrome("Linux; Android 10; K", "Mobile Safari/537.36"),
      chrome("Windows NT 10.0; Win64; x64"),
      "Mozilla/5.0 (X11; Linux x86_64; rv:146.0) Gecko/20100101 Firefox/146.0",
    ]) expect(bearsWorker(agent), agent).toBe(true);
  });

  it("shows nothing before its first picture, and nothing new after it has gone", () => {
    const { sheet, runner, frame } = open();
    runner.tell({ k: "size", w: 800, h: 500, dpr: 1 });
    expect(sheet.painted).toBe(false);
    frame();
    runner.tell({ k: "leave", ms: 1 });
    frame();
    frame();
    const had = sheet.pictures;
    runner.tell({ k: "size", w: 700, h: 500, dpr: 1 });
    frame();
    // The door fades out with the last one in it: nobody paints any more, and nobody empties it either.
    expect([sheet.painted, sheet.pictures - had]).toEqual([true, 0]);
  });
});
