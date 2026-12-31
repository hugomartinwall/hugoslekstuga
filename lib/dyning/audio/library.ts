/**
 * The recorded sounds, brought in while the game is already going.
 *
 * They are three megabytes of the visit and none of it may stand in the
 * way of the first picture, so nothing is fetched before the sea has been
 * drawn, and then one file at a time, the most missed first. Until a file
 * is there, or if it never comes, the synthesis makes that sound
 * (graph.ts): nobody waits, and nothing is ever missing.
 *
 * Some are only wanted in some places: crickets by night, the brook by the
 * waterfall, footsteps with land under his feet. A minute of stereo,
 * unpacked, is as big as the whole game, so those wait until there is
 * something to hear. And every file is unpacked at its own rate, not at
 * the speaker's: half the room, the same sound.
 *
 * The room is counted. When something is needed and there is none left,
 * what nobody needs just now is let go: birds by night, a radio he has
 * walked away from. Its file stays, small as it came, so it is unpacked
 * again when he comes back, and nothing is ever fetched twice.
 */
import { BEDS, CLICK, STRIPS, type BedName, type StripName } from "./cuts";
import { CALLS, LOOPS, type LoopName } from "./recordings";

/** What belongs to the sea, and what to the land. */
export type SeaName = LoopName | "calls";
export type LandName = StripName | BedName;
export type RecordName = SeaName | LandName;

/** The order they are missed in. */
export const ORDER: readonly SeaName[] = ["shore", "roar", "hiss", "calls", "wind", "day", "night", "brook"];
/** And ashore: first what his own feet do, and a coin. */
export const ASHORE: readonly LandName[] = ["feet", "near", "voices", "town", "far", "harbour", "surf", "kvall", "natt", "moped"];

const strip = (name: StripName): { readonly rate: number; readonly ears: 1 } => ({ rate: STRIPS[name].rate, ears: 1 });
const isStrip = (name: RecordName): name is StripName => name in STRIPS;
const isBed = (name: RecordName): name is BedName => name in BEDS;

/** What is in each file: samples a second, and for how many ears. The scripts in scripts/dyning/ decide it, a test holds this to the files. */
export const SHAPE: Readonly<Record<RecordName, { readonly rate: number; readonly ears: 1 | 2 }>> = {
  shore: { rate: 32000, ears: 2 },
  roar: { rate: 24000, ears: 2 },
  hiss: { rate: 32000, ears: 2 },
  day: { rate: 24000, ears: 2 },
  night: { rate: 16000, ears: 2 },
  wind: { rate: 16000, ears: 2 },
  brook: { rate: 24000, ears: 1 },
  calls: { rate: 32000, ears: 1 },
  feet: strip("feet"),
  near: strip("near"),
  far: strip("far"),
  voices: strip("voices"),
  surf: strip("surf"),
  kvall: strip("kvall"),
  natt: strip("natt"),
  moped: strip("moped"),
  town: { rate: BEDS.town.rate, ears: 1 },
  harbour: { rate: BEDS.harbour.rate, ears: 1 },
};

export const fileOf = (name: RecordName): { readonly url: string; readonly seconds: number } =>
  name === "calls" ? CALLS : isStrip(name) ? STRIPS[name] : isBed(name) ? BEDS[name] : LOOPS[name];

/** What one takes up, unpacked at `rate`, in bytes: a sample is four. */
export const sizeOf = (name: RecordName, rate: number = SHAPE[name].rate): number => fileOf(name).seconds * rate * SHAPE[name].ears * 4;

/** What they may take up together. The sea's own, at their own rates, are 46 million bytes. */
export const ROOM = 52e6;
/** On a phone that has enough to do: the sea and its foam, or the sea, his feet, a street with people in it and what is on the radio there. The birds of the valley are the synthesis' own. */
export const ROOM_LOW = 31e6;
/** There the short sounds are unpacked at no more than this: half of what his feet take up, and a phone's own loudspeaker has nothing over it. */
export const RATE_LOW = 18000;
/** And the long ones at this. Over eleven thousand the surf is nearly twenty decibels under the rest of itself, and what is saved there is the people, the plates and the dogs: with a radio on they had no room. */
export const LONG_LOW = 22050;

export type Library = {
  /** Fetch the next one that is `needed`, unless one is on its way. `first`: these go before the others. */
  next(needed: (name: RecordName) => boolean, first?: (name: RecordName) => boolean): void;
  /** What is unpacked now takes up this much. */
  readonly used: number;
  /** Call off what is on its way. Nothing arrives after this. */
  close(): void;
};

export type Means = {
  load(url: string, signal: AbortSignal): Promise<ArrayBuffer>;
  /** Samples a second this one would be unpacked to. */
  rate(name: RecordName): number;
  unpack(name: RecordName, bytes: ArrayBuffer): Promise<AudioBuffer>;
  /** It is here. */
  arrive(name: RecordName, sound: AudioBuffer): void;
  /** It has to go again: whoever plays it lets go of it. */
  leave?(name: RecordName): void;
  report(e: unknown): void;
  room: number;
};

export function createLibrary(means: Means): Library {
  const left: RecordName[] = [...ORDER, ...ASHORE];
  /** What is unpacked, and how big it is: the one that has been here longest first. */
  const here = new Map<RecordName, number>();
  /** The files as they came, for the second time. */
  const files = new Map<RecordName, ArrayBuffer>();
  const off = new AbortController();
  let busy = false;
  let room = means.room;
  /** How often in a row the line has broken, and until when it is left alone, ms. */
  let broken = 0;
  let quiet = 0;

  async function bring(name: RecordName, size: number): Promise<void> {
    let bytes = files.get(name);
    if (!bytes) {
      bytes = await means.load(fileOf(name).url, off.signal);
      if (off.signal.aborted) return;
      // Only what may have to go again is worth keeping: who unpacks it empties what he is given.
      if (means.leave) files.set(name, bytes);
    }
    const sound = await means.unpack(name, means.leave ? bytes.slice(0) : bytes);
    if (off.signal.aborted) return;
    here.set(name, size);
    means.arrive(name, sound);
  }

  /** Is there room for `size`, or can there be, if what nobody needs goes? */
  function clear(size: number, needed: (name: RecordName) => boolean): boolean {
    if (size <= room) return true;
    if (!means.leave) return false;
    const go: RecordName[] = [];
    let could = room;
    for (const [name, s] of here) {
      if (needed(name)) continue;
      go.push(name);
      could += s;
      if (could >= size) break;
    }
    if (could < size) return false;
    for (const name of go) {
      room += here.get(name) ?? 0;
      here.delete(name);
      left.push(name);
      means.leave(name);
    }
    return true;
  }

  return {
    next(needed, first) {
      if (busy || off.signal.aborted || (quiet > 0 && performance.now() < quiet)) return;
      let i = first ? left.findIndex((n) => first(n) && needed(n)) : -1;
      if (i < 0) i = left.findIndex(needed);
      if (i < 0) return;
      const [name] = left.splice(i, 1);
      const size = sizeOf(name, means.rate(name));
      if (!clear(size, needed)) {
        // Not now. The others are asked first, and then it is again, unless there never can be room for it.
        if (size <= means.room && means.leave) left.push(name);
        return;
      }
      room -= size;
      busy = true;
      // A file that is not there, or cannot be unpacked, is not asked for again: the synthesis goes on making that sound. But a
      // phone in a tunnel has no line for a moment, and a man without footsteps for the rest of the day would be a high price for it.
      bring(name, size)
        .then(() => {
          broken = quiet = 0;
        })
        .catch((e: unknown) => {
          room += size;
          if (off.signal.aborted) return;
          if (e instanceof TypeError) {
            broken++;
            quiet = performance.now() + Math.min(30_000, 1000 * 2 ** broken);
            left.push(name);
          } else means.report(e);
        })
        .finally(() => {
          busy = false;
        });
    },
    get used() {
      return means.room - room;
    },
    close() {
      left.length = 0;
      files.clear();
      off.abort();
    },
  };
}

export async function loadFile(url: string, signal: AbortSignal): Promise<ArrayBuffer> {
  const res = await fetch(url, { signal, priority: "low" });
  if (!res.ok) throw new Error(`dyning: ${url} answered ${res.status}`);
  return res.arrayBuffer();
}

/**
 * How much later than the table says everything in a strip lies, s. Some
 * browsers keep the silence an MP3 begins with and some cut it away; the
 * click at the head of the strip tells which this one is.
 */
export function lateness(sound: AudioBuffer): number {
  const x = sound.getChannelData(0);
  const n = Math.min(x.length, Math.round(0.19 * sound.sampleRate));
  let at = 0;
  let most = 0;
  for (let i = 0; i < n; i++) {
    const a = Math.abs(x[i]);
    if (a > most) {
      most = a;
      at = i;
    }
  }
  if (most < 0.1) return 0;
  const late = at / sound.sampleRate - CLICK;
  return Math.min(0.14, Math.max(-CLICK, late));
}

/** Somewhere to unpack at a rate of our own. An old Safari has nothing under 44100, and then it is done at the speaker's. */
function smallRoom(rate: number): BaseAudioContext | null {
  try {
    return new OfflineAudioContext(1, 1, rate);
  } catch {
    return null;
  }
}

/** How a browser does it: at what rate this one comes out, and out it comes. `most`: no faster than this. */
export const rateIn = (ctx: BaseAudioContext, name: RecordName, most = Infinity): number => (smallRoom(Math.min(most, SHAPE[name].rate)) ?? ctx).sampleRate;
export const unpackIn = (ctx: BaseAudioContext, name: RecordName, bytes: ArrayBuffer, most = Infinity): Promise<AudioBuffer> =>
  (smallRoom(Math.min(most, SHAPE[name].rate)) ?? ctx).decodeAudioData(bytes);

/** At most how fast a file is unpacked on a phone that has enough to do. */
export const mostFor = (name: RecordName, low: boolean): number => (!low ? Infinity : isStrip(name) ? RATE_LOW : LONG_LOW);
