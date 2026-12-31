/**
 * Who stands in whose shadow on land.
 *
 * Three pictures of how far the light gets, taken from where it comes from:
 *
 *   near   what moves (him, his board, people), a few metres round him, every frame
 *   wide   what stands (houses, stalls, trees), 45 m round him, taken again when he has walked on or the sun has
 *   far    the same for the whole town, coarse, when the sun has moved
 *
 * A material asks `dyCast(P, N)` how much of the sun is left at a place.
 * The edge of a shadow is sharp where it begins and softer the further away
 * the thing is that throws it, as the sun is not a point. The pictures lie
 * on a grid that stays where it is when he walks, so no edge crawls.
 *
 * The hills throw theirs another way: dyShade in terrain.ts. And the shadow
 * he throws on himself and his board is three's own (stage.ts).
 */
import * as THREE from "three";
import type { Light, QualityTier, V3 } from "../types";

type Name = "near" | "wide" | "far";

/** A sampler that compares wants a texture that can be compared with, also while there is none. */
const blank = new THREE.DepthTexture(1, 1, THREE.UnsignedIntType);
blank.compareFunction = THREE.LessEqualCompare;
blank.needsUpdate = true;

/** Every material that receives shadows shares these. x of How: 0 there is no such picture (yet), 1 there is. y: metres a pixel. z: metres from its front to its back. w: 1 / pixels a side. */
export const SHADOW = {
  uCastNear: { value: blank as THREE.Texture },
  uCastWide: { value: blank as THREE.Texture },
  uCastFar: { value: blank as THREE.Texture },
  /** The same distance as a colour: what can be read as a number, to see how far off the thing is. */
  uCastWideDeep: { value: null as THREE.Texture | null },
  uCastNearAt: { value: new THREE.Matrix4() },
  uCastWideAt: { value: new THREE.Matrix4() },
  uCastFarAt: { value: new THREE.Matrix4() },
  uCastNearHow: { value: new THREE.Vector4(0, 0.01, 40, 1 / 1024) },
  uCastWideHow: { value: new THREE.Vector4(0, 0.045, 400, 1 / 2048) },
  uCastFarHow: { value: new THREE.Vector4(0, 0.18, 900, 1 / 2048) },
  /** 1: the edges are looked at closely. 0: four looks and that is it. */
  uCastFine: { value: 1 },
} satisfies Record<string, THREE.IUniform>;

/**
 *   float dyCast(vec3 P, vec3 N)        how much of the sun (or the moon) reaches place P of the world: 0..1
 *   float dyCastStill(vec3 P, vec3 N)   the same without what moves: for himself, who has three's own shadow map for that
 * N is the way the surface itself faces, before any relief. Needs uSunDir (AIR_GLSL). Ask only where the sun could shine:
 * dot(N, uSunDir) > 0.
 */
export const SHADOW_GLSL = /* glsl */ `
#ifndef DY_CAST
#define DY_CAST
uniform highp sampler2DShadow uCastNear; uniform highp sampler2DShadow uCastWide; uniform highp sampler2DShadow uCastFar; uniform highp sampler2D uCastWideDeep;
uniform mat4 uCastNearAt; uniform mat4 uCastWideAt; uniform mat4 uCastFarAt; uniform vec4 uCastNearHow; uniform vec4 uCastWideHow; uniform vec4 uCastFarHow; uniform float uCastFine;
float dyCastDeep(vec2 at) { return dot(textureLod(uCastWideDeep, at, 0.0), vec4(0.99609375, 0.0038909912109375, 1.5199184417724609e-5, 5.9604644775390625e-8)); }
/** Round about a place, and none of them behind another whichever way one looks along them: so no edge falls between two rows. */
const vec2 DY_CAST_ROUND[16] = vec2[16](
  vec2(0.217, 0.119), vec2(-0.416, 0.103), vec2(0.307, -0.461), vec2(0.100, 0.647),
  vec2(-0.580, -0.464), vec2(0.819, -0.055), vec2(-0.616, 0.645), vec2(0.020, -0.958),
  vec2(0.673, 0.767), vec2(-1.072, -0.117), vec2(0.914, -0.671), vec2(-0.231, 1.164),
  vec2(-0.642, -1.058), vec2(1.235, 0.360), vec2(-1.195, 0.589), vec2(0.500, -1.284));
float dyCastEdge(vec2 q) { vec2 e = abs(q - 0.5) * 2.0; return 1.0 - smoothstep(0.88, 0.99, max(e.x, e.y)); }
float dyCastStill(vec3 P, vec3 N) {
  // A step off the wall, more of it the more the light grazes: or a wall would shade itself.
  float graze = 1.0 - clamp(dot(N, uSunDir), 0.0, 1.0);
  float in1 = 0.0; float lit = 1.0;
  if (uCastWideHow.x > 0.0) {
    vec3 q = (uCastWideAt * vec4(P + N * uCastWideHow.y * (0.7 + 1.6 * graze), 1.0)).xyz;
    in1 = dyCastEdge(q.xy);
    if (in1 > 0.0) {
      float px = uCastWideHow.w; float r = 1.0; bool ask = true;
      if (uCastFine > 0.5) {
        // Five looks round about: is there anything in the way at all, and how far off is it? As far out as the softest edge goes, or it would be cut off there.
        float reach = 5.4 * px; vec4 d = vec4(dyCastDeep(q.xy + vec2(reach, 0.4 * px)), dyCastDeep(q.xy + vec2(-reach, -0.4 * px)), dyCastDeep(q.xy + vec2(-0.4 * px, reach)), dyCastDeep(q.xy + vec2(0.4 * px, -reach))); float c = dyCastDeep(q.xy);
        vec4 on = step(d, vec4(q.z - 1e-5)); float n = dot(on, vec4(1.0)) + step(c, q.z - 1e-5);
        if (n < 0.5) ask = false;
        else {
          float off = (q.z - (dot(d, on) + c * step(c, q.z - 1e-5)) / n) * uCastWideHow.z;
          r = clamp(off * 0.026 / uCastWideHow.y, 0.75, 3.1);
        }
      }
      if (ask) {
        // First round the rim. Where that is all light or all shade, so is what lies inside it.
        bool soft = uCastFine > 0.5 && r > 0.9; float s = r * px, a = soft ? 1.0 : 0.5;
        lit = 0.25 * (textureLod(uCastWide, vec3(q.xy + vec2(-a, -a) * s, q.z), 0.0) + textureLod(uCastWide, vec3(q.xy + vec2(a, -a) * s, q.z), 0.0)
          + textureLod(uCastWide, vec3(q.xy + vec2(-a, a) * s, q.z), 0.0) + textureLod(uCastWide, vec3(q.xy + vec2(a, a) * s, q.z), 0.0));
        if (soft) lit = 0.5 * lit + 0.125 * (textureLod(uCastWide, vec3(q.xy + vec2(1.4, 0.0) * s, q.z), 0.0) + textureLod(uCastWide, vec3(q.xy + vec2(-1.4, 0.0) * s, q.z), 0.0)
          + textureLod(uCastWide, vec3(q.xy + vec2(0.0, 1.4) * s, q.z), 0.0) + textureLod(uCastWide, vec3(q.xy + vec2(0.0, -1.4) * s, q.z), 0.0));
        if (soft && lit > 0.002 && lit < 0.998) {
          // If not, this is the edge. With so few looks the picture's own squares would show in it, as a flight of steps.
          lit = 0.0;
          for (int i = 0; i < 16; i++) lit += textureLod(uCastWide, vec3(q.xy + DY_CAST_ROUND[i] * s, q.z), 0.0);
          lit *= 0.0625;
        }
      }
    }
  }
  if (in1 < 1.0 && uCastFarHow.x > 0.0) {
    vec3 q = (uCastFarAt * vec4(P + N * uCastFarHow.y * (1.0 + 1.6 * graze), 1.0)).xyz; float in2 = dyCastEdge(q.xy);
    if (in2 > 0.0) {
      float s = uCastFarHow.w * 0.6;
      float far_ = 0.25 * (textureLod(uCastFar, vec3(q.xy + vec2(-s, -s), q.z), 0.0) + textureLod(uCastFar, vec3(q.xy + vec2(s, -s), q.z), 0.0)
        + textureLod(uCastFar, vec3(q.xy + vec2(-s, s), q.z), 0.0) + textureLod(uCastFar, vec3(q.xy + vec2(s, s), q.z), 0.0));
      lit = mix(mix(1.0, far_, in2), lit, in1);
    } else lit = mix(1.0, lit, in1);
  }
  return lit;
}
float dyCastMoves(vec3 P, vec3 N) {
  if (uCastNearHow.x <= 0.0) return 1.0;
  float graze = 1.0 - clamp(dot(N, uSunDir), 0.0, 1.0);
  vec3 q = (uCastNearAt * vec4(P + N * uCastNearHow.y * (1.0 + 1.6 * graze), 1.0)).xyz; float inside = dyCastEdge(q.xy);
  if (inside <= 0.0) return 1.0;
  float s = uCastNearHow.w * 0.8;
  float sum = textureLod(uCastNear, vec3(q.xy + vec2(-s, -s), q.z), 0.0) + textureLod(uCastNear, vec3(q.xy + vec2(s, -s), q.z), 0.0)
    + textureLod(uCastNear, vec3(q.xy + vec2(-s, s), q.z), 0.0) + textureLod(uCastNear, vec3(q.xy + vec2(s, s), q.z), 0.0);
  return mix(1.0, sum * 0.25, inside);
}
float dyCast(vec3 P, vec3 N) {
  float lit = dyCastStill(P, N);
  return lit > 0.004 ? lit * dyCastMoves(P, N) : lit;
}
#endif
`;

/**
 * For a stock material that `dress` (light.ts) has been given already: the sun on it is what the houses leave of it. `moves`: the
 * shadows of what moves fall on it too. Call once, after dress and before it is first drawn.
 */
export function receives<M extends THREE.Material>(m: M, moves = false): M {
  const before = m.onBeforeCompile;
  m.onBeforeCompile = (shader, renderer) => {
    before?.call(m, shader, renderer);
    Object.assign(shader.uniforms, SHADOW);
    // The side one sees: three has turned the way it faces round already, on what has two of them. Asked for the other one, the inside of a
    // sleeve would have the sun without the shadow that belongs to it.
    const lamps = THREE.ShaderChunk.lights_fragment_begin.replace(
      "getDirectionalLightInfo( directionalLight, directLight );",
      `getDirectionalLightInfo( directionalLight, directLight );
		{ vec3 dyFace = normalize( ( vec4( nonPerturbedNormal, 0.0 ) * viewMatrix ).xyz ); if ( dot( dyFace, uSunDir ) > 0.0 ) directLight.color *= ${moves ? "dyCast" : "dyCastStill"}( vDyWorld, dyFace ); }`,
    );
    shader.fragmentShader = shader.fragmentShader.replace("#include <lights_pars_begin>", `#include <lights_pars_begin>\n${SHADOW_GLSL}`).replace("#include <lights_fragment_begin>", lamps);
  };
  const key = m.customProgramCacheKey;
  m.customProgramCacheKey = () => `${key ? key.call(m) : ""}|dy-cast${moves ? "+" : ""}`;
  return m;
}

export type Shade = {
  /**
   * Everything under `root` that has castShadow throws its shadow here from now on (and, if it stands still, no longer in
   * three's own small map, which would be drawing half a town for one man). `moves`: it is drawn every frame, close round him.
   * When something under it comes, goes or changes later on, count `root.userData.casts` up by one.
   */
  cast(root: THREE.Object3D, moves?: boolean): void;
  drop(root: THREE.Object3D): void;
  /** Something that stands has come or gone: take the pictures again when it suits. */
  stale(): void;
  /**
   * Has the programs made for what under `root` throws its shadow in a stuff of its own, before it does so for the first time.
   * Gives what has been asked for: light.ts, `settled` says when it is there.
   */
  prepare(root: THREE.Object3D): Set<THREE.Material>;
  /** Once a frame, before the picture is drawn, and after everything has been put where it is. `at`: where he is. */
  update(light: Light, at: V3): void;
  setQuality(q: QualityTier): void;
  /** Triangles and calls the last update cost. */
  readonly stats: { triangles: number; calls: number; drawn: string };
  dispose(): void;
};

/** The camera a picture is taken with says which one it is: `shadowCamera.userData.dyCast`. For a mesh's onBeforeShadow. */
export const castOf = (c: THREE.Camera): Name | null => (c.userData.dyCast as Name | undefined) ?? null;

type Tier = { near: number; wide: number; far: number; /** The wide one at most every so many frames. */ every: number };
const TIERS: Record<QualityTier, Tier> = {
  high: { near: 1024, wide: 2048, far: 2048, every: 1 },
  medium: { near: 1024, wide: 2048, far: 1024, every: 2 },
  low: { near: 512, wide: 1024, far: 0, every: 4 },
};
/** Half the side of each, m; how far towards the light and away from it things count, m; how far he may go before it is taken again. */
const SIZE: Record<Name, { half: number; up: number; down: number; slack: number }> = {
  near: { half: 4.6, up: 24, down: 12, slack: 0 },
  wide: { half: 46, up: 330, down: 90, slack: 7 },
  far: { half: 215, up: 620, down: 300, slack: 60 },
};
/** How far the light may turn before the shadows have to follow, radians. */
const TURN: Record<Name, number> = { near: 0, wide: 0.0022, far: 0.008 };

type Map = { name: Name; light: THREE.DirectionalLight; target: THREE.WebGLRenderTarget | null; at: THREE.Vector3; dir: THREE.Vector3; old: boolean };

/** A few meshes for `compile`, wherever they hang. */
class Handful extends THREE.Object3D {
  constructor(readonly these: readonly THREE.Mesh[]) {
    super();
  }
  override traverse(f: (o: THREE.Object3D) => void): void {
    for (const m of this.these) f(m);
  }
  override traverseVisible(): void {}
}

export function createShade(renderer: THREE.WebGLRenderer, quality: QualityTier): Shade {
  let tier = TIERS[quality];
  const still = new THREE.Scene();
  const moving = new THREE.Scene();
  const casts = new globalThis.Map<THREE.Object3D, { list: THREE.Mesh[]; moves: boolean; count: unknown }>();
  const eye = new THREE.OrthographicCamera();
  eye.layers.enableAll();
  const stats = { triangles: 0, calls: 0, drawn: "" };

  // Three only knows what it needs to draw with while it is drawing something. So the pictures are taken from inside a drawing of nothing.
  const nothing = new THREE.Scene();
  const nowhere = new THREE.WebGLRenderTarget(1, 1, { depthBuffer: false });
  const peg = new THREE.Mesh(new THREE.BufferGeometry().setAttribute("position", new THREE.BufferAttribute(new Float32Array(9), 3)), new THREE.MeshBasicMaterial({ colorWrite: false, depthTest: false, depthWrite: false }));
  peg.frustumCulled = false;
  nothing.add(peg);
  function within(work: () => void): void {
    const was = renderer.getRenderTarget();
    peg.onBeforeRender = work;
    renderer.setRenderTarget(nowhere);
    renderer.render(nothing, eye);
    renderer.setRenderTarget(was);
  }

  const make = (name: Name): Map => {
    const light = new THREE.DirectionalLight();
    const { half, up, down } = SIZE[name];
    const c = light.shadow.camera;
    c.left = c.bottom = -half;
    c.right = c.top = half;
    c.near = 0;
    c.far = up + down;
    c.userData.dyCast = name;
    c.updateProjectionMatrix();
    return { name, light, target: null, at: new THREE.Vector3(1e6, 0, 0), dir: new THREE.Vector3(), old: true };
  };
  const maps: Record<Name, Map> = { near: make("near"), wide: make("wide"), far: make("far") };
  const how = { near: SHADOW.uCastNearHow.value, wide: SHADOW.uCastWideHow.value, far: SHADOW.uCastFarHow.value };
  const where = { near: SHADOW.uCastNearAt.value, wide: SHADOW.uCastWideAt.value, far: SHADOW.uCastFarAt.value };
  const pic = { near: SHADOW.uCastNear, wide: SHADOW.uCastWide, far: SHADOW.uCastFar };

  function drop(m: Map): void {
    how[m.name].x = 0;
    pic[m.name].value = blank;
    if (m.name === "wide") SHADOW.uCastWideDeep.value = null;
    m.target?.depthTexture?.dispose();
    m.target?.dispose();
    m.target = null;
    m.light.shadow.map = null;
    m.old = true;
  }
  /** Room for the picture, of the size this machine can afford. */
  function room(m: Map, n: number): void {
    if (m.target?.width === n) return;
    drop(m);
    if (!n) return;
    const deep = new THREE.DepthTexture(n, n, THREE.UnsignedIntType);
    deep.compareFunction = THREE.LessEqualCompare;
    deep.minFilter = deep.magFilter = THREE.LinearFilter;
    m.target = new THREE.WebGLRenderTarget(n, n, { depthTexture: deep, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, generateMipmaps: false });
    m.light.shadow.map = m.target;
    m.light.shadow.mapSize.set(n, n);
    const { half, up, down } = SIZE[m.name];
    how[m.name].set(0, (2 * half) / n, up + down, 1 / n);
  }

  const x = new THREE.Vector3();
  const y = new THREE.Vector3();
  const z = new THREE.Vector3();
  const mid = new THREE.Vector3();
  const turn = new THREE.Matrix4();
  const none = new THREE.Vector3();

  /** Look at `at` from the light, on a grid of whole pixels, and draw what is in the way. */
  function take(m: Map, at: V3, dir: THREE.Vector3): void {
    if (!m.target) return;
    const { target } = m;
    const { half, up } = SIZE[m.name];
    const px = (2 * half) / m.target.width;
    turn.lookAt(dir, none, m.light.shadow.camera.up).extractBasis(x, y, z);
    mid.set(at[0], at[1], at[2]);
    const a = Math.round(mid.dot(x) / px) * px;
    const b = Math.round(mid.dot(y) / px) * px;
    const c = Math.round(mid.dot(z));
    mid.set(0, 0, 0).addScaledVector(x, a).addScaledVector(y, b).addScaledVector(z, c);
    m.light.target.position.copy(mid);
    m.light.position.copy(mid).addScaledVector(dir, up);
    m.light.updateMatrixWorld();
    m.light.target.updateMatrixWorld();
    m.at.set(at[0], at[1], at[2]);
    m.dir.copy(dir);
    m.old = false;

    const moves = m.name === "near";
    for (const { list, moves: his } of casts.values()) if (!his && !moves) for (const o of list) o.castShadow = true;
    const s = renderer.shadowMap;
    const was = [s.enabled, s.autoUpdate, s.needsUpdate] as const;
    s.enabled = true;
    s.needsUpdate = true;
    const { triangles, calls } = renderer.info.render;
    within(() => s.render([m.light], moves ? moving : still, eye));
    stats.triangles += renderer.info.render.triangles - triangles;
    stats.calls += renderer.info.render.calls - calls;
    stats.drawn += `${m.name} `;
    [s.enabled, s.autoUpdate, s.needsUpdate] = was;
    for (const { list, moves: his } of casts.values()) if (!his) for (const o of list) o.castShadow = false;

    where[m.name].copy(m.light.shadow.matrix);
    how[m.name].x = 1;
    pic[m.name].value = target.depthTexture ?? blank;
    if (m.name === "wide") SHADOW.uCastWideDeep.value = target.texture;
  }

  const dir = new THREE.Vector3();
  let wait = 0;
  let turnOf = 0;
  const setQuality = (q: QualityTier) => {
    tier = TIERS[q];
    room(maps.near, tier.near);
    room(maps.wide, tier.wide);
    room(maps.far, tier.far);
    SHADOW.uCastFine.value = q === "low" ? 0 : 1;
  };
  setQuality(quality);

  /** Those under it that throw a shadow. The ones that stand still are asked for it only while their pictures are taken. */
  const gather = (root: THREE.Object3D, moves: boolean, known: THREE.Mesh[]): THREE.Mesh[] => {
    const list = known.slice();
    root.traverse((o) => {
      const mesh = o as THREE.Mesh;
      if (!mesh.isMesh || !mesh.castShadow) return;
      if (!moves) mesh.castShadow = false;
      if (!list.includes(mesh)) list.push(mesh);
    });
    return list;
  };
  const forget = (root: THREE.Object3D): void => {
    const c = casts.get(root);
    if (!c) return;
    const list = (c.moves ? moving : still).children;
    list.splice(list.indexOf(root), 1);
    if (!c.moves) for (const o of c.list) o.castShadow = true;
    casts.delete(root);
    maps.wide.old = maps.far.old = true;
  };

  return {
    stats,
    cast(root, moves = false) {
      forget(root);
      casts.set(root, { list: gather(root, moves, []), moves, count: root.userData.casts });
      // They stay where they are in the scene: these two only know of them.
      (moves ? moving : still).children.push(root);
      maps.wide.old = maps.far.old = true;
    },
    drop: forget,
    prepare(root) {
      // For as long as it takes to ask, each wears what it throws its shadow in: then three asks for just what it will need.
      const these: THREE.Mesh[] = [];
      const wore: (THREE.Material | THREE.Material[])[] = [];
      const asked = new Set<THREE.Material>();
      root.traverse((o) => {
        const mesh = o as THREE.Mesh;
        const deep = mesh.isMesh && mesh.customDepthMaterial;
        if (!deep || asked.has(deep)) return;
        asked.add(deep);
        these.push(mesh);
        wore.push(mesh.material);
        mesh.material = deep;
      });
      const was = renderer.getRenderTarget();
      renderer.setRenderTarget(nowhere);
      try {
        return renderer.compile(new Handful(these), eye, nothing) as Set<THREE.Material>;
      } finally {
        renderer.setRenderTarget(was);
        these.forEach((m, i) => (m.material = wore[i]));
      }
    },
    stale() {
      maps.wide.old = maps.far.old = true;
    },
    update(light, at) {
      stats.triangles = stats.calls = 0;
      stats.drawn = "";
      dir.fromArray(light.keyDir).normalize();
      const bright = Math.max(light.key[0], light.key[1], light.key[2]);
      // No sun and no moon, or so low that everything is shade: nothing to throw one.
      if (bright < 0.012 || dir.y < 0.012) {
        for (const k of ["near", "wide", "far"] as const) how[k].x = 0;
        maps.wide.old = maps.far.old = true;
        return;
      }
      // `userData.casts` of a root is a number it counts up when something under it has come, gone or changed.
      for (const [root, c] of casts)
        if (root.userData.casts !== c.count) {
          c.count = root.userData.casts;
          c.list = gather(root, c.moves, c.list);
          if (!c.moves) maps.wide.old = maps.far.old = true;
        }
      if (moving.children.length) take(maps.near, at, dir);
      else how.near.x = 0;
      if (wait > 0) wait--;
      if (!still.children.length) return;
      // One of the two a frame, whichever needs it more.
      const needs = (m: Map): boolean => {
        const { slack } = SIZE[m.name];
        return !!m.target && (m.old || m.at.distanceToSquared(mid.set(at[0], at[1], at[2])) > slack * slack || m.dir.distanceToSquared(dir) > TURN[m.name] ** 2);
      };
      const lost = how.wide.x === 0;
      if ((wait === 0 || lost) && needs(maps.wide) && (turnOf++ % 4 !== 3 || !needs(maps.far))) {
        take(maps.wide, at, dir);
        wait = tier.every;
      } else if (needs(maps.far)) take(maps.far, at, dir);
    },
    setQuality,
    dispose() {
      for (const m of Object.values(maps)) {
        drop(m);
        m.light.dispose();
      }
      casts.clear();
      still.children.length = moving.children.length = 0;
      peg.geometry.dispose();
      peg.material.dispose();
      nowhere.dispose();
    },
  };
}
