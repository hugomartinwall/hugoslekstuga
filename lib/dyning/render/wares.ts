/**
 * What is for sale in Brädgården beside the boards: on the hooks, on the
 * shelf, on the table and on the counter.
 *
 * What hangs there is what he gets: the pieces of public/dyning/wear.v1.glb
 * themselves, with the same pictures on them and in the same light, hung up
 * with nobody in them (hung.ts).
 *
 *   const wares = createWares(gltf.scene, spots, fine, show, lamps);   // before the wardrobe has the file: it cuts trousers
 *                                                                      // down to what a shirt leaves of them
 *   wares.update(camera.pos, lit);                                     // once a frame. They are hung up when somebody first
 *                                                                      // comes near, and drawn while he is
 *
 * Hooks and hangers, stands, shelf, table and counter are the builder's
 * (scripts/dyning/blender/town_low.py), and so are the places: a spot of the
 * kind "wear" for each, with the name of the thing for a note. How far from
 * its spot a thing hangs is written in both.
 */
import * as THREE from "three";
import type { Spot } from "../land/format";
import { inPieces } from "../land/noise";
import type { V3 } from "../types";
import { hungWork, type How, type Piece } from "./hung";
import { livingMaterial } from "./skin";

export const HOW: Readonly<Record<string, How>> = {
  tshirt: { top: 1.585, flat: 0.4, sleeve: 0.24, before: 0.03 },
  skjorta: { top: 1.585, flat: 0.4, sleeve: 0.24, before: 0.03 },
  troja: { top: 1.6, flat: 0.45, sleeve: 0.03, before: 0.05 },
  vatdrakt: { top: 1.585, flat: 0.5, sleeve: 0.03, before: 0.045, trousers: true },
  shorts_korall: { top: 1.09, flat: 0.4, trousers: true },
  shorts_rand: { top: 1.09, flat: 0.4, trousers: true },
  linnebyxor: { top: 1.09, flat: 0.4, trousers: true },
  jeans: { top: 1.09, flat: 0.45, trousers: true },
  halmhatt: { inside: 0.098 },
  keps: { inside: 0.083 },
  solhatt: { inside: 0.092 },
  flipflops: { sole: 0.016, aside: 0.062 },
  sneakers: { sole: 0.022, aside: 0.066 },
  solglasogon: { bridge: [1.677, 0.129] },
  runda: { bridge: [1.682, 0.132] },
  glasogon_sport: { bridge: [1.674, 0.14] },
};

/** From its spot to where a thing hangs or stands: on past it and up, m; and how far it is turned aside there, radians. */
export const PLACES = {
  /** They hang nearer to each other than they are wide. All turned a little the same way, no sleeve gets into the next one's. */
  hook: { past: 0.07, up: 1.72, aside: -0.2 },
  /** The top of a wooden head. */
  shelf: { past: 0.11, up: 0.855, aside: 0 },
  table: { past: 0.28, up: 0.741, aside: 0 },
  /** A peg for the nose. */
  counter: { past: 0.25, up: 1.1, aside: 0 },
} as const;
const placeOf = (how: How): (typeof PLACES)[keyof typeof PLACES] => ("top" in how ? PLACES.hook : "inside" in how ? PLACES.shelf : "sole" in how ? PLACES.table : PLACES.counter);

/**
 * How near somebody comes before they are hung up, and before they are drawn, m: at twenty-five a shirt is ten dots high on a phone.
 * Once drawn they are so for a little further: nobody stands quite still, and each time the shadows are taken anew.
 */
const HANGS = 70;
const DRAWN = { fine: 40, plain: 25 } as const;
const STAYS = 2;

export type Wares = {
  readonly group: THREE.Group;
  /** Once a frame: where one looks from, and what of the lamps is in the scene's own light already. */
  update(eye: V3, lit?: V3): void;
  /** Whether somebody who stands there finds them where they belong. */
  ready(at: V3): boolean;
  dispose(): void;
};

/** The next frame, or soon, when there are none because nobody looks. */
const frame = (): Promise<void> =>
  new Promise((r) => {
    requestAnimationFrame(() => r());
    setTimeout(r, 80);
  });

/**
 * After dark the scene's own light has the lamps in it that he stands under (stage.ts). When he was on the square before the
 * shop, what hangs here was black, in a room full of light. So each thing is told what its own lamps give it beyond that, as an
 * islander is (people/index.ts). Never less, though: he tries on what he stands before, and it is not darker than he is.
 */
function underLamps(m: THREE.MeshStandardMaterial): THREE.Vector3 {
  const uLit = { value: new THREE.Vector3() };
  const [before, key] = [m.onBeforeCompile, m.customProgramCacheKey];
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    s.uniforms.uLit = uLit;
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nuniform vec3 uLit;").replace(
      "#include <lights_fragment_maps>",
      `#include <lights_fragment_maps>
  irradiance += uLit * PI * mix(0.5, 0.7, normal.y * 0.5 + 0.5);`,
    );
  };
  m.customProgramCacheKey = () => `${key.call(m)}|under-lamps`;
  return uLit.value;
}

/**
 * `file`: wear.v1.glb, before anybody has taken anything out of it. `fine`: with the relief of the cloth, which is as much again
 * for the graphics card. `show`: makes the pictures and the programs ready, and puts them in the scene if there still is one.
 * `lamps`: what those of the island give a white thing somewhere (LandView.lampAt).
 */
export function createWares(file: THREE.Object3D, spots: readonly Spot[], fine: boolean, show: (group: THREE.Group) => Promise<void>, lamps?: (p: V3, out: V3) => V3): Wares {
  const group = new THREE.Group();
  group.name = "the shop's clothes";
  group.visible = false;
  const middle = new THREE.Vector3();
  const packed: { piece: Piece; how: How; mesh: THREE.Mesh }[] = [];
  /**
   * Where each asks for its lamps, what they give there, and how much more that is than what he has. They hang in the middle of the
   * room, and it at the wall: so it asks where somebody stands who has come to look at it, m before it and up.
   */
  const lights: { at: V3; has: V3; more: THREE.Vector3 }[] = [];
  for (const { k, note = "", p, yaw } of spots) {
    const how = k === "wear" ? HOW[note] : undefined;
    const worn = how && (file.getObjectByName(note) as THREE.SkinnedMesh | undefined);
    if (!how || !worn?.geometry.index) continue;
    const { geometry, skeleton } = worn;
    // What a shirt hides of his trousers is cut out of them where they are (putUnder in skin.ts). These stay whole.
    const cut = geometry.hasAttribute("_cover");
    const [position, index] = [geometry.getAttribute("position"), geometry.index!];
    const piece: Piece = { geometry, skeleton, position: cut ? position.clone() : position, index: cut ? index.clone() : index };
    const stuff = (worn.material as THREE.MeshStandardMaterial).clone();
    if (!fine) stuff.normalMap = null;
    livingMaterial(stuff, "cloth", (stuff.userData as { weave?: number[] }).weave).uLand.value = 1;
    lights.push({ at: [p[0] + Math.sin(yaw) * 1.5, p[1] + 1.4, p[2] + Math.cos(yaw) * 1.5], has: [0, 0, 0], more: underLamps(stuff) });
    const mesh = new THREE.Mesh(undefined, stuff);
    mesh.name = `for sale: ${note}`;
    const { past, up, aside } = placeOf(how);
    mesh.position.set(p[0] - Math.sin(yaw) * past, p[1] + up, p[2] - Math.cos(yaw) * past);
    mesh.rotation.y = yaw + aside;
    middle.add(mesh.position);
    packed.push({ piece, how, mesh });
  }
  middle.divideScalar(Math.max(1, packed.length));

  let begun = false;
  let up = packed.length === 0;
  let over = false;
  const far = (p: V3): number => Math.hypot(middle.x - p[0], middle.z - p[2]);
  let turn = 0;
  /** The lamps over a thing change with the hour only: one of them asks in each frame, and all when they come into the picture. */
  function light(lit: V3 | undefined, all: boolean): void {
    if (!lamps) return;
    turn = (turn + 1) % lights.length;
    for (let i = 0; i < lights.length; i++) {
      const { at, has, more } = lights[i];
      if (all || i === turn) lamps(at, has);
      for (let c = 0; c < 3; c++) more.setComponent(c, Math.max(0, has[c] - (lit ? lit[c] : 0)));
    }
  }
  async function hangUp(): Promise<void> {
    begun = true;
    for (const { piece, how, mesh } of packed) {
      mesh.geometry = await inPieces(hungWork(piece, how), frame, 5);
      if (over) return mesh.geometry.dispose();
      group.add(mesh);
    }
    // The file as it came is not held for them any longer.
    packed.length = 0;
    await show(group);
    up = true;
  }
  return {
    group,
    update(eye, lit) {
      const d = far(eye);
      if (!begun && !up && d < HANGS) void hangUp();
      const near = up && d < (fine ? DRAWN.fine : DRAWN.plain) + (group.visible ? STAYS : 0);
      if (near) light(lit, !group.visible);
      if (near === group.visible) return;
      group.visible = near;
      // Their shadows are taken together with those of the houses: once more now (shade.ts).
      group.userData.casts = ((group.userData.casts as number | undefined) ?? 0) + 1;
    },
    ready: (at) => up || far(at) > DRAWN.plain,
    dispose() {
      over = true;
      for (const { mesh } of packed) (mesh.material as THREE.Material).dispose();
      for (const m of group.children as THREE.Mesh[]) {
        m.geometry.dispose();
        (m.material as THREE.Material).dispose();
      }
    },
  };
}
