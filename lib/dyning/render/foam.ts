/**
 * White water, in two halves: what foam looks like (one tile, drawn once),
 * and where the board has left some (a square of the sea round the rider,
 * kept from frame to frame).
 */
import * as THREE from "three";
import { Pass } from "./pass";

/**
 * The tile. Channels:
 *   r  lace: how much foam there has to be before this spot is white. High
 *      along the walls of the bubbles' rafts, low in their middles, and
 *      evened out so that "a third covered" really is a third.
 *   g  billow: the lumps of thick foam, as a height
 *   ba the slope of the billow, 0.5 is flat
 */
const PATTERN = /* glsl */ `
uvec2 pcg(uvec2 v) { v = v * 1664525u + 1013904223u; v.x += v.y * 1664525u; v.y += v.x * 1664525u; v ^= v >> 16u; v.x += v.y * 1664525u; v.y += v.x * 1664525u; v ^= v >> 16u; return v; }
vec2 hash(vec2 c, float n, uint seed) { uvec2 q = uvec2(ivec2(mod(c, n))) + seed; return vec2(pcg(q)) / 4294967295.0; }
float value(vec2 p, float n, uint seed) {
  p *= n; vec2 i = floor(p), f = fract(p); f = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
  return mix(mix(hash(i, n, seed).x, hash(i + vec2(1, 0), n, seed).x, f.x), mix(hash(i + vec2(0, 1), n, seed).x, hash(i + vec2(1, 1), n, seed).x, f.x), f.y);
}
float fbm(vec2 p, float n, uint seed) {
  float a = 0.5, s = 0.0, w = 0.0;
  for (int i = 0; i < 5; i++) { s += a * value(p, n, seed + uint(i) * 17u); w += a; n *= 2.0; a *= 0.55; }
  return s / w;
}
// Distance to the wall between two cells: x, and to the cell's own middle: y.
vec2 cells(vec2 p, float n, uint seed) {
  p *= n; vec2 i = floor(p), f = fract(p);
  vec2 mg = vec2(0.0), mr = vec2(0.0); float md = 9.0;
  for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
    vec2 g = vec2(x, y); vec2 r = g + 0.08 + 0.84 * hash(i + g, n, seed) - f; float d = dot(r, r);
    if (d < md) { md = d; mr = r; mg = g; }
  }
  float e = 9.0;
  for (int y = -2; y <= 2; y++) for (int x = -2; x <= 2; x++) {
    vec2 g = mg + vec2(x, y); vec2 r = g + 0.08 + 0.84 * hash(i + g, n, seed) - f;
    if (dot(mr - r, mr - r) > 1e-5) e = min(e, dot(0.5 * (mr + r), normalize(r - mr)));
  }
  return vec2(e, sqrt(md));
}
float billow(vec2 p) {
  float s = 0.0, a = 0.5, w = 0.0, n = 5.0;
  for (int i = 0; i < 5; i++) {
    float v = 1.0 - min(1.0, cells(p + 0.03 * float(i), n, 71u + uint(i) * 13u).y * 1.15);
    s += a * v * v * (3.0 - 2.0 * v); w += a; a *= 0.6; n *= 2.0;
  }
  return s / w;
}
void main() {
  vec2 p = vUv;
  vec2 warp = vec2(fbm(p, 5.0, 3u), fbm(p, 5.0, 9u)) - 0.5;
  vec2 warp2 = vec2(fbm(p, 18.0, 23u), fbm(p, 18.0, 29u)) - 0.5;
  vec2 q = p + warp * 0.16 + warp2 * 0.035;
  float a = cells(q, 7.0, 101u).x;
  float b = cells(q + 0.31, 17.0, 211u).x;
  float c = cells(p + warp * 0.08 + warp2 * 0.05, 43.0, 307u).x;
  float d = cells(p + warp2 * 0.03, 96.0, 401u).x;
  float patches = fbm(p + warp * 0.1, 4.0, 503u);
  // Walls get thinner where the patch is thin: that is what makes it lace and not a net.
  float thin = mix(0.42, 0.09, smoothstep(0.35, 0.68, patches));
  float la = 1.0 - smoothstep(0.0, thin + 0.12, a);
  float lb = 1.0 - smoothstep(0.0, thin * 1.5 + 0.1, b);
  float lc = 1.0 - smoothstep(0.0, 0.42, c);
  float ld = 1.0 - smoothstep(0.0, 0.5, d);
  float v = 0.42 * la * la + 0.25 * lb + 0.13 * lc + 0.08 * ld + 0.42 * (patches - 0.5) + 0.12;
  // Even it out: these numbers were read off the tile's own histogram.
  v = clamp((v - LO) / (HI - LO), 0.0, 1.0);
  v = pow(v, GAMMA);
  float e = 1.0 / 1024.0;
  float h = billow(p);
  vec2 g = vec2(billow(p + vec2(e, 0.0)) - h, billow(p + vec2(0.0, e)) - h) / e;
  outColor = vec4(v, h, clamp(0.5 + g * 0.022, 0.0, 1.0));
}
`;

export function drawFoamTile(renderer: THREE.WebGLRenderer, size: number, aniso: number): THREE.WebGLRenderTarget {
  const rt = new THREE.WebGLRenderTarget(size, size, {
    format: THREE.RGBAFormat,
    type: THREE.UnsignedByteType,
    minFilter: THREE.LinearMipmapLinearFilter,
    magFilter: THREE.LinearFilter,
    wrapS: THREE.RepeatWrapping,
    wrapT: THREE.RepeatWrapping,
    generateMipmaps: true,
    depthBuffer: false,
  });
  rt.texture.anisotropy = aniso;
  const pass = new Pass(PATTERN, {}, { LO: "0.02", HI: "0.86", GAMMA: "0.95" });
  pass.run(renderer, rt);
  pass.dispose();
  return rt;
}

/** Side of the square of sea that remembers, m. */
export const WAKE_SIZE = 88;

/**
 * r: foam 0..1, g: how the water stands up or is pressed down, m, b: how
 * fresh it is. Kept in rest space, so a track is carried up a face and
 * over with the water it was cut in.
 */
const WAKE = /* glsl */ `
uniform sampler2D uWas; uniform vec2 uShift; uniform float uDt; uniform float uTexel;
uniform vec4 uCut[3]; uniform vec4 uHow[3];
float near(vec2 p, vec2 a, vec2 b, out float along) { vec2 d = b - a; along = clamp(dot(p - a, d) / max(dot(d, d), 1e-6), 0.0, 1.0); return length(p - a - d * along); }
void main() {
  vec2 from = vUv + uShift;
  vec4 w = vec4(0.0);
  if (all(greaterThan(from, vec2(0.0))) && all(lessThan(from, vec2(1.0)))) {
    w = texture(uWas, from);
    // Foam spreads a little as it dies.
    vec4 round = texture(uWas, from + vec2(uTexel, 0.0)) + texture(uWas, from - vec2(uTexel, 0.0)) + texture(uWas, from + vec2(0.0, uTexel)) + texture(uWas, from - vec2(0.0, uTexel));
    w = mix(w, round * 0.25, min(uDt * vec4(1.1, 2.2, 1.0, 1.0), 0.5));
  }
  w.r *= exp(-uDt * mix(0.55, 0.16, w.r)); w.r = max(0.0, w.r - uDt * 0.012);
  w.g *= exp(-uDt * 0.95);
  w.b *= exp(-uDt * 1.6);
  vec2 p = (vUv - 0.5) * ${WAKE_SIZE.toFixed(1)};
  for (int i = 0; i < 3; i++) {
    if (uHow[i].x <= 0.0) continue;
    float along; float d = near(p, uCut[i].xy, uCut[i].zw, along);
    float r = uHow[i].x;
    float core = 1.0 - smoothstep(r * 0.55, r * 1.25, d);
    w.r = max(w.r, core * uHow[i].y);
    w.b = max(w.b, core);
    // The hull presses a groove and pushes up a lip on each side of it. Squares are multiplied: what pow gives for less than nought is up
    // to the card, and where it is no number the track would keep it and pass it on to its neighbours.
    float lip = (d - r * 1.55) / (r * 0.6);
    float groove = -exp(-d * d / (r * r * 0.5)) + 0.85 * exp(-lip * lip);
    w.g = mix(w.g, groove * uHow[i].z, (1.0 - smoothstep(r * 2.0, r * 2.9, d)) * uHow[i].w);
  }
  // A soft shore to the square, so that nothing is seen to end.
  outColor = w;
}
`;

export type Cut = {
  /** From and to, in rest space, m. */
  a0: number;
  b0: number;
  a1: number;
  b1: number;
  /** Half width, m; foam 0..1; how deep it cuts, m. */
  r: number;
  foam: number;
  cut: number;
};

export type Wake = {
  readonly uniforms: { uWake: THREE.IUniform<THREE.Texture>; uWakeAt: THREE.IUniform<THREE.Vector3> };
  /** Move the square to (a, b) and draw this frame's cuts, three at most. */
  update(renderer: THREE.WebGLRenderer, a: number, b: number, dt: number, cuts: Cut[]): void;
  clear(renderer: THREE.WebGLRenderer): void;
  dispose(): void;
};

export function createWake(size: number, type: THREE.TextureDataType): Wake {
  const make = () =>
    new THREE.WebGLRenderTarget(size, size, {
      format: THREE.RGBAFormat,
      type,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: false,
    });
  let now = make();
  let was = make();
  const texel = WAKE_SIZE / size;
  const cutV = [new THREE.Vector4(), new THREE.Vector4(), new THREE.Vector4()];
  const howV = [new THREE.Vector4(), new THREE.Vector4(), new THREE.Vector4()];
  const own = {
    uWas: { value: was.texture },
    uShift: { value: new THREE.Vector2() },
    uDt: { value: 0 },
    uTexel: { value: 1 / size },
    uCut: { value: cutV },
    uHow: { value: howV },
  };
  const pass = new Pass(WAKE, own);
  // Where the square's middle is, in whole texels: moving it by less would blur it away in a second.
  let ia = 0;
  let ib = 0;
  let fresh = true;
  const uniforms = { uWake: { value: now.texture as THREE.Texture }, uWakeAt: { value: new THREE.Vector3(0, 0, WAKE_SIZE) } };
  return {
    uniforms,
    update(renderer, a, b, dt, cuts) {
      const na = Math.round(a / texel);
      const nb = Math.round(b / texel);
      own.uShift.value.set((na - ia) / size, (nb - ib) / size);
      if (fresh) own.uShift.value.set(9, 9);
      fresh = false;
      ia = na;
      ib = nb;
      const ca = ia * texel;
      const cb = ib * texel;
      for (let i = 0; i < 3; i++) {
        const c = cuts[i];
        if (!c) {
          howV[i].set(0, 0, 0, 0);
          continue;
        }
        cutV[i].set(c.a0 - ca, c.b0 - cb, c.a1 - ca, c.b1 - cb);
        howV[i].set(c.r, c.foam, c.cut, c.cut === 0 ? 0 : 1);
      }
      own.uDt.value = dt;
      own.uWas.value = now.texture;
      const t = was;
      was = now;
      now = t;
      pass.run(renderer, now);
      uniforms.uWake.value = now.texture;
      uniforms.uWakeAt.value.set(ca, cb, WAKE_SIZE);
    },
    clear() {
      fresh = true;
    },
    dispose() {
      now.dispose();
      was.dispose();
      pass.dispose();
    },
  };
}
