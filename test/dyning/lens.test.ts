import { describe, expect, it } from "vitest";
import { createPost, landing } from "../../lib/dyning/render/post";

/** The glass before the eye, when it comes up out of the water: what runs down it is pretty, and he is what one looks at. */

/** The same throws of the dice every time. */
function dice(seed: number): () => number {
  let x = seed * 7919 + 13;
  return () => (x = (x * 48271) % 2147483647) / 2147483647;
}

describe("drops on the lens", () => {
  const him = [0.47, 0.45] as const;

  it("the big ones leave him free, on a wide page and on a tall one", () => {
    for (const aspect of [16 / 9, 844 / 390, 390 / 844]) {
      const d = dice(3);
      for (let i = 0; i < 4000; i++) {
        const [x, y] = landing(0.02, him, aspect, d);
        expect(Math.hypot((x - him[0]) * aspect, y - him[1]), `${aspect} ${i}`).toBeGreaterThan(0.2);
      }
    }
  });

  it("the small ones are everywhere, and so is everything when he is not in the picture", () => {
    for (const [size, where] of [[0.006, him], [0.02, null]] as const) {
      const d = dice(5);
      let near = 0;
      for (let i = 0; i < 4000; i++) {
        const [x, y] = landing(size, where, 16 / 9, d);
        expect(x).toBeGreaterThanOrEqual(0);
        expect(x).toBeLessThanOrEqual(1);
        expect(y).toBeLessThanOrEqual(1.1);
        if (Math.hypot((x - him[0]) * (16 / 9), y - him[1]) < 0.2) near++;
      }
      expect(near).toBeGreaterThan(100);
    }
  });

  it("does not look for a place for ever", () => {
    let thrown = 0;
    landing(0.03, [0.5, 0.5], 0.1, () => (thrown++, 0.5));
    expect(thrown).toBeLessThan(20);
  });
});

describe("the picture behind the lens", () => {
  it("has exactly the canvas's pixels, or every line of it would fall between two of them", () => {
    let into: { width: number; height: number } | null = null;
    const card = {
      getContext: () => ({ getExtension: () => ({}), getInternalformatParameter: () => [4] }),
      getRenderTarget: () => null,
      setRenderTarget: (t: typeof into) => void (into = t ?? into),
      compile: () => new Set(),
    };
    const post = createPost(card as never, "high");
    for (const [w, h, dpr] of [[1511, 829, 1.6], [1512, 830, 1.6], [1535, 863, 1.25], [1279, 719, 1.5], [391, 845, 1.5]]) {
      post.resize(w, h, dpr);
      post.prepare({} as never, {} as never, {} as never);
      // So three.js makes the canvas.
      expect(into, `${w}x${h} ${dpr}`).toMatchObject({ width: Math.floor(w * dpr), height: Math.floor(h * dpr) });
    }
  });
});
