/**
 * What comes of it: a coin, a bell, a till, a medal, the island beginning
 * to talk about him.
 *
 * Everything here is wood, glass, bronze or a real coin, and what has a
 * pitch has one of the five notes (scale.ts), so it can fall on any beat
 * of any station and sound as if somebody meant it. Coins picked up in a
 * row climb; so do the gates of a route.
 */
import type { Seat } from "./ashore";
import { phraseStep } from "./cues";
import type { CutName } from "./cuts";
import { five } from "./scale";
import type { Voices } from "./voices";
import type { Fabric } from "../land/format";
import type { LifeEvent, V3 } from "../types";

type NearCut = CutName<"near">;

/** The bronze bell rings half way between G and A flat as it was recorded. Played this fast it is on D, and at half of that an octave under. */
export const BELL_D5 = 0.723;
/** The little one, on the B at the top. */
const TING = 0.946;

/**
 * Coins in a row climb, ten steps. A route has fifty of them in one chain, so
 * from there on they are a tune of their own, a note for each: he runs it, and
 * the better he runs the better it keeps time.
 */
const CHAIN = [7, 5, 6, 4, 5, 7, 8, 6, 7, 5, 4, 2, 3, 4, 5, 7, 8, 6, 7, 5, 6, 8, 9, 7, 8, 7, 5, 4, 5, 6, 7, 9] as const;
export function coinStep(run: number): number {
  const n = Math.max(0, Math.floor(run) - 1);
  return n < 10 ? n : CHAIN[(n - 10) % CHAIN.length];
}
/** The first is an A, in the middle of a marimba: any higher and the last of them would be a whistle. */
const COIN_FROM = 3;

export type Heard = {
  /** Something at a place, as it is from here: `reach` is how far off it is half as loud, m. */
  from(p: V3, reach: number): Seat;
  /** What he stands on. */
  readonly under: Fabric | "water";
};

export type Luck = {
  play(e: LifeEvent, h: Heard): void;
  /** One stroke of the bell, as from there. `big`: the one in the tower. */
  ring(s: Seat, big: boolean, vol?: number, at?: number): void;
};

export function createLuck(v: Voices, rand: () => number): Luck {
  let lastCoin = 0;
  const about = (x: number, by: number): number => x * (1 + (rand() - 0.5) * 2 * by);
  const coin = (): NearCut => {
    lastCoin = (lastCoin + 1 + Math.floor(rand() * 3)) % 5;
    return `coin-${lastCoin + 1}` as NearCut;
  };

  function ring(s: Seat, big: boolean, vol = 1, at = 0): void {
    const loud = vol * s.vol * (big ? 2 : 1.6);
    if (!v.piece("near", "bell-1", { vol: loud, rate: big ? BELL_D5 / 2 : BELL_D5, pan: s.pan, hz: s.hz, at, bus: "land" })) {
      // Before the real one has come: a tongue of iron and a glass over it.
      v.strike("tongue", big ? 50 : 62, Math.min(1, 0.6 * loud), { pan: s.pan, bus: "land", at });
      v.strike("glass", big ? 74 : 86, Math.min(1, 0.25 * loud), { pan: s.pan, bus: "land", at });
    }
  }

  return {
    ring,
    play(e, h) {
      switch (e.k) {
        case "coin": {
          // Metal first, then the note of it: wood, and from the fifth in a row a little glass on top.
          const n = coinStep(e.run);
          const had = v.piece("near", coin(), { vol: about(1.1, 0.1), rate: about(0.96 + 0.012 * n, 0.03) });
          v.strike("kalimba", five(COIN_FROM + n), had ? 0.17 : 0.36, { bus: "land", at: had ? 0.012 : 0 });
          if (e.run >= 5) v.strike("glass", five(COIN_FROM + n, 74), 0.06, { bus: "land", at: 0.05 });
          return;
        }
        case "money": {
          if (e.sum < 20) return;
          const many = Math.min(4, 1 + Math.floor(Math.log10(e.sum / 20) * 1.6));
          v.piece("near", "money-1", { vol: 0.5, rate: about(1, 0.05), at: 0.05 });
          for (let i = 0; i < many; i++) v.strike("marimba", five(3 + i), 0.2 + 0.03 * i, { bus: "land", at: 0.16 + 0.1 * i });
          return;
        }
        case "stoke": {
          if (!e.up) {
            v.strike("tongue", five(1, 50), 0.16, { bus: "land" });
            v.strike("tongue", 50, 0.14, { bus: "land", at: 0.22 });
            return;
          }
          // As many steps as people have heard of him.
          for (let i = 0; i <= Math.min(5, e.level); i++) {
            v.strike("tongue", five(i, 62), 0.24 + 0.02 * i, { bus: "land", at: i * 0.115 });
            if (i === e.level) {
              v.strike("marimba", five(i, 74), 0.22, { bus: "land", at: i * 0.115 + 0.01 });
              v.strike("glass", five(i, 74), 0.1, { bus: "land", at: i * 0.115 + 0.03 });
            }
          }
          return;
        }
        case "route":
          switch (e.did) {
            case "start":
              v.strike("marimba", 57, 0.42, { bus: "land", short: 0.3 });
              v.strike("marimba", 62, 0.46, { bus: "land", at: 0.2, short: 0.35 });
              v.strike("marimba", 69, 0.5, { bus: "land", at: 0.4 });
              v.piece("near", "ting-1", { vol: 0.35, rate: TING, at: 0.4 });
              return;
            case "gate": {
              const n = phraseStep(Math.max(0, e.gate));
              v.strike("marimba", five(n), 0.4, { bus: "land" });
              v.piece("near", "ting-1", { vol: 0.3, rate: TING * (n % 2 ? 1 : 1.189), at: 0.01 });
              return;
            }
            case "lost":
              v.strike("marimba", 57, 0.26, { bus: "land", short: 0.35 });
              v.strike("marimba", 50, 0.28, { bus: "land", at: 0.24, short: 0.6 });
              return;
            case "end": {
              // The bell itself is `use`d, or rung here if nobody did. Then what he won: bronze is wood, silver has glass in it, gold has both and goes on up.
              ring({ away: 2, pan: 0.05, vol: 1, hz: 20000 }, false, 0.8);
              const top = e.medal === "gold" ? 5 : e.medal === "silver" ? 3 : e.medal === "bronze" ? 2 : 0;
              for (let i = 0; i <= top; i++) {
                const at = 0.34 + i * (e.medal === "gold" ? 0.105 : 0.14);
                v.strike("marimba", five(i + 2), 0.34 + 0.02 * i, { bus: "land", at });
                if (e.medal === "silver" || e.medal === "gold") v.strike("glass", five(i + 2, 74), 0.09 + 0.015 * i, { bus: "land", at: at + 0.02 });
              }
              if (e.medal === "gold") {
                v.strike("tongue", 50, 0.4, { bus: "land", at: 0.34 });
                v.strike("tongue", 57, 0.34, { bus: "land", at: 0.87 });
                v.piece("near", "ting-1", { vol: 0.4, rate: TING * 1.189, at: 0.9 });
              }
              if (e.best && e.medal) for (let i = 0; i < 3; i++) v.strike("kalimba", five(7 + i, 74), 0.13, { bus: "land", at: 1.05 + 0.08 * i });
              return;
            }
          }
          return;
        case "bought":
          if (!v.piece("near", "till-1", { vol: 0.75 })) v.strike("glass", 83, 0.3, { bus: "land" });
          v.piece("near", "bag-1", { vol: 0.6, rate: about(1, 0.05), at: 1.05 });
          v.strike("marimba", 69, 0.24, { bus: "land", at: 0.42 });
          v.strike("marimba", 74, 0.26, { bus: "land", at: 0.55 });
          return;
        case "wore":
          v.piece("near", "cloth-2", { vol: 1, rate: about(0.95, 0.06) });
          v.piece("near", "cloth-4", { vol: 0.85, rate: about(1.05, 0.06), at: 0.2 });
          v.piece("near", "click-1", { vol: 0.5, rate: 0.8, at: 0.42 });
          return;
        case "board": {
          const soft = h.under === "sand" || h.under === "earth" || h.under === "leaf" || h.under === "cloth" || h.under === "water";
          const n = 1 + Math.floor(rand() * 2);
          switch (e.did) {
            case "put":
              v.piece("near", `board-${soft ? "sand" : "stone"}-${n}` as NearCut, { vol: soft ? 0.75 : 0.6, rate: about(1, 0.05) });
              return;
            case "pick":
              v.piece("near", `board-up-${n}` as NearCut, { vol: 0.65, rate: about(1, 0.05) });
              v.piece("near", "cloth-3", { vol: 0.3, at: 0.06 });
              return;
            case "whistle": {
              // Two fingers: up to a note, hold it, and away over the top.
              const k = about(1, 0.02);
              v.call({
                steps: [
                  { t: 0, hz: 1320 * k, vol: 0 },
                  { t: 0.035, hz: 1480 * k, vol: 0.8 },
                  { t: 0.15, hz: 1560 * k, vol: 1 },
                  { t: 0.2, hz: 1500 * k, vol: 0.12 },
                  { t: 0.245, hz: 1760 * k, vol: 0.9 },
                  { t: 0.4, hz: 2349 * k, vol: 1 },
                  { t: 0.52, hz: 2380 * k, vol: 0.85 },
                  { t: 0.6, hz: 2050 * k, vol: 0 },
                ],
                vol: 0.115,
                bus: "wet",
              });
              v.tape("hiss", { vol: 0.075, dur: 0.6, rise: 0.05, hz: [1600, 2500], q: 5, bus: "wet" });
              return;
            }
            case "on":
              if (!v.cut("splash-3", { vol: 0.8, bus: "fx" })) v.tape("hiss", { vol: 0.1, dur: 0.4, hz: 1800, bus: "fx" });
              v.piece("near", `board-up-${n}` as NearCut, { vol: 0.5, rate: 0.9 });
              return;
            case "off":
              v.piece("near", `board-up-${n}` as NearCut, { vol: 0.4, rate: 1.1 });
              return;
            case "come":
            case "here": {
              // Somebody has put it down over there. Over the water he has heard its motor.
              if (!e.pos) return;
              const s = h.from(e.pos, 14);
              v.piece("near", `board-${soft ? "sand" : "stone"}-${n}` as NearCut, { vol: (soft ? 0.95 : 0.8) * s.vol, rate: about(1, 0.05), pan: s.pan, hz: s.hz });
              return;
            }
          }
          return;
        }
        case "use": {
          const s = h.from(e.pos, 6);
          switch (e.what) {
            case "bell":
              ring(s, false);
              return;
            case "photo":
              v.piece("near", "shutter-1", { vol: 1.1 });
              return;
            case "sign":
              v.piece("near", "page-1", { vol: 0.95, rate: about(1, 0.05) });
              return;
            case "hammock":
              v.piece("near", "rope-1", { vol: 0.7, rate: 0.62, pan: -0.2 });
              v.piece("near", "rope-2", { vol: 0.55, rate: 0.58, pan: 0.2, at: 0.5 });
              v.piece("near", "cloth-1", { vol: 0.5, rate: 0.85, at: 0.1 });
              return;
            case "radio":
              v.piece("near", "click-1", { vol: 1.2, pan: s.pan });
              return;
            case "door":
              // He knocks: two, and one more to be sure. Who is inside answers as a `say`.
              for (let i = 0; i < 3; i++) v.piece("near", `hand-wood-${1 + ((i * 2) % 3)}` as NearCut, { vol: [0.8, 0.65, 0.95][i], rate: about(0.86, 0.03), pan: s.pan, at: 0.12 + [0, 0.17, 0.36][i] });
              return;
            case "talk":
              return;
          }
          return;
        }
        default:
          return;
      }
    },
  };
}
