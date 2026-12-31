/**
 * The player's hands: keyboard, gamepad and two thumbs, folded into one
 * `Controls`.
 *
 *   const hands = createControls(root, { onPause, onMap, onBack, onMute, playing });
 *   hands.read(dt)    once a frame, real seconds since the last
 *   hands.rest()      after a pause: nothing is held any more
 *   hands.detach()    every listener and both thumb drawings are gone
 *
 * While `playing()` says no, keys and thumbs belong to whatever panel is
 * up; only the key for the sound is always heard. The root's `data-hands`
 * says whose hands they were last ("keys", "touch" or "pad"): the hints
 * and the drawings follow it.
 */
import type { Controls, TouchPad } from "../types";
import { fold } from "./hands";
import { createKeys } from "./keys";
import { createPad } from "./pad";
import { createTouch } from "./touch";

export type HandsKind = "keys" | "touch" | "pad";

export type ControlsHooks = {
  onPause(): void;
  onMap(): void;
  /** Back out to the line-up. */
  onBack(): void;
  onMute(): void;
  playing(): boolean;
};

export type Hands = {
  /** The same object every time: read it, do not keep it. */
  read(dt: number): Controls;
  rest(): void;
  readonly touch: TouchPad;
  detach(): void;
};

export function createControls(root: HTMLElement, hooks: ControlsHooks): Hands {
  let kind = (root.dataset.hands as HandsKind | undefined) ?? (window.matchMedia("(pointer: coarse)").matches ? "touch" : "keys");
  root.dataset.hands = kind;
  const by = (k: HandsKind) => (): void => {
    if (kind === k) return;
    kind = k;
    root.dataset.hands = k;
  };
  const keys = createKeys({ ...hooks, playing: () => hooks.playing(), onUse: by("keys") });
  const pad = createPad({ onPause: () => hooks.onPause(), onMap: () => hooks.onMap(), onBack: () => hooks.onBack(), onUse: by("pad") });
  const touch = createTouch(root, { playing: () => hooks.playing(), onUse: by("touch") });
  const all = [keys.state, pad.state, touch.state];
  const out: Controls = { steer: 0, lean: 0, crouch: false };

  return {
    read(dt) {
      keys.step(dt);
      pad.step();
      touch.step(dt);
      return fold(out, all);
    },
    rest() {
      keys.rest();
      pad.rest();
      touch.rest();
    },
    touch: touch.pad,
    detach() {
      keys.detach();
      pad.rest();
      touch.detach();
    },
  };
}
