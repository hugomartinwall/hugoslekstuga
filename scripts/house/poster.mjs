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
 * not one of the site's dependencies: `npx playwright install chromium` once,
 * or have it installed globally.
 */

import { execSync } from "node:child_process";
import { mkdir, writeFile } from "node:fs/promises";
import { createRequire } from "node:module";
import { dirname, resolve } from "node:path";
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
  throw new Error("Playwright is not installed: npx playwright install chromium");
}

const WIDE = [1600, 1000];
/** A phone: the picture is as high as the window is when the browser's bars have
 *  slid away, and the words stand where it ends while they are in view. */
const TALL = [393, 745];
const LOW = 659;
const asleep = { lit: 0.16, open: 0, rise: 0 };
const awake = { lit: 1, open: 1, rise: 1 };

/** name, page, window, how the house is, the size and format it is kept in */
const PICTURES = [
  { file: "public/house/poster/house-wide.webp", page: "/", window: WIDE, state: asleep, size: [1600, 1000] },
  { file: "public/house/poster/house-tall.webp", page: "/", window: TALL, state: asleep, size: [860, 1630] },
  { file: "public/house/poster/open-wide.webp", page: "/", window: WIDE, state: awake, size: [1600, 1000] },
  { file: "public/house/poster/open-tall.webp", page: "/", window: TALL, state: awake, size: [860, 1630] },
  { file: "public/house/poster/about-wide.webp", page: "/about", window: WIDE, state: awake, size: [1600, 1000] },
  { file: "public/house/poster/about-tall.webp", page: "/about", window: TALL, state: awake, size: [860, 1630] },
  { file: "public/house/poster/hall-wide.webp", page: "/memory-hall", window: WIDE, state: awake, size: [1600, 1000] },
  { file: "public/house/poster/hall-tall.webp", page: "/memory-hall", window: TALL, state: awake, size: [860, 1630] },
  { file: "public/house/poster/attic-wide.webp", page: "/nowhere", window: WIDE, state: awake, size: [1600, 1000] },
  { file: "public/house/poster/attic-tall.webp", page: "/nowhere", window: TALL, state: awake, size: [860, 1630] },
  { file: "app/opengraph-image.jpg", page: "/", window: [1200, 630], state: awake, size: [1200, 630] },
  { file: "app/apple-icon.png", page: "/", window: [512, 512], state: awake, size: [180, 180], look: "surf" },
];

const browser = await playwright().chromium.launch({
  args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
});

for (const p of PICTURES) {
  if (only && !only.some((o) => p.file.includes(o))) continue;
  const started = Date.now();
  const [width, height] = p.window;
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: p.window === TALL ? 2 : Math.min(1.5, 2400 / Math.max(width, height)) });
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
  const png = await page.evaluate(
    ({ state, look }) => {
      const { dev, view } = window.__house;
      if (look) view(look, look, 0, { l: 0, r: 0, t: 0, b: 0 }, { l: 0, r: 0, t: 0, b: 0 }, true);
      dev.at(21);
      dev.set(state);
      dev.settle(look ? 9 : 4);
      dev.set(state);
      dev.settle(0.05);
      dev.draw();
      return document.querySelector(".stage canvas").toDataURL("image/png");
    },
    { state: p.state, look: p.look },
  );
  const out = resolve(root, p.file);
  await mkdir(dirname(out), { recursive: true });
  const img = sharp(Buffer.from(png.split(",")[1], "base64")).resize(p.size[0], p.size[1], { fit: "cover", kernel: "lanczos3" });
  const data = await (p.file.endsWith(".webp") ? img.webp({ quality: 82, effort: 6 }) : p.file.endsWith(".jpg") ? img.jpeg({ quality: 88, mozjpeg: true }) : img.png({ compressionLevel: 9 })).toBuffer();
  await writeFile(out, data);
  console.log(`${p.file}  ${(data.length / 1024).toFixed(0)} KB  ${((Date.now() - started) / 1000).toFixed(0)} s`);
  await page.close();
}
await browser.close();
