/**
 * On a small page two things want the same place: a price tag and what Barbro says about it, the card of a route and what
 * Pelle calls over it, his money and the tag of the gold board. Who stays, who steps back and for how long, and where there
 * is room left. The boxes are the page's own, measured where the players saw them lie on each other.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Frame, HudState } from "../../lib/dyning/types";
import type { Eye } from "../../lib/dyning/ui/place";
import { createPocket } from "../../lib/dyning/ui/pocket";
import { READ, arrange, beside, foot, meets, sold, stretch, tie, tight, type Part, type Rect } from "../../lib/dyning/ui/room";

const box = (x0: number, y0: number, x1: number, y1: number): Rect => ({ x: x0, y: y0, w: x1 - x0, h: y1 - y0 });
const part = (name: string, up: boolean, ...boxes: Rect[]): Part => ({ name, up, boxes, by: null });
const who = (parts: Part[]): Record<string, string> => Object.fromEntries(parts.filter((p) => p.by).map((p) => [p.name, p.by!.name]));

describe("who makes room for whom", () => {
  it("knows what lies on what, and that two words side by side are read as one", () => {
    const word = box(100, 100, 160, 116);
    expect(meets(word, box(150, 110, 220, 130))).toBe(true);
    // "to see the wateMormors is yours": they do not touch, and nobody can read them apart.
    expect(meets(word, box(163, 100, 220, 116))).toBe(true);
    expect(meets(word, box(176, 100, 220, 116))).toBe(false);
    expect(meets(word, box(100, 118, 160, 134))).toBe(false);
  });

  it("lets somebody finish, and has the tag back when they have", () => {
    // Blixten on 390 by 664, asked about.
    const line = part("line", true, box(21, 224, 254, 292));
    const tag = part("tag", true, box(21, 31, 257, 322));
    const all = [line, tag];
    arrange(all);
    expect(who(all)).toEqual({ tag: "line" });
    line.up = false;
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("asks nobody to step back who is not in the way", () => {
    // The same at 1440 by 810: she speaks at the foot, the card of the board is to the left of it and the tag over it.
    const all = [part("line", true, box(505, 640, 935, 690)), part("tag", true, box(840, 260, 1092, 560)), part("low", true, box(75, 575, 420, 690))];
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("does not have it come and go while he turns his head", () => {
    const line = part("line", true, box(400, 200, 640, 260));
    const tag = part("tag", true, box(560, 120, 812, 410));
    const all = [line, tag];
    arrange(all);
    expect(who(all)).toEqual({ tag: "line" });
    line.boxes = [box(200, 200, 440, 260)];
    arrange(all);
    expect(who(all)).toEqual({ tag: "line" });
    line.up = false;
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("has the name of a place give way to a tag, and to nobody who has stepped back himself", () => {
    // 720 by 450: the tag in the upper corner, the name at the lower left.
    const line = part("line", false, box(300, 250, 700, 340));
    const tag = part("tag", true, box(39, 21, 275, 292));
    const low = part("low", true, box(37, 276, 300, 370));
    const post = part("post", false);
    const all = [line, tag, low, post];
    arrange(all);
    expect(who(all)).toEqual({ low: "tag" });
    // Now somebody speaks, and the tag is away for a while. The name has given way to the tag, and does not flash up in between.
    line.up = true;
    line.boxes = [box(200, 250, 700, 340)];
    arrange(all);
    expect(who(all)).toEqual({ tag: "line", low: "tag" });
    // Another one comes, and there is nobody it could be in the way of.
    tag.up = false;
    line.up = false;
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("has the tag give way to the title of what he has bought this moment: it is his now, and the tag he has read", () => {
    // Mormors on 390 by 844: her tag in the upper corner, and there is no other place for a title.
    const line = part("line", false, box(21, 306, 242, 372));
    const tag = part("tag", true, box(21, 39, 257, 331));
    const low = part("low", true, box(21, 36, 240, 90), box(21, 100, 262, 118));
    const gain = part("gain", false);
    const all = [line, tag, low, gain];
    arrange(all);
    expect(who(all)).toEqual({ low: "tag" });
    low.by = null;
    const news = sold(all);
    expect(news.map((p) => p.name)).toEqual(["line", "low", "tag", "gain"]);
    arrange(news);
    expect(who(all)).toEqual({ tag: "low" });
    low.up = false;
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("never takes the thumb's own key away: what lies under that steps back until he has gone on", () => {
    // How the ride went, on 390 by 664, and he is on land already and stands before his bed.
    const line = part("line", false, box(21, 224, 254, 292));
    const key: Part = { ...part("act", true, box(180, 434, 377, 492)), stays: true };
    const low = part("low", true, box(19, 330, 240, 420), box(19, 436, 250, 456));
    const all = [line, key, low];
    arrange(all);
    expect(who(all)).toEqual({ low: "act" });
    // Not even for somebody who speaks: without it he could not answer.
    line.up = true;
    line.boxes = [box(100, 420, 300, 480)];
    arrange(all);
    expect(who(all)).toEqual({ low: "act" });
    line.up = key.up = false;
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("has a tag back as soon as it hangs clear of the thumb's key: that one does not go away while he stands there", () => {
    // A board far to the right at 1024 by 768, the tag comes up with the key that buys it, and the next moment it hangs on the other side.
    const key: Part = { ...part("act", true, box(770, 462, 990, 520)), stays: true };
    const tag = part("tag", true, box(738, 290, 990, 580));
    const all = [part("line", false), key, tag];
    arrange(all);
    expect(who(all)).toEqual({ tag: "act" });
    tag.boxes = [box(380, 290, 632, 580)];
    arrange(all);
    expect(who(all)).toEqual({});
  });

  it("has what a ride came to read before its picture, which hangs in the map afterwards", () => {
    // 568 by 320, the lowest and narrowest of them: "Longest barrel yet" runs into the picture beside it.
    const rows: Partial<Record<(typeof READ)[number], Rect[]>> = { low: [box(31, 100, 181, 124), box(26, 136, 195, 211)], print: [box(171, 13, 343, 133)] };
    const all = READ.map((name) => part(name, name in rows, ...(rows[name] ?? [])));
    arrange(all);
    expect(who(all)).toEqual({ print: "low" });
  });

  it("takes a figure as high as it is, and not as the row it stands in", () => {
    // "9.87" in letters of 116 px at 667 by 375: under the picture of the ride, and a third of its row is air.
    const row = box(146, 141, 342, 286);
    const print = box(320, 14, 518, 156);
    expect(meets(row, print)).toBe(true);
    const ink = tight(row, 42, 24);
    expect(meets(ink, print)).toBe(false);
    // With a little of that air, for two things that touch are one.
    expect(ink.y).toBeLessThan(141 + 42);
    expect(ink.y + ink.h).toBeGreaterThan(286 - 24);
    expect([ink.x, ink.w]).toEqual([row.x, row.w]);
    // Small letters keep the row they have.
    expect(tight(box(20, 100, 200, 121), 4, 2)).toEqual(box(20, 100, 200, 121));
  });

  it("looks at the words and not at the box round all of them", () => {
    // A card of three rows, the first of them long: what stands beside the short ones is not in its way.
    const card = part("post", true, box(50, 255, 460, 318), box(50, 335, 300, 380), box(50, 418, 359, 458));
    const all = [part("line", true, box(480, 411, 790, 449)), card];
    arrange(all);
    expect(who(all)).toEqual({});
    all[0].boxes = [box(340, 330, 640, 400)];
    arrange(all);
    expect(who(all)).toEqual({});
    all[0].boxes = [box(340, 411, 640, 449)];
    arrange(all);
    expect(who(all)).toEqual({ post: "line" });
  });
});

describe("the room that is left at a height", () => {
  const corner = [box(767, 15, 917, 165), box(800, 184, 885, 202), box(781, 207, 904, 230)];

  it("is all of the page where nothing stands", () => {
    expect(stretch(300, 40, 960, corner)).toEqual({ from: 20, to: 940 });
    expect(stretch(300, 40, 960, [])).toEqual({ from: 20, to: 940 });
  });

  it("is what lies between the card on the left and whatever is on the right", () => {
    // Mormors, bought at 960 by 540: her name and the line under it, and Barbro's line has to go beside them.
    const card = [box(50, 364, 252, 426), box(53, 434, 291, 453)];
    const { from, to } = stretch(405, 50, 960, [...corner, ...card]);
    expect(from).toBeGreaterThanOrEqual(291 + 7);
    expect(to).toBe(940);
    expect(to - from).toBeGreaterThan(635 - 325);
    // Higher up the small map is in the way, and the card is not.
    expect(stretch(100, 60, 960, [...corner, ...card])).toEqual({ from: 20, to: 767 - 8 });
  });

  it("keeps whoever moves over from reading like the end of somebody else's line", () => {
    // "People live here" on a route's card, and what Pelle calls right behind it, at 844 by 340: there is half a page more.
    expect(beside(205, 295, 327, 713, 844)).toBeGreaterThanOrEqual(319 + 20);
    // No further than it has to, and where it is right as it is it stays.
    expect(beside(205, 295, 327, 713, 844)).toBeLessThanOrEqual(319 + 28);
    expect(beside(380, 295, 327, 713, 844)).toBe(380);
    expect(beside(600, 295, 20, 713, 844)).toBeLessThanOrEqual(713 - 295 - 12);
    // If there is no more room than that it takes what there is, as much on the one side as on the other.
    expect(beside(205, 295, 327, 632, 844)).toBe(332);
    expect(beside(205, 295, 327, 622, 844)).toBe(327);
    // The edge of the page is nobody: there it begins where everything begins.
    expect(beside(21, 233, 20, 300, 390)).toBe(21);
    expect(beside(21, 340, 20, 370, 390)).toBe(21);
  });
});

describe("a price tag beside its board", () => {
  /** The upper right corner as the style sheet makes it: the small map, the sum and the five hands. */
  function cornerOf(w: number, h: number): Rect[] {
    const mini = Math.max(150, Math.min(0.117 * w, 0.21 * h, 196));
    const right = Math.max(20, Math.min(0.055 * w, 96)) - 10;
    const top = Math.max(18, Math.min(0.046 * h, 56)) - 10;
    const mid = w - right - mini / 2;
    return [box(mid - mini / 2, top, mid + mini / 2, top + mini), box(mid - 52, top + mini + 13, mid + 52, top + mini + 37), box(mid - 62, top + mini + 42, mid + 62, top + mini + 65)];
  }
  const SIZES = [[720, 520], [800, 600], [960, 540], [1024, 600], [1280, 720], [1440, 810], [1920, 1080], [2560, 1300]] as const;

  it("never hangs over his money or the small map, wherever the board stands", () => {
    const over: string[] = [];
    for (const [w, h] of SIZES) {
      const corner = cornerOf(w, h);
      for (const [tw, th] of [[252, 306], [252, 242], [212, 118]])
        for (const half of [18, 46, 96])
          for (let x = -40; x <= w + 40; x += 20)
            for (let y = 24; y <= h - th - 96; y += 30) {
              const { from, to } = stretch(y, th, w, corner);
              for (const side of [0, 1, -1]) {
                const at = tie(x, half, tw, from, to, side).x;
                if (at < 20 || at + tw > w - 20 || corner.some((b) => meets(box(at, y, at + tw, y + th), b))) over.push(`${w} by ${h}: a board at ${x}, its tag at ${at} ${y}`);
              }
            }
    }
    expect(over).toEqual([]);
  });

  it("hangs on the right where there is room, on the left where there is none, and stays where it is as long as it can", () => {
    // The gold board, to the right of the middle at 960 by 540: this is where the tag lay over "24,999 kr".
    expect(tie(600, 70, 252, 20, 759, 0).side).toBe(-1);
    expect(tie(300, 70, 252, 20, 759, 0)).toEqual({ x: 300 + 70 + 40, side: 1 });
    // He turns, and it would fit on both sides: nothing jumps.
    expect(tie(390, 50, 252, 20, 759, -1).side).toBe(-1);
    expect(tie(390, 50, 252, 20, 759, 1).side).toBe(1);
    expect(tie(300, 70, 252, 20, 759, -1).side).toBe(1);
  });

  it("hangs by a shorter string rather than on the other side, where the title of what he buys is", () => {
    // Mormors at 960 by 540, as he stands before it: one pixel too few for the whole string.
    expect(tie(422, 46, 252, 20, 760, 0)).toEqual({ x: 508, side: 1 });
    expect(tie(440, 46, 252, 20, 760, 0)).toEqual({ x: 508, side: 1 });
    // And when it would lie on the board itself, over there after all.
    expect(tie(470, 46, 252, 20, 760, 0).side).toBe(-1);
  });

  it("ends over the place where somebody speaks at the foot of the page", () => {
    // As it stands in the style sheet: from the foot of the page to the last line, the size of the letters, the lines, and the name over them.
    const css = readFileSync(join(__dirname, "..", "..", "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
    const rule = /\n\.dy-line \{([^}]*)\}/.exec(css)![1];
    const [, vh, em] = /bottom: calc\(var\(--dy-bottom\) \+ ([\d.]+)vh \+ ([\d.]+)em\)/.exec(rule)!.map(Number);
    const [, least, vw, most] = /font-size: clamp\((\d+)px, ([\d.]+)vw, (\d+)px\)/.exec(rule)!.map(Number);
    const [, high] = /line-height: ([\d.]+);/.exec(rule)!.map(Number);
    const [, small, name] = /\n\.dy-line b \{[^}]*font-size: ([\d.]+)em;[^}]*line-height: ([\d.]+);/.exec(css)!.map(Number);
    for (const [w, h] of SIZES) {
      const letter = Math.max(least, Math.min((vw * w) / 100, most));
      const under = Math.max(18, Math.min(0.046 * h, 56)) + (vh * h) / 100 + em * letter;
      const top = h - under - (2 * high + small * name) * letter;
      // Two lines and a name: that is as much as is said at once on a page this wide.
      expect(foot(w, h), `${w} by ${h}`).toBeGreaterThanOrEqual(h - top);
      expect(foot(w, h), `${w} by ${h}`).toBeLessThan(h - top + 26);
      // And the tallest tag there is still has its place over it.
      expect(h - foot(w, h) - 330).toBeGreaterThanOrEqual(20);
    }
  });
});

describe("what came in", () => {
  afterEach(() => void vi.unstubAllGlobals());

  it("is not over while nobody can read it, whoever it has stepped back for", () => {
    // As much of a page as the corner asks for: the sum, the five hands, what somebody waits for, and this line.
    const el = (...children: object[]) => ({ children, dataset: {} as Record<string, string>, style: { setProperty() {} }, hidden: false, innerHTML: "", textContent: "", offsetWidth: 1, setAttribute() {}, toggleAttribute() {}, remove() {}, append() {} });
    const line = el();
    const made = [el(el(el()), el(el(), el(), el(), el(), el()), el(el(), el(), el()), line), el()];
    vi.stubGlobal("document", { createElement: () => made.shift() });
    const pocket = createPocket(el() as never, { calm: () => true, tell() {} });
    const s = { money: 960, stoke: 0, errand: null, mode: "foot", ride: null } as unknown as HudState;
    const play = (seconds: number): void => {
      for (let t = 0; t < seconds; t += 1 / 60) pocket.frame(s, 1 / 60);
    };
    pocket.happen({ k: "money", sum: 10, for: "Brädgården", have: 960 }, {} as Frame, {} as Eye);
    play(0.5);
    expect(line.dataset.at).toBe("in");
    // He stands before a board, and its tag hangs there.
    line.dataset.back = "tag";
    play(20);
    expect(line.dataset.at).toBe("in");
    delete line.dataset.back;
    play(2);
    expect(line.dataset.at).toBe("in");
    play(1.5);
    expect(line.dataset.at).toBe("out");
  });
});
