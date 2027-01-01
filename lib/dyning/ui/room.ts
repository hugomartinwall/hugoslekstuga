/**
 * Who makes room for whom. Everything that is written on the picture has its
 * place in the style sheet, and on a small page two of those places can be
 * the same one: a price tag and what Barbro says about it, the card of a
 * route and what Pelle calls over it. They are read in an order, and what
 * somebody says comes before all the rest. What lies under something that is
 * read before it steps back for as long as that stands, and comes back.
 *
 *   const room = createRoom(root, home);
 *   room.free(y, h)          what is free at that height, from left to right: for a tag beside its board and a line over
 *                            somebody's head
 *   room.along(x, y, b)      where the mark of the next gate can go along the edge of the picture, and no lower than `b`
 *   room.rings(x, y, r)      whether its ring is on a word
 *   room.frame(tag, line)    once a drawn frame, when all the rest is written: where those two are, if they go with
 *                            something in the world
 *   room.by(what)            for whom that one has stepped back, or nobody: what cannot be read has not been read
 *   room.destroy()
 *
 * The page is measured when something has come, gone or grown, and never
 * just because a frame is drawn. What moves is held against what was
 * measured then.
 */

/** A box on the page, CSS px from its upper left corner. */
export type Rect = { x: number; y: number; w: number; h: number };
export type Stretch = { from: number; to: number };

/** One of those who have to share the page. */
export type Part = {
  readonly name: string;
  /** It never steps back, the others do. */
  readonly stays?: boolean;
  /** It is there now, and these are its rows of words. */
  up: boolean;
  boxes: readonly Rect[];
  /** What is left of it without its last rows: what a ride came to, without the figures, and then without the line over them as well. */
  cores?: readonly (readonly Rect[])[];
  /** Which of these it is now, for the thumb's key has the rest: 1, 2, or 0 when all of it stands there. */
  bare?: number;
  /** For whom it has stepped back. */
  by: Part | null;
};

/** Words that are nearer to each other than this on one line are read as one, px. */
const NEAR = 8;
/** Nobody comes nearer to the edge of the page, px. */
const EDGE = 20;
/** From a thing to its tag, px: so much, and if there is no room for that as little as the other. */
const STRING = 40;
const SHORT = 16;
/** And whoever moves over for somebody keeps so much more from them, if there is room, px: it would read like the end of their line. */
const AIR = 14;
/** A line that has to fit in beside something is not made narrower than this, px: it would be a column. */
const LEAST = 230;
/** What the mark of the next gate takes from its middle, px: to both sides, up, and down with the metres under it. */
const MARK = { side: 24, up: 22, down: 44 } as const;
/** To leave its place for another one costs it so much of the way, and never more than so much, px: it does not go to and fro on the two sides of a word. */
const LEAVES = 0.4;
const LOATH = 24;
/** The line that says what the key does goes up for somebody so much and no more, px: it is looked for at the foot of the page. */
const LIFT = 60;
/** Letters larger than this are taken as high as they are, with so much air over and under them, px. */
const LARGE = 40;
const LEAD = 4;

// ---------------------------------------------------------------- the arithmetic

export const meets = (a: Rect, b: Rect): boolean => a.x < b.x + b.w + NEAR && b.x < a.x + a.w + NEAR && a.y < b.y + b.h && b.y < a.y + a.h;

/** Its rows that stand there now. */
const rows = (p: Part): readonly Rect[] => (p.bare ? p.cores![p.bare - 1] : p.boxes);

function touch(p: Part, q: Part): boolean {
  for (const a of rows(p)) for (const b of rows(q)) if (meets(a, b)) return true;
  return false;
}

/** A row is higher than its letters, for a figure as large as a hand by a third of it: this is the row without that. `over` and `under` them, px. */
export function tight(r: Rect, over: number, under: number): Rect {
  const [a, b] = [Math.max(0, over - LEAD), Math.max(0, under - LEAD)];
  return { x: r.x, y: r.y + a, w: r.w, h: r.h - a - b };
}

/**
 * The first of them stays, and each of the others if nobody before it lies
 * there. Whoever has stepped back stays away until that one is gone, wherever
 * it may be by then: a tag that came and went whenever he turns his head
 * would be worse than none.
 */
export function arrange(parts: readonly Part[]): void {
  for (let i = 0; i < parts.length; i++) {
    const p = parts[i];
    // What stands under a score makes room for the thumb's key before the score does.
    p.bare = 0;
    if (p.up && p.cores) while (p.bare < p.cores.length && parts.some((q) => q.up && q.stays && touch(p, q))) p.bare++;
    // But the thumb's own key stands where it stands until he has gone: whoever hangs clear of that by now is back.
    if (p.up && p.by?.up && (!p.by.stays || touch(p, p.by))) continue;
    p.by = null;
    if (p.up && !p.stays) for (let k = 0; k < i && !p.by; k++) if (parts[k].up && !parts[k].by && touch(p, parts[k])) p.by = parts[k];
  }
}

/** What he has bought this moment has a title, and the tag it hung by he has read: this once the card comes before the tag. */
export function sold<P extends Part>(parts: readonly P[]): P[] {
  const [card, tag] = ["low", "tag"].map((name) => parts.find((p) => p.name === name)!);
  return parts.filter((p) => p !== card).flatMap((p) => (p === tag ? [card, tag] : [p]));
}

/**
 * Where a line goes that would lie on one of these: as far up as it has to, and if that is too far as far to the right,
 * on a page so wide. If there is no room either it stays.
 */
export function clear(own: Rect, stands: readonly Rect[], page: number): { up: number; aside: number } {
  const on = (up: number, aside: number): Rect[] => stands.filter((s) => meets({ ...own, x: own.x + aside, y: own.y - up }, s));
  let up = 0;
  for (let all = on(0, 0); all.length > 0 && up <= LIFT; all = on(up, 0)) up = Math.ceil(own.y + own.h - Math.min(...all.map((s) => s.y))) + 1;
  if (up <= LIFT) return { up, aside: 0 };
  let aside = 0;
  for (let all = on(0, 0); all.length > 0; all = on(0, aside)) aside = Math.ceil(Math.max(...all.map((s) => s.x + s.w)) + NEAR + AIR - own.x);
  return { up: 0, aside: own.x + aside + own.w > page - EDGE ? 0 : aside };
}

/** What is free from `y` down to `y + h`: between what stands there to the left of the page's middle and what stands to the right of it. */
export function stretch(y: number, h: number, w: number, stands: readonly Rect[], out: Stretch = { from: 0, to: 0 }): Stretch {
  out.from = EDGE;
  out.to = w - EDGE;
  for (const s of stands) {
    if (s.y >= y + h || s.y + s.h <= y) continue;
    if (s.x + s.w / 2 < w / 2) out.from = Math.max(out.from, s.x + s.w + NEAR);
    else out.to = Math.min(out.to, s.x - NEAR);
  }
  return out;
}

/** Where something `w` wide begins that would like to begin at `x` and has what is free from `from` to `to` on a page so wide. */
export function beside(x: number, w: number, from: number, to: number, page: number): number {
  const [left, right] = [from > EDGE ? AIR : 0, to < page - EDGE ? AIR : 0];
  const k = Math.min(1, (to - from - w) / (left + right || 1));
  return Math.max(from + left * k, Math.min(to - w - right * k, x));
}

/** On which side of a thing its tag hangs, and where: on the right if that is free, otherwise on the left. Once it hangs it stays on its side as long as it can. */
export function tie(x: number, half: number, w: number, from: number, to: number, side: number): { x: number; side: number } {
  const fits = (s: number): boolean => (s > 0 ? x + half + SHORT + w < to : x - half - SHORT - w > from);
  const on = side === 0 ? (fits(1) ? 1 : -1) : !fits(side) && fits(-side) ? -side : side;
  return { x: Math.max(from, Math.min(to - w, on > 0 ? x + half + STRING : x - half - STRING - w)), side: on };
}

/**
 * The next gate is not in the picture: its mark goes along the edge of that, and there the words are. It keeps off them
 * and is as near to where it would be as it can. `top` and `bottom`: how high and how low it may go. `out`: where it was
 * the last time, and where it is now.
 */
export function along(x: number, y: number, top: number, bottom: number, w: number, stands: readonly Rect[], out = { x: 0, y: 0 }): { x: number; y: number } {
  const was = { ...out };
  y = Math.max(top, y);
  out.x = x;
  out.y = y;
  let best = Infinity;
  const look = (at: number): void => {
    if (at < top || at > bottom || Math.abs(at - y) >= best) return;
    const [over, under] = [at - MARK.up, at + MARK.down];
    const go = (to: number): void => {
      const far = Math.hypot(to - x, at - y) + Math.min(LOATH, LEAVES * Math.hypot(to - was.x, at - was.y));
      if (far >= best || (to !== x && (to < MARK.side || to > w - MARK.side))) return;
      for (const s of stands) if (s.y < under && s.y + s.h > over && to - MARK.side < s.x + s.w + NEAR && to + MARK.side > s.x - NEAR) return;
      best = far;
      out.x = to;
      out.y = at;
    };
    go(x);
    for (const s of stands) {
      if (s.y >= under || s.y + s.h <= over) continue;
      go(s.x - NEAR - MARK.side);
      go(s.x + s.w + NEAR + MARK.side);
    }
  };
  look(y);
  for (const s of stands) {
    look(s.y - MARK.down);
    look(s.y + s.h + MARK.up);
  }
  return out;
}

/**
 * The gate can be seen, and a ring goes round it with its metres under that: is one of them on a word, or nearer to it
 * than so much? What is inside of the ring can be read.
 */
export function rings(x: number, y: number, r: number, stands: readonly Rect[], by = 4): boolean {
  const under = y + r + 4;
  for (const s of stands) {
    const [l, t, e, b] = [s.x - x, s.y - y, s.x + s.w - x, s.y + s.h - y];
    const near = Math.hypot(Math.max(l, 0, -e), Math.max(t, 0, -b));
    const far = Math.hypot(Math.max(-l, e), Math.max(-t, b));
    if (near < r + by && far > r - by) return true;
    if (l < MARK.side + by && e > -MARK.side - by && s.y < under + 20 + by && s.y + s.h > under - by) return true;
  }
  return false;
}

/** So much of a page, from below, belongs to whoever speaks at its foot: two lines and a name, and what is under them (.dy-line in dyning.css). */
export const foot = (w: number, h: number): number => Math.max(18, Math.min(0.046 * h, 56)) + 0.014 * h + 7 * Math.max(18, Math.min(0.0145 * w, 22)) + NEAR;

function hull(all: readonly Rect[]): Rect {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  for (const r of all) {
    x0 = Math.min(x0, r.x);
    y0 = Math.min(y0, r.y);
    x1 = Math.max(x1, r.x + r.w);
    y1 = Math.max(y1, r.y + r.h);
  }
  return x1 > x0 ? { x: x0, y: y0, w: x1 - x0, h: y1 - y0 } : { x: 0, y: 0, w: 0, h: 0 };
}

// ---------------------------------------------------------------- the page

/** Those who share, in the order in which they are read. The picture of a ride comes after what it came to: it hangs in the map for good. */
export const READ = ["line", "tube", "tag", "low", "print", "post", "gain", "hint", "errand", "cue", "flow"] as const;
export type Name = (typeof READ)[number];
/** A line does not go out of its way for these: they can wait until it has been said. */
const LIGHT: ReadonlySet<string> = new Set(["gain", "hint", "errand", "cue", "flow"]);
/** On these nothing is written, and they never step back: the small map, what he has in his pocket, and the thumbs' own keys. */
const FIRM = ".dy-mini, .dy-sum, .dy-stoke, .dy-ring, .dy-tap";
/**
 * Nor on whatever else comes and goes, for as long as it is there: a clock, a
 * score, what the key does. Three are no matter: the mark of the next gate
 * goes round all of these by itself (`along`), a shade has no words, and for
 * a word about a key the style sheet makes room.
 */
const COMES = ':is([data-at="in"], [data-at="out"]):not(.dy-gate, .dy-shade, .dy-said)';
/** What is written in these grows while they stand there. */
const GROWS = ".dy-sum, .dy-run, .dy-live, .dy-do";
/** What is said on the page itself when one of them comes, goes or is laid out in another way. */
const NEWS = ["data-at", "data-here", "data-fixed", "data-there", "data-sign", "data-print", "data-mode", "data-hands", "data-lefty", "hidden"];

export type Room = {
  free(y: number, h: number): Stretch;
  along(x: number, y: number, bottom: number): { x: number; y: number };
  rings(x: number, y: number, r: number): boolean;
  frame(tag: Rect | null, line: Rect | null): void;
  by(what: Name): string | null;
  destroy(): void;
};

type Share = Part & { el: HTMLElement; boxes: Rect[]; said: string };

export function createRoom(root: HTMLElement, home: HTMLElement): Room {
  // Where a page cannot tell what happens on it (the stand-ins of the tests) everybody stays where the style sheet has them.
  if (typeof MutationObserver === "undefined") return { free: (y, h) => stretch(y, h, root.clientWidth, []), along: (x, y) => ({ x, y }), rings: () => false, frame() {}, by: () => null, destroy() {} };

  const parts: Share[] = READ.map((name) => ({ name, el: home.querySelector<HTMLElement>(`.dy-${name}`)!, up: false, boxes: [], by: null, said: "" }));
  const part = (name: Name): Share => parts[READ.indexOf(name)];
  const line = part("line");
  const tag = part("tag");
  const low = part("low");
  const errand = part("errand");
  const ask = home.querySelector<HTMLElement>(".dy-do")!;
  const known = new Set<Node>([root, home, ...parts.map((p) => p.el)]);
  /** What the thumb's own key does is not read, it is pressed: it is in the way of all of them but one, and stays. */
  const act: Part = { name: "act", stays: true, up: false, boxes: [], by: null };
  const order: Part[] = [line, act, ...parts.slice(1)];
  const news = sold(order);
  /** Is it that title that stands there now? The card says so (`data-his`, hud.ts). */
  let his = false;

  let w = 1;
  let firm: Rect[] = [];
  /** The same and what somebody waits for: that stands there for a long time, so a tag does not hang over it. */
  let held: Rect[] = [];
  /** And all that can be read now. */
  let written: Rect[] = [];
  const open: Stretch = { from: 0, to: 0 };
  /** Where the mark of the next gate is, how high it may go (as high as the small map: over that there can be the hole for a camera), and whether its ring is pale. */
  const mark = { x: 0, y: 0 };
  let high = 0;
  let pale = false;

  // ---------- what has happened ----------
  let stale = true;
  let spoke = true;
  const note = (all: MutationRecord[]): void => {
    for (const { target, attributeName } of all) {
      const el = target as Element;
      // A thumb's key says when it is pressed, and is not anywhere else for that.
      if (!known.has(el) && !el.matches(COMES) && !(el.matches(FIRM) && attributeName !== "data-at")) continue;
      stale = true;
      if (el === line.el || el === root) spoke = true;
    }
  };
  const watch = new MutationObserver(note);
  watch.observe(root, { subtree: true, attributes: true, attributeFilter: NEWS });
  const sizes = new ResizeObserver((all) => {
    stale = true;
    if (all.some((e) => e.target === home)) spoke = true;
  });
  for (const el of [home, tag.el, errand.el, part("gain").el, ...home.querySelectorAll(GROWS)]) sizes.observe(el);

  // ---------- where the words are ----------
  const range = document.createRange();
  const pen = document.createElement("canvas").getContext("2d");
  /** Where an element belongs. A spring may have it somewhere else just now, and its own place does not know of that. */
  function placeOf(el: HTMLElement): Rect {
    const r = { x: 0, y: 0, w: el.offsetWidth, h: el.offsetHeight };
    for (let e: Element | null = el; e instanceof HTMLElement && e !== root; e = e.offsetParent) {
      r.x += e.offsetLeft;
      r.y += e.offsetTop;
    }
    return r;
  }
  /** Every row of words in it, and what is drawn among them. */
  function rowsOf(el: HTMLElement): Rect[] {
    const out: Rect[] = [];
    const left = root.getBoundingClientRect().left;
    const walk = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n = walk.nextNode(); n; n = walk.nextNode()) {
      let p = n.parentElement!;
      let c = getComputedStyle(p);
      const { fontSize, fontWeight, fontFamily } = c;
      while (p !== el && c.display === "inline") c = getComputedStyle((p = p.parentElement!));
      // The style sheet has put it away itself: the line under a name, while somebody speaks on a low page. What has gone for the thumb's key is asked for again.
      if (p !== el && c.opacity === "0" && c.animationName === "none" && !el.dataset.bare) continue;
      const lift = placeOf(p).y - p.getBoundingClientRect().top;
      let [over, under] = [0, 0];
      if (pen && parseFloat(fontSize) > LARGE) {
        pen.font = `${fontWeight} ${fontSize} ${fontFamily}`;
        const m = pen.measureText(n.nodeValue ?? "");
        // An older browser does not say how high the row is.
        over = (m.fontBoundingBoxAscent ?? m.actualBoundingBoxAscent) - m.actualBoundingBoxAscent;
        under = (m.fontBoundingBoxDescent ?? m.actualBoundingBoxDescent) - m.actualBoundingBoxDescent;
      }
      range.selectNodeContents(n);
      for (const r of range.getClientRects()) if (r.width > 0) out.push(tight({ x: r.left - left, y: r.top + lift, w: r.width, h: r.height }, over, under));
    }
    for (const e of el.querySelectorAll<HTMLElement>("canvas, .dy-medal, .dy-dots, .dy-hair")) out.push(placeOf(e));
    return out;
  }
  /** All of it, with what is drawn and what hangs out of it to the right. */
  function wholeOf(el: HTMLElement): Rect {
    const r = placeOf(el);
    for (const e of el.children) if (e instanceof HTMLElement) r.w = Math.max(r.w, e.offsetWidth);
    return r;
  }
  function boxesOf({ name, el }: Share): Rect[] {
    if (name === "tag" || name === "cue" || name === "flow") return [wholeOf(el)];
    if (name !== "print") return rowsOf(el);
    // It lies a little askew.
    const r = placeOf(el);
    return [{ x: r.x - 4, y: r.y - 5, w: r.w + 8, h: r.h + 10 }];
  }
  /** What the card at the lower left has over one of its rows: all of it, if that row is not there, or the first. */
  function over(what: string): Rect[] {
    const row = low.el.querySelector<HTMLElement>(what);
    if (!row?.offsetHeight) return low.boxes;
    const { y } = placeOf(row);
    const rest = low.boxes.filter((r) => r.y + r.h / 2 < y);
    return rest.length > 0 ? rest : low.boxes;
  }
  /**
   * With keys there is one line for what they do, in the middle at the foot of the page. At sea the figures of a long
   * ride go past there, and the longest names end there: it stands over them or beside them, where nothing else is. And
   * where it has come it stays until it goes, or until the next card that it would lie on.
   */
  let off = { up: 0, aside: 0 };
  let asked = false;
  function shift(): void {
    const on = ask.dataset.at === "in";
    const was = off;
    if (on && !asked) off = { up: 0, aside: 0 };
    asked = on;
    // A card on its way out is still to be seen.
    if (on && low.el.firstChild) {
      const r = ask.getBoundingClientRect();
      const own = { x: r.left - root.getBoundingClientRect().left - was.aside, y: placeOf(ask).y + was.up, w: r.width, h: r.height };
      if (low.boxes.some((s) => meets({ ...own, x: own.x + off.aside, y: own.y - off.up }, s))) {
        const rest = parts.filter((p) => p.up && p !== low && p !== tag && !p.el.hasAttribute("data-there"));
        off = clear(own, [...low.boxes, ...rest.flatMap((p) => p.boxes)], w);
      }
    }
    if (off.up !== was.up) ask.style.setProperty("--dy-above", `${off.up}px`);
    if (off.aside !== was.aside) ask.style.setProperty("--dy-aside", `${off.aside}px`);
  }
  function measure(): void {
    w = home.clientWidth || 1;
    for (const p of parts) {
      p.up = p.el.dataset.at === "in" && !p.el.hidden;
      if (p.up) p.boxes = boxesOf(p);
    }
    his = low.up && low.el.querySelector("[data-his]") !== null;
    low.cores = low.up ? [over(".dy-facts"), over(".dy-result-line, .dy-name-line")] : [];
    shift();
    firm = [];
    act.up = false;
    for (const el of root.querySelectorAll<HTMLElement>(`${FIRM}, ${COMES}`)) {
      const key = el.dataset.key === "act";
      if (known.has(el) || el.offsetWidth === 0 || (key && el.dataset.here !== "1") || el.dataset.at === "out") continue;
      const at = el.matches(".dy-do") ? rowsOf(el) : [placeOf(el)];
      firm.push(...at);
      if (el.matches(".dy-mini")) high = at[0].y + MARK.up;
      if (key) Object.assign(act, { up: true, boxes: at });
    }
    held = errand.up ? [...firm, ...errand.boxes] : firm;
  }

  /**
   * At the foot of the page a line looks for a place of its own: where the
   * style sheet has it, or a little to one side of what is written there, or
   * in the room beside that, in as many lines as it takes. If there is none
   * it stays, and the others step back.
   */
  function seat(): void {
    const { style } = line.el;
    style.removeProperty("--dy-aside");
    style.removeProperty("--dy-room");
    const own = hull(rowsOf(line.el));
    line.boxes = [own];
    const up = parts.filter((p) => p.up && p !== line);
    const weighty = up.filter((p) => !LIGHT.has(p.name));
    for (const [others, narrow] of [[up, false], [weighty, false], [weighty, true], [[], false], [[], true]] as const) {
      const stands = [...firm, ...others.flatMap((p) => p.boxes)];
      if (!stands.some((s) => meets(own, s))) return;
      let r = own;
      let { from, to } = stretch(r.y, r.h, w, stands);
      if (narrow) {
        if (to - from < Math.min(LEAST, own.w * 0.85)) continue;
        style.setProperty("--dy-room", `${Math.floor(to - from)}px`);
        // It is higher now, and up there something else may stand.
        r = hull(rowsOf(line.el));
        ({ from, to } = stretch(r.y, r.h, w, stands));
      }
      if (to - from >= r.w && r.y > 0) {
        const x = beside(r.x, r.w, from, to, w);
        style.setProperty("--dy-aside", `${Math.round(x - r.x)}px`);
        line.boxes = [{ ...r, x }];
        return;
      }
      style.removeProperty("--dy-room");
    }
  }
  /** Something has come to where the line is that cannot go anywhere else: the thumb's own key. */
  const crossed = (): boolean => line.boxes.some((r) => firm.some((s) => meets(s, r)));

  return {
    free: (y, h) => stretch(y, h, w, held, open),
    along: (x, y, bottom) => along(x, y, high, bottom, w, written, mark),
    // Once it is pale it stays so until it is well clear: his head goes up and down when he runs.
    rings: (x, y, r) => (pale = rings(x, y, r, written, pale ? 12 : 4)),
    frame(tagAt, lineAt) {
      note(watch.takeRecords());
      const moved = stale;
      if (stale) measure();
      stale = false;
      if (tagAt && tag.boxes[0] !== tagAt) tag.boxes = [tagAt];
      if (lineAt && line.boxes[0] !== lineAt) line.boxes = [lineAt];
      // It looks for its place once, and does not walk about while it is read.
      if (line.up && !lineAt && (spoke || (moved && crossed()))) seat();
      spoke = false;
      if (!moved && !(tag.up && tagAt) && !(line.up && lineAt)) return;
      arrange(his ? news : order);
      let other = moved;
      for (const p of parts) {
        const now = p.by?.name ?? "";
        // What is on its way out goes as it was: it would be there again for the length of its leaving.
        if (!p.up || now === p.said) continue;
        p.said = now;
        other = true;
        if (now) p.el.dataset.back = now;
        else delete p.el.dataset.back;
      }
      const bare = low.bare ? String(low.bare) : undefined;
      if (low.up && bare !== low.el.dataset.bare) {
        other = true;
        if (bare) low.el.dataset.bare = bare;
        else delete low.el.dataset.bare;
      }
      if (other) written = [...firm, ...parts.filter((p) => p.up && !p.by).flatMap(rows)];
    },
    by: (what) => part(what).by?.name ?? null,
    destroy() {
      watch.disconnect();
      sizes.disconnect();
    },
  };
}
