/**
 * What the parts of Dyning say to each other.
 *
 * The simulation (sim/) decides; the picture (render/), the sound (audio/)
 * and the interface (ui/) read a `Frame` once per drawn frame and never
 * write to it. Vectors are plain tuples: metres and seconds, x east,
 * y up, z south.
 */

import type { HandsPrefs } from "./input/controls";
import type { Fabric, Land } from "./land/format";
import type { World } from "./sea/field";
import type { MopedEvent } from "./sim/moped/moped";

export type V3 = [number, number, number];

/** The three stations: Radio Saltvik, Kvällsvågen, Småtimmarna (audio/tunes.ts). */
export type StationId = "surf" | "kvall" | "natt";

/** The player's hands, after keyboard, touch and gamepad are folded into one. */
export type Controls = {
  /** Left -1 to right 1, as the rider sees it. */
  steer: number;
  /** Forward 1 (weight on the front foot, jet) to back -1 (stall, brake). */
  lean: number;
  /** Held to crouch, let go to spring. */
  crouch: boolean;
};

export type RiderMode =
  /** On the water. */
  | "ride"
  /** Off it. */
  | "air"
  /** Under it, being tumbled. */
  | "fall"
  /** Not on a board at all: he walks (Frame.man), and `rider` only says where he is. */
  | "off";

/** Everything the surfer model needs to look alive. All smooth, all already eased. */
export type RiderPose = {
  mode: RiderMode;
  /** Seconds in this mode. */
  modeTime: number;
  /** 0 standing tall to 1 folded down. */
  crouch: number;
  /** The rail that is down: -1 left, 1 right. Drives the whole body's lean. */
  rail: number;
  /** How hard the board is turning, -1 left to 1 right. Shoulders and head lead it. */
  turn: number;
  /** Weight: -1 on the tail (stalling), 1 on the nose (trimming). */
  weight: number;
  /** 0..1: springing up out of a crouch right now. */
  pop: number;
  /** 0..1: covered by the lip. The body tucks, the wave-side hand trails in the wall. */
  barrel: number;
  /** Which side the wall is on while in the barrel or on a face: -1 left, 1 right, 0 none. */
  wall: -1 | 0 | 1;
  /** 0..1: about to lose it. Arms windmill. */
  wobble: number;
  /** m/s over the water. */
  speed: number;
  /** In the air: turns made so far, in radians, and 0..1 for a held grab. */
  spin: number;
  grab: number;
  /** 0..1: arms up after a good one. */
  joy: number;
  /** Knees and back take the bumps: vertical acceleration in g, 0 when smooth. */
  shock: number;
};

// ---------------------------------------------------------------- on foot

export type Mode = "surf" | "foot";

/** His hands when he is on foot. The stick is told as the camera sees it: right and away from it. */
export type Steps = {
  x: number;
  y: number;
  /** How far the view was turned since the last time this was read, radians: right, and up. */
  lookX: number;
  lookY: number;
  run: boolean;
  /** Held for a higher jump. In the water: up. */
  jump: boolean;
  /** Down: crouch, slide, let go, dive. */
  down: boolean;
  /** The thing to do here (HudState.prompt). */
  act: boolean;
  /** Put the board down, pick it up, or whistle for it. */
  board: boolean;
};

/** Both sets of hands: only the one that goes with the mode is listened to. */
export type Hands = { surf: Controls; foot: Steps };

/** What his body is busy with. */
export type Move =
  /** Standing, walking, running: by `speed`. */
  | "ground"
  /** Off it, going up or coming down: by `rise`. */
  | "air"
  /** Down on both feet, hard. */
  | "land"
  /** Down and over the shoulder. */
  | "roll"
  | "slide"
  /** Along a wall, straight up one, hanging from an edge, over the edge, over a low thing with a hand on it. */
  | "wallrun"
  | "wallup"
  | "hang"
  | "mantle"
  | "vault"
  /** A ladder, a pole, a wall with holds. */
  | "climb"
  | "balance"
  | "zip"
  | "swing"
  /** On the water, and under it. */
  | "swim"
  | "under"
  /** Down for a moment. */
  | "tumble"
  /** On to the board, and off it. */
  | "mount"
  /** On a wall, a bench, in a hammock. */
  | "rest"
  /** Astride a moped (sim/moped/): `speed` and `turn` are the machine's. */
  | "moped";

/** What he does with his arms on top of that, or instead of standing about. */
export type Gesture = "pick" | "put" | "whistle" | "wave" | "cheer" | "point" | "ring" | "pay" | "talk" | "phone" | "stretch" | "shake";

/** Everything the body needs to look alive on land. */
export type WalkPose = {
  move: Move;
  /** Seconds in it, and 0..1 through the ones that have an end. */
  time: number;
  k: number;
  /** m/s along the ground, the way he faces; m/s up; rad/s he turns, positive to his left. */
  speed: number;
  rise: number;
  turn: number;
  /** Rise over run of the ground, along the way he faces. */
  slope: number;
  /** Strides since he set out. Its fraction says where in the stride he is (0 and 0.5: left and right foot come down), so his feet move with the ground and not with a clock. Climbing and swimming count in it too. */
  stride: number;
  /** Which side the wall is on, or which hand goes first: -1 left, 1 right. */
  side: -1 | 0 | 1;
  /** Where his hands hold something, in the world: left, right. */
  grip: [V3 | null, V3 | null];
  /** How high over his feet the edge is that he goes over, m. */
  ledge: number;
  /** Turned in the air so far, radians: head over heels (forward positive), and round himself. */
  flip: number;
  spin: number;
  crouch: number;
  /** How hard he came down last, m/s; it dies away. */
  shock: number;
  /** The board is under his arm: the right one. */
  carry: boolean;
  /** 0..1: dripping, and out of breath. */
  wet: number;
  puff: number;
  /** What he looks at, in the world. */
  look: V3 | null;
  /** What his hands are at. `up`: what he puts down will stand on its end. */
  gesture: { name: Gesture; k: number; up?: boolean } | null;
};

export type BoardId = "gamla" | "bordet" | "sillen" | "potatisen" | "lagom" | "tvillingarna" | "blixten" | "mormors" | "guldfisken";

/** The board, wherever it has got to. */
export type LooseBoard = {
  id: BoardId;
  at: "feet" | "arm" | "ground" | "water" | "rack";
  pos: V3;
  forward: V3;
  up: V3;
};

export type BreakId = "plask" | "langdans" | "strupen" | "mormor";

/** One thing the rider just did, for the words on the screen and for the sound. */
export type RideEvent =
  | { k: "wave-on"; break: BreakId | null; height: number }
  | { k: "trick"; name: TrickName; points: number; count: number }
  | { k: "barrel-in" }
  | { k: "barrel-out"; seconds: number }
  | { k: "take-off"; speed: number }
  | { k: "land"; clean: number; airtime: number }
  | { k: "splash"; size: number }
  | { k: "lip-hit"; size: number }
  | { k: "fall"; size: number }
  | { k: "up" }
  | { k: "ride-over"; ride: RideResult }
  | { k: "float"; index: number; found: number; total: number }
  | { k: "place"; id: string; name: string; first: boolean }
  | WalkEvent
  | MopedEvent
  | LifeEvent;

/** What his feet and hands did: mostly for the ear. Speeds in m/s, places in the world. */
export type WalkEvent =
  | { k: "step"; on: Fabric | "water"; foot: -1 | 1; hard: number }
  | { k: "leap"; on: Fabric | "water"; wall: boolean }
  | { k: "touch-down"; on: Fabric | "water"; hard: number; rolled: boolean }
  | { k: "hand"; on: Fabric; hard: number }
  | { k: "bounce"; hard: number }
  | { k: "line-on"; line: "zip" | "rope" | "bar" | "swing" | "pole" | "ladder" }
  | { k: "line-off"; speed: number }
  | { k: "slide"; on: Fabric }
  | { k: "tumble"; hard: number }
  /** Into the water from a height: how high he fell, and out of ten when it was a dive. */
  | { k: "plunge"; height: number; score: number; flips: number }
  | { k: "stroke"; under: boolean }
  /** One move flowed into the next without his feet stopping: how many so far. */
  | { k: "flow"; count: number };

/** What came of it. */
export type LifeEvent =
  | { k: "mode"; mode: Mode }
  /** "come": he has whistled, and there it is; over land with the place it turned up at. "here": it was near him already, and only says where. */
  | { k: "board"; did: "put" | "pick" | "whistle" | "come" | "here" | "on" | "off"; pos?: V3 }
  | { k: "coin"; pos: V3; worth: number; run: number }
  | { k: "money"; sum: number; for: string; have: number }
  /** How much the island is talking about him, 0..5. */
  | { k: "stoke"; level: number; up: boolean }
  /** "again": he stands at its flag once more, and what was on is over without a word about it. */
  | { k: "route"; id: string; did: "start" | "gate" | "end" | "lost" | "again"; seconds: number; medal: Medal | null; best: boolean; gate: number }
  | { k: "bought"; what: string; price: number }
  | { k: "wore"; what: string }
  | { k: "say"; who: string; text: string; seconds: number }
  /** He used something that stands there: rang it, turned it on, read it, lay down in it. "photo": the game takes the picture. */
  | { k: "use"; what: "bell" | "radio" | "photo" | "sign" | "hammock" | "talk" | "door"; id: string; pos: V3; note: string | null }
  /** The party on the beach begins, or is over. */
  | { k: "party"; on: boolean };

export type Medal = "bronze" | "silver" | "gold";

/** What he has on: ids of content/wardrobe.ts. Null is nothing there. */
export type Look = {
  hair: string;
  /** The colour of it, #rrggbb. */
  dye: string;
  top: string | null;
  legs: string;
  feet: string | null;
  head: string | null;
  eyes: string | null;
};

/** What is his, and what he has done on land. Kept between visits. */
export type Life = {
  /** Kronor in his pocket, and all he ever made. */
  money: number;
  earned: number;
  boards: BoardId[];
  board: BoardId;
  /** Clothes he owns, by id. */
  owns: string[];
  wears: Look;
  /** By the route's id: the quickest, s, and how often he got to the bell. */
  routes: Partial<Record<string, { best: number; medal: Medal | null; runs: number }>>;
  /** Hidden things found and small happenings that are over, by id. */
  done: string[];
};

/** Something the island wrote about: the phone shows the last ones. */
export type Post = { id: number; who: string; text: string; /** The hour it was, 0..1. */ day: number; hearts: number; about: "ride" | "land" | "tip" | "sea" | "life" };

export type TrickName =
  | "bottom turn"
  | "top turn"
  | "snap"
  | "cutback"
  | "floater"
  | "air"
  | "air 180"
  | "air 360"
  | "air 540"
  | "barrel"
  | "deep barrel"
  | "drop";

export type RideResult = {
  break: BreakId | null;
  /** Out of ten, two decimals, the way a judge writes it. */
  score: number;
  seconds: number;
  /** The biggest the wave was under you, m. */
  height: number;
  /** m/s over the ground. */
  topSpeed: number;
  /** Seconds in the tube, all of them, as the clock in there counts them. */
  barrel: number;
  metres: number;
  tricks: { name: TrickName; count: number }[];
  /** Kicked out, or went down. */
  made: boolean;
  /** What stood in the corner at its last moment, when it came to less than that, and what took the rest: he fell, the wave shut on him in the tube, or he left it from in there. */
  cut?: { from: number; by: "fell" | "shut" | "left" };
  /** His longest tube came down on his back, and the board took it: he has not come out at its other end. */
  washed?: true;
  /** Nor here: he was still in it when the ride was over, because he fell or because he was carried away from in there. */
  inside?: true;
  /** Which records it broke. */
  best: ("score" | "height" | "speed" | "barrel" | "metres")[];
};

/** One drawn frame of the world, as everything but the simulation sees it. */
export type Frame = {
  /** Sea time, s. It only ever grows; the waves are a pure function of it. */
  time: number;
  /** Real seconds since the last frame, capped. */
  dt: number;
  /** 0..1: midnight 0, sunrise about 0.25, noon 0.5, sunset about 0.77. */
  day: number;
  rider: {
    pos: V3;
    /** Over the ground, m/s. */
    vel: V3;
    /** The board's own axes: nose, and the way its deck faces. */
    forward: V3;
    up: V3;
    pose: RiderPose;
    /** Where the board's water rests: the foam map is kept in rest space. */
    rest: [number, number];
    /** 0..1 jet. */
    jet: number;
    /** Spray thrown by the rail: 0..1, and to which side (-1 left, 1 right). */
    spray: number;
    spraySide: -1 | 1;
  };
  /** The wave the rider is nearest to, or on. */
  wave: {
    /** On its face right now. */
    riding: boolean;
    /** Height here, m; its state B and hollowness K (see scripts/dyning/swell.py). */
    H: number;
    B: number;
    K: number;
    sigma: number;
    /** The way it runs, unit, and its speed, m/s. */
    nx: number;
    nz: number;
    c: number;
    /** Distance to the nearest breaking lip, m, and how big it is there: for the roar. */
    lipDistance: number;
    lipSize: number;
    /** 0..1 shut in under the lip. */
    barrel: number;
  };
  /** On the board or on his feet. On foot `rider` stands where he stands, with nothing under it (pose.mode "off"). */
  mode: Mode;
  /** On his feet: where they are, which way he faces (0 looks south, grows towards the east). On the board: the same as `rider`. */
  man: { pos: V3; vel: V3; yaw: number; pose: WalkPose };
  board: LooseBoard;
  camera: { pos: V3; forward: V3; up: V3; fov: number; under: number };
  events: RideEvent[];
};

export type QualityTier = "low" | "medium" | "high";

/** The light of the moment. render/light.ts works it out from the hour; everything that is drawn reads it. */
export type Light = {
  day: number;
  /** Towards the sun and the moon, unit. */
  sunDir: V3;
  moonDir: V3;
  /** Linear light, not yet exposed: what a white card facing it would send back, over pi. */
  sun: V3;
  moon: V3;
  /** From above, from the horizon, and bounced off the ground. */
  sky: V3;
  horizon: V3;
  bounce: V3;
  /** The one light that casts shadows now: the sun by day, the moon by night. */
  keyDir: V3;
  key: V3;
  /** 0 day, 1 deep night. */
  night: number;
  exposure: number;
};

// ---------------------------------------------------------------- the page

/** What the panels are drawn from. The game reports a new one when it changes, never once a frame. */
export type DyningView = {
  phase: "loading" | "play" | "paused" | "map" | "failed";
  /** 0..1 while loading. */
  loaded: number;
  muted: boolean;
  music: boolean;
  motion: "auto" | "on" | "off";
  quality: "auto" | QualityTier;
  touch: boolean;
  save: DyningSave;
  /** The best ride on each wave as somebody in the channel saw it: data URLs, three wide and two high. */
  photos: Photos;
  /** For the map: where he is, m, and which way he faces (radians, 0 north, clockwise). */
  here: { x: number; z: number; heading: number };
  mode: Mode;
  life: Life;
  /** The newest first, thirty at the most. */
  feed: Post[];
  /** The phone took the picture away while nobody looked, and it is being made again: there is nothing to go back to for a few seconds. */
  mending: boolean;
};

export type Photos = Partial<Record<BreakId, string>>;

export type BreakBest = { score: number; height: number; speed: number; barrel: number; metres: number; rides: number };

export type DyningSave = {
  v: 1;
  breaks: Partial<Record<BreakId, BreakBest>>;
  /** Which floats have been found, by index. */
  floats: number[];
  places: string[];
  rides: number;
  /** The visitor has got the hang of it: no more hints. */
  taught: string[];
};

/** The two things one key for "back" can mean. A gamepad has a button for each of them at sea. */
export type Back = "flag" | "line-up";

export type DyningHandle = {
  /** The sea it is played on, unpacked: the chart draws the same one. */
  readonly world: World;
  pause(): void;
  resume(): void;
  openMap(): void;
  /** Carry him to a break's line-up, or to one of two places on land: before his own shack ("home"), before the door of the board shop ("shop"). With none: back to the water nearest by. */
  goTo(id: BreakId | "home" | "shop" | null): void;
  /** What the key for "back" does where he is: on a route, or just after one, he is at its flag again (`HudState.again`); on the water and in it, at the line-up; on dry feet nothing. `way`: only that one, or nothing. */
  back(way?: Back): void;
  /** Before anybody has come in: let the visit begin there and not on the water. Done when he stands there and his street is up; `resume` then. */
  begin(id: "home"): Promise<void>;
  setMuted(on: boolean): void;
  setMusic(on: boolean): void;
  setMotion(pref: "auto" | "on" | "off"): void;
  setQuality(q: "auto" | QualityTier): void;
  /** Move the sun, 0..1. */
  setDay(day: number): void;
  /** Put on something he owns, or take it off. */
  wear(part: keyof Look, id: string | null): void;
  /** Ride another of his own boards from now on. */
  ride(id: BoardId): void;
  /** What there is on the island: its routes, and where his home, the shop and everything else that can be used are. */
  readonly land: Land;
  /** The next big set at each wave: s until it is there, and how high it stands up, m. */
  forecast(): { break: BreakId; seconds: number; height: number }[];
  /** Where the thing is that `HudState.prompt` is about, in the world. */
  promptAt(): V3 | null;
  /** The radio on his phone: a station goes on by itself until it is turned off (null). */
  radio(station: StationId | null): void;
  /** What is heard where he stands, from the phone or from a set in the bar. `tune` is null while somebody talks. */
  onAir(): { station: StationId; name: string; tune: string | null } | null;
  /** How somebody wants the keys and the thumbs: kept between visits. */
  hands(): HandsPrefs;
  prefer(h: HandsPrefs): void;
  /** From the on-screen keys. */
  readonly touch: TouchPad;
  destroy(): void;
};

/** What the on-screen controls write and the game reads. */
export type TouchPad = { steer: number; lean: number; crouch: boolean; active: boolean };

/** Something in the shop that he stands before. */
export type Ware = ({ kind: "board"; id: BoardId } | { kind: "wear"; id: string }) & {
  price: number;
  owned: boolean;
  using: boolean;
  can: boolean;
  /** Nobody is there to be asked about it: what she would say stands on a note. */
  note?: boolean;
};

/** What the live words on the screen need, once a frame. */
export type HudState = {
  /** The ride being scored right now, or null. */
  ride: { score: number; seconds: number; height: number; barrel: number; chain: { name: TrickName; points: number; count: number }[] } | null;
  /** m/s over the ground. */
  speed: number;
  /** Something to teach, once: a key of copy.ts HINTS, or null. */
  hint: string | null;
  /** It says where one could go and not how a thing is done: that can be read beside the result of a ride. */
  invite?: boolean;
  /** The next good wave: seconds until it reaches the rider, and its height; null when none is near. */
  incoming: { seconds: number; height: number } | null;
  floats: { found: number; total: number };
  mode: Mode;
  /** Kronor in his pocket. */
  money: number;
  /** 0..5, how much the island talks about him, and what that multiplies his pay by. */
  stoke: number;
  times: number;
  /** What the action key does here, or null: a key of copy.ts PROMPTS and what it is about. `quiet`: only the thumb's own key says it, which is not there without a word on it. */
  prompt: { key: string; name: string; quiet?: boolean } | null;
  /** The thing in the shop he stands before, for the card about it. */
  ware: Ware | null;
  /** What somebody wants from him, while he is on it: the line under the small map, how it stands, where it goes and in whose colour, how much of its time is gone (0..1, when it has one), who asked and what they said. */
  errand?: { line: string; more: string; at: V3 | null; dye: string; hurry: number | null; who: string; told: string } | null;
  /** The route he is on. */
  route: { id: string; name: string; seconds: number; gate: number; gates: number; coins: number; of: number; next: V3 | null } | null;
  /** What the route is called that one key gives him once more, from its flag: the one he is on, or has just been on. Also on his board, when he has fallen in with it. */
  again: string | null;
  /** Moves that flowed into each other, now. */
  flow: number;
  /** Where the board is when it is not with him, for the small map. */
  board: { x: number; z: number } | null;
  /** 0..1 fades the picture to dark (going under, being carried). */
  veil: number;
};

/** What there was to read on the last picture. The page tells the rules: nothing is over before somebody could have read it. */
export type Page = {
  /** The hint they have up stands there. It does not while a card, a prompt, a post or the clock in a barrel is in its place. */
  hint: boolean;
  /** Where the name of a place is written nothing stands, and nothing waits to. */
  name: boolean;
};
