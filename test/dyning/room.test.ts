/**
 * On a small page two things want the same place: a price tag and what Barbro says about it, the card of a route and what
 * Pelle calls over it, his money and the tag of the gold board. Who stays, who steps back and for how long, and where there
 * is room left. The boxes are the page's own, measured where the players saw them lie on each other.
 */
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
import { makeWalkPose } from "../../lib/dyning/sim/afoot";
import type { Frame, HudState } from "../../lib/dyning/types";
import type { Eye } from "../../lib/dyning/ui/place";
import { createHud } from "../../lib/dyning/ui/hud";
import { createPocket } from "../../lib/dyning/ui/pocket";
import { READ, along, arrange, beside, clear, foot, meets, rings, sold, stretch, tie, tight, type Part, type Rect } from "../../lib/dyning/ui/room";
import { El, standIn } from "./page";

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

  it("puts away for the thumb's own key what stands in its row: the figures under a score, the line over them as well, and the score last of all", () => {
    // 390 by 844, he has waded ashore with his card still there, and here is somebody to talk to. "Somebody on the beach looked up." is as long as such a line gets.
    const line = part("line", false, box(21, 300, 254, 366));
    const key: Part = { ...part("act", true, box(268, 588, 372, 646)), stays: true };
    const score = box(16, 506, 185, 584);
    const said = box(21, 598, 180, 620);
    const low: Part = { ...part("low", true, score, said, box(21, 632, 325, 656)), cores: [[score, said], [score]] };
    const all = [line, key, low];
    const now = (): string => (arrange(all), low.by?.name ?? `bare ${low.bare}`);
    expect(now()).toBe("bare 1");
    // He goes on, and they are back.
    key.up = false;
    expect(now()).toBe("bare 0");
    // "Sleep till evening": that reaches the line.
    key.up = true;
    key.boxes = [box(182, 588, 372, 646)];
    expect(now()).toBe("bare 2");
    // With the keys on the other side it is up at the score, and then all of it is away. A shorter word, and the score is there again.
    key.boxes = [box(18, 500, 241, 558)];
    expect(now()).toBe("act");
    key.boxes = [box(182, 588, 372, 646)];
    expect(now()).toBe("bare 2");
    // For somebody who speaks there all of it steps back, and its time stands still meanwhile (hud.ts).
    line.up = true;
    line.boxes = [box(21, 540, 254, 590)];
    expect(now()).toBe("line");
  });

  it("does not take what has been put away for something that is there", () => {
    const key: Part = { ...part("act", true, box(168, 588, 372, 646)), stays: true };
    const score = box(16, 466, 185, 535);
    const low: Part = { ...part("low", true, score, box(21, 587, 325, 608)), cores: [[score]] };
    const post = part("post", true, box(21, 590, 130, 606));
    const all = [part("line", false), key, low, post];
    arrange(all);
    expect(who(all)).toEqual({});
    key.up = false;
    arrange(all);
    expect(who(all)).toEqual({ post: "low" });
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

describe("what the key does, in the last line of the page", () => {
  /** Rows so high from x to x, one beside the other. */
  const row = (y: number, h: number, ...words: [number, number][]): Rect[] => words.map(([x, to]) => box(x, y, to, y + h));
  const goes = (own: Rect, stands: readonly Rect[], page: number): { up: number; aside: number } => {
    const by = clear(own, stands, page);
    const there = { ...own, x: own.x + by.aside, y: own.y - by.up };
    if (by.up + by.aside > 0) expect(stands.filter((r) => meets(there, r))).toEqual([]);
    return by;
  };

  it("stands over the figures of a long ride where those go past there, and no higher", () => {
    // 960 by 540: "31 seconds", "12 metre wave", "76 km/h", "1.4 seconds inside", "Cutback × 3", "Bottom turn × 2", and "Step off" in the middle of it.
    const line = row(454, 26, [53, 341]);
    const figures = row(492, 21, [53, 136], [162, 270], [296, 356], [382, 517], [542, 630], [656, 770]);
    const step = box(430, 478, 530, 508);
    expect(goes(step, [...line, ...figures], 960)).toEqual({ up: 17, aside: 0 });
    // With no trick among them they end before it.
    expect(goes(step, [...line, ...figures.slice(0, 3)], 960)).toEqual({ up: 0, aside: 0 });
    // 720 by 450, and the line under the score goes as far as that.
    expect(goes(box(310, 393, 410, 423), [box(40, 268, 250, 360), ...row(371, 26, [40, 328]), ...row(409, 18, [40, 112], [131, 226], [244, 298], [315, 434], [451, 529], [547, 647])], 720)).toEqual({ up: 53, aside: 0 });
  });

  it("stands over what a place has to say for itself, and over the hair between that and its name", () => {
    expect(goes(box(430, 478, 530, 508), [box(48, 393, 391, 478), ...row(492, 21, [53, 442]), box(53, 476, 513, 477)], 960)).toEqual({ up: 33, aside: 0 });
  });

  it("stands beside a name that ends there, for over letters as large as a hand it would not be at the foot of the page", () => {
    // Storholmen, when he comes back to it: 1280 by 720.
    expect(goes(box(586, 645, 694, 677), [box(64, 577, 617, 668), box(70, 686, 530, 687)], 1280)).toEqual({ up: 0, aside: 53 });
    // Långdans for the first time, 720 by 450.
    expect(goes(box(310, 393, 410, 423), [box(36, 322, 303, 391), ...row(407, 21, [40, 426]), box(40, 391, 500, 392)], 720)).toEqual({ up: 0, aside: 138 });
  });

  it("stays where it is when there is no room for it anywhere", () => {
    const figures = [...row(415, 18, [35, 108], [126, 221], [240, 293], [311, 429], [447, 525]), ...row(438, 18, [35, 135])];
    expect(goes(box(270, 422, 370, 450), [box(35, 270, 290, 372), ...row(377, 26, [35, 323]), ...figures], 640)).toEqual({ up: 0, aside: 0 });
  });

  it("is placed by the style sheet so much higher and so much to the right", () => {
    const css = readFileSync(join(__dirname, "..", "..", "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
    const own = /\n\.dy-do \{[^}]*\}/.exec(css)![0];
    expect(own).toContain("\n  left: calc(50% + var(--dy-aside, 0px));");
    expect(own).toContain("\n  bottom: calc(var(--dy-bottom) + 1.4vh + var(--dy-above, 0px));");
  });
});

describe("the picture he has just had taken", () => {
  const css = readFileSync(join(__dirname, "..", "..", "app", "(house)", "games", "surferdude", "dyning.css"), "utf8");
  afterEach(() => void vi.unstubAllGlobals());

  it("lies clear of the thumb's key on a phone that lies, with the hole for a camera on that side as well", () => {
    // The key that takes another one is there for as long as he stands there, and this one hangs nowhere afterwards: behind the key nobody would ever see it.
    const own = /\[data-hands="touch"\] \.dy-print \{\s*right: max\(calc\(var\(--dy-right\) \+ (\d+)px\), calc\(max\(18px, calc\(env\(safe-area-inset-right\) \+ 12px\)\) \+ (\d+)px\)\);/.exec(css);
    const [corner, key] = own ? [Number(own[1]), Number(own[2])] : [116, 0];
    const on: string[] = [];
    for (const [w, h, notch] of [[740, 390, 0], [844, 390, 0], [844, 390, 47], [852, 393, 59], [874, 402, 62], [896, 414, 48], [915, 412, 0], [932, 430, 59], [956, 440, 62]]) {
      // The edge of the page as the style sheet has it, and where the thumb's keys begin (input/thumbs.css).
      const edge = Math.max(20, Math.min(0.055 * w, 96), notch + 12);
      const thumb = Math.max(18, notch + 12);
      const print = box(0, 18, w - Math.max(edge + corner, thumb + key) + 4, h / 2 + 24);
      // As wide as the page makes them.
      for (const [word, wide] of [["Picture", 126], ["Put it on", 133], ["Climb up", 138]] as const) if (meets(print, box(w - thumb - wide, print.h - 40, w - thumb, print.h + 18))) on.push(`${w} by ${h} with ${notch} px for the camera: "${word}"`);
    }
    expect(on).toEqual([]);
  });

  /** A page so wide and so high, with him on his feet, and a second of it after each thing that is told. */
  function page(w: number, h: number) {
    const root = new El("div");
    root.dataset.hands = "touch";
    [root.clientWidth, root.clientHeight] = [w, h];
    const hud = createHud(root as unknown as HTMLElement, { onMap() {} });
    const [home, print] = [root.querySelector(".dy-hud")!, root.querySelector(".dy-print")!];
    let s = { mode: "foot", ride: null, hint: null, incoming: null, prompt: null, ware: null, route: null, again: null, veil: 0, flow: 0, money: 0, stoke: 0 } as unknown as HudState;
    const run = (seconds: number) => ({ id: "x", name: "x", seconds, gate: 0, gates: 9, coins: 0, of: 20, next: null });
    const tell = (did: string | null, now: Partial<HudState>, seconds = 1): string => {
      s = { ...s, ...now };
      for (let t = 0; t < seconds; t += 1 / 60) {
        const events = did && t === 0 ? [{ k: "route", id: "x", did, seconds: 0, medal: null, best: false, gate: did === "start" ? 0 : 3 }] : [];
        hud.frame(s, { dt: 1 / 60, day: 0.5, time: 0, events, man: { pos: [0, 0, 0], yaw: 0, pose: makeWalkPose() }, rider: { pos: [0, 0, 0], forward: [0, 0, 1] }, camera: { pos: [0, 2, -4], forward: [0, 0, 1], up: [0, 1, 0], fov: 50, under: 0 } } as unknown as Frame);
      }
      // What lies there, and under what it has been laid.
      return print.dataset.at === "in" ? `there, ${home.dataset.print || "with nothing over it"}` : "gone";
    };
    return {
      snap: () => hud.snap(new El("canvas") as unknown as HTMLCanvasElement, "Bryggan"),
      rest: (seconds?: number) => tell(null, {}, seconds),
      start: () => tell("start", { route: run(0), again: "x" }),
      stop: () => tell("lost", { route: null }),
      far: () => tell(null, { again: null }),
    };
  }

  it("goes when a route starts, and one he takes on the way is there as well: under the clock, for on an upright page both have the upper left corner", () => {
    standIn();
    const up = page(390, 664);
    up.snap();
    expect(up.rest()).toBe("there, with nothing over it");
    expect(up.start()).toBe("gone");
    up.snap();
    expect(up.rest()).toBe("there, clock");
    // It stays where he has begun to look at it, whatever becomes of the clock.
    expect(up.stop()).toBe("there, clock");
    expect(up.rest(7)).toBe("gone");
    // The key for once more is still there, and that it hangs under until its time is over as well.
    up.rest(10);
    up.snap();
    expect(up.rest()).toBe("there, key");
    expect(up.far()).toBe("there, key");
    expect(up.rest(7)).toBe("gone");

    // On a page that lies it has a place of its own.
    const flat = page(844, 390);
    flat.snap();
    expect(flat.rest()).toBe("there, with nothing over it");
    expect(flat.start()).toBe("there, with nothing over it");
  });

  it("lies clear of the clock and of the key for once more on an upright page, and ends over his head", () => {
    const upright = [...css.matchAll(/@media \(max-aspect-ratio: 1\/1\) \{((?:[^{}]*\{[^{}]*\})*)/g)].map((m) => m[1]).join("");
    const under = (what: string): string => new RegExp(`\\.dy-hud\\[data-print="${what}"\\] > \\.dy-print \\{([^}]*)\\}`).exec(upright)?.[1] ?? "";
    const clock = /top: calc\(var\(--dy-top\) \+ max\((\d+)px, (\d+)px \+ ([\d.]+)vw\)\);\s*width: calc\(([\d.]+) \* var\(--dy-print\)\);/.exec(under("clock"))?.slice(1).map(Number) ?? [4, 4, 0, 1];
    const key = /top: calc\(var\(--dy-top\) \+ (\d+)px\);/.exec(under("key"))?.slice(1).map(Number) ?? [4];
    const on: string[] = [];
    // With where his head is when he runs, as the camera has him (`ui.test.ts`, "he, on the page"), and the hole for a camera.
    for (const [w, h, head, notch] of [[320, 568, 258, 0], [360, 560, 255, 0], [375, 553, 251, 0], [375, 667, 303, 0], [390, 664, 302, 0], [390, 844, 384, 47], [412, 915, 416, 0], [430, 740, 337, 0], [430, 932, 424, 59], [600, 960, 437, 0], [768, 1024, 462, 0], [820, 1180, 535, 0]]) {
      const phone = w <= 640;
      const [x, top] = [Math.max(20, Math.min(0.055 * w, 96)), Math.max(18, Math.min(0.046 * h, 56), notch + 10)];
      const mini = phone ? (w <= 350 ? 84 : 92) + 14 : Math.max(150, Math.min(0.117 * w, 0.21 * h, 196)) + x - 10;
      const wide = Math.max(118, Math.min((h - 412) * 1.2, w - x - mini - 26, 440));
      for (const [what, from, size, over] of [["clock", top + Math.max(clock[0], clock[1] + (clock[2] * w) / 100), clock[3], top + (phone ? 65 : 74)], ["key", top + key[0], 1, top + 43]] as const) {
        // The picture with its white edge, a little askew.
        const [pw, ph] = [size * wide, size * wide * 0.69];
        const lean = Math.sin((2.4 * Math.PI) / 180) * (pw / 2);
        if (from - lean < over) on.push(`${w} by ${h}: it lies on the ${what}`);
        if (what === "clock" && from + ph + lean > head) on.push(`${w} by ${h}: it lies on his head, ${(from + ph + lean - head).toFixed(0)} px of it`);
      }
    }
    expect(on).toEqual([]);
    // What it is of can take five lines on the narrowest of them, and those would be his head.
    expect(upright).toMatch(/\.dy-hud\[data-print="clock"\] \.dy-paper > p \{\s*display: none;/);
    // And nothing takes it away while the clock runs: what he has just taken he wants to see.
    expect(upright).not.toMatch(/\.dy-run[^{}]*\.dy-print[^{}]*\{[^}]*opacity: 0/);
  });
});

describe("the mark of the next gate", () => {
  // A phone held upright, a minute into a route: the clock, a name of two words under it, the small map, his money and the hands, and the thumb's keys.
  const upright = [box(21, 14, 137, 79), box(21, 106, 262, 196), box(21, 206, 240, 226), box(284, 14, 376, 106), box(298, 114, 362, 132), box(284, 138, 376, 156), box(296, 700, 372, 776)];
  // And lying down: the name stands beside the small map for somebody who has his stick on the right.
  const lying = [box(46, 18, 162, 83), box(430, 26, 710, 66), box(432, 92, 708, 134), box(746, 12, 830, 96), box(765, 107, 812, 124), box(738, 128, 832, 146), box(18, 282, 104, 368)];
  const of = (x: number, y: number): Rect => box(x - 20, y - 20, x + 20, y + 41);

  // The same with a name, and with somebody who speaks beside that: three words in a row and not much between them.
  const spoken = [...lying, box(46, 105, 331, 164), box(352, 92, 630, 155)].filter((s) => s.x !== 430 && s.x !== 432);
  const pages = [[390, 844, upright], [844, 390, lying], [844, 390, spoken]] as const;
  const edge = (w: number, h: number): { m: number; top: number; bottom: number } => ({ m: w < 720 ? 34 : 56, top: 30, bottom: h - (w < 720 ? 34 : 56) - 150 });

  it("keeps off what is written when it goes along the edge of the picture, and goes no further for that than it has to", () => {
    const on: string[] = [];
    for (const [w, h, stands] of pages) {
      const { m, top, bottom } = edge(w, h);
      for (const x of [m, w * 0.25, w / 2, w * 0.75, w - m])
        for (let y = m + 8; y <= bottom; y += 3) {
          if (x !== m && x !== w - m && y !== m + 8) continue;
          const at = along(x, y, top, bottom, w, stands);
          if (stands.some((s) => meets(s, of(at.x, at.y)))) on.push(`${w} by ${h}: from ${x} ${y} to ${at.x} ${at.y}`);
          if (at.y < top || at.y > bottom) on.push(`${w} by ${h}: out of the picture at ${at.y}`);
          // Nothing nearer would have done.
          const far = Math.hypot(at.x - x, at.y - y);
          for (let a = 0; a < 6.28; a += 0.1) for (let r = 0; r < far - 1; r += 4) {
            const [px, py] = [x + r * Math.cos(a), y + r * Math.sin(a)];
            if (px < 24 || px > w - 24 || py < top || py > bottom) continue;
            if (!stands.some((s) => meets(s, box(px - 24, py - 22, px + 24, py + 44)))) on.push(`${w} by ${h}: ${px.toFixed(0)} ${py.toFixed(0)} is nearer to ${x} ${y} than ${at.x} ${at.y}`);
          }
        }
    }
    expect([...new Set(on)]).toEqual([]);
  });

  it("does not go to and fro on the two sides of a word while his head goes up and down", () => {
    const on: string[] = [];
    for (const [w, h, stands] of pages) {
      const { m, top, bottom } = edge(w, h);
      for (const x of [m, w - m])
        for (let y = m + 8; y <= bottom; y++) {
          const at = { x: 0, y: 0 };
          for (let n = 0; n < 40; n++) {
            const was = { ...at };
            along(x, Math.min(bottom, y + 5 * Math.sin(n)), top, bottom, w, stands, at);
            const far = Math.hypot(at.x - was.x, at.y - was.y);
            // The first is where it comes from.
            if (n > 20 && far > 14) on.push(`${w} by ${h}, ${x} ${y}: ${far.toFixed(0)} px in a frame`);
          }
        }
    }
    expect(on.slice(0, 12)).toEqual([]);
  });

  it("is where the gate is when nothing is written there, and where it would be when there is no room at all", () => {
    expect(along(56, 200, 64, 184 + 100, 844, lying)).toEqual({ x: 56, y: 200 });
    expect(along(34, 200, 42, 660, 390, [box(0, 0, 390, 844)])).toEqual({ x: 34, y: 200 });
    // Over the small map there is the phone's own clock, or the hole for its camera.
    expect(along(195, 42, 83, 660, 390, [box(284, 61, 376, 153)])).toEqual({ x: 195, y: 83 });
  });

  it("is a ring where the gate can be seen, and knows when that or its metres are on a word", () => {
    const word = [box(100, 100, 200, 120)];
    // Inside of a large one there is nothing in the way of reading.
    expect(rings(150, 110, 90, word)).toBe(false);
    expect(rings(150, 110, 40, word)).toBe(true);
    expect(rings(150, 60, 30, word)).toBe(true);
    expect(rings(150, 60, 10, word)).toBe(false);
    expect(rings(300, 110, 40, word)).toBe(false);
  });
});

describe("what came in", () => {
  afterEach(() => void vi.unstubAllGlobals());

  it("is not over while nobody can read it, whoever it has stepped back for", () => {
    // As much of a page as the corner asks for: the sum, the five hands, what somebody waits for, and this line.
    const el = (...children: object[]) => ({ children, dataset: {} as Record<string, string>, style: { setProperty() {} }, hidden: false, innerHTML: "", textContent: "", offsetWidth: 1, setAttribute() {}, toggleAttribute() {}, remove() {}, append() {} });
    const line = el();
    const box = el(el(el()), el(el(), el(), el(), el(), el()), el(el(), el(), el()), line);
    const made = [box, el()];
    vi.stubGlobal("document", { createElement: () => made.shift() });
    const pocket = createPocket(el() as never, { calm: () => true, tell() {} });
    // What he has is a figure and its unit, and never on two lines.
    expect(box.innerHTML).toMatch(/^<p class="dy-sum"><b>0<\/b>\u00a0kr<\/p>/);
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
