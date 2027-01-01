import { readFileSync } from "node:fs";
import { join } from "node:path";
import * as THREE from "three";
import { beforeAll, describe, expect, it, vi } from "vitest";
import { breakById } from "../../lib/dyning/content/breaks";
import { air } from "../../lib/dyning/render/light";
import { createSpray, drawAtlas, SPRAY_BUDGET, type Spray, type SprayBurst } from "../../lib/dyning/render/spray";
import { unpackWorld, type World } from "../../lib/dyning/sea/field";
import { createSea, makeWater, type Sea } from "../../lib/dyning/sea/sea";
import type { BreakId, Frame, QualityTier, V3 } from "../../lib/dyning/types";
import { aboard } from "../../lib/dyning/sim/afoot";
import { sheetsAt, type Sheet } from "../../lib/dyning/sim/surface";

/**
 * Spray is only pictures, but it is thousands of them a frame: it must stay
 * inside its budget whatever happens, never go wrong however long the tab is
 * open, look the same on a slow screen and a fast one, and come from waves
 * that break and from nowhere else.
 */

// Minutes of sea are reckoned here, some of it with every sprite there may be: a busy machine takes its time over that.
vi.setConfig({ testTimeout: 180_000 });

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
    ...aboard({ pos, vel: [0, 0, 0], forward: [0, 0, -1], up: [0, 1, 0] }),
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
type Drawn = { x: number; y: number; z: number; size: number; alpha: number; picture: number; off: number };
const FLOATS = 16;
const geometryOf = (spray: Spray) => (spray.group.children[0] as THREE.Mesh).geometry as THREE.InstancedBufferGeometry;
const raw = (spray: Spray) => (geometryOf(spray).getAttribute("iPos") as THREE.InterleavedBufferAttribute).data.array as Float32Array;
function drawn(spray: Spray): Drawn[] {
  const a = raw(spray);
  return Array.from({ length: geometryOf(spray).instanceCount }, (_, i) => ({ x: a[i * FLOATS], y: a[i * FLOATS + 1], z: a[i * FLOATS + 2], size: a[i * FLOATS + 3], alpha: a[i * FLOATS + 8], picture: Math.floor(a[i * FLOATS + 11]), off: a[i * FLOATS + 12] }));
}
/** White water, by its pictures: a lump of it, as it lies on the front of a broken wave, and a plume, as it is thrown up. */
const isLump = (s: Drawn): boolean => s.picture < 3;
const isPlume = (s: Drawn): boolean => s.picture > 19;
/** The number that this share of them stays below. */
const top = (all: number[], share: number): number => all.sort((p, q) => p - q)[Math.floor(all.length * share)];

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

  it("gets over a frame that is not one: what it carries on from each to the next is a number again", () => {
    const spray = createSpray(sea, "high");
    const { uHim, uLie } = ((spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial).uniforms;
    const f = carving();
    run(spray, f, 1, 60, () => glide(f, 1 / 60));
    const [x, , z] = f.camera.pos;
    f.camera.pos = [NaN, NaN, NaN];
    f.rider.pose.rail = f.rider.pose.turn = NaN;
    run(spray, f, 1 / 60, 60);
    f.camera.pos = [x, 4, z];
    f.rider.pose.rail = f.rider.pose.turn = 0;
    // What was in the air then has come down by now.
    run(spray, f, 4, 60, () => glide(f, 1 / 60));
    expect(uHim.value.w).toBeGreaterThan(0.9);
    expect(uLie.value.length()).toBeCloseTo(1, 3);
    expect(geometryOf(spray).instanceCount).toBeGreaterThan(200);
    expect(raw(spray).subarray(0, geometryOf(spray).instanceCount * FLOATS).every(Number.isFinite)).toBe(true);
  });

  it("a long picture shows the same side for as long as it lives: one that turned over in the air would flicker", () => {
    const spray = createSpray(sea, "high");
    const f = frameAt(CALM);
    run(spray, f, 0.5, 60);
    spray.burst("splash", [CALM[0], 0.4, CALM[2] - 9], 1, [0, -4, -9]);
    // So many of each picture show the one side, and so many the other. None is born after the first moment, so there are never more.
    const count = (): Map<string, number> => {
      const a = raw(spray);
      const of = new Map<string, number>();
      for (let o = 0; o < geometryOf(spray).instanceCount * FLOATS; o += FLOATS) {
        if (Math.hypot(a[o + 4], a[o + 6]) === 0) continue;
        const who = `${Math.floor(a[o + 11])} ${Math.sign(a[o + 7])}`;
        of.set(who, (of.get(who) ?? 0) + 1);
      }
      return of;
    };
    run(spray, f, 1 / 60, 60);
    let before = count();
    const share = (side: number): number => [...before].reduce((sum, [who, n]) => sum + (who.endsWith(` ${side}`) ? n : 0), 0) / spray.count;
    expect(spray.count).toBeGreaterThan(100);
    expect(share(1)).toBeGreaterThan(0.3);
    expect(share(-1)).toBeGreaterThan(0.3);
    let turned = 0;
    run(spray, f, 1.5, 60, () => {
      const now = count();
      for (const [who, n] of now) if (n > (before.get(who) ?? 0)) turned++;
      before = now;
    });
    expect(turned).toBe(0);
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

  it("does not take a clock that rounds for a cut to another moment", () => {
    const spray = createSpray(sea, "medium");
    const f = at("strupen");
    run(spray, f, 1, 60);
    const n = spray.count;
    expect(n).toBeGreaterThan(200);
    f.time -= 1e-9;
    spray.update(f);
    expect(spray.count).toBe(n);
  });

  it("sends nothing to the card when there is nothing to see", () => {
    const spray = createSpray(sea, "high");
    const sent = () => (geometryOf(spray).getAttribute("iPos") as THREE.InterleavedBufferAttribute).data.version;
    const f = frameAt(CALM);
    spray.update(f);
    const was = sent();
    run(spray, f, 1, 60);
    expect(geometryOf(spray).instanceCount).toBe(0);
    expect(sent()).toBe(was);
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

  it("is as big as the wave: Mormor throws white water as high as a house, Plask no higher than a man; and high up it is torn, for a lump there is a ball of wool", () => {
    /** How high white water goes (the highest in a hundred), how high anything goes (the highest in a thousand), and how much of the highest tenth of the white is lumps. */
    const tops = (id: BreakId): { white: number; any: number; balls: number } => {
      const spray = createSpray(sea, "medium");
      const { x, z } = breakById(id);
      const white: number[] = [];
      const lumps: number[] = [];
      const all: number[] = [];
      run(spray, at(id), TWO_WAVES, 15, () => {
        for (const s of drawn(spray)) {
          if (s.alpha < 0.2 || Math.hypot(s.x - x, s.z - z) > 160) continue;
          if (isLump(s)) lumps.push(s.y);
          if (isLump(s) || isPlume(s)) white.push(s.y);
          all.push(s.y);
        }
      });
      const high = top(white, 0.9);
      return { white: top(white, 0.99), any: top(all, 0.999), balls: lumps.filter((y) => y > high).length / (white.length * 0.1) };
    };
    const mormor = tops("mormor");
    const strupen = tops("strupen");
    const plask = tops("plask");
    expect(mormor.white).toBeGreaterThan(7);
    // Higher than the wave itself, which stands thirteen metres.
    expect(mormor.any).toBeGreaterThan(15);
    expect(strupen.white).toBeGreaterThan(2);
    expect(strupen.white).toBeLessThan(mormor.white * 0.6);
    expect(plask.white).toBeGreaterThan(0.8);
    expect(plask.white).toBeLessThan(2.2);
    expect(plask.any).toBeLessThan(mormor.any * 0.4);
    // Plask throws nothing: what it has lies on its crest.
    expect(mormor.balls).toBeLessThan(0.3);
    expect(strupen.balls).toBeLessThan(0.3);
  });
});

describe("from land", () => {
  it("a wave far away has fine spray, not a bank of fog: no cloud of it is as big as the wave", () => {
    // On the beach inside Långdans, fifty wave heights from where it breaks.
    const spray = createSpray(sea, "high");
    const { x, z } = breakById("langdans");
    const f = frameAt([-642, 2.6, -178]);
    const [ex, , ez] = f.camera.pos;
    const far = Math.hypot(x - ex, z - ez);
    f.camera.forward = [(x - ex) / far, 0, (z - ez) / far];
    const lumps: number[] = [];
    const mist: number[] = [];
    const tops: number[] = [];
    run(spray, f, TWO_WAVES, 15, (i) => {
      if (i % 5 !== 0) return;
      for (const s of drawn(spray)) {
        if (s.alpha < 0.05 || Math.hypot(s.x - x, s.z - z) > 220) continue;
        const near = sea.state(s.x, s.z, f.time, water);
        const { H } = sea.state(s.x - near.nx * near.s, s.z - near.nz * near.s, f.time, water);
        if (H < 1) continue;
        if (isLump(s) || isPlume(s)) lumps.push(s.size / H);
        else if (s.picture < 6 || (s.picture > 12 && s.picture < 16)) {
          mist.push(s.size / H);
          tops.push((s.y + 0.6 * s.size) / H);
        }
      }
    });
    expect(lumps.length).toBeGreaterThan(1000);
    expect(mist.length).toBeGreaterThan(1000);
    expect(top(lumps, 0.95)).toBeLessThan(0.7);
    expect(top(mist, 0.95)).toBeLessThan(1.2);
    expect(top(tops, 0.99)).toBeLessThan(3);
  });
});

describe("where it meets the water", () => {
  it("haze knows how far off it is, over a crest and under a lip: where it does not, the water cuts it with a straight edge", () => {
    const spray = createSpray(sea, "medium");
    const f = at("mormor");
    const there = makeWater();
    const wrong: number[] = [];
    run(spray, f, 13, 60, (i) => {
      if (i % 60 !== 0) return;
      for (const s of drawn(spray)) {
        // The pictures of mist (3 to 5) and of the torn veil (13 to 15).
        if (s.picture < 3 || (s.picture > 5 && s.picture < 13) || s.picture > 15 || Math.hypot(s.x - f.camera.pos[0], s.z - f.camera.pos[2]) > 60) continue;
        const { nx, nz, s: ahead, W, H, B } = sea.at(s.x, s.z, f.time, water);
        if (B < -0.9) continue;
        // The nearest piece of the wave, found the slow way: all along the way it runs.
        let near = Infinity;
        for (let sigma = -3; sigma < 4; sigma += 0.06) {
          const on = sigma * W - ahead;
          sea.at(s.x + nx * on, s.z + nz * on, f.time, there);
          near = Math.min(near, Math.hypot((there.x - s.x) * nx + (there.z - s.z) * nz, there.y - s.y));
        }
        if (near < 2.5) wrong.push((Math.abs(s.off) - near) / H);
      }
    });
    expect(wrong.length).toBeGreaterThan(400);
    expect(top(wrong, 0.9)).toBeLessThan(0.1);
  });
});

describe("the light on it", () => {
  type Lit = { x: number; y: number; z: number; t: number; sun: number; wave: number };
  /** The spray of a big wave with the sun behind it, or before it: how much sun each piece has, and through how much wave the light comes, m. */
  const lit = (behind: boolean): Lit[] => {
    const f = at("mormor");
    const { nx, nz } = sea.state(f.camera.pos[0], f.camera.pos[2], f.time, water);
    const side = behind ? -1 : 1;
    const kept = air.uSunDir.value.clone();
    air.uSunDir.value.set(nx * side, 0.45, nz * side).normalize();
    const spray = createSpray(sea, "high");
    const all: Lit[] = [];
    run(spray, f, 13, 30, (i) => {
      if (i % 15 !== 0) return;
      const a = raw(spray);
      for (let q = 0; q < geometryOf(spray).instanceCount; q++) {
        const both = a[q * FLOATS + 10];
        const quarters = Math.floor(both / 2);
        const [x, y, z] = a.subarray(q * FLOATS);
        all.push({ x, y, z, t: f.time, sun: both - 2 * quarters, wave: quarters / 4 });
      }
    });
    air.uSunDir.value.copy(kept);
    spray.dispose();
    return all;
  };
  const mean = (all: Lit[]): number => all.reduce((sum, s) => sum + s.sun, 0) / all.length;

  it("in the shade of a wave the light comes to it through the water, as it does to the foam there, and then not over it as well", () => {
    const shade = lit(true);
    for (const { sun, wave } of shade) {
      expect(sun).toBeGreaterThanOrEqual(0);
      expect(sun).toBeLessThan(2);
      expect(wave).toBeGreaterThanOrEqual(0);
      expect(wave).toBeLessThanOrEqual(99);
    }
    const through = shade.filter((s) => s.wave < 12);
    expect(through.length).toBeGreaterThan(300);
    expect(mean(through)).toBeLessThan(0.8 * mean(lit(false)));
    // Each has its own light, also after it has taken the place of one that is gone: none is green in full daylight.
    expect(shade.filter((s) => s.wave < 6).length).toBeGreaterThan(100);
    expect(shade.filter((s) => s.wave < 6 && s.sun > 0.85).length).toBe(0);
  });

  it("under a lip it is in a cave, wherever the sun stands: less of the sun, and green; and nowhere else before a sunny wave", () => {
    const sunny = lit(false);
    const outside = sunny.filter((s) => s.wave === 99);
    const under = sunny.filter((s) => s.wave < 40);
    expect(outside.length).toBeGreaterThan(1000);
    expect(under.length).toBeGreaterThan(1000);
    expect(mean(under)).toBeLessThan(0.7 * mean(outside));
    // The light follows a piece with a little delay: some have just left.
    const astray = under.filter(({ x, y, z, t }) => {
      const w = sea.at(x, z, t, water);
      return w.K < 0.01 || w.B < 0.3 || w.B > 3 || w.s < -0.15 * w.H || y > 0.85 * w.H;
    });
    expect(astray.length).toBeLessThan(0.03 * under.length);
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
      expect(Math.max(...fan.map((s) => s.y)) - f.rider.pos[1]).toBeGreaterThan(1.2);
      f.rider.spray = 0;
      f.rider.pose.speed = 3;
      f.rider.vel = [0, 0, -3];
      run(spray, f, 3, 60, () => glide(f, 1 / 60));
      expect(spray.count).toBeLessThan(20);
    }
  });

  it("throws a wing and not a splash: it hangs together, it climbs away from him, and it leaves him free to be seen from behind", () => {
    const spray = createSpray(sea, "high");
    const f = carving();
    run(spray, f, 2, 60, () => glide(f, 1 / 60));
    const [x0, y0, z0] = f.rider.pos;
    const [, ey, ez] = f.camera.pos;
    const fan = drawn(spray).filter((s) => s.alpha > 0.15);
    expect(fan.length).toBeGreaterThan(200);
    // A slice of it, some metres behind him and across his way (positive to the outside, which is west of him here): low by his track, high outside.
    const cut = fan.filter((s) => Math.abs(s.z - z0 - 4.5) < 0.6).map((s) => ({ out: x0 - s.x, up: s.y - y0 }));
    expect(cut.length).toBeGreaterThan(30);
    const mean = (from: number, to: number): number => {
      const part = cut.filter((p) => p.out >= from && p.out < to);
      return part.reduce((sum, p) => sum + p.up, 0) / part.length;
    };
    expect(mean(1.6, 3.4)).toBeGreaterThan(mean(-0.5, 1) + 0.5);
    // It is thin: how far they stray from the straight line through them.
    const n = cut.length;
    const [ox, oy] = [cut.reduce((a, p) => a + p.out, 0) / n, cut.reduce((a, p) => a + p.up, 0) / n];
    const slope = cut.reduce((a, p) => a + (p.out - ox) * (p.up - oy), 0) / cut.reduce((a, p) => a + (p.out - ox) ** 2, 0);
    expect(top(cut.map((p) => Math.abs(p.up - oy - slope * (p.out - ox)) / Math.hypot(1, slope)), 0.8)).toBeLessThan(0.4);
    // The eye is behind him: next to nothing of it lies on the way from there to him.
    const inWay = fan.filter((s) => {
      const u = (s.z - z0) / (ez - z0);
      return u > 0.15 && u < 1 && Math.hypot(s.x - x0, s.y - (y0 + 0.75 + (ey - y0 - 0.75) * u)) < 0.5;
    });
    expect(inWay.length).toBeLessThan(fan.length * 0.04);
  });

  it("never hides him while he rides; a wave that has him may", () => {
    const spray = createSpray(sea, "high");
    const f = carving();
    const { uHim } = ((spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial).uniforms;
    run(spray, f, 1, 60, () => glide(f, 1 / 60));
    const [x, y, z] = f.rider.pos;
    expect(uHim.value.w).toBeGreaterThan(0.9);
    expect(Math.hypot(uHim.value.x - x, uHim.value.y - y - 0.85, uHim.value.z - z)).toBeLessThan(0.4);
    // In a turn he lies down on the inside of it, and that is where the gap has to be: to his right, going north, is east.
    for (const side of [1, -1] as const) {
      Object.assign(f.rider.pose, { rail: side, turn: side });
      run(spray, f, 1, 60, () => glide(f, 1 / 60));
      expect((uHim.value.x - f.rider.pos[0]) * side).toBeGreaterThan(0.5);
      expect(uHim.value.y - f.rider.pos[1]).toBeLessThan(0.6);
    }
    f.rider.pose.mode = "fall";
    run(spray, f, 1, 60);
    expect(uHim.value.w).toBeLessThan(0.01);
  });

  it("opens no gap in the spray where a wave stands between him and the eye: it would be a dark spot", () => {
    // From high up over the sea behind the wave, and from where he is followed.
    for (const [behind, height, open] of [[-50, 17, false], [9, 3, true]] as const) {
      const spray = createSpray(sea, "low");
      const { uHim } = ((spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial).uniforms;
      // The big one stands up here now, and its lip has not let go.
      const f = at("mormor", 107.1);
      let [a, b] = [f.camera.pos[0], f.camera.pos[2]];
      // Low on the face, and he stays there.
      const ride = (steps: number): void => {
        const t = f.time + 1 / 60;
        for (let q = 0; q < steps; q++) {
          const { nx, nz, s, W } = sea.state(a, b, t, water);
          a += nx * (1.1 * W - s);
          b += nz * (1.1 * W - s);
        }
        const { x, y, z, nx, nz, B, H } = sea.at(a, b, t, water);
        expect(H).toBeGreaterThan(9);
        expect(B).toBeLessThan(0.7);
        Object.assign(f.rider, { rest: [a, b], pos: [x, y + 0.2, z] });
        f.camera.pos = [x + nx * behind, y + height, z + nz * behind];
      };
      ride(8);
      run(spray, f, 1, 60, () => ride(1));
      if (open) expect(uHim.value.w).toBeGreaterThan(0.9);
      else expect(uHim.value.w).toBeLessThan(0.05);
    }
  });

  it("throws nothing for a man on his feet", () => {
    const spray = createSpray(sea, "high");
    const f = carving(7);
    f.rider.pose.mode = "off";
    run(spray, f, 1, 60, () => glide(f, 1 / 60));
    expect(spray.count).toBe(0);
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

describe("under water", () => {
  /** How many clouds of beaten air there are, and how far from him the furthest is. */
  const sunk = (spray: Spray, f: Frame): { many: number; far: number } => {
    const [x, y, z] = f.rider.pos;
    const all = drawn(spray).filter((s) => s.off > 500);
    return { many: all.length, far: Math.max(0, ...all.map((s) => Math.hypot(s.x - x, s.y - y, s.z - z))) };
  };
  /**
   * He is under a big wave, and stays under the front of it. `hollow`: where along its crest it has got at least this
   * far with breaking. `ahead` of the crest, sigma, and `up` from the water that rests there, m.
   */
  const drowning = (under: number, hollow = -1, ahead = 0.6, up = -1.5): Frame => {
    const f = at("mormor", 107.1);
    Object.assign(f.rider.pose, { mode: "fall", speed: 0 });
    f.camera.under = under;
    let [a, b] = [f.camera.pos[0], f.camera.pos[2]];
    // So far before the crest that passes him by now.
    const before = (sigma: number): void => {
      for (let q = 0; q < 8; q++) {
        const { nx, nz, s, W } = sea.state(a, b, f.time, water);
        a += nx * (sigma * W - s);
        b += nz * (sigma * W - s);
      }
    };
    for (let along = 0; along < 300; along += 5) {
      before(0);
      const { nx, nz, B } = sea.state(a, b, f.time, water);
      if (B >= hollow) break;
      // It breaks from its far end: that way it has got further.
      a += nz * 5;
      b -= nx * 5;
    }
    before(ahead);
    const { x, y, z } = sea.at(a, b, f.time, water);
    Object.assign(f.rider, { rest: [a, b], pos: [x, y + up, z] });
    f.camera.pos = [x, y + up + 0.3, z + 4];
    return f;
  };

  it("it is white all round him while the wave is over him, and clears when it has gone", () => {
    const spray = createSpray(sea, "high");
    const f = drowning(1);
    run(spray, f, 0.8, 60);
    const wild = sunk(spray, f);
    expect(wild.many).toBeGreaterThan(12);
    expect(wild.far).toBeLessThan(9);
    // The wave runs on, and he does not.
    run(spray, f, 5, 60);
    expect(sunk(spray, f).many).toBe(0);
    expect(spray.count).toBeLessThanOrEqual(SPRAY_BUDGET.high);
  });

  it("it grows from him outwards: the first clouds of it are with him, and none hangs far off by itself", () => {
    const far = (since: number): number => {
      const spray = createSpray(sea, "high");
      const f = drowning(1, 0.5);
      f.rider.pose.modeTime = since;
      run(spray, f, 0.1, 60);
      return sunk(spray, f).far;
    };
    expect(far(0)).toBeLessThan(2);
    expect(far(2)).toBeGreaterThan(2.3);
  });

  it("where a wave is hollow it is the thickest, and no lump is without its haze: alone it would be a ball of wool with an edge", () => {
    const spray = createSpray(sea, "high");
    const f = drowning(1, 1);
    let lumps = 0;
    let haze = 0;
    run(spray, f, 1, 60, () => {
      for (const s of drawn(spray)) {
        if (s.off < 500 || s.picture > 5) continue;
        if (isLump(s)) lumps++;
        else haze++;
      }
    });
    expect(lumps).toBeGreaterThan(200);
    expect(haze).toBeGreaterThan(lumps);
  });

  it("knows how deep it is: what has come out into the hollow of the wave is gone, what is well inside is there", () => {
    const spray = createSpray(sea, "high");
    // Thrown through the hollow of it, down to the water at its foot.
    const f = drowning(1, 1, 1.7, 0.5);
    const sheets: Sheet[] = [];
    const out: number[] = [];
    const deep: number[] = [];
    run(spray, f, 1.6, 60, (i) => {
      if (i % 4 !== 0) return;
      for (const s of drawn(spray)) {
        if (s.off < 500) continue;
        expect(s.off).toBeGreaterThanOrEqual(1000);
        // From the lowest up: under the first is the sea, over it air, over the second the lip, over the third the sky.
        sheetsAt(sea, s.x, s.z, f.time, sheets);
        if (sheets.length % 2 === 0) continue;
        const H = sea.state(s.x, s.z, f.time, water).H;
        const near = Math.min(...sheets.map((q) => Math.abs(q.y - s.y))) / H;
        if (near < 0.06) continue;
        if (sheets.filter((q) => q.y < s.y).length % 2 === 1) out.push((s.off - 1000) / H);
        else deep.push((s.off - 1000) / H);
      }
    });
    expect(out.length).toBeGreaterThan(50);
    expect(top(out, 0.9)).toBeLessThan(0.01);
    expect(deep.length).toBeGreaterThan(50);
    expect(top(deep, 0.1)).toBeGreaterThan(0.01);
  });

  it("somebody who dives under a wave has it over him as well, round the middle of him", () => {
    const spray = createSpray(sea, "high");
    const f = drowning(1);
    // On foot he is told by his feet, and he hangs under them.
    f.rider.pose.mode = "off";
    f.rider.pos[1] -= 1.1;
    run(spray, f, 0.5, 60);
    const all = drawn(spray).filter((s) => s.off > 500);
    expect(all.length).toBeGreaterThan(8);
    const mid = all.reduce((sum, s) => sum + s.y, 0) / all.length;
    expect(Math.abs(mid - (f.rider.pos[1] + 1.1))).toBeLessThan(1);
  });

  it("nobody pays for it who is not down there", () => {
    const spray = createSpray(sea, "high");
    const f = drowning(0);
    run(spray, f, 0.8, 60);
    expect(sunk(spray, f).many).toBe(0);
    // On a calm sea there is no wave to beat it.
    const calm = carving();
    Object.assign(calm.rider.pose, { mode: "fall", speed: 0 });
    calm.camera.under = 1;
    run(spray, calm, 1, 60);
    expect(sunk(spray, calm).many).toBe(0);
    // Unless he fell just now: he takes the air down with him.
    spray.burst("fall", calm.rider.pos, 6);
    run(spray, calm, 0.1, 60);
    expect(sunk(spray, calm).many).toBeGreaterThan(15);
  });

  it("who jumps in from a height takes air down with him and leaves it behind; who slips in takes next to none", () => {
    const dive = (height: number): { most: number; left: number } => {
      const spray = createSpray(sea, "high");
      const f = carving(0);
      const { pos, vel } = f.rider;
      f.rider.pose.mode = "off";
      f.camera.under = 1;
      const surface = pos[1];
      vel[1] = -5;
      spray.update(f);
      spray.burst("splash", pos, 0.25 + 0.09 * height, [0, -1.4 * height, 0]);
      let most = 0;
      run(spray, f, 0.8, 60, () => {
        pos[1] -= 5 / 60;
        const all = drawn(spray).filter((s) => s.off > 500);
        most = Math.max(most, all.length);
        // A tail from him up to where he went in: of single bubbles and haze, no lumps.
        for (const s of all) {
          expect(s.y).toBeGreaterThan(pos[1] - 0.6);
          expect(s.y).toBeLessThan(surface + 0.8);
          expect(Math.hypot(s.x - pos[0], s.z - pos[2])).toBeLessThan(2.5);
          expect(s.picture).toBeGreaterThan(2);
        }
      });
      // He hangs there. It does not.
      vel[1] = 0;
      run(spray, f, 4, 60);
      return { most, left: sunk(spray, f).many };
    };
    const high = dive(9);
    expect(high.most).toBeGreaterThan(60);
    expect(high.left).toBeLessThan(12);
    expect(dive(0.1).most).toBeLessThan(12);
  });

  it("he comes out of the white again: it gives way for him down there too", () => {
    const spray = createSpray(sea, "low");
    const f = drowning(1);
    const { uHim } = ((spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial).uniforms;
    run(spray, f, 1, 60);
    expect(uHim.value.w).toBeGreaterThan(0.6);
  });
});

describe("the bursts", () => {
  const here: V3 = [CALM[0], 0, CALM[2] - 12];
  const calmly = (): { spray: Spray; f: Frame } => {
    const spray = createSpray(sea, "high");
    const f = frameAt(CALM);
    spray.update(f);
    here[1] = sea.at(here[0], here[2], f.time, water).y;
    return { spray, f };
  };

  it.each(KINDS)("%s: goes up where it happens and comes down again", (kind) => {
    const { spray, f } = calmly();
    spray.burst(kind, here, kind === "splash" || kind === "float" ? 1 : 8);
    expect(spray.count).toBeGreaterThan(40);
    run(spray, f, 0.2, 60);
    const all = drawn(spray);
    for (const s of all) expect(Math.hypot(s.x - here[0], s.z - here[2])).toBeLessThan(12);
    expect(Math.max(...all.map((s) => s.y)) - here[1]).toBeGreaterThan(0.7);
    run(spray, f, 9, 60);
    expect(spray.count).toBe(0);
  });

  it("a step in the shallows is a step, and not a board coming down; who runs throws more than who walks", () => {
    const thrown = (size: number, speed = 1.5): { many: number; high: number; big: number } => {
      const { spray, f } = calmly();
      // On his feet, right there.
      f.rider.pose.mode = "off";
      Object.assign(f.rider, { pos: [...here], rest: [here[0], here[2]], vel: [0, 0, -speed] });
      run(spray, f, 1 / 60, 60);
      spray.burst("splash", here, size, [0, 0, -speed]);
      const many = spray.count;
      let high = 0;
      let big = 0;
      for (let q = 0; q < 24; q++) {
        run(spray, f, 1 / 60, 60);
        for (const s of drawn(spray)) {
          high = Math.max(high, s.y - here[1]);
          big = Math.max(big, s.size);
        }
      }
      return { many, high, big };
    };
    // He wades, swims and jumps in (game.ts): these come several times a second.
    const step = thrown(0.1);
    expect(step.many).toBeGreaterThan(8);
    expect(step.many).toBeLessThan(40);
    expect(step.high).toBeLessThan(0.55);
    expect(step.big).toBeLessThan(0.3);
    const running = thrown(0.1, 5.5);
    expect(running.many).toBeGreaterThan(step.many * 1.5);
    expect(running.high).toBeGreaterThan(step.high * 1.4);
    expect(running.high).toBeLessThan(1.6);
    const hop = thrown(0.3);
    expect(hop.high).toBeGreaterThan(step.high * 1.5);
    const board = thrown(1);
    expect(board.high).toBeGreaterThan(1.8);
    expect(board.many).toBeGreaterThan(120);
  });

  it("is seen when he has no wave before him: what his own feet throw up does not give way for him", () => {
    const { spray, f } = calmly();
    const { uHim } = ((spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial).uniforms;
    f.rider.pose.mode = "off";
    Object.assign(f.rider, { pos: [...here], rest: [here[0], here[2]] });
    f.camera.pos = [here[0], here[1] + 6, here[2] + 8];
    run(spray, f, 1, 60);
    expect(uHim.value.w).toBeLessThan(0.05);
    // On his board the same place is kept clear before him.
    f.rider.pose.mode = "ride";
    run(spray, f, 1, 60);
    expect(uHim.value.w).toBeGreaterThan(0.9);
  });

  it("is finer the nearer the eye: right before the lens a big picture of drops would be scraps of paper", () => {
    const biggest = (away: number): number => {
      const spray = createSpray(sea, "high");
      const f = frameAt([here[0], 3, here[2] + away]);
      spray.update(f);
      spray.burst("splash", here, 1);
      let big = 0;
      run(spray, f, 0.8, 60, () => {
        for (const s of drawn(spray)) if (s.alpha > 0.1 && ((s.picture > 5 && s.picture < 9) || s.picture === 11 || s.picture === 12)) big = Math.max(big, s.size);
      });
      return big;
    };
    const near = biggest(5);
    expect(near).toBeGreaterThan(0.2);
    expect(near).toBeLessThan(1);
    expect(biggest(30)).toBeGreaterThan(near * 1.4);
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
    const [w, h, cell] = [640, 640, 128];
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
        expect(ink / (cell * cell * 255), `picture ${(row * w) / cell + col}`).toBeGreaterThan(0.015);
      }
  });

  it("only that part of a picture is drawn that has water in it, and no drop of it is left out", () => {
    const spray = createSpray(sea, "low");
    const { uniforms } = (spray.group.children[0] as THREE.Mesh).material as THREE.ShaderMaterial;
    const edge = (uniforms.uEdge.value as THREE.DataTexture).image;
    const levels = edge.width / 2;
    const [w, cell] = [640, 128];
    const sheet = drawAtlas();
    // To the right, up, left, down; and between them.
    const ways = [[1, 0], [0, 1], [-1, 0], [0, -1], [1, 1], [-1, 1], [-1, -1], [1, -1]].map(([x, y]) => [x / Math.hypot(x, y), y / Math.hypot(x, y)]);
    let kept = 0;
    let most = -Infinity;
    for (let q = 0; q < edge.height; q++)
      for (let level = 0; level < levels; level++) {
        const reach = ways.map((_, k) => ((edge.data as Uint8Array)[(q * levels + level) * 8 + k] / 255) * 3 - 1.5);
        let inside = 0;
        for (let j = 0; j < cell; j++)
          for (let k = 0; k < cell; k++) {
            const [x, y] = [((k + 0.5) / cell) * 2 - 1, ((j + 0.5) / cell) * 2 - 1];
            const over = Math.max(...ways.map(([a, b], i) => a * x + b * y - reach[i]));
            if (over <= 0) inside++;
            const strong = sheet[((Math.floor(q / 5) * cell + j) * w + (q % 5) * cell + k) * 4 + 3] / 255;
            // All of it, and of what is between two texels as well.
            if (strong > 0 && strong >= 0.7 * (level / levels) ** 2) most = Math.max(most, over + 1 / cell);
          }
        if (level === 1) kept += inside / (cell * cell) / edge.height;
      }
    expect(most).toBeLessThan(0);
    expect(kept).toBeLessThan(0.7);
    spray.dispose();
  });

  it("gives everything back", () => {
    const spray = createSpray(sea, "low");
    const mesh = spray.group.children[0] as THREE.Mesh;
    const material = mesh.material as THREE.ShaderMaterial;
    const gone: string[] = [];
    mesh.geometry.addEventListener("dispose", () => gone.push("geometry"));
    material.addEventListener("dispose", () => gone.push("material"));
    (material.uniforms.uAtlas.value as THREE.Texture).addEventListener("dispose", () => gone.push("atlas"));
    (material.uniforms.uEdge.value as THREE.Texture).addEventListener("dispose", () => gone.push("edge"));
    spray.dispose();
    expect(gone.sort()).toEqual(["atlas", "edge", "geometry", "material"]);
    expect(spray.group.children).toHaveLength(0);
    expect(spray.count).toBe(0);
  });
});
