/**
 * What the parts of Dyning say to each other.
 *
 * The simulation (sim/) decides; the picture (render/), the sound (audio/)
 * and the interface (ui/) read a `Frame` once per drawn frame and never
 * write to it. Vectors are plain tuples: metres and seconds, x east,
 * y up, z south.
 */

import type { World } from "./sea/field";

export type V3 = [number, number, number];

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
  | "fall";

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
  | { k: "place"; id: string; name: string; first: boolean };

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
  barrel: number;
  metres: number;
  tricks: { name: TrickName; count: number }[];
  /** Kicked out, or went down. */
  made: boolean;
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
  /** For the map: where the rider is, m, and which way the nose points (radians, 0 north, clockwise). */
  here: { x: number; z: number; heading: number };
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

export type DyningHandle = {
  /** The sea it is played on, unpacked: the chart draws the same one. */
  readonly world: World;
  pause(): void;
  resume(): void;
  openMap(): void;
  /** Carry the rider to a break's line-up (or back to the water nearest by, with none). */
  goTo(id: BreakId | null): void;
  setMuted(on: boolean): void;
  setMusic(on: boolean): void;
  setMotion(pref: "auto" | "on" | "off"): void;
  setQuality(q: "auto" | QualityTier): void;
  /** Move the sun, 0..1. */
  setDay(day: number): void;
  /** From the on-screen keys. */
  readonly touch: TouchPad;
  destroy(): void;
};

/** What the on-screen controls write and the game reads. */
export type TouchPad = { steer: number; lean: number; crouch: boolean; active: boolean };

/** What the live words on the screen need, once a frame. */
export type HudState = {
  /** The ride being scored right now, or null. */
  ride: { score: number; seconds: number; height: number; barrel: number; chain: { name: TrickName; points: number; count: number }[] } | null;
  /** m/s over the ground. */
  speed: number;
  /** Something to teach, once: a key of copy.ts HINTS, or null. */
  hint: string | null;
  /** The next good wave: seconds until it reaches the rider, and its height; null when none is near. */
  incoming: { seconds: number; height: number } | null;
  floats: { found: number; total: number };
  /** 0..1 fades the picture to dark (going under, being carried). */
  veil: number;
};
