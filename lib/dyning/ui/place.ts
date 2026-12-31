/**
 * Where a thing out there is on the page: for the words and marks that
 * belong to something in the world, a tag beside a board, a line over
 * somebody's head, the next gate of a route.
 *
 *   const eye = createEye(root);          it knows how big the page is
 *   eye.from(frame.camera);               once a drawn frame
 *   const at = eye.see([x, y, z]);        CSS px, and whether it can be seen from here at all
 *   const rim = eye.rim(at, box);         where on the edge of the picture to point when it cannot
 *
 * The page is measured when it changes and never in a frame.
 */
import type { Frame, V3 } from "../types";

export type Spot2 = {
  x: number;
  y: number;
  /** How far away, m. */
  far: number;
  /** Before him and not behind. */
  ahead: boolean;
  /** In the picture. */
  inside: boolean;
};
/** What the edge keeps clear on each side, px. */
export type Box = { left: number; top: number; right: number; bottom: number };

export type Eye = {
  readonly w: number;
  readonly h: number;
  /** CSS px that a metre is, a metre away. */
  readonly px: number;
  from(camera: Frame["camera"]): void;
  see(p: readonly [number, number, number]): Spot2;
  /** A point beside `p`, `m` metres to the right as he sees it (negative: to the left). */
  beside(p: readonly [number, number, number], m: number, up?: number): V3;
  /** Where the way to something leaves the picture, and which way that is: radians, 0 to the right, clockwise. */
  rim(at: Spot2, box: Box): { x: number; y: number; turn: number };
  destroy(): void;
};

/** The arithmetic alone, for the tests: a page of w by h, and a camera. */
export function lens(w: number, h: number, c: Frame["camera"]): { px: number; right: V3; see(p: readonly [number, number, number]): Spot2 } {
  const [fx, fy, fz] = c.forward;
  const [ux, uy, uz] = c.up;
  let rx = fy * uz - fz * uy;
  let ry = fz * ux - fx * uz;
  let rz = fx * uy - fy * ux;
  const len = Math.hypot(rx, ry, rz) || 1;
  rx /= len;
  ry /= len;
  rz /= len;
  // The camera's own up, square to the way it looks: what it was given may lean.
  const vx = ry * fz - rz * fy;
  const vy = rz * fx - rx * fz;
  const vz = rx * fy - ry * fx;
  const px = h / 2 / Math.tan((c.fov * Math.PI) / 360);
  return {
    px,
    right: [rx, ry, rz],
    see(p) {
      const dx = p[0] - c.pos[0];
      const dy = p[1] - c.pos[1];
      const dz = p[2] - c.pos[2];
      const z = dx * fx + dy * fy + dz * fz;
      const x = dx * rx + dy * ry + dz * rz;
      const y = dx * vx + dy * vy + dz * vz;
      const ahead = z > 0.05;
      // What is behind him has no place on the page; which side it is on is all there is to say.
      const k = px / (ahead ? z : 0.05);
      const X = w / 2 + x * k;
      const Y = h / 2 - y * k;
      return { x: X, y: Y, far: Math.hypot(dx, dy, dz), ahead, inside: ahead && X >= 0 && X <= w && Y >= 0 && Y <= h };
    },
  };
}

/** From the middle of a box to its edge, along the way to (x, y). */
export function toRim(w: number, h: number, box: Box, at: Spot2): { x: number; y: number; turn: number } {
  const cx = (box.left + w - box.right) / 2;
  const cy = (box.top + h - box.bottom) / 2;
  const hx = Math.max(1, (w - box.left - box.right) / 2);
  const hy = Math.max(1, (h - box.top - box.bottom) / 2);
  const dx = at.x - cx;
  let dy = at.y - cy;
  // Behind him it is to one side or the other: over or under him says nothing about which way to turn.
  if (!at.ahead) dy = Math.sign(dy || 1) * Math.min(Math.abs(dy), Math.abs(dx) * 0.25);
  const k = 1 / Math.max(Math.abs(dx) / hx, Math.abs(dy) / hy, 1e-6);
  return { x: cx + dx * k, y: cy + dy * k, turn: Math.atan2(dy, dx) };
}

export function createEye(root: HTMLElement): Eye {
  let w = root.clientWidth || 1;
  let h = root.clientHeight || 1;
  const watch = new ResizeObserver(() => {
    w = root.clientWidth || 1;
    h = root.clientHeight || 1;
  });
  watch.observe(root);
  let l = lens(w, h, { pos: [0, 0, 0], forward: [0, 0, -1], up: [0, 1, 0], fov: 60, under: 0 });
  return {
    get w() {
      return w;
    },
    get h() {
      return h;
    },
    get px() {
      return l.px;
    },
    from(camera) {
      l = lens(w, h, camera);
    },
    see: (p) => l.see(p),
    beside: (p, m, up = 0) => [p[0] + l.right[0] * m, p[1] + up, p[2] + l.right[2] * m],
    rim: (at, box) => toRim(w, h, box, at),
    destroy: () => watch.disconnect(),
  };
}
