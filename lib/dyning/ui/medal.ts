/**
 * The medals. Struck, not drawn: what is on them is a height, pressed into
 * a round of metal, and what one sees is the light on it. A bell with a
 * wave under it, SALTVIK round the top, beads and a rim.
 *
 *   medal("gold")            a canvas of its own, 256 across, made once and copied after that
 *   medalUrl("silver")       the same as a picture, for a page that is made of markup
 *
 * It takes some 20 ms for a metal, so it is asked for the first time when a
 * route begins and not when it ends.
 */
import type { Medal } from "../types";

const N = 256;

/** The metal's own colour, linear, and how much of the light it keeps in one place. */
const METAL: Readonly<Record<Medal, { tint: readonly [number, number, number]; dark: readonly [number, number, number] }>> = {
  gold: { tint: [1.0, 0.68, 0.24], dark: [0.2, 0.09, 0.02] },
  silver: { tint: [0.86, 0.89, 0.92], dark: [0.09, 0.115, 0.14] },
  bronze: { tint: [0.84, 0.42, 0.19], dark: [0.13, 0.055, 0.035] },
};

/** What is on it, as a height: grey is the field, lighter stands up, darker is sunk in. */
function relief(): Float32Array {
  const c = document.createElement("canvas");
  c.width = c.height = N;
  const g = c.getContext("2d", { willReadFrequently: true });
  if (!g) return new Float32Array(N * N);
  const r = N / 2;
  g.fillStyle = "#606060";
  g.fillRect(0, 0, N, N);
  g.translate(r, r);
  g.scale(r / 100, r / 100);
  g.lineCap = "round";
  g.lineJoin = "round";
  // The field is a little hollow: what is struck stands lower than the rim that guards it.
  const bowl = g.createRadialGradient(0, 0, 0, 0, 0, 90);
  bowl.addColorStop(0, "#545454");
  bowl.addColorStop(1, "#6a6a6a");
  g.fillStyle = bowl;
  g.beginPath();
  g.arc(0, 0, 90, 0, Math.PI * 2);
  g.fill();

  // Rays from behind the bell, as thin as they can be struck.
  g.strokeStyle = "#757575";
  g.lineWidth = 1.1;
  for (let i = 0; i < 40; i++) {
    const a = (i / 40) * Math.PI * 2;
    g.beginPath();
    g.moveTo(Math.cos(a) * 34, Math.sin(a) * 34 - 6);
    g.lineTo(Math.cos(a) * (i % 2 ? 54 : 60), Math.sin(a) * (i % 2 ? 54 : 60) - 6);
    g.stroke();
  }

  // The bell: yoke, shoulders, waist, lip, and the tongue under it.
  g.fillStyle = "#c4c4c4";
  g.strokeStyle = "#c4c4c4";
  g.lineWidth = 5;
  g.beginPath();
  g.arc(0, -46, 6, Math.PI * 0.86, Math.PI * 0.14);
  g.stroke();
  const bell = (k: number, dy: number): void => {
    g.beginPath();
    g.moveTo(-9 * k, -40 + dy);
    g.bezierCurveTo(-23 * k, -37 + dy, -21 * k, -10 + dy, -27 * k, 3 + dy);
    g.bezierCurveTo(-30 * k, 9 + dy, -35 * k, 11 + dy, -35 * k, 14 + dy);
    g.lineTo(35 * k, 14 + dy);
    g.bezierCurveTo(35 * k, 11 + dy, 30 * k, 9 + dy, 27 * k, 3 + dy);
    g.bezierCurveTo(21 * k, -10 + dy, 23 * k, -37 + dy, 9 * k, -40 + dy);
    g.closePath();
  };
  bell(1, 0);
  g.fill();
  // Round, so lighter down its middle.
  const barrel = g.createLinearGradient(-32, 0, 32, 0);
  barrel.addColorStop(0, "rgba(255,255,255,0)");
  barrel.addColorStop(0.42, "rgba(255,255,255,.52)");
  barrel.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = barrel;
  bell(0.98, 0);
  g.fill();
  g.strokeStyle = "#8d8d8d";
  g.lineWidth = 1.8;
  for (const [y, w] of [[-27, 17.5], [2, 25.5], [6.5, 28.5]] as const) {
    g.beginPath();
    g.moveTo(-w, y);
    g.quadraticCurveTo(0, y + 4.2, w, y);
    g.stroke();
  }
  g.fillStyle = "#b0b0b0";
  g.beginPath();
  g.arc(0, 19, 5.4, 0, Math.PI * 2);
  g.fill();

  // The wave it hangs over: three lines of swell, and the first of them curls.
  g.strokeStyle = "#b9b9b9";
  g.lineWidth = 4.6;
  g.beginPath();
  g.moveTo(-58, 38);
  g.bezierCurveTo(-42, 38, -36, 24, -20, 25);
  g.bezierCurveTo(-7, 26, -4, 38, -14, 38.5);
  g.moveTo(-26, 45);
  g.bezierCurveTo(-6, 46, 6, 31, 24, 32);
  g.bezierCurveTo(37, 33, 39, 44, 58, 41);
  g.stroke();
  g.lineWidth = 3.4;
  g.beginPath();
  g.moveTo(-47, 52);
  g.quadraticCurveTo(-34, 45, -20, 52);
  g.quadraticCurveTo(-4, 60, 12, 51);
  g.quadraticCurveTo(28, 43, 45, 51);
  g.moveTo(-31, 63);
  g.quadraticCurveTo(-18, 57, -6, 63);
  g.quadraticCurveTo(8, 69, 30, 61);
  g.stroke();

  // The words round it, spaced by hand's measure and not by the machine's.
  g.fillStyle = "#c8c8c8";
  g.textAlign = "center";
  g.textBaseline = "middle";
  const around = (text: string, size: number, from: number, step: number, top: boolean): void => {
    g.font = `700 ${size}px "Helvetica Neue", Arial, sans-serif`;
    [...text].forEach((ch, i) => {
      const a = from + (i - (text.length - 1) / 2) * step;
      g.save();
      g.rotate(top ? a : -a);
      g.translate(0, top ? -73 : 73);
      g.fillText(ch, 0, 0);
      g.restore();
    });
  };
  around("SALTVIK", 15.5, 0, 0.215, true);
  around("KLOCKAN", 10.5, 0, 0.155, false);
  for (const s of [-1, 1]) {
    for (const [a, q] of [[1.12, 2.6], [1.3, 3.6], [1.48, 2.6]] as const) {
      g.beginPath();
      g.arc(s * Math.sin(a) * 73, -Math.cos(a) * 73, q, 0, Math.PI * 2);
      g.fill();
    }
  }

  // Beads, and the rim.
  g.fillStyle = "#aeaeae";
  for (let i = 0; i < 84; i++) {
    const a = (i / 84) * Math.PI * 2;
    g.beginPath();
    g.arc(Math.cos(a) * 86.5, Math.sin(a) * 86.5, 2.05, 0, Math.PI * 2);
    g.fill();
  }
  g.strokeStyle = "#d8d8d8";
  g.lineWidth = 7.4;
  g.beginPath();
  g.arc(0, 0, 94.4, 0, Math.PI * 2);
  g.stroke();

  const px = g.getImageData(0, 0, N, N).data;
  const h = new Float32Array(N * N);
  for (let i = 0; i < h.length; i++) h[i] = px[i * 4] / 255;
  return h;
}

/** A soft hand over it, twice each way: a die has no corners. */
function smooth(h: Float32Array, r: number): Float32Array {
  let a = h;
  for (let pass = 0; pass < 2; pass++) {
    for (const [sx, sy] of [[1, 0], [0, 1]] as const) {
      const b = new Float32Array(a.length);
      for (let y = 0; y < N; y++) {
        for (let x = 0; x < N; x++) {
          let s = 0;
          let n = 0;
          for (let k = -r; k <= r; k++) {
            const X = x + k * sx;
            const Y = y + k * sy;
            if (X < 0 || Y < 0 || X >= N || Y >= N) continue;
            s += a[Y * N + X];
            n++;
          }
          b[y * N + x] = s / n;
        }
      }
      a = b;
    }
  }
  return a;
}

/** The room it is held up in: a bright window up to the left, sea and dusk below, a warm lamp to the right. */
function room(x: number, y: number, z: number): [number, number, number] {
  const up = 0.5 + 0.5 * y;
  const base = 0.12 + 0.62 * up * up;
  const window = Math.max(0, x * -0.52 + y * 0.66 + z * 0.54);
  const lamp = Math.max(0, x * 0.78 + y * -0.1 + z * 0.6);
  const w = window ** 18 * 2.7 + window ** 4 * 0.42;
  const l = lamp ** 22 * 0.8;
  // The line where the sea meets the sky: what makes metal look like metal.
  const line = Math.exp(-(((y + 0.12) / 0.09) ** 2)) * -0.16;
  return [base + w + l * 1.1 + line, base * 1.02 + w * 0.98 + l * 0.8 + line, base * 1.08 + w * 0.92 + l * 0.42 + line];
}

const made = new Map<Medal, HTMLCanvasElement>();
let height: { fine: Float32Array; broad: Float32Array } | null = null;

function strike(m: Medal): HTMLCanvasElement {
  if (!height) {
    const raw = relief();
    height = { fine: smooth(raw, 1), broad: smooth(raw, 5) };
  }
  const { fine, broad } = height;
  const { tint, dark } = METAL[m];
  const c = document.createElement("canvas");
  c.width = c.height = N;
  const g = c.getContext("2d");
  if (!g) return c;
  const img = g.createImageData(N, N);
  const d = img.data;
  const mid = (N - 1) / 2;
  for (let y = 0; y < N; y++) {
    for (let x = 0; x < N; x++) {
      const i = y * N + x;
      const rx = (x - mid) / (N / 2);
      const ry = (y - mid) / (N / 2);
      const rr = Math.hypot(rx, ry);
      const edge = Math.max(0, Math.min(1, (0.992 - rr) * (N / 2) * 0.9));
      if (edge <= 0) continue;
      const l = fine[y * N + Math.max(0, x - 1)];
      const r = fine[y * N + Math.min(N - 1, x + 1)];
      const u = fine[Math.max(0, y - 1) * N + x];
      const b = fine[Math.min(N - 1, y + 1) * N + x];
      // The whole of it bends a little as well, and turns over at the edge.
      const turn = rr > 0.93 ? ((rr - 0.93) / 0.062) ** 2 * 1.5 : 0;
      let nx = (l - r) * 6.6 + rx * 0.17 + (rx / (rr || 1)) * turn;
      let ny = (b - u) * 6.6 - ry * 0.17 - (ry / (rr || 1)) * turn;
      // Fine scratches from many pockets: hardly there, and all the difference.
      const grain = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453;
      const s = (grain - Math.floor(grain) - 0.5) * 0.045;
      nx += s;
      ny += s * 0.6;
      const nl = 1 / Math.hypot(nx, ny, 1);
      const X = nx * nl;
      const Y = ny * nl;
      const Z = nl;
      // Seen from straight in front: what it mirrors.
      const [er, eg, eb] = room(2 * Z * X, 2 * Z * Y, 2 * Z * Z - 1);
      // Where it is lower than what is round it, years of thumbs have left it dark.
      const low = Math.max(0, Math.min(1, (broad[i] - fine[i]) * 5.4 + 0.14));
      const keep = 1 - 0.74 * low;
      const e = [er, eg, eb];
      for (let k = 0; k < 3; k++) {
        const lit = (e[k] * tint[k] * keep + dark[k] * (0.5 + low)) * 0.92;
        const t = lit / (1 + Math.max(0, lit - 0.62) * 0.55);
        d[i * 4 + k] = Math.round(255 * Math.min(1, Math.max(0, t)) ** (1 / 2.2));
      }
      d[i * 4 + 3] = Math.round(255 * edge);
    }
  }
  g.putImageData(img, 0, 0);
  return c;
}

/** The one that is copied from. Made when it is first asked for. */
function die(m: Medal): HTMLCanvasElement {
  let c = made.get(m);
  if (!c) made.set(m, (c = strike(m)));
  return c;
}

/** One to put on the page: as large as it is going to be seen, in device px. */
export function medal(m: Medal, size = N): HTMLCanvasElement {
  const from = die(m);
  const c = document.createElement("canvas");
  c.width = c.height = Math.min(N, Math.round(size));
  c.className = "dy-medal-face";
  const g = c.getContext("2d");
  if (g) {
    g.imageSmoothingQuality = "high";
    g.drawImage(from, 0, 0, c.width, c.height);
  }
  return c;
}

const urls = new Map<Medal, string>();
export function medalUrl(m: Medal): string {
  let u = urls.get(m);
  if (!u) {
    u = medal(m, 112).toDataURL("image/png");
    urls.set(m, u);
  }
  return u;
}
