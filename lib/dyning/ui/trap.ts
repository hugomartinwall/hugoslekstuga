/**
 * A panel that has the page to itself: the focus goes into it, stays in it
 * and goes back when it closes, and Escape means back. Small, because the
 * panels here are few and nothing opens on top of them.
 */
import { watchPad } from "../input/pad";

const STOPS = "a[href],button:not([disabled]),input:not([disabled]),select,textarea,[tabindex]:not([tabindex='-1'])";

/** What Tab stops at, in order. A group of radios is one stop: the one that is chosen. */
export function stops(panel: HTMLElement): HTMLElement[] {
  return [...panel.querySelectorAll<HTMLElement>(STOPS)].filter((el) => {
    if (el.closest("[inert],[hidden]") || el.getClientRects().length === 0) return false;
    if (!(el instanceof HTMLInputElement) || el.type !== "radio" || el.checked) return true;
    return panel.querySelector(`input[type=radio][name="${CSS.escape(el.name)}"]:checked`) === null;
  });
}

export type TrapOptions = {
  onClose(): void;
  /** Other keys the panel answers to, by letter: the key that opened it should close it. */
  keys?: Readonly<Record<string, () => void>>;
  /** Where the focus starts; the panel itself when nothing is said. */
  first?: () => HTMLElement | null;
};

export function trap(panel: HTMLElement, opts: TrapOptions): () => void {
  const start = opts.first?.() ?? panel;
  start.focus({ preventScroll: true });

  const keydown = (e: KeyboardEvent): void => {
    if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      opts.onClose();
      return;
    }
    if (e.key === "Tab") {
      // Inside the row the browser knows the way; only the ends are joined, and a start from nowhere.
      const all = stops(panel);
      const at = all.indexOf(document.activeElement as HTMLElement);
      if (e.shiftKey ? at <= 0 : at < 0 || at === all.length - 1) {
        e.preventDefault();
        all[e.shiftKey ? all.length - 1 : 0]?.focus();
      }
      return;
    }
    if (e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
    const f = opts.keys?.[e.key.toLowerCase()];
    if (!f) return;
    e.preventDefault();
    e.stopPropagation();
    f();
  };
  panel.addEventListener("keydown", keydown);

  // A click on the empty part of a panel takes the focus out of it; the keys have to go on being heard.
  const lost = (e: FocusEvent): void => {
    if (!panel.isConnected || (e.relatedTarget instanceof Node && panel.contains(e.relatedTarget))) return;
    if (e.relatedTarget === null) queueMicrotask(() => panel.isConnected && !panel.contains(document.activeElement) && document.activeElement === document.body && panel.focus({ preventScroll: true }));
  };
  panel.addEventListener("focusout", lost);

  const stopPad = watchPad({
    onMove(dx, dy) {
      const now = document.activeElement;
      if (now instanceof HTMLInputElement && dx !== 0) {
        // The slider and the choices already know what an arrow key does; a script has to do it for them.
        if (now.type === "range") {
          if (dx > 0) now.stepUp(4);
          else now.stepDown(4);
          now.dispatchEvent(new Event("input", { bubbles: true }));
        } else if (now.type === "radio") {
          const all = [...panel.querySelectorAll<HTMLInputElement>(`input[type=radio][name="${CSS.escape(now.name)}"]`)];
          const next = all[all.indexOf(now) + dx];
          next?.click();
          next?.focus();
        }
        return;
      }
      const all = stops(panel);
      const at = all.indexOf(now as HTMLElement);
      const next = all[Math.max(0, Math.min(all.length - 1, at + (dy || dx)))];
      next?.focus();
      next?.scrollIntoView({ block: "nearest" });
    },
    onPress() {
      const now = document.activeElement;
      if (now instanceof HTMLElement && panel.contains(now) && now !== panel) now.click();
    },
    onBack: opts.onClose,
    onMap: opts.keys?.m,
  });

  return () => {
    panel.removeEventListener("keydown", keydown);
    panel.removeEventListener("focusout", lost);
    stopPad();
  };
}
