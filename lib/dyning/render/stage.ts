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
import { WALLS } from "../content/prints";
import type { Solid as Land } from "../land/solid";
import type { Assets, Rest } from "../load";
import { makeSeaUniforms } from "../sea/glsl";
import { makeWater, type Sea } from "../sea/sea";
import type { Ghost as Seen } from "../sim/life/track";
import type { Person } from "../sim/people";
import type { BoardId, Frame, Light, Look, Photos, QualityTier, V3 } from "../types";
import { createBoards, createGoldTrail, lampsOfHis, standBoard, type MakeBoard } from "./boards";
import { createCreatures, type CreatureCue } from "./creatures";
import { createErrandsView, type ErrandsSeen, type ErrandsView } from "./errands";
import type { Cut } from "./foam";
import { createGhost } from "./ghost";
import { createGlass } from "./glass";
import { buildIsland, type Island } from "./island";
import { createLand, type LandView } from "./land";
import { lampSet, setLamplight, underLamps } from "./lamps";
import { air, dress, setHour, settled } from "./light";
import { createMopedsView, type MopedsSeen, type MopedsView } from "./moped";
import { createNear, ringOf, type Near } from "./near";
import { seaTurns } from "./order";
import { createPeopleView, type PeopleView } from "./people";
import { handOver, picturesOf, unpack } from "./pictures";
import { closeModels } from "./planting";
import { createPost } from "./post";
import { createPrints } from "./prints";
import { SEABED_UNIFORMS } from "./seabed";
import { createShade, receives, type Shade } from "./shade";
import { createSky } from "./sky";
import { createSpray, type SprayBurst } from "./spray";
import { createSurfer } from "./surfer";
import { cutPicture, unpackSurfaces } from "./surfaces";
import { LAND, STONE, ZONE } from "./terrain";
import { createTokens, type CoinSeen } from "./tokens";
import { createWares, type Wares } from "./wares";
import { createWater } from "./water";

/** How far the board itself goes over on its rail, radians. */
const BANK = 0.5;

export type StageOptions = {
  canvas: HTMLCanvasElement;
  assets: Assets;
  sea: Sea;
  quality: QualityTier;
  /** The surfaces as a phone has use for them, however well it draws. */
  small?: boolean;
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
  /** The camera stands where he does: he is not drawn, 0..1. */
  fade?: number;
};

/** What lies and stands about that the rules put there. Each is drawn afresh only when it is another one. */
export type Things = {
  readonly coins: readonly CoinSeen[];
  readonly coinsTurn: number;
  /** His other boards, at home in the rack. */
  readonly racked: readonly { readonly id: BoardId; readonly p: V3; readonly yaw: number }[];
  /** His own best run, while he runs it again. */
  readonly ghost: Seen | null;
};

/** And what is not the rules' own: it has a life of its own, and the rules only invite it. */
export type Guests = {
  /** What people want carried. */
  readonly errands: ErrandsSeen | null;
  /** The mopeds of the island, the one he sits on as well. */
  readonly mopeds: MopedsSeen | null;
};

export type Stage = {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene: THREE.Scene;
  readonly camera: THREE.PerspectiveCamera;
  readonly solids: readonly Solid[];
  readonly light: Light;
  /** The animals one would hear, from the frame drawn last. */
  readonly cues: readonly CreatureCue[];
  /** What the last picture was made of: for benches. */
  readonly stats: { land: LandView["stats"]; island: Island["stats"]; shade: Shade["stats"] };
  draw(frame: Frame, shot: Shot): void;
  /** What is drawn besides the world, and who lives in it: told once, read every frame. */
  show(things: Things, people: readonly Person[], guests: Guests): void;
  /** The people who live here have come, and are drawn. */
  readonly peopled: boolean;
  /** What he has on, and which board is his now. Cheap when it is the same as before. */
  dressed(look: Look, board: BoardId): void;
  /** His photographs, for the walls. */
  hang(photos: Photos): void;
  /** The island one can stand on: for his feet, and for where the houses keep the grass off. */
  settle(land: Land): void;
  /** The second load (load.ts) goes here as it comes in. */
  readonly rest: Rest;
  /** Let what has a memory (the track, the spray, the body) live through a frame that is not drawn. */
  follow(frame: Frame): void;
  burst(kind: SprayBurst, pos: V3, size: number, dir?: V3): void;
  /** CSS pixels, and how many real ones to each. */
  resize(w: number, h: number, dpr: number): void;
  setQuality(q: QualityTier): void;
  /** The rider has been carried: his track does not follow him through the air. */
  cut(): void;
  /** Whether what stands round there is laid out as it is close up. */
  ready(at: V3): boolean;
  /** Get every shader and the first clouds ready before anybody looks. Give it the first frame, and draw that one next. */
  warm(first: Frame): Promise<void>;
  dispose(): void;
};

/** A turn of the event loop: long builds are cut in pieces, so the loading picture keeps moving. */
const breath = () => new Promise<void>((r) => setTimeout(r, 0));
/** The next frame, or soon, when there are none because nobody looks. */
const frame = () =>
  new Promise<void>((r) => {
    requestAnimationFrame(() => r());
    setTimeout(r, 80);
  });

/** In the other order than it was made in, and however far that came. */
const takeDown = (done: (() => void)[]): void => {
  for (const f of done.splice(0).reverse()) {
    try {
      f();
    } catch {
      /* the rest still has to go */
    }
  }
};

/** What was made before it failed is given back: whoever tries again needs the room. */
export async function createStage(o: StageOptions, onStep: (k: number) => void = () => {}): Promise<Stage> {
  const done: (() => void)[] = [];
  try {
    return await build(o, done, onStep);
  } catch (e) {
    takeDown(done);
    throw e;
  }
}

async function build(o: StageOptions, done: (() => void)[], onStep: (k: number) => void): Promise<Stage> {
  // `assets` is only for making things. What is named inside a function further down is held for as long as there is a stage,
  // and the files as they came are megabytes that nobody looks at again: so take what is needed out of it here.
  const { canvas, assets, sea, calm, floatAt, found, small } = o;
  const { world, moves, land: ashore } = assets;
  let quality = o.quality;
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, stencil: false, powerPreference: "high-performance" });
  done.push(() => renderer.forceContextLoss(), () => renderer.dispose());
  // Three counts what a program reads against what one half of it may read, sixteen pictures on most cards. The ground reads
  // sixteen below and one above (the light of the lamps): that is allowed and is drawn, and three would complain in every frame.
  const gl = renderer.getContext();
  renderer.capabilities.maxTextures = Math.max(renderer.capabilities.maxTextures, gl.getParameter(gl.MAX_COMBINED_TEXTURE_IMAGE_UNITS) as number);
  renderer.toneMapping = THREE.NoToneMapping;
  renderer.info.autoReset = false;
  // Three asks the card about every program it uses for the first time, four questions each, and waits for the answers in
  // the middle of a frame. Whoever writes a shader wants to hear them, whoever plays does not.
  renderer.debug.checkShaderErrors = process.env.NODE_ENV !== "production";
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;

  const scene = new THREE.Scene();
  scene.matrixWorldAutoUpdate = true;
  const camera = new THREE.PerspectiveCamera(60, 1, 0.2, 9000);
  const key = new THREE.DirectionalLight(0xffffff, 1);
  const dome = new THREE.HemisphereLight(0xffffff, 0xffffff, 1);
  scene.add(key, key.target, dome);

  let light = setHour(0.7);
  const su = makeSeaUniforms(world);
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

  const island = await buildIsland({ world, flora: assets.flora, places: assets.places, quality }, breath);
  done.push(island.dispose);
  scene.add(island.group);
  const { uFieldB, uFieldG, uPlunge, uSpill, uPlungeSlope, uSpillSlope } = su.uniforms;
  for (const { value } of [uFieldB, uFieldG, uPlunge, uSpill, uPlungeSlope, uSpillSlope, LAND.uGround, ZONE.uZone, STONE.uRock, SEABED_UNIFORMS.uBedMap]) if (value) handOver(value);
  onStep(0.65);
  await breath();

  const cut = assets.cut ? cutPicture(assets.cut, quality, renderer) : null;
  const land = createLand({ far: assets.far, lamps: ashore.lamps, cut }, null, quality);
  done.push(land.dispose, () => cut?.dispose());
  scene.add(land.group);
  await breath();

  /**
   * The game's air on everything stock, the lamps nearest to him, and the shadows of the houses. Once each: a board's are
   * dressed when it is made. `lamps` false: it knows better which lamps it hangs under.
   */
  const worn = new Set<THREE.Material>();
  const attire = (root: THREE.Object3D, lamps = true): void =>
    root.traverse((m) => {
      const mesh = m as THREE.Mesh;
      if (!mesh.isMesh) return;
      mesh.castShadow = mesh.receiveShadow = true;
      for (const mat of Array.isArray(mesh.material) ? mesh.material : [mesh.material]) {
        if (worn.has(mat) || (mat as THREE.RawShaderMaterial).isRawShaderMaterial) continue;
        worn.add(mat);
        if (!mat.userData.dressed) {
          dress(mat);
          if (lamps) underLamps(mat);
        }
        receives(mat);
      }
    });

  // Three's own shadow map is his alone: he throws it on himself and his board, and on nothing else. The water draws his
  // shadow itself (uBody in water.ts), and on land shade.ts sees to it.
  const boards = createBoards(assets.board);
  done.push(boards.dispose);
  // First, for his file is taken apart when he is made of it.
  const ghost = createGhost(assets.man, moves);
  done.push(ghost.dispose);
  scene.add(ghost.group);
  // His own board is where he has left it, and lit by the lamps there.
  const overHis = lampsOfHis(land.lampsNear);
  const his = { ...boards, make: (id: BoardId, how?: MakeBoard) => boards.make(id, { ...how, lamps: overHis.lamps }) };
  const surfer = createSurfer({ man: assets.man, boards: his, moves }, { reducedMotion: calm, bank: BANK });
  done.push(surfer.dispose);
  /** He is where he moves, not where he was modelled: he is never left out by the box he was modelled in. */
  const outfit = (): void => {
    attire(surfer.group);
    surfer.group.traverse((m) => {
      m.frustumCulled = false;
    });
  };
  outfit();
  scene.add(surfer.group);
  await breath();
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
  const takeTurns = seaTurns(water.mesh, creatures.laid);

  const spray = createSpray(sea, quality);
  done.push(spray.dispose);
  scene.add(spray.group);

  const glass = floatAt ? createGlass(assets.places.scene, FLOATS.length) : null;
  if (glass) {
    done.push(glass.dispose);
    scene.add(glass.group);
  }
  const gold = createGoldTrail();
  done.push(gold.dispose);
  scene.add(gold.object);
  const prints = createPrints(WALLS, land.lampsNear);
  done.push(prints.dispose);
  scene.add(prints.group);
  const tokens = createTokens(land.lampAt);
  done.push(tokens.dispose);
  scene.add(tokens.group);

  // The boards in the shop lean where the shop's builder has said, and his own stand at home: each under the lamps of its place,
  // which he sees from the square and from the beach before he stands under them himself.
  const shop = new THREE.Group();
  shop.name = "the shop's boards";
  const inShop = lampSet();
  const atHome = lampSet();
  const mid = new THREE.Vector3();
  for (const spot of ashore.spots) {
    if (spot.k !== "board" || !spot.note) continue;
    const b = boards.make(spot.note as BoardId, { lamps: inShop });
    standBoard(b, spot.p, spot.yaw);
    shop.add(b);
    mid.x += spot.p[0];
    mid.z += spot.p[2];
  }
  if (shop.children.length > 0) mid.divideScalar(shop.children.length);
  const lightShop = (): void => land.lampsNear([mid.x, (ashore.spots.find((s) => s.k === "board")?.p[1] ?? 0) + 1.4, mid.z], inShop);
  lightShop();
  attire(shop);
  scene.add(shop);
  const home = new THREE.Group();
  home.name = "his other boards";
  scene.add(home);

  const shade = createShade(renderer, quality);
  done.push(shade.dispose);
  shade.cast(land.group);
  shade.cast(island.plants.group);
  shade.cast(shop);
  shade.cast(surfer.group, true);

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
  const cuts: Cut[] = [];
  const tail: Cut = { a0: 0, b0: 0, a1: 0, b1: 0, r: 0.3, foam: 0, cut: 0 };
  const rail: Cut = { a0: 0, b0: 0, a1: 0, b1: 0, r: 0.3, foam: 0, cut: 0 };
  let was: { a: number; b: number } | null = null;
  const none: ReadonlySet<number> = new Set();
  let pixels = 1;
  let wears: Look | null = null;
  let rides: BoardId | null = null;
  const lamp: V3 = [0, 0, 0];
  /** Where he is in the picture. */
  const him = new THREE.Vector3();
  const lit: V3 = [0, 0, 0];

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

  /** What lies on the ground and is only seen by somebody who stands there: comes with the second load. */
  let near: Near | null = null;
  let things: Things | null = null;
  let over = false;
  const gone = new AbortController();
  done.push(() => {
    over = true;
    gone.abort();
  });
  /**
   * What comes in while somebody plays is not shown before the card is ready for it: a program that is made in the middle of
   * a frame holds that frame up, on a phone for a fifth of a second, and so do ten pictures at once. So the pictures go up one
   * a frame, and the programs are made beside the game. `seen`: everything whose stuffs will be seen, in the scene or not;
   * `file`: where there are pictures and nothing else that is wanted. Says whether there still is a stage to put it on.
   */
  async function rehearse(seen: readonly THREE.Object3D[], file?: THREE.Object3D): Promise<boolean> {
    const pictures = new Set([...seen, ...(file ? [file] : [])].flatMap((r) => [...picturesOf(r)]));
    await unpack(pictures);
    for (const t of pictures) {
      if (over) return false;
      renderer.initTexture(t);
      await frame();
    }
    if (over) return false;
    await settled(renderer, seen.flatMap((r) => [...post.prepare(r, scene, camera), ...shade.prepare(r)]));
    return !over;
  }
  /** What a look is made of: the names its parts have in the files. */
  const partsOf = (look: Look | null): (string | null)[] => (look ? [look.top, look.legs, look.feet, look.head, look.eyes, look.hair, `hair_${look.hair}`] : []);
  /** The pictures of these parts of the wardrobe. */
  const picturesFor = (parts: readonly (string | null)[], from: THREE.Object3D): Set<THREE.Texture> => {
    const all = new Set<THREE.Texture>();
    from.traverse((o) => {
      if (parts.includes(o.name)) for (const t of picturesOf(o)) all.add(t);
    });
    return all;
  };
  /** Whoever lives here comes with the second load as well. */
  let folk: PeopleView | null = null;
  let people: readonly Person[] = [];
  /** And so does what they want carried, and what they drive. */
  let wanted: ErrandsView | null = null;
  /** Who one of them is drawn from: the boy who runs the routes beside him. */
  let islanders: Parameters<typeof createErrandsView>[2] = null;
  let driven: MopedsView | null = null;
  /** And what else the shop sells: that is his own wardrobe, once more. */
  let wares: Wares | null = null;
  let guests: Guests = { errands: null, mopeds: null };
  let racked: Things["racked"] | null = null;
  /** Boards that have come home, or been taken out. */
  function rack(): void {
    if (!things || things.racked === racked) return;
    racked = things.racked;
    home.clear();
    if (racked.length > 0) land.lampsNear([racked[0].p[0], racked[0].p[1] + 1.4, racked[0].p[2]], atHome);
    for (const { id, p, yaw } of racked) {
      const b = boards.make(id, { lamps: atHome });
      standBoard(b, p, yaw);
      home.add(b);
    }
    attire(home);
  }

  /** Put him where he is and move what trails behind him. */
  function live(frame: Frame): void {
    surfer.update(frame.dt, frame);
    creatures.update(frame.dt, frame);
    spray.update(frame);
    gold.update(frame);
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
    stats: { land: land.stats, island: island.stats, shade: shade.stats },
    draw(frame, shot) {
      renderer.info.reset();
      stand(frame);
      const c = frame.camera;
      water.setKey(light.keyDir, light.key);

      const r = frame.rider;
      live(frame);
      if (folk) {
        folk.calm = calm();
        folk.update(frame.dt, people, camera);
      }
      if (wanted) {
        wanted.calm = calm();
        wanted.update(frame.dt, guests.errands, frame, c.pos);
      }
      driven?.update(frame.dt, guests.mopeds, frame.events, c.pos, light.night);

      // Radiance on a white card over pi, for three's lamps: it multiplies back by albedo over pi.
      const k = light.keyDir;
      const at = frame.mode === "foot" ? frame.man.pos : r.pos;
      key.position.set(at[0] + k[0] * 7, at[1] + 0.8 + k[1] * 7, at[2] + k[2] * 7);
      key.target.position.set(at[0], at[1] + 0.8, at[2]);
      key.color.setRGB(light.key[0], light.key[1], light.key[2]);
      key.intensity = Math.PI;
      // The sky and the ground, and nothing of the lamps: it falls on everything in the picture, and those light what is near them (lamps.ts).
      dome.color.setRGB(light.sky[0], light.sky[1], light.sky[2]);
      dome.groundColor.setRGB(light.bounce[0], light.bounce[1], light.bounce[2]);
      dome.intensity = Math.PI;

      sky.update(light, frame.time, camera);
      land.update(c.pos, light, frame.dt);
      lamp[0] = at[0];
      lamp[1] = at[1] + 1.4;
      lamp[2] = at[2];
      land.lampsNear(lamp);
      overHis.follow(frame);
      land.lampAt(lamp, lit);
      island.update(camera, light, frame.time, frame.dt, land.stats.triangles);
      near?.update(camera, frame.mode === "foot" ? frame.man.pos : null, frame.dt);
      if (things) tokens.coins(things.coins, things.coinsTurn);
      tokens.update(c.pos, light, frame.time, frame.dt, pixels);
      ghost.update(frame.dt, things?.ghost ?? null, frame, light);
      prints.update(c.pos);
      rack();
      shop.visible = Math.hypot(mid.x - c.pos[0], mid.z - c.pos[2]) < 160;
      wares?.update(c.pos, lit);
      const inside = (shot.fade ?? 0) >= 0.5;
      surfer.hide(inside);
      wanted?.hide(inside);
      shade.update(light, at);
      if (glass && floatAt) glass.update(c.pos, light, frame.time, pixels, (i, out) => floatAt(i, frame.time, out), found ?? none);
      water.update(renderer, frame, shot.eye, frame.dt > 0 ? track(frame) : []);
      takeTurns(frame);

      him.set(at[0], at[1] + 0.9, at[2]).project(camera);
      post.render(scene, camera, {
        exposure: light.exposure,
        under: c.under,
        barrel: frame.wave.barrel,
        speed: Math.min(1, r.pose.speed / 28),
        veil: shot.veil,
        flash: shot.flash,
        time: frame.time,
        reducedMotion: calm(),
        him: him.z < 1 ? [him.x * 0.5 + 0.5, him.y * 0.5 + 0.5] : null,
        still: shot.still,
      });
    },
    show(t, who, more) {
      things = t;
      people = who;
      guests = more;
    },
    get peopled() {
      return folk !== null;
    },
    dressed(look, board) {
      if (look !== wears) {
        wears = look;
        const put = (): void => {
          if (over || wears !== look) return;
          surfer.wear(look);
          wanted?.wear(look);
          // And whatever is seen of him that goes by another name.
          void unpack(picturesOf(surfer.group, false));
        };
        // The first time he puts something on its pictures are still packed: he has it on a moment later.
        const wait = unpack(picturesFor(partsOf(look), surfer.group));
        if (wait) void wait.then(put);
        else put();
      }
      if (board !== rides) {
        rides = board;
        surfer.setBoard(board);
      }
    },
    hang: prints.hang,
    settle(solid) {
      surfer.setGround(solid);
      ghost.setGround(solid);
      // From now on a wall keeps the light of a lamp off whoever is behind it.
      land.lampsBehind(solid);
      lightShop();
      prints.light();
      racked = null;
      // The trees that were there before the houses, and then the ones that are left when somebody has cleared the ground.
      solid.trunks(island.plants.trunks);
      island.plants.setLand(ashore, () => {
        solid.trunks(island.plants.trunks);
        shade.stale();
      });
      // The ground waits by itself until the plants are done: their trunks throw shade on it.
      island.ground.setLand(ashore);
    },
    rest: {
      lamplight(map) {
        done.push(setLamplight(map));
        land.lampsLet(map.out);
      },
      things: (file) => land.things(file),
      district: (name, file) => land.near(name, file),
      async surfaces(file) {
        const s = await unpackSurfaces(file, small ? "low" : quality, gone.signal, renderer);
        done.push(s.dispose);
        land.setSurfaces(s);
        island.ground.setSurfaces(s);
      },
      async wear(gltf) {
        const fine = quality !== "low" && !small;
        // The shop first: his wardrobe takes the file apart.
        wares = createWares(gltf.scene, ashore.spots, fine, async (group) => {
          attire(group, false);
          if (!(await rehearse([group]))) return;
          shade.cast(group);
          scene.add(group);
        }, land.lampAt);
        done.push(wares.dispose);
        await unpack(picturesFor(fine ? [...partsOf(wears), "skin_fine"] : partsOf(wears), gltf.scene));
        if (over) return;
        surfer.more(gltf, fine);
        outfit();
        shade.stale();
        // The rest of it hangs in the wardrobe: the programs it needs are made while nobody waits for them.
        post.prepare(surfer.group, scene, camera);
        shade.prepare(surfer.group);
      },
      async mopeds(gltf) {
        const made = createMopedsView(gltf, land.lampAt);
        done.push(made.dispose);
        if (!(await rehearse([made.group]))) return;
        shade.cast(made.group, true);
        scene.add(made.group);
        driven = made;
      },
      async people(gltf) {
        // The boards of those who wait out there are made when somebody sits down on one: then as everything else here is.
        const planks = {
          make: (id: BoardId, how?: { wet?: "dry" | "wet" }): THREE.Object3D => {
            const b = boards.make(id, how);
            attire(b);
            return b;
          },
          deck: boards.deck,
        };
        const made = createPeopleView({ people: gltf, moves, quality, lamps: land.lampAt, boards: planks });
        done.push(made.dispose);
        // Nobody stands in his group before he is near enough to be seen: what they are made of is in the file.
        if (!(await rehearse([made.group, gltf.scene]))) return;
        made.setQuality(quality);
        shade.cast(made.group, true);
        scene.add(made.group);
        islanders = { people: gltf, moves };
        // They may come after what they want carried.
        wanted?.meet(islanders);
        folk = made;
      },
      async errands(gltf) {
        const made = createErrandsView(gltf, surfer.body, islanders, land);
        done.push(made.dispose);
        if (!(await rehearse([made.group]))) return;
        if (wears) made.wear(wears);
        shade.cast(made.group, true);
        scene.add(made.group);
        wanted = made;
      },
      async board(id, gltf) {
        const pictures = picturesOf(gltf.scene);
        await unpack(pictures);
        if (over) return;
        // First to the boards, who say how finely they are looked at from aslant, and then to the card.
        boards.add(id, gltf);
        shade.stale();
        for (const t of pictures) {
          if (over) return;
          renderer.initTexture(t);
          await frame();
        }
      },
      async litter({ scene: close }) {
        const models = closeModels(close);
        const made = createNear(world, close, quality, models);
        done.push(made.dispose);
        if (!(await rehearse([made.group], close))) return;
        made.setQuality(quality);
        island.plants.setNear(models, ringOf(quality));
        scene.add(made.group);
        near = made;
      },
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
      land.setQuality(q);
      shade.setQuality(q);
      near?.setQuality(q);
      folk?.setQuality(q);
      spray.setQuality(q);
      post.setQuality(q);
    },
    cut() {
      was = null;
      water.wake.clear(renderer);
      land.cut();
    },
    ready: (at) => land.ready(at) && (wares?.ready(at) ?? true),
    async warm(first) {
      stand(first);
      const deep = shade.prepare(scene);
      await post.warm(scene, camera);
      await settled(renderer, deep);
      await sky.warm(light, first.time);
    },
    dispose() {
      takeDown(done);
    },
  };
  return stage;
}
