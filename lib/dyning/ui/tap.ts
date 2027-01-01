/**
 * A press on something that lies on the glass while it is played.
 *
 * With the other thumb on its stick a phone sends no click: a click is for
 * a finger that is alone. So a finger that comes down here and goes up
 * again is the press. A mouse, the keyboard and a voice still click, and a
 * click that follows a finger all the same finds the press made, also where
 * the press took away what lay there and the click falls on what is beneath.
 */

/** So far beside it a thumb still means it, px. */
const BESIDE = 12;
/** So long after a finger a click is still that finger's, ms. */
const ECHO = 700;
/** And so long after it another finger is the second of two quick taps, ms: what the first has brought is under it now, or what was beneath, and it meant neither. A slow page hears of it late, but it says when it was. */
const TWICE = 400;
/** When a finger last pressed something, whatever it was. */
let last = -Infinity;

/** Gives back what lets go of it. */
export function onTap(el: HTMLElement, act: () => void): () => void {
  let finger: number | null = null;
  const down = (e: PointerEvent): void => {
    if (e.pointerType !== "mouse" && e.timeStamp - last > TWICE) finger = e.pointerId;
  };
  const up = (e: PointerEvent): void => {
    if (e.pointerId !== finger) return;
    finger = null;
    const { left, top, right, bottom } = el.getBoundingClientRect();
    if (e.type !== "pointerup" || e.clientX < left - BESIDE || e.clientX > right + BESIDE || e.clientY < top - BESIDE || e.clientY > bottom + BESIDE) return;
    last = e.timeStamp;
    act();
  };
  const click = (e: MouseEvent): void => {
    if (e.timeStamp - last > ECHO) act();
  };
  el.addEventListener("pointerdown", down);
  el.addEventListener("pointerup", up);
  el.addEventListener("pointercancel", up);
  el.addEventListener("click", click);
  return () => {
    el.removeEventListener("pointerdown", down);
    el.removeEventListener("pointerup", up);
    el.removeEventListener("pointercancel", up);
    el.removeEventListener("click", click);
  };
}
