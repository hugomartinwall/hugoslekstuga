/**
 * What the game's shaders may not leave to the card.
 *
 * GLSL does not say what pow(x, y) is where x lies below nought, and not for a
 * square either. One card multiplies; another goes by the logarithm and has no
 * number there at all. The track of the board is painted out of its own last
 * picture and would never be rid of that again, and a cosine that rounding has
 * made a hair more than one is enough for it. So each of them has to say, in
 * its place or where the name in it is made, that it cannot come to that.
 */
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const ROOT = join(__dirname, "../../lib/dyning");

/** What begins at `from`, cut at the commas that are its own, up to the bracket or the semicolon that ends it. */
function pieces(s: string, from: number): string[] {
  const out: string[] = [];
  let deep = 0;
  let at = from;
  for (let i = from; i < s.length; i++) {
    const end = s[i] === ";" || (deep === 0 && ")]}".includes(s[i]));
    if (end || (deep === 0 && s[i] === ",")) {
      out.push(s.slice(at, i).trim());
      at = i + 1;
      if (end) break;
    } else if ("([{".includes(s[i])) deep++;
    else if (")]}".includes(s[i])) deep--;
  }
  return out;
}

/** Right for a reason that does not stand there. */
const KNOWN = new Map([
  ["G.z", "bytes of the painted ground (terrain.ts)"],
  ["h.z + 1e-4", "a hash ends in fract"],
  ["1.0 + g * g - 2.0 * g * mu", "mu is a cosine: (1 - g) squared at the least"],
  ["1.52 - 1.44 * mu", "the same, with the numbers in it"],
  ["ahead / (0.5 + 0.8 * H)", "ahead is held at nought, and so is the height of a wave"],
  ["1.0 + max(x - ${FILM.line.toFixed(3)}, 0.0) * ${(1 / (1 - FILM.line) / FILM.far).toFixed(5)}", "one and more"],
]);

/** Whether it is never below nought or, with `top`, never above one. `above`: all that stands over it, where its names are made. */
function held(x: string, above: string, top = false): boolean {
  if (/^[\d.]+(e-\d+)?$/.test(x)) return !top || Number(x) <= 1;
  const call = /^(\w+)\(.*\)$/s.exec(x);
  if (call) {
    const a = pieces(x, call[1].length + 1);
    const so = (v: string): boolean => held(v, above, top);
    if (/^(saturate|fract|smoothstep)$/.test(call[1])) return true;
    if (/^(abs|sqrt|length|exp)$/.test(call[1])) return !top;
    if (call[1] === "clamp") return so(a[top ? 2 : 1]);
    if (call[1] === (top ? "min" : "max")) return a.some(so);
    return /^(min|max|vec3)$/.test(call[1]) && a.every(so);
  }
  if (!top && x.startsWith("1.0 - ")) return held(x.slice(6), above, true);
  if (!/^\w+$/.test(x)) return false;
  for (const made of [...above.matchAll(new RegExp(`\\b${x} = `, "g"))].reverse()) {
    const [of] = pieces(above, made.index + made[0].length);
    // The line that is being read is not done yet.
    if (!of) continue;
    if (!held(of, above.slice(0, made.index), top)) return false;
    // What is made in a block that is shut again may not have been made at all: then the one before it counts as well.
    const since = above.slice(made.index);
    if (since.split("{").length >= since.split("}").length) return true;
  }
  return false;
}

describe("the shaders", () => {
  it("read a coarse copy of the foam for slow noise only, never for its slopes", () => {
    // Where the sea is seen aslant `softly` takes a copy that is coarse to both sides. How high the foam lies can be told from it. How steep
    // it is cannot: that is in the finest copies, and it is what makes white water rough from afar.
    const sea = readFileSync(join(ROOT, "render/water.ts"), "utf8");
    const calls = [...sea.matchAll(/(?<!vec4 )\bsoftly\(/g)];
    expect(calls.length).toBeGreaterThan(3);
    for (const m of calls) {
      let end = m.index + m[0].length;
      for (let deep = 1; deep > 0; end++) deep += sea[end] === "(" ? 1 : sea[end] === ")" ? -1 : 0;
      expect(sea.slice(m.index, end + 2)).toMatch(/\)\.[rg]$/);
    }
  });

  it("ask no card for a power of what may lie below nought", () => {
    const open: string[] = [];
    let all = 0;
    for (const file of readdirSync(ROOT, { recursive: true }) as string[]) {
      if (!/\.tsx?$/.test(file)) continue;
      const s = readFileSync(join(ROOT, file), "utf8");
      for (const m of s.matchAll(/(?<!Math\.)\bpow\(/g)) {
        all++;
        const [base] = pieces(s, m.index + 4);
        if (!KNOWN.has(base) && !held(base, s.slice(0, m.index))) open.push(`${file}:${s.slice(0, m.index).split("\n").length} pow(${base}, …)`);
      }
    }
    expect(all).toBeGreaterThan(50);
    expect(open).toEqual([]);
  });
});
