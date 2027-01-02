/**
 * The still pictures of the house: what a visitor sees while it loads, what
 * they keep if their browser cannot draw it, the share image and the icon
 * for a phone's home screen. They are photographs of the real thing, so run
 * this again when a room, a lamp or a camera has changed.
 *
 *   npm run dev                                  in one terminal
 *   node scripts/house/poster.mjs [address] [only,these]
 *
 * It drives the development build through `window.__house.dev`. Playwright is
 * not one of the site's dependencies: `npm i --no-save playwright && npx
 * playwright install chromium` once, or have it installed globally.
 */

import { execSync } from "node:child_process";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { basename, dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "../..");
const address = process.argv[2] ?? "http://localhost:3000";
const only = process.argv[3]?.split(",");

function playwright() {
  for (const from of [import.meta.url, `file://${execSync("npm root -g").toString().trim()}/`]) {
    try {
      return createRequire(from)("playwright");
    } catch {
      // try the next place
    }
  }
  throw new Error("Playwright is not installed: npm i --no-save playwright && npx playwright install chromium");
}

/** The shapes most windows have: a tablet on its side, a MacBook, and a laptop
 *  with a lower screen. Stage.tsx picks the nearest, and the engine is told how
 *  it was taken (lib/house/stills.json), so that it can begin where it ends. */
const WIDE = [1600, 1000];
const WIDER = [1512, 840];
const WIDEST = [1536, 742];
/** A phone: the picture is as high as the window is when the browser's bars have
 *  slid away, and the words stand where it ends while they are in view. */
const TALL = [393, 745];
const LOW = 659;
/** On the front page the house is asleep at first. On a page further in it is lit,
 *  but only the room the page is in has come: the others are behind their doors. */
const asleep = { lit: 0.16, open: 0, rise: 0 };
const lit = { lit: 1, open: 0, rise: 0 };
const awake = { lit: 1, open: 1, rise: 1 };
/** The house turns a little to and fro by itself. At this second it is where it
 *  is when somebody first sees it (`yaw.target` in the engine). */
const MIDDLE = Math.PI / 0.17;

const SHAPES = [
  { name: "wide", window: WIDE, size: [1600, 1000] },
  { name: "wider", window: WIDER, size: [1800, 1000] },
  { name: "widest", window: WIDEST, size: [1904, 920] },
  // a tablet and a phone on their side: they draw a lighter house, with fewer flowers and everything sharp
  { name: "wide-light", window: WIDE, size: [1600, 1000], finger: true },
  { name: "widest-light", window: WIDEST, size: [1904, 920], finger: true },
  { name: "tall", window: TALL, size: [860, 1630] },
];
/** what each still picture is of, and how the house is in it */
const STILLS = [
  { name: "house", page: "/", state: asleep },
  { name: "open", page: "/", state: awake },
  { name: "about", page: "/about", state: { ...lit, room: "workshop" } },
  { name: "hall", page: "/memory-hall", state: lit },
  { name: "attic", page: "/nowhere", state: lit },
];
/** file, page, window, how the house is, the size and format it is kept in */
const PICTURES = [
  ...STILLS.flatMap((s) => SHAPES.map((k) => ({ file: `public/house/poster/${s.name}-${k.name}.webp`, page: s.page, window: k.window, finger: k.finger, state: s.state, size: k.size }))),
  { file: "app/opengraph-image.jpg", page: "/", window: [1200, 630], state: awake, size: [1200, 630] },
  { file: "app/apple-icon.png", page: "/", window: [512, 512], state: awake, size: [180, 180], look: "surf" },
];

/** How each of them was taken: the stop, the window's shape, and the room for the words. */
const notes = resolve(root, "lib/house/stills.json");
const taken = await readFile(notes, "utf8").then(JSON.parse, () => ({}));

const browser = await playwright().chromium.launch({
  args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
});

for (const p of PICTURES) {
  if (only && !only.some((o) => p.file.includes(o))) continue;
  const started = Date.now();
  const [width, height] = p.window;
  const page = await browser.newPage({ viewport: { width, height }, hasTouch: !!p.finger, isMobile: !!p.finger, deviceScaleFactor: p.window === TALL ? 2 : Math.min(1.5, 2400 / Math.max(width, height)) });
  page.on("pageerror", (e) => console.error(String(e)));
  if (p.window === TALL) {
    await page.addInitScript((low) => {
      const bars = new CSSStyleSheet();
      bars.replaceSync(`.stage .low { height: ${low}px }`);
      document.adoptedStyleSheets.push(bars);
    }, LOW);
  }
  await page.goto(address + p.page, { waitUntil: "load" });
  await page.waitForFunction(() => window.__house, null, { timeout: 60_000, polling: 200 });
  await page.evaluate(() => window.__house.dev.hold()); // the clock stands still while the rooms arrive: drawing them takes seconds here
  await page.waitForFunction(() => window.__house.dev.stats().all, null, { timeout: 170_000, polling: 500 });
  const { png, asked } = await page.evaluate(
    ({ state, look, middle }) => {
      const { dev, view } = window.__house;
      const pose = () => {
        dev.set(state);
        if (state.room) dev.opened[state.room].set(1);
      };
      if (look) view(look, look, 0, { l: 0, r: 0, t: 0, b: 0 }, { l: 0, r: 0, t: 0, b: 0 }, true);
      const wait = look ? 9 : 4;
      dev.at(middle - wait);
      pose();
      dev.settle(wait);
      pose();
      dev.settle(0.05);
      dev.draw();
      return { png: document.querySelector(".stage canvas").toDataURL("image/png"), asked: dev.asked() };
    },
    { state: p.state, look: p.look, middle: MIDDLE },
  );
  const out = resolve(root, p.file);
  await mkdir(dirname(out), { recursive: true });
  const img = sharp(Buffer.from(png.split(",")[1], "base64")).resize(p.size[0], p.size[1], { fit: "cover", kernel: "lanczos3" });
  const data = await (p.file.endsWith(".webp") ? img.webp({ quality: 82, effort: 6 }) : p.file.endsWith(".jpg") ? img.jpeg({ quality: 88, mozjpeg: true }) : img.png({ compressionLevel: 9 })).toBuffer();
  await writeFile(out, data);
  if (p.file.endsWith(".webp")) {
    taken[basename(p.file, ".webp")] = JSON.parse(JSON.stringify(asked, (_, v) => (typeof v === "number" ? Number(v.toFixed(5)) : v)));
    const lines = STILLS.flatMap((s) => SHAPES.map((k) => `${s.name}-${k.name}`)).filter((n) => taken[n]).map((n) => `  "${n}": ${JSON.stringify(taken[n])}`);
    await writeFile(notes, `{\n${lines.join(",\n")}\n}\n`);
  }
  console.log(`${p.file}  ${(data.length / 1024).toFixed(0)} KB  ${((Date.now() - started) / 1000).toFixed(0)} s`);
  await page.close();
}
await browser.close();
