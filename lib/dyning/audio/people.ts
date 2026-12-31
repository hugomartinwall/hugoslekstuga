/**
 * People, by ear. Nobody here says a word one could write down: a voice is
 * a string of soft syllables with the length and the tune of a sentence,
 * the way one hears a neighbour through a hedge. Each has a pitch and a
 * pace of their own, always the same for the same name.
 *
 * A crowd is made of real ones: hands, a cheer, somebody laughing.
 */
import type { Seat } from "./ashore";
import type { CutName } from "./cuts";
import type { Bus, Voices } from "./voices";

export type VoiceKind =
  /** "Hej!", over the street. */
  | "hey"
  /** Seen something. */
  | "oh"
  /** Agreed. */
  | "mm"
  | "laugh"
  /** One pair of hands, twice or three times. */
  | "clap"
  /** Many of them. */
  | "applause"
  | "cheer";

const SYLLABLES = ["ma", "na", "da", "jo", "he", "va", "la", "bo", "sa", "ri", "mo", "ne"] as const;
const LONG = ["ja", "oh", "mm", "hej"] as const;
type VoiceCut = CutName<"voices">;

/** A number out of a name: the same name, the same voice. */
export function hashed(name: string): number {
  let h = 2166136261;
  for (let i = 0; i < name.length; i++) h = Math.imul(h ^ name.charCodeAt(i), 16777619);
  return (h >>> 0) / 4294967296;
}

/** Those one meets again and again sound like who they are: a light voice or a deep one, how high, how fast. The rest are as their names fall. */
const KNOWN: readonly (readonly [part: string, light: boolean, base: number, pace: number])[] = [
  ["pelle", true, 1.34, 1.16],
  ["gun", true, 0.84, 0.86],
  ["barbro", true, 0.9, 0.96],
  ["siv", true, 1, 1.02],
  ["lena", true, 0.99, 1.06],
  ["lind", true, 1.07, 0.94],
  ["maja", true, 1.04, 1.08],
  ["rut", true, 0.92, 0.9],
  ["göran", false, 0.98, 1.04],
  ["sven", false, 1.04, 0.92],
  ["fyr", false, 0.84, 0.84],
  ["dennis", false, 1.12, 1.1],
  ["olle", false, 0.9, 0.98],
  ["blom", false, 0.8, 0.86],
  ["anders", false, 0.93, 0.92],
  ["björn", false, 0.82, 0.88],
];

export function voiceOf(who: string): { light: boolean; base: number; pace: number } {
  const name = who.toLowerCase();
  const known = KNOWN.find(([part]) => name.includes(part));
  if (known) return { light: known[1], base: known[2], pace: known[3] };
  const own = hashed(who);
  // Deep to light, and never two alike.
  return { light: own > 0.5, base: (own > 0.5 ? 0.86 : 0.84) + 0.32 * ((own * 7.13) % 1), pace: 0.88 + 0.26 * ((own * 13.7) % 1) };
}

export type Speech = { at: number; cut: VoiceCut; rate: number; vol: number };

/**
 * A sentence as it would be sung: one syllable for each the text has, high
 * at the start and sinking, the second of each pair lifted a little (that
 * is how one tells a Swede), up at the end if it asks something.
 */
export function speech(who: string, text: string, seconds: number, rand: () => number): Speech[] {
  const { light, base, pace } = voiceOf(who);
  const out: Speech[] = [];
  const parts = text.split(/(?<=[.!?…,;:])\s+/).filter((s) => /\p{L}|\d/u.test(s));
  let t = 0.05;
  let last = "";
  for (const part of parts) {
    const words = part.match(/[\p{L}\d]+/gu) ?? [];
    const beats: { stress: boolean; end: boolean }[] = [];
    words.forEach((w, i) => {
      const n = Math.max(1, Math.min(4, (w.match(/[aeiouyåäö]+/gi) ?? [""]).length));
      for (let k = 0; k < n; k++) beats.push({ stress: k === 0 && (w.length > 3 || i === words.length - 1), end: k === n - 1 && i === words.length - 1 });
    });
    const asks = part.trim().endsWith("?");
    const calls = part.trim().endsWith("!");
    beats.forEach((b, i) => {
      const u = beats.length > 1 ? i / (beats.length - 1) : 1;
      let name: string;
      if (b.end && rand() < 0.6) name = LONG[Math.floor(rand() * 3)];
      else {
        name = SYLLABLES[Math.floor(rand() * SYLLABLES.length)];
        if (name === last) name = SYLLABLES[(SYLLABLES.indexOf(name as (typeof SYLLABLES)[number]) + 5) % SYLLABLES.length];
      }
      last = name;
      const sinks = 1.1 - 0.2 * u;
      const lilt = i % 2 ? 1.05 : 0.985;
      const turn = b.end ? (asks ? 1.17 : calls ? 1.05 : 0.9) : 1;
      const rate = base * sinks * lilt * turn * (b.stress ? 1.045 : 1) * (0.985 + 0.03 * rand());
      out.push({ at: t, cut: `${light ? "high" : "low"}-${name}` as VoiceCut, rate, vol: (b.stress ? 1 : 0.68) * (1 - 0.25 * u) * (calls ? 1.2 : 1) });
      t += (b.end ? 0.26 : b.stress ? 0.175 : 0.135) / pace;
    });
    t += 0.24 / pace;
  }
  // Said in the time there is, or sooner. Nobody drawls to fill it.
  const room = Math.max(0.5, seconds * 0.92);
  if (t > room) {
    const k = room / t;
    for (const s of out) s.at *= k;
  }
  return out;
}

export type People = {
  /**
   * Somebody says it, from there, in about so long. `after` so many seconds, if they have to come to the door first.
   * `aside`: not to him. Those break off when somebody turns to him.
   */
  say(who: string, text: string, seconds: number, from: Where, how?: { after?: number; aside?: boolean }): void;
  /** A sound that is not a sentence. */
  make(kind: VoiceKind, who: string, from: Where): void;
  /** `many` people who saw it: 0 nobody, 1 a full beach. */
  crowd(many: number, from: Where): void;
  /** Lay what is due in the next moment. */
  step(now: number): void;
};
/** Where somebody is, asked again for each syllable: he walks on while they talk. */
export type Where = () => Pick<Seat, "pan" | "vol" | "hz">;

export function createPeople(v: Voices, rand: () => number, bus: Bus = "land"): People {
  let now = 0;
  let queue: { at: number; s: Speech; from: Where; who: string }[] = [];

  function make(kind: VoiceKind, who: string, from: Where): void {
    const { pan, vol, hz } = from();
    const own = hashed(who);
    const { light, base } = voiceOf(who);
    const sex = light ? "high" : "low";
    const rate = 1.03 * base;
    const one = (name: string, o: { at?: number; rate?: number; vol?: number } = {}) =>
      v.piece("voices", `${sex}-${name}` as VoiceCut, { vol: vol * 0.95 * (o.vol ?? 1), rate: rate * (o.rate ?? 1), pan, hz, at: o.at, bus });
    switch (kind) {
      case "hey":
        one("hej", { rate: 1.12, vol: 1.2 });
        return;
      case "oh":
        one("oh", { rate: 1.1 });
        return;
      case "mm":
        one("mm");
        return;
      case "laugh":
        if (!v.piece("far", "laugh-1", { vol: vol * 0.8, rate: 0.94 + 0.2 * ((own * 3.1) % 1), pan, hz, bus })) for (let i = 0; i < 4; i++) one("he", { at: i * 0.17, rate: 1.15 - 0.06 * i, vol: 1 - 0.18 * i });
        return;
      case "clap":
        for (let i = 0; i < 3; i++) v.piece("far", `clap-${1 + Math.floor(rand() * 3)}` as CutName<"far">, { vol: vol * (0.8 - 0.1 * i), rate: 0.95 + 0.1 * rand(), pan, hz, at: i * (0.27 + 0.02 * rand()), bus });
        return;
      case "applause":
        v.piece("far", "applause-1", { vol, rate: 0.97 + 0.06 * rand(), pan: pan * 0.6, hz, bus });
        return;
      case "cheer":
        v.piece("far", rand() < 0.5 ? "cheer-1" : "cheer-2", { vol, rate: 0.96 + 0.08 * rand(), pan: pan * 0.6, hz, bus });
        return;
    }
  }

  return {
    make,
    say(who, text, seconds, from, { after = 0, aside = false } = {}) {
      // One thing at a time from one and the same mouth, and one at a time to him.
      queue = queue.filter((q) => q.at < now + 0.05 || (aside && q.who !== who));
      for (const s of speech(who, text, seconds, rand)) queue.push({ at: now + after + s.at, s, from, who });
      queue.sort((a, b) => a.at - b.at);
    },
    crowd(many, from) {
      if (many <= 0.02) return;
      const { pan, vol, hz } = from();
      const loud = vol * (0.35 + 0.75 * many);
      if (many > 0.25) v.piece("far", rand() < 0.5 ? "cheer-1" : "cheer-2", { vol: loud, rate: 0.96 + 0.08 * rand(), pan: pan * 0.6, hz, bus });
      if (many > 0.5) v.piece("far", "applause-1", { vol: loud * 0.8, rate: 1, pan: -pan * 0.4, hz, at: 0.25, bus });
      const hands = Math.min(7, Math.round(2 + 6 * many));
      for (let i = 0; i < hands; i++) v.piece("far", `clap-${1 + (i % 3)}` as CutName<"far">, { vol: loud * (0.3 + 0.4 * rand()), rate: 0.88 + 0.24 * rand(), pan: Math.max(-1, Math.min(1, pan + (rand() - 0.5) * 0.8)), hz, at: 0.15 + 1.1 * rand(), bus });
    },
    step(t) {
      now = t;
      while (queue.length > 0 && queue[0].at < now + 0.12) {
        const q = queue.shift();
        if (!q) break;
        // Too late to be said: the tab was asleep.
        if (q.at < now - 0.3) continue;
        const { pan, vol, hz } = q.from();
        v.piece("voices", q.s.cut, { vol: vol * q.s.vol, rate: q.s.rate, pan, hz, at: Math.max(0, q.at - now), bus });
      }
    },
  };
}
