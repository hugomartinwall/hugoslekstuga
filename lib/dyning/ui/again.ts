/**
 * A picture that comes back. A phone takes the graphics away from a page
 * nobody looks at (a message is answered, the phone is locked), and may
 * never give them back to the canvas it took them from. What ui/ draws is
 * worked out from numbers that are still here, so it is made again, on a
 * canvas of its own in the same place, once somebody looks.
 *
 *   const kept = keep(canvas, make, changed);
 *   kept.is         what `make` has made of the canvas there is now; null while there is none
 *   kept.canvas     the one that stands in the page now
 *   kept.destroy()
 *
 * `changed` is told both times: with null when it has gone, and with the
 * new one when it is back.
 */
export type Kept<T> = { readonly canvas: HTMLCanvasElement; readonly is: T | null; destroy(): void };

/** The game makes its own again 0.9 s after somebody looks (game.ts), and that is the one they are waiting for: these come after it, ms. */
export const AFTER = 2400;
/** As often as this in one visit, and then the machine means it. */
export const TRIES = 6;

export function keep<T extends { destroy(): void }>(first: HTMLCanvasElement, make: (canvas: HTMLCanvasElement) => T | null, changed: (is: T | null) => void): Kept<T> {
  let canvas = first;
  let timer = 0;
  let tries = 0;
  let over = false;
  const attempt = (): T | null => {
    try {
      return make(canvas);
    } catch {
      // A card that is being taken away answers nonsense in the middle of a sentence.
      return null;
    }
  };
  const later = (): void => {
    window.clearTimeout(timer);
    timer = window.setTimeout(again, AFTER);
  };
  const lost = (e: Event): void => {
    e.preventDefault();
    if (over || e.target !== canvas) return;
    is = null;
    changed(null);
    later();
  };
  const seen = (): void => {
    if (!document.hidden && !is && !over) later();
  };
  function again(): void {
    // Made behind somebody's back it would be taken away again: `seen` comes back to it.
    if (over || is || document.hidden || tries >= TRIES) return;
    tries++;
    const fresh = canvas.cloneNode(false) as HTMLCanvasElement;
    canvas.removeEventListener("webglcontextlost", lost);
    canvas.replaceWith(fresh);
    canvas = fresh;
    canvas.addEventListener("webglcontextlost", lost);
    is = attempt();
    if (is) changed(is);
  }
  let is = attempt();
  canvas.addEventListener("webglcontextlost", lost);
  document.addEventListener("visibilitychange", seen);
  return {
    get canvas() {
      return canvas;
    },
    get is() {
      return is;
    },
    destroy() {
      over = true;
      window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", seen);
      canvas.removeEventListener("webglcontextlost", lost);
      is?.destroy();
      is = null;
    },
  };
}
