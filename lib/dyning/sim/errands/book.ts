/**
 * What is remembered of the errands: what he has in his bag, what he has
 * done and on which day, who still means to write about it, and how he and
 * Pelle stand. A record of its own beside his life (save.ts keeps both), so
 * that a page from before there were any errands reads and writes what it
 * always did.
 *
 * Read field by field: what cannot be read is left out, and the rest stays.
 */
import type { ErrandId } from "../../content/errands";
import { CAST, type Who } from "../../content/feed";
import type { V3 } from "../../types";

/**
 * What he is on: how much of it is left, how long it has been going on, s, and how often he has fallen with it.
 * `step`: 0 on the way there, 1 when what was to be fetched is in the bag. `found`: by himself, before anybody had asked.
 * `slept`: so much of `secs` he has lain in a hammock.
 */
export type Now = { id: ErrandId; step: number; left: number; secs: number; hurt: number; found?: true; slept?: number };

export type Book = {
  /** The day it is, counted from his first, and how many seconds of it have been played. */
  day: number;
  since: number;
  now: Now | null;
  /** How often each has been done, and on which day last. */
  times: Partial<Record<ErrandId, number>>;
  last: Partial<Record<ErrandId, number>>;
  /** What Dennis has pictures of, and whether he waits for the next. */
  proofs: number;
  posing: boolean;
  /** How far the twins have come. */
  said: number;
  /** He has been asked to ring at noon today. */
  noon: boolean;
  /** What he has found in the wreck this time. */
  finds: string[];
  /** Where the cat got out of the bag, when she is not on her roof. */
  cat: { p: V3; yaw: number } | null;
  /** Who writes what, and in how many seconds. */
  later: { who: Who; text: string; in: number }[];
  /** Who has called out to him today. */
  called: ErrandId[];
  /** Races with Pelle, by route: won, lost, and on which day the last was. */
  pelle: Record<string, { won: number; lost: number; day: number }>;
  /** The last day a crate gave up. */
  crate: number;
};

export const newBook = (): Book => ({ day: 1, since: 0, now: null, times: {}, last: {}, proofs: 0, posing: false, said: 0, noon: false, finds: [], cat: null, later: [], called: [], pelle: {}, crate: 0 });

const IDS: readonly ErrandId[] = ["wax", "cones", "buns", "record", "parcel", "letter", "cap", "cat", "proof", "noon", "twins"];
const isId = (v: unknown): v is ErrandId => IDS.includes(v as ErrandId);
/** The ones that are ever under way. Any other in their place would stand in the way of all of them, for good. */
const BEGUN: readonly ErrandId[] = ["wax", "cones", "buns", "record", "parcel", "letter", "cap", "cat"];
const obj = (v: unknown): Record<string, unknown> | null => (v !== null && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null);
const num = (v: unknown, most: number): number => (typeof v === "number" && Number.isFinite(v) && v > 0 ? Math.min(most, v) : 0);
const whole = (v: unknown, most: number): number => Math.floor(num(v, most));

function counts(v: unknown): Partial<Record<ErrandId, number>> {
  const out: Partial<Record<ErrandId, number>> = {};
  const r = obj(v);
  if (r) for (const id of IDS) if (whole(r[id], 1e6) > 0) out[id] = whole(r[id], 1e6);
  return out;
}

/** What was written down, or somebody new to all of it. */
export function parseBook(raw: string | null): Book {
  const b = newBook();
  if (!raw) return b;
  let o: Record<string, unknown> | null;
  try {
    o = obj(JSON.parse(raw));
  } catch {
    return b;
  }
  if (!o || o.v !== 1) return b;
  b.day = Math.max(1, whole(o.day, 1e6));
  b.since = num(o.since, 1e6);
  const n = obj(o.now);
  if (n && isId(n.id) && BEGUN.includes(n.id)) b.now = { id: n.id, step: whole(n.step, 1), left: whole(n.left, 99), secs: num(n.secs, 1e6), hurt: whole(n.hurt, 99), ...(n.found === true ? { found: true } : {}), ...(num(n.slept, 1e6) > 0 ? { slept: num(n.slept, 1e6) } : {}) };
  b.times = counts(o.times);
  b.last = counts(o.last);
  b.proofs = whole(o.proofs, 1e6);
  b.posing = o.posing === true;
  b.said = whole(o.said, 99);
  b.noon = o.noon === true;
  if (Array.isArray(o.finds)) b.finds = [...new Set(o.finds.filter((s): s is string => typeof s === "string" && s.length <= 20))].slice(0, 12);
  const c = obj(o.cat);
  if (c && Array.isArray(c.p) && c.p.length === 3 && c.p.every((v) => typeof v === "number" && Math.abs(v) < 3000)) b.cat = { p: [c.p[0], c.p[1], c.p[2]] as V3, yaw: typeof c.yaw === "number" && Number.isFinite(c.yaw) ? c.yaw : 0 };
  if (Array.isArray(o.later)) {
    for (const q of o.later.slice(0, 60)) {
      const r = obj(q);
      if (r && typeof r.who === "string" && r.who in CAST && typeof r.text === "string" && r.text.length <= 160) b.later.push({ who: r.who as Who, text: r.text, in: num(r.in, 600) });
    }
  }
  if (Array.isArray(o.called)) b.called = [...new Set(o.called.filter(isId))];
  const p = obj(o.pelle);
  if (p) {
    for (const [id, q] of Object.entries(p).slice(0, 20)) {
      const r = obj(q);
      if (r && id.length <= 40) b.pelle[id] = { won: whole(r.won, 1e5), lost: whole(r.lost, 1e5), day: whole(r.day, 1e6) };
    }
  }
  b.crate = whole(o.crate, 1e6);
  return b;
}

/**
 * The game may be open twice, and what stands on the device is then the other tab's. What he has done only grows, so
 * those meet in the more of each, like the sea's record (save.ts); what he is in the middle of is what he does in the tab
 * that writes. Else a tab from yesterday would take back everything he has done today.
 */
export function meetBooks(disk: Book, mine: Book): Book {
  const most = (a: Partial<Record<ErrandId, number>>, b: Partial<Record<ErrandId, number>>): Partial<Record<ErrandId, number>> => {
    const out: Partial<Record<ErrandId, number>> = {};
    for (const id of IDS) if (a[id] !== undefined || b[id] !== undefined) out[id] = Math.max(a[id] ?? 0, b[id] ?? 0);
    return out;
  };
  const pelle = { ...disk.pelle, ...mine.pelle };
  for (const [id, a] of Object.entries(disk.pelle)) {
    const b = pelle[id];
    pelle[id] = { won: Math.max(a.won, b.won), lost: Math.max(a.lost, b.lost), day: Math.max(a.day, b.day) };
  }
  return {
    ...mine,
    day: Math.max(disk.day, mine.day),
    times: most(disk.times, mine.times),
    last: most(disk.last, mine.last),
    proofs: Math.max(disk.proofs, mine.proofs),
    pelle,
    crate: Math.max(disk.crate, mine.crate),
  };
}

/** As it is written down: tenths of a second are enough. */
export function writeBook(b: Book): string {
  const cut = (v: number): number => Math.round(v * 10) / 10;
  return JSON.stringify({ v: 1, ...b, since: cut(b.since), now: b.now ? { ...b.now, secs: cut(b.now.secs), ...(b.now.slept ? { slept: cut(b.now.slept) } : {}) } : null, later: b.later.map((q) => ({ ...q, in: cut(q.in) })) });
}
