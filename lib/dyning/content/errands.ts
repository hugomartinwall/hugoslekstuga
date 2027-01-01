/**
 * What people want from him: who, what, where to, what it pays, and every
 * word that is said about it.
 *
 * Nobody hands out work. Somebody has a thing that ought to be somewhere
 * else, and he happens to come by. He is not asked whether he wants to: it
 * is in his bag, and the small map shows where. If he forgets it, that is
 * how things are; somebody says so the next morning, and not unkindly. And
 * whoever gave it to him takes it back, if he comes and says so.
 *
 * The same rule as in feed.ts: what they say is so. A place is described
 * the way it lies, a number is the number. Short, dry, warm, under 110
 * letters, no exclamation marks. How it goes is sim/errands/.
 */
import type { RideEvent, V3 } from "../types";
import { CAST, type Who } from "./feed";

/** What sticks out of his bag. */
export type Thing = "wax" | "cones" | "buns" | "record" | "parcel" | "letter" | "cap" | "cat";
export type CarryId = "wax" | "cones" | "buns" | "record" | "parcel" | "letter";
export type ErrandId = CarryId | "cap" | "cat" | "proof" | "noon" | "twins";

/** From this share of what he set out with (0..1) on, these words. The best first; {left} and {count} are filled in. */
export type ByLeft<T extends readonly unknown[] = readonly [text: string]> = readonly (readonly [from: number, ...said: T])[];

/** What all of them have. */
type Wish = {
  id: ErrandId;
  /** Who wants it: the colour on the map is theirs, and what `say` calls them. */
  who: Who;
  voice: string;
  dye: string;
  /** Where one talks to them: the id of a spot. */
  from: string;
  /** So many errands must he have run before they think of asking him. */
  after: number;
  /** Called out when he comes by; written on the phone when nobody has come by; and what they say when it is another day. */
  call: string;
  wish: string;
  ask: readonly [first: string, again: string];
  where: string;
};

/** He will not, after all: what the key says at the one who asked him, when he has been told twice, and what they say to that. It has to fit on a thumb's key: twenty letters. */
type No = { no: { key: string; said: string } };

/** Something to be carried from one to another. */
export type Carry = Wish & No & {
  id: CarryId;
  to: string;
  thing: Exclude<Thing, "cap" | "cat">;
  /** So many of them: or, of one thing, how whole it is. What a hard fall takes, and what the sea does when he goes under. */
  count: number;
  tumble: number;
  wet: number;
  /** It goes by itself: the first after so long, s, and then one each so often. */
  melts?: { after: number; each: number };
  /** Within so many seconds it is quick, and that is worth something. */
  quick?: { within: number; more: number };
  /** Never fewer than this, whatever he does. */
  least: number;
  /** Said when some of it is gone: by a fall, by water, by itself, and by itself while he lay in a hammock. */
  lost?: { fall: string; wet: string; melt?: string; slept?: string };
  /** Under the small map: what, and how it stands. */
  line: string;
  stands(left: number): string;
  /** What the action key does with it there, when somebody is there and when nobody is. */
  give: string;
  leave: string;
  pay(left: number): number;
  thanks: ByLeft;
  /** An hour later, on the phone. And when he never came. */
  later: ByLeft<readonly [who: Who, text: string]>;
  forgot: readonly [who: Who, text: string];
};

const dyeOf = (who: Who): string => CAST[who].dye;

export const CARRIES: readonly Carry[] = [
  {
    id: "wax", who: "barbro", voice: "Barbro", dye: dyeOf("barbro"), from: "prata-barbro", to: "prata-gun", after: 0,
    thing: "wax", count: 1, least: 1, tumble: 0, wet: 0,
    call: "You, with the hair. Have you got a minute?",
    wish: "Gun has gone down to the beach without her wax. Again.",
    ask: ["Gun is on the beach without her wax. She says she does not need it. She does.", "She has used it up. She says she has not. Here."],
    where: "Down by the water. She will say she does not know what it is for.",
    no: { key: "Give the wax back", said: "Then it stays on my counter. She says she does not need it anyway." },
    line: "Wax to Farmor Gun",
    stands: () => "",
    give: "Give her the wax",
    leave: "Leave the wax",
    pay: () => 60,
    thanks: [[0, "I do not need it. Put it there. No, closer."]],
    later: [[0, "barbro", "Gun has wax again. She calls it a present. She does not say from whom."]],
    forgot: ["gun", "Has anybody seen my wax. Not that I need it."],
  },
  {
    id: "cones", who: "goran", voice: "Glass-Göran", dye: dyeOf("goran"), from: "prata-glass", to: "kallbad-5", after: 1,
    thing: "cones", count: 4, least: 0, tumble: 1, wet: 4,
    melts: { after: 52, each: 14 },
    lost: { fall: "One cone fewer. It landed the way they do.", wet: "There is sea in the cones now.", melt: "One of the cones has given up.", slept: "You slept. The cones did not." },
    call: "You look fast. Are you fast?",
    wish: "The bath house has rung about four cones. I sell ice cream, not legs. Is anybody going that way?",
    ask: ["Four cones for the bath house. They melt. That is the whole problem with ice cream.", "Four more. They say the last ones were nearly ice cream."],
    where: "Out on the pier, all the way. Do not fall. They fall first.",
    no: { key: "Give the cones back", said: "The bath house can wait. It does not melt." },
    line: "Cones to the bath house",
    stands: (n) => (n === 0 ? "four sticks" : `${n} left`),
    give: "Hand over the cones",
    leave: "Leave the cones",
    pay: (n) => (n === 0 ? 15 : 40 + 30 * n),
    thanks: [
      [1, "Four. And they are still cold. Who are you?"],
      [0.7, "Three, and a puddle. Somebody will have the puddle."],
      [0.4, "Two. There are four of us. We will not speak of it."],
      [0.2, "One. We will draw straws. You brought the straws, too."],
      [0, "Four cones with nothing in them. I like the crunch."],
    ],
    later: [
      [1, "goran", "Four out of four, all the way out on the pier. I did not know it could be done."],
      [0.2, "goran", "{left} out of {count} got there. The gulls had the rest. They sent their regards."],
      [0, "goran", "They say it was very nice, what they saw of it."],
    ],
    forgot: ["goran", "Four cones left here yesterday. I hope somebody had them."],
  },
  {
    id: "buns", who: "lena", voice: "Bagar-Lena", dye: dyeOf("lena"), from: "prata-bageri", to: "tree_library_talk", after: 1,
    thing: "buns", count: 40, least: 1, tumble: 5, wet: 10,
    lost: { fall: "Five buns went on without you.", wet: "Ten buns are swimming. They are better at it than one would think." },
    call: "Are your hands clean? Never mind. Come here.",
    wish: "Forty buns for the library, and nobody going up. They will be reading on an empty stomach.",
    ask: ["Forty buns for the library, up in the trees. They read all day and forget to eat.", "Forty again. They say the crumbs help them find the page."],
    where: "West, in the forest, and then up. A hard fall costs five. I have counted.",
    no: { key: "Give the buns back", said: "They can wait up there. They are in the middle of a chapter." },
    line: "Buns to the treetops",
    stands: (n) => `${n} left`,
    give: "Hand over the buns",
    leave: "Leave the buns",
    pay: (n) => 40 + 4 * n,
    thanks: [
      [1, "Forty of forty. Quiet, please. I am clapping on the inside."],
      [0.6, "{left} of {count}. The birds say thank you."],
      [0.3, "{left} of {count}. We will cut them in half and say nothing."],
      [0, "{left} of {count}. I have read about buns. This is nearly as good."],
    ],
    later: [
      [1, "bjorn", "Forty buns came up here, and all of them round. I have never seen that before."],
      [0.04, "bjorn", "The birds down here are fat today. The library got {left} buns."],
      [0, "bjorn", "The birds down here are fat today. The library got one bun. It is on display."],
    ],
    forgot: ["bjorn", "The library had toast. Nobody complained. It is a library."],
  },
  {
    id: "parcel", who: "posten", voice: "Posten", dye: dyeOf("posten"), from: "prata-posten", to: "fyrvaktaren", after: 2,
    thing: "parcel", count: 1, least: 1, tumble: 0, wet: 0,
    quick: { within: 170, more: 80 },
    call: "You are going west. Everybody does, sooner or later.",
    wish: "A parcel for the light. It has been on its way since Tuesday. So have my knees.",
    ask: ["A parcel for the light. It has been on its way since Tuesday.", "Another one for the light. He has started ordering things."],
    where: "West along the shore, until there is no more shore. By foot, by board, by moped. I do not ask.",
    no: { key: "Give the parcel back", said: "Then it stays with me a little longer. It is post. It is used to that." },
    line: "Parcel to the light",
    stands: () => "",
    give: "Hand over the parcel",
    leave: "Leave the parcel",
    pay: () => 220,
    thanks: [
      [1, "Already? I had only just begun to wait."],
      [0, "Since Tuesday. That is quick, for Posten."],
    ],
    later: [
      [1, "fyren", "A parcel has come. It is a light bulb. Somebody has a sense of humour, and it is the post."],
      [0, "fyren", "The parcel is here. A light bulb. I have put it with the others."],
    ],
    forgot: ["posten", "The parcel for the light is back with me. It likes it here."],
  },
  {
    id: "record", who: "radio", voice: "", dye: "#e8862e", from: "baren-ord", to: "radio-prat", after: 3,
    thing: "record", count: 3, least: 0, tumble: 1, wet: 1,
    lost: { fall: "That was you, or it was the record.", wet: "Records do not swim. This one has now." },
    call: "",
    wish: "The bar has a record of ours. The only one. If somebody is coming up the mountain anyway.",
    ask: ["This is the only copy. Radio Saltvik wants it, and they are up where the mast is.", "The other side of it. They forgot that it has one."],
    where: "Up the mountain. Fall on anything else, but not on that.",
    no: { key: "Give the record back", said: "Then it stays in the bar. Most things do." },
    line: "Record to Radio Saltvik",
    stands: (n) => (n >= 3 ? "not a scratch" : n === 2 ? "one scratch" : n === 1 ? "two scratches" : "mostly scratches"),
    give: "Hand over the record",
    leave: "Leave the record",
    pay: (n) => 180 + 40 * n,
    thanks: [
      [1, "Not a scratch. We are putting it on. Now. Stand still and listen."],
      [0.6, "It skips a little. So does the presenter. We are putting it on."],
      [0, "It skips. We will call it the new version. We are putting it on."],
    ],
    later: [
      [1, "radio", "That was the only copy, carried up the mountain by hand. It is ours now. We will wear it out."],
      [0, "radio", "What you heard was no fault in your set. It is a scratch. We are fond of it."],
    ],
    forgot: ["radio", "We were going to play a record yesterday. We hummed it."],
  },
  {
    id: "letter", who: "rut", voice: "Rut", dye: dyeOf("rut"), from: "byn-1", to: "flaskpost-lucka", after: 3,
    thing: "letter", count: 1, least: 1, tumble: 0, wet: 0,
    quick: { within: 100, more: 40 },
    call: "Do you swim? You look as if you do.",
    wish: "I have a letter for the bottle post, and it is a long way to row for one letter.",
    ask: ["A letter for the bottle post. It is in a bottle, so it may get wet. You, too.", "One more letter. No, the first one has not been answered. It has been a day."],
    where: "The hatch, on the skerry out there, south east. They take it from there. Nobody knows where to.",
    no: { key: "Give the letter back", said: "It is in a bottle. It keeps." },
    line: "Letter to the bottle post",
    stands: () => "",
    give: "Hand in the bottle",
    leave: "Leave the bottle",
    pay: () => 140,
    thanks: [
      [1, "Express, then. It will be thrown in from the high side."],
      [0, "To whoever finds it. That is the commonest address we have."],
    ],
    later: [[0, "rut", "I have posted a letter. It can take eleven years. I have made coffee."]],
    forgot: ["rut", "My letter is still on the island, I hear. So am I. No hurry."],
  },
];

// ---------------------------------------------------------------- the cap

export type Find = {
  id: string;
  /** What it is on the picture. */
  model: "cap" | "mug" | "duck" | "log";
  /** Where it hangs or stands, m, and which way it is turned: on the wheel, on the barrel, on the chair and in the last of the tubs (scripts/dyning/blender/coast.py). */
  p: V3;
  yaw: number;
  /** The place (its id) where somebody else would sit or lie on it: as long as it is there, nobody does. */
  seat?: string;
  /** And where he puts it when the captain has gone home: the cap over the corner of his bench, the rest at that end of the seat, for somebody may sit in the middle. */
  bench: { p: V3; yaw: number };
  take: string;
  said: string;
  /** What he says when he gets it back, after the cap. */
  back: string;
};

/** Which way is up on board: she leans. */
export const ABOARD_UP: V3 = [-0.11, 0.978, -0.177];

/** What is given back at a door where nobody may be: what the key says then, what the note there says, and who writes when it has been found. */
type Left = { leave: string; note: string; found: readonly [Who, string] };

export const CAP: Wish & No & Left & { line: string; home: string; pay: number; each: number; give: string; thanks: string; finds: readonly Find[]; later: readonly [Who, string]; forgot: readonly [Who, string] } = {
  id: "cap", who: "blom", voice: "Kapten Blom", dye: dyeOf("blom"), from: "prata-kapten", after: 2,
  call: "You have a board. I have a question.",
  wish: "It is windy up here without a cap. I know where it is, too.",
  ask: ["My cap is still on board Sigrid. I left in a hurry, in '61. One does.", "I have been thinking. There was a second cap. For Sundays."],
  where: "The wreck, on the reef, south east. In the wheelhouse. I hung it on the wheel.",
  no: { key: "Tell him not today", said: "It has waited since '61. It can wait some more." },
  line: "The captain's cap, in the wreck",
  home: "The cap to Kapten Blom",
  pay: 240,
  each: 40,
  give: "Give him the cap",
  leave: "Hang up the cap",
  note: "Back soon. Hang it on the bench. The money is under the stone.",
  thanks: "It fits. So it was not the cap that had shrunk.",
  finds: [
    { id: "cap", model: "cap", p: [307.9, 7.2, 355.59], yaw: 2.06, bench: { p: [122.4, 5.45, -83.5], yaw: 0.35 }, take: "Take the captain's cap", said: "It hangs on the wheel. Of course it does.", back: "" },
    { id: "mug", model: "mug", p: [309.63, 6.86, 356.91], yaw: 0.7, bench: { p: [122.38, 5.11, -83.1], yaw: 0.9 }, take: "Take the tin mug", said: "A tin mug. It says SIGRID. There is still a ring in it.", back: "My mug. I left coffee in it. I see that somebody has had it." },
    { id: "log", model: "log", p: [306.3, 5.71, 355.3], yaw: 1.46, seat: "vrak-rorhytt", bench: { p: [122.15, 5.11, -83.2], yaw: 1.4 }, take: "Take the log book", said: "The log. The last line says: Fog. Soup.", back: "The log. It was good soup." },
    { id: "duck", model: "duck", p: [302.55, 5.17, 355.94], yaw: -0.4, seat: "vrak-badkar", bench: { p: [121.96, 5.11, -83.1], yaw: 0.3 }, take: "Take the rubber duck", said: "A rubber duck. The only one who stayed on board.", back: "And the duck. I always said that he would make it." },
  ],
  later: ["blom", "I have a cap again. People have started asking me about the weather."],
  found: ["blom", "My cap hung on the bench. It fits. So it was not the cap that had shrunk."],
  forgot: ["blom", "The cap can stay where it is. It has the better view."],
};

// ---------------------------------------------------------------- the cat

/** Where she may be sitting: always at an edge one sees from the street, always within two steps of where one can run (the route Taken, and the one up the bell tower). `where` is how one says it. */
export type Roof = { p: V3; yaw: number; where: string };

export const CAT: Wish & No & Left & { line: string; left: string; waits: string; home: string; pay: number; lift: string; lifted: string; huff: string; fell: string; wet: string; give: string; thanks: ByLeft; roofs: readonly Roof[]; later: readonly [Who, string]; forgot: readonly [Who, string] } = {
  id: "cat", who: "maja", voice: "Tvätt-Maja", dye: dyeOf("maja"), from: "prata-tvatt", after: 0,
  call: "Have you seen a cat? Grey. Cream in front. Looks disappointed.",
  wish: "Skorpan is on a roof again. She can get down. She wants to be fetched.",
  ask: ["Skorpan is on a roof again. She can get down. She wants to be fetched.", "She is up there again. I think she likes the lift."],
  where: "Somebody has seen her {where}.",
  no: { key: "Tell her not today", said: "Then she stays out a little longer. She will say it was her own idea." },
  line: "Skorpan is on a roof",
  /** When she has got out of his bag on the way: under the map, and said by Maja. */
  left: "Skorpan is where you left her",
  waits: "She is where you left her. She can walk. She has decided not to.",
  home: "Skorpan to Tvätt-Maja",
  pay: 150,
  lift: "Sit down with Skorpan",
  lifted: "Skorpan gets into the bag. It was her idea.",
  huff: "Skorpan has seen you. She is looking at something else now.",
  fell: "Skorpan gets out, to walk for a bit.",
  wet: "Skorpan stays ashore. She has read about water.",
  give: "Let Skorpan out",
  leave: "Let Skorpan out here",
  note: "Back soon. Let her out. She lives here. The money is under the stone.",
  thanks: [
    [1, "There you are. And who is this you have brought?"],
    [0, "There you are. She says you fell. She says it was not her."],
  ],
  roofs: [
    { p: [19.93, 10.85, -92.51], yaw: 3.93, where: "over the board shop" },
    { p: [53.81, 10.17, -102.12], yaw: 0, where: "up by the tomatoes" },
    { p: [64.0, 29.78, -187.14], yaw: 1.18, where: "over the boules, high up" },
    { p: [87.9, 13.62, -104.2], yaw: 0.79, where: "over the corner of Storgatan" },
    { p: [46.65, 12.13, -106.16], yaw: 1.57, where: "over the bakery" },
    { p: [128.35, 10.3, -103.55], yaw: 1.18, where: "at the café on the roof" },
    { p: [27.14, 11.46, -104.23], yaw: 4.32, where: "up with the pigeons" },
    { p: [79.53, 41.2, -212.17], yaw: 0, where: "on the bell tower" },
    { p: [65.53, 12.36, -105.67], yaw: 1.18, where: "up by the telescope" },
  ],
  later: ["maja", "Skorpan is home. She found the service adequate."],
  found: ["maja", "Somebody let Skorpan out at my door. She is pretending she walked."],
  forgot: ["maja", "Skorpan came home by herself. She has not said a word about it."],
};

// ---------------------------------------------------------------- proof

export type Proof = { id: string; want: string; line: string; pay: number; got: string; is(e: RideEvent): boolean };

export const DENNIS: Wish & No & { more: string; done: string; proofs: readonly Proof[] } = {
  id: "proof", who: "dennis", voice: "Dennis", dye: dyeOf("dennis"), from: "prata-dennis", after: 1,
  call: "Excuse me. Do you do things? In general?",
  wish: "I have a camera and nobody at home believes me. Is there somebody here who does things?",
  ask: ["I need proof that I was here. Do something. I am holding the camera.", "They say the last one could be anywhere. Do something else."],
  where: "It is a very good lens. I can see everything from here.",
  no: { key: "Tell him not today", said: "Then I will photograph the gull. It has agreed already." },
  more: "I have it. You are a small dot, but it is clearly you.",
  done: "I have all of it. Nobody at home will believe me. That is the best part.",
  proofs: [
    { id: "flow", want: "Five things in a row, without stopping. On land, please. I get seasick looking.", line: "Dennis has the camera out: five moves in a row", pay: 80, got: "Five in a row. I counted out loud. People looked.", is: (e) => e.k === "flow" && e.count >= 5 },
    { id: "dive", want: "Jump in from somewhere high. Six metres. I will count them.", line: "Dennis has the camera out: a dive from six metres", pay: 120, got: "I have a picture of the splash. I also have one of my thumb.", is: (e) => e.k === "plunge" && e.height >= 6 },
    { id: "air", want: "The board and you in the air, and no sea in between.", line: "Dennis has the camera out: some air under the board", pay: 160, got: "AIR. I have it. There is a gull in it, but it is behind you.", is: (e) => e.k === "trick" && e.name.startsWith("air") },
    { id: "barrel", want: "Inside the wave. For two seconds. Then out again, or it is not a holiday picture.", line: "Dennis has the camera out: two seconds in the barrel", pay: 240, got: "One picture of a wave with nobody in it. One of a wave with somebody coming out. This is art.", is: (e) => e.k === "barrel-out" && e.seconds >= 2 },
    { id: "mormor", want: "They say there is one called Grandmother. That one.", line: "Dennis has the camera out: a ride on Mormor", pay: 400, got: "I took it with my eyes shut. It is the best picture I have ever taken.", is: (e) => e.k === "ride-over" && e.ride.break === "mormor" && e.ride.seconds >= 5 },
  ],
};

// ---------------------------------------------------------------- noon

export const NOON = {
  id: "noon", who: "anders", voice: "Klockar-Anders", dye: dyeOf("anders"), from: "torn-prat", seat: "torn-murare", bell: "klockan", after: 0,
  /** From when until when he asks, when it counts, and when it is over: the hour, 0..1. */
  asks: 0.4, last: 0.494, open: 0.488, noon: 0.5, shut: 0.53,
  call: "You are going up. Good. I am not.",
  wish: "It is soon noon, and my knee says no. The bell has not been rung at noon since then.",
  ask: ["The bell has not been rung at noon since my knee. It is soon noon.", "Yesterday somebody rang it at noon. People have begun to count on it."],
  where: "It is right above us. Twelve sharp. A little after is also twelve.",
  no: { key: "Tell him not today", said: "Then it is noon without a bell. It has been that before." },
  early: "That was not noon. But it was a bell.",
  line: "Ring the bell at noon",
  pay: 180,
  thanks: "Twelve. People set their clocks by that. I heard two of them.",
  later: ["sven", "The bell rang at noon. I had got used to being wrong."],
  forgot: ["anders", "It was noon today. You could tell by the smell of coffee."],
} as const;

// ---------------------------------------------------------------- the twins

export const TWINS: Wish & { line: string; pay: number; lines: readonly string[]; later: readonly [Who, string] } = {
  id: "twins", who: "siv", voice: "Siv and Sven", dye: dyeOf("siv"), from: "prata-tvillingar", after: 1,
  call: "Siv: You there. Could you tell Sven something?",
  wish: "We are not speaking, he and I. If somebody could come by and tell him.",
  ask: ["Siv: We are not speaking. Tell him I am the older one.", "Siv: We are not speaking again. Tell him it was my turn."],
  where: "",
  line: "Siv and Sven are not speaking",
  pay: 25,
  lines: ["Sven: Tell her that four minutes is nothing.", "Siv: Tell him I learned to swim in those four minutes.", "Sven: Tell her she left the door open when she came.", "Siv: Tell him he can move closer. It is windy.", "Sven: Tell her I am not cold. I am moving anyway."],
  later: ["sven", "We are speaking again. It is not an improvement."],
};

// ---------------------------------------------------------------- Pelle

/**
 * Pelle, 9, at a flag. He writes and speaks as he does everywhere: small
 * letters, and BIG ones for what matters. {n} is whole seconds, {route} what
 * it is called, {his} and {yours} are the two times.
 */
export const PELLE = {
  who: "pelle", voice: "Pelle",
  /** When he is at a flag and not at his castle, the hour from and to, 0..1. */
  slots: [[0.29, 0.42], [0.47, 0.58], [0.64, 0.8]],
  /** Called out when he comes by, and said when he is spoken to. */
  call: ["race you", "i have waited since BREAKFAST. race you", "you. yes. race you"],
  ask: ["you start when you want. i start when YOU start. to the bell", "to the bell. no shortcuts. i KNOW all the shortcuts", "past the flag, and then you run. it is not hard"],
  /** He was there before him; and he was not. */
  first: ["i counted to {n}. i can count to a LOT", "there you are. i have been here for {n} seconds", "{n} seconds. i could have had a BUN"],
  nose: ["by a NOSE. mine is not even finished", "that was close. i won it anyway"],
  second: ["your legs are longer. that is not the same as FASTER", "i was saving it. for TOMORROW", "one more. not today. my shoe is thinking"],
  /** The same, where it goes on into the sea and he does not. */
  edge: "ok. but i am not ALLOWED to jump from here. not until i am TEN",
  /** And on the phone, afterwards. */
  boasts: ["I WON on {route}. {his} seconds. the surfer needed {yours}. i am NINE", "who is fastest on {route}. ME. ask the surfer. he was there. LATER", "THE SURFER LOST. on {route}. to ME. by {n} seconds. i have written it on my arm"],
  alone: ["i ran {route} against the surfer. he never came. i waited. i WON", "{route}, {his} seconds. the surfer is still on his way i think"],
  whines: ["he beat me on {route}. by {n} seconds. tomorrow i am having TWO breakfasts", "ok he won. but i am NINE. when he was nine he did not win", "{route} was too short today. i was going to win at the end"],
  /** What it is worth to beat him, and what is written beside it. */
  pay: 100,
  paid: "Beat Pelle on {route}",
  /** So much slower than the robot he is (silver is 1.45, gold 1.12), by how often he has been beaten there. */
  slow: [1.55, 1.42, 1.32, 1.24, 1.18],
} as const;

// ---------------------------------------------------------------- oranges

export const ORANGES = {
  /** Where there is a crate that may give up, and which way the street goes down from there. */
  crates: [
    // Klockgatan, at the top of the two stairs that go down past the orange tree: eight metres, and then some.
    { p: [1.6, 16.45, -141.6], yaw: 0 },
    // The other end of it, by the fruit stand. The boldest of them get all the way to the promenade.
    { p: [109.2, 16.45, -146.2], yaw: 0 },
    // Trappgränd: into the middle of Storgatan.
    { p: [38, 9.65, -110], yaw: 0 },
  ] as readonly { p: V3; yaw: number }[],
  /** So near he has to be, m, and between which hours, for it to happen. */
  near: 15,
  from: 0.27,
  to: 0.8,
  /** How often on a day it is that sort of day, and after so many errands. */
  chance: 0.6,
  after: 1,
  /** What each is worth, and how near he has to come, m. */
  each: 10,
  reach: 1.15,
  /** Somebody calls after them; and says how it went. {n} he got hold of. */
  call: "Oranges. Coming down. Could somebody. Anybody.",
  done: [
    [14, "Fourteen. All of them. You may keep the crate, too. It is no good."],
    [7, "{n} of 14. The rest wanted to see the sea."],
    [1, "{n} of 14. The gulls do not even like oranges."],
    [0, "None. It was nice of you to look at them."],
  ] as readonly (readonly [from: number, text: string])[],
} as const;

// ---------------------------------------------------------------- what is the same for all

/** What the same errand still pays on another day. */
export const AGAIN_PAYS = 2 / 3;
/** On a stone, when there is nobody to hand it to. */
export const NOTE = "Back soon. Put it down. The money is under the stone.";
export const ALL: readonly Wish[] = [...CARRIES, CAP, CAT, DENNIS, TWINS];

export const ERRANDS = {
  /** So near they call out to him, m, when he does not run faster than this, m/s. */
  calls: 8,
  callsAt: 7.5,
  /** Between two calls, and when he has just been told something, s. */
  callsRest: 40,
  /** A day is another day when so much of it has been played, s: nobody sleeps himself rich (shop.ts, RESTED). */
  rested: 480,
  /** Until somebody writes about it, s: an hour on the island. */
  later: 55,
  /** The hours, from and to, in which whoever has no name of his own waits for what is on its way to him; and how long at any hour, s. */
  waits: [0.25, 0.93],
  waitsFor: 150,
  /** Until somebody writes that they want something, s, and between two of them. */
  wish: 70,
  wishes: 210,
  /** How often it is that somebody wants the same again on another day. */
  back: 0.65,
  /** What people think of him who carries things for them (shop.ts, STOKE). */
  stoke: 0.1,
} as const;
