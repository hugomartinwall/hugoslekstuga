/**
 * The keyboard. It listens on the window, because the page is all game,
 * and stands down for whoever has a better claim to a key: a text field,
 * a button somebody walked to, a panel that has already used it.
 */
import { claimSpace, isTextEntry } from "@/lib/keyboard";
import type { Controls } from "../types";
import { ramp } from "./hands";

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
  readonly state: Controls;
  step(dt: number): void;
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
  const state: Controls = { steer: 0, lean: 0, crouch: false };
  /** The codes that are down, in the order they went down. */
  let held: string[] = [];

  const down = (e: KeyboardEvent): void => {
    if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || isTextEntry(e.target)) return;
    const l = letter(e);
    if ((l === "n" || l === "k") && !e.repeat) return hooks.onMute();
    if (!hooks.playing()) return;

    if (e.code === "Space") {
      if (!claimSpace(e)) return;
    } else if (MOVES[e.code]) e.preventDefault();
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
    if (!held.includes(e.code)) held.push(e.code);
    hooks.onUse();
  };

  // Heard always: a key let go of behind a panel is let go of.
  const up = (e: KeyboardEvent): void => {
    if (held.includes(e.code)) held = held.filter((c) => c !== e.code);
  };
  const rest = (): void => {
    held = [];
    state.steer = state.lean = 0;
    state.crouch = false;
  };

  window.addEventListener("keydown", down);
  window.addEventListener("keyup", up);
  // Another window has the keys now, and will never say that they were let go of.
  window.addEventListener("blur", rest);

  return {
    state,
    step(dt) {
      // With both sides down, the finger that came last is the one that means it.
      let steer = 0;
      let lean = 0;
      let crouch = false;
      for (const c of held) {
        const m = MOVES[c];
        if (m === "left") steer = -1;
        else if (m === "right") steer = 1;
        else if (m === "forward") lean = 1;
        else if (m === "back") lean = -1;
        else crouch = true;
      }
      state.steer = ramp(state.steer, steer, dt);
      state.lean = ramp(state.lean, lean, dt);
      state.crouch = crouch;
    },
    rest,
    detach() {
      window.removeEventListener("keydown", down);
      window.removeEventListener("keyup", up);
      window.removeEventListener("blur", rest);
      rest();
    },
  };
}
