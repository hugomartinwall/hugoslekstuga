/**
 * Is the water on the screen the water under the board?
 *
 *   node scripts/dyning/parity.mjs
 *
 * Runs the sea's shader on a real graphics driver, headless, for a few
 * thousand places and moments round the four breaks, reads back where it
 * put the water, and compares that with lib/dyning/sea/sea.ts. The fields
 * are halves of floats on the card and whole ones here, so a few
 * centimetres on a ten-metre face are the best there is.
 *
 * Needs Playwright's Chromium on the machine; the site itself does not.
 */
import { createRequire } from "node:module";
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { build } from "esbuild";

const root = join(dirname(fileURLToPath(import.meta.url)), "../..");
const { chromium } = createRequire(import.meta.url)("playwright");

const page = `
import * as THREE from "three";
import { unpackWorld } from "./lib/dyning/sea/field";
import { createSea, makeWater } from "./lib/dyning/sea/sea";
import { makeSeaUniforms, SEA_GLSL } from "./lib/dyning/sea/glsl";
import { BREAKS } from "./lib/dyning/content/breaks";
window.check = async (bytes) => {
  const world = await unpackWorld(new Uint8Array(bytes).buffer);
  const sea = createSea(world);
  const su = makeSeaUniforms(world);
  const n = 64;
  const r = new THREE.WebGLRenderer({ canvas: document.createElement("canvas") });
  if (!r.getContext().getExtension("EXT_color_buffer_float")) throw new Error("no float targets");
  const where = new Float32Array(n * n * 4);
  const tex = new THREE.DataTexture(where, n, n, THREE.RGBAFormat, THREE.FloatType);
  const mat = new THREE.RawShaderMaterial({
    glslVersion: THREE.GLSL3,
    uniforms: { ...su.uniforms, uWhere: { value: tex } },
    vertexShader: "in vec3 position; void main() { gl_Position = vec4(position.xy, 0.0, 1.0); }",
    fragmentShader: "precision highp float; precision highp int; precision highp sampler2D; uniform sampler2D uWhere; out vec4 o;" + SEA_GLSL + "void main() { vec4 q = texelFetch(uWhere, ivec2(gl_FragCoord.xy), 0); DyWater w = dyAt(q.xy); o = vec4(w.p - vec3(q.x, 0.0, q.y), w.B); }",
  });
  const scene = new THREE.Scene();
  scene.add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat));
  const cam = new THREE.Camera();
  const target = new THREE.WebGLRenderTarget(n, n, { type: THREE.FloatType, depthBuffer: false });
  const got = new Float32Array(n * n * 4);
  const w = makeWater();
  const out = [];
  let seed = 7;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  for (const b of BREAKS) for (const t of [61.3, 187.9, 1204.6]) {
    // Half of the places anywhere near the break, half on a wave that stands.
    for (let i = 0; i < n * n; i++) {
      let x = 0, z = 0;
      for (let k = 0; k < 40; k++) {
        x = b.x + (rand() * 2 - 1) * b.r; z = b.z + (rand() * 2 - 1) * b.r;
        if (i % 2) break;
        sea.state(x, z, t, w);
        if (Math.abs(w.sigma) < 2 && w.B > -0.5 && w.B < 3) break;
      }
      where[i * 4] = x; where[i * 4 + 1] = z;
    }
    tex.needsUpdate = true;
    su.setTime(t);
    r.setRenderTarget(target); r.render(scene, cam);
    r.readRenderTargetPixels(target, 0, 0, n, n, got);
    const off = [];
    for (let i = 0; i < n * n; i++) {
      sea.at(where[i * 4], where[i * 4 + 1], t, w);
      if (Math.abs(w.sigma) > 4.4) continue; // where one wave hands over to the next
      off.push(Math.hypot(got[i * 4] + where[i * 4] - w.x, got[i * 4 + 1] - w.y, got[i * 4 + 2] + where[i * 4 + 1] - w.z));
    }
    off.sort((p, q) => p - q);
    out.push({ at: b.id, t, places: off.length, middle: off[off.length >> 1], most: off[Math.floor(off.length * 0.99)], worst: off[off.length - 1] });
  }
  return out;
};`;

const js = await build({ stdin: { contents: page, resolveDir: root, loader: "ts" }, bundle: true, write: false, format: "iife", logLevel: "error" });
const browser = await chromium.launch({ args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
const tab = await browser.newPage();
await tab.setContent("<!doctype html><title>parity</title>");
await tab.addScriptTag({ content: js.outputFiles[0].text });
const rows = await tab.evaluate((b) => window.check(b), [...readFileSync(join(root, "public/dyning/world.v1.bin"))]);
await browser.close();
console.log("how far apart the two put the same water, m");
for (const r of rows) console.log(r.at.padEnd(9), String(r.t).padStart(7), `${r.places} places`, "middle", r.middle.toFixed(4), " 99 in 100", r.most.toFixed(3), " worst", r.worst.toFixed(3));
const bad = rows.some((r) => r.middle > 0.02 || r.most > 0.12);
console.log(bad ? "FAIL" : "pass");
process.exit(bad ? 1 : 0);
