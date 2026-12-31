import { boardOf } from "../content/boards";
import { isMark, mark } from "../input/marks";
import type { BoardId } from "../types";

/**
 * The few things that are drawn and not written: the icons in the corner,
 * a coin, a hand, a board, and what a hint means by [Space] or [slide]. Thin lines, round ends, in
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

/**
 * Thumb and little finger out, the three between them folded: seen from the
 * back, as somebody across the water sees it. The thumb lies low and to the
 * side and the little finger stands up: the other way it is a cow.
 */
export const SHAKA = `<svg class="dy-shaka" viewBox="0 0 24 24" aria-hidden="true" focusable="false"><g fill="none" stroke="currentColor" stroke-linecap="round"><path stroke-width="3.6" d="M8.6 17.2 2.6 12.9"/><path stroke-width="3" d="M17 12 20.7 3.1"/><path stroke-width="2.6" d="M9.1 12.6V10M12 12.4V9.2M14.9 12.4V9.700"/></g><path fill="currentColor" d="M7.700 12.200H18.200c.3 3.100-.2 5.300-1.700 7L16.200 23.200H9.500L9.200 20C7.700 18.200 7.200 15.300 7.700 12.200z"/></svg>`;

/** A krona, more or less: struck gold with a wave on it. */
export const COIN = `<svg viewBox="0 0 28 28" aria-hidden="true" focusable="false"><circle cx="14" cy="14" r="13" fill="#e2972c"/><circle cx="14" cy="13.3" r="12.3" fill="#ffd77f"/><circle cx="14" cy="13.6" r="9.7" fill="#f4b248"/><path d="M6.6 16.400c3.2 0 3.700-5.100 7.400-5.100 2.900 0 3.500 2.800 1.500 3.600M14 16.800c2.500 0 3.500-2.200 6-2.200" fill="none" stroke="#a65f12" stroke-width="1.9" stroke-linecap="round"/><path d="M5.200 9.600A9.900 9.900 0 0 1 13 3.600" fill="none" stroke="#fff4d6" stroke-width="1.5" stroke-linecap="round" opacity=".85"/></svg>`;

/**
 * What is painted on each of the nine, as much of it as is left from across
 * a street: `y(k)` is a share of its length from the nose, `a` half its
 * width, `x` its middle. The prints themselves are in the boards' own model.
 */
type Paint = (at: { y(k: number): number; a: number; x: number }) => string;
const bar = (y: (k: number) => number, from: number, to: number, fill: string): string => `<path d="M0 ${y(from).toFixed(1)}H36V${y(to).toFixed(1)}H0z" fill="${fill}"/>`;
const PAINT: Readonly<Record<BoardId, { deck: string; art: Paint }>> = {
  gamla: { deck: "#efe0b9", art: ({ y, x }) => `${bar(y, 0.36, 0.49, "#e08a5c")}${bar(y, 0.66, 1, "#2d6f80")}${bar(y, 0.72, 0.78, "#8fb8a8")}<path d="M${x - 5} ${y(0.55).toFixed(1)}l5 3 M${x + 1} ${y(0.2).toFixed(1)}l4-2" stroke="#fffaf0" stroke-width="2.4"/>` },
  bordet: {
    deck: "#f6e8da",
    art: ({ y, x }) => {
      const rows = Array.from({ length: 12 }, (_, i) => `M0 ${y(0.04 + i * 0.083).toFixed(1)}H36`).join("");
      return `<path d="${rows}" stroke="#d8553f" stroke-width="3.4" opacity=".62"/><path d="M${x - 9} 0V130M${x} 0V130M${x + 9} 0V130" stroke="#d8553f" stroke-width="3.4" opacity=".62"/><circle cx="${x}" cy="${y(0.24).toFixed(1)}" r="5" fill="#fff6e6"/><circle cx="${x}" cy="${y(0.24).toFixed(1)}" r="2.6" fill="#3a8fae"/>`;
    },
  },
  sillen: { deck: "#3a8aa3", art: ({ y, x, a }) => `<path d="M0 ${y(0).toFixed(1)}H${x}V${y(1).toFixed(1)}H0z" fill="#1f536b" opacity=".55"/><path d="M${x} ${y(0.12).toFixed(1)}V${y(0.86).toFixed(1)}" stroke="#dff3f2" stroke-width="2" stroke-dasharray="0.1 4.4" stroke-linecap="round"/><circle cx="${x - a * 0.34}" cy="${y(0.13).toFixed(1)}" r="1.8" fill="#fff6e6"/>` },
  potatisen: { deck: "#e6b54b", art: ({ y, x }) => `<path d="M${x - 9} ${y(0.2).toFixed(1)}H${x + 9}" stroke="#7a4a20" stroke-width="1.6"/><circle cx="${x - 4.6}" cy="${y(0.21).toFixed(1)}" r="3.9" fill="#1f8f8b" stroke="#fff6e6" stroke-width="1"/><circle cx="${x + 4.6}" cy="${y(0.21).toFixed(1)}" r="3.9" fill="#1f8f8b" stroke="#fff6e6" stroke-width="1"/><path d="M${x - 4} ${y(0.33).toFixed(1)}q4 3.4 8 0" stroke="#7a4a20" stroke-width="1.6"/><circle cx="${x + 5}" cy="${y(0.62).toFixed(1)}" r="1.4" fill="#a8772c"/><circle cx="${x - 4}" cy="${y(0.76).toFixed(1)}" r="1.7" fill="#a8772c"/>` },
  lagom: { deck: "#f3f4ec", art: ({ y }) => `${bar(y, 0.52, 1, "#35b3b3")}${bar(y, 0.49, 0.505, "#35b3b3")}<path d="M0 ${y(0.66).toFixed(1)}H36M0 ${y(0.76).toFixed(1)}H36M0 ${y(0.86).toFixed(1)}H36M13 ${y(0.56).toFixed(1)}V130M23 ${y(0.56).toFixed(1)}V130" stroke="#f3f4ec" stroke-width="1" opacity=".8"/>` },
  tvillingarna: { deck: "#f39a3f", art: ({ y, x }) => `${bar(y, 0, 0.2, "#e4583a")}<circle cx="${x + 1}" cy="${y(0.42).toFixed(1)}" r="5" fill="#ffd96b"/><path d="M0 ${y(0.74).toFixed(1)}Q${x} ${y(0.5).toFixed(1)} 36 ${y(0.44).toFixed(1)}V130H0z" fill="#2e66b8"/><path d="M0 ${y(0.88).toFixed(1)}Q${x} ${y(0.68).toFixed(1)} 36 ${y(0.62).toFixed(1)}V130H0z" fill="#1d3f7e"/>` },
  blixten: { deck: "#2b3482", art: ({ y, x }) => `<path d="M${x + 3} ${y(0.1).toFixed(1)}L${x - 4} ${y(0.4).toFixed(1)}L${x + 2} ${y(0.38).toFixed(1)}L${x - 3} ${y(0.68).toFixed(1)}" stroke="#a9d8ff" stroke-width="2" stroke-linejoin="round"/>${bar(y, 0.82, 0.9, "#f3d23f")}` },
  mormors: {
    deck: "#c42f46",
    art: ({ y, x }) =>
      `<path d="M${x} 0V130" stroke="#fbeee0" stroke-width="7"/>${[0.18, 0.32, 0.46, 0.6, 0.74].map((k, i) => `<circle cx="${x + (i % 2 ? 1.4 : -1.4)}" cy="${y(k).toFixed(1)}" r="1.9" fill="${["#c42f46", "#e9a13a", "#2d7d86"][i % 3]}"/>`).join("")}`,
  },
  guldfisken: { deck: "#f0a432", art: ({ y, x, a }) => `${[0.34, 0.44, 0.54, 0.64, 0.74].map((k) => `<path d="M${x - a} ${y(k).toFixed(1)}q${(a / 2).toFixed(1)} 5 ${a.toFixed(1)} 0q${(a / 2).toFixed(1)} 5 ${a.toFixed(1)} 0" stroke="#c76a1c" stroke-width="1.2"/>`).join("")}<circle cx="${x - 3.4}" cy="${y(0.17).toFixed(1)}" r="2.2" fill="#fff6e6"/><circle cx="${x + 3.4}" cy="${y(0.17).toFixed(1)}" r="2.2" fill="#fff6e6"/><path d="M${x + a * 0.3} 0V130" stroke="#fff3c4" stroke-width="2" opacity=".6"/>` },
};

/**
 * A board on its tail, to scale with the others: 40 px a metre, its nose up.
 * `box` is how tall a drawing it stands in, in metres.
 */
export function boardDrawing(id: BoardId, box = 2.95): string {
  const { size } = boardOf(id);
  const { deck, art } = PAINT[id];
  const s = 40;
  const a = (size.wide * s * 1.1) / 2;
  const h = size.long * s;
  const W = 36;
  const H = box * s;
  const x = W / 2;
  const top = H - h;
  const y = (k: number): number => top + h * k;
  // How blunt the nose is and how broad the tail: the short ones are round, the long ones come to a point.
  const nose = { gamla: 0.4, bordet: 0.86, sillen: 0.56, potatisen: 0.96, lagom: 0.36, tvillingarna: 0.5, blixten: 0.34, mormors: 0.2, guldfisken: 0.44 }[id];
  const tail = { gamla: 0.5, bordet: 0.62, sillen: 0.62, potatisen: 0.8, lagom: 0.56, tvillingarna: 0.62, blixten: 0.5, mormors: 0.2, guldfisken: 0.6 }[id];
  const cut = id === "sillen" || id === "tvillingarna" || id === "guldfisken";
  const n = (v: number): string => v.toFixed(1);
  const wide = y(id === "mormors" ? 0.47 : 0.44);
  const side = (q: 1 | -1): string => `C${n(x + q * a * nose)} ${n(top)} ${n(x + q * a)} ${n(y(0.17))} ${n(x + q * a)} ${n(wide)}C${n(x + q * a)} ${n(y(0.72))} ${n(x + q * a * (tail + 0.16))} ${n(y(0.88))} ${n(x + q * a * tail)} ${n(H - 3)}`;
  const back = (q: 1 | -1): string => `C${n(x + q * a * (tail + 0.16))} ${n(y(0.88))} ${n(x + q * a)} ${n(y(0.72))} ${n(x + q * a)} ${n(wide)}C${n(x + q * a)} ${n(y(0.17))} ${n(x + q * a * nose)} ${n(top)} ${n(x)} ${n(top)}`;
  const end = cut ? `L${n(x + a * tail * 0.7)} ${n(H)}L${n(x)} ${n(H - 6)}L${n(x - a * tail * 0.7)} ${n(H)}L${n(x - a * tail)} ${n(H - 3)}` : `Q${n(x + a * tail * 0.7)} ${n(H)} ${n(x)} ${n(H)}Q${n(x - a * tail * 0.7)} ${n(H)} ${n(x - a * tail)} ${n(H - 3)}`;
  const d = `M${n(x)} ${n(top)}${side(1)}${end}${back(-1)}z`;
  // The nose is the top of the box less what the longest of them needs: they all stand on the same floor.
  return `<svg class="dy-plank" viewBox="0 0 ${W} ${n(H)}" width="${W}" height="${n(H)}" fill="none" aria-hidden="true" focusable="false"><clipPath id="dy-plank-${id}"><path d="${d}"/></clipPath><path d="${d}" fill="${deck}"/><g clip-path="url(#dy-plank-${id})">${art({ y, a, x })}<path d="M${n(x + a * 0.7)} ${n(top)}V${n(H)}" stroke="#06262e" stroke-width="${n(a * 0.6)}" opacity=".12"/></g><path d="${d}" stroke="#fff8ec" stroke-opacity=".55" stroke-width=".9"/></svg>`;
}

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

const WORDS: Readonly<Record<string, string>> = { left: "Left arrow", right: "Right arrow", up: "Up arrow", down: "Down arrow", stick: "Left stick", rstick: "Right stick" };

/** One key, button or gesture. `name` is what stands in the brackets. */
export function legend(name: string): string {
  if (ARROW[name]) return `<kbd class="dy-key" aria-label="${WORDS[name]}">${`<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${ARROW[name]}"/></svg>`}</kbd>`;
  if (THUMB[name]) return `<svg class="dy-thumb" viewBox="0 0 40 28" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${THUMB[name]}</svg>`;
  if (name === "stick") return `<kbd class="dy-key" data-round aria-label="${WORDS.stick}"><i></i></kbd>`;
  if (name === "rstick") return `<kbd class="dy-key" data-round aria-label="${WORDS.rstick}"><i data-of="R"></i></kbd>`;
  if (isMark(name)) return mark(name, "dy-thumb dy-thumb-key");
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
