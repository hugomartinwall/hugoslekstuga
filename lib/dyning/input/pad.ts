/**
 * A gamepad, in the layout browsers call standard. It has no events worth
 * the name, so it is asked once a frame; what counts as a press is a button
 * that was up the last time.
 */
import type { Controls } from "../types";
import { padStick } from "./hands";

/** By their places in the standard layout. */
export const BUTTON = { A: 0, B: 1, Y: 3, LT: 6, RT: 7, VIEW: 8, MENU: 9, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 } as const;

const connected = (): Gamepad | null => {
  try {
    const all = navigator.getGamepads?.() ?? [];
    for (const p of all) if (p?.connected && p.axes.length >= 2 && p.buttons.length >= 10) return p;
  } catch {
    /* a frame that may not ask */
  }
  return null;
};

const value = (p: Gamepad, i: number): number => p.buttons[i]?.value ?? 0;
const isDown = (p: Gamepad, i: number): boolean => !!p.buttons[i]?.pressed || value(p, i) > 0.5;

/** Which buttons have gone down since it was last asked. */
export function createPresses(): { look(p: Gamepad | null): (i: number) => boolean } {
  let was: boolean[] | null = null;
  return {
    look(p) {
      const now = p ? p.buttons.map((_, i) => isDown(p, i)) : null;
      const before = was;
      was = now;
      // The first look only learns what is already held.
      return (i) => !!now?.[i] && before !== null && !before[i];
    },
  };
}

export type PadHooks = { onUse(): void; onPause(): void; onMap(): void; onBack(): void };

export type Pad = { readonly state: Controls; step(): void; rest(): void };

export function createPad(hooks: PadHooks): Pad {
  const state: Controls = { steer: 0, lean: 0, crouch: false };
  let presses = createPresses();
  const rest = (): void => {
    state.steer = state.lean = 0;
    state.crouch = false;
    // The press that closed a panel is still down: it is not a new one here.
    presses = createPresses();
  };
  return {
    state,
    step() {
      const p = connected();
      const fresh = presses.look(p);
      if (!p) {
        state.steer = state.lean = 0;
        state.crouch = false;
        return;
      }
      const s = padStick(p.axes[0], p.axes[1]);
      const side = (isDown(p, BUTTON.RIGHT) ? 1 : 0) - (isDown(p, BUTTON.LEFT) ? 1 : 0);
      const go = Math.max(value(p, BUTTON.RT), isDown(p, BUTTON.UP) ? 1 : 0);
      const slow = Math.max(value(p, BUTTON.LT), isDown(p, BUTTON.B) || isDown(p, BUTTON.DOWN) ? 1 : 0);
      state.steer = side || s.steer;
      state.lean = slow > 0.08 ? -slow : go > 0.08 ? go : s.lean;
      state.crouch = isDown(p, BUTTON.A);
      if (state.steer !== 0 || state.lean !== 0 || state.crouch) hooks.onUse();
      if (fresh(BUTTON.MENU)) hooks.onPause();
      else if (fresh(BUTTON.VIEW)) hooks.onMap();
      else if (fresh(BUTTON.Y)) hooks.onBack();
    },
    rest,
  };
}

/** The same pad in front of a panel: up, down and across walk the controls, A presses, B and Menu go back. Returns how to stop. */
export function watchPad(hooks: { onMove(dx: -1 | 0 | 1, dy: -1 | 0 | 1): void; onPress(): void; onBack(): void; onMap?(): void }): () => void {
  const presses = createPresses();
  let id = 0;
  let again = 0;
  const tick = (now: number): void => {
    id = requestAnimationFrame(tick);
    const p = connected();
    const fresh = presses.look(p);
    if (!p) return;
    if (fresh(BUTTON.A)) return hooks.onPress();
    if (fresh(BUTTON.B) || fresh(BUTTON.MENU)) return hooks.onBack();
    if (fresh(BUTTON.VIEW) && hooks.onMap) return hooks.onMap();
    const x = (isDown(p, BUTTON.RIGHT) || p.axes[0] > 0.6 ? 1 : 0) - (isDown(p, BUTTON.LEFT) || p.axes[0] < -0.6 ? 1 : 0);
    const y = (isDown(p, BUTTON.DOWN) || p.axes[1] > 0.6 ? 1 : 0) - (isDown(p, BUTTON.UP) || p.axes[1] < -0.6 ? 1 : 0);
    if (x === 0 && y === 0) again = 0;
    else if (now >= again) {
      // Held, it goes on: a pause first, then a steady walk.
      again = now + (again === 0 ? 380 : 130);
      hooks.onMove(x as -1 | 0 | 1, y as -1 | 0 | 1);
    }
  };
  id = requestAnimationFrame(tick);
  return () => cancelAnimationFrame(id);
}
