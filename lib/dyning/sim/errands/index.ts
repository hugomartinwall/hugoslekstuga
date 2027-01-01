/**
 * People who want something from him.
 *
 *   state.invite((ways) => (errands = createErrands({ ...ways, somebody, mouth, him, seen, book })));
 *   errands.line      what he is on, for the line under the small map; null when nobody is waiting for anything
 *   errands.bag       what sticks out of the bag on his back
 *   errands.cat       where Skorpan sits, and at what she looks
 *   errands.finds     what lies in the wreck
 *   errands.racer     Pelle, at a flag or running
 *   errands.fruit     fourteen oranges, and the crate they were in
 *
 * He talks to somebody who wants something, and he has it. There is no list
 * and nobody asks him yes or no: one thing at a time is in the bag, and the
 * small map shows where it goes. Whoever is not asked today asks another
 * day. If he forgets, somebody says so the next morning. If he would rather
 * not, he goes back to the one who gave it: they say once more where it goes,
 * and after that they take it back.
 *
 * It is a guest of the game (game-state.ts, Guest): asked what the action
 * key does, and stepped last of all with everything that has happened. The
 * words and the numbers are content/errands.ts, what is remembered is
 * book.ts. Pure: the same clock and the same steps, the same day.
 */
import { AGAIN_PAYS, CAP, CARRIES, CAT, DENNIS, ERRANDS, NOON, NOTE, ORANGES, PELLE, TWINS, type ByLeft, type Carry, type ErrandId, type Find, type Thing } from "../../content/errands";
import { personOf, type Who } from "../../content/feed";
import { DAY } from "../../content/tune";
import type { Spot } from "../../land/format";
import { makeTouch, type Solid } from "../../land/solid";
import type { RideEvent, V3 } from "../../types";
import type { Guest, Ways } from "../game-state";
import { dice } from "../life/dice";
import type { Offer } from "../life/here";
import { meetBooks, parseBook, writeBook, type Book } from "./book";
import { createOranges, type Orange } from "./oranges";
import { createPelle, type Racer } from "./pelle";

export type ErrandWorld = Ways & {
  /** Is somebody at this spot, to be talked to? */
  somebody(spot: string): boolean;
  /** Where the mouth of somebody with a name is, when he is about. */
  mouth(who: string): V3 | null;
  /** His feet: on land, and on the board. */
  him(): V3;
  /** How many see him. */
  seen(): number;
  /** Where the errands are written down (save.ts). */
  book: { read(): string | null; write(text: string): void };
};

/** What he is on, as the screen says it. */
export type ErrandLine = {
  line: string;
  /** How it stands: 31 left. */
  more: string;
  /** Where it goes, and in whose colour the map shows it. Null: it has no place. */
  at: V3 | null;
  dye: string;
  /** 0..1 of the time that there is, when it has one. */
  hurry: number | null;
  /** Who wants it, and what they said: for the phone. */
  who: string;
  told: string;
};

export type CatSeen = {
  /** Under her, m, and which way she sits. */
  p: V3;
  yaw: number;
  /** What she looks at: him, or whatever it is that cats look at. */
  look: V3 | null;
  /** She has been run at, and is looking at something else. */
  huff: boolean;
  /** At home with the one she lives with. */
  home: boolean;
};
/** `level`: it lies on the captain's bench, which does not lean as she does. */
export type FindSeen = Find & { at: V3; level?: true };

export type Errands = Guest & {
  offers(p: V3): readonly Offer[];
  talk(spot: string, who: string): string | null;
  readonly line: ErrandLine | null;
  readonly bag: { thing: Thing; left: number } | null;
  readonly cat: CatSeen | null;
  readonly finds: readonly FindSeen[];
  /** What he has got back out of the wreck, and still has in the bag. */
  readonly kept: readonly string[];
  /** Counts up when the record has got to the radio: from then on it is what they play. */
  readonly aired: number;
  /** Pelle, when he is at a flag, runs, or is there already. */
  readonly racer: Racer | null;
  /** The crate, whether it has given up, and the oranges as they roll. */
  readonly fruit: { p: V3; yaw: number; spilt: boolean; list: readonly Orange[] } | null;
  /** Names of those who are not at their place just now, and the places (their ids) where something of the captain's lies (sim/people). One set, the same all the time. */
  readonly elsewhere: ReadonlySet<string>;
  /** And the spot where somebody waits for what he has in the bag, when it is somebody without a name: he has no hours of his own. */
  readonly awaited: ReadonlySet<string>;
  /** What there is to stand on: for Pelle's feet. */
  readonly solid: Solid;
  readonly book: Readonly<Book>;
  /** Write down what has not been yet. */
  keep(): void;
};

const HARD = {
  /** What is looked for round him is looked for so often, s. */
  every: 0.25,
  /** Nearer than this one hands something over, m. */
  reach: 2.4,
  /** The cat: so near he can sit down with her, no faster than this, m/s; and run at from so near, so fast, she has had enough, for so long, s. */
  cat: 1.9,
  slow: 2.6,
  runAt: 3.4,
  run: 4.4,
  huff: 3.2,
  sees: 15,
  /** So long on the water, s, and he has gone out there with her: a visit begins there for a moment, also one that begins at his own door. */
  out: 5,
  /** After so long, s, a thing that has not got there by the morning has been forgotten. What he has slept of it is not held against him. */
  forgets: 240,
  /** When the sun goes so far in one step, of a day, he has slept in between. */
  sleeps: 0.001,
  /** If it does so at all: in a hammock it goes as soon as it is dark round him. So long after he has lain down, s, it has not, because something carried him off first; whoever moves it after that does it by hand. */
  naps: 3,
  /** How far off he may be and still be told the rest, m. */
  hears: 16,
  /** He gives nothing back in the same breath: so long after the last press, s, the key begins to say so, and only when it has said so for so long does it do it. (For whoever hammers it, that is the last one that was heard: it does nothing for a second after each, ISLAND.rests.) */
  breath: 2.2,
  sure: 0.45,
  /** Who has something for him has the first word when he comes as near as this, m, for so long, s. Then what lies before him is there as well. */
  before: 2.8,
  first: 3.5,
} as const;

const reads = (text: string): number => Math.max(2.4, Math.min(7, 1.2 + text.length * 0.052));
const words = <T extends readonly unknown[]>(table: ByLeft<T>, share: number): readonly [number, ...T] => table.find((r) => share >= r[0]) ?? table[table.length - 1];
const filled = (text: string, left: number, count: number): string => text.replace("{left}", String(left)).replace("{count}", String(count));
const NONE: readonly Offer[] = [];
const AROUND: readonly V3[] = [[1, 0, 0], [-1, 0, 0], [0, 0, 1], [0, 0, -1]];
/** Sunrise, as a share of the day. */
const DAWN = 0.25;
/** Two different errands never roll the same dice. */
const ORDER: readonly ErrandId[] = ["wax", "cones", "buns", "record", "parcel", "letter", "cap", "cat", "proof", "noon", "twins"];

export function createErrands(w: ErrandWorld): Errands {
  const { solid, roam, purse } = w;
  const spots = new Map<string, Spot>(solid.land.spots.map((s) => [s.id, s]));
  const book = parseBook(w.book.read());
  const hit = makeTouch();
  /** What his hands have set going and what has to be told: done in the next step, which has somewhere to put it. */
  let todo: ((out: RideEvent[]) => void)[] = [];
  /** What is still to be said, one after the other. */
  let speech: { who: string; text: string; in: number; at: V3 | null; spot: Spot | null }[] = [];
  let quiet: number = 6;
  let look = 0;
  let stale = false;
  let rest = 0;
  let running = false;
  let wet = false;
  let dayWas = w.day();
  /** He has lain down in a hammock, and the sun has not moved yet: so long it still may, s. */
  let naps = 0;
  let wishIn: number = ERRANDS.wish;
  const wished = new Set<ErrandId>();
  let huff = 0;
  let snubbed = false;
  let aired = 0;
  /** Has he stood anywhere yet in this visit, and how long has he been on the water, s. */
  let ashore = false;
  let afloat = 0;
  let line: ErrandLine | null = null;
  let clock = 0;
  /** Whom he has told that he will not: until then, by the clock, they talk about something else. */
  const rests = new Map<ErrandId, number>();
  const lets = (id: ErrandId): boolean => (rests.get(id) ?? 0) <= clock;

  const fruit: { p: V3; yaw: number; spilt: boolean; list: readonly Orange[] } = { p: [0, 0, 0], yaw: 0, spilt: false, list: [] };
  /** Things whose floor has to be found, once: the wreck's, and her roofs. */
  const stood = (p: V3, up = 0.6, down = 2.2): V3 => (solid.floor(p[0], p[1] + up, p[2], down, hit) ? [p[0], hit.p[1], p[2]] : [...p]);
  const finds: readonly FindSeen[] = CAP.finds.map((f) => ({ ...f, at: [...f.p] }));
  const roofs = CAT.roofs.map((r) => ({ ...r, p: stood(r.p) }));

  const change = (): void => {
    stale = true;
  };
  const at = (id: string): V3 | null => spots.get(id)?.p ?? null;
  const there = (id: string, who: string): boolean => w.somebody(id) || (who !== "" && w.mouth(who) !== null && near2(w.mouth(who), at(id), 4));
  const near2 = (a: V3 | null, b: V3 | null, m: number): boolean => a !== null && b !== null && Math.hypot(a[0] - b[0], a[2] - b[2]) < m && Math.abs(a[1] - b[1]) < 4;
  const done = (): number => ORDER.reduce((n, id) => n + (book.times[id] ?? 0), 0);

  /** Is this a day for it? The first time as soon as they have heard of him, and then now and again. */
  function due(id: ErrandId, after: number): boolean {
    if (book.last[id] === book.day || book.now?.id === id) return false;
    if (!book.times[id]) return done() >= after;
    return dice(book.day, ORDER.indexOf(id), 41) < ERRANDS.back;
  }
  /** Does somebody want this now? */
  const wants = (id: ErrandId, after: number): boolean => lets(id) && due(id, after);
  const again = (id: ErrandId): 0 | 1 => (book.times[id] ? 1 : 0);
  const whole = (e: Carry): boolean => spots.has(e.from) && spots.has(e.to);
  /** Who has what he carries, by what is written where it goes. */
  const taker = (e: Carry): string => personOf(spots.get(e.to)?.note) ?? "";

  // ---------------------------------------------------------------- said, paid and written

  /** `note`: it is not said, it is read there. */
  function say(who: string, text: string, spot: Spot | null = null, note = false): void {
    todo.push((out) => {
      if (spot) out.push({ k: "use", what: note ? "sign" : "talk", id: spot.id, pos: [...spot.p], note: spot.note ?? null });
      out.push({ k: "say", who, text, seconds: reads(text) });
      quiet = Math.max(quiet, reads(text));
    });
  }
  /** And then this, when the last word has been said, if he is still about. */
  function then(who: string, text: string, spot: Spot | null, after: number): void {
    if (text) speech.push({ who, text, in: after, at: spot?.p ?? null, spot });
  }
  function pay(id: ErrandId, sum: number, what: string): void {
    const share = book.times[id] ? AGAIN_PAYS : 1;
    todo.push((out) => {
      purse.earn(Math.round((sum * share) / 5) * 5, what, out);
      purse.stir(ERRANDS.stoke, w.seen(), out);
    });
  }
  const later = (who: Who, text: string, after: number = ERRANDS.later): void => void book.later.push({ who, text, in: after });
  /** Who has begun to write. It stays in the book until it stands on the phone: the page may go before that. */
  const typing = new WeakSet<Book["later"][number]>();
  function written(dt: number): void {
    for (const q of book.later) {
      q.in = Math.max(0, q.in - dt);
      if (q.in > 0 || typing.has(q)) continue;
      // That it was noon today is true until midnight. By then he may have slept twice, or opened the page again in the morning.
      if (q.text === NOON.forgot[1] && hour() < NOON.shut) {
        book.later = book.later.filter((x) => x !== q);
        change();
        continue;
      }
      typing.add(q);
      w.write(q.who, q.text, () => {
        book.later = book.later.filter((x) => x !== q);
        change();
      });
    }
  }
  /** It has been done: today, and once more. */
  function finish(id: ErrandId): void {
    book.times[id] = (book.times[id] ?? 0) + 1;
    book.last[id] = book.day;
    if (book.now?.id === id) book.now = null;
    change();
  }

  // ---------------------------------------------------------------- something for the bag

  function take(e: Carry): string {
    const text = e.ask[again(e.id)];
    book.now = { id: e.id, step: 0, left: e.count, secs: 0, hurt: 0 };
    wet = false;
    then(e.voice, e.where, spots.get(e.from) ?? null, reads(text));
    change();
    return text;
  }

  /** It is handed over. What they say to it: said here, or by whoever is being spoken to. */
  function give(e: Carry, spoken = false): string | null {
    const { now } = book;
    const spot = spots.get(e.to);
    if (!now || now.id !== e.id || !spot) return null;
    const who = taker(e);
    const quick = e.quick && now.secs <= e.quick.within;
    const share = e.quick ? (quick ? 1 : 0) : now.left / e.count;
    const { left } = now;
    const thanks = filled(words(e.thanks, share)[1], left, e.count);
    if (!spoken) {
      roam.gesture("put", 0.5);
      if (there(e.to, who)) say(who, thanks, spot);
      else say("", NOTE, spot, true);
    }
    pay(e.id, e.pay(left) + (quick ? e.quick!.more : 0), e.line);
    const [, by, text] = words(e.later, share);
    later(by, filled(text, left, e.count));
    if (e.id === "record") aired++;
    finish(e.id);
    return thanks;
  }

  /** Some of it is gone. */
  function lose(e: Carry, n: number, text: string | undefined): void {
    const { now } = book;
    if (!now || n <= 0) return;
    const left = Math.max(e.least, now.left - n);
    if (left === now.left) return;
    now.left = left;
    change();
    if (text) say("", text);
  }

  /** `slept`: and so long, s, he has slept with it. */
  function carry(e: Carry, dt: number, slept: number, events: readonly RideEvent[]): void {
    const now = book.now!;
    const before = now.secs;
    now.secs += dt + slept;
    if (e.melts) {
      const k = (s: number): number => (s < e.melts!.after ? 0 : 1 + Math.floor((s - e.melts!.after) / e.melts!.each));
      lose(e, k(now.secs) - k(before), slept > 0 ? e.lost?.slept : e.lost?.melt);
    }
    for (const v of events) {
      if (v.k === "tumble") {
        now.hurt++;
        lose(e, e.tumble, e.lost?.fall);
      } else if (v.k === "fall") lose(e, e.wet, e.lost?.wet);
    }
    const swims = roam.mode === "foot" && (roam.move === "swim" || roam.move === "under");
    if (swims && !wet) lose(e, e.wet, e.lost?.wet);
    wet = swims;
  }

  const awaited = new Set<string>();
  /** They have rung for it, so somebody is there to take it. */
  function expect(): void {
    awaited.clear();
    const { now } = book;
    const e = now && CARRIES.find((c) => c.id === now.id);
    if (!now || !e || taker(e) !== "") return;
    if ((hour() >= ERRANDS.waits[0] && hour() < ERRANDS.waits[1]) || now.secs < ERRANDS.waitsFor) awaited.add(e.to);
  }

  // ---------------------------------------------------------------- the cap

  const capUp = (): boolean => spots.has(CAP.from) && book.last.cap !== book.day && (book.now?.id === "cap" || due("cap", 0));
  function find(f: FindSeen): void {
    roam.gesture("pick", 0.5, 0.25, () => {
      if (book.finds.includes(f.id)) return;
      book.finds.push(f.id);
      if (!book.now) book.now = { id: "cap", step: 0, left: 0, secs: 0, hurt: 0, found: true };
      if (f.id === finds[0].id) book.now.step = 1;
      book.now.left = book.finds.length;
      change();
      say("", f.said);
    }, true);
  }
  /** What lies on his bench, until he comes and takes it in. */
  let hung: readonly FindSeen[] = [];
  function hat(): void {
    // The key stands there for a moment after it has been pressed (here.ts), and thumbs are quick.
    if (book.now?.id !== "cap" || book.now.step !== 1) return;
    const spot = spots.get(CAP.from)!;
    const up = there(CAP.from, CAP.voice);
    roam.gesture("put", 0.5);
    if (up) say(CAP.voice, CAP.thanks, spot);
    else say("", CAP.note, spot, true);
    later(...(up ? CAP.later : CAP.found));
    let after = reads(CAP.thanks);
    let more = 0;
    for (const f of finds.slice(1)) {
      if (!book.finds.includes(f.id)) continue;
      more++;
      // Nobody is there: then he writes what he would have said.
      if (up) then(CAP.voice, f.back, spot, after);
      else later(CAP.who, f.back);
      after = reads(f.back);
    }
    if (!up) hung = finds.filter((f) => book.finds.includes(f.id)).map((f) => ({ ...f, at: [...f.bench.p], yaw: f.bench.yaw, level: true }));
    pay("cap", CAP.pay + CAP.each * more, more ? `A cap from '61, and ${more === 1 ? "one thing" : `${more} things`} more` : "A cap from '61");
    book.finds = [];
    finish("cap");
  }

  // ---------------------------------------------------------------- the cat

  const roofOf = (day: number): (typeof roofs)[number] | null => (roofs.length > 0 ? roofs[(day * 4 + roofs.length - 4) % roofs.length] : null);
  /** Where somebody has seen her: said when she is on a roof, and not when he has let her out himself. */
  const seenAt = (): string => {
    const r = book.cat ? null : roofOf(book.day);
    return r ? CAT.where.replace("{where}", r.where) : "";
  };
  const inBag = (): boolean => book.now?.id === "cat" && book.now.step === 1;
  /** What there is to sit on there: close under him, and out of the water. Nothing, under a moped that has just left the quay. */
  const perch = (p: V3): V3 | null => (solid.floor(p[0], p[1] + 0.6, p[2], 1.4, hit) && hit.p[1] > w.water(p[0], p[2]) + 0.35 ? [...hit.p] : null);
  const seen: { -readonly [K in keyof CatSeen]: CatSeen[K] } = { p: [0, 0, 0], yaw: 0, look: null, huff: false, home: false };
  /** Where she is, when she is not on his back. */
  function whereCat(): CatSeen | null {
    if (inBag() || !spots.has(CAT.from)) return null;
    if (book.last.cat === book.day) {
      const s = spots.get(CAT.from)!;
      seen.home = true;
      seen.p = home;
      seen.yaw = s.yaw - 0.5;
    } else {
      const r = book.cat ?? roofOf(book.day);
      if (!r) return null;
      seen.home = false;
      seen.p = r.p;
      seen.yaw = r.yaw;
    }
    const him = w.him();
    const d = Math.hypot(him[0] - seen.p[0], him[1] - seen.p[1], him[2] - seen.p[2]);
    seen.huff = huff > 0;
    seen.look = huff <= 0 && d < HARD.sees ? [him[0], him[1] + (roam.mode === "foot" && d < 2.4 ? 1.2 : 1.6), him[2]] : null;
    return seen;
  }
  /** Beside the one she lives with. */
  const home: V3 = (() => {
    const s = spots.get(CAT.from);
    return s ? stood([s.p[0] + Math.cos(s.yaw) * 1.1 + Math.sin(s.yaw) * 0.3, s.p[1], s.p[2] - Math.sin(s.yaw) * 1.1 + Math.cos(s.yaw) * 0.3], 0.5, 1) : [0, 0, 0];
  })();

  function lift(): void {
    roam.gesture("pick", 1.5, 0.95, () => {
      if (inBag() || (book.now && book.now.id !== "cat")) return;
      book.now ??= { id: "cat", step: 0, left: 1, secs: 0, hurt: 0, found: true };
      book.now.step = 1;
      book.cat = null;
      foothold();
      change();
      say("", CAT.lifted);
    });
  }
  /** As long as she is in the bag: the last dry place he stood at. There she is let out when he goes to sea. */
  function foothold(): void {
    if (!inBag() || roam.mode !== "foot" || roam.move !== "ground") return;
    const p = perch(roam.p);
    if (p) book.cat = { p, yaw: roam.yaw };
  }
  /** She is out of the bag, and sits there. If nobody knows where that would be, she has a roof. */
  function out(to: Book["cat"], text: string): void {
    book.cat = to;
    book.now!.step = 0;
    huff = HARD.huff;
    change();
    say("", text);
  }
  function brought(): void {
    if (!inBag()) return;
    const { hurt } = book.now!;
    const spot = spots.get(CAT.from)!;
    const up = there(CAT.from, CAT.voice);
    roam.gesture("put", 0.6);
    if (up) say(CAT.voice, words(CAT.thanks, hurt > 0 ? 0 : 1)[1], spot);
    else say("", CAT.note, spot, true);
    pay("cat", CAT.pay, "Skorpan, delivered");
    later(...(up ? CAT.later : CAT.found));
    book.cat = null;
    finish("cat");
  }
  function mind(dt: number, events: readonly RideEvent[]): void {
    huff = Math.max(0, huff - dt);
    if (inBag()) {
      if (roam.mode === "surf" || roam.move === "swim" || roam.move === "under") {
        afloat += dt;
        if (ashore || afloat > HARD.out) out(book.cat, CAT.wet);
        return;
      }
      ashore = true;
      afloat = 0;
      if (events.some((e) => e.k === "tumble")) {
        book.now!.hurt++;
        const p = perch(roam.p);
        out(p ? { p, yaw: roam.yaw + 2.2 } : book.cat, CAT.fell);
      }
      return;
    }
    if (roam.mode !== "foot" || book.last.cat === book.day) return;
    const c = whereCat();
    if (!c) return;
    const dx = c.p[0] - roam.p[0];
    const dz = c.p[2] - roam.p[2];
    const d = Math.hypot(dx, dz);
    // Run at, she is offended. Run past, she is not.
    if (d < HARD.runAt && Math.abs(c.p[1] - roam.p[1]) < 1.2 && Math.hypot(roam.v[0], roam.v[2]) > HARD.run && (dx * roam.v[0] + dz * roam.v[2]) / (d || 1) > HARD.run * 0.8) {
      if (huff <= 0 && !snubbed) say("", CAT.huff);
      snubbed = true;
      huff = HARD.huff;
    }
  }

  // ---------------------------------------------------------------- proof, noon, and the twins

  function pose(events: readonly RideEvent[]): void {
    if (!book.posing) return;
    const p = DENNIS.proofs[book.proofs % DENNIS.proofs.length];
    if (!events.some((e) => p.is(e))) return;
    book.posing = false;
    book.proofs++;
    const share = book.proofs > DENNIS.proofs.length ? AGAIN_PAYS : 1;
    todo.push((out) => {
      purse.earn(Math.round((p.pay * share) / 5) * 5, "Proof for Dennis", out);
      purse.stir(ERRANDS.stoke, w.seen(), out);
    });
    later(DENNIS.who, p.got, 0);
    if (book.proofs === DENNIS.proofs.length) later(DENNIS.who, DENNIS.done);
    finish("proof");
  }
  /** What he says before he says what he wants: he has the last one, or they did not believe it. */
  const asking = (): string => (book.proofs < DENNIS.proofs.length && book.proofs % 2 === 1 ? DENNIS.more : DENNIS.ask[again("proof")]);
  function dennis(): string | null {
    if (book.posing) return DENNIS.proofs[book.proofs % DENNIS.proofs.length].want;
    // One picture a time: the next one as soon as he comes back, until there are no more to take. After that, now and then.
    const all = DENNIS.proofs.length;
    if (!lets("proof") || done() < DENNIS.after || (book.proofs >= all && !wants("proof", 0))) return null;
    const p = DENNIS.proofs[book.proofs % all];
    const text = asking();
    book.posing = true;
    then(DENNIS.voice, p.want, spots.get(DENNIS.from) ?? null, reads(text));
    change();
    return text;
  }

  const hour = (): number => (((w.day() % 1) + 1) % 1);
  function asks(): string | null {
    // Who has been asked is told where until it is over: the page that is loaded again opens at half past eight.
    if (book.noon) return NOON.where;
    const d = hour();
    if (d < NOON.asks || d > NOON.last || book.last.noon === book.day || !spots.has(NOON.bell) || !lets("noon")) return null;
    book.noon = true;
    const seat = spots.get(NOON.from) ?? spots.get(NOON.seat) ?? null;
    const text = NOON.ask[again("noon")];
    then(NOON.voice, NOON.where, seat, reads(text));
    change();
    return text;
  }
  function rang(id: string): void {
    if (id !== NOON.bell || book.last.noon === book.day) return;
    const d = hour();
    const by = w.mouth(NOON.voice) ? NOON.voice : "";
    if (d >= NOON.open && d < NOON.shut) {
      if (by) say(by, NOON.thanks);
      pay("noon", NOON.pay, "The bell, at noon");
      later(...NOON.later);
      book.noon = false;
      finish("noon");
    } else if (book.noon && d < NOON.open && d > NOON.asks && by) say(by, NOON.early);
  }

  function twins(): string | null {
    if (book.said === 0) {
      if (!wants("twins", TWINS.after)) return null;
      book.said = 1;
      change();
      return TWINS.ask[again("twins")];
    }
    const text = TWINS.lines[book.said - 1];
    book.said++;
    if (book.said > TWINS.lines.length) {
      book.said = 0;
      pay("twins", TWINS.pay, "For the trouble");
      later(...TWINS.later);
      finish("twins");
    }
    change();
    return text;
  }

  // ---------------------------------------------------------------- Pelle, and the oranges

  const elsewhere = new Set<string>();
  const pelle = createPelle({
    solid, record: book.pelle, him: w.him, hour: () => hour(), today: () => book.day, changed: change,
    say: (text) => say(PELLE.voice, text),
    later: (text) => later(PELLE.who, text),
    pay(sum, what) {
      todo.push((out) => {
        purse.earn(Math.round(sum / 5) * 5, what, out);
        purse.stir(ERRANDS.stoke, w.seen(), out);
      });
    },
    talks: () => roam.gesture("talk", 1.6),
    still: () => quiet <= 0 && roam.mode === "foot" && !running,
  });

  const oranges = createOranges(solid, w.water);
  fruit.list = oranges.list;
  const crates = ORANGES.crates.map((c) => ({ ...c, p: stood(c.p) }));
  const crateOf = (day: number): (typeof crates)[number] | null => (crates.length > 0 && done() >= ORANGES.after && (book.crate === 0 || dice(day, 0, 61) < ORANGES.chance) ? crates[Math.floor(dice(day, 1, 61) * crates.length)] : null);
  let crate: (typeof crates)[number] | null = null;
  let spilt = 0;
  let got = 0;
  let summed = true;
  /** One a time, and each is worth something at once: it is a coin that rolls. */
  function gather(dt: number, out: RideEvent[]): void {
    if (oranges.list.length === 0) return;
    spilt += dt;
    const him = roam.mode === "foot" && !roam.seated ? roam.p : null;
    for (const p of oranges.step(dt, him, ORANGES.reach)) {
      got++;
      const worth = purse.pocket(ORANGES.each);
      out.push({ k: "coin", pos: p, worth, run: got });
    }
    const left = oranges.list.some((o) => o.state === "rolls" || o.state === "lies");
    // All of them are somewhere, and he has had time to go round for the ones that lie about.
    const p = w.him();
    const gone = !oranges.list.some((o) => (o.state === "rolls" || o.state === "lies") && Math.hypot(o.p[0] - p[0], o.p[2] - p[2]) < 22);
    if (!summed && (!left || (spilt > 9 && !oranges.busy && gone) || spilt > 75)) {
      summed = true;
      const text = ORANGES.done.find(([from]) => got >= from)![1].replace("{n}", String(got));
      if (gone && got === 0) return;
      say("", text);
    }
  }
  function watchCrate(): void {
    const p = w.him();
    if (crate && oranges.list.length > 0) {
      // The street is swept when he is not there.
      if (summed && Math.hypot(crate.p[0] - p[0], crate.p[2] - p[2]) > 60) oranges.clear();
      return;
    }
    crate = book.crate === book.day ? crate : crateOf(book.day);
    const h = hour();
    if (!crate || book.crate === book.day || roam.mode !== "foot" || running || h < ORANGES.from || h > ORANGES.to) return;
    if (Math.hypot(crate.p[0] - p[0], crate.p[2] - p[2]) > ORANGES.near || Math.abs(crate.p[1] - p[1]) > 9) return;
    book.crate = book.day;
    spilt = 0;
    got = 0;
    summed = false;
    oranges.spill(crate.p, crate.yaw, book.day);
    say("", ORANGES.call);
    change();
  }

  // ---------------------------------------------------------------- no, after all

  type Giver = { x: { id: ErrandId; voice: string; from: string; no: { key: string; said: string } }; has(): boolean };
  /** What he can still say no to: he has it from somebody. What he has fetched already is not given back, it is handed over. */
  const givers: readonly Giver[] = [
    ...CARRIES.map((e) => ({ x: e, has: () => book.now?.id === e.id })),
    { x: CAP, has: () => book.now?.id === "cap" && book.now.step === 0 },
    { x: CAT, has: () => book.now?.id === "cat" && book.now.step === 0 },
    { x: DENNIS, has: () => book.posing },
    { x: NOON, has: () => book.noon },
  ];
  /**
   * Who has told him once more where it goes, and where one talks to them. It is read for so long, it was said so long ago,
   * he has pressed the key so long ago, and so long the key has said that he gives it back, s.
   */
  let twice: { by: Giver; at: readonly Spot[]; long: number; since: number; last: number; turned: number } | null = null;
  function remind(by: Giver, spot: string, text: string): void {
    // They were just going to say it by themselves.
    speech = speech.filter((s) => s.text !== text);
    if (twice?.by === by) {
      twice.last = twice.turned = 0;
      return;
    }
    twice = { by, at: [...new Set([by.x.from, spot])].flatMap((id) => spots.get(id) ?? []), long: reads(text), since: 0, last: 0, turned: 0 };
  }
  /** When what they said has gone from the screen, and he does not just hammer it, the key turns into the other one. */
  function turn(dt: number): void {
    if (!twice) return;
    const p = w.him();
    if (!twice.by.has() || !twice.at.some((s) => Math.hypot(p[0] - s.p[0], p[2] - s.p[2]) < HARD.hears)) {
      twice = null;
      return;
    }
    twice.since += dt;
    twice.last += dt;
    if (twice.since > twice.long && twice.last > HARD.breath) twice.turned += dt;
  }
  /** Nothing is lost by it: in an hour they have it for him again, when he asks. */
  function refuse(spot: Spot): void {
    if (!twice) return;
    const { x } = twice.by;
    // The words on the key have only just changed: he meant to talk.
    if (twice.turned < HARD.sure) return speak(x.voice, spot);
    if (x.id === "proof") book.posing = false;
    else if (x.id === "noon") book.noon = false;
    else book.now = null;
    twice = null;
    rests.set(x.id, clock + ERRANDS.later);
    if (!book.called.includes(x.id)) book.called.push(x.id);
    if ("thing" in x) roam.gesture("put", 0.5);
    else roam.gesture("talk", 1.6);
    say(x.voice, x.no.said, spot);
    change();
  }

  // ---------------------------------------------------------------- what the action key does

  /** He speaks to somebody. */
  function talk(spot: string, who: string): string | null {
    const by = givers.find(({ x, has }) => (spot === x.from || (x.voice !== "" && who === x.voice)) && has());
    const text = answer(spot, who);
    if (by && text && by.has()) remind(by, spot, text);
    return text;
  }
  /** As the island does it, when he presses the key at somebody. */
  function speak(voice: string, spot: Spot): void {
    const text = talk(spot.id, voice);
    roam.gesture("talk", 1.6);
    if (text) say(voice, text, spot);
  }
  /** Whoever has something for him says what; whoever waits for him says where, once more. */
  function answer(spot: string, who: string): string | null {
    const is = (from: string, voice: string): boolean => spot === from || (voice !== "" && who === voice);
    quiet = Math.max(quiet, 5);
    const { now } = book;
    for (const e of CARRIES) {
      if (now?.id === e.id) {
        if (spot === e.to) return give(e, true);
        if (is(e.from, e.voice)) return e.where;
      } else if (!now && is(e.from, e.voice) && whole(e) && wants(e.id, e.after)) return take(e);
    }
    if (is(CAP.from, CAP.voice)) {
      if (now?.id === "cap") return now.step === 0 ? CAP.where : null;
      if (!now && finds.length > 0 && wants("cap", CAP.after)) {
        const text = CAP.ask[again("cap")];
        book.now = { id: "cap", step: book.finds.includes(finds[0].id) ? 1 : 0, left: book.finds.length, secs: 0, hurt: 0 };
        then(CAP.voice, CAP.where, spots.get(CAP.from) ?? null, reads(text));
        change();
        return text;
      }
    }
    if (is(CAT.from, CAT.voice)) {
      const where = seenAt();
      if (now?.id === "cat") return now.step === 1 ? null : book.cat ? CAT.waits : where || null;
      if (!now && roofs.length > 0 && wants("cat", CAT.after)) {
        // Asked once more the same day, after he has let her out on the way: she is on no roof then.
        const text = book.cat ? CAT.waits : CAT.ask[again("cat")];
        book.now = { id: "cat", step: 0, left: 1, secs: 0, hurt: 0 };
        then(CAT.voice, where, spots.get(CAT.from) ?? null, reads(text));
        change();
        return text;
      }
    }
    if (is(DENNIS.from, DENNIS.voice)) return dennis();
    if (is(NOON.from, NOON.voice)) return asks();
    if (is(TWINS.from, TWINS.voice)) return twins();
    return null;
  }

  /** Everybody who may have something for him, and whether that is so now. */
  const askers: readonly { x: { id: ErrandId; voice: string; from: string; call: string }; when(): boolean }[] = [
    ...CARRIES.map((e) => ({ x: e, when: () => whole(e) && wants(e.id, e.after) })),
    { x: CAT, when: () => roofs.length > 0 && wants("cat", CAT.after) },
    { x: CAP, when: () => finds.length > 0 && wants("cap", CAP.after) },
    { x: DENNIS, when: () => !book.posing && lets("proof") && done() >= DENNIS.after && (book.proofs < DENNIS.proofs.length || wants("proof", 0)) },
    { x: TWINS, when: () => book.said === 0 && wants("twins", TWINS.after) },
  ];

  /** How long he has stood before one of them without asking, s. */
  let stands = 0;
  function waits(dt: number): void {
    const p = w.him();
    const before = ({ x, when }: (typeof askers)[number]): boolean => {
      const spot = spots.get(x.from);
      return spot !== undefined && x.voice !== "" && Math.hypot(spot.p[0] - p[0], spot.p[2] - p[2]) < HARD.before && Math.abs(spot.p[1] - p[1]) < 3 && w.somebody(x.from) && when();
    };
    stands = !book.now && askers.some(before) ? stands + dt : 0;
  }

  const list: Offer[] = [];
  function offers(p: V3): readonly Offer[] {
    list.length = 0;
    const by = (q: V3 | null, m = 5): q is V3 => q !== null && Math.abs(q[0] - p[0]) < m && Math.abs(q[2] - p[2]) < m && Math.abs(q[1] - p[1]) < 4;
    const { now } = book;
    const e = now ? CARRIES.find((c) => c.id === now.id) : undefined;
    if (e) {
      const to = at(e.to);
      if (by(to)) list.push({ id: `give:${e.id}`, key: "do", name: there(e.to, taker(e)) ? e.give : e.leave, at: to, reach: HARD.reach, wide: 1.7, pull: 1.2, use: () => give(e) });
    }
    if (capUp() && (!now || now.id === "cap")) {
      for (const f of finds) if (by(f.at) && !book.finds.includes(f.id)) list.push({ id: `find:${f.id}`, key: "do", name: f.take, at: f.at, reach: 1.6, wide: 2, pull: 0.5, use: () => find(f) });
    }
    if (now?.id === "cap" && now.step === 1) {
      const to = at(CAP.from);
      if (by(to)) list.push({ id: "give:cap", key: "do", name: there(CAP.from, CAP.voice) ? CAP.give : CAP.leave, at: to, reach: HARD.reach, wide: 1.7, pull: 1.2, use: hat });
    }
    if (inBag()) {
      const to = at(CAT.from);
      if (by(to)) list.push({ id: "give:cat", key: "do", name: there(CAT.from, CAT.voice) ? CAT.give : CAT.leave, at: to, reach: HARD.reach, wide: 1.7, pull: 1.2, use: brought });
    } else if ((!now || now.id === "cat") && book.last.cat !== book.day && huff <= 0) {
      const c = whereCat();
      if (c && by(c.p) && Math.hypot(roam.v[0], roam.v[2]) < HARD.slow) list.push({ id: "cat", key: "do", name: CAT.lift, at: c.p, reach: HARD.cat, wide: 2.2, pull: 0.8, use: lift });
    }
    const boy = pelle.offer(p);
    if (boy) list.push(boy);
    // Who has something on his mind is not overlooked for the sunglasses that lie on the counter before him. But whoever stays there has seen them both, and may want those.
    if (!now) {
      for (const { x, when } of askers) {
        const spot = spots.get(x.from);
        if (!spot || x.voice === "" || !by(spot.p) || !w.somebody(x.from) || !when()) continue;
        list.push({ id: x.from, key: "talk", name: x.voice, spot, at: spot.p, reach: 2.1, wide: 1.2, pull: stands < HARD.first ? 0.9 : 0, use: () => speak(x.voice, spot) });
      }
    }
    // The key at the one who gave it says that he gives it back: in the place of their name, and no louder than that was.
    if (twice && twice.turned > 0) for (const spot of twice.at) if (by(spot.p) && w.somebody(spot.id)) list.push({ id: spot.id, key: "do", name: twice.by.x.no.key, spot, at: spot.p, reach: 2.1, wide: 1.2, pull: 0.01, use: () => refuse(spot) });
    // Where he sits there may be nothing that says so.
    if (!spots.has(NOON.from) && w.mouth(NOON.voice)) {
      const s = spots.get(NOON.seat);
      if (s && by(s.p) && hour() >= NOON.asks && hour() <= NOON.last && book.last.noon !== book.day && lets("noon")) {
        list.push({
          id: "noon", key: "talk", name: NOON.voice, at: s.p, reach: 2.2, wide: 1.3,
          use() {
            const text = asks();
            roam.gesture("talk", 1.6);
            if (text) say(NOON.voice, text, s);
          },
        });
      }
    }
    return list.length > 0 ? list : NONE;
  }

  // ---------------------------------------------------------------- the day

  function morning(): void {
    book.day++;
    book.since = 0;
    book.called = [];
    book.noon = false;
    wished.clear();
    snubbed = false;
    wishIn = ERRANDS.wish * 0.5;
    const { now } = book;
    // What he has fetched is in his bag, and stays there. And nobody gives him up for the hours he has slept: by day the hammock
    // only goes to the evening, and it takes two naps to get to the morning.
    if (now && now.secs - (now.slept ?? 0) > HARD.forgets && !((now.id === "cap" || now.id === "cat") && now.step === 1)) {
      const e = CARRIES.find((c) => c.id === now.id);
      // Whoever came upon his mug without having been asked has promised him no cap. (She comes home by herself either way.)
      const words = e ? e.forgot : now.id === "cap" && !now.found ? CAP.forgot : now.id === "cat" ? CAT.forgot : null;
      if (words) later(...words);
      book.now = null;
    }
    if (book.now?.id !== "cat") book.cat = null;
    change();
  }

  /** The ones who call out to him: one a time, not often, and only when he has nothing else to do. */
  function callOut(): void {
    if (quiet > 0 || book.now || roam.mode !== "foot" || roam.busy || roam.seated || running) return;
    if (Math.hypot(roam.v[0], roam.v[2]) > ERRANDS.callsAt) return;
    for (const { x, when } of askers) {
      if (!x.call || book.called.includes(x.id) || !near2(at(x.from), roam.p, ERRANDS.calls) || !w.somebody(x.from) || !when()) continue;
      book.called.push(x.id);
      say(x.voice, x.call, null);
      quiet = ERRANDS.callsRest;
      return change();
    }
  }

  /** Nobody has come by: somebody writes. One a time, one who really wants something and is up. */
  function wish(dt: number): void {
    if (book.now || !roam.landed) return;
    wishIn -= dt;
    if (wishIn > 0) return;
    wishIn = ERRANDS.wishes;
    const d = hour();
    const day = d > 0.29 && d < 0.76;
    const all: { id: ErrandId; who: Who; wish: string }[] = [];
    for (const e of CARRIES) if (day && whole(e) && wants(e.id, e.after)) all.push(e);
    if (day && roofs.length > 0 && wants("cat", CAT.after)) all.push(CAT);
    if (day && finds.length > 0 && wants("cap", CAP.after)) all.push(CAP);
    if (day && !book.posing && done() >= DENNIS.after && book.proofs < DENNIS.proofs.length) all.push(DENNIS);
    if (day && wants("twins", TWINS.after)) all.push(TWINS);
    const left = all.filter((x) => !wished.has(x.id) && !book.called.includes(x.id));
    if (left.length === 0) return;
    const x = left[Math.floor(dice(book.day, wished.size, 97) * left.length)];
    w.write(x.who, x.wish, () => void wished.add(x.id));
  }

  // ---------------------------------------------------------------- what the screen says

  function told(): ErrandLine | null {
    const { now } = book;
    // What was said this time, and where they said that it is. Whoever has found it by himself has been told nothing.
    const quoted = (x: { id: ErrandId; ask: readonly [string, string] }, where = ""): string => (now?.found ? "" : `${x.ask[again(x.id)]} ${where}`.trim());
    const make = (x: { voice: string; dye: string }, line: string, more: string, to: V3 | null, told: string, hurry: number | null = null): ErrandLine => ({ line, more, at: to, dye: x.dye, hurry, who: x.voice, told });
    if (now) {
      const e = CARRIES.find((c) => c.id === now.id);
      if (e) {
        const m = e.melts;
        return make(e, e.line, e.stands(now.left), at(e.to), quoted(e, e.where), m && now.left > 0 ? Math.max(0, Math.min(1, now.secs / (m.after + m.each * (e.count - 1)))) : null);
      }
      if (now.id === "cap") return now.step === 0 ? make(CAP, CAP.line, "", finds[0]?.at ?? null, quoted(CAP, CAP.where)) : make(CAP, CAP.home, now.left > 1 ? `and ${now.left - 1} more` : "", at(CAP.from), quoted(CAP));
      if (now.id === "cat") {
        // Where he has let her out she is on no roof any more, and nobody says that she is.
        if (now.step === 0 && book.cat) return make(CAT, CAT.left, "", whereCat()?.p ?? null, now.found ? "" : CAT.waits);
        return now.step === 0 ? make(CAT, CAT.line, "", whereCat()?.p ?? null, quoted(CAT, seenAt())) : make(CAT, CAT.home, "", at(CAT.from), quoted(CAT));
      }
    }
    if (book.noon && hour() >= DAWN && hour() < NOON.shut) {
      const h = hour() * 24;
      return make(NOON, NOON.line, `it is ${Math.floor(h)}.${String(Math.floor((h % 1) * 60)).padStart(2, "0")}`, at(NOON.bell), quoted(NOON, NOON.where), Math.max(0, Math.min(1, (hour() - NOON.asks) / (NOON.noon - NOON.asks))));
    }
    if (book.posing) {
      const p = DENNIS.proofs[book.proofs % DENNIS.proofs.length];
      return make(DENNIS, p.line, "", null, `${asking()} ${p.want}`);
    }
    return null;
  }

  function keep(): void {
    if (!stale) return;
    stale = false;
    rest = 0;
    w.book.write(writeBook(meetBooks(parseBook(w.book.read()), book)));
  }

  function step(dt: number, events: RideEvent[]): void {
    const { length } = events;
    const own = events.slice(0, length);
    clock += dt;
    // ---------- the day
    book.since += dt;
    const d = w.day();
    const went = (((d - dayWas) % 1) + 1) % 1;
    // Over sunrise: by the clock, or asleep. A step backwards is no night.
    const dawn = went > 0 && went < 0.75 && (((DAWN - dayWas) % 1) + 1) % 1 < went;
    dayWas = d;
    if (dawn && book.since >= ERRANDS.rested) morning();
    // Those hours were none for him: a day is as long as it was, and nothing he took before he went to bed is forgotten in the
    // morning. But what he carries has lain there all the while, and whoever waits for it has waited.
    const slept = naps > 0 && went > HARD.sleeps ? went * DAY : 0;
    naps = slept > 0 ? 0 : Math.max(0, naps - dt);
    clock += slept;
    // Noon has been, and nobody rang. Somebody writes that it was, while it is still today.
    if (book.noon && (hour() < DAWN || hour() >= NOON.shut)) {
      book.noon = false;
      if (hour() >= NOON.shut) later(...NOON.forgot);
      change();
    }

    // ---------- what he has just done
    for (const e of own) {
      if (e.k === "route") running = e.did === "start" || e.did === "gate";
      else if (e.k === "use" && e.what === "bell") rang(e.id);
      else if (e.k === "use" && e.what === "hammock") naps = HARD.naps;
      else if (e.k === "say") quiet = Math.max(quiet, e.seconds);
    }
    const e = book.now ? CARRIES.find((c) => c.id === book.now!.id) : undefined;
    if (book.now && slept > 0) book.now.slept = (book.now.slept ?? 0) + slept;
    if (e) carry(e, dt, slept, own);
    else if (book.now) book.now.secs += dt + slept;
    if (roofs.length > 0) mind(dt, own);
    pose(own);
    turn(dt);
    waits(dt);
    pelle.step(dt, own);
    gather(dt, events);

    // ---------- what is said about it
    quiet = Math.max(0, quiet - dt);
    const s = speech[0];
    if (s) {
      s.in -= dt;
      if (s.at && Math.hypot(w.him()[0] - s.at[0], w.him()[2] - s.at[2]) > HARD.hears) speech = [];
      else if (s.in <= 0) {
        speech.shift();
        say(s.who, s.text, s.spot);
      }
    }
    written(dt);
    look -= dt;
    if (look <= 0) {
      look = HARD.every;
      foothold();
      expect();
      if (hung.length > 0 && there(CAP.from, CAP.voice)) hung = [];
      watchCrate();
      callOut();
      if (pelle.racer) elsewhere.add(PELLE.voice);
      else elsewhere.delete(PELLE.voice);
      const aboard = capUp();
      for (const f of finds) {
        if (!f.seat) continue;
        if (aboard && !book.finds.includes(f.id)) elsewhere.add(f.seat);
        else elsewhere.delete(f.seat);
      }
      line = told();
    }
    wish(dt);
    if (todo.length > 0) {
      const now = todo;
      todo = [];
      for (const f of now) f(events);
      line = told();
    }
    // ---------- and written down: a change soon, the clock of it now and then
    rest += dt;
    if (book.now || book.later.length > 0 || rest > 30) stale ||= rest > 10;
    if (stale && rest > 2) keep();
  }

  // Nobody gets to her under the sea or in a wall, and there are books that say she is there.
  if (book.cat) {
    const p = perch(book.cat.p);
    const walled = p !== null && AROUND.some((d) => solid.ray([p[0], p[1] + 0.9, p[2]], d, 0.25, hit));
    book.cat = p && !walled ? { p, yaw: book.cat.yaw } : null;
  }
  // A new visit is a new day, when the last one was long enough.
  if (book.since >= ERRANDS.rested) morning();
  line = told();

  return {
    offers,
    talk,
    step,
    // The page may go now: what goes on all the time, and is written down only now and then, is written down as it stands.
    keep() {
      stale ||= book.now !== null || book.later.length > 0;
      keep();
    },
    get line() {
      return line;
    },
    get bag() {
      const { now } = book;
      if (!now) return null;
      const e = CARRIES.find((c) => c.id === now.id);
      if (e) return { thing: e.thing, left: now.left };
      if (now.id === "cap" && book.finds.length > 0) return { thing: "cap" as Thing, left: book.finds.length };
      return inBag() ? { thing: "cat" as Thing, left: 1 } : null;
    },
    get cat() {
      return whereCat();
    },
    get finds() {
      return capUp() ? finds.filter((f) => !book.finds.includes(f.id)) : hung;
    },
    get kept() {
      return book.finds;
    },
    get aired() {
      return aired;
    },
    get racer() {
      return pelle.racer;
    },
    get fruit() {
      if (!crate || (book.crate === book.day && oranges.list.length === 0)) return null;
      fruit.p = crate.p;
      fruit.yaw = crate.yaw;
      fruit.spilt = book.crate === book.day;
      return fruit;
    },
    elsewhere,
    awaited,
    solid,
    book,
  };
}
