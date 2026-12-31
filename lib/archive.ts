/**
 * Where the archive is.
 *
 * Everything built before the site started over is kept as it was, under
 * app/(archive), and is reached from the memory hall, a page of the new
 * site. The tools and games still have the addresses they always had. The
 * old homepage and the old About page gave theirs up and live in the hall.
 *
 * So the old code never means "/" or "/about": those are the new site's.
 * Whatever in it asks where home is, or goes there, asks here
 * (test/site/two-sites.test.ts).
 */

/** The way out of the archive: where a tool's back key and a game's exit go. */
export const MEMORY_HALL = "/memory-hall";

/** The old homepage: the room, the list, the parkour, the retired notice. */
export const OLD_HOME = "/memory-hall/old-playhouse";

/** The old About page. */
export const OLD_ABOUT = "/memory-hall/old-about";
