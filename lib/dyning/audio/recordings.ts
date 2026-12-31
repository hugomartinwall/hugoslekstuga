/**
 * The recorded sounds of Dyning: which files there are, and where in them to
 * play.
 *
 * Written by scripts/dyning/sound.mjs together with the files, so what it
 * says is true of them. Change the script, not this. Who recorded what is in
 * public/dyning/sound/credits.txt.
 *
 * The gains are a place to begin. With them the set is in balance with
 * itself: the roar on top, the surf four decibels under it, a drop of water
 * and a far gull barely there.
 */

export type LoopName = "shore" | "roar" | "hiss" | "day" | "night" | "wind" | "brook";

/**
 * A sound with no beginning or end. It repeats every `loopEnd - loopStart`
 * seconds and the file runs on a little past both, so the window is seamless
 * by itself, whether or not the browser cuts away the silence an MP3 begins
 * with. It may be entered anywhere inside the window.
 */
export type Loop = {
  readonly url: string;
  /** The whole file, s. */
  readonly seconds: number;
  /** The window to repeat, s: an AudioBufferSourceNode's loopStart and loopEnd. */
  readonly loopStart: number;
  readonly loopEnd: number;
  /** How loud to play it at its fullest. */
  readonly gain: number;
};

export const LOOPS: Readonly<Record<LoopName, Loop>> = {
  /** Surf on the beach and the swell on the reef behind it, breathing. The title, the shore, and far under the ride. */
  shore: { url: "/dyning/sound/shore.v1.mp3", seconds: 48.3, loopStart: 0.175687, loopEnd: 48.175688, gain: 1 },
  /** The body of a big wave breaking, close. Level all the way through: its loudness and its filter belong to the wave. */
  roar: { url: "/dyning/sound/roar.v1.mp3", seconds: 34.3, loopStart: 0.196958, loopEnd: 34.196958, gain: 1 },
  /** Foam, only the top of it. Under the board, in white water, and close on both sides in the barrel. */
  hiss: { url: "/dyning/sound/hiss.v1.mp3", seconds: 20.3, loopStart: 0.195, loopEnd: 20.195, gain: 0.6 },
  /** Birds in a green valley, some way off. By day, near land. */
  day: { url: "/dyning/sound/day.v1.mp3", seconds: 50.3, loopStart: 0.148833, loopEnd: 50.148833, gain: 0.8 },
  /** Three crickets on B, F sharp and D. By night, near land. */
  night: { url: "/dyning/sound/night.v1.mp3", seconds: 32.3, loopStart: 0.194312, loopEnd: 32.194313, gain: 0.7 },
  /** Wind past the ears, level. Its loudness and its filter belong to the speed. */
  wind: { url: "/dyning/sound/wind.v1.mp3", seconds: 12.6, loopStart: 0.173125, loopEnd: 12.473125, gain: 0.6 },
  /** Fresh water over stones. Mono: it stands in one place, so send it through a panner. */
  brook: { url: "/dyning/sound/brook.v1.mp3", seconds: 20.3, loopStart: 0.191708, loopEnd: 20.191708, gain: 0.7 },
};

export type ShotName =
  | "gull-1"
  | "gull-2"
  | "gull-3"
  | "gull-4"
  | "splash-1"
  | "splash-2"
  | "splash-3"
  | "splash-4"
  | "splash-5"
  | "splash-6"
  | "bubbles-1"
  | "bubbles-2"
  | "bubbles-3"
  | "bird-1"
  | "bird-2"
  | "bird-3"
  | "frog-1"
  | "frog-2"
  | "whoosh-1"
  | "whoosh-2";

/**
 * One short sound in the strip. Before `start` there are 0.02 s of silence, and
 * after the sound at least 0.14 s. Let it play 0.08 s longer than `seconds`: a
 * browser that keeps the silence an MP3 begins with is that much late, and
 * would cut the end off.
 */
export type Shot = {
  readonly start: number;
  readonly seconds: number;
  /** How loud to play it beside the loops, through a panner. Straight to both speakers a mono sound is 3 dB louder. */
  readonly gain: number;
};

/** Every short sound, in one mono file. Splashes go from a drop to the lip coming down. */
export const CALLS: { readonly url: string; readonly seconds: number; readonly shots: Readonly<Record<ShotName, Shot>> } = {
  url: "/dyning/sound/calls.v1.mp3",
  seconds: 30.98,
  shots: {
    "gull-1": { start: 0.02, seconds: 2.68, gain: 0.3 },
    "gull-2": { start: 2.87, seconds: 1.15, gain: 0.34 },
    "gull-3": { start: 4.18, seconds: 0.76, gain: 0.21 },
    "gull-4": { start: 5.1, seconds: 1.8, gain: 0.15 },
    "splash-1": { start: 7.06, seconds: 0.14, gain: 0.38 },
    "splash-2": { start: 7.37, seconds: 0.13, gain: 0.35 },
    "splash-3": { start: 7.67, seconds: 0.66, gain: 0.48 },
    "splash-4": { start: 8.49, seconds: 0.766, gain: 0.54 },
    "splash-5": { start: 9.42, seconds: 2.2, gain: 0.59 },
    "splash-6": { start: 11.79, seconds: 3.9, gain: 0.99 },
    "bubbles-1": { start: 15.85, seconds: 0.55, gain: 0.29 },
    "bubbles-2": { start: 16.57, seconds: 2.2, gain: 0.5 },
    "bubbles-3": { start: 18.94, seconds: 2.3, gain: 0.45 },
    "bird-1": { start: 21.4, seconds: 1.8, gain: 0.15 },
    "bird-2": { start: 23.36, seconds: 1.65, gain: 0.18 },
    "bird-3": { start: 25.17, seconds: 1.5, gain: 0.14 },
    "frog-1": { start: 26.83, seconds: 0.42, gain: 0.25 },
    "frog-2": { start: 27.42, seconds: 0.6, gain: 0.16 },
    "whoosh-1": { start: 28.18, seconds: 0.95, gain: 0.31 },
    "whoosh-2": { start: 29.29, seconds: 1.55, gain: 0.43 },
  },
};
