/**
 * The people who live here: what the twelve models are, who has a name,
 * what one does at which spot, and at what hours.
 *
 * Nobody is stored anywhere. Who sits where is worked out from the spot and
 * the clock (sim/people), so these tables are all there is to know about
 * them. An hour is told as everywhere else in the game: 0 midnight, 0.25
 * sunrise, 0.5 noon, 0.77 sunset.
 */
import type { SpotKind } from "../land/format";
import type { BoardId, BreakId } from "../types";

/** public/dyning/people.v1.glb, p01 to p12: how tall, and how old. */
export const LOOKS: readonly { id: string; tall: number; age: number; is: string }[] = [
  { id: "p01", tall: 1.72, age: 54, is: "a woman in an apron, sleeves short, paint on it" },
  { id: "p02", tall: 1.75, age: 47, is: "a broad man with a striped shirt, an apron round the waist and a paper boat of a hat" },
  { id: "p03", tall: 1.8, age: 67, is: "an old man with a white beard, a cap and a fishmonger's apron" },
  { id: "p04", tall: 1.67, age: 72, is: "an old woman with a surfer's shoulders, white hair down her back" },
  { id: "p05", tall: 1.35, age: 9, is: "a boy, his cap the wrong way round" },
  { id: "p06", tall: 1.48, age: 12, is: "a girl with a bun" },
  { id: "p07", tall: 1.85, age: 38, is: "a man on holiday: shirt with flowers, sun hat, sunglasses" },
  { id: "p08", tall: 1.86, age: 24, is: "a young man in boardshorts and a tank top" },
  { id: "p09", tall: 1.69, age: 27, is: "a young woman in shorts and a loose T-shirt" },
  { id: "p10", tall: 1.68, age: 39, is: "a round woman in an apron and a headscarf, flour on it" },
  { id: "p11", tall: 1.74, age: 80, is: "a very old man in a white jumper and a captain's cap" },
  { id: "p12", tall: 1.71, age: 33, is: "a woman in a long skirt and a straw hat" },
];
const P = { barbro: 0, goran: 1, olle: 2, gun: 3, pelle: 4, noor: 5, dennis: 6, isak: 7, mei: 8, lena: 9, blom: 10, rut: 11 } as const;

/** How somebody holds himself. */
export type Doing =
  | "stand" | "walk"
  /** On a seat with the feet on the floor; on an edge with the legs hanging; on his back. */
  | "sit" | "edge" | "lie"
  /** The back against a wall; the arms on a rail. */
  | "lean" | "rail"
  | "dance"
  /** Down on one knee. */
  | "kneel"
  /** On a board out on the sea, a leg down either side. */
  | "straddle";

/** What the hands are at meanwhile. */
export type Busy =
  // over something that lies before one: a counter, a bench, a table
  | "counter" | "knead" | "knife" | "plane" | "wheel" | "records" | "cup" | "chess" | "draw" | "drum"
  // with something in the hands
  | "wax" | "rod" | "broom" | "brush" | "guitar" | "paper" | "book" | "glass" | "phone" | "tray" | "hammer" | "wrench" | "net" | "ball" | "boule"
  // and with nothing but the hands
  | "line" | "wash" | "plants" | "seed" | "sand" | "swing" | "shower" | "teach" | "talk" | "listen" | "hips" | "crossed";

/** What one shows for a moment. */
export type Mood = "wave" | "nod" | "clap" | "cheer" | "point" | "laugh" | "wince" | "startled" | "shaka";

/** How likely somebody is to be there, by the hour: points on a line that closes on itself. */
export type Hours = readonly (readonly [day: number, share: number])[];

const H = {
  /** Dawn and dusk: that is when they bite. */
  fish: [[0.02, 0.4], [0.12, 0.6], [0.19, 0.65], [0.24, 0.95], [0.34, 0.85], [0.42, 0.3], [0.62, 0.35], [0.7, 0.75], [0.8, 0.8], [0.88, 0.4], [0.96, 0.35]],
  cafe: [[0.05, 0], [0.28, 0], [0.33, 0.34], [0.42, 0.36], [0.5, 0.52], [0.58, 0.4], [0.66, 0.36], [0.76, 0.3], [0.83, 0.28], [0.9, 0.12], [0.94, 0]],
  /** Open, with somebody behind the counter. */
  shop: [[0.02, 0], [0.235, 0], [0.245, 1], [0.93, 1], [0.94, 0]],
  market: [[0.2, 0], [0.24, 0.8], [0.42, 0.7], [0.52, 0.75], [0.6, 0.35], [0.74, 0.3], [0.79, 0]],
  work: [[0.05, 0.05], [0.2, 0.08], [0.26, 0.4], [0.31, 0.58], [0.44, 0.48], [0.51, 0.35], [0.55, 0.46], [0.7, 0.42], [0.76, 0.16], [0.84, 0.06]],
  sun: [[0.1, 0], [0.3, 0.05], [0.38, 0.32], [0.48, 0.7], [0.62, 0.62], [0.72, 0.34], [0.78, 0.12], [0.82, 0]],
  bath: [[0.1, 0.04], [0.24, 0.12], [0.3, 0.34], [0.42, 0.34], [0.5, 0.45], [0.7, 0.33], [0.8, 0.2], [0.86, 0.06]],
  bench: [[0.02, 0.09], [0.12, 0.12], [0.18, 0.11], [0.26, 0.07], [0.36, 0.1], [0.5, 0.12], [0.68, 0.1], [0.8, 0.1], [0.88, 0.1], [0.96, 0.08]],
  /** The square, its stairs and the quay: there one goes to be among people. */
  heart: [[0.02, 0.12], [0.14, 0.06], [0.24, 0.08], [0.32, 0.26], [0.42, 0.28], [0.52, 0.38], [0.62, 0.32], [0.72, 0.28], [0.8, 0.29], [0.9, 0.24]],
  bar: [[0.02, 0.6], [0.08, 0.45], [0.14, 0.35], [0.2, 0], [0.5, 0.05], [0.62, 0.3], [0.7, 0.68], [0.77, 0.92], [0.92, 0.94], [0.98, 0.75]],
  dance: [[0.02, 0.5], [0.1, 0.12], [0.14, 0], [0.68, 0], [0.73, 0.2], [0.8, 0.7], [0.92, 0.8], [0.98, 0.65]],
  /** Those who make the music: when they play, all of them do. */
  band: [[0.03, 1], [0.05, 0], [0.7, 0], [0.72, 1], [0.99, 1]],
  fire: [[0.03, 0.6], [0.1, 0.3], [0.16, 0], [0.66, 0.05], [0.74, 0.5], [0.8, 0.9], [0.94, 0.8]],
  /** A game with a ball: all of them, or none. */
  ball: [[0.1, 0], [0.3, 0], [0.35, 0.55], [0.45, 0.8], [0.58, 0.75], [0.7, 0.8], [0.78, 0.4], [0.81, 0]],
  child: [[0.1, 0], [0.29, 0], [0.34, 0.36], [0.5, 0.5], [0.68, 0.55], [0.76, 0.3], [0.81, 0]],
  school: [[0.1, 0], [0.3, 0], [0.32, 0.9], [0.58, 0.9], [0.62, 0.5], [0.76, 0.35], [0.8, 0]],
  view: [[0.03, 0.06], [0.11, 0.08], [0.18, 0.1], [0.25, 0.22], [0.32, 0.12], [0.5, 0.13], [0.68, 0.13], [0.77, 0.21], [0.83, 0.18], [0.92, 0.09]],
  /** Two who have stopped in the street. */
  talk: [[0.03, 0.12], [0.16, 0.08], [0.27, 0.2], [0.36, 0.32], [0.5, 0.32], [0.68, 0.33], [0.78, 0.31], [0.88, 0.25], [0.96, 0.15]],
  /** Out on the water: as long as one can see what comes. */
  lineup: [[0.215, 0], [0.225, 1], [0.79, 1], [0.8, 0]],
  /** Behind the counters it is somebody else's morning. */
  baker: [[0.06, 0], [0.12, 0], [0.13, 1], [0.86, 1], [0.87, 0]],
  far: [[0.03, 0.03], [0.2, 0.05], [0.28, 0.11], [0.5, 0.13], [0.72, 0.13], [0.8, 0.12], [0.9, 0.05]],
  always: [[0, 1], [0.99, 1]],
} as const satisfies Record<string, Hours>;

/** There for certain in the hours when the game begins on land (0.36), and else as `then` says. */
function dawn(then: Hours): Hours {
  const at = (d: number): number => {
    const i = then.findIndex((h) => h[0] >= d);
    const b = then[i < 0 ? 0 : i];
    const a = then[(i <= 0 ? then.length : i) - 1];
    const long = (b[0] - a[0] + 1) % 1 || 1;
    return a[1] + ((b[1] - a[1]) * ((d - a[0] + 1) % 1)) / long;
  };
  return [...then.filter((h) => h[0] < 0.25), [0.25, at(0.25)], [0.28, 1], [0.45, 1], [0.48, at(0.48)], ...then.filter((h) => h[0] > 0.48)];
}

/** Which of the twelve may turn up; more than once is more often. */
const L = {
  all: [P.rut, P.rut, P.dennis, P.mei, P.isak, P.blom, P.gun, P.olle, P.lena, P.barbro, P.goran, P.noor, P.pelle],
  cafe: [P.rut, P.rut, P.dennis, P.dennis, P.blom, P.mei, P.lena, P.gun, P.olle, P.isak, P.noor, P.barbro],
  old: [P.blom, P.blom, P.olle, P.olle, P.gun, P.barbro, P.lena, P.rut],
  craft: [P.barbro, P.barbro, P.olle, P.goran, P.lena, P.mei],
  sea: [P.olle, P.olle, P.blom, P.gun, P.isak, P.pelle, P.barbro],
  shop: [P.goran, P.lena, P.barbro, P.olle, P.rut],
  beach: [P.mei, P.isak, P.gun, P.dennis, P.mei, P.isak, P.rut, P.noor, P.pelle],
  swim: [P.isak, P.mei, P.gun, P.isak, P.mei, P.pelle],
  child: [P.pelle, P.noor],
  dance: [P.rut, P.mei, P.isak, P.dennis, P.gun, P.lena, P.goran, P.barbro, P.noor, P.olle, P.blom],
  walk: [P.rut, P.rut, P.dennis, P.blom, P.mei, P.isak, P.gun, P.noor, P.pelle, P.lena, P.olle, P.barbro, P.goran],
  young: [P.mei, P.isak, P.rut, P.noor],
  team: [P.isak, P.mei, P.dennis, P.noor, P.lena, P.gun],
} as const satisfies Record<string, readonly number[]>;

export type Way = {
  busy: Busy | null;
  hours: Hours;
  looks: readonly number[];
  /** How he holds himself, when the place itself does not say. */
  does?: Doing;
  /** Does not get out of anybody's way in a hurry: he is at work, or asleep. */
  calm?: boolean;
  /** Always the first of `looks`, and nobody else near him looks like that: a dance without its drummer is none. */
  one?: boolean;
};

const KINDS: Readonly<Partial<Record<SpotKind, Way>>> = {
  sit: { busy: null, hours: H.bench, looks: L.all },
  lean: { busy: null, hours: H.view, looks: L.all },
  stand: { busy: null, hours: H.view, looks: L.all },
  lie: { busy: null, hours: H.sun, looks: L.beach },
  dance: { busy: null, hours: H.dance, looks: L.dance },
  fish: { busy: "rod", hours: H.fish, looks: L.sea },
  work: { busy: "counter", hours: H.work, looks: L.craft, calm: true },
  play: { busy: null, hours: H.child, looks: L.child },
  eat: { busy: "cup", hours: H.cafe, looks: L.cafe },
  talk: { busy: "talk", hours: H.talk, looks: L.all },
  sell: { busy: "counter", hours: H.shop, looks: L.shop, calm: true },
};

/** What a spot's id or its note says beyond its kind. The first that fits. `k`: only for these kinds. */
const RULES: readonly { is: RegExp; k?: string; way: Partial<Way> }[] = [
  // ---- the shops and those who work
  { is: /kyparen/, way: { busy: "tray", hours: H.cafe.map(([d, s]) => [d, s > 0 ? 1 : 0] as const), looks: [P.goran], one: true } },
  { is: /baren-man/, way: { busy: "counter", hours: H.bar.map(([d, s]) => [d, s > 0.04 ? 1 : 0] as const), looks: [P.mei], one: true } },
  { is: /skalen-bar\b/, way: { busy: "counter", hours: H.bar.map(([d, s]) => [d, s > 0.04 ? 1 : 0] as const), looks: [P.goran], one: true } },
  { is: /bageri/, way: { busy: "knead", hours: H.baker, looks: [P.lena] } },
  { is: /froken|larare/, way: { busy: "teach", hours: H.school, looks: [P.rut] } },
  { is: /portier/, way: { busy: "hips", hours: H.shop, looks: [P.goran] } },
  { is: /radio-host/, way: { busy: "records", hours: H.always, looks: [P.dennis] } },
  { is: /skivor/, way: { busy: "records", hours: H.band, looks: [P.isak], one: true } },
  { is: /dreja/, way: { busy: "wheel", looks: [P.barbro, P.lena] } },
  { is: /hyvlaren|shaping|bathus-bank/, k: "work", way: { busy: "plane", looks: [P.barbro, P.isak, P.olle] } },
  { is: /pensel|målar|malar|maalare/, way: { busy: "brush", looks: [P.barbro, P.olle] } },
  { is: /rens|arbete-fisk|knife|gutting/, way: { busy: "knife", hours: H.market, looks: [P.olle, P.barbro] } },
  { is: /tvatt-\d|wash/, k: "work", way: { busy: "wash", looks: [P.lena, P.barbro, P.rut] } },
  { is: /tv[aä]tt|washing/, k: "work", way: { busy: "line", looks: [P.lena, P.barbro, P.rut] } },
  { is: /nät|n[aä]et|nat\b|nat-lagar|\bnet\b|rope|viken-/, k: "work", way: { busy: "net", does: "kneel", looks: [P.olle, P.barbro] } },
  { is: /verkstad|bygg|tree_work|skor/, k: "work", way: { busy: "hammer", looks: [P.barbro, P.olle, P.goran] } },
  { is: /cykel|moped|lag\b|ingenj|kran|generator/, k: "work", way: { busy: "wrench", looks: [P.barbro, P.olle, P.goran] } },
  { is: /odl|tradg|\bgarden|tomat|akern/, k: "work", way: { busy: "plants", does: "kneel", looks: [P.rut, P.barbro, P.gun] } },
  { is: /duvor/, way: { busy: "seed", looks: [P.blom, P.noor] } },
  { is: /stad\b/, k: "work", way: { busy: "broom", looks: [P.goran, P.barbro] } },
  { is: /pramen/, way: { busy: "hips", looks: [P.olle] } },
  { is: /frukt|torgst|tidningar|rök|rokeri/, k: "work", way: { busy: "counter", hours: H.work, looks: L.shop } },
  // ---- those who play
  { is: /band-tunna/, way: { busy: "drum", does: "stand", hours: H.band, looks: [P.isak], calm: true, one: true } },
  { is: /band-badkar/, way: { busy: "drum", does: "stand", hours: H.band, looks: [P.goran], calm: true, one: true } },
  { is: /band-gitarr/, way: { busy: "guitar", hours: H.band, looks: [P.olle], one: true } },
  { is: /^dans-gitarr/, way: { busy: "guitar", hours: H.band, looks: [P.mei], one: true } },
  { is: /gitarr|guitar|musik/, way: { busy: "guitar", hours: [[0.03, 0.4], [0.08, 0], [0.4, 0.2], [0.6, 0.5], [0.72, 0.95], [0.95, 0.95]], looks: [P.isak, P.olle, P.mei, P.gun] } },
  { is: /schack/, k: "stand", way: { busy: "crossed", hours: H.talk, looks: L.old } },
  { is: /schack/, way: { busy: "chess", hours: H.talk, looks: L.old } },
  { is: /boule/, k: "play", way: { busy: "boule", hours: H.talk, looks: L.old } },
  { is: /boule/, k: "stand", way: { busy: "crossed", hours: H.talk, looks: L.old } },
  { is: /volley|sand-boll/, way: { busy: "ball", hours: H.ball, looks: L.team } },
  { is: /-lek-\d boll/, way: { busy: "ball", hours: H.ball, looks: L.child } },
  { is: /slott/, way: { busy: "sand", does: "kneel", looks: L.child } },
  // A swing without a child is a sad thing.
  { is: /gungan|gunga|swing_small/, way: { busy: "swing", hours: [[0.1, 0], [0.31, 0], [0.33, 0.9], [0.74, 0.9], [0.77, 0.5], [0.81, 0]], looks: L.child } },
  { is: /lina|gym/, way: { busy: null, hours: H.bath, looks: L.young } },
  // ---- those who have time
  { is: /^(torget-(tradet|bank|fontan|kant)|trappan|kaj-(bank|kant)|gata-bank|terrass-bank|bradgarden)/, k: "sit", way: { hours: H.heart } },
  { is: /kikare/, way: { busy: "glass", looks: [P.dennis, P.blom, P.noor, P.rut] } },
  { is: /tidning\b/, way: { busy: "paper", hours: H.bench, looks: L.old } },
  { is: /books|library/, way: { busy: "book", looks: [P.rut, P.noor, P.blom] } },
  // At the hatch where the bottles are read he has nobody to talk to: he waits.
  { is: /^flaskpost-lucka/, way: { busy: "hips" } },
  { is: /draw/, way: { busy: "draw", looks: [P.noor, P.mei, P.rut] } },
  { is: /dusch/, way: { busy: "shower", hours: H.bath, looks: L.swim } },
  { is: /kund|kop\b|automat/, k: "stand", way: { busy: null, hours: H.market.map(([d, s]) => [d, s * 0.7] as const), looks: L.cafe } },
  { is: /kund/, way: { busy: "cup", hours: H.cafe, looks: L.cafe } },
  { is: /baren(?!-dans)|skalen-bar-gast/, way: { busy: "cup", hours: H.bar, looks: L.dance } },
  // The first morning (spots "morgon-…", town_low): they are what one sees from his porch when the game begins on land.
  // So they are there for certain then, and later like everybody else.
  { is: /^morgon-vax/, way: { busy: "wax", hours: dawn(H.work), looks: [P.isak, P.mei] } },
  { is: /^morgon-kaffe/, way: { busy: "cup", hours: dawn(H.bench), looks: [P.rut, P.dennis, P.lena] } },
  { is: /^morgon-fiske/, way: { hours: dawn(H.fish), looks: [P.noor, P.olle, P.barbro] } },
  { is: /^morgon-bad-1/, way: { busy: "talk", does: "stand", hours: dawn(H.bath), looks: [P.mei, P.dennis] } },
  { is: /^morgon-bad/, way: { busy: "talk", does: "stand", hours: dawn(H.bath), looks: [P.dennis, P.pelle, P.isak] } },
  { is: /^morgon-steg/, way: { busy: "book", hours: dawn(H.bench), looks: [P.noor, P.rut, P.pelle] } },
  // Somebody is at last night's fire before his porch too, with coffee.
  { is: /^elden-2\b/, way: { busy: "cup", hours: [[0.03, 0.6], [0.1, 0.3], [0.16, 0], [0.27, 0], [0.29, 1], [0.44, 1], [0.47, 0], [0.66, 0.1], [0.74, 0.5], [0.8, 0.9], [0.94, 0.8]], looks: [P.mei, P.isak] } },
  { is: /^elden-/, way: { busy: null, hours: [[0.03, 0.6], [0.1, 0.3], [0.16, 0], [0.28, 0], [0.35, 0.4], [0.42, 0.15], [0.6, 0], [0.74, 0.5], [0.8, 0.9], [0.94, 0.8]], looks: L.dance } },
  { is: /elden|_fire|-eld\b/, way: { busy: null, hours: H.fire, looks: L.dance } },
  { is: /dans-/, way: { busy: null, hours: H.dance, looks: L.dance } },
  { is: /kallbad|bastu|_bath|dopp|piren|vatten/, way: { busy: null, hours: H.bath, looks: L.swim } },
  { is: /badvakt/, way: { busy: null, hours: H.sun.map(([d, s]) => [d, s > 0.1 ? 1 : 0] as const), looks: [P.isak, P.mei] } },
  { is: /hopp|hylla/, way: { busy: "hips", hours: H.bath, looks: [P.isak, P.pelle] } },
  { is: /solstol|sand-stol|handduk|sol\b|sand-/, way: { busy: null, hours: H.sun, looks: L.beach } },
  { is: /kant/, way: { busy: null, hours: H.bath, looks: L.beach } },
  // The stand over Långdans: whoever sits there has come to see somebody surf.
  { is: /hallen/, way: { busy: null, hours: [[0.1, 0], [0.26, 0.2], [0.4, 0.35], [0.68, 0.5], [0.78, 0.5], [0.84, 0.1]], looks: L.all } },
  { is: /skola/, way: { busy: null, hours: H.school, looks: L.child } },
  { is: /sg-basang|lek\b|katt/, way: { hours: H.child, looks: L.child } },
  { is: /hotell-bord/, way: { busy: "cup", hours: H.cafe, looks: L.cafe } },
  { is: /toppen|rampen|utsikt|bradorna|serpentinen|valvet|aq|fall_|path_|stigen|hallplats|frukten|klippstigen/, way: { hours: H.far, looks: L.walk } },
];

/** What somebody does at this spot, or null when it is not for anybody but the player. */
export function wayOf(k: SpotKind, id: string, note: string | undefined): Way | null {
  const base = KINDS[k];
  if (!base) return null;
  const about = `${id} ${note ?? ""}`.toLowerCase();
  for (const r of RULES) if ((!r.k || r.k === k) && r.is.test(about)) return { ...base, ...r.way };
  return base;
}

/**
 * Those with a name. `who` is what `say` calls him (content/feed.ts, CHATS).
 * `at`: where he is, the first spot the island has; `talks`: the spots that
 * are his as well, wherever he stands. The clothes: over the ones the model
 * has on, or null for those.
 */
export type Named = { who: string; look: number; at: RegExp; talks: RegExp; hours: Hours; busy: Busy | null; wears: Wears | null };
/** Colours, #rrggbb: from the waist up, below it, what he has on his head, and his hair. */
export type Wears = { top?: string; legs?: string; hat?: string; hair?: string };

export const NAMED: readonly Named[] = [
  { who: "Barbro", look: P.barbro, at: /^bradgarden-hon$/, talks: /^(prata-barbro|bradgarden-kassan)$/, hours: H.shop, busy: "counter", wears: null },
  { who: "Glass-Göran", look: P.goran, at: /^glassmannen$/, talks: /^prata-glass$/, hours: H.shop, busy: "counter", wears: null },
  { who: "Fisk-Olle", look: P.olle, at: /^(arbete-fisk-3|prata-fisk)$/, talks: /^prata-fisk$/, hours: [[0.18, 0], [0.19, 1], [0.8, 1], [0.81, 0]], busy: "knife", wears: null },
  { who: "Bagar-Lena", look: P.lena, at: /^(arbete-bageri-2|prata-bageri)$/, talks: /^prata-bageri$/, hours: H.baker, busy: "knead", wears: null },
  { who: "Farmor Gun", look: P.gun, at: /^gun-star$/, talks: /^prata-gun$/, hours: [[0.355, 0], [0.365, 1], [0.635, 1], [0.64, 0], [0.715, 0], [0.72, 1], [0.86, 1], [0.87, 0]], busy: "hips", wears: null },
  { who: "Kapten Blom", look: P.blom, at: /^gata-bank-10$/, talks: /^prata-kapten$/, hours: [[0.27, 0], [0.28, 1], [0.88, 1], [0.89, 0]], busy: null, wears: null },
  { who: "Pelle", look: P.pelle, at: /^sand-slott-1$/, talks: /^prata-pelle$/, hours: [[0.3, 0], [0.31, 1], [0.81, 1], [0.82, 0]], busy: "sand", wears: null },
  { who: "Dennis", look: P.dennis, at: /^kaj-stol-1$/, talks: /^prata-dennis$/, hours: [[0.33, 0], [0.34, 1], [0.84, 1], [0.85, 0]], busy: null, wears: null },
  { who: "Tvätt-Maja", look: P.lena, at: /^arbete-tvätt-1$/, talks: /^prata-tvatt$/, hours: [[0.24, 0], [0.25, 1], [0.8, 1], [0.81, 0]], busy: "line", wears: { top: "#9cc4d8", legs: "#e6e2d6", hat: "#5d8fb0" } },
  { who: "Posten", look: P.rut, at: /^posten-star$/, talks: /^prata-posten$/, hours: [[0.27, 0], [0.28, 1], [0.78, 1], [0.79, 0]], busy: "hips", wears: { top: "#e8c23a", legs: "#2f4f7a", hat: "#e8dcc0" } },
  { who: "Siv and Sven", look: P.gun, at: /^torget-bank-0$/, talks: /^prata-tvillingar$/, hours: [[0.29, 0], [0.3, 1], [0.86, 1], [0.87, 0]], busy: "talk", wears: { top: "#e3b34e", legs: "#8a5f3c", hair: "#e8e2d2" } },
  { who: "Fyrvaktaren", look: P.blom, at: /^fyrvaktaren$/, talks: /^fyrvaktaren$/, hours: H.always, busy: "hips", wears: { top: "#33475c", legs: "#5a4a3a", hat: "#33475c" } },
  { who: "Radio Saltvik", look: P.dennis, at: /^radio-host$/, talks: /^radio-prat$/, hours: H.always, busy: "records", wears: { top: "#c23a34", legs: "#3a3f4a" } },
  { who: "Hotell Utsikten", look: P.goran, at: /^hotell-portier$/, talks: /^hotell-prat$/, hours: H.shop, busy: "hips", wears: { top: "#8c2f3a", legs: "#2b2f3c", hat: "#8c2f3a" } },
  { who: "Fröken Lind", look: P.rut, at: /^skola-froken$/, talks: /^skola-prat$/, hours: H.school.map(([d, s]) => [d, s > 0.2 ? 1 : 0] as const), busy: "teach", wears: { top: "#8a6fae", legs: "#5b4a78", hat: "#e5dcc6" } },
  { who: "Klockar-Anders", look: P.olle, at: /^torn-murare$/, talks: /^torn-prat$/, hours: H.shop, busy: null, wears: { top: "#a8783a", legs: "#4a4038", hat: "#6b4d2c" } },
  { who: "Rut", look: P.rut, at: /^byn-1$/, talks: /^byn-1$/, hours: H.shop, busy: null, wears: null },
  { who: "Björn", look: P.olle, at: /^tree_square_talk$/, talks: /^tree_square_talk$/, hours: H.shop, busy: "hips", wears: { top: "#6d8f3e", legs: "#5a4a34", hat: "#6d5a34" } },
];
/** He who sits beside Siv. */
export const SVEN: Named = { who: "Siv and Sven", look: P.blom, at: /^$/, talks: /^$/, hours: NAMED[10].hours, busy: "listen", wears: { top: "#5f7f9e", legs: "#3c4650", hat: "#7d8a94" } };

/**
 * The line-up: they sit on their boards beyond the break and wait for a
 * better one. `along`: how far from the take-off, on the side where nobody
 * rides, and how much further out than they have to be, m. Farmor Gun is
 * there at first light, and again when the game begins.
 */
export const LINEUP: readonly { id: string; at: BreakId; along: number; out: number; who: string | null; looks: readonly number[]; board: BoardId; hours: Hours }[] = [
  { id: "vag-plask-gun", at: "plask", along: 17, out: 2, who: "Farmor Gun", looks: [P.gun], board: "mormors", hours: [[0.21, 0], [0.22, 1], [0.35, 1], [0.355, 0], [0.64, 0], [0.645, 1], [0.71, 1], [0.715, 0]] },
  { id: "vag-plask-2", at: "plask", along: 25, out: 6, who: null, looks: [P.isak, P.mei], board: "potatisen", hours: H.lineup },
  { id: "vag-plask-3", at: "plask", along: 34, out: 0, who: null, looks: [P.mei, P.dennis, P.rut], board: "lagom", hours: H.lineup },
  { id: "vag-langdans-1", at: "langdans", along: 16, out: 3, who: null, looks: [P.isak, P.mei], board: "blixten", hours: H.lineup },
  { id: "vag-langdans-2", at: "langdans", along: 24, out: 0, who: null, looks: [P.pelle, P.noor], board: "tvillingarna", hours: H.lineup },
  { id: "vag-langdans-3", at: "langdans", along: 33, out: 7, who: null, looks: [P.mei, P.goran, P.olle], board: "sillen", hours: H.lineup },
];

/** Colours the town dresses in. A copy of one of the twelve gets two of them, so that nobody meets himself. */
export const CLOTH: readonly string[] = ["#c14f3c", "#e2b33f", "#2f7c80", "#efe6d2", "#3a5a7d", "#d98a5a", "#7c9a5e", "#d9788c", "#8fb3c4", "#5a4a5e", "#f0ece0", "#b8925a"];
export const TROUSERS: readonly string[] = ["#3a4a57", "#d8cfba", "#5a5046", "#7f9db8", "#efe9dc", "#46544f", "#a4714a", "#2f3a4e"];
export const HATS: readonly string[] = ["#e5d3a8", "#c8573c", "#2f5d7a", "#efe6d2", "#6b7a5a", "#d9a441"];
export const HAIR: readonly string[] = ["#2a1c15", "#4a2f1d", "#8a5a34", "#c79a5a", "#1d1512", "#6b3a22", "#a9a196"];

/** Who strolls, and when. */
export const STROLL = {
  hours: [[0.02, 0.32], [0.1, 0.31], [0.19, 0.3], [0.27, 0.42], [0.36, 0.52], [0.5, 0.52], [0.68, 0.53], [0.79, 0.55], [0.88, 0.48], [0.96, 0.35]] as Hours,
  looks: L.walk as readonly number[],
  /** One for so many metres of walk, m, where there is something going on; in the woods it takes three times as many. */
  each: 126,
  /** How fast they go, m/s, and how much that differs. */
  speed: 1.05,
  spread: 0.32,
  /** How far one goes before he turns round, m. */
  far: 260,
} as const;

/** Distances in metres, times in seconds. */
export const PEOPLE = {
  /** At most so many at once; on a phone it is 24 (game.ts). */
  most: 40,
  /** From where they are drawn at all; and how far off nobody sees somebody come or go. */
  reach: 96,
  hidden: 70,
  /** Whoever waits for him stands there from so many times as far off: he must not turn up before his eyes when he comes at a run. */
  waits: 1.7,
  /** Two of one look are never nearer than this. */
  apart: 12,
  /** How far everybody keeps from where a route runs. */
  clear: 1.2,
  /** A day has so many turns: at each somebody else may sit there. */
  turns: 12,
  /** When they lift their heads: at so many metres, more when he runs, more the more he is talked about. */
  notice: { near: 4, spread: 3, run: 4.5, stoke: 0.7 },
  /** For how long, and how long until the next time. */
  heed: { least: 1.6, most: 4.2, rest: 5, restMost: 15 },
  /** Whoever he runs towards goes aside: that long before, that far from his way, that quick. */
  aside: { ahead: 1.15, wide: 0.95, speed: 2.7 },
  /** How far they see what he does: on land; and from the beach and the pier, out over the water. */
  sees: { land: 45, sea: 260 },
  /** What is worth a pair of hands. */
  worth: { ride: 6.5, dive: 6, trick: 120 },
  /** For how many the party is. */
  party: 20,
} as const;
