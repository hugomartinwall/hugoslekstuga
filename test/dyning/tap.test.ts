/**
 * A press on what lies on the glass while the other thumb is on its stick.
 */
import { describe, expect, it } from "vitest";
import { onTap } from "@/lib/dyning/ui/tap";

const BOX = { left: 300, top: 20, right: 380, bottom: 100 };
/** When it is, for whoever does not say: every time a second later. */
let clock = 20_000;
/** What is pressed, and the events a browser would send it. */
function glass(): { el: HTMLElement; presses: () => number; send: (type: string, at?: Partial<{ id: number; x: number; y: number; by: string; time: number }>) => void; off: () => void } {
  const el = Object.assign(new EventTarget(), { getBoundingClientRect: () => BOX }) as unknown as HTMLElement;
  let n = 0;
  const off = onTap(el, () => n++);
  return {
    el,
    off,
    presses: () => n,
    send(type, { id = 7, x = 340, y = 60, by = "touch", time = (clock += 1000) } = {}) {
      const e = new Event(type);
      Object.defineProperty(e, "timeStamp", { value: time });
      el.dispatchEvent(Object.assign(e, { pointerId: id, pointerType: by, clientX: x, clientY: y }));
    },
  };
}

describe("a press on the glass", () => {
  it("is a finger that comes down and goes up again, when no click follows it: a phone sends none while the other thumb is down", () => {
    const g = glass();
    g.send("pointerdown", { time: 1000 });
    expect(g.presses()).toBe(0);
    g.send("pointerup", { time: 1080 });
    expect(g.presses()).toBe(1);
  });

  it("is one press when a click follows all the same, and the next finger is the next press", () => {
    const g = glass();
    g.send("pointerdown", { time: 1600 });
    g.send("pointerup", { time: 1680 });
    g.send("click", { time: 1685 });
    expect(g.presses()).toBe(1);
    g.send("pointerdown", { time: 2400 });
    g.send("pointerup", { time: 2480 });
    g.send("click", { time: 2780 });
    expect(g.presses()).toBe(2);
  });

  it("is not one on what lies beneath as well: what closes the chart is gone when its click comes, and the small map is there", () => {
    const shut = glass();
    const map = glass();
    shut.send("pointerdown", { time: 4000 });
    shut.send("pointerup", { time: 4080 });
    map.send("click", { time: 4095 });
    expect([shut.presses(), map.presses()]).toEqual([1, 0]);
    // The next finger is another matter.
    map.send("pointerdown", { time: 4500 });
    map.send("pointerup", { time: 4580 });
    shut.send("click", { time: 4590 });
    expect([shut.presses(), map.presses()]).toEqual([1, 1]);
  });

  it("is a click for a mouse, for the keyboard and for a voice", () => {
    const g = glass();
    g.send("pointerdown", { by: "mouse", time: 6000 });
    g.send("pointerup", { by: "mouse", time: 6080 });
    expect(g.presses()).toBe(0);
    g.send("click", { by: "mouse", time: 6081 });
    expect(g.presses()).toBe(1);
    // No pointer at all.
    g.send("click", { by: "", time: 6400 });
    expect(g.presses()).toBe(2);
  });

  it("is one for two quick taps in a row: the chart comes up under the second, or goes, and that one means neither", () => {
    for (const [from, gap] of [[8000, 60], [10000, 200], [12000, 330]]) {
      const map = glass();
      const shut = glass();
      map.send("pointerdown", { time: from });
      map.send("pointerup", { time: from + 40 });
      // A slow phone draws the chart meanwhile, and the second tap has waited for that. But it says when it was.
      shut.send("click", { time: from + 42 });
      shut.send("pointerdown", { time: from + 40 + gap });
      shut.send("pointerup", { time: from + 80 + gap });
      shut.send("click", { time: from + 82 + gap });
      expect([map.presses(), shut.presses()], `${gap} ms between them`).toEqual([1, 0]);
      // Whoever has seen the chart and closes it is heard.
      shut.send("pointerdown", { time: from + 900 });
      shut.send("pointerup", { time: from + 960 });
      expect(shut.presses()).toBe(1);
    }
  });

  it("is none when the finger slides off it, is taken away, or only comes up here", () => {
    const g = glass();
    g.send("pointerdown");
    g.send("pointerup", { x: 200, y: 300 });
    g.send("pointerdown");
    g.send("pointercancel");
    g.send("pointerup");
    g.send("pointerup", { id: 9 });
    g.send("pointerdown", { id: 3 });
    g.send("pointerup", { id: 4 });
    expect(g.presses()).toBe(0);
    // A thumb is broad: just beside it still counts.
    g.send("pointerup", { id: 3, x: BOX.left - 6 });
    expect(g.presses()).toBe(1);
  });

  it("is over when it is let go of", () => {
    const g = glass();
    g.off();
    for (const type of ["pointerdown", "pointerup", "click"]) g.send(type);
    expect(g.presses()).toBe(0);
  });
});
