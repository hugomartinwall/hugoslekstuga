/**
 * What the game keeps on the device, and the only file in it that touches
 * storage.
 *
 *   hugoslekstuga:dyning:save     { v: 1, breaks, floats, places, rides, taught }: the sea's half
 *   hugoslekstuga:dyning:life     { v: 1, money, earned, boards, board, owns, wears, routes, done }: the land's
 *   hugoslekstuga:dyning:errands  { v: 1, day, now, times, ... }: who wants what from him (sim/errands/book.ts)
 *   hugoslekstuga:dyning:racks    ["sillen", null, ...]: which of his boards stands in which rack at home
 *   hugoslekstuga:dyning:muted    "1" or "0"
 *   hugoslekstuga:dyning:music    "1" or "0"
 *   hugoslekstuga:dyning:motion   "auto" (as the system says), "on" (all of it) or "off" (as little as will do)
 *   hugoslekstuga:dyning:quality  "auto", "low", "medium" or "high"
 *   hugoslekstuga:dyning:hands    { latch, lefty, sense, flip }: how he likes his keys and his thumbs (input/controls.ts)
 *   hugoslekstuga:dyning:photo:*  one for each of the four waves: the picture of the best ride on it, as a data URL
 *   hugoslekstuga:dyning:ghost:*  one for each route: how he went when he was quickest (sim/life/track.ts)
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
 * Everything in the sea's record only ever grows: bests, counts and lists
 * of things found. So two tabs, or a tab and what it wrote yesterday, meet
 * in the better of each, and nobody loses a float by having the game open
 * twice.
 *
 * Money does not only grow, so the land's record is met another way: a tab
 * knows what stood there when it last looked, and writes down what it has
 * made and spent since, on top of what stands there now. It is a record of
 * its own so that a page from before there was any land, still open in
 * another tab, goes on writing its old one and never touches the wallet.
 *
 * Nothing here runs when the module is loaded.
 */
import { ON_CARD } from "./content/copy";
import { newLife } from "./sim/afoot";
import type { BoardId, BreakBest, BreakId, DyningSave, Life, Look, Medal, Photos, QualityTier, RideResult } from "./types";

export const KEY = {
  save: "hugoslekstuga:dyning:save",
  life: "hugoslekstuga:dyning:life",
  errands: "hugoslekstuga:dyning:errands",
  racks: "hugoslekstuga:dyning:racks",
  muted: "hugoslekstuga:dyning:muted",
  music: "hugoslekstuga:dyning:music",
  motion: "hugoslekstuga:dyning:motion",
  quality: "hugoslekstuga:dyning:quality",
  hands: "hugoslekstuga:dyning:hands",
} as const;

const photoKey = (id: BreakId): string => `hugoslekstuga:dyning:photo:${id}`;
const ghostKey = (route: string): string => `hugoslekstuga:dyning:ghost:${route}`;
/** The most the way of one run may weigh, written down: five minutes of it are a fifth of this. */
const GHOST_MOST = 120_000;
/** What a picture looks like when it is written down, and the most it may weigh. */
const PHOTO = "data:image/jpeg;base64,";
const PHOTO_MOST = 600_000;

/** What a storage must answer. The browser's does; so do the suite's stand-ins. */
export type StorageLike = Pick<Storage, "getItem" | "setItem">;

export type MotionPref = "auto" | "on" | "off";
export type QualityPref = "auto" | QualityTier;
/** The same as HandsPrefs in input/controls.ts: this file knows nothing of the page. */
export type HandsPref = { latch: boolean; lefty: boolean; sense: number; flip: boolean };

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
  /** What is his and what he has done on land, never null: somebody new when nothing is stored or it cannot be read. */
  readLife(): Life;
  /**
   * Write it down. What another tab has made, spent or bought since this one last looked is in what comes back: go on
   * from that. `board` and `wears` are left as they are given.
   */
  keepLife(life: Life): Life;
  /** The same, and nothing is written: for a look at what another tab has done. Only for whoever has written down all of his own. */
  meetLife(life: Life): Life;
  /** The way he went when he was quickest on a route, as sim/life/track.ts packs it. */
  readGhost(route: string): string | null;
  writeGhost(route: string, track: string): void;
  /** What people want from him, and how it stands, as sim/errands/book.ts writes it. */
  readErrands(): string | null;
  writeErrands(book: string): void;
  /** Which of his boards he has left in which rack at home, one after the other, null for an empty one. None at all when nobody has written it down. */
  readRacks(): (BoardId | null)[];
  writeRacks(stand: readonly (BoardId | null)[]): void;
  readMuted(): boolean;
  writeMuted(muted: boolean): void;
  readMusic(): boolean;
  writeMusic(on: boolean): void;
  readMotion(): MotionPref;
  writeMotion(pref: MotionPref): void;
  readQuality(): QualityPref;
  writeQuality(pref: QualityPref): void;
  readHands(): HandsPref;
  writeHands(pref: HandsPref): void;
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

// ---------------------------------------------------------------- the land's record

const BOARD_IDS: readonly BoardId[] = ["gamla", "bordet", "sillen", "potatisen", "lagom", "tvillingarna", "blixten", "mormors", "guldfisken"];
const MEDALS: readonly Medal[] = ["bronze", "silver", "gold"];
/** Longer than any list of things done can be: each coin run, crate and door of the island is one. */
const DONE_MOST = 600;

const isBoard = (v: unknown): v is BoardId => BOARD_IDS.includes(v as BoardId);
const name = (v: unknown): string | null => (typeof v === "string" && v.length > 0 && v.length <= 40 ? v : null);
const union = <T>(...lists: readonly (readonly T[])[]): T[] => [...new Set(lists.flat())];
/** Boards in the order of the shop, whatever order they were bought in. */
const inOrder = (ids: readonly BoardId[]): BoardId[] => BOARD_IDS.filter((id) => ids.includes(id));

function parseLook(v: unknown, was: Look): Look {
  if (v === null || typeof v !== "object") return was;
  const r = v as Record<string, unknown>;
  const maybe = (k: "top" | "feet" | "head" | "eyes"): string | null => (r[k] === null ? null : (name(r[k]) ?? was[k]));
  return {
    hair: name(r.hair) ?? was.hair,
    dye: typeof r.dye === "string" && /^#[0-9a-f]{6}$/i.test(r.dye) ? r.dye : was.dye,
    top: maybe("top"),
    legs: name(r.legs) ?? was.legs,
    feet: maybe("feet"),
    head: maybe("head"),
    eyes: maybe("eyes"),
  };
}

function parseRoutes(v: unknown): Life["routes"] {
  const out: Life["routes"] = {};
  if (v === null || typeof v !== "object" || Array.isArray(v)) return out;
  for (const [id, q] of Object.entries(v as Record<string, unknown>).slice(0, 60)) {
    if (!name(id) || q === null || typeof q !== "object") continue;
    const r = q as Record<string, unknown>;
    const best = amount(r.best, 36_000);
    const runs = count(r.runs);
    if (best > 0 || runs > 0) out[id] = { best, medal: MEDALS.find((m) => m === r.medal) ?? null, runs: Math.max(1, runs) };
  }
  return out;
}

/** A stored life, read field by field like the other record. */
export function parseLife(raw: string | null): Life {
  const life = newLife();
  if (raw === null) return life;
  let o: unknown;
  try {
    o = JSON.parse(raw);
  } catch {
    return life;
  }
  if (o === null || typeof o !== "object" || (o as { v?: unknown }).v !== 1) return life;
  const r = o as Record<string, unknown>;
  life.money = count(r.money);
  // Nobody has more in his pocket than he ever made.
  life.earned = Math.max(life.money, count(r.earned));
  if (Array.isArray(r.boards)) life.boards = inOrder(union(life.boards, r.boards.filter(isBoard)));
  if (isBoard(r.board) && life.boards.includes(r.board)) life.board = r.board;
  if (Array.isArray(r.owns)) life.owns = union(life.owns, words(r.owns));
  life.wears = parseLook(r.wears, life.wears);
  life.routes = parseRoutes(r.routes);
  if (Array.isArray(r.done)) life.done = union(r.done.map(name).filter((s) => s !== null)).slice(0, DONE_MOST);
  return life;
}

const quicker = (a: number, b: number): number => (a > 0 && b > 0 ? Math.min(a, b) : Math.max(a, b));
const finer = (a: Medal | null, b: Medal | null): Medal | null => MEDALS[Math.max(MEDALS.indexOf(a as Medal), MEDALS.indexOf(b as Medal))] ?? null;

/**
 * What stands on the device now, and what has come and gone here since `was`
 * was read from it. Counted both as made and as spent, so that two tabs that
 * buy and sell at once end up with one honest sum.
 */
export function meetLives(disk: Life, was: Life, now: Life): Life {
  const spent = (l: Life): number => l.earned - l.money;
  // Less than there was: it has been emptied meanwhile, or it can no longer be written in. What this tab knew still holds.
  const kept = disk.earned < was.earned || spent(disk) < spent(was) ? was : disk;
  const earned = kept.earned + Math.max(0, now.earned - was.earned);
  const gone = spent(kept) + Math.max(0, spent(now) - spent(was));
  const routes: Life["routes"] = {};
  for (const id of union(Object.keys(disk.routes), Object.keys(was.routes), Object.keys(now.routes))) {
    const all = [disk.routes[id], was.routes[id], now.routes[id]].filter((q) => q !== undefined);
    const runs = Math.max(disk.routes[id]?.runs ?? 0, was.routes[id]?.runs ?? 0) + Math.max(0, (now.routes[id]?.runs ?? 0) - (was.routes[id]?.runs ?? 0));
    routes[id] = { best: all.reduce((b, q) => quicker(b, q.best), 0), medal: all.reduce<Medal | null>((m, q) => finer(m, q.medal), null), runs };
  }
  return {
    money: Math.max(0, earned - gone),
    earned,
    boards: inOrder(union(disk.boards, was.boards, now.boards)),
    board: now.board,
    owns: union(disk.owns, was.owns, now.owns),
    wears: { ...now.wears },
    routes,
    done: union(disk.done, was.done, now.done).slice(0, DONE_MOST),
  };
}

/** Rack by rack: what is no board is an empty one, and so is the second one that the same board stands in. */
function parseRacks(raw: string | null): (BoardId | null)[] {
  if (raw === null) return [];
  try {
    const o: unknown = JSON.parse(raw);
    return Array.isArray(o) ? o.slice(0, LONGEST).map((v: unknown, i) => (isBoard(v) && o.indexOf(v) === i ? v : null)) : [];
  } catch {
    return [];
  }
}

/** How he likes his hands, field by field: what is not there is as it is for everybody. */
function parseHands(raw: string | null): HandsPref {
  const out: HandsPref = { latch: false, lefty: false, sense: 1, flip: false };
  if (raw === null) return out;
  try {
    const o: unknown = JSON.parse(raw);
    if (o === null || typeof o !== "object") return out;
    const r = o as Record<string, unknown>;
    for (const k of ["latch", "lefty", "flip"] as const) if (typeof r[k] === "boolean") out[k] = r[k];
    if (typeof r.sense === "number" && Number.isFinite(r.sense)) out.sense = Math.max(0.4, Math.min(2.5, r.sense));
  } catch {
    /* somebody has been in there with a pencil */
  }
  return out;
}

const copyLife = (l: Life): Life => ({
  ...l,
  boards: [...l.boards],
  owns: [...l.owns],
  wears: { ...l.wears },
  routes: Object.fromEntries(Object.entries(l.routes).map(([id, q]) => [id, { ...q! }])),
  done: [...l.done],
});

const BESTS = ["score", "height", "speed", "barrel", "metres"] as const;
/** What is kept has two decimals. The card it was on was written from all of them, and may have been rounded up from so much more. */
const LOST = 0.0049;

export function createStore(local: StorageLike | null): Store {
  // What has been written, kept here as well: where storage is blocked
  // the game plays from these, and says nothing about it.
  let mem = noSave();
  /** The land's record as this tab last saw it. */
  let life: Life | null = null;
  const kept = new Map<string, string>();
  const photos: Photos = {};
  const ghosts = new Map<string, string>();

  const get = (key: string): string | null => {
    try {
      return local?.getItem(key) ?? null;
    } catch {
      return null;
    }
  };
  /** Says whether it stands there now. Where storage is blocked, or full, the game plays on from memory. */
  const set = (key: string, value: string): boolean => {
    try {
      local?.setItem(key, value);
      return true;
    } catch {
      return false;
    }
  };
  /** What he has and what he has done. Where there is no room for it the pictures go, one after the other, until there is. */
  const keep = (key: string, value: string): void => {
    for (const id of BREAK_IDS) {
      if (set(key, value)) return;
      if (get(photoKey(id))) set(photoKey(id), "");
    }
    set(key, value);
  };

  /** What stands there now, and on top of it what has come and gone here since this tab last looked. */
  const met = (now: Life): Life => meetLives(parseLife(get(KEY.life)), life ?? newLife(), now);
  const copy = (s: DyningSave): DyningSave => better(s, s);
  const readSave = (): DyningSave => {
    // Another tab may have surfed since this one read it.
    mem = better(mem, parseSave(get(KEY.save)));
    return copy(mem);
  };
  const write = (next: DyningSave): DyningSave => {
    mem = copy(next);
    keep(KEY.save, JSON.stringify(mem));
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
      const made = { score: ride.score, height: ride.height, speed: ride.topSpeed, barrel: ride.barrel, metres: ride.metres };
      const now = parseBest({ ...made, rides: 1 })!;
      const best = was ? BESTS.filter((k) => ON_CARD[k](made[k]) > ON_CARD[k](was[k] + LOST)) : (["score"] as RideResult["best"]);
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

    readLife() {
      life ??= parseLife(get(KEY.life));
      return copyLife(life);
    },
    keepLife(now) {
      life = met(now);
      keep(KEY.life, JSON.stringify({ v: 1, ...life }));
      return copyLife(life);
    },
    meetLife(now) {
      life = met(now);
      return copyLife(life);
    },
    readGhost(route) {
      const track = ghosts.get(route) ?? get(ghostKey(route));
      return track && track.length < GHOST_MOST ? track : null;
    },
    writeGhost(route, track) {
      if (track.length >= GHOST_MOST) return;
      ghosts.set(route, track);
      set(ghostKey(route), track);
    },

    readErrands: () => get(KEY.errands) ?? kept.get(KEY.errands) ?? null,
    writeErrands(book) {
      kept.set(KEY.errands, book);
      keep(KEY.errands, book);
    },
    readRacks: () => parseRacks(get(KEY.racks) ?? kept.get(KEY.racks) ?? null),
    writeRacks(stand) {
      const text = JSON.stringify(stand);
      kept.set(KEY.racks, text);
      set(KEY.racks, text);
    },

    readMuted: () => muted.read() === "1",
    writeMuted: (on) => muted.write(on ? "1" : "0"),
    readMusic: () => music.read() === "1",
    writeMusic: (on) => music.write(on ? "1" : "0"),
    readMotion: motion.read,
    writeMotion: motion.write,
    readQuality: quality.read,
    writeQuality: quality.write,
    readHands: () => parseHands(get(KEY.hands) ?? kept.get(KEY.hands) ?? null),
    writeHands(pref) {
      const text = JSON.stringify(parseHands(JSON.stringify(pref)));
      kept.set(KEY.hands, text);
      set(KEY.hands, text);
    },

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
