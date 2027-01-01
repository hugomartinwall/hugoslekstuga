/**
 * He who ran here before him: his own best time on a route, running it once
 * more beside him, made of nothing but light.
 *
 * It is his own body in his first clothes, a second time (sim/life/track.ts
 * says where it is and what it does), so it leaps where he leapt and hangs
 * where he hung. One sees it by its edges: it hides nothing of what is
 * behind it, and when the two of them run through each other it goes out.
 */
import * as THREE from "three";
import { clone } from "three/examples/jsm/utils/SkeletonUtils.js";
import { FIRST_LOOK } from "../content/wardrobe";
import type { Ghost as Seen } from "../sim/life/track";
import type { Solid } from "../land/solid";
import type { Frame, Light } from "../types";
import { createFigure, type Figure } from "./gait/figure";

const GHOST = {
  /** Seconds it takes to come and to go. */
  fade: 0.45,
  /** Nearer to him than this, m, it begins to go out, and is gone. */
  near: 1.5,
  gone: 0.55,
} as const;

const VERT = /* glsl */ `
#include <common>
#include <skinning_pars_vertex>
varying vec3 vN; varying vec3 vE;
void main() {
  #include <beginnormal_vertex>
  #include <skinbase_vertex>
  #include <skinnormal_vertex>
  #include <defaultnormal_vertex>
  #include <begin_vertex>
  #include <skinning_vertex>
  #include <project_vertex>
  vN = transformedNormal; vE = -mvPosition.xyz;
}
`;
const FRAG = /* glsl */ `
uniform vec3 uTint; uniform float uK;
varying vec3 vN; varying vec3 vE;
void main() {
  float edge = 1.0 - min(abs(dot(normalize(vN), normalize(vE))), 1.0);
  float a = (0.07 + 0.70 * pow(edge, 2.4)) * uK;
  gl_FragColor = vec4(uTint * a, a * 0.5);
}
`;

export type Ghost = {
  readonly group: THREE.Group;
  /** What there is to run on, for its feet. */
  setGround(g: Solid): void;
  /** `seen`: null when nobody runs. Costs nothing then. */
  update(dt: number, seen: Seen | null, frame: Frame, light: Light): void;
  dispose(): void;
};

/** `man`: his file as it came, before anybody has taken it apart. It is copied here and now; the body is made when it is first needed. */
export function createGhost(man: { scene: THREE.Object3D }, moves: ArrayBuffer): Ghost {
  const group = new THREE.Group();
  group.name = "ghost";
  group.visible = false;
  const scene = clone(man.scene);
  // That copies his bones and leaves the shapes shared. But whatever he puts on cuts its piece out of his body, and a hat
  // presses his hair: this one has shapes of its own, taken now, before his wardrobe has opened them.
  scene.traverse((o) => {
    const m = o as THREE.SkinnedMesh;
    if (m.isSkinnedMesh) m.geometry = m.geometry.clone();
  });
  const material = new THREE.ShaderMaterial({
    name: "ghost",
    vertexShader: VERT,
    fragmentShader: FRAG,
    uniforms: { uTint: { value: new THREE.Color() }, uK: { value: 0 } },
    transparent: true,
    depthWrite: false,
    blending: THREE.CustomBlending,
    blendSrc: THREE.OneFactor,
    blendDst: THREE.OneMinusSrcAlphaFactor,
    blendEquation: THREE.AddEquation,
  });
  let body: Figure | null = null;
  let ground: Solid | null = null;
  let k = 0;
  /** How much of it their being close together leaves. */
  let apart = 1;

  function make(): Figure {
    // What dresses him changes the stuff he is made of as well: these are copies.
    scene.traverse((o) => {
      const m = o as THREE.SkinnedMesh;
      if (!m.isSkinnedMesh) return;
      m.material = Array.isArray(m.material) ? m.material.map((x) => x.clone()) : m.material.clone();
    });
    const made = createFigure({ man: { scene }, boards: null, moves }, { ground });
    made.wear(FIRST_LOOK);
    made.group.traverse((o) => {
      const m = o as THREE.Mesh;
      if (!m.isMesh) return;
      m.material = material;
      m.castShadow = m.receiveShadow = false;
      m.frustumCulled = false;
      m.renderOrder = 5;
    });
    group.add(made.group);
    return made;
  }

  return {
    group,
    setGround(g) {
      ground = g;
      body?.setGround(g);
    },
    update(dt, seen, frame, light) {
      k = Math.max(0, Math.min(1, k + (seen ? dt : -dt) / GHOST.fade));
      group.visible = k > 0;
      if (!seen) {
        // It goes out where it was: it does not stand there like a post first, and is gone.
        material.uniforms.uK.value = k * apart;
        return;
      }
      body ??= make();
      const { p, yaw, pose, speed } = seen;
      body.update(dt, {
        ...frame,
        mode: "foot",
        man: { pos: p, vel: [Math.sin(yaw) * speed, pose.rise, Math.cos(yaw) * speed], yaw, pose },
        board: { ...frame.board, at: "rack" },
        events: [],
      });
      const { pos } = frame.man;
      const d = Math.hypot(p[0] - pos[0], p[1] - pos[1], p[2] - pos[2]);
      apart = Math.max(0, Math.min(1, (d - GHOST.gone) / (GHOST.near - GHOST.gone)));
      material.uniforms.uK.value = k * apart;
      // As bright as the hour: the light of the sky, a little of the sun's, and a lamp's worth of its own.
      const { sky, key } = light;
      (material.uniforms.uTint.value as THREE.Color).setRGB(0.05 + sky[0] * 1.5 + key[0] * 0.3, 0.06 + sky[1] * 1.6 + key[1] * 0.3, 0.07 + sky[2] * 1.6 + key[2] * 0.26);
    },
    dispose() {
      body?.dispose();
      material.dispose();
      group.clear();
    },
  };
}
