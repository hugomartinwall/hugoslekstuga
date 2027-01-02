/**
 * The house, alive on a canvas.
 *
 * `createHouse(canvas, options)` loads the modules, builds the scene and runs
 * it until `destroy()`. The page only ever says where to look (`view`), what
 * is being pointed at (`wake`) and where to go (`enter`); everything else,
 * from the lamps to the camera's weight, lives in here.
 */

import * as THREE from "three";
import { bakedMaterial, blackCubeTexture, blackTexture, roomUniforms, type RoomUniforms, type SharedUniforms } from "./baked";
import { createBubbles } from "./bubbles";
import { between, cut, dwell, eye, frame, NO_PADS, POSE_KEYS, resist, type Pads, type Pose, type Still } from "./camera";
import { createSpill, glassMaterial, glowMaterial, lookUniforms, screenMaterial } from "./clear";
import { createLoader, type LoadedModel, type ModelInfo } from "./assets";
import { createClocks, type Clocks } from "./clocks";
import { createGovernor } from "./govern";
import { leafMaterial } from "./leaf";
import { createMeadow, type Meadow } from "./meadow";
import { clamp, gust, mix, smooth, Spring } from "./motion";
import { createParticles, DRIP } from "./particles";
import { createPost } from "./post";
import { createRider } from "./rider";
import { createScreens } from "./screens";
import { createSky } from "./sky";
import type { Ears } from "./sound";
import type { Knock } from "./touches";
import { createToys, type Hooks, type Toy, type Toys } from "./toys";
import { createWave, type Wave } from "./wave";
import { ASIDE, INSIDES, OPENINGS, SPOUT, STOPS, TUBE, type RoomName, type StopName } from "../places";

export type Thing =
  | { kind: "room"; name: RoomName }
  | { kind: "exhibit"; name: string }
  /** Something small that does something when it is pressed. */
  | { kind: "toy"; name: string; room: string }
  /** Something small in the ground that has a name. */
  | { kind: "find"; name: string };

export type HouseOptions = {
  /** Where the assets are served from. */
  base: string;
  stamps?: Record<string, string>;
  models: Record<string, ModelInfo>;
  /** A phone, or a machine that asks to be spared. */
  light: boolean;
  /** The visitor asked for less motion: the house holds still. */
  reduced: boolean;
  /** Give up where there is no graphics card, or far too little of one: the
   *  still picture is better than one picture a second. (Off in development:
   *  the photographer draws without a card, and has all the time in the world.) */
  strict: boolean;
  start: StopName;
  /** It was here a moment ago: the lamps are lit, and nobody has to arrive. */
  again?: boolean;
  games: readonly string[];
  /** The still picture that is shown now, and where the window cuts it. */
  still?: () => (Still & { at: [number, number] }) | null;
  onProgress?: (done: number) => void;
  /** The first real picture is on the canvas. */
  onReady?: () => void;
  /** Somebody went on to a page whose rooms have not come yet: the still
   *  picture has them. `onReady` again when they are here. Not `coming`: one
   *  of them never came, and only another house will ask for it again. */
  onWait?: (coming: boolean) => void;
  /** There will be no picture, or no more of them. `taken`: the browser took
   *  the graphics card away, and another house may well get it back. */
  onLost?: (taken: boolean) => void;
  onPoint?: (thing: Thing | null) => void;
  onPick?: (thing: Thing) => void;
  onFrame?: () => void;
  /** Something was touched: what, which note, how hard, where (-1..1). */
  onKnock?: (what: Knock, pitch: number, force: number, side: number) => void;
  /** Somebody pressed the radio in the workshop. */
  onRadio?: () => void;
};

const RAD = Math.PI / 180;
/** How much quicker a flight begins than it ends (a logarithm). */
const HASTE = 2.1;
/** How much closer the camera comes to an exhibit the list is at (a logarithm). */
const STEP_UP = Math.log(0.66);
/** How far up the name goes, metres. */
const NAME_UP = 15;
/** The top of the roof, with a little air over it. */
const RIDGE = 11.45;
/** How far the lamps are on when the first picture comes. The poster under it
 *  is a photograph of the same moment (scripts/house/poster.mjs). */
const ASLEEP = 0.16;
/** What has to be there for the first picture. The attic and the cellar have no
 *  doors: without them one looks straight through the house. A room with doors
 *  can come later, behind them. */
const OUTSIDE = ["shell", "leaves", "land", "yard", "meadow", "attic", "cellar"] as const;
const FIRST: Record<StopName, readonly string[]> = {
  house: [...OUTSIDE, "letters", "critters"],
  surf: [...OUTSIDE, "surf"],
  workshop: [...OUTSIDE, "workshop"],
  attic: [...OUTSIDE, "letters", "critters"], // (a butterfly sits on the name)
  cellar: OUTSIDE,
  about: [...OUTSIDE, "workshop"],
  hall: ["shell", "leaves", "land", "yard", "meadow", "cellar"],
};
/** What stands in the garden: lit from the same sky, mirroring the same sky. */
const GARDEN = ["shell", "leaves", "land", "yard", "meadow", "critters", "letters"] as const;
/** What a module needs to know about the room it is. */
const LAMPS: Record<string, { rest: number; full: number; tint?: [number, number, number]; aux: [number, number, number]; auxGain: number }> = {
  surf: { rest: 0.78, full: 1.12, aux: [0.16, 0.82, 0.74], auxGain: 0.9 },
  workshop: { rest: 0.72, full: 1.12, tint: [0.88, 1.03, 1.5], aux: [1.0, 0.5, 0.2], auxGain: 1.0 },
  attic: { rest: 0.66, full: 1.1, aux: [1.0, 0.7, 0.4], auxGain: 0.9 },
  cellar: { rest: 1.45, full: 1.95, aux: [1.0, 0.72, 0.42], auxGain: 2.1 },
  shell: { rest: 0.85, full: 1.0, aux: [0.16, 0.82, 0.74], auxGain: 1 },
  letters: { rest: 4.2, full: 4.6, aux: [1, 1, 1], auxGain: 0 },
  leaves: { rest: 0.85, full: 1.0, aux: [0.16, 0.82, 0.74], auxGain: 1 },
  land: { rest: 0.85, full: 1.0, aux: [0.2, 0.8, 0.74], auxGain: 1 },
  yard: { rest: 0.85, full: 1.0, aux: [1, 0.72, 0.42], auxGain: 1 },
  meadow: { rest: 0.85, full: 1.0, aux: [0, 0, 0], auxGain: 0 },
  critters: { rest: 0.85, full: 1.0, aux: [0, 0, 0], auxGain: 0 },
};

export type HouseHandle = ReturnType<typeof createHouse>;

export function createHouse(canvas: HTMLCanvasElement, opts: HouseOptions) {
  const { light, reduced } = opts;
  let dead = false;
  let raf = 0;
  const cleanups: (() => void)[] = [];

  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, alpha: false, powerPreference: "high-performance", stencil: false, depth: false, failIfMajorPerformanceCaveat: opts.strict });
  // The picture is kept in half floats all the way to the screen. A card that
  // cannot draw into those would show a black one and never say why: then the
  // still picture is better. And some take fewer samples of them than of bytes.
  if (!renderer.extensions.has("EXT_color_buffer_float") && !renderer.extensions.has("EXT_color_buffer_half_float")) {
    renderer.dispose();
    renderer.forceContextLoss();
    throw new Error("this graphics card does not draw in half floats");
  }
  const gl = renderer.getContext() as WebGL2RenderingContext;
  const samples = Math.min(4, (gl.getInternalformatParameter(gl.RENDERBUFFER, gl.RGBA16F, gl.SAMPLES) as Int32Array | null)?.[0] ?? 0);
  // asking whether a shader is at fault makes the graphics card stop and answer
  renderer.debug.checkShaderErrors = !opts.strict;
  renderer.autoClear = false;
  renderer.outputColorSpace = THREE.LinearSRGBColorSpace;
  renderer.info.autoReset = false;

  // ------------------------------------------------------------- light
  const shared: SharedUniforms = {
    uTime: { value: 0 },
    uSkyLight: { value: new THREE.Color(0.72, 0.86, 1.1) },
    uKeyLight: { value: new THREE.Color(14.2, 8.8, 4.0) },
    // the sun is low, behind the garden and to the right: SUN in scripts/house/kit.py, turned round
    uKeyDir: { value: new THREE.Vector3(0.72, 0.29, -0.62).normalize() },
    uGarden: { value: blackTexture() },
    uGardenGain: { value: 1.5 },
    uAir: { value: null },
    uAirFrom: { value: new THREE.Vector3() },
    uAirSpan: { value: new THREE.Vector3(1, 1, 1) },
    uTorch: { value: new THREE.Vector4(0, 0, 0, 0) },
    uTorchColor: { value: new THREE.Color(1, 0.66, 0.36) },
    uFoam: { value: null },
    uSea: { value: new THREE.Vector4(3.37, 1, 0, 1) },
  };
  const rooms: Record<string, RoomUniforms> = {};
  const roomOf = (name: string): RoomUniforms => {
    if (name === "rider") return roomOf("surf");
    let r = rooms[name];
    if (!r) {
      r = rooms[name] = roomUniforms();
      const inside = INSIDES[name as RoomName];
      if (inside) {
        r.uBoxMin.value.fromArray(inside.min);
        r.uBoxMax.value.fromArray(inside.max);
        r.uBoxAt.value.fromArray(inside.at);
      }
      const l = LAMPS[name];
      if (l) {
        r.uAuxColor.value.setRGB(...l.aux);
        r.uAuxGain.value = l.auxGain;
        if (l.tint) r.uLampTint.value.setRGB(...l.tint);
      }
    }
    return r;
  };
  const look = lookUniforms();

  // ------------------------------------------------------------- scene
  const world = new THREE.Scene();
  // what one sees through, drawn over a copy of the world: the glass first, then
  // the water, then the smoke and the bubbles. One scene, because every
  // render() copies the whole picture out of its many samples.
  const clearThings = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(22, 1, 0.6, 160);
  camera.matrixAutoUpdate = false;
  const sky = createSky(shared);
  world.add(sky.mesh);

  const post = createPost(renderer, { lens: !light, levels: light ? 4 : 6, samples });
  const loader = createLoader({
    base: opts.base,
    stamps: opts.stamps,
    small: light,
    anisotropy: Math.min(renderer.capabilities.getMaxAnisotropy(), light ? 2 : 8),
    onStep: (d, n) => opts.onProgress?.(n ? d / n : 0),
  });
  const screens = createScreens(opts.games);

  const models = new Map<string, LoadedModel>();
  const bounds = new Map<string, THREE.Box3>();
  const clones: { from: THREE.Object3D; to: THREE.Object3D }[] = [];
  let wave: Wave | null = null;
  let meadow: Meadow | null = null;
  let clocks: Clocks | null = null;
  const bubbles = createBubbles(shared, !light);
  clearThings.add(bubbles.group);
  let particles: ReturnType<typeof createParticles> | null = null;
  const from = new THREE.Vector3();
  const blown = new THREE.Vector3();
  const knock = (what: Knock, pitch: number, force: number, at: THREE.Vector3) => {
    if (opts.onKnock) opts.onKnock(what, pitch, force, clamp(from.copy(at).applyMatrix4(camera.matrixWorldInverse).applyMatrix4(camera.projectionMatrix).x, -1, 1));
  };
  const hooks: Hooks = {
    knock,
    puff(at, size) {
      particles?.puff(at, size, ran);
    },
    glint(at) {
      particles?.glint(at, ran);
    },
    radio: () => opts.onRadio?.(),
    bubbles(at, n) {
      const way = opts.models.shell?.anchors.wand?.toward as number[] | undefined;
      bubbles.blow(at, n, way && blown.fromArray(way));
    },
    blow: (n) => clocks?.blow(n) ?? false,
  };
  let toys: Toys = createToys(models, hooks);
  let rider: ReturnType<typeof createRider> = null;
  const boxes: { slug: string; box: THREE.Box3 }[] = [];

  /** Gives a room its materials. What comes back is its glass, for the other scene. */
  function dress(m: LoadedModel): THREE.Group {
    const name = m.info.name;
    const room = roomOf(name);
    const lamp = m.info.anchors.lamp?.at ?? m.info.anchors.lantern?.at ?? m.info.anchors.tent?.at;
    const outdoors = (GARDEN as readonly string[]).includes(name);
    if (lamp) room.uLampPos.value.fromArray(lamp);
    const common = { shared, room, look };
    const clear: THREE.Mesh[] = [];
    m.root.updateMatrixWorld(true);
    const made = new Map<string, THREE.Material>();
    m.root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh) return;
      const key = (mesh.material as THREE.Material).name;
      const spec = m.info.materials[key] ?? { color: [0.6, 0.6, 0.6] };
      const baked = mesh.geometry.getAttribute("uv1") !== undefined;
      if (!mesh.geometry.getAttribute("color")) {
        const n = mesh.geometry.getAttribute("position").count;
        mesh.geometry.setAttribute("color", new THREE.BufferAttribute(new Uint8Array(n * 4).fill(255), 4, true));
      }
      let owner: THREE.Object3D | null = mesh;
      while (owner && !owner.name.startsWith("screen:")) owner = owner.parent;
      if (owner) {
        mesh.material = screenMaterial(common, screens.texture, screens.row(owner.name.slice(7)));
        return;
      }
      if (spec.kind === "glass") {
        mesh.material = glassMaterial(common, spec, outdoors);
        clear.push(mesh);
        return;
      }
      if (key === "sea_glow") {
        mesh.material = glowMaterial(common, spec);
        return;
      }
      if (spec.kind === "leaf") {
        let leaf = made.get(key);
        if (!leaf) made.set(key, (leaf = leafMaterial(key, spec, room, shared, name === "critters")));
        mesh.material = leaf;
        return;
      }
      const id = `${key}/${baked}`;
      let mat = made.get(id);
      if (!mat) {
        mat = bakedMaterial({ spec, name: key, surfaces: loader.surfaces, maps: baked ? m.maps : null, room, shared, sea: name === "surf", hung: name === "letters", outdoors });
        made.set(id, mat);
      }
      mesh.material = mat;
    });
    // glass is drawn after the solid world: it moves to its own scene and
    // follows the part it belongs to
    const panes = new THREE.Group();
    for (const mesh of clear) {
      const holder = mesh.parent as THREE.Object3D;
      const twin = new THREE.Group();
      twin.matrixAutoUpdate = false;
      twin.add(mesh);
      panes.add(twin);
      clones.push({ from: holder, to: twin });
    }
    return panes;
  }

  /** The meadow is planted, not dressed. What one sees through in it are its dandelion clocks. */
  function grow(m: LoadedModel, numbers: ArrayBuffer): THREE.Group {
    const room = roomOf("meadow");
    const lantern = opts.models.land?.anchors.lantern?.at;
    if (lantern) room.uLampPos.value.fromArray(lantern);
    meadow = createMeadow(m, numbers, shared, room, light);
    m.root = meadow.group;
    shared.uAir.value = meadow.air.texture;
    shared.uAirFrom.value.copy(meadow.air.from);
    shared.uAirSpan.value.copy(meadow.air.span);
    clocks = createClocks(m.info.anchors, shared, meadow.uniforms, !light);
    return clocks.group;
  }

  /**
   * The name hangs where there is room for it: beside the house in a wide
   * window, above it in a tall one.
   */
  let homePads: Pads = NO_PADS;
  const hung = { s: 1, x: 0, y: 0, z: 0 };
  // in the still picture it hung where there was room in that one: it goes from there
  const hungThere = { ...hung };
  const slide = new Spring(0, 0.34, 1);
  // and is hoisted out of the picture when the page goes on to a room
  const hoist = new Spring(opts.start === "house" ? 0 : 1, 0.5, 0.86);
  function findSpot(aspect: number, high: number, pads: Pads, out: typeof hung): void {
    const a = models.get("letters")?.info.anchors.block;
    if (!a) return;
    const [w, h] = a.size as number[];
    const p = frame(STOPS.house, aspect, pads);
    const tall = aspect < 1;
    // beside the house it hangs in front of the grass, so a little nearer than the middle of the picture
    const z = tall ? 1.2 : 2.7;
    const H = 2 * (Math.exp(p.far) - (z - p.z)) * Math.tan((p.fov * RAD) / 2);
    const W = H * aspect;
    const left = p.x - (p.sx * W) / 2 - W / 2;
    const topY = p.y + Math.tan(p.el * RAD) * (z - p.z) - (p.sy * H) / 2 + H / 2;
    const head = topY - H * (tall ? Math.max(0.075, 62 / high) : 0.08); // under the row of links, which is as high in a low window
    // in a tall window it hangs over the house, and stops short of the ridge
    const s = tall ? Math.min((W * 0.8) / w, Math.max(head - RIDGE, 2) / h) : Math.min((W * 0.322) / w, (H * 0.335) / h);
    const x = tall ? left + W / 2 : left + W * 0.06 + (w * s) / 2;
    const y = head - (h * s) / 2;
    Object.assign(out, { s, x: x - a.at[0] * s, y: y - a.at[1] * s, z });
  }
  function hangName(): void {
    const a = models.get("letters")?.info.anchors.block;
    if (!a) return;
    if (want.a === "house") homePads = want.pa;
    findSpot(width / height, height, homePads, hung);
    const [w, h] = (a.size as number[]).map((v) => v * hung.s);
    const x = hung.x + a.at[0] * hung.s;
    const y = hung.y + a.at[1] * hung.s;
    bounds.set("letters", new THREE.Box3(new THREE.Vector3(x - w, y - h, -3), new THREE.Vector3(x + w, y + 14, 5)));
  }

  // --------------------------------------------------- what rooms mirror
  const cubes: THREE.WebGLCubeRenderTarget[] = [];
  function capture(name: string, at: THREE.Vector3, seen: (root: string) => boolean, withSky: boolean): void {
    const room = roomOf(name);
    const rt = new THREE.WebGLCubeRenderTarget(light ? 96 : 192, { type: THREE.HalfFloatType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    const cc = new THREE.CubeCamera(0.05, 90, rt);
    cc.position.copy(at);
    const was = new Map<THREE.Object3D, boolean>();
    for (const o of world.children) {
      was.set(o, o.visible);
      o.visible = o === sky.mesh ? false : seen(o.name);
    }
    const gain = room.uLampGain.value;
    room.uLampGain.value = 1;
    room.uEnv.value = blackCubeTexture();
    if (withSky) {
      // the sky is a screen-filling triangle: aim it at each face in turn
      sky.mesh.visible = true;
      sky.mesh.onBeforeRender = (_r, _s, cam) => sky.aim(cam as THREE.PerspectiveCamera);
    }
    cc.update(renderer, world);
    if (withSky) sky.mesh.onBeforeRender = () => {};
    for (const [o, v] of was) o.visible = v;
    room.uLampGain.value = gain;
    room.uEnv.value = rt.texture;
    cubes.push(rt);
  }

  // ------------------------------------------------------------- size
  let width = 1;
  let height = 1;
  function fitWave(): void {
    wave?.uniforms.uRes.value.copy(look.uRes.value);
    wave?.uniforms.uThickRes.value.set(post.thick.width, post.thick.height);
  }
  const top = light ? 1.5 : 1.75;
  let screen = 0; // how fine the dots are on the one the window is on
  function resize(): void {
    const w = Math.max(1, canvas.clientWidth);
    const h = Math.max(1, canvas.clientHeight);
    width = w;
    height = h;
    screen = window.devicePixelRatio;
    // enough dots to look sharp, never more than the machine can fill
    const dpr = Math.min(screen || 1, top);
    const most = light ? 1.5e6 : 3.4e6;
    const fit = Math.min(1, Math.sqrt(most / (w * h * dpr * dpr)));
    const k = dpr * fit * governor.scale;
    renderer.setPixelRatio(1);
    renderer.setSize(Math.round(w * k), Math.round(h * k), false);
    const W = renderer.domElement.width;
    const H = renderer.domElement.height;
    post.resize(W, H);
    look.uRes.value.set(W, H);
    fitWave();
    if (particles) particles.uniforms.uPixel.value = H * 0.5;
    refit = true;
    idle = 0;
  }

  // ------------------------------------------------------------- camera
  let refit = true;
  let want: { a: StopName; b: StopName; t: number; pa: Pads; pb: Pads } = { a: opts.start, b: opts.start, t: 0, pa: NO_PADS, pb: NO_PADS };
  const goal = {} as Pose;
  const now = {} as Record<(typeof POSE_KEYS)[number], Spring>;
  function aim(): void {
    const aspect = width / height;
    Object.assign(goal, between(frame(STOPS[want.a], aspect, want.pa), frame(STOPS[want.b], aspect, want.pb), dwell(want.t)));
  }
  aim();
  for (const k of POSE_KEYS) now[k] = new Spring(goal[k], 0.55, 1);
  let hurry = 0; // 1 right after a scroll: follow closely; 0 for a long flight
  let yawRaw = 0;
  let yawSpeed = 0;
  const yaw = new Spring(0, 1.5, 0.9);
  const pitch = new Spring(0, 1.2, 1);
  const lean = { x: new Spring(0, 0.7, 1), y: new Spring(0, 0.7, 1) };
  let spin = 0;
  let spinWas = 0;
  let azWas = 0;

  // ------------------------------------------------------------- rooms
  const wake: Record<RoomName, Spring> = { surf: new Spring(0, 1.1, 0.75), workshop: new Spring(0, 1.1, 0.75), attic: new Spring(0, 1.1, 0.75), cellar: new Spring(0, 1.1, 0.75) };
  const wakeNow: Record<string, number> = {};
  const opened = { surf: new Spring(0, 0.34, 0.72), workshop: new Spring(0, 0.38, 0.72) };
  const rise = new Spring(0, 0.16, 0.8);
  let pointed: Thing | null = null;
  let nudged: Thing | null = null; // from the page: a link has focus
  const lit = new Spring(ASLEEP, 0.5, 1); // the lamps come on once, at the start
  // and the camera walks up to the house while its doors open
  const arrive = new Spring(opts.start === "house" && !reduced && !opts.again ? 1 : 0, 0.1, 1);

  // ------------------------------------------------------------- pointer
  const pointer = { x: 0, y: 0, on: false, touch: false, down: false, moved: 0, id: -1, lx: 0, ly: 0, vx: 0, idle: false };
  const ray = new THREE.Ray();
  const hitAt = new THREE.Vector3();
  const lastHit = new THREE.Vector3();
  const torch = { x: new Spring(0, 1.8, 1), y: new Spring(3, 1.8, 1), z: new Spring(3, 1.4, 1), k: new Spring(0, 1, 1) };
  const ndc = new THREE.Vector3();

  function aimRay(px: number, py: number): void {
    ndc.set((px / width) * 2 - 1, 1 - (py / height) * 2, 0.5).applyMatrix4(camera.projectionMatrixInverse).applyMatrix4(camera.matrixWorld);
    ray.origin.setFromMatrixPosition(camera.matrixWorld);
    ray.direction.copy(ndc).sub(ray.origin).normalize();
  }
  function onPlane(z: number, out: THREE.Vector3): THREE.Vector3 | null {
    if (Math.abs(ray.direction.z) < 1e-4) return null;
    const t = (z - ray.origin.z) / ray.direction.z;
    return t > 0 ? out.copy(ray.direction).multiplyScalar(t).add(ray.origin) : null;
  }
  const inCellar = () => (want.t < 0.5 ? want.a : want.b) === "cellar" || (want.t < 0.5 ? want.a : want.b) === "hall";
  /** A room's things answer when the camera is at the room; what stands outside always does. */
  const open = (room: string) => room === "out" || place(room as RoomName) > 0.6;
  /** Metres per CSS pixel, where the camera is focused. */
  const grain = () => (2 * Math.exp(now.far.x) * Math.tan((camera.fov * RAD) / 2)) / height;
  let toy: Toy | null = null;
  /** The nearest of the old things that the ray goes through. */
  function exhibit(): string | null {
    const p = new THREE.Vector3();
    let best: string | null = null;
    let bestD = Infinity;
    for (const b of boxes) {
      const at = ray.intersectBox(b.box, p);
      if (!at) continue;
      const d = at.distanceTo(ray.origin);
      if (d < bestD) {
        bestD = d;
        best = b.slug;
      }
    }
    return best;
  }
  function find(): Thing | null {
    const machine = inCellar() ? exhibit() : null;
    // A finger finds a small thing from a little way off, but not from on top
    // of a machine: on a phone the switch beside it is as wide as the machine.
    toy = toys.find(ray, machine ? 0 : grain(), pointer.touch, open);
    if (toy?.find) return { kind: "find", name: toy.find };
    if (toy) return { kind: "toy", name: toy.name, room: toy.room };
    if (machine) return { kind: "exhibit", name: machine };
    // from outside, the ground is only seen where it is cut: not through the house
    if (Math.abs(now.az.x + yaw.x) > 68) return null;
    const at = onPlane(2.2, new THREE.Vector3());
    if (!at) return null;
    for (const o of OPENINGS) {
      const [x0, x1, y0, y1] = o.box;
      if (at.x > x0 && at.x < x1 && at.y > y0 && at.y < y1) return { kind: "room", name: o.room };
    }
    return null;
  }
  /** A bubble that is touched is gone. */
  function burst(slack: number): boolean {
    const at = bubbles.touch(ray, grain() * slack);
    if (at) knock("pop", Math.floor(ran * 7) % 5, 0.9, at);
    return !!at;
  }
  /** The last press that something small answered: when, and where. */
  let answered = { at: -1e9, x: 0, y: 0 };
  const same = (a: Thing | null, b: Thing | null) => a === b || (!!a && !!b && a.kind === b.kind && a.name === b.name);
  function point(): void {
    const next = !ready || flight ? null : pointer.on && !pointer.down ? find() : pointer.down ? pointed : null;
    if (!same(next, pointed)) {
      pointed = next;
      opts.onPoint?.(next);
    }
  }
  /** Is this press for the house, or for something lying on top of it? */
  const mine = (e: Event) => !(e.target as Element | null)?.closest?.("a,button,input,textarea,select,dialog,[data-solid]");
  /** The words are read and marked: a press on them is not one on the room behind the letters. */
  const onWords = (e: Event) => !!(e.target as Element | null)?.closest?.("[data-caption], [data-through]")?.matches("[data-caption]");

  function onMove(e: PointerEvent): void {
    if (pointer.down && e.pointerId !== pointer.id) return; // a second finger is not a very fast first one
    const r = canvas.getBoundingClientRect();
    const x = e.clientX - r.left;
    const y = e.clientY - r.top;
    pointer.touch = e.pointerType === "touch";
    if (pointer.down && e.pointerId === pointer.id) {
      const dx = x - pointer.lx;
      pointer.moved += Math.abs(dx) + Math.abs(y - pointer.ly);
      const turn = (dx / width) * -(pointer.touch ? 150 : 110);
      yawRaw += turn;
      pointer.vx = mix(pointer.vx, turn, 0.4);
    }
    pointer.on = !pointer.touch || pointer.down;
    quiet = idle = 0;
    pointer.x = x;
    pointer.y = y;
    pointer.lx = x;
    pointer.ly = y;
    if (pointer.on) {
      aimRay(x, y);
      if (onPlane(1.2, hitAt)) {
        toys.brush(ray, hitAt.x - lastHit.x, hitAt.y - lastHit.y, false, open);
        if (!pointer.touch) burst(1);
        if (!reduced && !flight) meadow?.stroke(hitAt, ran, grain() * 46);
        lastHit.copy(hitAt);
      }
      if (mine(e) && !onWords(e)) point();
      else if (pointed) {
        pointed = null;
        opts.onPoint?.(null);
      }
    }
  }
  function onDown(e: PointerEvent): void {
    if (e.button !== 0 || !mine(e) || pointer.down) return;
    const words = onWords(e);
    if (words && e.pointerType !== "touch") return; // a mouse marks text; a thumb may turn the house from anywhere
    // a tap that only stops the page from rolling on asks for nothing either
    pointer.idle = words || scrollRest < 0.15;
    const r = canvas.getBoundingClientRect();
    pointer.down = true;
    pointer.id = e.pointerId;
    pointer.touch = e.pointerType === "touch";
    pointer.moved = 0;
    pointer.vx = 0;
    pointer.lx = pointer.x = e.clientX - r.left;
    pointer.ly = pointer.y = e.clientY - r.top;
    pointer.on = true;
    // (a finger comes down somewhere else than it went up: it has not gone there through the grass)
    aimRay(pointer.x, pointer.y);
    if (onPlane(1.2, hitAt)) lastHit.copy(hitAt);
    yawSpeed = idle = 0;
    if (pointer.touch) return;
    e.preventDefault(); // a turn of the house selects no text
    window.getSelection()?.removeAllRanges(); // and a click beside what is marked lets go of it, as anywhere
  }
  function onUp(e: PointerEvent): void {
    if (!pointer.down || e.pointerId !== pointer.id) return;
    pointer.down = false;
    idle = 0;
    // let go of, it turns on; taken over by the browser (a scroll, a pinch), it does not
    yawSpeed = e.type === "pointerup" ? clamp(pointer.vx, -6, 6) * 60 : 0;
    // (on the way into something nothing else is in reach: a second press would open what flies past)
    if (e.type === "pointerup" && pointer.moved < 8 && !pointer.idle && ready && !flight) {
      aimRay(pointer.x, pointer.y);
      // Small things are pressed more than once, and some of them are off and
      // away at the first press. The second one is still meant for them, and not
      // for the room behind.
      let small = e.timeStamp - answered.at < 700 && Math.hypot(pointer.x - answered.x, pointer.y - answered.y) < 40;
      // bubbles hang round whoever blows them: a finger there asks for more
      if (pointer.touch) find();
      if (!(pointer.touch && toy?.name === "blower") && burst(pointer.touch ? 16 : 4)) small = true;
      else {
        const pushed = toys.brush(ray, 0, 0, true, (room) => room !== "out" && open(room));
        const t = find();
        // a thing that was touched has answered; anything else is a way in. (The
        // old machines too, whatever hangs in front of them.)
        if (toy) toy.press(1);
        else if (t && !small && (!pushed || t.kind === "exhibit")) opts.onPick?.(t);
        small ||= !!toy || pushed;
      }
      if (small) answered = { at: e.timeStamp, x: pointer.x, y: pointer.y };
      yawSpeed = 0;
    }
    if (pointer.touch) {
      pointer.on = false;
      if (pointed) {
        pointed = null;
        opts.onPoint?.(null);
      }
    }
  }
  function onLeave(): void {
    pointer.on = false;
    idle = 0;
    if (pointed) {
      pointed = null;
      opts.onPoint?.(null);
    }
  }
  const listen = <K extends keyof WindowEventMap>(type: K, fn: (e: WindowEventMap[K]) => void, o?: AddEventListenerOptions) => {
    window.addEventListener(type, fn, o);
    cleanups.push(() => window.removeEventListener(type, fn, o));
  };
  listen("pointermove", onMove, { passive: true });
  listen("pointerdown", onDown);
  listen("pointerup", onUp);
  listen("pointercancel", onUp);
  document.documentElement.addEventListener("pointerleave", onLeave);
  cleanups.push(() => document.documentElement.removeEventListener("pointerleave", onLeave));
  // the graphics card was taken away: the still picture stays, and nothing is drawn over it
  let lost = false;
  function giveUp(taken = false): void {
    if (lost) return;
    lost = true;
    cancelAnimationFrame(raf);
    // and nobody points at a house that is not there
    pointed = null;
    opts.onPoint?.(null);
    for (const c of cleanups.splice(0)) c();
    loader.halt();
    if (!taken) {
      // the graphics card is given back, when the last picture has faded out
      const late = window.setTimeout(() => renderer.forceContextLoss(), 1500);
      cleanups.push(() => window.clearTimeout(late));
    }
    opts.onLost?.(taken);
  }
  const onLost = (e: Event) => {
    e.preventDefault();
    giveUp(true);
  };
  canvas.addEventListener("webglcontextlost", onLost);
  cleanups.push(() => canvas.removeEventListener("webglcontextlost", onLost));

  // ------------------------------------------------------------- going in
  type Flight = {
    t: number;
    length: number;
    from: { p: THREE.Vector3; q: THREE.Quaternion; fov: number; sx: number; sy: number };
    /** Right in front of what it goes into: the way there bends round to come straight in. */
    bend: THREE.Vector3;
    to: THREE.Vector3;
    /** What the camera keeps its eye on. */
    at: THREE.Vector3;
    /** The lens at the very end, and how much of the way is left when it begins to open. */
    fov: number;
    wide: number;
    white: boolean;
    done: () => void;
    told: boolean;
  };
  let flight: Flight | null = null;
  const camQ = new THREE.Quaternion();
  const ahead = new THREE.Quaternion();
  const camP = new THREE.Vector3();
  const camOne = new THREE.Vector3(1, 1, 1);
  const aimed = new THREE.Matrix4();
  const target = new THREE.Vector3();
  let camSx = 0;
  let camSy = 0;

  // ------------------------------------------------------------- time
  let time = 0; // for all that moves by itself: in a house that holds still it does not pass
  let ran = 0; // and for what is over in a second: this one does
  let last = 0;
  let ready = false; // there is a picture, and nothing is missing in it
  let begun = false; // there has been one
  let left = false; // somebody went on to a page without the house before it was all here
  let allHere = false;
  const governor = createGovernor();
  let settled = 0; // seconds since the last room arrived
  let idle = 0; // seconds since anything asked for another picture
  let held = false; // the clock is turned by hand (dev)
  let scrollRest = 0;
  let quiet = 0; // seconds since anybody did anything
  let heard = false;
  const hereNow: Record<string, number> = {};

  function lamps(dt: number): void {
    const here = want.t < 0.5 ? want.a : want.b;
    const on = nudged ?? pointed;
    const lead = on?.kind === "room" ? on.name : on?.kind === "exhibit" ? "cellar" : on?.kind === "toy" && on.room !== "out" ? (on.room as RoomName) : null;
    const all = lit.step(dt);
    for (const name of Object.keys(wake) as RoomName[]) {
      const s = wake[name];
      s.target = lead === name ? 1 : PLACES[here] === name ? (lead ? 0.75 : 0.9) : PLACES[here] ? 0.3 : lead ? 0.3 : 0.55;
      const w = s.step(dt);
      wakeNow[name] = w;
      const l = LAMPS[name];
      const r = roomOf(name);
      const g = mix(l.rest, l.full, clamp(w, 0, 1.2)) * all;
      r.uLampGain.value = g;
      r.uEnvGain.value = g;
      r.uAuxGain.value = l.auxGain * all * (0.8 + 0.3 * w);
    }
    // the fire, the sea and the old screens are never quite still
    const t = time;
    if (!reduced) {
      const fire = 0.86 + 0.12 * Math.sin(t * 9.1) * Math.sin(t * 5.3 + 1) + 0.09 * Math.sin(t * 17.3 + Math.sin(t * 3.1) * 2);
      roomOf("workshop").uAuxGain.value *= fire;
      roomOf("surf").uAuxGain.value *= 0.9 + 0.12 * Math.sin(t * 1.3) + 0.06 * Math.sin(t * 2.9);
      roomOf("cellar").uLampGain.value *= 0.97 + 0.03 * Math.sin(t * 23) * Math.sin(t * 7.1);
    }
    // the switch in the cellar, and the button beside it
    const cellar = roomOf("cellar");
    cellar.uLampGain.value *= toys.mood.cellarLamp;
    cellar.uEnvGain.value *= 0.3 + 0.7 * toys.mood.cellarAux;
    cellar.uAuxGain.value *= toys.mood.cellarAux;
    for (const name of GARDEN) {
      const l = LAMPS[name] ?? LAMPS.land;
      const g = mix(l.rest, l.full, 0.5 + 0.5 * wake.surf.x) * all;
      const r = roomOf(name);
      r.uLampGain.value = g;
      r.uEnvGain.value = 1;
      // the sea shines through the shut French door from the start; on everything else once it has risen
      r.uAuxGain.value = l.auxGain * all * (name === "leaves" ? 1 : rise.x);
    }
    roomOf("yard").uNear.value = toys.mood.tent; // somebody in the tent puts the lantern out. The other lamps out there stay on
  }

  /** How much the camera is at a room, 0..1. */
  const PLACES: Record<StopName, RoomName | null> = { house: null, surf: "surf", workshop: "workshop", cellar: "cellar", attic: "attic", about: "workshop", hall: "cellar" };
  function place(name: RoomName): number {
    const t = dwell(want.t);
    return (PLACES[want.a] === name ? 1 - t : 0) + (PLACES[want.b] === name ? t : 0);
  }
  const ledTo = new THREE.Vector3();
  let dripFalls = 0; // where in its beat the drop lands
  let dripWas = 0;

  function tick(dt: number): void {
    if (!reduced) time += dt;
    ran += dt;
    shared.uTime.value = time;
    if (refit) {
      aim();
      hangName();
      if (!ready) for (const k of POSE_KEYS) now[k].set(goal[k]);
      refit = false;
    }
    // follow the page closely while it scrolls, fly calmly between pages
    scrollRest += dt;
    hurry = Math.max(0, hurry - dt * 0.8);
    // in the memory hall the list leads: step up to the thing it is at
    const led = nudged?.kind === "exhibit" && inCellar() ? boxes.find((b) => b.slug === nudged!.name)?.box : undefined;
    if (led) led.getCenter(ledTo);
    const speed = led ? 0.42 : mix(0.34, 1.15, smooth(0, 1, hurry));
    for (const k of POSE_KEYS) {
      now[k].target = goal[k];
      if (led) {
        if (k === "x") now[k].target = mix(goal.x, ledTo.x, 0.86);
        else if (k === "y") now[k].target = mix(goal.y, ledTo.y, 0.45);
        else if (k === "far") now[k].target = goal.far + STEP_UP;
        else if (k === "az") now[k].target = goal.az + (ASIDE[nudged!.name] ?? 0);
      }
      now[k].speed = speed;
      if (reduced) now[k].set(now[k].target);
      else now[k].step(dt);
    }

    // turning the house
    if (!pointer.down) {
      yawRaw += yawSpeed * dt;
      yawSpeed *= Math.exp(-dt * 3.2);
      if (scrollRest < 0.4) yawRaw *= Math.exp(-dt * 3.2);
    }
    const limit = now.turn.x;
    yawRaw = clamp(yawRaw, -limit * 2.2, limit * 2.2);
    yaw.target = resist(yawRaw, limit) + (reduced ? 0 : 1.6 * Math.sin(time * 0.17));
    yaw.speed = pointer.down ? 3 : 1.5;
    if (reduced) yaw.set(yaw.target);
    else yaw.step(dt);
    const inside = clamp(limit / STOPS.house.turn, 0.35, 1);
    lean.x.target = pointer.on && !pointer.touch && !reduced ? (pointer.x / width) * 2 - 1 : 0;
    lean.y.target = pointer.on && !pointer.touch && !reduced ? (pointer.y / height) * 2 - 1 : 0;
    lean.x.step(dt);
    lean.y.step(dt);
    pitch.target = lean.y.x * 1.8 * inside + Math.abs(yaw.x) * 0.06;
    pitch.step(dt);
    const come = arrive.step(dt);
    const az = now.az.x + yaw.x - lean.x.x * 3.4 * inside - come * (width < height ? 8 : 19);
    if (dt > 0) spin = (az - azWas) / dt;
    azWas = az; // (also when no time has passed: the first picture is not a turn from nowhere)

    // the name is only in the picture of the whole house
    const away = dwell(want.t);
    hoist.target = want.a === "house" ? (want.b === "house" ? 0 : away) : want.b === "house" ? 1 - away : 1;
    if (reduced) hoist.set(hoist.target);
    else hoist.step(dt);
    const back = slide.step(dt);
    const name = models.get("letters");
    if (name) {
      name.root.scale.setScalar(mix(hung.s, hungThere.s, back));
      name.root.position.set(mix(hung.x, hungThere.x, back), mix(hung.y, hungThere.y, back) + hoist.x * NAME_UP, hung.z);
      name.root.updateMatrixWorld(true);
    }

    // rooms
    lamps(dt);
    // the About page is in the workshop: that door does not wait for the rest of the house
    if (want.a === "about" && models.has("workshop")) {
      if (reduced) opened.workshop.set(1);
      else opened.workshop.target = 1;
    }
    opened.surf.step(dt);
    opened.workshop.step(dt);
    rise.step(dt);
    if (wave) {
      const sea = clamp(rise.x, 0, 1.05);
      wave.uniforms.uAwake.value = sea;
      const slope = clamp(-spin * 0.0016, -0.12, 0.12);
      wave.uniforms.uTilt.value += (slope - wave.uniforms.uTilt.value) * (1 - Math.exp(-dt * 5));
      shared.uSea.value.y = 0.55 + 0.45 * sea;
      shared.uSea.value.w = sea;
    }
    meadow?.step(ran);
    clocks?.step(ran);
    bubbles.step(dt, ran);
    if (particles) {
      const u = particles.uniforms;
      u.uSurfOn.value = smooth(0.5, 1, rise.x);
      u.uLampGain.value = roomOf("surf").uLampGain.value;
      u.uAuxGain.value = roomOf("workshop").uAuxGain.value;
      u.uLens.value.set(Math.exp(now.far.x), light ? 0.05 : 0.11);
      u.uNow.value = ran;
    }
    for (const [name, sign] of [["surf_l", -1], ["surf_r", 1], ["workshop_l", -1], ["workshop_r", 1]] as const) {
      const o = name.startsWith("surf") ? opened.surf.x : opened.workshop.x;
      const sway = reduced ? 0 : 0.012 * Math.sin(time * 0.6 + (sign + 1) * 2.1 + (name.startsWith("surf") ? 0 : 1.3)) * smooth(0.8, 1, o);
      const a = sign * (o * (sign < 0 ? 132 : 138) * RAD + sway);
      for (const side of ["out", "in"]) {
        const p = models.get("leaves")?.parts.get(`${name}_${side}`);
        if (p) p.rotation.y = a;
      }
    }
    // the front steps swing out with the leaf they stand before, and fold up on the way
    const steps = models.get("shell")?.parts.get("porch");
    if (steps) {
      const left = 1 - smooth(0.1, 0.55, opened.workshop.x);
      steps.rotation.y = -opened.workshop.x * 132 * RAD;
      steps.scale.set(1, Math.max(left, 0.01), Math.max(left, 0.01));
      steps.visible = left > 0.01;
    }
    quiet = pointer.down || flight || scrollRest < 0.5 || !allHere ? 0 : quiet + dt;
    for (const name of Object.keys(wake) as RoomName[]) hereNow[name] = place(name);
    toys.step({
      t: time,
      dt,
      spin: reduced ? 0 : spin,
      spinChange: reduced ? 0 : (spin - spinWas) / Math.max(dt, 1 / 240),
      wake: wakeNow,
      here: hereNow,
      exhibit: (nudged ?? pointed)?.kind === "exhibit" ? (nudged ?? pointed)!.name : null,
      pointer: pointer.on ? hitAt : null,
      // (while the camera travels, a mouse that lies still is not a hand going by)
      ray: pointer.on && !flight && Math.abs(now.far.v) < 0.05 && Math.hypot(now.x.v, now.y.v) < 1 ? ray : null,
      sea: rise.x,
      heard,
      quiet,
      still: reduced,
    });
    rider?.step(time, dt, clamp(rise.x, 0, 1), !reduced && pointer.on && pointed?.name === "surf" ? hitAt : null, !!flight);
    spinWas = spin;
    screens.paint(time);
    if (dripFalls > 0) {
      const beat = Math.floor(time / DRIP.every - dripFalls);
      if (beat !== dripWas && place("cellar") > 0.5) opts.onKnock?.("drip", 0, 0.9, 0);
      dripWas = beat;
    }

    // the camera itself
    if (flight) {
      flight.t += dt;
      const f = flight;
      const x = clamp(f.t / f.length, 0, 1);
      // What is left of the way shrinks by the same share all the time, so that
      // what it flies to grows evenly: fast from far away, slowly when it is inside.
      const go = x * x * (2 - x);
      const rest = (Math.exp(-HASTE * go) - Math.exp(-HASTE)) / (1 - Math.exp(-HASTE));
      const s = 1 - rest;
      camP.copy(f.from.p).multiplyScalar(rest * rest).addScaledVector(f.bend, 2 * s * rest).addScaledVector(f.to, s * s);
      const turned = smooth(0, 0.5, x);
      camQ.slerpQuaternions(f.from.q, ahead.setFromRotationMatrix(aimed.lookAt(camP, f.at, camera.up)), turned);
      camSx = f.from.sx * (1 - turned);
      camSy = f.from.sy * (1 - turned);
      camera.fov = mix(mix(f.from.fov, 34, turned), f.fov, smooth(f.wide, 0, rest));
      const cover = smooth(0.72, 1.05, x);
      post.film[f.white ? "uWhite" : "uDark"].value = cover;
      if (!f.told && f.t >= f.length) {
        f.told = true;
        f.done();
      }
    } else {
      const p = {} as Pose;
      for (const k of POSE_KEYS) p[k] = now[k].x;
      p.far += come * 0.13;
      p.el += come * 2.4;
      const [x, y, z] = eye(p, az - p.az, pitch.x);
      camP.set(x, y, z);
      // (camera.lookAt would aim from where the camera stood a frame ago)
      camQ.setFromRotationMatrix(aimed.lookAt(camP, target.set(p.x, p.y, p.z), camera.up));
      camera.fov = p.fov;
      camSx = p.sx;
      camSy = p.sy;
    }
    camera.position.copy(camP);
    camera.quaternion.copy(camQ);
    camera.aspect = width / height;
    // (the name hangs far to the side: when the house is turned it comes a long way nearer)
    camera.near = flight ? 0.08 : Math.max(0.5, Math.exp(now.far.x) - 30);
    camera.far = Math.exp(now.far.x) + 90;
    camera.updateProjectionMatrix();
    camera.projectionMatrix.elements[8] -= camSx;
    camera.projectionMatrix.elements[9] -= camSy;
    camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    camera.matrix.compose(camP, camQ, camOne);
    camera.matrixWorld.copy(camera.matrix);
    camera.matrixWorldInverse.copy(camera.matrix).invert();

    // the visitor's own small lamp
    const strength = pointer.on && !flight ? (inCellar() ? 0.55 : 0.34) : 0;
    torch.k.target = strength;
    if (pointer.on) {
      aimRay(pointer.x, pointer.y);
      const cut = onPlane(2.2, hitAt);
      if (cut) {
        const indoors = OPENINGS.some((o) => cut.x > o.box[0] && cut.x < o.box[1] && cut.y > o.box[2] && cut.y < o.box[3]);
        torch.z.target = indoors ? 1.1 : 2.75;
        onPlane(torch.z.x, hitAt);
        torch.x.target = hitAt.x;
        torch.y.target = hitAt.y;
        if (torch.k.x < 0.02) {
          torch.x.set(hitAt.x);
          torch.y.set(hitAt.y);
        }
      }
    }
    shared.uTorch.value.set(torch.x.step(dt), torch.y.step(dt), torch.z.step(dt), torch.k.step(dt));
  }

  // ------------------------------------------------------------- drawing
  const frustum = new THREE.Frustum();
  const viewProj = new THREE.Matrix4();
  function draw(target: THREE.WebGLRenderTarget | null = null): void {
    renderer.info.reset();
    frustum.setFromProjectionMatrix(viewProj.multiplyMatrices(camera.projectionMatrix, camera.matrixWorldInverse));
    for (const [name, box] of bounds) {
      const m = models.get(name);
      if (m) m.root.visible = frustum.intersectsBox(box) && (name !== "letters" || hoist.x < 0.97);
    }
    if (meadow?.group.visible) meadow.thin(frustum, camera);
    const surfSeen = !!wave && !!models.get("surf")?.root.visible;
    sky.aim(camera);
    renderer.setRenderTarget(post.scene);
    renderer.setClearColor(0x000000, 1);
    renderer.clear();
    renderer.render(world, camera);
    post.copyBehind(camera);
    look.uBehind.value = post.behind.texture;
    if (wave) wave.water.visible = surfSeen;
    if (wave && surfSeen) {
      wave.uniforms.uBehind.value = post.behind.texture;
      wave.uniforms.uThick.value = post.thick.texture;
      renderer.setRenderTarget(post.thick);
      renderer.setClearColor(0x000000, 0);
      renderer.clear();
      renderer.render(wave.thickness, camera);
    }
    renderer.setRenderTarget(post.scene);
    for (const c of clones) {
      c.to.matrix.copy(c.from.matrixWorld);
      c.to.matrixWorldNeedsUpdate = true;
    }
    renderer.render(clearThings, camera);
    const f = Math.exp(now.far.x);
    post.finish(camera, { focus: flight ? 6 : f, sharp: now.sharp.x, rate: flight ? 0 : now.soft.x, tilt: 0 }, time, target);
  }

  function loop(ms: number): void {
    if (dead || lost) return;
    raf = requestAnimationFrame(loop);
    // Firefox goes on asking a tab that nobody sees, more and more seldom. That is not a slow machine.
    if (document.hidden) return void (last = 0);
    const dt = last ? Math.min((ms - last) / 1000, 0.1) : 1 / 60;
    const real = last ? ms - last : 16;
    last = ms;
    if (!ready) return;
    if (window.devicePixelRatio !== screen) resize();
    // a house that holds still is a photograph: once it has settled, one is
    // enough (the paper plane is in the air for a quarter of a minute)
    idle += dt;
    if (reduced && idle > 30) return;
    // while the rooms arrive, and in a flight, every machine is slow
    settled = allHere && !flight ? settled + real / 1000 : 0;
    if (settled > 2 && governor.frame(real)) resize();
    if (governor.hopeless && opts.strict) return giveUp();
    tick(dt);
    draw();
    opts.onFrame?.();
  }

  // ------------------------------------------------------------- loading
  /** The page somebody is on. (Its scroll may be at a room: that is still the front page.) */
  const page = (): StopName => (want.a === "about" || want.a === "hall" || want.a === opts.start ? want.a : "house");
  /** What that page must not be without. (In an upright window the memory hall sees nothing of the garden.) */
  const firstOf = (p: StopName): string[] => FIRST[p].filter((n) => n in opts.models && !(p === "hall" && width < height && (n === "yard" || n === "meadow")));
  /** And what of it has not come yet. */
  const missing = (): string[] => firstOf(page()).filter((n) => !models.has(n));
  /**
   * How the house is when it is first seen. On the front page it is asleep and
   * shut, like the still picture under it, and wakes while one walks up to it.
   * Anywhere else, or when it was here a moment ago, one is there already.
   */
  function greet(): void {
    const asleep = page() === "house" && !reduced && !opts.again;
    lit.set(asleep ? ASLEEP : 1);
    lit.target = 1;
    arrive.set(asleep ? 1 : 0);
    arrive.target = 0;
    opened.workshop.set(!asleep && models.has("workshop") ? 1 : 0);
    refit = true;
    tick(0); // puts the camera where the page wants it, before anybody sees it
    hoist.set(hoist.target);
    if (!asleep) for (const room of Object.values(wake)) room.set(room.target);
    // The still picture comes alive where it is, in a window of any shape. From
    // there the camera goes to its own place.
    const still = reduced ? null : opts.still?.();
    if (still?.stop === page()) {
      const from = cut(frame(STOPS[page()], still.aspect, still.pads), still.aspect, width / height, still.at);
      for (const k of POSE_KEYS) now[k].set(from[k]);
      hurry = 0; // (the page may be further down already: a flight, not a dash)
      hoist.set(1);
      if (page() === "house") {
        findSpot(still.aspect, still.height, still.pads, hungThere);
        slide.set(1);
        slide.target = 0;
        hoist.set(0);
      }
    }
    ready = true;
    last = 0;
    tick(0);
    draw();
    opts.onReady?.();
  }
  /** Whoever goes on to another page while the house is still arriving gets the still picture of it, until it is whole there too. */
  function recount(): void {
    if (!begun || dead || lost || ready === !missing().length) return;
    if (!ready) return greet();
    ready = false;
    point();
    opts.onWait?.(!allHere);
  }

  /** Once somebody is looking, a picture between every two pieces of work: then nothing holds up the scrolling. */
  const breath = () =>
    new Promise<void>((go) => {
      if (!ready || held) return go();
      const late = window.setTimeout(go, 60);
      requestAnimationFrame(() => {
        window.clearTimeout(late);
        go();
      });
    });
  const sent = new Set<THREE.Texture>();
  /** three asks every few milliseconds if a shader is done, and it may not be taken away before it has its answer. */
  const asking = new Set<Promise<unknown>>();
  async function compile(what: THREE.Object3D, among?: THREE.Scene): Promise<void> {
    const p = renderer.compileAsync(what, camera, among);
    asking.add(p);
    await p;
    asking.delete(p);
  }

  async function bring(names: readonly string[]): Promise<void> {
    await Promise.all(
      names.map(async (n) => {
        const info = opts.models[n];
        if (!info || models.has(n)) return;
        const [m, numbers] = await Promise.all([loader.model(info), n === "meadow" ? loader.numbers("meadow.bin.gz") : null]);
        if (dead || lost) return;
        const panes = numbers ? grow(m, numbers) : dress(m);
        m.root.updateMatrixWorld(true);
        // everything it needs goes to the graphics card before it is shown, a piece at a time
        await Promise.all([compile(m.root, world), compile(panes, clearThings)]);
        const pictures = [m.maps?.lamp, m.maps?.aux, m.maps?.sky, m.maps?.key, ...Object.values(info.materials).flatMap((s) => [s.c && loader.surfaces.get(s.c), s.n && loader.surfaces.get(s.n)])];
        for (const t of new Set(pictures)) {
          if (!t || sent.has(t)) continue;
          sent.add(t);
          await breath();
          if (dead || lost) return;
          renderer.initTexture(t);
        }
        if (dead || lost) return;
        models.set(n, m);
        // (the surfer and whoever flies or crawls are somewhere else every moment)
        if (n !== "rider" && n !== "meadow" && n !== "critters") bounds.set(n, new THREE.Box3().setFromObject(m.root).expandByScalar(n === "leaves" || n === "attic" ? 4 : 0.4));
        // (out of sight until there is a wave to stand on: until then he is nowhere)
        if (n === "rider") rider = createRider(m);
        world.add(m.root);
        clearThings.add(panes);
        if (n === "cellar")
          for (const [a, v] of Object.entries(info.anchors))
            if (a.startsWith("exhibit:")) {
              const s = (v.size as number[] | undefined) ?? [0.4, 0.4, 0.4];
              const c = new THREE.Vector3().fromArray(v.at);
              boxes.push({ slug: a.slice(8), box: new THREE.Box3().setFromCenterAndSize(c, new THREE.Vector3().fromArray(s)) });
            }
      }),
    );
    if (dead || lost) return;
    toys = createToys(models, hooks);
    refit = true;
    idle = 0;
    recount();
  }

  async function start(): Promise<void> {
    resize();
    const known = Object.keys(opts.models);
    const first = firstOf(opts.start);
    // a canvas that changes size is empty until it is drawn again: in the same breath
    const watch = new ResizeObserver(() => {
      if (canvas.clientWidth === width && canvas.clientHeight === height) return;
      resize();
      if (ready && !dead && !lost) {
        tick(0);
        draw();
      }
      recount(); // lying down, a phone sees more than it did standing up
    });
    watch.observe(canvas);
    cleanups.push(() => watch.disconnect());
    const view = loader.extra("garden", "data", false).then((t) => {
      t.wrapT = THREE.ClampToEdgeWrapping; // it goes round, but not over the top: higher up is more of the sky
      shared.uGarden.value = t;
    });
    const [foam, ripple] = await Promise.all([loader.extra("foam", "data"), loader.extra("ripple", "data"), bring(first), view]);
    if (dead || lost) return;
    shared.uFoam.value = foam;
    const at = (m: string, a: string) => models.get(m)?.info.anchors[a]?.at ?? opts.models[m]?.anchors[a]?.at;
    particles = createParticles(shared, look, { smoke: at("shell", "smoke"), steam: at("workshop", "steam"), fire: at("workshop", "fire"), splash: at("land", "splash"), drip: at("cellar", "drip") }, !light);
    const surfLamp = at("surf", "lamp");
    if (surfLamp) particles.uniforms.uLampAt.value.fromArray(surfLamp);
    clearThings.add(particles.mesh);
    const drop = at("cellar", "drip");
    if (drop) dripFalls = DRIP.hangs + Math.sqrt(Math.max(0, drop[1] - DRIP.floor) / 4.9) / DRIP.every;
    if (at("shell", "door_out")) clearThings.add(createSpill({ shared, room: roomOf("land"), look }, SPOUT));
    capture("land", new THREE.Vector3(0.5, 6, 9), (n) => n === "land", true);
    for (const n of GARDEN) roomOf(n).uEnv.value = roomOf("land").uEnv.value;
    resize();
    await compile(world);
    // somebody may have gone on to another page meanwhile, where one sees other rooms
    for (let more = missing(); more.length && !dead && !lost; more = missing()) await bring(more);
    if (dead || lost) return;
    // (A moment ago the front page had every door open, and so has the picture of it
    // that is shown meanwhile. That stays until the rooms are here.)
    const ajar = opts.again && page() === "house";
    if (!ajar) {
      begun = true;
      greet();
    }

    // then the rooms, behind closed doors. One that does not come stays shut.
    const rest = known.filter((n) => !models.has(n));
    await Promise.allSettled(rest.map((n) => bring([n])));
    if (dead || lost || left) return;
    if (models.has("surf")) {
      await breath();
      const sea = createWave(shared, roomOf("surf"), foam, ripple, !light);
      sea.uniforms.uAwake.value = 0;
      for (const [i, part] of [sea.thickness, sea.water].entries()) {
        await compile(part);
        if (dead || lost) return sea.dispose();
        if (i) clearThings.add(part);
      }
      wave = sea;
      fitWave();
    }
    for (const n of Object.keys(INSIDES) as RoomName[]) {
      if (!models.has(n)) continue;
      await breath();
      if (dead || lost) return;
      capture(n, new THREE.Vector3().fromArray(INSIDES[n].at), (root) => root === n, false);
    }
    await compile(world);
    if (dead || lost) return;
    allHere = true;
    if (ajar) {
      begun = true;
      if (models.has("surf")) {
        opened.surf.set(1);
        rise.set(1);
      }
      recount();
    }
    if (!ready) return opts.onWait?.(false); // somebody stands before the one that did not come
    idle = 0;
    // and open them, one storey after the other
    const swing = (door: Spring) => (reduced ? door.set(1) : void (door.target = 1));
    if (models.has("surf")) {
      swing(opened.surf);
      swing(rise);
    }
    if (models.has("workshop") && opened.workshop.target < 1) {
      if (reduced) swing(opened.workshop);
      else window.setTimeout(() => swing(opened.workshop), 650);
    }
  }

  raf = requestAnimationFrame(loop);
  const started = start().catch((e) => {
    if (dead || lost || left) return;
    console.error("the house did not open:", e);
    // something that never came. What is there already goes on living; before
    // that the still picture has it all
    if (!ready) giveUp();
  });

  const out = new THREE.Vector3();
  return {
    /** Resolves when everything is loaded. */
    started,
    /** Look at a place between two stops. `flying` for a change of page. */
    view(a: StopName, b: StopName, t: number, pa: Pads, pb: Pads, flying = false): void {
      // without motion the camera is at one stop or at the next, never on the way
      if (reduced) t = Math.round(t);
      const moved = want.a !== a || want.b !== b || Math.abs(want.t - t) > 1e-4;
      if (moved && pointed && !pointer.down) {
        // the page went on under a mouse that lies still: it points at something else now
        pointed = null;
        opts.onPoint?.(null);
      }
      want = { a, b, t, pa, pb };
      idle = 0;
      if (!flying) scrollRest = 0; // (in the memory hall only the list goes by, and the camera is asked for the same again)
      if (moved && !flying) hurry = 1;
      if (moved && flying) yawRaw = 0;
      refit = true;
      recount();
    },
    /** The page points at something: a link has focus. */
    wake(t: Thing | null): void {
      nudged = t;
      idle = 0;
    },
    /** The sound was turned on or off: the radio's dial shows it. */
    radio(on: boolean): void {
      heard = on;
      idle = 0;
    },
    /** What there is to hear from here. */
    ears(): Ears {
      const beeAt = new THREE.Vector3();
      const on = nudged ?? pointed;
      const hear = (n: RoomName) => Math.max(place(n), on?.kind === "room" && on.name === n ? 0.5 : 0.22 * place0());
      const place0 = () => (want.a === "house" ? 1 - dwell(want.t) : want.b === "house" ? dwell(want.t) : 0);
      // as near as it is to the middle of what one looks at. (Where no house is
      // drawn nothing flies, and the camera is nowhere.)
      const bee = ready && !lost ? toys.mood.bee * (1 - smooth(4, 15, beeAt.copy(toys.mood.beeAt).distanceTo(target))) : 0;
      return {
        surf: hear("surf"),
        workshop: hear("workshop"),
        attic: hear("attic"),
        cellar: hear("cellar"),
        gust: reduced ? 0 : gust(time),
        sea: rise.x,
        side: clamp((0.5 - now.x.x) / 8 + camSx, -1, 1),
        into: flight?.white ? clamp(flight.t / flight.length, 0, 1) : 0,
        bee,
        beeSide: bee && clamp(beeAt.applyMatrix4(camera.matrixWorldInverse).applyMatrix4(camera.projectionMatrix).x, -1, 1),
      };
    },
    /** Go in. `done` is called when nothing but light is left to see. */
    enter(t: Thing, done: () => void): void {
      if (reduced || !ready || lost || flight) {
        done();
        return;
      }
      const from = { p: camP.clone(), q: camQ.clone(), fov: camera.fov, sx: camSx, sy: camSy };
      if (t.kind === "room" && t.name === "surf") {
        if (!wave) return done();
        // along the middle of the tube, after the one who surfs in it
        const at = (z: number) => new THREE.Vector3(TUBE.x + 0.04, TUBE.y - 0.12, z);
        flight = { t: 0, length: 2.5, from, bend: at(8), to: at(-0.9), at: at(-9), fov: 78, wide: 0.17, white: true, done, told: false };
        return;
      }
      if (t.kind !== "exhibit") return done();
      // an exhibit: straight up to its glass
      const box = boxes.find((x) => x.slug === t.name)?.box;
      const screen = models.get("cellar")?.parts.get(`screen:${t.name}`);
      const at = box ? box.getCenter(new THREE.Vector3()) : new THREE.Vector3(0, -2, 0);
      const n = new THREE.Vector3(0, 0, 1).applyAxisAngle(camera.up, (ASIDE[t.name] ?? 0) * RAD);
      if (screen) {
        const b = new THREE.Box3().setFromObject(screen);
        b.getCenter(at);
        screen.traverse((o) => {
          const g = (o as THREE.Mesh).geometry?.getAttribute?.("normal");
          if (g) n.set(g.getX(0), g.getY(0), g.getZ(0)).transformDirection(o.matrixWorld);
        });
        if (n.dot(new THREE.Vector3().subVectors(camP, at)) < 0) n.negate();
      }
      flight = { t: 0, length: 1.8, from, bend: at.clone().addScaledVector(n, 2.6), to: at.clone().addScaledVector(n, screen ? 0.42 : 0.55), at, fov: 40, wide: 0.3, white: false, done, told: false };
    },
    /**
     * Somebody goes on to a page without the house. What has not come yet is
     * not fetched any more: that page has files of its own, and they would
     * stand in line behind sixty of these. True if there was anything: then
     * this house will never be finished, and whoever stays needs another.
     */
    leave(): boolean {
      if (allHere || dead || lost) return false;
      left = true;
      loader.halt();
      return true;
    },
    /** Back out again: the browser showed a page it had put away. */
    home(): void {
      flight = null;
      post.film.uWhite.value = post.film.uDark.value = 0;
      last = 0;
    },
    /** Where a point of the house is on the page, in CSS pixels. */
    project(x: number, y: number, z: number): { x: number; y: number; front: boolean } {
      out.set(x, y, z).applyMatrix4(camera.matrixWorldInverse);
      const front = out.z < 0;
      out.applyMatrix4(camera.projectionMatrix);
      return { x: ((out.x + 1) / 2) * width, y: ((1 - out.y) / 2) * height, front };
    },
    anchor(model: string, name: string): number[] | null {
      return opts.models[model]?.anchors[name]?.at ?? null;
    },
    destroy(): void {
      if (dead) return;
      dead = true;
      cancelAnimationFrame(raf);
      for (const c of cleanups) c();
      loader.dispose();
      const free = () => {
        for (const s of [world, clearThings])
          s.traverse((o) => {
            const m = o as THREE.Mesh;
            if (!m.isMesh) return;
            m.geometry.dispose();
            (Array.isArray(m.material) ? m.material : [m.material]).forEach((x) => x.dispose());
          });
        for (const m of models.values()) for (const t of [m.maps?.lamp, m.maps?.aux, m.maps?.sky, m.maps?.key]) t?.dispose();
        wave?.dispose();
        meadow?.dispose();
        clocks?.dispose();
        bubbles.dispose();
        shared.uGarden.value.dispose();
        sky.dispose();
        post.dispose();
        screens.texture.dispose();
        for (const c of cubes) c.dispose();
        renderer.dispose();
      };
      if (asking.size) void Promise.race([Promise.allSettled([...asking]), new Promise((r) => setTimeout(r, 1000))]).then(free);
      else free();
      // the graphics card is given back at once, whoever is still asking
      renderer.forceContextLoss();
    },
    /** For the tests and the bench: stop the clock and turn it by hand. */
    dev: {
      hold(): void {
        held = true;
        cancelAnimationFrame(raf);
      },
      settle(seconds: number, step = 1 / 30): void {
        for (let s = 0; s < seconds; s += step) tick(step);
      },
      at(t: number): void {
        time = t;
      },
      turn(deg: number): void {
        yawRaw = deg;
        yaw.set(deg);
      },
      /** The show at the start, put where it is wanted. */
      set(s: { lit: number; open: number; rise: number }): void {
        lit.set(s.lit);
        opened.surf.set(s.open);
        opened.workshop.set(s.open);
        rise.set(s.rise);
        arrive.set(s.open || page() !== "house" ? 0 : 1);
        arrive.target = 0;
      },
      draw,
      /** What the camera is asked for: the photographer writes it beside each picture. */
      asked: (): Still => ({ stop: want.a, aspect: width / height, height, pads: want.pa }),
      film: post.film,
      shared,
      lamps: LAMPS,
      rooms: roomOf,
      /** Every small thing that answers: press one by its name. */
      toys: () => toys.toys,
      stats: () => ({ calls: renderer.info.render.calls, triangles: renderer.info.render.triangles, scale: governor.scale, w: renderer.domElement.width, h: renderer.domElement.height, all: allHere }),
      THREE,
      camera,
      models,
      bubbles,
      clocks: () => clocks,
      opened,
      rise,
      renderer,
    },
  };
}
