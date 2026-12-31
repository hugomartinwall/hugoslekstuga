/**
 * The sound of Dyning: a real sea, real birds and a real wind, on a body
 * that is worked out as it goes.
 *
 * Nothing is heard until the first touch or key of the visit: `unlock()`
 * makes the AudioContext inside that gesture (a phone refuses sound made
 * any other way) and wakes it after a hidden tab.
 *
 * It is made twice. The synthesis needs no file: its loops are worked out
 * in script (textures.ts), a few milliseconds at a time from the moment
 * the game is made, and by the first press there is a whole sea. The
 * recordings (recordings.ts, public/dyning/sound/) are fetched from this
 * site once the game is running and somebody is listening, one at a time
 * (library.ts), and each takes over from what was standing in for it
 * within a few seconds. One that never comes is not missed: the synthesis
 * goes on. What stays worked out for good is what has to follow the ride
 * to the hair, or never was a recording: the weight of the lip, the pipe
 * of the barrel, the jet, everything struck, the music.
 *
 * Once a frame `update()` listens (hear.ts), turns the standing sounds
 * towards what it heard (graph.ts) and plays what just happened
 * (cues.ts, sounds.ts). On land there is more to do: which room he is in,
 * how much of the sea the houses keep from him (ashore.ts), his feet and
 * hands (feet.ts), what comes of it (luck.ts), the town and the trees
 * (around.ts), people (people.ts), and three radio stations (radio.ts).
 * All of that is made the first time he comes near land, and costs a
 * surfer nothing. The music and the birds are laid a quarter of a
 * second ahead on the context's own clock; a timer only wakes the
 * scheduler. If the frames stop coming, or the time in them stands still,
 * it is a pause: the ride lies down by itself and the sea goes on.
 *
 * The mute is held here; its key is read and written by the app layer.
 * Muted, the context is put to sleep, so silence costs nothing.
 * `dispose()` stops the timer, calls off what is being fetched and closes
 * the context: browsers cap live contexts, and a route that mounts twice
 * under StrictMode must not keep one per mount.
 */
import type { Land } from "../land/format";
import type { World } from "../sea/field";
import { smooth01 } from "../sea/sea";
import type { Frame, LifeEvent, Look, QualityTier, RideEvent, V3, WalkEvent } from "../types";
import { createAround, type Around } from "./around";
import { createAshore, heardFrom, makeNearby, type Walls } from "./ashore";
import { createPhrase, type Cue, type RideSound } from "./cues";
import { STRIPS } from "./cuts";
import { createErrant, type Errant, type ErrantEar } from "./errant";
import { createFeet, type Feet } from "./feet";
import { createGraph, LEVELS, toBuffer, type Graph, type Levels } from "./graph";
import { createGround, makeDoing, type Ground, type Speaker } from "./ground";
import { createEar, makeHearing } from "./hear";
import { createLibrary, lateness, loadFile, mostFor, rateIn, ROOM, ROOM_LOW, unpackIn, type RecordName } from "./library";
import { createLuck, type Heard, type Luck } from "./luck";
import { createMoped, type Moped, type Running } from "./moped";
import { createComposer, STEP_S, type Note } from "./music";
import { createNature } from "./nature";
import { createPeople, type People, type VoiceKind } from "./people";
import { createRadio, type Radio } from "./radio";
import { makeHall, makeLane } from "./rooms";
import { createSounds, type Sounds } from "./sounds";
import {
  echoAt,
  makeAir,
  makeBrush,
  makeChurn,
  makeCreak,
  makeFizz,
  makeGlass,
  makeGlugs,
  makeHiss,
  makeInsects,
  makeKalimba,
  makeLaps,
  makeMarimba,
  makePad,
  makeTongue,
  makeTube,
  seeded,
  type Tape,
} from "./textures";
import { STATIONS, type StationId } from "./tunes";
import { createVoices, type TapeName, type Voices } from "./voices";

export { createPhrase } from "./cues";
export type { Cue, RideSound, Sound } from "./cues";
export type { Running } from "./moped";
export type { VoiceKind } from "./people";
export { STATIONS, type StationId } from "./tunes";

export type DyningAudio = {
  /** The first touch or key, and every one after: make the context once, and wake it if the browser put it to sleep. */
  unlock(): void;
  /** Has a context been made? */
  readonly started: boolean;
  readonly muted: boolean;
  setMuted(m: boolean): void;
  setMusic(on: boolean): void;
  /** Once a drawn frame: everything that sounds follows this. The frame's events are played here; do not play them again. */
  update(frame: Frame): void;
  /** One interface sound, now. */
  play(cue: Cue): void;

  // ── On land ──
  /** The island, once it has loaded: where the radios, the tables, the bells and the doors are. Until then a small table of places does. */
  land(land: Land): void;
  /** And its walls (land/solid.ts): what echoes, and what stands between him and the sea. */
  walls(solid: Walls | null): void;
  /** What he has on: bare feet, flip-flops and sneakers do not sound alike. */
  wear(look: Pick<Look, "feet">): void;
  /** The radio in his phone: a station, or null and it is off. It goes on wherever he goes, and gives way to a louder one. */
  radio(station: StationId | null): void;
  /** What is on where he stands: from his phone, or from a set out there. */
  readonly onAir: { readonly station: StationId; readonly name: string; readonly tune: string | null } | null;
  /** The next station on the set with this id (or the one nearest to `at`). An event `use` of a radio does this by itself. */
  tune(id: string | null, at?: V3): StationId | null;
  /** The band on the beach. The event `party` does this by itself, on the dance floor; this says where, or that it was on when he came. */
  party(on: boolean, at?: V3): void;
  /** Somebody out there: a hello, a laugh, a pair of hands. `who`: the same name, the same voice. */
  voice(p: V3, kind: VoiceKind, who?: string): void;
  /** Somebody says something, there: it has the length and the tune of `text`, and no words. An event `say` does this by itself. */
  say(who: string, text: string, seconds: number, at: V3 | (() => V3)): void;
  /** So many people saw something and liked it (0..1: how much). Dives, medals and good rides do this by themselves when `eyes` is set. */
  crowd(many: number, how?: number, at?: V3): void;
  /** Who can see him, and where somebody is: for the claps, and so a voice comes from its mouth. */
  people(ask: { eyes?: (p: V3) => number; where?: (who: string) => V3 | null }): void;

  /** What goes on beside his life (sim/errands), once a frame: the record he brings the radio, the cat, oranges on a stair, Pelle's feet. */
  errands(e: Errant): void;

  /** The old moped: once a frame, before `update`, how the one runs that he rides (or the nearest that runs). Null: none does. It starts and dies by itself. */
  moped(m: Running | null): void;
  /** It comes down on its springs, or runs into something: how hard, 0..1. Its own events (`moped`) do this by themselves. */
  bump(p: V3, hard: number): void;

  /** A hidden tab: let the context sleep. `unlock` or `wake` brings it back. */
  sleep(): void;
  wake(): void;
  /** Stop everything and close the context. Nothing plays after this. Safe to call twice. */
  dispose(): void;
};

export type AudioOptions = {
  /**
   * The unpacked world file, or how to get it once it has loaded. With it
   * the whole coast is heard, each reef when its own wave lands, and the
   * birds know where the shore is. Without it there is only what the
   * frame says.
   */
  world?: World | null | (() => World | null);
  /** The island and its walls, if they are there already: `land()` and `walls()` take them later. */
  land?: Land | null;
  solid?: Walls | null;
  /** "low" keeps the echo of the bay short, and the recordings to the ones that are always heard. */
  quality?: QualityTier;
  /** The faders, for a bench that wants to hear one thing alone. */
  levels?: Partial<Levels>;
  /** Makes the context: the browser's AudioContext unless a test hands in its own. Null where there is none. */
  make?: () => AudioContext | null;
  /** The timer, and how to stop it: the window's unless a test hands in its own. */
  every?: (fn: () => void, ms: number) => number;
  stop?: (id: number) => void;
  /** Fetches a recording: from this site unless a test hands in its own. */
  load?: (url: string, signal: AbortSignal) => Promise<ArrayBuffer>;
  /** Unpacks it: the browser does unless a test does. */
  unpack?: (ctx: BaseAudioContext, name: RecordName, bytes: ArrayBuffer) => Promise<AudioBuffer>;
  /** Milliseconds one tick may spend on making loops. */
  budget?: number;
  /** For a run that is the same every time. */
  seed?: number;
  /** Told of anything that went wrong. The game never is: it plays on in silence. */
  report?: (e: unknown) => void;
};

/** The level everything leaves at, after the squeeze has lifted it. */
const VOLUME = 0.82;
/** How far ahead notes are laid, s, and how often the timer looks, ms. */
const AHEAD_S = 0.25;
const TICK_MS = 50;
/** The standing sounds are turned this often at most, s: they are eased over longer than that. */
const TURN_S = 0.024;
/** No news of the sea for this long, s, and it is a pause. */
const STILL_S = 0.35;
/** An echo is worked over by the browser when it is handed in, for longer than a press should take: these wait for a tick each. */
const ECHOES: ReadonlySet<TapeName> = new Set<TapeName>(["air", "tube", "lane", "hall"]);
/** A recording that was wanted a moment ago is wanted still: he has only turned round, s. */
const LINGERS_S = 20;

type MopedEvent = Extract<RideEvent, { k: "moped" }>;
/** What his feet and his luck send: everything the ride does not. A Record, so a new event does not compile until somebody has thought of its sound. */
const ON_LAND: Record<(WalkEvent | LifeEvent | MopedEvent)["k"], true> = {
  step: true,
  leap: true,
  "touch-down": true,
  hand: true,
  bounce: true,
  "line-on": true,
  "line-off": true,
  slide: true,
  tumble: true,
  plunge: true,
  stroke: true,
  flow: true,
  mode: true,
  board: true,
  coin: true,
  money: true,
  stoke: true,
  route: true,
  bought: true,
  wore: true,
  say: true,
  use: true,
  party: true,
  moped: true,
};
const ASHORE_EVENTS: ReadonlySet<string> = new Set(Object.keys(ON_LAND));

/** The browser's context (its type is inferred: nothing at a module's top level names a page global). */
function browserContext() {
  const scope = window as unknown as { AudioContext?: typeof AudioContext; webkitAudioContext?: typeof AudioContext };
  const Make = scope.AudioContext ?? scope.webkitAudioContext;
  // A game that draws a sea has better uses for the main thread than feeding tiny buffers: a little slack, no crackle.
  return Make ? new Make({ latencyHint: "balanced" }) : null;
}

export function createAudio(opts: AudioOptions = {}): DyningAudio {
  const make = opts.make ?? browserContext;
  const every = opts.every ?? ((fn: () => void, ms: number) => window.setInterval(fn, ms));
  const stop = opts.stop ?? ((id: number) => window.clearInterval(id));
  const budget = opts.budget ?? 4;
  const levels: Levels = { ...LEVELS, ...opts.levels };
  const world = () => (typeof opts.world === "function" ? opts.world() : (opts.world ?? null));
  const rand = seeded(opts.seed ?? Math.floor(Math.random() * 0xffffffff));
  /** A sound that fails is a sound not heard; the game goes on. */
  const shrug = (e: unknown) => opts.report?.(e);

  let ctx: AudioContext | null = null;
  let graph: Graph | null = null;
  let voices: Voices | null = null;
  let sounds: Sounds | null = null;
  const low = opts.quality === "low";
  let muted = false;
  let musicOn = true;
  let asleep = false;
  let disposed = false;
  let timer = -1;

  // ── The raw material ───────────────────────────────────────────────
  // What the first press may ask for comes first.
  const recipes: [TapeName, () => Tape | Generator<void, Tape>][] = [
    ["marimba", () => makeMarimba(rand)],
    ["kalimba", () => makeKalimba(rand)],
    ["tongue", () => makeTongue(rand)],
    ["churn", () => makeChurn(rand)],
    ["hiss", () => makeHiss(rand)],
    ["air", () => makeAir(rand, opts.quality === "low" ? 0.9 : 1.5)],
    ["pad", () => makePad(rand)],
    ["laps", () => makeLaps(rand)],
    ["fizz", () => makeFizz(rand)],
    ["glugs", () => makeGlugs(rand)],
    ["tube", () => makeTube(rand)],
    ["glass", () => makeGlass(rand)],
    ["brush", () => makeBrush(rand)],
    ["creak", () => makeCreak(rand)],
    ["insects", () => makeInsects(rand)],
  ];
  /** Made, but no context to play it in yet. */
  const waiting: [TapeName, Tape][] = [];
  const buffers = new Map<TapeName, AudioBuffer>();
  let making: Generator<void, Tape> | null = null;

  function done(name: TapeName, tape: Tape): void {
    if (!ctx || !graph) {
      waiting.push([name, tape]);
      return;
    }
    const b = toBuffer(ctx, ECHOES.has(name) ? echoAt(tape, ctx.sampleRate) : tape);
    buffers.set(name, b);
    graph.begin(name, b);
    shoreParty?.ground.begin(name, b);
  }

  /** Make a little more, for at most `ms`. */
  function work(ms: number): void {
    const from = performance.now();
    while (recipes.length > 0) {
      const [name, recipe] = recipes[0];
      if (!making) {
        const made = recipe();
        if ("next" in made) making = made;
        else {
          recipes.shift();
          done(name, made);
        }
      } else {
        const step = making.next();
        if (step.done) {
          making = null;
          recipes.shift();
          done(name, step.value);
        }
      }
      if (performance.now() - from >= ms) return;
    }
  }

  // ── The recordings ─────────────────────────────────────────────────
  const recorded = new Map<RecordName, AudioBuffer>();
  /** How much later than its table says each strip lies, s. */
  const lateBy = new Map<RecordName, number>();
  const unpack = opts.unpack ?? ((c: BaseAudioContext, name: RecordName, bytes: ArrayBuffer) => unpackIn(c, name, bytes, mostFor(name, low)));
  const library = createLibrary({
    load: opts.load ?? loadFile,
    rate: (name) => (ctx ? rateIn(ctx, name, mostFor(name, low)) : 0),
    unpack: (name, bytes) => (ctx ? unpack(ctx, name, bytes) : Promise.reject(new Error("dyning: no context"))),
    arrive(name, buffer) {
      if (!graph) return;
      recorded.set(name, buffer);
      if (name in STRIPS) lateBy.set(name, lateness(buffer));
      graph.record(name, buffer);
      shoreParty?.ground.record(name, buffer, lateBy.get(name) ?? 0);
      if (name === "moped") shoreParty?.moped.record(buffer, lateBy.get(name) ?? 0);
    },
    leave(name) {
      recorded.delete(name);
      graph?.forget(name);
      if (ctx) shoreParty?.ground.forget(name, ctx.currentTime);
      if (ctx && name === "moped") shoreParty?.moped.forget(ctx.currentTime);
    },
    report: shrug,
    room: low ? ROOM_LOW : ROOM,
  });
  /** Has the sea been drawn? Until then every byte belongs to the picture. */
  let drawn = false;
  /** Most of the sea is heard everywhere. The rest is fetched when there is something to hear, and may go again when there is not. */
  function wanted(name: RecordName): boolean {
    const n = near;
    const radio = shoreParty?.radio;
    switch (name) {
      case "shore":
      case "roar":
      case "calls":
      case "wind":
        return true;
      // The foam: where there is water under him, or right in front of him.
      case "hiss":
        return !n.foot || (!low && n.inland < 18);
      // The two valleys are long. A phone has no room for the birds beside the sea, and for the crickets where nothing else is going on.
      case "day":
        return !low && mixed.birds > 0.04;
      case "night":
        return mixed.insects > 0.02 && !(low && n.foot && (n.town > 0.05 || radio?.station));
      case "brook":
        return mixed.falls > 0.02;
      case "feet":
        return n.foot || (!low && n.land > 0.3);
      // The clink of what he earns, and a buoy's bell: that is at sea as well, once the sea is there.
      case "near":
        return true;
      // Somebody may say something anywhere, and it is the smallest of them all.
      case "voices":
        return n.foot || radio?.wants(name) === true;
      case "surf":
      case "kvall":
      case "natt":
        return radio?.wants(name) === true;
      // With an engine under him nobody hears a spoon, and on a phone the engine has to have the room.
      case "town":
        return n.town > 0.05 && !(low && running);
      case "far":
        return n.foot && !(low && running);
      case "harbour":
        return n.harbour > 0.06 && !low;
      // It has to be there when he kicks it, so it comes with the rest, last. A phone waits until one runs.
      case "moped":
        return running !== null || (n.foot && !low);
    }
  }
  /** Somebody who begins ashore hears his own feet before the wind, and once the shore is there, a neighbour and a cock before the far surf: that is what a morning is made of. */
  const urgent = (name: RecordName): boolean =>
    near.foot && (name === "feet" || name === "near" || (name === "moped" && running !== null) || (recorded.has("shore") && (name === "voices" || name === "far")));
  const wantedAt = new Map<RecordName, number>();
  function needed(name: RecordName): boolean {
    const now = ctx?.currentTime ?? 0;
    if (wanted(name)) {
      wantedAt.set(name, now);
      return true;
    }
    return now - (wantedAt.get(name) ?? -LINGERS_S) < LINGERS_S;
  }

  // ── What is heard ──────────────────────────────────────────────────
  const ear = createEar(world);
  /** What the ear heard, and the same put right for a man on land: hear.ts goes on from the first, so nothing is taken off it. */
  const hearing = makeHearing();
  const mixed = makeHearing();
  const phrase = createPhrase();
  const heard: RideSound[] = [];
  const composer = createComposer(rand);
  const nature = createNature(rand);
  const notes: Note[] = [];
  /** A press can be asked for its sound before the context it started is running: the last one waits for it. */
  let late: Cue | null = null;
  let seaTime = Number.NaN;
  let fedAt = 0;
  let turnedAt = -1;
  let tickedAt = 0;
  let nextStep = 0;
  /** Muted, and faded out by then: the context may sleep. */
  let quietAt = 0;
  let musicAt = -1;

  // ── On land ────────────────────────────────────────────────────────
  let island: Land | null = opts.land ?? null;
  let solid: Walls | null = opts.solid ?? null;
  const ashore = createAshore(
    () => ear.places,
    () => solid,
    () => island,
  );
  const near = makeNearby();
  const doing = makeDoing();
  const speaker: Speaker = { vol: 0, pan: 0, low: 260, high: 4600, air: 9000 };
  let shoes: string | null = null;
  let phone: StationId | null = null;
  let party: { on: boolean; at?: V3 } = { on: false };
  let ask: { eyes?: (p: V3) => number; where?: (who: string) => V3 | null } = {};
  /** Everything there is only on land, made when he first comes near it. */
  type ShoreParty = { ground: Ground; feet: Feet; luck: Luck; people: People; around: Around; radio: Radio; moped: Moped; errant: ErrantEar };
  let shoreParty: ShoreParty | null = null;
  /** The moped that runs, as it was sent last. */
  let running: Running | null = null;
  /** His board, when it goes by itself: how fast, m/s, and where it was. */
  let boardGoes = 0;
  let boardX = Number.NaN;
  let boardZ = 0;

  const afar = (p: V3, reach: number) => heardFrom(near, p, reach);
  const heardAt: Heard = {
    from: (p, reach) => heardFrom(near, p, reach),
    get under() {
      return shoreParty?.feet.under ?? "sand";
    },
  };

  function comeAshore(): ShoreParty | null {
    if (shoreParty || !ctx || !graph || !voices) return shoreParty;
    const v = voices;
    const { above, world: outside, buses } = graph;
    const ground = createGround(ctx, { above, world: outside, land: buses.land, radio: buses.radio }, { fx: levels.fx, island: levels.island }, rand, low);
    const luck = createLuck(v, rand);
    const people = createPeople(v, rand);
    const around = createAround(v, luck, people, rand, ashore.hidden, (p) => ask.eyes?.(p) ?? null);
    const radio = createRadio(v, rand, ashore.hidden);
    const moped = createMoped(ctx, buses.land, v, rand, levels.fx);
    shoreParty = { ground, luck, around, radio, feet: createFeet(v, rand), people, moped, errant: createErrant(v, radio, afar, rand) };
    if (island) {
      around.know(island);
      radio.know(island);
    }
    radio.phone(phone);
    radio.party(party.on, party.at);
    radio.allow(musicOn);
    // What has come already, and the echoes of its rooms: those are worked out like the rest, a little each tick.
    for (const [name, buffer] of recorded) {
      ground.record(name, buffer, lateBy.get(name) ?? 0);
      if (name === "moped") moped.record(buffer, lateBy.get(name) ?? 0);
    }
    recipes.push(["lane", () => makeLane(rand)]);
    if (!low) recipes.push(["hall", () => makeHall(rand)]);
    return shoreParty;
  }

  /** The board comes to him by its own little motor, and he hears it come. */
  function motor(f: Frame, dt: number): void {
    const { at, pos } = f.board;
    if (at !== "water" || dt <= 0) {
      boardX = Number.NaN;
      boardGoes = 0;
      return;
    }
    const v = Math.hypot(pos[0] - boardX, pos[2] - boardZ) / dt;
    boardX = pos[0];
    boardZ = pos[2];
    // Set down somewhere else, it did not go there.
    if (!(v < 25)) return;
    boardGoes += (v - boardGoes) * (1 - Math.exp(-dt / 0.3));
    if (boardGoes < 0.7) return;
    const { vol } = heardFrom(near, pos, 15);
    mixed.jet = 0.8 * smooth01(0.5, 7, boardGoes) * vol;
    mixed.jetHz = 146.83 * Math.pow(2, (7 * smooth01(2, 3.5, boardGoes) + 5 * smooth01(6, 8, boardGoes)) / 12);
    mixed.rush = 0.3 * mixed.jet;
    mixed.rushHz = 700;
  }

  /** The door he knocked on last, and when: what is said by nobody just after comes from behind it. */
  let knocked: { at: V3; id: string; when: number } | null = null;

  /** Whose mouth it comes out of. */
  function mouth(who: string): () => V3 {
    const p = ask.where?.(who);
    if (p) return () => ask.where?.(who) ?? p;
    // "Barbro" by the counter is "Barbro, Brädgården" on the phone.
    const name = who.toLowerCase();
    const same = (s: string | undefined): boolean => s !== undefined && s.length > 2 && (name.startsWith(s.toLowerCase()) || s.toLowerCase().startsWith(name));
    const spots = island?.spots.filter((s) => (s.k === "talk" || s.k === "sell") && (same(s.note) || s.id === who)) ?? [];
    let best: V3 | null = null;
    let away = 60;
    for (const s of spots) {
      const d = Math.hypot(s.p[0] - near.man[0], s.p[1] - near.man[1], s.p[2] - near.man[2]);
      if (d < away) {
        away = d;
        best = [s.p[0], s.p[1] + 1.5, s.p[2]];
      }
    }
    // Nobody knows: then somebody he is standing in front of.
    const here: V3 = best ?? [near.man[0] + 1.2 * near.east, near.man[1] + 1.5, near.man[2] + 1.2 * near.south];
    return () => here;
  }
  /** Somebody a few steps away is heard as they are; that is what the two metres are for. */
  const spoken = (at: () => V3) => () => {
    const s = heardFrom(near, at(), 6);
    return { pan: s.pan, vol: Math.min(1, 1.5 * s.vol), hz: s.hz };
  };

  /** So many saw it, and it was so good. */
  function cheer(many: number, how: number, at?: V3): void {
    const p = comeAshore();
    if (!p || many < 1) return;
    const full = Math.min(1, many / 14) * how;
    const s = at ? heardFrom(near, at, 16) : null;
    const from = { pan: s ? s.pan : 0.25 * (rand() - 0.5), vol: s ? Math.min(1, 1.3 * s.vol) : 0.6, hz: s ? s.hz : 7000 };
    p.people.crowd(full, () => from);
  }
  const eyes = (): number => ask.eyes?.(near.man) ?? 0;

  function happened(e: WalkEvent | LifeEvent | MopedEvent, f: Frame): void {
    const p = comeAshore();
    if (!p) return;
    switch (e.k) {
      case "mode":
        return;
      case "moped":
        p.moped.did(e, afar, ctx?.currentTime ?? 0);
        return;
      case "say":
        if (e.who) p.people.say(e.who, e.text, e.seconds, spoken(mouth(e.who)));
        else if (knocked && (ctx?.currentTime ?? 0) - knocked.when < 1) {
          // Somebody in there, through the door. If nobody has been knocked at, it was a sign, and signs keep quiet.
          const { at, id } = knocked;
          const behind = () => {
            const s = heardFrom(near, at, 5);
            return { pan: s.pan, vol: 0.9 * s.vol, hz: 620 };
          };
          p.people.say(id, e.text, e.seconds, behind, { after: 1.1 });
        }
        return;
      case "party":
        party = { ...party, on: e.on };
        p.radio.party(e.on, party.at);
        return;
      case "coin":
      case "money":
      case "stoke":
      case "bought":
      case "wore":
      case "board":
        p.luck.play(e, heardAt);
        return;
      case "route":
        p.luck.play(e, heardAt);
        if (e.did === "end" && e.medal) cheer(eyes(), e.medal === "gold" ? 1 : e.medal === "silver" ? 0.7 : 0.45);
        return;
      case "use":
        p.luck.play(e, heardAt);
        if (e.what === "radio") p.radio.tune(e.id, e.pos);
        knocked = e.what === "door" ? { at: [e.pos[0], e.pos[1] + 1.4, e.pos[2]], id: e.id, when: ctx?.currentTime ?? 0 } : null;
        return;
      case "plunge":
        p.feet.play(e, f, near, shoes);
        if (e.score >= 6) cheer(eyes(), smooth01(5, 9.5, e.score));
        return;
      default:
        p.feet.play(e, f, near, shoes);
    }
  }

  const isRunning = () => ctx !== null && ctx.state === "running";

  function sound(s: Cue | RideSound): void {
    try {
      sounds?.play(s);
    } catch (e) {
      shrug(e);
    }
  }

  function wakeUp(): void {
    if (!ctx || disposed || asleep || muted || ctx.state === "running" || ctx.state === "closed") return;
    void ctx
      .resume()
      .then(() => {
        const cue = late;
        late = null;
        if (cue && !muted && !disposed) sound(cue);
      })
      .catch(() => {});
  }

  function layMusic(now: number): void {
    if (!musicOn || !voices || !graph || !buffers.has("pad")) return;
    // A radio near by has the floor. On land the other one steps back a little anyway: there is more to hear there.
    const taken = shoreParty?.radio.heard ?? 0;
    const share = (1 - taken) * (near.foot ? 0.7 : 1);
    if (Math.abs(share - musicAt) > 0.02 || (share === 0 && musicAt !== 0)) {
      musicAt = share;
      graph.music(share, now, 0.5);
    }
    if (taken > 0.95) {
      if (nextStep > 0) voices.release(0.5);
      nextStep = 0;
      return;
    }
    if (nextStep < now) {
      // The first note, or the first after a sleep: begin again rather than catch up.
      nextStep = now + 0.08;
      composer.reset();
    }
    while (nextStep < now + AHEAD_S) {
      const at = nextStep - now;
      for (const n of composer.step(moodNow(), notes)) {
        if (n.v === "hold") {
          voices.release(n.let, at + n.at);
          voices.hold(n.notes, { vol: n.vol, rise: n.rise, at: at + n.at });
        } else if (n.v === "brush") voices.tape("brush", { vol: n.vel, dur: n.dur, rate: n.rate, at: at + n.at, pan: n.pan, from: 0, bus: "music" });
        else voices.strike(n.v, n.midi, n.vel, { at: at + n.at, pan: n.pan, bus: "music", short: n.short });
      }
      nextStep += STEP_S;
    }
  }
  const mood = { riding: false, flow: 0, tube: 0, hush: 0, night: 0 };
  function moodNow() {
    mood.riding = mixed.riding;
    mood.flow = mixed.flow;
    mood.tube = mixed.tube;
    mood.hush = Math.max(mixed.hush, mixed.under);
    mood.night = mixed.night;
    return mood;
  }

  function tick(): void {
    if (disposed) return;
    const next = ctx && graph ? waiting.shift() : undefined;
    if (next) done(next[0], next[1]);
    // Somebody has pressed and the sea is not there yet: hurry.
    else if (recipes.length > 0) work(ctx && !buffers.has("hiss") ? budget * 3 : budget);
    // And while he is still at the door, the map of the coast.
    else ear.prepare(budget);
    if (!ctx || !graph || !voices || !isRunning()) return;
    const now = ctx.currentTime;
    const dt = Math.min(0.25, Math.max(0, now - tickedAt));
    tickedAt = now;
    if (muted) {
      if (now > quietAt) void ctx.suspend().catch(() => {});
      return;
    }
    if (drawn) library.next(needed, urgent);
    try {
      if (now - fedAt > STILL_S) {
        ear.rest(dt, hearing);
        Object.assign(mixed, hearing);
        ashore.rest(dt, mixed, near);
        doing.drag = doing.wheel = 0;
        graph.set(mixed, now);
        shoreParty?.ground.set(near, doing, speaker, now);
        // It stands and waits like everybody else.
        if (running) shoreParty?.moped.ride({ p: running.p, revs: 0, gas: 0 }, afar, now);
      }
      // Gulls keep to the shore, and a roof keeps them out.
      nature.step(now, mixed, voices, near.foot ? (1 - 0.7 * near.hall) * (1 - 0.6 * smooth01(80, 380, near.inland)) : 1);
      if (shoreParty) {
        shoreParty.people.step(now);
        shoreParty.around.step(now, near);
        shoreParty.radio.step(now, near, speaker);
        // A wave that comes down beside him has the floor, whatever is on in his pocket; and in a barrel he is somewhere else.
        speaker.vol *= (1 - 0.4 * Math.min(1, mixed.roar)) * (1 - 0.6 * mixed.tube);
      }
      layMusic(now);
    } catch (e) {
      shrug(e);
    }
  }

  timer = every(tick, TICK_MS);

  return {
    unlock() {
      if (disposed) return;
      asleep = false;
      try {
        if (!ctx) {
          const made = make();
          if (!made) return;
          ctx = made;
          graph = createGraph(ctx, levels, rand);
          const { fx, island: birds, ui } = levels;
          voices = createVoices(ctx, graph.buses, { music: 1, fx, wet: fx, outside: fx, deep: fx, nature: birds, ui, land: fx, radio: levels.radio }, buffers, rand, recorded, lateBy);
          sounds = createSounds(voices, rand);
          // The struck things take a few milliseconds and the press may want one: make sure of them.
          while (recipes.length > 0 && (recipes[0][0] === "marimba" || recipes[0][0] === "kalimba" || recipes[0][0] === "tongue")) work(0);
          for (const [name, tape] of waiting.splice(0)) {
            if (ECHOES.has(name)) waiting.push([name, tape]);
            else done(name, tape);
          }
          // The sea comes up over a second or two, not all at once in somebody's ear.
          graph.volume(muted ? 0 : VOLUME, ctx.currentTime, 0.5);
          graph.music(musicOn ? 1 : 0, ctx.currentTime, 0.5);
          musicAt = musicOn ? 1 : 0;
          if (phone || party.on) comeAshore();
        }
        wakeUp();
      } catch (e) {
        // No sound on this device, or none that works.
        shrug(e);
      }
    },
    get started() {
      return ctx !== null;
    },
    get muted() {
      return muted;
    },
    setMuted(m) {
      if (m === muted) return;
      muted = m;
      if (!ctx || !graph) return;
      graph.volume(m ? 0 : VOLUME, ctx.currentTime, m ? 0.02 : 0.12);
      quietAt = ctx.currentTime + 0.3;
      if (!m) wakeUp();
    },
    setMusic(on) {
      if (on === musicOn) return;
      musicOn = on;
      shoreParty?.radio.allow(on);
      if (!ctx || !graph) return;
      musicAt = on ? 1 : 0;
      graph.music(on ? 1 : 0, ctx.currentTime, on ? 0.6 : 0.25);
      if (!on) voices?.release(0.3);
      nextStep = 0;
    },
    update(frame) {
      drawn = true;
      if (!ctx || !graph || disposed || muted || !isRunning()) return;
      const now = ctx.currentTime;
      try {
        // A sea that stands still is a pause, however often it is drawn: the timer is laying the ride down, and
        // listening to the same moment again would only pick it up.
        if (frame.time !== seaTime) {
          seaTime = frame.time;
          fedAt = now;
          ear.hear(frame, hearing);
          Object.assign(mixed, hearing);
          ashore.hear(frame, mixed, near);
          const p = near.foot || near.land > 0.05 ? comeAshore() : shoreParty;
          // Who sits on a moped does not run, however fast he goes.
          const sits = running !== null && Math.hypot(running.p[0] - near.man[0], running.p[1] - near.man[1], running.p[2] - near.man[2]) < 2.5;
          if (near.foot && !sits) p?.feet.stand(frame, near, now, doing);
          else doing.drag = doing.wheel = 0;
          if (near.foot) motor(frame, Math.min(0.1, frame.dt));
          if (now - turnedAt >= TURN_S) {
            turnedAt = now;
            graph.set(mixed, now);
            p?.ground.set(near, doing, speaker, now);
          }
          if (mixed.boom > 0.03) sound({ k: "boom", size: mixed.boom, away: mixed.boomAway, pan: mixed.boomPan, crack: mixed.boomCrack });
          if (mixed.slap > 0) sound({ k: "slap", size: mixed.slap });
        }
        if (frame.events.length > 0) {
          for (const s of phrase.sing(frame.events, heard)) {
            sound(s);
            if (s.k === "ride-over") {
              composer.resolve();
              if (s.score >= 6.5 && s.made) cheer(eyes(), smooth01(5.5, 9, s.score));
            }
          }
          for (const e of frame.events) if (ASHORE_EVENTS.has(e.k)) happened(e as WalkEvent | LifeEvent | MopedEvent, frame);
        }
      } catch (e) {
        shrug(e);
      }
    },
    play(cue) {
      if (!ctx || disposed || muted) return;
      if (isRunning()) sound(cue);
      else if (!asleep) late = cue;
    },
    land(l) {
      island = l;
      shoreParty?.around.know(l);
      shoreParty?.radio.know(l);
    },
    walls(s) {
      solid = s;
    },
    wear(look) {
      shoes = look.feet;
    },
    radio(station) {
      phone = station;
      (station ? comeAshore() : shoreParty)?.radio.phone(station);
    },
    get onAir() {
      const r = shoreParty?.radio;
      const on = r?.station;
      return r && on ? { station: on, name: STATIONS.find((s) => s.id === on)?.name ?? on, tune: r.tuneName } : null;
    },
    tune: (id, at) => comeAshore()?.radio.tune(id, at ?? null) ?? null,
    party(on, at) {
      party = { on, at: at ?? party.at };
      (on ? comeAshore() : shoreParty)?.radio.party(on, party.at);
    },
    voice(p, kind, who = "en till") {
      if (muted || disposed || !isRunning()) return;
      const at: V3 = [p[0], p[1] + 1.5, p[2]];
      comeAshore()?.people.make(kind, who, spoken(() => at));
    },
    say(who, text, seconds, at) {
      if (muted || disposed || !isRunning()) return;
      comeAshore()?.people.say(who, text, seconds, spoken(typeof at === "function" ? at : () => at));
    },
    crowd(many, how = 1, at) {
      if (muted || disposed || !isRunning()) return;
      cheer(many, how, at);
    },
    people(q) {
      ask = q;
    },
    errands(e) {
      if (!ctx || muted || disposed || !isRunning()) return;
      try {
        shoreParty?.errant.step(e, ctx.currentTime);
      } catch (x) {
        shrug(x);
      }
    },
    moped(m) {
      running = m;
      if (!ctx || muted || disposed || !isRunning()) return;
      try {
        (m ? comeAshore() : shoreParty)?.moped.ride(m, afar, ctx.currentTime);
      } catch (e) {
        shrug(e);
      }
    },
    bump(p, hard) {
      if (muted || disposed || !isRunning()) return;
      comeAshore()?.moped.bump(p, hard, afar);
    },

    sleep() {
      asleep = true;
      late = null;
      if (ctx && ctx.state === "running") void ctx.suspend().catch(() => {});
    },
    wake() {
      asleep = false;
      wakeUp();
    },
    dispose() {
      if (disposed) return;
      disposed = true;
      if (timer !== -1) stop(timer);
      timer = -1;
      recipes.length = 0;
      making = null;
      waiting.length = 0;
      library.close();
      try {
        voices?.silence();
        shoreParty?.ground.end();
        shoreParty?.moped.end();
        graph?.end();
      } catch (e) {
        shrug(e);
      }
      if (ctx) void ctx.close().catch(() => {});
      ctx = null;
      graph = null;
      voices = null;
      sounds = null;
      shoreParty = null;
      buffers.clear();
      recorded.clear();
      lateBy.clear();
    },
  };
}
