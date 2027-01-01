/**
 * What to press, and how it is drawn: the names of the keys for each thing
 * one can do and each pair of hands, and the small drawings on the thumbs'
 * keys, so that a hint shows the very key it means.
 *
 * Text only (SVG), in the colour of the words round it, with the thin
 * lines and round ends of ui/glyphs.ts.
 */
import type { HandsKind } from "./controls";

/** Everything there is a key for on foot. At sea see copy.ts, LEGEND. */
export type DeedName = "walk" | "run" | "jump" | "down" | "act" | "board" | "look" | "back" | "again" | "map" | "pause" | "sound";

/**
 * The names of the keys, as they stand on them. For a keyboard and a pad
 * they are words for a key cap (ui/glyphs.ts, keyLegend); for thumbs they
 * are names of the drawings below. "mouse", "stick" and "rstick" are
 * drawings too. C is the one that is told for "down": Ctrl does it as
 * well, but nobody should be taught to hold Ctrl beside W.
 */
export const KEY_NAMES: Readonly<Record<HandsKind, Readonly<Partial<Record<DeedName, readonly string[]>>>>> = {
  keys: { walk: ["W", "A", "S", "D"], run: ["Shift"], jump: ["Space"], down: ["C"], act: ["E"], board: ["B"], look: ["mouse"], back: ["R"], again: ["R"], map: ["M"], pause: ["Esc"], sound: ["N"] },
  touch: { walk: ["walk"], run: ["run"], jump: ["jump"], down: ["duck"], act: ["act"], board: ["board"], look: ["look"], again: ["again"] },
  pad: { walk: ["stick"], run: ["RB"], jump: ["A"], down: ["B"], act: ["X"], board: ["Y"], look: ["rstick"], again: ["R3"], map: ["View"], pause: ["Menu"] },
};

/** The first key for it, with the brackets that copy.ts writes it in: `Hold ${key("run", "keys")} to run`. */
export const keyFor = (deed: DeedName, hands: HandsKind): string => `[${KEY_NAMES[hands][deed]?.[0] ?? ""}]`;

/** On a square of 32, lines of 1.9. A filled round thing is a head, or a thumb. */
const DRAWN: Readonly<Record<string, string>> = {
  /** Off the ground: both arms up, his knees after them, and the way he goes. */
  jump: `<circle cx="21" cy="5.4" r="2.9" fill="currentColor" stroke="none"/><path d="M19.4 10.4 16.6 17M19.4 10.4 24.6 11.6 28 7.8M19.4 10.4 14.4 9 12 4.8M16.6 17 22.6 17.6 21.4 23.2M16.6 17 13.4 21.6 8.6 21"/><path d="M8.6 28.8h15" opacity=".6"/><path d="M3.2 12.4 6.2 9.4 9.2 12.4M3.2 17.2 6.2 14.2 9.2 17.2" opacity=".8"/>`,
  /** Down on his haunches, and the way he went. */
  duck: `<circle cx="21.4" cy="11.6" r="2.9" fill="currentColor" stroke="none"/><path d="M18.4 15.6C15.4 16.4 12.6 18.4 11 21.4L20 21 17.4 26.6H21.6M18.4 15.6 21.6 18.8 27 17.8"/><path d="M5.2 28.8h21.6" opacity=".6"/><path d="M4.4 8.6 7.8 12 11.2 8.6M4.4 14 7.8 17.4 11.2 14" opacity=".8"/>`,
  /** A hand's forefinger, on something. */
  act: `<path d="M13.2 17.8V7.9a2.1 2.1 0 0 1 4.2 0v7.2l5.5 1.2a3 3 0 0 1 2.3 3.4l-.7 4a4.6 4.6 0 0 1-4.5 3.8h-3.4a4.6 4.6 0 0 1-3.7-1.9l-4.3-5.8a1.9 1.9 0 0 1 2.8-2.5z"/><path d="M9.4 9.4a6 6 0 0 1 11.8 0" opacity=".55"/>`,
  /** Nose up, its stringer down the middle. */
  board: `<g transform="rotate(40 16 16)"><path d="M16 .4c4.2 4.3 6 9.4 6 15 0 5.9-1.6 10.7-3.3 14.3a2 2 0 0 1-1.8 1.1h-1.8a2 2 0 0 1-1.8-1.1C11.6 26.1 10 21.3 10 15.4 10 9.8 11.8 4.7 16 .4z" fill="currentColor" fill-opacity=".2"/><path d="M16 6v20.6" opacity=".7"/></g>`,
  /** A thumb on its stick, and the ways it can go. */
  walk: `<circle cx="16" cy="16" r="5" fill="currentColor" stroke="none"/><path d="M12.8 6.2 16 3l3.2 3.2M12.8 25.8 16 29l3.2-3.2M6.2 12.8 3 16l3.2 3.2M25.8 12.8 29 16l-3.2 3.2"/>`,
  /** The same thumb, past the rim. */
  run: `<path d="M23.9 20.6A10.5 10.5 0 1 1 23.9 11.4" transform="rotate(-90 16 16)" opacity=".55"/><circle cx="16" cy="6.8" r="4.6" fill="currentColor" stroke="none"/><path d="M16 21.5v-5M13.6 18.6l2.4-2.4 2.4 2.4"/>`,
  /** A thumb that goes across, and the view with it. */
  look: `<circle cx="16" cy="19.5" r="4.8" fill="currentColor" stroke="none"/><path d="M4.6 12.4C11.2 5.4 20.8 5.4 27.4 12.4M4.2 7.2l.4 5.2 5.2-.4M27.8 7.2l-.4 5.2-5.2-.4"/>`,
  /** All the way round, back to the flag. */
  again: `<path d="M7.5 11.6a10.5 10.5 0 1 1 0 8.8"/><path d="M5.9 6.3 7.5 11.6 12.6 9.4"/><path d="M14.4 21.4V10.8"/><path d="M14.4 10.8 21.2 13.4 14.4 16z" fill="currentColor" stroke-width="1.2"/>`,
  mouse: `<rect x="9" y="4.5" width="14" height="23" rx="7"/><path d="M16 9.5v4.2"/><path d="M5.4 13 2.8 16l2.6 3M26.6 13l2.6 3-2.6 3" opacity=".7"/>`,
};
/** On the thumb's own key "down" is what it is called; in a hint that word is an arrow key. */
const NAMED: Readonly<Record<string, string>> = { down: "duck" };

export const isMark = (name: string): boolean => name in DRAWN || name in NAMED;

/** One of the drawings, as SVG. `cls` is for whoever lays it out. */
export function mark(name: string, cls = "dy-tap-mark"): string {
  return `<svg class="${cls}" viewBox="0 0 32 32" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${DRAWN[NAMED[name] ?? name] ?? ""}</svg>`;
}
