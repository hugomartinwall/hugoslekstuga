/**
 * What goes on round him ashore, whoever is listening: a dog in some yard,
 * plates, a saw in the back of the shop, washing in the wind, wires against
 * a mast, a door. Each has its place, its hours, and its own idea of how
 * often; from far away only what carries is heard, and what a house stands
 * in front of is dull.
 *
 * The same rule as for the birds (nature.ts): nothing is thrown about at
 * random. It is somebody, somewhere, doing something.
 */
import { heardFrom, type Nearby, type Seat } from "./ashore";
import type { CutName } from "./cuts";
import type { Luck } from "./luck";
import type { People } from "./people";
import type { Voices } from "./voices";
import type { Land, SpotKind } from "../land/format";
import type { V3 } from "../types";

type FarCut = CutName<"far">;

export type Around = {
  step(now: number, n: Nearby): void;
  /** Where things are, once somebody knows. */
  know(land: Land): void;
  reset(): void;
};

type Thing = {
  at: V3[];
  /** Half as loud at so many metres, and not heard at all past so many. */
  reach: number;
  until: number;
  /** Seconds between two, from and to. */
  every: readonly [number, number];
  /** How likely at this moment, 0..1: by the hour, by the wind. */
  when(n: Nearby): number;
  /** So many people have to be there for it. Where nobody says who is about, it is only heard from some way off: a laugh with nobody to it is no company. */
  needs?: number;
  /** One after another, whatever it takes. */
  sound(s: Seat, near: boolean, p: V3): void;
  next: number;
  /** Which of its places it is at now. */
  which: number;
};

/** What is said over a fence. Only its length and its tune are ever heard (people.ts). */
const SMALL_TALK = ["Jaså?", "Ja, det är ju som det är.", "Och sen kom han hem igen.", "Nej men hej!", "Det sa hon också.", "Två kronor för en sill?", "Mm.", "I morgon, kanske.", "Det blir nog fint väder, det blir det ju alltid.", "Har du sett min cykel?"] as const;

const between = (h: number, from: number, to: number): number => {
  const inside = from < to ? h >= from && h < to : h >= from || h < to;
  return inside ? 1 : 0;
};

export function createAround(
  v: Voices,
  luck: Luck,
  people: People,
  rand: () => number,
  hidden: (n: Nearby, p: V3) => boolean,
  /** How many people there are about a place, or null if nobody counts them. */
  many: (p: V3) => number | null,
): Around {
  /** The ear, for what goes on for longer than one sound. */
  let ear: Nearby | null = null;
  const about = (x: number, by: number): number => x * (1 + (rand() - 0.5) * 2 * by);
  const pick = <T>(of: readonly T[]): T => of[Math.floor(rand() * of.length) % of.length];
  const far = (name: FarCut, s: Seat, o: { vol?: number; rate?: number; at?: number } = {}): boolean =>
    v.piece("far", name, { vol: s.vol * (o.vol ?? 1), rate: o.rate ?? 1, at: o.at, pan: s.pan, hz: s.hz, bus: "nature" });

  /**
   * His own porch in the morning is one of the two first things anybody hears of this island, so there the first ten seconds
   * are not left to chance: a cock up the hill, somebody's cup, washing, a dog, a bicycle, and an answer from another cock.
   */
  const MORNING: readonly { after: number; p: V3; reach: number; play(s: Seat): boolean }[] = [
    { after: 0.9, p: [-20, 9, -112], reach: 70, play: (s) => far("rooster-1", s, { vol: 0.95, rate: 0.98 }) },
    { after: 3.1, p: [-50, 3.4, -57], reach: 9, play: (s) => far("dish-2", s, { vol: 2 }) && far("spoon-2", s, { vol: 1.6, at: 0.42 }) },
    { after: 5, p: [-66, 4, -54], reach: 12, play: (s) => far("flap-1", s, { vol: 1.1 }) },
    { after: 6.8, p: [-10, 5, -72], reach: 40, play: (s) => far("dog-1", s, { vol: 1.7, rate: 0.93 }) && far("dog-2", s, { vol: 1.5, rate: 0.95, at: 0.38 }) },
    { after: 9.3, p: [-40, 4, -62], reach: 20, play: (s) => far("bike-1", s, { vol: 1.5 }) },
    { after: 12.6, p: [150, 17, -160], reach: 120, play: (s) => far("rooster-1", s, { vol: 1.6, rate: 1.05 }) },
  ];
  let woken = 0;
  let awake = Number.NaN;
  function wake(now: number, n: Nearby): void {
    if (woken >= MORNING.length || !n.foot || between(n.hour, 5, 11) === 0 || Math.hypot(n.man[0] + 70, n.man[2] + 43) > 40) return;
    if (Number.isNaN(awake)) awake = now;
    const m = MORNING[woken];
    if (now - awake < m.after) return;
    const s = heardFrom(n, m.p, m.reach);
    if (m.play({ away: s.away, pan: s.pan, vol: s.vol, hz: s.hz })) woken++;
    // Their file is still on its way: they wait for it.
    else awake = now - m.after + 0.3;
  }

  const things: Record<string, Thing> = {
    dishes: {
      at: [[124, 3.8, -69], [116, 5.6, -97], [43, 5.5, -103], [-20, 25, -189]],
      reach: 7,
      until: 45,
      every: [1.5, 7],
      when: (n) => Math.min(1, 1.6 * n.town),
      sound: (s) => {
        const c = pick(["dish-2", "dish-3", "dish-4", "spoon-1", "spoon-2", "spoon-1", "spoon-2"] as const);
        far(c, s, { vol: 0.55, rate: about(1, 0.08) });
        if (rand() < 0.3) far("spoon-2", s, { vol: 0.4, rate: about(1.1, 0.08), at: 0.25 + 0.3 * rand() });
      },
      next: 0,
      which: 0,
    },
    laugh: { at: [[124, 4, -69], [102, 6, -88], [29, 17.5, -156]], reach: 9, until: 60, every: [14, 45], needs: 2, when: (n) => between(n.hour, 11, 24) * Math.min(1, 1.5 * n.town), sound: (s) => far("laugh-1", s, { vol: 0.5, rate: about(1.05, 0.12) }), next: 0, which: 0 },
    dog: {
      at: [[128, 17, -158], [22, 25, -190], [474, 4, -78]],
      reach: 26,
      until: 260,
      every: [26, 80],
      when: () => 1,
      sound: (s) => {
        // Twice, a think, and twice again.
        const c: FarCut = rand() < 0.5 ? "dog-1" : "dog-2";
        const rate = about(0.93, 0.05);
        let t = 0;
        for (let i = 0; i < 2 + Math.floor(rand() * 3); i++) {
          far(c, s, { vol: 0.9 * about(1, 0.15), rate: rate * about(1, 0.03), at: t });
          t += i === 1 ? 0.9 + 0.5 * rand() : 0.33 + 0.12 * rand();
        }
      },
      next: 0,
      which: 0,
    },
    rooster: { at: [[474, 4, -80], [150, 17, -160]], reach: 40, until: 420, every: [9, 26], when: (n) => between(n.hour, 4.6, 7.8) + 0.06 * between(n.hour, 7.8, 18), sound: (s) => far("rooster-1", s, { vol: 0.9, rate: about(0.98, 0.03) }), next: 0, which: 0 },
    cat: { at: [[60, 10.5, -118], [-8, 17, -152], [140, 5.5, -90]], reach: 8, until: 40, every: [30, 90], when: (n) => between(n.hour, 20, 6), sound: (s) => far("cat-1", s, { vol: 0.6, rate: about(1.05, 0.06) }), next: 0, which: 0 },
    bike: { at: [[0, 4, -66], [62, 5.5, -93], [150, 5.5, -92]], reach: 14, until: 110, every: [28, 90], when: (n) => between(n.hour, 7, 21), sound: (s) => far("bike-1", s, { vol: 1.1, rate: about(1, 0.05) }), next: 0, which: 0 },
    door: { at: [[20, 10, -126], [96, 10, -124], [52, 17, -152], [150, 5, -100], [8, 5, -98]], reach: 10, until: 60, every: [12, 40], when: (n) => between(n.hour, 6, 23), sound: (s) => far(rand() < 0.6 ? "door-1" : "door-2", s, { vol: 0.7, rate: about(0.95, 0.07) }), next: 0, which: 0 },
    shop: {
      at: [[28, 5.7, -88]],
      reach: 7,
      until: 45,
      every: [2.2, 7],
      when: (n) => between(n.hour, 8.5, 18.5),
      sound: (s) => {
        // He saws a while, taps, and then it is sandpaper: long strokes, away and back.
        const what = rand();
        if (what < 0.32) {
          far("saw-1", s, { vol: 0.6, rate: about(0.95, 0.04) });
          if (rand() < 0.6) far("saw-2", s, { vol: 0.55, rate: about(0.95, 0.04), at: 1.45 });
        } else if (what < 0.5) for (let i = 0; i < 3; i++) far(rand() < 0.5 ? "hammer-1" : "hammer-2", s, { vol: 0.5, rate: about(1, 0.04), at: i * 0.42 });
        else
          for (let i = 0; i < 5; i++) {
            const t = i * 0.46;
            v.piece("near", "drag", { vol: s.vol * (i % 2 ? 0.3 : 0.42), rate: i % 2 ? 1.25 : 1.05, at: t, rise: 0.12, dur: 0.38, pan: s.pan, type: "bandpass", hz: Math.min(s.hz, i % 2 ? 3900 : 3100), q: 0.8, bus: "nature" });
          }
      },
      next: 0,
      which: 0,
    },
    bakery: {
      at: [[43, 5.7, -105]],
      reach: 9,
      until: 60,
      every: [2, 8],
      when: (n) => between(n.hour, 3.8, 9.2),
      sound: (s) => {
        const c = pick(["pot-1", "pot-2", "door-1", "pot-2", "dish-4"] as const);
        far(c, s, { vol: 0.55, rate: about(c === "door-1" ? 0.8 : 0.92, 0.07) });
      },
      next: 0,
      which: 0,
    },
    washing: {
      at: [[26, 12, -132], [-13, 11.5, -107.5], [-13, 6.5, -101], [70, 20, -158]],
      reach: 7,
      until: 35,
      every: [0.9, 4.5],
      when: (n) => 0.35 + 0.65 * n.blow,
      sound: (s) => far(pick(["flap-1", "flap-2", "flap-3"] as const), s, { vol: 0.42 * about(1, 0.3), rate: about(0.95, 0.12) }),
      next: 0,
      which: 0,
    },
    ropes: {
      at: [[-92, 2, -8], [-93, 2, 14], [-91, 2, 30], [474, 1.5, -66]],
      reach: 8,
      until: 45,
      every: [1.6, 6],
      when: () => 1,
      sound: (s, near) => {
        if (rand() < 0.55) v.piece("near", pick(["rope-1", "rope-2", "rope-3"] as const), { vol: s.vol * 0.55, rate: about(0.55, 0.14), pan: s.pan, hz: s.hz, bus: "nature" });
        else far(rand() < 0.5 ? "plank-1" : "plank-2", s, { vol: near ? 0.55 : 0.4, rate: about(0.85, 0.1) });
      },
      next: 0,
      which: 0,
    },
    halyards: {
      at: [[-98, 7, 26], [-88, 7, 6]],
      reach: 13,
      until: 120,
      every: [0.8, 5],
      when: (n) => 0.7 + 0.3 * n.blow,
      sound: (s) => {
        // The wind takes the wire and lets it go: two or three, not quite even.
        const c = pick(["halyard-1", "halyard-2", "halyard-3"] as const);
        const beat = 0.31 + 0.12 * rand();
        const many = 1 + Math.floor(rand() * 3);
        for (let i = 0; i < many; i++) far(c, s, { vol: 0.5 * about(1, 0.3) * (1 - 0.2 * i), rate: about(1, 0.006), at: i * beat * about(1, 0.1) });
      },
      next: 0,
      which: 0,
    },
    masts: {
      at: [[-58, 142, -371], [-156, 253, -590], [-494, 38, -4]],
      reach: 16,
      until: 110,
      every: [0.7, 4],
      when: (n) => 0.4 + 0.6 * n.blow,
      sound: (s) => far(pick(["halyard-1", "halyard-2", "halyard-3"] as const), s, { vol: 0.5 * about(1, 0.35), rate: about(0.55, 0.05) }),
      next: 0,
      which: 0,
    },
    twigs: { at: [], reach: 9, until: 60, every: [7, 24], when: (n) => n.forest, sound: (s) => far("twig-1", s, { vol: 0.5, rate: about(0.95, 0.15) }), next: 0, which: 0 },
    // ── What people do with their hands ──
    mending: {
      at: [[-121, 3, -29]],
      reach: 10,
      until: 90,
      every: [9, 34],
      needs: 1,
      when: (n) => between(n.hour, 8, 12) + between(n.hour, 13, 17.5),
      sound: (s) => {
        // Three or four, he looks at it, and one more.
        const many = 3 + Math.floor(rand() * 2);
        const pace = 0.3 + 0.14 * rand();
        const rate = about(1, 0.1);
        for (let i = 0; i < many; i++) far(i % 2 ? "hammer-2" : "hammer-1", s, { vol: 0.5 * about(1, 0.15), rate: rate * about(1, 0.02), at: i * pace });
        if (rand() < 0.6) far("hammer-1", s, { vol: 0.42, rate, at: many * pace + 0.7 });
      },
      next: 0,
      which: 0,
    },
    boules: {
      at: [[58, 3, -74], [40, 24.3, -186]],
      reach: 8,
      until: 45,
      every: [6, 19],
      needs: 1,
      when: (n) => between(n.hour, 10, 21.5),
      sound: (s) => {
        // It lands in the gravel, rolls, and sometimes finds another one.
        const mine = { pan: s.pan, hz: s.hz, bus: "nature" as const };
        v.piece("near", pick(["thud-1", "thud-2", "thud-3"] as const), { ...mine, vol: 0.3 * s.vol, rate: about(1.7, 0.08) });
        v.piece("near", "drag", { ...mine, vol: 0.2 * s.vol, rate: 0.8, at: 0.05, rise: 0.03, dur: 0.7, type: "bandpass", hz: Math.min(s.hz, 1700), q: 0.8 });
        if (rand() < 0.5) v.piece("near", pick(["hand-metal-1", "hand-metal-2", "hand-metal-3"] as const), { ...mine, vol: 0.65 * s.vol, rate: about(1.45, 0.05), at: 0.5 + 0.25 * rand() });
      },
      next: 0,
      which: 0,
    },
    ball: {
      at: [[-25, 2.6, -42]],
      reach: 9,
      until: 60,
      every: [0.9, 2.6],
      needs: 2,
      when: (n) => between(n.hour, 10, 20.5),
      sound: (s) => {
        // Both hands under it; and, now and then, it is in the sand.
        v.piece("near", pick(["hand-stone-1", "hand-stone-2", "hand-stone-3"] as const), { vol: 0.5 * s.vol, rate: about(0.78, 0.06), pan: s.pan, hz: Math.min(s.hz, 1900), bus: "nature" });
        if (rand() < 0.12) v.piece("near", "thud-2", { vol: 0.35 * s.vol, rate: 1.5, pan: s.pan, hz: s.hz, at: 0.8, bus: "nature" });
      },
      next: 0,
      which: 0,
    },
    /** Two who have met, and have no more to say than that. */
    chat: {
      at: [],
      reach: 4.5,
      until: 14,
      every: [5, 16],
      needs: 2,
      when: (n) => between(n.hour, 7.5, 23.5),
      sound: (_, __, p) => {
        const at: V3 = [p[0], p[1] + 0.7, p[2]];
        const from = () => {
          const s = ear ? heardFrom(ear, at, 4.5) : { pan: 0, vol: 0, hz: 4000 };
          return { pan: s.pan, vol: 0.55 * s.vol, hz: Math.min(s.hz, 5200) };
        };
        const key = `${Math.round(p[0])},${Math.round(p[2])}`;
        let t = 0;
        const turns = 2 + Math.floor(rand() * 3);
        for (let i = 0; i < turns; i++) {
          const text = SMALL_TALK[Math.floor(rand() * SMALL_TALK.length)];
          const seconds = 0.6 + text.length * 0.052;
          people.say(`${i % 2 ? "b" : "a"}${key}`, text, seconds, from, { after: t, aside: true });
          t += seconds + 0.25 + 0.5 * rand();
        }
      },
      next: 0,
      which: 0,
    },
    doves: {
      at: [[24, 13, -106]],
      reach: 9,
      until: 60,
      every: [4, 15],
      when: (n) => between(n.hour, 5, 20) * (n.hour < 9 ? 1 : 0.55),
      sound: (s) => {
        // Hoo-HOO-hoo, hoo hoo: always the same five, all day.
        const k = about(1, 0.04);
        for (let i = 0; i < 2; i++) {
          const t = i * 1.75;
          v.call({
            steps: [
              { t: t, hz: 410 * k, vol: 0 },
              { t: t + 0.06, hz: 440 * k, vol: 0.7 },
              { t: t + 0.2, hz: 430 * k, vol: 0.5 },
              { t: t + 0.25, hz: 430 * k, vol: 0.02 },
              { t: t + 0.32, hz: 500 * k, vol: 1 },
              { t: t + 0.62, hz: 470 * k, vol: 0.8 },
              { t: t + 0.7, hz: 450 * k, vol: 0.02 },
              { t: t + 0.8, hz: 430 * k, vol: 0.6 },
              { t: t + 0.98, hz: 415 * k, vol: 0.4 },
              { t: t + 1.04, hz: 415 * k, vol: 0.02 },
              { t: t + 1.12, hz: 430 * k, vol: 0.5 },
              { t: t + 1.3, hz: 405 * k, vol: 0 },
            ],
            vol: 0.055 * s.vol,
            pan: s.pan,
          });
        }
      },
      next: 0,
      which: 0,
    },
    owl: { at: [[-190, 40, -200], [-262, 34, -176]], reach: 34, until: 260, every: [11, 34], when: (n) => between(n.hour, 21.5, 4.5), sound: (s) => far("owl-1", s, { vol: 0.75, rate: about(0.93, 0.03) }), next: 0, which: 0 },
    drips: {
      at: [[342, 6.5, -693], [347, 6.5, -690], [345, 6, -695], [-20, 21, -183]],
      reach: 6,
      until: 22,
      every: [0.4, 2.4],
      when: () => 1,
      sound: (s) => {
        v.cut(rand() < 0.5 ? "splash-1" : "splash-2", { vol: s.vol * about(0.9, 0.3), rate: about(1.25, 0.25), pan: s.pan, bus: "land" });
      },
      next: 0,
      which: 0,
    },
  };
  const list = Object.values(things);
  /** The tower: three strokes at six, at noon and at six again. */
  const TOWER: V3 = [85, 46, -212];
  let struck = -1;
  let lastHour = Number.NaN;

  const place = (l: Land, ...kinds: SpotKind[]): V3[] => l.spots.filter((s) => kinds.includes(s.k)).map((s) => [s.p[0], s.p[1] + 0.8, s.p[2]]);

  return {
    reset() {
      for (const t of list) t.next = 0;
      lastHour = Number.NaN;
    },
    know(l) {
      const all = l.spots;
      /** Those with so many others close by: nobody laughs at a table for one. */
      const among = (of: V3[], many: number): V3[] => {
        const round = of.filter((p) => of.filter((q) => Math.hypot(q[0] - p[0], q[1] - p[1], q[2] - p[2]) < 7).length >= many);
        // One of each table is enough.
        return round.filter((p, i) => !round.slice(0, i).some((q) => Math.hypot(q[0] - p[0], q[2] - p[2]) < 7));
      };
      const called = (what: RegExp, high = 0.8): V3[] => all.filter((s) => what.test(`${s.id} ${s.note ?? ""}`)).map((s) => [s.p[0], s.p[1] + high, s.p[2]]);
      const put = (t: Thing, at: V3[]): void => {
        if (at.length > 0) t.at = at.slice(0, 40);
      };
      put(things.chat, among(place(l, "talk"), 2));
      put(things.dishes, among(place(l, "eat"), 2));
      put(things.laugh, among(place(l, "eat", "talk", "dance", "play"), 3));
      put(things.shop, called(/shaping|hyvl/i));
      put(things.bakery, called(/bageri|bakery/i));
      put(things.washing, among(called(/tvätt|tvatt|washing|laundry/i, 1.8), 1));
      put(things.mending, called(/bygg|build|verkstad|moped|cykel|breakwater|generator/i));
      put(things.boules, among(called(/boule/i, 0.3), 1));
      put(things.ball, among(called(/volley/i, 1.6), 1));
      put(things.doves, called(/duvor|doves|pigeon/i, 1));
      put(things.door, place(l, "door"));
    },
    step(now, n) {
      ear = n;
      if (n.land < 0.05) return;
      for (const t of list) {
        if (t.next < now - 2) {
          // The first time, or after a sleep: they do not all begin at once.
          t.next = now + t.every[0] + rand() * (t.every[1] - t.every[0]);
          continue;
        }
        if (now < t.next) continue;
        t.next = now + t.every[0] + rand() * rand() * 1.6 * (t.every[1] - t.every[0]);
        if (rand() > t.when(n)) continue;
        let p: V3;
        if (t.at.length === 0) {
          // Somewhere near him, between the trees.
          const a = rand() * Math.PI * 2;
          const d = 7 + 20 * rand();
          p = [n.man[0] + Math.sin(a) * d, n.man[1] + 1, n.man[2] + Math.cos(a) * d];
        } else {
          // One of its places near enough to be heard: the one after the last, so it moves about.
          let k = -1;
          for (let i = 1; i <= t.at.length; i++) {
            const j = (t.which + i) % t.at.length;
            const q = t.at[j];
            if (Math.hypot(q[0] - n.ear[0], q[1] - n.ear[1], q[2] - n.ear[2]) < t.until) {
              k = j;
              break;
            }
          }
          if (k < 0) continue;
          t.which = k;
          p = t.at[k];
        }
        const s = heardFrom(n, p, t.reach);
        const seat: Seat = { away: s.away, pan: s.pan, vol: s.vol, hz: s.hz };
        // Under this the sea covers it anywhere, and it would only hold a voice.
        if (seat.vol < 0.05) continue;
        if (t.needs) {
          const there = many(p);
          if (there === null ? seat.away < 25 : there < t.needs) continue;
        }
        if (hidden(n, p)) {
          seat.vol *= 0.55;
          seat.hz = Math.min(seat.hz, 1500);
        }
        t.sound(seat, seat.away < 12, p);
      }
      wake(now, n);
      // ── The hours ──
      if (Number.isFinite(lastHour)) {
        for (const h of [6, 12, 18]) {
          if (lastHour < h && n.hour >= h && n.hour - lastHour < 0.5 && struck !== h) {
            struck = h;
            const s = heardFrom(n, TOWER, 85);
            const seat: Seat = { away: s.away, pan: s.pan, vol: s.vol, hz: Math.max(1800, s.hz) };
            if (seat.vol > 0.02) for (let i = 0; i < 3; i++) luck.ring(seat, true, 0.75, i * 2.3);
          }
        }
      }
      lastHour = n.hour;
    },
  };
}
