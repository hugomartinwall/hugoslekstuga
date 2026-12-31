/**
 * What the game keeps on the device, and the only file in it that touches
 * storage.
 *
 *   hugoslekstuga:dyning:save     { v: 1, breaks, floats, places, rides, taught }
 *   hugoslekstuga:dyning:muted    "1" or "0"
 *   hugoslekstuga:dyning:music    "1" or "0"
 *   hugoslekstuga:dyning:motion   "auto" (as the system says), "on" (all of it) or "off" (as little as will do)
 *   hugoslekstuga:dyning:quality  "auto", "low", "medium" or "high"
 *   hugoslekstuga:dyning:photo:*  one for each of the four waves: the picture of the best ride on it, as a data URL
 *
 * The storage is handed in (`createStore(storage)`), so the suite and the
 * robots can hand in a memory one, one that throws, or none; game.ts hands
 * in the browser's, found by `browserStorage()`. Every read and every write
 * is in a try/catch. Storage that is blocked (a private window, a full
 * quota) is tolerated in silence: the game plays from memory, and nothing
 * says so.
 *
 * A picture is a hundred times the size of everything else, so it is not in
 * the record, and it is the first to go without when there is no room.
 *
 * Everything in the record only ever grows: bests, counts and lists of
 * things found. So two tabs, or a tab and what it wrote yesterday, meet in
 * the better of each, and nobody loses a float by having the game open
 * twice.
 *
 * Nothing here runs when the module is loaded.
 */
import type { BreakBest, BreakId, DyningSave, Photos, QualityTier, RideResult } from "./types";

export const KEY = {
  save: "hugoslekstuga:dyning:save",
  muted: "hugoslekstuga:dyning:muted",
  music: "hugoslekstuga:dyning:music",
  motion: "hugoslekstuga:dyning:motion",
  quality: "hugoslekstuga:dyning:quality",
} as const;

const photoKey = (id: BreakId): string => `hugoslekstuga:dyning:photo:${id}`;
/** What a picture looks like when it is written down, and the most it may weigh. */
const PHOTO = "data:image/jpeg;base64,";
const PHOTO_MOST = 600_000;

/** What a storage must answer. The browser's does; so do the suite's stand-ins. */
export type StorageLike = Pick<Storage, "getItem" | "setItem">;

export type MotionPref = "auto" | "on" | "off";
export type QualityPref = "auto" | QualityTier;

/** An empty record. A new one each time: it is written into. */
export const noSave = (): DyningSave => ({ v: 1, breaks: {}, floats: [], places: [], rides: 0, taught: [] });

export type Store = {
  /** The record, never null: an empty one when nothing is stored or it cannot be read. */
  readSave(): DyningSave;
  /**
   * A ride has ended: the record raised by it, written at once, and which
   * of the break's bests it beat. A break's first ride beats them all by
   * being the first, which is not news: then only its score is named.
   */
  rideEnded(ride: RideResult): { save: DyningSave; best: RideResult["best"] };
  floatFound(index: number): DyningSave;
  placeSeen(id: string): DyningSave;
  /** This has been done once: its hint is not needed again. */
  learned(key: string): DyningSave;
  readMuted(): boolean;
  writeMuted(muted: boolean): void;
  readMusic(): boolean;
  writeMusic(on: boolean): void;
  readMotion(): MotionPref;
  writeMotion(pref: MotionPref): void;
  readQuality(): QualityPref;
  writeQuality(pref: QualityPref): void;
  /** The best ride on each wave, as the photographer saw it. */
  readPhotos(): Photos;
  writePhoto(id: BreakId, url: string): Photos;
};

const BREAK_IDS: readonly BreakId[] = ["plask", "langdans", "strupen", "mormor"];
/** No list in the record can honestly be longer than this. */
const LONGEST = 200;

/** The browser's storage, or null when it cannot be reached (reaching it can throw, in a frame or a private window). */
export function browserStorage(): StorageLike | null {
  try {
    return window.localStorage ?? null;
  } catch {
    return null;
  }
}

/** A number, 0 or more, with no more decimals than anybody reads; anything else is 0. */
function amount(v: unknown, most: number): number {
  return typeof v === "number" && Number.isFinite(v) && v > 0 ? Math.min(most, Math.round(v * 100) / 100) : 0;
}

function count(v: unknown): number {
  return Math.floor(amount(v, 1e9));
}

function parseBest(v: unknown): BreakBest | null {
  if (v === null || typeof v !== "object") return null;
  const r = v as Record<string, unknown>;
  const best: BreakBest = {
    score: amount(r.score, 10),
    height: amount(r.height, 60),
    speed: amount(r.speed, 100),
    barrel: amount(r.barrel, 600),
    metres: amount(r.metres, 1e5),
    rides: count(r.rides),
  };
  // Bests without a ride to have set them: somebody has been in there with a pencil. One ride, then.
  if (best.rides === 0 && (best.score > 0 || best.metres > 0)) best.rides = 1;
  return best.rides > 0 ? best : null;
}

function words(v: unknown): string[] {
  if (!Array.isArray(v)) return [];
  const out = new Set<string>();
  for (const s of v) if (typeof s === "string" && s.length > 0 && s.length <= 40 && out.size < LONGEST) out.add(s);
  return [...out];
}

function numbers(v: unknown): number[] {
  if (!Array.isArray(v)) return [];
  const out = new Set<number>();
  for (const n of v) if (typeof n === "number" && Number.isInteger(n) && n >= 0 && n < LONGEST) out.add(n);
  return [...out].sort((a, b) => a - b);
}

/** A stored record, read field by field: what cannot be read is left out, and the rest is kept. A record of another version is none. */
export function parseSave(raw: string | null): DyningSave {
  const save = noSave();
  if (raw === null) return save;
  let o: unknown;
  try {
    o = JSON.parse(raw);
  } catch {
    return save;
  }
  if (o === null || typeof o !== "object" || (o as { v?: unknown }).v !== 1) return save;
  const r = o as Record<string, unknown>;
  if (r.breaks !== null && typeof r.breaks === "object") {
    for (const id of BREAK_IDS) {
      const best = parseBest((r.breaks as Record<string, unknown>)[id]);
      if (best) save.breaks[id] = best;
    }
  }
  save.floats = numbers(r.floats);
  save.places = words(r.places);
  save.rides = count(r.rides);
  save.taught = words(r.taught);
  return save;
}

/** Two records meet in the better of each. */
export function better(a: DyningSave, b: DyningSave): DyningSave {
  const out = noSave();
  for (const id of BREAK_IDS) {
    const p = a.breaks[id];
    const q = b.breaks[id];
    if (p && q) {
      out.breaks[id] = {
        score: Math.max(p.score, q.score),
        height: Math.max(p.height, q.height),
        speed: Math.max(p.speed, q.speed),
        barrel: Math.max(p.barrel, q.barrel),
        metres: Math.max(p.metres, q.metres),
        rides: Math.max(p.rides, q.rides),
      };
    } else if (p ?? q) out.breaks[id] = { ...(p ?? q)! };
  }
  out.floats = numbers([...a.floats, ...b.floats]);
  out.places = words([...a.places, ...b.places]);
  out.taught = words([...a.taught, ...b.taught]);
  out.rides = Math.max(a.rides, b.rides);
  return out;
}

const BESTS = ["score", "height", "speed", "barrel", "metres"] as const;

export function createStore(local: StorageLike | null): Store {
  // What has been written, kept here as well: where storage is blocked
  // the game plays from these, and says nothing about it.
  let mem = noSave();
  const kept = new Map<string, string>();
  const photos: Photos = {};

  const get = (key: string): string | null => {
    try {
      return local?.getItem(key) ?? null;
    } catch {
      return null;
    }
  };
  const set = (key: string, value: string): void => {
    try {
      local?.setItem(key, value);
    } catch {
      /* blocked, or full: the game plays on from memory */
    }
  };

  const copy = (s: DyningSave): DyningSave => better(s, s);
  const readSave = (): DyningSave => {
    // Another tab may have surfed since this one read it.
    mem = better(mem, parseSave(get(KEY.save)));
    return copy(mem);
  };
  const write = (next: DyningSave): DyningSave => {
    mem = copy(next);
    set(KEY.save, JSON.stringify(mem));
    return copy(mem);
  };

  /** One of a few words, or what it was last set to here, or what it is when nobody has said. */
  function choice<T extends string>(key: string, all: readonly T[], otherwise: T): { read(): T; write(v: T): void } {
    return {
      read() {
        const raw = get(key) ?? kept.get(key);
        return all.find((v) => v === raw) ?? all.find((v) => v === kept.get(key)) ?? otherwise;
      },
      write(v) {
        kept.set(key, v);
        set(key, v);
      },
    };
  }
  const muted = choice(KEY.muted, ["1", "0"], "0");
  const music = choice(KEY.music, ["1", "0"], "1");
  const motion = choice<MotionPref>(KEY.motion, ["auto", "on", "off"], "auto");
  const quality = choice<QualityPref>(KEY.quality, ["auto", "low", "medium", "high"], "auto");

  return {
    readSave,
    rideEnded(ride) {
      const s = readSave();
      s.rides++;
      if (!ride.break) return { save: write(s), best: [] };
      const was = s.breaks[ride.break];
      const now = parseBest({ score: ride.score, height: ride.height, speed: ride.topSpeed, barrel: ride.barrel, metres: ride.metres, rides: 1 })!;
      const best = was ? BESTS.filter((k) => now[k] > was[k]) : (["score"] as RideResult["best"]);
      s.breaks[ride.break] = {
        score: Math.max(now.score, was?.score ?? 0),
        height: Math.max(now.height, was?.height ?? 0),
        speed: Math.max(now.speed, was?.speed ?? 0),
        barrel: Math.max(now.barrel, was?.barrel ?? 0),
        metres: Math.max(now.metres, was?.metres ?? 0),
        rides: (was?.rides ?? 0) + 1,
      };
      return { save: write(s), best };
    },
    floatFound(index) {
      const s = readSave();
      return write({ ...s, floats: [...s.floats, index] });
    },
    placeSeen(id) {
      const s = readSave();
      return write({ ...s, places: [...s.places, id] });
    },
    learned(key) {
      const s = readSave();
      return write({ ...s, taught: [...s.taught, key] });
    },

    readMuted: () => muted.read() === "1",
    writeMuted: (on) => muted.write(on ? "1" : "0"),
    readMusic: () => music.read() === "1",
    writeMusic: (on) => music.write(on ? "1" : "0"),
    readMotion: motion.read,
    writeMotion: motion.write,
    readQuality: quality.read,
    writeQuality: quality.write,

    readPhotos() {
      for (const id of BREAK_IDS) {
        const url = photos[id] ? null : get(photoKey(id));
        // It goes into the page as a picture: anything that does not say it is one is left where it is.
        if (url?.startsWith(PHOTO) && url.length < PHOTO_MOST) photos[id] = url;
      }
      return { ...photos };
    },
    writePhoto(id, url) {
      if (url.startsWith(PHOTO) && url.length < PHOTO_MOST) {
        photos[id] = url;
        set(photoKey(id), url);
      }
      return { ...photos };
    },
  };
}
