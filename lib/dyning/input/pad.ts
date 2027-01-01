/**
 * A gamepad, in the layout browsers call standard. It has no events worth
 * the name, so it is asked once a frame; what counts as a press is a button
 * that was up the last time.
 */
import type { Back, Hands, Mode } from "../types";
import { letGo, noHands, padLook, padStick, padStroll } from "./hands";

/** By their places in the standard layout. */
export const BUTTON = { A: 0, B: 1, X: 2, Y: 3, LB: 4, RB: 5, LT: 6, RT: 7, VIEW: 8, MENU: 9, L3: 10, R3: 11, UP: 12, DOWN: 13, LEFT: 14, RIGHT: 15 } as const;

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

export type PadHooks = { onUse(): void; onPause(): void; onMap(): void; onBack(way?: Back): void };

export type Pad = {
  readonly state: Hands;
  step(dt?: number): void;
  /** He is on his board now, or on his feet. `first`: from the start, and what is held is held. */
  turn(mode: Mode, first?: boolean): void;
  rest(): void;
};

/** A stick that was held over when he changed lives counts again once it has been this near its middle. */
const BACK = 0.35;
/** The right stick is pressed in with this much of it, at the most, to the side: a thumb in a hurry leans on it while it looks round, and does not mean it. */
const MEANT = 0.5;

export function createPad(hooks: PadHooks): Pad {
  const state = noHands();
  const { surf, foot } = state;
  let mode: Mode = "surf";
  let presses = createPresses();
  /** Down since before he changed lives: not heard until they have been up. */
  let spent: number[] = [];
  let stale = false;
  /** How long the right stick has been all the way over, s. */
  let full = 0;
  /** The left stick was pressed in: he runs until he stops. */
  let dash = false;
  const none = (): void => {
    surf.steer = surf.lean = 0;
    surf.crouch = false;
    letGo(foot);
  };
  const rest = (): void => {
    none();
    full = 0;
    dash = false;
    spent = [];
    stale = false;
    // The press that closed a panel is still down: it is not a new one here.
    presses = createPresses();
  };
  return {
    state,
    turn(m, first) {
      mode = m;
      if (first) return;
      const p = connected();
      spent = p ? p.buttons.map((_, i) => i).filter((i) => isDown(p, i)) : [];
      stale = !!p && Math.hypot(p.axes[0], p.axes[1]) > BACK;
      full = 0;
      dash = false;
      none();
    },
    step(dt = 1 / 60) {
      const p = connected();
      const fresh = presses.look(p);
      none();
      if (!p) return;
      if (spent.length) spent = spent.filter((i) => isDown(p, i));
      if (stale && Math.hypot(p.axes[0], p.axes[1]) < BACK) stale = false;
      const on = (i: number): boolean => isDown(p, i) && !spent.includes(i);
      const much = (i: number): number => (spent.includes(i) ? 0 : value(p, i));
      const lx = stale ? 0 : p.axes[0];
      const ly = stale ? 0 : p.axes[1];
      const across = (on(BUTTON.RIGHT) ? 1 : 0) - (on(BUTTON.LEFT) ? 1 : 0);
      foot.act = on(BUTTON.X);
      if (mode === "surf") {
        const s = padStick(lx, ly);
        const go = Math.max(much(BUTTON.RT), on(BUTTON.UP) ? 1 : 0);
        const slow = Math.max(much(BUTTON.LT), on(BUTTON.B) || on(BUTTON.DOWN) ? 1 : 0);
        surf.steer = across || s.steer;
        surf.lean = slow > 0.08 ? -slow : go > 0.08 ? go : s.lean;
        surf.crouch = on(BUTTON.A);
      } else {
        const s = padStroll(lx, ly);
        const along = (on(BUTTON.UP) ? 1 : 0) - (on(BUTTON.DOWN) ? 1 : 0);
        const k = across && along ? Math.SQRT1_2 : 1;
        foot.x = across || along ? across * k : s.x;
        foot.y = across || along ? along * k : s.y;
        const rx = p.axes[2] ?? 0;
        const ry = p.axes[3] ?? 0;
        full = Math.hypot(rx, ry) > 0.94 ? full + dt : 0;
        const l = padLook(rx, ry, full);
        foot.lookX = l.yaw * dt;
        foot.lookY = l.pitch * dt;
        if (fresh(BUTTON.L3)) dash = !dash;
        if (!foot.x && !foot.y) dash = false;
        foot.run = dash || on(BUTTON.RB) || on(BUTTON.LB) || much(BUTTON.RT) > 0.4;
        foot.jump = on(BUTTON.A);
        foot.down = on(BUTTON.B);
        foot.board = on(BUTTON.Y);
      }
      if (surf.steer || surf.lean || surf.crouch || foot.x || foot.y || foot.lookX || foot.lookY || foot.jump || foot.down || foot.act || foot.board) hooks.onUse();
      if (fresh(BUTTON.MENU)) hooks.onPause();
      else if (fresh(BUTTON.VIEW)) hooks.onMap();
      // Up on dry land this one is the board's, and the stick that looks is pressed in instead. That one is for a route once more at sea as well, when he has fallen in.
      else if (mode === "surf" && fresh(BUTTON.Y) && !spent.includes(BUTTON.Y)) hooks.onBack("line-up");
      else if (fresh(BUTTON.R3) && !spent.includes(BUTTON.R3) && Math.hypot(p.axes[2] ?? 0, p.axes[3] ?? 0) < MEANT) hooks.onBack(mode === "surf" ? "flag" : undefined);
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
