/**
 * The mopeds: how they are built, how they go, where they stand, whose they
 * are and what is said about it afterwards.
 *
 * One machine, in as many colours as there are owners: a step-through moped
 * of about 1974, SALTVIK 50 on its tank, with a rack for a surfboard on its
 * left side. The key is always in it. Nobody steals on this island, one
 * borrows; and then somebody writes a dry line about it.
 *
 * `MACHINE` is where things sit on it, in its own axes (its nose is +z, its
 * left is +x, y 0 the ground under it when it stands on its springs with
 * somebody on it). scripts/dyning/blender/moped.py builds it by the same
 * numbers and leaves an empty at each of them; test/dyning/moped.test.ts
 * holds the two together.
 */
import type { Route } from "../land/format";
import type { V3 } from "../types";
import type { Who } from "./feed";
import { ROAD } from "./grading";

export const MACHINE = {
  /** Of a wheel, m; and from the middle to each axle. */
  wheel: 0.275,
  half: 0.58,
  long: 1.78,
  /** The steering head: where the fork turns, and how far it leans back, radians. */
  head: [0, 0.72, 0.404],
  rake: 0.42,
  seat: [0, 0.765, -0.2],
  grip: [0.31, 1.005, 0.235],
  peg: [0.19, 0.285, 0.05],
  /** The middle of the board in its rack, which hangs outside his left leg: nose ahead, deck outwards. */
  board: [0.445, 0.6, -0.12],
  lamp: [0, 0.86, 0.5],
  tail: [0, 0.62, -0.78],
  smoke: [-0.14, 0.27, -0.86],
} as const;

/** What it can do. m/s, m/s2, m, radians, seconds. */
export const RIDE = {
  /** On the flat, up the mountain road and down it. */
  top: 12.5,
  /** How fast it can go by how steep it is: rise over run, m/s. */
  climbs: [
    [0, 12.5],
    [0.06, 10.6],
    [0.125, 8],
    [0.2, 6],
    [0.3, 4],
    [0.42, 2.2],
    [0.55, 0],
  ],
  /** From standing, and what is left of it at full speed. */
  pull: 4.7,
  pullTop: 2.5,
  /** From full speed it stands after 11 m; with both brakes as hard as they go after 9. */
  brake: 5.8,
  hard: 7.6,
  /** Let go of the gas: the engine holds back. */
  hold: 1.4,
  /** He walks it backwards. */
  back: 1.2,
  gravity: 11.5,
  /** The tightest it turns, 1/m, and how hard it leans into a bend on a good road, m/s2 across: 2.2 m round at walking pace, 14 at full speed. */
  tight: 1 / 2.2,
  bend: 11.2,
  /** A step this high is nothing. */
  step: 0.22,
  /** Into a wall: harder than this he goes over the handlebars; and so hard he may come down, on the way the ground lies there: from about 3.4 m. */
  crash: 8,
  heavy: 8.9,
  /** Water: so deep it coughs and stops, and so deep it is gone, m. */
  cough: 0.35,
  gone: 1.15,
} as const;

/** What it goes on: how much of its speed, how it holds across and along, how it shivers (m), how soft it is under the wheels. */
export type Going = { top: number; side: number; grip: number; shiver: number; drag: number };
export const GOING = {
  road: { top: 1, side: 1, grip: 1, shiver: 0.0012, drag: 0 },
  stone: { top: 1, side: 0.94, grip: 0.95, shiver: 0.0065, drag: 0.05 },
  tile: { top: 1, side: 0.85, grip: 0.85, shiver: 0.005, drag: 0.05 },
  plaster: { top: 1, side: 0.85, grip: 0.85, shiver: 0.002, drag: 0 },
  wood: { top: 1, side: 0.88, grip: 0.9, shiver: 0.0045, drag: 0.05 },
  metal: { top: 1, side: 0.7, grip: 0.72, shiver: 0.002, drag: 0 },
  glass: { top: 1, side: 0.6, grip: 0.6, shiver: 0, drag: 0 },
  cloth: { top: 0.8, side: 0.7, grip: 0.8, shiver: 0, drag: 0.4 },
  leaf: { top: 0.7, side: 0.6, grip: 0.65, shiver: 0.006, drag: 0.5 },
  earth: { top: 0.76, side: 0.68, grip: 0.72, shiver: 0.0075, drag: 0.35 },
  sand: { top: 0.56, side: 0.5, grip: 0.6, shiver: 0.003, drag: 1.1 },
} as const satisfies Record<string, Going>;
export type Ground = keyof typeof GOING;

export type MopedId = "hemma" | "fyren" | "verkstan" | "kajen" | "grand" | "fikon" | "klock" | "tradet" | "hallplatsen" | "utsikten" | "radio";
export type Parked = {
  id: MopedId;
  /** On the ground, under its middle; which way its nose points. */
  p: V3;
  yaw: number;
  /** The colour of its tank and its shields. */
  tint: string;
  whose: Who;
  /** As the action key says it: Borrow Fyren's moped. */
  name: string;
};

/** Where they stand in the morning: every place where a district put one up, and one outside his own shack. */
export const MOPEDS: readonly Parked[] = [
  { id: "hemma", p: [-58.6, 1.55, -49.9], yaw: 2.2, tint: "#e8622c", whose: "gun", name: "Farmor Gun's moped" },
  { id: "fyren", p: [-489.3, 21.04, -14.6], yaw: 2.3, tint: "#6f9fc0", whose: "fyren", name: "the keeper's moped" },
  { id: "verkstan", p: [-41.2, 4.68, -103.9], yaw: 0.5, tint: "#2f8f88", whose: "anders", name: "the smithy's moped" },
  { id: "kajen", p: [34.4, 2.75, -74.2], yaw: 0.8, tint: "#efd48c", whose: "goran", name: "Glass-Göran's moped" },
  { id: "grand", p: [140.9, 9.65, -125.4], yaw: 1.2, tint: "#efb3ab", whose: "maja", name: "Tvätt-Maja's moped" },
  { id: "fikon", p: [123.3, 9.65, -119.7], yaw: 0.5, tint: "#ece6d4", whose: "ek", name: "Doktor Ek's moped" },
  { id: "klock", p: [139.6, 16.45, -151], yaw: -0.6, tint: "#f0c22e", whose: "posten", name: "the post's moped" },
  { id: "tradet", p: [-219.7, 8.71, -134], yaw: 2.06, tint: "#6d8f3e", whose: "bjorn", name: "Björn's moped" },
  { id: "hallplatsen", p: [-288.84, 13.93, -170], yaw: -1.83, tint: "#b8412f", whose: "hotell", name: "the hotel's moped" },
  { id: "utsikten", p: [115.1, 113.55, -343.8], yaw: -1.92, tint: "#2fa3b2", whose: "dennis", name: "Dennis' moped" },
  { id: "radio", p: [-60.8, 127.2, -368.7], yaw: 1.57, tint: "#7fb8a8", whose: "radio", name: "the station's moped" },
];

/** What is written when it was borrowed, when it comes back, and when it does not. */
export type MopedWords = { who: Who; borrowed: string; back: string; away: string };
export const WORDS: Readonly<Record<MopedId, MopedWords>> = {
  hemma: {
    who: "gun",
    borrowed: "Somebody is out on my moped. Good. It was getting bored.",
    back: "The moped is back, with less petrol and more sand. That is what it is for.",
    away: "My moped has not come home. I walked. I am eighty-one, it is good for me.",
  },
  fyren: {
    who: "fyren",
    borrowed: "The moped has left the light. I can see it from here. I can see everything from here.",
    back: "The moped is under the light again. The tank is empty. The light is not.",
    away: "One moped missing. I shall leave the light on for it.",
  },
  verkstan: {
    who: "anders",
    borrowed: "I had just mended that moped. Now we will find out.",
    back: "Moped returned. It makes a new sound. I like it.",
    away: "The moped is out there somewhere. I listen for it between the bells.",
  },
  kajen: {
    who: "goran",
    borrowed: "Somebody borrowed the moped. It smells of vanilla, he will be easy to follow.",
    back: "The moped is back on the quay. Some petrol is missing. No ice cream is.",
    away: "No moped tonight. I am pushing eleven litres of pistachio up the hill by hand.",
  },
  grand: {
    who: "maja",
    borrowed: "The laundry's moped has gone out without any laundry. It sounded relieved.",
    back: "The moped is back. I have washed it. It needed that.",
    away: "The moped is not here. Fourteen sheets are, and they are not going to deliver themselves.",
  },
  klock: {
    who: "posten",
    borrowed: "The post's moped is on the move. The post is not on it.",
    back: "Moped returned, tank half full. I call it half full. It is in the job.",
    away: "The post will be delivered on foot today. Those who live high up have been told.",
  },
  fikon: {
    who: "ek",
    borrowed: "My moped has gone out on a call. I did not send it, but I trust its judgement.",
    back: "The moped is back by the fig tree. I hope whoever it visited is feeling better.",
    away: "House calls on foot today. If you must be ill, please be ill downhill.",
  },
  tradet: {
    who: "bjorn",
    borrowed: "Somebody has taken the moped down the hill. I can follow it from up here, by ear.",
    back: "The moped is under the trees again. Nobody up here had noticed. We say so as praise.",
    away: "No moped under the trees. I could climb down and look for it. I could also not.",
  },
  hallplatsen: {
    who: "hotell",
    borrowed: "The moped has left the bus stop. It is the first thing that ever has.",
    back: "The moped is at the bus stop again. It was on time. We are not used to that.",
    away: "To our guests at the bus stop: no moped today. No bus either, but that you knew.",
  },
  utsikten: {
    who: "dennis",
    borrowed: "My moped has gone for a ride without me. It is on holiday as well.",
    back: "The moped is back at the view. I had time to look at it. It is very good.",
    away: "Walked down from the view. My moped did not wait. I have discovered my knees.",
  },
  radio: {
    who: "radio",
    borrowed: "Traffic. There is some: it is our moped.",
    back: "The station's moped is back. We could hear it before the news, during the news and after the news.",
    away: "Lost: one moped, sea green. Last heard going downhill. Listeners, please listen.",
  },
};

/** A jump: from so long on it is worth telling, m; what it pays, kr, and how it is told. */
export const JUMP = {
  from: 5,
  /** kr at five metres, for every metre more, and for every metre it went down. */
  base: 20,
  metre: 6,
  down: 10,
  most: 160,
} as const;
export const jumpPay = (length: number, down: number): number => (length < JUMP.from ? 0 : Math.min(JUMP.most, Math.round((JUMP.base + (length - JUMP.from) * JUMP.metre + Math.max(0, down) * JUMP.down) / 5) * 5));
/** `Moped, 9 m. The moped is fine.` The longer, the worse for the moped. */
export function jumpWords(length: number): string {
  const n = Math.round(length);
  const how = n < 10 ? "The moped is fine." : n < 14 ? "The moped is thinking about it." : n < 19 ? "Something fell off. It was not needed." : "The moped would like to speak to somebody.";
  return `Moped, ${n} m. ${how}`;
}

/** Said by somebody who saw it, when it was a long one. {length} in metres. */
export const JUMP_POSTS: readonly { who: Who; text: string }[] = [
  { who: "ek", text: "A moped was seen {length} metres from where it was seen before. I have put the kettle on." },
  { who: "siv", text: "{length} metres on a moped. Lovely.", },
  { who: "pelle", text: "THE MOPED WAS IN THE AIR. {length} METERS. i counted with my feet" },
  { who: "gun", text: "{length} metres. One bends the knees, then the forks last longer." },
  { who: "blom", text: "A moped went over at about {length} metres. No flag. I saluted anyway." },
];

/**
 * The mountain race, Serpentinen: from the radio station's yard to the
 * town's western gate, all of the road, and it is over when he comes off.
 * A route like the others (Route in land/format.ts), but for wheels: the
 * packer puts it on the island with its post and its bell
 * (scripts/dyning/land-pack.ts), sim/life/runs.ts keeps the clock, and its
 * medals stand with everybody's in content/routes.ts. They are made of what
 * the robot needs (sim/moped/robot.ts).
 */
export const RACE = {
  id: "serpentinen",
  name: "Serpentinen",
  about: "By moped, from the radio station to the town gate, without coming off. The view can wait.",
  grade: 3,
  /**
   * Where the clock starts and which way one sets off, and where it stops: in
   * the middle of the road. The finish is well short of the gate, for behind
   * the gate stands a house, and he needs eleven metres to stop.
   */
  from: [-49.5, 127.2, -371.5, 1.57],
  to: [-67, 4.62, -92],
  /** A gate is so wide, m, and after so much road there is another one, m. */
  wide: 7.5,
  every: 90,
  /** What stands beside the road at either end: the thing, where, which way it looks, and whose piece of the island that is. */
  marks: [
    { thing: "route_post", in: "mountain", p: [-51.8, 127.2, -367.9], yaw: 2.84 },
    { thing: "route_bell", in: "town_low", p: [-67.6, 4.47, -86.8], yaw: 2.6 },
  ],
} as const;

/** It as the island knows its routes. The coins lie where the road is at its straightest: in the bends he has other things to do. */
export function mountainRace(): Route {
  const down = ROAD.map(([x, z, y]): V3 => [x, y, z]).reverse();
  // The road goes on past the finish.
  const end = down.findIndex((p) => Math.hypot(p[0] - RACE.to[0], p[2] - RACE.to[2]) < 5);
  const line: { p: V3 }[] = [{ p: [RACE.from[0], RACE.from[1], RACE.from[2]] }];
  const gates: [number, number, number, number][] = [];
  const coins: V3[] = [];
  let since = 0;
  for (let i = 1; i < end; i++) {
    const [a, p, b] = [down[i - 1], down[i], down[i + 1]];
    since += Math.hypot(p[0] - a[0], p[2] - a[2]);
    if (i % 2 === 0) line.push({ p });
    if (since > RACE.every && end - i > 5) {
      since = 0;
      gates.push([p[0], p[1] + 0.9, p[2], RACE.wide]);
      continue;
    }
    // How much it turns here, by the cross product of the two pieces.
    const turns = Math.abs((p[0] - a[0]) * (b[2] - p[2]) - (p[2] - a[2]) * (b[0] - p[0])) / 81;
    if (i > 6 && i % 5 === 0 && turns < 0.12) coins.push([p[0], p[1] + 0.9, p[2]]);
  }
  gates.push([RACE.to[0], RACE.to[1] + 0.9, RACE.to[2], RACE.wide]);
  line.push({ p: [...RACE.to] });
  const { id, name, about, grade, from } = RACE;
  return { id, name, about, grade, start: from, gates, coins, line, wheels: true };
}

/** It was in the sea, and somebody has put it back where he got on it. */
export const SUNK: readonly { who: Who; text: string }[] = [
  { who: "olle", text: "There was a moped in the net this morning. I have put it back where it came from." },
  { who: "rut", text: "A moped came by, under water. We have hung it up to dry and carried it home." },
  { who: "blom", text: "Moped ashore. It has been in the sea before, it says. It is back in its place." },
];
/** One that was left on a hill is home again in the morning. */
export const HOME: { who: Who; text: string } = { who: "posten", text: "I walked my round this morning and drove home on somebody's moped. It is where it lives again." };
