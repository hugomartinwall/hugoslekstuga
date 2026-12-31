/**
 * The shape of the wave in the sitting room.
 *
 * The wave never travels: it stands in the room and breaks for ever while
 * the water runs through it. Its cross-section (seen from the front, end
 * on) is a curve from the left wall, up the back, over the crest, out along
 * the lip, back along the inside of the tube, down into the trough and on to
 * the right wall. Five hand-drawn stages of that curve, from a calm pool to
 * a closing barrel, are blended into one smooth table: `u` runs along the
 * curve, `stage` from calm (0) to closing (4). The vertex shader reads the
 * table, so every slice of the wave can be in a different stage.
 *
 * Pure numbers, no three.js, so the tests can hold the shape.
 */

/** The room, in house coordinates (metres). */
export const ROOM = {
  x0: -2.9,
  x1: 4.0,
  floor: 2.95,
  ceiling: 6.65,
  back: -2.2,
  front: 2.2,
} as const;

/** Height of calm water over the floor. */
export const CALM = 0.42;

type Curve = readonly (readonly [number, number])[];

// x in the room, y above the floor. 31 points; number 14 is the lip's tip.
const POOL: Curve = [
  [-2.9, 0.42], [-2.5, 0.43], [-2.1, 0.44], [-1.7, 0.46], [-1.3, 0.49], [-0.9, 0.52], [-0.5, 0.55], [-0.12, 0.57],
  [0.22, 0.58], [0.5, 0.58], [0.72, 0.57], [0.88, 0.56], [1.0, 0.55], [1.1, 0.54], [1.18, 0.53], [1.26, 0.52],
  [1.35, 0.51], [1.45, 0.5], [1.56, 0.49], [1.68, 0.48], [1.81, 0.47], [1.95, 0.46], [2.1, 0.45], [2.26, 0.44],
  [2.43, 0.43], [2.62, 0.43], [2.82, 0.42], [3.04, 0.42], [3.3, 0.42], [3.62, 0.42], [4.0, 0.42],
];
const SWELL: Curve = [
  [-2.9, 0.55], [-2.5, 0.58], [-2.1, 0.65], [-1.7, 0.78], [-1.3, 0.97], [-0.9, 1.2], [-0.5, 1.43], [-0.12, 1.6],
  [0.22, 1.69], [0.5, 1.69], [0.72, 1.63], [0.88, 1.55], [1.0, 1.47], [1.1, 1.39], [1.18, 1.32], [1.26, 1.24],
  [1.35, 1.15], [1.45, 1.05], [1.56, 0.95], [1.68, 0.86], [1.81, 0.77], [1.95, 0.69], [2.1, 0.62], [2.26, 0.56],
  [2.43, 0.52], [2.62, 0.49], [2.82, 0.47], [3.04, 0.46], [3.3, 0.45], [3.62, 0.45], [4.0, 0.45],
];
const STEEP: Curve = [
  [-2.9, 0.6], [-2.45, 0.68], [-1.95, 0.86], [-1.45, 1.17], [-0.98, 1.58], [-0.52, 2.03], [-0.08, 2.43], [0.3, 2.68],
  [0.62, 2.79], [0.9, 2.78], [1.1, 2.68], [1.22, 2.54], [1.27, 2.4], [1.27, 2.29], [1.22, 2.21], [1.15, 2.13],
  [1.06, 2.01], [0.97, 1.86], [0.88, 1.68], [0.82, 1.47], [0.8, 1.26], [0.84, 1.04], [0.95, 0.83], [1.12, 0.66],
  [1.33, 0.54], [1.58, 0.47], [1.88, 0.44], [2.26, 0.43], [2.72, 0.44], [3.3, 0.45], [4.0, 0.45],
];
const BARREL: Curve = [
  [-2.9, 0.62], [-2.45, 0.7], [-1.95, 0.88], [-1.45, 1.22], [-0.98, 1.68], [-0.52, 2.2], [-0.05, 2.64], [0.42, 2.92],
  [0.9, 3.0], [1.36, 2.87], [1.74, 2.52], [2.0, 2.01], [2.13, 1.45], [2.16, 0.98], [2.09, 0.9], [2.0, 1.2],
  [1.85, 1.67], [1.58, 2.11], [1.2, 2.38], [0.78, 2.38], [0.42, 2.12], [0.22, 1.69], [0.2, 1.22], [0.36, 0.8],
  [0.72, 0.51], [1.18, 0.39], [1.66, 0.36], [2.15, 0.4], [2.7, 0.44], [3.3, 0.45], [4.0, 0.45],
];
const CLOSING: Curve = [
  [-2.9, 0.68], [-2.45, 0.78], [-1.95, 0.97], [-1.45, 1.26], [-0.98, 1.62], [-0.52, 1.99], [-0.05, 2.29], [0.42, 2.47],
  [0.92, 2.5], [1.44, 2.35], [1.92, 2.02], [2.28, 1.56], [2.5, 1.08], [2.57, 0.62], [2.46, 0.47], [2.28, 0.76],
  [2.06, 1.1], [1.78, 1.38], [1.44, 1.52], [1.12, 1.48], [0.89, 1.3], [0.79, 1.06], [0.83, 0.83], [0.98, 0.63],
  [1.2, 0.49], [1.5, 0.42], [1.84, 0.4], [2.2, 0.41], [2.7, 0.44], [3.3, 0.45], [4.0, 0.45],
];

const STAGES: readonly Curve[] = [POOL, SWELL, STEEP, BARREL, CLOSING];

/** Where along `u` (0..1) the lip's tip and the crest sit. */
export const U_TIP = 14 / 30;
export const U_CREST = 8.2 / 30;

function catmull(a: number, b: number, c: number, d: number, t: number): number {
  return 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);
}

const clampIndex = (i: number, n: number) => (i < 0 ? 0 : i > n ? n : i);

/** One point of the cross-section: x in the room, y above the floor. */
export function waveCurve(u: number, stage: number): [number, number] {
  const last = STAGES.length - 1;
  const s = Math.min(Math.max(stage, 0), last);
  const si = Math.min(Math.floor(s), last - 1);
  const sf = s - si;
  const n = POOL.length - 1;
  const p = Math.min(Math.max(u, 0), 1) * n;
  const i = Math.min(Math.floor(p), n - 1);
  const f = p - i;
  const out: [number, number] = [0, 0];
  for (let k = 0; k < 2; k++) {
    const row = (q: number) => {
      const c = STAGES[clampIndex(q, last)];
      return catmull(c[clampIndex(i - 1, n)][k], c[i][k], c[i + 1][k], c[clampIndex(i + 2, n)][k], f);
    };
    out[k] = catmull(row(si - 1), row(si), row(si + 1), row(si + 2), sf);
  }
  out[0] = Math.min(Math.max(out[0], ROOM.x0), ROOM.x1);
  return out;
}

export const TABLE_U = 256;
export const TABLE_S = 65;

/**
 * The table the shaders read: for each (u, stage) x, y, the distance along
 * the curve from the lip's tip (negative on the back, positive inside), and
 * the thickness of the water sheet there (metres, straight through).
 */
export function waveTable(): Float32Array<ArrayBuffer> {
  const data = new Float32Array(TABLE_U * TABLE_S * 4);
  const top = STAGES.length - 1;
  for (let j = 0; j < TABLE_S; j++) {
    const stage = (j / (TABLE_S - 1)) * top;
    let pts: [number, number][] = [];
    for (let i = 0; i < TABLE_U; i++) pts.push(waveCurve(i / (TABLE_U - 1), stage));
    // two gentle passes take out what is left of the hand in the points
    for (let pass = 0; pass < 6; pass++) {
      pts = pts.map((p, i) =>
        i === 0 || i === TABLE_U - 1
          ? p
          : [
              p[0] * 0.5 + (pts[i - 1][0] + pts[i + 1][0]) * 0.25,
              p[1] * 0.5 + (pts[i - 1][1] + pts[i + 1][1]) * 0.25,
            ],
      );
    }
    const tip = Math.round(U_TIP * (TABLE_U - 1));
    const arc = new Float32Array(TABLE_U);
    for (let i = tip + 1; i < TABLE_U; i++)
      arc[i] = arc[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    for (let i = tip - 1; i >= 0; i--)
      arc[i] = arc[i + 1] - Math.hypot(pts[i][0] - pts[i + 1][0], pts[i][1] - pts[i + 1][1]);
    for (let i = 0; i < TABLE_U; i++) {
      // nearest point on the other side of the tip: how thick the sheet is
      let thick = pts[i][1];
      const a = i <= tip ? tip : 0;
      const b = i <= tip ? TABLE_U : tip + 1;
      for (let q = a; q < b; q += 2) {
        const d = Math.hypot(pts[q][0] - pts[i][0], pts[q][1] - pts[i][1]);
        if (d < thick) thick = d;
      }
      const o = (j * TABLE_U + i) * 4;
      data[o] = pts[i][0];
      data[o + 1] = pts[i][1];
      data[o + 2] = arc[i];
      data[o + 3] = thick;
    }
  }
  return data;
}

/**
 * How far the wave has come at depth `v` (0 the cut, 1 the back wall). The
 * shader has the same line (`stageAt` in wave.ts); this one is for whoever
 * rides it.
 */
export function stageAt(v: number, t: number, awake: number): number {
  const ease = (a: number, b: number, x: number) => {
    const k = Math.min(1, Math.max(0, (x - a) / (b - a)));
    return k * k * (3 - 2 * k);
  };
  const barrel = 2.8 + 0.22 * ease(0, 0.3, v) + 0.82 * Math.pow(ease(0.42, 1, v), 1.4) + 0.075 * Math.sin(t * 0.55 - v * 2.6) + 0.03 * Math.sin(t * 1.31 + v * 7);
  const pool = 0.42 + 0.34 * Math.sin(t * 0.8 - v * 1.7) * Math.sin(t * 0.37);
  return pool + (barrel - pool) * awake;
}

/** A place on the water, moving with it: x, y in the house, and the slope. */
export function waterAt(u: number, v: number, t: number, awake: number): { x: number; y: number; slope: number } {
  const st = stageAt(v, t, awake);
  const [ax, ay] = waveCurve(u - 0.008, st);
  const [bx, by] = waveCurve(u + 0.008, st);
  const [x, y] = waveCurve(u, st);
  const high = Math.min(1, Math.max(0, (y - 0.5) / 2.4)) * awake;
  return {
    x: x + 0.05 * Math.sin(t * 0.5 + v * 2.2) + 0.025 * Math.sin(t * 1.1 - v * 6) * high,
    y: ROOM.floor + y + high * (0.045 * Math.sin(t * 0.62 + v * 1.8) + 0.03 * Math.sin(t * 1.7 - v * 9)),
    slope: Math.atan2(by - ay, bx - ax),
  };
}
