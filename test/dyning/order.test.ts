/**
 * Who is painted before whom. What is covered afterwards was painted for
 * nothing, and the two dear ones are the sea and the ground: on land they
 * wait for what stands before them, at sea the water goes first.
 */
import { readFileSync } from "node:fs";
import { AlwaysStencilFunc, EqualStencilFunc, KeepStencilOp, Object3D, ReplaceStencilOp, type Material, type Mesh, type WebGLRenderTarget } from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { describe, expect, it, vi } from "vitest";
import { createCreatures } from "../../lib/dyning/render/creatures";
import { seaTurns, TURN } from "../../lib/dyning/render/order";
import { createPost } from "../../lib/dyning/render/post";
import { createWater } from "../../lib/dyning/render/water";
import type { Frame, Move } from "../../lib/dyning/types";

const at = (mode: Frame["mode"], move: Move = "ground") => ({ mode, man: { pose: { move } } }) as unknown as Frame;

/** The sea with three things laid over it, as water.ts and creatures.ts make them. */
function sea() {
  const [water, shade, ghost, foam] = [-1, -0.9, -0.8, -0.7].map((n) => Object.assign(new Object3D(), { renderOrder: n }));
  const all = [water, shade, ghost, foam];
  return { all, turn: seaTurns(water, [shade, ghost, foam]), orders: () => all.map((o) => o.renderOrder) };
}

describe("who is painted before whom", () => {
  it("on land: houses and people, plants, the ground, the sea, and the sky last", () => {
    const { turn, orders } = sea();
    for (const move of ["ground", "air", "climb", "zip", "hang"] as const) {
      turn(at("foot", move));
      const [water] = orders();
      expect([0, TURN.plants, TURN.ground, water, TURN.sky]).toEqual([0, TURN.plants, TURN.ground, water, TURN.sky].sort((a, b) => a - b));
      expect(new Set([0, TURN.plants, TURN.ground, water, TURN.sky]).size).toBe(5);
    }
  });

  it("out on the water, on the board or swimming, the sea goes before everything", () => {
    const { turn, orders } = sea();
    for (const frame of [at("surf"), at("foot", "swim"), at("foot", "under")]) {
      turn(at("foot"));
      turn(frame);
      expect(Math.max(...orders())).toBeLessThan(0);
    }
  });

  it("what is laid over the sea always comes right after it, in the order it was laid, with nothing in between", () => {
    const { turn, orders } = sea();
    for (const frame of [at("surf"), at("foot"), at("foot", "swim"), at("foot"), at("surf"), at("foot", "climb")]) {
      turn(frame);
      const now = orders();
      expect(now).toEqual([...now].sort((a, b) => a - b));
      expect(new Set(now).size).toBe(4);
      for (const other of [0, ...Object.values(TURN)]) expect(other > now[0] && other < now[3]).toBe(false);
    }
  });
});

describe("what is laid on the water", () => {
  /** As much of a card as it takes to make something for it. */
  let into: WebGLRenderTarget | null = null;
  const card = {
    capabilities: { getMaxAnisotropy: () => 8 },
    getContext: () => ({ getExtension: () => ({}), getInternalformatParameter: () => [4] }),
    getRenderTarget: () => null,
    setRenderTarget: (t: WebGLRenderTarget | null) => void (into = t ?? into),
    compile: () => new Set(),
    shadowMap: {},
    render: () => {},
  } as never;

  it("lies on the water and on nothing else, whoever was painted first", async () => {
    // An animal's drawing stands a little on this side of its place. So it came out before the pile it swam behind, and lay like a veil
    // over the dry shell of a turtle that had come up for air, as soon as those were painted before the sea.
    vi.stubGlobal("self", globalThis);
    const file = readFileSync("public/dyning/creatures.v1.glb");
    const gltf = await new GLTFLoader().parseAsync(Uint8Array.from(file).buffer, "");
    vi.unstubAllGlobals();
    const { group, laid } = createCreatures(gltf, { heightAt: () => 0, depthAt: () => 20 }, "high");
    const all: (Mesh & { material: Material })[] = [];
    group.traverse((o) => "isMesh" in o && all.push(o as never));
    // Whatever is solid and leaves nothing in the depth has to be told where it may be.
    const flat = all.filter((m) => !m.material.transparent && !m.material.depthWrite);
    expect(flat.length).toBeGreaterThan(5);
    expect(new Set(laid)).toEqual(new Set(flat));

    const sea = createWater(card, {} as never, "low").mesh.material as Material;
    expect(sea).toMatchObject({ stencilWrite: true, stencilFunc: AlwaysStencilFunc, stencilZPass: ReplaceStencilOp, stencilZFail: KeepStencilOp });
    expect(sea.stencilRef).not.toBe(0);
    for (const { name, material } of flat)
      expect(material, name).toMatchObject({ stencilWrite: true, stencilFunc: EqualStencilFunc, stencilRef: sea.stencilRef, stencilZPass: KeepStencilOp, stencilFail: KeepStencilOp });
    // It stands back as far as the ground does (ground.test.ts), or the line where the two meet would move up the beach.
    expect(sea).toMatchObject({ polygonOffset: true, polygonOffsetFactor: 0, polygonOffsetUnits: 1 });
    // And the picture has room for the mark that the sea leaves.
    createPost(card, "high").prepare(new Object3D(), {} as never, {} as never);
    expect(into?.stencilBuffer).toBe(true);
  });
});
