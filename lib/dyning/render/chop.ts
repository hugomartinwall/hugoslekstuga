/**
 * The small water: ripples the wind makes, on two square tiles that
 * repeat. Each frame a few dozen travelling waves are summed into a
 * texture: slope east, slope south, height, and how much the surface bends
 * (which is what focuses light on the bottom).
 *
 * The wind is light and blows off the land, as it does on the good days,
 * so the ripples run out to sea against the swell and leave the faces
 * clean.
 */
import * as THREE from "three";
import { Pass } from "./pass";

/** Side of each tile, m. The ratio is no simple fraction, so the pair never repeats together. */
export const CHOP_TILES = [37, 7.3] as const;

type Ripple = { kx: number; kz: number; amp: number; w: number; ph: number };

/** The way the wind blows: from the north-east. */
const WIND = Math.atan2(0.72, -0.69);

/** A fixed list, so that every visit has the same sea. */
function ripples(tile: number, count: number, rms: number, lo: number, hi: number, seed: number): Ripple[] {
  let s = seed;
  const rnd = () => {
    s = (Math.imul(s, 1664525) + 1013904223) >>> 0;
    return s / 4294967296;
  };
  const out: Ripple[] = [];
  const taken = new Set<string>();
  let guard = 0;
  while (out.length < count && guard++ < 4000) {
    // Evenly in the logarithm of the wavelength, thicker along the wind.
    const f = (out.length + rnd()) / count;
    const n = lo * (hi / lo) ** f;
    const spread = (rnd() + rnd() + rnd() - 1.5) * 1.5 * (0.7 + 0.5 * f);
    const a = WIND + spread;
    const i = Math.round(Math.cos(a) * n);
    const j = Math.round(Math.sin(a) * n);
    const key = `${i},${j}`;
    if ((i === 0 && j === 0) || taken.has(key) || taken.has(`${-i},${-j}`)) continue;
    taken.add(key);
    const kx = (Math.PI * 2 * i) / tile;
    const kz = (Math.PI * 2 * j) / tile;
    const k = Math.hypot(kx, kz);
    // Gravity for the long ones, skin for the short.
    const w = Math.sqrt(9.81 * k + 7.4e-5 * k * k * k);
    const along = Math.cos(a - WIND);
    out.push({ kx, kz, amp: (0.35 + 0.65 * along * along) / k ** 1.12, w, ph: rnd() * Math.PI * 2 });
  }
  const now = Math.sqrt(out.reduce((q, r) => q + (r.amp * Math.hypot(r.kx, r.kz)) ** 2 / 2, 0));
  for (const r of out) r.amp *= rms / now;
  return out;
}

const frag = (count: number, tile: number): string => /* glsl */ `
uniform vec4 uRipple[${count}];
void main() {
  vec2 p = vUv * ${tile.toFixed(2)};
  vec4 sum = vec4(0.0);
  for (int i = 0; i < ${count}; i++) {
    vec4 r = uRipple[i];
    float ph = dot(r.xy, p) + r.w;
    float s = sin(ph);
    float c = cos(ph);
    // A wave's back is broader than its crest: bend the sine a little.
    float bend = 1.0 + 0.35 * s;
    sum.xy += r.xy * (r.z * c * bend);
    sum.z += r.z * (s + 0.175 * s * s - 0.0875);
    sum.w += dot(r.xy, r.xy) * r.z * s;
  }
  outColor = sum;
}
`;

export type Chop = {
  readonly near: THREE.Texture;
  readonly far: THREE.Texture;
  /** How much slope each mip level has averaged away, per tile: the glitter needs it back as roughness. */
  readonly lostFar: Float32Array;
  readonly lostNear: Float32Array;
  update(renderer: THREE.WebGLRenderer, time: number): void;
  dispose(): void;
};

export function createChop(size: number, type: THREE.TextureDataType, aniso: number): Chop {
  const make = () => {
    const t = new THREE.WebGLRenderTarget(size, size, {
      format: THREE.RGBAFormat,
      type,
      minFilter: THREE.LinearMipmapLinearFilter,
      magFilter: THREE.LinearFilter,
      wrapS: THREE.RepeatWrapping,
      wrapT: THREE.RepeatWrapping,
      generateMipmaps: true,
      depthBuffer: false,
    });
    t.texture.anisotropy = aniso;
    return t;
  };
  const few = size < 256;
  const sets = [
    { tile: CHOP_TILES[0], list: ripples(CHOP_TILES[0], few ? 26 : 40, 0.082, 2, 26, 11), rt: make() },
    { tile: CHOP_TILES[1], list: ripples(CHOP_TILES[1], few ? 26 : 42, 0.105, 3, 44, 29), rt: make() },
  ].map((s) => {
    const uRipple = { value: s.list.map((r) => new THREE.Vector4(r.kx, r.kz, r.amp, r.ph)) };
    return { ...s, uRipple, pass: new Pass(frag(s.list.length, s.tile), { uRipple }) };
  });
  const lost = (list: Ripple[], tile: number) => {
    const out = new Float32Array(10);
    for (let m = 0; m < 10; m++) {
      // A mip texel this wide averages away waves shorter than about two of it.
      const cut = (2.2 * tile * 2 ** m) / size;
      for (const r of list) {
        const k = Math.hypot(r.kx, r.kz);
        const wl = (Math.PI * 2) / k;
        const gone = Math.min(1, Math.max(0, (cut * 1.5 - wl) / cut));
        out[m] += ((r.amp * k) ** 2 / 2) * gone;
      }
    }
    return out;
  };
  return {
    far: sets[0].rt.texture,
    near: sets[1].rt.texture,
    lostFar: lost(sets[0].list, sets[0].tile),
    lostNear: lost(sets[1].list, sets[1].tile),
    update(renderer, time) {
      for (const s of sets) {
        for (let i = 0; i < s.list.length; i++) s.uRipple.value[i].w = (s.list[i].ph - s.list[i].w * time) % (Math.PI * 2);
        s.pass.run(renderer, s.rt);
      }
    },
    dispose() {
      for (const s of sets) {
        s.rt.dispose();
        s.pass.dispose();
      }
    },
  };
}
