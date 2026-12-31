/**
 * The house's two fonts, and where they are. house.css has the same two
 * addresses; the stage asks for the files before the browser has read it.
 *
 * They are Google's own files with the letters of western Europe in them, kept
 * here as they came (both have the SIL Open Font License, and say so inside).
 * Not with next/font: Gasoek One is a Korean family, and that way four fifths
 * of the stylesheet, on every page, were rules for letters nobody here writes.
 *
 * The stamp is the beginning of the file's sha256. A browser keeps the file for
 * good (next.config.ts), so another file needs another stamp, here and there.
 */
export const TYPE = ["/house/type/gasoek.woff2?v=a20eecc8", "/house/type/familjen.woff2?v=5c2a8221"] as const;
