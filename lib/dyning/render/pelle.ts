/**
 * Pelle, nine, at a flag and on a route.
 *
 *   const boy = createBoy(people, moves, land.lampAt);          // people.v1.glb, moves.v1.bin; null when he is not in the file
 *   scene.add(boy.group);
 *   boy.update(dt, errands.racer, solid, frame, camera.pos);
 *
 * The islanders have legs that walk and jog (render/people). He has to climb,
 * vault and fly, so his is their body with what moves the surfer in it
 * (gait/figure.ts). It costs nothing while he sits at his castle.
 */
import * as THREE from "three";
import type { Solid } from "../land/solid";
import type { Racer } from "../sim/errands/pelle";
import type { Frame, V3 } from "../types";
import type { Moves } from "./gait/clips";
import { createFigure, type Figure } from "./gait/figure";
import { dress } from "./light";
import { receives } from "./shade";
import { livingMaterial } from "./skin";
import { inTheirLight } from "./wares";

const BOY = {
  /** Which of the twelve he is (content/people.ts). */
  id: "p05",
  /** Further off than this he is not drawn, m, and from here on he is the plain one. */
  sees: 150,
  plain: 16,
  /** How tall the one is who ran his laps, m: with shorter legs he takes more steps for the same way. */
  robot: 1.795,
} as const;

export type Boy = {
  readonly group: THREE.Group;
  /** `racer`: null when he is not about. */
  update(dt: number, racer: Racer | null, solid: Solid, frame: Frame, eye: V3): void;
  dispose(): void;
};

/**
 * When he runs, his shorts come through his shirt from inside, and his legs
 * through his shorts. What is worn under something is told to the depth as a
 * little farther off than it is: that never shows, and the holes are gone.
 * Which cloth it is stands in the fourth of its colours (render/people); his
 * back, his legs and his upper arms are where they are when he stands.
 */
const UNDER = /* glsl */ `
#include <project_vertex>
#ifdef USE_COLOR_ALPHA
{
  bool skin = color.a > 0.75 && position.y > 0.14 && position.y < 1.02;
  float under = skin ? (abs(position.x) < 0.17 ? 0.06 : abs(position.x) < 0.34 ? 0.03 : 0.0) : color.a > 0.025 && color.a < 0.075 ? 0.045 : 0.0;
  float z = mvPosition.z - under;
  gl_Position.z = (projectionMatrix[2][2] * z + projectionMatrix[3][2]) * mvPosition.z / z;
}
#endif
`;
function tucked(m: THREE.MeshStandardMaterial): void {
  const { onBeforeCompile: before, customProgramCacheKey: key } = m;
  m.onBeforeCompile = (s, r) => {
    before.call(m, s, r);
    s.vertexShader = s.vertexShader.replace("#include <project_vertex>", UNDER);
  };
  m.customProgramCacheKey = () => `${key.call(m)}|pelle`;
}

/** The loader gives a name that comes twelve times a number of its own. What it is called is written beside it. */
const called = (o: THREE.Object3D): string => (typeof o.userData.name === "string" ? o.userData.name : o.name);

export function createBoy(people: { scene: THREE.Object3D }, moves: ArrayBuffer | Moves, lamps?: (p: V3, out: V3) => V3): Boy | null {
  const theirs: THREE.SkinnedMesh[] = [];
  let node: THREE.Object3D | null = null;
  people.scene.traverse((o) => {
    if (called(o) === BOY.id) node = o;
    if ((o as THREE.SkinnedMesh).isSkinnedMesh && called(o).startsWith(`${BOY.id}_`)) theirs.push(o as THREE.SkinnedMesh);
  });
  const near = theirs.find((m) => called(m).endsWith("_lod0")) ?? theirs[0];
  if (!node || !near) return null;
  const root: THREE.Object3D = node;
  const fine = near.geometry;
  const plain = theirs.find((m) => called(m).endsWith("_lod1"))?.geometry ?? fine;
  const tall = Number(root.userData.tall);
  const steps = tall > 0.5 ? BOY.robot / tall : 1;
  const group = new THREE.Group();
  group.name = "pelle";
  group.visible = false;
  let ground: Solid | null = null;

  // He is made at once, though nobody sees him yet: what the graphics card has to learn for him it learns with the rest,
  // and not while somebody runs up to his flag.
  const { body, stuff, lit } = make();
  function make(): { body: Figure; stuff: THREE.MeshStandardMaterial; lit: THREE.Vector3 } {
    // His bones a second time, by their right names. The shape and the pictures are the ones that are there.
    const scene = new THREE.Group();
    const twin = root.clone(true);
    const was: THREE.Object3D[] = [];
    const now: THREE.Object3D[] = [];
    root.traverse((o) => was.push(o));
    twin.traverse((o) => now.push(o));
    const bones = near.skeleton.bones.map((b) => now[was.indexOf(b)] as THREE.Bone);
    for (const o of now) {
      o.name = called(o);
      if ((o as THREE.SkinnedMesh).isSkinnedMesh) o.removeFromParent();
    }
    twin.position.set(0, 0, 0);
    twin.quaternion.identity();
    twin.scale.set(1, 1, 1);
    const mesh = new THREE.SkinnedMesh(fine, new THREE.MeshStandardMaterial());
    mesh.name = "pelle";
    mesh.bind(new THREE.Skeleton(bones, near.skeleton.boneInverses.map((m) => m.clone())), new THREE.Matrix4());
    // Somebody who brings a board has no wardrobe: he has none, and nobody sees the board.
    const plank = new THREE.Mesh(new THREE.BoxGeometry(0.4, 0.05, 1.6), new THREE.MeshStandardMaterial({ visible: false }));
    plank.name = "board";
    scene.add(twin, mesh, plank);
    const made = createFigure({ man: { scene }, boards: null, moves });
    made.group.name = "pelle-body";
    // The figure has written into what it was given. His own clothes come after.
    (mesh.material as THREE.Material).dispose();
    const stuff = ([near.material].flat()[0] as THREE.MeshStandardMaterial).clone();
    stuff.name = "folk-pelle";
    livingMaterial(stuff, "folk");
    tucked(stuff);
    const lit = inTheirLight(dress(stuff));
    receives(stuff, true);
    stuff.userData.dressed = true;
    mesh.material = stuff;
    group.add(made.group);
    return { body: made, stuff, lit };
  }
  const chest: V3 = [0, 0, 0];
  const glow: V3 = [0, 0, 0];
  const now = new THREE.Vector3();
  let turn = 0;

  return {
    group,
    update(dt, racer, solid, frame, eye) {
      const far = racer ? Math.hypot(racer.p[0] - eye[0], racer.p[1] - eye[1], racer.p[2] - eye[2]) : Infinity;
      const fresh = !group.visible;
      group.visible = far < BOY.sees;
      if (!racer || !group.visible) return;
      if (ground !== solid) {
        ground = solid;
        body.setGround(solid);
      }
      const { p, yaw } = racer;
      // The lamps where he is, as everybody has them who lives here (people/index.ts).
      if (lamps && (fresh || ++turn % 6 === 0)) {
        chest[0] = p[0];
        chest[1] = p[1] + 1.3;
        chest[2] = p[2];
        lit.lerp(now.fromArray(lamps(chest, glow)), fresh ? 1 : 0.4);
      }
      const pose = { ...racer.pose, stride: racer.pose.stride * steps };
      body.update(dt, {
        ...frame,
        mode: "foot",
        man: { pos: p, vel: [Math.sin(yaw) * pose.speed, pose.rise, Math.cos(yaw) * pose.speed], yaw, pose },
        board: { ...frame.board, at: "rack" },
        events: [],
      });
      body.body.geometry = far > BOY.plain ? plain : fine;
    },
    dispose() {
      body.dispose();
      stuff.dispose();
      group.clear();
    },
  };
}
