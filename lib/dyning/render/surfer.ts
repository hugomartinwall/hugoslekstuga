/**
 * The surfer: his body and his board, on the sea and on land.
 *
 *   const surfer = createSurfer({ man, boards, moves }, { reducedMotion, bank, ground });
 *   scene.add(surfer.group);                 // never move it: it goes where he goes
 *   surfer.wear(look); surfer.setBoard(id);
 *   surfer.more(gltf, fine);                 // wear.v1.glb, when it has come: dress the materials of the meshes it gives
 *   surfer.update(dt, frame);                // once a frame, after everything in the frame has been worked out
 *
 * How it is done is in gait/: `ride.ts` stands on a moving board without a
 * single clip, `walk.ts` lays clips of real people over each other and nails
 * the feet to the ground, `figure.ts` lets the one go on where the other left
 * off. The bones are the ones in public/dyning/surfer.v1.glb, by name and by
 * rest pose, and everybody on the island has the same ones: the clips move them
 * as well (render/people/).
 *
 * The first form of `createSurfer`, with only the first surfer's file, is for the
 * bench and the tests: there the caller puts `group` on the water himself.
 */
import type * as THREE from "three";
import type { BoardId, Frame, Look, RiderPose } from "../types";
import { createFigure, type FigureOptions, type Parts } from "./gait/figure";

export { deckMap } from "./gait/look";
export type { FigureOptions as SurferOptions, Parts as SurferParts } from "./gait/figure";

/** Where the jet's water leaves the old board, in the group's space, m. It points backwards. The others say it in content/boards.ts. */
export const JET_OUTLET: readonly [number, number, number] = [0, 0.07, -1.04];

export type Surfer = {
  /** Put this on the water: origin under the board, +Z the nose, +Y the way the deck faces. */
  group: THREE.Group;
  board: THREE.Mesh;
  body: THREE.SkinnedMesh;
  /** Once a frame, after `group` has been moved. */
  update(dt: number, pose: RiderPose, time: number): void;
  /** Lay a picture on the deck: nose up, as the rider sees it. */
  setBoardArt(canvas: HTMLCanvasElement): void;
  dispose(): void;
};

export type IslandSurfer = {
  /** Goes where he goes: add it to the scene and leave it alone. */
  readonly group: THREE.Group;
  readonly body: THREE.SkinnedMesh;
  update(dt: number, frame: Frame): void;
  /** The camera is inside him: nothing is drawn of him nor of what he has in his arm. A board he has put down lies where it lies. After `update`. */
  hide(gone: boolean): void;
  wear(look: Look): void;
  /** The rest of his clothes. `fine`: his skin at twice the fineness too. */
  more: ReturnType<typeof createFigure>["more"];
  setBoard(id: BoardId): void;
  /** What there is to stand on, when it comes later than he does. */
  setGround: ReturnType<typeof createFigure>["setGround"];
  /** Only when he came with his own old board. */
  setBoardArt(canvas: HTMLCanvasElement): void;
  dispose(): void;
};

export function createSurfer(gltf: { scene: THREE.Group }, opts?: FigureOptions): Surfer;
export function createSurfer(parts: Parts, opts?: FigureOptions): IslandSurfer;
export function createSurfer(from: { scene: THREE.Group } | Parts, opts: FigureOptions = {}): Surfer | IslandSurfer {
  if ("man" in from) {
    const f = createFigure(from, opts);
    return { group: f.group, body: f.body, update: f.update, hide: f.hide, wear: f.wear, more: f.more, setBoard: f.setBoard, setGround: f.setGround, setBoardArt: f.setBoardArt, dispose: f.dispose };
  }
  const f = createFigure({ man: from }, opts);
  return { group: f.group, body: f.body, board: f.board() as THREE.Mesh, update: f.surf, setBoardArt: f.setBoardArt, dispose: f.dispose };
}
