/**
 * What there is to do on land, and what comes of it: coins, routes, the
 * shop, the rack at home, the hammock, bells and radios, people who say
 * something. It is asked twice a step: before his legs take theirs, what
 * the action key does where he stands (`hands`), and after it, what he ran
 * into (`after`).
 */
import { boardOf } from "../../content/boards";
import { AWAY, CHATS, HOME_AT, KEEPER, KNOCKS, personOf, SHORT, SOLD, SOLD_LAST, topicOf, TOPICS } from "../../content/feed";
import { NAMED } from "../../content/people";
import { garmentOf, kr, needed, PAY, routePay, STOKE, whole } from "../../content/shop";
import { PLACES } from "../../content/places";
import type { Route, Spot } from "../../land/format";
import type { BoardId, HudState, Look, Medal, RideEvent, V3, Ware } from "../../types";
import type { Roam } from "../roam";
import { createCoins, type Coins } from "./coins";
import { makeTouch, type Solid } from "./contract";
import { createHere, type Offer, type PromptKey } from "./here";
import type { Purse } from "./purse";
import { createRuns, type GhostBook, type Runs } from "./runs";

export const ISLAND = {
  /** What can be used is looked for so often, s, and this far round him, m. */
  every: 1 / 30,
  round: 4,
  /** A ware: so near, m, and no further off his nose than this, radians. */
  wareReach: 1.3,
  wareWide: Math.PI / 3,
  /** And with no wall between: seen from over his feet, m, to so far before it, m. What it hangs on is no wall. */
  wareEyes: 1.5,
  wareBefore: 0.4,
  /** What he has just paid for, or just given back, the key leaves alone for so long, s: two presses in a hurry are one. When somebody has just answered him it does nothing at all. */
  rests: 1,
  /** And nothing is for sale where he stands until they are done, and so long after, s: what else they have to say comes then. Or until he has gone a step, m. */
  breath: 0.3,
  step: 0.6,
  /** Racks this near his hammock are his own, m. */
  yard: 16,
  /** He sleeps until this hour: the evening when he lies down by day, the morning when he does not. */
  morning: 0.268,
  evening: 0.742,
  /** So long after the last move of a chain it is still told, s. */
  flowFor: 1.8,
  /** From one name of a place to the next, s. */
  names: 5,
  /** Set down somewhere, he has to go so far, m, before he is asked to have his picture taken. */
  arrived: 3,
} as const;

export type Racked = { id: BoardId; p: V3; yaw: number };

export type IslandWorld = {
  solid: Solid;
  purse: Purse;
  roam: Roam;
  ghosts: GhostBook;
  /** Which of his boards he has left in which rack at home, one after the other. */
  racks: { read(): readonly (BoardId | null)[]; write(stand: readonly (BoardId | null)[]): void };
  /** How many people see him now. */
  seen(): number;
  /** Is there anybody at this spot to talk to? */
  somebody(spot: string): boolean;
  /** The hour, 0..1. */
  day(): number;
  /** He has been here. True the first time. */
  greeted(id: string): boolean;
  /** Has he been here before? */
  known(id: string): boolean;
  /** Is there room for the name of a place just now? `comes`: he has just come here, and then there is, if it is light and he stays. */
  room(comes: boolean): boolean;
  /** Something a hint was about has been done. */
  learn(key: string): void;
  /** This is the board he rides from now on. */
  board(id: BoardId): void;
  /** He has slept until the morning. */
  sunrise(): void;
  /** What else there is for the action key where he stands: what is no spot of the land and has a life of its own. */
  more(p: V3): readonly Offer[];
  /** What somebody says when he is spoken to, when he has something on his mind. Null: what he always says. */
  answer(spot: string, who: string): string | null;
};

export type Island = {
  readonly coins: Coins;
  readonly runs: Runs;
  readonly ware: Ware | null;
  /** What he has on this moment, with what he is trying on. */
  readonly outfit: Look;
  readonly racked: readonly Racked[];
  readonly prompt: HudState["prompt"];
  /** What the prompt is about: where it is. */
  readonly at: V3 | null;
  readonly flow: number;
  /** The hour he has just slept to. Whoever reads it sets it back to null. */
  slept: number | null;
  /** Before his legs take their step: true when the action key was used for something here. */
  hands(act: boolean, dt: number, out: RideEvent[]): boolean;
  /** After it: `from` is where this step's events begin. */
  after(from: number, dt: number, out: RideEvent[]): void;
  /** He was carried away. */
  gone(out: RideEvent[]): void;
  /** He is on his board, from off the land. */
  afloat(out: RideEvent[]): void;
  /** He stands at the flag of this route again, to run it once more. */
  back(r: Route, out: RideEvent[]): void;
  /** He has been set down here, out of the dark: out of his own door, or by the map. What it is called he is told in a moment (`then`, s), whether he has been here or not. */
  arrived(p: V3, then: number): void;
  /** That moment is not over: it is the first thing he is told here. */
  readonly arrives: boolean;
  /** What he owns or has on was changed from somewhere else. */
  changed(): void;
  /** What is his is read again: he may have been to the shop in another tab. */
  meet(): void;
  /** What lies about is there again. */
  morning(): void;
  /** Every step, wherever he is, and after everybody else: who has answered him in it, and what has to be found out about the island, a little at a time. */
  idle(out: readonly RideEvent[]): void;
};

/** A spot he can do something at. */
const USED: Readonly<Partial<Record<Spot["k"], { reach: number; wide: number }>>> = {
  board: { reach: ISLAND.wareReach, wide: ISLAND.wareWide },
  wear: { reach: ISLAND.wareReach, wide: ISLAND.wareWide },
  sell: { reach: 1.9, wide: 1.2 },
  talk: { reach: 2.1, wide: 1.2 },
  bell: { reach: 1.5, wide: 1.5 },
  sign: { reach: 2, wide: 0.9 },
  radio: { reach: 1.6, wide: 1.2 },
  hammock: { reach: 1.7, wide: 2.4 },
  // Anywhere on it will do: it is the view that is the thing.
  photo: { reach: 1.4, wide: Math.PI },
  door: { reach: 1.4, wide: 0.9 },
};
const KEY_OF: Readonly<Partial<Record<Spot["k"], PromptKey>>> = {
  sell: "talk", talk: "talk", bell: "ring", sign: "read", radio: "radio", hammock: "sleep", photo: "photo", door: "knock",
};

/** The racks that stand at his own place (it is written on them, or they are the nearest to his hammock), and the others. */
export function homeRacks(spots: readonly Spot[]): { home: Spot[]; others: Spot[]; /** His hammock. */ bed: Spot | null } {
  const racks = spots.filter((s) => s.k === "rack");
  const bed = spots.filter((s) => s.k === "hammock").sort((a, b) => Math.hypot(a.p[0] - HOME_AT[0], a.p[2] - HOME_AT[1]) - Math.hypot(b.p[0] - HOME_AT[0], b.p[2] - HOME_AT[1]))[0];
  const [x, z] = bed && Math.hypot(bed.p[0] - HOME_AT[0], bed.p[2] - HOME_AT[1]) < 40 ? [bed.p[0], bed.p[2]] : HOME_AT;
  const marked = racks.filter((s) => s.note === "hemma");
  const home = marked.length > 0 ? marked : racks.filter((s) => Math.hypot(s.p[0] - x, s.p[2] - z) < ISLAND.yard);
  return { home, others: racks.filter((s) => !home.includes(s)), bed: bed ?? null };
}

/**
 * Who is spoken to at a place: whose name is written there, or who has his place there (content/people.ts); behind a
 * counter with nothing written on it, whoever stands beside it. "" is somebody.
 */
export function whose(s: Spot, spots: readonly Spot[]): string {
  const his = NAMED.find((n) => n.talks.test(s.id))?.who;
  const name = personOf(s.note) ?? (his !== undefined && his in CHATS ? his : null);
  if (name || s.k !== "sell" || s.note) return name ?? "";
  return personOf(spots.find((q) => q.k === "talk" && Math.hypot(q.p[0] - s.p[0], q.p[1] - s.p[1], q.p[2] - s.p[2]) < 2.5)?.note) ?? "";
}

type Called = { readonly id: string; readonly name: string; readonly x: number; readonly z: number; readonly r: number };
const NOBODY: readonly Offer[] = [];
const READS = (text: string): number => Math.max(2.4, Math.min(7, 1.2 + text.length * 0.052));

export function createIsland(w: IslandWorld): Island {
  const { solid, purse, roam } = w;
  const { land } = solid;
  const coins = createCoins(solid);
  const runs = createRuns(solid, w.ghosts, coins.lay);
  const here = createHere();
  const used = land.spots.filter((s) => USED[s.k] && (s.k !== "board" || boardOf(s.note as BoardId).id === s.note) && (s.k !== "wear" || garmentOf(s.note ?? "")));
  const { home, others } = homeRacks(land.spots);
  /** What places are called: the land's own names, and those of the islets, which have only the sea's. */
  const names: Called[] = [...land.named, ...PLACES.filter((s) => !land.named.some((n) => n.id === s.id))];

  let tell: RideEvent[] = [];
  let ware: Ware | null = null;
  let look = 0;
  let outfit = purse.life.wears;
  let tries: string | null = null;
  let worn = purse.life.wears;
  let racked: Racked[] = [];
  let slept: number | null = null;
  let sinceCoin = 99;
  let coinRun = 0;
  let flow = 0;
  let sinceFlow = 99;
  let greet = 0;
  let nights = 0;
  /** What the key leaves alone, and until when (`clock`). */
  const rests = { what: "", until: 0 };
  /** What the key was used for in this step. Null: it was not. */
  let asked: "ware" | "other" | null = null;
  /** Who speaks to him because he has used it, and where he stood: until when it does nothing, and until when nothing is for sale there (`clock`). */
  const heard = { who: "", key: 0, until: 0, x: 0, z: 0 };
  /** Where he was set down, until he has gone a few steps from it. */
  let step0: V3 | null = null;
  const inside = new Set<string>();
  /** He has been set down here and not told yet where. */
  let arrives = false;
  /** Whose turn it is to say what: nobody says the same thing twice in a row. */
  const turns = new Map<string, number>();

  // ---------------------------------------------------------------- his boards at home

  /** Which of them stands in which rack: to begin with as he has left them. */
  const left = w.racks.read();
  const stands: (BoardId | null)[] = home.map((_, i) => left[i] ?? null);
  /** And what of that is written down, or is so without anybody having moved one. */
  let noted = "";
  /** And in which of them the one he rides stands, when he has whistled it home. -1: in none. */
  function own(): number {
    const { plank } = roam;
    return plank.at === "rack" ? home.findIndex((s) => Math.hypot(s.p[0] - plank.p[0], s.p[2] - plank.p[2]) < 0.3) : -1;
  }

  /** `looks`: he has not moved any of them. */
  function fill(looks = false): void {
    const mine = purse.life.boards.filter((id) => id !== roam.plank.id);
    stands.forEach((id, i) => {
      if (id && !mine.includes(id)) stands[i] = null;
    });
    // One that comes home takes the first place there is: where the one he has taken instead stood. The others stay where they are.
    const his = own();
    for (const id of mine) {
      const i = stands.includes(id) ? -1 : stands.findIndex((s, k) => s === null && k !== his);
      if (i >= 0) stands[i] = id;
    }
    racked = stands.flatMap((id, i) => (id ? [{ id, p: [...home[i].p], yaw: home[i].yaw }] : []));
    // A board that is sent for turns up where nothing else stands.
    const free = home[stands.indexOf(null)];
    roam.racks = free ? [...others, free] : others;
    // Written down when he has moved one of them, and not for having been looked at.
    const now = stands.join();
    if (!looks && now !== noted) w.racks.write(stands);
    noted = now;
  }

  /**
   * The game may be open twice, and he may have been to the shop in the other one. So what is his is read again just
   * before anything is sold to him: he does not pay for it twice, nor with money he has spent there.
   */
  function meet(): void {
    purse.meet();
    fill(true);
  }

  /** Another one of his, in his arm from now on. */
  function take(id: BoardId): void {
    const { plank } = roam;
    const old = plank.id;
    // It has been whistled home and stands in a rack there already: that is its place.
    const at = own();
    if (at >= 0) stands[at] ??= old;
    purse.change({ board: id });
    roam.take(id);
    w.board(id);
    tell.push({ k: "board", did: "pick" });
    fill();
    rest(old);
  }

  // ---------------------------------------------------------------- the shop

  function say(who: string, text: string): void {
    tell.push({ k: "say", who, text, seconds: READS(text) });
  }
  function next(who: string, lines: readonly string[]): string {
    const n = turns.get(who) ?? Math.floor(w.day() * lines.length * 7) % lines.length;
    turns.set(who, n + 1);
    return lines[n % lines.length];
  }

  /** Where one talks to her who keeps it. When nobody is there, what she would say stands on a note. */
  const counter = land.spots.filter((s) => (s.k === "talk" || s.k === "sell") && whose(s, land.spots) === KEEPER);
  const keeps = (): boolean => counter.some((s) => w.somebody(s.id));

  function short(by: number): void {
    roam.gesture("shake", 0.7);
    if (keeps()) say(KEEPER, whole(next("short", SHORT).replace("%", kr(by))));
    else say("", whole(next("short, a note", AWAY.short).replace("%", kr(by))));
  }

  function buyBoard(id: BoardId): void {
    const { price, name } = boardOf(id);
    if (!purse.spend(price)) return short(price - purse.life.money);
    purse.change({ boards: [...purse.life.boards, id] });
    tell.push({ k: "bought", what: id, price });
    if (keeps()) say(KEEPER, (id === "guldfisken" ? SOLD_LAST : next("sold", SOLD)).replace("%", name));
    else say("", (id === "guldfisken" ? AWAY.last : next("sold, a note", AWAY.sold)).replace("%", name));
    purse.stir(STOKE.bought, w.seen(), tell);
    // It is paid for: it is his from now on, and in his arm when he has put his money away.
    purse.change({ board: id });
    purse.keep(true);
    roam.gesture(
      "pay",
      0.9,
      0.55,
      () => {
        take(id);
        if (roam.mode === "foot") roam.gesture("cheer", 1.2);
      },
      true,
    );
  }

  const rest = (what: string): void => {
    rests.what = what;
    rests.until = clock + ISLAND.rests;
  };
  const resting = (what: string | undefined): boolean => what === rests.what && clock < rests.until;
  /** Who has an errand for him, or thanks him, is no more of the island than he is: they all say it into the same list. */
  function hears(out: readonly RideEvent[]): void {
    if (asked === null && clock >= heard.until) return;
    for (const e of out) {
      if (e.k !== "say") continue;
      if (asked !== null) {
        heard.key = clock + ISLAND.rests;
        // That he has too little money is said about something that is for sale: it stays before him.
        if (asked === "ware") continue;
        heard.who = e.who;
        heard.x = roam.p[0];
        heard.z = roam.p[2];
      } else if (e.who !== heard.who) continue;
      heard.until = clock + e.seconds + ISLAND.breath;
    }
    asked = null;
  }

  function wear(id: string): void {
    const g = garmentOf(id);
    if (!g) return;
    const wants = !purse.has(g);
    if (wants) meet();
    if (!purse.has(g)) {
      if (!purse.spend(g.price)) return short(g.price - purse.life.money);
      purse.change({ owns: [...purse.life.owns, id] });
      purse.wear(g.part, id);
      purse.keep(true);
      rest(id);
      tell.push({ k: "bought", what: id, price: g.price }, { k: "wore", what: id });
      roam.gesture("pay", 0.9);
      purse.stir(STOKE.bought * 0.4, w.seen(), tell);
      return;
    }
    // On, or off again. Nobody goes without trousers.
    const on = purse.life.wears[g.part] === id;
    if (on && needed(g.part)) return;
    purse.wear(g.part, on ? null : id);
    // He wanted to pay for it, and it is his already: pressed twice in a hurry it stays on him, as if he had.
    if (wants) rest(id);
    tell.push({ k: "wore", what: id });
  }

  function wareOf(s: Spot): Ware | null {
    const { life } = purse;
    if (s.k === "board") {
      const id = s.note as BoardId;
      const { price } = boardOf(id);
      return { kind: "board", id, price, owned: purse.hasBoard(id), using: life.board === id, can: life.money >= price, note: !keeps() };
    }
    const g = garmentOf(s.note ?? "");
    return g ? { kind: "wear", id: g.id, price: g.price, owned: purse.has(g), using: life.wears[g.part] === g.id, can: life.money >= g.price, note: !keeps() } : null;
  }

  // ---------------------------------------------------------------- what can be used

  function use(s: Spot): void {
    const say2 = s.note ?? null;
    const event = (what: "bell" | "radio" | "photo" | "sign" | "hammock" | "talk" | "door"): void => {
      tell.push({ k: "use", what, id: s.id, pos: [s.p[0], s.p[1], s.p[2]], note: say2 });
    };
    switch (s.k) {
      case "board": {
        if (!wareOf(s)?.owned) meet();
        const it = wareOf(s);
        if (it?.kind !== "board" || it.using) return;
        if (it.owned) {
          roam.gesture("pick", 0.45, 0.2, () => take(it.id));
        } else buyBoard(it.id);
        return;
      }
      case "wear":
        return wear(s.note ?? "");
      case "bell":
        roam.gesture("ring", 0.6);
        return event("bell");
      case "radio":
        roam.gesture("point", 0.5);
        return event("radio");
      case "photo":
        roam.gesture("wave", 1.4);
        return event("photo");
      case "sign":
        event("sign");
        return say("", s.note ?? "");
      case "talk":
      case "sell": {
        const who = whose(s, land.spots);
        roam.gesture("talk", 1.6);
        event("talk");
        // Whoever has no name has what all of them say, and none of it twice in a row, whomever he asks.
        return say(who, w.answer(s.id, who) ?? (who ? next(who, CHATS[who]) : next(`:${topicOf(s.note)}`, TOPICS[topicOf(s.note)])));
      }
      case "door":
        roam.gesture("ring", 0.6);
        event("door");
        return say("", next("door", KNOCKS));
      case "hammock": {
        const to = w.day() >= ISLAND.morning && w.day() < ISLAND.evening - 0.01 ? ISLAND.evening : ISLAND.morning;
        const lies = roam.nap([s.p[0], s.p[1], s.p[2]], s.yaw, () => {
          slept = to;
          if (to === ISLAND.morning) w.sunrise();
        });
        if (lies) {
          event("hammock");
          // One word is only what the place is called.
          if (s.note?.includes(" ")) say("", s.note);
        }
        return;
      }
      default:
        return;
    }
  }

  const nameOf = (s: Spot): string => (s.k === "board" ? boardOf(s.note as BoardId).name : s.k === "wear" ? (garmentOf(s.note ?? "")?.name ?? "") : s.k === "talk" || s.k === "sell" ? whose(s, land.spots) : "");
  /** What the action key does with this one. Null: nothing, it is only looked at. */
  function keyOf(s: Spot): PromptKey | null {
    if (s.k !== "board" && s.k !== "wear") return KEY_OF[s.k] ?? null;
    const it = wareOf(s);
    if (!it) return null;
    if (!it.owned) return "buy";
    if (resting(it.id)) return null;
    if (it.kind === "board") return it.using ? null : "ride";
    return it.using && needed(garmentOf(it.id)!.part) ? null : "wear";
  }

  const wall = makeTouch();
  const eyes: V3 = [0, 0, 0];
  const way: V3 = [0, 0, 0];
  /** Whoever stands here has a wall between him and that ware: he is not in the shop, he is behind it. */
  function walled(x: number, y: number, z: number, s: Spot): boolean {
    const dx = s.p[0] + Math.sin(s.yaw) * ISLAND.wareBefore - x;
    const dz = s.p[2] + Math.cos(s.yaw) * ISLAND.wareBefore - z;
    const far = Math.hypot(dx, dz);
    // From further off he is asked nothing anyway.
    if (far < 0.05 || far > ISLAND.wareReach + 1) return false;
    eyes[0] = x;
    eyes[1] = y + ISLAND.wareEyes;
    eyes[2] = z;
    way[0] = dx / far;
    way[2] = dz / far;
    return solid.ray(eyes, way, far, wall);
  }
  /** What is behind something even for him who stands right before it is in a glass case of its own, and that is no wall. */
  const cased = new Set(used.filter((s) => (s.k === "board" || s.k === "wear") && walled(s.p[0] + Math.sin(s.yaw) * ISLAND.wareReach, s.p[1], s.p[2] + Math.cos(s.yaw) * ISLAND.wareReach, s)));

  const list: Offer[] = [];
  function offers(): readonly Offer[] {
    list.length = 0;
    if (roam.busy || roam.seated || roam.mode !== "foot") return NOBODY;
    const { p, plank } = roam;
    if (step0 && Math.hypot(p[0] - step0[0], p[2] - step0[2]) > ISLAND.arrived) step0 = null;
    if (Math.hypot(p[0] - heard.x, p[2] - heard.z) > ISLAND.step) heard.until = 0;
    for (const s of used) {
      if (Math.abs(s.p[0] - p[0]) > ISLAND.round || Math.abs(s.p[2] - p[2]) > ISLAND.round) continue;
      // His own doorstep is a view as well, but the first thing he is told there is how one walks: a prompt would stand in its place.
      if (step0 && s.k === "photo") continue;
      if ((s.k === "talk" || s.k === "sell") && !w.somebody(s.id)) continue;
      if ((s.k === "board" || s.k === "wear") && (clock < heard.until || (!cased.has(s) && walled(p[0], p[1], p[2], s)))) continue;
      const how = USED[s.k]!;
      list.push({ id: s.id, key: keyOf(s), name: nameOf(s), at: s.p, reach: how.reach, wide: how.wide, spot: s, use: () => use(s) });
    }
    for (const r of racked) {
      if (Math.abs(r.p[0] - p[0]) > ISLAND.round || Math.abs(r.p[2] - p[2]) > ISLAND.round) continue;
      list.push({ id: `rack:${r.id}`, key: resting(r.id) ? null : "ride", name: boardOf(r.id).name, at: r.p, reach: 1.4, wide: 1.1, use: () => roam.gesture("pick", 0.45, 0.2, () => take(r.id)) });
    }
    if (plank.at !== "arm" && roam.near) {
      const wet = roam.move === "swim" || roam.move === "under" || (plank.at === "water" && plank.p[1] - p[1] > 0.6);
      list.push({
        id: "plank", key: wet ? "mount" : "pick", name: boardOf(plank.id).name, at: [plank.p[0], Math.max(p[1], Math.min(p[1] + 2, plank.p[1])), plank.p[2]],
        // In the water he need not look at it: his arm finds it.
        reach: 2.2, wide: wet ? Math.PI : 1.5, pull: wet ? 1.2 : 0, use: () => void roam.board(now(), tell),
      });
    }
    for (const o of w.more(p)) list.push(o);
    return list;
  }
  let clock = 0;
  const now = (): number => clock;

  function read(): void {
    const s = here.now?.spot ?? null;
    ware = s && (s.k === "board" || s.k === "wear") ? wareOf(s) : null;
    const wants = ware?.kind === "wear" && !ware.using ? ware.id : null;
    const { wears } = purse.life;
    if (wants === tries && wears === worn) return;
    tries = wants;
    worn = wears;
    const g = wants ? garmentOf(wants) : null;
    outfit = g ? { ...wears, [g.part]: g.id } : wears;
  }

  function morning(): void {
    nights++;
    coins.morning(nights);
  }
  /** What he stood before is somewhere else now. */
  function leaves(): void {
    heard.key = heard.until = 0;
    here.clear();
    ware = null;
    flow = 0;
    read();
  }

  fill(true);
  return {
    coins,
    runs,
    get ware() {
      return ware;
    },
    get outfit() {
      return outfit;
    },
    get racked() {
      return racked;
    },
    get prompt() {
      const o = here.now;
      return o?.key ? { key: o.key, name: o.name } : null;
    },
    get at() {
      return here.now?.at ?? null;
    },
    get flow() {
      return flow;
    },
    get slept() {
      return slept;
    },
    set slept(v) {
      slept = v;
    },
    hands(act, dt, out) {
      tell = out;
      if (roam.seated) {
        // That key is for getting off now.
        if (here.now) {
          here.clear();
          read();
        }
        return false;
      }
      look += dt;
      if (look >= ISLAND.every || act) {
        here.step(offers(), roam.p, roam.v, roam.yaw, look);
        look = 0;
        read();
      }
      if (act && (clock < heard.key || resting(here.now?.spot?.note))) return true;
      if (!act || !here.now?.key || roam.busy) return false;
      const paid = here.now.key === "buy";
      asked = ware ? "ware" : "other";
      here.now.use();
      // It is his now, and he is putting his money away: what stood there about the price is no longer so.
      if (paid && here.now?.spot && wareOf(here.now.spot)?.owned) here.clear();
      read();
      return true;
    },
    after(from, dt, out) {
      tell = out;
      clock += dt;
      const { p } = roam;
      const end = out.length;
      for (let i = from; i < end; i++) {
        const e = out[i];
        if (e.k === "flow") {
          flow = e.count;
          sinceFlow = 0;
          if (e.count >= 3) purse.stir(STOKE.flow, w.seen(), out);
        } else if (e.k === "plunge") {
          if (e.score >= PAY.diveFrom) {
            w.learn("dive");
            const share = purse.again("dive", `${Math.round(p[0] / 25)},${Math.round(p[2] / 25)}`);
            purse.earn(PAY.dive * e.score * share, `Dive ${e.score.toFixed(1)}${share < 0.99 ? ", again" : ""}`, out);
            purse.stir(STOKE.dive * (e.score / 10) ** 1.5 * share, w.seen(), out);
          }
        } else if (e.k === "tumble") purse.cool(STOKE.tumble * Math.min(1, e.hard / 14), out);
      }
      sinceFlow += dt;
      if (flow > 0 && sinceFlow > ISLAND.flowFor) flow = 0;

      sinceCoin += dt;
      const took = coins.gather(p);
      for (const c of took) {
        coinRun = sinceCoin < PAY.coinRun ? coinRun + 1 : 1;
        sinceCoin = 0;
        const worth = purse.pocket(c.worth);
        if (c.route !== null && c.route === runs.on?.id) runs.coin();
        out.push({ k: "coin", pos: [c.p[0], c.p[1], c.p[2]], worth, run: coinRun });
      }

      const swims = roam.move === "swim" || roam.move === "under";
      const was = runs.on;
      // While he sits on something he does not run: there is one route for that, and it is not for his legs (Route.wheels).
      const done = runs.step(p, roam.seated ? "moped" : roam.move, roam.yaw, Math.hypot(roam.v[0], roam.v[2]), swims, purse.life, dt, out);
      if (runs.on && !was && !roam.seated) w.learn("flag");
      if (done) {
        const { id, name } = done.route;
        const had = purse.life.routes[id];
        const { sum, first } = routePay(done.medal, done.had);
        const share = first ? 1 : purse.again("route", id);
        purse.earn(sum * share, `${name}${done.medal ? `, ${done.medal}` : ""}${share < 0.99 ? ", again" : ""}`, out);
        purse.change({
          routes: {
            ...purse.life.routes,
            [id]: { best: !had || had.best === 0 ? done.seconds : Math.min(had.best, done.seconds), medal: better(done.medal, had?.medal ?? null), runs: (had?.runs ?? 0) + 1 },
          },
        });
        if (done.medal) {
          purse.stir(STOKE.medal[done.medal] * (first ? 1 : 0.4 * share), w.seen(), out);
          // With both hands on the handlebars one does not cheer.
          if (!roam.seated) roam.gesture("cheer", 1.4);
        } else if (!roam.seated) roam.gesture("ring", 0.6);
      }

      greet -= dt;
      if (greet <= 0) {
        greet = 0.25;
        // The town is round the square, and the square is round the fountain: it is the smallest one he stands in that
        // he is told, and the one round it when he has walked out into that. Of two that are as large, the one whose middle is nearer.
        let least: Called | null = null;
        let near = 0;
        for (const n of names) {
          const d = Math.hypot(p[0] - n.x, p[2] - n.z);
          if (d > n.r * 1.15 + 4) inside.delete(n.id);
          else if (d < n.r && (!least || n.r < least.r || (n.r === least.r && d < near))) {
            least = n;
            near = d;
          }
        }
        if (!least) arrives = false;
        else if (!inside.has(least.id) && w.room(arrives)) {
          arrives = false;
          const first = w.greeted(least.id);
          for (const n of names) {
            // And the ones round it another time, if he has never been told; otherwise he knows.
            if (n === least || (n.r >= least.r && w.known(n.id) && Math.hypot(p[0] - n.x, p[2] - n.z) < n.r)) inside.add(n.id);
          }
          greet = ISLAND.names;
          out.push({ k: "place", id: least.id, name: least.name, first });
        }
      }
    },
    arrived(p, then) {
      step0 = [p[0], p[1], p[2]];
      inside.clear();
      arrives = true;
      greet = then;
    },
    get arrives() {
      return arrives;
    },
    gone(out) {
      arrives = false;
      runs.stop(out);
      leaves();
    },
    afloat(out) {
      arrives = false;
      runs.afloat(out);
      leaves();
    },
    back(r, out) {
      runs.back(r, roam.p, out);
      leaves();
    },
    changed() {
      fill();
      read();
    },
    meet() {
      meet();
      read();
    },
    morning,
    idle(out) {
      hears(out);
      coins.look();
    },
  };
}

const RANK: Readonly<Record<Medal, number>> = { bronze: 1, silver: 2, gold: 3 };
const better = (a: Medal | null, b: Medal | null): Medal | null => ((a ? RANK[a] : 0) >= (b ? RANK[b] : 0) ? a : b);
