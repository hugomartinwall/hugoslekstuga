import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BREAKS } from "../../lib/dyning/content/breaks";
import * as copy from "../../lib/dyning/content/copy";
import { PLACES } from "../../lib/dyning/content/places";
import { PAD, RAMP, STICK, fold, padStick, ramp, thumb } from "../../lib/dyning/input/hands";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { planChart, shapeOf, type Box } from "../../lib/dyning/ui/chart-plan";
import { legend, spell } from "../../lib/dyning/ui/glyphs";
import type { Controls } from "../../lib/dyning/types";

/**
 * The hands of Dyning: what a key, a thumb and a stick become, and who is
 * listened to. The arithmetic is looked at by itself; the rest is driven
 * through stand-ins for the few things of a browser it asks for. Below
 * that, the words and the chart, which are the page's too.
 */

// ---------------------------------------------------------------- a browser, or enough of one

class El extends EventTarget {
  dataset: Record<string, string> = {};
  style: Record<string, string> = {};
  className = "";
  innerHTML = "";
  offsetLeft = 0;
  offsetTop = 0;
  offsetWidth = 112;
  offsetHeight = 112;
  children: El[] = [];
  parent: El | null = null;
  focused = false;
  captured: number[] = [];
  tagName = "DIV";
  isContentEditable = false;
  private readonly parts = new Map<string, El>();
  append(e: El): void {
    e.parent = this;
    this.children.push(e);
  }
  remove(): void {
    if (this.parent) this.parent.children = this.parent.children.filter((c) => c !== this);
    this.parent = null;
  }
  querySelector(q: string): El {
    if (!this.parts.has(q)) this.parts.set(q, new El());
    return this.parts.get(q)!;
  }
  closest(q: string): El | null {
    return q.split(",").includes(this.tagName.toLowerCase()) ? this : null;
  }
  setAttribute(): void {}
  getAttribute(): string | null {
    return null;
  }
  getBoundingClientRect() {
    return { left: 0, top: 0, width: W, height: H };
  }
  setPointerCapture(id: number): void {
    this.captured.push(id);
  }
  blur(): void {
    this.focused = false;
  }
}
class Input extends El {
  tagName = "INPUT";
  constructor(readonly type: string) {
    super();
  }
}
const W = 800;
const H = 400;

let win: EventTarget & Record<string, unknown>;
let pads: unknown[];
let root: El;
/** What the hooks were asked for, in order. */
let asked: string[];
let playing: boolean;

beforeEach(() => {
  win = new EventTarget() as typeof win;
  win.matchMedia = () => ({ matches: false });
  pads = [];
  asked = [];
  playing = true;
  root = new El();
  vi.stubGlobal("window", win);
  vi.stubGlobal("navigator", { getGamepads: () => pads });
  vi.stubGlobal("document", { createElement: () => new El() });
  vi.stubGlobal("Element", El);
  vi.stubGlobal("HTMLElement", El);
  vi.stubGlobal("HTMLInputElement", Input);
});
afterEach(() => vi.unstubAllGlobals());

async function hands() {
  const { createControls } = await import("../../lib/dyning/input/controls");
  return createControls(root as unknown as HTMLElement, {
    onPause: () => asked.push("pause"),
    onMap: () => asked.push("map"),
    onBack: () => asked.push("back"),
    onMute: () => asked.push("mute"),
    playing: () => playing,
  });
}
type Hands = Awaited<ReturnType<typeof hands>>;

/** An event with what it needs on it. It happens on `on`, and the window hears it. */
function happen(type: string, init: Record<string, unknown>, on?: EventTarget): Event {
  const e = new Event(type, { cancelable: true });
  for (const [k, v] of Object.entries(init)) Object.defineProperty(e, k, { value: v });
  if (on) Object.defineProperty(e, "target", { value: on });
  win.dispatchEvent(e);
  return e;
}
const down = (code: string, key = code.replace(/^Key/, "").toLowerCase(), more: Record<string, unknown> = {}, on?: EventTarget) => happen("keydown", { code, key, ...more }, on);
const up = (code: string) => happen("keyup", { code, key: "" });
/** A finger on the glass. */
function finger(type: string, pointerId: number, clientX: number, clientY: number, more: Record<string, unknown> = {}): void {
  const e = new Event(type, { cancelable: true });
  for (const [k, v] of Object.entries({ pointerId, clientX, clientY, pointerType: "touch", ...more })) Object.defineProperty(e, k, { value: v });
  root.dispatchEvent(e);
}
/** Hold still for this long, at 60 frames a second. */
function after(h: Hands, seconds: number): Controls {
  let c = h.read(0);
  for (let t = 0; t < seconds; t += 1 / 60) c = h.read(1 / 60);
  return { ...c };
}

// ---------------------------------------------------------------- arithmetic

describe("a key that ramps", () => {
  const run = (from: number, to: number, seconds: number, fps = 60) => {
    let v = from;
    for (let i = 0; i < Math.round(seconds * fps); i++) v = ramp(v, to, 1 / fps);
    return v;
  };

  it("is felt at once, is all the way over in a quarter of a second, and never past it", () => {
    expect(run(0, 1, 0.05)).toBeGreaterThan(0.4);
    expect(run(0, 1, 0.05)).toBeLessThan(0.7);
    expect(run(0, 1, 0.3)).toBe(1);
    let last = 0;
    for (let v = 0, i = 0; i < 40; i++) {
      v = ramp(v, 1, 1 / 60);
      expect(v).toBeGreaterThanOrEqual(last);
      expect(v).toBeLessThanOrEqual(1);
      last = v;
    }
  });

  it("is let go of faster than it is taken, and changes its mind fastest of all", () => {
    const taken = run(0, 1, 0.06);
    const dropped = 1 - run(1, 0, 0.06);
    expect(dropped).toBeGreaterThan(taken);
    expect(RAMP.turn).toBeGreaterThan(RAMP.drop);
    expect(run(1, -1, 0.06)).toBeLessThan(0);
  });

  it("ends at nothing at all, so that the board has no hands on it", () => {
    expect(run(1, 0, 0.25)).toBe(0);
    expect(run(-0.4, 0, 0.25)).toBe(0);
  });

  it("is the same push on a slow screen and a fast one", () => {
    for (const frames of [2, 3, 6]) expect(run(0, 1, frames / 30, 30)).toBeCloseTo(run(0, 1, frames / 30, 120), 5);
  });
});

describe("a thumb on glass", () => {
  it("is nothing while it lies still", () => {
    expect(thumb(0, 0)).toEqual({ steer: 0, lean: 0 });
    expect(thumb(STICK.still, STICK.still)).toEqual({ steer: 0, lean: 0 });
  });

  it("turns all the way at the end of its reach, either way, and no further", () => {
    expect(thumb(STICK.reach, 0).steer).toBe(1);
    expect(thumb(-STICK.reach, 0).steer).toBe(-1);
    expect(thumb(300, 0).steer).toBe(1);
    expect(thumb(24, 0).steer).toBeGreaterThan(0.15);
    expect(thumb(24, 0).steer).toBeLessThan(0.45);
  });

  it("does not lean by accident: the arc of a sweep is still a turn", () => {
    for (const dx of [-54, -30, 0, 30, 54]) for (const dy of [-20, 20]) expect(thumb(dx, dy).lean).toBe(0);
    // A thumb pivots: an arc of 80 px with its middle at the thumb's root, 110 px away.
    for (let a = -0.36; a <= 0.36; a += 0.06) expect(thumb(Math.sin(a) * 110, 110 - Math.cos(a) * 110).lean).toBe(0);
  });

  it("leans when that is meant: up is forward, down is back", () => {
    expect(thumb(0, -70).lean).toBe(1);
    expect(thumb(0, 70).lean).toBe(-1);
    expect(thumb(10, -44).lean).toBeGreaterThan(0.25);
  });

  it("fits the whole turn in what is left of the glass", () => {
    expect(thumb(-24, 0, { left: 30, right: 700, up: 200, down: 200 }).steer).toBe(-1);
    expect(thumb(24, 0, { left: 30, right: 700, up: 200, down: 200 }).steer).toBeLessThan(0.5);
    expect(thumb(0, 40, { left: 300, right: 300, up: 200, down: 46 }).lean).toBe(-1);
  });
});

describe("a stick on a pad", () => {
  it("rests where a worn one rests", () => {
    expect(padStick(0.12, -0.1)).toEqual({ steer: 0, lean: 0 });
    expect(padStick(PAD.rest, 0)).toEqual({ steer: 0, lean: 0 });
  });
  it("starts from nothing at the edge of that, and is full before the rim", () => {
    expect(padStick(PAD.rest + 0.01, 0).steer).toBeLessThan(0.03);
    expect(padStick(0.96, 0).steer).toBe(1);
    expect(padStick(-1, 0).steer).toBe(-1);
  });
  it("leans only when pushed up or down in earnest", () => {
    expect(padStick(0.95, 0.25).lean).toBe(0);
    expect(padStick(0, -1).lean).toBe(1);
    expect(padStick(0, 1).lean).toBe(-1);
  });
  it("answers a broken pad with nothing", () => {
    expect(padStick(NaN, NaN)).toEqual({ steer: 0, lean: 0 });
  });
});

describe("several pairs of hands", () => {
  const none: Controls = { steer: 0, lean: 0, crouch: false };
  it("follows whoever means it most, one axis at a time", () => {
    const out = { ...none };
    expect(fold(out, [{ steer: 0.3, lean: -0.9, crouch: false }, { steer: -0.8, lean: 0.2, crouch: false }, none])).toEqual({ steer: -0.8, lean: -0.9, crouch: false });
    expect(fold(out, [none, { ...none, crouch: true }]).crouch).toBe(true);
    expect(fold(out, [])).toEqual(none);
  });
  it("is never more than one pair", () => {
    expect(fold({ ...none }, [{ steer: 1.4, lean: -2, crouch: false }])).toEqual({ steer: 1, lean: -1, crouch: false });
  });
});

// ---------------------------------------------------------------- keys

describe("the keyboard", () => {
  it("steers and leans with the arrows and with the hand's own shape", async () => {
    const h = await hands();
    for (const [code, axis, want] of [["ArrowLeft", "steer", -1], ["KeyD", "steer", 1], ["KeyW", "lean", 1], ["ArrowDown", "lean", -1]] as const) {
      expect(down(code).defaultPrevented).toBe(true);
      expect(after(h, 0.4)[axis]).toBe(want);
      up(code);
      expect(after(h, 0.3)).toEqual({ steer: 0, lean: 0, crouch: false });
    }
    expect(root.dataset.hands).toBe("keys");
    h.detach();
  });

  it("believes the finger that came last, and goes back to the one that stayed", async () => {
    const h = await hands();
    down("ArrowLeft");
    after(h, 0.3);
    down("ArrowRight");
    expect(after(h, 0.4).steer).toBe(1);
    up("ArrowRight");
    expect(after(h, 0.4).steer).toBe(-1);
    h.detach();
  });

  it("holds Space to crouch, at once and with no ramp", async () => {
    const h = await hands();
    expect(down("Space", " ").defaultPrevented).toBe(true);
    expect(h.read(1 / 60).crouch).toBe(true);
    down("Space", " ", { repeat: true });
    up("Space");
    expect(h.read(1 / 60).crouch).toBe(false);
    h.detach();
  });

  it("hears nothing that is typed", async () => {
    const h = await hands();
    const field = new Input("text");
    for (const [code, key] of [["KeyA", "a"], ["ArrowLeft", "ArrowLeft"], ["Space", " "], ["KeyM", "m"], ["KeyP", "p"], ["KeyR", "r"], ["KeyN", "n"], ["KeyK", "k"], ["Escape", "Escape"]]) {
      const e = down(code, key, {}, field);
      expect(e.defaultPrevented, key).toBe(false);
    }
    expect(after(h, 0.3)).toEqual({ steer: 0, lean: 0, crouch: false });
    expect(asked).toEqual([]);
    // A slider is not a place where one types.
    down("KeyM", "m", {}, new Input("range"));
    expect(asked).toEqual(["map"]);
    h.detach();
  });

  it("leaves the browser its own keys", async () => {
    const h = await hands();
    for (const mod of ["ctrlKey", "metaKey", "altKey"]) for (const code of ["KeyR", "KeyP", "KeyM", "KeyN", "ArrowLeft"]) expect(down(code, undefined, { [mod]: true }).defaultPrevented).toBe(false);
    expect(asked).toEqual([]);
    expect(after(h, 0.2).steer).toBe(0);
    h.detach();
  });

  it("asks for each thing once, however long the key is held", async () => {
    const h = await hands();
    for (const [code, key] of [["KeyP", "p"], ["Escape", "Escape"], ["KeyM", "M"], ["KeyR", "r"], ["KeyN", "n"], ["KeyK", "k"]]) {
      down(code, key);
      down(code, key, { repeat: true });
      up(code);
    }
    expect(asked).toEqual(["pause", "pause", "map", "back", "mute", "mute"]);
    h.detach();
  });

  it("finds its letters on a keyboard that writes another alphabet", async () => {
    const h = await hands();
    down("KeyM", "ь");
    down("KeyR", "к");
    expect(asked).toEqual(["map", "back"]);
    // And where M is somewhere else, it is where it says M.
    down("Semicolon", "m");
    expect(asked).toEqual(["map", "back", "map"]);
    h.detach();
  });

  it("stands down behind a panel, all but the sound", async () => {
    const h = await hands();
    playing = false;
    for (const code of ["ArrowLeft", "Space", "KeyM", "KeyP", "Escape", "KeyR"]) expect(down(code, code === "Space" ? " " : undefined).defaultPrevented).toBe(false);
    expect(after(h, 0.2)).toEqual({ steer: 0, lean: 0, crouch: false });
    down("KeyN");
    expect(asked).toEqual(["mute"]);
    h.detach();
  });

  it("does not take a key that somebody else has used", async () => {
    const h = await hands();
    const e = new Event("keydown", { cancelable: true });
    for (const [k, v] of Object.entries({ code: "Escape", key: "Escape" })) Object.defineProperty(e, k, { value: v });
    e.preventDefault();
    win.dispatchEvent(e);
    expect(asked).toEqual([]);
    h.detach();
  });

  it("lets go of everything when the window loses the keys, after a pause, and for good", async () => {
    const h = await hands();
    down("ArrowLeft");
    after(h, 0.3);
    win.dispatchEvent(new Event("blur"));
    expect(h.read(0).steer).toBe(0);
    down("ArrowLeft");
    after(h, 0.3);
    h.rest();
    expect(after(h, 0.1)).toEqual({ steer: 0, lean: 0, crouch: false });
    h.detach();
    down("ArrowLeft");
    down("KeyP");
    expect(after(h, 0.3).steer).toBe(0);
    expect(asked).toEqual([]);
  });
});

// ---------------------------------------------------------------- thumbs

describe("two thumbs", () => {
  it("steers with the left wherever it comes down, and springs with the right", async () => {
    const h = await hands();
    finger("pointerdown", 1, 120, 300);
    finger("pointerdown", 2, 700, 280);
    expect(h.touch.active).toBe(true);
    expect(h.read(1 / 60)).toEqual({ steer: 0, lean: 0, crouch: true });
    finger("pointermove", 1, 120 + STICK.reach, 300);
    expect(h.read(1 / 60).steer).toBe(1);
    // The right one can wander: it only holds.
    finger("pointermove", 2, 500, 100);
    expect(h.read(1 / 60)).toEqual({ steer: 1, lean: 0, crouch: true });
    finger("pointerup", 2, 500, 100);
    expect(h.read(1 / 60)).toEqual({ steer: 1, lean: 0, crouch: false });
    finger("pointerup", 1, 0, 0);
    expect(h.read(1 / 60)).toEqual({ steer: 0, lean: 0, crouch: false });
    expect(h.touch.active).toBe(false);
    expect(root.captured).toEqual([1, 2]);
    expect(root.dataset.hands).toBe("touch");
    h.detach();
  });

  it("does not know a third finger", async () => {
    const h = await hands();
    finger("pointerdown", 1, 120, 300);
    finger("pointermove", 1, 60, 300);
    finger("pointerdown", 3, 200, 100);
    finger("pointermove", 3, 390, 100);
    expect(h.read(1 / 60).steer).toBe(-1);
    finger("pointerup", 3, 390, 100);
    expect(h.read(1 / 60).steer).toBe(-1);
    finger("pointerdown", 4, 700, 200);
    finger("pointerdown", 5, 600, 200);
    finger("pointerup", 5, 600, 200);
    expect(h.read(1 / 60).crouch).toBe(true);
    h.detach();
  });

  it("comes along when it is pulled too far, so the way back is short", async () => {
    const h = await hands();
    finger("pointerdown", 1, 100, 200);
    finger("pointermove", 1, 300, 200);
    expect(h.read(1 / 60).steer).toBe(1);
    // Back by the leash and a full turn the other way, not by all of it.
    finger("pointermove", 1, 300 - STICK.leash - STICK.reach, 200);
    expect(h.read(1 / 60).steer).toBe(-1);
    h.detach();
  });

  it("lets go when the system takes the finger", async () => {
    const h = await hands();
    finger("pointerdown", 1, 100, 200);
    finger("pointermove", 1, 160, 200);
    finger("pointerdown", 2, 700, 200);
    finger("pointercancel", 1, 0, 0);
    finger("lostpointercapture", 2, 0, 0);
    expect(h.read(1 / 60)).toEqual({ steer: 0, lean: 0, crouch: false });
    h.detach();
  });

  it("is not a mouse, not a button in the corner, and not there behind a panel", async () => {
    const h = await hands();
    finger("pointerdown", 1, 700, 200, { pointerType: "mouse" });
    const button = new El();
    button.tagName = "BUTTON";
    finger("pointerdown", 2, 700, 30, { target: button });
    playing = false;
    finger("pointerdown", 3, 700, 200);
    expect(h.read(1 / 60).crouch).toBe(false);
    h.detach();
  });

  it("keeps the browser's gestures off the water, and only while it is played", async () => {
    const h = await hands();
    const ask = (type: string) => {
      const e = new Event(type, { cancelable: true });
      root.dispatchEvent(e);
      return e.defaultPrevented;
    };
    for (const type of ["touchstart", "touchmove", "gesturestart", "contextmenu"]) expect(ask(type), type).toBe(true);
    playing = false;
    for (const type of ["touchstart", "touchmove", "gesturestart", "contextmenu"]) expect(ask(type), type).toBe(false);
    playing = true;
    h.detach();
    for (const type of ["touchstart", "touchmove", "gesturestart", "contextmenu"]) expect(ask(type), type).toBe(false);
  });

  it("leaves nothing behind", async () => {
    const h = await hands();
    expect(root.children).toHaveLength(1);
    finger("pointerdown", 1, 700, 200);
    h.detach();
    expect(root.children).toHaveLength(0);
    expect(h.read(1 / 60).crouch).toBe(false);
    finger("pointerdown", 2, 700, 200);
    expect(h.touch.crouch).toBe(false);
  });
});

// ---------------------------------------------------------------- a pad

describe("a gamepad", () => {
  const pad = (axes: number[], on: Record<number, number> = {}) => ({ connected: true, axes, buttons: Array.from({ length: 17 }, (_, i) => ({ pressed: (on[i] ?? 0) > 0.5, value: on[i] ?? 0 })) });

  it("steers, jets, slows and springs", async () => {
    const h = await hands();
    pads = [null, pad([1, 0])];
    expect(h.read(1 / 60)).toEqual({ steer: 1, lean: 0, crouch: false });
    expect(root.dataset.hands).toBe("pad");
    pads = [pad([0, 0], { 7: 0.6 })];
    expect(h.read(1 / 60).lean).toBeCloseTo(0.6);
    pads = [pad([0, 0], { 6: 1, 0: 1 })];
    expect(h.read(1 / 60)).toEqual({ steer: 0, lean: -1, crouch: true });
    pads = [pad([0, 0], { 1: 1 })];
    expect(h.read(1 / 60).lean).toBe(-1);
    pads = [];
    expect(h.read(1 / 60)).toEqual({ steer: 0, lean: 0, crouch: false });
    h.detach();
  });

  it("asks once for a press, and never for one that began somewhere else", async () => {
    const h = await hands();
    // Menu closed the panel, and is still down when the game goes on.
    pads = [pad([0, 0], { 9: 1 })];
    h.read(1 / 60);
    h.read(1 / 60);
    expect(asked).toEqual([]);
    pads = [pad([0, 0])];
    h.read(1 / 60);
    pads = [pad([0, 0], { 9: 1 })];
    h.read(1 / 60);
    h.read(1 / 60);
    expect(asked).toEqual(["pause"]);
    h.detach();
  });

  it("does not take the hints from somebody at the keyboard by lying on the table", async () => {
    const h = await hands();
    pads = [pad([0.08, -0.05])];
    for (let i = 0; i < 30; i++) h.read(1 / 60);
    expect(root.dataset.hands).toBe("keys");
    h.detach();
  });
});

// ---------------------------------------------------------------- the words

/** Every string in copy.ts, with where it is, and what its functions say to some likely questions. */
function words(): [string, string][] {
  const out: [string, string][] = [];
  const walk = (v: unknown, at: string): void => {
    if (typeof v === "string") out.push([at, v]);
    else if (v && typeof v === "object") for (const [k, w] of Object.entries(v)) walk(w, `${at}.${k}`);
  };
  walk({ ...copy }, "copy");
  const ride = (score: number, more = {}) => ({ break: null, score, seconds: 21, height: 4.2, topSpeed: 14, barrel: 0, metres: 200, tricks: [], made: true, best: [], ...more });
  for (const s of [0.4, 2.5, 4.5, 6.5, 8.5, 9.8]) {
    for (const more of [{}, { made: false }, { barrel: 3.4 }, { made: false, height: 9 }, { seconds: 30 }]) out.push(["ride", copy.rideLine(ride(s, more))], ["ride", copy.rideSpoken(ride(s, more), copy.bestWord(["score"]))]);
  }
  for (let d = 0; d < 1; d += 0.02) out.push(["hour", copy.hourWord(d)]);
  out.push(["chart", copy.chartLabel("Plask", true, 1.2, 3, 24, ["Byn", "Fyren"])]);
  return out;
}

describe("the words", () => {
  it("never shout", () => {
    for (const [at, s] of words()) {
      expect(s, at).not.toMatch(/!/);
      expect(s.replace(/\[[^\]]*\]|\bSIL\b|\bMIT\b|\bCC BY\b|WebGL|BY 4/g, ""), at).not.toMatch(/\b[A-ZÅÄÖ]{4,}\b/);
    }
  });

  it("use a full stop where a dash would do", () => {
    for (const [at, s] of words()) expect(s, at).not.toMatch(/[–—]|\s-\s|--/);
  });

  it("have something to teach every pair of hands, in keys that can be drawn", () => {
    for (const [key, hint] of Object.entries(copy.HINTS)) {
      for (const hands of ["keys", "touch", "pad"] as const) {
        const said = hint[hands];
        expect(said.length, key).toBeGreaterThan(4);
        expect(said.length, key).toBeLessThan(90);
        expect(spell(said, hands === "pad"), key).not.toMatch(/\[/);
        // No key is named to somebody who has none.
        if (hands === "touch") expect(said, key).not.toMatch(/\[(left|right|up|down|Space|R|M|Esc|A|B|Y|RT|LT)\]/);
      }
    }
    for (const { rows } of Object.values(copy.LEGEND)) for (const r of rows) for (const k of r.keys) expect(legend(k), k).toMatch(/^<(kbd|svg)/);
  });

  it("cannot be made into something else on the way to the page", () => {
    expect(spell("a <b> & [Space]")).toMatch(/^a &lt;b&gt; &amp; <kbd/);
  });

  it("credit the recording as its licence asks", () => {
    expect(copy.CREDITS.lines.join(" ")).toContain("Ocean recording: Luftrum (freesound.org/s/48412), CC BY 4.0, changed");
    expect(copy.CREDITS.href).toBe("/dyning/sound/credits.txt");
  });

  it("count one second as one", () => {
    const facts = copy.rideFacts({ break: null, score: 5, seconds: 1.2, height: 3, topSpeed: 10, barrel: 0, metres: 9, tricks: [{ name: "snap", count: 2 }], made: true, best: [] });
    expect(facts[0]).toEqual({ figure: "1", of: "second" });
    expect(facts.at(-1)).toEqual({ figure: "Snap", of: "× 2" });
    expect(copy.hourText(0.999999)).toBe("00:00");
    expect(copy.compass(-0.1)).toBe("north");
    expect(copy.compass(Math.PI)).toBe("south");
  });
});

// ---------------------------------------------------------------- the chart

describe("the chart", () => {
  const apart = (a: Box, b: Box) => a.x + a.w <= b.x || b.x + b.w <= a.x || a.y + a.h <= b.y || b.y + b.h <= a.y;
  const world = unpackWorld(Uint8Array.from(readFileSync(join(__dirname, "..", "..", "public", "dyning", "world.v1.bin"))).buffer);
  const all = PLACES.map((p) => p.id);

  it.each([
    [1440, 900],
    [1920, 1080],
    [2560, 1440],
    [1280, 720],
    [1024, 768],
    [390, 844],
    [360, 640],
    [844, 390],
    [768, 1024],
    [720, 450],
  ])("has room for the four waves at %i by %i", async (w, h) => {
    const list = { wide: 0, low: 370, tall: 330 }[shapeOf(w, h)];
    const plan = planChart({ w, h, keep: [], list, world: await world, seen: all });
    expect(plan.breaks.map((b) => b.id)).toEqual(BREAKS.map((b) => b.id));
    for (const b of plan.breaks) {
      expect(b.box.x, b.id).toBeGreaterThanOrEqual(-12);
      expect(b.box.x + b.box.w, b.id).toBeLessThanOrEqual(w + 12);
      expect(b.box.y, b.id).toBeGreaterThanOrEqual(0);
      expect(b.box.y + b.box.h, b.id).toBeLessThanOrEqual(h);
      // On a wide page the name is the button.
      if (plan.shape === "wide") expect(Math.min(b.box.w, b.box.h), b.id).toBeGreaterThanOrEqual(44);
      for (const c of plan.breaks) if (c !== b) expect(apart(b.box, c.box), `${b.id} and ${c.id}`).toBe(true);
      expect(Math.abs(b.curve.angle)).toBeLessThanOrEqual(0.42);
      for (const [x, y] of [b.peak]) expect(x > 0 && x < w && y > 0 && y < h, b.id).toBe(true);
    }
    // No number is printed on a name.
    for (const d of plan.depths) for (const b of plan.breaks) expect(apart({ x: d.x - 6, y: d.y - 8, w: 12, h: 9 }, b.box)).toBe(true);
  });

  it("names what has been seen and keeps the rest to itself", async () => {
    const plan = planChart({ w: 1440, h: 900, keep: [], list: 0, world: await world, seen: ["fyren", "grytan"] });
    expect(plan.places.map((p) => p.text).sort()).toEqual(["Fyren", "Grytan"]);
    expect(plan.unknown.length).toBeGreaterThan(5);
    expect(plan.unknown.length).toBeLessThanOrEqual(PLACES.length - 2);
  });

  it("does without the sea when it has to", () => {
    const plan = planChart({ w: 1440, h: 900, keep: [], list: 0, world: null, seen: all });
    expect(plan.breaks).toHaveLength(4);
    expect(plan.depths).toEqual([]);
    for (const b of plan.breaks) expect(b.curve.angle).toBeCloseTo(0);
  });
});
