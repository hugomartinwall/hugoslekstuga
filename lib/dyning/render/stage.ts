/**
 * The picture: everything that is drawn, and the order it is drawn in.
 *
 * It knows nothing about playing. Give it the world and a `Frame` and it
 * draws that moment, so the game, a bench or a page that only wants the
 * sea behind its words can all use it.
 */
import * as THREE from "three";
import { FLOATS } from "../content/floats";
import type { Solid } from "../content/places";
import type { Assets } from "../load";
import { makeSeaUniforms } from "../sea/glsl";
import { makeWater, type Sea } from "../sea/sea";
import type { Frame, Light, QualityTier, V3 } from "../types";
import { paintBoard } from "./board-art";
import { createCreatures, type CreatureCue } from "./creatures";
import type { Cut } from "./foam";
import { createGlass } from "./glass";
import { buildIsland } from "./island";
import { air, dress, setHour } from "./light";
import { createPost } from "./post";
import { createSky } from "./sky";
import { createSpray, type SprayBurst } from "./spray";
import { createSurfer } from "./surfer";
import { createWater } from "./water";

/** How far the board itself goes over on its rail, radians. */
const BANK = 0.5;

export type StageOptions = {
  canvas: HTMLCanvasElement;
  assets: Assets;
  sea: Sea;
  quality: QualityTier;
  calm: () => boolean;
  /** Where glass float `i` is, and which have been found. */
  floatAt?: (i: number, t: number, out: V3) => V3;
  found?: ReadonlySet<number>;
};

/** What the picture needs beside the frame itself. */
export type Shot = {
  eye: readonly [number, number];
  veil: number;
  flash: number;
  /** A photograph: taken from beside, with a dry lens. */
  still?: boolean;
};

export type Stage = {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene: THREE.Scene;
  readonly camera: THREE.PerspectiveCamera;
  readonly solids: readonly Solid[];
  readonly light: Light;
  /** The animals one would hear, from the frame drawn last. */
  readonly cues: readonly CreatureCue[];
  draw(frame: Frame, shot: Shot): void;
  /** Let what has a memory (the track, the spray, the body) live through a frame that is not drawn. */
  follow(frame: Frame): void;
  burst(kind: SprayBurst, pos: V3, size: number, dir?: V3): void;
  /** CSS pixels, and how many real ones to each. */
  resize(w: number, h: number, dpr: number): void;
  setQuality(q: QualityTier): void;
  /** The rider has been carried: his track does not follow him through the air. */
  cut(): void;
  /** Get every shader and the first clouds ready before anybody looks. Give it the first frame, and draw that one next. */
  warm(first: Frame): Promise<void>;
  dispose(): void;
};

/** A turn of the event loop: long builds are cut in pieces, so the loading picture keeps moving. */
const breath = () => new Promise<void>((r) => setTimeout(r, 0));

export async function createStage(o: StageOptions, onStep: (k: number) => void = () => {}): Promise<Stage> {
  const { canvas, assets, sea } = o;
  let quality = o.quality;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, stencil: false, powerPreference: "high-performance" });
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.info.autoReset = false;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const done: (() => void)[] = [() => renderer.dispose()];

  const scene = new THREE.Scene();
  scene.matrixWorldAutoUpdate = true;
  const camera = new THREE.PerspectiveCamera(60, 1, 0.2, 9000);
  const key = new THREE.DirectionalLight(0xffffff, 1);
  const dome = new THREE.HemisphereLight(0xffffff, 0xffffff, 1);
  scene.add(key, key.target, dome);

  let light = setHour(0.7);
  const su = makeSeaUniforms(assets.world);
  done.push(su.dispose);
  const water = createWater(renderer, su.uniforms, quality);
  done.push(water.dispose);
  scene.add(water.mesh);
  onStep(0.15);
  await breath();

  const sky = createSky(renderer, quality);
  done.push(sky.dispose);
  scene.add(sky.mesh);
  onStep(0.3);
  await breath();

  const island = await buildIsland({ world: assets.world, flora: assets.flora, places: assets.places, quality }, breath);
  done.push(island.dispose);
  scene.add(island.group);
  onStep(0.65);
  await breath();

  // The rider throws a shadow on himself and his board, and on nothing
  // else: the water draws its own (uBody in water.ts).
  const surfer = createSurfer(assets.surfer, { reducedMotion: o.calm, bank: BANK });
  done.push(surfer.dispose);
  surfer.setBoardArt(paintBoard());
  surfer.group.traverse((m) => {
    const mesh = m as THREE.Mesh;
    if (!mesh.isMesh) return;
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.frustumCulled = false;
    for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) dress(mat);
  });
  scene.add(surfer.group);
  key.castShadow = true;
  key.shadow.mapSize.set(1024, 1024);
  key.shadow.camera.left = key.shadow.camera.bottom = -2.3;
  key.shadow.camera.right = key.shadow.camera.top = 2.3;
  key.shadow.camera.near = 1;
  key.shadow.camera.far = 14;
  key.shadow.bias = -0.0006;
  key.shadow.normalBias = 0.012;
  key.shadow.radius = 3;

  const probe = makeWater();
  const creatures = createCreatures(
    assets.creatures,
    {
      // Water moves sideways as well as up: look once where it is, then again at what has been carried here.
      heightAt(x, z, t) {
        const a = sea.at(x, z, t, probe);
        const b = sea.at(2 * x - a.x, 2 * z - a.z, t, probe);
        return b.y;
      },
      depthAt: sea.depth,
    },
    quality,
  );
  done.push(creatures.dispose);
  scene.add(creatures.group);

  const spray = createSpray(sea, quality);
  done.push(spray.dispose);
  scene.add(spray.group);

  const glass = o.floatAt ? createGlass(assets.places.scene, FLOATS.length) : null;
  if (glass) {
    done.push(glass.dispose);
    scene.add(glass.group);
  }
  const post = createPost(renderer, quality);
  done.push(post.dispose);
  onStep(0.85);
  await breath();

  // ---------------------------------------------------------------- each frame
  // A lamp that stops throwing shadows makes other programs of everything it lights, and a machine that has just been found
  // too slow would compile them all in the middle of a wave. So it goes on, and the shadow only fades out of the sum.
  const shadows = () => {
    renderer.shadowMap.autoUpdate = quality !== "low";
    key.shadow.intensity = quality === "low" ? 0 : 1;
  };
  shadows();
  const x = new THREE.Vector3();
  const y = new THREE.Vector3();
  const z = new THREE.Vector3();
  const m = new THREE.Matrix4();
  const cuts: Cut[] = [];
  const tail: Cut = { a0: 0, b0: 0, a1: 0, b1: 0, r: 0.3, foam: 0, cut: 0 };
  const rail: Cut = { a0: 0, b0: 0, a1: 0, b1: 0, r: 0.3, foam: 0, cut: 0 };
  let was: { a: number; b: number } | null = null;
  const none: ReadonlySet<number> = new Set();
  let pixels = 1;

  /** The tail cuts a groove, and a rail that is held down hard leaves white behind it. */
  function track(frame: Frame): Cut[] {
    cuts.length = 0;
    const r = frame.rider;
    const [a, b] = r.rest;
    if (!was || r.pose.mode !== "ride" || Math.hypot(a - was.a, b - was.b) > 6) {
      was = r.pose.mode === "ride" ? { a, b } : null;
      return cuts;
    }
    const speed = r.pose.speed;
    const go = Math.min(1, speed / 7);
    const hard = Math.min(1, r.spray * 1.4);
    // From the tail, not from under the feet.
    const fl = Math.hypot(r.forward[0], r.forward[2]) || 1;
    const fx = r.forward[0] / fl;
    const fz = r.forward[2] / fl;
    const back = 0.85;
    tail.a0 = was.a - fx * back;
    tail.b0 = was.b - fz * back;
    tail.a1 = a - fx * back;
    tail.b1 = b - fz * back;
    tail.r = 0.2 + 0.1 * go + 0.18 * hard;
    tail.foam = Math.min(1, go * (0.34 + 0.12 * r.jet) + 0.62 * hard);
    tail.cut = 0.05 * go + 0.11 * hard;
    if (tail.foam > 0.02) cuts.push(tail);
    if (hard > 0.2) {
      const s = r.spraySide;
      rail.a0 = was.a - fz * s * 0.45;
      rail.b0 = was.b + fx * s * 0.45;
      rail.a1 = a - fz * s * 0.45;
      rail.b1 = b + fx * s * 0.45;
      rail.r = 0.22 + 0.3 * hard;
      rail.foam = 0.75 * hard;
      rail.cut = 0;
      cuts.push(rail);
    }
    was.a = a;
    was.b = b;
    return cuts;
  }

  /** Put him on the water and move what trails behind him. */
  function live(frame: Frame): void {
    const r = frame.rider;
    z.set(r.forward[0], r.forward[1], r.forward[2]);
    y.set(r.up[0], r.up[1], r.up[2]);
    x.crossVectors(y, z).normalize();
    y.crossVectors(z, x);
    surfer.group.position.set(r.pos[0], r.pos[1], r.pos[2]);
    surfer.group.quaternion.setFromRotationMatrix(m.makeBasis(x, y, z));
    surfer.update(frame.dt, r.pose, frame.time);
    creatures.update(frame.dt, frame);
    spray.update(frame);
  }

  /** The hour, the moment, and where one looks from. */
  function stand(frame: Frame): void {
    light = setHour(frame.day);
    const c = frame.camera;
    camera.position.set(c.pos[0], c.pos[1], c.pos[2]);
    camera.up.set(c.up[0], c.up[1], c.up[2]);
    camera.lookAt(c.pos[0] + c.forward[0], c.pos[1] + c.forward[1], c.pos[2] + c.forward[2]);
    if (camera.fov !== c.fov) {
      camera.fov = c.fov;
      camera.updateProjectionMatrix();
    }
    camera.updateMatrixWorld();
    air.uCam.value.copy(camera.position);
    air.uTime.value = frame.time;
    air.uUnder.value = c.under;
    su.setTime(frame.time);
  }

  const stage: Stage = {
    renderer,
    scene,
    camera,
    solids: island.solids,
    get light() {
      return light;
    },
    cues: creatures.cues,
    draw(frame, shot) {
      renderer.info.reset();
      stand(frame);
      const c = frame.camera;
      water.setKey(light.keyDir, light.key);

      const r = frame.rider;
      live(frame);

      // Radiance on a white card over pi, for three's lamps: it multiplies back by albedo over pi.
      const k = light.keyDir;
      key.position.set(r.pos[0] + k[0] * 7, r.pos[1] + 0.8 + k[1] * 7, r.pos[2] + k[2] * 7);
      key.target.position.set(r.pos[0], r.pos[1] + 0.8, r.pos[2]);
      key.color.setRGB(light.key[0], light.key[1], light.key[2]);
      key.intensity = Math.PI;
      dome.color.setRGB(light.sky[0], light.sky[1], light.sky[2]);
      dome.groundColor.setRGB(light.bounce[0], light.bounce[1], light.bounce[2]);
      dome.intensity = Math.PI;

      sky.update(light, frame.time, camera);
      island.update(camera, light, frame.time, frame.dt);
      if (glass && o.floatAt) glass.update(c.pos, light, frame.time, pixels, (i, out) => o.floatAt!(i, frame.time, out), o.found ?? none);
      water.update(renderer, frame, shot.eye, frame.dt > 0 ? track(frame) : []);

      post.render(scene, camera, {
        exposure: light.exposure,
        under: c.under,
        barrel: frame.wave.barrel,
        speed: Math.min(1, r.pose.speed / 28),
        veil: shot.veil,
        flash: shot.flash,
        time: frame.time,
        reducedMotion: o.calm(),
        still: shot.still,
      });
    },
    follow(frame) {
      live(frame);
      water.wake.update(renderer, frame.rider.rest[0], frame.rider.rest[1], frame.dt, track(frame));
    },
    burst: (kind, pos, size, dir) => spray.burst(kind, pos, size, dir),
    resize(w, h, dpr) {
      renderer.setPixelRatio(dpr);
      renderer.setSize(w, h, false);
      camera.aspect = w / Math.max(1, h);
      camera.updateProjectionMatrix();
      pixels = dpr;
      post.resize(w, h, dpr);
    },
    setQuality(q) {
      if (q === quality) return;
      quality = q;
      shadows();
      water.setQuality(q);
      sky.setQuality(q);
      island.setQuality(q);
      creatures.setQuality(q);
      spray.setQuality(q);
      post.setQuality(q);
    },
    cut() {
      was = null;
      water.wake.clear(renderer);
    },
    async warm(first) {
      stand(first);
      await post.warm(scene, camera);
      await sky.warm(light, first.time);
    },
    dispose() {
      for (const f of done.reverse()) {
        try {
          f();
        } catch {
          /* a half-made stage is still taken down */
        }
      }
      renderer.forceContextLoss();
    },
  };
  return stage;
}
