/** The old games, still playing: their own pictures, on their own cabinets. */

import * as THREE from "three";
import { SCREEN_H, SCREEN_W, screenFor } from "@/lib/hugo/cabinet-screens";

const rgb = new Map<string, [number, number, number]>();
function parse(hex: string): [number, number, number] {
  let c = rgb.get(hex);
  if (!c) {
    const n = parseInt(hex.slice(1), 16);
    c = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
    rgb.set(hex, c);
  }
  return c;
}

export function createScreens(slugs: readonly string[]) {
  const rows = Math.max(slugs.length, 1);
  const data = new Uint8Array(SCREEN_W * SCREEN_H * rows * 4);
  const texture = new THREE.DataTexture(data, SCREEN_W, SCREEN_H * rows);
  texture.minFilter = texture.magFilter = THREE.NearestFilter;
  texture.generateMipmaps = false;
  const painters = slugs.map(screenFor);
  let last = -1;
  function paint(t: number): void {
    // twelve pictures a second: how they were always shown
    const n = Math.floor(t * 12);
    if (n === last) return;
    last = n;
    data.fill(0);
    painters.forEach((paintScreen, row) => {
      paintScreen((x, y, w, h, color) => {
        const [r, g, b] = parse(color);
        const x0 = Math.max(0, Math.round(x));
        const x1 = Math.min(SCREEN_W, Math.round(x + w));
        const y0 = Math.max(0, Math.round(y));
        const y1 = Math.min(SCREEN_H, Math.round(y + h));
        for (let yy = y0; yy < y1; yy++)
          for (let xx = x0; xx < x1; xx++) {
            // rows run downward on the old screens, upward in a texture
            const i = ((row * SCREEN_H + (SCREEN_H - 1 - yy)) * SCREEN_W + xx) * 4;
            data[i] = r;
            data[i + 1] = g;
            data[i + 2] = b;
            data[i + 3] = 255;
          }
      }, n / 12);
    });
    texture.needsUpdate = true;
  }
  paint(0);
  return { texture, paint, row: (slug: string) => slugs.indexOf(slug) };
}
