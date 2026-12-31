/**
 * The recorded sounds, brought in while the game is already going.
 *
 * They are 1.9 MB of the visit and none of it may stand in the way of the
 * first picture, so nothing is fetched before the sea has been drawn, and
 * then one file at a time, the most missed first. Until a file is there,
 * or if it never comes, the synthesis makes that sound (graph.ts): nobody
 * waits, and nothing is ever missing.
 *
 * Some are only wanted in some places: crickets by night, the brook by the
 * waterfall. A minute of stereo, unpacked, is as big as the whole game, so
 * those wait until there is something to hear. And every file is unpacked
 * at its own rate, not at the speaker's: half the room, the same sound.
 */
import { CALLS, LOOPS, type LoopName } from "./recordings";

export type RecordName = LoopName | "calls";

/** The order they are missed in. */
export const ORDER: readonly RecordName[] = ["shore", "roar", "hiss", "calls", "wind", "day", "night", "brook"];

/** What is in each file: samples a second, and for how many ears. scripts/dyning/sound.mjs decides it, a test holds this to the files. */
export const SHAPE: Readonly<Record<RecordName, { readonly rate: number; readonly ears: 1 | 2 }>> = {
  shore: { rate: 32000, ears: 2 },
  roar: { rate: 24000, ears: 2 },
  hiss: { rate: 32000, ears: 2 },
  day: { rate: 24000, ears: 2 },
  night: { rate: 16000, ears: 2 },
  wind: { rate: 16000, ears: 2 },
  brook: { rate: 24000, ears: 1 },
  calls: { rate: 32000, ears: 1 },
};

const fileOf = (name: RecordName): { readonly url: string; readonly seconds: number } => (name === "calls" ? CALLS : LOOPS[name]);

/** What one takes up, unpacked at `rate`, in bytes: a sample is four. */
export const sizeOf = (name: RecordName, rate: number = SHAPE[name].rate): number => fileOf(name).seconds * rate * SHAPE[name].ears * 4;

/** What they may take up together. At their own rates all of them are 46 million bytes. */
export const ROOM = 52e6;
/** On a phone that has enough to do: the sea, the splashes and the wind. The crickets are the synthesis' own there. */
export const ROOM_LOW = 31e6;

export type Library = {
  /** Fetch the next one that is `needed`, unless one is on its way. */
  next(needed: (name: RecordName) => boolean): void;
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
  report(e: unknown): void;
  room: number;
};

export function createLibrary(means: Means): Library {
  const left = [...ORDER];
  const off = new AbortController();
  let busy = false;
  let room = means.room;

  async function bring(name: RecordName): Promise<void> {
    const bytes = await means.load(fileOf(name).url, off.signal);
    if (off.signal.aborted) return;
    const sound = await means.unpack(name, bytes);
    if (!off.signal.aborted) means.arrive(name, sound);
  }

  return {
    next(needed) {
      if (busy || off.signal.aborted) return;
      const i = left.findIndex(needed);
      if (i < 0) return;
      // Whatever becomes of it, it is not asked for again: the synthesis goes on making that sound.
      const [name] = left.splice(i, 1);
      const size = sizeOf(name, means.rate(name));
      if (size > room) return;
      room -= size;
      busy = true;
      bring(name)
        .catch((e: unknown) => {
          if (!off.signal.aborted) means.report(e);
        })
        .finally(() => {
          busy = false;
        });
    },
    close() {
      left.length = 0;
      off.abort();
    },
  };
}

export async function loadFile(url: string, signal: AbortSignal): Promise<ArrayBuffer> {
  const res = await fetch(url, { signal, priority: "low" });
  if (!res.ok) throw new Error(`dyning: ${url} answered ${res.status}`);
  return res.arrayBuffer();
}

/** Somewhere to unpack at a rate of our own. An old Safari has nothing under 44100, and then it is done at the speaker's. */
function smallRoom(rate: number): BaseAudioContext | null {
  try {
    return new OfflineAudioContext(1, 1, rate);
  } catch {
    return null;
  }
}

/** How a browser does it: at what rate this one comes out, and out it comes. */
export const rateIn = (ctx: BaseAudioContext, name: RecordName): number => (smallRoom(SHAPE[name].rate) ?? ctx).sampleRate;
export const unpackIn = (ctx: BaseAudioContext, name: RecordName, bytes: ArrayBuffer): Promise<AudioBuffer> =>
  (smallRoom(SHAPE[name].rate) ?? ctx).decodeAudioData(bytes);
