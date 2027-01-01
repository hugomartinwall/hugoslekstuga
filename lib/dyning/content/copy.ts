/**
 * Every word the player reads. The site's voice: dry, warm, short, a small
 * wink, and nothing shouted. English, with the Swedish names left alone.
 * The owner has the last say on each of them.
 *
 * What a thing is called lives here; where it is lives in breaks.ts and
 * places.ts. What there is to buy has its words beside its numbers
 * (boards.ts, wardrobe.ts), and what people say is in feed.ts.
 * test/dyning/input.test.ts reads this file for exclamation marks and for
 * dashes that ought to have been full stops.
 */
import type { BreakId, DyningView, HudState, Look, Medal, Move, RideResult, StationId, TrickName, Ware } from "../types";
import { itemById, WARDROBE } from "./wardrobe";

/** One word. Where there is no room for it on one line it breaks between these two (ui/door.tsx). */
export const TITLE_PARTS = ["Surfer", "dude"] as const;
export const TITLE = TITLE_PARTS.join("");
export const TAGLINE = "Big waves. Warm water. Nowhere to be.";

/** The root's label for a screen reader: what this is and how to play it, in a breath. */
export const ROOT_LABEL =
  "Surferdude, a surfing game on a small island with four waves and a town. On the board: left and right turn, up goes faster, down slows, Space crouches and springs, R takes you back to the line-up. Ride up on a beach and you walk: W, A, S and D, Shift to run, Space to jump, E for the thing in front of you, B for the board, R for a route once more. M opens the map and pauses.";

// ---------------------------------------------------------------- the front door

/** What is being done meanwhile, in order. Each has its share of the water. */
export const LOADING: readonly string[] = ["Filling the sea", "Warming it up", "Planting palms", "Waking the birds", "Waxing the board"];
/** For a screen reader. */
export const LOADING_LABEL = "Loading Surferdude";
/** The two ways in, said alike: out where the waves are, or a morning at home with the town outside. */
export const WAYS = { sea: "Go surfing", town: "Walk into town" } as const;
/** Said while his street is put up. */
export const SWEEPING = "Sweeping the porch";

/** When there is nothing to play. `noWebgl` is the browser's doing, `broken` is ours or the network's, `lost` is the graphics card's. */
export const FAILED = {
  title: "No waves today",
  noWebgl: "This sea is drawn with WebGL 2, and this browser does not have it, or has it switched off. Any recent browser will do.",
  broken: "Something fell overboard on the way here. Trying again usually helps.",
  lost: "The picture went under and did not come up. Trying again usually helps.",
  again: "Try again",
  leave: "Back to the house",
  /** On the door for as long as nothing of this page has begun to run: no scripts, or a browser that does not understand them. */
  asleep: "The sea needs scripts, and a browser from the last three years or so.",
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
 *   spring  up to speed and never sprung, or between two waves
 *   stall   on a hollow wave, ahead of the lip
 *   out     the end of a wave is near, or a long ride is running out
 *   back    after the first fall, or washed up inside
 *   map     after the first ride
 *
 * And on land (sim/life/teach.ts decides when):
 *
 *   ashore  still at sea: there is a town, and one can go there
 *   look    the view is his to turn
 *   walk    he has come ashore and stands there
 *   jump    he walks, and has not jumped yet
 *   run     he has walked for a while, and never ran
 *   hands   he wants to climb with the board under his arm
 *   put     he has carried it about for a good while
 *   whistle it is far away
 *   water   he stands by the water with it
 *   flag    the post of a route is near
 *   shop    he can pay for a board, at sea as well
 *   dive    he stands high over deep water
 *   lost    washed up on a shore where nobody lives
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
    touch: "[hold] Hold your right thumb down to crouch, let go to spring",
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
    keys: "[R] takes you to the waves",
    touch: "The map takes you to the waves",
    pad: "[Y] takes you to the waves",
  },
  map: {
    keys: "[M] for the map. There are four waves out here, and a town.",
    touch: "Four waves and a town. They are on the map.",
    pad: "[View] for the map. There are four waves out here, and a town.",
  },
  ashore: {
    keys: "The town is worth a walk. [M], and the map takes you there.",
    touch: "The town is worth a walk. The map takes you there.",
    pad: "The town is worth a walk. [View], and the map takes you there.",
  },
  look: {
    keys: "[mouse] Click, and the mouse looks around",
    touch: "[look] Your right thumb looks around",
    pad: "[rstick] looks around",
  },
  walk: {
    keys: "[W] [A] [S] [D] to walk",
    touch: "[walk] Your left thumb walks",
    pad: "[stick] to walk",
  },
  jump: {
    keys: "[Space] to jump. Hold it for a higher one.",
    touch: "[jump] to jump. Hold it for a higher one.",
    pad: "[A] to jump. Hold it for a higher one.",
  },
  run: {
    keys: "Hold [Shift] to run. Edges and walls take care of themselves.",
    touch: "[run] Push past the rim to run. Edges and walls take care of themselves.",
    pad: "Hold [RB] to run. Edges and walls take care of themselves.",
  },
  hands: {
    keys: "That takes two hands. [B] puts the board down.",
    touch: "That takes two hands. [board] puts the board down.",
    pad: "That takes two hands. [Y] puts the board down.",
  },
  put: {
    keys: "[B] puts the board down. It will wait.",
    touch: "[board] puts the board down. It will wait.",
    pad: "[Y] puts the board down. It will wait.",
  },
  whistle: {
    keys: "[B] to whistle. The board finds its own way to you.",
    touch: "[board] to whistle. The board finds its own way to you.",
    pad: "[Y] to whistle. The board finds its own way to you.",
  },
  water: {
    keys: "Run into the water, and you are up on it",
    touch: "Run into the water, and you are up on it",
    pad: "Run into the water, and you are up on it",
  },
  flag: {
    keys: "The flag is where it begins. Follow the coins to the bell.",
    touch: "The flag is where it begins. Follow the coins to the bell.",
    pad: "The flag is where it begins. Follow the coins to the bell.",
  },
  shop: {
    keys: "You can afford a board. [M], and the map takes you to the shop.",
    touch: "You can afford a board. The map takes you to the shop.",
    pad: "You can afford a board. [View], and the map takes you to the shop.",
  },
  dive: {
    keys: "Deep water down there. Run, and jump.",
    touch: "Deep water down there. Run, and jump.",
    pad: "Deep water down there. Run, and jump.",
  },
  lost: {
    keys: "Nobody lives out here. [M], and the map takes you home.",
    touch: "Nobody lives out here. The map takes you home.",
    pad: "Nobody lives out here. [View], and the map takes you home.",
  },
  moped: {
    keys: "[W] gas, [S] brake, [A] [D] turn. [E] gets off.",
    touch: "[walk] Ahead is gas, back is brake. To the side it turns. [act] gets off.",
    pad: "[stick] gas, brake and turn. [X] gets off.",
  },
} as const satisfies Record<string, Hint>;

export type HintKey = keyof typeof HINTS;

/** What is said in other words to somebody on land. It is one thing to learn, wherever he hears of it. */
export const ASHORE: Partial<Record<HintKey, Hint>> = {
  map: {
    keys: "[M] is the map. Four waves, the shop and your bed are on it.",
    touch: "Press the small map. Four waves, the shop and your bed are on it.",
    pad: "[View] is the map. Four waves, the shop and your bed are on it.",
  },
};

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
const named = (best: RideResult["best"]): (typeof BEST)[number] | undefined => BEST.find(([k]) => best.includes(k));
export const bestWord = (best: RideResult["best"]): string | null => named(best)?.[1] ?? null;

/** Out of ten, two decimals, the way a judge writes it. */
export const scoreText = (score: number): string => score.toFixed(2);
export const metresText = (m: number): string => (m >= 9.95 ? String(Math.round(m)) : m.toFixed(1));
export const kmh = (metresPerSecond: number): string => String(Math.round(metresPerSecond * 3.6));
/** A shorter look into the tube than this, s, is not spoken of. */
const GLIMPSE = 0.6;
/** What the card of a ride makes of each thing that can be a record, 0 where it does not speak of it. Nothing is called a record that does not read better here (save.ts). */
export const ON_CARD: Readonly<Record<RideResult["best"][number], (v: number) => number>> = {
  score: (v) => Number(scoreText(v)),
  height: (v) => Number(metresText(v)),
  speed: (v) => Number(kmh(v)),
  barrel: (v) => (v < GLIMPSE ? 0 : Number(v.toFixed(1))),
  metres: (v) => Number(metresText(v)),
};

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
  // How far it took him stands there only when that is the record: no other figure says it.
  if (named(r.best)?.[0] === "metres") out.splice(1, 0, { figure: metresText(r.metres), of: "metres" });
  if (r.barrel >= GLIMPSE) out.push({ figure: r.barrel.toFixed(1), of: "seconds inside" });
  const best = SHOWY.map((name) => r.tricks.find((t) => t.name === name)).filter((t) => t !== undefined && t.name !== "barrel");
  for (const t of best.slice(0, 2)) if (t) out.push({ figure: TRICK_WORD[t.name], of: t.count > 1 ? `× ${t.count}` : "" });
  return out;
}

/** The same for somebody who hears it: once, in one sentence or two. */
export function rideSpoken(r: RideResult, best: string | null): string {
  const seconds = Math.round(r.seconds);
  const inside = r.barrel >= GLIMPSE ? `, ${r.barrel.toFixed(1)} of them inside` : "";
  // The record, and its figure where he has not just heard it.
  const which = named(r.best)?.[0];
  const figure = which === "speed" ? `, ${kmh(r.topSpeed)} kilometres an hour` : which === "metres" ? `, ${metresText(r.metres)} metres` : "";
  return `${scoreText(r.score)} out of ten. ${seconds} ${seconds === 1 ? "second" : "seconds"}${inside}, on a wave of ${metresText(r.height)} metres.${best ? ` ${best}${figure}.` : ""} ${rideLine(r)}`;
}

/** Why it came to less than what had stood in the corner a moment before. */
const CUT: Readonly<Record<NonNullable<RideResult["cut"]>["by"], string>> = {
  fell: "until you fell.",
  shut: "until the wave shut on you.",
  left: "until you left.",
};

/** One dry line for the card, and before it what became of the rest of the figure. */
export const rideLine = (r: RideResult): string => `${r.cut ? `${scoreText(r.cut.from)}, ${CUT[r.cut.by]} ` : ""}${dryLine(r)}`;

/** The judge is somewhere on the beach, and has seen worse. */
function dryLine(r: RideResult): string {
  if (!r.made) {
    if (r.score >= 7) return "Worth the swim.";
    if (r.score >= 4) return "It was going so well.";
    return r.height >= 8 ? "She did warn you." : "The water is warm, at least.";
  }
  if (r.score >= 9.5) return "Nobody will believe you.";
  if (r.barrel >= 3 && !r.cut && !r.inside) return r.washed ? "It shut on you. The board shrugged." : "In one end and out the other.";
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

// ---------------------------------------------------------------- on land

/** 1,900: the way it is painted on a price tag. */
export const kronor = (n: number): string => `${Math.round(n)}`.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
export const MONEY = {
  unit: "kr",
  plus: (n: number): string => `+${kronor(n)}\u00a0kr`,
  run: (n: number): string => `${n} in a row`,
  spoken: (n: number, what: string, have: number): string => `${kronor(n)} kronor. ${what}. You have ${kronor(have)}.`,
} as const;

/** How the island takes it, by how much it talks about him, and what that does to his pay. Nothing is said about nothing. */
export const STOKE_WORDS: readonly { says: string; pays: string }[] = [
  { says: "They are back to the weather.", pays: "It pays as usual" },
  { says: "Somebody looked up.", pays: "It pays a quarter more" },
  { says: "They know which one you are.", pays: "It pays half as much again" },
  { says: "The harbour is talking.", pays: "It pays double" },
  { says: "It was on the radio.", pays: "It pays two and a half times" },
  { says: "Party on the beach.", pays: "It pays three times" },
];
export const STOKE_LABEL = (level: number): string => `Stoke ${level} of 5. ${STOKE_WORDS[Math.max(0, Math.min(5, level))].pays}.`;

/** From here to there a hammock is for the evening, and outside of it for the morning, as a share of the day (sim/life/island.ts lets him sleep by the same two). */
const EVENING = [0.268, 0.732] as const;

/**
 * What the action key does where he stands. `short` is for the thumb's own
 * key, which has room for about four words. `day`: the hour, 0..1.
 */
export function promptWords(p: NonNullable<HudState["prompt"]>, ware: Ware | null, day = 0.5): { line: string; short: string } {
  const same = (line: string): { line: string; short: string } => ({ line, short: line });
  switch (p.key) {
    case "buy":
      // Whoever has not saved up for it is told how far he is from it. That is an answer, and not a purchase.
      if (ware && !ware.can) return ware.note ? { line: `Read about ${p.name}`, short: "Read the note" } : { line: `Ask about ${p.name}`, short: "Ask" };
      return { line: ware ? `Buy ${p.name}, ${kronor(ware.price)}\u00a0kr` : `Buy ${p.name}`, short: `Buy ${p.name}` };
    case "ride":
      return same(`Take ${p.name}`);
    case "wear":
      return same(ware?.using ? "Take it off" : "Put it on");
    case "off":
      return same(p.name === "up" ? "Climb up" : p.name === "sand" ? "Step off" : p.name === "seat" ? "Get off" : "Slide in");
    case "talk":
      return { line: p.name ? `Talk to ${p.name}` : "Say something", short: "Talk" };
    case "sleep":
      return same(day > EVENING[0] && day < EVENING[1] ? "Sleep till evening" : "Sleep till morning");
    case "photo":
      return { line: PROMPTS.photo, short: "Picture" };
    case "borrow":
      // Nobody steals on this island.
      return { line: p.name ? `Borrow ${p.name}` : "Borrow it", short: "Borrow" };
    case "do":
      // An errand has its own words for what is done where he stands. The thumb's key has room for the short ones, and for the first word of the others.
      return { line: p.name || "Do it", short: p.name.length > 0 && p.name.length <= 20 ? p.name : (p.name.split(" ")[0] || "Do it") };
    default:
      return same(PROMPTS[p.key] ?? "Do it");
  }
}
/** The ones that are always the same. */
export const PROMPTS: Readonly<Record<string, string>> = {
  ring: "Ring it",
  pick: "Pick up the board",
  put: "Put the board down",
  mount: "Climb on",
  photo: "Have your picture taken",
  radio: "Try another station",
  read: "Read it",
  knock: "Knock",
  /** A moped on its side. */
  lift: "Stand it up",
};

/** The tag on a thing in the shop. */
export const TAG = {
  yours: "Yours",
  riding: "The one you have",
  wearing: "You have it on",
  missing: (kr: number): string => `${kronor(kr)}\u00a0kr to go`,
  /** Beside the small mark on the bars. */
  now: (name: string): string => `${name}, now`,
  /** For somebody who hears it. */
  spoken: (name: string, line: string, w: Ware, missing: number): string =>
    `${name}. ${line} ${w.using ? "It is the one you have." : w.owned ? "It is yours." : `${kronor(w.price)} kronor.${missing > 0 ? ` You are ${kronor(missing)} short.` : ""}`}`,
} as const;

/** 48.2 or 1:12.4: a clock that is looked at while running. */
export function clockText(seconds: number): string {
  const t = Math.max(0, Math.floor(seconds * 10 + 1e-6));
  const m = Math.floor(t / 600);
  const s = (t - m * 600) / 10;
  return m > 0 ? `${m}:${s.toFixed(1).padStart(4, "0")}` : s.toFixed(1);
}

export const MEDAL_WORD: Readonly<Record<Medal, string>> = { gold: "Gold", silver: "Silver", bronze: "Bronze" };

export const ROUTE = {
  /** What to expect, by its grade. */
  grade: ["", "A stroll", "A detour", "A workout", "Bring your knees", "Tell somebody where you are"],
  gradeSpoken: (g: number): string => `Grade ${g} of 5.`,
  gate: (done: number, all: number): string => `${done} of ${all}`,
  best: (seconds: number, medal: Medal | null): string => `Your best ${clockText(seconds)}${medal ? `, ${medal}` : ""}`,
  coins: "coins",
  newBest: "Your best yet",
  /** How far it was to the next one. */
  from: (medal: Medal): string => `from ${medal}`,
  lost: "The clock has stopped. The flag is still there.",
  /** Under both, at the bell and where the clock has stopped: the key that sets him down at the flag again. */
  again: { keys: "[R] once more", touch: "[again] once more", pad: "[R3] once more" } satisfies Hint,
  againSpoken: { keys: "Once more: R.", touch: "Once more: the key in the upper left corner.", pad: "Once more: the right stick, pressed in." } satisfies Hint,
  /** For a screen reader, on the thumbs' key for it. */
  againKey: (name: string): string => `${name} once more, from the flag`,
  spoken: (name: string, seconds: number, medal: Medal | null, best: boolean): string => `${name}, ${clockText(seconds)} seconds. ${medal ? `${MEDAL_WORD[medal]}.` : ""}${best ? " Your best yet." : ""}`,
} as const;

/** Under the name of something that is his from now on. */
export const BOUGHT = { board: "Yours. It wants to see the water." } as const;

/** One dry line at the bell. */
export function routeLine(name: string, medal: Medal | null, first: boolean): string {
  if (medal === "gold") return first ? `${name}, and nobody has a thing to add.` : `${name}, again, as if it were nothing.`;
  if (medal === "silver") return `${name}. The bell was impressed. It is a bell.`;
  if (medal === "bronze") return `${name}, all of it, in one piece.`;
  return `${name}. A walk with a bell at the end.`;
}

/** What his body did, in a chain of it. Whatever is not here is only a step on the way. */
export const FLOW_WORD: Readonly<Partial<Record<Move, string>>> = {
  roll: "Roll",
  slide: "Slide",
  wallrun: "Along the wall",
  wallup: "Up the wall",
  hang: "Hang",
  mantle: "Over the edge",
  vault: "Vault",
  climb: "Climb",
  balance: "Balance",
  zip: "Zip",
  swing: "Swing",
};
export const FLOW = { from: 3, count: (n: number): string => `${n} in one go` } as const;

// ---------------------------------------------------------------- the phone

export const PHONE = {
  label: "The phone",
  open: "Pick up the phone",
  close: "Put it down",
  tabs: { talk: "Talk", bag: "Bag", sea: "Sea", me: "You" },
  titles: { talk: "Saltvik says", bag: "What is yours", sea: "What is coming", me: "So far" },
  quiet: "Nobody has said a thing yet. Give them something.",
  /** Three stations that go on by themselves, and none. */
  radio: "Radio",
  silent: "Off",
  stations: { surf: "Saltvik", kvall: "Kvällsvågen", natt: "Småtimmarna" } satisfies Record<StationId, string>,
  /** Under the one that is on. A radio has no pause: it goes on, and he is not listening. */
  onAir: (tune: string | null): string => (tune ? `Now: ${tune}` : "Somebody is talking"),
  noMusic: "The music is turned off.",
  hearts: (n: number): string => `${n} ${n === 1 ? "heart" : "hearts"}`,
  boards: "Boards",
  /** Under a board that is his. */
  rides: "Under your feet",
  take: "Take this one next",
  more: (n: number): string => (n <= 0 ? "You have all of them. Barbro has a wall to paint." : `${n} more at Brädgården`),
  clothes: "Clothes",
  bare: "Nothing",
  shopClothes: "The rest hangs at Brädgården, on hooks.",
  parts: { hair: "Hair", dye: "Colour", top: "Top", legs: "Legs", feet: "Feet", head: "Head", eyes: "Eyes" } satisfies Record<keyof Look, string>,
  cost: (kr: number): string => `${kronor(kr)}\u00a0kr`,
  next: "The next big ones",
  size: (m: number): string => `${metresText(m)} m`,
  train: "Each line is a wave, the first of them the next one.",
  pocket: "In your pocket",
  earned: (kr: number): string => `${kronor(kr)}\u00a0kr, all told`,
  waves: "Waves",
  routes: "Routes",
  /** Before the first bell. */
  noRoutes: "No bell has been rung. Look for a post with a flag.",
  /** `large`: they are all on the big map. Where there is no room for one of them it has none, and the small one shows what is near him. */
  moreRoutes: (n: number, large: boolean): string =>
    n <= 0
      ? "Every bell has been rung. They can be rung faster."
      : `${n} more ${n === 1 ? "post" : "posts"} with a flag. ${large ? `The map has ${n === 1 ? "it" : "them"}.` : `The small map shows ${n === 1 ? "it" : "one"} when you are near.`}`,
  runs: (n: number): string => (n === 1 ? "once" : n === 2 ? "twice" : `${n} times`),
  found: "Found",
  places: (n: number): string => `${n} ${n === 1 ? "place" : "places"}`,
  unridden: "Not yet",
} as const;

/** How long until something, the way it is said: a figure one can count by when it is near, and none when it is not. */
export function inTime(seconds: number): string {
  if (seconds < 1.5) return "now";
  if (seconds < 90) return `in ${Math.round(seconds)} s`;
  const m = Math.round(seconds / 60);
  return `in ${m} min`;
}

/** What he has on, by its name. */
export const wornName = (id: string | null): string => (id ? (itemById(id)?.name ?? "") : PHONE.bare);
/** How many things hang in the shop. */
export const HANGS = WARDROBE.length;

// ---------------------------------------------------------------- panels

/** What the small map in the corner is called, being a button, and what is said under it when a key has turned the sound off or on. */
export const CORNER = { map: "Map and pause", hushed: "Sound off", heard: "Sound on" } as const;

/** One page: the chart, and what stands beside it. */
export const PAUSE = {
  label: "Map. The game is paused.",
  back: "Back to the water",
  /** The same where he stands in a street, or on a mountain. */
  on: "Carry on",
  /** The picture is being made again behind the page (DyningView.mending). A press on it is remembered. */
  moment: "One moment",
  leave: "Back to the house",
} as const;

export const SETTINGS = {
  hour: "The hour",
  picture: "Picture",
  motion: "Motion",
  sound: "Sound",
  music: "Music",
  controls: "Controls",
  /** Whose hands the controls are told for. */
  whose: "Hands",
  on: "On",
  off: "Off",
  pictures: { auto: "Auto", low: "Low", medium: "Medium", high: "High" } satisfies Record<DyningView["quality"], string>,
  motions: { auto: "Auto", full: "Full", calm: "Calm" },
  /** How somebody wants the keys and the thumbs (HandsPrefs). */
  run: "Running",
  runs: { hold: "Hold Shift", latch: "Press once" },
  stick: "Walk with",
  sticks: { left: "Left thumb", right: "Right thumb" },
  sense: "Looking",
  senses: { slow: "Slow", even: "Even", quick: "Quick" },
  flip: "Look up",
  flips: { up: "Push up", down: "Pull down" },
} as const;

/** The same words for whoever has the stick under the right thumb. */
export const mirrored = (words: string): string => words.replace(/\b(left|right)( thumb)/gi, (_, side: string, rest: string) => `${side === "left" ? "right" : side === "right" ? "left" : side === "Left" ? "Right" : "Left"}${rest}`);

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

/** Over the two lists of keys, and the few that are the same in both. */
export const LEGEND_PARTS = { sea: "On the board", land: "On foot", both: "Anywhere" } as const;

/** What to press and what it does, for each pair of hands. The names in `keys` are drawn, as in the hints. */
export const LEGEND: Readonly<Record<HintHands, { title: string; rows: readonly { on: "sea" | "land" | "both"; keys: readonly string[]; does: string }[] }>> = {
  keys: {
    title: "Keyboard",
    rows: [
      { on: "sea", keys: ["left", "right"], does: "Turn" },
      { on: "sea", keys: ["up"], does: "Jet, lean forward" },
      { on: "sea", keys: ["down"], does: "Slow down, lean back" },
      { on: "sea", keys: ["Space"], does: "Hold to crouch, let go to spring" },
      { on: "sea", keys: ["E"], does: "Off the board, when it is slow" },
      { on: "sea", keys: ["R"], does: "Back to the line-up" },
      { on: "sea", keys: ["R"], does: "Fallen in on a route: once more" },
      { on: "land", keys: ["W", "A", "S", "D"], does: "Walk" },
      { on: "land", keys: ["Shift"], does: "Run" },
      { on: "land", keys: ["Space"], does: "Jump, and hold on" },
      { on: "land", keys: ["C"], does: "Down: slide, let go, dive" },
      { on: "land", keys: ["E"], does: "The thing in front of you" },
      { on: "land", keys: ["B"], does: "The board: down, up, or whistle" },
      { on: "land", keys: ["mouse"], does: "Look around" },
      { on: "land", keys: ["W", "S"], does: "On a moped: gas, brake" },
      { on: "land", keys: ["E"], does: "On a moped: get off" },
      { on: "land", keys: ["R"], does: "A route once more. Swimming: the line-up" },
      { on: "both", keys: ["M", "Esc"], does: "Map and pause" },
      { on: "both", keys: ["N"], does: "Sound" },
    ],
  },
  touch: {
    title: "Thumbs",
    rows: [
      { on: "sea", keys: ["slide"], does: "Left thumb, sideways: turn" },
      { on: "sea", keys: ["push"], does: "Up: jet" },
      { on: "sea", keys: ["pull"], does: "Down: slow down" },
      { on: "sea", keys: ["hold"], does: "Right thumb: hold to crouch, let go to spring" },
      { on: "sea", keys: ["again"], does: "Fallen in on a route: once more" },
      { on: "land", keys: ["walk"], does: "Left thumb: walk. Past the rim: run." },
      { on: "land", keys: ["look"], does: "Right thumb: look around" },
      { on: "land", keys: ["jump"], does: "Jump, and hold on" },
      { on: "land", keys: ["duck"], does: "Down: slide, let go, dive" },
      { on: "land", keys: ["act"], does: "The thing in front of you" },
      { on: "land", keys: ["board"], does: "The board: down, up, or whistle" },
      { on: "land", keys: ["walk"], does: "On a moped: ahead is gas, back is brake" },
      { on: "land", keys: ["act"], does: "On a moped: get off" },
      { on: "land", keys: ["again"], does: "A route once more, from its flag" },
    ],
  },
  pad: {
    title: "Gamepad",
    rows: [
      { on: "sea", keys: ["stick"], does: "Turn, lean" },
      { on: "sea", keys: ["RT"], does: "Jet" },
      { on: "sea", keys: ["LT"], does: "Slow down" },
      { on: "sea", keys: ["A"], does: "Hold to crouch, let go to spring" },
      { on: "land", keys: ["stick"], does: "Walk" },
      { on: "land", keys: ["rstick"], does: "Look around" },
      { on: "land", keys: ["RB"], does: "Run" },
      { on: "land", keys: ["A"], does: "Jump, and hold on" },
      { on: "land", keys: ["B"], does: "Down: slide, let go, dive" },
      { on: "both", keys: ["X"], does: "The thing in front of you" },
      { on: "land", keys: ["Y"], does: "The board: down, up, or whistle" },
      { on: "land", keys: ["stick"], does: "On a moped: gas, brake and turn" },
      { on: "land", keys: ["X"], does: "On a moped: get off" },
      { on: "land", keys: ["R3"], does: "A route once more. Swimming: the line-up" },
      { on: "sea", keys: ["Y"], does: "Back to the line-up" },
      { on: "sea", keys: ["R3"], does: "Fallen in on a route: once more" },
      { on: "both", keys: ["View"], does: "Map and pause" },
    ],
  },
};

export const CREDITS = {
  open: "Credits",
  close: "Close credits",
  lines: [
    "Ocean recording: Luftrum (freesound.org/s/48412), CC BY 4.0, changed.",
    "Birds: kvgarlic. Wind: felix.blume. Crickets: Lisa Redfern. Stream: gluckose. All of it given away by them, and changed here.",
    // The two sentences in the middle are the ones they ask for, to the letter.
    "His moves on land, and everybody's, began as recordings of real people. The data used in this project was obtained from mocap.cs.cmu.edu. The database was created with funding from NSF EIA-0196217.",
    "Bodies: grown from MakeHuman's base mesh. Walls and bark: with photographs from Poly Haven and ambientCG. All given to everybody by their makers (CC0).",
    "Type: Familjen Grotesk, by Familjen in Stockholm, under the SIL Open Font License.",
    "Drawn with three.js, under the MIT licence.",
  ],
  /** Each lies beside the files it is about. */
  lists: [
    { name: "The full list of what you see", href: "/dyning/credits.txt" },
    { name: "The full list of what you hear", href: "/dyning/sound/credits.txt" },
  ],
} as const;

// ---------------------------------------------------------------- the chart

export const MAP = {
  lead: "Pick a wave or a door and you are there.",
  best: (score: number): string => `Best ${scoreText(score)}`,
  unridden: "Not ridden yet",
  /** A place nobody has been to. */
  unknown: "?",
  here: "You",
  floats: "Glass floats",
  /** The water that has a name and nothing else, and the land. */
  sea: "Öppet hav",
  lagoon: "Lagunen",
  /** For a screen reader, on a break's button. */
  carry: (name: string, gloss: string, line: string, best: string): string => `Go to ${name}, ${gloss}. ${line} ${best}.`,
  /** The two doors on land that he can be carried to as well. */
  doors: {
    shop: { name: "The board shop", line: "Brädgården. Eight boards, and Barbro knows which one is yours.", carry: "Go to the board shop." },
    home: { name: "Home", line: "The shack on the beach. What you are not riding stands outside.", carry: "Go home." },
  } satisfies Record<"home" | "shop", { name: string; line: string; carry: string }>,
} as const;

/** Somebody took his picture before a view: what it is of stands under it. */
export const SNAP = {
  said: (name: string): string => (name ? `A picture of you, and of ${name}.` : "A picture of you."),
} as const;

/** The picture somebody in the channel took of the best ride on a wave. */
export const PICTURE = {
  alt: (name: string, score: number): string => `Your best ride at ${name}, ${scoreText(score)}`,
  save: "Save picture",
  /** For a screen reader, where the picture itself is the link. */
  saveOf: (name: string, score: number): string => `Save picture. Your best ride at ${name}, ${scoreText(score)}`,
  file: (id: BreakId, score: number): string => `surferdude-${id}-${score.toFixed(2)}.jpg`,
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

/** What the chart says to somebody who cannot see it. Nobody is "off" a square: `ashore` has another word for not quite there. */
export function chartLabel(near: string, far: boolean, heading: number, found: number, total: number, places: readonly string[], ashore = false): string {
  const been = places.length > 0 ? ` You have been to ${places.join(", ")}.` : "";
  return `A chart of the island. You are ${!far ? "at" : ashore ? "not far from" : "somewhere off"} ${near}, facing ${compass(heading)}. ${found} of ${total} glass floats found.${been}`;
}
