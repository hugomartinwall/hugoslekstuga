/**
 * The drawn sea behind the door, with a stand-in for the canvas: it knows
 * whether anything has been painted since it was last emptied.
 */
import { afterEach, describe, expect, it, vi } from "vitest";
import { runSwells } from "../../lib/dyning/ui/swells-run";

class Sheet {
  painted = false;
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
    };
    return new Proxy(made, { get: (t, k) => (k in t ? t[k as string] : () => paint), set: () => true });
  }
}

afterEach(() => vi.unstubAllGlobals());

describe("the drawn sea", () => {
  const frames: ((t: number) => void)[] = [];
  const open = (): { sheet: Sheet; runner: ReturnType<typeof runSwells>; frame: () => void } => {
    frames.length = 0;
    let now = 0;
    vi.stubGlobal("OffscreenCanvas", Sheet);
    vi.stubGlobal("DOMMatrix", class {});
    vi.stubGlobal("requestAnimationFrame", (f: (t: number) => void) => frames.push(f));
    vi.stubGlobal("cancelAnimationFrame", () => { frames.length = 0; });
    const sheet = new Sheet();
    const runner = runSwells(sheet as unknown as OffscreenCanvas, () => {});
    return { sheet, runner, frame: () => { now += 1000 / 60; for (const f of frames.splice(0)) f(now); } };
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
    }
  });

  it("shows nothing before its first picture, and nothing after it has gone", () => {
    const { sheet, runner, frame } = open();
    runner.tell({ k: "size", w: 800, h: 500, dpr: 1 });
    expect(sheet.painted).toBe(false);
    frame();
    runner.tell({ k: "leave", ms: 1 });
    frame();
    frame();
    runner.tell({ k: "size", w: 700, h: 500, dpr: 1 });
    expect(sheet.painted).toBe(false);
  });
});
