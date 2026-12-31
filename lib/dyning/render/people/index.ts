/**
 * The people of the island, as one sees them.
 *
 *   const view = createPeopleView({ people: gltf, moves, quality, lamps: land.lampAt });   // people.v1.glb, moves.v1.bin
 *   scene.add(view.group); shade.cast(view.group, true);
 *   view.update(dt, people.list, camera, lit);                          // once a frame, after people.step
 *
 * Twelve models, each in two finenesses, stand for forty people: one mesh a
 * head, its clothes in other colours. The bones are worked out here
 * (puppet.ts) and go straight to the graphics card, without three's tree of
 * bones; whoever is far off or out of the picture is moved less often. The
 * materials are dressed here (light.ts, shade.ts): nobody else has to.
 */
import * as THREE from "three";
import { CLOTH, HAIR, HATS, LOOKS, TROUSERS } from "../../content/people";
import type { Person } from "../../sim/people";
import type { BoardId, QualityTier, V3 } from "../../types";
import { unpackMoves, type Moves } from "../gait/clips";
import { dress } from "../light";
import { receives } from "../shade";
import { kindOf, livingMaterial } from "../skin";
import { frameOf, ROOM, type Frame } from "./bones";
import { createProps } from "./props";
import { createPuppet, makeState, type State } from "./puppet";

export type PeopleView = {
  readonly group: THREE.Group;
  /** `lit`: what of the lamps is in the scene's own light already (stage.ts gives it the light where he stands). */
  update(dt: number, list: readonly Person[], camera: THREE.Camera, lit?: V3): void;
  setQuality(q: QualityTier): void;
  /** Less sudden heads and no jumps for joy. */
  calm: boolean;
  /** What the last picture cost: triangles and calls, without the shadows. */
  readonly stats: { triangles: number; calls: number; fine: number; posed: number };
  dispose(): void;
};

/** How many may be drawn finely, and how near; how many throw a shadow. */
const TIERS: Record<QualityTier, { fine: number; near: number; shade: number }> = {
  high: { fine: 11, near: 14, shade: 8 },
  medium: { fine: 8, near: 12, shade: 6 },
  low: { fine: 4, near: 9, shade: 4 },
};

/** One of the twelve, as the file has him. */
type Model = { frame: Frame; fine: THREE.BufferGeometry; plain: THREE.BufferGeometry; material: THREE.Material; sole: number; scale: number };

/** Bones that somebody else has worked out: three only sends them on. The last four places of the picture are his colours. */
class Limbs extends THREE.Skeleton {
  fresh = true;
  constructor(bone: THREE.Bone) {
    super(new Array<THREE.Bone>(ROOM).fill(bone), Array.from({ length: ROOM }, () => ONE));
    this.computeBoneTexture();
    for (let i = 0; i < ROOM; i++) for (let c = 0; c < 4; c++) this.boneMatrices[i * 16 + c * 5] = 1;
  }
  override update(): void {
    if (!this.fresh || !this.boneTexture) return;
    this.boneTexture.needsUpdate = true;
    this.fresh = false;
  }
}
const ONE = new THREE.Matrix4();
const UP = new THREE.Vector3(0, 1, 0);
/** How far behind the middle of his board he sits, m (its nose is +z). */
const SEAT = -0.26;
/** The nose of a board somebody sits on is out of the water. */
const nose = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -0.13);
const tip = new THREE.Vector3();
const seat = new THREE.Vector3();
const size = new THREE.Vector3();
const lie = new THREE.Quaternion();
const round = new THREE.Quaternion();
const half = new THREE.Quaternion();
/** Where in the picture of the bones the colours lie, by fours: top, legs, hat, hair; and the lamps' light on him. Nobody has so many bones that one of them would be there. */
const DYE = 252;
const LIT = 248;

type Figure = { n: number; mesh: THREE.SkinnedMesh; bones: Limbs; state: State; look: number; id: string; who: Person | null; fine: boolean; wait: number; due: number; used: number };

/** What of boards.ts is needed to give those a board who wait for a wave. */
type Planks = { make(id: BoardId, how?: { wet?: "dry" | "wet" }): THREE.Object3D; deck(id: BoardId): (x: number, z: number) => number };

export function createPeopleView(o: { people: { scene: THREE.Object3D }; moves: ArrayBuffer | Moves; quality: QualityTier; lamps?: (p: V3, out: V3) => V3; boards?: Planks }): PeopleView {
  const moves = o.moves instanceof ArrayBuffer ? unpackMoves(o.moves) : o.moves;
  const models = read(o.people.scene);
  const puppet = createPuppet(moves);
  const group = new THREE.Group();
  group.name = "people";
  group.matrixAutoUpdate = false;
  const bone = new THREE.Bone();
  const figures: Figure[] = [];
  const free = (f: Figure): boolean => !f.who;
  const by = new Map<Person, Figure>();
  const props = createProps(group);
  /** Their boards out at sea, by who sits on them; and when each was last seen. */
  const planks = new Map<string, { board: THREE.Object3D; deck: number; used: number }>();
  let tier = TIERS[o.quality];
  let turn = 0;
  const stats = { triangles: 0, calls: 0, fine: 0, posed: 0 };
  const eye = new THREE.Vector3();
  const ahead = new THREE.Vector3();
  const place = new THREE.Matrix4();
  const colour = new THREE.Color();
  /** Who throws a shadow, as a number: when it is another one, the shadows are taken again. */
  let casters = 0;
  const spot: V3 = [0, 0, 0];
  const glow: V3 = [0, 0, 0];

  function figure(): Figure {
    const spare = figures.find(free);
    if (spare) return spare;
    const bones = new Limbs(bone);
    const mesh = new THREE.SkinnedMesh(models[0].plain, models[0].material);
    mesh.bindMode = THREE.DetachedBindMode;
    mesh.bind(bones, ONE);
    mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false;
    // Whatever he does, he does it in here.
    mesh.boundingSphere = new THREE.Sphere(new THREE.Vector3(0, 0.95, 0), 1.7);
    mesh.receiveShadow = true;
    group.add(mesh);
    const f: Figure = { n: figures.length + 1, mesh, bones, state: makeState(), look: -1, id: "", who: null, fine: false, wait: 0, due: 0, used: 0 };
    figures.push(f);
    return f;
  }

  /** Other colours on the same clothes. */
  function dye(f: Figure, p: Person): void {
    const m = f.bones.boneMatrices;
    const put = (n: number, hex: string | undefined, much: number): void => {
      const i = (DYE + n) * 4;
      if (hex) colour.set(hex);
      m[i] = hex ? colour.r : 1;
      m[i + 1] = hex ? colour.g : 1;
      m[i + 2] = hex ? colour.b : 1;
      m[i + 3] = hex ? much : 0;
    };
    if (p.dye < 0) {
      put(0, p.wears?.top, 1);
      put(1, p.wears?.legs, 1);
      put(2, p.wears?.hat, 1);
      put(3, p.wears?.hair, 1);
      return;
    }
    const n = Math.floor(p.dye * 65536);
    const from = (list: readonly string[], a: number, none: number): string | undefined => ((n * a) % 97) / 97 < none ? undefined : list[Math.floor((((n * a) % 9973) / 9973) * list.length)];
    put(0, from(CLOTH, 7, 0.16), 1);
    put(1, from(TROUSERS, 13, 0.2), 1);
    put(2, from(HATS, 29, 0.25), 1);
    // Nobody of eighty has black hair.
    put(3, LOOKS[p.look].age > 60 ? (n % 3 ? undefined : "#b9b2a4") : from(HAIR, 31, 0.35), 1);
  }

  /** The lamps he stands under, less those that light the camera's man: they are in everybody's light already. */
  function light(f: Figure, p: Person, lit: V3 | undefined, all: boolean): void {
    if (o.lamps) {
      spot[0] = p.p[0];
      spot[1] = p.p[1] + (p.does === "sit" ? 0.5 : 1.3);
      spot[2] = p.p[2];
      o.lamps(spot, glow);
    }
    const m = f.bones.boneMatrices;
    for (let c = 0; c < 3; c++) {
      const want = o.lamps ? glow[c] - (lit ? lit[c] : 0) : 0;
      const { lit: was } = f.state;
      was[c] += (want - was[c]) * (all ? 1 : 0.4);
      m[LIT * 4 + c] = was[c];
    }
  }

  /** Out there everything tips with the water: the board as it lies, he half as much, and its nose is up because he sits on its tail. */
  function afloat(p: Person, s: number): void {
    tip.set(p.tilt[0], p.tilt[1], p.tilt[2]).normalize();
    lie.setFromUnitVectors(UP, tip);
    round.setFromAxisAngle(UP, p.yaw);
    if (o.boards && p.board) {
      let k = planks.get(p.id);
      if (!k) {
        const board = o.boards.make(p.board, { wet: "wet" });
        k = { board, deck: o.boards.deck(p.board)(0, SEAT), used: 0 };
        planks.set(p.id, k);
        group.add(board);
      }
      k.used = turn;
      const { board } = k;
      board.quaternion.copy(lie).multiply(round).multiply(nose);
      board.position.set(0, -k.deck, -SEAT).applyQuaternion(board.quaternion);
      board.position.x += p.p[0];
      board.position.y += p.p[1];
      board.position.z += p.p[2];
      board.updateMatrixWorld(true);
    }
    half.identity().slerp(lie, 0.45).multiply(round);
    size.setScalar(s);
    seat.set(p.p[0], p.p[1], p.p[2]);
    place.compose(seat, half, size);
  }

  function update(dt: number, list: readonly Person[], camera: THREE.Camera, lit?: V3): void {
    turn++;
    camera.getWorldPosition(eye);
    camera.getWorldDirection(ahead);
    for (const p of list) {
      let f = by.get(p);
      if (!f) {
        f = figure();
        f.who = p;
        by.set(p, f);
      }
      f.used = turn;
    }
    for (const [p, f] of by) {
      if (f.used === turn) continue;
      by.delete(p);
      f.who = null;
      f.id = "";
      f.mesh.visible = false;
      f.mesh.castShadow = false;
    }
    stats.triangles = stats.calls = stats.fine = stats.posed = 0;
    let shades = 0;
    let told = 7;
    props.begin();
    for (let n = 0; n < list.length; n++) {
      const p = list[n];
      const f = by.get(p) as Figure;
      const model = models[p.look % models.length];
      const { mesh, state } = f;
      if (f.id !== p.id || f.look !== p.look) {
        // Somebody else.
        Object.assign(state, makeState());
        f.id = p.id;
        f.look = p.look;
        f.fine = false;
        f.due = 0;
        f.wait = 0;
        dye(f, p);
        light(f, p, lit, true);
      } else if ((turn + n) % 6 === 0) light(f, p, lit, false);
      f.wait += dt;
      const s = p.tall * model.scale;
      const low = p.does === "sit" ? p.p[1] - p.seat : p.p[1];
      const c = Math.cos(p.yaw) * s;
      const e = Math.sin(p.yaw) * s;
      place.set(c, 0, e, p.p[0], 0, s, 0, low + model.sole * s, -e, 0, c, p.p[2], 0, 0, 0, 1);
      if (p.board) afloat(p, s);
      mesh.matrix.copy(place);
      mesh.matrixWorld.copy(place);
      const dx = p.p[0] - eye.x;
      const dy = low + 0.9 - eye.y;
      const dz = p.p[2] - eye.z;
      const far = Math.hypot(dx, dy, dz);
      if (p.ball) props.ball(p, far);
      const in1 = far < 3.5 || dx * ahead.x + dy * ahead.y + dz * ahead.z > 0.45 * far - 2;
      f.fine = n < tier.fine && far < tier.near + (f.fine ? 1.2 : 0);
      mesh.geometry = f.fine ? model.fine : model.plain;
      mesh.material = model.material;
      mesh.visible = in1;
      const cast = far < 14 && shades < tier.shade;
      if (cast) {
        shades++;
        told = (Math.imul(told, 31) + f.n) | 0;
      }
      mesh.castShadow = cast;
      if (cast) mesh.visible = true;
      if (!in1 && !cast) continue;
      if (in1) {
        stats.triangles += (mesh.geometry.index?.count ?? 0) / 3;
        stats.calls++;
        if (f.fine) stats.fine++;
      }
      // Far off three pictures out of four are the last one again.
      const every = far > 70 ? 4 : far > 40 ? 3 : far > 24 ? 2 : 1;
      if (!state.fresh && every > 1 && (turn + n) % every) {
        props.again(f.state, p, place, far);
        continue;
      }
      stats.posed++;
      puppet.pose(model.frame, p, state, Math.min(0.25, f.wait), view.calm);
      f.wait = 0;
      puppet.bones.write(f.bones.boneMatrices);
      f.bones.fresh = true;
      props.hold(state, p, puppet, model.frame, place, far);
    }
    props.end();
    for (const k of planks.values()) k.board.visible = k.used === turn;
    if (told !== casters) {
      casters = told;
      group.userData.casts = ((group.userData.casts as number | undefined) ?? 0) + 1;
    }
    stats.triangles += props.stats.triangles;
    stats.calls += props.stats.calls;
  }

  const view: PeopleView = {
    group,
    calm: false,
    stats,
    update,
    setQuality(q) {
      tier = TIERS[q];
    },
    dispose() {
      for (const f of figures) f.bones.dispose();
      for (const m of new Set(models)) {
        m.fine.dispose();
        m.plain.dispose();
        const { map, normalMap, roughnessMap } = m.material as THREE.MeshStandardMaterial;
        for (const t of [map, normalMap, roughnessMap]) t?.dispose();
        m.material.dispose();
      }
      props.dispose();
      for (const k of planks.values()) k.board.removeFromParent();
      planks.clear();
      group.removeFromParent();
      by.clear();
      figures.length = 0;
    },
  };
  return view;
}

// ---------------------------------------------------------------- the file --

const called = (o: THREE.Object3D): string => (typeof o.userData.name === "string" ? o.userData.name : o.name);

function read(scene: THREE.Object3D): Model[] {
  scene.updateMatrixWorld(true);
  const meshes: THREE.SkinnedMesh[] = [];
  scene.traverse((o) => {
    if ((o as THREE.SkinnedMesh).isSkinnedMesh) meshes.push(o as THREE.SkinnedMesh);
  });
  const done = new Map<THREE.Material, THREE.Material>();
  const dressed = (m: THREE.Material): THREE.Material => {
    let d = done.get(m);
    if (!d) {
      const s = m as THREE.MeshStandardMaterial;
      // The stand-in is no islander: he keeps the material he has.
      if (/folk/.test(called2(m)) || kindOf(m) === "folk") livingMaterial(s, "folk");
      colours(s);
      d = receives(dress(s), true);
      done.set(m, d);
    }
    return d;
  };
  const model = (fine: THREE.SkinnedMesh, plain: THREE.SkinnedMesh, node: THREE.Object3D | null, tall: number): Model => {
    const { bones } = fine.skeleton;
    const names = bones.map(called);
    const up = bones.map((b) => bones.indexOf(b.parent as THREE.Bone));
    const rest = new Float64Array(bones.length * 3);
    const m = new THREE.Matrix4();
    const v = new THREE.Vector3();
    // Where a bone is at rest is what its bind undoes.
    fine.skeleton.boneInverses.forEach((inv, i) => v.setFromMatrixPosition(m.copy(inv).invert()).toArray(rest, i * 3));
    const lid = bones[names.indexOf("lid_L")]?.userData.shut as number | undefined;
    const frame = frameOf(names, up, rest, lid ?? 30);
    for (const g of [fine.geometry, plain.geometry]) parts(g, frame);
    const sole = Number(node?.userData.sole);
    return { frame, fine: fine.geometry, plain: plain.geometry, material: dressed(fine.material as THREE.Material), sole: Number.isFinite(sole) ? sole : 0, scale: tall > 0 ? tall / 1.795 : 1 };
  };
  const own = LOOKS.map((l): Model | null => {
    const fine = meshes.find((m) => called(m) === `${l.id}_lod0`);
    if (!fine) return null;
    const plain = meshes.find((m) => called(m) === `${l.id}_lod1`) ?? fine;
    let node: THREE.Object3D | null = fine.skeleton.bones[0]?.parent ?? null;
    while (node && called(node) !== l.id) node = node.parent;
    return model(fine, plain, node, 0);
  });
  const there = LOOKS.map((_, i) => i).filter((i) => own[i]);
  if (there.length) {
    // One who is missing is stood in for by another, made as tall.
    return LOOKS.map((l, i) => {
      const j = there[(i * 5) % there.length];
      return own[i] ?? { ...(own[j] as Model), scale: l.tall / LOOKS[j].tall };
    });
  }
  // Not the people's file: whoever is in there stands for all of them, bigger and smaller.
  const one = meshes.find((m) => m.skeleton.bones.length > 30);
  if (!one) throw new Error("dyning: nobody in people.v1.glb");
  return LOOKS.map((l) => model(one, one, null, l.tall));
}
const called2 = (m: THREE.Material): string => (typeof m.userData.name === "string" ? m.userData.name : m.name);

/**
 * The fourth of a point's colours says what is there: 1 skin, a half hair,
 * and under 0.2 cloth: legs 0.05, top 0.10, apron 0.15, hat 0.19. A file
 * that only says "cloth" is told by height which piece it must be.
 */
function parts(g: THREE.BufferGeometry, f: Frame): void {
  const c = g.getAttribute("color") as THREE.BufferAttribute | undefined;
  const p = g.getAttribute("position");
  if (!c || c.itemSize < 4 || g.userData.dyParts) return;
  g.userData.dyParts = true;
  let told = false;
  for (let i = 0; i < c.count && !told; i++) told = c.getW(i) > 0.03 && c.getW(i) < 0.21;
  if (told) return;
  const hips = f.rest[f.kept[0] * 3 + 1];
  const chin = f.rest[f.kept[2] * 3 + 1] + 0.02;
  for (let i = 0; i < c.count; i++) {
    if (c.getW(i) > 0.21) continue;
    const y = p.getY(i);
    c.setW(i, y > chin ? 0.19 : y > hips + 0.02 ? 0.1 : y > f.ankle + 0.06 ? 0.05 : 0);
  }
  c.needsUpdate = true;
}

/** Cloth and hair in the colours that lie behind the bones: the folds, the stripes and the prints stay, told as lighter and darker. */
function colours(m: THREE.MeshStandardMaterial): void {
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (s, r) => {
    before?.call(m, s, r);
    s.vertexShader = s.vertexShader.replace("#include <common>", "#include <common>\nvarying vec4 vDyDye; varying vec3 vDyLit;").replace(
      "#include <color_vertex>",
      `#include <color_vertex>
  vDyDye = vec4(0.0); vDyLit = vec3(0.0);
  #ifdef USE_SKINNING
    vDyLit = texelFetch(boneTexture, ivec2(8, 15), 0).rgb;
  #endif
  #if defined( USE_SKINNING ) && defined( USE_COLOR_ALPHA )
  { int n = color.a < 0.025 ? -1 : color.a < 0.075 ? 1 : color.a < 0.125 ? 0 : color.a < 0.17 ? -1 : color.a < 0.25 ? 2 : color.a < 0.75 ? 3 : -1;
    if (n >= 0) { vDyDye = texelFetch(boneTexture, ivec2(12 + n, 15), 0); if (n == 3) vDyDye.a *= 0.999; } }
  #endif`,
    ).replace(
      "#include <project_vertex>",
      `#include <project_vertex>
  #if defined( USE_SKINNING ) && defined( USE_COLOR_ALPHA )
  { // When he bends, his back comes through his shirt and the shirt through the apron. What is worn under something
    // is told to the depth as a little farther off than it is: that never shows, and the holes are gone.
    float under = color.a > 0.75 ? 0.06 * (1.0 - clamp(skinMatrix[0][3], 0.0, 1.0)) : color.a > 0.025 && color.a < 0.075 ? 0.045 : color.a >= 0.075 && color.a < 0.125 ? 0.018 : 0.0;
    float z = mvPosition.z - under;
    gl_Position.z = (projectionMatrix[2][2] * z + projectionMatrix[3][2]) * mvPosition.z / z; }
  #endif`,
    );
    s.fragmentShader = s.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec4 vDyDye; varying vec3 vDyLit;").replace(
      "#include <lights_fragment_maps>",
      `#include <lights_fragment_maps>
  // From all sides, softly, as they light the walls.
  irradiance = max(irradiance + vDyLit * PI * mix(0.5, 0.7, normal.y * 0.5 + 0.5), vec3(0.0));`,
    ).replace(
      "#include <alphamap_fragment>",
      `#include <alphamap_fragment>
  #ifdef USE_MAP
  if (vDyDye.a > 0.01) {
    const vec3 W = vec3(0.30, 0.55, 0.15);
    float own = dot(texture2D(map, vMapUv).rgb, W);
    float all = max(dot(textureLod(map, vMapUv, 5.0).rgb, W), 0.02);
    diffuseColor.rgb = mix(diffuseColor.rgb, vDyDye.rgb * clamp(own / all, 0.35, 1.7), min(vDyDye.a, 1.0));
  }
  #endif`,
    );
  };
  const key = m.customProgramCacheKey;
  const had = before ? before.toString().length : 0;
  m.customProgramCacheKey = () => `${key ? key.call(m) : ""}|dy-dye${had}`;
}
