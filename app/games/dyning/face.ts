import { Familjen_Grotesk } from "next/font/google";

/**
 * The game's one family, drawn in Stockholm. Every weight from 400 to 700
 * is in the one file, and all its figures are equally wide, which a score
 * that ticks is grateful for.
 *
 * The face for the rest of Latin comes with it and is fetched when a
 * letter asks for it; only the first is fetched ahead, since å, ä and ö
 * are in that. `block`: the title is a third of the page high and stands
 * in water. A moment of sea without a word is better than the word in
 * somebody else's letters.
 */
export const face = Familjen_Grotesk({
  subsets: ["latin"],
  variable: "--dy-face",
  display: "block",
});
