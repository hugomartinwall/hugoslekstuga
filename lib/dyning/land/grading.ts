/**
 * Cutting and filling: brings the land to the heights in content/grading.ts.
 */
import type { Stroke } from "../content/grading";
import { ramp } from "./noise";

/** How much of a stroke there is at a place (1 on it, 0 past its soft edge), and how high it wants the land there. */
function reach(s: Stroke, x: number, z: number, out: { k: number; y: number }): void {
  let off = 1e9;
  if (s.k === "pad") {
    const c = Math.cos(s.yaw ?? 0);
    const n = Math.sin(s.yaw ?? 0);
    const dx = x - s.x;
    const dz = z - s.z;
    const u = c * dx - n * dz;
    const v = n * dx + c * dz;
    off = Math.hypot(Math.max(0, Math.abs(u) - s.w / 2), Math.max(0, Math.abs(v) - s.d / 2));
    const [a, b] = s.lean ?? [0, 0];
    out.y = s.y + a * Math.max(-s.w / 2, Math.min(s.w / 2, u)) + b * Math.max(-s.d / 2, Math.min(s.d / 2, v));
  } else if (s.k === "glade") off = Math.max(0, Math.hypot(x - s.x, z - s.z) - s.r);
  else {
    let near = 1e18;
    for (let i = 0; i + 1 < s.at.length; i++) {
      const [ax, az, ay] = s.at[i];
      const [bx, bz, by] = s.at[i + 1];
      const lx = bx - ax;
      const lz = bz - az;
      const t = Math.max(0, Math.min(1, ((x - ax) * lx + (z - az) * lz) / (lx * lx + lz * lz)));
      const d = (x - ax - t * lx) ** 2 + (z - az - t * lz) ** 2;
      if (d >= near) continue;
      near = d;
      out.y = ay + (by - ay) * t;
    }
    off = Math.max(0, Math.sqrt(near) - s.wide / 2);
  }
  out.k = off >= s.soft ? 0 : ramp(s.soft, 0, off);
}

/** The corners of what a stroke touches, m. */
export function boundsOf(s: Stroke): [x0: number, z0: number, x1: number, z1: number] {
  if (s.k === "road") {
    const r = s.wide / 2 + s.soft;
    const xs = s.at.map((p) => p[0]);
    const zs = s.at.map((p) => p[1]);
    return [Math.min(...xs) - r, Math.min(...zs) - r, Math.max(...xs) + r, Math.max(...zs) + r];
  }
  const r = (s.k === "glade" ? s.r : Math.hypot(s.w, s.d) / 2) + s.soft;
  return [s.x - r, s.z - r, s.x + r, s.z + r];
}

/** Does the work on `h`, n by n heights `cell` metres apart. Writes into `clear` (0..255) where nothing may be planted, and into `dug` where the earth itself was moved. */
export function grade(h: Float32Array, n: number, cell: number, strokes: readonly Stroke[], clear: Uint8Array, dug: Uint8Array): void {
  const half = (n * cell) / 2;
  const at = { k: 0, y: 0 };
  const index = (v: number) => Math.min(n - 1, Math.max(0, Math.floor((v + half) / cell)));
  for (const s of strokes) {
    const [x0, z0, x1, z1] = boundsOf(s);
    for (let j = index(z0); j <= index(z1); j++)
      for (let i = index(x0); i <= index(x1); i++) {
        reach(s, (i + 0.5) * cell - half, (j + 0.5) * cell - half, at);
        if (at.k <= 0) continue;
        const o = j * n + i;
        // The waves were worked out on this shore: it stays where it is.
        const dry = s.k === "pad" && s.wet ? 1 : ramp(0.7, 1.6, h[o]);
        if (dry <= 0) continue;
        const mark = 255 * s.clear * Math.min(1, at.k * 1.6);
        clear[o] = Math.max(clear[o], mark);
        if (s.k === "glade") continue;
        h[o] += (at.y - h[o]) * at.k * dry;
        dug[o] = Math.max(dug[o], mark);
      }
  }
}
