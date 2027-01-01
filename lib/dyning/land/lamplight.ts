/**
 * Where the light of the lamps falls on open ground, with everything that
 * stands in its way.
 *
 * Walls, floors and streets have it in their corners (kit.py). Sand, turf and
 * litter have no corners to keep it in: the ground is one mesh that is laid
 * anew wherever one looks. So the light on it is a map of the island, a metre
 * to a texel, reckoned ahead of time by the same law (scripts/dyning/lamplight.ts
 * writes public/dyning/lamplight.v1.bin) and read by render/lamps.ts. A house keeps
 * the lamps of its rooms off the beach behind it, and a quay throws its shadow
 * on the sand below.
 *
 * And with it how much of its light each lamp lets out. One in the open lets
 * out all of it, one in a room next to nothing: a palm behind that wall does
 * not get it. Pure: no three, no DOM.
 */
import { inflateHere } from "../inflate";
import type { V3 } from "../types";
import type { Lamp } from "./format";
import { LAMP_MOST } from "./mesh";
import { makeTouch, type Solid } from "./solid";

/** As in kit.py, `lit`: colour · power · gives / r², and it fades out towards reach[0] + reach[1] √power metres. */
export const LAW = { gives: 7, reach: [6.5, 6], near: 0.16 } as const;
export const reachOf = (power: number): number => LAW.reach[0] + LAW.reach[1] * Math.sqrt(power);

export type Lamplight = {
  /** The middle of the first texel, and how wide each is, m. */
  x: number;
  z: number;
  step: number;
  nx: number;
  nz: number;
  /**
   * Four a texel: the roots of red, green and blue, 255 for LAMP_MOST, as in the models; and how much of it is open ground
   * with the sky over it. Where a street or a house lies it is none, and there the light beside it goes on for one texel.
   */
  light: Uint8Array<ArrayBuffer>;
  /** How much of its light each lamp of the island lets out, 0..1. */
  out: number[];
};

/** Looks at the ground in so many spots across a texel, each way. */
const FINE = 3;
/** So close to a lamp its own glass and bracket are not in the way, m. */
const OWN = 0.35;

/** How much of what goes sideways and up from a lamp is still on its way after six metres. One on a wall has half of the sky, and that is all there is to light. */
export function letsOut(p: Readonly<V3>, solid: Pick<Solid, "ray">): number {
  const hit = makeTouch();
  const many = 96;
  let free = 0;
  for (let i = 0; i < many; i++) {
    const y = -0.25 + (1.1 * (i + 0.5)) / many;
    const a = i * 2.399963;
    const r = Math.sqrt(1 - y * y);
    const d: V3 = [r * Math.cos(a), y, r * Math.sin(a)];
    if (!solid.ray([p[0] + d[0] * OWN, p[1] + d[1] * OWN, p[2] + d[2] * OWN], d, 6, hit, true)) free++;
  }
  const t = Math.min(1, Math.max(0, (free / many - 0.08) / 0.32));
  return Math.round(t * t * (3 - 2 * t) * 100) / 100;
}

/** What falls on the ground round x, z, as far as a texel of `step` metres goes: red, green, blue, and how much of that is open ground (`bare`), and has the sky over it (`sky`). */
export function groundLight(lamps: readonly Lamp[], solid: Pick<Solid, "ray" | "ground">, x: number, z: number, step: number): { light: V3; bare: number; sky: number } {
  const hit = makeTouch();
  const light: V3 = [0, 0, 0];
  let [bare, sky] = [0, 0];
  for (let i = 0; i < FINE; i++)
    for (let j = 0; j < FINE; j++) {
      const [px, pz] = [x + ((i + 0.5) / FINE - 0.5) * step, z + ((j + 0.5) / FINE - 0.5) * step];
      const y = solid.ground(px, pz);
      // Under a floor, a street or a step nobody sees it. Under a pier one does.
      if (solid.ray([px, y + 0.03, pz], [0, 1, 0], 1.2, hit)) continue;
      bare++;
      if (!solid.ray([px, y + 0.03, pz], [0, 1, 0], 8, hit, true)) sky++;
      const n = [solid.ground(px - 0.25, pz) - solid.ground(px + 0.25, pz), 0.5, solid.ground(px, pz - 0.25) - solid.ground(px, pz + 0.25)];
      const long = Math.hypot(n[0], n[1], n[2]);
      for (const { p, colour, power = 1 } of lamps) {
        const d: V3 = [p[0] - px, p[1] - y - 0.05, p[2] - pz];
        const r = Math.hypot(d[0], d[1], d[2]);
        const reach = reachOf(power);
        const cos = (d[0] * n[0] + d[1] * n[1] + d[2] * n[2]) / (long * Math.max(r, 1e-3));
        if (r >= reach || cos <= 0) continue;
        const k = ((1 - (r / reach) ** 4) ** 2 * cos * power * LAW.gives) / Math.max(r * r, LAW.near);
        if (k < 0.002) continue;
        for (let a = 0; a < 3; a++) d[a] /= r;
        if (r > OWN && solid.ray([px, y + 0.05, pz], d, r - OWN, hit, true)) continue;
        for (let a = 0; a < 3; a++) light[a] += colour[a] * k;
      }
    }
  for (let a = 0; a < 3; a++) light[a] = bare ? light[a] / bare : 0;
  return { light, bare: bare / FINE ** 2, sky: sky / FINE ** 2 };
}

const root = (v: number): number => Math.round(255 * Math.sqrt(Math.min(1, v / LAMP_MOST)));

/** The whole island: some seconds of work. */
export function lamplightOf(lamps: readonly Lamp[], solid: Pick<Solid, "ray" | "ground">, step = 1): Lamplight {
  // Which lamps reach a texel.
  const near = new Map<string, number[]>();
  lamps.forEach(({ p, power = 1 }, i) => {
    const r = reachOf(power) + step;
    for (let a = Math.ceil((p[0] - r) / step); a * step < p[0] + r; a++)
      for (let b = Math.ceil((p[2] - r) / step); b * step < p[2] + r; b++) {
        if (Math.hypot(a * step - p[0], b * step - p[2]) >= r) continue;
        const key = `${a},${b}`;
        const list = near.get(key);
        if (list) list.push(i);
        else near.set(key, [i]);
      }
  });
  const all = [...near.keys()].map((k) => k.split(",").map(Number));
  if (all.length === 0) return { x: 0, z: 0, step, nx: 1, nz: 1, light: new Uint8Array([0, 0, 0, 255]), out: lamps.map(() => 1) };
  let [a0, b0, a1, b1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const [a, b] of all) [a0, b0, a1, b1] = [Math.min(a0, a), Math.min(b0, b), Math.max(a1, a), Math.max(b1, b)];
  // One texel more on each side: what lies outside is as that one is, open and dark.
  [a0, b0, a1, b1] = [a0 - 1, b0 - 1, a1 + 1, b1 + 1];
  const [nx, nz] = [a1 - a0 + 1, b1 - b0 + 1];
  const light = new Uint8Array(nx * nz * 4);
  for (let i = 3; i < light.length; i += 4) light[i] = 255;
  const shut: number[] = [];
  for (const [a, b] of all) {
    const c = groundLight(near.get(`${a},${b}`)!.map((i) => lamps[i]), solid, a * step, b * step, step);
    const at = ((b - b0) * nx + a - a0) * 4;
    for (let i = 0; i < 3; i++) light[at + i] = root(c.light[i]);
    light[at + 3] = Math.round(255 * c.sky);
    if (c.bare === 0) shut.push(at);
  }
  // At the foot of a house the ground is as bright as a step away from it, and not half as dark as what lies under the house.
  const was = light.slice();
  const under = new Set(shut);
  for (const at of shut) {
    const sum = [0, 0, 0];
    let n = 0;
    for (const [i, j] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
      const by = at + (j * nx + i) * 4;
      if (by < 0 || by >= was.length || under.has(by)) continue;
      n++;
      for (let k = 0; k < 3; k++) sum[k] += was[by + k];
    }
    if (n > 0) for (let k = 0; k < 3; k++) light[at + k] = Math.round(sum[k] / n);
  }
  return { x: a0 * step, z: b0 * step, step, nx, nz, light, out: lamps.map((l) => letsOut(l.p, solid)) };
}

// ---------------------------------------------------------------- the file

const MAGIC = "DYG1";

/** As land/format.ts does it: the body is not deflated yet. */
export function packLamplight({ light, ...head }: Lamplight): { head: Uint8Array; body: Uint8Array } {
  const json = new TextEncoder().encode(JSON.stringify(head));
  const out = new Uint8Array(8 + json.length);
  out.set(new TextEncoder().encode(MAGIC), 0);
  new DataView(out.buffer).setUint32(4, json.length, true);
  out.set(json, 8);
  return { head: out, body: light };
}

export async function unpackLamplight(file: ArrayBuffer, inflate: (b: Uint8Array) => Promise<Uint8Array> = inflateHere): Promise<Lamplight> {
  const bytes = new Uint8Array(file);
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== MAGIC) throw new Error("dyning: not a map of the lamps' light");
  const len = new DataView(file).getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + len))) as Omit<Lamplight, "light">;
  const light = (await inflate(bytes.subarray(8 + len))) as Uint8Array<ArrayBuffer>;
  if (light.length !== head.nx * head.nz * 4) throw new Error("dyning: a piece of the lamps' light is missing");
  return { ...head, light };
}
