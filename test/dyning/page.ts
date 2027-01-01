import { vi } from "vitest";
import { SOLIDS } from "../../lib/dyning/content/places";
import type { Solid } from "../../lib/dyning/land/solid";
import { createStore, type StorageLike } from "../../lib/dyning/save";
import type { Sea } from "../../lib/dyning/sea/sea";
import { createGameState } from "../../lib/dyning/sim/game-state";
import type { BreakId, Controls, Frame, Life, RideEvent, Steps, V3 } from "../../lib/dyning/types";
import { createHud } from "../../lib/dyning/ui/hud";

/**
 * As much of a page as the words on the picture ask for (lib/dyning/ui/hud.ts
 * and its parts), so that they can be driven in Node by the rules of the
 * game, sixty pictures a second, the way game.ts does it: elements with a
 * class, attributes and text, and the few kinds of selectors that are used
 * there. Nothing is laid out and nothing is painted; what a player could
 * read at a moment is what is asked here.
 */

type Want = { tag: string; classes: string[]; attrs: [string, string | null][] };
const want = (one: string): Want => ({
  tag: /^[\w*-]+/.exec(one)?.[0] ?? "",
  classes: [...one.matchAll(/\.([\w-]+)/g)].map((m) => m[1]),
  attrs: [...one.matchAll(/\[([\w-]+)(?:="([^"]*)")?\]/g)].map((m) => [m[1], m[2] ?? null]),
});
/** Elements of markup that have nothing in them and no end. */
const BARE = new Set(["br", "img", "input", "path", "circle"]);
const kebab = (key: string): string => `data-${key.replace(/[A-Z]/g, (c) => `-${c.toLowerCase()}`)}`;

export class El {
  readonly at: Record<string, string> = {};
  readonly style: Record<string, unknown>;
  readonly dataset: Record<string, string | undefined>;
  nodes: (El | string)[] = [];
  parentNode: El | null = null;
  hidden = false;
  inert = false;
  width = 0;
  height = 0;
  clientWidth = 1280;
  clientHeight = 720;
  offsetTop = 0;
  offsetWidth = 200;
  offsetHeight = 60;

  constructor(readonly tagName: string) {
    const { at } = this;
    const said: Record<string, unknown> = { setProperty: (k: string, v: string) => void (said[k] = v) };
    this.style = said;
    this.dataset = new Proxy({} as Record<string, string | undefined>, {
      get: (_, k) => at[kebab(String(k))],
      set: (_, k, v) => {
        at[kebab(String(k))] = String(v);
        return true;
      },
      deleteProperty: (_, k) => delete at[kebab(String(k))],
    });
  }
  get children(): El[] {
    return this.nodes.filter((n): n is El => n instanceof El);
  }
  get className(): string {
    return this.at.class ?? "";
  }
  set className(v: string) {
    this.at.class = v;
  }
  get textContent(): string {
    return this.nodes.map((n) => (typeof n === "string" ? n : n.textContent)).join("");
  }
  set textContent(v: string) {
    this.nodes = v ? [v] : [];
  }
  setAttribute(k: string, v: string): void {
    this.at[k] = v;
  }
  removeAttribute(k: string): void {
    delete this.at[k];
  }
  toggleAttribute(k: string, on = !(k in this.at)): boolean {
    if (on) this.at[k] = "";
    else delete this.at[k];
    return on;
  }
  addEventListener(): void {}
  removeEventListener(): void {}
  append(...list: (El | string)[]): void {
    for (const n of list) {
      if (n instanceof El) {
        n.remove();
        n.parentNode = this;
      }
      this.nodes.push(n);
    }
  }
  prepend(...list: El[]): void {
    const had = this.nodes;
    this.nodes = [];
    this.append(...list, ...had);
  }
  replaceChildren(...list: (El | string)[]): void {
    this.nodes = [];
    this.append(...list);
  }
  replaceWith(n: El): void {
    const p = this.parentNode;
    if (!p) return;
    p.nodes = p.nodes.map((c) => (c === this ? n : c));
    n.parentNode = p;
    this.parentNode = null;
  }
  remove(): void {
    if (this.parentNode) this.parentNode.nodes = this.parentNode.nodes.filter((c) => c !== this);
    this.parentNode = null;
  }
  set innerHTML(html: string) {
    this.nodes = [];
    let on: El = this as El;
    for (const [, end, tag, attrs, closed, text] of html.matchAll(/<\/([\w-]+)>|<([\w-]+)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/g)) {
      if (end) {
        if (on !== this) on = on.parentNode!;
      } else if (tag) {
        const e = new El(tag);
        for (const [, k, v] of attrs.matchAll(/([\w:-]+)(?:="([^"]*)")?/g)) e.at[k] = v ?? "";
        e.hidden = "hidden" in e.at;
        on.append(e);
        if (!closed && !BARE.has(tag)) on = e;
      } else on.append(text.replace(/&lt;/g, "<").replace(/&amp;/g, "&"));
    }
  }
  private is({ tag, classes, attrs }: Want): boolean {
    const mine = this.className.split(/\s+/);
    return (!tag || tag === "*" || tag === this.tagName) && classes.every((c) => mine.includes(c)) && attrs.every(([k, v]) => k in this.at && (v === null || this.at[k] === v));
  }
  /** "a > b c": from its end to its beginning. */
  matches(selector: string): boolean {
    return selector.split(",").some((one) => {
      const parts = one.trim().split(/\s*(>)\s*|\s+/).filter(Boolean);
      if (!this.is(want(parts.pop()!))) return false;
      let e: El | null = this.parentNode;
      while (parts.length > 0) {
        const near = parts[parts.length - 1] === ">";
        if (near) parts.pop();
        const w = want(parts.pop()!);
        while (!near && e && !e.is(w)) e = e.parentNode;
        if (!e?.is(w)) return false;
        e = e.parentNode;
      }
      return true;
    });
  }
  closest(selector: string): El | null {
    let e: El | null = this as El;
    while (e && !e.matches(selector)) e = e.parentNode;
    return e;
  }
  querySelectorAll(selector: string): El[] {
    return this.children.flatMap((c) => [...(c.matches(selector) ? [c] : []), ...c.querySelectorAll(selector)]);
  }
  querySelector(selector: string): El | null {
    return this.querySelectorAll(selector)[0] ?? null;
  }
  getBoundingClientRect(): { left: number; top: number; width: number; height: number } {
    return { left: 0, top: 0, width: this.clientWidth, height: this.clientHeight };
  }
  getContext(): null {
    return null;
  }
}

/** To be called before each test, and `vi.unstubAllGlobals` after it. */
export function standIn(): void {
  vi.stubGlobal("document", { createElement: (tag: string) => new El(tag), addEventListener() {}, removeEventListener() {} });
  // What is timed by the clock on the wall is only for show: it does not come here.
  vi.stubGlobal("window", { setTimeout: () => 0, clearTimeout() {}, devicePixelRatio: 1, addEventListener() {}, removeEventListener() {} });
  vi.stubGlobal("getComputedStyle", () => ({ fontFamily: "sans-serif" }));
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe(): void {}
      disconnect(): void {}
    },
  );
}

export class Memory implements StorageLike {
  readonly map = new Map<string, string>();
  getItem(key: string): string | null {
    return this.map.get(key) ?? null;
  }
  setItem(key: string, value: string): void {
    this.map.set(key, value);
  }
}

const STILL: Steps = { x: 0, y: 0, lookX: 0, lookY: 0, run: false, jump: false, down: false, act: false, board: false };

export type Opening = { sea: Sea; solid: Solid | null; local?: Memory; life?: Partial<Life>; at?: BreakId; time?: number; hands?: "keys" | "touch" | "pad"; /** CSS px. */ size?: readonly [number, number] };
/** Something that could be read: from when to when, on the sea's clock, and whether he was on a wave at any moment of it. */
export type Shown = { what: "hint" | "card" | "print"; words: string; kind: string; from: number; to: number; rides: boolean };

/** Somebody at the page: the rules, and the words over them. */
export function sit({ sea, solid, local = new Memory(), life, at = "langdans", time = 88, hands = "keys", size = [1280, 720] }: Opening) {
  const store = createStore(local);
  if (life) store.keepLife({ ...store.readLife(), ...life });
  const s = createGameState(sea, SOLIDS, store, solid, { time, at });
  const root = new El("div");
  root.dataset.hands = hands;
  [root.clientWidth, root.clientHeight] = size;
  const hud = createHud(root as unknown as HTMLElement, { onMap() {}, at: () => s.promptAt });
  hud.land(solid?.land ?? null);
  const told: { t: number; e: RideEvent }[] = [];
  let had: Life | null = null;
  let yaw = 0;

  const places = ([["hint", ".dy-hint"], ["card", ".dy-low"], ["print", ".dy-print"]] as const).map(([what, q]) => ({ what, el: root.querySelector(q)!, on: null as Shown | null }));
  const diary: Shown[] = [];
  /** Writes down what can be read now. */
  function look(): void {
    const t = s.simTime;
    const rides = s.hud().ride !== null;
    for (const p of places) {
      const words = p.el.at["data-at"] === "in" ? (p.what === "print" ? "a picture" : p.el.textContent) : "";
      if (p.on?.words !== words) {
        p.on = words ? { what: p.what, words, kind: p.what === "card" ? (p.el.dataset.kind ?? "") : "", from: t, to: t, rides } : null;
        if (p.on) diary.push(p.on);
      } else if (p.on) {
        p.on.to = t;
        p.on.rides ||= rides;
      }
    }
  }

  /** `also`: what else is so in this moment, which the rules did not say. */
  function step(surf: Partial<Controls> = {}, foot: Partial<Steps> = {}, also: readonly RideEvent[] = []): void {
    s.step({ surf: { steer: 0, lean: 0, crouch: false, ...surf }, foot: { ...STILL, ...foot } }, yaw, 1 / 60);
    for (const e of s.events) told.push({ t: s.simTime, e });
    if (s.life !== had) hud.know(s.save, (had = s.life));
    const man = s.man();
    const f = {
      time: s.time, dt: 1 / 60, day: 0.5, mode: s.mode, man, board: s.board(), rider: s.look(), wave: s.frameWave(), events: also.length > 0 ? [...s.events, ...also] : s.events,
      camera: { pos: [man.pos[0] - Math.sin(yaw) * 4, man.pos[1] + 2, man.pos[2] - Math.cos(yaw) * 4], forward: [Math.sin(yaw), 0, Math.cos(yaw)], up: [0, 1, 0], fov: 50, under: 0 },
    } as unknown as Frame;
    s.page = hud.frame(s.hud(), f);
    // Somebody has taken a picture of every ride.
    if (s.events.some((e) => e.k === "ride-over")) hud.photo(new El("canvas") as unknown as HTMLCanvasElement);
    look();
  }
  /** Plays on for so many seconds, or until it is so: then it is true. */
  function play(seconds: number, until: () => boolean = () => false, surf: Partial<Controls> = {}, foot: Partial<Steps> = {}): boolean {
    for (let i = 0; i < seconds * 60; i++) {
      step(surf, foot);
      if (until()) return true;
    }
    return false;
  }
  /** By board towards a place on land, until he stands there on his feet. */
  function sail(x: number, z: number, most: number): boolean {
    for (let i = 0; i < most * 60 && s.mode === "surf"; i++) {
      const { p, f } = s.rider;
      const off = Math.atan2(x - p[0], z - p[2]) - Math.atan2(f[0], f[2]);
      step({ steer: Math.max(-1, Math.min(1, -1.6 * Math.atan2(Math.sin(off), Math.cos(off)))), lean: 0.4 });
    }
    return s.mode === "foot";
  }
  /** On his feet towards a place, looking where he goes. */
  function walk(x: number, z: number, near = 0.6, foot: Partial<Steps> = {}): boolean {
    for (let i = 0; i < 60 * 60; i++) {
      const [px, , pz] = s.man().pos;
      if (Math.hypot(x - px, z - pz) < near) return true;
      yaw = Math.atan2(x - px, z - pz);
      step({}, { y: 1, ...foot });
    }
    return false;
  }
  const now = (what: Shown["what"]): string => places.find((p) => p.what === what)!.on?.words ?? "";
  return {
    s, root, local, diary, step, play, sail, walk,
    /** What can be read now. */
    hint: () => now("hint"),
    card: () => now("card"),
    print: () => now("print"),
    /** All there was to read since a moment. */
    read: (what: Shown["what"], since = -Infinity): Shown[] => diary.filter((d) => d.what === what && d.to >= since),
    /** What somebody hears who does not see it. */
    heard: () => root.querySelector('.dy-sr[role="status"]')!.textContent,
    /** The same, of his life on land. */
    overheard: () => root.querySelector('.dy-sr[data-of="life"]')!.textContent,
    all: <K extends RideEvent["k"]>(k: K): (Extract<RideEvent, { k: K }> & { t: number })[] => told.flatMap(({ t, e }) => (e.k === k ? [{ ...(e as Extract<RideEvent, { k: K }>), t }] : [])),
    pos: (): V3 => [...(s.mode === "foot" ? s.man().pos : s.rider.p)] as V3,
    set yaw(v: number) {
      yaw = v;
    },
  };
}
export type Visit = ReturnType<typeof sit>;
