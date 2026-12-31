/**
 * The few things that are drawn and not written: the icons in the corner,
 * and what a hint means by [Space] or [slide]. Thin lines, round ends, in
 * the colour of the words round them. All of it is text (SVG and kbd), so
 * the HUD can put it in with innerHTML and the panels can as well.
 */

const svg = (size: number, body: string, cls = "dy-icon"): string =>
  `<svg class="${cls}" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${body}</svg>`;

export const ICON = {
  pause: svg(24, `<path d="M9 6.5v11M15 6.5v11"/>`),
  map: svg(24, `<path d="M4 7.2 9.3 5l5.4 2.2L20 5v11.8L14.7 19l-5.4-2.2L4 19zM9.3 5v11.8M14.7 7.2V19"/>`),
  close: svg(24, `<path d="m6.5 6.5 11 11M17.5 6.5l-11 11"/>`),
  /** The map's own arrow: a board seen from above, more or less. */
  north: svg(24, `<path d="M12 21V4M8 8.4 12 4l4 4.4"/>`),
} as const;

const ARROW: Readonly<Record<string, string>> = {
  left: "M11.6 8H4.4M7.4 5 4.4 8l3 3",
  right: "M4.4 8h7.2M8.6 5l3 3-3 3",
  up: "M8 11.6V4.4M5 7.4l3-3 3 3",
  down: "M8 4.4v7.2M5 8.6l3 3 3-3",
};

/** What a thumb does. The round thing is the thumb. */
const THUMB: Readonly<Record<string, string>> = {
  slide: `<circle cx="20" cy="14" r="6" fill="currentColor" stroke="none"/><path d="M8 10.4 4.4 14 8 17.6M32 10.4l3.6 3.6-3.6 3.6"/>`,
  push: `<circle cx="20" cy="18.4" r="6" fill="currentColor" stroke="none"/><path d="M16.4 6.6 20 3l3.6 3.6"/>`,
  pull: `<circle cx="20" cy="9.6" r="6" fill="currentColor" stroke="none"/><path d="M16.4 21.4 20 25l3.6-3.6"/>`,
  lift: `<circle cx="20" cy="14" r="6" stroke-dasharray="2.2 3.1"/><path d="M20 3.4V1.6M29.2 8.7l1.6-.9M10.8 8.7l-1.6-.9"/>`,
  hold: `<circle cx="20" cy="14" r="5.4" fill="currentColor" stroke="none"/><path d="M20 3.4a10.6 10.6 0 1 1-9.2 5.3"/>`,
};

const WORDS: Readonly<Record<string, string>> = { left: "Left arrow", right: "Right arrow", up: "Up arrow", down: "Down arrow", stick: "Left stick" };

/** One key, button or gesture. `name` is what stands in the brackets. */
export function legend(name: string): string {
  if (ARROW[name]) return `<kbd class="dy-key" aria-label="${WORDS[name]}">${`<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ARROW[name]}"/></svg>`}</kbd>`;
  if (THUMB[name]) return `<svg class="dy-thumb" viewBox="0 0 40 28" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${THUMB[name]}</svg>`;
  if (name === "stick") return `<kbd class="dy-key" data-round aria-label="${WORDS.stick}"><i></i></kbd>`;
  const round = /^[ABXY]$/.test(name) ? " data-round" : "";
  return `<kbd class="dy-key"${round}>${name}</kbd>`;
}

/** The same, but A on a keyboard is a key and on a pad a button: the letters of the pad only are round. */
export function keyLegend(name: string, pad: boolean): string {
  return pad ? legend(name) : legend(name).replace(" data-round", "");
}

const escape = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

/** A line of copy with [this] in it, as HTML. A short line that is only keys and a few words never breaks inside them. */
export function spell(text: string, pad = false): string {
  return text
    .split(/(\[[^\]]+\])/)
    .map((part) => (/^\[.+\]$/.test(part) ? keyLegend(part.slice(1, -1), pad) : escape(part)))
    .join("");
}
