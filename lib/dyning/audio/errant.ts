/**
 * What is heard of the errands (sim/errands): the record he has carried up
 * the mountain, a cat that somebody has run at, oranges on their way down a
 * stair, and Pelle, who runs barefoot. Looked at once a frame. Each of them
 * is rare, and small beside everything else.
 */
import type { Seat } from "./ashore";
import type { CutName } from "./cuts";
import type { Radio } from "./radio";
import type { Voices } from "./voices";
import type { V3 } from "../types";

/** As much of the errands as can be heard. */
export type Errant = {
  /** Counts up when the record has got to the radio. */
  readonly aired: number;
  readonly cat: { readonly p: V3; readonly huff: boolean } | null;
  readonly fruit: { readonly list: readonly { readonly p: V3; readonly v: V3; readonly state: string }[] } | null;
  readonly racer: { readonly p: V3; readonly runs: boolean; readonly pose: { readonly stride: number } } | null;
};

/** The tune on it: one of those the station plays (tunes.ts). */
const RECORD = "Fyren blinkar";
/** Fourteen oranges on one stair are a drum roll. No two are heard closer together than this, s. */
const APART_S = 0.1;

export type ErrantEar = {
  step(e: Errant, now: number): void;
};

export function createErrant(v: Voices, radio: Pick<Radio, "request">, from: (p: V3, reach: number) => Seat, rand: () => number): ErrantEar {
  /** How many records had got there when he was last looked at. Null: not looked at yet, and what was brought before that is no news. */
  let aired: number | null = null;
  let huff = false;
  let tocked = 0;
  /** How fast each orange was going down, m/s. */
  const fell: number[] = [];
  let foot: number | null = null;
  const last = { bare: 0, thud: 0 };
  /** One of so many, and never the one before. */
  const another = (kind: keyof typeof last, of: number): number => (last[kind] = 1 + ((last[kind] + Math.floor(rand() * (of - 1))) % of));

  return {
    step(e, now) {
      if (aired !== null && e.aired > aired) radio.request(RECORD);
      aired = e.aired;

      // Once, and she means it. A cat that mews all the time is no cat.
      if (e.cat?.huff && !huff) {
        const s = from(e.cat.p, 5);
        v.piece("far", "cat-1", { vol: 1.6 * s.vol, rate: 1.24, pan: s.pan, hz: s.hz, bus: "land" });
      }
      huff = e.cat?.huff ?? false;

      const list = e.fruit?.list;
      if (list)
        for (let i = 0; i < list.length; i++) {
          const o = list[i];
          const was = fell[i] ?? 0;
          fell[i] = o.state === "rolls" ? o.v[1] : 0;
          // It fell, and now it does not: that was a step of the stair.
          if (o.state !== "rolls" || was > -0.9 || o.v[1] < was + 0.7 || now - tocked < APART_S) continue;
          const s = from(o.p, 4);
          if (s.vol < 0.05) continue;
          tocked = now;
          v.piece("near", `thud-${another("thud", 3)}` as CutName<"near">, { vol: 1.9 * s.vol * Math.min(1, -was / 2.6), rate: 2.1 + 0.5 * rand(), dur: 0.13, pan: s.pan, hz: Math.min(s.hz, 1500), bus: "land" });
        }

      // His foot comes down twice in a stride. He weighs half as much as the one who hears it.
      const r = e.racer;
      const down = r?.runs ? Math.floor(r.pose.stride * 2) : null;
      if (r && down !== null && foot !== null && down !== foot) {
        const s = from(r.p, 4.5);
        if (s.vol > 0.06) v.piece("feet", `bare-${another("bare", 8)}` as CutName<"feet">, { vol: 1.8 * s.vol, rate: 1.16 + 0.12 * rand(), pan: s.pan, hz: Math.min(s.hz, 5200), bus: "land" });
      }
      foot = down;
    },
  };
}
