/**
 * The shape of one wave, from a swell in deep water to spent white water.
 *
 * A wave is drawn as a line of water seen from the side. `sigma` names a
 * bit of that water by where it rests: positive ahead of the crest,
 * negative behind it, 0 the tip of the lip. Each key below says where every
 * bit is at one moment of the break (`B`, see scripts/dyning/swell.py), so
 * the surface can fold over itself: two bits with different sigma may stand
 * above each other, and the space between them is the barrel.
 *
 * The tube follows what is measured in plunging waves: close to an ellipse
 * with axes 1 : sqrt(3), leaning about 60 degrees (New, 1983), its lip in
 * free fall from the crest.
 *
 * Units: heights and reaches are shares of the wave's height H. Rest
 * positions are in widths W; where it breaks W is close to H.
 */

export const SIGMA_MAX = 4.5;
export const B_MIN = -1;
export const B_MAX = 5;
export const PROFILE_W = 256;
export const PROFILE_H = 96;

/** Floats per texel: reach (x - sigma), height, water in the light's way, white water. */
export const PROFILE_CH = 4;
/** And of the slope tables: how fast reach and height change with sigma. */
export const SLOPE_CH = 2;

/**
 * Where the bits of water that carry the shape rest. Their spacing is the
 * water's own speed through the wave: seen from the wave, the sea runs at
 * it with speed c, climbs the face a little slower than that (what it
 * gains in height it has paid for) and is thrown fast along the lip. A
 * board must fall as fast as the face climbs, so these numbers decide how
 * much of its speed is left for going down the line.
 */
const KNOTS = [
  4.5, 3.47, 2.86, 2.37, 1.97, 1.58, 1.29, 1.05, 0.84, 0.64, 0.43, 0.27, 0.125, 0, -0.07, -0.16, -0.3, -0.5, -0.8, -1.3, -2.1, -3.2, -4.5,
];
/** The same bits by plain name, for writing the white water down: about their distance ahead of the lip in a wave just breaking. */
const NAMES = [
  4.5, 3.2, 2.4, 1.8, 1.35, 1.0, 0.78, 0.6, 0.46, 0.34, 0.24, 0.15, 0.07, 0, -0.07, -0.16, -0.3, -0.5, -0.8, -1.3, -2.1, -3.2, -4.5,
];

type Key = { b: number; x: number[]; y: number[]; foam: number[] };

const none = KNOTS.map(() => 0);

/** A swell: a rounded crest and a shallow trough on each side, its water drawn in towards the crest. */
function swell(lean: number, sharp: number): Pick<Key, "x" | "y"> {
  const x: number[] = [];
  const y: number[] = [];
  for (const s of KNOTS) {
    const front = s > 0 ? 1 + lean * 0.9 : 1 - lean * 0.12;
    const u = s * front * sharp;
    const crest = 1 / Math.cosh(u * 0.98) ** 2;
    const fore = Math.exp(-(((s - 1.95 / front) / 0.95) ** 2));
    const aft = Math.exp(-(((s + 2.3) / 1.05) ** 2));
    const edge = 1 - Math.min(1, Math.max(0, (Math.abs(s) - 3.2) / 1.3)) ** 2;
    y.push((0.8 * crest - 0.2 * fore - 0.13 * aft) * edge);
    x.push(s - 0.16 * s * Math.exp(-s * s * 0.6) * edge + lean * 0.34 * crest);
  }
  return { x, y };
}

const f = (pairs: [number, number][]): number[] =>
  NAMES.map((s) => {
    // pairs run from ahead (large sigma) to behind
    if (s >= pairs[0][0]) return pairs[0][1];
    for (let i = 1; i < pairs.length; i++) {
      if (s >= pairs[i][0]) {
        const [s0, v0] = pairs[i - 1];
        const [s1, v1] = pairs[i];
        return v0 + ((v1 - v0) * (s0 - s)) / (s0 - s1);
      }
    }
    return pairs[pairs.length - 1][1];
  });

/** The hollow break: the lip is thrown clear, lands, and holds a tube open. */
const PLUNGE: Key[] = [
  { b: -1, ...swell(0, 1), foam: none },
  { b: -0.55, ...swell(0.35, 1.02), foam: none },
  {
    b: -0.2,
    x: [4.5, 3.22, 2.46, 1.88, 1.42, 1.06, 0.84, 0.68, 0.57, 0.49, 0.43, 0.38, 0.33, 0.28, 0.22, 0.13, 0.0, -0.19, -0.5, -1.05, -1.95, -3.15, -4.5],
    y: [0, -0.04, -0.12, -0.18, -0.19, -0.14, -0.05, 0.08, 0.22, 0.36, 0.48, 0.58, 0.66, 0.72, 0.76, 0.785, 0.79, 0.76, 0.66, 0.45, 0.17, 0.01, 0],
    foam: none,
  },
  {
    b: 0,
    x: [4.5, 3.24, 2.5, 1.92, 1.45, 1.04, 0.79, 0.63, 0.54, 0.5, 0.485, 0.49, 0.51, 0.54, 0.5, 0.42, 0.29, 0.09, -0.24, -0.8, -1.72, -3.02, -4.5],
    y: [0, -0.04, -0.12, -0.19, -0.22, -0.2, -0.13, 0.0, 0.15, 0.31, 0.46, 0.58, 0.675, 0.735, 0.765, 0.785, 0.785, 0.755, 0.665, 0.475, 0.2, 0.03, 0],
    foam: f([[0.12, 0], [0.03, 0.25], [0, 0.6], [-0.05, 0.3], [-0.14, 0]]),
  },
  {
    b: 0.33,
    x: [4.5, 3.24, 2.5, 1.91, 1.43, 1.01, 0.75, 0.56, 0.45, 0.4, 0.41, 0.52, 0.72, 0.93, 0.86, 0.68, 0.45, 0.17, -0.2, -0.78, -1.71, -3.02, -4.5],
    y: [0, -0.035, -0.115, -0.19, -0.23, -0.225, -0.165, -0.05, 0.09, 0.26, 0.43, 0.58, 0.655, 0.635, 0.715, 0.775, 0.8, 0.775, 0.68, 0.485, 0.205, 0.03, 0],
    foam: f([[0.12, 0], [0.04, 0.35], [0, 0.95], [-0.05, 0.55], [-0.16, 0.05], [-0.3, 0]]),
  },
  {
    b: 0.68,
    x: [4.5, 3.24, 2.5, 1.9, 1.42, 0.99, 0.71, 0.5, 0.36, 0.32, 0.38, 0.62, 0.95, 1.25, 1.2, 0.98, 0.66, 0.3, -0.12, -0.74, -1.7, -3.02, -4.5],
    y: [0, -0.03, -0.11, -0.185, -0.235, -0.24, -0.19, -0.08, 0.08, 0.27, 0.46, 0.605, 0.575, 0.28, 0.44, 0.66, 0.775, 0.785, 0.7, 0.5, 0.21, 0.03, 0],
    foam: f([[0.12, 0], [0.05, 0.3], [0, 1], [-0.06, 0.6], [-0.18, 0.15], [-0.35, 0]]),
  },
  {
    b: 1,
    x: [4.5, 3.24, 2.5, 1.9, 1.42, 0.98, 0.68, 0.45, 0.31, 0.28, 0.38, 0.72, 1.16, 1.5, 1.48, 1.24, 0.84, 0.42, -0.05, -0.7, -1.68, -3.02, -4.5],
    y: [0, -0.03, -0.1, -0.18, -0.235, -0.245, -0.2, -0.09, 0.08, 0.28, 0.475, 0.605, 0.43, -0.2, 0.08, 0.47, 0.725, 0.79, 0.72, 0.52, 0.22, 0.03, 0],
    foam: f([[2.3, 0], [1.75, 0.5], [1.4, 0.55], [1.15, 0.1], [0.9, 0], [0.12, 0], [0.05, 0.35], [0, 1], [-0.07, 0.7], [-0.2, 0.25], [-0.4, 0]]),
  },
  {
    b: 1.5,
    x: [4.5, 3.26, 2.56, 2.02, 1.5, 1.0, 0.68, 0.44, 0.3, 0.27, 0.37, 0.72, 1.2, 1.56, 1.6, 1.38, 0.96, 0.5, 0.0, -0.67, -1.66, -3.02, -4.5],
    y: [0, -0.01, 0.0, 0.04, -0.17, -0.245, -0.2, -0.09, 0.07, 0.265, 0.45, 0.575, 0.43, -0.21, 0.1, 0.44, 0.68, 0.76, 0.71, 0.52, 0.22, 0.03, 0],
    foam: f([[3.0, 0], [2.4, 0.85], [1.8, 1], [1.4, 0.8], [1.1, 0.2], [0.85, 0], [0.13, 0], [0.05, 0.4], [0, 1], [-0.08, 0.85], [-0.22, 0.4], [-0.5, 0.05], [-0.7, 0]]),
  },
  {
    b: 2,
    x: [4.5, 3.3, 2.64, 2.14, 1.6, 1.05, 0.72, 0.49, 0.36, 0.34, 0.45, 0.8, 1.26, 1.62, 1.7, 1.5, 1.08, 0.6, 0.07, -0.62, -1.64, -3.02, -4.5],
    y: [0, 0.0, 0.05, 0.13, -0.1, -0.23, -0.19, -0.09, 0.05, 0.22, 0.38, 0.49, 0.38, -0.12, 0.17, 0.42, 0.62, 0.71, 0.68, 0.51, 0.22, 0.03, 0],
    foam: f([[3.2, 0], [2.6, 0.95], [1.4, 1], [1.05, 0.5], [0.7, 0.2], [0.4, 0.15], [0.12, 0.4], [0, 1], [-0.1, 0.95], [-0.3, 0.7], [-0.7, 0.2], [-1.1, 0]]),
  },
  {
    b: 2.5,
    x: [4.5, 3.34, 2.72, 2.26, 1.9, 1.5, 1.24, 1.06, 0.98, 0.97, 1.02, 1.16, 1.34, 1.5, 1.52, 1.38, 1.1, 0.7, 0.2, -0.48, -1.55, -2.98, -4.5],
    y: [0, 0.0, 0.05, 0.14, 0.1, 0.02, 0.06, 0.13, 0.2, 0.28, 0.35, 0.41, 0.4, 0.3, 0.4, 0.5, 0.58, 0.63, 0.61, 0.48, 0.22, 0.03, 0],
    foam: f([[3.3, 0], [2.7, 1], [0.0, 1], [-0.5, 0.95], [-1.1, 0.5], [-1.8, 0]]),
  },
  {
    b: 3,
    x: [4.5, 3.3, 2.68, 2.28, 2.04, 1.88, 1.79, 1.71, 1.64, 1.58, 1.52, 1.46, 1.4, 1.34, 1.27, 1.18, 1.03, 0.79, 0.42, -0.24, -1.42, -2.92, -4.5],
    y: [0, 0.0, 0.01, 0.05, 0.12, 0.2, 0.26, 0.32, 0.365, 0.4, 0.43, 0.455, 0.475, 0.495, 0.515, 0.535, 0.55, 0.55, 0.52, 0.42, 0.22, 0.05, 0],
    foam: f([[3.0, 0], [2.2, 1], [-0.7, 1], [-1.4, 0.7], [-2.2, 0.1], [-2.8, 0]]),
  },
  {
    b: 3.8,
    x: [4.5, 3.22, 2.5, 2.02, 1.72, 1.5, 1.37, 1.26, 1.17, 1.09, 1.02, 0.95, 0.88, 0.82, 0.75, 0.66, 0.52, 0.31, -0.02, -0.6, -1.62, -2.98, -4.5],
    y: [0, 0.0, 0.03, 0.1, 0.19, 0.29, 0.36, 0.42, 0.465, 0.505, 0.535, 0.56, 0.58, 0.595, 0.61, 0.62, 0.62, 0.6, 0.55, 0.42, 0.19, 0.03, 0],
    foam: f([[2.6, 0], [1.9, 0.9], [-0.4, 0.9], [-1.3, 0.5], [-2.2, 0.05], [-2.6, 0]]),
  },
  { b: 5, ...swell(0, 1), foam: none },
];

/** The soft break: the crest crumbles down the face, no lip. */
const SPILL: Key[] = [
  { b: -1, ...swell(0, 1), foam: none },
  { b: -0.4, ...swell(0.4, 1.02), foam: none },
  {
    b: 0,
    x: [4.5, 3.22, 2.46, 1.9, 1.48, 1.14, 0.93, 0.76, 0.64, 0.54, 0.46, 0.39, 0.33, 0.27, 0.21, 0.12, -0.01, -0.2, -0.5, -1.05, -1.95, -3.15, -4.5],
    y: [0, -0.03, -0.1, -0.16, -0.17, -0.12, -0.04, 0.08, 0.21, 0.34, 0.46, 0.57, 0.65, 0.71, 0.75, 0.775, 0.78, 0.75, 0.65, 0.44, 0.17, 0.01, 0],
    foam: f([[0.2, 0], [0.06, 0.5], [0, 0.9], [-0.1, 0.5], [-0.3, 0]]),
  },
  {
    b: 1,
    x: [4.5, 3.22, 2.48, 1.94, 1.55, 1.24, 1.05, 0.9, 0.79, 0.7, 0.62, 0.55, 0.48, 0.42, 0.35, 0.26, 0.12, -0.09, -0.42, -0.99, -1.91, -3.13, -4.5],
    y: [0, -0.02, -0.08, -0.13, -0.13, -0.07, 0.02, 0.14, 0.26, 0.38, 0.48, 0.56, 0.62, 0.66, 0.69, 0.715, 0.725, 0.705, 0.63, 0.45, 0.19, 0.02, 0],
    foam: f([[0.75, 0], [0.5, 0.6], [0.2, 1], [-0.1, 1], [-0.4, 0.6], [-0.9, 0.1], [-1.2, 0]]),
  },
  {
    b: 2,
    x: [4.5, 3.24, 2.54, 2.04, 1.72, 1.46, 1.3, 1.17, 1.06, 0.97, 0.89, 0.82, 0.75, 0.69, 0.62, 0.53, 0.39, 0.18, -0.15, -0.77, -1.76, -3.07, -4.5],
    y: [0, -0.01, -0.03, -0.04, 0.0, 0.1, 0.19, 0.28, 0.36, 0.43, 0.49, 0.53, 0.565, 0.59, 0.61, 0.63, 0.64, 0.625, 0.57, 0.43, 0.2, 0.03, 0],
    foam: f([[1.9, 0], [1.3, 0.8], [0.8, 1], [-0.4, 1], [-1.0, 0.6], [-1.8, 0.1], [-2.2, 0]]),
  },
  { b: 3, x: PLUNGE[10].x, y: PLUNGE[10].y, foam: PLUNGE[10].foam },
  { b: 3.8, x: PLUNGE[11].x, y: PLUNGE[11].y, foam: PLUNGE[11].foam },
  { b: 5, ...swell(0, 1), foam: none },
];

/** sigma of a texel column: fine around the lip, coarse far away. */
export function sigmaOfU(u: number): number {
  const v = u * 2 - 1;
  return Math.sign(v) * v * v * SIGMA_MAX;
}
export function uOfSigma(s: number): number {
  const a = Math.min(1, Math.abs(s) / SIGMA_MAX);
  return 0.5 + 0.5 * Math.sign(s) * Math.sqrt(a);
}

/** Cubic through uneven knots, with slopes limited so it never overshoots a turn it was not given. */
function cubic(xs: number[], ys: number[], x: number): number {
  const n = xs.length;
  const up = xs[1] > xs[0];
  let i = 0;
  while (i < n - 2 && (up ? x > xs[i + 1] : x < xs[i + 1])) i++;
  const slope = (j: number): number => {
    if (j <= 0) return (ys[1] - ys[0]) / (xs[1] - xs[0]);
    if (j >= n - 1) return (ys[n - 1] - ys[n - 2]) / (xs[n - 1] - xs[n - 2]);
    const h0 = xs[j] - xs[j - 1];
    const h1 = xs[j + 1] - xs[j];
    const d0 = (ys[j] - ys[j - 1]) / h0;
    const d1 = (ys[j + 1] - ys[j]) / h1;
    const m = (d0 * h1 + d1 * h0) / (h0 + h1);
    const lim = 3 * Math.min(Math.abs(d0), Math.abs(d1)) + 0.35 * Math.max(Math.abs(d0), Math.abs(d1));
    return Math.max(-lim, Math.min(lim, m));
  };
  const h = xs[i + 1] - xs[i];
  const t = Math.min(1, Math.max(0, (x - xs[i]) / h));
  const m0 = slope(i) * h;
  const m1 = slope(i + 1) * h;
  const t2 = t * t;
  const t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * m1;
}

/**
 * Half way to the next wave this one ends and that one begins: the shape is
 * flat there, or there is a step in the sea, all along the line where they
 * meet. A swell is so wide that this lies at sigma 3.45; as it stands up
 * (or has died: the end of the break) it narrows, and the line moves out.
 */
function seamAt(b: number): number {
  const s = (lo: number, hi: number): number => {
    const t = Math.min(1, Math.max(0, (b - lo) / (hi - lo)));
    return t * t * (3 - 2 * t);
  };
  return 3.44 + (SIGMA_MAX - 3.44) * s(-0.95, -0.5) * (1 - s(4, 5));
}

function bake(keys: Key[]): { shape: Float32Array; slope: Float32Array } {
  const out = new Float32Array(PROFILE_W * PROFILE_H * PROFILE_CH);
  const slope = new Float32Array(PROFILE_W * PROFILE_H * SLOPE_CH);
  const bs = keys.map((k) => k.b);
  // Each knot's own path through the break first, then the line through the knots.
  const px = new Array<number>(KNOTS.length);
  const py = new Array<number>(KNOTS.length);
  const pf = new Array<number>(KNOTS.length);
  const col = keys.map(() => 0);
  const xs = new Float32Array(PROFILE_W);
  const ys = new Float32Array(PROFILE_W);
  for (let j = 0; j < PROFILE_H; j++) {
    const b = B_MIN + ((B_MAX - B_MIN) * j) / (PROFILE_H - 1);
    for (let i = 0; i < KNOTS.length; i++) {
      for (let k = 0; k < keys.length; k++) col[k] = keys[k].x[i];
      px[i] = cubic(bs, col, b);
      for (let k = 0; k < keys.length; k++) col[k] = keys[k].y[i];
      py[i] = cubic(bs, col, b);
      for (let k = 0; k < keys.length; k++) col[k] = keys[k].foam[i];
      pf[i] = Math.min(1, Math.max(0, cubic(bs, col, b)));
    }
    const seam = seamAt(b);
    const left = (s: number): number => {
      const t = Math.min(1, Math.max(0, (Math.abs(s) - seam + 0.85) / 0.85));
      return 1 - t * t * (3 - 2 * t);
    };
    const across = (s: number): number => s + (cubic(KNOTS, px, s) - s) * left(s);
    const up = (s: number): number => cubic(KNOTS, py, s) * left(s);
    for (let i = 0; i < PROFILE_W; i++) {
      const s = sigmaOfU(i / (PROFILE_W - 1));
      const x = across(s);
      const y = up(s);
      xs[i] = x;
      ys[i] = y;
      const o = (j * PROFILE_W + i) * PROFILE_CH;
      out[o] = x - s;
      out[o + 1] = y;
      out[o + 3] = Math.min(1, Math.max(0, cubic(KNOTS, pf, s)));
      // The slope is worked out here, where numbers are whole: a difference
      // of two texels on the GPU is all rounding, and it shows as facets.
      const d = 0.006;
      const q = (j * PROFILE_W + i) * SLOPE_CH;
      slope[q] = (across(s + d) - across(s - d)) / (2 * d) - 1;
      slope[q + 1] = (up(s + d) - up(s - d)) / (2 * d);
    }
    // How much water is behind each bit of the surface: the distance to the
    // far side of the sheet, looking straight in. Thin at the lip, deep at
    // the foot. The light that comes through the back of the wave needs it.
    for (let i = 0; i < PROFILE_W; i++) {
      const o = (j * PROFILE_W + i) * PROFILE_CH;
      const a = Math.max(0, i - 1);
      const c = Math.min(PROFILE_W - 1, i + 1);
      let tx = xs[c] - xs[a];
      let ty = ys[c] - ys[a];
      const l = Math.hypot(tx, ty) || 1;
      tx /= l;
      ty /= l;
      // Sigma grows with i, so the water is on the right of the walk: (ty, -tx).
      const nx = ty;
      const ny = -tx;
      let best = 3;
      for (let q = 0; q < PROFILE_W - 1; q++) {
        if (Math.abs(q - i) < 2) continue;
        const ex = xs[q + 1] - xs[q];
        const ey = ys[q + 1] - ys[q];
        const det = nx * -ey + ex * ny;
        if (Math.abs(det) < 1e-9) continue;
        const rx = xs[q] - xs[i];
        const ry = ys[q] - ys[i];
        const t = (rx * -ey + ex * ry) / det;
        const u = (nx * ry - ny * rx) / det;
        if (t > 1e-3 && u >= 0 && u <= 1 && t < best) best = t;
      }
      out[o + 2] = best;
    }
  }
  // Smooth the thickness a little: it is only ever used for light.
  const th = new Float32Array(PROFILE_W * PROFILE_H);
  for (let j = 0; j < PROFILE_H; j++)
    for (let i = 0; i < PROFILE_W; i++) {
      let sum = 0;
      let w = 0;
      for (let dj = -2; dj <= 2; dj++)
        for (let di = -3; di <= 3; di++) {
          const y = j + dj;
          const x = i + di;
          if (y < 0 || x < 0 || y >= PROFILE_H || x >= PROFILE_W) continue;
          const g = Math.exp(-(di * di) / 5 - (dj * dj) / 2.5);
          sum += g * out[(y * PROFILE_W + x) * PROFILE_CH + 2];
          w += g;
        }
      th[j * PROFILE_W + i] = sum / w;
    }
  for (let i = 0; i < th.length; i++) out[i * PROFILE_CH + 2] = th[i];
  return { shape: out, slope };
}

export type Profiles = { plunge: Float32Array; spill: Float32Array; plungeSlope: Float32Array; spillSlope: Float32Array };

let cached: Profiles | null = null;
/** All the tables, made once per page: rows are B, columns are sigma. */
export function profiles(): Profiles {
  if (!cached) {
    const a = bake(PLUNGE);
    const b = bake(SPILL);
    cached = { plunge: a.shape, spill: b.shape, plungeSlope: a.slope, spillSlope: b.slope };
  }
  return cached;
}

/** Bilinear read, the same four texels a GPU would blend. */
export function readProfile(tab: Float32Array, sigma: number, b: number, out: Float64Array | number[]): void {
  const u = uOfSigma(sigma) * (PROFILE_W - 1);
  const v = (Math.min(B_MAX, Math.max(B_MIN, b)) - B_MIN) * ((PROFILE_H - 1) / (B_MAX - B_MIN));
  const i = Math.min(PROFILE_W - 2, Math.max(0, Math.floor(u)));
  const j = Math.min(PROFILE_H - 2, Math.max(0, Math.floor(v)));
  const fu = u - i;
  const fv = v - j;
  const a = (j * PROFILE_W + i) * PROFILE_CH;
  const c = a + PROFILE_CH;
  const d = a + PROFILE_W * PROFILE_CH;
  const e = d + PROFILE_CH;
  const w0 = (1 - fu) * (1 - fv);
  const w1 = fu * (1 - fv);
  const w2 = (1 - fu) * fv;
  const w3 = fu * fv;
  for (let k = 0; k < 4; k++) out[k] = tab[a + k] * w0 + tab[c + k] * w1 + tab[d + k] * w2 + tab[e + k] * w3;
}
