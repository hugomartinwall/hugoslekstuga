/**
 * What the small things sound like when they are touched, each made the first
 * time it is needed.
 */

import { smooth } from "./motion";
import { breath, crumbs, dice, drawn, hump, pink, rubbed, snap, struck, sung, throat, wings } from "./raw";

/** What can be heard: which thing. */
export type Knock =
  | "letter" | "lamp" | "wood" | "cat" | "metal" | "drip"
  | "bell" | "bird" | "whistle" | "squeak" | "creak" | "crack" | "soft" | "cloth" | "paper" | "brush" | "gull" | "blip" | "click" | "glass" | "splash"
  | "moo" | "clonk" | "quack" | "pop" | "whoosh" | "hup" | "squeal" | "hum" | "page" | "flutter" | "tick";

/** A quick note of a small bird: when, how long, where it comes from, what it goes over, where it ends (kHz), and how loud. */
type Peep = readonly [at: number, long: number, from: number, over: number, to: number, loud: number];
const PEEPS: readonly (readonly Peep[])[] = [
  // the swallow: twice the same, then it talks without a full stop, and ends in a rattle
  [
    [0, 0.062, 3.1, 5.5, 3.5, 1], [0.118, 0.06, 3.2, 5.7, 3.3, 0.9],
    [0.226, 0.036, 4.9, 4.5, 3.5, 0.5], [0.268, 0.03, 3.3, 4.2, 4.0, 0.5], [0.305, 0.04, 5.4, 4.8, 3.8, 0.55], [0.352, 0.052, 2.9, 3.5, 4.7, 0.6],
    ...Array.from({ length: 7 }, (_, i): Peep => [0.42 + i * 0.037, 0.021, 5.6 - 0.22 * i, 3.9 - 0.13 * i, 2.7, 0.62 - 0.03 * i]),
  ],
  // the blue tit: it strikes a small bell twice, and lets it run out
  [[0, 0.1, 7.5, 7.7, 7.2, 0.8], [0.135, 0.105, 7.3, 7.5, 7.0, 0.85], ...Array.from({ length: 8 }, (_, i): Peep => [0.272 + i * 0.064, 0.05, 5.9, 4.9, 4.3, 1 - 0.07 * i])],
];

/** How it is made, and how loud it is in the room. `pitch` chooses among a few of the same family. */
export const TOUCHES: Partial<Record<Knock, { level: number; make: (rate: number, pitch: number) => Float32Array<ArrayBuffer> }>> = {
  bell: { level: 0.22, make: (rate) => struck(rate, 2093, [[1, 0.5, 1.5], [2.01, 0.24, 0.9], [3.02, 0.12, 0.5], [5.35, 0.08, 0.2]], 0.04) },
  glass: { level: 0.2, make: (rate, p) => struck(rate, 1660 + 420 * p, [[1, 0.5, 0.42], [2.32, 0.3, 0.26], [4.25, 0.14, 0.12]], 0.05) },
  /** Two notes a third apart, and a little steam. */
  whistle: {
    level: 0.12,
    make: (rate) => {
      const steam = pink(Math.floor(rate * 0.75), 71);
      let a = 0;
      let b = 0;
      return drawn(rate, 0.72, (t, i) => {
        const k = Math.min(1, hump(t, 0, 0.24) * 2.2) + Math.min(1, hump(t, 0.3, 0.72) * 2.2);
        const bend = 1 - 0.05 * Math.exp(-(t % 0.3) * 40);
        a += (2 * Math.PI * 784 * bend) / rate;
        b += (2 * Math.PI * 988 * bend) / rate;
        return k * (0.32 * Math.sin(a) + 0.28 * Math.sin(b) + 0.06 * Math.sin(2 * a) + 0.5 * steam[i]);
      });
    },
  },
  /** Two who live here: one under the rafters, and one on the letterbox. */
  bird: {
    level: 0.22,
    make: (rate, p) => {
      const notes = PEEPS[p ? 1 : 0];
      const end = notes[notes.length - 1];
      let k = 0;
      const u = (t: number) => {
        while (k < notes.length - 1 && t >= notes[k + 1][0]) k++;
        return Math.min(1, (t - notes[k][0]) / notes[k][1]);
      };
      return sung(rate, end[0] + end[1], (t) => {
        const x = u(t);
        const [, , from, over, to] = notes[k];
        return 1000 * (from * (1 - x) * (1 - 2 * x) + 4 * over * x * (1 - x) + to * x * (2 * x - 1));
      }, (t) => 0.5 * notes[k][5] * hump(u(t), 0, 1) ** 0.8);
    },
  },
  /** The smaller the animal, the higher. The last one is asleep: it draws its breath, and lets it out through its teeth. */
  squeak: {
    level: 0.12,
    make: (rate, p) => {
      if (p === 4) {
        const snore = breath(rate, 1.25, 91, (t) => 1700 + 1900 * t, (t) => 19 * hump(t, 0, 0.52) * (0.5 + 0.5 * Math.sin(2 * Math.PI * 31 * t)) + 2 * hump(t, 0.6, 1.25), 800);
        return sung(rate, 1.25, (t) => 2350 - 850 * smooth(0.7, 1.25, t) + 25 * Math.sin(t * 40), (t) => 1.7 * smooth(0.6, 0.72, t) * smooth(1.24, 0.9, t)).map((x, i) => x + snore[i]);
      }
      // how high, and how loud: two of them have to get through the crickets and the grass
      const [f, loud] = [[3300, 0.5], [3900, 0.75], [3000, 0.5], [1150, 0.9]][p] ?? [3300, 0.5];
      return sung(rate, 0.26, (t) => f * (1 + 0.22 * hump(t, 0, 0.1) + 0.14 * hump(t, 0.13, 0.26)), (t) => loud * (hump(t, 0, 0.1) + 0.8 * hump(t, 0.13, 0.26)));
    },
  },
  /** Wood on wood: it sticks and lets go, some eighty times a second, and each time a board rings. */
  creak: {
    level: 0.32,
    make: (rate, p) => {
      const slow = p ? 0.78 : 1;
      return rubbed(rate, 0.62, 131, (t) => slow * (64 + 46 * hump(t, 0, 0.62) + 9 * Math.sin(t * 61)), (t) => hump(t, 0, 0.62), [[720 * slow, 94, 1.45], [1710 * slow, 190, 0.3]], 0.1);
    },
  },
  /** A log that was pointed at: one crack, and what it sets off. */
  crack: {
    level: 0.75,
    make: (rate) => {
      const out = new Float32Array(Math.floor(rate * 0.5));
      const rnd = dice(77);
      for (const [at, force, decay, tone] of [[0.004, 0.62, 0.0035, 1500], [0.031, 0.3, 0.002, 2600], [0.052, 0.42, 0.0045, 1050], [0.13, 0.16, 0.0015, 3900], [0.147, 0.24, 0.0026, 2100], [0.26, 0.12, 0.0012, 4600], [0.33, 0.15, 0.002, 2900]])
        snap(out, rate, rnd, Math.floor(at * rate), force, decay, tone);
      return out;
    },
  },
  /** Wool, or somebody who lands on grass: a thud with no edge to it. */
  soft: { level: 0.66, make: (rate, p) => breath(rate, 0.2, 41 + p, (t) => (p ? 900 : 420) * Math.exp(-t * 14) + 90, (t) => 2.4 * Math.exp(-t * 20)) },
  /** Somebody jumps in: a slap, a hollow, and what falls back. The second is somebody leaving. */
  splash: {
    level: 0.74,
    make: (rate, p) => {
      const slap = breath(rate, 0.9, 53 + p, (t) => 700 + 2600 * Math.exp(-t * 9) + 900 * hump(t, 0.16, 0.7), (t) => 1.5 * Math.exp(-t * 16) * (p ? 0.5 : 1) + 0.75 * hump(t, 0.08, 0.86) * Math.exp(-t * 2.4));
      let a = 0;
      return drawn(rate, 0.9, (t, i) => {
        a += (2 * Math.PI * (p ? 210 + 420 * Math.min(1, t / 0.12) : 150 + 190 * hump(t, 0.02, 0.2))) / rate;
        return slap[i] + 0.55 * Math.sin(a) * hump(t, 0.015, p ? 0.14 : 0.2);
      });
    },
  },
  cloth: { level: 0.7, make: (rate) => breath(rate, 0.5, 17, (t) => 500 + 900 * hump(t, 0, 0.18) + 600 * hump(t, 0.2, 0.42), (t) => 1.4 * (hump(t, 0, 0.17) + 0.7 * hump(t, 0.19, 0.4))) },
  paper: { level: 0.5, make: (rate) => breath(rate, 0.7, 23, (t) => 2600 + 3400 * hump(t, 0, 0.5), (t) => 1.1 * hump(t, 0, 0.7) * (0.8 + 0.2 * Math.sin(t * 90))) },
  brush: { level: 0.5, make: (rate) => breath(rate, 0.8, 29, () => 5200, (t) => 0.8 * Math.pow(Math.abs(Math.sin(t * Math.PI * 5)), 2) * hump(t, -0.2, 0.8)) },
  gull: {
    level: 0.13,
    make: (rate) => {
      const cry = (t: number, a: number, b: number) => hump(t, a, b);
      const k = (t: number) => cry(t, 0, 0.34) + 0.9 * cry(t, 0.4, 0.62) + 0.8 * cry(t, 0.67, 0.86);
      return sung(rate, 0.88, (t) => 900 + 820 * k(t), (t) => 0.34 * Math.sqrt(k(t)), (x) => Math.sin(x) + 0.55 * Math.sin(2 * x) + 0.3 * Math.sin(3 * x));
    },
  },
  /** One of the old ones: square, and proud of it. */
  blip: { level: 0.07, make: (rate, p) => sung(rate, 0.17, (t) => (t < 0.06 ? 523 : 784) * (p ? 0.5 : 1), (t) => 0.6 * (1 - t / 0.17), (x) => (Math.sin(x) >= 0 ? 1 : -1)) },
  /** Off, on, and the big one. */
  click: { level: 0.46, make: (rate, p) => struck(rate, [840, 1080, 300][p] ?? 840, p === 2 ? [[1, 0.8, 0.14], [2.7, 0.3, 0.05], [0.42, 0.5, 0.2]] : [[1, 0.5, 0.035], [2.9, 0.35, 0.02]], 0.3) },
  /** Two cows, and one that is new to it. They are as small as their voices. */
  moo: {
    level: 0.5,
    make: (rate, p) => {
      const calf = p === 2;
      const long = [1.25, 1.08, 0.66][p] ?? 1.25;
      const f0 = [226, 258, 385][p] ?? 226;
      const size = [1, 1.08, 1.4][p] ?? 1; // the smaller the animal, the smaller its mouth
      return throat(rate, 211 + p, {
        seconds: long,
        // it climbs, stays up there and comes down. The new one's voice breaks on the way
        pitch: (t) => f0 * (0.84 + 0.2 * smooth(0, 0.35, t / long) - 0.25 * smooth(0.6, 1, t / long) + 0.008 * Math.sin(t * 33) + (calf ? 0.3 * smooth(0.4, 0.425, t / long) * smooth(0.57, 0.545, t / long) : 0)),
        loud: (t) => smooth(0, 0.24, t / long) * smooth(1, 0.66, t / long) * (0.86 + 0.14 * smooth(0.2, 0.5, t / long)),
        air: (t) => 0.05 + 0.12 * smooth(0.6, 1, t / long),
        rough: (t) => 0.17 * hump(t / long, 0.2, 0.8),
        // mmm, and ooo, and the mouth falls shut again
        mouth: (t) => {
          const o = smooth(0.06, 0.32, t / long) * smooth(1, 0.72, t / long);
          return [[size * (255 + 245 * o), 80 + 40 * o, 1], [size * (880 + 150 * o), 130, -0.06 - 0.74 * o], [size * 2250, 260, 0.04 + 0.3 * o]];
        },
      });
    },
  },
  /** A bell beaten out of a bit of tin. The clapper never strikes only once. */
  clonk: {
    level: 0.36,
    make: (rate, p) => {
      const f = [612, 548, 700][p] ?? 612;
      const one = struck(rate, f, [[1, 0.44, 0.42], [1.47, 0.34, 0.3], [1.53, 0.2, 0.24], [2.46, 0.24, 0.17], [3.14, 0.12, 0.1], [4.4, 0.09, 0.07], [6.2, 0.05, 0.04]], 0.1);
      // the other side of it is beaten a little thinner
      const other = struck(rate, f * 1.035, [[1, 0.16, 0.3], [1.47, 0.24, 0.24], [2.46, 0.2, 0.15], [3.14, 0.11, 0.09]], 0.06);
      const late = Math.floor(rate * (0.115 + 0.02 * p));
      const out = new Float32Array(Math.max(one.length, late + other.length));
      out.set(one);
      for (let i = 0; i < other.length; i++) out[late + i] += 0.6 * other[i];
      return out;
    },
  },
  /** Through the nose, and once more, not quite as sure. */
  quack: {
    level: 0.65,
    make: (rate) => {
      const since = (t: number) => (t < 0.2 ? t : t - 0.2);
      return throat(rate, 307, {
        seconds: 0.42,
        pitch: (t) => (t < 0.2 ? 318 : 286) + 60 * hump(since(t), 0, 0.07) - 380 * since(t),
        loud: (t) => (t < 0.2 ? smooth(0, 0.012, t) * smooth(0.158, 0.1, t) : 0.72 * smooth(0.2, 0.216, t) * smooth(0.418, 0.32, t)),
        air: () => 0.12,
        rough: () => 0.26,
        // a flat beak that opens and shuts
        mouth: (t) => [[900 + 420 * hump(since(t), -0.02, 0.2), 190, 1], [2150 + 260 * hump(since(t), -0.02, 0.2), 260, -0.8], [3600, 420, 0.5]],
      });
    },
  },
  /** A bubble: hardly anything, and then nothing. Five sizes, in tune with each other. */
  pop: {
    level: 0.36,
    make: (rate, p) => {
      const f = [587, 698, 880, 1047, 1319][p] ?? 587;
      const skin = pink(Math.floor(rate * 0.05) + 1, 59 + p);
      let phase = 0;
      let was = 0;
      return drawn(rate, 0.05, (t, i) => {
        phase += (2 * Math.PI * f * (1 + 1.9 * smooth(0.001, 0.024, t))) / rate;
        const film = skin[i] - was; // it tears: only the high part of it
        was = skin[i];
        return 0.72 * Math.sin(phase) * Math.exp(-t / 0.0085) * smooth(0, 0.0012, t) + 0.9 * film * Math.exp(-t / 0.0011);
      });
    },
  },
  /** Somebody blows: at a hundred seeds, which let go one after the other, or for a long time into the soap. */
  whoosh: {
    level: 0.5,
    make: (rate, p) => {
      if (p === 1) return breath(rate, 1.5, 61, (t) => 1500 + 900 * hump(t, 0.05, 1.5), (t) => 1.7 * smooth(0.03, 0.3, t) * smooth(1.48, 0.95, t) * (0.9 + 0.1 * Math.sin(t * 97 + 3 * Math.sin(t * 31))), 620);
      const blown = breath(rate, 1.1, 67, (t) => 1300 + 3300 * Math.exp(-t * 5), (t) => 1.6 * smooth(0, 0.05, t) * Math.exp(-Math.max(0, t - 0.12) * 5.5), 520);
      const seeds = breath(rate, 1.1, 0, () => 9000, (t) => 0.5 * hump(t, 0.05, 1.1) * Math.exp(-t * 1.6), 3200, crumbs(Math.floor(rate * 1.1) + 1, rate, 69, 110, 0.0035));
      return blown.map((x, i) => x + seeds[i]);
    },
  },
  /** Three who pull at the same thing, and nearly at the same time: h, u, and the lips shut on it. */
  hup: {
    level: 0.8,
    make: (rate, p) => {
      const who = p % 3;
      const f0 = [172, 300, 560][who];
      const size = [1.12, 1.42, 2.1][who];
      return throat(rate, 83 + who, {
        seconds: 0.26,
        pitch: (t) => f0 * (0.96 + 0.3 * smooth(0.02, 0.1, t) - 0.16 * smooth(0.1, 0.16, t)),
        loud: (t) => (who === 2 ? 0.7 : 1) * (t < 0.185 ? smooth(0, 0.02, t) * smooth(0.16, 0.135, t) : 0.5 * smooth(0.196, 0.2, t) * smooth(0.235, 0.203, t)),
        voice: (t) => smooth(0.028, 0.05, t) * smooth(0.18, 0.17, t),
        air: (t) => 0.5 * smooth(0.075, 0.03, t) + 0.05 + 0.8 * smooth(0.18, 0.19, t),
        rough: () => 0.1,
        mouth: (t) => {
          const shut = smooth(0.12, 0.16, t);
          return [[size * (640 - 260 * shut), 110, 1], [size * (1190 - 380 * shut), 140, -0.75], [size * 2600, 300, 0.3]];
        },
      });
    },
  },
  /** A rope that has carried somebody all day; and the brakes of a soapbox car. */
  squeal: {
    level: 0.3,
    make: (rate, p) =>
      p === 1
        ? // it gets a grip, sings, and sings lower as the wheels slow down
          sung(rate, 0.5, (t) => 1620 - 520 * t * t * 2 + 30 * Math.sin(t * 390), (t) => 0.34 * smooth(0, 0.035, t) * smooth(0.5, 0.43, t) * (0.72 + 0.28 * Math.sin(2 * Math.PI * (17 * t - 9 * t * t))), (x) => Math.sin(x) + 0.5 * Math.sin(2 * x) + 0.32 * Math.sin(3 * x) + 0.16 * Math.sin(4 * x))
        : rubbed(rate, 0.85, 149, (t) => (t < 0.4 ? 205 + 150 * smooth(0.02, 0.3, t) : 250 - 120 * smooth(0.44, 0.84, t)), (t) => smooth(0, 0.09, t) * smooth(0.39, 0.27, t) + 0.7 * smooth(0.44, 0.52, t) * smooth(0.85, 0.66, t), [[1040, 150, 0.5], [1830, 210, 0.32], [3050, 330, 0.14]], 0.14),
  },
  /** A bumblebee that was pointed at. */
  hum: { level: 0.3, make: (rate) => wings(rate, 0.7, 173, (t) => 176 + 88 * hump(t, 0.02, 0.66), (t) => smooth(0, 0.07, t) * smooth(0.7, 0.42, t) * (1 + 0.5 * hump(t, 0.05, 0.5))) },
  /** One more chapter: the leaf is lifted, and falls. */
  page: {
    level: 0.35,
    make: (rate) => {
      const paper = crumbs(Math.floor(rate * 0.5) + 1, rate, 97, 620, 0.0022, 0.4);
      return breath(rate, 0.5, 0, (t) => 2600 + 4200 * hump(t, 0.05, 0.3) + 3000 * hump(t, 0.3, 0.5), (t) => 0.3 * hump(t, 0, 0.3) + 0.62 * smooth(0.3, 0.312, t) * Math.exp(-Math.max(0, t - 0.31) * 20), 900, paper);
    },
  },
  /** Four wings that clap together: quick, soft, and never quite in time. */
  flutter: {
    level: 0.75,
    make: (rate, p) => {
      const beat = 1 / (15 + 3 * p);
      const at = (t: number) => t + 0.006 * Math.sin(t * 29 + p);
      return breath(rate, 0.42, 103 + p, (t) => 900 + 2300 * Math.exp(-((at(t) % beat) / beat) * 4), (t) => {
        const u = (at(t) % beat) / beat;
        return 2.4 * smooth(0, 0.1, u) * Math.exp(-u * 4.2) * smooth(0.42, 0.1, t) * (0.75 + 0.25 * Math.sin(t * 47 + p));
      }, 420 + 60 * p);
    },
  },
  /** Two small lids, one after the other. */
  tick: {
    level: 0.5,
    make: (rate) => {
      const [a, b] = [2450, 2900].map((f) => struck(rate, f, [[1, 0.5, 0.03], [1.9, 0.3, 0.02]], 0.25));
      const late = Math.floor(rate * 0.041);
      const out = new Float32Array(late + b.length);
      out.set(a);
      for (let i = 0; i < b.length; i++) out[late + i] += 0.7 * b[i];
      return out;
    },
  },
};
