/**
 * The player's hands: keyboard, mouse, gamepad and two thumbs, folded into
 * one pair. There are two sets of them, one for each life: on the board
 * (`surf`) and on his feet (`foot`). `mode()` says which is live.
 *
 *   const hands = createControls(root, { onPause, onMap, onBack, onMute, playing, mode });
 *   hands.read(dt)    once a frame, real seconds since the last
 *   hands.rest()      after a pause: nothing is held any more
 *   hands.prefer({})  running is a switch, thumbs the other way round, how quick the view is
 *   hands.detach()    every listener and all the drawings are gone
 *
 * What is held while the one life becomes the other counts in neither
 * until it has been let go of. While `playing()` says no, keys and thumbs
 * belong to whatever panel is up; only the key for the sound is always
 * heard. The root's `data-hands` says whose hands they were last ("keys",
 * "touch" or "pad"): the hints and the drawings follow it. The word on the
 * thumb's key for the thing here is read from the root's `data-act`.
 */
import type { Back, Controls, Hands, Mode, TouchPad } from "../types";
import { fold, foldSteps, noHands } from "./hands";
import { createKeys } from "./keys";
import { createMouse } from "./mouse";
import { createPad } from "./pad";
import { createTouch } from "./touch";

export type HandsKind = "keys" | "touch" | "pad";

export type ControlsHooks = {
  onPause(): void;
  onMap(): void;
  /** Back out to the line-up, or to the flag of the route he is on. `way`: a button that is only for one of the two. */
  onBack(way?: Back): void;
  onMute(): void;
  playing(): boolean;
  /** On his board when nobody says. */
  mode?(): Mode;
  /** The first time somebody has turned the view by hand: nobody has to be told any more that one can. */
  onLook?(): void;
};

/** What a visitor may want otherwise. */
export type HandsPrefs = {
  /** Shift is pressed once to run and once to stop, not held. */
  latch: boolean;
  /** The stick under the right thumb and the keys under the left. */
  lefty: boolean;
  /** How far the view turns for the same hand: 1 as it was meant, 0.4 to 2.5. */
  sense: number;
  /** Down looks up. */
  flip: boolean;
};
export const PREFS: Readonly<HandsPrefs> = { latch: false, lefty: false, sense: 1, flip: false };

export type Grip = {
  /**
   * The same object every time: read it, do not keep it. The three of the
   * board lie at the top as well, for whoever asks the way it was asked
   * before there was anything but a board.
   */
  read(dt: number): Hands & Controls;
  rest(): void;
  prefer(p: Partial<HandsPrefs>): void;
  /** Give the mouse pointer back: something else than the game needs it now. */
  free(): void;
  readonly touch: TouchPad;
  detach(): void;
};

export function createControls(root: HTMLElement, hooks: ControlsHooks): Grip {
  let kind = (root.dataset.hands as HandsKind | undefined) ?? (window.matchMedia("(pointer: coarse)").matches ? "touch" : "keys");
  root.dataset.hands = kind;
  const by = (k: HandsKind) => (): void => {
    if (kind === k) return;
    kind = k;
    root.dataset.hands = k;
  };
  const prefs: HandsPrefs = { ...PREFS };
  const playing = (): boolean => hooks.playing();
  // Whatever puts a panel up needs the pointer more than the game does.
  const onPause = (): void => {
    mouse.free();
    hooks.onPause();
  };
  const onMap = (): void => {
    mouse.free();
    hooks.onMap();
  };
  const onBack = (way?: Back): void => hooks.onBack(way);
  const mouse = createMouse(root, { playing, onUse: by("keys"), onPause: () => hooks.onPause() });
  const keys = createKeys({ playing, onUse: by("keys"), onPause, onMap, onBack, onMute: () => hooks.onMute() });
  const pad = createPad({ onUse: by("pad"), onPause, onMap, onBack });
  const touch = createTouch(root, { playing, onUse: by("touch") });
  const surfs = [keys.state.surf, pad.state.surf, touch.state.surf];
  const feet = [keys.state.foot, pad.state.foot, touch.state.foot, mouse.state];
  const out: Hands & Controls = { ...noHands(), steer: 0, lean: 0, crouch: false };
  /** Null before the first frame: there is no other life yet that something could still be held from. */
  let mode: Mode | null = null;
  let turned = 0;

  return {
    read(dt) {
      const now = hooks.mode?.() ?? "surf";
      if (now !== mode) {
        const first = mode === null;
        mode = now;
        keys.turn(mode, first);
        pad.turn(mode, first);
        touch.turn(mode, first);
        mouse.turn(mode);
      }
      keys.step(dt);
      pad.step(dt);
      touch.step(dt);
      mouse.step();
      fold(out.surf, surfs);
      foldSteps(out.foot, feet);
      out.steer = out.surf.steer;
      out.lean = out.surf.lean;
      out.crouch = out.surf.crouch;
      const { foot } = out;
      foot.lookX *= prefs.sense;
      foot.lookY *= prefs.flip ? -prefs.sense : prefs.sense;
      if (turned < 0.35) {
        turned += Math.abs(foot.lookX) + Math.abs(foot.lookY);
        if (turned >= 0.35) hooks.onLook?.();
      }
      return out;
    },
    rest() {
      keys.rest();
      pad.rest();
      touch.rest();
      mouse.rest();
    },
    prefer(p) {
      Object.assign(prefs, p);
      prefs.sense = Math.max(0.4, Math.min(2.5, prefs.sense || 1));
      keys.latch = prefs.latch;
      if (prefs.lefty) root.dataset.lefty = "1";
      else delete root.dataset.lefty;
    },
    free: mouse.free,
    touch: touch.pad,
    detach() {
      keys.detach();
      pad.rest();
      touch.detach();
      mouse.detach();
    },
  };
}
