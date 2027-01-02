import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { BREAKS } from "../../lib/dyning/content/breaks";
import * as copy from "../../lib/dyning/content/copy";
import { PLACES } from "../../lib/dyning/content/places";
import { HELD, LOOK, PAD, PADLOOK, RAMP, STICK, STROLL, fold, foldSteps, noSteps, padLook, padStick, padStroll, ramp, stroll, thumb, thumbLook } from "../../lib/dyning/input/hands";
import { KEY_NAMES, isMark, keyFor, mark } from "../../lib/dyning/input/marks";
import { unpackWorld } from "../../lib/dyning/sea/field";
import { planChart, shapeOf, type Box } from "../../lib/dyning/ui/chart-plan";
import { legend, spell } from "../../lib/dyning/ui/glyphs";
import type { Controls, Mode, RideResult, Steps } from "../../lib/dyning/types";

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
    const mine = q.split(",").some((one) => one === this.tagName.toLowerCase() || (/^\[data-\w+\]$/.test(one) && one.slice(6, -1) in this.dataset));
    return mine ? this : null;
  }
  toggleAttribute(): void {}
  /** What the browser says when the game asks for the pointer. */
  requestPointerLock(): Promise<void> {
    if (!grants) return Promise.reject(new Error("not now"));
    doc.pointerLockElement = this;
    doc.dispatchEvent(new Event("pointerlockchange"));
    return Promise.resolve();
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
let doc: EventTarget & Record<string, unknown>;
/** Whether the browser gives the pointer away. */
let grants: boolean;
let mode: Mode;
let pads: unknown[];
let root: El;
/** What the hooks were asked for, in order. */
let asked: string[];
let playing: boolean;
/** What the browser's clock says, ms: every picture takes its time. */
let now: number;

beforeEach(() => {
  now = 1000;
  win = new EventTarget() as typeof win;
  win.matchMedia = () => ({ matches: false });
  doc = new EventTarget() as typeof doc;
  doc.createElement = () => new El();
  doc.pointerLockElement = null;
  doc.exitPointerLock = () => {
    doc.pointerLockElement = null;
    doc.dispatchEvent(new Event("pointerlockchange"));
  };
  grants = true;
  mode = "surf";
  pads = [];
  asked = [];
  playing = true;
  root = new El();
  vi.stubGlobal("window", win);
  vi.stubGlobal("navigator", { getGamepads: () => pads });
  vi.stubGlobal("document", doc);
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
    // For the key that is both, a bare wish; and the one of the two that a key of its own stands for.
    onBack: (way) => asked.push(way ?? "back"),
    onMute: () => asked.push("mute"),
    playing: () => playing,
    mode: () => mode,
    onLook: () => asked.push("look"),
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
  for (const [k, v] of Object.entries({ pointerId, clientX, clientY, pointerType: "touch", timeStamp: now, ...more })) Object.defineProperty(e, k, { value: v });
  root.dispatchEvent(e);
}
/** A picture later. */
function read(h: Hands, dt: number): ReturnType<Hands["read"]> {
  now += dt * 1000;
  return h.read(dt);
}
/** Hold still for this long, at 60 frames a second. */
function after(h: Hands, seconds: number): Controls {
  let c = h.read(0).surf;
  for (let t = 0; t < seconds; t += 1 / 60) c = read(h, 1 / 60).surf;
  return { ...c };
}
/** One frame more, on the board. */
const surf = (h: Hands): Controls => ({ ...read(h, 1 / 60).surf });

/** One frame more, on his feet. */
const foot = (h: Hands, dt = 1 / 60): Steps => ({ ...read(h, dt).foot });
/** And so many seconds of it: the last frame, with every turn of the view in between added up. */
function walk(h: Hands, seconds: number): Steps {
  let f = foot(h);
  let x = f.lookX;
  let y = f.lookY;
  for (let t = 1 / 60; t < seconds - 1e-6; t += 1 / 60) {
    f = foot(h);
    x += f.lookX;
    y += f.lookY;
  }
  return { ...f, lookX: x, lookY: y };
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
    expect(surf(h)).toEqual({ steer: 0, lean: 0, crouch: true });
    finger("pointermove", 1, 120 + STICK.reach, 300);
    expect(h.read(1 / 60).steer).toBe(1);
    // The right one can wander: it only holds.
    finger("pointermove", 2, 500, 100);
    expect(surf(h)).toEqual({ steer: 1, lean: 0, crouch: true });
    finger("pointerup", 2, 500, 100);
    expect(surf(h)).toEqual({ steer: 1, lean: 0, crouch: false });
    finger("pointerup", 1, 0, 0);
    expect(surf(h)).toEqual({ steer: 0, lean: 0, crouch: false });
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
    expect(surf(h)).toEqual({ steer: 0, lean: 0, crouch: false });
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
    expect(surf(h)).toEqual({ steer: 1, lean: 0, crouch: false });
    expect(root.dataset.hands).toBe("pad");
    pads = [pad([0, 0], { 7: 0.6 })];
    expect(h.read(1 / 60).lean).toBeCloseTo(0.6);
    pads = [pad([0, 0], { 6: 1, 0: 1 })];
    expect(surf(h)).toEqual({ steer: 0, lean: -1, crouch: true });
    pads = [pad([0, 0], { 1: 1 })];
    expect(h.read(1 / 60).lean).toBe(-1);
    pads = [];
    expect(surf(h)).toEqual({ steer: 0, lean: 0, crouch: false });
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

// ---------------------------------------------------------------- on his feet

describe("a stick under a thumb, on land", () => {
  it("is as fast as it is held far out, and a run past the rim", () => {
    expect(stroll(4, 4)).toEqual({ x: 0, y: 0, past: false });
    const half = stroll(0, -26);
    expect(half.y).toBeGreaterThan(0.3);
    expect(half.y).toBeLessThan(0.55);
    expect(stroll(0, -STROLL.reach)).toEqual({ x: 0, y: 1, past: false });
    expect(stroll(0, STROLL.reach).y).toBe(-1);
    const slant = stroll(60, -60);
    expect(Math.hypot(slant.x, slant.y)).toBeCloseTo(1, 6);
    expect(slant.x).toBeCloseTo(slant.y, 6);
    expect(slant.past).toBe(true);
    expect(stroll(STROLL.run - 2, 0).past).toBe(false);
  });
  it("fits a run in what is left of the glass", () => {
    const edge = { left: 42, right: 700, up: 200, down: 200 };
    expect(stroll(-30, 0, edge)).toEqual({ x: -1, y: 0, past: false });
    expect(stroll(-37, 0, edge)).toEqual({ x: -1, y: 0, past: true });
    expect(stroll(37, 0, edge).past).toBe(false);
  });
  it("turns half round across half a phone, more carefully when it goes slowly", () => {
    expect(thumbLook(390, 450) * 195).toBeGreaterThan(Math.PI * 0.6);
    expect(thumbLook(390, 900) * 195).toBeLessThan(Math.PI * 1.2);
    expect(thumbLook(390, 30)).toBeLessThan(thumbLook(390, 900) * 0.6);
  });
});

describe("two sticks, on land", () => {
  it("walks round and looks slowly in the middle, quickly at the rim", () => {
    expect(padStroll(0.1, 0.1)).toEqual({ x: 0, y: 0 });
    const d = padStroll(0.7, -0.7);
    expect(Math.hypot(d.x, d.y)).toBeCloseTo(1, 2);
    expect(d.y).toBeGreaterThan(0.6);
    expect(padLook(0.1, 0, 0)).toEqual({ yaw: 0, pitch: 0 });
    expect(padLook(0.5, 0, 0).yaw).toBeLessThan(PADLOOK.yaw * 0.3);
    expect(padLook(1, 0, 0).yaw).toBeCloseTo(PADLOOK.yaw, 6);
    expect(padLook(1, 0, 2).yaw).toBeCloseTo(PADLOOK.yaw + PADLOOK.more, 6);
    expect(padLook(0, -1, 0).pitch).toBeGreaterThan(0);
  });
});

describe("several pairs of hands, on land", () => {
  it("goes his way who means it most, and turns the view by all of them", () => {
    const a = { ...noSteps(), x: 0.2, y: 0.1, lookX: 0.1, jump: true };
    const b = { ...noSteps(), x: -3, y: 4, lookX: 0.2, lookY: -0.1, run: true };
    const out = foldSteps(noSteps(), [a, b, noSteps()]);
    expect(out).toEqual({ ...noSteps(), x: expect.closeTo(-0.6, 9), y: expect.closeTo(0.8, 9), lookX: expect.closeTo(0.3, 9), lookY: -0.1, jump: true, run: true });
  });
});

describe("the keyboard, on foot", () => {
  beforeEach(() => {
    mode = "foot";
  });

  it("goes where the keys say at once, and no faster on the slant", async () => {
    const h = await hands();
    expect(foot(h)).toEqual(noSteps());
    down("KeyW");
    expect(foot(h)).toMatchObject({ x: 0, y: 1, run: false });
    down("ArrowRight");
    const f = foot(h);
    expect(f.x).toBeCloseTo(Math.SQRT1_2, 9);
    expect(f.y).toBeCloseTo(Math.SQRT1_2, 9);
    down("KeyA");
    expect(foot(h).x).toBeLessThan(0);
    up("KeyA");
    expect(foot(h).x).toBeGreaterThan(0);
    up("ArrowRight");
    up("KeyW");
    expect(foot(h)).toEqual(noSteps());
    // And the board hears none of it.
    expect(h.read(1 / 60).surf).toMatchObject({ steer: 0, lean: 0, crouch: false });
    h.detach();
  });

  it("does everything with a key of its own", async () => {
    const h = await hands();
    for (const [code, key, deed] of [["Space", " ", "jump"], ["KeyC", "c", "down"], ["KeyX", "x", "down"], ["ControlLeft", "Control", "down"], ["ShiftLeft", "Shift", "run"], ["KeyE", "e", "act"], ["KeyB", "b", "board"], ["KeyQ", "q", "board"]] as const) {
      expect(down(code, key).defaultPrevented, code).toBe(true);
      expect(foot(h), code).toEqual({ ...noSteps(), [deed]: true });
      expect(foot(h)[deed], code).toBe(true);
      up(code);
      expect(foot(h), code).toEqual(noSteps());
    }
    for (const [code, key] of [["KeyM", "m"], ["KeyR", "r"], ["KeyP", "p"], ["Escape", "Escape"]]) down(code, key);
    expect(asked).toEqual(["map", "back", "pause", "pause"]);
    h.detach();
  });

  it("counts a tap that came and went between two frames", async () => {
    const h = await hands();
    foot(h);
    down("Space", " ");
    up("Space");
    expect(foot(h).jump).toBe(true);
    expect(foot(h).jump).toBe(false);
    h.detach();
  });

  it("runs after two taps forward, until he stops", async () => {
    const h = await hands();
    down("KeyW");
    walk(h, 0.1);
    up("KeyW");
    walk(h, 0.08);
    down("KeyW");
    expect(walk(h, 1).run).toBe(true);
    // From one key to the next there is a moment with none: he does not stop for that.
    up("KeyW");
    walk(h, 0.1);
    down("KeyD");
    expect(foot(h).run).toBe(true);
    up("KeyD");
    walk(h, 0.4);
    down("KeyD");
    expect(foot(h).run).toBe(false);
    // Two that are further apart are two walks.
    up("KeyD");
    down("KeyW");
    walk(h, 0.3);
    up("KeyW");
    walk(h, 0.2);
    down("KeyW");
    expect(foot(h).run).toBe(false);
    h.detach();
  });

  it("can have Shift for a switch", async () => {
    const h = await hands();
    h.prefer({ latch: true });
    foot(h);
    down("KeyW");
    down("ShiftLeft", "Shift");
    up("ShiftLeft");
    expect(walk(h, 1).run).toBe(true);
    down("ShiftLeft", "Shift");
    up("ShiftLeft");
    expect(walk(h, 0.1).run).toBe(false);
    h.detach();
  });

  it("asks before Ctrl and W take the page away, and only while Ctrl is down", async () => {
    const h = await hands();
    const leave = (): boolean => {
      const e = new Event("beforeunload", { cancelable: true });
      win.dispatchEvent(e);
      return e.defaultPrevented;
    };
    foot(h);
    expect(leave()).toBe(false);
    down("ControlLeft", "Control", { ctrlKey: true });
    expect(down("KeyW", "w", { ctrlKey: true }).defaultPrevented).toBe(true);
    expect(foot(h)).toMatchObject({ y: 1, down: true });
    // What Ctrl means to the browser with other keys is still the browser's.
    expect(down("KeyR", "r", { ctrlKey: true }).defaultPrevented).toBe(false);
    expect(leave()).toBe(true);
    up("ControlLeft");
    expect(leave()).toBe(false);
    down("ControlLeft", "Control", { ctrlKey: true });
    h.detach();
    expect(leave()).toBe(false);
  });

  it("lets nothing leak from the one life into the other", async () => {
    const h = await hands();
    mode = "surf";
    foot(h);
    down("KeyW");
    down("Space", " ");
    expect(after(h, 0.4)).toEqual({ steer: 0, lean: 1, crouch: true });
    mode = "foot";
    expect(foot(h)).toEqual(noSteps());
    down("KeyW", "w", { repeat: true });
    down("Space", " ", { repeat: true });
    expect(foot(h)).toEqual(noSteps());
    up("KeyW");
    down("KeyW");
    expect(foot(h)).toMatchObject({ y: 1, jump: false });
    mode = "surf";
    expect(after(h, 0.4)).toEqual({ steer: 0, lean: 0, crouch: false });
    h.detach();
  });

  it("hears on the water too that he wants off the board", async () => {
    const h = await hands();
    mode = "surf";
    down("KeyE");
    expect(foot(h)).toEqual({ ...noSteps(), act: true });
    up("KeyE");
    down("KeyB");
    expect(foot(h)).toEqual({ ...noSteps(), board: true });
    h.detach();
  });

  it("forgets what a Mac never says was let go of", async () => {
    const h = await hands();
    down("KeyW");
    happen("keydown", { code: "MetaLeft", key: "Meta", metaKey: true });
    happen("keyup", { code: "MetaLeft", key: "Meta" });
    expect(foot(h).y).toBe(0);
    h.detach();
  });
});

describe("a mouse, on foot", () => {
  beforeEach(() => {
    mode = "foot";
  });
  const mouse = (type: string, x: number, y: number, more: Record<string, unknown> = {}): void => finger(type, 1, x, y, { pointerType: "mouse", button: 0, ...more });
  const click = (): void => {
    mouse("pointerdown", 300, 200);
    mouse("pointerup", 301, 200);
  };
  const slide = (movementX: number, movementY: number): void => {
    const e = new Event("mousemove");
    Object.defineProperty(e, "movementX", { value: movementX });
    Object.defineProperty(e, "movementY", { value: movementY });
    doc.dispatchEvent(e);
  };
  const wheel = (deltaX: number, deltaY: number, more: Record<string, unknown> = {}): Event => {
    const e = new Event("wheel", { cancelable: true });
    for (const [k, v] of Object.entries({ deltaX, deltaY, deltaMode: 0, ...more })) Object.defineProperty(e, k, { value: v });
    root.dispatchEvent(e);
    return e;
  };

  it("is taken by a click on the picture, and turns the view from then on", async () => {
    const h = await hands();
    foot(h);
    slide(100, 0);
    expect(foot(h).lookX).toBe(0);
    click();
    expect(doc.pointerLockElement).toBe(root);
    slide(100, 0);
    slide(20, -40);
    const f = foot(h);
    expect(f.lookX).toBeCloseTo(120 * LOOK.mouse, 9);
    expect(f.lookY).toBeCloseTo(40 * LOOK.mouse, 9);
    expect(foot(h).lookX).toBe(0);
    // Once: a view that has been turned needs no hint.
    slide(200, 0);
    foot(h);
    expect(asked).toEqual(["look"]);
    h.detach();
    expect(doc.pointerLockElement).toBe(null);
  });

  it("pauses when the browser takes the pointer back, and not when the game gives it", async () => {
    const h = await hands();
    foot(h);
    click();
    (doc.exitPointerLock as () => void)();
    expect(asked).toEqual(["pause"]);
    // After the pause it is taken again: he had asked for it.
    h.rest();
    expect(doc.pointerLockElement).toBe(root);
    down("KeyM");
    expect(doc.pointerLockElement).toBe(null);
    expect(asked).toEqual(["pause", "map"]);
    h.rest();
    mode = "surf";
    foot(h);
    expect(doc.pointerLockElement).toBe(null);
    mode = "foot";
    foot(h);
    expect(doc.pointerLockElement).toBe(root);
    expect(asked).toEqual(["pause", "map"]);
    h.detach();
  });

  it("needs no lock: it drags, and a refusal is no error", async () => {
    const h = await hands();
    grants = false;
    foot(h);
    click();
    await Promise.resolve();
    expect(doc.pointerLockElement).toBe(null);
    mouse("pointerdown", 300, 200);
    mouse("pointermove", 310, 200);
    foot(h);
    mouse("pointermove", 410, 180);
    const f = foot(h);
    expect(f.lookX).toBeCloseTo(100 * LOOK.drag, 9);
    expect(f.lookY).toBeCloseTo(20 * LOOK.drag, 9);
    // It lies still, and still has the view.
    expect(foot(h).lookX).toBe(HELD);
    mouse("pointerup", 410, 180);
    expect(foot(h).lookX).toBe(0);
    h.detach();
  });

  it("goes where two fingers go on a trackpad, and leaves a wheel with teeth alone", async () => {
    const h = await hands();
    foot(h);
    const e = wheel(-30, 12);
    expect(e.defaultPrevented).toBe(true);
    const f = foot(h);
    expect(f.lookX).toBeCloseTo(30 * LOOK.wheel, 9);
    expect(f.lookY).toBeCloseTo(12 * LOOK.wheel, 9);
    const later = new Event("x").timeStamp + 1e4;
    wheel(0, 120, { timeStamp: later });
    expect(foot(h)).toEqual(noSteps());
    mode = "surf";
    foot(h);
    expect(wheel(-30, 0).defaultPrevented).toBe(false);
    expect(foot(h)).toEqual(noSteps());
    h.detach();
  });

  it("is nobody's at sea", async () => {
    const h = await hands();
    mode = "surf";
    foot(h);
    click();
    expect(doc.pointerLockElement).toBe(null);
    h.detach();
  });
});

describe("two thumbs, on foot", () => {
  beforeEach(() => {
    mode = "foot";
  });
  /** The keys lie where a phone on its side has them. */
  const lay = (): Record<string, El> => {
    const layer = root.children[0];
    const at = { jump: [690, 290, 86, 86], down: [610, 300, 64, 64], board: [700, 216, 64, 64], act: [600, 150, 160, 58] };
    const out: Record<string, El> = {};
    for (const [k, [x, y, w, hh]] of Object.entries(at)) {
      const el = layer.querySelector(`[data-key="${k}"]`);
      Object.assign(el, { offsetLeft: x, offsetTop: y, offsetWidth: w, offsetHeight: hh });
      out[k] = el;
    }
    return out;
  };

  it("walks with the left as fast as it is held out, and runs past the rim until he stops", async () => {
    const h = await hands();
    foot(h);
    finger("pointerdown", 1, 120, 250);
    finger("pointermove", 1, 120, 224);
    let f = foot(h);
    expect(f.y).toBeGreaterThan(0.3);
    expect(f.y).toBeLessThan(0.6);
    expect(f.run).toBe(false);
    finger("pointermove", 1, 120, 180);
    expect(foot(h)).toMatchObject({ y: 1, run: true });
    // Back inside the rim he still runs; in the middle he does not.
    finger("pointermove", 1, 135, 210);
    f = foot(h);
    expect(f.run).toBe(true);
    expect(f.x).toBeGreaterThan(0);
    finger("pointermove", 1, 120, 246);
    expect(foot(h).run).toBe(false);
    finger("pointerup", 1, 120, 246);
    expect(foot(h)).toEqual(noSteps());
    h.detach();
  });

  it("turns the view with the right: half round for half a phone, and out in a glide", async () => {
    const h = await hands();
    foot(h);
    finger("pointerdown", 2, 420, 200);
    let x = 420;
    let sum = 0;
    for (let i = 0; i < 24; i++) {
      x += 15;
      finger("pointermove", 2, x, 200);
      sum += foot(h).lookX;
    }
    // 360 of the 400 px that half of this glass is.
    expect(sum).toBeGreaterThan(Math.PI * 0.75);
    expect(sum).toBeLessThan(Math.PI * 1.25);
    finger("pointerup", 2, x, 200);
    const glide = walk(h, 1).lookX;
    expect(glide).toBeGreaterThan(0.2);
    expect(glide).toBeLessThan(LOOK.most * LOOK.glide * 1.02);
    expect(foot(h).lookX).toBe(0);
    // One that is put down and lies there holds the view, and turns nothing.
    finger("pointerdown", 2, 600, 100);
    expect(foot(h).lookX).toBe(HELD);
    expect(walk(h, 1).lookX).toBeLessThan(1e-6);
    finger("pointerup", 2, 600, 100);
    expect(walk(h, 0.2).lookX).toBe(0);
    h.detach();
  });

  it("turns it as far on a glass that says where the thumb is twice for every picture", async () => {
    /** Across the glass at so many px/s: what each px turned, and what it glided on for. */
    const swipe = async (speed: number, glass: number, pictures: number): Promise<{ each: number; glide: number }> => {
      const h = await hands();
      foot(h);
      let x = 420;
      let turned = 0;
      finger("pointerdown", 2, x, 200);
      const n = glass / 5;
      for (let i = 1; i <= n; i++) {
        x += speed / glass;
        // The picture comes after the last of them: the others are a little older.
        const old = (((i * pictures) / glass) % 1) * (1000 / pictures);
        finger("pointermove", 2, x, 200, { timeStamp: now + (old || 1000 / pictures) });
        if (!old) turned += foot(h, 1 / pictures).lookX;
      }
      finger("pointerup", 2, x, 200);
      const glide = walk(h, 1).lookX;
      h.detach();
      return { each: turned / (x - 420), glide };
    };
    for (const speed of [150, 320, 450, 600, 850]) {
      const was = await swipe(speed, 60, 60);
      // A telephone with a screen of 120 gets sixty pictures a second, and every move of the thumb all the same.
      for (const [glass, pictures] of [[120, 60], [120, 120], [240, 60], [30, 30]]) {
        const is = await swipe(speed, glass, pictures);
        expect(is.each / was.each, `${speed} ${glass}/${pictures}`).toBeGreaterThan(0.97);
        expect(is.each / was.each, `${speed} ${glass}/${pictures}`).toBeLessThan(1.03);
        expect(Math.abs(is.glide - was.glide), `${speed} ${glass}/${pictures}`).toBeLessThan(0.03);
      }
    }
  });

  it("presses the keys, and slides off them to look without letting go", async () => {
    const h = await hands();
    const keys = lay();
    foot(h);
    finger("pointerdown", 2, 733, 333);
    expect(keys.jump.dataset.at).toBe("on");
    expect(foot(h)).toEqual({ ...noSteps(), jump: true });
    finger("pointermove", 2, 728, 331);
    expect(foot(h).lookX).toBe(0);
    finger("pointermove", 2, 710, 330);
    finger("pointermove", 2, 670, 330);
    const f = foot(h);
    expect(f.jump).toBe(true);
    expect(f.lookX).toBeLessThan(-0.05);
    finger("pointerup", 2, 670, 330);
    expect(walk(h, 0.6).jump).toBe(false);
    expect(keys.jump.dataset.at).toBe("rest");
    // Beside the round of it is still on it; between two of them is the nearer.
    finger("pointerdown", 3, 642, 297);
    expect(foot(h)).toEqual({ ...noSteps(), down: true });
    finger("pointerup", 3, 642, 297);
    finger("pointerdown", 4, 732, 248);
    finger("pointerup", 4, 732, 248);
    expect(foot(h)).toEqual({ ...noSteps(), board: true });
    expect(foot(h)).toEqual(noSteps());
    h.detach();
  });

  it("has a key for the thing here only while there is a thing here, on the water as well", async () => {
    const h = await hands();
    const keys = lay();
    foot(h);
    finger("pointerdown", 2, 660, 178);
    expect(foot(h).act).toBe(false);
    finger("pointerup", 2, 660, 178);
    root.dataset.act = "Climb on";
    walk(h, 0.5);
    expect(keys.act.dataset.here).toBe("1");
    expect(root.children[0].querySelector(".dy-tap-word")).toHaveProperty("textContent", "Climb on");
    finger("pointerdown", 2, 610, 178);
    expect(foot(h).act).toBe(true);
    finger("pointerup", 2, 610, 178);
    mode = "surf";
    root.dataset.act = "Off the board";
    foot(h);
    finger("pointerdown", 2, 610, 178);
    expect(h.read(1 / 60)).toMatchObject({ surf: { crouch: false }, foot: { act: true } });
    finger("pointerup", 2, 610, 178);
    delete root.dataset.act;
    foot(h);
    expect(keys.act.dataset.here).toBe("");
    // The other keys are not there at sea: their place is the ring's.
    finger("pointerdown", 2, 733, 333);
    expect(h.read(1 / 60)).toMatchObject({ surf: { crouch: true }, foot: { jump: false } });
    h.detach();
  });

  it("changes sides for somebody who is left-handed", async () => {
    const h = await hands();
    h.prefer({ lefty: true });
    foot(h);
    finger("pointerdown", 1, 700, 250);
    finger("pointermove", 1, 700, 190);
    expect(foot(h).y).toBe(1);
    finger("pointerdown", 2, 100, 200);
    finger("pointermove", 2, 160, 200);
    expect(foot(h).lookX).toBeGreaterThan(0.1);
    h.prefer({ lefty: false });
    expect("lefty" in root.dataset).toBe(false);
    h.detach();
  });

  it("goes on from where the thumb is when he steps ashore", async () => {
    const h = await hands();
    mode = "surf";
    foot(h);
    finger("pointerdown", 1, 120, 250);
    finger("pointermove", 1, 170, 250);
    finger("pointerdown", 2, 700, 200);
    expect(h.read(1 / 60).surf).toMatchObject({ crouch: true });
    mode = "foot";
    expect(foot(h)).toEqual(noSteps());
    finger("pointermove", 1, 170, 195);
    const f = foot(h);
    expect(f.y).toBe(1);
    expect(f.x).toBe(0);
    // The one that held the ring does nothing until it comes down again.
    finger("pointermove", 2, 600, 200);
    expect(foot(h).lookX).toBe(0);
    h.detach();
  });
});

describe("a gamepad, on foot", () => {
  const pad = (axes: number[], on: Record<number, number> = {}) => ({ connected: true, axes, buttons: Array.from({ length: 17 }, (_, i) => ({ pressed: (on[i] ?? 0) > 0.5, value: on[i] ?? 0 })) });
  beforeEach(() => {
    mode = "foot";
  });

  it("walks with the one stick and looks with the other", async () => {
    const h = await hands();
    pads = [pad([0, -1, 0, 0])];
    expect(foot(h)).toEqual({ ...noSteps(), y: 1 });
    expect(root.dataset.hands).toBe("pad");
    pads = [pad([0, 0, 1, 0])];
    const f = foot(h);
    expect(f.lookX).toBeCloseTo(PADLOOK.yaw / 60, 6);
    pads = [pad([0, 0, 0, -1])];
    expect(foot(h).lookY).toBeGreaterThan(0.02);
    h.detach();
  });

  it("has a button for each thing", async () => {
    const h = await hands();
    foot(h);
    for (const [button, deed] of [[0, "jump"], [1, "down"], [2, "act"], [3, "board"], [5, "run"], [4, "run"], [7, "run"]] as const) {
      pads = [pad([0, 0, 0, 0], { [button]: 1 })];
      expect(foot(h), String(button)).toEqual({ ...noSteps(), [deed]: true });
      pads = [pad([0, 0, 0, 0])];
      expect(foot(h), String(button)).toEqual(noSteps());
    }
    // Y is the way back to the wave at sea, and nothing else there; and the board on land.
    expect(asked).toEqual([]);
    mode = "surf";
    foot(h);
    pads = [pad([0, 0, 0, 0], { 3: 1 })];
    foot(h);
    expect(asked).toEqual(["line-up"]);
    h.detach();
  });

  it("asks for once more with the right stick pressed in, once for a press, and not by a thumb that looks round and leans on it", async () => {
    const h = await hands();
    pads = [pad([0, -1, 0, 0])];
    foot(h);
    pads = [pad([0, -1, 0, 0], { 11: 1 })];
    expect(foot(h)).toEqual({ ...noSteps(), y: 1 });
    foot(h);
    expect(asked).toEqual(["back"]);
    // Pushed over to look behind him, and in as well: that happens to everybody who is in a hurry.
    pads = [pad([0, -1, 0.95, 0])];
    foot(h);
    pads = [pad([0, -1, 0.95, 0], { 11: 1 })];
    foot(h);
    pads = [pad([0, -1, 0, 0], { 11: 1 })];
    foot(h);
    expect(asked).toEqual(["back"]);
    // At sea it is the flag of a route he has just fallen off, and never the line-up: that is Y. What was pressed there is not pressed here.
    pads = [pad([0, 0, 0, 0])];
    mode = "surf";
    foot(h);
    pads = [pad([0, 0, 0.95, 0], { 11: 1 })];
    foot(h);
    expect(asked).toEqual(["back"]);
    pads = [pad([0, 0, 0, 0])];
    foot(h);
    pads = [pad([0, 0, 0, 0], { 11: 1 })];
    foot(h);
    expect(asked).toEqual(["back", "flag"]);
    mode = "foot";
    foot(h);
    foot(h);
    expect(asked).toEqual(["back", "flag"]);
    h.detach();
  });

  it("runs from a press on the stick until he stops, and forgets what was held at sea", async () => {
    const h = await hands();
    pads = [pad([0, -1, 0, 0])];
    foot(h);
    pads = [pad([0, -1, 0, 0], { 10: 1 })];
    foot(h);
    pads = [pad([0, -1, 0, 0])];
    expect(foot(h).run).toBe(true);
    pads = [pad([0, 0, 0, 0])];
    expect(foot(h).run).toBe(false);
    mode = "surf";
    foot(h);
    pads = [pad([0, -1, 0, 0], { 0: 1 })];
    expect(h.read(1 / 60).surf).toMatchObject({ lean: 1, crouch: true });
    mode = "foot";
    foot(h);
    expect(foot(h)).toEqual(noSteps());
    pads = [pad([0, -0.1, 0, 0])];
    foot(h);
    pads = [pad([0, -1, 0, 0], { 0: 1 })];
    expect(foot(h)).toMatchObject({ y: 1, jump: true });
    h.detach();
  });
});

describe("what a visitor may want otherwise", () => {
  it("is how far the view turns, and which way is up", async () => {
    const h = await hands();
    mode = "foot";
    pads = [{ connected: true, axes: [0, 0, 0, -1], buttons: Array.from({ length: 17 }, () => ({ pressed: false, value: 0 })) }];
    const plain = foot(h).lookY;
    h.prefer({ sense: 2 });
    expect(foot(h).lookY).toBeCloseTo(plain * 2, 9);
    h.prefer({ flip: true, sense: 1 });
    expect(foot(h).lookY).toBeCloseTo(-plain, 9);
    h.prefer({ flip: false, sense: 99 });
    expect(foot(h).lookY).toBeCloseTo(plain * 2.5, 9);
    h.detach();
  });
});

describe("the names of the keys", () => {
  it("can all be drawn, for every pair of hands", () => {
    for (const [hands, deeds] of Object.entries(KEY_NAMES)) {
      for (const [deed, names] of Object.entries(deeds)) {
        expect(names.length, `${hands} ${deed}`).toBeGreaterThan(0);
        // Under thumbs every one is a drawing: there is nothing to read on a key without a letter.
        if (hands === "touch") for (const n of names) expect(isMark(n), n).toBe(true);
      }
    }
    for (const k of ["jump", "down", "act", "board", "again", "walk", "run", "look", "mouse"]) expect(mark(k)).toMatch(/^<svg class="dy-tap-mark"[^>]*>.*(path|rect|circle).*<\/svg>$/);
    expect(keyFor("down", "keys")).toBe("[C]");
    expect(keyFor("jump", "touch")).toBe("[jump]");
    // Nobody is taught to hold Ctrl beside W.
    expect(JSON.stringify(KEY_NAMES)).not.toMatch(/Ctrl/i);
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
    for (const more of [{}, { made: false, cut: { from: s + 1.13, by: "fell" as const } }, { barrel: 3.4, cut: { from: s + 1.13, by: "left" as const } }, { made: false, height: 9, cut: { from: s + 1.13, by: "shut" as const } }, { seconds: 30 }]) out.push(["ride", copy.rideLine(ride(s, more))], ["ride", copy.rideSpoken(ride(s, more), copy.bestWord(["score"]))]);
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

  it("say why a ride came to less than what stood in the corner, to whoever reads it and to whoever hears it", () => {
    const ride = { break: null, score: 4.04, seconds: 25, height: 6.6, topSpeed: 12, barrel: 0, metres: 200, tricks: [], made: false, best: [] };
    const plain = copy.rideLine(ride);
    const said = new Set<string>();
    for (const by of ["fell", "shut", "left"] as const) {
      const line = copy.rideLine({ ...ride, cut: { from: 8.19, by } });
      expect(line).toMatch(/^8\.19, until [^.]+\. /);
      expect(line.endsWith(` ${plain}`)).toBe(true);
      // Beside a photograph there is room for so much in two lines.
      expect(line.length).toBeLessThan(70);
      expect(copy.rideSpoken({ ...ride, cut: { from: 8.19, by } }, null).endsWith(line)).toBe(true);
      said.add(line);
    }
    expect(said.size).toBe(3);
    // Old ones know nothing of it.
    expect(plain).not.toMatch(/\d/);
    // Whoever left while he was in there has not come out at the other end.
    const tube = { ...ride, made: true, barrel: 3.6 };
    expect(copy.rideLine(tube)).toMatch(/out the other/);
    expect(copy.rideLine({ ...tube, cut: { from: 8.19, by: "left" } })).not.toMatch(/out the other/);
  });

  it("say to every pair of hands what the key for the thing in front of him is, and how one gets off a moped again: where it is taught, and in the list for whoever looks it up", () => {
    for (const hands of ["keys", "touch", "pad"] as const) {
      const [key] = KEY_NAMES[hands].act!;
      expect(copy.HINTS.moped[hands], hands).toMatch(new RegExp(`\\[${key}\\] gets off`));
      expect(copy.LEGEND[hands].rows.filter((r) => r.on !== "sea" && r.keys.join() === key).map((r) => r.does), hands).toEqual(["The thing in front of you", "On a moped: get off"]);
    }
  });

  it("name the key for once more wherever a clock has stopped, to every pair of hands, and the lists say what it does where", () => {
    const does = (hands: copy.HintHands, on: string, key: string): string[] => copy.LEGEND[hands].rows.filter((r) => r.on === on && r.keys.join() === key).map((r) => r.does);
    for (const hands of ["keys", "touch", "pad"] as const) {
      const [key] = KEY_NAMES[hands].again!;
      expect(copy.ROUTE.again[hands], hands).toBe(`[${key}] once more`);
      expect(does(hands, "land", key).join(), hands).toMatch(/^A route once more/);
      // For somebody who hears it: no drawing, and the same two words.
      expect(copy.ROUTE.againSpoken[hands], hands).toMatch(/^Once more: [^[]+\.$/);
    }
    // It is one key with two uses, and each list says what it is there. At sea it is the other one for as long as somebody who has fallen in off a route may want it.
    expect(does("keys", "sea", "R")).toEqual(["Back to the line-up", "Fallen in on a route: once more"]);
    expect(does("keys", "both", "R")).toEqual([]);
    expect(does("pad", "sea", "Y")).toEqual(["Back to the line-up"]);
    for (const hands of ["touch", "pad"] as const) expect(does(hands, "sea", KEY_NAMES[hands].again![0]), hands).toEqual(["Fallen in on a route: once more"]);
    for (const [hands, key] of [["keys", "R"], ["pad", "R3"]] as const) expect(does(hands, "land", key)[0], hands).toMatch(/Swimming: the line-up$/);
    expect(copy.ROOT_LABEL).toMatch(/On the board:[^.]*R takes you back to the line-up\..*you walk:[^.]*R for a route once more\./);
  });

  it("cannot be made into something else on the way to the page", () => {
    expect(spell("a <b> & [Space]")).toMatch(/^a &lt;b&gt; &amp; <kbd/);
  });

  it("credit the recording as its licence asks", () => {
    expect(copy.CREDITS.lines.join(" ")).toContain("Ocean recording: Luftrum (freesound.org/s/48412), CC BY 4.0, changed");
    // And the one that asks for these words and no others.
    expect(copy.CREDITS.lines.join(" ")).toContain("The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.");
    // The whole lists are where the page says they are.
    expect(copy.CREDITS.lists.map((l) => l.href)).toEqual(["/dyning/credits.txt", "/dyning/sound/credits.txt"]);
    for (const { href } of copy.CREDITS.lists) expect(readFileSync(join(__dirname, "..", "..", "public", href), "utf8").length, href).toBeGreaterThan(1000);
  });

  it("name no record without its figure, to whoever reads the card and to whoever hears it", () => {
    const ride: RideResult = { break: "langdans", score: 5.21, seconds: 41, height: 4.83, topSpeed: 15.2, barrel: 1.44, metres: 712.3, tricks: [], made: true, best: [] };
    for (const [k, figure] of [["score", "5.21"], ["barrel", "1.4"], ["height", "4.8"], ["speed", "55"], ["metres", "712"]] as const) {
      const card = { ...ride, best: [k] };
      expect([copy.scoreText(card.score), ...copy.rideFacts(card).map((f) => f.figure)], k).toContain(figure);
      expect(copy.rideSpoken(card, copy.bestWord(card.best)).split(/[ ,]+|\.(?= |$)/), k).toContain(figure);
    }
    // How long it was in metres stands there only when that is what the card names: its seconds say enough otherwise.
    for (const best of [[], ["height", "metres"]] as RideResult["best"][]) expect(copy.rideFacts({ ...ride, best }).map((f) => f.of)).toEqual(["seconds", "metre wave", "km/h", "seconds inside"]);
  });

  it("count one second as one", () => {
    const short: RideResult = { break: null, score: 5, seconds: 1.2, height: 3, topSpeed: 10, barrel: 0, metres: 9, tricks: [{ name: "snap", count: 2 }], made: true, best: [] };
    const facts = copy.rideFacts(short);
    expect(facts[0]).toEqual({ figure: "1", of: "second" });
    // And so does whoever hears the card and does not see it.
    expect(copy.rideSpoken(short, null)).toMatch(/^5\.00 out of ten\. 1 second, on a wave of 3\.0 metres\./);
    expect(copy.rideSpoken({ ...short, seconds: 1.6 }, null)).toContain(" 2 seconds, on");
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
