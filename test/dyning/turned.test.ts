/**
 * The phone is turned while the chart is open. For one moment the page has its new size and the words beside the island
 * still lie where they lay in the old one, over the whole width: the room that was left for the island was none, the plan
 * divided by it, and nobody measured again. He had a flat green page until he closed it.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { PLACES } from "../../lib/dyning/content/places";
import { planChart, type DoorSpot } from "../../lib/dyning/ui/chart-plan";

const SIZES: readonly (readonly [w: number, h: number])[] = [[390, 844], [844, 390], [320, 568], [568, 320], [768, 1024], [1024, 768], [1366, 768], [1920, 1080], [200, 120], [1, 1]];

describe("the chart, while the phone is being turned", () => {
  it("has an island on it and no number that is none, wherever the words lie just then", () => {
    const seen = PLACES.map((p) => p.id);
    const doors: DoorSpot[] = [{ id: "home", x: 10, z: -80 }, { id: "shop", x: 30, z: -92 }];
    for (const [w, h] of SIZES)
      for (const list of [0, 160, w / 2, w - 40, w, h, w + 300])
        for (const wall of [0, 220]) {
          const plan = planChart({ w, h, keep: [], list, wall, world: null, seen, doors, flags: [...doors, { id: "fyren", x: -500, z: 90 }] });
          const odd: string[] = [];
          const text = JSON.stringify(plan, (k, v: unknown) => {
            if (typeof v === "number" && !Number.isFinite(v)) odd.push(k);
            return v;
          });
          expect(odd, `${w}x${h}, ${list} of it words`).toEqual([]);
          expect(text).not.toContain("NaN");
          expect(plan.view.scale).toBeGreaterThan(0);
        }
  });

  it("is measured again when the page has its new shape", () => {
    // What the page looks like hangs on its shape (`data-shape`), so what is measured on it does too.
    const chart = readFileSync(join(__dirname, "../../lib/dyning/ui/chart.tsx"), "utf8");
    const measuring = chart.slice(chart.indexOf("const measure = "));
    expect(measuring.slice(0, measuring.indexOf("const world = "))).toMatch(/\}, \[shape\]\);/);
  });
});
