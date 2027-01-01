/**
 * What there is to wear: the ids are the names of the meshes in
 * public/dyning/man.v1.glb (the first tank top, shorts and hair) and
 * wear.v1.glb (the rest), and what a `Look` is made of. One tank top and
 * one pair of shorts are his from the start; everything else hangs in
 * Brädgården with a price on it, in kronor. He reads the tag with the thing
 * itself before him (render/wares.ts): what it says there has to be so.
 */
import type { Look } from "../types";

export type Item = {
  id: string;
  /** As it says on the tag. */
  name: string;
  /** One dry line about it. */
  line: string;
  price: number;
  part: keyof Look;
};

export const WARDROBE: readonly Item[] = [
  { id: "linne", name: "Linne", line: "It has been to more beaches than you have.", price: 0, part: "top" },
  { id: "shorts", name: "Shorts", line: "The knot has held since the ferry.", price: 0, part: "legs" },
  { id: "tshirt", name: "T-shirt", line: "The sun on the chest is a print. The other one is included.", price: 180, part: "top" },
  { id: "skjorta", name: "Skjorta", line: "Thirty-four leaves, five buttons, no hurry.", price: 420, part: "top" },
  { id: "troja", name: "Tröja", line: "For when it drops to twenty-two.", price: 520, part: "top" },
  { id: "vatdrakt", name: "Våtdräkt", line: "Two millimetres between you and a good excuse.", price: 1200, part: "top" },
  { id: "shorts_korall", name: "Shorts, korall", line: "Easy to spot. That is not always the idea.", price: 260, part: "legs" },
  { id: "shorts_rand", name: "Shorts, rand", line: "Horizontal, like the good days.", price: 260, part: "legs" },
  { id: "linnebyxor", name: "Linnebyxor", line: "Rolled twice. Three times is fishing.", price: 480, part: "legs" },
  { id: "jeans", name: "Jeans, avklippta", line: "They used to be trousers. Then came July.", price: 340, part: "legs" },
  { id: "flipflops", name: "Flipflops", line: "They say your name when you walk.", price: 80, part: "feet" },
  { id: "sneakers", name: "Sneakers", line: "For the roofs. Mind the washing.", price: 650, part: "feet" },
  { id: "halmhatt", name: "Halmhatt", line: "Shade for two, if you stand close.", price: 240, part: "head" },
  { id: "keps", name: "Keps", line: "Forwards. We have talked about this.", price: 190, part: "head" },
  { id: "solhatt", name: "Solhatt", line: "Nobody looks good in it. Everybody buys it.", price: 210, part: "head" },
  { id: "solglasogon", name: "Solglasögon", line: "The waves look the same. You do not.", price: 380, part: "eyes" },
  { id: "runda", name: "Runda glasögon", line: "You will be asked about your poems.", price: 450, part: "eyes" },
  { id: "glasogon_sport", name: "Sportglasögon", line: "Fast, also when sitting down.", price: 520, part: "eyes" },
];

/** How his hair can be cut. The first is how he came. */
export const CUTS: readonly Item[] = [
  { id: "surf", name: "Som det blev", line: "Cut by the wind, washed by the sea.", price: 0, part: "hair" },
  { id: "kort", name: "Kort", line: "Dries before you are out of the water.", price: 180, part: "hair" },
  { id: "knut", name: "Knut", line: "Out of the eyes, into the conversation.", price: 120, part: "hair" },
  { id: "buzz", name: "Snagg", line: "Four minutes. No small talk.", price: 150, part: "hair" },
  { id: "langt", name: "Långt", line: "We do not ask how it was so quick.", price: 260, part: "hair" },
];

/** What it can be dyed, #rrggbb. */
export const DYES: readonly { name: string; hex: string }[] = [
  { name: "Solblekt", hex: "#c79a5a" },
  { name: "Halm", hex: "#e2c487" },
  { name: "Kastanj", hex: "#7a4a28" },
  { name: "Mörk", hex: "#3a2618" },
  { name: "Koppar", hex: "#b05a2a" },
  { name: "Salt", hex: "#d9d4ca" },
  { name: "Lagun", hex: "#3f8f96" },
  { name: "Korall", hex: "#e07a68" },
];

const BY_ID = new Map([...WARDROBE, ...CUTS].map((i) => [i.id, i]));
export const itemById = (id: string): Item | undefined => BY_ID.get(id);

/** What he stands in on the ferry. */
export const FIRST_LOOK: Look = { hair: "surf", dye: DYES[0].hex, top: "linne", legs: "shorts", feet: null, head: null, eyes: null };
