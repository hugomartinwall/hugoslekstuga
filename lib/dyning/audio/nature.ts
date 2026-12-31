/**
 * Who else is here: birds by day, frogs by night.
 *
 * A bird is somebody. It has a tree, a song and its own idea of how often
 * to sing it: the same few notes from the same place, five or six times
 * over, then a long quiet, while another takes it up along the shore. That
 * is what makes a morning; the same calls thrown about at random are a
 * jungle in a lift.
 *
 * Where a real one would hold a note, it holds one of the game's five
 * (scale.ts); where it would only chirp, it is left as wild as it is.
 *
 * Those are the understudies. When the recordings have come (recordings.ts)
 * the valley sings by itself in a loop, and what is left to do here is to
 * let a real one be heard near by now and then: a bird, a gull over the
 * reef, a frog. And small water, which is never the same twice either: a
 * drop against the hull, a bubble going up past his head.
 */
import { five, hz } from "./scale";
import type { Hearing } from "./hear";
import type { ShotName } from "./recordings";
import type { Voices } from "./voices";

export type Step = { t: number; hz: number; vol: number };

/** Whistles: two to four long clear notes that slide into each other, the thrush at the edge of the trees. */
export function thrush(rand: () => number): Step[] {
  const out: Step[] = [];
  let t = 0;
  let n = 5 + Math.floor(rand() * 4);
  const notes = 2 + Math.floor(rand() * 3);
  for (let i = 0; i < notes; i++) {
    const f = hz(five(n, 74));
    const long = 0.12 + 0.2 * rand();
    // Into the note from under it or over it, and off it the same way: a whistle is never a switch.
    const lean = rand() < 0.6 ? 0.9 : 1.08;
    out.push({ t, hz: f * lean, vol: 0 }, { t: t + 0.028, hz: f * (1 + lean) * 0.5, vol: 0.75 }, { t: t + 0.05, hz: f, vol: 1 });
    // The long ones shake a little.
    if (long > 0.22) for (let q = 1; q < 5; q++) out.push({ t: t + 0.05 + (long - 0.09) * (q / 5), hz: f * (q % 2 ? 1.012 : 0.99), vol: q % 2 ? 0.8 : 1 });
    out.push({ t: t + long - 0.035, hz: f * 1.003, vol: 0.85 }, { t: t + long, hz: f * (rand() < 0.5 ? 0.94 : 1.05), vol: 0 });
    t += long + 0.045 + 0.06 * rand();
    n += [-3, -2, -1, 1, 2, 3][Math.floor(rand() * 6)];
    n = Math.max(4, Math.min(10, n));
  }
  return out;
}

/** A trill: a small bird saying one thing very fast, and then another. */
export function warbler(rand: () => number): Step[] {
  const out: Step[] = [];
  let t = 0;
  let f = 3300 + 1500 * rand();
  for (let part = 0; part < 2; part++) {
    const drop = 0.7 + 0.22 * rand();
    const chirps = 4 + Math.floor(rand() * 7);
    const gap = 0.05 + 0.045 * rand();
    for (let i = 0; i < chirps; i++) {
      const loud = 0.55 + 0.45 * Math.sin((Math.PI * (i + 1)) / (chirps + 1));
      out.push({ t, hz: f, vol: 0 }, { t: t + gap * 0.2, hz: f * 0.98, vol: loud }, { t: t + gap * 0.62, hz: f * drop, vol: 0 });
      t += gap;
    }
    f *= rand() < 0.5 ? 1.22 : 0.82;
    t += 0.03;
  }
  return out;
}

/** "Kis-ka-dee": three loud notes everybody knows who has woken up under palm trees. */
export function kiskadee(rand: () => number): Step[] {
  const f = hz(98 + (rand() < 0.5 ? 0 : 2)) * 0.995;
  const note = (t: number, long: number, up: number, down: number, vol: number): Step[] => [
    { t, hz: f * 0.72, vol: 0 },
    { t: t + long * 0.3, hz: f * up, vol },
    { t: t + long * 0.65, hz: f * up * 0.97, vol: vol * 0.9 },
    { t: t + long, hz: f * down, vol: 0 },
  ];
  return [...note(0, 0.15, 1.02, 0.72, 0.9), ...note(0.2, 0.09, 0.9, 0.74, 0.6), ...note(0.33, 0.3, 1.16, 0.66, 1)];
}

/** A dove, low and round: one short, one long, one short. */
export function dove(rand: () => number): Step[] {
  const f = hz(rand() < 0.5 ? 69 : 71);
  const out: Step[] = [];
  let t = 0;
  for (const [long, loud, gap] of [
    [0.2, 0.7, 0.1],
    [0.55, 1, 0.14],
    [0.26, 0.6, 0.1],
  ]) {
    out.push({ t, hz: f * 0.94, vol: 0 }, { t: t + 0.06, hz: f * 1.01, vol: loud }, { t: t + long * 0.7, hz: f, vol: loud * 0.85 }, { t: t + long, hz: f * 0.95, vol: 0 });
    t += long + gap;
  }
  return out;
}

/** A tern far out: rough falling cries. */
export function tern(rand: () => number): Step[] {
  const out: Step[] = [];
  const f = 1150 + 250 * rand();
  const cries = 1 + Math.floor(rand() * 3);
  let t = 0;
  for (let i = 0; i < cries; i++) {
    const k = 1 - 0.05 * i;
    out.push({ t, hz: f * 0.85 * k, vol: 0 }, { t: t + 0.03, hz: f * 1.2 * k, vol: 0.9 }, { t: t + 0.1, hz: f * 1.12 * k, vol: 1 }, { t: t + 0.26, hz: f * 0.72 * k, vol: 0 });
    t += 0.36 + 0.12 * rand();
  }
  return out;
}

/** The coquí: a short low note, then up. The sound of a night on an island like this one. */
export function coqui(at: number): Step[] {
  const co = hz(86 + at);
  const kee = hz(93 + at);
  return [
    { t: 0, hz: co, vol: 0 },
    { t: 0.018, hz: co, vol: 0.7 },
    { t: 0.085, hz: co * 1.004, vol: 0.7 },
    { t: 0.105, hz: co, vol: 0 },
    { t: 0.17, hz: kee, vol: 0 },
    { t: 0.2, hz: kee * 1.03, vol: 0.8 },
    { t: 0.36, hz: kee * 1.29, vol: 1 },
    { t: 0.4, hz: kee * 1.31, vol: 0 },
  ];
}

export type Nature = {
  /** Let whoever is due now begin. `sky`: how much of it there is over him, 0..1; a gull is not heard in a shop as it is on the quay. */
  step(now: number, h: Hearing, v: Voices, sky?: number): void;
  reset(): void;
};

/** One who sings. */
type Bird = {
  song: Step[];
  /** Seconds between two songs, how many in a row, and how long it is quiet after that. */
  every: number;
  bout: number;
  rest: number;
  /** Where it sits, to the side of where the land is, and how loud it is from there. */
  off: number;
  vol: number;
  /** How early it is up: the more, the more it keeps to the dawn. */
  keen: number;
  next: number;
  left: number;
  type?: OscillatorType;
};

export function createNature(rand: () => number): Nature {
  // The two thrushes know each other: the second has the first one's song, a step or two away.
  const birds: Bird[] = [
    { song: thrush(rand), every: 4.6, bout: 5, rest: 13, off: -0.35, vol: 0.11, keen: 0.5, next: 0, left: 0 },
    { song: thrush(rand), every: 5.3, bout: 4, rest: 17, off: 0.6, vol: 0.055, keen: 0.7, next: 0, left: 0 },
    { song: warbler(rand), every: 3.9, bout: 6, rest: 16, off: 0.3, vol: 0.065, keen: 0.4, next: 0, left: 0 },
    { song: kiskadee(rand), every: 2.7, bout: 3, rest: 27, off: -0.7, vol: 0.05, keen: 0.2, next: 0, left: 0, type: "triangle" },
    { song: dove(rand), every: 3.4, bout: 3, rest: 23, off: 0.1, vol: 0.075, keen: 0, next: 0, left: 0 },
    { song: warbler(rand), every: 6.5, bout: 3, rest: 21, off: -0.15, vol: 0.03, keen: 0.6, next: 0, left: 0 },
  ];
  /** Two frogs, each with its own spot, pitch and pace. */
  const frogs = [
    { next: 0, every: 2.3, at: 0, off: -0.35, vol: 0.06 },
    { next: 0, every: 3.1, at: 2, off: 0.5, vol: 0.04 },
  ];
  let nextGull = 0;
  let nextBird = 0;
  let nextDrop = 0;
  let nextBubble = 0;
  const GULLS: readonly ShotName[] = ["gull-4", "gull-1", "gull-4", "gull-2", "gull-3"];
  const BIRDS: readonly ShotName[] = ["bird-1", "bird-2", "bird-3"];
  const DROPS: readonly ShotName[] = ["splash-1", "splash-2"];
  const BUBBLES: readonly ShotName[] = ["bubbles-1", "bubbles-2", "bubbles-3"];
  /** One of these, but not the one there was last time. Each kind remembers its own: with a drop of water between them a gull said the same thing twice. */
  const last = new Map<readonly ShotName[], ShotName>();
  const one = (of: readonly ShotName[]): ShotName => {
    const n = Math.floor(rand() * of.length) % of.length;
    const shot = of[n] === last.get(of) ? of[(n + 1) % of.length] : of[n];
    last.set(of, shot);
    return shot;
  };
  const seat = (pan: number): number => Math.max(-0.95, Math.min(0.95, pan));

  return {
    reset() {
      nextGull = nextBird = nextDrop = nextBubble = 0;
      for (const b of birds) b.next = b.left = 0;
      for (const f of frogs) f.next = 0;
    },
    step(now, h, v, sky = 1) {
      const real = v.has("calls");
      const valley = v.has("day");
      // ── Small water ──
      if (real && now >= nextDrop) {
        if (h.lap > 0.15) v.cut(one(DROPS), { vol: (0.4 + 0.8 * rand()) * Math.min(1, h.lap * 1.3), rate: 0.7 + 0.5 * rand(), pan: seat(rand() * 1.6 - 0.8), bus: "outside" });
        nextDrop = now + 0.25 + 1.3 * rand() * rand();
      }
      if (real && h.under > 0.5 && now >= nextBubble) {
        v.cut(one(BUBBLES), { vol: 0.5 + 0.5 * rand(), rate: 0.8 + 0.3 * rand(), pan: seat(rand() * 1.4 - 0.7), bus: "deep" });
        nextBubble = now + 0.7 + 1.1 * rand();
      }
      // ── The birds ──
      if (valley && now >= nextBird) {
        if (nextBird > 0 && h.birds > 0.1) v.cut(one(BIRDS), { vol: Math.min(1.2, h.birds) * (0.45 + 0.65 * rand()), rate: 0.97 + 0.06 * rand(), pan: seat(h.landPan * 0.7 + 1.1 * (rand() - 0.5)), bus: "nature" });
        nextBird = now + 6 + 13 * rand();
      }
      if (!valley) for (const [i, b] of birds.entries()) {
        // The first time, or after a sleep: nobody has been saving it up, and they do not all begin at once.
        if (b.next < now - 1) {
          b.next = now + 0.5 + 3.4 * i * (0.6 + 0.6 * rand());
          b.left = b.bout;
        }
        if (now < b.next) continue;
        // At noon only some of them can be bothered.
        const loud = Math.min(1, h.birds) - b.keen * Math.max(0, 1 - h.birds);
        if (loud > 0.05) {
          const lag = rand() * 0.04;
          // No valley (a phone with enough to do), but the three birds near by are there: they do it.
          if (real) {
            if (i < 3) v.cut(BIRDS[i], { vol: loud * (0.5 + 0.4 * rand()), rate: 0.97 + 0.06 * rand(), pan: seat(h.landPan * 0.7 + b.off), at: lag, bus: "nature" });
          } else v.call({ steps: b.song, vol: b.vol * loud * (0.8 + 0.2 * rand()), pan: seat(h.landPan * 0.7 + b.off), at: lag, type: b.type });
        }
        b.left--;
        const slow = 1 / Math.max(0.45, Math.min(1.25, h.birds));
        if (b.left > 0) b.next = now + b.every * slow * (0.85 + 0.3 * rand());
        else {
          b.left = Math.max(1, b.bout + Math.floor(rand() * 3) - 1);
          b.next = now + b.rest * slow * (0.6 + 0.8 * rand());
        }
      }
      if (nextGull < now - 1) nextGull = now + 3 + 5 * rand();
      if (now >= nextGull) {
        nextGull = now + 7 + 14 * rand();
        // They work the reef: they are heard out at sea too, but not at night.
        if (h.night < 0.5) {
          const away = rand();
          const pan = seat(rand() * 1.7 - 0.85);
          const real = v.cut(one(GULLS), { vol: (0.95 - 0.6 * away) * sky, hz: 7000 - 4800 * away, rate: 0.95 + 0.1 * rand(), pan, bus: "nature" });
          if (!real) v.call({ steps: tern(rand), vol: 0.03 * (0.4 + 0.6 * rand()) * sky, pan, type: "sawtooth" });
        }
      }
      for (const f of frogs) {
        if (f.next < now - 1) f.next = now + rand() * f.every;
        if (now < f.next) continue;
        const loud = Math.min(1, h.frogs);
        // There is no recording of this one, and no night here without it. The real frogs sit on the other side and answer.
        if (loud > 0.08) {
          if (real && rand() < 0.35) v.cut(f.at === 0 ? "frog-1" : "frog-2", { vol: loud * (0.6 + 0.5 * rand()), rate: 0.94 + 0.12 * rand(), pan: seat(h.landPan * 0.6 - f.off), bus: "nature" });
          else v.call({ steps: coqui(f.at), vol: f.vol * (real ? 0.7 : 1) * loud, pan: seat(h.landPan * 0.6 + f.off) });
        }
        f.next = now + f.every * (0.92 + 0.16 * rand()) * (rand() < 0.12 ? 2.4 : 1);
      }
    },
  };
}
