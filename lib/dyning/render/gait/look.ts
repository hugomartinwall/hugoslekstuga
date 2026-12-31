/**
 * How the first surfer and his board look close to, and what is read off a
 * board's mesh: how high its deck is and how wide it is. The new man brings his
 * own skin (render/skin.ts), the new boards theirs (render/boards.ts).
 */
import * as THREE from "three";
import { clamp } from "./rig";

// ------------------------------------------------------------- the surface --

/**
 * What three's standard material leaves out, and what gives a body away as a
 * toy: skin lets light creep past the edge of the shadow and turns it red,
 * thin cloth and fair hair glow with the sun behind them, cloth does not
 * shine, and everything out here is wet, so it mirrors the sky.
 *
 * The red of the roughness map says what a place is made of: 0 skin, a half
 * cloth, 1 hair. The sky comes from `dress` in light.ts, which the stage puts
 * on every material; without it (a bench) that part is left out.
 */
export const BODY_IS = /* glsl */ `
#include <lights_physical_fragment>
#ifdef USE_ROUGHNESSMAP
float dyWhat = texelRoughness.r;
#else
float dyWhat = 0.5;
#endif
float dyHair = smoothstep(0.62, 0.88, dyWhat);
float dyCloth = smoothstep(0.12, 0.38, dyWhat) * (1.0 - dyHair);
float dySkin = 1.0 - max(dyHair, dyCloth);
material.specularColor *= 1.0 - 0.6 * dyCloth;
material.specularF90 *= 1.0 - 0.7 * dyCloth;
`;
export const RIPPLES = /* glsl */ `
#include <lights_physical_pars_fragment>
// The net of light that ripples overhead draw on whatever is under them: 1 on the mean.
float dyRipples(vec3 w, vec3 to, float t) {
  vec2 q = (w.xz - to.xz / max(to.y, 0.3) * w.y) * 2.3;
  q += 0.6 * vec2(sin(q.y * 1.3 + t * 1.3), cos(q.x * 1.1 - t * 1.1));
  q += 0.3 * vec2(cos(q.y * 2.6 - t * 1.7), sin(q.x * 2.3 + t * 1.5));
  float a = 1.0 - abs(sin(q.x) * cos(q.y * 0.9));
  return 0.55 + 1.7 * a * a * a;
}
`;
export const BODY_LIT = /* glsl */ `
#include <lights_fragment_end>
float dyEdge = 1.0 - saturate(dot(geometryNormal, geometryViewDir));
#if NUM_DIR_LIGHTS > 0
{
  vec3 sun = directionalLights[0].color * RECIPROCAL_PI;
  float nl = dot(geometryNormal, directionalLights[0].direction);
  // Looking into the sun, 1. And how much of it the shadow map lets through here.
  float into = saturate(-dot(geometryViewDir, directionalLights[0].direction));
  float open = saturate(dot(directLight.color, vec3(1.0)) / max(dot(directionalLights[0].color, vec3(1.0)), 1e-4));
  // Turned away from the sun every surface lies in its own shadow: that one does not count.
  float seep = mix(0.6, open, smoothstep(-0.05, 0.2, nl));
  vec3 wrap = vec3(0.30, 0.15, 0.11);
  vec3 creep = max((nl + wrap) / (1.0 + wrap), 0.0) - max(nl, 0.0);
  vec3 through = dySkin * (creep * seep + vec3(1.0, 0.36, 0.17) * 0.32 * pow(into, 3.0) * pow(dyEdge, 3.0));
  through += dyCloth * 0.14 * max(-nl, 0.0);
  // The thick of the hair keeps the light, the fringe of it burns.
  through += dyHair * (0.22 * max(nl * 0.6 + 0.4, 0.0) + into * into * (0.22 + 1.5 * dyEdge * dyEdge)) * mix(0.45, 1.0, open);
  reflectedLight.directDiffuse += material.diffuseColor * sun * through;
}
#endif
#ifdef DY_AIR
{
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 r = reflect(normalize(vDyWorld - uCam), n);
  // The light of the whole sky, from where it comes, and not only from above and below.
  reflectedLight.indirectDiffuse = mix(reflectedLight.indirectDiffuse, material.diffuseColor * dySky(n, 1.0), 0.6);
  // Nothing is mirrored deep in a fold.
  #if defined( USE_COLOR ) || defined( USE_COLOR_ALPHA )
  float shut = saturate(vColor.g * 1.4 - 0.4);
  #else
  float shut = 1.0;
  #endif
  float film = (0.03 + 0.72 * pow(dyEdge, 5.0)) * (0.85 * dySkin + 0.22 * dyCloth + 0.4 * dyHair);
  reflectedLight.indirectSpecular += dySky(r, 0.4) * film * shut * (1.0 - uUnder);
  reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
}
#endif
`;

/** Resin over paint: a board is the glossiest thing on the sea. The grip and the wax are not. */
export const BOARD_LIT = /* glsl */ `
#include <lights_fragment_end>
#ifdef DY_AIR
{
  vec3 n = inverseTransformDirection(geometryNormal, viewMatrix);
  vec3 v = normalize(uCam - vDyWorld);
  float gloss = 1.0 - smoothstep(0.22, 0.6, roughnessFactor);
  float film = 0.04 + 0.86 * pow(1.0 - saturate(dot(n, v)), 5.0);
  reflectedLight.indirectDiffuse = mix(reflectedLight.indirectDiffuse, material.diffuseColor * dySky(n, 1.0), 0.6);
  reflectedLight.indirectSpecular += dySky(reflect(-v, n), 0.10 + 0.5 * (1.0 - gloss)) * film * (0.35 + 0.65 * gloss) * (1.0 - uUnder);
  reflectedLight.directDiffuse *= mix(1.0, dyRipples(vDyWorld, uSunDir, uTime), uUnder);
}
#endif
`;

export function surface(m: THREE.Material, name: string, chunks: Record<string, string>): void {
  m.onBeforeCompile = (s) => {
    for (const [at, code] of Object.entries(chunks)) s.fragmentShader = s.fragmentShader.replace(`#include <${at}>`, code);
  };
  // The hook reads the same for body and board: without a name of its own the second would get the first one's program.
  m.customProgramCacheKey = () => `dyning-${name}`;
}

// --------------------------------------------------------------- the board --

/** The loader makes one mesh for each material. The game wants one board. */
export function oneMesh(node: THREE.Object3D): THREE.Mesh {
  if ((node as THREE.Mesh).isMesh) return node as THREE.Mesh;
  const parts = node.children.filter((c): c is THREE.Mesh => (c as THREE.Mesh).isMesh);
  if (!parts.length) throw new Error("dyning: the board has no mesh");
  const out = new THREE.BufferGeometry();
  const names = Object.keys(parts[0].geometry.attributes);
  const count = parts.reduce((n, p) => n + p.geometry.attributes.position.count, 0);
  for (const name of names) {
    const size = parts[0].geometry.attributes[name].itemSize;
    const data = new Float32Array(count * size);
    let o = 0;
    for (const p of parts) {
      const a = p.geometry.attributes[name];
      if (!a) continue;
      for (let i = 0; i < a.count; i++) for (let k = 0; k < size; k++) data[o++] = a.getComponent(i, k);
    }
    out.setAttribute(name, new THREE.BufferAttribute(data, size));
  }
  const index: number[] = [];
  let base = 0;
  parts.forEach((p, m) => {
    const ix = p.geometry.index;
    const n = ix ? ix.count : p.geometry.attributes.position.count;
    out.addGroup(index.length, n, m);
    for (let i = 0; i < n; i++) index.push(base + (ix ? ix.getX(i) : i));
    base += p.geometry.attributes.position.count;
    p.geometry.dispose();
  });
  out.setIndex(index);
  out.computeBoundingSphere();
  return new THREE.Mesh(
    out,
    parts.map((p) => p.material as THREE.Material),
  );
}

/** Half the board's width, along it. */
export function halfWidth(board: THREE.Mesh): (z: number) => number {
  const n = 64;
  const w = new Float32Array(n + 1);
  const p = board.geometry.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = Math.round(((p.getZ(i) + 1.05) / 2.1) * n);
    if (k >= 0 && k <= n) w[k] = Math.max(w[k], Math.abs(p.getX(i)));
  }
  for (let i = 1; i <= n; i++) if (w[i] === 0) w[i] = w[i - 1];
  return (z) => w[clamp(Math.round(((z + 1.05) / 2.1) * n), 0, n)];
}

/** The height of whatever is on top of the board at (x, z): deck or grip. Read off the mesh once. */
export function deckMap(board: THREE.Mesh): (x: number, z: number) => number {
  const W = 33;
  const H = 129;
  const X = 0.264;
  const Z = 1.02;
  const top = new Float32Array(W * H).fill(-1);
  const g = board.geometry;
  const p = g.attributes.position;
  const ix = g.index;
  const n = ix ? ix.count : p.count;
  const cx = (i: number): number => ((i / (W - 1)) * 2 - 1) * X;
  const cz = (j: number): number => ((j / (H - 1)) * 2 - 1) * Z;
  for (let t = 0; t < n; t += 3) {
    const a = ix ? ix.getX(t) : t;
    const b = ix ? ix.getX(t + 1) : t + 1;
    const c = ix ? ix.getX(t + 2) : t + 2;
    const ax = p.getX(a), ay = p.getY(a), az = p.getZ(a);
    const bx = p.getX(b), by = p.getY(b), bz = p.getZ(b);
    const dx = p.getX(c), dy = p.getY(c), dz = p.getZ(c);
    const area = (bx - ax) * (dz - az) - (dx - ax) * (bz - az);
    if (Math.abs(area) < 1e-12) continue;
    const i0 = Math.max(0, Math.ceil(((Math.min(ax, bx, dx) / X + 1) / 2) * (W - 1)));
    const i1 = Math.min(W - 1, Math.floor(((Math.max(ax, bx, dx) / X + 1) / 2) * (W - 1)));
    const j0 = Math.max(0, Math.ceil(((Math.min(az, bz, dz) / Z + 1) / 2) * (H - 1)));
    const j1 = Math.min(H - 1, Math.floor(((Math.max(az, bz, dz) / Z + 1) / 2) * (H - 1)));
    for (let j = j0; j <= j1; j++)
      for (let i = i0; i <= i1; i++) {
        const u = ((cx(i) - ax) * (dz - az) - (dx - ax) * (cz(j) - az)) / area;
        const v = ((bx - ax) * (cz(j) - az) - (cx(i) - ax) * (bz - az)) / area;
        if (u < -1e-6 || v < -1e-6 || u + v > 1 + 1e-6) continue;
        const y = ay + (by - ay) * u + (dy - ay) * v;
        if (y > top[j * W + i]) top[j * W + i] = y;
      }
  }
  // Off the edge of the board: the nearest height inside.
  for (let j = 0; j < H; j++) {
    const row = top.subarray(j * W, j * W + W);
    const mid = (W - 1) / 2;
    for (let i = mid + 1; i < W; i++) if (row[i] < 0) row[i] = row[i - 1];
    for (let i = mid - 1; i >= 0; i--) if (row[i] < 0) row[i] = row[i + 1];
  }
  return (x, z) => {
    const u = clamp(((x / X + 1) / 2) * (W - 1), 0, W - 1.001);
    const v = clamp(((z / Z + 1) / 2) * (H - 1), 0, H - 1.001);
    const i = Math.floor(u);
    const j = Math.floor(v);
    const a = u - i;
    const b = v - j;
    const o = j * W + i;
    return (top[o] * (1 - a) + top[o + 1] * a) * (1 - b) + (top[o + W] * (1 - a) + top[o + W + 1] * a) * b;
  };
}
