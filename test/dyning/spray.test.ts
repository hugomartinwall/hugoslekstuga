import { readFileSync } from "node:fs";
import { join } from "node:path";
import * as THREE from "three";
import { beforeAll, describe, expect, it } from "vitest";
import { breakById } from "../../lib/dyning/content/breaks";
import { createSpray, drawAtlas, SPRAY_BUDGET, type Spray, type SprayBurst } from "../../lib/dyning/render/spray";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import type { BreakId, Frame, QualityTier, V3 } from "../../lib/dyning/types";

/**
 * Spray is only pictures, but it is thousands of them a frame: it must stay
 * inside its budget whatever happens, never go wrong however long the tab is
 * open, look the same on a slow screen and a fast one, and come from waves
 * that break and from nowhere else.
 */

let world: World;
let sea: Sea;
beforeAll(async () => {
  world = await unpackWorld(Uint8Array.from(readFileSync(join(__dirname, "..", "..", "public", "dyning", "world.v1.bin"))).buffer);
  sea = createSea(world);
});

const TIERS = Object.keys(SPRAY_BUDGET) as QualityTier[];
const KINDS: SprayBurst[] = ["splash", "lip", "fall", "float"];
/** Deep water off the south-west corner: nothing breaks within sight. */
const CALM: V3 = [-1100, 3, 1100];
/** Two of the swell's periods: every wave of a break has come and gone. */
const TWO_WAVES = 26;

function frameAt(pos: V3, time = 100): Frame {
  return {
    time,
    dt: 1 / 60,
    day: 0.5,
    rider: {
      pos: [pos[0], -80, pos[2]],
      vel: [0, 0, 0],
      forward: [0, 0, -1],
      up: [0, 1, 0],
      pose: { mode: "ride", modeTime: 9, crouch: 0, rail: 0, turn: 0, weight: 0, pop: 0, barrel: 0, wall: 0, wobble: 0, speed: 0, spin: 0, grab: 0, joy: 0, shock: 0 },
      rest: [pos[0], pos[2]],
      jet: 0,
      spray: 0,
      spraySide: 1,
    },
    wave: { riding: false, H: 0, B: -1, K: 0, sigma: 0, nx: 0, nz: -1, c: 10, lipDistance: 999, lipSize: 0, barrel: 0 },
    camera: { pos, forward: [0, 0, -1], up: [0, 1, 0], fov: 62, under: 0 },
    events: [],
  };
}

/** In the middle of a break, a little above the water, looking along the way the waves run. */
const at = (id: BreakId, time?: number): Frame => frameAt([breakById(id).x, 6, breakById(id).z], time);

/** Let `seconds` pass; `each` is asked after every frame. */
function run(spray: Spray, frame: Frame, seconds: number, fps: number, each?: (i: number) => void): void {
  for (let i = 0; i < Math.round(seconds * fps); i++) {
    frame.time += 1 / fps;
    frame.dt = 1 / fps;
    spray.update(frame);
    each?.(i);
  }
}

/** The sprites as they are sent to be drawn. */
type Drawn = { x: number; y: number; z: number; size: number; alpha: number; picture: number };
const FLOATS = 16;
const geometryOf = (spray: Spray) => (spray.group.children[0] as THREE.Mesh).geometry as THREE.InstancedBufferGeometry;
const raw = (spray: Spray) => (geometryOf(spray).getAttribute("iPos") as THREE.InterleavedBufferAttribute).data.array as Float32Array;
function drawn(spray: Spray): Drawn[] {
  const a = raw(spray);
  return Array.from({ length: geometryOf(spray).instanceCount }, (_, i) => ({ x: a[i * FLOATS], y: a[i * FLOATS + 1], z: a[i * FLOATS + 2], size: a[i * FLOATS + 3], alpha: a[i * FLOATS + 8], picture: Math.floor(a[i * FLOATS + 11]) }));
}

/** Even in the calm the sea goes up and down: he stands on it, and the eye is a man's height above. */
const water = makeWater();
function afloat(f: Frame): void {
  const { pos } = f.rider;
  f.rider.rest = [pos[0], pos[2]];
  pos[1] = sea.at(pos[0], pos[2], f.time, water).y + 0.2;
  f.camera.pos[1] = pos[1] + 3.8;
}
/** A rider in the calm, going north as fast as he goes, turning as hard as he can. */
function carving(speed = 14): Frame {
  const f = frameAt([CALM[0], 4, CALM[2] + 9]);
  Object.assign(f.rider, { pos: [CALM[0], 0.2, CALM[2]], vel: [0, 0, -speed], spray: 1, spraySide: 1 });
  f.rider.pose.speed = speed;
  afloat(f);
  return f;
}
/** He goes on, and so does the eye behind him. */
function glide(f: Frame, dt: number): void {
  for (const p of [f.rider.pos, f.camera.pos]) p[2] += f.rider.vel[2] * dt;
  afloat(f);
}

describe("the budget", () => {
  it.each(TIERS)("%s: is never passed, in the worst of it", (tier) => {
    const spray = createSpray(sea, tier);
    for (const id of ["mormor", "strupen"] as const) {
      const f = at(id);
      f.rider.pos = [f.camera.pos[0], 2, f.camera.pos[2] - 6];
      Object.assign(f.rider, { vel: [0, 0, -15], jet: 1, spray: 1 });
      f.rider.pose.speed = 15;
      run(spray, f, 13, 30, (i) => {
        for (const kind of KINDS) if (i % 3 === 0) spray.burst(kind, f.rider.pos, kind === "splash" || kind === "float" ? 1 : 14, [0, -4, -12]);
        expect(spray.count).toBeLessThanOrEqual(SPRAY_BUDGET[tier]);
        expect(geometryOf(spray).instanceCount).toBeLessThanOrEqual(spray.count);
      });
      expect(spray.count).toBeGreaterThan(SPRAY_BUDGET[tier] * 0.5);
    }
    spray.dispose();
  });

  it("under the biggest wave it thins out before it is full, and leaves room for the player's own", () => {
    const spray = createSpray(sea, "high");
    const f = at("mormor");
    let least = Infinity;
    run(spray, f, TWO_WAVES, 30, () => (least = Math.min(least, SPRAY_BUDGET.high - spray.count)));
    expect(least).toBeGreaterThan(SPRAY_BUDGET.high * 0.25);
  });

  it("follows the tier at once", () => {
    const spray = createSpray(sea, "high");
    const f = at("strupen");
    run(spray, f, 4, 30);
    expect(spray.count).toBeGreaterThan(SPRAY_BUDGET.low);
    spray.setQuality("low");
    expect(spray.count).toBeLessThanOrEqual(SPRAY_BUDGET.low);
    run(spray, f, 13, 30, () => expect(spray.count).toBeLessThanOrEqual(SPRAY_BUDGET.low));
  });
});

describe("over time", () => {
  it.each([30, 60, 144])("nothing is ever not a number: two minutes at %i frames a second", (fps) => {
    const spray = createSpray(sea, "low");
    const events: Frame["events"] = [{ k: "barrel-out", seconds: 3 }];
    for (const id of ["mormor", "plask", "strupen", "langdans"] as const) {
      const f = at(id, 100 + fps);
      Object.assign(f.rider, { pos: [f.camera.pos[0], 1, f.camera.pos[2] - 5], vel: [3, 0, -13], jet: 0.5, spray: 0.7 });
      f.rider.pose.speed = 13;
      let bad = 0;
      run(spray, f, 30, fps, (i) => {
        f.events = i % (4 * fps) === 0 ? events : [];
        if (i % fps === 0) for (const kind of KINDS) spray.burst(kind, f.rider.pos, 1, f.rider.vel);
        if (i % 10 !== 0) return;
        const a = raw(spray);
        const n = geometryOf(spray).instanceCount * FLOATS;
        for (let k = 0; k < n; k++) if (!Number.isFinite(a[k])) bad++;
        for (const s of drawn(spray)) {
          const near = Math.hypot(s.x - f.camera.pos[0], s.z - f.camera.pos[2]) < 2200 && s.y > -25 && s.y < 60;
          if (!near || !(s.size > 0 && s.size < 40) || !(s.alpha >= 0 && s.alpha <= 1)) bad++;
        }
      });
      expect(bad, id).toBe(0);
    }
  });

  it("a break throws as much on a slow screen as on a fast one", () => {
    // Plask at the highest tier stays far from the budget, so nothing evens it out.
    const mean = [30, 60, 144].map((fps) => {
      const spray = createSpray(sea, "high");
      let sum = 0;
      let n = 0;
      run(spray, at("plask"), TWO_WAVES, fps, () => {
        sum += spray.count;
        n++;
      });
      return sum / n;
    });
    expect(mean[1]).toBeGreaterThan(400);
    expect(mean[1]).toBeLessThan(SPRAY_BUDGET.high * 0.5);
    for (const m of mean) expect(Math.abs(m / mean[1] - 1)).toBeLessThan(0.05);
  });

  it("a board throws as much on a slow screen as on a fast one", () => {
    const mean = [30, 60, 144].map((fps) => {
      const spray = createSpray(sea, "high");
      const f = carving();
      let sum = 0;
      let n = 0;
      run(spray, f, 20, fps, (i) => {
        glide(f, 1 / fps);
        if (i < fps * 2) return;
        sum += spray.count;
        n++;
      });
      return sum / n;
    });
    expect(mean[1]).toBeGreaterThan(200);
    for (const m of mean) expect(Math.abs(m / mean[1] - 1)).toBeLessThan(0.06);
  });

  it("stands still when the sea does", () => {
    const spray = createSpray(sea, "medium");
    const f = at("strupen");
    run(spray, f, 3, 30);
    const before = drawn(spray);
    for (let i = 0; i < 5; i++) spray.update(f);
    expect(drawn(spray)).toEqual(before);
  });

  it("is already in the air after a cut to somewhere else, or to another moment", () => {
    const spray = createSpray(sea, "high");
    spray.update(frameAt(CALM));
    expect(spray.count).toBe(0);
    const there = at("mormor", 300);
    spray.update(there);
    const landed = spray.count;
    expect(landed).toBeGreaterThan(300);
    // The same place and moment, reached by waiting: about as much of it.
    const slow = createSpray(sea, "high");
    run(slow, at("mormor", 288), 12, 30);
    expect(landed / slow.count).toBeGreaterThan(0.6);
    expect(landed / slow.count).toBeLessThan(1.5);
  });
});

describe("where it comes from", () => {
  it("nothing flies where the sea is flat", () => {
    const spray = createSpray(sea, "high");
    run(spray, frameAt(CALM), TWO_WAVES, 15, () => expect(spray.count).toBe(0));
  });

  it("nothing flies off a swell that does not break", () => {
    const calm = createSea({ ...world, B: { ...world.B, data: world.B.data.map(() => -1) } });
    const spray = createSpray(calm, "high");
    run(spray, at("mormor"), TWO_WAVES, 15, () => expect(spray.count).toBe(0));
  });

  it("is as big as the wave: Mormor throws its lumps as high as a house, Plask no higher than a man", () => {
    /** How high the lumps of white water go (the first three pictures; the highest in a hundred), and how high anything goes (the highest in a thousand). */
    const tops = (id: BreakId): { lump: number; any: number } => {
      const spray = createSpray(sea, "medium");
      const { x, z } = breakById(id);
      const lumps: number[] = [];
      const all: number[] = [];
      run(spray, at(id), TWO_WAVES, 15, () => {
        for (const s of drawn(spray)) {
          if (s.alpha < 0.2 || Math.hypot(s.x - x, s.z - z) > 160) continue;
          if (s.picture < 3) lumps.push(s.y);
          all.push(s.y);
        }
      });
      const top = (ys: number[], share: number): number => ys.sort((p, q) => p - q)[Math.floor(ys.length * share)];
      return { lump: top(lumps, 0.99), any: top(all, 0.999) };
    };
    const mormor = tops("mormor");
    const strupen = tops("strupen");
    const plask = tops("plask");
    expect(mormor.lump).toBeGreaterThan(7);
    // Higher than the wave itself, which stands thirteen metres.
    expect(mormor.any).toBeGreaterThan(15);
    expect(strupen.lump).toBeGreaterThan(2);
    expect(strupen.lump).toBeLessThan(mormor.lump * 0.6);
    expect(plask.lump).toBeGreaterThan(0.8);
    expect(plask.lump).toBeLessThan(2.2);
    expect(plask.any).toBeLessThan(mormor.any * 0.4);
  });
});

describe("the board", () => {
  it("throws a fan to the outside of a hard turn, and almost nothing when it runs straight", () => {
    for (const side of [-1, 1] as const) {
      const spray = createSpray(sea, "high");
      const f = carving();
      f.rider.spraySide = side;
      run(spray, f, 1.5, 60, () => glide(f, 1 / 60));
      const fan = drawn(spray);
      expect(fan.length).toBeGreaterThan(150);
      // Going north, his right is east. The rail that is down is `side`: the water goes over it and away.
      const across = fan.reduce((sum, s) => sum + s.x - f.rider.pos[0], 0) / fan.length;
      expect(across * -side).toBeGreaterThan(0.5);
      expect(Math.max(...fan.map((s) => s.y))).toBeGreaterThan(1.2);
      f.rider.spray = 0;
      f.rider.pose.speed = 3;
      f.rider.vel = [0, 0, -3];
      run(spray, f, 3, 60, () => glide(f, 1 / 60));
      expect(spray.count).toBeLessThan(20);
    }
  });

  it("does not smear a teleport across the sea", () => {
    const spray = createSpray(sea, "high");
    const f = carving();
    run(spray, f, 1, 60, () => glide(f, 1 / 60));
    // He is put down further on, in plain sight.
    const from = f.rider.pos[2];
    f.rider.pos[2] -= 60;
    f.time += 1 / 60;
    spray.update(f);
    const between = drawn(spray).filter((s) => s.z > f.rider.pos[2] + 6 && s.z < from - 6);
    expect(between).toEqual([]);
    run(spray, f, 0.2, 60, () => glide(f, 1 / 60));
    expect(drawn(spray).some((s) => s.z < from - 54)).toBe(true);
  });
});

describe("the bursts", () => {
  const calmly = (): { spray: Spray; f: Frame } => {
    const spray = createSpray(sea, "high");
    const f = frameAt(CALM);
    spray.update(f);
    return { spray, f };
  };
  const here: V3 = [CALM[0], 0, CALM[2] - 12];

  it.each(KINDS)("%s: goes up where it happens and comes down again", (kind) => {
    const { spray, f } = calmly();
    spray.burst(kind, here, kind === "splash" || kind === "float" ? 1 : 8);
    expect(spray.count).toBeGreaterThan(40);
    run(spray, f, 0.2, 60);
    const all = drawn(spray);
    for (const s of all) expect(Math.hypot(s.x - here[0], s.z - here[2])).toBeLessThan(12);
    expect(Math.max(...all.map((s) => s.y))).toBeGreaterThan(0.7);
    run(spray, f, 9, 60);
    expect(spray.count).toBe(0);
  });

  it("a big wave's lip comes down harder than a small one's", () => {
    const reach = (size: number): number => {
      const { spray, f } = calmly();
      spray.burst("lip", here, size);
      run(spray, f, 0.5, 60);
      return Math.max(...drawn(spray).map((s) => Math.hypot(s.x - here[0], s.z - here[2])));
    };
    expect(reach(12)).toBeGreaterThan(reach(2) * 1.6);
  });

  it("shrugs at nonsense", () => {
    const { spray } = calmly();
    spray.burst("fall", [NaN, 0, 0], 4);
    spray.burst("lip", here, NaN);
    spray.burst("splash", here, 0);
    spray.burst("float", here, -1);
    expect(spray.count).toBe(0);
    // Before the first frame there is no sea to splash in.
    const early = createSpray(sea, "low");
    early.burst("splash", here, 1);
    expect(early.count).toBe(0);
  });
});

describe("the breath of a tube", () => {
  it("comes out after him when he was in long enough, and passes him", () => {
    const f = carving(12);
    f.rider.spray = 0;
    const spray = createSpray(sea, "high");
    run(spray, f, 0.5, 60, () => glide(f, 1 / 60));
    const before = spray.count;
    f.events = [{ k: "barrel-out", seconds: 0.3 }];
    run(spray, f, 1 / 60, 60);
    f.events = [];
    run(spray, f, 0.3, 60, () => glide(f, 1 / 60));
    expect(Math.abs(spray.count - before)).toBeLessThan(40);
    f.events = [{ k: "barrel-out", seconds: 4 }];
    run(spray, f, 1 / 60, 60);
    f.events = [];
    run(spray, f, 0.7, 60, () => glide(f, 1 / 60));
    const mist = drawn(spray);
    expect(mist.length).toBeGreaterThan(before + 120);
    expect(mist.filter((s) => s.z < f.rider.pos[2]).length).toBeGreaterThan(40);
  });
});

describe("what it is drawn with", () => {
  it("one call, one sheet of pictures, no water behind it hidden", () => {
    const { group } = createSpray(sea, "low");
    expect(group.children).toHaveLength(1);
    const material = (group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial;
    expect(material.depthWrite).toBe(false);
    expect(material.premultipliedAlpha).toBe(true);
    expect(material.transparent).toBe(true);
  });

  it("every picture has something in it and a clear rim, so none bleeds into the next", () => {
    const [w, h, cell] = [512, 384, 128];
    const sheet = drawAtlas();
    expect(sheet).toHaveLength(w * h * 4);
    for (let row = 0; row < h / cell; row++)
      for (let col = 0; col < w / cell; col++) {
        let ink = 0;
        for (let j = 0; j < cell; j++)
          for (let k = 0; k < cell; k++) {
            const a = sheet[((row * cell + j) * w + col * cell + k) * 4 + 3];
            ink += a;
            if (j === 0 || k === 0 || j === cell - 1 || k === cell - 1) expect(a).toBe(0);
          }
        expect(ink / (cell * cell * 255), `picture ${row * 4 + col}`).toBeGreaterThan(0.015);
      }
  });

  it("gives everything back", () => {
    const spray = createSpray(sea, "low");
    const mesh = spray.group.children[0] as THREE.Mesh;
    const material = mesh.material as THREE.ShaderMaterial;
    const gone: string[] = [];
    mesh.geometry.addEventListener("dispose", () => gone.push("geometry"));
    material.addEventListener("dispose", () => gone.push("material"));
    (material.uniforms.uAtlas.value as THREE.Texture).addEventListener("dispose", () => gone.push("atlas"));
    spray.dispose();
    expect(gone.sort()).toEqual(["atlas", "geometry", "material"]);
    expect(spray.group.children).toHaveLength(0);
    expect(spray.count).toBe(0);
  });
});
