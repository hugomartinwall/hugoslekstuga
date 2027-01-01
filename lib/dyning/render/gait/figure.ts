/**
 * One body for the sea and for the land.
 *
 * On the board the surfing moves him (ride.ts), off it the walk does (walk.ts),
 * and both write to the same bones. Between the two nothing is switched: how he
 * stood a moment ago, in the world, is what the other one goes on from.
 *
 * `group` holds `ride`, and that the board and the body. Surfing, `group` lies on
 * the water as the board does and what is in it is told from there. On land it is
 * where he stands, turned like the world.
 */
import * as THREE from "three";
import { boardOf } from "../../content/boards";
import type { Solid } from "../../land/solid";
import type { BoardId, Frame, Look, RiderPose } from "../../types";
import type { Boards } from "../boards";
import { createWardrobe, type Wardrobe } from "../skin";
import { createCarry, type Shape } from "./carry";
import { KEPT, unpackMoves, type Clip, type Moves } from "./clips";
import type { Ground } from "./feet";
import { BOARD_LIT, BODY_IS, BODY_LIT, RIPPLES, deckMap, halfWidth, oneMesh, surface } from "./look";
import { createRide, type Deck } from "./ride";
import { createRig, makeSmall, num, smooth } from "./rig";
import { Going, Turning } from "./settle";
import { createHangers, Leash } from "./soft";
import { FLOATS, createWalk } from "./walk";

/** Where the leash is tied to the old board, m behind the middle. */
const PLUG_Z = -0.88;

export type Parts = {
  /** man.v1.glb, or the first surfer (surfer.v1.glb), who brings his board with him. */
  man: { scene: THREE.Object3D };
  boards?: Boards | null;
  /** moves.v1.bin as it came, or unpacked. Without it he stands. */
  moves?: ArrayBuffer | Moves | null;
};

export type FigureOptions = {
  reducedMotion?: () => boolean;
  bank?: number;
  /** What there is to stand on. Can come later: see `setGround`. */
  ground?: Solid | Ground | null;
};

export type Figure = {
  group: THREE.Group;
  body: THREE.SkinnedMesh;
  board(): THREE.Object3D;
  /** On the board, `group` having been put on the water by whoever calls. */
  surf(dt: number, pose: RiderPose, time: number): void;
  /** All of a frame: puts itself where he is. */
  update(dt: number, frame: Frame): void;
  /** The camera is inside him: nothing is drawn of him, nor of what he has in his arm. */
  hide(gone: boolean): void;
  wear(look: Look): void;
  /** The rest of his clothes has come (wear.v1.glb). Gives the new meshes: their materials want dressing. */
  more(gltf: { scene: THREE.Object3D }, fine?: boolean): readonly THREE.SkinnedMesh[];
  setBoard(id: BoardId): void;
  setGround(g: Solid | Ground | null): void;
  setBoardArt(canvas: HTMLCanvasElement): void;
  dispose(): void;
};

/** When there is no library: one picture of him standing, whatever is asked for. */
function standing(): Moves {
  const q = new Float32Array(KEPT.length * 4);
  KEPT.forEach((n, i) => {
    q[i * 4 + 3] = 1;
    if (n.startsWith("upperarm")) {
      const a = (n.endsWith("L") ? -1 : 1) * 0.62;
      q[i * 4 + 2] = Math.sin(a / 2);
      q[i * 4 + 3] = Math.cos(a / 2);
    }
  });
  const one: Clip = { name: "idle", n: 1, loop: true, seconds: 4, speed: 0, metres: 1, duty: 1, arms: "", whole: false, fist: "", q, h: new Float32Array([0, 0.93, 0]), down: new Uint8Array([3]) };
  return { leg: 0.837, all: new Map([["idle", one]]), get: () => one };
}

const isSolid = (g: Solid | Ground): g is Solid => typeof g !== "function";

export function createFigure(parts: Parts, opts: FigureOptions = {}): Figure {
  const calm = opts.reducedMotion ?? (() => false);
  const { scene } = parts.man;

  // ---- the parts
  let old: THREE.SkinnedMesh | null = null;
  scene.traverse((o) => {
    if ((o as THREE.SkinnedMesh).isSkinnedMesh && !old) old = o as THREE.SkinnedMesh;
  });
  const boardNode = scene.getObjectByName("board");
  if (!old) throw new Error("dyning: there is no body in the surfer's file");
  let ownBoard = boardNode ? oneMesh(boardNode) : null;
  if (ownBoard) ownBoard.name = "board";

  const group = new THREE.Group();
  group.name = "surfer";
  /** Board and body together: what the rail rolls, what still turns after a landing, and what slides home after a fall. */
  const ride = new THREE.Group();
  const figure = new THREE.Group();
  group.add(ride);
  ride.add(figure);

  // The first surfer has one mesh with everything on it. The new man has a wardrobe.
  const kit: Wardrobe | null = boardNode ? null : createWardrobe(parts.man);
  const meshes: readonly THREE.SkinnedMesh[] = kit ? kit.meshes : [old];
  const skin = meshes[0];
  const { skeleton } = skin;
  const rig = createRig(scene, "the surfer's file");
  const { bone, at, restP, restQ, Q, P, place } = rig;
  figure.add(bone[at.hips]);
  bone[at.hips].position.copy(restP[at.hips]);
  bone[at.hips].quaternion.copy(restQ[at.hips]);
  for (const m of meshes) {
    figure.add(m);
    m.position.set(0, 0, 0);
    m.quaternion.identity();
    m.scale.set(1, 1, 1);
  }
  figure.updateMatrixWorld(true);
  for (const m of meshes) {
    m.bind(skeleton, new THREE.Matrix4());
    // The body leaves its rest-pose bounds as soon as it moves.
    m.frustumCulled = false;
    m.castShadow = true;
    m.receiveShadow = true;
  }
  if (!kit) {
    for (const m of [skin.material].flat()) {
      // The clothes are seen from both sides, but only their far side throws the
      // shadow: with both, the lit side would come out in stripes.
      m.shadowSide = THREE.BackSide;
      surface(m, "body", { lights_physical_pars_fragment: RIPPLES, lights_physical_fragment: BODY_IS, lights_fragment_end: BODY_LIT });
    }
  }

  // ---- the board
  /** Whatever board there is hangs in here, so that nobody has to know which. */
  const plank = new THREE.Group();
  plank.name = "plank";
  const made = new Map<BoardId, THREE.Object3D>();
  let deck: Deck & Shape;
  if (parts.boards) {
    if (ownBoard) {
      ownBoard.geometry.dispose();
      for (const m of [ownBoard.material].flat()) m.dispose();
      ownBoard.removeFromParent();
      ownBoard = null;
    }
    ride.add(plank);
    deck = deckOf("gamla", parts.boards);
  } else if (ownBoard) {
    ownBoard.castShadow = ownBoard.receiveShadow = true;
    for (const m of [ownBoard.material].flat()) surface(m, "board", { lights_physical_pars_fragment: RIPPLES, lights_fragment_end: BOARD_LIT });
    ride.add(ownBoard);
    deck = { top: deckMap(ownBoard), half: halfWidth(ownBoard), plug: PLUG_Z, thick: 0.064 };
  } else {
    // Nobody has brought one: he stands on air, as high as a board would be.
    ride.add(plank);
    deck = { top: () => 0.06, half: () => 0.26, plug: PLUG_Z, thick: 0.064 };
  }
  const board: THREE.Object3D = ownBoard ?? plank;
  /** He has put it down somewhere, or left it. */
  let left = false;

  function deckOf(id: BoardId, kitOf: Boards): Deck & Shape {
    const { size } = boardOf(id);
    return { top: kitOf.deck(id), half: kitOf.half(id), plug: size.plug, thick: size.thick };
  }

  // ---- what moves them
  const hangers = createHangers(rig);
  const leash = new Leash(deck.top, deck.half);
  group.add(leash.mesh);
  const riding = (): ReturnType<typeof createRide> => createRide(rig, { group, ride, board, hangers, leash }, deck, { calm, bank: opts.bank ?? 0 });
  let surfing = riding();
  let floor: Ground | null = null;
  const setGround = (g: Solid | Ground | null): void => {
    floor = !g ? null : isSolid(g) ? (x, y, z, drop, out) => g.floor(x, y, z, drop, out) : g;
  };
  setGround(opts.ground ?? null);
  const library = parts.moves instanceof ArrayBuffer ? unpackMoves(parts.moves) : (parts.moves ?? standing());
  const walking = (): ReturnType<typeof createWalk> => createWalk(rig, library, { calm, ground: () => floor, lift: () => kit?.lift ?? 0 });
  let walk = walking();
  let carry = createCarry(rig, walk, deck);

  // ---- from the one to the other
  /** Everything but what swings by itself. */
  const firm = Object.keys(at).filter((n) => !/^(hair|cuff|hem)/.test(n));
  const own = firm.map((n) => at[n]);
  /** The quickest each may turn on its way, radians a second: his back and his neck are two joints each. */
  const quick = firm.map((n) => (/^(spine|chest|neck|head)$/.test(n) ? 9 : 19));
  const cross = { left: 0, joint: firm.map(() => new Turning()), hips: new Going(0.4, 900) };
  /** How he was shown the last two times: turns and hips against the world. */
  const shown = { q: Q.map(() => new THREE.Quaternion()), was: Q.map(() => new THREE.Quaternion()), hips: new THREE.Vector3(), hipsWas: new THREE.Vector3(), n: 0, dt: 1 / 60 };
  let mode: "surf" | "foot" | null = null;
  const gq = new THREE.Quaternion();
  const q0 = new THREE.Quaternion();
  const q1 = new THREE.Quaternion();
  const v0 = new THREE.Vector3();
  const v1 = new THREE.Vector3();
  const ax = new THREE.Vector3();
  const ay = new THREE.Vector3();
  const az = new THREE.Vector3();
  const m0 = new THREE.Matrix4();
  const down = new THREE.Vector3();
  const wind = new THREE.Vector3();
  const velWas = new THREE.Vector3();
  const NONE = new THREE.Quaternion();

  function remember(dt: number): void {
    gq.copy(group.quaternion).multiply(ride.quaternion);
    for (const i of own) {
      shown.was[i].copy(shown.q[i]);
      shown.q[i].copy(gq).multiply(Q[i]);
    }
    shown.hipsWas.copy(shown.hips);
    shown.hips.copy(P[at.hips]).applyQuaternion(ride.quaternion).add(ride.position).applyQuaternion(group.quaternion).add(group.position);
    shown.n++;
    if (dt > 0) shown.dt = dt;
  }
  /** How a bone was turning against the one it hangs from, radians a second, in the axes of that one. */
  function spinOf(name: string, out: THREE.Vector3): THREE.Vector3 {
    const i = at[name];
    const up = nextUp(name);
    if (shown.n < 2) return out.set(0, 0, 0);
    const now = up < 0 ? q0.copy(shown.q[i]) : q0.copy(shown.q[up]).invert().multiply(shown.q[i]);
    const then = up < 0 ? q1.copy(shown.was[i]) : q1.copy(shown.was[up]).invert().multiply(shown.was[i]);
    now.multiply(then.invert());
    const s = now.w < 0 ? -1 : 1;
    const l = Math.hypot(now.x, now.y, now.z);
    if (l < 1e-7) return out.set(0, 0, 0);
    const k = (s * 2 * Math.atan2(l, Math.abs(now.w))) / l / Math.max(1e-3, shown.dt);
    return out.set(now.x * k, now.y * k, now.z * k).clampLength(0, 20);
  }
  /** The bone above, among those that are kept in the library. */
  const nextUp = (name: string): number => {
    let b: THREE.Object3D | null = bone[at[name]].parent;
    while (b && b !== figure) {
      if (KEPT.includes(b.name)) return at[b.name];
      b = b.parent;
    }
    return -1;
  };

  /** Just after ride.ts has said how he stands: as far from there as he still is. */
  function crossing(dt: number): void {
    if (cross.left <= 0) return;
    cross.left -= dt;
    gq.copy(group.quaternion).multiply(ride.quaternion);
    const inv = q1.copy(gq).invert();
    own.forEach((i, k) => {
      const up = rig.parent[i];
      const raw = q0;
      if (up < 0) raw.copy(gq).multiply(Q[i]);
      else raw.copy(rawQ[up]).invert().multiply(Q[i]);
      rawQ[i].copy(Q[i]);
      const now = cross.joint[k].to(raw, dt, 0.28, false, true, quick[k]);
      if (up < 0) Q[i].copy(inv).multiply(now);
      else Q[i].copy(Q[up]).multiply(now);
    });
    v0.copy(P[at.hips]).applyQuaternion(ride.quaternion).add(ride.position).applyQuaternion(group.quaternion).add(group.position);
    v0.copy(cross.hips.to(v0, dt, 0.26, false)).sub(group.position).applyQuaternion(q0.copy(group.quaternion).invert()).sub(ride.position);
    P[at.hips].copy(v0.applyQuaternion(q0.copy(ride.quaternion).invert()));
    for (const i of own) if (i !== at.hips) place(i);
  }
  const rawQ = Q.map(() => new THREE.Quaternion());

  function surf(dt: number, pose: RiderPose, time: number): void {
    if (mode === "foot") {
      surfing.begin();
      // If he has been taken to a wave from somewhere else, there is no way between the two: he stands on it.
      cross.left = shown.hips.distanceTo(group.position) < 3 ? 0.6 : 0;
    }
    if (mode === "foot" && cross.left > 0) {
      // Every joint goes on from where it was: the first want is a change of mind.
      own.forEach((i, k) => {
        const up = rig.parent[i];
        q0.copy(shown.q[i]);
        if (up >= 0) q0.premultiply(q1.copy(shown.q[up]).invert());
        cross.joint[k].from(q0, null);
      });
      v0.subVectors(shown.hips, shown.hipsWas).multiplyScalar(1 / Math.max(1e-3, shown.dt));
      cross.hips.from(shown.hips, shown.n > 1 ? v0 : null);
    }
    leash.mesh.visible = true;
    mode = "surf";
    const h = num(dt, 0, 0.1);
    surfing.update(dt, pose, time, () => {
      face(h, pose);
      crossing(h);
    });
  }

  /** What only the new man has: thumbs, eyelids, a jaw. ride.ts knows nothing of them. */
  const small = makeSmall();
  let blinkAt = 3;
  let blinks = 0;
  function face(dt: number, p: RiderPose): void {
    blinkAt -= dt;
    // Spray in his eyes: more often when it is wild.
    if (blinkAt < -0.13) blinkAt = 1.8 + 2.6 * (0.5 + 0.5 * Math.sin(++blinks * 12.9898));
    small.shut = blinkAt < 0 ? Math.sin((Math.PI * -blinkAt) / 0.13) : p.mode === "fall" ? 0.9 : 0.12;
    small.jaw = 9 * num(p.joy, 0, 1) + (p.mode === "fall" ? 0 : 4 * num(p.wobble, 0, 1));
    const held = num(p.grab, 0, 1);
    small.thumb[0] = 0.2 + 0.1 * num(p.crouch, 0, 1);
    small.thumb[1] = 0.2 + 0.6 * held;
    small.eyeX = -8 * num(p.turn, -1, 1);
    small.eyeY = 0;
    rig.small(small);
    kit?.mood(num(p.joy, 0, 1), Math.max(num(p.wobble, 0, 1), p.mode === "fall" ? 0.8 : 0.35 * num(p.barrel, 0, 1)));
  }


  function placeRider(frame: Frame): void {
    const r = frame.rider;
    az.set(r.forward[0], r.forward[1], r.forward[2]);
    ay.set(r.up[0], r.up[1], r.up[2]);
    ax.crossVectors(ay, az).normalize();
    ay.crossVectors(az, ax);
    group.position.set(r.pos[0], r.pos[1], r.pos[2]);
    group.quaternion.setFromRotationMatrix(m0.makeBasis(ax, ay, az));
  }

  /** The board's place against the world, as ride.ts left it. */
  function boardAt(p: THREE.Vector3, q: THREE.Quaternion): void {
    p.copy(board.position).applyQuaternion(ride.quaternion).add(ride.position).applyQuaternion(group.quaternion).add(group.position);
    q.copy(group.quaternion).multiply(ride.quaternion).multiply(board.quaternion);
  }

  function walkOn(dt: number, frame: Frame): void {
    const { man } = frame;
    if (mode === "surf") {
      boardAt(v0, q0);
      carry.from(v0, q0);
      v1.set(num(man.pos[0], -1e6, 1e6), num(man.pos[1], -1e6, 1e6), num(man.pos[2], -1e6, 1e6));
      // If he has been put down somewhere else meanwhile, he starts afresh there.
      if (shown.n > 1 && shown.hips.distanceTo(v1) < 3) {
        for (const i of own) Q[i].copy(shown.q[i]);
        P[at.hips].copy(shown.hips).sub(v1);
        for (const i of own) if (i !== at.hips) place(i);
        walk.from(v1, num(man.yaw, -1e6, 1e6), (n) => spinOf(n, ax));
      } else walk.forget();
      velWas.set(num(man.vel[0], -90, 90), num(man.vel[1], -90, 90), num(man.vel[2], -90, 90));
    }
    if (mode !== "foot") {
      ride.position.set(0, 0, 0);
      ride.quaternion.identity();
      group.quaternion.identity();
      leash.mesh.visible = false;
      cross.left = 0;
    }
    mode = "foot";
    const { pose } = man;
    // Getting on it or off, whose it is changes on the way; he holds it as long as the game says.
    const swims = pose.move === "swim" || pose.move === "under";
    walk.update(dt, man, carry.hold, frame.board ?? null);
    carry.update(num(dt, 0, 0.1), frame.board ?? null, pose.carry, swims ? FLOATS : null, pose.gesture);
    const g = pose.gesture?.name;
    kit?.mood(
      // He is on holiday: with his mouth as the model has it he looked as if somebody had taken his board.
      g === "cheer" || g === "wave" || g === "talk" ? 1 : pose.flip !== 0 ? 0.5 : 0.36,
      Math.max(smooth(6, 14, num(pose.shock, 0, 60)), pose.move === "mantle" || pose.move === "hang" ? 0.6 : 0, smooth(0.5, 1, num(pose.puff, 0, 1)) * 0.6),
    );
    group.position.copy(walk.origin);
    board.position.copy(carry.p).sub(walk.origin);
    board.quaternion.copy(carry.q);
    // Hair and hems: what pulls at them is the earth and every change of his speed.
    const h = Math.max(1e-3, num(dt, 0, 0.1));
    v0.set(num(man.vel[0], -90, 90), num(man.vel[1], -90, 90), num(man.vel[2], -90, 90));
    const wet = man.pose.move === "under" || man.pose.move === "swim";
    down.subVectors(velWas, v0).multiplyScalar(1 / h / 9.8).clampLength(0, 3);
    down.y += wet ? 0.1 : -1;
    velWas.copy(v0);
    const t = num(frame.time, -1e7, 1e7);
    wind.copy(v0).negate().multiplyScalar(wet ? 1.6 : 1).clampLength(0, 22);
    const s = wind.length() * (calm() ? 0.25 : 1);
    wind.x += (s * 0.22 + 0.5) * Math.sin(t * 9.1 + 0.6 * Math.sin(t * 2.3));
    wind.y += s * 0.2 * Math.sin(t * 12.7);
    wind.z += (s * 0.22 + 0.4) * Math.sin(t * 7.7 + 1.4);
    if (shown.n > 1 && shown.hips.distanceTo(v1.copy(P[at.hips]).add(walk.origin)) > 2.4 + 40 * h) hangers.reset();
    hangers.step(NONE, down, wind, h);
  }

  /**
   * Is every part of him somewhere? What moves him makes each frame from the
   * one before, so a single number that is none, wherever it came from, would
   * stay in him for good, and nobody sees a man who is nowhere. Then he is
   * made afresh, all that remembers with him: a jolt, once.
   */
  function isSomewhere(): boolean {
    let sum = 0;
    for (const o of [ride, board]) sum += o.position.x + o.position.y + o.position.z + o.quaternion.x + o.quaternion.y + o.quaternion.z + o.quaternion.w;
    for (let i = 0; i < Q.length; i++) sum += Q[i].x + Q[i].y + Q[i].z + Q[i].w + P[i].x + P[i].y + P[i].z;
    return Number.isFinite(sum);
  }
  function afresh(): void {
    Q.forEach((q, i) => {
      q.identity();
      P[i].copy(restP[i]);
    });
    for (const o of [ride, board]) {
      o.position.set(0, 0, 0);
      o.quaternion.identity();
    }
    hangers.reset();
    leash.reset();
    surfing = riding();
    walk = walking();
    carry = createCarry(rig, walk, deck);
    velWas.set(0, 0, 0);
    cross.left = shown.n = 0;
    mode = null;
  }
  /** One frame of him, and once more from nothing if it came to nothing. */
  function show(frame: () => void, dt: number): void {
    frame();
    if (!isSomewhere()) {
      afresh();
      frame();
    }
    rig.write();
    remember(num(dt, 0, 0.1));
  }

  /** The sea runs off him and off his board in half a minute. `land`: 1 when it lies round them, and not the sea: the light that comes back from below is another. */
  const dressed = (dt: number, wet: number, land: number): void => {
    kit?.update(wet, dt, land);
    parts.boards?.wet(wet, dt, land);
  };
  let id: BoardId | null = null;

  function setBoard(next: BoardId): void {
    if (next === id || !parts.boards) return;
    id = next;
    let b = made.get(next);
    if (!b) made.set(next, (b = parts.boards.make(next, { wet: "his", near: true })));
    plank.clear();
    plank.add(b);
    deck = deckOf(next, parts.boards);
    surfing.setDeck(deck);
    carry.setShape(deck);
  }
  if (parts.boards) setBoard("gamla");

  return {
    group,
    body: skin,
    board: () => board,
    surf(dt, pose, time) {
      show(() => surf(dt, pose, time), dt);
    },
    update(dt, frame) {
      if (frame.board && parts.boards) setBoard(frame.board.id);
      left = frame.mode === "foot" && frame.board.at !== "arm";
      if (frame.mode === "foot") {
        show(() => walkOn(dt, frame), dt);
        dressed(num(dt, 0, 0.1), num(frame.man.pose.wet, 0, 1), /^(swim|under)$/.test(frame.man.pose.move) ? 0 : 1);
      } else {
        show(() => {
          placeRider(frame);
          surf(dt, frame.rider.pose, frame.time);
        }, dt);
        dressed(num(dt, 0, 0.1), 1, 0);
      }
    },
    hide(gone) {
      figure.visible = !gone;
      board.visible = !gone || left;
    },
    wear(look) {
      kit?.wear(look);
    },
    more(gltf, fine) {
      return kit?.more(gltf, fine) ?? [];
    },
    setBoard,
    setGround,
    setBoardArt(canvas) {
      if (!ownBoard) return;
      const mats = Array.isArray(ownBoard.material) ? ownBoard.material : [ownBoard.material];
      const top = mats.find((m) => m.name === "deck") as THREE.MeshStandardMaterial | undefined;
      if (!top) return;
      top.map?.dispose();
      const art = new THREE.CanvasTexture(canvas);
      art.colorSpace = THREE.SRGBColorSpace;
      art.anisotropy = 8;
      top.map = art;
      top.color.set(0xffffff);
      top.needsUpdate = true;
    },
    dispose() {
      const mine: THREE.Mesh[] = kit ? [] : [skin];
      if (ownBoard) mine.push(ownBoard);
      for (const m of mine) {
        m.geometry.dispose();
        for (const mat of Array.isArray(m.material) ? m.material : [m.material]) {
          const std = mat as THREE.MeshStandardMaterial;
          std.map?.dispose();
          std.roughnessMap?.dispose();
          std.metalnessMap?.dispose();
          mat.dispose();
        }
      }
      kit?.dispose();
      leash.mesh.geometry.dispose();
      (leash.mesh.material as THREE.Material).dispose();
      skeleton.dispose();
      group.removeFromParent();
    },
  };
}

