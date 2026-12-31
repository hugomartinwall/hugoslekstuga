import { describe, expect, it } from "vitest";
import { SIGMA_MAX } from "../../lib/dyning/sea/profile";
import { SEA_GLSL } from "../../lib/dyning/sea/glsl";
import { breakWobble, CROSS_SEAS, hollowOf, setSize, smooth01, TAU, widthOf } from "../../lib/dyning/sea/sea";

/**
 * The board rides sea.ts and the eye sees glsl.ts. The shader's small sums
 * are read out of its own text here and run beside the board's. The big
 * ones need a graphics card: scripts/dyning/parity.mjs asks a real one.
 */

/** One function of the shader, as a function of numbers. A `vec2` comes in as {x, y}. */
function fromShader(name: string): (...args: unknown[]) => number {
  const at = SEA_GLSL.indexOf(`float ${name}(`);
  expect(at, name).toBeGreaterThan(-1);
  const open = SEA_GLSL.indexOf("{", at);
  let end = open;
  for (let deep = 0; ; end++) {
    if (SEA_GLSL[end] === "{") deep++;
    if (SEA_GLSL[end] === "}" && --deep === 0) break;
  }
  const args = SEA_GLSL.slice(SEA_GLSL.indexOf("(", at) + 1, SEA_GLSL.indexOf(")", at)).replace(/\b(float|vec2)\s+/g, "");
  const body = SEA_GLSL.slice(open + 1, end).replace(/\bfloat\s+/g, "let ");
  const make = new Function("dySm", "uPeriod", `const { sin, cos, min, max, abs, floor } = Math; const clamp = (x, a, b) => Math.min(b, Math.max(a, x)); return (${args}) => { ${body} };`);
  return make(name === "dySm" ? null : fromShader("dySm"), 13) as (...a: unknown[]) => number;
}

const steps = (from: number, to: number, n: number) => Array.from({ length: n }, (_, i) => from + ((to - from) * i) / (n - 1));

describe("the shader's sums and the board's", () => {
  it("ease the same way, forwards and backwards", () => {
    const gl = fromShader("dySm");
    for (const x of steps(-2, 2, 41)) {
      expect(gl(-1, 1, x)).toBeCloseTo(smooth01(-1, 1, x), 12);
      expect(gl(1.4, -0.3, x)).toBeCloseTo(smooth01(1.4, -0.3, x), 12);
    }
  });

  it("size every wave of a set alike", () => {
    const gl = fromShader("dySetSize");
    for (let k = -40; k < 200; k++) expect(gl(k)).toBeCloseTo(setSize(k), 9);
  });

  it("break every wave at the same places", () => {
    const gl = fromShader("dyWobble");
    for (let k = 0; k < 30; k++) for (const x of [-1400, -320, 7, 880]) expect(gl(k, { x, y: x * 0.7 - 90 })).toBeCloseTo(breakWobble(k, x, x * 0.7 - 90), 9);
  });

  it("make them as wide and as hollow", () => {
    const wide = fromShader("dyWidth");
    const hollow = fromShader("dyHollow");
    for (const B of steps(-1, 5, 25))
      for (const H of [0.3, 1.2, 2.4, 6, 13]) {
        expect(wide(B, H, 4 + H)).toBeCloseTo(widthOf(B, H, 4 + H, 13), 9);
        expect(hollow(Math.max(0, B / 5), H)).toBeCloseTo(hollowOf(Math.max(0, B / 5), H), 9);
      }
  });

  it("run the same small seas under them, and stop at the same end of the shape", () => {
    for (const [len, amp] of CROSS_SEAS) {
      expect(SEA_GLSL).toContain(String(TAU / len));
      expect(SEA_GLSL).toContain(`float A = ${amp} * open`);
    }
    expect(SEA_GLSL).toContain(`abs(sigma) / ${Number.isInteger(SIGMA_MAX) ? `${SIGMA_MAX}.0` : SIGMA_MAX}`);
  });
});
