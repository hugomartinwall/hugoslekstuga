import { Familjen_Grotesk, Gasoek_One } from "next/font/google";

/*
 * Two voices. Gasoek One, letters like sawn blocks, for names and nothing
 * else (the same letters hang in the sky over the house), and Familjen
 * Grotesk, a Swedish grotesque, for everything that is said.
 */
const block = Gasoek_One({ variable: "--font-block", subsets: ["latin", "latin-ext"], weight: "400" });
const text = Familjen_Grotesk({ variable: "--font-text", subsets: ["latin", "latin-ext"] });

export const fonts = `${block.variable} ${text.variable}`;
