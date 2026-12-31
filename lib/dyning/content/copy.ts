/**
 * Every word the player reads. The site's voice: dry, warm, short, a small
 * wink, and nothing shouted. English, with the Swedish names left alone.
 * The owner has the last say on each of them.
 *
 * What a thing is called lives here; where it is lives in breaks.ts and
 * places.ts. test/dyning/input.test.ts reads this file for exclamation
 * marks and for dashes that ought to have been full stops.
 */
import type { BreakId, DyningView, RideResult, TrickName } from "../types";

/** One word. Where there is no room for it on one line it breaks between these two (ui/door.tsx). */
export const TITLE_PARTS = ["Surfer", "dude"] as const;
export const TITLE = TITLE_PARTS.join("");
export const TAGLINE = "Big waves. Warm water. Nowhere to be.";

/** The root's label for a screen reader: what this is and how to play it, in a breath. */
export const ROOT_LABEL =
  "Surferdude, a surfing game. You stand on a board off a small island, and the waves come from the south. Left and right turn, up goes faster, down slows, Space crouches and springs. M opens the map, R takes you back to the line-up, Escape pauses.";

// ---------------------------------------------------------------- the front door

/** What is being done meanwhile, in order. Each has its share of the water. */
export const LOADING: readonly string[] = ["Filling the sea", "Warming it up", "Planting palms", "Waking the birds", "Waxing the board"];
/** For a screen reader. */
export const LOADING_LABEL = "Loading Surferdude";
export const READY = "Tap or press any key";

/** When there is nothing to play. `noWebgl` is the browser's doing, `broken` is ours or the network's, `lost` is the graphics card's. */
export const FAILED = {
  title: "No waves today",
  noWebgl: "This sea is drawn with WebGL 2, and this browser does not have it, or has it switched off. Any recent browser will do.",
  broken: "Something fell overboard on the way here. Trying again usually helps.",
  lost: "The picture went under and did not come up. Trying again usually helps.",
  again: "Try again",
  leave: "Back to the house",
} as const;
export type FailedWhy = "noWebgl" | "broken" | "lost";

// ---------------------------------------------------------------- hints

/** Whose hands: what a hint says depends on them. */
export type HintHands = "keys" | "touch" | "pad";
export type Hint = Readonly<Record<HintHands, string>>;

/**
 * Things to teach, one at a time, in about this order, each gone for good
 * once it has been done. What is in [brackets] is drawn: a key, a button
 * or what a thumb does (ui/glyphs.ts). Two sentences end in a full stop;
 * a few words on their own do without.
 *
 *   steer   before the first turn
 *   go      sitting still in open water
 *   catch   a good wave is on its way and nobody is on it
 *   line    on a face for the first time: let the board find its place
 *   carve   a few seconds into a ride with no turns in it
 *   spring  up to speed and never sprung
 *   stall   on a hollow wave, ahead of the lip
 *   out     the end of a wave is near, or a long ride is running out
 *   back    after the first fall, or washed up inside
 *   map     after the first ride
 */
export const HINTS = {
  steer: {
    keys: "[left] [right] to turn",
    touch: "[slide] Slide your left thumb to turn",
    pad: "[stick] to turn",
  },
  go: {
    keys: "[up] for the jet. It is a small one.",
    touch: "[push] Push up for the jet. It is a small one.",
    pad: "[RT] for the jet. It is a small one.",
  },
  catch: {
    keys: "A wave is coming. Point at the beach, hold [up] and wait to be lifted.",
    touch: "A wave is coming. Point at the beach, push up and wait to be lifted.",
    pad: "A wave is coming. Point at the beach, hold [RT] and wait to be lifted.",
  },
  line: {
    keys: "Now let go. The board finds its own line.",
    touch: "[lift] Now lift your thumb. The board finds its own line.",
    pad: "Now let go. The board finds its own line.",
  },
  carve: {
    keys: "Down the face for speed, up it for points",
    touch: "Down the face for speed, up it for points",
    pad: "Down the face for speed, up it for points",
  },
  spring: {
    keys: "Hold [Space] to crouch, let go to spring",
    touch: "[hold] Hold to crouch, let go to spring",
    pad: "Hold [A] to crouch, let go to spring",
  },
  stall: {
    keys: "[down] to slow down. Let the wave come over you.",
    touch: "[pull] Pull back to slow down. Let the wave come over you.",
    pad: "[LT] to slow down. Let the wave come over you.",
  },
  out: {
    keys: "Had enough? Turn up and over the top.",
    touch: "Had enough? Turn up and over the top.",
    pad: "Had enough? Turn up and over the top.",
  },
  back: {
    keys: "[R] takes you back out",
    touch: "The map takes you back out",
    pad: "[Y] takes you back out",
  },
  map: {
    keys: "[M] for the map. There are four waves out here.",
    touch: "There are four waves out here. They are on the map.",
    pad: "[View] for the map. There are four waves out here.",
  },
} as const satisfies Record<string, Hint>;

export type HintKey = keyof typeof HINTS;

// ---------------------------------------------------------------- the ride

export const TRICK_WORD: Readonly<Record<TrickName, string>> = {
  drop: "Drop",
  "bottom turn": "Bottom turn",
  "top turn": "Top turn",
  snap: "Snap",
  cutback: "Cutback",
  floater: "Floater",
  air: "Air",
  "air 180": "Air 180",
  "air 360": "Air 360",
  "air 540": "Air 540",
  barrel: "Barrel",
  "deep barrel": "Deep barrel",
};

/** Under the clock, while the wave is over him. */
export const INSIDE = "in the barrel";

/** Which record it was. The score is the one that matters; after it, in this order. */
const BEST: readonly (readonly [RideResult["best"][number], string])[] = [
  ["score", "New best"],
  ["barrel", "Longest barrel yet"],
  ["height", "Biggest wave yet"],
  ["speed", "Fastest yet"],
  ["metres", "Longest ride yet"],
];
export const bestWord = (best: RideResult["best"]): string | null => BEST.find(([k]) => best.includes(k))?.[1] ?? null;

/** Out of ten, two decimals, the way a judge writes it. */
export const scoreText = (score: number): string => score.toFixed(2);
export const metresText = (m: number): string => (m >= 9.95 ? String(Math.round(m)) : m.toFixed(1));
export const kmh = (metresPerSecond: number): string => String(Math.round(metresPerSecond * 3.6));

/** How good each of them looks from the beach, for which ones the card names. */
const SHOWY: readonly TrickName[] = ["air 540", "air 360", "deep barrel", "air 180", "air", "snap", "cutback", "floater", "drop", "top turn", "bottom turn", "barrel"];

/** The quiet line under a score: a figure and what it is of. */
export function rideFacts(r: RideResult): { figure: string; of: string }[] {
  const seconds = Math.round(r.seconds);
  const out = [
    { figure: String(seconds), of: seconds === 1 ? "second" : "seconds" },
    { figure: metresText(r.height), of: "metre wave" },
    { figure: kmh(r.topSpeed), of: "km/h" },
  ];
  if (r.barrel >= 0.6) out.push({ figure: r.barrel.toFixed(1), of: "seconds inside" });
  const best = SHOWY.map((name) => r.tricks.find((t) => t.name === name)).filter((t) => t !== undefined && t.name !== "barrel");
  for (const t of best.slice(0, 2)) if (t) out.push({ figure: TRICK_WORD[t.name], of: t.count > 1 ? `× ${t.count}` : "" });
  return out;
}

/** The same for somebody who hears it: once, in one sentence or two. */
export function rideSpoken(r: RideResult, best: string | null): string {
  const inside = r.barrel >= 0.6 ? `, ${r.barrel.toFixed(1)} of them inside` : "";
  return `${scoreText(r.score)} out of ten. ${Math.round(r.seconds)} seconds${inside}, on a wave of ${metresText(r.height)} metres.${best ? ` ${best}.` : ""} ${rideLine(r)}`;
}

/** One dry line for the card. The judge is somewhere on the beach, and has seen worse. */
export function rideLine(r: RideResult): string {
  if (!r.made) {
    if (r.score >= 7) return "Worth the swim.";
    if (r.score >= 4) return "It was going so well.";
    return r.height >= 8 ? "She did warn you." : "The water is warm, at least.";
  }
  if (r.score >= 9.5) return "Nobody will believe you.";
  if (r.barrel >= 3) return "In one end and out the other.";
  if (r.score >= 8) return "The whole beach looked up.";
  if (r.score >= 6) return "Somebody on the beach looked up.";
  if (r.score >= 4) return "Tidy.";
  if (r.seconds >= 25) return "Unhurried. Good.";
  if (r.score >= 2) return "It counts.";
  return "A wave was involved.";
}

/** The next good wave: how high, and when. */
export const INCOMING = { size: (m: number): string => `${m >= 9.95 ? Math.round(m) : m.toFixed(1)} m`, when: (s: number): string => (s < 1 ? "now" : `in ${Math.round(s)} s`) } as const;

// ---------------------------------------------------------------- the world

export const FLOATS = {
  name: "Glass float",
  count: (found: number, total: number): string => `${found} of ${total}`,
  first: "Somebody’s net is missing these.",
  all: "All of them. The nets can go home.",
} as const;

// ---------------------------------------------------------------- panels

/** What the two buttons in the corner are called, and what is said there when a key has turned the sound off or on. */
export const CORNER = { pause: "Pause", map: "Map", hushed: "Sound off", heard: "Sound on" } as const;

export const PAUSE = {
  label: "Paused",
  back: "Back to the water",
  map: "Map",
  near: "Nearest break",
  leave: "Back to the house",
} as const;

export const SETTINGS = {
  hour: "The hour",
  picture: "Picture",
  motion: "Motion",
  sound: "Sound",
  music: "Music",
  controls: "Controls",
  on: "On",
  off: "Off",
  pictures: { auto: "Auto", low: "Low", medium: "Medium", high: "High" } satisfies Record<DyningView["quality"], string>,
  motions: { auto: "Auto", full: "Full", calm: "Calm" },
} as const;

/** The hour in words, from the share of the day that has gone. */
export function hourWord(day: number): string {
  const h = (((day % 1) + 1) % 1) * 24;
  if (h < 4.4) return "Night";
  if (h < 5.5) return "Before dawn";
  if (h < 6.8) return "Sunrise";
  if (h < 10.6) return "Morning";
  if (h < 13.4) return "Noon";
  if (h < 15.7) return "Afternoon";
  if (h < 17.7) return "Golden hour";
  if (h < 18.9) return "Sunset";
  if (h < 20.2) return "Dusk";
  return "Night";
}
/** And on a clock. */
export function hourText(day: number): string {
  const m = Math.round((((day % 1) + 1) % 1) * 1440) % 1440;
  return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`;
}

/** What to press and what it does, for each pair of hands. The names in `keys` are drawn, as in the hints. */
export const LEGEND: Readonly<Record<HintHands, { title: string; rows: readonly { keys: readonly string[]; does: string }[] }>> = {
  keys: {
    title: "Keyboard",
    rows: [
      { keys: ["left", "right"], does: "Turn" },
      { keys: ["up"], does: "Jet, lean forward" },
      { keys: ["down"], does: "Slow down, lean back" },
      { keys: ["Space"], does: "Hold to crouch, let go to spring" },
      { keys: ["R"], does: "Back to the line-up" },
      { keys: ["M"], does: "Map" },
      { keys: ["N"], does: "Sound" },
      { keys: ["Esc"], does: "Pause" },
    ],
  },
  touch: {
    title: "Thumbs",
    rows: [
      { keys: ["slide"], does: "Left thumb, sideways: turn" },
      { keys: ["push"], does: "Up: jet" },
      { keys: ["pull"], does: "Down: slow down" },
      { keys: ["hold"], does: "Right thumb: hold to crouch, let go to spring" },
    ],
  },
  pad: {
    title: "Gamepad",
    rows: [
      { keys: ["stick"], does: "Turn, lean" },
      { keys: ["RT"], does: "Jet" },
      { keys: ["LT"], does: "Slow down" },
      { keys: ["A"], does: "Hold to crouch, let go to spring" },
      { keys: ["Y"], does: "Back to the line-up" },
      { keys: ["View"], does: "Map" },
      { keys: ["Menu"], does: "Pause" },
    ],
  },
};

export const CREDITS = {
  open: "Credits",
  close: "Close credits",
  lines: [
    "Ocean recording: Luftrum (freesound.org/s/48412), CC BY 4.0, changed.",
    "Birds: kvgarlic. Wind: felix.blume. Crickets: Lisa Redfern. Stream: gluckose. All of it given away by them, and changed here.",
    "Type: Familjen Grotesk, by Familjen in Stockholm, under the SIL Open Font License.",
    "Drawn with three.js, under the MIT licence.",
  ],
  all: "The full list",
  href: "/dyning/sound/credits.txt",
} as const;

// ---------------------------------------------------------------- the chart

export const MAP = {
  label: "Map",
  lead: "Pick a wave and you are there.",
  close: "Back to the water",
  best: (score: number): string => `Best ${scoreText(score)}`,
  unridden: "Not ridden yet",
  /** A place nobody has been to. */
  unknown: "?",
  here: "You",
  floats: "Glass floats",
  /** What a printed chart says in its corner. */
  print: ["Depths in metres.", "Swell from the south, a wave every 13 seconds.", "Not for navigation."],
  /** The water that has a name and nothing else, and the land. */
  sea: "Öppet hav",
  lagoon: "Lagunen",
  /** For a screen reader, on a break's button. */
  carry: (name: string, gloss: string, line: string, best: string): string => `Go to ${name}, ${gloss}. ${line} ${best}.`,
} as const;

/** The picture somebody in the channel took of the best ride on a wave. */
export const PICTURE = {
  alt: (name: string, score: number): string => `Your best ride at ${name}, ${scoreText(score)}`,
  save: "Save picture",
  /** For a screen reader, where the picture itself is the link. */
  saveOf: (name: string, score: number): string => `Save picture. Your best ride at ${name}, ${scoreText(score)}`,
  file: (id: BreakId, score: number): string => `dyning-${id}-${score.toFixed(2)}.jpg`,
  /** Where one could hang. */
  none: "The photographer is waiting.",
  /** After the result, for somebody who cannot see that there is one. */
  said: "Somebody took a picture of it.",
} as const;

/** Every way out leads to the wave in the sitting room that one came in through. */
export const HOUSE = "/#surf";

const COMPASS = ["north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west"] as const;

/** A heading in words: radians, 0 north, clockwise. */
export function compass(heading: number): string {
  const turn = heading / (Math.PI * 2);
  return COMPASS[((Math.round(turn * 8) % 8) + 8) % 8];
}

/** What the chart says to somebody who cannot see it. */
export function chartLabel(near: string, far: boolean, heading: number, found: number, total: number, places: readonly string[]): string {
  const been = places.length > 0 ? ` You have been to ${places.join(", ")}.` : "";
  return `A chart of the island. You are ${far ? "somewhere off" : "at"} ${near}, facing ${compass(heading)}. ${found} of ${total} glass floats found.${been}`;
}

/** The names of the four again, for sentences built from an id alone. */
export type NameOf = (id: BreakId) => string;
