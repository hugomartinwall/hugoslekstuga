/**
 * Keeps the picture moving on whatever it is shown on.
 *
 * A slow machine first gets fewer pixels, a little at a time; when that
 * is not enough it gets a plainer sea. It climbs back carefully, and it
 * remembers where it last slipped.
 */
import type { QualityTier } from "./types";

export type Pace = {
  readonly tier: QualityTier;
  /** 0.55..1: the share of the full resolution to draw at. */
  readonly scale: number;
  /** The last stretch dragged: say how long the work took, or it can only guess whose fault it was. */
  readonly curious: boolean;
  /**
   * One drawn frame: ms since the last one, and how many of them this page and the graphics card were at work
   * (whichever was longer; leave it out when not known). True when tier or scale has changed.
   */
  frame(ms: number, busy?: number): boolean;
  /** Somebody has chosen: no more changes of tier, only of scale. */
  fix(tier: QualityTier | null): void;
};

const ORDER: readonly QualityTier[] = ["low", "medium", "high"];
const LEAST = 0.55;
/** It looks back over this many frames, or as many as a second holds. */
const WINDOW = 45;
const FEW = 6;
/** Slower than this is a picture that drags; ms. */
const SLOW = 19;
const FAST = 15;
/** Work that would have fitted between two frames at sixty a second, with some to spare; ms. */
const SOON = 13;
/** So slow that there is no time to find out how little would have been enough. */
const STUCK = 45;
/** One frame like this is a hitch and says nothing about the machine. A row of them does. */
const HITCH = 120;

/** The first moments of anything new are spent getting ready, not drawing; ms. */
const SETTLE = 1500;
/** What the next sea up costs against this one, at the size it is first tried at. */
const DEARER = 1.8;

const middle = (a: Float64Array, n: number, at: number): number => a.slice(0, n).sort()[Math.floor(n * at)];

export function createPace(first: QualityTier): Pace {
  let tier = first;
  let fixed = false;
  let scale = 1;
  const seen = new Float64Array(WINDOW);
  const worked = new Float64Array(WINDOW);
  let n = 0;
  let sum = 0;
  let known = 0;
  let hitches = 0;
  let slow = 0;
  let good = 0;
  let floored = 0;
  /** Where it last climbed from: known to be good, if the climb was not. */
  let held = 0;
  /** How many good stretches before it dares more. Twice as many after every slip. */
  let wait = 12;
  let settle = SETTLE;
  const slipped = (): void => {
    wait = Math.min(480, wait * 2);
  };
  const turn = (by: 1 | -1): true => {
    tier = ORDER[ORDER.indexOf(tier) + by];
    slow = good = floored = held = 0;
    scale = 0.8;
    settle = SETTLE;
    return true;
  };
  const plainer = (): boolean => {
    if (fixed || tier === "low") return false;
    slipped();
    return turn(-1);
  };
  return {
    get tier() {
      return tier;
    },
    get scale() {
      return scale;
    },
    get curious() {
      return slow > 0 || scale < 1 || (!fixed && tier !== first);
    },
    frame(ms, busy) {
      if (!(ms > 0)) return false;
      if (settle > 0) {
        settle -= ms;
        return false;
      }
      // A tab that was away, or a hitch while something was built.
      hitches = ms > HITCH ? hitches + 1 : 0;
      if (hitches > 0 && hitches < 4) return false;
      seen[n] = ms;
      sum += ms;
      if (busy !== undefined) worked[known++] = busy;
      if (++n < WINDOW && !(n >= FEW && sum > 1000)) return false;
      const mid = middle(seen, n, 0.6);
      const work = known >= FEW ? middle(worked, known, 0.6) : Infinity;
      n = sum = known = 0;

      // A phone that is saving its battery asks for thirty frames a second and no more, however soon they are done.
      const waiting = mid < 36 && work < SOON;
      if (mid > SLOW && !waiting) {
        if (++slow < 2 && mid < STUCK) return false;
        good = 0;
        if (held > 0) {
          scale = held;
          held = 0;
          slipped();
          return true;
        }
        if (mid >= STUCK && scale < 1 && plainer()) return true;
        if (scale > LEAST + 0.01) {
          // Twice as slow needs about half the pixels: go most of the way at once.
          scale = Math.max(LEAST, scale * Math.max(mid >= STUCK ? LEAST : 0.72, Math.sqrt(16.7 / mid) * 0.98));
          return true;
        }
        return ++floored >= 2 && plainer();
      }
      slow = floored = 0;
      good++;
      const told = work < Infinity;
      // A sea that was given up gets another chance, but only from a card that is nearly idle.
      if (scale >= 1) return !fixed && tier !== first && work * DEARER < SOON && good >= wait / 2 && turn(1);
      // Told how little it was, it knows how far it may go. In step with the screen, and not told, it can only try.
      const fits = told ? scale * Math.sqrt(SOON / work) : mid < FAST ? scale + 0.07 : 0;
      const next = Math.min(1, Math.max(scale + 0.07, fits));
      if (good < wait * (fits >= next ? 0.25 : told ? 4 : 1)) return false;
      good = 0;
      held = scale;
      scale = next;
      return true;
    },
    fix(t) {
      fixed = t !== null;
      if (t) tier = t;
      scale = 1;
      wait = 12;
      settle = SETTLE;
      n = sum = known = slow = good = floored = held = hitches = 0;
    },
  };
}

export type Beat = {
  /** Asked at every turn of the screen, with the time the browser gives for it, ms: is it time for another picture? */
  due(now: number): boolean;
};

/** So many pictures a second are enough; more of them are only heat. */
const ENOUGH = 52;
/** It is after so many turns that it knows how quick the screen is. */
const TURNS = 24;
/** Until then: no two pictures closer than this, ms. */
const APART = 9.5;

/**
 * How often to draw. Every MacBook Pro's screen asks for a hundred and twenty pictures a second, others for more, and a game that
 * gives them keeps the card at full work for as long as it is open. Sixty move as well, for half of it. So every second turn of such
 * a screen, or every third or fourth of a quicker one: always the same number, or it would stutter.
 */
export function createBeat(): Beat {
  const gaps = new Float64Array(TURNS);
  let n = 0;
  let asked = 0;
  let drawn = -Infinity;
  let least = APART;
  return {
    due(now) {
      const gap = now - asked;
      asked = now;
      if (gap > 0 && gap < HITCH) gaps[n++] = gap;
      if (n === TURNS) {
        n = 0;
        const turn = middle(gaps, TURNS, 0.5);
        const every = Math.floor(1000 / turn / ENOUGH);
        // Half a turn to spare: no browser tells the time to the microsecond. And where every turn is drawn nothing is held back,
        // for it may have been the machine that was slow and not the screen.
        least = every > 1 ? (every - 0.5) * turn : 0;
      }
      if (now - drawn < least) return false;
      drawn = now;
      return true;
    },
  };
}

/** A first guess from what the browser says about itself. */
export function guessTier(gpu: string, coarse: boolean, cores: number): QualityTier {
  if (/swiftshader|llvmpipe|software|basic render/i.test(gpu)) return "low";
  if (coarse) return /adreno \(tm\) [2-5]\d\d|mali-[4t]|mali-g[35]|powervr/i.test(gpu) || cores <= 4 ? "low" : "medium";
  // The graphics that come inside a laptop's processor.
  if (/intel.*(hd|uhd|iris)|radeon(\(tm\))?( vega \d+)? graphics|mali|adreno/i.test(gpu)) return "medium";
  return "high";
}

/**
 * The most pixels worth asking for, and the most to each of the page's own. Every iPhone comes out as `low` (its browser says
 * four cores, whatever it has) and draws well for that: it gets half as many again to a side as the page has, or the small
 * things far away come and go. A phone that cannot do it says so in the first seconds, and gets fewer. A good computer never
 * says so, it gets hot: so `high` stops where the eye does, a little short of the two a MacBook's screen has room for. Laid side by
 * side, and twice as large as on the screen, the pictures could hardly be told apart.
 */
const MOST: Record<QualityTier, { each: number; all: number }> = {
  // All: a screen of 2560 by 1440, dot for dot.
  high: { each: 1.6, all: 3.69e6 },
  medium: { each: 1.6, all: 2.4e6 },
  low: { each: 1.5, all: 1.1e6 },
};
/** A screen that gets this much of itself gets all of it: nobody draws a little less, and blurs every line, to save so little. */
const NEARLY = 0.93;

/** How many real pixels to draw for each of a page `w` by `h`. A wall of a screen gets no more than a card can fill. */
export function pixelsFor(tier: QualityTier, scale: number, w: number, h: number, screen: number): number {
  const most = MOST[tier];
  const own = screen || 1;
  // Who makes the page larger in the browser looks at as fine a screen as before, and sees as much of it.
  const each = tier === "high" ? Math.max(most.each, Math.min(2, own * 0.8)) : most.each;
  const room = Math.min(each, Math.sqrt(most.all / Math.max(1, w * h)));
  return Math.max(0.5, (room > own * NEARLY ? own : room) * scale);
}
