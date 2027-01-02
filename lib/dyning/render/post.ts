/**
 * The lens: from light to the screen.
 *
 * The scene is drawn in linear light, as bright as it is, into a half-float
 * target. What is brighter than paint is spread through a chain of smaller
 * pictures, which is the glow. Then one last pass does everything a lens and
 * a film do, once each: water on the glass, the barrel closing in, the film
 * curve (light.ts), and a grain finer than one step of the screen, so a sky
 * never shows bands.
 *
 * Low quality does not draw its edges four times over. The last pass finds
 * them and smooths them afterwards. It leaves out the prism at the rim, and
 * its glow is three pictures, none above a quarter of the size.
 */
import * as THREE from "three";
import type { QualityTier } from "../types";
import { air, FILM_GLSL, settled, waterline } from "./light";
import { floatTarget } from "./pass";

export type PostOptions = {
  /** Light.exposure. */
  exposure: number;
  /** 0 above the water, 1 below. In between, the waterline stands that far up the glass. */
  under: number;
  /** 0..1 shut in under the lip. */
  barrel: number;
  /** 0..1: how fast it goes. 1 is as fast as anybody ever gets. */
  speed: number;
  /** 0..1 fades the picture to the dark of deep water. */
  veil: number;
  /** 0..1, a burst of light: out of the barrel, into the sun. */
  flash: number;
  /** Seconds. Only differences matter. */
  time: number;
  reducedMotion: boolean;
  /** Where he is in the picture, 0..1 from its lower left corner: no big drop lands on the glass before him. Null: he is not in it. */
  him?: readonly [x: number, y: number] | null;
  /** A photograph, taken by somebody who stands beside: their lens is dry and wide open, and this one remembers nothing of it. */
  still?: boolean;
};

export type Post = {
  /**
   * Get every shader ready, this one's and the scene's. Three makes another
   * program for a picture that goes to the screen than for one that goes
   * into a target, so renderer.compileAsync by itself readies the wrong ones.
   */
  warm(scene: THREE.Scene, camera: THREE.Camera): Promise<void>;
  /** The same for something that is not in the scene yet. Gives what has been asked for: light.ts, `settled` says when it is there. */
  prepare(root: THREE.Object3D, scene: THREE.Scene, camera: THREE.Camera): Set<THREE.Material>;
  render(scene: THREE.Scene, camera: THREE.Camera, opts: PostOptions): void;
  /** CSS size and pixels per CSS pixel. A lower dpr than the canvas has is fine: the last pass scales up. */
  resize(w: number, h: number, dpr: number): void;
  /** Quick, and safe in the middle of play: nothing is compiled for it. */
  setQuality(q: QualityTier): void;
  dispose(): void;
};

type Budget = { samples: number; levels: number; prism: boolean; shafts: boolean };
const BUDGETS: Record<QualityTier, Budget> = {
  low: { samples: 0, levels: 3, prism: false, shafts: false },
  medium: { samples: 4, levels: 5, prism: true, shafts: false },
  high: { samples: 4, levels: 6, prism: true, shafts: true },
};
/** How much each size of glow counts for, narrow to wide. */
const SPREAD = [0.5, 0.36, 0.26, 0.2, 0.16, 0.12];

const HEAD = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
in vec2 vUv; out vec4 o;
`;
const VERT = /* glsl */ `
in vec3 position; out vec2 vUv;
void main() { vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }
`;

/** To a quarter of the size, and only what outshines paint. Sparks are weighed down, or the glitter would flash. */
const BRIGHT_FRAG = /* glsl */ `
${HEAD}
uniform sampler2D uFrom; uniform vec2 uTexel; uniform float uExposure;
vec4 tap(vec2 at) {
  vec3 c = texture(uFrom, at).rgb;
  // A pixel that is no number at all would be smeared over the whole picture by the halvings: here it ends.
  if (!(c.r + c.g + c.b < 6e4)) return vec4(0.0, 0.0, 0.0, 1.0);
  c = min(c * uExposure, vec3(24.0));
  float n = max(c.r, max(c.g, c.b));
  float k = clamp(n - 1.0, 0.0, 1.2);
  c *= max(k * k * 0.42, n - 1.6) / max(n, 1e-3);
  return vec4(c, 1.0) / (1.0 + 0.35 * n);
}
void main() {
  vec4 s = tap(vUv + uTexel * vec2(-1, -1)) + tap(vUv + uTexel * vec2(1, -1)) + tap(vUv + uTexel * vec2(-1, 1)) + tap(vUv + uTexel * vec2(1, 1));
  o = vec4(max(s.rgb / s.a, 0.0), 1.0);
}
`;
/** Halving, wide enough that nothing blinks as it moves. */
const DOWN_FRAG = /* glsl */ `
${HEAD}
uniform sampler2D uFrom; uniform vec2 uTexel;
void main() {
  vec3 c = texture(uFrom, vUv).rgb * 4.0;
  c += texture(uFrom, vUv + uTexel * vec2(-1, -1)).rgb + texture(uFrom, vUv + uTexel * vec2(1, -1)).rgb
     + texture(uFrom, vUv + uTexel * vec2(-1, 1)).rgb + texture(uFrom, vUv + uTexel * vec2(1, 1)).rgb;
  o = vec4(c * 0.125, 1.0);
}
`;
/** Back up, laid over the next size with a soft tent. */
const UP_FRAG = /* glsl */ `
${HEAD}
uniform sampler2D uFrom; uniform vec2 uTexel; uniform float uShare;
void main() {
  vec3 c = (texture(uFrom, vUv + uTexel * vec2(-1, 0)).rgb + texture(uFrom, vUv + uTexel * vec2(1, 0)).rgb
     + texture(uFrom, vUv + uTexel * vec2(0, -1)).rgb + texture(uFrom, vUv + uTexel * vec2(0, 1)).rgb) * 2.0
     + texture(uFrom, vUv + uTexel * vec2(-1, -1)).rgb + texture(uFrom, vUv + uTexel * vec2(1, -1)).rgb
     + texture(uFrom, vUv + uTexel * vec2(-1, 1)).rgb + texture(uFrom, vUv + uTexel * vec2(1, 1)).rgb
     + texture(uFrom, vUv).rgb * 4.0;
  o = vec4(c * (uShare / 16.0), 1.0);
}
`;
/** The sun's glow dragged away from it, so whatever stands before it throws a shaft. */
const SHAFT_FRAG = /* glsl */ `
${HEAD}
uniform sampler2D uFrom; uniform vec2 uSun; uniform float uAspect;
void main() {
  vec2 step_ = (uSun - vUv) * (0.78 / 20.0);
  float grain = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715))));
  vec2 at = vUv + step_ * grain;
  vec3 c = vec3(0.0); float w = 1.0, all = 0.0;
  for (int i = 0; i < 20; i++) {
    vec2 off = (at - uSun) * vec2(uAspect, 1.0);
    c += min(textureLod(uFrom, at, 0.0).rgb, vec3(4.0)) * w * exp(-dot(off, off) * 14.0);
    all += w; w *= 0.93; at += step_;
  }
  o = vec4(c / all, 1.0);
}
`;

/** Water on the glass: each drop a little lens. xy which way it bends, z how thick, for the light on its rim; all times w, so that the edges filter well. */
const DROP_VERT = /* glsl */ `
in vec3 position; in vec4 aDrop; in vec2 aKind; out vec2 vAt; out vec3 vKind;
uniform float uAspect;
void main() {
  // A little wider than round, for the bumps.
  vAt = position.xy * 1.3;
  vKind = vec3(aKind, clamp(aDrop.w, 0.0, 1.0));
  vec2 r = aDrop.z * 1.3 * vec2(1.0 / uAspect, aKind.y) / sqrt(aKind.y);
  gl_Position = vec4((aDrop.xy + position.xy * r) * 2.0 - 1.0, 0.0, 1.0);
}
`;
const DROP_FRAG = /* glsl */ `
precision highp float;
in vec2 vAt; in vec3 vKind; out vec4 o;
void main() {
  // Pulled out of round, each its own way, and heavier below than above.
  vec2 p = vAt, q = p * p;
  float l = length(p) + 1e-4, a = vKind.x * 6.2831853, b = a * 2.7 + 1.0;
  float two = (q.x - q.y) * cos(a) + 2.0 * p.x * p.y * sin(a);
  float three = (p.x * (q.x - 3.0 * q.y) * cos(b) + p.y * (3.0 * q.x - q.y) * sin(b)) / l;
  float r2 = l * l + 0.20 * two + 0.15 * three + 0.16 * p.y * l;
  if (r2 > 1.0) discard;
  float body = 1.0 - max(r2, 0.0);
  float there = smoothstep(0.0, 0.2, body) * vKind.z;
  o = vec4(vec3(p / max(l, 1.0) * 0.5 + 0.5, sqrt(body)) * there, there);
}
`;

// Every read names its mip, so that what stands inside an if is really left out when it is not wanted.
const LENS_FRAG = /* glsl */ `
${HEAD}
uniform sampler2D uScene, uGlow, uDrops, uShafts;
uniform vec2 uTexel;
uniform vec3 uGleam;
uniform float uAspect, uExposure, uUnder, uLine, uBarrel, uRush, uVeil, uFlash, uTime, uWet, uSheet, uSway, uShaft, uPrism, uSmooth;
${FILM_GLSL}
vec3 scene(vec2 at) { return textureLod(uScene, at, 0.0).rgb; }
/** The light there, pressed into 0..1 about as the film will: otherwise the brighter side of an edge eats the other one. */
vec3 pressed(vec2 at) {
  vec3 c = clamp(scene(at) * uExposure, 0.0, 6e4);
  return c / (1.0 + max(c.r, max(c.g, c.b)));
}
/** For who has no samples: where two things meet, a pixel takes some of the light from along the edge. Its four corners say whether there is one, and which way it runs. */
vec3 smoothed(vec2 at) {
  const vec3 EYE = vec3(0.299, 0.587, 0.114);
  vec3 c = pressed(at);
  float m = dot(c, EYE);
  vec4 l = vec4(dot(pressed(at - uTexel), EYE), dot(pressed(at + uTexel * vec2(1, -1)), EYE), dot(pressed(at + uTexel * vec2(-1, 1)), EYE), dot(pressed(at + uTexel), EYE));
  float least = min(m, min(min(l.x, l.y), min(l.z, l.w))), most = max(m, max(max(l.x, l.y), max(l.z, l.w)));
  // What a wall or the sand is made of is no edge.
  if (most - least > max(0.04, most * 0.18)) {
    vec2 along = vec2(l.z + l.w - l.x - l.y, l.x + l.z - l.y - l.w);
    float thin = max((l.x + l.y + l.z + l.w) * 0.03125, 0.0078125);
    along = clamp(along / (min(abs(along.x), abs(along.y)) + thin), -6.0, 6.0) * uTexel;
    vec3 near = 0.5 * (pressed(at - along / 6.0) + pressed(at + along / 6.0));
    vec3 far = 0.5 * near + 0.25 * (pressed(at - along * 0.5) + pressed(at + along * 0.5));
    // So far out that it has met something else: then only what is near.
    float n = dot(far, EYE);
    // Not all of it: a rope or the leg of a chair is all edge, and would be gone.
    c = mix(c, n < least || n > most ? near : far, 0.86);
  }
  return c / (max(1.0 - max(c.r, max(c.g, c.b)), 1e-4) * uExposure);
}
float dice(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }

void main() {
  vec2 uv = vUv, mid = uv - 0.5;
  // 1 in the corners whatever the shape of the screen.
  vec2 wide = mid * vec2(uAspect, 1.0);
  float r2 = dot(wide, wide) / (0.25 * (uAspect * uAspect + 1.0));

  // ---------- where to look ----------
  // Under water the picture sways; the line where the water stands climbs the glass.
  float sunk = 0.0, line = 0.0;
  if (uUnder > 0.001) {
    float lap = 0.030 * sin(uv.x * 7.0 + uTime * 2.3) + 0.014 * sin(uv.x * 17.0 - uTime * 3.1);
    float up = uLine + lap * uSway - uv.y;
    sunk = smoothstep(-0.004, 0.012, up);
    line = exp(-up * up * 1800.0);
    uv += sunk * uSway * 0.0055 * vec2(sin(uv.y * 11.0 + uTime * 1.9) + 0.6 * sin(uv.y * 23.0 - uTime * 2.7), cos(uv.x * 9.0 + uTime * 1.6));
    // Water creeps a little way up the glass, and bends what is behind it. Gently: any steeper and the picture would be smeared there.
    uv.y -= 0.024 * exp(-up * up * 420.0);
  }
  // The sheet of water that runs off the glass when the camera comes up.
  if (uSheet > 0.002) {
    vec2 q = vec2(uv.x * uAspect * 5.0, uv.y * 1.3 + uTime * 1.6 * uSway);
    float f = sin(q.x * 1.7 + sin(q.y * 3.1) * 1.3) + 0.6 * sin(q.x * 3.9 - q.y * 4.7 + sin(q.y * 7.3)) + 0.35 * sin(q.x * 9.1 + q.y * 6.1);
    uv += uSheet * 0.016 * vec2(f, 0.7 * cos(q.x * 2.3 + q.y * 5.0));
  }
  vec4 drop = vec4(0.0);
  if (uWet > 0.002) {
    drop = textureLod(uDrops, vUv, 0.0) * (1.0 - sunk);
    if (drop.w > 0.004) {
      drop.xyz = vec3(drop.xy / drop.w * 2.0 - 1.0, drop.z / drop.w);
      // A drop shows the whole view, small and upside down: the sea on top, the sky below. What it wants from beside the picture it takes from inside.
      uv = abs(uv - drop.xy * drop.w * vec2(0.24 / uAspect, 0.24) * (0.3 + 0.7 * dot(drop.xy, drop.xy)));
      uv = 1.0 - abs(1.0 - uv);
    } else drop = vec4(0.0);
  }

  // ---------- the light ----------
  vec3 c = uSmooth > 0.5 ? smoothed(uv) : scene(uv);
  if (uPrism > 0.5) {
    // Glass bends blue more than red: a hair at the rim, more when the water rushes past.
    vec2 bend = mid * r2 * (0.0016 + 0.0042 * uRush + 0.004 * sunk + 0.003 * uFlash);
    c.r = scene(uv - bend).r;
    c.b = scene(uv + bend).b;
  }
  // Out of focus: everything under water, and the little picture in a drop, which would sparkle otherwise.
  if (sunk > 0.001 || drop.w > 0.0) {
    vec2 s = uTexel * (drop.w > 0.0 ? 5.5 : 2.2);
    vec3 soft = scene(uv + s * vec2(1.0, 0.35)) + scene(uv + s * vec2(-0.35, 1.0)) + scene(uv - s * vec2(1.0, 0.35)) + scene(uv + s * vec2(0.35, -1.0));
    c = mix(c, soft * 0.25, max(0.75 * sunk, 0.85 * drop.w));
  }
  c = max(c, 0.0) * uExposure;
  c += textureLod(uGlow, uv, 0.0).rgb * (0.55 + 0.6 * uFlash + 0.35 * sunk);
  if (uShaft > 0.0) c += textureLod(uShafts, uv, 0.0).rgb * uShaft;

  // ---------- water in the way ----------
  if (sunk > 0.001) {
    c *= mix(vec3(1.0), vec3(0.62, 0.96, 1.04), sunk);
    // Light leaning down through it.
    float lean = uv.x * uAspect + (1.0 - uv.y) * 0.45;
    float ray = 0.5 + 0.5 * sin(lean * 9.0 + sin(uTime * 0.5) * 1.5) * sin(lean * 5.3 - uTime * 0.37 + 1.0);
    c *= 1.0 + sunk * 0.35 * ray * ray * uv.y;
    c *= 1.0 - 0.38 * sunk * r2;
    c = mix(c, c * 1.5 + 0.02, line * 0.7);
  }
  if (drop.w > 0.0) {
    // Dark along the upper rim and bright along the lower one, where it gathers the sky; and one spark of the light itself.
    float rim = 1.0 - drop.z;
    c *= 1.0 + drop.w * (0.10 - rim * rim * (0.42 + 0.62 * drop.y));
    vec2 g = drop.xy - vec2(-0.34, 0.42);
    c += drop.w * exp(-dot(g, g) * 46.0) * uGleam * uExposure;
  }

  // ---------- the lens ----------
  c *= 1.0 - 0.20 * r2 * r2 - 0.10 * r2;
  // In the barrel the rim goes dark and green, as if one looked out of it with narrowed eyes.
  float shut = smoothstep(0.16, 1.05, r2) * uBarrel;
  c *= mix(vec3(1.0), vec3(0.22, 0.38, 0.43), shut);
  c += uFlash * vec3(1.0, 0.92, 0.76) * (0.75 - 0.45 * r2);
  // The veil: the light sinks away, red first, as if the sea closed over the lens.
  c *= pow(vec3(0.03, 0.10, 0.13), vec3(uVeil));

  // ---------- the film ----------
  c = dyFilm(c);
  float grey = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = max(mix(vec3(grey), c, 1.09), 0.0);
  // Shade leans to the sea, light to the sun.
  c *= mix(vec3(0.965, 1.0, 1.045), vec3(1.018, 1.0, 0.972), smoothstep(0.04, 0.6, grey));
  c = mix(c, vec3(0.0035, 0.013, 0.021), smoothstep(0.5, 1.0, uVeil));
  c = clamp(c, 0.0, 1.0);
  c = mix(12.92 * c, 1.055 * pow(max(c, 1e-6), vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
  vec2 at = gl_FragCoord.xy + fract(uTime * 7.13) * 61.0;
  c += (dice(at) + dice(at + 41.7) - 1.0) / 255.0;
  o = vec4(c, 1.0);
}
`;

// ---------------------------------------------------------------- drops

const DROPS = 104;
/** That many fall on the glass at most. The others are kept for the beads which the running ones leave behind. */
const FALL = 76;
/** How long a wetting lasts, s. */
const DRY = 5.5;
/** A drop this big shows its own little picture, and whatever is behind it is gone. It lands this far from him, in heights of the picture. */
const BIG = 0.01;
const CLEAR = 0.2;

/** Where a drop of this size lands: anywhere on the glass, and a little over it; but a big one not before him. */
export function landing(size: number, him: readonly [x: number, y: number] | null, aspect: number, dice: () => number = Math.random): [x: number, y: number] {
  for (let k = 0; ; k++) {
    const x = dice();
    const y = dice() * 1.1;
    if (!him || size < BIG || k > 5 || Math.hypot((x - him[0]) * aspect, y - him[1]) > CLEAR) return [x, y];
  }
}

export function createPost(renderer: THREE.WebGLRenderer, quality: QualityTier): Post {
  const tri = new THREE.BufferGeometry();
  tri.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const scene = new THREE.Scene();
  const eye = new THREE.Camera();
  const quad = new THREE.Mesh<THREE.BufferGeometry, THREE.Material>(tri);
  quad.frustumCulled = false;
  quad.matrixAutoUpdate = false;
  scene.add(quad);
  const pass = (frag: string, uniforms: Record<string, THREE.IUniform>, add = false): THREE.RawShaderMaterial =>
    new THREE.RawShaderMaterial({
      glslVersion: THREE.GLSL3, vertexShader: VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false,
      blending: add ? THREE.CustomBlending : THREE.NoBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor,
    });
  const from = (): { uFrom: THREE.IUniform<THREE.Texture | null>; uTexel: THREE.IUniform<THREE.Vector2> } => ({ uFrom: { value: null }, uTexel: { value: new THREE.Vector2() } });
  const brightU = { ...from(), uExposure: { value: 1 } };
  const downU = from();
  const upU = { ...from(), uShare: { value: 1 } };
  const shaftU = { uFrom: { value: null as THREE.Texture | null }, uSun: { value: new THREE.Vector2() }, uAspect: { value: 1 } };
  const bright = pass(BRIGHT_FRAG, brightU);
  const down = pass(DOWN_FRAG, downU);
  const up = pass(UP_FRAG, upU, true);
  const shaft = pass(SHAFT_FRAG, shaftU);

  // ---------- the drops ----------
  const dropG = new THREE.InstancedBufferGeometry();
  dropG.setAttribute("position", new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0]), 3));
  dropG.setIndex([0, 1, 2, 2, 1, 3]);
  /** Per drop, for the GPU: where, how big, how much of it is left; which shape, and how tall for its width. */
  const dropA = new THREE.InstancedBufferAttribute(new Float32Array(DROPS * 4), 4).setUsage(THREE.DynamicDrawUsage);
  const dropK = new THREE.InstancedBufferAttribute(new Float32Array(DROPS * 2).fill(1), 2).setUsage(THREE.DynamicDrawUsage);
  dropG.setAttribute("aDrop", dropA);
  dropG.setAttribute("aKind", dropK);
  dropG.instanceCount = DROPS;
  const dropU = { uAspect: { value: 1 } };
  const dropM = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3, vertexShader: DROP_VERT, fragmentShader: DROP_FRAG, uniforms: dropU, depthTest: false, depthWrite: false, blending: THREE.NoBlending,
  });
  const dropMesh = new THREE.Mesh(dropG, dropM);
  dropMesh.frustumCulled = false;
  const dropScene = new THREE.Scene();
  dropScene.add(dropMesh);
  /** And for here: size, speed, when it lets go, when it is dry. */
  const drop = new Float32Array(DROPS * 4);
  let wet = 0;
  let sheet = 0;
  let trail = 0;
  let sunk = false;
  let shut = false;
  let lastTime = -1;
  const put = (i: number, x: number, y: number, size: number, hold: number, dry: number, tall: number): void => {
    dropA.setXYZW(i, x, y, size, 1);
    dropK.setXY(i, Math.random(), tall);
    drop[i * 4] = size;
    drop[i * 4 + 1] = 0;
    drop[i * 4 + 2] = hold;
    drop[i * 4 + 3] = dry;
  };
  const wetten = (how: number, him: readonly [number, number] | null): void => {
    wet = Math.max(wet, how);
    for (let i = 0; i < DROPS; i++) {
      // A few big ones in a mist of small ones.
      const big = Math.random() ** 4;
      const size = i < FALL * how ? 0.004 + 0.034 * big : 0;
      const [x, y] = landing(size, him, dropU.uAspect.value);
      put(i, x, y, size, 0.25 + 2.4 * Math.random() * (1.2 - big), DRY * (0.25 + 0.75 * Math.random()) * (0.5 + 0.5 * how), 1 + 0.3 * Math.random());
    }
  };
  /** A running drop leaves a bead where it was, if there is one to spare. */
  const bead = (x: number, y: number, size: number): void => {
    for (let k = 0; k < DROPS; k++) {
      trail = (trail + 1) % DROPS;
      if (drop[trail * 4] > 0) continue;
      const tall = 1 + 1.6 * Math.random() ** 2;
      put(trail, x + (Math.random() - 0.5) * size * 0.5, y, size * (0.12 + 0.24 * Math.random()), 99, 0.5 + 1.6 * Math.random(), tall);
      return;
    }
  };
  /** It drinks the smaller ones that it meets. */
  const drink = (i: number, x: number, y: number): void => {
    const r = drop[i * 4];
    for (let k = 0; k < DROPS; k++) {
      const s = drop[k * 4];
      if (s <= 0 || s >= r || k === i) continue;
      const dx = (dropA.getX(k) - x) * dropU.uAspect.value;
      const dy = dropA.getY(k) - y;
      if (dy > r * 0.6 || dx * dx + dy * dy > (r + s * 0.4) ** 2) continue;
      drop[i * 4] = Math.min(0.046, Math.cbrt(r * r * r + s * s * s));
      drop[k * 4] = 0;
      dropA.setZ(k, 0);
    }
  };
  const runDrops = (dt: number, still: boolean): void => {
    let left = 0;
    for (let i = 0; i < DROPS; i++) {
      const j = i * 4;
      if (drop[j] <= 0) continue;
      drop[j + 2] -= dt;
      drop[j + 3] -= dt;
      const life = Math.min(1, Math.max(0, drop[j + 3] / 0.9));
      let y = dropA.getY(i);
      if (!still && drop[j + 2] < 0 && drop[j] > 0.013) {
        // The heavy ones let go, in fits and starts.
        const pull = 0.06 + 10 * drop[j];
        drop[j + 1] += (pull * Math.max(0.06, Math.sin(drop[j + 2] * 2.7 + i) + 0.35 * Math.sin(drop[j + 2] * 7.1 + i * 2)) - drop[j + 1]) * (1 - Math.exp(-dt * 6));
        const by = drop[j + 1] * dt;
        const x = dropA.getX(i) + Math.sin(y * 23 + i) * 0.12 * by;
        if (Math.random() * drop[j] * 0.9 < by) {
          bead(x, y + drop[j] * 1.2, drop[j]);
          drop[j] *= 0.988;
        }
        y -= by;
        drink(i, x, y);
        dropA.setXY(i, x, y);
        dropK.setY(i, 1 + 0.3 * dropK.getX(i) + Math.min(0.7, drop[j + 1] * 1.8));
      }
      if (drop[j + 3] <= 0 || y < -0.1) {
        drop[j] = 0;
        dropA.setZ(i, 0);
        continue;
      }
      dropA.setZ(i, drop[j] * (0.35 + 0.65 * life));
      dropA.setW(i, life);
      left++;
    }
    dropA.needsUpdate = dropK.needsUpdate = true;
    if (left === 0) wet = 0;
  };

  // ---------- made again for each quality and size ----------
  let budget = BUDGETS[quality];
  let width = 1;
  let height = 1;
  let hdr: THREE.WebGLRenderTarget | null = null;
  let glass: THREE.WebGLRenderTarget | null = null;
  let beams: THREE.WebGLRenderTarget | null = null;
  const chain: THREE.WebGLRenderTarget[] = [];
  const dark = new THREE.DataTexture(new Uint8Array([0, 0, 0, 0]), 1, 1);
  dark.needsUpdate = true;
  const lensU = {
    uScene: { value: null as THREE.Texture | null }, uGlow: { value: dark as THREE.Texture }, uDrops: { value: dark as THREE.Texture }, uShafts: { value: dark as THREE.Texture },
    uTexel: { value: new THREE.Vector2() }, uAspect: { value: 1 }, uExposure: { value: 1 }, uUnder: { value: 0 }, uLine: { value: 0 }, uBarrel: { value: 0 }, uRush: { value: 0 },
    uVeil: { value: 0 }, uFlash: { value: 0 }, uTime: { value: 0 }, uWet: { value: 0 }, uSheet: { value: 0 }, uSway: { value: 1 }, uShaft: { value: 0 },
    uPrism: { value: 0 }, uSmooth: { value: 0 }, uGleam: { value: new THREE.Vector3() },
  };
  const lens = pass(LENS_FRAG, lensU);

  /** Half floats where they can be drawn into, and as many samples of them as this card has: some do fewer than they do of bytes, and asking for more is an error and a black picture. */
  const deep = floatTarget(renderer);
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const most = (gl.getInternalformatParameter(gl.RENDERBUFFER, deep === THREE.HalfFloatType ? gl.RGBA16F : gl.RGBA8, gl.SAMPLES) as Int32Array | null)?.[0] ?? 0;
  const small = (w: number, h: number, type: THREE.TextureDataType): THREE.WebGLRenderTarget =>
    new THREE.WebGLRenderTarget(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)), { type, depthBuffer: false });
  const drop_ = (): void => {
    hdr?.dispose();
    glass?.dispose();
    beams?.dispose();
    for (const t of chain) t.dispose();
    chain.length = 0;
    hdr = glass = beams = null;
  };
  const build = (): void => {
    drop_();
    hdr = new THREE.WebGLRenderTarget(width, height, {
      type: deep, samples: Math.min(budget.samples, most), depthBuffer: true, resolveDepthBuffer: false,
      // For the mark that the sea leaves (order.ts).
      stencilBuffer: true,
    });
    for (let i = 0; i < budget.levels; i++) chain.push(small(width / (4 << i), height / (4 << i), deep));
    glass = small(width / 2, height / 2, THREE.UnsignedByteType);
    if (budget.shafts) beams = small(width / 8, height / 8, deep);
    const aspect = width / height;
    lensU.uPrism.value = budget.prism ? 1 : 0;
    lensU.uSmooth.value = hdr.samples > 1 ? 0 : 1;
    lensU.uShaft.value = 0;
    lensU.uScene.value = hdr.texture;
    lensU.uGlow.value = chain[0].texture;
    lensU.uDrops.value = glass.texture;
    lensU.uShafts.value = beams ? beams.texture : dark;
    lensU.uTexel.value.set(1 / width, 1 / height);
    lensU.uAspect.value = shaftU.uAspect.value = dropU.uAspect.value = aspect;
  };

  const draw = (m: THREE.Material, to: THREE.WebGLRenderTarget | null): void => {
    quad.material = m;
    renderer.setRenderTarget(to);
    renderer.render(scene, eye);
  };
  const step = (m: THREE.Material, u: ReturnType<typeof from>, src: THREE.WebGLRenderTarget, to: THREE.WebGLRenderTarget): void => {
    u.uFrom.value = src.texture;
    u.uTexel.value.set(1 / src.width, 1 / src.height);
    draw(m, to);
  };
  const sunAt = new THREE.Vector3();
  const ahead = new THREE.Vector3();
  const ink = new THREE.Color();

  return {
    async warm(world, camera) {
      if (!hdr) build();
      const was = renderer.getRenderTarget();
      renderer.setRenderTarget(hdr);
      const sent = [...renderer.compile(world, camera), ...renderer.compile(dropScene, eye)];
      for (const m of [bright, down, up, lens, shaft]) {
        quad.material = m;
        sent.push(...renderer.compile(scene, eye));
      }
      renderer.setRenderTarget(was);
      await settled(renderer, sent);
    },
    prepare(root, world, camera) {
      if (!hdr) build();
      const was = renderer.getRenderTarget();
      renderer.setRenderTarget(hdr);
      const sent = renderer.compile(root, camera, world) as Set<THREE.Material>;
      renderer.setRenderTarget(was);
      return sent;
    },
    render(world, camera, opts) {
      if (!hdr) build();
      const main = hdr!;
      const was = renderer.getRenderTarget();
      const { autoClear } = renderer;
      const still = opts.still === true;

      // ---------- is the glass wet? ----------
      if (!still) {
        const dt = lastTime < 0 ? 0 : Math.min(0.1, Math.max(0, opts.time - lastTime));
        lastTime = opts.time;
        if (sunk && opts.under < 0.3) {
          wetten(1, opts.him ?? null);
          sheet = 1;
        } else if (shut && opts.barrel < 0.35 && wet < 0.5) wetten(0.55, opts.him ?? null);
        // Quite under before it counts, and quite out again: a lens that bobs in the line is not wetted at every lap.
        sunk = opts.under > 0.8 || (sunk && opts.under >= 0.3);
        shut = opts.barrel > 0.6 || (shut && opts.barrel >= 0.35);
        sheet = Math.max(0, sheet - dt / 0.9);
        if (opts.under > 0.5) wet = 0;
        if (wet > 0) runDrops(dt, opts.reducedMotion);
      }

      // ---------- the world ----------
      renderer.autoClear = true;
      renderer.setRenderTarget(main);
      renderer.render(world, camera);

      // ---------- the glow ----------
      brightU.uExposure.value = opts.exposure;
      step(bright, brightU, main, chain[0]);
      for (let i = 1; i < chain.length; i++) step(down, downU, chain[i - 1], chain[i]);
      if (beams) {
        // Where the sun is on the screen, and whether it is in front at all.
        camera.getWorldDirection(ahead);
        const facing = ahead.dot(air.uSunDir.value);
        sunAt.copy(air.uSunDir.value).multiplyScalar(1000).add(ahead.setFromMatrixPosition(camera.matrixWorld)).project(camera);
        lensU.uShaft.value = facing > 0.2 && opts.under < 0.5 ? 0.3 * Math.min(1, (facing - 0.2) * 2) : 0;
        if (lensU.uShaft.value > 0) {
          shaftU.uSun.value.set(sunAt.x * 0.5 + 0.5, sunAt.y * 0.5 + 0.5);
          shaftU.uFrom.value = chain[1].texture;
          draw(shaft, beams);
        }
      }
      renderer.autoClear = false;
      for (let i = chain.length - 1; i > 0; i--) {
        upU.uShare.value = SPREAD[i] / SPREAD[i - 1];
        step(up, upU, chain[i], chain[i - 1]);
      }

      // ---------- the drops ----------
      if (wet > 0 && !still) {
        renderer.getClearColor(ink);
        const alpha = renderer.getClearAlpha();
        renderer.setClearColor(0x000000, 0);
        renderer.setRenderTarget(glass);
        renderer.clear(true, false, false);
        renderer.render(dropScene, eye);
        renderer.setClearColor(ink, alpha);
      }

      // ---------- the lens ----------
      const calm = opts.reducedMotion ? 0.25 : 1;
      lensU.uExposure.value = opts.exposure;
      lensU.uUnder.value = opts.under;
      lensU.uLine.value = waterline(opts.under);
      lensU.uBarrel.value = still ? 0 : opts.barrel;
      lensU.uRush.value = still ? 0 : calm * THREE.MathUtils.smoothstep(opts.speed, 0.38, 0.97);
      lensU.uVeil.value = opts.veil;
      lensU.uFlash.value = opts.flash * calm;
      // Kept small, so the sines stay fine.
      lensU.uTime.value = opts.time % 628.3185307;
      lensU.uWet.value = still ? 0 : wet;
      lensU.uSheet.value = still || opts.reducedMotion ? 0 : sheet * sheet;
      lensU.uSway.value = opts.reducedMotion ? 0 : 1;
      // By night the spark in a drop is the moon's.
      lensU.uGleam.value.copy(air.uSun.value).multiplyScalar(0.2).addScaledVector(air.uSkyUp.value, 0.15);
      draw(lens, was);
      renderer.autoClear = autoClear;
      renderer.setRenderTarget(was);
    },
    resize(w, h, dpr) {
      // To the pixel what three.js makes of the canvas: one more, and every line of the picture would fall between two of them.
      const nw = Math.max(1, Math.floor(w * dpr));
      const nh = Math.max(1, Math.floor(h * dpr));
      if (nw === width && nh === height && hdr) return;
      width = nw;
      height = nh;
      build();
    },
    setQuality(q) {
      if (BUDGETS[q] === budget) return;
      budget = BUDGETS[q];
      if (hdr) build();
    },
    dispose() {
      drop_();
      tri.dispose();
      dropG.dispose();
      dark.dispose();
      for (const m of [bright, down, up, shaft, dropM, lens]) m.dispose();
    },
  };
}
