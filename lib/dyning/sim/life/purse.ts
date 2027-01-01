/**
 * His money, his things, and how much the island is talking about him.
 *
 * `life` is what is kept between visits (types.ts, Life). It is never
 * written into: every change is a new object, so whoever draws from it can
 * see by looking at it whether there is anything new. It is written down a
 * moment after it has changed and not each time it does: `keep` is asked
 * once a step and answers most of them with nothing.
 *
 * Stoke is one slow number, 0 to a little under 6. What one sees of it is
 * its level, and that lets go of a step a little later than it took it.
 */
import { PAY, shareOf, STOKE, type AGAIN, type Garment } from "../../content/shop";
import type { Store } from "../../save";
import type { BoardId, Life, Look, RideEvent } from "../../types";

/** How long a change may wait before it is written down, s. */
const REST = 2;

export type Purse = {
  readonly life: Life;
  /** 0..5, and what it multiplies his pay by. */
  readonly level: number;
  readonly times: number;
  /** The number inside. */
  readonly stoke: number;
  /** There is a party on the beach. */
  readonly party: boolean;
  /** He gets this, times what the talk makes of it. What came of it, kr. */
  earn(sum: number, what: string, out: RideEvent[]): number;
  /** The same without a word about it: coins tell for themselves. */
  pocket(sum: number): number;
  /** Pays for something. False when he cannot. */
  spend(sum: number): boolean;
  /** The share the same thing still pays today. Asking counts as doing it. */
  again(kind: keyof typeof AGAIN, what: string): number;
  change(part: Partial<Omit<Life, "money" | "earned">>): void;
  /** Once and for all: true the first time. */
  once(what: string): boolean;
  did(what: string): boolean;
  /** It is his: he has bought it, or it never cost anything. */
  has(g: Garment): boolean;
  hasBoard(id: BoardId): boolean;
  wear(part: keyof Look, id: string | null): void;
  /** Something worth talking about happened, and so many saw it. */
  stir(by: number, seen: number, out: RideEvent[]): void;
  cool(by: number, out: RideEvent[]): void;
  step(dt: number, out: RideEvent[]): void;
  /** A new morning: everything is news again. */
  morning(): void;
  /** Write down what has not been. `now`: at once, not when it has rested. */
  keep(now?: boolean): void;
  /** What he has made, paid and bought in another tab meanwhile is so in this one as well. */
  meet(): void;
};

export function createPurse(store: Store): Purse {
  let life = store.readLife();
  let stale = false;
  let rest = 0;
  let stoke = 0;
  let level = 0;
  let party = false;
  const today = new Map<string, number>();
  const done = new Set(life.done);

  const set = (part: Partial<Life>): void => {
    life = { ...life, ...part };
    stale = true;
  };
  const times = (): number => STOKE.times[level];
  const pocket = (sum: number): number => {
    const got = Math.round(sum * times());
    if (got > 0) set({ money: life.money + got, earned: life.earned + got });
    return got;
  };

  function meet(): void {
    // To look writes nothing down. But what has not been written yet has to be: the store takes what it has seen for written.
    const met = stale ? store.keepLife(life) : store.meetLife(life);
    for (const id of met.done) done.add(id);
    life = { ...met, board: life.board, wears: life.wears };
    if (stale) rest = 0;
    stale = false;
  }

  function settle(out: RideEvent[]): void {
    const at = Math.min(5, Math.floor(stoke));
    if (at > level) {
      level = at;
      out.push({ k: "stoke", level, up: true });
    } else if (stoke < level - STOKE.slack) {
      level = Math.max(0, Math.floor(stoke + STOKE.slack));
      out.push({ k: "stoke", level, up: false });
    }
    if (!party && level >= STOKE.party) {
      party = true;
      out.push({ k: "party", on: true });
    } else if (party && level <= STOKE.over) {
      party = false;
      out.push({ k: "party", on: false });
    }
  }

  return {
    get life() {
      return life;
    },
    get level() {
      return level;
    },
    get times() {
      return times();
    },
    get stoke() {
      return stoke;
    },
    get party() {
      return party;
    },
    earn(sum, what, out) {
      const got = pocket(sum);
      if (got > 0) out.push({ k: "money", sum: got, for: what, have: life.money });
      return got;
    },
    pocket,
    spend(sum) {
      if (life.money < sum) return false;
      set({ money: life.money - sum });
      return true;
    },
    again(kind, what) {
      const key = `${kind}:${what}`;
      const n = today.get(key) ?? 0;
      today.set(key, n + 1);
      return shareOf(kind, n);
    },
    change: set,
    once(what) {
      if (done.has(what)) return false;
      done.add(what);
      set({ done: [...life.done, what] });
      return true;
    },
    did: (what) => done.has(what),
    has: (g) => g.price === 0 || life.owns.includes(g.id),
    hasBoard: (id) => life.boards.includes(id),
    wear(part, id) {
      set({ wears: { ...life.wears, [part]: id } });
    },
    stir(by, seen, out) {
      stoke = Math.min(5.999, stoke + by * (1 + Math.min(1, seen / STOKE.crowd)));
      settle(out);
    },
    cool(by, out) {
      stoke = Math.max(0, stoke - by);
      settle(out);
    },
    step(dt, out) {
      rest += dt;
      if (stoke > 0) {
        stoke = Math.max(0, stoke - dt / STOKE.fades);
        if (stoke < level) settle(out);
      }
    },
    morning: () => today.clear(),
    keep(now = false) {
      if (stale && (now || rest >= REST)) meet();
    },
    meet,
  };
}

/** What people pay for a coin that is one of a run. */
export const coinWorth = (): number => PAY.coin;
