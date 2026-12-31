/**
 * The sea floor and the solved swell, as the game reads them.
 *
 * `public/dyning/world.v1.bin` is written by scripts/dyning/swell.py: a
 * header, then square planes of 16-bit numbers, row-delta coded and
 * deflated. This file unpacks it and answers "what is it here?" with the
 * same bilinear blend the GPU does, so the water the board slides on is
 * the water on the screen.
 */

export type Plane = { n: number; data: Float32Array };

export type World = {
  /** Side of the square, m. Its middle is the origin; x east, z south, y up. */
  size: number;
  /** Seconds between crests. */
  period: number;
  height: Plane;
  T: Plane;
  B: Plane;
  H: Plane;
  gx: Plane;
  gz: Plane;
  K: Plane;
  F: Plane;
};

type Head = { v: number; size: number; period: number; planes: { name: string; n: number; lo: number; hi: number }[] };

async function inflate(body: Uint8Array): Promise<Uint8Array> {
  const stream = new Blob([body as BlobPart]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

export async function unpackWorld(file: ArrayBuffer): Promise<World> {
  const bytes = new Uint8Array(file);
  const view = new DataView(file);
  if (String.fromCharCode(...bytes.subarray(0, 4)) !== "DYN1") throw new Error("dyning: not a world file");
  const headLen = view.getUint32(4, true);
  const head = JSON.parse(new TextDecoder().decode(bytes.subarray(8, 8 + headLen))) as Head;
  const raw = await inflate(bytes.subarray(8 + headLen));
  const planes: Record<string, Plane> = {};
  let at = 0;
  for (const p of head.planes) {
    const count = p.n * p.n;
    const lo = raw.subarray(at, at + count);
    const hi = raw.subarray(at + count, at + count * 2);
    at += count * 2;
    const data = new Float32Array(count);
    const k = (p.hi - p.lo) / 65535;
    let first = 0;
    for (let j = 0, i = 0; j < p.n; j++) {
      first = (first + (lo[i] | (hi[i] << 8))) & 0xffff;
      let v = first;
      data[i++] = p.lo + v * k;
      for (let x = 1; x < p.n; x++, i++) {
        v = (v + (lo[i] | (hi[i] << 8))) & 0xffff;
        data[i] = p.lo + v * k;
      }
    }
    planes[p.name] = { n: p.n, data };
  }
  return { size: head.size, period: head.period, ...(planes as unknown as Omit<World, "size" | "period">) };
}

/** Bilinear, texel centres at half cells, clamped at the edge: a GPU's own rule. */
export function readPlane(p: Plane, size: number, x: number, z: number): number {
  const n = p.n;
  const u = Math.min(n - 1, Math.max(0, (x / size + 0.5) * n - 0.5));
  const v = Math.min(n - 1, Math.max(0, (z / size + 0.5) * n - 0.5));
  const i = Math.min(n - 2, u | 0);
  const j = Math.min(n - 2, v | 0);
  const fu = u - i;
  const fv = v - j;
  const o = j * n + i;
  const d = p.data;
  return (d[o] * (1 - fu) + d[o + 1] * fu) * (1 - fv) + (d[o + n] * (1 - fu) + d[o + n + 1] * fu) * fv;
}

/** Ground height, m: positive on land, negative under water. */
export function groundAt(w: World, x: number, z: number): number {
  return readPlane(w.height, w.size, x, z);
}
