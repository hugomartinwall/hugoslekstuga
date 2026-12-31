import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { TYPE } from "../../lib/house/type";

const css = readFileSync("app/(house)/house.css", "utf8");
const inCss = [...css.matchAll(/src:\s*url\("([^"]+)"\)/g)].map((m) => m[1]);

describe("the house's two fonts", () => {
  it("are asked for ahead at the address the stylesheet has", () => {
    // one letter of difference, and a browser fetches the file twice
    expect(inCss).toEqual([...TYPE]);
  });

  it.each(TYPE)("%s carries the stamp of what is in it", (address) => {
    const [path, stamp] = address.split("?v=");
    const file = readFileSync(`public${path}`);
    expect(file.subarray(0, 4).toString()).toBe("wOF2");
    expect(stamp).toBe(createHash("sha256").update(file).digest("hex").slice(0, 8));
  });
});
