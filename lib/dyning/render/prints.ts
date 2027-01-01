/**
 * His own photographs, framed, on the walls of the places he comes to.
 *
 * The best ride on each wave is photographed as it is (render/photo.ts) and
 * kept. The greatest of them hangs over his bed, the next one in the board
 * shop, the third in the bar. Until there is a picture there is a bare
 * wall: nobody hangs an empty frame.
 */
import * as THREE from "three";
import type { Wall } from "../content/prints";
import type { BreakId, Photos, V3 } from "../types";
import { lampSet, underLamps, type LampSet } from "./lamps";
import { dress } from "./light";
import { receives } from "./shade";

const PRINT = {
  /** Of the paper, m, and the white round the picture. */
  wide: 0.9,
  high: 0.6,
  white: 0.022,
  /** The moulding: how broad, how far off the wall, and how deep the paper lies in it, m. */
  bar: 0.026,
  deep: 0.024,
  sunk: 0.011,
  /** Of the picture the card gets. */
  pixels: 1024,
  /** Not drawn beyond, m. */
  far: 45,
} as const;
/** The greatest wave first. */
const RANK: readonly BreakId[] = ["mormor", "strupen", "langdans", "plask"];

export type Prints = {
  readonly group: THREE.Group;
  /** What there is to hang. Cheap when it is the same as before. */
  hang(photos: Photos): void;
  /** Looks for the lamps of each wall once more: it is known by now what stands between. */
  light(): void;
  update(eye: V3): void;
  dispose(): void;
};

/** Four pieces of moulding, mitred: outside, over the front edge, and down to the paper. Faces +z, back against z = 0. */
function moulding(): THREE.BufferGeometry {
  const { wide, high, bar, deep, sunk } = PRINT;
  const w = wide / 2;
  const h = high / 2;
  // Out from the paper's edge, and out from the wall.
  const line: readonly (readonly [number, number])[] = [
    [bar, 0],
    [bar, deep - 0.003],
    [bar - 0.004, deep],
    [0.005, deep - 0.002],
    [0, sunk],
  ];
  const corner: readonly (readonly [number, number])[] = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
  const pos: number[] = [];
  const idx: number[] = [];
  for (let c = 0; c < 4; c++) {
    const [ax, ay] = corner[c];
    const [bx, by] = corner[(c + 1) % 4];
    for (let i = 0; i + 1 < line.length; i++) {
      const from = pos.length / 3;
      for (const [x, y, [o, z]] of [[ax, ay, line[i]], [bx, by, line[i]], [bx, by, line[i + 1]], [ax, ay, line[i + 1]]] as const) pos.push(x * (w + o), y * (h + o), z);
      idx.push(from, from + 1, from + 2, from, from + 2, from + 3);
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  g.setIndex(idx);
  g.computeVertexNormals();
  return g;
}

/** `lampsNear`: puts the lamps of a place into a set (land.ts). A picture is seen from further off than those nearest to him reach, so each wall has its own. */
export function createPrints(walls: readonly Wall[], lampsNear: (p: V3, set: LampSet) => void): Prints {
  const group = new THREE.Group();
  group.name = "prints";
  const wood = moulding();
  const paper = new THREE.PlaneGeometry(PRINT.wide, PRINT.high).translate(0, 0, PRINT.sunk);
  const done: (() => void)[] = [() => wood.dispose(), () => paper.dispose()];
  const spots = walls.map(({ p, yaw, sky }) => {
    const lamps = lampSet();
    const birch = receives(underLamps(dress(new THREE.MeshStandardMaterial({ color: new THREE.Color("#c49a62").multiplyScalar(sky), roughness: 0.55 })), lamps));
    const ink = receives(underLamps(dress(new THREE.MeshStandardMaterial({ color: new THREE.Color(sky, sky, sky), roughness: 0.42 })), lamps));
    const one = new THREE.Group();
    one.position.set(p[0], p[1], p[2]);
    one.rotation.y = yaw;
    one.add(new THREE.Mesh(wood, birch), new THREE.Mesh(paper, ink));
    one.visible = false;
    group.add(one);
    done.push(() => {
      ink.map?.dispose();
      ink.dispose();
      birch.dispose();
    });
    return { one, ink, lamps, url: "", up: false };
  });
  /** What falls on the wall is asked for a step before it, where nothing but a wall that is really between is between. */
  const light = (): void => spots.forEach(({ lamps }, i) => lampsNear([walls[i].p[0] + Math.sin(walls[i].yaw) * 0.6, walls[i].p[1] + 0.35, walls[i].p[2] + Math.cos(walls[i].yaw) * 0.6], lamps));
  light();
  let gone = false;

  async function put(to: (typeof spots)[number], url: string): Promise<void> {
    const img = new Image();
    img.src = url;
    try {
      await img.decode();
    } catch {
      return;
    }
    if (gone || to.url !== url) return;
    const page = document.createElement("canvas");
    page.width = PRINT.pixels;
    page.height = Math.round((PRINT.pixels * PRINT.high) / PRINT.wide);
    const pen = page.getContext("2d");
    if (!pen) return;
    const edge = Math.round((PRINT.pixels * PRINT.white) / PRINT.wide);
    pen.fillStyle = "#f3efe6";
    pen.fillRect(0, 0, page.width, page.height);
    pen.imageSmoothingQuality = "high";
    // All of the picture that fits: what is over at the sides is left out.
    const w = page.width - 2 * edge;
    const h = page.height - 2 * edge;
    const k = Math.max(w / img.naturalWidth, h / img.naturalHeight);
    pen.drawImage(img, (img.naturalWidth - w / k) / 2, (img.naturalHeight - h / k) / 2, w / k, h / k, edge, edge, w, h);
    const map = new THREE.CanvasTexture(page);
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 4;
    to.ink.map?.dispose();
    if (!to.ink.map) to.ink.needsUpdate = true;
    to.ink.map = map;
    to.up = true;
  }

  let hung: Photos | null = null;
  return {
    group,
    hang(photos) {
      if (photos === hung) return;
      hung = photos;
      const urls = RANK.map((id) => photos[id]).filter((u) => u !== undefined);
      spots.forEach((s, i) => {
        const url = urls[i] ?? "";
        if (url === s.url) return;
        s.url = url;
        if (url) void put(s, url);
        else s.up = false;
      });
    },
    light,
    update(eye) {
      for (const { one, up } of spots) one.visible = up && one.position.distanceToSquared(EYE.set(eye[0], eye[1], eye[2])) < PRINT.far ** 2;
    },
    dispose() {
      gone = true;
      for (const f of done) f();
      group.clear();
    },
  };
}
const EYE = new THREE.Vector3();
