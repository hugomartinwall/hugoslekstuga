/**
 * A mouse, or a finger on a trackpad: on foot it turns the view.
 *
 * Three ways, and nobody has to know more than one. A click on the picture
 * gives the pointer to the game (pointer lock) until Esc; without that,
 * dragging turns the view as well; and so do two fingers on a trackpad. At
 * sea there is nothing to look round for: the pointer is given back on the
 * way out, and taken again when he comes ashore.
 */
import type { Mode, Steps } from "../types";
import { HELD, letGo, LOOK, noSteps } from "./hands";

export type MouseHooks = {
  playing(): boolean;
  onUse(): void;
  /** The browser took the pointer back: somebody pressed Esc, or went to another window. */
  onPause(): void;
};

export type Mouse = {
  readonly state: Steps;
  step(): void;
  turn(mode: Mode): void;
  /** Give the pointer back. It is taken again at the next `rest`, if somebody had asked for it. */
  free(): void;
  rest(): void;
  detach(): void;
};

/** Further than this and the mouse was dragged, not clicked, px. */
const DRAGGED = 5;

const isControl = (t: EventTarget | null): boolean => t instanceof Element && t.closest("a,button,input,label,[role=dialog]") !== null;

/** A wheel with teeth sends steps of a hundred and more, one at a time; two fingers send a stream of small ones. */
const toothed = (e: WheelEvent): boolean => e.deltaMode !== 0 || (e.deltaX === 0 && Math.abs(e.deltaY) >= 100);

export function createMouse(root: HTMLElement, hooks: MouseHooks): Mouse {
  const state = noSteps();
  let mode: Mode = "surf";
  let dx = 0;
  let dy = 0;
  let drag: { id: number; x: number; y: number; far: number } | null = null;
  /** The pointer is ours; it was wanted (a click), and gives itself back when we say so. */
  let locked = false;
  let wanted = false;
  let mine = false;
  let wheelAt = -1e3;

  const here = (): boolean => mode === "foot" && hooks.playing();

  function take(): void {
    if (!root.requestPointerLock || document.pointerLockElement === root) return;
    try {
      // Refused for a second after Esc, and by some browsers always. Then it is dragged.
      const asked = root.requestPointerLock() as unknown as Promise<void> | undefined;
      asked?.catch?.(() => {});
    } catch {
      /* the same, from an older browser */
    }
  }
  function free(): void {
    drag = null;
    if (!locked) return;
    mine = true;
    document.exitPointerLock?.();
  }

  const changed = (): void => {
    const now = document.pointerLockElement === root;
    if (now === locked) return;
    locked = now;
    root.toggleAttribute?.("data-locked", now);
    if (now) {
      mine = false;
      wanted = true;
      drag = null;
      hooks.onUse();
      // It took so long that he is somewhere else by now.
      if (!here()) free();
    } else {
      const ours = mine;
      mine = false;
      if (!ours && hooks.playing()) hooks.onPause();
    }
  };

  const moved = (e: MouseEvent): void => {
    if (!locked) return;
    if (!here()) return free();
    // Some browsers say once in a while that it has leapt across the room.
    if (Math.abs(e.movementX) > 350 || Math.abs(e.movementY) > 350) return;
    dx += e.movementX * LOOK.mouse;
    dy -= e.movementY * LOOK.mouse;
  };

  const down = (e: PointerEvent): void => {
    if (e.pointerType !== "mouse" || locked || !here() || isControl(e.target) || e.button > 2) return;
    drag = { id: e.pointerId, x: e.clientX, y: e.clientY, far: 0 };
    hooks.onUse();
    try {
      root.setPointerCapture(e.pointerId);
    } catch {
      /* let go of already */
    }
  };
  const move = (e: PointerEvent): void => {
    if (drag?.id !== e.pointerId || locked) return;
    const x = e.clientX - drag.x;
    const y = e.clientY - drag.y;
    drag.x = e.clientX;
    drag.y = e.clientY;
    const was = drag.far;
    drag.far += Math.hypot(x, y);
    // The first few px may still be a click.
    if (was < DRAGGED) return;
    dx += x * LOOK.drag;
    dy -= y * LOOK.drag;
  };
  const up = (e: PointerEvent): void => {
    if (drag?.id !== e.pointerId) return;
    const click = drag.far < DRAGGED && e.type === "pointerup" && e.button === 0;
    drag = null;
    if (click && here()) take();
  };

  const wheel = (e: WheelEvent): void => {
    if (!here() || isControl(e.target)) return;
    // Two fingers sideways are "back" to a browser, and pinched they are its magnifying glass.
    e.preventDefault();
    const stream = e.timeStamp - wheelAt < 45;
    if (toothed(e) && !stream) return;
    wheelAt = e.timeStamp;
    // The page goes against the fingers, or with them, as each has set it: the view goes where the fingers go.
    const against = (e as WheelEvent & { webkitDirectionInvertedFromDevice?: boolean }).webkitDirectionInvertedFromDevice === false ? -1 : 1;
    const cap = (v: number): number => Math.max(-90, Math.min(90, v));
    dx -= cap(e.deltaX) * LOOK.wheel * against;
    dy += cap(e.deltaY) * LOOK.wheel * against;
    hooks.onUse();
  };

  root.addEventListener("pointerdown", down);
  root.addEventListener("pointermove", move);
  root.addEventListener("pointerup", up);
  root.addEventListener("pointercancel", up);
  root.addEventListener("lostpointercapture", up);
  root.addEventListener("wheel", wheel, { passive: false });
  document.addEventListener?.("pointerlockchange", changed);
  document.addEventListener?.("mousemove", moved);

  const rest = (): void => {
    drag = null;
    dx = dy = 0;
    letGo(state);
    // Whoever had it before the pause gets it back, if the browser lets us.
    if (wanted && !locked && here()) take();
  };

  return {
    state,
    step() {
      state.lookX = dx || (drag ? HELD : 0);
      state.lookY = dy;
      dx = dy = 0;
    },
    turn(m) {
      mode = m;
      drag = null;
      dx = dy = 0;
      if (m === "surf") free();
      else if (wanted && hooks.playing()) take();
    },
    free,
    rest,
    detach() {
      wanted = false;
      free();
      if (locked) root.toggleAttribute?.("data-locked", false);
      root.removeEventListener("pointerdown", down);
      root.removeEventListener("pointermove", move);
      root.removeEventListener("pointerup", up);
      root.removeEventListener("pointercancel", up);
      root.removeEventListener("lostpointercapture", up);
      root.removeEventListener("wheel", wheel);
      document.removeEventListener?.("pointerlockchange", changed);
      document.removeEventListener?.("mousemove", moved);
    },
  };
}
