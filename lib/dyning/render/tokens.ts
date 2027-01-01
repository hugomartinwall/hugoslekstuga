/**
 * The coins: small thick discs of brass that turn in the air, a wave struck
 * into one side and a five into the other.
 *
 * They are signposts before they are treasure. Near by one sees what is
 * struck into them; from across a square one only sees them wink, and since
 * each along a route is turned a little further back than the one before it,
 * the wink runs along the route: that way. The loose ones wink by themselves.
 */
import * as THREE from "three";
import type { Light, V3 } from "../types";
import { air, AIR_GLSL } from "./light";

/** What the picture wants to know about a coin (sim/life/coins.ts). */
export type CoinSeen = { readonly p: V3; readonly gone: boolean; readonly route: string | null };

export type Tokens = {
  readonly group: THREE.Group;
  /** The coins there are, and a number that is another whenever one of them has gone or come back. Cheap when nothing has. */
  coins(list: readonly CoinSeen[], turn: number): void;
  update(eye: V3, light: Light, time: number, dt: number, pixels: number): void;
  dispose(): void;
};

const COIN = {
  r: 0.17,
  /** Struck this deep all in all, m thick at the rim. */
  thick: 0.03,
  /** Drawn at all, and with all its edges, within, m. */
  far: 130,
  near: 22,
  /** How fast that comes nearer where there are too many of them, and goes out again, m/s. */
  draw: 25,
  /** Radians a second, and how much later the next one along a route turns. */
  spin: 1.7,
  lag: 0.34,
  /** One in so many is asked in each picture what the lamps give it. */
  asks: 24,
  /** Gone in, back in, s. */
  take: 0.46,
  come: 0.38,
} as const;
const MOST = 200;
const SPARKS = 72;
const WINKS = MOST + SPARKS;

// ---------------------------------------------------------------- the disc

/** Turned on a lathe about z, each piece of the profile with its own hard edge. `u` counts over the struck face only. */
function disc(around: number, plain: boolean): THREE.BufferGeometry {
  const { r, thick } = COIN;
  const top = thick / 2;
  const field = top - 0.0045;
  const half: [number, number][] = plain
    ? [[0, field], [r * 0.82, field], [r * 0.86, top], [r, top * 0.7]]
    : [[0, field], [r * 0.82, field], [r * 0.85, top], [r * 0.955, top], [r, top - 0.0055]];
  const line: [number, number][] = [...half, ...half.map(([a, z]): [number, number] => [a, -z]).reverse()];
  const pos: number[] = [];
  const nor: number[] = [];
  const uv: number[] = [];
  const idx: number[] = [];
  for (let s = 0; s + 1 < line.length; s++) {
    const [r0, z0] = line[s];
    const [r1, z1] = line[s + 1];
    const l = Math.hypot(r1 - r0, z1 - z0);
    // Out of the disc: the way along the profile, turned a quarter.
    const nr = (z0 - z1) / l;
    const nz = (r1 - r0) / l;
    const from = pos.length / 3;
    for (let i = 0; i <= around; i++) {
      const a = (i / around) * Math.PI * 2;
      const x = Math.sin(a);
      const y = Math.cos(a);
      for (const [q, z] of [[r0, z0], [r1, z1]]) {
        pos.push(q * x, q * y, z);
        nor.push(nr * x, nr * y, nz);
        const side = z0 + z1 > 0 ? 1 : -1;
        uv.push((side * q * x) / (r * 1.7) + 0.5, (q * y) / (r * 1.7) + 0.5);
      }
      if (i === around) continue;
      const k = from + i * 2;
      idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3);
    }
  }
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute("normal", new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx);
  return g;
}

// ---------------------------------------------------------------- what is struck into it

const FACE = 256;

/** Both sides beside each other, the wave and the five: slopes in red and green, height in blue. */
function strike(): THREE.DataTexture {
  const w = FACE * 2;
  const h = FACE;
  const height = new Float32Array(w * h);
  const page = typeof document === "undefined" ? null : document.createElement("canvas");
  const ink = page?.getContext("2d", { willReadFrequently: true });
  if (page && ink) {
    page.width = w;
    page.height = h;
    ink.fillStyle = "#000";
    ink.fillRect(0, 0, w, h);
    const R = FACE * 0.47;
    const pearls = (n: number): void => {
      ink.fillStyle = "#bbb";
      for (let i = 0; i < n; i++) {
        const a = (i / n) * Math.PI * 2;
        ink.beginPath();
        ink.arc(Math.sin(a) * 0.94, Math.cos(a) * 0.94, 0.028, 0, 7);
        ink.fill();
      }
    };
    // The wave: up from the left, over, and down upon itself, with the sun behind it.
    ink.save();
    ink.translate(FACE / 2, FACE / 2);
    ink.scale(R, -R);
    pearls(48);
    ink.fillStyle = "#999";
    ink.beginPath();
    ink.arc(-0.44, 0.42, 0.17, 0, 7);
    ink.fill();
    ink.strokeStyle = "#888";
    ink.lineWidth = 0.045;
    ink.lineCap = "round";
    for (let i = 0; i < 9; i++) {
      const a = 0.35 + (i / 8) * 4.6;
      ink.beginPath();
      ink.moveTo(-0.44 + Math.cos(a) * 0.23, 0.42 + Math.sin(a) * 0.23);
      ink.lineTo(-0.44 + Math.cos(a) * 0.31, 0.42 + Math.sin(a) * 0.31);
      ink.stroke();
    }
    ink.fillStyle = "#fff";
    ink.beginPath();
    ink.moveTo(-0.82, -0.3);
    ink.bezierCurveTo(-0.46, -0.24, -0.36, 0.56, 0.2, 0.56);
    ink.bezierCurveTo(0.58, 0.56, 0.68, 0.14, 0.42, -0.02);
    ink.bezierCurveTo(0.46, 0.2, 0.3, 0.33, 0.12, 0.28);
    ink.bezierCurveTo(-0.16, 0.2, -0.1, -0.22, 0.34, -0.29);
    ink.bezierCurveTo(0.52, -0.31, 0.68, -0.3, 0.82, -0.26);
    ink.bezierCurveTo(0.6, -0.46, -0.5, -0.5, -0.82, -0.3);
    ink.fill();
    ink.strokeStyle = "#ddd";
    ink.lineWidth = 0.055;
    for (const [y, a] of [[-0.56, 0.6], [-0.71, 0.4]]) {
      ink.beginPath();
      for (let i = 0; i <= 40; i++) {
        const x = -a + (i / 40) * 2 * a;
        const at = y + 0.032 * Math.sin((x + y) * 13);
        if (i === 0) ink.moveTo(x, at);
        else ink.lineTo(x, at);
      }
      ink.stroke();
    }
    ink.restore();
    // The five, and where it is good.
    ink.save();
    ink.translate(FACE * 1.5, FACE / 2);
    ink.scale(R, R);
    pearls(48);
    ink.fillStyle = "#fff";
    ink.textAlign = "center";
    ink.textBaseline = "alphabetic";
    ink.font = '700 1.18px Georgia, "Times New Roman", serif';
    ink.fillText("5", 0, 0.42);
    ink.fillStyle = "#ccc";
    ink.font = '700 0.2px Georgia, "Times New Roman", serif';
    const word = "SALTVIK";
    for (let i = 0; i < word.length; i++) {
      const a = (i - (word.length - 1) / 2) * 0.27;
      ink.save();
      ink.rotate(-a);
      ink.fillText(word[i], 0, 0.84);
      ink.restore();
    }
    ink.restore();
    const px = ink.getImageData(0, 0, w, h).data;
    for (let i = 0; i < w * h; i++) height[i] = px[i * 4] / 255;
    // Struck, not cut out with a knife: twice over with a small brush.
    const soft = new Float32Array(w * h);
    for (let k = 0; k < 2; k++) {
      for (let y = 0; y < h; y++) {
        for (let x = 0; x < w; x++) {
          let s = 0;
          for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) s += height[Math.min(h - 1, Math.max(0, y + j)) * w + Math.min(w - 1, Math.max(0, x + i))];
          soft[y * w + x] = s / 9;
        }
      }
      height.set(soft);
    }
  }
  const out = new Uint8Array(w * h * 4);
  const at = (x: number, y: number): number => height[Math.min(h - 1, Math.max(0, y)) * w + Math.min(w - 1, Math.max(0, x))];
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const i = y * w + x;
      // The first row of a texture is its lowest: the picture is written upside down, so its slopes run the other way too.
      const j = (h - 1 - y) * w + x;
      out[j * 4] = Math.round(127.5 + 127.5 * Math.max(-1, Math.min(1, (at(x - 1, y) - at(x + 1, y)) * 1.5)));
      out[j * 4 + 1] = Math.round(127.5 + 127.5 * Math.max(-1, Math.min(1, (at(x, y + 1) - at(x, y - 1)) * 1.5)));
      out[j * 4 + 2] = Math.round(255 * height[i]);
      out[j * 4 + 3] = 255;
    }
  }
  const t = new THREE.DataTexture(out, w, h);
  t.generateMipmaps = true;
  t.minFilter = THREE.LinearMipmapLinearFilter;
  t.magFilter = THREE.LinearFilter;
  t.anisotropy = 4;
  t.needsUpdate = true;
  return t;
}

const COIN_VERT = /* glsl */ `
precision highp float;
in vec3 position; in vec3 normal; in vec2 uv; in vec4 aAt; in float aSize; in vec3 aLit;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix;
out vec3 vWorld; out vec3 vN; out vec3 vT; out vec3 vAt; out vec2 vUv; out vec3 vLit;
vec3 turn(vec3 v, float c, float s) { return vec3(c * v.x + s * v.z, v.y, c * v.z - s * v.x); }
void main() {
  float c = cos(aAt.w), s = sin(aAt.w);
  vAt = position;
  vUv = uv;
  vLit = aLit;
  vN = turn(normal, c, s);
  vT = turn(vec3(position.z >= 0.0 ? 1.0 : -1.0, 0.0, 0.0), c, s);
  vWorld = aAt.xyz + turn(position * aSize, c, s);
  gl_Position = projectionMatrix * viewMatrix * vec4(vWorld, 1.0);
}
`;
const COIN_FRAG = /* glsl */ `
precision highp float; precision highp int; precision highp sampler2D;
in vec3 vWorld; in vec3 vN; in vec3 vT; in vec3 vAt; in vec2 vUv; in vec3 vLit; out vec4 outColor;
uniform sampler2D uStruck;
${AIR_GLSL}
void main() {
  float r = length(vAt.xy);
  float face = step(r, ${(COIN.r * 0.83).toFixed(4)}) * step(0.004, abs(vAt.z));
  vec3 n = normalize(vN);
  float high = 1.0;
  if (face > 0.5) {
    vec3 st = texture(uStruck, vec2((clamp(vUv.x, 0.0, 1.0) + (vAt.z > 0.0 ? 0.0 : 1.0)) * 0.5, vUv.y)).xyz;
    n = normalize(n + normalize(vT) * (st.x * 2.0 - 1.0) * 0.9 + vec3(0.0, 1.0, 0.0) * (st.y * 2.0 - 1.0) * 0.9);
    // What lies deep keeps the dirt of a thousand pockets.
    high = 0.35 + 0.65 * st.z;
    high *= 0.72 + 0.28 * smoothstep(${(COIN.r * 0.83).toFixed(4)}, ${(COIN.r * 0.74).toFixed(4)}, r);
  } else if (abs(vAt.z) < 0.0095 && r > ${(COIN.r * 0.97).toFixed(4)}) {
    // Milled, so that nobody files it.
    float a = atan(vAt.y, vAt.x) * 80.0;
    float m = sin(a) * (1.0 - smoothstep(0.6, 2.0, fwidth(a)));
    n = normalize(n + normalize(cross(vec3(0.0, 1.0, 0.0), n) + vec3(0.0, 1e-3, 0.0)) * m * 0.5);
  }
  vec3 v = normalize(uCam - vWorld);
  float nv = max(dot(n, v), 0.0);
  vec3 gold = mix(vec3(0.62, 0.36, 0.11), vec3(1.0, 0.74, 0.31), high);
  vec3 F = gold + (1.0 - gold) * pow(1.0 - min(nv, 1.0), 5.0);
  vec3 s = dySky(reflect(-v, n), 0.14 + 0.3 * (1.0 - high));
  // Gold under a blue sky looks like lead: let it remember the sun. And under trees, where all it could mirror is dark, it still has its own shine.
  s = mix(s, vec3(1.2, 1.0, 0.74) * dot(s, vec3(0.32, 0.48, 0.20)), 0.65);
  s = max(s, vec3(0.24, 0.2, 0.15) * mix(1.0, 0.5, uNight));
  // In a lit street it mirrors the walls, with the lamps on them.
  s += vLit;
  vec3 h = normalize(uSunDir + v);
  float shine = pow(max(dot(n, h), 0.0), 160.0) * 3.2 + pow(max(dot(n, h), 0.0), 22.0) * 0.5;
  vec3 col = F * (s * (0.5 + 0.5 * high) + uSun * shine * step(0.0, dot(n, uSunDir)));
  col += gold * gold * (uSun * max(dot(n, uSunDir), 0.0) * 0.16 + mix(uBounce, uSkyUp, n.y * 0.5 + 0.5) * 0.10);
  // A mirror the size of a hand is a dark speck when it is thirty metres off. From there it is what one thinks of when one hears gold.
  float away = smoothstep(7.0, 34.0, distance(uCam, vWorld));
  vec3 paint = vec3(1.0, 0.66, 0.10) * (uSun * 0.34 + uSkyUp * 0.5 + uBounce * 0.4 + vLit + 0.05) * (0.45 + 0.75 * high * nv);
  col = mix(col, max(col, paint), away);
  outColor = vec4(dyAir(col, vWorld), 1.0);
}
`;

const WINK_VERT = /* glsl */ `
precision highp float;
in vec3 position; in vec2 aShow;
uniform mat4 viewMatrix; uniform mat4 projectionMatrix; uniform float uPx; uniform vec3 uCam;
out float vA;
void main() {
  float d = distance(position, uCam);
  vA = aShow.x;
  // A little this side of it, or the coin would stand before its own light.
  gl_Position = projectionMatrix * viewMatrix * vec4(position + (uCam - position) * min(0.4, 0.24 / max(d, 0.1)), 1.0);
  gl_PointSize = uPx * aShow.y * clamp(30.0 / max(d, 1.5), 0.62, 3.4);
}
`;
const WINK_FRAG = /* glsl */ `
precision highp float;
in float vA; out vec4 outColor; uniform float uNight;
void main() {
  vec2 p = gl_PointCoord * 2.0 - 1.0; vec2 a = abs(p);
  float core = exp(-dot(p, p) * 18.0);
  float arms = exp(-a.x * 22.0 - a.y * 3.6) + exp(-a.y * 22.0 - a.x * 3.6);
  float s = (core * 1.2 + arms * 0.7) * smoothstep(1.0, 0.55, length(p)) * vA;
  outColor = vec4(vec3(1.0, 0.86, 0.52) * s * mix(3.4, 1.0, uNight), 0.0);
}
`;

const ease = (k: number): number => 1 - (1 - k) * (1 - k);

/** `lamps`: what those of the island give a white thing somewhere (LandView.lampAt). */
export function createTokens(lamps: (p: V3, out: V3) => V3): Tokens {
  const group = new THREE.Group();
  group.name = "coins";
  const struck = strike();
  const look = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: COIN_VERT,
    fragmentShader: COIN_FRAG,
    uniforms: { ...air, uStruck: { value: struck } },
  });
  const kinds = [disc(44, false), disc(16, true)].map((g) => {
    const at = new THREE.InstancedBufferAttribute(new Float32Array(MOST * 4), 4).setUsage(THREE.DynamicDrawUsage);
    const size = new THREE.InstancedBufferAttribute(new Float32Array(MOST), 1).setUsage(THREE.DynamicDrawUsage);
    const lit = new THREE.InstancedBufferAttribute(new Float32Array(MOST * 3), 3).setUsage(THREE.DynamicDrawUsage);
    g.setAttribute("aAt", at);
    g.setAttribute("aSize", size);
    g.setAttribute("aLit", lit);
    const geometry = g as THREE.InstancedBufferGeometry;
    geometry.instanceCount = 0;
    const mesh = new THREE.Mesh(geometry, look);
    mesh.frustumCulled = false;
    group.add(mesh);
    return { geometry, mesh, at, size, lit, n: 0 };
  });

  const winks = new THREE.BufferGeometry();
  const wAt = new THREE.BufferAttribute(new Float32Array(WINKS * 3), 3).setUsage(THREE.DynamicDrawUsage);
  const wShow = new THREE.BufferAttribute(new Float32Array(WINKS * 2), 2).setUsage(THREE.DynamicDrawUsage);
  winks.setAttribute("position", wAt);
  winks.setAttribute("aShow", wShow);
  const px = { value: 20 };
  const wink = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    vertexShader: WINK_VERT,
    fragmentShader: WINK_FRAG,
    uniforms: { ...air, uPx: px },
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneFactor,
  });
  const points = new THREE.Points(winks, wink);
  points.frustumCulled = false;
  points.renderOrder = 5;
  group.add(points);

  // ---------------------------------------------------------------- what lies where
  let list: readonly CoinSeen[] = [];
  let seen = NaN;
  let clock = 0;
  let eyeWas: V3 = [0, 0, 0];
  /** How far off they are drawn now. In the middle of the town three hundred lie within sight, and it has to be the nearest that are seen. */
  let reach: number = COIN.far;
  /** Of each: is it there, when that changed (-9 long ago), and how far behind the first it turns. */
  let there = new Uint8Array(0);
  let since = new Float32Array(0);
  let phase = new Float32Array(0);
  /** And what the lamps give each, asked by turns: they come on slowly, and a coin stays where it is. */
  let glow = new Float32Array(0);
  let turns = 0;
  const gets: V3 = [0, 0, 0];
  const sparks = Array.from({ length: SPARKS }, () => ({ p: [0, 0, 0] as V3, v: [0, 0, 0] as V3, life: 0, all: 1 }));
  let next = 0;

  function scatter(p: V3): void {
    for (let i = 0; i < 11; i++) {
      const s = sparks[next++ % SPARKS];
      const a = i * 2.399 + p[0];
      const up = 0.4 + 0.6 * ((i * 0.618) % 1);
      s.p = [p[0], p[1] + 0.05, p[2]];
      s.v = [Math.sin(a) * 1.7, 0.9 + up * 2.1, Math.cos(a) * 1.7];
      s.life = s.all = 0.34 + 0.22 * ((i * 0.37) % 1);
    }
  }

  return {
    group,
    coins(now, turn) {
      if (now !== list) {
        list = now;
        there = new Uint8Array(now.length);
        since = new Float32Array(now.length).fill(-9);
        phase = new Float32Array(now.length);
        glow = new Float32Array(now.length * 3);
        const along = new Map<string, number>();
        for (let i = 0; i < now.length; i++) {
          const { route } = now[i];
          const n = route === null ? i * 7.13 : (along.get(route) ?? 0);
          if (route !== null) along.set(route, n + 1);
          phase[i] = -n * COIN.lag;
          there[i] = now[i].gone ? 0 : 1;
        }
        seen = turn;
        return;
      }
      if (turn === seen) return;
      seen = turn;
      let n = 0;
      for (let i = 0; i < now.length; i++) {
        const is = now[i].gone ? 0 : 1;
        if (is === there[i]) continue;
        there[i] = is;
        if (is) {
          // A route is laid out again from its beginning.
          since[i] = clock + Math.min(1.2, n++ * 0.045);
          continue;
        }
        const { p } = now[i];
        const by = Math.hypot(p[0] - eyeWas[0], p[1] - eyeWas[1], p[2] - eyeWas[2]) < 16;
        since[i] = by ? clock : -9;
        if (by) scatter(p);
      }
    },
    update(eye, light, time, dt, pixels) {
      clock += dt;
      eyeWas = [eye[0], eye[1], eye[2]];
      px.value = pixels * 26;
      for (const k of kinds) k.n = 0;
      const sun = light.keyDir;
      turns++;
      let w = 0;
      let n = 0;
      for (let i = 0; i < list.length; i++) {
        const past = clock - since[i];
        if (!there[i] && past > COIN.take) continue;
        const { p } = list[i];
        const dx = eye[0] - p[0];
        const dz = eye[2] - p[2];
        const d = Math.hypot(dx, eye[1] - p[1], dz);
        if (d > reach) continue;
        n++;
        if ((turns + i) % COIN.asks === 0) glow.set(lamps(p, gets), i * 3);
        let size = 1;
        let y = p[1] + 0.045 * Math.sin(time * 1.9 + phase[i]);
        let a = time * COIN.spin + phase[i];
        if (!there[i]) {
          const k = past / COIN.take;
          y += 0.75 * ease(k);
          a += 11 * k;
          size = 1.12 * (1 - Math.max(0, (k - 0.45) / 0.55) ** 2);
        } else if (past < COIN.come) {
          if (past < 0) continue;
          const k = past / COIN.come;
          size = ease(k) + 0.35 * Math.sin(k * Math.PI) * k;
        }
        // Small things far away are drawn a little bigger than they are, or one would have to know that they are there.
        size *= 1 + Math.min(0.7, Math.max(0, d - 14) / 70) - Math.max(0, (d - reach * 0.86) / (reach * 0.14));
        if (size <= 0.02) continue;
        const kind = kinds[d < COIN.near ? 0 : 1];
        if (kind.n < MOST) {
          kind.at.setXYZW(kind.n, p[0], y, p[2], a);
          kind.lit.setXYZ(kind.n, glow[i * 3], glow[i * 3 + 1], glow[i * 3 + 2]);
          kind.size.setX(kind.n++, size);
        }
        if (w >= MOST) continue;
        // It winks when its face is half way between the sun and the eye. Up and down are left out: it is brass, not a laser.
        const l = Math.hypot(dx, dz) || 1;
        const hx = dx / l + sun[0];
        const hz = dz / l + sun[2];
        const hl = Math.hypot(hx, hz) || 1;
        const on = Math.abs((Math.sin(a) * hx + Math.cos(a) * hz) / hl);
        const flash = on ** 46;
        wAt.setXYZ(w, p[0], y, p[2]);
        wShow.setXY(w++, (0.09 + 0.91 * flash) * Math.min(1, size) * Math.min(1, Math.max(0, (d - 1.2) / 2.5)), 0.75 + 0.5 * flash);
      }
      reach = Math.max(COIN.near * 2, Math.min(COIN.far, reach + (n > MOST * 0.92 ? -COIN.draw : COIN.draw) * dt));
      for (const s of sparks) {
        if (s.life <= 0) continue;
        s.life -= dt;
        s.v[1] -= 6.5 * dt;
        for (let i = 0; i < 3; i++) s.p[i] += s.v[i] * dt;
        const k = Math.max(0, s.life / s.all);
        wAt.setXYZ(w, s.p[0], s.p[1], s.p[2]);
        wShow.setXY(w++, 0.9 * k, 0.34 * (0.4 + 0.6 * k));
      }
      winks.setDrawRange(0, w);
      points.visible = w > 0;
      wAt.needsUpdate = wShow.needsUpdate = w > 0;
      for (const k of kinds) {
        k.geometry.instanceCount = k.n;
        k.mesh.visible = k.n > 0;
        k.at.needsUpdate = k.size.needsUpdate = k.lit.needsUpdate = k.n > 0;
      }
    },
    dispose() {
      for (const k of kinds) k.geometry.dispose();
      for (const o of [look, struck, winks, wink]) o.dispose();
    },
  };
}
