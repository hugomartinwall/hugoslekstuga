/**
 * What the island says about him, and about itself: the phone's posts, and
 * a few words over the counter.
 *
 * Twenty people with a voice each. They write about what he has just done,
 * about the sea and the hour, and now and then something that is worth
 * going to look at. One rule before all others: what they say is so. A
 * post about a route is only there when the route is, one about a wave only
 * when it is on its way, and nobody promises anything the game does not
 * have (no rain, no free ice cream, and of all the cats they talk about one:
 * Skorpan, who is an errand, content/errands.ts). `if` is that rule, and what
 * stands in {braces} is filled in from what happened; a line that asks for
 * something nobody knows is not said (sim/life/gossip.ts). {price:sillen}
 * is what that board costs.
 *
 * Short, dry, warm: under 110 letters. No exclamation marks, except in
 * Pelle, and he uses capitals.
 */
import type { BoardId, BreakId, Medal, Post } from "../types";
import { boardOf } from "./boards";

/** Where he lives: the shack on the beach, x and z, m. */
export const HOME_AT: readonly [number, number] = [-68, -45];

export type Who =
  | "barbro" | "goran" | "fyren" | "siv" | "sven" | "radio" | "gun" | "dennis" | "olle" | "hotell"
  | "lena" | "ek" | "posten" | "lind" | "maja" | "pelle" | "blom" | "anders" | "rut" | "bjorn";

/** Their names as they stand on the phone, who they are, and a colour for the small round picture, light enough for the letter on it. */
export const CAST: Readonly<Record<Who, { name: string; does: string; dye: string }>> = {
  barbro: { name: "Barbro, Brädgården", does: "sells boards", dye: "#ff6f4e" },
  goran: { name: "Glass-Göran", does: "sells ice cream", dye: "#f7b7c5" },
  fyren: { name: "Fyren", does: "keeps the light", dye: "#fff1c9" },
  siv: { name: "Siv, twin", does: "likes it", dye: "#ffc65c" },
  sven: { name: "Sven, twin", does: "does not", dye: "#6d8fb0" },
  radio: { name: "Radio Saltvik", does: "is on the air", dye: "#ea5a50" },
  gun: { name: "Farmor Gun", does: "surfs", dye: "#37b7b0" },
  dennis: { name: "Dennis (visiting)", does: "is on holiday", dye: "#9bd36b" },
  olle: { name: "Fisk-Olle", does: "sells fish", dye: "#7fb4d6" },
  hotell: { name: "Hotell Utsikten", does: "has rooms", dye: "#c9a26b" },
  lena: { name: "Bagar-Lena", does: "bakes", dye: "#e8b06a" },
  ek: { name: "Doktor Ek", does: "is a doctor", dye: "#e9efe8" },
  posten: { name: "Posten", does: "carries letters", dye: "#f2cf3f" },
  lind: { name: "Fröken Lind", does: "teaches", dye: "#9c82c0" },
  maja: { name: "Tvätt-Maja", does: "washes", dye: "#a9d8e8" },
  pelle: { name: "Pelle, 9", does: "is nine", dye: "#ff9d3c" },
  blom: { name: "Kapten Blom", does: "was a captain", dye: "#5c8fdc" },
  anders: { name: "Klockar-Anders", does: "minds the bell", dye: "#b9853b" },
  rut: { name: "Rut i Byn", does: "lives on the water", dye: "#4f9a7a" },
  bjorn: { name: "Björn i trädet", does: "lives in a tree", dye: "#779b45" },
};

/** What somebody answers. How eager they are to: 0 when there is nothing else, 3 before anything else. */
export const CUES = {
  // on the water
  first: { about: "ride", eager: 3 },
  perfect: { about: "ride", eager: 3 },
  great: { about: "ride", eager: 3 },
  good: { about: "ride", eager: 2 },
  tidy: { about: "ride", eager: 1 },
  poor: { about: "ride", eager: 1 },
  again: { about: "ride", eager: 1 },
  barrel: { about: "ride", eager: 2 },
  long: { about: "ride", eager: 2 },
  big: { about: "ride", eager: 2 },
  fast: { about: "ride", eager: 2 },
  air: { about: "ride", eager: 2 },
  best: { about: "ride", eager: 2 },
  fell: { about: "ride", eager: 2 },
  wiped: { about: "ride", eager: 1 },
  float: { about: "life", eager: 2 },
  // on land
  ashore: { about: "land", eager: 3 },
  gold: { about: "land", eager: 3 },
  silver: { about: "land", eager: 2 },
  bronze: { about: "land", eager: 2 },
  rang: { about: "land", eager: 1 },
  /** The end of one route and no other, whatever came of it. */
  route: { about: "land", eager: 2 },
  dive: { about: "land", eager: 2 },
  flat: { about: "land", eager: 2 },
  ouch: { about: "land", eager: 1 },
  flow: { about: "land", eager: 1 },
  coins: { about: "land", eager: 1 },
  board: { about: "life", eager: 3 },
  clothes: { about: "life", eager: 2 },
  haircut: { about: "life", eager: 2 },
  whistle: { about: "life", eager: 0 },
  bell: { about: "life", eager: 1 },
  station: { about: "life", eager: 1 },
  photo: { about: "life", eager: 1 },
  slept: { about: "life", eager: 2 },
  talk: { about: "life", eager: 2 },
  hush: { about: "life", eager: 1 },
  party: { about: "life", eager: 3 },
  over: { about: "life", eager: 2 },
  rich: { about: "life", eager: 1 },
  // when nothing happens
  dawn: { about: "life", eager: 0 },
  morning: { about: "life", eager: 0 },
  noon: { about: "life", eager: 0 },
  afternoon: { about: "life", eager: 0 },
  golden: { about: "sea", eager: 0 },
  sunset: { about: "sea", eager: 0 },
  night: { about: "life", eager: 0 },
  set: { about: "sea", eager: 1 },
  sea: { about: "sea", eager: 0 },
  tip: { about: "tip", eager: 0 },
  life: { about: "life", eager: 0 },
} as const satisfies Record<string, { about: Post["about"]; eager: 0 | 1 | 2 | 3 }>;
export type Cue = keyof typeof CUES;

/** What is known at the moment: what has just happened, and what there is. */
export type Facts = {
  // what stands in braces
  wave?: string;
  score?: string;
  /** A little less than that: what somebody else would have given. */
  less?: string;
  seconds?: string;
  inside?: string;
  height?: string;
  kmh?: string;
  route?: string;
  time?: string;
  dive?: string;
  high?: string;
  count?: string;
  price?: string;
  thing?: string;
  found?: string;
  left?: string;
  minutes?: string;
  where?: string;
  board: string;
  money: string;

  // what is so
  hour: number;
  at?: BreakId | null;
  /** The route it is about, or the board or the piece of clothing. */
  id?: string;
  medal?: Medal | null;
  /** The ride it is about ended on his feet. */
  made?: boolean;
  /** That route, spot, name or place is on the island. */
  has(what: string): boolean;
  /** He has run it, been there, owns it. */
  did(what: string): boolean;
  rides: number;
  level: number;
  kronor: number;
  /** There is land under him to walk on, and people who see him. */
  landed: boolean;
  watched: boolean;
  /** He has something on his feet. */
  shod: boolean;
  /** The board he whistled for came over the water. */
  swam?: boolean;
};

export type Line = {
  on: Cue;
  who: Who;
  text: string;
  /** Somebody answers a moment later. */
  then?: readonly [Who, string];
  if?: (f: Facts) => boolean;
  /** Whenever this can be said it is said, and nothing in its place: there is one like that. */
  sure?: true;
};

const at = (id: BreakId) => (f: Facts) => f.at === id;
const about = (id: string) => (f: Facts) => f.id === id;
const near = (route: string) => (f: Facts) => f.has(`route:${route}`) && !f.did(`route:${route}`);
const there = (what: string) => (f: Facts) => f.has(what);
const wants = (id: BoardId) => (f: Facts) => f.landed && f.has(`board:${id}`) && !f.did(`board:${id}`);
/** The same of somebody who has the money for it, or has not. */
const can = (id: BoardId, has: boolean) => (f: Facts) => wants(id)(f) && f.kronor >= boardOf(id).price === has;

export const LINES: readonly Line[] = [
  // ---------------------------------------------------------------- the water
  { on: "first", who: "gun", text: "Somebody new out at {wave}. Stood up, looked surprised, stayed up. That is how it starts." },
  { on: "first", who: "pelle", text: "new surfer at {wave}. i saw him FIRST" },
  { on: "first", who: "radio", text: "A new surfer has been seen at {wave}. Description: wet, pleased." },

  { on: "perfect", who: "radio", text: "{score} at {wave}. We will now have a minute of waves." },
  { on: "perfect", who: "siv", text: "{score}.", then: ["sven", "I agree. Do not tell anybody."] },
  { on: "perfect", who: "gun", text: "{score}. All right. That is better than mine." },
  { on: "perfect", who: "fyren", text: "{score}. I had to sit down." },
  { on: "perfect", who: "pelle", text: "THE SURFER GOT {score}. i am never going to bed" },

  { on: "great", who: "fyren", text: "{score}. Seen from here." },
  { on: "great", who: "radio", text: "We interrupt the accordion for a {score} at {wave}." },
  { on: "great", who: "anders", text: "{score}. I would have rung the bell, but it is a long way up.", if: there("route:klocktornet") },
  { on: "great", who: "lind", text: "{score} at {wave}. The class was told to look at it and say nothing." },
  { on: "great", who: "lena", text: "{score} at {wave}. I have burnt a tray of buns and regret nothing." },
  { on: "great", who: "gun", text: "{score}. I have seen better. Once, and it was me." },
  { on: "great", who: "hotell", text: "{score} at {wave}. Guests with a sea view have been charged extra." },

  { on: "good", who: "siv", text: "{score}. I would have given more.", then: ["sven", "I would have given {less}."] },
  { on: "good", who: "gun", text: "{score} at {wave}. He bends his knees. Somebody raised him well." },
  { on: "good", who: "radio", text: "And from {wave}, a {score}. We have asked the sea for a comment." },
  { on: "good", who: "goran", text: "{score} at {wave}. The whole queue turned round. Nobody minded the melting." },
  { on: "good", who: "posten", text: "Stopped on the stairs for a {score} at {wave}. The post will be late. It was worth it." },
  { on: "good", who: "dennis", text: "{score} at {wave}. I have filmed all of it. Correction: I have filmed my thumb." },
  { on: "good", who: "olle", text: "{score} at {wave}. Sold two mackerel while people were looking the other way." },
  { on: "good", who: "barbro", text: "{score} on {board}. The board did some of that. I am only saying." },
  { on: "good", who: "blom", text: "A {score} at {wave}. I put my cup down for it." },

  { on: "tidy", who: "lind", text: "{score} at {wave}. Neat handwriting, few mistakes." },
  { on: "tidy", who: "siv", text: "Lovely ride at {wave}.", then: ["sven", "It was fine."] },
  { on: "tidy", who: "dennis", text: "Is one allowed to clap? {score}, I would say. I clapped inside." },
  { on: "tidy", who: "maja", text: "{score} at {wave}. No creases." },
  { on: "tidy", who: "ek", text: "{score} and both knees the right way round. My kind of ride." },

  { on: "poor", who: "sven", text: "A {score}. I have seen driftwood do that.", then: ["siv", "Not with that posture."] },
  { on: "poor", who: "pelle", text: "he stood on it the whole time. like furniture" },
  { on: "poor", who: "dennis", text: "He went past very slowly at {wave}. Nice man, I think." },
  { on: "poor", who: "gun", text: "A small one is also a wave. Nobody has to know." },

  { on: "again", who: "lind", text: "The same one again at {wave}. Repetition is how we learn. Eventually." },
  { on: "again", who: "goran", text: "That one again. I can draw it by now." },
  { on: "again", who: "posten", text: "The same wave all day pays less and less. I know. I deliver the same bills." },
  { on: "again", who: "barbro", text: "Again. There are three other waves out there, and they are all open." },

  { on: "barrel", who: "rut", text: "He went in at one end and I counted. {inside} seconds. Then I breathed out.", if: (f) => f.made === true },
  { on: "barrel", who: "blom", text: "{inside} seconds in the barrel. I have had shorter holidays." },
  { on: "barrel", who: "maja", text: "{inside} seconds inside the wave. I do the same with sheets and nobody claps." },
  { on: "barrel", who: "radio", text: "{inside} seconds inside. Reception was poor." },
  { on: "barrel", who: "pelle", text: "he was INSIDE it. {inside} seconds. i am going to do that when i am ten" },
  { on: "barrel", who: "gun", text: "{inside} seconds under the roof. It is quiet in there. That is what one goes for." },

  { on: "long", who: "posten", text: "{seconds} seconds on one wave. I could have done half of Klockgatan in that.", if: there("route:klocktornet") },
  { on: "long", who: "goran", text: "{seconds} seconds. That is a whole strawberry cone." },
  { on: "long", who: "blom", text: "{seconds} seconds at {wave}. We used to call that a crossing." },
  { on: "long", who: "hotell", text: "{seconds} seconds on one wave. A guest has asked whether it stops." },

  { on: "big", who: "gun", text: "{height} metres. I have told her to be nice to you.", if: at("mormor") },
  { on: "big", who: "ek", text: "{height} metres at {wave}. I have put the kettle on and the bandages out." },
  { on: "big", who: "blom", text: "{height} metres. We turned the boat round for less." },
  { on: "big", who: "fyren", text: "{height} metres. I felt that one in the stairs." },

  { on: "fast", who: "posten", text: "{kmh} km/h, on water. The moped has been told." },
  { on: "fast", who: "radio", text: "{kmh} km/h at {wave}. There is no sign out there, so it is legal." },

  { on: "air", who: "pelle", text: "he went ROUND. in the AIR. on purpose" },
  { on: "air", who: "sven", text: "He left the water.", then: ["siv", "And came back to it. Manners."] },
  { on: "air", who: "lind", text: "Turning in the air is not in the curriculum. I have written it in." },

  { on: "best", who: "barbro", text: "His best at {wave} so far, {score}. I keep a list. Everybody keeps a list." },
  { on: "best", who: "lind", text: "{score}, and a personal best at {wave}. Progress is noted." },

  { on: "fell", who: "sven", text: "{score} until the end. The end was wet.", then: ["siv", "The beginning was beautiful."] },
  { on: "fell", who: "ek", text: "Good ride, poor finish. Nothing broken. I counted from here." },
  { on: "fell", who: "lind", text: "{score}. An excellent essay. The last page is missing." },

  { on: "wiped", who: "goran", text: "There is no shame in it. The scoop falls for everybody." },
  { on: "wiped", who: "pelle", text: "he fell in. it was the best one today" },
  { on: "wiped", who: "gun", text: "Everybody falls. The clever ones do it where it is deep." },
  { on: "wiped", who: "maja", text: "Full wash, high spin. He came out clean." },
  { on: "wiped", who: "dennis", text: "He went under and came up again. Is that included?" },
  { on: "wiped", who: "olle", text: "He went down for a look. We have all been there. The fish live there." },

  { on: "float", who: "blom", text: "Found one of my glass floats, I hear. Keep it. I have forgotten which net." },
  { on: "float", who: "olle", text: "Glass floats: {found} found, {left} to go. I am not counting. I am counting.", if: (f) => f.left !== "0" },
  { on: "float", who: "blom", text: "All of them. Now I can stop pretending that I was not looking.", if: (f) => f.left === "0" },

  // ---------------------------------------------------------------- the land
  { on: "ashore", who: "dennis", text: "He walks as well." },
  { on: "ashore", who: "goran", text: "The surfer has come ashore. Dry land. One gets used to it, it does not go anywhere." },
  { on: "ashore", who: "pelle", text: "he has FEET" },

  { on: "gold", who: "anders", text: "{route} in {time}. Gold. Somebody rings as if he means it." },
  { on: "gold", who: "siv", text: "Gold on {route}.", then: ["sven", "There is a handrail, you know."] },
  { on: "gold", who: "radio", text: "Gold on {route}: {time}. The handrails have asked for a day off." },
  { on: "gold", who: "pelle", text: "{time} on {route}. i did it in four minutes with an ice cream" },
  { on: "silver", who: "lind", text: "{route}, {time}. Silver. Very good. See me about the corners." },
  { on: "silver", who: "sven", text: "Silver is gold with something to do tomorrow.", then: ["siv", "That was almost kind, Sven."] },
  { on: "bronze", who: "lena", text: "Bronze on {route}. It is the colour of a good bun." },
  { on: "bronze", who: "blom", text: "{route} in {time}. Bronze. The rest of us took the stairs." },
  { on: "rang", who: "anders", text: "He rang the bell on {route}. Not fast. But he rang it." },
  { on: "rang", who: "posten", text: "{time} on {route}. That is about what I take, with letters." },

  { on: "route", who: "lena", text: "Somebody ran over my roof. The flour came down like snow. It was rather pretty.", if: about("taken") },
  { on: "route", who: "maja", text: "There are footprints on my sheets. Good stride.", if: about("taken") },
  { on: "route", who: "posten", text: "He took my stairs. All of them. I have carried letters up those since 1998.", if: about("trapporna") },
  { on: "route", who: "anders", text: "A man climbed past the clock, on the outside. He nodded. Very polite.", if: about("klocktornet") },
  { on: "route", who: "hotell", text: "The pool is closed. Today it was used for something else. It looked good.", if: about("skalen") },
  { on: "route", who: "bjorn", text: "Visitor in the trees. Shoes off next time.", if: (f) => about("tradtopparna")(f) && f.shod },
  { on: "route", who: "bjorn", text: "Visitor in the trees. No shoes on. Somebody has brought him up well.", if: (f) => about("tradtopparna")(f) && !f.shod },
  { on: "route", who: "bjorn", text: "The aqueduct was built for water. It takes surfers as well.", if: about("akvedukten") },
  { on: "route", who: "ek", text: "He climbed a waterfall in order to jump off it. I have questions.", if: about("duschen") },
  { on: "route", who: "blom", text: "He went under the pier, over the pier and round my chair.", if: about("bryggan") },
  { on: "route", who: "rut", text: "Somebody crossed the village without using the boardwalk. The boardwalk is hurt.", if: about("stylta") },
  { on: "route", who: "blom", text: "The bell on the wreck. Nobody has rung that since the evening she stopped.", if: about("vraket") },
  { on: "route", who: "fyren", text: "Somebody was at the door. When I got down there was only a splash.", if: about("fyren") },
  { on: "route", who: "radio", text: "He came past our kitchen, and then past everything else. Genvägen in {time}.", if: about("genvagen") },
  { on: "route", who: "radio", text: "There is a man on our mast. Reception has never been better.", if: about("radiomasten") },
  { on: "route", who: "radio", text: "Traffic. One moped came down the mountain in {time}. The road is clear again.", if: about("serpentinen") },
  { on: "route", who: "posten", text: "That road is my round. I need most of a morning. He needed {time}. He had no parcels.", if: about("serpentinen") },

  { on: "dive", who: "lind", text: "A dive: {dive}. Toes together, for once." },
  { on: "dive", who: "blom", text: "{high} metres down and hardly a ring on the water. {dive}." },
  { on: "dive", who: "siv", text: "{dive} for that dive.", then: ["sven", "The splash was a four."] },
  { on: "flat", who: "ek", text: "That was {high} metres, flat. Water is soft, say people who have not done it." },
  { on: "flat", who: "pelle", text: "BELLY FLOP from {high} metres. i heard it" },
  { on: "flat", who: "olle", text: "Something landed. We all looked at each other." },

  { on: "ouch", who: "ek", text: "Roofs end. It is the main thing about them." },
  { on: "ouch", who: "lind", text: "Gravity: full marks." },
  { on: "ouch", who: "maja", text: "Heard a thud. Counted my flower pots. All there. It must have been him." },

  { on: "flow", who: "siv", text: "He never stops.", then: ["sven", "He will have to eat at some point."] },
  { on: "flow", who: "posten", text: "He does {count} things in a row and none of them is a letter box." },
  { on: "flow", who: "hotell", text: "Somebody just used the whole street, including the parts that are not the street." },

  { on: "coins", who: "goran", text: "So that is where all the coins went. We did wonder." },
  { on: "coins", who: "olle", text: "{count} coins in a row. I drop one, and I am bent down for a week." },

  { on: "board", who: "siv", text: "He has a new board.", then: ["sven", "There was nothing wrong with the old one."] },
  { on: "board", who: "gun", text: "New board. It takes three waves to say hello. Do not judge it on the first." },
  { on: "board", who: "barbro", text: "Bordet has gone home with somebody. It forgives. That is worth more than speed.", if: about("bordet") },
  { on: "board", who: "olle", text: "Somebody paid {price} kr for a herring and did not even get it from me.", if: about("sillen") },
  { on: "board", who: "lena", text: "He bought Potatisen. It goes with everything.", if: about("potatisen") },
  { on: "board", who: "lind", text: "He bought Lagom. Just the right decision.", if: about("lagom") },
  { on: "board", who: "siv", text: "He bought Tvillingarna. We should get a share.", then: ["sven", "We should get an apology."], if: about("tvillingarna") },
  { on: "board", who: "posten", text: "Blixten is sold. I have asked for one for the rounds. The Post says no.", if: about("blixten") },
  { on: "board", who: "gun", text: "He bought Mormors. Good. Now go out and see her.", if: about("mormors") },
  { on: "board", who: "radio", text: "Guldfisken is sold. We repeat: Guldfisken is sold. Barbro has sat down.", if: about("guldfisken"), sure: true },

  { on: "clothes", who: "barbro", text: "Sold {thing}. The mirror was used for longer than I had expected." },
  { on: "clothes", who: "dennis", text: "We have the same hat. I have decided to be happy about it.", if: about("halmhatt") },
  { on: "clothes", who: "ek", text: "Flipflops, on roofs. I shall be in my office.", if: about("flipflops") },
  { on: "clothes", who: "gun", text: "A wetsuit. In this water. Well, it is a nice cut.", if: about("vatdrakt") },
  { on: "clothes", who: "siv", text: "New glasses. Very cool.", then: ["sven", "It is brighter without them."], if: about("solglasogon") },
  { on: "clothes", who: "lena", text: "A jumper. On this island. I have an oven, and I do not own a jumper.", if: about("troja") },

  { on: "haircut", who: "siv", text: "He has had his hair cut.", then: ["sven", "The wind did it better."] },
  { on: "haircut", who: "maja", text: "New hair on the surfer. I would have used a bowl." },
  { on: "haircut", who: "pelle", text: "he has new HAIR. i did not know one could just do that" },

  { on: "whistle", who: "blom", text: "Somebody whistled and a board came swimming. I have known dogs who did less.", if: (f) => f.swam === true },
  { on: "whistle", who: "posten", text: "One whistle, and the board was there. The Post needs two days and an address.", if: (f) => f.swam === false },
  { on: "bell", who: "anders", text: "That was not the hour. But it was a nice ring." },
  { on: "bell", who: "sven", text: "Somebody rang.", then: ["siv", "It is not always for you, Sven."] },
  { on: "station", who: "radio", text: "Somebody changed the station. We are all the stations. Welcome back." },
  { on: "photo", who: "hotell", text: "A picture was taken. The view has agreed to it." },
  { on: "photo", who: "dennis", text: "Somebody else is taking pictures of the sea. I feel understood." },
  { on: "slept", who: "lena", text: "Good morning to the one in the hammock. I have been up since three.", if: (f) => f.hour < 12 },
  { on: "slept", who: "goran", text: "Somebody slept in a hammock while others sold ice cream. I am not bitter. A little.", if: (f) => f.hour > 12 },

  { on: "talk", who: "lena", text: "They talk about him in the queue. The queue is longer. I am for it." },
  { on: "talk", who: "hotell", text: "A guest asked if we have the surfer. We said he is in the area." },
  { on: "talk", who: "siv", text: "Everybody is talking about him.", then: ["sven", "I am not. This is not talking."] },
  { on: "hush", who: "sven", text: "It has been quiet.", then: ["siv", "He is resting. Artists do."] },
  { on: "hush", who: "olle", text: "Back to talking about fish. I have missed it." },
  { on: "party", who: "radio", text: "There is a party on the beach. Nobody knows who started it. Everybody knows who it is for." },
  { on: "party", who: "gun", text: "Party on the beach. I put my good shoes on, and took them off again. Sand." },
  { on: "party", who: "sven", text: "It is loud.", then: ["siv", "It is a party, Sven."] },
  { on: "over", who: "maja", text: "The party is over. I expect tablecloths." },
  { on: "over", who: "fyren", text: "Quiet on the beach again. It was a good one. I heard all of it from up here." },
  { on: "rich", who: "barbro", text: "He walks about with {money} kr in his shorts. I have dusted Guldfisken.", if: (f) => wants("guldfisken")(f) },

  // ---------------------------------------------------------------- the sea and the hour
  { on: "dawn", who: "gun", text: "Up before the sun. The sea does not mind. The knees do." },
  { on: "dawn", who: "lena", text: "First trays out. It is dark, and it smells of cardamom." },
  { on: "dawn", who: "fyren", text: "Putting it out. The sun can take over from here." },
  { on: "morning", who: "lind", text: "First lesson: looking at the sea. Everybody passed." },
  { on: "morning", who: "hotell", text: "Breakfast with a view. The view is included. The pool is not.", if: there("route:skalen") },
  { on: "morning", who: "posten", text: "Four streets on top of each other. Whoever drew this town did not carry letters.", if: there("route:klocktornet") },
  { on: "morning", who: "olle", text: "Fish is best in the morning. In the afternoon it is a conversation." },
  { on: "noon", who: "goran", text: "Noon. Strawberry is holding. Vanilla has lost its shape." },
  { on: "noon", who: "anders", text: "The clock in the tower is wrong twice a day. This was one of them.", if: there("route:klocktornet") },
  { on: "noon", who: "dennis", text: "Put my towel out at seven. It is still there. I am proud of it." },
  { on: "afternoon", who: "maja", text: "Everything is dry by four. It is the best thing about this island." },
  { on: "afternoon", who: "ek", text: "No patients today. I have bandaged a chair." },
  { on: "golden", who: "siv", text: "This light.", then: ["sven", "It is the same sun."] },
  { on: "golden", who: "hotell", text: "The golden hour has started. Guests are asked to be quiet about it." },
  { on: "golden", who: "dennis", text: "Took forty pictures of the same sea. It was not the same sea." },
  { on: "sunset", who: "blom", text: "There it goes. Every evening, and nobody ever claps. I just did." },
  { on: "sunset", who: "fyren", text: "Lighting up." },
  { on: "night", who: "radio", text: "This is the night programme. It is mostly the sea." },
  { on: "night", who: "fyren", text: "All quiet. I write that every night. It is my favourite sentence." },
  { on: "night", who: "lena", text: "The dough is resting. One of us should." },
  { on: "night", who: "siv", text: "Stars.", then: ["sven", "The same ones."] },
  { on: "night", who: "rut", text: "Lamps on. The water has them too.", if: there("route:stylta") },
  { on: "night", who: "bjorn", text: "At night the trees sound like somebody thinking.", if: there("route:tradtopparna") },

  { on: "set", who: "radio", text: "Bigger ones on their way to {wave}, there in {minutes}. The sea told us itself." },
  { on: "set", who: "gun", text: "Good set at {wave} in {minutes}. I have it from my elbow." },
  { on: "set", who: "blom", text: "The big ones reach {wave} in {minutes}. I would be there. I would be there sitting down." },
  { on: "sea", who: "blom", text: "Swell from the south, as ever. They come in sevens. Wait for the end of the count." },
  { on: "sea", who: "fyren", text: "South swell. Thirteen seconds between them. Time enough for a thought." },
  { on: "sea", who: "radio", text: "Plask is soft, Strupen is hollow, Långdans is long. Mormor is Mormor. That was the forecast." },
  { on: "sea", who: "gun", text: "She stands up out of nowhere, that one. One has to like that in a wave." },

  // ---------------------------------------------------------------- worth going to look at
  { on: "tip", who: "gun", text: "In front of a hollow one: lean back and wait. The roof comes by itself." },
  { on: "tip", who: "gun", text: "Down the face for speed, up it for points. The rest is hair." },
  { on: "tip", who: "barbro", text: "Bordet is {price:bordet} kr. It catches everything. Beginners never admit that they love it.", if: can("bordet", false) },
  { on: "tip", who: "barbro", text: "Somebody surfs with {money} kr in his shorts. I have a wall full of boards. I only mention it.", if: can("bordet", true) },
  { on: "tip", who: "barbro", text: "Small waves and slow ones, that is what Sillen likes. {price:sillen} kr. It is looking at me.", if: wants("sillen") },
  { on: "tip", who: "barbro", text: "Somebody asked what Guldfisken costs. I said it. They sat down. {price:guldfisken} kr.", if: wants("guldfisken") },
  { on: "tip", who: "barbro", text: "A board that is left behind comes when one whistles. I trained them myself.", if: (f) => f.landed },
  { on: "tip", who: "dennis", text: "Ran into the water with the board under my arm and was up on it. Nobody saw. It was perfect.", if: (f) => f.landed },
  { on: "tip", who: "blom", text: "I lost a glass float once: {where}. If anybody should happen to go by." },
  { on: "tip", who: "goran", text: "There are coins up on the roofs. Nobody knows why. I know that some of them are mine.", if: there("route:taken") },
  { on: "tip", who: "anders", text: "Walk past the flag on the promenade and the clock starts. It ends with a bell. Things should.", if: near("trapporna") },
  { on: "tip", who: "maja", text: "One can go along all of Storgatan without touching it. The way up begins behind Brädgården.", if: near("taken") },
  { on: "tip", who: "anders", text: "From my bell there is a line all the way down to the beach. I take the stairs.", if: near("klocktornet") },
  { on: "tip", who: "hotell", text: "The pool has been empty since 1986. The walls are very smooth. Make of that what you like.", if: near("skalen") },
  { on: "tip", who: "bjorn", text: "The path up into the trees starts where Skolgatan stops. Mind the gaps. They are the point.", if: near("tradtopparna") },
  { on: "tip", who: "posten", text: "The aqueduct is broken in four places. Water stopped using it. That leaves room.", if: near("akvedukten") },
  { on: "tip", who: "ek", text: "The shower in Grytan falls 17 metres. It is deep under it. I measured. No path goes there: I took the boat.", if: near("duschen") },
  { on: "tip", who: "blom", text: "There is more pier under the pier than on top of it. Children know.", if: near("bryggan") },
  { on: "tip", who: "rut", text: "In Byn one can go from hut to hut and never touch the boardwalk. There is a flag for it.", if: near("stylta") },
  { on: "tip", who: "blom", text: "The wreck still has her bell. It is at the top, where bells go. One swims out, or one has a board.", if: near("vraket") },
  { on: "tip", who: "fyren", text: "The path round the light is open. So is the drop.", if: near("fyren") },
  { on: "tip", who: "radio", text: "To town by road: a quarter of an hour. By Genvägen: about a minute. It is not a road.", if: near("genvagen") },
  { on: "tip", who: "radio", text: "Our mast is 42 metres. There is a ladder. We cannot recommend it, and we cannot look away.", if: near("radiomasten") },
  { on: "tip", who: "hotell", text: "The best view on the island is not ours. It is up the road, and it is also called Utsikten.", if: (f) => f.has("place:utsikten") && !f.did("place:utsikten") },
  { on: "tip", who: "lind", text: "People pay best when they are watching. It is the same with school plays.", if: (f) => f.watched },
  { on: "tip", who: "lena", text: "There is a hammock by the shack on the beach. One lies down by day and gets up in the evening.", if: there("spot:hammock") },

  // ---------------------------------------------------------------- just life
  { on: "life", who: "maja", text: "The cats are elsewhere again. The bowls are not.", if: (f) => f.landed },
  { on: "life", who: "siv", text: "We have lived here all our lives.", then: ["sven", "So far."] },
  { on: "life", who: "hotell", text: "Room four asks if the sea can be turned down. We have asked." },
  { on: "life", who: "pelle", text: "counted all the stairs. lost count at the ice cream" },
  { on: "life", who: "blom", text: "I was a captain for forty years. Now I sit. It is the same view, only it stays where it is." },
  { on: "life", who: "lind", text: "Pelle has written an essay about the surfer. It is mostly drawings.", if: (f) => f.rides > 2 },
  { on: "life", who: "bjorn", text: "Somebody asked for my address. Third tree.", if: there("route:tradtopparna") },
  { on: "life", who: "rut", text: "The house stands on legs. It has better posture than I have.", if: there("route:stylta") },
  { on: "life", who: "radio", text: "Lost: one left flipflop. Found: one left flipflop. Not the same one." },
  { on: "life", who: "dennis", text: "Day four. I have learned three words. All of them are glass." },
  { on: "life", who: "goran", text: "For our visitors: glass is ice cream. What is in the windows is also glass. Do not mix them up." },
  { on: "life", who: "olle", text: "The sign says Fisk. People still ask what I sell.", if: (f) => f.landed },
  { on: "life", who: "lena", text: "Sold out of buns. There were eleven, and I am one person." },
  { on: "life", who: "anders", text: "Oiled the bell. It rang by itself, out of gratitude." },
];

// ---------------------------------------------------------------- over the counter

export const KEEPER = "Barbro";

/** When the money is not enough. % is how much is missing. */
export const SHORT: readonly string[] = [
  "You are % kr short. It is not going anywhere.",
  "% kr to go. I have not seen you looking.",
  "Nearly. % kr more. The sea pays, I hear.",
  "% kr missing. Come back wet and proud.",
  "I could put it aside. But then everybody would want that. % kr.",
];

/** When it is. % is what the board is called. */
export const SOLD: readonly string[] = [
  "% is yours. Rinse it in fresh water. Nobody does.",
  "%. Good choice. I say that about all of them, and I mean it each time.",
  "So long, %. Write.",
  "There. % has been looking at the door for weeks.",
];
/** When it is the one in the glass case. What comes of it is on the radio (LINES, "board"). */
export const SOLD_LAST = "%. I never wrote a receipt for that one. I have to sit down.";

/** The shop is open all night, and she is not. Then the same stands on a note on the counter, which has thought of everything. */
export const AWAY: { short: readonly string[]; sold: readonly string[]; last: string } = {
  short: [
    "Back soon. You are % kr short. I can tell from here.",
    "Back soon. Bring % kr more. And a towel.",
    "Back soon. The till has not gone anywhere. It says % kr more.",
  ],
  sold: [
    "Back soon. % is yours. The others need not know.",
    "Back soon. % is a good choice. It says so on all my notes.",
    "Back soon. Say goodbye to % for me. I am not good at it.",
  ],
  last: "Back soon. If % is gone, I am sitting down somewhere.",
};

/** What people say when they are spoken to: by the note of their spot. Nobody in the list says what stands under "". */
export const CHATS: Readonly<Record<string, readonly string[]>> = {
  Barbro: [
    "Touch them. That is what they are for.",
    "Bordet for learning, Lagom for living, Guldfisken for looking at.",
    "The old one is fine too. I only sell the others.",
    "Resin, foam, patience. In that order.",
    "They ride differently. That is the whole point. Try one and hate it.",
  ],
  "Glass-Göran": ["Strawberry, vanilla, or the brown one.", "It melts at the same speed for everybody. That is democracy.", "Glass. It means ice cream. I have a sign."],
  "Farmor Gun": ["Bend your knees and think of nothing.", "Mormor and I are the same age. She is in better shape.", "Falling is free. Do more of it."],
  "Kapten Blom": ["They come in sevens. Count.", "I would come along, but I am sitting.", "The best boat is somebody else’s."],
  "Fisk-Olle": ["Fresh. It looked at me this morning.", "I have mackerel, and opinions."],
  "Bagar-Lena": ["Cardamom. There is no other kind.", "I get up at three. The rest of you are a rumour."],
  "Doktor Ek": ["Keep moving when you land, and you roll. Stop, and you meet me.", "Show me the knee. Lovely knee. Carry on."],
  "Fröken Lind": ["Shoulders back. Good. Now jump off that.", "We have a word for people who run on roofs. It is pupils."],
  "Tvätt-Maja": ["Those feet. I am not saying anything.", "Not on the sheets."],
  "Pelle": ["i can hold my breath for ONE HUNDRED", "do the one where you go round"],
  "Klockar-Anders": ["It is wrong twice a day. In between it is only uncertain.", "Ring it if you like. That is what it does."],
  "Rut": ["Sit down. Or fall in. Both are fine here.", "No cellar, no damp."],
  "Björn": ["Third tree. You found it.", "One gets used to the height. Then one gets used to being used to it."],
  "Radio Saltvik": ["You are not on the air. Now you are. Now you are not.", "We play what we have. We have an accordion."],
  "Siv and Sven": ["Siv: You look fast. Sven: He is standing still.", "Sven: We were here first. Siv: We are here every day, Sven.", "Siv: Sit down with us. Sven: There is no room. Siv: There is room."],
  "Dennis": ["Is this yours? Is any of this somebody’s? It is all so nice.", "I have been here four days. I feel local. Where is the toilet?", "Glass. See? I can say it."],
  "Posten": ["Nothing for you today. No bills either. Be glad.", "Up is worse than down. Down is worse for the knees."],
  "Hotell Utsikten": ["We have rooms. All of them look at the sea. It looks back.", "The pool? No. But do have a look."],
  "Fyrvaktaren": ["Mind your head. And the edge. In that order.", "It goes round. That is all it does, and people love it.", "I write down every ship. It is a thin book."],
};

/** Who it is, by what is written at the place where somebody stands. Null when that is no name: then he is somebody. */
export function personOf(note: string | undefined): string | null {
  if (!note) return null;
  return Object.keys(CHATS).find((k) => note === k || note.startsWith(`${k},`) || note.startsWith(`${k} `)) ?? null;
}

/** What people say whom nobody has given a name: at some places it is about the place, and everywhere else it is about anything. */
export const TOPICS: Readonly<Record<string, readonly string[]>> = {
  "": [
    "Morning. Or whatever it is.",
    "Mind the edge. It is a good edge, but it ends.",
    "I saw you out there. I saw somebody, anyway.",
    "We are not gossiping. We are comparing notes.",
    "If you see a cat, tell it there is food.",
    "Go on, we had just finished. We had not.",
    "My cousin surfed once. Once.",
    "There are stairs. Nobody uses them either.",
    "People land here now and then. We have stopped looking up.",
    "They say the big one is coming. They have said so since I was four.",
    "I live on an island and I do not swim. There. Now you know.",
    "You have sand behind your ear. Both of them.",
    "I am waiting for somebody. He is not late, he is from here.",
    "Is it true that one can breathe in there, inside the wave? Do not tell my mother.",
    "Everything here is down, and then it is up again.",
    "We used to have a clock for that. Now we have the smell of coffee.",
    "I would help you, but I have sat down.",
    "Somebody ran over my roof. Good rhythm.",
    "He has a hat, so I believe him.",
    "My grandmother swam to the lighthouse. She did not fancy the way back, so she stayed.",
    "Nice weather. It always is, it gets on one’s nerves.",
    "Every board has a story. Most of them end on the reef.",
    "One does not hurry here. One arrives.",
    "I have opinions about the harbour. Have you got an hour?",
  ],
  library: ["Take one. Put one back. It need not be the same one.", "The end is missing in most of them. We write new ones.", "Quiet. Not for the books. Somebody is asleep on the poems."],
  forest: ["It sways. That is how you know it is alive.", "We came up for a summer. Nobody has found a reason to come down.", "Coffee is upstairs. Everything is upstairs."],
  bar: ["We close when the last one goes. Nobody has gone.", "Orange. It is that, or orange.", "Sit on the outer one, you see the sea from there. Fall off, and you are in it."],
  bait: ["The bait is for the fish. The ice is for the bait. The advice is free.", "My advice is to go out before it blows. It does not blow. So go."],
  fish: ["By weight or by mood. I would go by mood.", "This one? He is not for sale, he works here."],
  tickets: ["One ticket. It costs nothing, but you must have one.", "The sauna is through there. In this heat, yes."],
  coffee: ["Black, or black. The milk is ashore.", "It is strong. The posts are not, so drink it standing still."],
  string: ["We have string. What was the question?", "Everything, and string. Mostly string."],
  pottery: ["That one leans. They all lean. It is called a style.", "Touch it and it is yours. That is how I sell them."],
  waffles: ["With jam, or with jam. It comes from up the hill.", "The first one always goes wrong. I eat that one myself."],
  fruit: ["Oranges. They fall by themselves, I only stand under them.", "Touch it before you take it. No, not that hard."],
  lemons: ["Lemons. For fish, and for people who smile too much.", "They are sour. I am not, whatever they say."],
};
const TOPIC_WORDS: readonly (readonly [RegExp, string])[] = [
  [/\blibrary\b/i, "library"], [/\bforest\b/i, "forest"], [/\bbar(en)?\b/i, "bar"], [/\bbait\b/i, "bait"], [/\bfish\b/i, "fish"],
  [/\btickets?\b/i, "tickets"], [/\bcoffee\b|\bkafé\b/i, "coffee"], [/\bstring\b/i, "string"], [/\bpottery\b/i, "pottery"],
  [/\bwaffles?\b/i, "waffles"], [/\bfruit\b/i, "fruit"], [/\blemons?\b/i, "lemons"],
];
/** What it is about, by what is written there. */
export const topicOf = (note: string | undefined): string => (note ? (TOPIC_WORDS.find(([word]) => word.test(note))?.[1] ?? "") : "");

/** Through a closed door, when he knocks. */
export const KNOCKS: readonly string[] = [
  "Nobody is home, says somebody.",
  "Put it on the step.",
  "Not now. The potatoes are boiling.",
  "Come back yesterday. We were home then.",
  "Who is it? No, do not say. Let me guess.",
  "We have one already. Whatever it is.",
  "The cats are not in here either.",
  "It is the next door. It is always the next door.",
];
