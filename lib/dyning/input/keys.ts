/**
 * The keyboard. It listens on the window, because the page is all game,
 * and stands down for whoever has a better claim to a key: a text field,
 * a button somebody walked to, a panel that has already used it.
 *
 * The same keys are two sets of hands: on the board the arrows are a
 * push, on foot they are a way to go. A key that was down when the one
 * life became the other belongs to neither until it has been up.
 */
import { claimSpace, isTextEntry } from "@/lib/keyboard";
import type { Hands, Mode } from "../types";
import { letGo, noHands, ramp } from "./hands";

/** By where the key is, so that WASD is a hand's shape on every keyboard. */
const MOVES: Readonly<Record<string, "left" | "right" | "forward" | "back">> = {
  ArrowLeft: "left",
  KeyA: "left",
  ArrowRight: "right",
  KeyD: "right",
  ArrowUp: "forward",
  KeyW: "forward",
  ArrowDown: "back",
  KeyS: "back",
};

type Deed = "jump" | "down" | "run" | "act" | "board";
/** By where it is, and by what it says: whichever of the two fits. */
const DEEDS: Readonly<Record<string, Deed>> = {
  Space: "jump",
  KeyC: "down",
  KeyX: "down",
  ControlLeft: "down",
  ControlRight: "down",
  ShiftLeft: "run",
  ShiftRight: "run",
  KeyE: "act",
  KeyB: "board",
  KeyQ: "board",
};
const SAYS: Readonly<Record<string, Deed>> = { c: "down", x: "down", e: "act", b: "board", q: "board" };

/** Two taps on "forward" closer together than this are a run, s. */
const TWICE = 0.3;
/** Standing still for longer than this ends a run that is not held, s: between two keys there is always a moment with none. */
const PAUSE = 0.25;

export type KeyHooks = {
  playing(): boolean;
  /** A key of the game's own was pressed: these hands are at the keyboard. */
  onUse(): void;
  onPause(): void;
  onMap(): void;
  onBack(): void;
  onMute(): void;
};

export type Keys = {
  readonly state: Hands;
  /** Shift is a switch and not a thing to hold. */
  latch: boolean;
  step(dt: number): void;
  /** He is on his board now, or on his feet. `first`: from the start, and what is held is held. */
  turn(mode: Mode, first?: boolean): void;
  /** Nothing is held any more. */
  rest(): void;
  detach(): void;
};

/** The letter on the key, or where it would be on a keyboard that writes another alphabet. */
function letter(e: KeyboardEvent): string {
  if (/^[a-z]$/i.test(e.key)) return e.key.toLowerCase();
  return /^Key[A-Z]$/.test(e.code) ? e.code[3].toLowerCase() : "";
}

export function createKeys(hooks: KeyHooks): Keys {
  const state = noHands();
  let mode: Mode = "surf";
  /** What is down, in the order it went down, and what it is for on foot. */
  let held: { code: string; deed: Deed | null }[] = [];
  /** Down since before he changed lives: not heard until they have been up. */
  const spent = new Set<string>();
  /** Pressed since the last frame. A tap may come and go between two of them, and is a press all the same. */
  const tapped = new Set<Deed>();
  let clock = 0;
  let forwardAt = -9;
  /** Runs without anything held: after two taps, or by the switch. */
  let dash = false;
  let stood = 0;
  let net = false;

  // Ctrl is a fine key to crouch with, until the next one is W and the tab is gone. While it is down the page asks first.
  const ask = (e: BeforeUnloadEvent): void => e.preventDefault();
  const safe = (on: boolean): void => {
    if (net === on) return;
    net = on;
    if (on) window.addEventListener("beforeunload", ask);
    else window.removeEventListener("beforeunload", ask);
  };
  const crouches = (): boolean => held.some((h) => h.code.startsWith("Control"));

  const down = (e: KeyboardEvent): void => {
    if (e.defaultPrevented || e.metaKey || e.altKey || isTextEntry(e.target)) return;
    const foot = mode === "foot";
    const l = letter(e);
    const move = MOVES[e.code];
    const deed = move ? null : (DEEDS[e.code] ?? SAYS[l] ?? null);
    // With Ctrl the browser has its own use for a key, unless it is Ctrl that he crouches with.
    if (e.ctrlKey && !(foot && hooks.playing() && (move || deed) && (e.code.startsWith("Control") || crouches()))) return;
    if ((l === "n" || l === "k") && !e.repeat) return hooks.onMute();
    if (!hooks.playing()) return;
    // At sea there are fewer things to do: Space, and the two that take him off the board.
    const mine = move || deed === "jump" || deed === "act" || deed === "board" || (foot && deed);

    if (e.code === "Space") {
      if (!claimSpace(e)) return;
    } else if (mine) e.preventDefault();
    else {
      if (e.repeat) return;
      if (e.key === "Escape" || l === "p") hooks.onPause();
      else if (l === "m") hooks.onMap();
      else if (l === "r") hooks.onBack();
      else return;
      e.preventDefault();
      hooks.onUse();
      return;
    }
    if (spent.has(e.code)) {
      if (e.repeat) return;
      spent.delete(e.code);
    }
    if (!held.some((h) => h.code === e.code)) {
      held.push({ code: e.code, deed });
      if (deed) {
        tapped.add(deed);
        if (deed === "run" && keys.latch) dash = !dash;
      }
      if (move === "forward" && !e.repeat) {
        if (clock - forwardAt < TWICE) dash = true;
        forwardAt = clock;
      }
      if (e.code.startsWith("Control")) safe(true);
    }
    hooks.onUse();
  };

  // Heard always: a key let go of behind a panel is let go of.
  const up = (e: KeyboardEvent): void => {
    spent.delete(e.code);
    if (held.some((h) => h.code === e.code)) held = held.filter((h) => h.code !== e.code);
    if (e.code.startsWith("Control")) safe(false);
    // A Mac does not say what was let go of while Cmd was down.
    if (e.key === "Meta") rest();
  };
  const rest = (): void => {
    held = [];
    spent.clear();
    tapped.clear();
    dash = false;
    state.surf.steer = state.surf.lean = 0;
    state.surf.crouch = false;
    letGo(state.foot);
    safe(false);
  };

  window.addEventListener("keydown", down);
  window.addEventListener("keyup", up);
  // Another window has the keys now, and will never say that they were let go of.
  window.addEventListener("blur", rest);

  const keys: Keys = {
    state,
    latch: false,
    turn(m, first) {
      mode = m;
      if (first) return;
      for (const h of held) spent.add(h.code);
      held = [];
      tapped.clear();
      dash = false;
      state.surf.steer = state.surf.lean = 0;
      state.surf.crouch = false;
      letGo(state.foot);
      safe(false);
    },
    step(dt) {
      clock += dt;
      // With both sides down, the finger that came last is the one that means it.
      let across = 0;
      let along = 0;
      const on = { jump: false, down: false, run: false, act: false, board: false };
      for (const h of held) {
        const m = MOVES[h.code];
        if (m === "left") across = -1;
        else if (m === "right") across = 1;
        else if (m === "forward") along = 1;
        else if (m === "back") along = -1;
        else if (h.deed) on[h.deed] = true;
      }
      for (const d of tapped) on[d] = true;
      tapped.clear();
      const { surf, foot } = state;
      foot.act = on.act;
      foot.board = on.board;
      if (mode === "surf") {
        surf.steer = ramp(surf.steer, across, dt);
        surf.lean = ramp(surf.lean, along, dt);
        surf.crouch = on.jump;
        return;
      }
      stood = across || along ? 0 : stood + dt;
      if (stood > PAUSE) dash = false;
      const k = across && along ? Math.SQRT1_2 : 1;
      foot.x = across * k;
      foot.y = along * k;
      foot.run = keys.latch ? dash : on.run || dash;
      foot.jump = on.jump;
      foot.down = on.down;
    },
    rest,
    detach() {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", rest);
      rest();
    },
  };
  return keys;
}
