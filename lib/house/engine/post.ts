/**
 * From raw light to picture: the order things are drawn in, and the lens.
 *
 *   1. everything solid            -> scene (half float, with depth)
 *   2. a copy, distance in alpha   -> behind (what water and glass look through)
 *   3. how thick the water is      -> thick
 *   4. water, glass, spray, pollen -> scene
 *   5. bloom, then a shallow lens  -> half size
 *   6. film: tone, grade, grain    -> screen, edges smoothed
 */

import * as THREE from "three";
import { FULLSCREEN_VERT, HEAD } from "./glsl";

const COPY = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor, uDepth; uniform vec2 uNearFar;
void main(){
  float d = texture(uDepth, vUv).r; float n = uNearFar.x, f = uNearFar.y;
  float z = n * f / (f - d * (f - n));
  outColor = vec4(min(texture(uColor, vUv).rgb, vec3(60.)), z);
}`;

const DOWN = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor; uniform vec2 uTexel; uniform float uFirst;
vec3 s(vec2 o){ vec3 c = texture(uColor, vUv + o * uTexel).rgb; return min(c, vec3(40.)); }
void main(){
  vec3 a = s(vec2(-1, -1)), b = s(vec2(1, -1)), c = s(vec2(-1, 1)), d = s(vec2(1, 1)), e = s(vec2(0));
  if (uFirst > .5) {
    // a lone hot pixel must not make the whole room twinkle
    a /= 1. + dot(a, vec3(.25)); b /= 1. + dot(b, vec3(.25)); c /= 1. + dot(c, vec3(.25)); d /= 1. + dot(d, vec3(.25)); e /= 1. + dot(e, vec3(.25));
    vec3 m = (a + b + c + d) * .125 + e * .5; m = m / max(1. - dot(m, vec3(.25)), .08);
    outColor = vec4(m, 1.);
  } else outColor = vec4((a + b + c + d) * .125 + e * .5, 1.);
}`;

const UP = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor, uKeep; uniform vec2 uTexel; uniform float uMix;
void main(){
  vec2 t = uTexel; vec3 c = texture(uColor, vUv).rgb * 4.;
  c += (texture(uColor, vUv + vec2(t.x, 0)).rgb + texture(uColor, vUv - vec2(t.x, 0)).rgb + texture(uColor, vUv + vec2(0, t.y)).rgb + texture(uColor, vUv - vec2(0, t.y)).rgb) * 2.;
  c += texture(uColor, vUv + t).rgb + texture(uColor, vUv - t).rgb + texture(uColor, vUv + vec2(t.x, -t.y)).rgb + texture(uColor, vUv + vec2(-t.x, t.y)).rgb;
  outColor = vec4(texture(uKeep, vUv).rgb + c / 16. * uMix, 1.);
}`;

const LENS_PRE = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor, uDepth; uniform vec2 uNearFar, uTexel; uniform vec4 uFocus;  // distance, sharp half-depth, how fast, tilt
float coc(vec2 o){
  float d = texture(uDepth, vUv + o * uTexel).r; float n = uNearFar.x, f = uNearFar.y;
  float z = n * f / (f - d * (f - n));
  float a = z - uFocus.x; return max(abs(a) - uFocus.y, 0.) * uFocus.z * sign(a);
}
void main(){
  // A cord is about as thin as a dot, and only some of the dots it touches
  // know how near it is. The sharpest one within reach speaks for them all,
  // or the lens blurs every other piece of it away and leaves dashes.
  float c = coc(vec2(-.5, -.5));
  #define NEAR(x, y) { float s = coc(vec2(x, y)); if (abs(s) < abs(c)) c = s; }
  NEAR(.5, -.5) NEAR(-.5, .5) NEAR(.5, .5)
  NEAR(-1.5, -.5) NEAR(1.5, -.5) NEAR(-1.5, .5) NEAR(1.5, .5)
  NEAR(-.5, -1.5) NEAR(.5, -1.5) NEAR(-.5, 1.5) NEAR(.5, 1.5)
  float y = abs(vUv.y * 2. - 1.);
  float tilt = smoothstep(.62, 1.05, y) * uFocus.w;
  float b = clamp(abs(c) + tilt, 0., 1.);
  // (2: the picture behind the garden, which is out of focus as it is)
  bool last = uFocus.z > 0. && c > (uNearFar.y - uFocus.x - uFocus.y) * uFocus.z * .9;
  outColor = vec4(min(texture(uColor, vUv).rgb, vec3(24.)), last ? 2. : c < 0. ? -b : b);
}`;

const LENS = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor; uniform vec2 uTexel; uniform float uRadius;
void main(){
  vec4 c = texture(uColor, vUv); bool last = c.a > 1.5; float own = min(abs(c.a), 1.);
  // look no wider than this dot is blurred: all the samples count, and a
  // speck becomes a soft disc instead of three dots
  float wide = last ? .8 : clamp(own + .12, .3, 1.);
  vec3 sum = vec3(0.), back = last ? c.rgb : vec3(0.);
  float w = 0., n = last ? 1. : 0., cover = 0., far = own;
  for (int i = 0; i < 34; i++) {
    // (what stands before the picture behind the garden is narrow: there most of them are taken close by)
    float r = last ? (float(i) + .5) / 34. : sqrt(float(i) / 33.), part = (last ? 2. * r : 1.) / 34. * wide * wide, a = float(i) * 2.39996;
    r *= wide;
    vec4 s = texture(uColor, vUv + vec2(cos(a), sin(a)) * r * uRadius * uTexel);
    // that picture is out of focus as it is. It is never spread out again: it fills what the rest leaves open
    if (s.a > 1.5) { if (!last) { back += s.rgb; n += 1.; } continue; }
    float sc = min(abs(s.a), 1.);
    // a sample spreads as wide as its own blur; what is sharp stays home
    float reach = s.a > c.a + .05 ? min(sc, own) : sc;
    float k = smoothstep(r - .12, r + .05, reach);
    far = max(far, k > .1 ? reach : 0.);
    // and the wider it is spread, the less of it is in one place
    float d = min(reach, wide); d *= d;
    cover += k * min(part / max(d, 1e-4), 1.);
    // bright points keep their shape: round, clear discs
    k *= part / max(d, .09) * (1. + dot(s.rgb, vec3(.35)));
    sum += s.rgb * k; w += k;
  }
  vec3 col = w > 1e-5 ? sum / w : c.rgb;
  outColor = vec4(n > 0. ? mix(back / n, col, min(cover, 1.)) : col, far);
}`;

const FILM = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor, uBloom, uLens, uDepth; uniform vec2 uRes; uniform float uTime, uExposure, uBloomMix, uUseLens, uWhite, uDark;
uniform vec3 uWhiteColor;
vec3 agxCurve(vec3 x){ vec3 x2 = x * x, x4 = x2 * x2;
  return 15.5 * x4 * x2 - 40.14 * x4 * x + 31.96 * x4 - 6.868 * x2 * x + .4298 * x2 + .1191 * x - .00232; }
vec3 agx(vec3 c){
  const mat3 I = mat3(.856627153315983, .137318972929847, .11189821299995, .0951212405381588, .761241990602591, .0767994186031903, .0482516061458583, .101439036467562, .811302368396859);
  const mat3 O = mat3(1.1271005818144368, -.1413297634984383, -.14132976349843826, -.11060664309660323, 1.157823702216272, -.11060664309660294, -.016493938717834573, -.016493938717834257, 1.2519364065950405);
  const mat3 A = mat3(.6274, .0691, .0164, .3293, .9195, .0880, .0433, .0113, .8956);
  const mat3 B = mat3(1.6605, -.1246, -.0182, -.5876, 1.1329, -.1006, -.0728, -.0083, 1.1187);
  c = I * (A * max(c, 0.)); c = max(c, 1e-10); c = clamp((log2(c) + 12.47393) / 16.5, 0., 1.);
  c = agxCurve(c);
  // the look: a little more colour and contrast than the neutral film
  float l = dot(c, vec3(.2126, .7152, .0722)); c = pow(max(c, 0.), vec3(1.22)); c = l * .0 + mix(vec3(dot(c, vec3(.2126, .7152, .0722))), c, 1.34);
  c = O * c; c = pow(max(c, 0.), vec3(2.2)); return clamp(B * c, 0., 1.);
}
float hash(vec2 p){ vec3 q = fract(vec3(p.xyx) * .1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
void main(){
  vec3 c = texture(uColor, vUv).rgb;
  if (uUseLens > .5) {
    // (four readings for one: what it is made of was picked in a pattern, and this way nobody sees it)
    vec2 e = 1.2 / uRes, f = vec2(e.x, -e.y);
    vec4 l = .25 * (texture(uLens, vUv + e) + texture(uLens, vUv - e) + texture(uLens, vUv + f) + texture(uLens, vUv - f));
    c = mix(c, l.rgb, smoothstep(.04, .28, l.a));
  }
  c = mix(c, texture(uBloom, vUv).rgb, uBloomMix);
  vec2 q = vUv * 2. - 1.; q.x *= mix(1., uRes.x / uRes.y, .35);
  c *= mix(1., .52, smoothstep(.55, 1.85, length(q)));
  // the light at the end of the tube comes from its middle, and the dark from the edges
  vec2 far = vUv * 2. - 1.; far.x *= uRes.x / uRes.y;
  float out1 = length(far) / length(vec2(uRes.x / uRes.y, 1.));
  float white = clamp(uWhite * 2.2 - out1 * 1.2, 0., 1.);
  c = mix(c, uWhiteColor, white * white * white) * (1. - clamp(uDark * 1.8 - (1. - out1) * .8, 0., 1.));
  c = agx(c * uExposure);
  c = mix(12.92 * c, 1.055 * pow(max(c, 1e-5), vec3(1. / 2.4)) - .055, step(.0031308, c));
  float g = hash(gl_FragCoord.xy + fract(uTime * 7.) * 311.) + hash(gl_FragCoord.yx + fract(uTime * 5.) * 173.) - 1.;
  c += g * (.013 - .006 * dot(c, vec3(.33)));
  outColor = vec4(c, dot(c, vec3(.299, .587, .114)));
}`;

const EDGES = /* glsl */ `${HEAD}
in vec2 vUv; layout(location = 0) out vec4 outColor;
uniform sampler2D uColor; uniform vec2 uTexel;
void main(){
  vec4 m = texture(uColor, vUv);
  // (at the dot's own corners: a whole dot out, a lone speck becomes a cross)
  vec2 h = uTexel * .5;
  float nw = texture(uColor, vUv - h).a, ne = texture(uColor, vUv + vec2(h.x, -h.y)).a;
  float sw = texture(uColor, vUv + vec2(-h.x, h.y)).a, se = texture(uColor, vUv + h).a;
  float lo = min(m.a, min(min(nw, ne), min(sw, se))), hi = max(m.a, max(max(nw, ne), max(sw, se)));
  if (hi - lo < max(.035, hi * .10)) { outColor = vec4(m.rgb, 1.); return; }
  vec2 d = vec2(-((nw + ne) - (sw + se)), (nw + sw) - (ne + se));
  float r = max((nw + ne + sw + se) * .03125, 1. / 128.);
  d = clamp(d / (min(abs(d.x), abs(d.y)) + r), -8., 8.) * uTexel;
  vec3 a = .5 * (texture(uColor, vUv + d * (1. / 3. - .5)).rgb + texture(uColor, vUv + d * (2. / 3. - .5)).rgb);
  vec3 b = a * .5 + .25 * (texture(uColor, vUv - d * .5).rgb + texture(uColor, vUv + d * .5).rgb);
  float l = dot(b, vec3(.299, .587, .114));
  outColor = vec4(l < lo || l > hi ? a : b, 1.);
}`;

export type Lens = {
  focus: number;
  /** Half-depth that stays sharp, metres. */
  sharp: number;
  /** Blur gained per metre outside it. */
  rate: number;
  tilt: number;
};

export type Post = ReturnType<typeof createPost>;

export function createPost(renderer: THREE.WebGLRenderer, opts: { lens: boolean; levels: number; samples: number }) {
  const HF = THREE.HalfFloatType;
  const rt = (depth: boolean) => {
    const t = new THREE.WebGLRenderTarget(4, 4, {
      type: HF,
      format: THREE.RGBAFormat,
      minFilter: THREE.LinearFilter,
      magFilter: THREE.LinearFilter,
      depthBuffer: depth,
      generateMipmaps: false,
      // cords, needles and window bars are thinner than a dot from far away
      samples: depth ? opts.samples : 0,
    });
    if (depth) {
      t.depthTexture = new THREE.DepthTexture(4, 4);
      t.depthTexture.type = THREE.UnsignedIntType;
    }
    return t;
  };
  const scene = rt(true);
  const behind = rt(false);
  const thick = rt(false);
  const lensIn = rt(false);
  // how far a dot is out of focus is never a mixture of it and the one beside it: at the edge
  // of a flower that would be a third thing, and it would be drawn as a line round the flower
  lensIn.texture.minFilter = lensIn.texture.magFilter = THREE.NearestFilter;
  const lensOut = rt(false);
  const film = new THREE.WebGLRenderTarget(4, 4, { depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter });
  const chain = Array.from({ length: opts.levels }, () => ({ down: rt(false), up: rt(false) }));

  const tri = new THREE.BufferGeometry();
  tri.setAttribute("position", new THREE.Float32BufferAttribute([-1, -1, 0, 3, -1, 0, -1, 3, 0], 3));
  const quad = new THREE.Mesh(tri);
  quad.frustumCulled = false;
  const stage = new THREE.Scene();
  stage.add(quad);
  const flat = new THREE.Camera();
  const mat = (frag: string, uniforms: Record<string, THREE.IUniform>) =>
    new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: FULLSCREEN_VERT, fragmentShader: frag, uniforms, depthTest: false, depthWrite: false });
  const v2 = () => ({ value: new THREE.Vector2(1, 1) });
  const nearFar = v2();
  const copy = mat(COPY, { uColor: { value: null }, uDepth: { value: scene.depthTexture }, uNearFar: nearFar });
  const down = mat(DOWN, { uColor: { value: null }, uTexel: v2(), uFirst: { value: 0 } });
  const up = mat(UP, { uColor: { value: null }, uKeep: { value: null }, uTexel: v2(), uMix: { value: 1 } });
  const pre = mat(LENS_PRE, { uColor: { value: null }, uDepth: { value: scene.depthTexture }, uNearFar: nearFar, uTexel: v2(), uFocus: { value: new THREE.Vector4(20, 3, 0.05, 0) } });
  const blur = mat(LENS, { uColor: { value: null }, uTexel: v2(), uRadius: { value: 12 } });
  const filmMat = mat(FILM, {
    uColor: { value: null }, uBloom: { value: null }, uLens: { value: null }, uDepth: { value: null }, uRes: v2(), uTime: { value: 0 },
    uExposure: { value: 1.07 }, uBloomMix: { value: 0.03 }, uUseLens: { value: opts.lens ? 1 : 0 }, uWhite: { value: 0 }, uDark: { value: 0 },
    // so much light that the film turns it into the white of foam: #fff8ec, the first thing one sees in Surferdude
    uWhiteColor: { value: new THREE.Color(10, 7, 4) },
  });
  const edges = mat(EDGES, { uColor: { value: film.texture }, uTexel: v2() });

  const size = new THREE.Vector2(4, 4);
  function run(m: THREE.RawShaderMaterial, target: THREE.WebGLRenderTarget | null) {
    quad.material = m;
    renderer.setRenderTarget(target);
    renderer.render(stage, flat);
  }

  return {
    scene,
    behind,
    thick,
    film: filmMat.uniforms,
    resize(w: number, h: number) {
      size.set(w, h);
      scene.setSize(w, h);
      behind.setSize(w, h);
      thick.setSize(Math.ceil(w / 2), Math.ceil(h / 2));
      film.setSize(w, h);
      lensIn.setSize(Math.ceil(w / 2), Math.ceil(h / 2));
      lensOut.setSize(Math.ceil(w / 2), Math.ceil(h / 2));
      let a = w;
      let b = h;
      for (const c of chain) {
        a = Math.max(2, Math.ceil(a / 2));
        b = Math.max(2, Math.ceil(b / 2));
        c.down.setSize(a, b);
        c.up.setSize(a, b);
      }
      filmMat.uniforms.uRes.value.set(w, h);
      edges.uniforms.uTexel.value.set(1 / w, 1 / h);
      pre.uniforms.uTexel.value.set(1 / w, 1 / h);
      blur.uniforms.uTexel.value.set(2 / w, 2 / h);
      blur.uniforms.uRadius.value = Math.max(5, h / 2 / 46);
    },
    /** Step 2. */
    copyBehind(camera: THREE.PerspectiveCamera) {
      nearFar.value.set(camera.near, camera.far);
      copy.uniforms.uColor.value = scene.texture;
      run(copy, behind);
    },
    /** Steps 5 and 6. */
    finish(camera: THREE.PerspectiveCamera, lens: Lens, time: number, target: THREE.WebGLRenderTarget | null = null) {
      nearFar.value.set(camera.near, camera.far);
      let src: THREE.WebGLRenderTarget = scene;
      chain.forEach((c, i) => {
        down.uniforms.uColor.value = src.texture;
        down.uniforms.uTexel.value.set(1 / src.width, 1 / src.height);
        down.uniforms.uFirst.value = i === 0 ? 1 : 0;
        run(down, c.down);
        src = c.down;
      });
      let last = chain[chain.length - 1].down;
      for (let i = chain.length - 2; i >= 0; i--) {
        up.uniforms.uColor.value = last.texture;
        up.uniforms.uKeep.value = chain[i].down.texture;
        up.uniforms.uTexel.value.set(1 / last.width, 1 / last.height);
        up.uniforms.uMix.value = 0.92;
        run(up, chain[i].up);
        last = chain[i].up;
      }
      if (opts.lens) {
        pre.uniforms.uColor.value = scene.texture;
        pre.uniforms.uFocus.value.set(lens.focus, lens.sharp, lens.rate, lens.tilt);
        run(pre, lensIn);
        blur.uniforms.uColor.value = lensIn.texture;
        run(blur, lensOut);
        filmMat.uniforms.uLens.value = lensOut.texture;
      }
      filmMat.uniforms.uColor.value = scene.texture;
      filmMat.uniforms.uBloom.value = last.texture;
      filmMat.uniforms.uTime.value = time;
      // (the glow is all its levels added together: that is why so little of it is mixed in)
      run(filmMat, film);
      run(edges, target);
    },
    dispose() {
      for (const t of [scene, behind, thick, lensIn, lensOut, film, ...chain.flatMap((c) => [c.down, c.up])]) t.dispose();
      for (const m of [copy, down, up, pre, blur, filmMat, edges]) m.dispose();
      tri.dispose();
    },
  };
}
