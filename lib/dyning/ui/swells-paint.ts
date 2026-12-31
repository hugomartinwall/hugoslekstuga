/**
 * The drawn sea: what stands on the screen while the real one is filled,
 * and what stays there when it cannot be.
 *
 * Swells are cut-outs, the way a stage would do it, but they do not slide
 * past each other: each is born at the horizon and walks towards the eye,
 * growing as it comes. The word stands in the water at one depth of that
 * walk. What is further out is behind it, what is nearer is in front, so
 * every swell that arrives washes up over the letters and drains off them
 * again, and the part of them that is under water is seen through it.
 *
 * This file only draws. It knows nothing of the page: it is handed a 2D
 * context and told the time, so it can run in a worker, where nothing the
 * page is busy with can make it stutter. (ui/swells.ts decides where.)
 */

/** Colours as they are on the screen, 0..255. */
type Rgb = readonly [number, number, number];
type Ramp = readonly (readonly [number, Rgb])[];

/** The sky from the top down: share of the way to the horizon, colour. */
const SKY: Ramp = [
  [0, [17, 84, 98]],
  [0.26, [46, 124, 131]],
  [0.5, [112, 170, 160]],
  [0.7, [186, 204, 172]],
  [0.86, [240, 219, 168]],
  [1, [255, 212, 142]],
];

/** A swell's own colour by how near it is: haze first, then lagoon, then deep. */
const BODY: Ramp = [
  [0, [240, 206, 148]],
  [1, [205, 200, 156]],
  [2, [142, 180, 158]],
  [3, [82, 152, 146]],
  [4, [40, 122, 127]],
  [5, [19, 96, 106]],
  [6, [12, 74, 85]],
  [7, [8, 57, 68]],
  [8, [6, 42, 51]],
];

/** Where light comes through the thin top of it. */
const GLOW: Ramp = [
  [0, [255, 224, 164]],
  [2, [216, 224, 180]],
  [4, [128, 208, 184]],
  [6, [70, 190, 179]],
  [8, [50, 164, 160]],
];

/** Seconds from one swell to the next. */
const PERIOD = 10.5;
/** How many are on their way at once. */
const RIDGES = 8;
/** Each stands this many times further below the horizon than the one behind it. */
const STEP = 1.92;
/** And the furthest this far, as a share of the sea's height on the screen. */
const FIRST = 0.012;
/** How near the word stands: between the sixth swell and the seventh. */
const WORD_AT = 6.05;

/**
 * The island as it stands from two and a half kilometres to the west,
 * read off its own height map: the whole of it, then what is nearer than
 * the summit, then the foothills. Thousandths of the drawing's width.
 */
const ISLAND: readonly (readonly number[])[] = [
  [0, 5, 18, 29, 32, 32, 24, 2, 0, 0, 0, 4, 8, 15, 19, 20, 25, 31, 37, 45, 54, 62, 72, 82, 93, 103, 114, 123, 135, 156, 168, 177, 186, 191, 194, 196, 197, 194, 187, 184, 187, 193, 202, 205, 212, 221, 221, 215, 205, 198, 184, 171, 161, 152, 142, 132, 122, 114, 103, 92, 83, 75, 67, 58, 51, 44, 38, 32, 27, 22, 18, 17, 15, 14, 13, 11, 10, 8, 11, 13, 15, 17, 18, 18, 18, 17, 16, 15, 13, 11, 7, 4, 1, 0],
  [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 4, 8, 15, 19, 20, 25, 31, 37, 45, 54, 62, 72, 82, 93, 103, 114, 123, 135, 156, 168, 177, 186, 191, 194, 196, 197, 194, 187, 184, 182, 182, 181, 176, 174, 174, 173, 177, 176, 164, 158, 152, 143, 134, 126, 115, 108, 99, 90, 83, 75, 66, 60, 54, 47, 41, 35, 30, 25, 21, 18, 17, 15, 14, 13, 11, 10, 8, 11, 13, 15, 17, 18, 18, 18, 17, 16, 15, 13, 11, 7, 4, 1, 0],
  [0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 1, 3, 4, 10, 13, 14, 15, 17, 21, 24, 28, 30, 33, 37, 38, 39, 41, 43, 46, 49, 51, 50, 48, 49, 50, 49, 50, 48, 47, 46, 45, 43, 42, 40, 39, 38, 36, 35, 34, 33, 30, 29, 27, 25, 23, 21, 21, 20, 18, 17, 17, 17, 17, 17, 17, 15, 14, 13, 11, 10, 8, 11, 13, 15, 17, 18, 18, 18, 17, 16, 15, 13, 11, 7, 4, 1, 0],
];

const TAU = Math.PI * 2;
const clamp01 = (v: number): number => (v < 0 ? 0 : v > 1 ? 1 : v);
const smooth = (a: number, b: number, x: number): number => {
  const t = clamp01((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const hash = (n: number): number => {
  const s = Math.sin(n * 127.1 + 3.7) * 43758.5453;
  return s - Math.floor(s);
};

function at(ramp: Ramp, u: number): Rgb {
  let i = 1;
  while (i < ramp.length - 1 && u > ramp[i][0]) i++;
  const [u0, a] = ramp[i - 1];
  const [u1, b] = ramp[i];
  const t = clamp01((u - u0) / (u1 - u0));
  return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
}
const blend = (a: Rgb, b: Rgb, t: number): Rgb => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
const rgba = (c: Rgb, a: number): string => `rgba(${c[0] | 0},${c[1] | 0},${c[2] | 0},${a.toFixed(3)})`;

export type Ctx = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;
type Sheet = HTMLCanvasElement | OffscreenCanvas;

/** The word in the water: a picture of it, where it goes, and its baseline and size, all in CSS px. */
export type Word = { image: ImageBitmap | HTMLCanvasElement | OffscreenCanvas; x: number; y: number; w: number; h: number; base: number; em: number };

export type Moment = {
  /** Seconds. It only grows. */
  time: number;
  dt: number;
  /** How high the near water stands: 0 under the word, 1 washing over it. */
  level: number;
  /** Where the pointer is, CSS px, and how fast it moves, px/s. */
  px: number;
  py: number;
  vx: number;
  vy: number;
  /** 0..1: how much of a pointer there is at all. */
  touch: number;
  /** 0..1: the word is there. */
  word: number;
  /** 0..1: the near water sinks away and the picture lets go. */
  leave: number;
  /** 0 a sea with swell on it, 1 not a wave in sight. */
  flat: number;
};

export type Painter = {
  resize(w: number, h: number, dpr: number): void;
  setWord(word: Word | null): void;
  /** Something dropped in the water at x, CSS px. */
  splash(x: number, size: number): void;
  paint(m: Moment): void;
};

/** A canvas nobody sees, wherever this runs. */
function sheet(w: number, h: number): { can: Sheet; ctx: Ctx } | null {
  const can: Sheet = typeof OffscreenCanvas === "function" ? new OffscreenCanvas(w, h) : document.createElement("canvas");
  can.width = w;
  can.height = h;
  const ctx = can.getContext("2d") as Ctx | null;
  return ctx ? { can, ctx } : null;
}

/** Small water: long thin lights and darks, that repeat both ways. */
function rippleTile(): Sheet | null {
  const w = 512;
  const h = 256;
  const s = sheet(w, h);
  if (!s) return null;
  const lattice = new Float32Array(65536);
  for (let i = 0; i < lattice.length; i++) lattice[i] = hash(i * 1.37 + 5);
  const noise = (x: number, y: number, nx: number, ny: number, seed: number): number => {
    const xi = Math.floor(x);
    const yi = Math.floor(y);
    let u = x - xi;
    let v = y - yi;
    u = u * u * (3 - 2 * u);
    v = v * v * (3 - 2 * v);
    const x0 = ((xi % nx) + nx) % nx;
    const x1 = (x0 + 1) % nx;
    const y0 = (((yi % ny) + ny) % ny) * 211 + seed;
    const y1 = ((((yi + 1) % ny) + ny) % ny) * 211 + seed;
    const a = lattice[(y0 + x0) & 65535];
    const b = lattice[(y0 + x1) & 65535];
    const c = lattice[(y1 + x0) & 65535];
    const d = lattice[(y1 + x1) & 65535];
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  };
  const img = s.ctx.createImageData(w, h);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const u = x / w;
      const v = y / h;
      const bend = noise(u * 5, v * 6, 5, 6, 900) * 1.6;
      const n =
        noise(u * 7, v * 22 + bend * 1.5, 7, 22, 17) * 0.44 + noise(u * 15, v * 47 + bend * 3, 15, 47, 4001) * 0.34 + noise(u * 31, v * 90 + bend * 4, 31, 90, 9007) * 0.22;
      const light = smooth(0.55, 0.8, n);
      const dark = smooth(0.47, 0.24, n);
      const o = (y * w + x) * 4;
      const on = light > dark;
      img.data[o] = on ? 255 : 4;
      img.data[o + 1] = on ? 248 : 40;
      img.data[o + 2] = on ? 228 : 50;
      img.data[o + 3] = (on ? light : dark * 0.8) * 255;
    }
  }
  s.ctx.putImageData(img, 0, 0);
  return s.can;
}

/** Bright flecks, or the soft clouds that uncover them: where both are is a glint. */
function fleckTile(seed: number, many: number, long: readonly [number, number], thick: readonly [number, number], soft: boolean): Sheet | null {
  const n = 256;
  const s = sheet(n, n);
  if (!s) return null;
  const c = s.ctx;
  for (let i = 0; i < many; i++) {
    const x = hash(seed + i * 3.1) * n;
    const y = hash(seed + i * 7.7 + 2) * n;
    const q = hash(seed + i * 5.3 + 9);
    const rx = long[0] + (long[1] - long[0]) * q * q;
    const ry = thick[0] + (thick[1] - thick[0]) * hash(seed + i * 1.9 + 4);
    // Drawn again over the edges, so the tile has none.
    for (const ox of [-n, 0, n]) {
      for (const oy of [-n, 0, n]) {
        if (x + ox < -rx || x + ox > n + rx || y + oy < -ry || y + oy > n + ry) continue;
        c.save();
        c.translate(x + ox, y + oy);
        c.scale(rx, ry);
        if (soft) {
          const g = c.createRadialGradient(0, 0, 0, 0, 0, 1);
          g.addColorStop(0, "rgba(255,255,255,1)");
          g.addColorStop(0.45, "rgba(255,255,255,.7)");
          g.addColorStop(1, "rgba(255,255,255,0)");
          c.fillStyle = g;
        } else c.fillStyle = `rgba(255,${232 - q * 26},${178 - q * 62},1)`;
        c.beginPath();
        c.arc(0, 0, 1, 0, TAU);
        c.fill();
        c.restore();
      }
    }
  }
  return s.can;
}

export function createPainter(ctx: Ctx): Painter {
  let w = 1;
  let h = 1;
  let dpr = 1;
  let word: Word | null = null;
  /** Where the letters are and are not, coarsely: the water leaves a white line where it meets one. */
  let ink: { data: Uint8ClampedArray; w: number; h: number } | null = null;

  // Where things stand, from the size.
  let hz = 0;
  let deep = 1;
  let sunX = 0;
  let sunY = 0;
  let sunR = 0;

  // One crest at a time is worked out here: x is every `gap` px.
  const MOST = 420;
  const xs = new Float32Array(MOST);
  const ys = new Float32Array(MOST);
  const lit = new Float32Array(MOST);

  // The near water's own skin: a row of springs, so a finger can stir it.
  const SKIN = 160;
  const rise = new Float32Array(SKIN + 2);
  const speed = new Float32Array(SKIN + 2);
  let owed = 0;

  // The eye, eased after the pointer: -1..1 both ways.
  let eyeX = 0;
  let eyeY = 0;

  /** The sky does not change: it is painted once for a size, and laid down whole. */
  let sky: { can: Sheet; ctx: Ctx } | null = null;
  let glowSide: CanvasGradient | null = null;
  let rimSide: CanvasGradient | null = null;
  let washSide: CanvasGradient | null = null;

  const ripples = rippleTile();
  const ripplePaint = ripples ? ctx.createPattern(ripples, "repeat") : null;
  const flecks = fleckTile(11, 760, [2.4, 14], [0.55, 1.3], false);
  const covers = fleckTile(47, 74, [14, 50], [4, 14], true);
  // The glints of one swell are made here, then laid on it.
  const glint = sheet(512, 256);
  const fleckPaint = glint && flecks ? glint.ctx.createPattern(flecks, "repeat") : null;
  const coverPaint = glint && covers ? glint.ctx.createPattern(covers, "repeat") : null;
  let aim: CanvasGradient | null = null;
  if (glint) {
    aim = glint.ctx.createLinearGradient(0, 0, 512, 0);
    for (let i = 0; i <= 12; i++) {
      const d = (i / 12) * 2 - 1;
      aim.addColorStop(i / 12, `rgba(255,255,255,${(Math.exp(-d * d * 5.2) - 0.0055).toFixed(3)})`);
    }
  }

  /** One colour across the page, warm where the sun is and cool away from it. */
  const across = (near: string, mid: string, far: string, reach = 0.34): CanvasGradient => {
    const g = ctx.createLinearGradient(0, 0, w, 0);
    const s = clamp01(sunX / w);
    g.addColorStop(0, far);
    g.addColorStop(clamp01(s - reach), mid);
    g.addColorStop(clamp01(s - reach * 0.24), near);
    g.addColorStop(clamp01(s + reach * 0.24), near);
    g.addColorStop(clamp01(s + reach), mid);
    g.addColorStop(1, far);
    return g;
  };

  /** The sun, and its light in the haze: wide along the horizon, close and white around the disc. */
  const paintSky = (): void => {
    const pw = Math.ceil(w * dpr);
    const ph = Math.ceil((hz + 2) * dpr);
    if (!sky || sky.can.width !== pw || sky.can.height !== ph) sky = sheet(pw, ph);
    if (!sky) return;
    const c = sky.ctx;
    c.setTransform(pw / w, 0, 0, ph / (hz + 2), 0, 0);
    const down = c.createLinearGradient(0, 0, 0, hz);
    for (const [s, q] of SKY) down.addColorStop(s, rgba(q, 1));
    c.fillStyle = down;
    c.fillRect(0, 0, w, hz + 2);
    c.save();
    c.translate(sunX, sunY);
    c.save();
    c.scale(1.9, 1);
    let g = c.createRadialGradient(0, 0, 0, 0, 0, h * 0.5);
    g.addColorStop(0, "rgba(255,226,162,.8)");
    g.addColorStop(0.16, "rgba(255,214,140,.46)");
    g.addColorStop(0.42, "rgba(255,206,126,.17)");
    g.addColorStop(1, "rgba(255,206,126,0)");
    c.fillStyle = g;
    c.fillRect(-w, -h, w * 2, h * 2);
    c.restore();
    g = c.createRadialGradient(0, 0, sunR * 0.4, 0, 0, sunR * 5);
    g.addColorStop(0, "rgba(255,246,218,1)");
    g.addColorStop(0.12, "rgba(255,238,196,.86)");
    g.addColorStop(0.34, "rgba(255,222,158,.34)");
    g.addColorStop(1, "rgba(255,214,140,0)");
    c.fillStyle = g;
    c.fillRect(-sunR * 5, -sunR * 5, sunR * 10, sunR * 10);
    g = c.createRadialGradient(0, 0, 0, 0, 0, sunR * 1.06);
    g.addColorStop(0, "rgba(255,255,248,1)");
    g.addColorStop(0.9, "rgba(255,251,236,1)");
    g.addColorStop(1, "rgba(255,248,224,0)");
    c.fillStyle = g;
    c.fillRect(-sunR * 1.1, -sunR * 1.1, sunR * 2.2, sunR * 2.2);
    c.restore();
  };

  const resize = (nw: number, nh: number, nd: number): void => {
    w = Math.max(1, nw);
    h = Math.max(1, nh);
    dpr = nd;
    const tall = h > w * 1.15;
    hz = Math.round(h * (tall ? 0.47 : 0.5));
    deep = h - hz;
    sunX = w * (tall ? 0.7 : 0.785);
    sunR = Math.max(13, Math.min(h * 0.042, w * 0.06));
    sunY = hz - sunR * 1.75;
    paintSky();
    glowSide = across("rgba(255,224,156,1)", "rgba(170,222,192,.8)", "rgba(104,202,186,.6)");
    rimSide = across("rgba(255,248,226,1)", "rgba(255,243,214,.6)", "rgba(230,246,232,.26)");
    washSide = across("rgba(255,204,128,.3)", "rgba(255,204,128,.03)", "rgba(255,204,128,0)", 0.2);
  };

  /** Screen height of a swell this near (0 at the horizon, about 7 at the feet). */
  const place = (u: number): number => hz + deep * FIRST * STEP ** u;

  /** Lay one crest into xs, ys and lit. Returns how many points, and how tall it stands. */
  let tallest = 0;
  const crest = (id: number, u: number, m: Moment): number => {
    const y0 = place(u);
    const below = y0 - hz;
    // Every few swells a bigger one, as in life. Close behind the word it goes over into the near water, which rises.
    const over = smooth(WORD_AT - 0.6, WORD_AT - 0.05, u) * smooth(WORD_AT + 0.4, WORD_AT, u);
    const size = (0.72 + 0.5 * hash(id + 0.5)) * (1 - over * 0.75) * (1 - m.flat * 0.94);
    const high = (below * 0.32 + 1.3) * size;
    tallest = high;
    const scale = below * 4.2 + 15;
    const gap = Math.max(4, Math.min(12, scale / 13));
    const n = Math.min(MOST, Math.ceil(w / gap) + 2);
    const slide = eyeX * below * 0.14;
    const a = hash(id) * 40;
    const b = hash(id + 31) * 40;
    const c = hash(id + 77) * 40;
    const drift = m.time * 0.085;
    // Under the pointer the sea stands up a little to meet it.
    const near = m.touch * Math.exp(-(((y0 - high * 0.5 - m.py) / (50 + below * 0.45)) ** 2)) * (5 + below * 0.13);
    const wide = 60 + below * 0.5;
    const dy = eyeY * below * 0.05 + over * below * 0.12;
    let before = 0;
    for (let i = 0; i < n; i++) {
      const x = i * gap;
      const q = (x + slide - w * 0.5) / scale;
      let s = 0.5 + 0.29 * Math.sin(q * 1.27 + a + drift) + 0.17 * Math.sin(q * 2.71 + b - drift * 1.6) + 0.05 * Math.sin(q * 6.1 + c + drift * 2.9) + 0.018 * Math.sin(q * 14.3 + a - drift * 5);
      s = s < 0 ? 0 : s * Math.sqrt(s) * 1.1;
      const push = near > 0.2 && m.flat < 0.5 ? near * Math.exp(-(((x - m.px) / wide) ** 2)) : 0;
      const y = y0 + dy - s * high - push;
      xs[i] = x;
      ys[i] = y;
      // The side that leans towards the sun takes the light.
      const lean = i === 0 ? 0 : (before - y) / gap;
      const side = Math.max(-1, Math.min(1, (x - sunX) / (w * 0.22)));
      lit[i] = clamp01(0.24 + s * 0.6 + lean * side * 4.2);
      before = y;
    }
    if (n > 1) lit[0] = lit[1];
    return n;
  };

  const trace = (n: number, floor: number): void => {
    ctx.beginPath();
    ctx.moveTo(xs[0], floor);
    for (let i = 0; i < n; i++) ctx.lineTo(xs[i], ys[i]);
    ctx.lineTo(xs[n - 1], floor);
    ctx.closePath();
  };

  /** A band of light hanging from the crest, thick where the sun reaches. */
  const band = (n: number, thick: number): void => {
    ctx.beginPath();
    ctx.moveTo(xs[0], ys[0]);
    for (let i = 1; i < n; i++) ctx.lineTo(xs[i], ys[i]);
    for (let i = n - 1; i >= 0; i--) ctx.lineTo(xs[i], ys[i] + thick * lit[i]);
    ctx.closePath();
    ctx.fill();
  };

  /** Light through the top of a swell: many thin veils, so that none of them shows an edge. */
  const veils = (n: number, high: number, alpha: number, many = 6): void => {
    ctx.fillStyle = glowSide ?? "#fff";
    ctx.globalCompositeOperation = "screen";
    const grow = 15 ** (1 / (many - 1));
    let thick = 0.12;
    for (let i = 0; i < many; i++) {
      ctx.globalAlpha = (alpha * (0.9 - (0.42 * i) / (many - 1))) / many;
      band(n, high * thick);
      thick *= grow;
    }
    ctx.globalCompositeOperation = "source-over";
    ctx.globalAlpha = 1;
  };

  /** The bright edge itself: drawn as a brush would, broad in the light and all but gone out of it. */
  const rim = (n: number, width: number, alpha: number): void => {
    ctx.fillStyle = rimSide ?? "#fff";
    ctx.globalAlpha = alpha;
    ctx.beginPath();
    ctx.moveTo(xs[0], ys[0]);
    for (let i = 1; i < n; i++) ctx.lineTo(xs[i], ys[i]);
    for (let i = n - 1; i >= 0; i--) ctx.lineTo(xs[i], ys[i] + width * (0.3 + lit[i] * 1.5));
    ctx.closePath();
    ctx.fill();
    ctx.globalAlpha = 1;
  };

  /** Lay small water over whatever path is there now. */
  const ripple = (id: number, scale: number, x: number, y: number, alpha: number): void => {
    if (!ripplePaint || alpha < 0.01) return;
    ripplePaint.setTransform(new DOMMatrix([scale * 1.7, 0, 0, scale, x + hash(id + 3) * 900, y]));
    ctx.fillStyle = ripplePaint;
    ctx.globalAlpha = alpha;
    ctx.fill();
    ctx.globalAlpha = 1;
  };

  /** The sun's path on one swell: flecks, seen only where the clouds of the other tile uncover them. */
  const glitter = (id: number, top: number, tall: number, below: number, m: Moment, alpha: number): void => {
    if (!glint || !fleckPaint || !coverPaint || !aim || alpha < 0.02) return;
    const g = glint.ctx;
    const wide = 70 + below * 2.3;
    const k = 512 / wide;
    const gh = Math.min(256, Math.max(4, Math.ceil(tall * k)));
    const s = Math.max(0.2, Math.min(2.6, (0.36 + below * 0.0062) * k));
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalCompositeOperation = "copy";
    fleckPaint.setTransform(new DOMMatrix([s, 0, 0, s, hash(id) * 256 * s, 0]));
    g.fillStyle = fleckPaint;
    g.fillRect(0, 0, 512, gh);
    g.globalCompositeOperation = "destination-in";
    coverPaint.setTransform(new DOMMatrix([s * 1.3, 0, 0, s * 1.3, (hash(id + 8) * 256 + m.time * 9) * s, m.time * 5.5 * s]));
    g.fillStyle = coverPaint;
    g.fillRect(0, 0, 512, gh);
    g.fillStyle = aim;
    g.fillRect(0, 0, 512, gh);
    ctx.save();
    ctx.globalCompositeOperation = "lighter";
    ctx.globalAlpha = alpha;
    ctx.drawImage(glint.can, 0, 0, 512, gh, sunX - eyeX * below * 0.14 - wide / 2, top, wide, gh / k);
    ctx.restore();
  };

  const island = (): void => {
    const wide = Math.min(w * 0.46, h * 0.86, 820);
    const left = Math.min(w * 0.545 - wide / 2, sunX - sunR * 3 - wide) - eyeX * 2.5;
    const tints: readonly [Rgb, Rgb, number][] = [
      [[150, 178, 156], [236, 209, 156], 0.92],
      [[116, 162, 149], [226, 206, 156], 0.94],
      [[84, 144, 139], [198, 196, 154], 0.95],
    ];
    ISLAND.forEach((line, i) => {
      const [top, foot, a] = tints[i];
      const g = ctx.createLinearGradient(0, hz - wide * (i === 2 ? 0.06 : 0.22), 0, hz + 1);
      g.addColorStop(0, rgba(top, a));
      g.addColorStop(0.55, rgba(blend(top, foot, 0.3), a));
      g.addColorStop(1, rgba(foot, a));
      ctx.fillStyle = g;
      const step = wide / (line.length - 1);
      ctx.beginPath();
      ctx.moveTo(left, hz + 1);
      for (let j = 0; j < line.length - 1; j++) {
        const x = left + j * step;
        const y = hz - line[j] * wide * 0.001;
        ctx.quadraticCurveTo(x, y, x + step / 2, hz - (line[j] + line[j + 1]) * wide * 0.0005);
      }
      ctx.lineTo(left + wide, hz + 1);
      ctx.closePath();
      ctx.fill();
    });
  };

  /** Thin cloud, low down: long smears that take the sun's colour. */
  const clouds = (m: Moment): void => {
    for (let i = 0; i < 7; i++) {
      const s = hash(i * 13.7 + 2);
      const s2 = hash(i * 5.9 + 9);
      const y = hz * (0.34 + 0.5 * s);
      const x = ((hash(i * 3.3 + 1) * 1.6 + m.time * 0.0011 * (0.5 + s2)) % 1.6) * w - w * 0.3;
      const long = w * (0.14 + 0.24 * s2);
      const thick = h * (0.005 + 0.013 * hash(i + 71));
      ctx.save();
      ctx.translate(x - eyeX * 3, y);
      ctx.scale(long, thick);
      const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
      g.addColorStop(0, "rgba(255,238,206,.36)");
      g.addColorStop(0.5, "rgba(255,232,194,.15)");
      g.addColorStop(1, "rgba(255,230,188,0)");
      ctx.fillStyle = g;
      ctx.fillRect(-1, -1, 2, 2);
      ctx.restore();
    }
  };

  /** A few birds, far off, in no hurry. */
  const birds = (m: Moment): void => {
    const flock = (m.time * 0.0062 + 0.58) % 1.3;
    ctx.strokeStyle = "rgba(24,84,94,.62)";
    ctx.lineWidth = Math.max(1, Math.min(h, w) * 0.0014);
    ctx.lineCap = "round";
    for (let i = 0; i < 4; i++) {
      const s = hash(i * 9.1 + 4);
      const x = (flock - 0.12 - i * 0.021 - s * 0.012) * w - eyeX * 4;
      const y = hz * (0.62 + 0.045 * Math.sin(m.time * 0.11 + i) - i * 0.016 + s * 0.03);
      const span = Math.min(h, w * 1.3) * (0.0062 + 0.003 * s);
      // Mostly they glide; now and then a few strokes.
      const beat = Math.max(0, Math.sin(m.time * 0.5 + i * 1.3)) ** 6;
      const up = 0.34 + Math.sin(m.time * 9 + i * 2) * 0.42 * beat;
      ctx.beginPath();
      ctx.moveTo(x - span, y - span * up);
      ctx.quadraticCurveTo(x - span * 0.45, y - span * (0.3 + up * 0.5), x, y);
      ctx.quadraticCurveTo(x + span * 0.45, y - span * (0.3 + up * 0.5), x + span, y - span * up);
      ctx.stroke();
    }
    ctx.lineCap = "butt";
  };

  /** Stir the near water: the springs between two frames. */
  const stir = (dt: number): void => {
    owed = Math.min(0.1, owed + dt);
    while (owed > 1 / 120) {
      owed -= 1 / 120;
      for (let i = 1; i <= SKIN; i++) speed[i] = (speed[i] + (rise[i - 1] + rise[i + 1] - 2 * rise[i]) * 0.16 - rise[i] * 0.0011) * 0.992;
      for (let i = 1; i <= SKIN; i++) rise[i] += speed[i];
      rise[0] = rise[1];
      rise[SKIN + 1] = rise[SKIN];
    }
  };

  const skinAt = (x: number): number => {
    const f = clamp01(x / w) * (SKIN - 1) + 1;
    const i = Math.min(SKIN, f | 0);
    return rise[i] + (rise[i + 1] - rise[i]) * (f - i);
  };

  const splash = (x: number, size: number): void => {
    const c = clamp01(x / w) * (SKIN - 1) + 1;
    const wide = Math.max(1.6, (26 / w) * SKIN);
    for (let i = 1; i <= SKIN; i++) speed[i] -= size * Math.exp(-(((i - c) / wide) ** 2));
  };

  /** The near water: where its skin is now. Leaves it in xs and ys. */
  const near = (m: Moment, part: number): { n: number; mean: number } => {
    const em = word ? word.em : Math.min(w * 0.24, h * 0.4);
    const base = word ? word.base : h * 0.82;
    const low = Math.max(base + em * 0.2, h * 0.905);
    const high = base - em * 0.175;
    const e = m.level * m.level * (3 - 2 * m.level);
    // A swell crosses the word's depth once a period: the water is lifted, and drains.
    const since = (((part - (WORD_AT % 1)) % 1) + 1) % 1;
    const over = (Math.exp(-((since / 0.34) ** 2)) + Math.exp(-(((since - 1) / 0.16) ** 2))) * (1 - m.flat);
    const sink = m.leave * m.leave * h * 0.3;
    const mean = low + (high - low) * e - over * em * (0.035 + 0.055 * e) + em * 0.03 + sink - eyeY * 5;
    const gap = Math.max(5, w / (MOST - 4));
    const n = Math.min(MOST, Math.ceil(w / gap) + 2);
    const slide = eyeX * 28;
    for (let i = 0; i < n; i++) {
      const x = i * gap;
      const q = (x + slide) / Math.max(420, w * 0.5);
      const s = Math.sin(q * 2.4 + m.time * 0.34) * 0.5 + Math.sin(q * 5.3 - m.time * 0.52 + 1.7) * 0.24 + Math.sin(q * 11.9 + m.time * 0.9) * 0.07;
      xs[i] = x;
      ys[i] = mean + s * em * 0.055 * (1 - m.flat * 0.85) - skinAt(x);
      lit[i] = clamp01(0.55 - s * 0.45);
    }
    return { n, mean };
  };

  const paint = (m: Moment): void => {
    const lag = 1 - Math.exp(-m.dt * 3.2);
    eyeX += (m.touch * (m.px / w - 0.5) * 2 - eyeX) * lag;
    eyeY += (m.touch * (m.py / h - 0.5) * 2 - eyeY) * lag;

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.globalAlpha = 1;
    ctx.globalCompositeOperation = "source-over";
    if (sky) ctx.drawImage(sky.can, 0, 0, w, hz + 2);
    clouds(m);
    birds(m);
    island();

    // The far water, before the first swell that can be told from it.
    const flat = ctx.createLinearGradient(0, hz, 0, hz + deep * 0.1);
    flat.addColorStop(0, rgba(at(BODY, 0), 1));
    flat.addColorStop(1, rgba(at(BODY, 2), 1));
    ctx.fillStyle = flat;
    ctx.fillRect(0, hz, w, deep);
    // Under the sun the far sea is one sheet of light.
    ctx.save();
    ctx.translate(sunX - eyeX * 3, hz + 1);
    ctx.scale(sunR * 4.6, deep * 0.05);
    const g = ctx.createRadialGradient(0, 0, 0, 0, 0, 1);
    g.addColorStop(0, "rgba(255,246,218,.95)");
    g.addColorStop(0.35, "rgba(255,232,182,.55)");
    g.addColorStop(1, "rgba(255,222,160,0)");
    ctx.fillStyle = g;
    ctx.fillRect(-1, 0, 2, 1);
    ctx.restore();

    const now = m.time / PERIOD;
    const first = Math.floor(now);
    const part = now - first;
    let done = false;

    for (let j = 0; j < RIDGES; j++) {
      const u = j + part;
      const id = first - j;
      // The word's own depth: it is drawn when everything behind it has been.
      if (!done && u > WORD_AT) {
        done = true;
        drawWord(m, part);
      }
      const n = crest(id, u, m);
      const high = tallest;
      const y0 = place(u);
      const below = y0 - hz;
      const born = smooth(0, 0.8, u) * (done ? 1 : 1 - smooth(WORD_AT - 0.42, WORD_AT, u));
      if (done) {
        // It has gone by: from here on it is only a fold in the near water.
        const gone = (1 - smooth(WORD_AT + 0.1, 7.15, u)) * smooth(WORD_AT, WORD_AT + 0.22, u) * (1 - m.leave);
        veils(n, high * 0.7, 0.5 * gone * (1 - m.flat));
        rim(n, 1.1, 0.3 * gone * (1 - m.flat));
        continue;
      }
      // Down to where the next one covers it; the last goes all the way, for the near water is clear.
      const foot = Math.min(h + 12, place(u + 1) + 8);
      const floor = u + 1 > WORD_AT - 0.45 ? h + 12 : foot;
      const body = at(BODY, u);
      ctx.globalAlpha = born;
      const paintBody = ctx.createLinearGradient(0, y0 - high, 0, foot);
      paintBody.addColorStop(0, rgba(blend(body, at(GLOW, u), clamp01(0.26 + 0.07 * u)), 1));
      paintBody.addColorStop(0.3, rgba(body, 1));
      paintBody.addColorStop(1, rgba(at(BODY, u + 0.8), 1));
      ctx.fillStyle = paintBody;
      trace(n, floor);
      ctx.fill();
      ctx.fillStyle = washSide ?? "#fff";
      ctx.globalCompositeOperation = "screen";
      ctx.globalAlpha = born * (0.9 - 0.09 * u);
      ctx.fill();
      ctx.globalCompositeOperation = "source-over";
      ripple(id, Math.max(0.1, below * 0.0062), -eyeX * below * 0.14, y0 + m.time * below * 0.01, born * (0.13 + 0.022 * u));

      // A sea at rest has no edges, only a change of light.
      veils(n, high, born * (1 - 0.5 * m.flat));
      rim(n, Math.max(0.5, Math.min(1.5, below * 0.007)), (0.55 + 0.05 * u) * born * (1 - 0.88 * m.flat));
      glitter(id, y0 - high * 0.55, foot - y0 + high * 0.55, below, m, born);
    }
    if (!done) drawWord(m, part);
  };

  /** The word, and the near water it stands in. */
  function drawWord(m: Moment, part: number): void {
    // A finger through the skin drags it along.
    const wd = word;
    const em = wd ? wd.em : h * 0.36;
    if (m.touch > 0.3 && (Math.abs(m.vx) > 20 || Math.abs(m.vy) > 20)) {
      const skin = wd ? wd.base : h * 0.8;
      const close = Math.exp(-(((m.py - skin) / (h * 0.16)) ** 2));
      const hard = Math.min(1.1, Math.hypot(m.vx, m.vy) / 1500) * close * m.dt * 60;
      if (hard > 0.01) splash(m.px, -hard * 0.8 * (m.vy > 0 ? -0.7 : 1));
    }
    stir(m.dt);
    const { n, mean } = near(m, part);

    if (wd && m.word > 0.002) {
      // Whole device pixels while nothing pulls at it, so the small print stays sharp.
      const pull = eyeX * 9;
      const x = Math.round((wd.x - pull) * dpr) / dpr;
      const lift = (1 - m.word) * wd.em * 0.1 - m.leave * wd.em * 0.06 - eyeY * 3;
      const y = Math.round((wd.y + lift) * dpr) / dpr;
      ctx.save();
      // Over the water, as it is.
      ctx.beginPath();
      ctx.moveTo(-9, -9);
      ctx.lineTo(w + 9, -9);
      ctx.lineTo(w + 9, ys[n - 1]);
      for (let i = n - 1; i >= 0; i--) ctx.lineTo(xs[i], ys[i]);
      ctx.lineTo(-9, ys[0]);
      ctx.closePath();
      ctx.clip();
      ctx.globalAlpha = m.word * (1 - m.leave);
      ctx.drawImage(wd.image, x, y, wd.w, wd.h);
      ctx.restore();

      // Under it, bent: thin slices, each pushed a little sideways by the water over it.
      const top = mean - wd.em * 0.16;
      if (top < y + wd.h) {
        ctx.save();
        trace(n, h + 12);
        ctx.clip();
        const slice = Math.max(2, Math.round(wd.em * 0.011));
        // The picture may have more pixels than the page has.
        const ky = wd.image.height / wd.h;
        for (let sy = Math.max(0, Math.floor(top - y)); sy < wd.h; sy += slice) {
          const d = (y + sy - mean) / wd.em;
          const tall = Math.min(slice, wd.h - sy);
          const bend = Math.sin(sy * 0.085 + m.time * 1.7) * 0.55 + Math.sin(sy * 0.031 - m.time * 1.1) * 0.9;
          const dx = bend * wd.em * 0.011 * smooth(-0.08, 0.12, d);
          ctx.globalAlpha = m.word * (1 - m.leave) * (1 - smooth(0.1, 0.62, d) * 0.7);
          ctx.drawImage(wd.image, 0, sy * ky, wd.image.width, tall * ky, x + dx, y + sy, wd.w, tall + 0.35);
        }
        ctx.restore();
      }
    }

    // The near water itself: clear at the top, nothing to be seen through it further down.
    // It is always dark at the bottom of the page, however low it stands: small words are set there.
    const g = ctx.createLinearGradient(0, mean - em * 0.06, 0, mean + Math.max(h + 12 - mean, em * 0.2));
    g.addColorStop(0, "rgba(58,170,164,.42)");
    g.addColorStop(0.14, "rgba(26,122,128,.58)");
    g.addColorStop(0.38, "rgba(12,76,87,.86)");
    g.addColorStop(0.7, "rgba(8,48,58,.98)");
    g.addColorStop(1, "rgba(6,38,46,1)");
    ctx.globalAlpha = 1;
    ctx.fillStyle = g;
    trace(n, h + 12);
    ctx.fill();
    ripple(3, 1.05, -eyeX * 30 + m.time * 3, mean, 0.12);
    veils(n, Math.min(em * 0.14, (h + 12 - mean) * 0.4), 1 - 0.4 * m.flat, 12);
    rim(n, 1.3, 0.95 - 0.55 * m.flat);

    // White water where it meets a letter: thick in the middle, run out to nothing at the ends.
    if (wd && ink && m.word > 0.5) {
      const kx = ink.w / wd.w;
      const ky = ink.h / wd.h;
      const gap = xs[1] - xs[0];
      const thick = Math.max(1.5, em * 0.0105);
      ctx.fillStyle = "rgba(255,252,244,1)";
      ctx.globalAlpha = (1 - m.leave) * (1 - 0.7 * m.flat);
      ctx.beginPath();
      let from = -1;
      for (let i = 0; i <= n; i++) {
        let hit = false;
        if (i < n) {
          const ix = Math.round((xs[i] - wd.x + eyeX * 9) * kx);
          const iy = Math.round((ys[i] - wd.y + 1) * ky);
          hit = ix >= 0 && iy >= 0 && ix < ink.w && iy < ink.h && ink.data[(iy * ink.w + ix) * 4 + 3] > 90;
        }
        if (hit && from < 0) from = i;
        if (hit || from < 0) continue;
        const a = Math.max(0, from - Math.ceil(9 / gap));
        const b = Math.min(n - 1, i + Math.ceil(8 / gap));
        for (let k = a; k <= b; k++) {
          const t = (k - a) / Math.max(1, b - a);
          const y = ys[k] - thick * Math.sin(Math.PI * t) ** 0.6 * (0.75 + 0.35 * Math.sin(k * 1.9 + m.time * 2.1));
          if (k === a) ctx.moveTo(xs[k], y);
          else ctx.lineTo(xs[k], y);
        }
        for (let k = b; k >= a; k--) {
          const t = (k - a) / Math.max(1, b - a);
          ctx.lineTo(xs[k], ys[k] + thick * Math.sin(Math.PI * t) ** 0.6 * (0.95 + 0.4 * Math.sin(k * 2.7 - m.time * 1.7)));
        }
        ctx.closePath();
        from = -1;
      }
      ctx.fill();
    }
    ctx.globalAlpha = 1;
  }

  return {
    resize,
    setWord(next) {
      word = next;
      ink = null;
      if (!next) return;
      const iw = 384;
      const ih = Math.max(1, Math.round((iw * next.image.height) / next.image.width));
      const s = sheet(iw, ih);
      if (!s) return;
      s.ctx.drawImage(next.image, 0, 0, iw, ih);
      ink = { data: s.ctx.getImageData(0, 0, iw, ih).data, w: iw, h: ih };
    },
    splash,
    paint,
  };
}
